"""Read-only readiness checks for the official DT127 experiment."""
import argparse
import csv
import json
import hashlib
import os
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'workspace/stage2_dependencies'), str(ROOT)]
DATASETS = ('dataset_01', 'dataset_02', 'dataset_03')
STRATEGIES = ('full', 'incremental', 'immutable')
VERSIONS = ('T0', 'T1', 'T2')


def record_checkpoint(kind, name, status, detail, root=ROOT):
    """Append evidence for audit; entries alone do not prove unchanged data."""
    path = root / 'results' / 'logs' / 'official_preflight_checkpoints.jsonl'
    path.parent.mkdir(parents=True, exist_ok=True)
    entry = {'time_utc': datetime.now(timezone.utc).isoformat(), 'kind': kind,
             'name': name, 'status': status, 'detail': detail}
    with path.open('a', encoding='utf-8') as out:
        out.write(json.dumps(entry, ensure_ascii=False) + '\n')
        out.flush()
        os.fsync(out.fileno())


def basic_checks(root=ROOT):
    from src.core.config_manager import load_config
    cfg = load_config(root / 'configs/dataset_config.yaml')
    problems = []
    if set(cfg['datasets']) != set(DATASETS):
        problems.append('Dataset configuration does not contain the three official datasets')
    expected_sizes = {'dataset_01': (10000, 1000000000), 'dataset_02': (30000, 3000000000), 'dataset_03': (50000, 5000000000)}
    if any((cfg['datasets'].get(name, {}).get('count'), cfg['datasets'].get(name, {}).get('bytes')) != values for name, values in expected_sizes.items()):
        problems.append('Dataset counts or target sizes do not match the official design')
    for dataset in DATASETS:
        path = root / 'data/manifests' / dataset / 'T0.csv'
        if not path.is_file():
            problems.append(f'Missing completed T0 manifest: {path}')
    free = shutil.disk_usage(root).free
    minimum = 2 * max(x['bytes'] for x in cfg['datasets'].values()) + 2_000_000_000
    if free < minimum:
        problems.append(f'Insufficient free disk space: {free} bytes; minimum {minimum}')
    return cfg, problems, free, minimum


def check_catalog(path, root=ROOT, buckets=None):
    """Reject demo data, incomplete catalogs, outside-project paths and repo sharing."""
    path = Path(path).resolve()
    if not path.is_relative_to(root / 'data/manifests') or not path.is_file():
        raise ValueError('Official catalog must be an existing file within data/manifests')
    with path.open(encoding='utf-8-sig', newline='') as f:
        rows = list(csv.DictReader(f))
    expected = {(d, s, v) for d in DATASETS for s in STRATEGIES for v in VERSIONS}
    keys = [(r['dataset'], r['strategy'], r['version']) for r in rows]
    if len(keys) != 27 or set(keys) != expected:
        raise ValueError('Catalog must contain exactly one row per dataset/strategy/version')
    expected_manifests = {}
    for r in rows:
        manifest = Path(r['manifest']).resolve()
        if not manifest.is_relative_to(root / 'data/manifests' / r['dataset']) or not manifest.is_file():
            raise ValueError('Manifest must belong to the matching official dataset')
        if r.get('verified') != 'True' or len(r['snapshot_id']) != 64:
            raise ValueError('Every snapshot must have a full ID and prior verification')
        from src.dataset.manifest_manager import read_manifest
        manifest_key = (r['dataset'], r['version'])
        if manifest_key not in expected_manifests:
            official = read_manifest(root / 'data/manifests' / r['dataset'] / (r['version'] + '.csv'))
            expected_manifests[manifest_key] = {x['file_name']: x['sha256'] for x in official}
        contents = json.loads(manifest.read_text(encoding='utf-8'))
        if contents.get('version') != r['version'] or contents.get('files') != expected_manifests[manifest_key]:
            raise ValueError('Snapshot manifest does not match the official dataset version manifest')
        bucket = buckets[r['strategy']] if buckets else 'lequochuy-dt127-' + r['strategy']
        prefix = 's3:http://127.0.0.1:19000/' + bucket + '/'
        if not r['repository'].startswith(prefix) or 'stage3-test' in r['repository']:
            raise ValueError('Repository must be a dedicated official DT127 repository')
    for d in DATASETS:
        subset = [r for r in rows if r['dataset'] == d]
        for s in STRATEGIES:
            repos = {r['repository'] for r in subset if r['strategy'] == s}
            if len(repos) != (3 if s == 'full' else 1):
                raise ValueError('Repository layout does not match the strategy')
    if len({r['repository'] for r in rows}) != 15:
        raise ValueError('Repositories must not be shared across datasets or strategies')
    return rows


def check_environment(rows, retention_days, root=ROOT, immutable_bucket='lequochuy-dt127-immutable'):
    from src.storage.minio_client import MinioClient
    from src.storage.restic_client import ResticClient
    env = dict(line.split('=', 1) for line in (root / '.env').read_text(encoding='utf-8').splitlines() if line and not line.startswith('#') and '=' in line)
    password = os.environ.get('DT127_OFFICIAL_RESTIC_PASSWORD')
    if not password:
        raise ValueError('Set DT127_OFFICIAL_RESTIC_PASSWORD in this PowerShell session')
    inspect = subprocess.run(['docker', 'inspect', 'Lequochuy_DT127'], capture_output=True, text=True, check=True)
    container = json.loads(inspect.stdout)[0]
    ports = container['NetworkSettings']['Ports']
    if not container['State']['Running'] or not all(any(p.get('HostIp') in ('127.0.0.1', '::1') and p.get('HostPort') == host for p in ports.get(port, []) or []) for port, host in [('9000/tcp', '19000'), ('9001/tcp', '19001')]):
        raise ValueError('Container is stopped or expected loopback ports are not bound')
    client = MinioClient('http://127.0.0.1:19000', env['MINIO_ROOT_USER'], env['MINIO_ROOT_PASSWORD']).client
    bucket = immutable_bucket
    config = client.get_object_lock_configuration(Bucket=bucket)['ObjectLockConfiguration']
    retention = config.get('Rule', {}).get('DefaultRetention', {})
    if config.get('ObjectLockEnabled') != 'Enabled' or retention != {'Mode': 'COMPLIANCE', 'Days': retention_days}:
        raise ValueError('Official bucket must already have the explicitly selected COMPLIANCE retention')
    for repo in {r['repository'] for r in rows if r['strategy'] == 'immutable'}:
        prefix = repo.split('/' + bucket + '/', 1)[1].rstrip('/') + '/'
        count = 0
        for page in client.get_paginator('list_object_versions').paginate(Bucket=bucket, Prefix=prefix):
            for item in page.get('Versions', []):
                head = client.head_object(Bucket=bucket, Key=item['Key'], VersionId=item['VersionId'])
                if head.get('ObjectLockMode') != 'COMPLIANCE' or head.get('ObjectLockRetainUntilDate', datetime.min.replace(tzinfo=timezone.utc)) <= datetime.now(timezone.utc):
                    raise ValueError('Immutable repository contains an unprotected object version')
                count += 1
        if not count:
            raise ValueError('Immutable repository has no object versions')
    restic = ResticClient(root / 'tools/restic/restic_0.20.0_windows_amd64.exe', root)
    aws = {'AWS_ACCESS_KEY_ID': env['MINIO_ROOT_USER'], 'AWS_SECRET_ACCESS_KEY': env['MINIO_ROOT_PASSWORD']}
    repos = {}
    for row in rows:
        repo = row['repository']
        if repo not in repos:
            try:
                restic.run(['check', '--read-data'], repo, password, aws)
                repos[repo] = json.loads(restic.run(['snapshots', '--json'], repo, password, aws))
            except Exception as exc:
                record_checkpoint('repository', repo, 'FAIL', str(exc), root)
                raise
            record_checkpoint('repository', repo, 'PASS', 'Restic check --read-data and snapshot listing', root)
        if not any(x['id'] == row['snapshot_id'] and row['version'] in x.get('tags', []) for x in repos[repo]):
            raise ValueError('Snapshot or version tag missing from its repository')
    return {'repositories_checked': len(repos), 'retention': retention}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--catalog', default=str(ROOT / 'data/manifests/official_snapshot_catalog.csv'))
    parser.add_argument('--retention-days', type=int, help='Previously approved COMPLIANCE duration; never changes policy')
    args = parser.parse_args()
    cfg, problems, free, minimum = basic_checks()
    print(f'D: free={free} bytes; conservative restore minimum={minimum} bytes')
    if problems:
        for problem in problems: print('BLOCKED:', problem)
        return 1
    from src.dataset.dataset_validator import validate
    for dataset in DATASETS:
        try:
            result = validate(ROOT, cfg, dataset)
        except Exception as exc:
            record_checkpoint('dataset', dataset, 'FAIL', str(exc))
            raise
        record_checkpoint('dataset', dataset, 'PASS' if result['valid'] else 'FAIL',
                          {'files': result['files'], 'bytes': result['bytes'], 'errors': result['errors'][:10],
                           'manifest_sha256': hashlib.sha256((ROOT / 'data/manifests' / dataset / 'T0.csv').read_bytes()).hexdigest()})
        print(dataset, 'PASS' if result['valid'] else 'FAIL', result['files'], result['bytes'])
        if not result['valid']: return 1
    try:
        if not args.retention_days or args.retention_days < 1:
            raise ValueError('An explicitly approved --retention-days is required')
        rows = check_catalog(args.catalog)
        print('Environment:', check_environment(rows, args.retention_days))
    except Exception as exc:
        print('BLOCKED:', type(exc).__name__, str(exc))
        return 1
    print('PASS: prerequisite checks; no experiment was started')
    return 0


if __name__ == '__main__':
    sys.exit(main())

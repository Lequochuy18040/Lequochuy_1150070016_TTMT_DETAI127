"""Run/resume the 135 official recovery trials after independent prerequisites pass."""
import argparse
import csv
import hashlib
import json
import os
import shutil
import sqlite3
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path, PureWindowsPath

from official_preflight import ROOT, DATASETS, STRATEGIES, VERSIONS, basic_checks, check_catalog, check_environment
sys.path[:0] = [str(ROOT / 'workspace/stage2_dependencies'), str(ROOT)]
from src.backup.snapshot_manager import Snapshot, choose_snapshot
from src.simulation.incident_simulator import SCENARIOS, incident_metadata
from src.recovery.verification_v2 import compare_pair, remove_restore_target, RetentionMonitor, VERIFY_METHOD
from src.recovery.recovery_manager import restore
from src.evaluation.recovery_metrics import evaluate
from src.storage.minio_client import MinioClient
from src.storage.restic_client import ResticClient
from src.dataset.dataset_generator import check_disk_safety


def export(db, out, charts=True):
    records = [json.loads(x[0]) for x in db.execute('SELECT result FROM trials ORDER BY id')]
    if not records: return
    tmp = out.with_suffix('.tmp')
    with tmp.open('w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(records[0])); w.writeheader(); w.writerows(records)
        f.flush(); os.fsync(f.fileno())
    tmp.replace(out)
    if not charts: return
    from src.evaluation.demo_analyzer import analyze
    for dataset in DATASETS:
        group = [r for r in records if r['dataset'] == dataset and r.get('retention_status') == 'valid']
        if not group: continue
        source = out.parent / (dataset + '_raw.csv')
        with source.open('w', encoding='utf-8', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=list(group[0])); writer.writeheader(); writer.writerows(group)
        charts = ROOT / 'results/charts/official' / dataset
        analyze(source, out.parent / (dataset + '_metrics.csv'), charts)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--catalog', default=str(ROOT / 'data/manifests/official_snapshot_catalog.csv'))
    p.add_argument('--retention-days', type=int, required=True)
    args = p.parse_args()
    cfg, problems, _, _ = basic_checks()
    if problems: raise RuntimeError('; '.join(problems))
    from src.dataset.dataset_validator import validate
    if args.retention_days < 1: raise ValueError('A positive, approved retention duration is required')
    rows = check_catalog(args.catalog)
    env = dict(line.split('=', 1) for line in (ROOT / '.env').read_text(encoding='utf-8').splitlines() if line and not line.startswith('#') and '=' in line)
    creds = (env['MINIO_ROOT_USER'], env['MINIO_ROOT_PASSWORD'])
    password = os.environ['DT127_OFFICIAL_RESTIC_PASSWORD']
    restic = ResticClient(ROOT/'tools/restic/restic_0.20.0_windows_amd64.exe', ROOT)
    aws = {'AWS_ACCESS_KEY_ID':creds[0], 'AWS_SECRET_ACCESS_KEY':creds[1]}
    s3 = MinioClient('http://127.0.0.1:19000', *creds).client
    retention_monitor = RetentionMonitor(s3, 'lequochuy-dt127-immutable', args.retention_days)
    retention_monitor.check()
    outdir = ROOT/'results/datasets/official'; outdir.mkdir(parents=True, exist_ok=True)
    lockpath = outdir/'runner.lock'
    # Windows byte-range lock is released automatically after termination.
    import msvcrt
    lock = lockpath.open('a+b'); lock.seek(0); lock.write(b'0'); lock.flush(); lock.seek(0)
    try: msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
    except OSError: raise RuntimeError('An official runner is already active')
    db = sqlite3.connect(outdir/'trials.sqlite3'); db.execute('PRAGMA synchronous=FULL')
    db.execute('CREATE TABLE IF NOT EXISTS metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL)')
    db.execute('CREATE TABLE IF NOT EXISTS trials (id TEXT PRIMARY KEY, result TEXT NOT NULL, incident TEXT NOT NULL)')
    fingerprint = hashlib.sha256(Path(args.catalog).read_bytes() + str(args.retention_days).encode() + VERIFY_METHOD.encode())
    for row in sorted(rows, key=lambda r:(r['dataset'], r['strategy'], r['version'])):
        fingerprint.update(Path(row['manifest']).read_bytes())
    identity = fingerprint.hexdigest()
    previous = db.execute("SELECT value FROM metadata WHERE key='identity'").fetchone()
    if previous and previous[0] != identity: raise RuntimeError('Catalog or retention changed; existing run cannot be resumed')
    db.execute("INSERT OR IGNORE INTO metadata VALUES ('identity', ?)", (identity,)); db.commit()
    completed = {x[0] for x in db.execute('SELECT id FROM trials')}
    export(db,outdir/'raw.csv')
    for (saved,) in db.execute('SELECT result FROM trials'):
        previous_result = json.loads(saved)
        if previous_result.get('retention_status') != 'valid':
            raise RuntimeError('A previous trial has invalid retention status; inspect it before resuming')
        if previous_result.get('selected_version') and not previous_result.get('snapshot_correct'):
            raise RuntimeError('A previous restore or snapshot verification failed; inspect the saved trial before resuming')
    blocked = []
    for dataset in DATASETS:
      dataset_trials = {f'{dataset}-{strategy}-{scenario}-{repeat}' for strategy in STRATEGIES for scenario in SCENARIOS for repeat in (1, 2, 3)}
      if dataset_trials.issubset(completed):
        print('DATASET_ALREADY_COMPLETE',dataset,flush=True)
        continue
      try:
        print('DATASET_CHECK_START',dataset,flush=True)
        result = validate(ROOT, cfg, dataset)
        if not result['valid']: raise RuntimeError(f'Dataset validation failed: {dataset}: {result["errors"][:5]}')
        pending_strategies = {
            strategy for strategy in STRATEGIES
            if any(f'{dataset}-{strategy}-{scenario}-{repeat}' not in completed
                   for scenario in SCENARIOS for repeat in (1, 2, 3))
        }
        pending_rows = [r for r in rows if r['dataset'] == dataset and r['strategy'] in pending_strategies]
        print('REPOSITORY_CHECK_STRATEGIES', dataset, ','.join(sorted(pending_strategies)), flush=True)
        check_environment(pending_rows, args.retention_days)
        print('DATASET_CHECK_PASS',dataset,flush=True)
      except Exception as exc:
        blocked.append(dataset)
        print('DATASET_BLOCKED',dataset,type(exc).__name__,str(exc),flush=True)
        continue
      for strategy in STRATEGIES:
        items = [r for r in rows if r['dataset']==dataset and r['strategy']==strategy]
        snapshots = [Snapshot(strategy,r['version'],r['snapshot_id'],r['repository'],Path(r['manifest']),int(r['source_bytes']),float(r['backup_seconds']) if r['backup_seconds'] else None,True) for r in items]
        t2 = next(s for s in snapshots if s.version=='T2')
        t2_expected = json.loads(t2.manifest.read_text(encoding='utf-8'))['files']
        for scenario in SCENARIOS:
          for repeat in (1,2,3):
            trial = f'{dataset}-{strategy}-{scenario}-{repeat}'
            if trial in completed: continue
            retention_monitor.check()
            check_disk_safety(ROOT, Path.home().anchor)
            if shutil.disk_usage(ROOT).free < 2 * cfg['datasets'][dataset]['bytes'] + 2_000_000_000:
                raise RuntimeError('Insufficient free disk space; resume after space is available')
            state = incident_metadata(scenario,t2_expected,127+repeat)
            snap = choose_snapshot(snapshots,scenario)
            # Count all S3 object versions belonging to this strategy's repositories.
            storage=0
            for repo in {s.repository for s in snapshots}:
                bucket, prefix = repo.split('19000/',1)[1].split('/',1)
                for page in s3.get_paginator('list_object_versions').paginate(Bucket=bucket,Prefix=prefix.rstrip('/')+'/'):
                    storage += sum(x['Size'] for x in page.get('Versions',[]))
            result={'trial_id':trial,'dataset':dataset,'strategy':strategy,'scenario':scenario,'repeat':repeat,'selected_version':snap.version if snap else None,'snapshot_id':snap.snapshot_id if snap else None,'repository':snap.repository if snap else None,'manifest':str(snap.manifest) if snap else None,'failure':None,'verify_method':VERIFY_METHOD,'retention_status':None,'retention_until_utc':None}
            selected=t2check=timing=None; verification=None; target=None
            if snap:
                try:
                    info=json.loads(restic.run(['snapshots','--json',snap.snapshot_id],snap.repository,password,aws))
                    if len(info)!=1 or len(info[0]['paths'])!=1: raise ValueError('Expected one snapshot source path')
                    target=ROOT/'workspace/testing'/('r'+uuid.uuid4().hex[:12])
                    timing=restore(snap,target,restic.executable,ROOT,password,creds)
                    source=PureWindowsPath(info[0]['paths'][0]); restored=target/source.drive.rstrip(':\\')
                    for part in source.parts[1:]: restored=restored/part
                    if len(str(restored))+1+max(map(len,t2_expected)) >= 250:
                        raise ValueError('Restored paths would exceed the safe Windows path length')
                    start=time.monotonic()
                    selected,t2check=compare_pair(restored,json.loads(snap.manifest.read_text(encoding='utf-8'))['files'],t2_expected)
                    verification=time.monotonic()-start
                except Exception as exc:
                    result['failure']=type(exc).__name__+': '+str(exc)
            else: result['failure']='No eligible snapshot under simulated scenario'
            result.update(evaluate(snap if timing and selected is not None else None,timing['seconds'] if timing else None,verification,selected,t2check,storage,timing['cpu_percent'] if timing else None,timing['peak_rss_bytes'] if timing else None))
            for k in ('correct','missing','extra','wrong','expected'):
                result['snapshot_'+k]=selected[k] if selected else None; result['t2_'+k]=t2check[k] if t2check else None
            retention_error=None
            try:
                result['retention_until_utc']=retention_monitor.check().isoformat(); result['retention_status']='valid'
            except Exception as exc:
                retention_error=type(exc).__name__+': '+str(exc); result['retention_status']='invalid: '+retention_error
            result['recorded_utc']=datetime.now(timezone.utc).isoformat()
            db.execute('INSERT INTO trials VALUES (?,?,?)',(trial,json.dumps(result),json.dumps(state))); db.commit()
            with (outdir/'trials.log').open('a',encoding='utf-8') as log: log.write(json.dumps(result,ensure_ascii=False)+'\n');log.flush();os.fsync(log.fileno())
            count=db.execute('SELECT COUNT(*) FROM trials').fetchone()[0]
            export(db,outdir/'raw.csv',charts=(count % 15 == 0))
            print(trial, 'success=',result['recovery_success'], 'failure=',result['failure'],flush=True)
            if retention_error:
                raise RuntimeError('Retention protection failed during trial: '+retention_error)
            if snap and not result['snapshot_correct']:
                raise RuntimeError('Restore or snapshot SHA-256 verification failed; saved trial requires inspection')
            # Only remove this runner's unique derived restore after the result is durable.
            if target and target.exists() and result['failure'] is None:
                remove_restore_target(target,ROOT)
    export(db,outdir/'raw.csv')
    print('Completed',db.execute('SELECT COUNT(*) FROM trials').fetchone()[0],'/135 trials')
    if blocked: raise RuntimeError('Datasets blocked: '+', '.join(blocked))


if __name__=='__main__': main()

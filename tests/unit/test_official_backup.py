import importlib.util
import shutil
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'experiments'))
spec = importlib.util.spec_from_file_location('official_backup', ROOT / 'experiments/official_backup.py')
backup = importlib.util.module_from_spec(spec)
spec.loader.exec_module(backup)


def test_capacity_counts_full_versions_without_assuming_deduplication():
    sizes = {'datasets': {'one': {'bytes': 100}, 'two': {'bytes': 200}}}
    result = backup.plan(sizes)
    assert result['repository_uncompressed_upper_estimate'] == 2700
    assert result['locked_objects_component_worst_case'] == 900


def test_small_versions_are_resumable_and_leave_original_unchanged():
    from src.dataset.manifest_manager import write_manifest
    root = ROOT / 'workspace/testing' / ('version-test-' + uuid.uuid4().hex)
    root.mkdir(parents=True)
    try:
        original = root / 'data/original/dataset_01'
        original.mkdir(parents=True)
        for i in range(1, 11):
            (original / f'tep_{i}.txt').write_text(f'valid sample {i}\n', encoding='utf-8')
        manifest = root / 'data/manifests/dataset_01/T0.csv'
        write_manifest(original, manifest, 'dataset_01')
        before = {p.name:backup.checksum(p) for p in original.iterdir()}
        backup.prepare_version(root, 'dataset_01', 'T1')
        # Simulate interruption between publishing the directory and manifest.
        scratch = root/'workspace/testing/official-version-dataset_01-T1'
        pending = scratch/'data/manifests/dataset_01/T1.csv'
        pending.parent.mkdir(parents=True)
        (scratch/'dt127-owned.marker').write_text('DT127 version generation')
        (manifest.parent/'T1.csv').replace(pending)
        backup.prepare_version(root, 'dataset_01', 'T1')
        backup.prepare_version(root, 'dataset_01', 'T2')
        first = (manifest.parent / 'T2.csv').read_bytes()
        backup.prepare_version(root, 'dataset_01', 'T2')
        assert (manifest.parent / 'T2.csv').read_bytes() == first
        assert {p.name:backup.checksum(p) for p in original.iterdir()} == before
        rows, _ = backup.version_files(root, 'dataset_01', 'T2')
        assert len(rows) == 10
    finally:
        shutil.rmtree(root)

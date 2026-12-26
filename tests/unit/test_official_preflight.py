import importlib.util
from pathlib import Path
from unittest.mock import patch, mock_open

import pytest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('official_preflight', ROOT / 'experiments/official_preflight.py')
preflight = importlib.util.module_from_spec(spec)
spec.loader.exec_module(preflight)


def test_rejects_demo_catalog_outside_official_manifests():
    with pytest.raises(ValueError, match='within data/manifests'):
        preflight.check_catalog(ROOT / 'results/datasets/snapshot_catalog.csv')


def test_rejects_incomplete_official_catalog():
    catalog = ROOT / 'data/manifests/dataset_01/T0.csv'
    with patch.object(Path, 'open', mock_open(read_data='dataset,strategy,version\ndataset_01,full,T0\n')):
        with pytest.raises(ValueError, match='exactly one row'):
            preflight.check_catalog(catalog, ROOT)

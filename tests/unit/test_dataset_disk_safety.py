from collections import namedtuple
from unittest.mock import patch

import pytest

from src.dataset.dataset_generator import check_disk_safety


def test_disk_safety_stops_below_absolute_system_floor():
    usage = namedtuple('usage', 'total used free')
    with patch('src.dataset.dataset_generator.shutil.disk_usage', side_effect=[usage(0,0,9_999_999_999),usage(0,0,50_000_000_000)]):
        with pytest.raises(OSError, match='System disk below safety minimum'):
            check_disk_safety('project','system')


def test_disk_safety_accepts_healthy_absolute_free_space():
    usage = namedtuple('usage', 'total used free')
    with patch('src.dataset.dataset_generator.shutil.disk_usage', side_effect=[usage(0,0,20_000_000_000),usage(0,0,50_000_000_000)]):
        assert check_disk_safety('project','system') == (20_000_000_000,50_000_000_000)

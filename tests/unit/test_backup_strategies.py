from pathlib import Path
import sys
from unittest.mock import Mock
import pytest
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from src.backup.full_backup import FullBackup
from src.backup.immutable_backup import ImmutableBackup
from src.backup.incremental_backup import IncrementalBackup

EXECUTABLE=ROOT/"tools/restic/restic_0.20.0_windows_amd64.exe"
ARGS=(EXECUTABLE,ROOT,"http://127.0.0.1:19000","test-bucket","test-prefix","password",("access","secret"))

def test_full_uses_independent_repositories():
    client=FullBackup(*ARGS)
    assert len({client.repo(version) for version in ("T0","T1","T2")})==3
    with pytest.raises(ValueError):client.verify("../x","snapshot","manifest","target")

def test_immutable_rejects_governance_before_initialization():
    s3=Mock();s3.get_object_lock_configuration.return_value={"ObjectLockConfiguration":{"ObjectLockEnabled":"Enabled","Rule":{"DefaultRetention":{"Mode":"GOVERNANCE","Days":1}}}}
    client=ImmutableBackup(*ARGS,lock_client=s3)
    with pytest.raises(ValueError):client.initialize_repository()
    with pytest.raises(ValueError):client.backup(ROOT,"T0",ROOT/"unused")

def test_immutable_requires_positive_retention():
    s3=Mock();s3.get_object_lock_configuration.return_value={"ObjectLockConfiguration":{"ObjectLockEnabled":"Enabled","Rule":{"DefaultRetention":{"Mode":"COMPLIANCE"}}}}
    client=ImmutableBackup(*ARGS,lock_client=s3)
    with pytest.raises(ValueError):client.initialize_repository()


def test_incremental_requires_version_order():
    client=IncrementalBackup(*ARGS)
    client.execute=Mock(return_value="[]")
    with pytest.raises(ValueError):client.backup(ROOT,"T1",ROOT/"unused")
    client.execute=Mock(return_value='[{"tags":["T0"]},{"tags":["T1"]}]')
    with pytest.raises(ValueError):client.backup(ROOT,"T1",ROOT/"unused")

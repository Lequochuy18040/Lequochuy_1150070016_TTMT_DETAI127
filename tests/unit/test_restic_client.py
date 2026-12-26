from pathlib import Path
from unittest.mock import patch
import subprocess
import sys
import pytest

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from src.storage.restic_client import ResticClient,ResticError

EXECUTABLE=ROOT/"tools/restic/restic_0.20.0_windows_amd64.exe"

def test_credentials_in_environment_not_command():
    client=ResticClient(EXECUTABLE,ROOT)
    with patch("src.storage.restic_client.subprocess.run",return_value=subprocess.CompletedProcess([],0,"ok","")) as run:
        assert client.run(["snapshots"],"repo","test-secret")=="ok"
        args,kwargs=run.call_args
        assert "test-secret" not in args[0]
        assert kwargs["env"]["RESTIC_PASSWORD"]=="test-secret"
        assert Path(kwargs["env"]["TEMP"]).is_relative_to(ROOT)

def test_failure_does_not_expose_stderr():
    client=ResticClient(EXECUTABLE,ROOT)
    with patch("src.storage.restic_client.subprocess.run",return_value=subprocess.CompletedProcess([],1,"","test-secret")):
        with pytest.raises(ResticError) as error:client.run(["snapshots"],"repo","test-secret")
        assert "test-secret" not in str(error.value)

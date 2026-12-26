from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from src.backup.snapshot_manager import Snapshot,choose_snapshot
from src.simulation.incident_simulator import incident_metadata
from src.recovery.data_verifier import compare
from src.evaluation.recovery_metrics import evaluate
from src.core.checksum_manager import checksum

def snapshot(strategy,version,verified=True):
    return Snapshot(strategy,version,version,"repo",ROOT,100,1.0,verified)

def test_latest_valid_and_scenario_fallback():
    values=[snapshot("full",v) for v in ("T0","T1","T2")]
    assert choose_snapshot(values,"S0").version=="T2"
    assert choose_snapshot(values,"S3").version=="T1"
    assert choose_snapshot(values,"S4") is None
    assert choose_snapshot([snapshot("immutable","T2")],"S4").version=="T2"
    assert choose_snapshot([snapshot("full","T2",False)],"S0") is None

def test_incident_metadata_only():
    names=[f"file_{i}" for i in range(10)]
    assert len(incident_metadata("S1",names)["simulated_unavailable"])==3
    assert len(incident_metadata("S2",names)["simulated_corrupt"])==3
    assert incident_metadata("S1",names)==incident_metadata("S1",names)

def test_verify_missing_extra_and_wrong():
    directory=ROOT/"workspace/testing/verification_test";directory.mkdir(parents=True,exist_ok=True)
    a=directory/"a.txt";b=directory/"b.txt";extra=directory/"extra.txt"
    a.write_text("correct",encoding="utf-8");b.write_text("wrong",encoding="utf-8");extra.write_text("extra",encoding="utf-8")
    result=compare(directory,{"a.txt":checksum(a),"b.txt":"0"*64,"missing.txt":"1"*64})
    assert (result["correct"],result["wrong"],result["missing"],result["extra"])==(1,1,1,1)

def test_failed_metrics_are_undefined():
    r=evaluate(None,None,None,None,None,10,None,None)
    assert r["rpo_minutes"] is None and r["restore_seconds"] is None and r["accuracy"] is None and r["recovery_success"] is False

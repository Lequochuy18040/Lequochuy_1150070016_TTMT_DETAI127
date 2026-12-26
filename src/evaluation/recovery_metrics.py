"""Recovery metrics: unavailable measurements remain null."""
from src.backup.snapshot_manager import INCIDENT_MINUTE

def evaluate(snapshot, restore_seconds, verification_seconds, snapshot_result, t2_result, storage_bytes, cpu_percent, peak_rss_bytes):
    if snapshot is None:
        return {"rpo_minutes":None,"restore_seconds":None,"verification_seconds":None,"recovery_success":False,"snapshot_correct":False,"t2_complete":False,"accuracy":None,"storage_bytes":storage_bytes,"cpu_percent":None,"peak_rss_bytes":None}
    ok=bool(snapshot_result and snapshot_result["missing"]==0 and snapshot_result["extra"]==0 and snapshot_result["wrong"]==0)
    complete=bool(t2_result and t2_result["missing"]==0 and t2_result["extra"]==0 and t2_result["wrong"]==0)
    return {"rpo_minutes":INCIDENT_MINUTE-snapshot.logical_minute,"restore_seconds":restore_seconds,"verification_seconds":verification_seconds,"recovery_success":ok,"snapshot_correct":ok,"t2_complete":complete,"accuracy":t2_result["accurate_fraction"] if t2_result else None,"storage_bytes":storage_bytes,"cpu_percent":cpu_percent,"peak_rss_bytes":peak_rss_bytes}

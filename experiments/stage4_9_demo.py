"""Run 45 isolated recovery trials from the previously verified stage-3 snapshots."""
import csv,json,sys,time,uuid
from pathlib import Path, PureWindowsPath
from datetime import datetime,timezone
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"workspace/stage2_dependencies"),str(ROOT)]
from src.storage.restic_client import ResticClient
from src.storage.minio_client import MinioClient
from src.backup.snapshot_manager import Snapshot,choose_snapshot,TIMES,INCIDENT_MINUTE,save_catalog
from src.simulation.incident_simulator import SCENARIOS,incident_metadata
from src.recovery.recovery_manager import restore
from src.recovery.data_verifier import compare
from src.evaluation.recovery_metrics import evaluate

PREFIX="stage3-test-248c61bce4"
BUCKETS={"full":"lequochuy-dt127-full","incremental":"lequochuy-dt127-incremental","immutable":"lequochuy-dt127-compliance-test-248c61bce4"}
WORK=ROOT/"workspace/testing/backup3-248c61bce4"

def write_csv(path,rows):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("w",encoding="utf-8",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)

def main():
    env=dict(line.split("=",1) for line in (ROOT/".env").read_text(encoding="utf-8").splitlines() if line and not line.startswith("#"))
    credentials=(env["MINIO_ROOT_USER"],env["MINIO_ROOT_PASSWORD"]);password=env["DT127_STAGE3_TEST_248C61BCE4"]
    executable=ROOT/"tools/restic/restic_0.20.0_windows_amd64.exe";restic=ResticClient(executable,ROOT)
    aws={"AWS_ACCESS_KEY_ID":credentials[0],"AWS_SECRET_ACCESS_KEY":credentials[1]}
    with (ROOT/"results/datasets/backup_strategy_smoke.csv").open(encoding="utf-8",newline="") as f:previous=list(csv.DictReader(f))
    if len(previous)!=9:raise ValueError("Expected nine stage-3 backups")
    catalogs={x:[] for x in BUCKETS};repo_checked={};source_paths={}
    for row in previous:
        strategy=row["strategy"];version=row["version"];repo="s3:http://127.0.0.1:19000/"+row["bucket"]+"/"+row["repository_prefix"]
        if repo not in repo_checked:
            restic.run(["check","--read-data"],repo,password,aws)
            repo_checked[repo]=json.loads(restic.run(["snapshots","--json"],repo,password,aws))
        matches=[x for x in repo_checked[repo] if x["id"]==row["snapshot_id"] and version in x.get("tags",[])]
        if len(matches)!=1 or row["restore_verified"]!="True":raise ValueError("Backup verification evidence missing")
        manifest=WORK/"manifests"/(strategy+"-"+version+".json")
        data=json.loads(manifest.read_text(encoding="utf-8"))
        if data.get("version")!=version or not data.get("files"):raise ValueError("Invalid manifest")
        source_paths[row["snapshot_id"]]=matches[0]["paths"][0]
        catalogs[strategy].append(Snapshot(strategy,version,row["snapshot_id"],repo,manifest,int(row["source_bytes"]),float(row["elapsed_seconds"]),True))
    save_catalog(ROOT/"results/datasets/snapshot_catalog.csv",catalogs)
    s3=MinioClient("http://127.0.0.1:19000",*credentials).client;storage={}
    for strategy,bucket in BUCKETS.items():
        total=0
        for page in s3.get_paginator("list_object_versions").paginate(Bucket=bucket,Prefix=PREFIX+"/"):
            total+=sum(x["Size"] for x in page.get("Versions",[]))
        storage[strategy]=total
    token=uuid.uuid4().hex[:8];testing=ROOT/"workspace/testing"/("demo-"+token);testing.mkdir(parents=True)
    outdir=ROOT/"results/datasets";rows=[];metadata=[]
    for strategy in ("full","incremental","immutable"):
        snapshots=catalogs[strategy];t2=next(s for s in snapshots if s.version=="T2")
        t2_expected=json.loads(t2.manifest.read_text(encoding="utf-8"))["files"]
        for scenario in SCENARIOS:
            for repeat in (1,2,3):
                snap=choose_snapshot(snapshots,scenario);state=incident_metadata(scenario,t2_expected,127+repeat)
                trial_id=f"{strategy}-{scenario}-{repeat}";metadata.append({"trial_id":trial_id,"incident":state})
                result={"trial_id":trial_id,"strategy":strategy,"scenario":scenario,"repeat":repeat,"selected_version":snap.version if snap else None,"snapshot_id":snap.snapshot_id if snap else None,"repository":snap.repository if snap else None,"logical_minute":snap.logical_minute if snap else None,"manifest":str(snap.manifest) if snap else None,"backup_seconds":snap.backup_seconds if snap else None,"source_bytes":snap.source_bytes if snap else None,"incident_minute":INCIDENT_MINUTE,"simulated_unavailable":len(state["simulated_unavailable"]),"simulated_corrupt":len(state["simulated_corrupt"]),"failure":None}
                snapshot_result=None;t2_result=None;timing=None;verify_seconds=None
                if snap:
                    target=testing/trial_id
                    try:
                        timing=restore(snap,target,executable,ROOT,password,credentials)
                        source=PureWindowsPath(source_paths[snap.snapshot_id]);restored=target/source.drive.rstrip(":\\")
                        for part in source.parts[1:]:restored=restored/part
                        expected=json.loads(snap.manifest.read_text(encoding="utf-8"))["files"]
                        started=time.monotonic();snapshot_result=compare(restored,expected);t2_result=compare(restored,t2_expected);verify_seconds=time.monotonic()-started
                    except Exception as exc:result["failure"]=type(exc).__name__+": "+str(exc)
                else:result["failure"]="No eligible snapshot under simulated scenario"
                if snap and timing and snapshot_result is not None:
                    metrics=evaluate(snap,timing["seconds"],verify_seconds,snapshot_result,t2_result,storage[strategy],timing["cpu_percent"],timing["peak_rss_bytes"])
                else:
                    metrics=evaluate(None,None,None,None,None,storage[strategy],None,None)
                result.update(metrics)
                for name in ("correct","missing","extra","wrong","expected"):
                    result["snapshot_"+name]=snapshot_result[name] if snapshot_result else None
                    result["t2_"+name]=t2_result[name] if t2_result else None
                result["recorded_utc"]=datetime.now(timezone.utc).isoformat();rows.append(result)
                write_csv(outdir/"recovery_demo_raw.csv",rows)
                (outdir/"recovery_demo_incidents.json").write_text(json.dumps(metadata,indent=2),encoding="utf-8")
                print(trial_id,"version",result["selected_version"],"success",result["recovery_success"],"failure",result["failure"],flush=True)
    groups=[]
    for strategy in BUCKETS:
        for scenario in SCENARIOS:
            group=[r for r in rows if r["strategy"]==strategy and r["scenario"]==scenario];success=sum(r["recovery_success"] for r in group)
            known=[r["accuracy"] for r in group if r["accuracy"] is not None]
            groups.append({"strategy":strategy,"scenario":scenario,"runs":len(group),"successes":success,"success_rate":success/len(group),"mean_t2_accuracy":sum(known)/len(known) if known else None})
    write_csv(outdir/"recovery_demo_summary.csv",groups)
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig,ax=plt.subplots(figsize=(11,5));ax.bar([g["strategy"]+"/"+g["scenario"] for g in groups],[g["success_rate"] for g in groups]);ax.set_ylabel("Recovery success fraction");ax.tick_params(axis="x",rotation=65);fig.tight_layout();fig.savefig(ROOT/"results/charts/recovery_demo_success.png",dpi=140);plt.close(fig)
    from src.evaluation.demo_analyzer import analyze as analyze_demo
    analyze_demo(outdir/"recovery_demo_raw.csv",outdir/"recovery_demo_metrics.csv",ROOT/"results/charts")
    print("DEMO_COMPLETE",len(rows),"workspace",testing,flush=True)
if __name__=="__main__":main()

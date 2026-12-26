"""Run explicitly against isolated stage-3 test repositories, not production data."""
import csv
import json
import secrets
import sys
import uuid
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"workspace/stage2_dependencies"),str(ROOT)]
from src.storage.minio_client import MinioClient
from src.backup.full_backup import FullBackup
from src.backup.incremental_backup import IncrementalBackup
from src.backup.immutable_backup import ImmutableBackup
from botocore.exceptions import ClientError

def read_env():
    return dict(line.split("=",1) for line in (ROOT/".env").read_text(encoding="utf-8").splitlines() if line and not line.startswith("#"))

def bytes_and_versions(client,bucket,prefix):
    paginator=client.get_paginator("list_object_versions");total=0;versions=0
    for page in paginator.paginate(Bucket=bucket,Prefix=prefix.rstrip("/")+"/"):
        for item in page.get("Versions",[]):total+=item["Size"];versions+=1
    return total,versions

def main():
    env=read_env();access=env["MINIO_ROOT_USER"];secret=env["MINIO_ROOT_PASSWORD"]
    s3=MinioClient("http://127.0.0.1:19000",access,secret).client
    token=uuid.uuid4().hex[:10];prefix="stage3-test-"+token;bucket="lequochuy-dt127-compliance-test-"+token
    work=ROOT/"workspace/testing"/("backup3-"+token);source=work/"source";source.mkdir(parents=True)
    manifests=work/"manifests"; manifests.mkdir()
    for n in range(10):
        (source/f"report_{n}.txt").write_text("".join(f"2025-{(i%12)+1:02}-15 department-{n} request-{i:05} amount-{(i*19+n)%9999:04} reviewed\n" for i in range(300)),encoding="utf-8")
    password=secrets.token_urlsafe(32)
    # A dedicated test password is saved locally so the test repositories remain inspectable.
    with (ROOT/".env").open("a",encoding="utf-8") as f:f.write("DT127_STAGE3_TEST_"+token.upper()+"="+password+"\n")
    exe=ROOT/"tools/restic/restic_0.20.0_windows_amd64.exe";creds=(access,secret);endpoint="http://127.0.0.1:19000"
    if any(x["Name"]==bucket for x in s3.list_buckets().get("Buckets",[])):raise RuntimeError("Test bucket exists")
    s3.create_bucket(Bucket=bucket,ObjectLockEnabledForBucket=True)
    s3.put_object_lock_configuration(Bucket=bucket,ObjectLockConfiguration={"ObjectLockEnabled":"Enabled","Rule":{"DefaultRetention":{"Mode":"COMPLIANCE","Days":1}}})
    conf=s3.get_object_lock_configuration(Bucket=bucket)["ObjectLockConfiguration"]
    if conf.get("Rule",{}).get("DefaultRetention",{}).get("Mode")!="COMPLIANCE":raise RuntimeError("COMPLIANCE missing")
    print("COMPLIANCE_TEST_BUCKET",bucket,"retention_days 1",flush=True)
    test=s3.put_object(Bucket=bucket,Key="lock-probe",Body=b"lock test")
    vid=test.get("VersionId");ret=s3.get_object_retention(Bucket=bucket,Key="lock-probe",VersionId=vid)["Retention"]
    if ret["Mode"]!="COMPLIANCE":raise RuntimeError("Probe lacks COMPLIANCE")
    try:s3.delete_object(Bucket=bucket,Key="lock-probe",VersionId=vid,BypassGovernanceRetention=True)
    except ClientError as e:
        if e.response.get("Error",{}).get("Code") not in ("AccessDenied","MethodNotAllowed","InvalidRequest"):raise
    else:raise RuntimeError("COMPLIANCE probe deletion unexpectedly succeeded")
    if s3.get_object(Bucket=bucket,Key="lock-probe",VersionId=vid)["Body"].read()!=b"lock test":raise RuntimeError("Lock probe read failed")
    print("COMPLIANCE locked version resisted privileged bypass; read PASS",flush=True)
    full=FullBackup(exe,ROOT,endpoint,"lequochuy-dt127-full",prefix,password,creds)
    incremental=IncrementalBackup(exe,ROOT,endpoint,"lequochuy-dt127-incremental",prefix,password,creds)
    immutable=ImmutableBackup(exe,ROOT,endpoint,bucket,prefix,password,creds,lock_client=s3)
    incremental.initialize_repository();immutable.initialize_repository()
    output=[]
    for index,version in enumerate(("T0","T1","T2")):
        if index:
            with (source/f"report_{index}.txt").open("a",encoding="utf-8") as f:f.write(f"2025-12-08 approved normal revision {version}\n")
        for name,manager in (("full",full),("incremental",incremental),("immutable",immutable)):
            manifest=manifests/(name+"-"+version+".json")
            result=manager.backup(source,version,manifest)
            result["strategy"]=name;result["bucket"]=manager.bucket;result["repository_prefix"]=manager.prefix+("/"+version if name=="full" else "")
            result["s3_version_bytes"],result["s3_object_versions"]=bytes_and_versions(s3,manager.bucket,result["repository_prefix"])
            result["restore_verified"]=manager.verify(version,result["snapshot_id"],manifest,work/("r-"+name+"-"+version))
            output.append(result)
            print("BACKUP",name,version,"snapshot",result["snapshot_id"][:12],"added",result["new_stored_bytes"],"s3_versions_bytes",result["s3_version_bytes"],"seconds",round(result["elapsed_seconds"],3),"verified",result["restore_verified"],flush=True)
    objects=list(s3.get_paginator("list_object_versions").paginate(Bucket=bucket,Prefix=prefix+"/"));checked=0
    for page in objects:
        for item in page.get("Versions",[]):
            head=s3.head_object(Bucket=bucket,Key=item["Key"],VersionId=item["VersionId"])
            if head.get("ObjectLockMode")!="COMPLIANCE":raise RuntimeError("Unprotected immutable repository object")
            checked+=1
    if not checked:raise RuntimeError("No immutable objects inspected")
    print("COMPLIANCE repository object versions protected",checked,flush=True)
    dest=ROOT/"results/datasets/backup_strategy_smoke.csv";dest.parent.mkdir(parents=True,exist_ok=True)
    with dest.open("w",encoding="utf-8",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=list(output[0]));writer.writeheader();writer.writerows(output)
    print("RESULT_CSV",dest,flush=True)
    print("TEST_WORKSPACE",work,flush=True)
if __name__=="__main__":main()

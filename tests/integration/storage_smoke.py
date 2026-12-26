"""Run isolated MinIO + Restic smoke tests on the project container only."""
import hashlib
import json
import sys
from pathlib import Path
from uuid import uuid4

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"workspace/stage2_dependencies"),str(ROOT)]
from src.storage.minio_client import MinioClient
from src.storage.restic_client import ResticClient

BUCKETS={"full":"lequochuy-dt127-full","incremental":"lequochuy-dt127-incremental","immutable":"lequochuy-dt127-immutable"}

def main():
    env={}
    for line in (ROOT/".env").read_text(encoding="utf-8").splitlines():
        if line and not line.startswith("#"):
            key,value=line.split("=",1);env[key]=value
    client=MinioClient("http://127.0.0.1:19000",env["MINIO_ROOT_USER"],env["MINIO_ROOT_PASSWORD"])
    existing={item["Name"] for item in client.client.list_buckets().get("Buckets",[])}
    for kind,bucket in BUCKETS.items():
        if bucket not in existing:client.create_bucket(bucket,immutable=kind=="immutable")
        print("BUCKET",kind,json.dumps(client.inspect_bucket(bucket,immutable=kind=="immutable"),default=str),flush=True)
    result=client.test_object_lock(BUCKETS["immutable"],"test/object-lock-"+uuid4().hex)
    print("OBJECT_LOCK",json.dumps(result,default=str),flush=True)
    restic=ResticClient(ROOT/"tools/restic/restic_0.20.0_windows_amd64.exe",ROOT)
    test=ROOT/"workspace/testing/minio_smoke";source=test/"source";source.mkdir(parents=True,exist_ok=True)
    path=source/"sample.txt"
    if path.exists():raise FileExistsError(path)
    path.write_text("DT127 isolated backup and restore test\n",encoding="utf-8")
    expected=hashlib.sha256(path.read_bytes()).hexdigest()
    aws={"AWS_ACCESS_KEY_ID":env["MINIO_ROOT_USER"],"AWS_SECRET_ACCESS_KEY":env["MINIO_ROOT_PASSWORD"]}
    for kind,bucket in BUCKETS.items():
        repo="s3:http://127.0.0.1:19000/"+bucket+"/restic"
        password=env["DT127_RESTIC_"+kind.upper()+"_PASSWORD"]
        restic.run(["init"],repo,password,aws)
        restic.run(["backup",source],repo,password,aws)
        snapshots=json.loads(restic.run(["snapshots","--json"],repo,password,aws))
        if not snapshots:raise ValueError("Snapshot missing")
        restic.run(["check"],repo,password,aws)
        target=test/("restore_"+kind)
        restic.run(["restore","latest","--target",target],repo,password,aws)
        restored=list(target.rglob("sample.txt"))
        if len(restored)!=1 or hashlib.sha256(restored[0].read_bytes()).hexdigest()!=expected:raise ValueError("Restore checksum mismatch")
        print("RESTIC",kind,"snapshot",snapshots[-1]["short_id"],"sha256",expected,"PASS",flush=True)
if __name__=="__main__":main()

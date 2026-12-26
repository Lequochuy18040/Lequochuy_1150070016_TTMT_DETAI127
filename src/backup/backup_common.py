"""Shared manifest, backup and restore verification for DT127 strategies."""
import hashlib
import json
import time
from pathlib import Path
from src.core.checksum_manager import checksum
from src.storage.restic_client import ResticClient

VERSIONS=("T0","T1","T2")

def manifest_directory(source: Path):
    source=Path(source).resolve()
    if not source.is_dir():raise ValueError("Source directory not found")
    result={}
    for p in sorted(source.rglob("*")):
        if p.is_symlink():raise ValueError("Symbolic links are not supported")
        if p.is_file():result[p.relative_to(source).as_posix()]=checksum(p)
    if not result:raise ValueError("Empty source directory")
    return result

class BackupBase:
    def __init__(self,executable,root,endpoint,bucket,prefix,password,credentials):
        if not prefix or prefix.startswith("/") or ".." in prefix.split("/"):raise ValueError("Invalid repository prefix")
        self.root=Path(root).resolve();self.client=ResticClient(executable,self.root)
        self.endpoint=endpoint.rstrip("/");self.bucket=bucket;self.prefix=prefix.strip("/");self.password=password
        self.environment={"AWS_ACCESS_KEY_ID":credentials[0],"AWS_SECRET_ACCESS_KEY":credentials[1]}
    def repo(self,suffix=""):
        return "s3:"+self.endpoint+"/"+self.bucket+"/"+self.prefix+("/"+suffix if suffix else "")
    def execute(self,repo,args):return self.client.run(args,repo,self.password,self.environment)
    def initialize(self,repo):self.execute(repo,["init"])
    def snapshot(self,repo,source,version,manifest_path):
        if version not in VERSIONS:raise ValueError("Invalid version")
        before=manifest_directory(source);manifest_path=Path(manifest_path)
        if manifest_path.exists():raise FileExistsError(manifest_path)
        manifest_path.parent.mkdir(parents=True,exist_ok=True)
        manifest_path.write_text(json.dumps({"version":version,"files":before},indent=2),encoding="utf-8")
        start=time.monotonic();output=self.execute(repo,["backup","--json","--tag",version,str(Path(source).resolve())]);elapsed=time.monotonic()-start
        summary=next((json.loads(line) for line in output.splitlines() if json.loads(line).get("message_type")=="summary"),None)
        if not summary or not summary.get("snapshot_id"):raise RuntimeError("Missing backup summary")
        if manifest_directory(source)!=before:raise RuntimeError("Source changed during backup")
        return {"version":version,"snapshot_id":summary["snapshot_id"],"elapsed_seconds":elapsed,"new_stored_bytes":summary["data_added_packed"],"source_bytes":summary["total_bytes_processed"]}
    def check(self,repo):self.execute(repo,["check","--read-data"])
    def restore_and_verify(self,repo,snapshot_id,manifest_path,target):
        target=Path(target)
        if target.exists():raise FileExistsError(target)
        expected=json.loads(Path(manifest_path).read_text(encoding="utf-8"))["files"]
        self.execute(repo,["restore",snapshot_id,"--target",str(target)])
        # Restic restores absolute source paths below the target on Windows.
        for name,digest in expected.items():
            matches=[p for p in target.rglob(Path(name).name) if p.is_file() and p.as_posix().endswith("/"+name)]
            if len(matches)!=1 or checksum(matches[0])!=digest:raise ValueError(f"Restore verification failed: {name}")
        actual=[p for p in target.rglob("*") if p.is_file()]
        if len(actual)!=len(expected):raise ValueError("Unexpected restored file count")
        return True

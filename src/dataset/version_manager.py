"""Create T1/T2 by changing about 10% of files without copying T0."""
import csv
import hashlib
import math
import random
from pathlib import Path
from src.core.checksum_manager import checksum
from src.dataset.file_generator import create_file
from src.dataset.manifest_manager import FIELDS, read_manifest

def create_version(root: Path,dataset: str,version: str,seed: int=127):
    if version not in ("T1","T2"):raise ValueError("Expected T1 or T2")
    root=Path(root); manifests=root/"data/manifests"/dataset;previous="T0" if version=="T1" else "T1"
    rows=read_manifest(manifests/(previous+".csv")); target=manifests/(version+".csv");directory=manifests/version
    if target.exists() or directory.exists():raise FileExistsError("Version already exists or is incomplete")
    selected=set(random.Random(seed+(1 if version=="T1" else 2)).sample(range(len(rows)),math.ceil(len(rows)*0.1)))
    directory.mkdir(parents=True);history=[]
    for index,row in enumerate(rows):
        previous_hash=row["sha256"]
        if index in selected:
            name=row["file_name"]
            if Path(name).name!=name:raise ValueError("Invalid file name")
            path=directory/name
            file_seed=int.from_bytes(hashlib.sha256(f"{seed}:{dataset}:{version}:{name}".encode()).digest()[:8],"big")
            create_file(path,file_seed,100)
            row["size_bytes"]=str(path.stat().st_size);row["sha256"]=checksum(path)
            history.append({"file_name":name,"before_sha256":previous_hash,"after_sha256":row["sha256"]})
        row["version"]=version;row["logical_timestamp"]=f"{version}:{row['file_id']}"
    with (directory/"history.csv").open("w",encoding="utf-8",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=["file_name","before_sha256","after_sha256"]);writer.writeheader();writer.writerows(history)
    with target.open("w",encoding="utf-8",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=FIELDS);writer.writeheader();writer.writerows(rows)
    return target

def resolve_file(root: Path,dataset: str,version: str,name: str):
    if version not in ("T0","T1","T2") or Path(name).name!=name:raise ValueError("Invalid version or file name")
    root=Path(root);manifests=root/"data/manifests"/dataset
    rows=read_manifest(manifests/(version+".csv"));matches=[r for r in rows if r["file_name"]==name]
    if len(matches)!=1:raise ValueError("File is absent or duplicated")
    candidates=([manifests/"T2"/name] if version=="T2" else [])+([manifests/"T1"/name] if version in ("T1","T2") else [])+[root/"data/original"/dataset/name]
    path=next((p for p in candidates if p.is_file()),None)
    if path is None or checksum(path)!=matches[0]["sha256"]:raise ValueError("Version checksum mismatch")
    return path

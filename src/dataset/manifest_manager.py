"""Write and read checksummed manifests."""
import csv
from pathlib import Path
from src.core.checksum_manager import checksum

FIELDS=["dataset_id","file_id","file_name","relative_path","extension","size_bytes","sha256","version","logical_timestamp"]

def write_manifest(directory: Path, target: Path, dataset_id: str):
    directory=Path(directory); target=Path(target);target.parent.mkdir(parents=True,exist_ok=True)
    temporary=target.with_suffix(".tmp")
    files=sorted(directory.iterdir(),key=lambda p:int(p.stem.split("_")[1]))
    with temporary.open("w",encoding="utf-8",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=FIELDS);writer.writeheader()
        for path in files:
            ident=int(path.stem.split("_")[1]);writer.writerow({"dataset_id":dataset_id,"file_id":ident,"file_name":path.name,"relative_path":path.name,"extension":path.suffix[1:],"size_bytes":path.stat().st_size,"sha256":checksum(path),"version":"T0","logical_timestamp":f"T0:{ident}"})
    temporary.replace(target)

def read_manifest(path: Path):
    with Path(path).open(encoding="utf-8",newline="") as f:
        reader=csv.DictReader(f)
        if reader.fieldnames!=FIELDS: raise ValueError("Invalid manifest")
        return list(reader)

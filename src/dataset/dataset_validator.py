"""Validate actual files and their T0 manifest."""
import csv
import json
import zipfile
from collections import Counter
from pathlib import Path
from PIL import Image
from src.core.checksum_manager import checksum
from src.dataset.dataset_generator import distribution
from src.dataset.manifest_manager import read_manifest

def check_format(path: Path):
    if path.stat().st_size<1:raise ValueError("Empty file")
    kind=path.suffix.lower()[1:]
    if kind in ("txt","log"):
        with path.open(encoding="utf-8") as f:
            if not f.readline().strip():raise ValueError("Empty text")
    elif kind=="csv":
        with path.open(encoding="utf-8",newline="") as f:
            reader=csv.reader(f);next(reader);next(reader)
    elif kind=="json":
        with path.open(encoding="utf-8") as f:
            if not json.load(f):raise ValueError("Empty JSON")
    elif kind in ("docx","xlsx"):
        with zipfile.ZipFile(path) as z:
            if ("word/document.xml" if kind=="docx" else "xl/workbook.xml") not in z.namelist() or z.testzip():raise ValueError("Invalid office archive")
    elif kind=="pdf":
        with path.open("rb") as f:
            if f.read(5)!=b"%PDF-":raise ValueError("Invalid PDF")
            f.seek(-min(path.stat().st_size,1024),2)
            if b"%%EOF" not in f.read():raise ValueError("Missing PDF end marker")
    elif kind in ("jpg","png"):
        with Image.open(path) as image:
            if image.format!=("JPEG" if kind=="jpg" else "PNG"):raise ValueError("Wrong image type")
            image.verify()
    else:raise ValueError("Unknown format")

def validate(root: Path, config: dict, dataset: str):
    directory=Path(root)/"data/original"/dataset; rows=read_manifest(Path(root)/"data/manifests"/dataset/"T0.csv")
    spec=config["datasets"][dataset]; errors=[]; names=set(); ids=set(); formats=Counter(); total=0
    for row in rows:
        try:
            name=row["file_name"]; ident=int(row["file_id"]);ext=row["extension"]
            if name in names or Path(name).name!=name or name!=f"tep_{ident}.{ext}" or row["relative_path"]!=name or row["dataset_id"]!=dataset or row["version"]!="T0":raise ValueError("Invalid metadata")
            names.add(name);ids.add(ident);path=directory/name;size=path.stat().st_size;formats[ext]+=1;total+=size
            if size!=int(row["size_bytes"]) or checksum(path)!=row["sha256"]:raise ValueError("Checksum or size mismatch")
            check_format(path)
        except (ValueError,OSError,KeyError,StopIteration,zipfile.BadZipFile) as exc: errors.append(f"{row.get('file_name','?')}: {exc}")
    actual={p.name for p in directory.iterdir()}
    if actual!=names or len(rows)!=spec["count"]:errors.append("File count or manifest mismatch")
    if ids!=set(range(1,spec["count"]+1)):errors.append("File numbering mismatch")
    if dict(formats)!={key:value for key,value in distribution(spec["count"],config["formats"]).items() if value}:errors.append("Format distribution mismatch")
    if abs(total-spec["bytes"])/spec["bytes"]>config["tolerance"]:errors.append("Size outside tolerance")
    return {"dataset":dataset,"files":len(actual),"bytes":total,"valid":not errors,"errors":errors}

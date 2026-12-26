"""Generate deterministic datasets with a durable per-file journal."""
import csv
import hashlib
import json
import math
import os
import random
import shutil
import time
from pathlib import Path
from src.core.checksum_manager import checksum
from src.core.environment_manager import require_space
from src.dataset.file_generator import create_file
from src.dataset.manifest_manager import write_manifest

RATES={"txt":56,"csv":54,"json":130,"docx":18,"xlsx":35,"pdf":35,"jpg":35,"png":14,"log":56}
SYSTEM_MIN_FREE_BYTES=10_000_000_000
PROJECT_MIN_FREE_BYTES=1_000_000_000

def check_disk_safety(root, system_path):
    system_free=shutil.disk_usage(system_path).free
    project_free=shutil.disk_usage(root).free
    if system_free < SYSTEM_MIN_FREE_BYTES:
        raise OSError(f"System disk below safety minimum: {system_free} < {SYSTEM_MIN_FREE_BYTES}")
    if project_free < PROJECT_MIN_FREE_BYTES:
        raise OSError(f"Project disk below safety minimum: {project_free} < {PROJECT_MIN_FREE_BYTES}")
    return system_free,project_free

def distribution(count,formats):
    amounts={key:math.floor(count*value) for key,value in formats.items()}
    remaining=count-sum(amounts.values())
    for key in sorted(formats,key=lambda key:(-(count*formats[key]-amounts[key]),key))[:remaining]: amounts[key]+=1
    return amounts

def generate_dataset(root: Path, config: dict, dataset: str, logger):
    root=Path(root);spec=config["datasets"][dataset];count=spec["count"];goal=spec["bytes"]
    directory=root/"data/original"/dataset;directory.mkdir(parents=True,exist_ok=True)
    manifest=root/"data/manifests"/dataset;manifest.mkdir(parents=True,exist_ok=True)
    identity=hashlib.sha256(json.dumps({"config":config,"dataset":dataset},sort_keys=True).encode()).hexdigest()
    identity_path=manifest/"generation_config.json"
    if identity_path.exists():
        if json.loads(identity_path.read_text(encoding="utf-8"))["fingerprint"]!=identity:raise ValueError("Generation settings changed")
    else:
        if any(directory.iterdir()):raise ValueError("Unexpected files without generation metadata")
        identity_path.write_text(json.dumps({"fingerprint":identity,"dataset":dataset},indent=2),encoding="utf-8")
    formats=distribution(count,config["formats"]);extensions=[extension for extension,n in formats.items() for _ in range(n)]
    random.Random(config["seed"]).shuffle(extensions)
    expected={f"tep_{i}.{ext}" for i,ext in enumerate(extensions,1)}
    journal=manifest/"generation_journal.csv";saved={}
    if journal.exists():
        with journal.open(encoding="utf-8",newline="") as f:
            for row in csv.DictReader(f):
                if row["name"] in saved:raise ValueError("Duplicate journal entry")
                saved[row["name"]]=row
    if set(saved)-expected:raise ValueError("Unexpected journal entry")
    for name,row in saved.items():
        path=directory/name;temporary=directory/(".partial_"+name[4:])
        if not path.exists() and temporary.exists():
            if checksum(temporary)!=row["sha256"]:raise ValueError(f"Corrupt temporary: {name}")
            temporary.replace(path)
        if not path.is_file() or path.stat().st_size!=int(row["bytes"]) or checksum(path)!=row["sha256"]:raise ValueError(f"File verification failed: {name}")
    for partial in directory.glob(".partial_*"):
        name="tep_"+partial.name[len(".partial_"):]
        if name not in saved:
            partial.unlink()
    extras={p.name for p in directory.iterdir()}-expected
    if extras:raise ValueError(f"Unexpected files need inspection: {sorted(extras)[:3]}")
    total=sum(int(row["bytes"]) for row in saved.values());require_space(root,max(0,goal-total)+PROJECT_MIN_FREE_BYTES)
    system_path=Path.home().anchor
    start=time.monotonic(); initial_system_free,_=check_disk_safety(root,system_path);last_warning=0
    with journal.open("a",encoding="utf-8",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=["name","bytes","sha256"])
        if f.tell()==0:writer.writeheader();f.flush()
        for i,extension in enumerate(extensions,1):
            name=f"tep_{i}.{extension}"
            if name in saved:continue
            path=directory/name
            if path.exists():raise FileExistsError(path)
            desired=max(1000,(goal-total)//(count-len(saved)))
            rows=max(1,min(20000,desired//RATES[extension]))
            temporary=directory/(".partial_"+name[4:])
            if temporary.exists():raise FileExistsError(temporary)
            create_file(temporary,config["seed"]*1000000+i,rows)
            size=temporary.stat().st_size;digest=checksum(temporary)
            writer.writerow({"name":name,"bytes":size,"sha256":digest});f.flush();os.fsync(f.fileno())
            temporary.replace(path);saved[name]={"bytes":size};total+=size
            if i%50==0 or i==count:
                system_free,_=check_disk_safety(root,system_path)
                drop=initial_system_free-system_free
                if drop>=last_warning+500_000_000:
                    logger.warning("System disk free space decreased by %s bytes; current free %s bytes",drop,system_free)
                    last_warning=drop
            if i%max(1,count//100)==0 or i==count:
                logger.info("%s %s/%s %s bytes %.1f seconds",dataset,len(saved),count,total,time.monotonic()-start)
    write_manifest(directory,manifest/"T0.csv",dataset)
    if abs(total-goal)/goal>config["tolerance"]:raise ValueError(f"Dataset size outside tolerance: {total}/{goal}")
    return total

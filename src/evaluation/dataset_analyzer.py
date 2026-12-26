"""Create CSV summaries from validated manifests."""
import csv
from collections import Counter,defaultdict
from pathlib import Path
from src.dataset.manifest_manager import read_manifest

def _write(path,fields,rows):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("w",encoding="utf-8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)

def analyze(root,config,results):
    root=Path(root);out=root/"results/datasets"; summaries=[];types=[];sizes=[];duplicates=[]
    for dataset in config["datasets"]:
        rows=read_manifest(root/"data/manifests"/dataset/"T0.csv");group=Counter();counts=Counter();bins=Counter();hashes=Counter()
        for row in rows:
            size=int(row["size_bytes"]);ext=row["extension"];group[ext]+=size;counts[ext]+=1;hashes[row["sha256"]]+=1
            bins["<10k" if size<10000 else "10k-100k" if size<100000 else "100k-1M" if size<1000000 else ">=1M"]+=1
        summaries.append(dict(dataset=dataset,files=len(rows),bytes=sum(group.values())))
        types.extend(dict(dataset=dataset,format=ext,files=counts[ext],bytes=group[ext]) for ext in sorted(counts))
        sizes.extend(dict(dataset=dataset,range=key,files=value) for key,value in sorted(bins.items()))
        duplicates.append(dict(dataset=dataset,duplicate_groups=sum(n>1 for n in hashes.values()),duplicate_files=sum(n-1 for n in hashes.values() if n>1)))
    _write(out/"dataset_summary.csv",["dataset","files","bytes"],summaries)
    _write(out/"file_type_distribution.csv",["dataset","format","files","bytes"],types)
    _write(out/"file_size_distribution.csv",["dataset","range","files"],sizes)
    _write(out/"duplicate_analysis.csv",["dataset","duplicate_groups","duplicate_files"],duplicates)
    _write(out/"validation_results.csv",["dataset","files","bytes","valid","errors"],[dict(r,errors="; ".join(r["errors"])) for r in results])
    return summaries,types,sizes

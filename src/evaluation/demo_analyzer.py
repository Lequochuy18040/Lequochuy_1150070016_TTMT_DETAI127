"""Summarize measured recovery trials without substituting zero for missing data."""
import csv
from collections import defaultdict
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

def analyze(raw: Path, out: Path, charts: Path):
    with Path(raw).open(encoding="utf-8",newline="") as f: rows=list(csv.DictReader(f))
    if not rows:raise ValueError("No demo observations")
    groups=defaultdict(list)
    for row in rows:groups[(row["strategy"],row["scenario"])].append(row)
    def mean(group,key):
        values=[float(row[key]) for row in group if row.get(key) not in ("",None)]
        return sum(values)/len(values) if values else None
    result=[]
    for (strategy,scenario),group in sorted(groups.items()):
        successes=sum(row["recovery_success"]=="True" for row in group)
        result.append({"strategy":strategy,"scenario":scenario,"runs":len(group),"successes":successes,"success_rate":successes/len(group),"mean_rpo_minutes":mean(group,"rpo_minutes"),"mean_restore_seconds":mean(group,"restore_seconds"),"mean_verification_seconds":mean(group,"verification_seconds"),"mean_t2_accuracy":mean(group,"accuracy"),"mean_cpu_percent":mean(group,"cpu_percent"),"mean_peak_rss_bytes":mean(group,"peak_rss_bytes"),"storage_bytes":mean(group,"storage_bytes")})
    out=Path(out);out.parent.mkdir(parents=True,exist_ok=True)
    with out.open("w",encoding="utf-8",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=list(result[0]));writer.writeheader();writer.writerows(result)
    charts=Path(charts);charts.mkdir(parents=True,exist_ok=True)
    for key,label,name in (("mean_rpo_minutes","Logical rollback (minutes)","recovery_demo_rpo.png"),("mean_t2_accuracy","T2 accurate file fraction","recovery_demo_t2_accuracy.png")):
        fig,ax=plt.subplots(figsize=(11,5));labels=[r["strategy"]+"/"+r["scenario"] for r in result]
        values=[r[key] if r[key] is not None else float("nan") for r in result]
        ax.bar(labels,values);ax.set_ylabel(label);ax.tick_params(axis="x",rotation=65);fig.tight_layout();fig.savefig(charts/name,dpi=140);plt.close(fig)
    return result

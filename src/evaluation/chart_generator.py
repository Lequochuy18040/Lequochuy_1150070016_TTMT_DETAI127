"""Plot measurements derived from verified manifests."""
from pathlib import Path
from collections import Counter
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

def create_charts(root,summaries,types,sizes):
    path=Path(root)/"results/charts";path.mkdir(parents=True,exist_ok=True)
    plots=[([r["dataset"] for r in summaries],[r["bytes"]/1e9 for r in summaries],"GB","dataset_size_comparison.png")]
    for rows,key,name in ((types,"format","file_type_distribution.png"),(sizes,"range","file_size_distribution.png")):
        counts=Counter()
        for row in rows:counts[row[key]]+=row["files"]
        plots.append((list(counts),list(counts.values()),"Files",name))
    for labels,values,ylabel,name in plots:
        fig,ax=plt.subplots(figsize=(9,5));ax.bar(labels,values);ax.set_ylabel(ylabel);fig.tight_layout();fig.savefig(path/name,dpi=140);plt.close(fig)

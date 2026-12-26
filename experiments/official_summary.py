"""Summarize durable official observations and report matrix completeness."""
import csv, itertools, math, statistics
from collections import defaultdict
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.font_manager import FontProperties
from matplotlib.patches import Patch
FONT = FontProperties(fname='C:/Windows/Fonts/times.ttf').get_name()
plt.rcParams['font.family'] = FONT

ROOT=Path(__file__).resolve().parents[1]
DATASETS=('dataset_01','dataset_02','dataset_03')
STRATEGIES=('full','incremental','immutable')
SCENARIOS=('S0','S1','S2','S3','S4')
METRICS=('rpo_minutes','restore_seconds','verification_seconds','storage_bytes','accuracy','cpu_percent','peak_rss_bytes')

def summarize(source, output, charts):
    with Path(source).open(encoding='utf-8',newline='') as f: rows=list(csv.DictReader(f))
    expected={f'{d}-{s}-{c}-{r}' for d,s,c,r in itertools.product(DATASETS,STRATEGIES,SCENARIOS,(1,2,3))}
    ids=[r['trial_id'] for r in rows]; duplicate=len(ids)-len(set(ids)); unexpected=set(ids)-expected; missing=expected-set(ids)
    valid=[r for r in rows if r.get('retention_status')=='valid']
    groups=defaultdict(list)
    for r in valid: groups[(r['dataset'],r['strategy'],r['scenario'])].append(r)
    output=Path(output);output.mkdir(parents=True,exist_ok=True);charts=Path(charts);charts.mkdir(parents=True,exist_ok=True)
    result=[]
    for key,group in sorted(groups.items()):
        row=dict(zip(('dataset','strategy','scenario'),key));row['runs']=len(group);row['successes']=sum(x['recovery_success']=='True' for x in group);row['success_rate']=row['successes']/len(group)
        for metric in METRICS:
            values=[float(x[metric]) for x in group if x.get(metric) not in ('',None) and math.isfinite(float(x[metric]))]
            row[metric+'_n']=len(values)
            for stat,value in (('mean',statistics.mean(values) if values else None),('std',statistics.stdev(values) if len(values)>1 else None),('min',min(values) if values else None),('max',max(values) if values else None)):
                row[metric+'_'+stat]=value
        integrity=[int(x['snapshot_correct'])/int(x['snapshot_expected']) for x in group if x.get('snapshot_correct') and x.get('snapshot_expected') and int(x['snapshot_expected']) > 0]
        row['snapshot_integrity_n']=len(integrity)
        for stat,value in (('mean',statistics.mean(integrity) if integrity else None),('std',statistics.stdev(integrity) if len(integrity)>1 else None),('min',min(integrity) if integrity else None),('max',max(integrity) if integrity else None)):
            row['snapshot_integrity_'+stat]=value
        result.append(row)
    for row in result:
        baseline=next((x['storage_bytes_mean'] for x in result if x['dataset']==row['dataset'] and x['scenario']==row['scenario'] and x['strategy']=='full'),None)
        row['storage_saving_vs_full']=(1-row['storage_bytes_mean']/baseline) if baseline and row['storage_bytes_mean'] is not None else None
    if result:
        with (output/'summary_by_dataset_strategy_scenario.csv').open('w',encoding='utf-8',newline='') as f:
            w=csv.DictWriter(f,fieldnames=list(result[0]));w.writeheader();w.writerows(result)
        for metric,label in (('restore_seconds_mean','Thời gian phục hồi (giây)'),('verification_seconds_mean','Thời gian kiểm chứng (giây)'),('rpo_minutes_mean','RPO logic (phút)'),('storage_bytes_mean','Dung lượng object (byte)'),('storage_saving_vs_full','Tỷ lệ tiết kiệm so với Full'),('accuracy_mean','Tỷ lệ tệp đúng với T2'),('snapshot_integrity_mean','Tỷ lệ tệp đúng snapshot'),('success_rate','Tỷ lệ phục hồi thành công'),('cpu_percent_mean','CPU trung bình (%)'),('peak_rss_bytes_mean','RAM đỉnh RSS (byte)')):
            fig,ax=plt.subplots(figsize=(23,8));values=[x[metric] if x[metric] is not None else float('nan') for x in result]
            colors={'full':'#375a7f','incremental':'#db8b22','immutable':'#399265'}
            bars=ax.bar(range(len(result)),values,color=[colors[x['strategy']] for x in result]);ax.bar_label(bars,labels=[f'{v:.3g}' if math.isfinite(v) else 'KXĐ' for v in values],rotation=90,fontsize=6,padding=2)
            ax.set_xticks(range(len(result)),[f"{x['dataset'][-2:]}/{x['strategy']}/{x['scenario']}" for x in result],rotation=90,fontsize=7);ax.set_ylabel(label);ax.set_xlabel('Dataset / chiến lược / kịch bản');ax.set_title(label+' theo từng nhóm thực nghiệm');ax.legend(handles=[Patch(color=colors[s],label=s.capitalize()) for s in STRATEGIES],title='Chiến lược');ax.margins(y=.18);fig.tight_layout();fig.savefig(charts/(metric+'.png'),dpi=140);plt.close(fig)
    consistent=all(r['trial_id']==f"{r['dataset']}-{r['strategy']}-{r['scenario']}-{r['repeat']}" for r in rows)
    complete=len(rows)==135 and not duplicate and not missing and not unexpected and len(valid)==135 and consistent
    with (output/'acceptance.txt').open('w',encoding='utf-8') as f:
        f.write(f'Official matrix complete: {complete}\nRows: {len(rows)}/135\nDuplicate IDs: {duplicate}\nMissing IDs: {len(missing)}\nUnexpected IDs: {len(unexpected)}\nValid retention rows: {len(valid)}\n')
        f.write(f'Trial IDs match row dimensions: {consistent}\n')
        f.write('Incidents are metadata simulations. Restore and SHA-256 checks are real. Backup snapshots are shared between repeated restore trials.\n')
        f.write('Undefined metrics are omitted; standard deviation requires at least two observations.\n')
    return complete

if __name__=='__main__':
    ok=summarize(ROOT/'results/datasets/official/raw.csv',ROOT/'results/datasets/official',ROOT/'results/charts/official/summary')
    if ok:
        from rto_sensitivity import export
        with (ROOT/'results/datasets/official/raw.csv').open(encoding='utf-8',newline='') as f: rows=list(csv.DictReader(f))
        export(rows,ROOT/'results/datasets/official/rto_sensitivity_hypothetical.csv',ROOT/'results/charts/official/summary/rto_sensitivity_hypothetical.png')
    print('COMPLETE' if ok else 'INCOMPLETE',flush=True)

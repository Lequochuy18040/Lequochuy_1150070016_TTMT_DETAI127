"""Post-experiment sensitivity to hypothetical recovery-time thresholds."""
import csv, itertools
from collections import defaultdict
from pathlib import Path

DATASETS=('dataset_01','dataset_02','dataset_03')
STRATEGIES=('full','incremental','immutable')
SCENARIOS=('S0','S1','S2','S3','S4')
THRESHOLDS=(60,180,300)

def calculate(rows):
    expected={f'{d}-{s}-{c}-{n}' for d,s,c,n in itertools.product(DATASETS,STRATEGIES,SCENARIOS,(1,2,3))}
    ids=[r['trial_id'] for r in rows]
    if len(ids)!=135 or len(set(ids))!=135 or set(ids)!=expected:
        raise ValueError('A complete, unique official 135-trial matrix is required')
    if any(r.get('retention_status')!='valid' for r in rows): raise ValueError('Invalid retention in trial results')
    groups=defaultdict(list)
    for row in rows: groups[(row['dataset'],row['strategy'],row['scenario'])].append(row)
    out=[]
    for (dataset,strategy,scenario),group in sorted(groups.items()):
        for mode in ('restore','restore_plus_verify'):
            for threshold in THRESHOLDS:
                count=0;unknown=0
                for row in group:
                    if row.get('recovery_success')!='True': continue
                    restore=row.get('restore_seconds');verify=row.get('verification_seconds')
                    if not restore or (mode=='restore_plus_verify' and not verify): unknown+=1;continue
                    seconds=float(restore)+(float(verify) if mode=='restore_plus_verify' else 0)
                    if seconds<=threshold:count+=1
                out.append({'dataset':dataset,'strategy':strategy,'scenario':scenario,'mode':mode,'threshold_seconds':threshold,'trials':len(group),'met':count,'unknown':unknown,'not_met':len(group)-count-unknown,'rate_all_trials':count/len(group) if not unknown else None,'rate_lower_bound':count/len(group),'rate_upper_bound':(count+unknown)/len(group)})
    return out

def export(rows,csv_path,chart_path):
    values=calculate(rows);csv_path=Path(csv_path);chart_path=Path(chart_path)
    csv_path.parent.mkdir(parents=True,exist_ok=True);chart_path.parent.mkdir(parents=True,exist_ok=True)
    with csv_path.open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(values[0]));w.writeheader();w.writerows(values)
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.font_manager import FontProperties
    plt.rcParams['font.family'] = FontProperties(fname='C:/Windows/Fonts/times.ttf').get_name()
    fig,axes=plt.subplots(3,2,figsize=(17,12),sharey=True)
    for ax,(dataset,mode) in zip(axes.flat,itertools.product(DATASETS,('restore','restore_plus_verify'))):
        combos=list(itertools.product(STRATEGIES,SCENARIOS)); x=range(len(combos))
        for offset,threshold in zip((-.25,0,.25),THRESHOLDS):
            subset=[next(r for r in values if r['dataset']==dataset and r['mode']==mode and r['strategy']==s and r['scenario']==c and r['threshold_seconds']==threshold) for s,c in combos]
            bars=ax.bar([i+offset for i in x],[r['rate_all_trials'] if r['rate_all_trials'] is not None else float('nan') for r in subset],width=.25,label=f'{threshold} giây')
            ax.bar_label(bars,fmt='%.2f',fontsize=5,rotation=90,padding=1)
        ax.set_title(dataset+' – '+('Phục hồi' if mode=='restore' else 'Phục hồi + kiểm chứng'));ax.set_xticks(list(x),[s+'/'+c for s,c in combos],rotation=65,fontsize=7);ax.set_ylim(0,1.2);ax.set_ylabel('Tỷ lệ đáp ứng');ax.set_xlabel('Chiến lược / kịch bản');ax.legend(title='Ngưỡng giả định')
    fig.suptitle('Độ nhạy sau thực nghiệm: ngưỡng giả định, không phải RTO mục tiêu');fig.tight_layout();fig.savefig(chart_path,dpi=150);plt.close(fig)
    return values

import itertools
import sys
from pathlib import Path
import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'experiments'))
from rto_sensitivity import calculate, DATASETS, STRATEGIES, SCENARIOS

def sample():
    return [dict(trial_id=f'{d}-{s}-{c}-{n}',dataset=d,strategy=s,scenario=c,retention_status='valid',recovery_success='True',restore_seconds='60',verification_seconds='5') for d,s,c,n in itertools.product(DATASETS,STRATEGIES,SCENARIOS,(1,2,3))]

def test_failed_recovery_is_not_met_and_verify_has_distinct_threshold():
    rows=sample();rows[0].update(recovery_success='False',restore_seconds='',verification_seconds='')
    result=calculate(rows)
    a=next(x for x in result if x['dataset']=='dataset_01' and x['strategy']=='full' and x['scenario']=='S0' and x['mode']=='restore' and x['threshold_seconds']==60)
    b=next(x for x in result if x['dataset']=='dataset_01' and x['strategy']=='full' and x['scenario']=='S0' and x['mode']=='restore_plus_verify' and x['threshold_seconds']==60)
    assert (a['met'],a['not_met'],a['rate_all_trials'])==(2,1,2/3)
    assert (b['met'],b['not_met'])==(0,3)

def test_missing_timing_is_unknown_and_incomplete_matrix_rejected():
    rows=sample();rows[0]['restore_seconds']=''
    result=calculate(rows)
    a=next(x for x in result if x['dataset']=='dataset_01' and x['strategy']=='full' and x['scenario']=='S0' and x['mode']=='restore' and x['threshold_seconds']==60)
    assert a['unknown']==1 and a['rate_all_trials'] is None
    with pytest.raises(ValueError):calculate(rows[:-1])

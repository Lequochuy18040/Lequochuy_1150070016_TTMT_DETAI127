"""Isolated live MinIO fixture; uses an existing one-day test-only COMPLIANCE bucket."""
import csv,json,os,shutil,sys,time,uuid
from pathlib import Path
PROJECT=Path(__file__).resolve().parents[2]
ROOT=PROJECT.parent
sys.path[:0]=[str(PROJECT/'workspace/stage2_dependencies'),str(PROJECT/'experiments'),str(PROJECT)]
import yaml
import official_backup as backup
import official_preflight as preflight
import official_experiment as experiment
from src.dataset.dataset_generator import distribution
from src.dataset.file_generator import create_file
from src.dataset.manifest_manager import write_manifest

def main():
 token=uuid.uuid4().hex[:8];fixture=ROOT/('fixture_'+token);fixture.mkdir()
 prefix='stage10-fixture-'+token+'/'
 buckets={'full':'lequochuy-dt127-full','incremental':'lequochuy-dt127-incremental','immutable':'lequochuy-dt127-compliance-test-248c61bce4'}
 for d in ('configs','data/manifests','workspace/testing','workspace/temporary','workspace/cache/restic','tools/restic','results/charts','results/datasets'):(fixture/d).mkdir(parents=True,exist_ok=True)
 source_env=dict(x.split('=',1) for x in (PROJECT/'.env').read_text(encoding='utf-8').splitlines() if x and not x.startswith('#') and '=' in x)
 (fixture/'.env').write_text('MINIO_ROOT_USER='+source_env['MINIO_ROOT_USER']+'\nMINIO_ROOT_PASSWORD='+source_env['MINIO_ROOT_PASSWORD']+'\n',encoding='utf-8')
 os.environ['DT127_OFFICIAL_RESTIC_PASSWORD']=source_env['DT127_STAGE3_TEST_248C61BCE4']
 for k,v in {'TEMP':'workspace/temporary','TMP':'workspace/temporary','PYTHONPYCACHEPREFIX':'workspace/cache/python','MPLCONFIGDIR':'workspace/cache/matplotlib'}.items():os.environ[k]=str(fixture/v)
 shutil.copy2(PROJECT/'tools/restic/restic_0.20.0_windows_amd64.exe',fixture/'tools/restic/restic_0.20.0_windows_amd64.exe')
 cfg=yaml.safe_load((PROJECT/'configs/dataset_config.yaml').read_text(encoding='utf-8'));cfg['datasets']={}
 types=distribution(10,cfg['formats']);exts=[ext for ext,n in types.items() for _ in range(n)]
 for dataset in preflight.DATASETS:
  directory=fixture/'data/original'/dataset;directory.mkdir(parents=True)
  for i,ext in enumerate(exts,1):create_file(directory/f'tep_{i}.{ext}',127000000+i,3)
  size=sum(p.stat().st_size for p in directory.iterdir());cfg['datasets'][dataset]={'count':10,'bytes':size}
  write_manifest(directory,fixture/'data/manifests'/dataset/'T0.csv',dataset)
 (fixture/'configs/dataset_config.yaml').write_text(yaml.safe_dump(cfg),encoding='utf-8')
 backup.ROOT=fixture;backup.BUCKETS=buckets;backup.PREFIX=prefix;backup.EXPECTED={d:(10,cfg['datasets'][d]['bytes']) for d in preflight.DATASETS}
 preflight.ROOT=fixture;experiment.ROOT=fixture
 def basic():return cfg,[],shutil.disk_usage(fixture).free,2_000_000_000
 original_catalog=preflight.check_catalog;original_environment=preflight.check_environment
 def catalog(path):return original_catalog(path,fixture,buckets)
 def environment(rows,days):return original_environment(rows,days,fixture,buckets['immutable'])
 preflight.basic_checks=basic;preflight.check_catalog=catalog;preflight.check_environment=environment
 experiment.basic_checks=basic;experiment.check_catalog=catalog;experiment.check_environment=environment
 print('FIXTURE',fixture,'PREFIX',prefix,flush=True)
 started=time.monotonic();sys.argv=['official_backup.py','--retention-days','1'];backup.main();backup_seconds=time.monotonic()-started
 catalog_path=fixture/'data/manifests/official_snapshot_catalog.csv'
 rows=list(csv.DictReader(catalog_path.open(encoding='utf-8',newline='')));assert len(rows)==27
 ids=[r['snapshot_id'] for r in rows]
 print('BACKUP_SECONDS',backup_seconds,flush=True)
 sys.argv=['official_backup.py','--retention-days','1'];backup.main()
 assert [r['snapshot_id'] for r in csv.DictReader(catalog_path.open(encoding='utf-8',newline=''))]==ids
 print('BACKUP_RESUME_NO_DUPLICATE_PASS',flush=True)
 started=time.monotonic();sys.argv=['official_preflight.py','--catalog',str(catalog_path),'--retention-days','1'];assert preflight.main()==0
 print('PREFLIGHT_SECONDS',time.monotonic()-started,flush=True)
 started=time.monotonic();sys.argv=['official_experiment.py','--catalog',str(catalog_path),'--retention-days','1'];experiment.main();duration=time.monotonic()-started
 raw=list(csv.DictReader((fixture/'results/datasets/official/raw.csv').open(encoding='utf-8',newline='')));assert len(raw)==135
 print('EXPERIMENT_SECONDS',duration,'ROWS',len(raw),'SUCCESS',sum(x['recovery_success']=='True' for x in raw),flush=True)
 sys.argv=['official_experiment.py','--catalog',str(catalog_path),'--retention-days','1'];experiment.main()
 assert len(list(csv.DictReader((fixture/'results/datasets/official/raw.csv').open(encoding='utf-8',newline=''))))==135
 print('EXPERIMENT_RESUME_NO_DUPLICATE_PASS',flush=True)
 (fixture/'fixture_measurement.json').write_text(json.dumps({'prefix':prefix,'backup_wall_seconds':backup_seconds,'experiment_wall_seconds':duration,'rows':len(raw),'success':sum(x['recovery_success']=='True' for x in raw)},indent=2),encoding='utf-8')
 (fixture/'.env').unlink()
 print('FIXTURE_COMPLETE',fixture,flush=True)
if __name__=='__main__':main()

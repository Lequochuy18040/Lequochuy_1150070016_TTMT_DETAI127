"""DT127 stage-one dataset CLI."""
import argparse
import json
from pathlib import Path
import sys
from src.core.config_manager import load_config
from src.core.environment_manager import inspect
from src.core.log_manager import configure
from src.dataset.dataset_generator import generate_dataset
from src.dataset.dataset_validator import validate
from src.evaluation.dataset_analyzer import analyze
from src.evaluation.chart_generator import create_charts

ROOT=Path(__file__).resolve().parent

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("--config",type=Path,default=ROOT/"configs/dataset_config.yaml")
    parser.add_argument("--root",type=Path,default=ROOT)
    parser.add_argument("--dataset",help="Limit generation or validation to one configured dataset")
    actions=parser.add_mutually_exclusive_group(required=True)
    for name in ("check","generate","validate","analyze"):actions.add_argument("--"+name,action="store_true")
    args=parser.parse_args();root=args.root.resolve();root.mkdir(parents=True,exist_ok=True);logger=configure(root)
    try:
        config=load_config(args.config)
        if args.dataset and args.dataset not in config["datasets"]:raise ValueError("Unknown dataset")
        if args.check:
            print(json.dumps({"environment":inspect(root),"datasets":config["datasets"]},indent=2));return 0
        if args.generate:
            import os
            if os.name=="nt":
                import msvcrt
                lock_path=root/"workspace/dataset_generation.lock";lock_path.parent.mkdir(parents=True,exist_ok=True)
                generation_lock=lock_path.open("a+b");generation_lock.seek(0);generation_lock.write(b"0");generation_lock.flush();generation_lock.seek(0)
                try:msvcrt.locking(generation_lock.fileno(),msvcrt.LK_NBLCK,1)
                except OSError:raise RuntimeError("Another dataset generation is active")
            finished={}
            selected={name:spec for name,spec in config["datasets"].items() if not args.dataset or name==args.dataset}
            for dataset,spec in selected.items():
                generate_dataset(root,config,dataset,logger);finished[dataset]=spec
                completed={name:value for name,value in config["datasets"].items() if (root/"data/manifests"/name/"T0.csv").is_file()} if args.dataset else dict(finished)
                subset=dict(config,datasets=completed);results=[validate(root,subset,name) for name in completed]
                for result in results:logger.info("%s",result)
                if not all(r["valid"] for r in results):raise ValueError("Validation failed")
                create_charts(root,*analyze(root,subset,results))
            return 0
        selected={name:spec for name,spec in config["datasets"].items() if not args.dataset or name==args.dataset}
        config=dict(config,datasets=selected)
        results=[validate(root,config,dataset) for dataset in selected]
        for result in results:logger.info("%s",result)
        if not all(result["valid"] for result in results):return 1
        if args.analyze:create_charts(root,*analyze(root,config,results))
        return 0
    except Exception:
        logger.exception("Operation failed");return 1
if __name__=="__main__":sys.exit(main())

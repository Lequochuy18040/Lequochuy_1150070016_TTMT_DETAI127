"""Measure independent generation throughput in the project test workspace."""
import csv
import hashlib
import os
import sys
import time
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from src.dataset.file_generator import create_file

FORMATS=("txt","csv","json","docx","xlsx","pdf","jpg","png","log")
OUTPUT=ROOT/"workspace/testing/benchmark"

def generate(job):
    extension, number, records=job
    target=OUTPUT/f"{number}.{extension}"
    start=time.perf_counter();create_file(target,127000000+number,records)
    return extension,time.perf_counter()-start,target.stat().st_size,hashlib.sha256(target.read_bytes()).hexdigest()

def main():
    OUTPUT.mkdir(parents=True,exist_ok=True)
    result=[]
    for i,extension in enumerate(FORMATS):
        ext,seconds,size,_=generate((extension,i,1000));result.append(("format",ext,1,seconds,size))
    reference = None
    for workers in (1,2,4):
        jobs=[(extension,i,1000) for i,extension in enumerate(FORMATS*2)]
        start=time.perf_counter()
        with ProcessPoolExecutor(max_workers=workers) as pool: output=list(pool.map(generate,jobs))
        elapsed = time.perf_counter()-start
        hashes=[item[3] for item in output]
        if reference is None: reference=hashes
        elif hashes != reference: raise ValueError("Worker checksum mismatch")
        result.append(("workers","all",workers,elapsed,sum(item[2] for item in output)))
    path=OUTPUT/"benchmark.csv"
    with path.open("w",encoding="utf-8",newline="") as f:
        writer=csv.writer(f);writer.writerow(["kind","format","workers","seconds","bytes"]);writer.writerows(result)
    for row in result: print(*row,flush=True)
if __name__=="__main__":main()


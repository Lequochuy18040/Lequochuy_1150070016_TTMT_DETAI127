"""Restore a selected Restic snapshot into an independent directory."""
import os
import subprocess
import threading
import time
from pathlib import Path
import psutil

def restore(snapshot,target,executable,root,password,credentials):
    target=Path(target).resolve();root=Path(root).resolve()
    if not target.is_relative_to(root/"workspace/testing"):raise ValueError("Restore target must be inside testing workspace")
    if target.exists():raise FileExistsError(target)
    env=os.environ.copy();temp=root/"workspace/temporary";cache=root/"workspace/cache/restic"
    env.update({"TEMP":str(temp),"TMP":str(temp),"RESTIC_CACHE_DIR":str(cache),"RESTIC_REPOSITORY":snapshot.repository,"RESTIC_PASSWORD":password,"AWS_ACCESS_KEY_ID":credentials[0],"AWS_SECRET_ACCESS_KEY":credentials[1]})
    start=time.monotonic()
    process=subprocess.Popen([str(executable),"restore",snapshot.snapshot_id,"--target",str(target)],cwd=root,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
    rss=[];cpu=[];stop=threading.Event()
    def sample():
        try:
            proc=psutil.Process(process.pid);proc.cpu_percent(None)
            while not stop.wait(0.1):
                try:
                    processes=[proc]+proc.children(recursive=True)
                    rss.append(sum(p.memory_info().rss for p in processes if p.is_running()))
                    cpu.append(sum(p.cpu_percent(None) for p in processes if p.is_running()))
                except (psutil.NoSuchProcess,psutil.AccessDenied):pass
        except (psutil.NoSuchProcess,psutil.AccessDenied):pass
    thread=threading.Thread(target=sample,daemon=True);thread.start()
    _,error=process.communicate();stop.set();thread.join()
    duration=time.monotonic()-start
    if process.returncode:raise RuntimeError(f"Restic restore exit {process.returncode}")
    return {"seconds":duration,"cpu_percent":sum(cpu)/len(cpu) if cpu else None,"peak_rss_bytes":max(rss) if rss else None}

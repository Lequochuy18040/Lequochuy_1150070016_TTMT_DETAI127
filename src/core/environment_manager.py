"""Inspect free space and enforce a minimum."""
from pathlib import Path
import shutil
import sys

def inspect(path: Path):
    return {"python": sys.version, "executable": sys.executable, "project_free_bytes": shutil.disk_usage(path).free, "system_free_bytes": shutil.disk_usage(Path.home()).free}

def require_space(path: Path, amount: int):
    if amount < 0: raise ValueError("Invalid free-space requirement")
    free = shutil.disk_usage(path).free
    if free < amount: raise OSError(f"Insufficient disk space: {free} < {amount}")

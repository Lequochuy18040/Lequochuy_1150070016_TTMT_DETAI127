"""Load and check experiment settings."""
from pathlib import Path
import math
import re
import yaml

FORMATS = {"txt", "csv", "json", "docx", "xlsx", "pdf", "jpg", "png", "log"}

def load_config(path: Path):
    with Path(path).open(encoding="utf-8") as stream:
        value = yaml.safe_load(stream)
    if not isinstance(value, dict) or value.get("seed") != 127:
        raise ValueError("Configuration must specify seed 127")
    formats = value.get("formats")
    if not isinstance(formats, dict) or set(formats) != FORMATS or any(type(v) not in (int, float) or not math.isfinite(v) or v <= 0 for v in formats.values()) or not math.isclose(sum(formats.values()), 1):
        raise ValueError("Invalid format distribution")
    tolerance = value.get("tolerance")
    if type(tolerance) not in (int, float) or not 0 <= tolerance <= 0.02:
        raise ValueError("Invalid tolerance")
    datasets = value.get("datasets")
    if not isinstance(datasets, dict) or not datasets: raise ValueError("Datasets required")
    for name, spec in datasets.items():
        if not isinstance(name, str) or not re.fullmatch(r"dataset_[0-9]+", name) or not isinstance(spec, dict): raise ValueError("Invalid dataset")
        for key in ("count", "bytes"):
            if type(spec.get(key)) is not int or spec[key] <= 0: raise ValueError(f"Invalid {key}")
    return value

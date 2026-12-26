"""Log progress consistently to console and a project-local file."""
import logging
from pathlib import Path

def configure(root: Path):
    path = Path(root) / "results/logs/dataset_generation.log"
    path.parent.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("dt127")
    if not logger.handlers:
        logger.setLevel(logging.INFO)
        formatter = logging.Formatter("%(asctime)s %(levelname)s %(message)s")
        for handler in (logging.StreamHandler(), logging.FileHandler(path, encoding="utf-8")):
            handler.setFormatter(formatter); logger.addHandler(handler)
        logger.propagate = False
    return logger

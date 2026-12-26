from pathlib import Path
import sys
import pytest
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from src.core.config_manager import load_config
from src.dataset.file_generator import create_file

def test_invalid_config():
    path=ROOT/"workspace/testing/invalid_config.yaml";path.write_text("seed: 0",encoding="utf-8")
    with pytest.raises(ValueError):load_config(path)

def test_invalid_format():
    with pytest.raises(ValueError):create_file(ROOT/"workspace/testing/file.invalid",127,1)

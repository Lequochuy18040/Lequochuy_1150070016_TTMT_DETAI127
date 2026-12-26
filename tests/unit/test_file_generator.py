import csv
import json
import hashlib
import sys
from pathlib import Path
import pytest
from docx import Document
from openpyxl import load_workbook
from PIL import Image

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from src.dataset.file_generator import create_file

@pytest.mark.parametrize("extension",["txt","csv","json","docx","xlsx","pdf","jpg","png","log"])
def test_file_is_valid_and_reproducible(extension):
    directory=ROOT/"workspace/testing/formats";directory.mkdir(parents=True,exist_ok=True)
    a=directory/f"first.{extension}";b=directory/f"second.{extension}"
    create_file(a,127,10);create_file(b,127,10)
    assert a.stat().st_size>0
    assert hashlib.sha256(a.read_bytes()).digest()==hashlib.sha256(b.read_bytes()).digest()
    if extension=="csv":
        with a.open(encoding="utf-8",newline="") as f: assert len(list(csv.DictReader(f)))==10
    elif extension=="json": assert len(json.loads(a.read_text(encoding="utf-8")))==10
    elif extension=="docx": assert len(Document(a).paragraphs)==11
    elif extension=="xlsx": assert load_workbook(a,read_only=True).active.max_row in (None,11)
    elif extension=="pdf": assert a.read_bytes().startswith(b"%PDF-") and b"%%EOF" in a.read_bytes()[-1024:]
    elif extension in ("jpg","png"):
        with Image.open(a) as image: image.verify()
    else: assert len(a.read_text(encoding="utf-8").splitlines())==10

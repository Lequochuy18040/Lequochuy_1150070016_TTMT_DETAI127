"""Generate deterministic synthetic business records in nine real formats."""
import csv
import io
import json
import random
import zipfile
from datetime import datetime
from pathlib import Path
from xml.sax.saxutils import escape
from docx import Document
from openpyxl import Workbook
from PIL import Image, ImageDraw
from reportlab.pdfgen import canvas

DEPARTMENTS = ("Sales", "Finance", "Logistics", "Support", "Research", "Operations")
ACTIONS = ("review", "approve", "schedule", "reconcile", "submit")

def generate_records(seed, n):
    rng = random.Random(seed)
    for i in range(n):
        yield {"id": i+1, "date": f"2025-{rng.randint(1,12):02}-{rng.randint(1,28):02}", "department": rng.choice(DEPARTMENTS), "action": rng.choice(ACTIONS), "reference": f"REQ-{rng.randrange(10000000,100000000)}", "amount": round(rng.uniform(25,50000),2)}

def create_file(path: Path, seed: int, count: int):
    path = Path(path); kind = path.suffix.lower()[1:]
    if count < 1: raise ValueError("Record count must be positive")
    def line(row): return f"{row['date']} {row['department']} {row['action']} {row['reference']} amount {row['amount']:.2f}"
    if kind in ("txt", "log"):
        with path.open("w", encoding="utf-8", newline="\n") as f:
            for row in generate_records(seed,count): f.write(line(row)+"\n")
    elif kind == "csv":
        with path.open("w", encoding="utf-8", newline="") as f:
            writer=csv.DictWriter(f,fieldnames=["id","date","department","action","reference","amount"]); writer.writeheader(); writer.writerows(generate_records(seed,count))
    elif kind == "json":
        with path.open("w",encoding="utf-8") as f: json.dump(list(generate_records(seed,count)),f)
    elif kind == "docx":
        doc=Document();doc.add_heading("Activity report",0); data=io.BytesIO(); doc.save(data)
        paragraphs="".join("<w:p><w:r><w:t>"+escape(line(r))+"</w:t></w:r></w:p>" for r in generate_records(seed,count))
        with zipfile.ZipFile(data) as source, zipfile.ZipFile(path,"w") as target:
            for item in source.infolist():
                body=source.read(item.filename)
                if item.filename=="word/document.xml": body=body.replace(b"<w:sectPr",(paragraphs+"<w:sectPr").encode(),1)
                info=zipfile.ZipInfo(item.filename,(2000,1,1,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=item.external_attr;target.writestr(info,body)
    elif kind == "xlsx":
        book=Workbook(write_only=True); book.properties.created=datetime(2000,1,1);sheet=book.create_sheet("Records")
        sheet.append(["id","date","department","action","reference","amount"])
        for row in generate_records(seed,count): sheet.append(list(row.values()))
        buf=io.BytesIO();book.save(buf)
        with zipfile.ZipFile(buf) as source, zipfile.ZipFile(path,"w") as target:
            for item in source.infolist():
                body=source.read(item.filename)
                if item.filename=="docProps/core.xml":
                    import re
                    body=re.sub(rb"(<dcterms:modified[^>]*>)[^<]+(</dcterms:modified>)",rb"\g<1>2000-01-01T00:00:00Z\g<2>",body)
                info=zipfile.ZipInfo(item.filename,(2000,1,1,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=item.external_attr;target.writestr(info,body)
    elif kind == "pdf":
        pdf=canvas.Canvas(str(path),invariant=1,pageCompression=1);y=800
        for row in generate_records(seed,count):
            if y<40:pdf.showPage();y=800
            pdf.drawString(40,y,line(row));y-=14
        pdf.save()
    elif kind in ("jpg","png"):
        side=max(64,min(2048,int((count*64)**0.5)));image=Image.new("RGB",(side,side));draw=ImageDraw.Draw(image);rng=random.Random(seed)
        for y in range(0,side,4):
            for x in range(0,side,4):
                v=rng.randrange(256);draw.rectangle((x,y,x+3,y+3),fill=(v,(v+x*255//side)//2,(v+y*255//side)//2))
        image.save(path,format="JPEG" if kind=="jpg" else "PNG",**({"quality":90} if kind=="jpg" else {}))
    else: raise ValueError(f"Unsupported format: {kind}")

"""One isolated, bounded document extraction process. No links or embedded code run."""
import io
import os
import resource
import subprocess
import sys
import tempfile
from pathlib import Path
import xml.etree.ElementTree as ET
import zipfile


def docx(raw):
    ns="{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        if len(archive.infolist())>2000 or sum(i.file_size for i in archive.infolist())>64_000_000:
            raise ValueError()
        if archive.getinfo("word/document.xml").file_size>8_000_000:
            raise ValueError()
        xml=archive.read("word/document.xml")
    if b"<!DOCTYPE" in xml.upper() or b"<!ENTITY" in xml.upper() or b"\0" in xml:
        raise ValueError()
    root=ET.fromstring(xml)
    result=[]
    for p in root.iter(ns+"p"):
        result.append("".join((node.text or "") if node.tag==ns+"t" else
                              "\t" if node.tag==ns+"tab" else
                              "\n" if node.tag in (ns+"br",ns+"cr") else "" for node in p.iter()))
    return "\n".join(result)


def pdf(raw):
    if not raw.startswith(b"%PDF-"):
        raise ValueError()
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/"file.pdf"
        path.write_bytes(raw)
        def run(*args):
            return subprocess.run(args,cwd=tmp,check=True,capture_output=True,timeout=25).stdout
        import re
        info=run("pdfinfo",str(path))
        pages=int(re.search(rb"Pages:\s+(\d+)",info)[1])
        if not 1<=pages<=100:
            raise ValueError()
        texts=[]
        ocr=0
        for i in range(1,pages+1):
            opts=["-f",str(i),"-l",str(i)]
            text=run("pdftotext",*opts,"-nopgbrk",str(path),"-").decode()
            # Poppler can emit runs in visual order wrapped in RLE/PDF.
            text=re.sub("\u202b([^\u202c]+)\u202c",lambda m:m[1][::-1],text)
            if not text.strip():
                ocr+=1
                if ocr>8:
                    raise ValueError()
                run("pdftoppm",*opts,"-singlefile","-scale-to","2200","-png",str(path),"page")
                text=run("tesseract","page.png","stdout","-l","ara+eng").decode()
            if not text.strip():
                raise ValueError()
            texts.append(text.rstrip())
        return "\n\n".join(texts)


def extract(kind,raw):
    if kind=="txt":
        text=raw.decode("utf-16" if raw[:2] in (b"\xfe\xff", b"\xff\xfe") else "utf-8-sig")
    elif kind=="docx":
        text=docx(raw)
    elif kind=="pdf":
        text=pdf(raw)
    else:
        raise ValueError()
    if not text.strip() or len(text)>100000 or "\0" in text:
        raise ValueError()
    return text


if __name__=="__main__":
    if sys.platform=="linux":
        for kind,limit in ((resource.RLIMIT_AS,512<<20),(resource.RLIMIT_FSIZE,32<<20),
                           (resource.RLIMIT_CPU,45)):
            resource.setrlimit(kind,(limit,limit))
    try:
        print(extract(sys.argv[1],sys.stdin.buffer.read(10485761)),end="")
    except Exception:
        sys.exit(1)

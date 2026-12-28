#!/usr/bin/env python
"""Read-only audit of the PYQ PDF collection.

Never modifies source PDFs. Emits a JSON report with, per PDF:
relative path, size, sha256, page count, per-page extracted-character counts
(pdftotext -layout), image counts (pypdf), classification from the folder/file
name, and the first non-empty text lines of page 1 (for verification).

Usage: python -I audit_pdfs.py <pdf_root> <out.json>
"""
import hashlib, json, os, re, subprocess, sys
from pypdf import PdfReader

root, out = sys.argv[1], sys.argv[2]

def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()

def classify(rel):
    parts = rel.replace("\\", "/").split("/")
    year = None
    for p in parts:
        m = re.search(r"(20\d\d)", p)
        if m and "Examination" in p:
            year = int(m.group(1))
    low = rel.lower()
    stage = "Preliminary" if "/preliminary" in low else "Main" if "/main" in low else "?"
    name = parts[-1].lower()
    paper = "?"
    if stage == "Preliminary":
        if re.search(r"(paper-i-|gs-i-c|paper-i\.pdf|paper 1|general-studies-paper-i-?\d*\.pdf|paper-i-\d+)", name) and not re.search(r"paper-ii|gs-ii|paper 2", name):
            paper = "Prelims GS Paper I"
        if re.search(r"paper-ii|gs-ii|paper 2", name):
            paper = "Prelims CSAT (GS Paper II)"
    else:
        if "essay" in name: paper = "Essay"
        elif "anthropology" in name:
            paper = "Anthropology Paper II" if re.search(r"paper[-_]ii", name) else "Anthropology Paper I"
        elif "hindi" in name or "hn_comp" in name: paper = "Hindi (qualifying)"
        elif "english" in name: paper = "English (qualifying)"
        else:
            m = re.search(r"(?:paper-|studies-|gs\s*-\s*|gs-)(iv|iii|ii|i|4|3|2|1)\b", name)
            if m:
                paper = "GS " + {"i":"I","ii":"II","iii":"III","iv":"IV","1":"I","2":"II","3":"III","4":"IV"}[m.group(1)]
    return year, stage, paper

def page_texts(p):
    r = subprocess.run(["pdftotext", "-layout", p, "-"], capture_output=True)
    txt = r.stdout.decode("utf-8", "replace")
    return txt.split("\f"), r.returncode, r.stderr.decode("utf-8", "replace").strip()

res = []
for dp, dn, fn in os.walk(root):
    for f in sorted(fn):
        if not f.lower().endswith(".pdf"): continue
        p = os.path.join(dp, f)
        rel = os.path.relpath(p, os.path.dirname(root)).replace("\\", "/")
        e = {"path": rel, "bytes": os.path.getsize(p), "sha256": sha256(p)}
        e["year"], e["stage"], e["paper"] = classify(rel)
        try:
            rd = PdfReader(p)
            e["pages"] = len(rd.pages)
            e["encrypted"] = rd.is_encrypted
            e["meta_title"] = (rd.metadata.title if rd.metadata else None)
            imgs = []
            for pg in rd.pages:
                try: imgs.append(len(pg.images))
                except Exception: imgs.append(-1)
            e["images_per_page"] = imgs
        except Exception as ex:
            e["pages"] = None; e["error"] = f"pypdf: {ex}"
        pts, rc, err = page_texts(p)
        if pts and pts[-1].strip() == "": pts = pts[:-1]
        e["pdftotext_rc"] = rc
        if err: e["pdftotext_stderr"] = err[:300]
        e["chars_per_page"] = [len(re.sub(r"\s+", "", t)) for t in pts]
        e["devanagari_chars"] = sum(len(re.findall(r"[\u0900-\u097F]", t)) for t in pts)
        e["latin_chars"] = sum(len(re.findall(r"[A-Za-z]", t)) for t in pts)
        e["page1_head"] = [l.strip() for l in (pts[0] if pts else "").splitlines() if l.strip()][:12]
        res.append(e)
res.sort(key=lambda x: (x["year"] or 0, x["stage"], x["paper"], x["path"]))
json.dump(res, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(len(res), "PDFs audited ->", out)

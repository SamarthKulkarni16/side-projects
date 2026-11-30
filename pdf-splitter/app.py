#!/usr/bin/env python3
"""PDF Splitter - upload a PDF, view it, type page ranges, split into many PDFs.
Run: /home/ubuntu/venvs/pdfsplit/bin/python app.py   ->  http://127.0.0.1:8790
"""
import os, re, time, uuid, zipfile
from flask import Flask, request, jsonify, send_from_directory, abort
from pypdf import PdfReader, PdfWriter

BASE = os.path.dirname(os.path.abspath(__file__))
UPLOADS = os.path.join(BASE, "data", "uploads")
OUTPUT = os.path.join(BASE, "output")
os.makedirs(UPLOADS, exist_ok=True)
os.makedirs(OUTPUT, exist_ok=True)

app = Flask(__name__, static_folder=None)
app.config["MAX_CONTENT_LENGTH"] = 500 * 1024 * 1024  # 500 MB


def safe_stem(name):
    stem = os.path.splitext(os.path.basename(name or "document"))[0]
    stem = re.sub(r"[^A-Za-z0-9._ -]+", "_", stem).strip(" .") or "document"
    return stem[:80]


@app.get("/")
def index():
    return send_from_directory(BASE, "index.html")


@app.post("/api/upload")
def upload():
    f = request.files.get("file")
    if not f or not f.filename.lower().endswith(".pdf"):
        return jsonify(error="Please choose a .pdf file"), 400
    fid = uuid.uuid4().hex[:12]
    path = os.path.join(UPLOADS, fid + ".pdf")
    f.save(path)
    try:
        pages = len(PdfReader(path).pages)
    except Exception as e:
        os.remove(path)
        return jsonify(error=f"Could not read this PDF: {e}"), 400
    with open(path + ".name", "w") as fh:
        fh.write(safe_stem(f.filename))
    return jsonify(id=fid, pages=pages, name=safe_stem(f.filename))


@app.get("/api/file/<fid>")
def get_file(fid):
    if not re.fullmatch(r"[0-9a-f]{12}", fid):
        abort(404)
    return send_from_directory(UPLOADS, fid + ".pdf", mimetype="application/pdf")


def complete_ranges(ranges, total):
    """Validate user ranges and add every page not covered as its own batch(es)."""
    clean = []
    for r in ranges:
        a, b = int(r[0]), int(r[1])
        if a > b:
            a, b = b, a
        if a < 1 or b > total:
            raise ValueError(f"Range {a}-{b} is outside 1-{total}")
        clean.append((a, b))
    covered = set()
    for a, b in clean:
        covered.update(range(a, b + 1))
    leftovers, start = [], None
    for p in range(1, total + 2):
        if p <= total and p not in covered:
            start = p if start is None else start
        elif start is not None:
            leftovers.append((start, p - 1))
            start = None
    batches = [(a, b, False) for a, b in clean] + [(a, b, True) for a, b in leftovers]
    batches.sort(key=lambda x: (x[0], x[1]))
    return batches


@app.post("/api/split")
def split():
    data = request.get_json(force=True)
    fid = data.get("id", "")
    if not re.fullmatch(r"[0-9a-f]{12}", fid):
        return jsonify(error="Unknown file"), 400
    src = os.path.join(UPLOADS, fid + ".pdf")
    if not os.path.exists(src):
        return jsonify(error="File not found, upload it again"), 400
    stem = open(src + ".name").read().strip()
    reader = PdfReader(src)
    total = len(reader.pages)
    try:
        batches = complete_ranges(data.get("ranges", []), total)
    except (ValueError, TypeError) as e:
        return jsonify(error=str(e)), 400
    if not batches:
        return jsonify(error="Add at least one range"), 400

    job = time.strftime("%Y%m%d-%H%M%S") + "_" + uuid.uuid4().hex[:4] + "_" + stem
    outdir = os.path.join(OUTPUT, job)
    os.makedirs(outdir, exist_ok=True)
    files = []
    for i, (a, b, auto) in enumerate(batches, 1):
        w = PdfWriter()
        for p in range(a - 1, b):
            w.add_page(reader.pages[p])
        name = f"{i:02d}_{stem}_p{a}-{b}.pdf"
        with open(os.path.join(outdir, name), "wb") as fh:
            w.write(fh)
        files.append(dict(name=name, start=a, end=b, auto=auto,
                          url=f"/api/out/{job}/{name}"))
    zname = f"{stem}_split.zip"
    with zipfile.ZipFile(os.path.join(outdir, zname), "w", zipfile.ZIP_DEFLATED) as z:
        for f in files:
            z.write(os.path.join(outdir, f["name"]), f["name"])
    return jsonify(folder=outdir, files=files, zip=f"/api/out/{job}/{zname}")


@app.get("/api/out/<job>/<name>")
def out(job, name):
    d = os.path.realpath(os.path.join(OUTPUT, job))
    if not d.startswith(os.path.realpath(OUTPUT) + os.sep):
        abort(404)
    return send_from_directory(d, name, as_attachment=True)


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=8790, debug=False)

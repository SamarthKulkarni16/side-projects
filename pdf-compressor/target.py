#!/usr/bin/env python3
"""target.py in.pdf out.pdf [target_MB]
Re-encode page images at the HIGHEST quality that fits the target (default 200 MB).
If readable quality cannot reach it, write the smallest readable version instead."""
import io, os, sys
from concurrent.futures import ProcessPoolExecutor
import pikepdf
from PIL import Image

Image.MAX_IMAGE_PIXELS = None
STEPS = [(1.0, q) for q in range(90, 39, -1)] + [(0.85, 50), (0.85, 40), (0.7, 45), (0.7, 40)]
MB = 1000 * 1000
PDF = None

def candidates(pdf):
    out = []
    for obj in pdf.objects:
        if not isinstance(obj, pikepdf.Stream) or obj.get("/Subtype") != "/Image":
            continue
        if obj.get("/ImageMask", False) or "/Mask" in obj or "/Decode" in obj:
            continue
        if int(obj.get("/BitsPerComponent", 8)) != 8 or len(obj.read_raw_bytes()) < 100_000:
            continue
        out.append(obj.objgen)
    return out

def init(path):
    global PDF
    PDF = pikepdf.open(path)

def encode(job):
    gen, scale, q = job
    obj = PDF.get_object(gen)
    try:
        im = pikepdf.PdfImage(obj).as_pil_image()
    except Exception:
        return gen, None
    if im.mode not in ("RGB", "L"):
        return gen, None
    if scale < 1:
        im = im.resize((round(im.width * scale), round(im.height * scale)), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=q, optimize=True)
    data = buf.getvalue()
    if len(data) >= len(obj.read_raw_bytes()):
        return gen, None
    return gen, (data, im.width, im.height)

def main():
    src, dst = sys.argv[1], sys.argv[2]
    target = float(sys.argv[3] if len(sys.argv) > 3 else 200) * MB
    size = os.path.getsize(src)
    if size <= target:
        sys.exit(f"already {size/MB:.0f} MB, at or under target: nothing to do")
    pdf = pikepdf.open(src)
    gens = candidates(pdf)
    if not gens:
        sys.exit("no large images to re-encode")
    raw = {g: len(pdf.get_object(g).read_raw_bytes()) for g in gens}
    other = size - sum(raw.values())
    sample = gens[::max(1, len(gens) // 16)]
    with ProcessPoolExecutor(os.cpu_count(), initializer=init, initargs=(src,)) as ex:
        start = len(STEPS) - 1
        for i, (scale, q) in enumerate(STEPS):
            res = dict(ex.map(encode, [(g, scale, q) for g in sample]))
            ratio = sum(len(res[g][0]) if res[g] else raw[g] for g in sample) / sum(raw[g] for g in sample)
            est = other + ratio * sum(raw.values())
            print(f"estimate scale={scale} q={q}: {est/MB:.0f} MB", flush=True)
            if est <= target * 0.99:
                start = i
                break
        for scale, q in STEPS[start:]:
            pdf = pikepdf.open(src)
            for gen, r in ex.map(encode, [(g, scale, q) for g in gens], chunksize=2):
                if not r:
                    continue
                data, w, h = r
                obj = pdf.get_object(gen)
                obj.write(data, filter=pikepdf.Name.DCTDecode)
                obj.Width, obj.Height = w, h
            pdf.save(dst, linearize=True, object_stream_mode=pikepdf.ObjectStreamMode.generate)
            got = os.path.getsize(dst)
            print(f"wrote scale={scale} q={q}: {got/MB:.1f} MB", flush=True)
            if got <= target:
                break
    a, b = pikepdf.open(src), pikepdf.open(dst)
    assert len(a.pages) == len(b.pages), "page count changed"
    print(f"RESULT {size/MB:.1f} MB -> {os.path.getsize(dst)/MB:.1f} MB, {len(b.pages)} pages, scale={scale} q={q}")

if __name__ == "__main__":
    main()

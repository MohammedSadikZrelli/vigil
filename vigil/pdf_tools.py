"""Read PDFs and separate what a human sees from what is hidden."""
import pdfplumber


def _is_white(color):
    if color is None:
        return False
    if isinstance(color, (int, float)):
        color = (color,)
    try:
        vals = [float(v) for v in color]
    except (TypeError, ValueError):
        return False
    if len(vals) == 1:          # grayscale
        return vals[0] >= 0.95
    if len(vals) == 3:          # RGB
        return all(v >= 0.95 for v in vals)
    if len(vals) == 4:          # CMYK
        return all(v <= 0.05 for v in vals)
    return False


def _is_hidden(ch):
    return _is_white(ch.get("non_stroking_color")) or float(ch.get("size", 10)) < 3


IMAGE_EXT = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp",
             ".tif": "image/tiff", ".tiff": "image/tiff", ".bmp": "image/bmp"}


def scan_cleanup(img):
    """Phone photo or scanner page -> clean page image: upright (EXIF), greyscale, contrast stretched,
    longest side capped so a small local vision model reads it reliably. Runs locally, nothing leaves the firm."""
    import io
    from PIL import Image, ImageOps
    if not isinstance(img, Image.Image):
        img = Image.open(io.BytesIO(img))
    from PIL import ImageFilter
    import numpy as np
    img = ImageOps.exif_transpose(img).convert("L")
    img.thumbnail((2000, 2000))
    # crop to the sheet of paper: the bright region, ignoring the desk around it
    a = np.asarray(img, dtype=np.float32)
    rows, cols = np.where((a > a.mean()).mean(axis=1) > 0.3)[0], np.where((a > a.mean()).mean(axis=0) > 0.3)[0]
    if len(rows) > a.shape[0] * 0.4 and len(cols) > a.shape[1] * 0.4:
        img = img.crop((int(cols[0]), int(rows[0]), int(cols[-1]) + 1, int(rows[-1]) + 1))
        a = np.asarray(img, dtype=np.float32)
    # flatten uneven light: divide by a heavily blurred copy (the shadow), so paper turns white and ink stays dark
    bg = np.asarray(img.filter(ImageFilter.GaussianBlur(max(img.size) / 30)), dtype=np.float32)
    flat = np.clip(a / np.maximum(bg, 1) * 255, 0, 255).astype(np.uint8)
    img = ImageOps.autocontrast(Image.fromarray(flat), cutoff=1)
    img.thumbnail((1600, 1600))
    out = io.BytesIO()
    img.save(out, "PNG", optimize=True)
    return out.getvalue()


_RAPID = None


def _rapidocr(png):
    """Classic OCR engine (RapidOCR, ONNX, runs on the CPU, offline). Rebuilds lines from word boxes."""
    global _RAPID
    from rapidocr_onnxruntime import RapidOCR
    if _RAPID is None:
        _RAPID = RapidOCR()
    res, _ = _RAPID(png)
    boxes = sorted(((min(p[1] for p in b), min(p[0] for p in b), max(p[1] for p in b) - min(p[1] for p in b), t)
                    for b, t, _c in (res or [])))
    lines, cur, cur_y, cur_h = [], [], None, 0
    for y, x, h, t in boxes:
        if cur and abs(y - cur_y) > max(8, cur_h * 0.6):
            lines.append(" ".join(w for _, w in sorted(cur)))
            cur = []
        if not cur:
            cur_y, cur_h = y, h
        cur.append((x, t))
    if cur:
        lines.append(" ".join(w for _, w in sorted(cur)))
    return "\n".join(lines)


def ocr_engines():
    """Which reader is available: the local vision model (best on photos) or the classic OCR engine."""
    from . import llm
    out = []
    try:
        st = llm.status()
        if any(m.startswith(llm.VISION_MODEL.split(":")[0]) for m in st.get("models", [])):
            out.append("vision")
    except Exception:
        pass
    try:
        import rapidocr_onnxruntime  # noqa: F401
        out.append("ocr")
    except ImportError:
        pass
    return out


def _ocr_pages(images):
    """Cleaned page images -> text. Vision model first, classic OCR as the fallback; returns (text, engine)."""
    from . import llm
    engines = ocr_engines()
    if not engines:
        raise llm.LLMError("not available")
    pages, used = [], None
    for i, data in enumerate(images, 1):
        png = scan_cleanup(data)
        text = None
        if "vision" in engines:
            try:
                text, used = llm.transcribe_image(png, "image/png"), "vision"
            except llm.LLMError:
                text = None
        if not text and "ocr" in engines:
            text, used = _rapidocr(png), "ocr"
        pages.append(f"--- page {i} ---\n{text or ''}")
    return "\n".join(pages), used


def read_document(path):
    """PDF with text -> text layer (+hidden text). Photo, or PDF from a scanner (no text layer) -> cleaned page
    images read by the local vision model."""
    from pathlib import Path
    from . import llm
    p = Path(path)
    try:
        if IMAGE_EXT.get(p.suffix.lower()):
            text, eng = _ocr_pages([p.read_bytes()])
            return {"visible_text": text, "hidden_text": "", "n_pages": 1, "source": f"photo-{eng}"}
        r = read_pdf(path)
        body = "".join(l for l in r["visible_text"].splitlines() if not l.startswith("--- page"))
        if len(body.strip()) >= 20:
            return {**r, "source": "pdf-text"}
        import pypdfium2 as pdfium
        pdf = pdfium.PdfDocument(str(p))
        imgs = [pdf[i].render(scale=2).to_pil() for i in range(min(len(pdf), 6))]
        text, eng = _ocr_pages(imgs)
        return {"visible_text": text, "hidden_text": r["hidden_text"], "n_pages": len(pdf), "source": f"scan-{eng}"}
    except llm.LLMError as e:
        why = ("aucun moteur OCR installé (pip install rapidocr-onnxruntime, ou ollama pull qwen2.5vl:3b)"
               if "not available" in str(e) else str(e))
        return {"visible_text": "", "hidden_text": "", "n_pages": 1, "source": f"illisible : {why}"}


def evidence_png(path, quote, resolution=110):
    """Where a quote sits on the page: the page area around it as an image, the quote boxed. Uses the PDF's own text
    coordinates, locally. Returns (png_bytes, page_no) or None (photo, or quote not found as written)."""
    import io
    import re
    from PIL import ImageDraw
    q = re.sub(r"\s+", " ", (quote or "")).strip()
    if len(q) < 3 or not str(path).lower().endswith(".pdf"):
        return None
    rx = r"\s*".join(re.escape(ch) for ch in q.replace(" ", ""))
    with pdfplumber.open(path) as pdf:
        for no, page in enumerate(pdf.pages, 1):
            hits = page.search(rx, regex=True, case=False)
            if not hits:
                continue
            h = hits[0]
            k = resolution / 72
            img = page.to_image(resolution=resolution).original.convert("RGB")
            box = [h["x0"] * k - 6, h["top"] * k - 5, h["x1"] * k + 6, h["bottom"] * k + 5]
            overlay = img.copy()
            ImageDraw.Draw(overlay).rectangle(box, fill=(255, 214, 102))
            from PIL import Image
            img = Image.blend(img, overlay, 0.45)
            ImageDraw.Draw(img).rectangle(box, outline=(31, 111, 74), width=3)
            left, right = max(0, int(box[0] - 110)), min(img.width, int(box[2] + 110))
            img = img.crop((left, max(0, int(box[1] - 50)), right, min(img.height, int(box[3] + 50))))
            out = io.BytesIO()
            img.save(out, "PNG", optimize=True)
            return out.getvalue(), no
    return None


def read_pdf(path):
    """Return dict(visible_text, hidden_text, n_pages)."""
    visible, hidden = [], []
    with pdfplumber.open(path) as pdf:
        for i, page in enumerate(pdf.pages, 1):
            hidden_chars = [c for c in page.chars if _is_hidden(c)]
            if hidden_chars:
                hidden.append("".join(c["text"] for c in hidden_chars))
            vis = page.filter(lambda o: not (o.get("object_type") == "char" and _is_hidden(o)))
            text = vis.extract_text() or ""
            visible.append(f"--- page {i} ---\n{text}")
        n = len(pdf.pages)
    return {"visible_text": "\n".join(visible), "hidden_text": " ".join(hidden).strip(), "n_pages": n}

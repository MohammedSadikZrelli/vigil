"""Make scan/photo test files from a fictitious demo invoice: a tilted, shaded phone photo (JPG) and a
PDF made of page images only (what an office scanner produces). Output: data/samples/."""
from pathlib import Path

import pypdfium2 as pdfium
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
src = next((ROOT / "data" / "demo").rglob("A2_*.pdf"))
out = ROOT / "data" / "samples"
out.mkdir(parents=True, exist_ok=True)

page = pdfium.PdfDocument(str(src))[0].render(scale=2.5).to_pil().convert("RGB")

# phone photo: on a desk, slightly rotated, uneven light, a little blur
desk = Image.new("RGB", (page.width + 240, page.height + 240), (92, 74, 58))
desk.paste(page, (120, 120))
photo = desk.rotate(-4, resample=Image.BICUBIC, fillcolor=(92, 74, 58), expand=False)
shade = Image.new("L", photo.size, 0)
ImageDraw.Draw(shade).rectangle([photo.width // 2, 0, photo.width, photo.height], fill=60)
photo = Image.composite(Image.new("RGB", photo.size, (40, 34, 28)), photo, shade.filter(ImageFilter.GaussianBlur(200)))
photo = photo.filter(ImageFilter.GaussianBlur(0.8)).resize((photo.width * 2 // 3, photo.height * 2 // 3))
photo.save(out / "E1_photo_facture_telephone.jpg", quality=82)

# scanner: greyscale page image wrapped in a PDF, no text layer at all
scan = page.convert("L").rotate(0.8, resample=Image.BICUBIC, fillcolor=255)
scan.save(out / "E2_facture_scannee.pdf", "PDF", resolution=150)
print("written:", *sorted(p.name for p in out.iterdir()))

"""After the stopwatch session: fill the A, B, C rows of docs/IMPACT_MEASURE.md (times like 18, 18 min, 4:30),
then run   .venv\\Scripts\\python scripts\\fill_impact.py
It computes the medians, writes the Median row, puts the three medians on slide 8 of docs/slides.html and rebuilds
docs/slides.pdf. Cells still marked [TO MEASURE] stay [TO MEASURE]: nothing is invented.
Re-run scripts/record_demo.py afterwards so the video end card shows the same numbers."""
import re
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MD = ROOT / "docs" / "IMPACT_MEASURE.md"
DECK = ROOT / "docs" / "slides.html"


def minutes(cell):
    """'18' / '18 min' / '4:30' -> minutes as float; None when not measured."""
    c = cell.strip().lower()
    if not c or "measure" in c:
        return None
    m = re.fullmatch(r"(\d+):(\d{1,2})", c.split()[0])
    if m:
        return int(m[1]) + int(m[2]) / 60
    m = re.match(r"(\d+(?:[.,]\d+)?)\s*(s|sec)?", c)
    if not m:
        return None
    v = float(m[1].replace(",", "."))
    return v / 60 if m[2] else v


def fmt(v):
    if v < 1:
        return f"{round(v * 60)} s"
    return f"{v:.0f} min" if abs(v - round(v)) < 0.05 else f"{int(v)} min {round((v % 1) * 60):02d} s"


def main():
    text = MD.read_text(encoding="utf-8")
    lines = text.splitlines()
    rows = {}
    for ln in lines:
        cells = [c.strip() for c in ln.strip().strip("|").split("|")]
        if ln.strip().startswith("|") and cells[0] in ("A", "B", "C"):
            rows[cells[0]] = cells
    if len(rows) != 3:
        sys.exit("Could not find rows A, B and C in docs/IMPACT_MEASURE.md")
    medians = []
    for col in (1, 2, 3):
        vals = [minutes(rows[k][col]) for k in "ABC"]
        vals = [v for v in vals if v is not None]
        medians.append(fmt(statistics.median(vals)) if len(vals) == 3 else "[TO MEASURE]")
        print(f"column {col}: {len(vals)}/3 measured -> {medians[-1]}")

    out = [("| **Median** | " + " | ".join(medians) + " | | |") if ln.strip().startswith("| **Median**") else ln
           for ln in lines]
    MD.write_text("\n".join(out) + "\n", encoding="utf-8")

    deck = DECK.read_text(encoding="utf-8")
    for i, val in enumerate(medians, 1):
        cls = "tm" if "MEASURE" in val else "num"
        deck = re.sub(rf'<b class="[^"]*" data-impact="{i}">.*?</b>',
                      f'<b class="{cls}" data-impact="{i}">{val}</b>', deck)
    DECK.write_text(deck, encoding="utf-8")
    print("Updated docs/IMPACT_MEASURE.md and slide 8 of docs/slides.html")

    sys.path.insert(0, str(ROOT / "scripts"))
    import preflight
    preflight.build_slides()
    print("Rebuilt docs/slides.pdf:", preflight.slides()[1])
    print("Next: run scripts/record_demo.py so the video end card shows these numbers.")


if __name__ == "__main__":
    main()

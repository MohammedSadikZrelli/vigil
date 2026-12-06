"""Build the source package for submission: dist/vigil-source.zip.

Leaves out secrets (.env, API key files), the virtualenv, the firm's local store, caches and executables, then
checks that no secret value appears in any packaged file. Secret values are never printed.
Usage: .venv\\Scripts\\python scripts\\package.py
"""
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "dist" / "vigil-source.zip"
SKIP_DIRS = {".venv", "store", "__pycache__", "dist", "pic", ".git", ".pytest_cache"}
SKIP_FILES = {".env", "api key deepseek.txt"}
SKIP_EXT = {".exe", ".pyc", ".db", ".log", ".zip"}


def secrets():
    """Every value in .env, commented-out lines included (a disabled access code is still a secret)."""
    vals = []
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text(encoding="utf-8", errors="ignore").splitlines():
            line = line.strip().lstrip("#").strip()
            if "=" in line:
                v = line.split("=", 1)[1].split(" #")[0].strip().strip('"').strip("'")
                if len(v) >= 6 and v.lower() not in ("ollama", "http://localhost:11434/v1"):
                    vals.append(v)
    for f in ROOT.glob("*key*.txt"):
        v = f.read_text(encoding="utf-8", errors="ignore").strip()
        if len(v) >= 6:
            vals.append(v)
    return vals


def personal_markers():
    """The Windows user name and home path: they must not appear in the package either."""
    home = Path.home()
    return [m for m in {str(home), home.name} if len(m) >= 4]


def scan(paths):
    """[(relative path, what was found)] for secret values and personal markers. Values are never returned."""
    secret_vals, marks = secrets(), personal_markers()
    hits = []
    for p, rel in paths:
        try:
            text = p.read_bytes().decode("utf-8", errors="ignore")
        except OSError:
            continue
        if any(s in text for s in secret_vals):
            hits.append((str(rel), "secret value from .env or a key file"))
        if any(m in text for m in marks):
            hits.append((str(rel), "Windows user name or home path"))
    return hits


def files():
    for p in sorted(ROOT.rglob("*")):
        rel = p.relative_to(ROOT)
        if p.is_dir() or any(part in SKIP_DIRS for part in rel.parts):
            continue
        low = p.name.lower()
        if (p.name in SKIP_FILES or p.suffix.lower() in SKIP_EXT or ("key" in low and p.suffix == ".txt")
                or "secret" in low or "api key" in low):
            continue
        yield p, rel


def main():
    secret_vals = secrets()
    picked = list(files())
    leaks = scan(picked)
    if leaks:
        raise SystemExit("Refused: " + "; ".join(f"{r} ({w})" for r, w in leaks) + ". Remove it and run again.")
    OUT.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
        for p, rel in picked:
            z.write(p, Path("vigil") / rel)
    print(f"{OUT}  ({len(picked)} files, {OUT.stat().st_size // 1024} KB). Checked against {len(secret_vals)} secret values: none found.")


if __name__ == "__main__":
    main()

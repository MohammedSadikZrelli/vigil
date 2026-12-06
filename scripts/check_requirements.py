"""Compare the third-party modules the code imports with requirements.txt. Exit 1 if one is missing.
Run:  .venv\\Scripts\\python scripts\\check_requirements.py"""
import ast
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FILES = [ROOT / "server.py", *(ROOT / "vigil").glob("*.py"), *(ROOT / "scripts").glob("*.py"), ROOT / "data" / "generate.py"]
# import name -> distribution name, where they differ
DIST = {"PIL": "pillow", "dotenv": "python-dotenv", "multipart": "python-multipart", "rapidocr_onnxruntime": "rapidocr-onnxruntime"}
DEV_ONLY = {"pytest", "playwright", "imageio_ffmpeg"}   # tests and the recording scripts: requirements-dev.txt
LOCAL = {"vigil", "server"} | {p.stem for p in (ROOT / "scripts").glob("*.py")}


def imported():
    mods = set()
    for f in FILES:
        if not f.exists():
            continue
        for node in ast.walk(ast.parse(f.read_text(encoding="utf-8-sig"))):
            if isinstance(node, ast.Import):
                mods |= {a.name.split(".")[0] for a in node.names}
            elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
                mods.add(node.module.split(".")[0])
    return {m for m in mods if m not in sys.stdlib_module_names and m not in LOCAL and m not in DEV_ONLY}


def required():
    out = set()
    for line in (ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines():
        line = line.split("#")[0].strip()
        if line:
            out.add(re.split(r"[<>=!~;\[ ]", line, maxsplit=1)[0].lower())
    return out


def missing():
    req = required()
    return sorted(m for m in imported() if DIST.get(m, m).lower() not in req)


if __name__ == "__main__":
    miss = missing()
    print("imports:", ", ".join(sorted(imported())))
    print("FAIL missing from requirements.txt: " + ", ".join(miss) if miss else "PASS every import is in requirements.txt")
    sys.exit(1 if miss else 0)

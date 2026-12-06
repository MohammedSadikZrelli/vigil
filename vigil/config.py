import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

# Default: a model running INSIDE the firm (Ollama, OpenAI-compatible API). Nothing leaves the machine.
# Any OpenAI-compatible endpoint works (set LLM_BASE_URL / LLM_API_KEY / LLM_MODEL in .env).
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "http://localhost:11434/v1")
LLM_API_KEY = os.getenv("LLM_API_KEY", "ollama")
MODEL = os.getenv("LLM_MODEL", "qwen2.5:7b")
VISION_MODEL = os.getenv("VISION_MODEL", "qwen2.5vl:3b")
# Review council: one model per seat (fiscal, forensic, client). Different model families make
# different mistakes, so disagreement is a signal. Seats whose model is not installed use MODEL.
# Third seat: mistral:7b (4.1 GB) fits a 6 GB GPU entirely, a third model family, strong in French.
COUNCIL_MODELS = [m.strip() for m in os.getenv("COUNCIL_MODELS", "qwen2.5:7b,llama3.1:8b,mistral:7b").split(",") if m.strip()]
# Maker-checker on two model families: the Preparer drafts with MODEL, the Checker refutes with CHECKER_MODEL
CHECKER_MODEL = os.getenv("CHECKER_MODEL", "llama3.1:8b")
# Security sentinel: a different model family from the extractor checks every text for prompt injection
SENTINEL_MODEL = os.getenv("SENTINEL_MODEL", "llama3.1:8b")
OLLAMA_MIN_VERSION = os.getenv("OLLAMA_MIN_VERSION", "0.7.0")   # minimum version the firm accepts
COUNCIL_PEER_REVIEW =os.getenv("COUNCIL_PEER_REVIEW", "1") == "1"
LOCAL_LLM ="localhost" in LLM_BASE_URL or "127.0.0.1" in LLM_BASE_URL
# "1" = never call a model, answer only from the local cache / local engine (demo safety net)
OFFLINE = os.getenv("VIGIL_OFFLINE", "0") == "1"

# Access codes, needed once the server is reachable from outside (e.g. a Cloudflare tunnel).
# Empty = no login (local use). The staff code opens everything; the portal code opens only the client portal.
ACCESS_CODE = os.getenv("VIGIL_ACCESS_CODE", "").strip()
PORTAL_CODE = os.getenv("VIGIL_PORTAL_CODE", "").strip()
# Login per space: the accountant signs in to the cockpit, each client to their own space (see vigil/access.py).
STAFF_PASSWORD = os.getenv("VIGIL_STAFF_PASSWORD", "").strip()      # empty: no login (tests, recording scripts)
STAFF_USER = os.getenv("VIGIL_STAFF_USER", "expert").strip() or "expert"
STAFF_NAME = os.getenv("VIGIL_STAFF_NAME", "Mme Expert-Comptable").strip() or "Mme Expert-Comptable"
LOGIN_SECRET = os.getenv("VIGIL_LOGIN_SECRET", "").strip()

STORE = Path(os.getenv("VIGIL_STORE") or ROOT / "store")   # the firm's controlled local store (tests use a temp dir)
UPLOADS = STORE / "uploads"
EXPORTS = STORE / "exports"
DATA = ROOT / "data"
DB_PATH = STORE / "vigil.db"

AGENT_VERSION = "vigil-0.2"
VALID_VAT_RATES = (7, 13, 19)
MATERIAL_AMOUNT = 50_000        # TND: above this, tier 3
CONFIDENCE_MIN = 0.75           # below this a field needs review
CONFIDENCE_ABSTAIN = 0.4        # below this the agent abstains
MANUAL_MINUTES_PER_DOC = 12     # assumption for the time-saved estimate (stated as such in the UI)

for p in (STORE, UPLOADS, EXPORTS):
    p.mkdir(parents=True, exist_ok=True)

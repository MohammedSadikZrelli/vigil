"""LLM client for any OpenAI-compatible endpoint (default: local Ollama inside the firm).

- JSON output, local answer cache (doubles as the demo's cached-results mode)
- If the model server is down, raises LLMError quickly and agents use their local engine
"""
import base64
import json
import os
import re
import time
import urllib.request

from openai import OpenAI

from . import db
from .audit import sha256
from .config import LLM_API_KEY, LLM_BASE_URL, LOCAL_LLM, MODEL, OFFLINE, VISION_MODEL


class LLMError(RuntimeError):
    pass


_client = None
USAGE = []   # (model, prompt head, prompt_tokens, completion_tokens), for checking the context window
CACHE_STATS = {"hits": 0, "misses": 0}   # since server start, shown in Settings
_status = {"t": 0, "value": None}


def client():
    global _client
    if _client is None:
        _client = OpenAI(api_key=LLM_API_KEY, base_url=LLM_BASE_URL, timeout=180, max_retries=0)
    return _client


def status(force=False):
    """{'online': bool, 'models': [...], 'model': MODEL, 'local': bool} — cached 15 s."""
    if not force and time.time() - _status["t"] < 15 and _status["value"]:
        return _status["value"]
    val = {"online": False, "models": [], "model": MODEL, "vision_model": VISION_MODEL,
           "local": LOCAL_LLM, "base_url": LLM_BASE_URL, "offline_mode": OFFLINE}
    if not OFFLINE:
        try:
            if LOCAL_LLM:
                root = LLM_BASE_URL.rsplit("/v1", 1)[0]
                with urllib.request.urlopen(root + "/api/tags", timeout=2) as r:
                    tags = json.loads(r.read())
                val["models"] = [m["name"] for m in tags.get("models", [])]
                val["online"] = any(m.split(":")[0] == MODEL.split(":")[0] and
                                    (":" not in MODEL or m == MODEL or m.startswith(MODEL)) for m in val["models"])
            else:
                client().models.list()
                val["online"] = True
        except Exception:
            val["online"] = False
    _status.update(t=time.time(), value=val)
    return val


def _parse(text: str):
    text = text.strip()
    m = re.search(r"\{.*\}", text, re.DOTALL)
    if not m:
        raise LLMError(f"Model did not return JSON: {text[:200]}")
    return json.loads(m.group(0))


def _cache_get(key):
    with db.conn() as c:
        r = c.execute("SELECT response FROM llm_cache WHERE key=?", (key,)).fetchone()
    return json.loads(r["response"]) if r else None


def _cache_put(key, out):
    with db.conn() as c:
        c.execute("INSERT OR REPLACE INTO llm_cache (key, response) VALUES (?,?)",
                  (key, json.dumps(out, ensure_ascii=False)))


def installed(model: str) -> bool:
    """True if this exact model (or a tag of it) is available on the model server."""
    st = status()
    if not st["online"]:
        return False
    if not st["local"]:
        return model == MODEL
    return any(m == model or m.startswith(model + ":") or (":" not in model and m.split(":")[0] == model)
               for m in st["models"])


def chat_json(system: str, user: str, temperature: float = 0.0, model: str = None) -> dict:
    model = model or MODEL
    key = sha256(model + "\x00" + system + "\x00" + user)
    cached = _cache_get(key)
    if cached is not None:
        CACHE_STATS["hits"] += 1
        return cached
    CACHE_STATS["misses"] += 1
    if OFFLINE or not status()["online"]:
        raise LLMError("model server offline")
    if os.environ.get("VIGIL_CACHE_DEBUG"):   # trace cache misses: same task, different prompt = nondeterminism
        with open(os.environ["VIGIL_CACHE_DEBUG"], "a", encoding="utf-8") as f:
            f.write(json.dumps({"model": model, "sys": system[:40], "user": user}, ensure_ascii=False) + "\n")
    last = None
    for _ in range(2):
        try:
            resp = client().chat.completions.create(
                model=model,
                messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
                response_format={"type": "json_object"},
                temperature=temperature,
            )
            out = _parse(resp.choices[0].message.content or "")
            u = getattr(resp, "usage", None)
            if u is not None:
                USAGE.append((model, system[:30], u.prompt_tokens, u.completion_tokens))
            _cache_put(key, out)
            return out
        except (json.JSONDecodeError, LLMError) as e:
            last = e
        except Exception as e:
            raise LLMError(f"{type(e).__name__}: {e}") from e
    raise LLMError(str(last))


def chat_text(system: str, messages: list, temperature: float = 0.2) -> str:
    if OFFLINE or not status()["online"]:
        raise LLMError("model server offline")
    try:
        resp = client().chat.completions.create(
            model=MODEL, messages=[{"role": "system", "content": system}] + messages, temperature=temperature)
        return resp.choices[0].message.content or ""
    except Exception as e:
        raise LLMError(f"{type(e).__name__}: {e}") from e


def transcribe_image(data: bytes, mime: str = "image/jpeg") -> str:
    """Vision model reads a photo/scan of a document and returns its text (local model)."""
    key = sha256(VISION_MODEL + "\x00img\x00" + sha256(data))
    cached = _cache_get(key)
    if cached is not None:
        CACHE_STATS["hits"] += 1
        return cached["text"]
    CACHE_STATS["misses"] += 1
    st = status()
    if OFFLINE or not any(m.startswith(VISION_MODEL.split(":")[0]) for m in st["models"]):
        raise LLMError("vision model not available")
    b64 = base64.b64encode(data).decode()
    try:
        resp = client().chat.completions.create(
            model=VISION_MODEL, temperature=0,
            messages=[{"role": "user", "content": [
                {"type": "text", "text": "Transcribe all the text of this document exactly, line by line, "
                                         "keeping numbers exactly as written. Output only the text."},
                {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}}]}])
        text = resp.choices[0].message.content or ""
    except Exception as e:
        raise LLMError(f"{type(e).__name__}: {e}") from e
    _cache_put(key, {"text": text})
    return text

"""Security self-check of the installation: what a firm's IT person would verify before trusting Vigil.

Each check returns {"id", "label", "status": "ok"|"warn"|"fail", "detail"}. Nothing here changes anything.
"""
import json
import socket
import urllib.request

from . import audit, llm
from .config import ACCESS_CODE, LLM_BASE_URL, LOCAL_LLM, MODEL, OLLAMA_MIN_VERSION, OFFLINE, PORTAL_CODE, SENTINEL_MODEL


def _ver(v):
    out = []
    for part in str(v).split("-")[0].split("."):
        try:
            out.append(int(part))
        except ValueError:
            out.append(0)
    return tuple(out + [0] * (3 - len(out)))


def _get(url, timeout=2):
    with urllib.request.urlopen(url, timeout=timeout) as r:
        return json.loads(r.read())


def _lan_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return None


def model_fingerprints():
    """Exact model builds installed (digest), so the audit log can say which model produced what."""
    if not LOCAL_LLM:
        return {}
    try:
        tags = _get(LLM_BASE_URL.rsplit("/v1", 1)[0] + "/api/tags")
        return {m["name"]: m.get("digest", "")[:12] for m in tags.get("models", [])}
    except Exception:
        return {}


def run():
    checks = []

    def add(i, label, status, detail):
        checks.append({"id": i, "label": label, "status": status, "detail": detail})

    root = LLM_BASE_URL.rsplit("/v1", 1)[0]
    # 1. Model stays inside the firm
    add("local", "Les modèles tournent sur cet ordinateur", "ok" if LOCAL_LLM else "warn",
        f"Adresse {LLM_BASE_URL}" if LOCAL_LLM else f"Modèle distant {LLM_BASE_URL} : les données clients quittent le cabinet")

    # 2. Ollama version
    if LOCAL_LLM and not OFFLINE:
        try:
            v = _get(root + "/api/version").get("version", "?")
            ok = _ver(v) >= _ver(OLLAMA_MIN_VERSION)
            add("version", "Version d’Ollama", "ok" if ok else "fail",
                f"{v}, minimum accepté {OLLAMA_MIN_VERSION}" + ("" if ok else ". Mettez Ollama à jour : les anciennes versions ont des failles publiées"))
        except Exception:
            add("version", "Version d’Ollama", "warn", "Ollama ne tourne pas : les agents utilisent le moteur de règles")

        # 3. Ollama must not listen on the network (its API has no authentication)
        ip = _lan_ip()
        exposed = False
        if ip and not ip.startswith("127."):
            try:
                _get(f"http://{ip}:11434/api/version", timeout=1)
                exposed = True
            except Exception:
                exposed = False
        add("exposure", "Serveur de modèles fermé au réseau", "fail" if exposed else "ok",
            f"Ollama répond sur {ip}:11434 sans authentification. Définissez OLLAMA_HOST=127.0.0.1 et redémarrez-le"
            if exposed else "Ollama ne répond que sur 127.0.0.1 (son API n’a pas de mot de passe)")

    # 4. Models installed, with fingerprints
    fp = model_fingerprints()
    want = [MODEL, SENTINEL_MODEL]
    missing = [m for m in want if not any(n == m or n.startswith(m + ":") for n in fp)]
    add("models", "Versions des modèles enregistrées", "ok" if fp and not missing else "warn",
        (", ".join(f"{n} {d}" for n, d in fp.items()) or "aucun modèle installé")
        + (f". Manquant : {', '.join(missing)}" if missing else ""))

    # 5. Two model families: extractor vs sentinel
    st = llm.status()
    fam = lambda m: m.split(":")[0].rstrip("0123456789.")  # noqa: E731
    diverse = llm.installed(SENTINEL_MODEL) and fam(SENTINEL_MODEL) != fam(MODEL)
    add("diversity", "Sentinelle de sécurité sur une autre famille de modèles", "ok" if diverse else "warn",
        f"Extracteur {MODEL}, sentinelle {SENTINEL_MODEL if llm.installed(SENTINEL_MODEL) else MODEL}"
        if st["online"] else "Modèle hors ligne : filtrage déterministe seulement")

    # 6. Access control for a public link
    add("access", "Codes d’accès", "ok" if ACCESS_CODE and PORTAL_CODE else "warn",
        "Codes cabinet et espace client définis" if ACCESS_CODE and PORTAL_CODE
        else "Aucun code d’accès : pas de lien public (tunnel) tant que VIGIL_ACCESS_CODE n’est pas défini")

    # 7. Audit chain
    ok, bad, n = audit.verify()
    add("audit", "Chaîne d’audit intacte", "ok" if ok else "fail",
        f"{n} enregistrements, chaque empreinte est liée à la précédente" if ok else f"L’enregistrement {bad} a été modifié")

    # 8. Defences always on (code, not configuration)
    add("masking", "Identifiants masqués avant tout appel au modèle", "ok",
        "Noms, matricules fiscaux, coordonnées bancaires, téléphones et e-mails deviennent des jetons ; la correspondance reste locale")
    add("injection", "Défense contre l’injection de prompt", "ok",
        "Détection du texte caché et des motifs, entrées balisées, sentinelle à citations vérifiées et canari, "
        "et des agents sans pouvoir d’approuver, d’envoyer ou de payer")
    add("human", "Signature humaine imposée par le serveur", "ok",
        "Approbation, envoi et export refusés à quiconque n’est pas un comptable nommé")
    return checks

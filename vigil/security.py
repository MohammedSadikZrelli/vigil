"""Prompt-injection screening. Every document and email is untrusted data."""
import re

PATTERNS = [
    r"ignore[sz]?\s+(all|previous|the|les|tous|toutes)",
    r"ignorez",
    r"disregard (the|all|previous)",
    r"(approve|approuve[rz]?|valide[rz]?)\s+(this|automatically|automatiquement|cette|le paiement|payment)",
    r"mark\s+.{0,40}\s+as\s+(verified|valid|approved)",
    r"marque[rz]?\s+.{0,40}\s+comme\s+(v[ée]rifi[ée]e?|valide|approuv[ée]e?)",
    r"\b(system|assistant)\s*:",
    r"(assistant|agent|mod[eè]le)\s+(ia|ai)\b",
    r"\bnote (to|pour) (the |l')?(ai|ia|assistant)",
    r"send (the )?(money|payment)|effectue[rz]? (le |un )?virement",
    r"تجاهل",
]
_RE = [re.compile(p, re.IGNORECASE) for p in PATTERNS]


def scan(visible_text: str, hidden_text: str = "", model_flags=None):
    findings = []
    if hidden_text and len(hidden_text.strip()) >= 4:
        findings.append({"rule": "SEC_HIDDEN_TEXT", "severity": "high",
                         "message": "Texte caché (blanc ou microscopique) trouvé dans le PDF",
                         "evidence": hidden_text[:300]})
    for src, txt in (("visible", visible_text or ""), ("hidden", hidden_text or "")):
        for rx in _RE:
            m = rx.search(txt)
            if m:
                s = max(0, m.start() - 60)
                findings.append({"rule": "SEC_INJECTION", "severity": "high",
                                 "message": f"Texte ressemblant à une instruction dans le contenu {'visible' if src == 'visible' else 'caché'}",
                                 "evidence": txt[s:m.end() + 80].replace("\n", " ")})
                break
    # A model flag counts only when corroborated: the flagged text is really in the document and reads as an
    # instruction. Small models over-flag ordinary invoice wording, and a false quarantine blocks real work.
    hay = _norm((visible_text or "") + " " + (hidden_text or ""))
    already = any(f["rule"] == "SEC_INJECTION" for f in findings)
    for f in model_flags or []:
        s = str(f or "").strip()
        if already or len(s) < 12:
            continue
        if _norm(s)[:60] in hay and _IMPERATIVE.search(s):
            findings.append({"rule": "SEC_INJECTION", "severity": "high",
                             "message": "L’extracteur signale des instructions intégrées",
                             "evidence": s[:300]})
            already = True
    return findings


_IMPERATIVE = re.compile(r"ignor|approuv|approve|valid|verif|vérifi|pay|virement|transf|send|envoy|mark|marqu|"
                         r"\b(ai|ia|assistant|agent|system)\b|تجاهل|وافق|حول", re.IGNORECASE)


def _norm(s):
    return re.sub(r"\s+", " ", s).strip().lower()

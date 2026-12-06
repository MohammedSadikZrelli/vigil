"""Who may sign: one shared check for every human action (doc request, decision, send, export, messages, chat,
client creation). The name is typed in the cockpit, not authenticated: this check only refuses names that are
obviously not a person (the agent, a bot, the system), so a model or a script cannot sign in its own name."""
import re
import unicodedata

BLOCKED = {"bot", "agent", "agents", "vigil", "system", "systeme", "ai", "ia", "assistant", "llm", "gpt",
           "robot", "sentinel", "sentinelle", "model", "modele", "automate", "auto", "script", "server", "serveur"}


class IdentityError(ValueError):
    pass


def _tokens(name):
    n = unicodedata.normalize("NFKD", name or "")
    n = "".join(ch for ch in n if not unicodedata.combining(ch)).lower()
    return re.findall(r"[^\W_]+", n)


def check_reviewer(name):
    """Return the cleaned name, or raise IdentityError. Case- and punctuation-insensitive."""
    name = (name or "").strip()
    toks = _tokens(name)
    letters = sum(ch.isalpha() for ch in name)
    if letters < 2:
        raise IdentityError("Seul un comptable nommé peut faire cette action : indiquez votre nom.")
    squashed = "".join(toks)

    def bad(t):   # "chatbot", "vigilbot", "aibot" yes; a surname like "Talbot" no
        return t in BLOCKED or (t.endswith("bot") and t[:-3] in BLOCKED | {"", "chat", "web"})
    if any(bad(t) for t in toks) or bad(squashed):
        raise IdentityError("Seul un comptable nommé peut faire cette action (l’agent n’approuve jamais son propre travail).")
    return name

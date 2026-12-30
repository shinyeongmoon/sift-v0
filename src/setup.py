"""Workflow 1, the setup: check what the visitor typed."""
import re
from urllib.parse import urlsplit

MODELS = {"quick": "gemini-3.5-flash-lite", "balanced": "gemini-helium", "thorough": "gemini-4-neon"}


class Problem(Exception):
    """Something the visitor should read. The message is written for a person.

    kind tells the page what to offer next: "site" other websites, "limit" and "ai" a sample brief.
    """
    kind = ""

    def __init__(self, message, kind=""):
        super().__init__(message)
        self.kind = kind or self.kind


def check(data):
    email = str(data.get("email", "")).strip()
    if len(email) > 200 or not re.fullmatch(r"[A-Za-z0-9._%+'-]+@([A-Za-z0-9-]+\.)+[A-Za-z]{2,}", email):
        raise Problem("Please check the email address.")
    words = data.get("keywords", "")
    words = words if isinstance(words, str) else ""
    keywords = list(dict.fromkeys(" ".join(w.split()) for w in words.split(",") if w.strip()))
    if not keywords:
        raise Problem("Please type at least one keyword.")
    if len(keywords) > 3 or any(len(k) > 60 for k in keywords):
        raise Problem("The demo takes up to three short keywords, separated by commas.")
    if not all(re.search(r"\w{2}", k) for k in keywords):
        raise Problem("Please use keywords of at least two letters.")
    model = data.get("model") if data.get("model") in MODELS else "balanced"
    return {"email": email.lower(), "keywords": keywords, "model": model, "website": address(str(data.get("website", "")))}


def address(text):
    """example.com/news becomes https://example.com/news. Only ordinary public websites are allowed."""
    text = text.strip()
    if not re.match(r"https?://", text, re.I):
        text = "https://" + text
    try:
        parts = urlsplit(text)
        host, port = (parts.hostname or "").lower(), parts.port
    except ValueError:
        host, port = "", None
    good = re.fullmatch(r"([a-z0-9]([a-z0-9-]*[a-z0-9])?\.)+[a-z][a-z0-9-]*[a-z0-9]", host)
    if not good or port or parts.username or len(text) > 300 or host.endswith((".local", ".internal", ".localhost")):
        raise Problem("That doesn't look like a website address. Try something like ess-news.com.")
    return f"https://{host}{parts.path.rstrip('/')}"

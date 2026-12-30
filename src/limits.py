"""Limits, so a public form can't run up a bill or fill a stranger's inbox."""
import hashlib
import hmac

from setup import Problem


class Reached(Problem):
    kind = "limit"


def count(counts, today, what, who, per_day, each):
    """Returns the new counts, or raises Reached. A new day starts from nothing."""
    if counts.get("day") != today:
        counts = {"day": today, "used": {}}
    code = hashlib.sha256(f"{today}|{what}|{who}".encode()).hexdigest()[:20]
    used = counts["used"]
    if used.get(what, 0) >= per_day:
        raise Reached("The demo has reached its limit for today. Please come back tomorrow.")
    if used.get(code, 0) >= each:
        raise Reached("You have reached today's limit for this demo. Please come back tomorrow.")
    return {"day": today, "used": {**used, what: used.get(what, 0) + 1, code: used.get(code, 0) + 1}}


def undo(counts, today, what, who):
    """Gives a use back when it led to nothing and cost nothing."""
    code = hashlib.sha256(f"{today}|{what}|{who}".encode()).hexdigest()[:20]
    if counts.get("day") != today:
        return counts
    return {"day": today, "used": {**counts["used"], **{k: counts["used"][k] - 1 for k in (what, code) if counts["used"].get(k)}}}


def person(email):
    """One mailbox, however it is typed: a+news@x.com is a@x.com, and Gmail ignores dots."""
    name, _, domain = email.strip().lower().rpartition("@")
    name = name.split("+")[0] or name
    if domain in ("gmail.com", "googlemail.com"):
        name, domain = name.replace(".", ""), "gmail.com"
    return f"{name}@{domain}"


def code(secret, email):
    """A one-way code to count an address by, so the address itself is never stored."""
    return "email:" + hmac.new(secret.encode(), person(email).encode(), hashlib.sha256).hexdigest()[:32]

"""Workflow 4, sending: put the brief in an email and hand it to Resend (resend.com)."""
import json
import re
from datetime import date
from html import escape

from setup import Problem

# The sample on the demo page is drawn the same way in public/app.js, so change both together.
FONT = "font-family:'Helvetica Neue',Helvetica,Arial,sans-serif;color:#27272a;"
LINK = 'style="color:#00625d"'
H2 = "font-size:17px;line-height:24px;color:#0a0a0a;margin:24px 0 8px"


def day(text):
    """2026-06-24 becomes June 24, 2026."""
    try:
        d = date.fromisoformat(text)
        return f"{d:%B} {d.day}, {d.year}"
    except (TypeError, ValueError):
        return ""


def rich(text, sources):
    """Escape the text, then turn [2] into a link to article 2."""
    links = {str(s["n"]): s["url"] for s in sources}
    return re.sub(r"\[(\d+)\]", lambda m: f'<a href="{escape(links[m[1]])}" {LINK}>[{m[1]}]</a>' if m[1] in links else "", escape(text))


def page(written, site):
    s = written["sources"]
    themes = "".join(f'<p style="margin:0 0 14px"><b>{escape(t["heading"])}.</b> {rich(t["text"], s)}</p>' for t in written["themes"])
    watch = "".join(f"<li>{rich(w, s)}</li>" for w in written["watch"])
    watch = f'<h2 style="{H2}">What to watch</h2><ul style="margin:0;padding-left:20px">{watch}</ul>' if watch else ""
    check = (f'<p style="font-size:14px;color:#66666e">Not found in the articles, so check before using: {escape(", ".join(written["check"]))}</p>'
             if written["check"] else "")
    sources = "".join(f'<li><a href="{escape(a["url"])}" {LINK}>{escape(a["headline"])}</a> '
                      f'<span style="color:#66666e">{day(a["date"])}</span></li>' for a in s)
    return (f'<!DOCTYPE html><html><body style="margin:0;background:#fff"><div style="{FONT}font-size:15px;line-height:25px;max-width:600px;margin:0 auto;padding:24px">'
            f'<h1 style="font-size:24px;line-height:30px;letter-spacing:-.02em;color:#0a0a0a;margin:0 0 16px">{escape(written["title"])}</h1>'
            f'<div style="background:#e4fbf9;border-left:3px solid #00dcd1;padding:16px 18px;font-size:17px;line-height:26px;margin:0 0 20px;color:#0a0a0a"><b>Bottom line</b><br>{rich(written["bottom_line"], s)}</div>'
            f'{themes}{watch}{check}'
            f'<h2 style="{H2}">Top insights</h2><ol style="font-size:14px;line-height:22px;padding-left:20px">{sources}</ol>'
            f'<p style="font-size:13px;line-height:20px;color:#66666e">AI wrote this brief from the articles above. Someone typed this address into the Sift demo at '
            f'{escape(site.removeprefix("https://"))}. If it wasn\'t you, ignore this email. Sift sends nothing more on its own.</p></div></body></html>')


async def send(web, key, sender, wish, written, site):
    body = {"from": sender, "to": [wish["email"]], "subject": f"Sift: {written['title']}"[:200], "html": page(written, site)}
    status, _, text = await web("https://api.resend.com/emails", method="POST", body=json.dumps(body),
                                headers={"authorization": f"Bearer {key}", "content-type": "application/json", "user-agent": "sift-demo/0.1"})
    if status not in (200, 201):
        print("Resend answered", status, text[:300])
        raise Problem("The email could not be sent.")

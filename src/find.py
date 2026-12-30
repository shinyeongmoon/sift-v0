"""Workflow 2, finding articles: read one website's feed politely and keep what fits the keywords. No AI is used here.

The full Sift also reads sitemaps, follows links to the 5th level, and keeps everything in DuckDB and PostgreSQL.
The demo reads a feed only, because a visitor is waiting.
"""
import asyncio
import html
import re
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import quote_plus, urljoin, urlsplit

from setup import Problem

BOT = "SiftDemo"
AI_BOTS = ("GPTBot", "ClaudeBot", "anthropic-ai", "Claude-Web", "CCBot", "Google-Extended", "PerplexityBot")
LONGEST_WAIT = 12           # seconds between visits. A site that asks for more is too slow for a live demo
MOST_REQUESTS = 5
KEEP_PAGES = 3600           # seconds a page is reused, so repeated demos don't revisit the site
MOST_TEXT = 3_000_000
MOST_ARTICLES = 5
OLDEST_DAYS = 365


# The site's rules ------------------------------------------------------------------

def rules_for(text, bot):
    """The robots.txt lines that apply to a bot: its own group, or the one for everybody."""
    groups, names, reading_names = {}, [], False
    for line in text.splitlines():
        field, _, value = line.split("#")[0].partition(":")
        field, value = field.strip().lower(), value.strip()
        if field == "user-agent":
            names = names + [value.lower()] if reading_names else [value.lower()]
            reading_names = True
            groups.setdefault(value.lower(), [])
        elif field in ("allow", "disallow"):
            reading_names = False
            for name in names:
                groups[name].append((field, value))
        elif field:
            reading_names = False if field == "crawl-delay" else reading_names
    own = next((g for n, g in groups.items() if n != "*" and n and n in bot.lower()), None)
    return own if own is not None else groups.get("*", [])


def allowed(text, bot, url):
    """The longest matching line wins, and allow wins a tie (RFC 9309)."""
    parts = urlsplit(url)
    path = (parts.path or "/") + (f"?{parts.query}" if parts.query else "")
    best = (-1, True)
    for kind, rule in rules_for(text, bot):
        if not rule:
            continue
        pattern = re.escape(rule).replace(r"\*", ".*")
        pattern = pattern[:-2] + "$" if pattern.endswith(r"\$") else pattern
        if re.match(pattern, path):
            best = max(best, (len(rule), kind == "allow"))
    return best[1]


def wait_asked(text):
    """The longest wait named anywhere in robots.txt, so Sift is never quicker than the site wants."""
    waits = re.findall(r"^\s*crawl-delay\s*:\s*(\d+(?:\.\d+)?)", text, re.I | re.M)
    return max([1.0] + [float(w) for w in waits])


class Site:
    """Visits one website: rules first, one request at a time, and never around a refusal."""

    def __init__(self, web, home, me, pages):
        self.web, self.home, self.pages = web, home, pages
        self.headers = {"User-Agent": f"{BOT}/0.1 (+{me})", "Accept-Language": "en,*;q=0.5"}
        self.robots, self.wait, self.left = "", 1.0, MOST_REQUESTS

    async def visit(self, url):
        now = time.time()
        for old in [u for u, p in self.pages.items() if u != "last" and now - p[0] > KEEP_PAGES]:
            del self.pages[old]
        if url in self.pages:
            return self.pages[url][1:]
        if self.left <= 0:
            raise Problem("Sift couldn't find a news feed on that website. The demo can only read sites that have one.")
        self.left -= 1
        last = self.pages.setdefault("last", {})
        turn = max(now, last.get(host(url), 0) + self.wait)       # visitors asking for the same site queue up
        if turn - now > 40:
            raise Problem("Several people are trying that website right now. Please try again in a minute.")
        last[host(url)] = turn
        await asyncio.sleep(turn - now)
        status, final, text = await self.web(url, headers=self.headers)
        if host(final) != host(self.home):
            raise Problem("That address moves to another website. Please type the other address instead.")
        if len(text) > MOST_TEXT:
            raise Problem("That website's feed is too large for the demo.")
        if status == 200 or status == 404:
            self.pages[url] = (now, status, final, text)
        return status, final, text

    async def start(self):
        status, _, text = await self.visit(urljoin(self.home, "/robots.txt"))
        if status in (401, 403, 429) or status >= 500:
            raise Problem("That website turns automated readers away, so Sift leaves it alone. Please try another one.")
        self.robots = text if status == 200 and "<html" not in text[:500].lower() else ""
        self.wait = wait_asked(self.robots)
        if self.wait > LONGEST_WAIT:
            raise Problem(f"That website asks for {self.wait:g} seconds between visits, which is too slow for a live demo.")
        if any(not allowed(self.robots, b, self.home) for b in AI_BOTS):
            raise Problem("That website asks AI tools not to read it, so Sift leaves it alone. Please try another one.")

    async def read(self, url):
        if not allowed(self.robots, BOT, url):
            return 0, url, ""
        status, final, text = await self.visit(url)
        if status in (401, 402, 403, 429, 451):
            raise Problem("That website turned Sift away, so Sift leaves it alone. Please try another one.")
        return status, final, text


def host(url):
    return (urlsplit(url).hostname or "").removeprefix("www.")


# The feed ----------------------------------------------------------------------------

def plain(text):
    """HTML to paragraphs of plain text."""
    text = re.sub(r"(?is)<(script|style|figure)\b.*?</\1>", " ", text)
    text = re.sub(r"(?i)</(p|h\d|li|div|blockquote)>|<br\s*/?>", "\n", text)
    text = html.unescape(re.sub(r"<[^>]+>", " ", text))
    lines = (" ".join(line.split()) for line in text.split("\n"))
    return "\n".join(line for line in lines if line and not re.match(r"The post .+ appeared first on ", line))


def read_date(text):
    for read in (lambda t: datetime.fromisoformat(t.replace("Z", "+00:00")), parsedate_to_datetime):
        try:
            when = read((text or "").strip())
            return when if when.tzinfo else when.replace(tzinfo=timezone.utc)
        except (ValueError, TypeError, IndexError):
            continue
    return None


def read_feed(text, home):
    """The articles in an RSS or Atom feed, or None if this isn't a feed."""
    text = text.lstrip("\ufeff \r\n\t")
    if not re.search(r"<(rss|feed|rdf:RDF)\b", text[:3000]) or re.search(r"<!(DOCTYPE|ENTITY)", text[:3000], re.I):
        return None
    try:
        root = ET.fromstring(re.sub(r"^<\?xml[^>]*\?>", "", text))
    except ET.ParseError:
        return None
    name = lambda node: node.tag.rsplit("}", 1)[-1] if isinstance(node.tag, str) else ""
    articles = []
    for item in root.iter():
        if name(item) not in ("item", "entry"):
            continue
        got = {}
        for part in item:
            kind, value = name(part), "".join(part.itertext()).strip()
            if kind == "title":
                got["headline"] = " ".join(plain(value).split())
            elif kind == "link" and part.get("rel", "alternate") == "alternate":
                got.setdefault("url", urljoin(home, (part.get("href") or value).strip()))
            elif kind in ("pubDate", "published", "date", "updated") and not got.get("date"):
                got["date"] = read_date(value)
            elif kind in ("encoded", "content", "description", "summary") and len(value) > len(got.get("raw", "")):
                got["raw"] = value
        url = got.get("url", "")
        if got.get("headline") and url.startswith(("http://", "https://")) and host(url) == host(home):
            articles.append({"headline": got["headline"][:300], "url": url, "date": got.get("date"), "text": plain(got.get("raw", ""))})
    return articles


def feed_link(page, base):
    """The feed that a web page names in its head."""
    for tag in re.findall(r"<link\b[^>]*>", page[:300_000], re.I):
        if re.search(r"application/(rss|atom)\+xml", tag, re.I) and "comments" not in tag.lower():
            link = re.search(r"""href\s*=\s*["']([^"']+)""", tag, re.I)
            if link and host(urljoin(base, html.unescape(link[1]))) == host(base):
                return urljoin(base, html.unescape(link[1]))
    return None


# Matching ------------------------------------------------------------------------------

def normal(text):
    return re.sub(r"[-‐-―/]", " ", text.lower())


def pattern(keyword):
    """Finds the keyword as a phrase. Capitals, hyphens and simple plurals don't matter."""
    words = [re.escape(w) for w in normal(keyword).split()]
    return re.compile(r"\b" + r"\s+".join(words) + r"(?:e?s)?\b")


def choose(articles, keywords, now=None):
    """The best few articles. A keyword in the headline counts most, then how often the text names it, then how new it is."""
    oldest = (now or datetime.now(timezone.utc)) - timedelta(days=OLDEST_DAYS)
    patterns, seen, found = [pattern(k) for k in keywords], set(), []
    for a in articles:
        title, text = normal(a["headline"]), normal(a["text"])
        if title in seen or (a["date"] and a["date"] < oldest):
            continue
        seen.add(title)
        score = sum(5 * bool(p.search(title)) + min(5, len(p.findall(text))) for p in patterns)
        if score:
            found.append((score, a["date"] or oldest, a))
    found.sort(key=lambda f: (f[0], f[1]), reverse=True)
    best = [f for f in found if f[0] >= 3] or found                # passing mentions only fill in when there is nothing better
    return [f[2] for f in best[:MOST_ARTICLES]]


async def look(web, wish, me, pages):
    """Returns the matching articles, how many were checked, and a few other headlines for when nothing matches."""
    home = wish["website"]
    site = Site(web, home, me, pages)
    await site.start()
    articles, how, page = [], "feed", ""
    if not urlsplit(home).path:
        # Many news sites run on WordPress, where a search can be read as a feed. That reaches far beyond the latest headlines.
        for n, keyword in enumerate(wish["keywords"]):
            status, final, text = await site.read(f"{home}/?s={quote_plus(keyword)}&feed=rss2")
            got = read_feed(text, home) if status == 200 else None
            if got is None:
                page = text if n == 0 and status == 200 else page
                break
            articles, how = articles + got, "search"
    if how == "feed":
        got = None
        if not page:
            status, final, page = await site.read(home)
            got = read_feed(page, home) if status == 200 else None       # the visitor may have typed the feed's own address
        tries = [feed_link(page, home), home + "/feed/", home + "/rss.xml"]
        for url in dict.fromkeys(t for t in tries if t):
            if got is not None:
                break
            status, final, text = await site.read(url)
            got = read_feed(text, home) if status == 200 else None
        if got is None:
            raise Problem("Sift couldn't find a news feed on that website. The demo can only read sites that have one.")
        articles = got
    unique = list({a["url"]: a for a in articles}.values())
    matches = choose(unique, wish["keywords"])
    day = lambda a: {**a, "date": a["date"].date().isoformat() if a["date"] else None}
    others = [a["headline"] for a in unique if a not in matches][:4]
    return {"matches": [day(a) for a in matches], "checked": len(unique), "others": others, "how": how}

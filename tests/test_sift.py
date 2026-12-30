"""Tests with a pretend website and a pretend AI. Run: pip install pytest, then pytest"""
import asyncio
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import brief
import find
import limits
import send
import setup

FORM = {"email": "alex@example.com", "website": "example.com", "keywords": "iron-air, Ore Energy", "model": "quick"}
NOW = datetime.now(timezone.utc).strftime("%a, %d %b %Y %H:%M:%S +0000")


def feed(*items):
    return "<?xml version='1.0'?><rss><channel>" + "".join(
        f"<item><title>{t}</title><link>https://www.example.com/{n}</link><pubDate>{NOW}</pubDate><description>{d}</description></item>"
        for n, (t, d) in enumerate(items)) + "</channel></rss>"


def website(pages, visits=None):
    async def web(url, **_):
        if visits is not None:
            visits.append(url)
        path = url.split("example.com", 1)[1] or "/"
        status, text = pages.get(path, (404, ""))
        return status, url, text
    return web


def look(web, **change):
    return asyncio.run(find.look(web, setup.check({**FORM, **change}), "https://sift.test", {}))


@pytest.fixture(autouse=True)
def no_waiting(monkeypatch):
    async def skip(_):
        pass
    monkeypatch.setattr(find.asyncio, "sleep", skip)


@pytest.mark.parametrize("bad", [{"email": "no"}, {"email": "a@b.com\nBcc: c@d.com"}, {"keywords": " , "}, {"keywords": "ab,cd,ef,gh"},
                                 {"website": "localhost"}, {"website": "http://127.0.0.1/x"}, {"website": "a@example.com"}, {"website": "example.com:8080"}])
def test_form_refuses(bad):
    with pytest.raises(setup.Problem):
        setup.check({**FORM, **bad})


def test_feed_is_found_from_the_home_page():
    pages = {"/": (200, '<link rel="alternate" type="application/rss+xml" href="/news.xml">'),
             "/news.xml": (200, feed(("Iron-air plant opens", "x"), ("Football", "y")))}
    found = look(website(pages))
    assert [a["headline"] for a in found["matches"]] == ["Iron-air plant opens"] and found["others"] == ["Football"]


def test_site_search_is_used_when_it_gives_a_feed():
    found = look(website({"/?s=iron-air&feed=rss2": (200, feed(("Iron air grows", "x")))}), keywords="iron-air")
    assert found["how"] == "search" and len(found["matches"]) == 1


@pytest.mark.parametrize("robots", ["User-agent: *\nDisallow: /", "User-agent: GPTBot\nDisallow: /", "Crawl-delay: 60"])
def test_the_sites_rules_are_followed(robots):
    visits = []
    with pytest.raises(setup.Problem):
        look(website({"/robots.txt": (200, robots), "/": (200, feed(("Iron-air", "x")))}, visits))
    assert visits == ["https://example.com/robots.txt"]


def test_a_refusal_ends_the_visit():
    visits = []
    with pytest.raises(setup.Problem):
        look(website({"/?s=iron-air&feed=rss2": (403, "")}, visits))
    assert len(visits) == 2


def test_rules_with_wildcards():
    rules = "User-agent: *\nDisallow: /*?s=\nAllow: /news\n"
    assert not find.allowed(rules, "SiftDemo", "https://a.com/?s=x") and find.allowed(rules, "SiftDemo", "https://a.com/news")


def test_matching_ignores_hyphens_and_plurals_but_not_word_edges():
    assert find.pattern("iron-air battery").search(find.normal("Iron air battery")) and find.pattern("battery pack").search("battery packs")
    assert not find.pattern("ore").search("more store")


def test_limits():
    counts = limits.count({}, "d1", "briefs", "me", 2, 1)
    with pytest.raises(limits.Reached):
        limits.count(counts, "d1", "briefs", "me", 2, 1)
    counts = limits.count(counts, "d1", "briefs", "you", 2, 1)
    with pytest.raises(limits.Reached):
        limits.count(counts, "d1", "briefs", "them", 2, 1)
    assert "me" not in json.dumps(counts).replace("time", "") and limits.count(counts, "d2", "briefs", "me", 2, 1)


def test_a_use_can_be_given_back():
    counts = limits.undo(limits.count({}, "d1", "briefs", "me", 1, 1), "d1", "briefs", "me")
    assert limits.count(counts, "d1", "briefs", "me", 1, 1) and limits.undo({}, "d1", "briefs", "me") == {}
    assert limits.Reached("x").kind == "limit" and setup.Problem("x", "site").kind == "site"


def test_an_address_is_counted_by_mailbox_and_never_shown():
    a = limits.code("s", "Al.Ex+news@Gmail.com")
    assert a == limits.code("s", "alex@gmail.com") and "alex" not in a
    assert a != limits.code("other", "alex@gmail.com") and limits.code("s", "al.ex@x.com") != limits.code("s", "alex@x.com")


def answer(stop="STOP"):
    form = {"title": "Plant opens", "bottom_line": "It cost $5 [1] and 99 GWh [7]. See https://bad.example/x", "themes": [{"heading": "A<b>", "text": "Yes [1]"}], "watch": []}

    async def web(url, **_):
        return 200, url, json.dumps({"usageMetadata": {"promptTokenCount": 1000, "candidatesTokenCount": 60, "thoughtsTokenCount": 40},
                                     "candidates": [{"finishReason": stop, "content": {"parts": [{"text": "Hm.", "thought": True}, {"text": json.dumps(form)}]}}]})
    return web


ARTICLES = [{"headline": "Plant <opens>", "url": "https://example.com/1", "date": "2026-12-01", "text": "It cost $5."}]


def test_brief_checks_the_ais_reply():
    written = asyncio.run(brief.write(answer(), "key", setup.check(FORM), ARTICLES))
    assert "[7]" not in written["bottom_line"] and "http" not in written["bottom_line"] and written["check"] == ["99"]
    assert written["tokens"] == 1100 and written["cost"] == round((1000 * .30 + 100 * 2.50) / 1e6, 4)
    page = send.page(written, "https://sift.test")
    assert "<b>A<b>" not in page and "Plant &lt;opens&gt;" in page


def test_an_unfinished_reply_is_not_used():
    with pytest.raises(setup.Problem):
        asyncio.run(brief.write(answer("MAX_TOKENS"), "key", setup.check(FORM), ARTICLES))


@pytest.mark.parametrize("status, reply", [(429, "{}"), (403, "{}"), (503, "{}"), (200, "{}"), (200, '{"promptFeedback": {"blockReason": "SAFETY"}}'),
                                           (200, '{"candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": "not json"}]}}]}')])
def test_any_refusal_becomes_a_plain_message(status, reply):
    async def web(url, **_):
        return status, url, reply
    with pytest.raises(setup.Problem):
        asyncio.run(brief.write(web, "key", setup.check(FORM), ARTICLES))


def test_long_articles_are_trimmed_to_the_topic():
    text = "Opening.\n" + "\n".join("word " * 100 for _ in range(9)) + "\nThe iron-air part."
    short = brief.trim(text, ["iron-air"])
    assert len(short.split()) <= brief.MAX_WORDS and "iron-air part" in short and short.startswith("Opening")

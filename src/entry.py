"""The website's front door. Pages come straight from /public; only the demo form reaches this code."""
import asyncio
import json
import time
import uuid
from datetime import datetime, timezone

from workers import DurableObject, Response, WorkerEntrypoint, fetch

import brief
import find
import limits
import send
import setup

JOB_MINUTES = 15


async def web(url, method="GET", headers=None, body=None):
    """Every request Sift makes to the outside goes through here. Returns (status, final address, text)."""
    options = {"method": method, "headers": headers or {}}
    if body is not None:
        options["body"] = body
    try:
        answer = await asyncio.wait_for(fetch(url, **options), 90)
        text = await answer.string()
    except Exception as e:
        raise setup.Problem("That website or service did not answer. Please try again in a minute.") from e
    return answer.status, answer.url or url, text


class Default(WorkerEntrypoint):
    async def fetch(self, request):
        path = "/" + request.url.split("://", 1)[-1].partition("/")[2].split("?")[0]
        host = request.url.split("://", 1)[-1].split("/")[0]
        if path not in ("/api/status", "/api/find", "/api/write"):
            return Response("Not found", status=404)
        if path != "/api/status":
            origin = (request.headers.get("origin") or "").split("://")[-1]
            if str(request.method) != "POST" or origin != host:
                return reply({"error": "Please use the form on the demo page."}, 403)
        body = await request.text() if path != "/api/status" else ""
        if len(body) > 5000:
            return reply({"error": "That is too much text for the demo."}, 413)
        visitor = request.headers.get("cf-connecting-ip") or "local"
        desk = self.env.DESK.get(self.env.DESK.idFromName("desk"))
        return reply(json.loads(await desk.handle(path, body, visitor, f"https://{host}")))


def reply(data, status=200):
    if "error" in data and status == 200:
        status = 400
    return Response(json.dumps(data), status=status,
                    headers={"content-type": "application/json", "cache-control": "no-store"})


class Desk(DurableObject):
    """Does the work. The form's answers stay in memory for a few minutes; only counts are stored."""

    def __init__(self, ctx, env):
        self.ctx, self.env = ctx, env
        self.jobs, self.pages, self.counts = {}, {}, None
        self.secret, self.emails = "", {}

    def setting(self, name, default=""):
        return str(getattr(self.env, name, None) or default).strip()

    async def handle(self, path, body, visitor, site):
        try:
            if path == "/api/status":
                return json.dumps({"ai": bool(self.setting("GEMINI_API_KEY")), "email": bool(self.setting("RESEND_API_KEY"))})
            data = json.loads(body)
            if not isinstance(data, dict):
                raise ValueError
            work = self.find if path == "/api/find" else self.write
            return json.dumps(await work(data, visitor, site))
        except setup.Problem as e:
            return json.dumps({"error": str(e), "kind": e.kind})
        except ValueError:
            return json.dumps({"error": "The form's answers could not be read. Please reload the page and try again."})

    async def find(self, data, visitor, site):
        """Workflows 1 and 2: check the form, read the site's headlines, keep the relevant ones."""
        wish = setup.check(data)
        await self.had(wish["email"])                            # refused here, before anything is read
        # Websites that fail don't touch the brief limits. This roomy one only keeps the form from being used to pester websites.
        await self.spend("searches", visitor, 500, 40)
        try:
            found = await find.look(web, wish, site, self.pages)
        except setup.Problem as e:
            raise setup.Problem(str(e), "site") from e
        now = time.time()
        self.jobs = {k: j for k, j in self.jobs.items() if now - j["at"] < JOB_MINUTES * 60}
        job = uuid.uuid4().hex
        self.jobs[job] = {"at": now, "wish": wish, "articles": found["matches"]}
        shown = [{"headline": a["headline"], "url": a["url"], "date": a["date"]} for a in found["matches"]]
        return {"job": job, "checked": found["checked"], "matches": shown, "others": found["others"], "how": found["how"]}

    async def write(self, data, visitor, site):
        """Workflows 3 and 4: write the brief from the chosen articles, then email it."""
        job = self.jobs.get(str(data.get("job")))
        if not job or not job["articles"]:
            raise setup.Problem("That search has expired. Please press the button again.")
        key = self.setting("GEMINI_API_KEY")
        if not key:
            return {"sample": True}
        del self.jobs[str(data["job"])]                          # one brief per search
        wish = job["wish"]
        address = await self.had(wish["email"])                  # and again here, before the AI costs anything
        await self.add(address, 1)
        try:
            await self.spend("briefs", visitor, int(self.setting("BRIEFS_PER_DAY", "20")), int(self.setting("BRIEFS_PER_VISITOR", "3")))
            try:
                written = await brief.write(web, key, wish, job["articles"])
            except brief.NotBilled:
                self.counts = limits.undo(self.counts, datetime.now(timezone.utc).date().isoformat(), "briefs", visitor)
                await self.ctx.storage.put("counts", json.dumps(self.counts))
                raise
        except Exception:
            await self.add(address, -1)                          # no brief, so it doesn't count
            raise
        written["email"] = "off"
        if self.setting("RESEND_API_KEY"):
            try:
                await send.send(web, self.setting("RESEND_API_KEY"), self.setting("EMAIL_FROM"), wish, written, site)
                written["email"] = "sent"
            except setup.Problem:
                written["email"] = "failed"
        return written

    async def had(self, email):
        """Refuses an address that has had all its briefs, ever. Returns the code it is counted by."""
        if not self.secret:
            saved = await self.ctx.storage.get("secret")
            self.secret = self.secret or saved or uuid.uuid4().hex
            if not saved:
                await self.ctx.storage.put("secret", self.secret)
        address = limits.code(self.secret, email)
        if address not in self.emails:
            saved = int(await self.ctx.storage.get(address) or 0)
            self.emails.setdefault(address, saved)
        most = int(self.setting("BRIEFS_PER_EMAIL", "2"))
        if self.emails[address] >= most:
            raise limits.Reached(f"This email address has already had its {most} demo {'brief' if most == 1 else 'briefs'}.")
        return address

    async def add(self, address, change):
        self.emails[address] += change
        await self.ctx.storage.put(address, self.emails[address])

    async def spend(self, what, who, per_day, each):
        """Count one use against today's limits. Who is stored only as a one-way code, and is forgotten the next day."""
        today = datetime.now(timezone.utc).date().isoformat()
        if self.counts is None:
            self.counts = json.loads(await self.ctx.storage.get("counts") or "{}")
        self.counts = limits.count(self.counts, today, what, who, per_day, each)
        await self.ctx.storage.put("counts", json.dumps(self.counts))

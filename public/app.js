{
const $ = id => document.getElementById(id);
const safe = t => String(t ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const day = d => d ? new Date(d + "T12:00").toLocaleDateString("en-US", { month: "long", day: "numeric", year: "numeric" }) : "";

// Pages ---------------------------------------------------------------------------
const views = ["home", "demo", "how"];
function show() {
  const now = views.includes(location.hash.slice(1)) ? location.hash.slice(1) : "home";
  for (const v of views) $(v).hidden = v !== now;
  document.title = { home: "sift: Get the insight, without the noise.", demo: "Try a sample brief: sift", how: "How it works: sift" }[now];
  scrollTo(0, 0);
}
addEventListener("hashchange", show);
show();

// Demo: keywords --------------------------------------------------------------------
let keywords = [];
function chips() {
  for (const old of $("chips").querySelectorAll(".chip")) old.remove();
  $("keyword").insertAdjacentHTML("beforebegin", keywords.map((k, i) => `<span class="chip">${safe(k)}<button type="button" data-drop="${i}" aria-label="Remove ${safe(k)}">&times;</button></span>`).join(""));
  $("count").textContent = `${keywords.length}/3`;
  $("keyword").disabled = keywords.length > 2;
  $("keyword").placeholder = keywords.length > 2 ? "3 keywords added" : keywords.length ? "Add another..." : "iron-air, sodium-ion...";
}
function add(text) {
  for (const k of text.split(",").map(k => k.trim()).filter(Boolean))
    if (keywords.length < 3 && !keywords.some(old => old.toLowerCase() === k.toLowerCase())) keywords.push(k);
  $("keyword").value = ""; chips();
}
$("keyword").addEventListener("keydown", e => {
  if (e.key === "Enter" || e.key === ",") { if (e.key === "," || e.target.value.trim()) { e.preventDefault(); add(e.target.value); } }
  else if (e.key === "Backspace" && !e.target.value && keywords.length) { keywords.pop(); chips(); }
});
$("keyword").addEventListener("input", e => { if (e.target.value.includes(",")) add(e.target.value); });
$("form").addEventListener("click", e => {
  const b = e.target.closest("button");
  if (b?.dataset.key) add(b.dataset.key);
  if (b?.dataset.drop) { keywords.splice(b.dataset.drop, 1); chips(); $("keyword").focus(); }
  if (e.target === $("chips")) $("keyword").focus();
});

// Demo: the brief ---------------------------------------------------------------------
const steps = [];
function step(title, state, more = "") {
  const old = steps.find(s => s.title === title);
  old ? Object.assign(old, { state, more: more || (old.state === "now" ? "" : old.more) }) : steps.push({ title, state, more });
  $("steps").innerHTML = steps.map(s => `<li class="${s.state}"><b>${safe(s.title)}</b>${s.more}</li>`).join("");
}
const kept = list => step(`Kept ${list.length} ${list.length === 1 ? "match" : "matches"}`, "done", `<ul>${list.map(a => `<li><a href="${safe(a.url)}" title="${safe(a.headline)}" target="_blank" rel="noopener">${safe(a.headline)}</a></li>`).join("")}</ul>`);
const wait = ms => new Promise(done => setTimeout(done, ms));
function note(text) { $("note").textContent = text; $("note").hidden = !text; }
// The brief is drawn exactly as src/send.py builds the email, so change both together.
const LINK = `style="color:#00625d" target="_blank" rel="noopener"`, H2 = `style="font-size:17px;line-height:24px;color:#0a0a0a;margin:24px 0 8px"`;
function cite(text, sources) {
  return safe(text).replace(/\[(\d+)\]/g, (all, n) => { const s = sources.find(s => s.n == n); return s ? `<a href="${safe(s.url)}" ${LINK}>[${n}]</a>` : ""; });
}
function draw(b, to) {
  const s = b.sources;
  $("to").textContent = to; $("subject").textContent = `Sift: ${b.title}`;
  $("brief").innerHTML = `<h1 style="font-size:24px;line-height:30px;letter-spacing:-.02em;color:#0a0a0a;margin:0 0 16px">${safe(b.title)}</h1>`
    + `<div style="background:#e4fbf9;border-left:3px solid #00dcd1;padding:16px 18px;font-size:17px;line-height:26px;margin:0 0 20px;color:#0a0a0a"><b>Bottom line</b><br>${cite(b.bottom_line, s)}</div>`
    + b.themes.map(t => `<p style="margin:0 0 14px"><b>${safe(t.heading)}.</b> ${cite(t.text, s)}</p>`).join("")
    + (b.watch.length ? `<h2 ${H2}>What to watch</h2><ul style="margin:0;padding-left:20px">${b.watch.map(w => `<li>${cite(w, s)}</li>`).join("")}</ul>` : "")
    + (b.check.length ? `<p style="font-size:14px;color:#66666e">Not found in the articles, so check before using: ${safe(b.check.join(", "))}</p>` : "")
    + `<h2 ${H2}>Top insights</h2><ol style="font-size:14px;line-height:22px;padding-left:20px">${s.map(a => `<li><a href="${safe(a.url)}" ${LINK}>${safe(a.headline)}</a> <span style="color:#66666e">${day(a.date)}</span></li>`).join("")}</ol>`
    + `<p style="font-size:13px;line-height:20px;color:#66666e">AI wrote this brief from the articles above. Someone typed this address into the Sift demo at ${safe(location.host)}. If it wasn't you, ignore this email. Sift sends nothing more on its own.</p>`;
  $("brief").hidden = false;
}
// The example brief only shows for the suggested website with the keyword it is about.
const EXAMPLE = "To see an example, use ess-news.com with the keyword iron-air.";
const suggested = site => site.toLowerCase().replace(/^www\./, "") === SAMPLE.website && keywords.some(k => k.toLowerCase() === SAMPLE.keywords);
function sample(why) { note(why); $("status").textContent = "Sample, not sent"; draw(SAMPLE, "you@company.com"); }
function none(why) { note(`${why} ${EXAMPLE}`); $("status").textContent = "No brief yet"; }
function popup(address, small = "") {
  $("sent-to").textContent = address; $("sent-note").textContent = small; $("sent-note").hidden = !small;
  $("sent").showModal();
}
$("sent").addEventListener("click", e => { if (e.target === $("sent")) $("sent").close(); });
// Shown when a website can't be read or nothing matches. Only list pairs you have seen work.
const SUGGESTIONS = [["ess-news.com", "iron-air"], ["ess-news.com", "sodium-ion"], ["ess-news.com", "data center"]];
function offer(site = "", tried = []) {
  const list = SUGGESTIONS.filter(([s, k]) => !(s === site.toLowerCase().replace(/^www\./, "") && tried.some(t => t.toLowerCase() === k)));
  $("offer").innerHTML = `Try: ${list.map(([s, k]) => `<button type="button" data-site="${s}" data-word="${k}">${s} + ${k}</button>`).join(" ")} <button type="button" data-sample>See a sample brief</button>`;
  $("offer").hidden = false;
}
$("offer").addEventListener("click", e => {
  const b = e.target.closest("button");
  if (!b) return;
  if ("sample" in b.dataset) { $("steps").hidden = $("offer").hidden = true; return sample("This is a sample brief about iron-air batteries, not a result for your website."); }
  $("website").value = b.dataset.site; keywords = [b.dataset.word]; $("keyword").value = ""; chips();
  $("form").requestSubmit();
});
function wrong(text, field) { $("error").textContent = text; $("error").hidden = !text; field?.focus(); }

async function ask(path, data) {
  let answer;
  try { answer = await fetch(path, data && { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(data) }); }
  catch { throw { offline: true }; }
  if (!(answer.headers.get("content-type") || "").includes("json")) throw { offline: answer.status === 404 || answer.status === 405 || answer.ok, message: "The demo is having trouble. Please try again later." };
  const got = await answer.json();
  if (got.error) throw { message: got.error, kind: got.kind };
  return got;
}

$("form").addEventListener("submit", async event => {
  event.preventDefault();
  if ($("keyword").value.trim()) add($("keyword").value);
  const data = { email: $("email").value.trim(), website: $("website").value.trim(), keywords: keywords.join(", "), model: document.querySelector("[name=model]:checked").value };
  const site = data.website.replace(/^https?:\/\//i, "").replace(/\/.*$/, "");
  if (!/^\S+@\S+\.\S+$/.test(data.email)) return wrong("Please enter a valid email address (e.g. name@company.com).", $("email"));
  if (!site.includes(".")) return wrong("Please enter a valid website domain (e.g. ess-news.com).", $("website"));
  if (!keywords.length) return wrong("Please add at least one keyword (up to 3).", $("keyword"));
  wrong(""); guide(-1);
  steps.length = 0; note(""); $("offer").hidden = true; $("brief").hidden = true; $("steps").hidden = $("progress").hidden = false; $("send").disabled = true;
  $("to").textContent = data.email; $("subject").textContent = "Sift: ..."; $("status").textContent = "Working on it";
  const reading = `Reading ${site}`, writing = "Writing the brief", sending = "Emailing it to you";
  let now = reading;
  step(reading, "now", "Up to a minute.");
  if (innerWidth < 1000) $("mail").scrollIntoView({ behavior: matchMedia("(prefers-reduced-motion:reduce)").matches ? "auto" : "smooth" });
  try {
    const found = await ask("/api/find", data);
    step(reading, "done", `${found.checked} ${found.checked === 1 ? "article" : "articles"} checked.`);
    if (!found.matches.length) {
      step("Nothing matched this time", "done", `No AI used.${found.others.length ? ` The site's headlines include:<ul>${found.others.map(h => `<li>${safe(h)}</li>`).join("")}</ul>` : ""}`);
      $("status").textContent = "No brief this time";
      note("This didn't use up a brief. Try a broader keyword, or another website.");
      return offer(site, keywords);
    }
    kept(found.matches);
    now = writing; step(writing, "now");
    const written = await ask("/api/write", { job: found.job });
    if (written.sample) {
      step(writing, "done", "The AI isn't connected yet.");
      return suggested(site) ? sample("The articles above are your real results. The AI isn't connected yet, so the brief below is a sample, and no email was sent.")
        : none("The articles above are your real results. The AI isn't connected yet, so no brief was written and no email was sent.");
    }
    step(writing, "done", written.tokens ? `${written.tokens.toLocaleString("en-US")} tokens, ${written.cost < .01 ? "less than 1 cent" : "about $" + written.cost.toFixed(2)}.` : ""); draw(written, data.email); $("status").textContent = "Generated just now";
    const mail = { sent: ["done", `Sent to ${safe(data.email)}.`], off: ["bad", "Email isn't connected yet. Read it below."],
      failed: ["bad", "The email could not be sent. Read it below."] }[written.email];
    step(sending, ...mail);
    if (written.email === "sent") popup(data.email);
  } catch (problem) {
    if (problem.offline) {
      if (!suggested(site)) { $("steps").hidden = true; none("This is a preview of the site, so it can't read websites or send emails."); offer(site, keywords); }
      else {
        // The preview has no server, so it plays the same steps with the sample's own articles.
        note("This is a preview of the site, so these steps and the brief are a sample.");
        await wait(1100); step(reading, "done");
        kept(SAMPLE.sources); await wait(1100);
        step(writing, "now"); await wait(1100); step(writing, "done");
        step(sending, "now"); await wait(900); step(sending, "done", "Not sent in this preview.");
        sample($("note").textContent); await wait(900);
        popup(data.email, "This is a preview, so no email was really sent.");
      }
    }
    else {
      const why = problem.message || "Something went wrong. Please try again.";
      step(now, "bad"); $("status").textContent = "Stopped"; note(why);
      if (problem.kind === "site") { note(`${why} This didn't use up a brief.`); offer(site, keywords); }
      if (problem.kind === "limit" || problem.kind === "ai") sample(`${why} Meanwhile, here is a sample brief about iron-air batteries.`);
    }
  } finally { $("send").disabled = false; }
});

// Demo: the guide -----------------------------------------------------------------------
const fields = [...document.querySelectorAll(".field")], tip = document.createElement("div");
tip.className = "tip"; tip.setAttribute("role", "status");
let at = -1, guided = false;
const ready = [() => /^\S+@\S+\.\S+$/.test($("email").value.trim()), () => $("website").value.includes("."), () => keywords.length || $("keyword").value.trim(), () => true];
const skipped = ["Please enter a valid email address first (e.g. name@company.com).", "Please enter a website first (e.g. ess-news.com).", "Please add at least one keyword first (up to 3)."];
function guide(n, focus = true) {
  at = n; tip.remove();
  fields.forEach((f, i) => f.classList.toggle("now", i === n));
  $("form").classList.toggle("guided", n >= 0); $("again").hidden = n >= 0;
  if (n < 0) return;
  const last = n === fields.length - 1;
  const use = fields[n].dataset.use;
  tip.innerHTML = `<p>${fields[n].dataset.tip}${use ? ` <button type="button" data-guide="use">Use ${use}</button>` : ""}</p><div><span>${n + 1} of ${fields.length}</span><button type="button" data-guide="end">${last ? "Close" : "Skip guide"}</button>${last ? "" : `<button type="button" data-guide="next">Next</button>`}</div>`;
  fields[n].append(tip);
  if (focus) fields[n].querySelector("input:checked, input, button").focus({ preventScroll: innerWidth > 1000 });
}
function next() {
  if (!ready[at]()) { tip.querySelector("p").textContent = skipped[at]; return fields[at].querySelector("input").focus(); }
  if (at === 2 && $("keyword").value.trim()) add($("keyword").value);
  guide(at + 1);
}
tip.addEventListener("click", e => { const what = e.target.dataset.guide; if (what === "use") { $("website").value = fields[at].dataset.use; next(); } if (what === "next") next(); if (what === "end") guide(-1); });
$("again").addEventListener("click", () => guide(0));
for (const box of [$("email"), $("website")]) box.addEventListener("keydown", e => { if (e.key === "Enter" && at >= 0) { e.preventDefault(); next(); } });
// The guide follows the visitor, but waits until a click is over: moving things mid-click would make the click miss.
let pressing = false;
function follow() { const n = fields.indexOf(document.activeElement.closest(".field")); if (!pressing && at >= 0 && n >= 0 && n !== at) guide(n, false); }
$("form").addEventListener("focusin", follow);
addEventListener("pointerdown", () => { pressing = true; });
for (const end of ["pointerup", "pointercancel"]) addEventListener(end, () => setTimeout(() => { pressing = false; follow(); }));
function welcome() { if (location.hash === "#demo" && !guided) { guided = true; guide(0, false); } }
addEventListener("hashchange", welcome); welcome();

// How it works: the diagram ---------------------------------------------------------
const nodes = [
  ["1", 20, 60, 190, ["1. Setup"], 1, "You choose the websites, keywords, AI model, language, how often Sift looks and how far back it goes. Setup is done through an easy form, not code or API keys, so anyone can use it regardless of coding knowledge."],
  ["q", 260, 60, 170, ["Does the site", "have a sitemap?"], 0, "A sitemap is a website's own list of its pages. If there is one, Sift doesn't have to go looking, which is faster and easier on the website."],
  ["2-1", 500, 10, 190, ["2-1. Read the", "sitemap or feed"], 1, "Sift takes the page list and keeps only the headlines at this point. The demo reads a feed, and for many news sites it uses the site's own search."],
  ["2-2", 500, 130, 190, ["2-2. Follow links,", "up to 5 levels"], 0, "Without a sitemap, Sift crawls the website, going up to five clicks deep from its homepage. It does this once, and after that it only looks at pages it hasn't seen."],
  ["duck", 760, 60, 170, ["Match headlines", "with DuckDB"], 1, "DuckDB quickly searches thousands of headlines by following a strict command: keep what matches your keywords. That makes it a better fit here than AI tools, which make their own judgments and are prone to leaving out relevant articles or including irrelevant ones. The demo does the same matching in plain Python, because it only has a few headlines."],
  ["pg", 970, 60, 170, ["PostgreSQL", "remembers"], 0, "Pages, articles, briefs and trends are stored for good. So nothing is read twice, and an old story can come back when a new one relates to it."],
  ["3", 970, 230, 170, ["3. Read articles,", "AI writes the brief"], 1, "Only now does Sift open the full articles and use AI. The brief starts with the bottom line, then gives the detail, with a link for every claim. The full version also compares the news with stored trends to point out shifts and anything unusual."],
  ["4", 970, 360, 170, ["4. Send", "the email"], 1, "The brief arrives by email at the time you chose. App notifications may come later."],
  ["a", 640, 230, 200, ["a. Weekly look back"], 0, "Once a week, AI looks back through what PostgreSQL has stored. It detects trends and new developments, then suggests the websites and keywords that keep your setup current."],
  ["b", 300, 230, 200, ["b. Review suggestions"], 0, "Each suggestion comes with a reason and a Yes or No. Nothing changes without your yes, and you can undo it later."]
];
// Two layouts: wide for computers, tall for phones and narrow windows, so the diagram never scrolls sideways.
const wide = {
  view: "0 0 1160 450", high: 70, at: Object.fromEntries(nodes.map(([id, x, y, w]) => [id, [x, y, w]])),
  lines: ["M210 95H256", "M430 95H465V45H496", "M430 95H465V165H496", "M690 45H725V95H756", "M690 165H725V95H756", "M930 95H966", "M1055 130V226", "M1055 300V356"],
  weekly: ["M970 265H844", "M640 265H504", "M300 265H115V134"],
  tags: [[436, 38, "Yes"], [436, 184, "No"], [125, 200, "Approved changes update setup"]], text: {}
};
const tall = {
  view: "0 0 380 800", high: 64,
  at: { 1: [80, 10, 200], q: [80, 108, 200], "2-1": [10, 222, 160], "2-2": [190, 222, 160], duck: [80, 336, 200], pg: [80, 434, 200], 3: [80, 532, 200], 4: [10, 646, 160], a: [190, 646, 160], b: [190, 730, 160] },
  lines: ["M180 74V104", "M180 172V197H90V218", "M180 172V197H270V218", "M90 286V311H180V332", "M270 286V311H180V332", "M180 400V430", "M180 498V528", "M180 596V621H90V642"],
  weekly: ["M180 621H270V642", "M270 710V726", "M350 762H367V42H284"],
  tags: [[52, 212, "Yes"], [286, 212, "No"], [10, 758, "Approved changes"], [10, 778, "update setup"]],
  text: { a: ["a. Weekly", "look back"], b: ["b. Review", "suggestions"] }
};
const narrow = matchMedia("(max-width:1000px)");
let picked = 0;
function chart() {
  const { view, high, at, lines, weekly, tags, text: other } = narrow.matches ? tall : wide;
  $("map").setAttribute("viewBox", view); $("map").classList.toggle("tall", narrow.matches);
  $("map").innerHTML = `<defs><marker id="tip" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0 0L10 5L0 10z" fill="#71717a"/></marker></defs>`
    + lines.map(d => `<path class="line" d="${d}" marker-end="url(#tip)"/>`).join("") + weekly.map(d => `<path class="line week" d="${d}" marker-end="url(#tip)"/>`).join("")
    + tags.map(([x, y, t]) => `<text class="tag" x="${x}" y="${y}">${t}</text>`).join("")
    + nodes.map(([id, , , , title, live], i) => {
      const [x, y, w] = at[id], text = other[id] || title;
      return `<g role="button" tabindex="0" data-i="${i}" aria-label="${title.join(" ")}"><rect class="box ${id === "pg" ? "store" : ""}" x="${x}" y="${y}" width="${w}" height="${high}" rx="8"/>`
        + text.map((t, n) => `<text x="${x + w / 2}" y="${y + high / 2 + 6 + (n - (text.length - 1) / 2) * 21}" text-anchor="middle">${t}</text>`).join("") + (live ? `<circle class="dot" cx="${x + w}" cy="${y}" r="6"/>` : "") + `</g>`;
    }).join("");
  pick($("map").querySelector(`[data-i="${picked}"]`));
}
function pick(g) {
  picked = +g.dataset.i;
  const [, , , , text, , about] = nodes[picked];
  for (const other of $("map").querySelectorAll("g")) other.setAttribute("aria-pressed", other === g);
  $("detail").innerHTML = `<h2>${text.join(" ")}</h2><p>${about}</p>`;
}
$("map").addEventListener("click", e => { const g = e.target.closest("g"); if (g) pick(g); });
$("map").addEventListener("keydown", e => { const g = e.target.closest("g"); if (g && (e.key === "Enter" || e.key === " ")) { e.preventDefault(); pick(g); } });
narrow.addEventListener("change", chart);
chart();
}

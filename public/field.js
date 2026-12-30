// The home page's moving picture. Every dot is a headline. A reader passes over the board, the noise shrinks away,
// and the three stories that fit light up and connect to their cards.
{
const LOOP = 13, SWEEP = 3.4, CLEAR = 10.6;             // seconds: one full round, the reader's pass, when new headlines arrive
const COLUMNS = 25, ROWS = 15;
const INK = "24,24,27", CYAN = "0,220,209";

const stage = document.getElementById("stage"), canvas = document.getElementById("field"), pen = canvas.getContext("2d");
const cards = [...stage.querySelectorAll(".card")];
const still = matchMedia("(prefers-reduced-motion:reduce)");
const clamp = x => Math.min(1, Math.max(0, x));
const ease = x => { x = clamp(x); return x * x * (3 - 2 * x); };
const out = x => 1 - (1 - clamp(x)) ** 3;
const PITCH = .5, sin = Math.sin(PITCH), cos = Math.cos(PITCH), FAR = 26;

let W = 0, H = 0, cx = 0, cy = 0, zoom = 0, yaw = 0, ends = [], picks = [], hover = -1, glow = [0, 0, 0], mouse = [0, 0], lean = [0, 0], start = 0, frame = 0, seen = true;

const dots = [];
for (let j = 0; j < ROWS; j++) for (let i = 0; i < COLUMNS; i++) {
  const u = i - (COLUMNS - 1) / 2, v = (ROWS - 1) / 2 - j;
  dots.push({ u, v, late: ((i * 7 + j * 13) % 17) / 17, edge: 1 - ease((Math.hypot(u / 12.6, v / 7.8) - .5) / .5) });
}

function project(u, v, h = 0) {
  const x = u * Math.cos(yaw) - v * Math.sin(yaw), z = u * Math.sin(yaw) + v * Math.cos(yaw);
  const s = zoom * FAR / (FAR + z * cos - h * sin);
  return { x: cx + x * s, y: cy - (h * cos + z * sin) * s, s };
}
function size() {
  const box = canvas.getBoundingClientRect(), ratio = Math.min(devicePixelRatio || 1, 2);
  if (!box.width) return;
  W = box.width; H = box.height;
  canvas.width = Math.round(W * ratio); canvas.height = Math.round(H * ratio); pen.setTransform(ratio, 0, 0, ratio, 0, 0);
  ends = cards.map(c => { const r = c.getBoundingClientRect(); return { x: r.left - box.left, y: r.top - box.top + r.height / 2 }; });
  const small = W < 520;
  zoom = small ? W / 16 : W / 21; cx = W * .5; cy = H - (small ? 40 : 100) - zoom * 4.6;
  yaw = -.42;
  // Pick three dots, left to right for the cards top to bottom, so that no line crosses another.
  const left = Math.min(...ends.map(e => e.x));
  picks = [[.36, .45], [.56, -.05], [.76, .5]].map(([fx, fy]) => {
    const x = small ? left * (fx * 1.05 + .06) : left * fx, y = cy - fy * zoom * 3;
    return dots.reduce((a, b) => { const p = project(b.u, b.v), q = project(a.u, a.v); return Math.hypot(p.x - x, p.y - y) < Math.hypot(q.x - x, q.y - y) ? b : a; });
  });
}
function disc(p, r, fill) { pen.beginPath(); pen.ellipse(p.x, p.y, r * p.s, r * p.s * sin * 1.08, 0, 0, 7); pen.fillStyle = fill; pen.fill(); }

function draw(time) {
  const t = time % LOOP, sweepAt = -14 + 28 * (t / SWEEP);
  yaw = -.42 + (still.matches ? 0 : Math.sin(time * .16) * .05) + lean[0] * .06;
  pen.clearRect(0, 0, W, H);

  for (const d of dots) {
    const n = picks.indexOf(d), passed = ((d.u + 14) / 28) * SWEEP;
    const gone = ease((t - passed) / .7) * (1 - ease((t - CLEAR - d.late * 1.5) / .8));
    const p = project(d.u, d.v), side = clamp(Math.min(p.x, W - p.x) / 70);
    if (n >= 0) continue;
    {
      const near = still.matches ? 0 : Math.exp(-(((d.u - sweepAt) / .9) ** 2)) * (t < SWEEP ? 1 : 0);
      disc(p, .38 - gone * .29 + near * .05, `rgba(${INK},${(.8 - gone * .52) * d.edge * side})`);
    }
  }

  if (t < SWEEP && !still.matches) {                     // the reader
    const a = project(sweepAt, 7.6), b = project(sweepAt, -7.6), fade = Math.sin(Math.PI * t / SWEEP);
    const g = pen.createLinearGradient(a.x, a.y, b.x, b.y);
    g.addColorStop(0, `rgba(${CYAN},0)`); g.addColorStop(.25, `rgba(${CYAN},${fade})`); g.addColorStop(.75, `rgba(${CYAN},${fade})`); g.addColorStop(1, `rgba(${CYAN},0)`);
    pen.beginPath(); pen.moveTo(a.x, a.y); pen.lineTo(b.x, b.y); pen.strokeStyle = g; pen.lineWidth = 1.75; pen.stroke();
  }

  picks.forEach((d, n) => {
    const from = ((d.u + 14) / 28) * SWEEP + .5 + n * .28, leave = ease((t - CLEAR + .7) / .7);
    const on = ease((t - from + .5) / .6) * (1 - leave), reach = ease((t - from) / 1.5) * (1 - leave);
    glow[n] += ((hover === n) - glow[n]) * .12;
    if (reach > .97) cards[n].classList.add("in");
    const strong = hover < 0 || hover === n ? 1 : .3, foot = project(d.u, d.v), top = project(d.u, d.v, on * .55), end = ends[n];
    disc(foot, .38, on > 0 ? `rgba(${INK},${.8 - on * .68})` : `rgba(${INK},.8)`);
    if (on <= 0) return;
    if (reach > 0) {                                     // straight up, around one corner, across to the card
      const bend = 12, up = top.y - end.y - bend, across = end.x - top.x - bend, whole = up + across + bend * 1.57;
      pen.beginPath(); pen.moveTo(top.x, top.y); pen.lineTo(top.x, end.y + bend); pen.arcTo(top.x, end.y, top.x + bend, end.y, bend); pen.lineTo(end.x, end.y);
      pen.setLineDash([whole, whole]); pen.lineDashOffset = whole * (1 - reach);
      pen.lineWidth = 1.6 + glow[n] * .7; pen.strokeStyle = `rgba(${CYAN},${strong})`; pen.stroke(); pen.setLineDash([]);
    }
    disc(top, .4 + glow[n] * .08, `rgba(${CYAN},${on * (.35 + .65 * strong)})`);
  });
}
function tick(now) {
  frame = 0;
  if (!seen || document.hidden || !W || still.matches) return;
  start ||= now;
  lean = lean.map((x, i) => x + (mouse[i] - x) * .04);
  draw((now - start) / 1000);
  frame = requestAnimationFrame(tick);
}
function go() {
  size();
  if (!W) return;
  if (still.matches) { cards.forEach(c => c.classList.add("in")); draw(9); }
  else frame ||= requestAnimationFrame(tick);
}
new ResizeObserver(go).observe(stage);
new IntersectionObserver(([e]) => { seen = e.isIntersecting; if (seen) go(); }).observe(stage);
document.addEventListener("visibilitychange", go); still.addEventListener("change", go); document.fonts?.ready.then(go);
cards.forEach((c, n) => { c.addEventListener("pointerenter", () => hover = n); c.addEventListener("pointerleave", () => hover = -1); });
addEventListener("pointermove", e => { if (e.pointerType === "mouse") mouse = [e.clientX / innerWidth * 2 - 1, 0]; });
}

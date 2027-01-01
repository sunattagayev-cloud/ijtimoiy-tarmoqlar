"use strict";

/* ------------------------------------------------------------------ 1. Ma'lumot */

const D = JSON.parse(document.getElementById("data").textContent);
const A = D.accounts;
const X = D.posts;
const DAY_MIN = 1440;
const MS_DAY = 86400000;
const BASE = Date.parse(D.meta.base + "T00:00:00Z");
const LAST = Date.parse(D.meta.day + "T00:00:00Z");
const LAST_INDEX = Math.round((LAST - BASE) / MS_DAY);

const PLATFORM_NAMES = { telegram: "Telegram", youtube: "YouTube", instagram: "Instagram", facebook: "Facebook" };
const PLATFORMS = D.meta.platforms.map((id, i) => ({ id, i, name: PLATFORM_NAMES[id] || id, color: `var(--p${i})` }));
const TYPE_NAMES = {
  text: "Matn", photo: "Rasm", video: "Video", album: "Albom", reel: "Reels", live: "Jonli efir", poll: "So‘rovnoma",
  document: "Hujjat", audio: "Audio", video_note: "Dumaloq video", link: "Havola", app_only: "Faqat ilovada ochiladi", other: "Boshqa",
};
const KIND_NAMES = { bot: "bot", group: "guruh", user: "shaxsiy profil" };
const STATUS = {
  ok: "Olindi", partial: "Qisman olindi", no_data: "Ochiq statistikasi yo‘q", not_found: "Havola ishlamaydi",
  blocked: "Sayt rad etdi", error: "Texnik xato", "": "Hali yig‘ilmagan",
};
const MONTHS = ["yanvar", "fevral", "mart", "aprel", "may", "iyun", "iyul", "avgust", "sentabr", "oktabr", "noyabr", "dekabr"];
const WEEKDAYS = ["Dushanba", "Seshanba", "Chorshanba", "Payshanba", "Juma", "Shanba", "Yakshanba"];
const WEEKDAYS_SHORT = ["Du", "Se", "Ch", "Pa", "Ju", "Sh", "Ya"];

const median = (values) => {
  if (!values.length) return null;
  const s = values.slice().sort((a, b) => a - b), m = s.length >> 1;
  return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2;
};

const collected = A.st.map((s) => s !== "");
const livePlatforms = PLATFORMS.map((p) => A.p.some((v, i) => v === p.i && collected[i]));
const orgsOfAccount = A.p.map(() => []);
D.orgs.forEach((o, i) => { o.i = i; o.a.forEach((a) => orgsOfAccount[a].push(i)); });
const dayOf = X.t.map((t) => Math.floor(t / DAY_MIN));
const topText = new Map(D.top.i.map((post, k) => [post, k]));

/* Har hisobning odatdagi posti: shu hisob postlari ko'rishlarining medianasi. */
const typical = (values) => {
  const lists = A.p.map(() => []);
  X.a.forEach((a, i) => { if (values[i] >= 0 && dayOf[i] < LAST_INDEX) lists[a].push(values[i]); });
  return lists.map((l) => (l.length >= 5 ? median(l) : null));
};
const typicalViews = typical(X.v), typicalLikes = typical(X.l);
const indexIn = (values, usual) => (i) => (usual[X.a[i]] && values[i] >= 0 ? values[i] / usual[X.a[i]] : null);
const viewIndex = indexIn(X.v, typicalViews), likeIndex = indexIn(X.l, typicalLikes);
/* Instagram ko'rishlarni faqat Reels uchun beradi, Facebook umuman bermaydi: faqat shular tanlansa,
   vaqt va formatlar reaksiyalar bo'yicha solishtiriladi. */
const byLikes = () => [...state.platforms].every((p) => ["instagram", "facebook"].includes(PLATFORMS[p].id));
const postIndex = (i) => (byLikes() ? likeIndex(i) : viewIndex(i));
const verb = () => (byLikes() ? "reaksiya olgan" : "ko‘rilgan");

/* ------------------------------------------------------------------ 2. Yozuv va DOM */

const NB = "\u202f";
const grouped = (n) => Math.round(n).toString().replace(/\B(?=(\d{3})+$)/g, NB);
const decimal = (n, d) => (d ? n.toFixed(d).replace(/\.?0+$/, "") : n.toFixed(0)).replace(".", ",");
function short(n) {
  if (n === null || n === undefined) return "–";
  const abs = Math.abs(n);
  if (abs >= 999500) return decimal(n / 1e6, abs >= 1e7 ? 1 : 2) + NB + "mln";
  if (abs >= 10000) return decimal(n / 1e3, abs >= 1e5 ? 0 : 1) + NB + "ming";
  return grouped(n);
}
const full = (n) => (n === null || n === undefined ? "–" : grouped(n));
const percent = (n) => (n === null || n === undefined ? "–" : decimal(n, n >= 10 ? 0 : n >= 1 ? 1 : 2) + "%");
const times = (n) => (n >= 1000 ? grouped(n) : decimal(n, n >= 10 ? 0 : 1)) + "×";
/* Odatdagi postga nisbatan: kichik farq foizda, kattasi barobarda. */
function relative(n) {
  if (n >= 2) return times(n);
  const change = Math.round((n - 1) * 100);
  return change === 0 ? "teng" : (change > 0 ? "+" : "−") + Math.abs(change) + "%";
}
const signed = (n) => (n > 0 ? "+" : n < 0 ? "−" : "") + short(Math.abs(n));
const dateOf = (index) => new Date(BASE + index * MS_DAY);
const dayLabel = (index) => { const d = dateOf(index); return `${d.getUTCDate()}-${MONTHS[d.getUTCMonth()]}`; };
const isoLabel = (iso) => { const [, m, d] = iso.split("-").map(Number); return `${d}-${MONTHS[m - 1]}`; };
const weekday = (index) => (dateOf(index).getUTCDay() + 6) % 7;
const clock = (t) => { const m = t % DAY_MIN; return `${String(Math.floor(m / 60)).padStart(2, "0")}:${String(m % 60).padStart(2, "0")}`; };

function h(tag, props, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props || {})) {
    if (value === null || value === undefined || value === false) continue;
    if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
    else if (key === "style") for (const [k, v] of Object.entries(value)) node.style.setProperty(k, v);
    else if (key === "class") node.className = value;
    else node.setAttribute(key, value === true ? "" : value);
  }
  node.append(...children.flat(3).filter((c) => c !== null && c !== undefined && c !== false));
  return node;
}
function s(tag, attrs, ...children) {
  const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [key, value] of Object.entries(attrs || {})) node.setAttribute(key, value);
  node.append(...children.flat().filter((c) => c !== null && c !== undefined));
  return node;
}
const swatch = (color) => h("i", { style: { "--c": color }, "aria-hidden": "true" });
const still = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
const safeUrl = (url) => (/^https:\/\//.test(url) ? url : null);
const plainKey = (text) => text.toLowerCase().replace(/[‘’'`ʻ]/g, "").replace(/ё/g, "е");

/* Sonlar va ustunlar oldingi holatidan yangisiga silliq o'tadi. */
const memory = new Map();
function tween(key, target, draw, duration = 650) {
  const before = memory.get(key);
  const from = before && before.length === target.length ? before : target.map(() => 0);
  memory.set(key, target);
  if (still() || document.hidden) return draw(target);
  const start = performance.now();
  (function frame(now) {
    const p = Math.min(1, Math.max(0, (now - start) / duration)), e = 1 - Math.pow(1 - p, 4);
    if (memory.get(key) !== target) return;
    draw(p === 1 ? target : target.map((v, i) => from[i] + (v - from[i]) * e));
    if (p < 1) requestAnimationFrame(frame);
  })(start);
}
/* Kenglik 0 dan haqiqiy qiymatga o'sishi uchun keyingi kadrda beriladi. */
function grow(root) {
  const bars = root.querySelectorAll("[data-w]");
  const apply = () => bars.forEach((b) => { b.hidden = !Number(b.dataset.w); b.style.setProperty("--w", b.dataset.w + "%"); });
  if (still()) apply(); else requestAnimationFrame(() => requestAnimationFrame(apply));
}

/* ------------------------------------------------------------------ 3. Ko'chma izoh */

const tip = document.getElementById("tip");
function showTip(x, y, title, rows = [], foot = "") {
  tip.replaceChildren(h("b", null, title), ...rows.map(([label, value, color]) =>
    h("div", null, h("span", null, color ? swatch(color) : null, label), h("strong", null, value))), foot);
  tip.hidden = false;
  const box = tip.getBoundingClientRect();
  const left = Math.min(innerWidth - box.width - 8, Math.max(8, x + 14));
  const top = y + 18 + box.height > innerHeight ? y - box.height - 12 : y + 18;
  tip.style.transform = `translate(${Math.round(left)}px, ${Math.round(Math.max(8, top))}px)`;
}
const hideTip = () => { tip.hidden = true; };
addEventListener("scroll", hideTip, { passive: true, capture: true });
function withTip(node, content) {
  const open = (x, y) => showTip(x, y, ...content());
  node.addEventListener("pointermove", (e) => open(e.clientX, e.clientY));
  node.addEventListener("pointerleave", hideTip);
  node.addEventListener("focus", () => { const b = node.getBoundingClientRect(); open(b.left + b.width / 2, b.bottom); });
  node.addEventListener("blur", hideTip);
  return node;
}

/* ------------------------------------------------------------------ 4. Holat va tanlov */

const VIEWS = [["umumiy", "Umumiy"], ["reyting", "Reyting"], ["kontent", "Kontent"], ["taqqoslash", "Taqqoslash"], ["holat", "Ma’lumot holati"]];
const PERIODS = [[1, "Oxirgi kun"], [7, "7 kun"], [30, "30 kun"], [90, "90 kun"]];
const state = {
  view: "umumiy", period: 30, platforms: new Set(PLATFORMS.filter((p) => livePlatforms[p.i]).map((p) => p.i)), sector: -1,
  measure: "posts", leader: "views", heat: "index", top: "views", sort: ["followers", -1], picks: null,
};
function readHash() {
  const [view, query] = location.hash.slice(1).split("?");
  if (VIEWS.some(([id]) => id === view)) state.view = view;
  const q = new URLSearchParams(query || "");
  const period = Number(q.get("davr"));
  if (PERIODS.some(([n]) => n === period)) state.period = period;
  if (q.has("tarmoq")) {
    const ids = q.get("tarmoq").split(",");
    const chosen = PLATFORMS.filter((p) => ids.includes(p.id) && livePlatforms[p.i]).map((p) => p.i);
    if (chosen.length) state.platforms = new Set(chosen);
  }
  const sector = Number(q.get("soha") || 0) - 1;
  state.sector = sector >= 0 && sector < D.meta.sectors.length ? sector : -1;
  if (q.has("org")) {
    const picks = q.get("org").split(",").map(Number).filter((n) => D.orgs[n]);
    if (picks.length) state.picks = picks.slice(0, 4);
  }
}
function writeHash() {
  const q = new URLSearchParams();
  if (state.period !== 30) q.set("davr", state.period);
  const live = PLATFORMS.filter((p) => livePlatforms[p.i]);
  if (state.platforms.size !== live.length) q.set("tarmoq", live.filter((p) => state.platforms.has(p.i)).map((p) => p.id).join(","));
  if (state.sector >= 0) q.set("soha", state.sector + 1);
  if (state.view === "taqqoslash" && state.picks) q.set("org", state.picks.join(","));
  const text = decodeURIComponent(q.toString());
  history.replaceState(null, "", "#" + state.view + (text ? "?" + text : ""));
}

const span = () => ({ from: Math.max(0, LAST_INDEX - state.period + 1), to: LAST_INDEX, days: state.period });

const emptyTotals = () => ({ n: 0, v: 0, vn: 0, l: 0, ln: 0, c: 0, cn: 0, ef: 0, last: -1 });
function addPost(t, i) {
  t.n++;
  if (X.v[i] >= 0) { t.v += X.v[i]; t.vn++; }
  if (X.l[i] >= 0) { t.l += X.l[i]; t.ln++; if (A.f[X.a[i]] > 0) t.ef += A.f[X.a[i]]; }
  if (X.c[i] >= 0) { t.c += X.c[i]; t.cn++; }
  if (X.t[i] > t.last) t.last = X.t[i];
}
const followerHistory = (a) => D.history[a];
/* O'sish: davr ichidagi eng birinchi va oxirgi kun orasidagi farq. */
function growthOf(accounts, from) {
  const last = D.days.length - 1;
  const first = D.days.findIndex((d) => Date.parse(d + "T00:00:00Z") >= BASE + (from - 1) * MS_DAY);
  if (first < 0 || first >= last) return null;
  let sum = 0, known = false;
  for (const a of accounts) {
    const row = followerHistory(a);
    if (row[first] >= 0 && row[last] >= 0) { sum += row[last] - row[first]; known = true; }
  }
  return known ? sum : null;
}

/* Filtrlarga mos hamma sonlar bir joyda hisoblanadi, shuning uchun bo'limlar o'zaro mos chiqadi. */
function slice(platforms = state.platforms, sector = state.sector) {
  const range = span();
  const orgs = D.orgs.filter((o) => sector < 0 || o.s === sector);
  const inScope = new Uint8Array(A.p.length);
  orgs.forEach((o) => o.a.forEach((a) => { if (platforms.has(A.p[a])) inScope[a] = 1; }));
  const accounts = [];
  inScope.forEach((v, a) => { if (v) accounts.push(a); });

  const posts = [], perAccount = new Map(), total = emptyTotals();
  let previous = 0;
  const previousFrom = range.from - range.days;
  for (let i = 0; i < X.a.length; i++) {
    if (!inScope[X.a[i]]) continue;
    const d = dayOf[i];
    if (d >= range.from && d <= range.to) {
      posts.push(i);
      addPost(total, i);
      if (!perAccount.has(X.a[i])) perAccount.set(X.a[i], emptyTotals());
      addPost(perAccount.get(X.a[i]), i);
    } else if (d >= previousFrom && d < range.from) previous++;
  }
  const sum = (list) => list.reduce((n, a) => n + Math.max(0, A.f[a]), 0);
  const ratios = new Map();
  posts.forEach((i) => {
    const a = X.a[i];
    if (X.v[i] >= 0 && A.f[a] > 0) for (const o of orgsOfAccount[a]) {
      if (!ratios.has(o)) ratios.set(o, []);
      ratios.get(o).push(X.v[i] / A.f[a] * 100);
    }
  });
  const rows = orgs.map((org) => {
    const list = org.a.filter((a) => inScope[a]), t = emptyTotals();
    list.forEach((a) => { const p = perAccount.get(a); if (p) for (const k in t) t[k] = k === "last" ? Math.max(t.last, p.last) : t[k] + p[k]; });
    const known = list.filter((a) => A.f[a] >= 0);
    return {
      org, accounts: list, followers: known.length ? sum(known) : null, growth: growthOf(list, range.from),
      posts: list.some((a) => A.st[a] === "ok") ? t.n : null, views: t.vn ? t.v : null, average: t.vn ? t.v / t.vn : null,
      rate: median(ratios.get(org.i) || []), engagement: t.ef ? (t.l + t.c) / t.ef * 100 : null,
      reactions: t.ln || t.cn ? t.l + t.c : null, last: t.last,
    };
  });
  const reachable = accounts.filter((a) => A.st[a] === "ok" && !KIND_NAMES[A.k[a]]);
  return {
    range, orgs, accounts, posts, total, rows, perAccount,
    followers: sum(accounts), growth: growthOf(accounts, range.from),
    previous: previousFrom >= 0 ? previous : null,
    reachable: reachable.length, active: reachable.filter((a) => perAccount.has(a)).length,
  };
}
const rangeText = (range) => (range.from === range.to ? dayLabel(range.to) : `${dayLabel(range.from)} – ${dayLabel(range.to)}`);

/* ------------------------------------------------------------------ 5. Umumiy qismlar */

function switcher(label, options, current, onPick) {
  return h("div", { class: "switch", role: "group", "aria-label": label }, options.map(([id, text]) =>
    h("button", { type: "button", "aria-pressed": String(id === current), onclick: () => onPick(id) }, text)));
}
function dataTable(columns, rows) {
  return h("div", { class: "scroll" }, h("table", null,
    h("thead", null, h("tr", null, columns.map((c) => h("th", { scope: "col" }, c)))),
    h("tbody", null, rows.map((r) => h("tr", null, r.map((c) => h("td", null, c)))))));
}
/* Har grafikning jadval ko'rinishi bor: sonni sichqonchasiz ham o'qish uchun. */
function figure({ title, note, tools, draw, table, legend }) {
  const body = h("div", { class: "chart" }), below = h("div");
  let asTable = false;
  const toggle = h("button", { class: "plain", type: "button", "aria-pressed": "false" }, "Jadval");
  const render = () => {
    body.replaceChildren(); below.replaceChildren();
    if (asTable) body.append(table()); else { draw(body); if (legend) below.append(legend()); }
  };
  toggle.addEventListener("click", () => {
    asTable = !asTable;
    toggle.textContent = asTable ? "Grafik" : "Jadval";
    toggle.setAttribute("aria-pressed", String(asTable));
    render();
  });
  const node = h("figure", null, h("div", { class: "head" }, h("div", null, h("h2", null, title), note ? h("p", { class: "note" }, note) : null),
    h("div", { class: "tools" }, tools, table ? toggle : null)), body, below);
  node.start = render;
  mounted.push(render);
  return node;
}
let mounted = [];
const platformLegend = (ids) => h("ul", { class: "legend" }, ids.map((p) => h("li", null, swatch(PLATFORMS[p].color), PLATFORMS[p].name)));
const barRow = ({ name, small, value, share, color, onclick, label }) => h(onclick ? "button" : "div",
  { class: "row", type: onclick ? "button" : null, onclick, "aria-label": label },
  h("span", { class: "name" }, name, small ? h("small", null, small) : null), h("span", { class: "value" }, value),
  h("span", { class: "track" }, h("b", { "data-w": Math.max(0, share * 100).toFixed(2), style: { "--c": color || "var(--p0)" } })));

function ticks(max, count = 4) {
  if (max <= 0) return [0, 1];
  const raw = max / count, power = Math.pow(10, Math.floor(Math.log10(raw)));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * power).find((v) => v >= raw);
  const unit = max <= count ? 1 : step;
  const list = [];
  for (let v = 0; v < max + unit * 0.999; v += unit) list.push(v);
  return list;
}

/* Ustunlar: har ustun platformalar bo'yicha qavatlarga bo'lingan. */
function columns(box, key, bins, series, height = 270) {
  const width = Math.max(280, box.clientWidth), left = 52, bottom = 26, top = 10;
  const max = Math.max(...bins.map((b) => b.values.reduce((x, y) => x + y, 0)), 0);
  const marks = ticks(max), ceiling = marks[marks.length - 1];
  const y = (v) => top + (height - top - bottom) * (1 - v / ceiling);
  const step = (width - left) / bins.length, thick = Math.max(2, Math.min(24, step - 2));
  const svg = s("svg", { viewBox: `0 0 ${width} ${height}`, height, role: "img", "aria-label": "Ustunli grafik, sonlari jadval ko‘rinishida" });
  marks.forEach((m) => svg.append(
    s("line", { class: m ? "grid-line" : "base-line", x1: left, x2: width, y1: y(m), y2: y(m) }),
    Object.assign(s("text", { x: left - 10, y: y(m) + 4, "text-anchor": "end" }), { textContent: short(m) })));
  const every = Math.ceil(bins.length / Math.floor((width - left) / 74));
  const layer = s("g"), paths = bins.map(() => series.map(() => layer.appendChild(s("path"))));
  paths.forEach((row) => row.forEach((p, k) => p.style.setProperty("fill", series[k].color)));
  bins.forEach((b, i) => {
    const cx = left + step * (i + 0.5);
    if (i % every === 0) svg.append(Object.assign(s("text", { x: cx, y: height - 6, "text-anchor": "middle" }), { textContent: b.tick }));
  });
  svg.append(layer);
  bins.forEach((b, i) => {
    const hit = s("rect", { class: "hit", x: left + step * i, y: top, width: step, height: height - top - bottom });
    const sum = b.values.reduce((x, z) => x + z, 0);
    hit.addEventListener("pointerenter", () => hit.setAttribute("class", "hover-band"));
    hit.addEventListener("pointerleave", () => hit.setAttribute("class", "hit"));
    withTip(hit, () => [b.label, [...series.map((k, j) => [k.name, full(b.values[j]), k.color]).reverse(),
      ...(series.length > 1 ? [["Jami", full(sum)]] : [])]]);
    svg.append(hit);
  });
  box.append(svg);
  tween(key + bins.length, bins.flatMap((b) => b.values), (now) => {
    bins.forEach((b, i) => {
      const x = left + step * i + (step - thick) / 2;
      let level = 0;
      const lastVisible = series.reduce((m, _, k) => (now[i * series.length + k] > 0 ? k : m), -1);
      series.forEach((_, k) => {
        const value = now[i * series.length + k], bottomY = y(level), rawTop = y(level + value);
        level += value;
        const gap = k !== lastVisible && bottomY - rawTop > 3 ? 2 : 0, topY = rawTop + gap, size = bottomY - topY;
        const r = k === lastVisible ? Math.min(4, thick / 2, size) : 0;
        paths[i][k].setAttribute("d", size <= 0 || value <= 0 ? "" :
          `M${x},${bottomY}V${topY + r}q0,${-r} ${r},${-r}h${thick - 2 * r}q${r},0 ${r},${r}V${bottomY}Z`);
      });
    });
  });
}

/* Chiziqlar: bitta o'q, ustida kuzatuvchi chiziq. points: null = ma'lumot yo'q. */
function lines(box, series, labels, { height = 260, zero = true, format = short } = {}) {
  const width = Math.max(280, box.clientWidth), left = 58, right = 12, bottom = 26, top = 12;
  const values = series.flatMap((l) => l.points.filter((v) => v !== null));
  const high = Math.max(...values), low = zero ? 0 : Math.min(...values);
  const pad = zero ? 0 : Math.max(1, (high - low) * 0.15);
  const marks = zero ? ticks(high) : [low - pad, (low + high) / 2, high + pad].map(Math.round);
  const floor = marks[0], ceiling = marks[marks.length - 1];
  const x = (i) => left + (width - left - right) * (labels.length === 1 ? 0.5 : i / (labels.length - 1));
  const y = (v) => top + (height - top - bottom) * (1 - (v - floor) / (ceiling - floor || 1));
  const svg = s("svg", { viewBox: `0 0 ${width} ${height}`, height, role: "img", "aria-label": "Chiziqli grafik" });
  marks.forEach((m, i) => svg.append(s("line", { class: i ? "grid-line" : "base-line", x1: left, x2: width - right, y1: y(m), y2: y(m) }),
    Object.assign(s("text", { x: left - 10, y: y(m) + 4, "text-anchor": "end" }), { textContent: format(m) })));
  const every = Math.ceil(labels.length / Math.floor((width - left) / 84));
  labels.forEach((l, i) => { if (i % every === 0) svg.append(Object.assign(s("text", { x: x(i), y: height - 6, "text-anchor": i ? "middle" : "start" }), { textContent: l })); });
  series.forEach((line) => {
    let d = "", pen = false;
    line.points.forEach((v, i) => { if (v === null) pen = false; else { d += `${pen ? "L" : "M"}${x(i).toFixed(1)},${y(v).toFixed(1)}`; pen = true; } });
    const path = s("path", { d, fill: "none", "stroke-width": 2, "stroke-linejoin": "round", "stroke-linecap": "round" });
    path.style.stroke = line.color;
    svg.append(path);
    const end = line.points.reduce((m, v, i) => (v !== null ? i : m), -1);
    if (end >= 0) { const dot = s("circle", { cx: x(end), cy: y(line.points[end]), r: 4, "stroke-width": 2 }); dot.style.fill = line.color; dot.style.stroke = "var(--surface)"; svg.append(dot); }
    if (!still() && path.getTotalLength) requestAnimationFrame(() => {
      const length = path.getTotalLength();
      path.animate([{ strokeDasharray: length, strokeDashoffset: length }, { strokeDasharray: length, strokeDashoffset: 0 }], { duration: 800, easing: "cubic-bezier(.3,.7,.2,1)" });
    });
  });
  const cross = s("line", { class: "cross", y1: top, y2: height - bottom, visibility: "hidden" });
  const hit = s("rect", { class: "hit", x: left, y: 0, width: width - left, height });
  hit.addEventListener("pointermove", (e) => {
    const r = svg.getBoundingClientRect(), px = (e.clientX - r.left) * width / r.width;
    const i = Math.max(0, Math.min(labels.length - 1, Math.round((px - left) / (width - left - right) * (labels.length - 1)) || 0));
    cross.setAttribute("x1", x(i)); cross.setAttribute("x2", x(i)); cross.setAttribute("visibility", "visible");
    showTip(e.clientX, e.clientY, labels[i], series.map((l) => [l.name, l.points[i] === null ? "–" : full(l.points[i]), l.color]));
  });
  hit.addEventListener("pointerleave", () => { cross.setAttribute("visibility", "hidden"); hideTip(); });
  svg.append(cross, hit);
  box.append(svg);
}

/* Davr kunlarga, bir kunlik davr esa soatlarga bo'linadi. */
function timeBins(posts, range, groups, groupOf, valueOf) {
  const hourly = range.days === 1, size = hourly ? 24 : range.to - range.from + 1;
  const bins = Array.from({ length: size }, (_, i) => {
    const day = range.from + i;
    return {
      tick: hourly ? `${String(i).padStart(2, "0")}:00` : `${dateOf(day).getUTCDate()}-${MONTHS[dateOf(day).getUTCMonth()].slice(0, 3)}`,
      label: hourly ? `${dayLabel(range.to)}, ${String(i).padStart(2, "0")}:00–${String(i).padStart(2, "0")}:59` : `${dayLabel(day)}, ${WEEKDAYS[weekday(day)].toLowerCase()}`,
      values: groups.map(() => 0),
    };
  });
  posts.forEach((i) => {
    const g = groups.indexOf(groupOf(i));
    if (g >= 0) bins[hourly ? Math.floor(X.t[i] % DAY_MIN / 60) : dayOf[i] - range.from].values[g] += valueOf(i);
  });
  return bins;
}
const MEASURES = {
  posts: ["Postlar", () => 1],
  views: ["Ko‘rishlar", (i) => Math.max(0, X.v[i])],
  reactions: ["Reaksiya va izohlar", (i) => Math.max(0, X.l[i]) + Math.max(0, X.c[i])],
};

/* ------------------------------------------------------------------ 6. Maydon: tashkilotlar pufakchalari */

const field = (() => {
  const RAMP = ["--r0", "--r1", "--r2", "--r3"];
  let ink = {};
  const readInk = () => {
    const css = getComputedStyle(document.documentElement), get = (name) => css.getPropertyValue(name).trim();
    ink = { ramp: RAMP.map(get), ring: get("--ring"), dark: get("--bubble-ink"), soft: get("--on-band") };
  };
  let pulse = null; // yangi slogan chiqqanda doiralardan o'tadigan to'lqin
  const LEVELS = ["3 tagacha", "3–10", "10–25", "25 dan ko‘p"];
  let canvas, context, nodes = [], labels = [], width = 0, height = 0, hovered = null, frame = 0, visible = true, born = 0, watcher, resizer;

  const level = (perWeek) => (perWeek < 3 ? 0 : perWeek < 10 ? 1 : perWeek < 25 ? 2 : 3);

  /* Kattasidan boshlab, markazga eng yaqin bo'sh joyga qo'yib chiqadi. */
  function pack(items) {
    const placed = [];
    items.sort((a, b) => b.r - a.r).forEach((n) => {
      const step = Math.max(1.6, n.r * 0.3);
      for (let k = 0; k < 40000; k++) {
        const angle = k * 2.39996, far = step * 0.62 * Math.sqrt(k), x = Math.cos(angle) * far * 1.12, y = Math.sin(angle) * far * 0.92;
        if (placed.every((p) => (p.px - x) ** 2 + (p.py - y) ** 2 >= (p.r + n.r + 1.8) ** 2)) { n.px = x; n.py = y; placed.push(n); return; }
      }
      n.px = n.py = 0;
    });
    const box = { l: 0, r: 0, t: 0, b: 0 };
    placed.forEach((n) => { box.l = Math.min(box.l, n.px - n.r); box.r = Math.max(box.r, n.px + n.r); box.t = Math.min(box.t, n.py - n.r); box.b = Math.max(box.b, n.py + n.r); });
    return box;
  }

  function layout(data) {
    const shown = data.rows.filter((r) => r.followers !== null);
    const sectors = [...new Set(shown.map((r) => r.org.s))].sort((a, b) => a - b);
    const weight = shown.reduce((n, r) => n + r.followers, 0) || 1;
    const title = 46, gap = width < 700 ? 18 : 30;
    let unit = Math.sqrt(0.40 * width * (height - title) / (Math.PI * weight)), best;
    for (let pass = 0; pass < 3; pass++) {
      const groups = sectors.map((sector) => {
        const items = shown.filter((r) => r.org.s === sector).map((row) => ({ row, r: Math.max(2.6, unit * Math.sqrt(row.followers)) }));
        return { sector, items, box: pack(items) };
      });
      best = null;
      /* Sohalarni qatorlarga bo'lishning hamma usulidan doiralar eng katta chiqadigani olinadi. */
      for (let cuts = 0; cuts < 1 << (groups.length - 1); cuts++) {
        const lines = [[]];
        groups.forEach((g, i) => { lines[lines.length - 1].push(g); if (cuts >> i & 1) lines.push([]); });
        const w = Math.max(...lines.map((l) => l.reduce((n, g) => n + Math.max(96, g.box.r - g.box.l) + gap, 0)));
        const tall = lines.reduce((n, l) => n + Math.max(...l.map((g) => g.box.b - g.box.t)) + title, 0);
        const scale = Math.min((width - 24) / w, (height - 18) / tall);
        if (!best || scale > best.scale) best = { scale, lines, tall };
      }
      if (best.scale > 0.97 && best.scale < 1.08) break;
      unit *= best.scale * 0.985;
    }
    const old = new Map(nodes.map((n) => [n.row.org.i, n]));
    nodes = []; labels = [];
    let y = (height - best.tall) / 2;
    best.lines.forEach((line) => {
      const tall = Math.max(...line.map((g) => g.box.b - g.box.t));
      const used = line.reduce((n, g) => n + Math.max(96, g.box.r - g.box.l), 0);
      const space = (width - used) / (line.length + 1);
      let x = space;
      line.forEach((g) => {
        const w = Math.max(96, g.box.r - g.box.l), cx = x + w / 2 - (g.box.l + g.box.r) / 2, cy = y + title + tall / 2 - (g.box.t + g.box.b) / 2;
        labels.push({ x: x + w / 2, y: y + title + tall / 2 - (g.box.b - g.box.t) / 2 - 27, name: D.meta.sectors[g.sector], count: g.items.length });
        g.items.forEach((n) => {
          const before = old.get(n.row.org.i), seed = n.row.org.i * 1.7;
          const perWeek = n.row.posts === null ? 0 : n.row.posts / data.range.days * 7;
          nodes.push({
            row: n.row, tx: cx + n.px, ty: cy + n.py, tr: n.r, seed, silent: !perWeek, level: level(perWeek),
            x: before ? before.x : width / 2 + Math.cos(seed) * width * 0.5, y: before ? before.y : height + 40 + (seed % 90), r: before ? before.r : 0,
            vx: 0, vy: 0, delay: before ? 0 : Math.min(500, nodes.length * 2.4),
          });
        });
        x += w + space;
      });
      y += tall + title;
    });
    born = performance.now();
  }

  /* Nom doiraga sig'adigan eng katta o'lchamda yoziladi, sig'masa yozilmaydi. */
  function label(n) {
    if (n.text !== undefined) return n.text;
    for (let size = Math.max(10, Math.min(17, n.tr / 3.6)); size >= 10; size -= 0.5) {
      const font = `600 ${size}px "Golos Text", sans-serif`, rows = [""];
      context.font = font;
      const fits = (t) => context.measureText(t).width < n.tr * 1.74;
      let good = true;
      for (const word of n.row.org.n.split(" ")) {
        const last = rows.length - 1, next = rows[last] ? rows[last] + " " + word : word;
        if (fits(next)) rows[last] = next; else if (fits(word)) rows.push(word); else { good = false; break; }
      }
      const half = rows.length * size * 1.18 / 2;
      if (good && rows.every((row, i) => Math.hypot(context.measureText(row).width / 2, Math.abs(i - (rows.length - 1) / 2) * size * 1.18 + size / 2) < n.tr * 0.95) && half < n.tr * 0.85) return (n.text = { rows, font, size: size * 1.18 });
    }
    return (n.text = null);
  }

  function paint(now) {
    const ratio = Math.min(2, devicePixelRatio || 1), calm = still(), age = now - born;
    context.setTransform(ratio, 0, 0, ratio, 0, 0);
    context.clearRect(0, 0, width, height);
    const front = pulse ? (now - pulse.from) * 0.62 : 0;
    if (pulse && front > Math.hypot(width, height) + 320) pulse = null;
    nodes.forEach((n) => {
      if (calm) { n.x = n.tx; n.y = n.ty; n.r = n.tr; }
      else if (age > n.delay) {
        const driftX = Math.sin(now / 1900 + n.seed) * 1.3, driftY = Math.cos(now / 2300 + n.seed * 1.3) * 1.3;
        n.vx = (n.vx + (n.tx + driftX - n.x) * 0.045) * 0.8; n.vy = (n.vy + (n.ty + driftY - n.y) * 0.045) * 0.8;
        n.x += n.vx; n.y += n.vy; n.r += (n.tr - n.r) * 0.11;
      }
      if (n.r < 0.3) return;
      const lift = pulse ? Math.exp(-(((Math.hypot(n.x - pulse.x, n.y - pulse.y) - front) / 85) ** 2)) : 0;
      const r = n.r * (1 + lift * 0.07) + lift * 1.2;
      context.beginPath(); context.arc(n.x, n.y, n.silent ? Math.max(1, r - 0.8) : r, 0, 7);
      if (n.silent) { context.lineWidth = 1.5; context.strokeStyle = ink.ring; context.stroke(); }
      else { context.fillStyle = ink.ramp[n.level]; context.fill(); }
      if (lift > 0.03 && !n.silent) { context.globalAlpha = lift * 0.3; context.fillStyle = "#fff"; context.fill(); context.globalAlpha = 1; }
      if (n === hovered) { context.beginPath(); context.arc(n.x, n.y, n.r + 3, 0, 7); context.lineWidth = 2.5; context.strokeStyle = "#fff"; context.stroke(); }
    });
    const reveal = calm ? 1 : Math.min(1, Math.max(0, (age - 500) / 500));
    context.textAlign = "center"; context.textBaseline = "middle";
    context.globalAlpha = reveal;
    nodes.forEach((n) => {
      if (n.tr < 24) return;
      const text = label(n);
      if (!text) return;
      context.font = text.font;
      context.fillStyle = n.level >= 1 && !n.silent ? ink.dark : "#fff";
      text.rows.forEach((row, i) => context.fillText(row, n.x, n.y + (i - (text.rows.length - 1) / 2) * text.size));
    });
    labels.forEach((l) => {
      context.fillStyle = "#fff"; context.font = '600 15px "Golos Text", sans-serif'; context.fillText(l.name, l.x, l.y);
      context.fillStyle = ink.soft; context.font = '400 13px "Golos Text", sans-serif'; context.fillText(`${l.count} tashkilot`, l.x, l.y + 16);
    });
    context.globalAlpha = 1;
  }
  function loop(now) {
    frame = 0;
    if (!canvas || !canvas.isConnected) return;
    paint(now);
    if (visible && !still() && !document.hidden) frame = requestAnimationFrame(loop);
  }
  const wake = () => { if (!frame) frame = requestAnimationFrame(loop); };
  function nearest(e) {
    const r = canvas.getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top;
    let found = null, gap = 10;
    nodes.forEach((n) => { const d = Math.hypot(n.x - x, n.y - y) - n.r; if (d < gap) { gap = d; found = n; } });
    return found;
  }

  function mount(box, data) {
    if (!canvas) {
      canvas = h("canvas", { role: "img" });
      context = canvas.getContext("2d");
      canvas.addEventListener("pointermove", (e) => {
        hovered = nearest(e);
        canvas.style.cursor = hovered ? "pointer" : "";
        if (!hovered) hideTip();
        else {
          const r = hovered.row;
          showTip(e.clientX, e.clientY, r.org.n, [["Obunachilar", full(r.followers)], ["Postlar", full(r.posts)], ["Ko‘rishlar", short(r.views)],
            ["O‘rtacha ko‘rish", short(r.average)]]);
        }
        wake();
      });
      canvas.addEventListener("pointerleave", () => { hovered = null; hideTip(); wake(); });
      canvas.addEventListener("click", (e) => { const n = nearest(e); if (n) openProfile(n.row.org.i); });
      watcher = new IntersectionObserver(([entry]) => { visible = entry.isIntersecting; if (visible) wake(); });
      resizer = new ResizeObserver(() => { if (canvas.isConnected && canvas.clientWidth !== width) measure(lastData); });
      watcher.observe(canvas); resizer.observe(canvas);
      document.addEventListener("visibilitychange", wake);
    }
    readInk();
    canvas.setAttribute("aria-label", "Tashkilotlar maydoni: doira kattaligi obunachilar soni, rangi postlar chastotasi. Xuddi shu sonlar Reyting bo‘limidagi jadvalda.");
    box.append(canvas);
    measure(data);
  }
  let lastData;
  function measure(data) {
    lastData = data;
    width = canvas.clientWidth; height = canvas.clientHeight;
    const ratio = Math.min(2, devicePixelRatio || 1);
    canvas.width = width * ratio; canvas.height = height * ratio;
    if (!data.rows.some((r) => r.followers !== null)) { nodes = []; labels = []; } else layout(data);
    wake();
  }
  /* To'lqin slogan turgan joydan boshlanadi. */
  function ripple(source) {
    if (!canvas || !canvas.isConnected || !visible || still()) return;
    const a = source.getBoundingClientRect(), b = canvas.getBoundingClientRect();
    pulse = { from: performance.now(), x: a.left + a.width / 2 - b.left, y: a.top + a.height / 2 - b.top };
    wake();
  }
  return { mount, ripple, recolor: () => { readInk(); if (canvas && canvas.isConnected) wake(); }, key: () => h("div", { class: "field-key" },
    h("p", null, "Doira kattaligi: obunachilar soni. Rangi: haftasiga nechta post."),
    h("ul", null, h("li", null, h("i", { class: "ring" }), "post yo‘q"), RAMP.map((c, i) => h("li", null, swatch(`var(${c})`), LEVELS[i])))) };
})();

/* ------------------------------------------------------------------ 7. E'tiborga loyiq */

const postTitle = (i) => { const k = topText.get(i); return (k !== undefined && D.top.x[k]) || `${TYPE_NAMES[D.meta.types[X.k[i]]]}, matnsiz`; };
const postUrl = (i) => { const k = topText.get(i); return k === undefined ? null : safeUrl(D.top.u[k]); };
const orgOfPost = (i) => D.orgs[orgsOfAccount[X.a[i]][0]];
const unusual = (posts) => posts.filter((i) => X.v[i] >= 1000 && typicalViews[X.a[i]] >= 100 && topText.has(i) && (viewIndex(i) || 0) >= 3).sort((a, b) => viewIndex(b) - viewIndex(a));
const orgLink = (org) => h("button", { class: "link", type: "button", onclick: () => openProfile(org.i) }, org.n);

/* Bir hisobning kattaligi natijani buzmasligi uchun har post o'z hisobining odatdagi postiga solishtiriladi. */
function groupedIndex(posts, keyOf) {
  const groups = new Map();
  posts.forEach((i) => {
    if (dayOf[i] >= LAST_INDEX) return;
    const value = postIndex(i);
    if (value === null) return;
    const key = keyOf(i);
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push(value);
  });
  return [...groups].map(([key, list]) => ({ key, n: list.length, value: median(list) }));
}
const hourOf = (i) => Math.floor(X.t[i] % DAY_MIN / 60);

function findings(data) {
  const list = [], add = (figureText, ...body) => list.push(h("li", null, h("strong", null, figureText), h("p", null, ...body)));
  const viral = unusual(data.posts)[0];
  if (viral !== undefined) {
    const url = postUrl(viral);
    add(times(viewIndex(viral)), orgLink(orgOfPost(viral)), ` posti odatdagidan shuncha barobar ko‘p ko‘rildi: ${short(X.v[viral])}. `,
      url ? h("a", { href: url, target: "_blank", rel: "noopener" }, "Postni ochish") : null);
  }
  const risers = data.rows.filter((r) => r.growth > 0).sort((a, b) => b.growth - a.growth);
  if (risers.length) add(signed(risers[0].growth), "Eng ko‘p yangi obunachi: ", orgLink(risers[0].org), ".");
  const silent = data.rows.filter((r) => r.posts === 0 && r.followers >= 1000).sort((a, b) => b.followers - a.followers);
  if (silent.length) add(String(silent.length), "ta tashkilotning mingdan ortiq obunachisi bor, lekin bu davrda post chiqarmagan. Eng kattasi: ", orgLink(silent[0].org), `, ${short(silent[0].followers)} obunachi.`);
  const hours = groupedIndex(data.posts, hourOf).filter((g) => g.n >= 30).sort((a, b) => b.value - a.value);
  const worst = hours[hours.length - 1], hourText = (g) => `${String(g.key).padStart(2, "0")}:00`;
  if (hours.length >= 6 && hours[0].value / worst.value >= 1.1) add(hourText(hours[0]), `Shu soatda chiqqan postlar eng ko‘p ${byLikes() ? "reaksiya oladi" : "ko‘riladi"} (odatdagiga nisbatan ${relative(hours[0].value)}). Eng sust soat ${hourText(worst)} (${relative(worst.value)}).`);
  const ranked = data.rows.filter((r) => r.views).sort((a, b) => b.views - a.views), all = ranked.reduce((n, r) => n + r.views, 0);
  if (ranked.length >= 20) add(percent(ranked.slice(0, 10).reduce((n, r) => n + r.views, 0) / all * 100), "Hamma ko‘rishlarning shuncha qismi 10 ta tashkilotga to‘g‘ri keladi. Birinchisi: ", orgLink(ranked[0].org), ".");
  return list.length ? h("ul", { class: "finds" }, list.slice(0, 5)) : h("p", { class: "empty" }, "Bu tanlovda ajralib turadigan holat topilmadi. Kengroq davr yoki boshqa sohani tanlang.");
}

/* ------------------------------------------------------------------ 8. Bo'limlar */

function kpi(key, label, value, format, foot) {
  const dd = h("dd");
  tween("kpi-" + key, [value], ([v]) => { dd.textContent = format(v); }, 800);
  return h("div", { class: "kpi" }, h("dt", null, label), dd, h("p", null, foot));
}
const direction = (n, text) => h("span", { class: n > 0 ? "up" : n < 0 ? "down" : "" }, (n > 0 ? "▲ " : n < 0 ? "▼ " : "") + text);

function viewOverview(data) {
  const shown = data.rows.filter((r) => r.followers !== null).length;
  const scope = state.sector < 0 ? `${shown} tashkilot` : `${D.meta.sectors[state.sector]}: ${shown} tashkilot`;
  const fieldBox = h("section", { class: "field" }, h("div", { class: "field-head" },
    h("h1", null, `${scope} obunachilar bilan qanchalik faol gaplashyapti`), field.key()));
  const nodes = [fieldBox];
  mounted.push(() => field.mount(fieldBox, data));

  const since = D.days.length > 1;
  const change = data.previous === null || !data.previous ? null : (data.total.n - data.previous) / data.previous * 100;
  nodes.push(h("dl", { class: "sheet kpis" },
    kpi("f", "Obunachilar", data.followers, short, data.growth !== null ? direction(data.growth, signed(data.growth).replace(/^[+−]/, "") + " shu davrda") : since ? "" : "O‘sish ikkinchi kundan ko‘rinadi"),
    kpi("n", "Postlar", data.total.n, full, change === null ? rangeText(data.range) : direction(change, percent(Math.abs(change)) + " oldingi davrga nisbatan")),
    kpi("v", "Ko‘rishlar", data.total.v, short, data.total.vn ? `har postga o‘rtacha ${short(data.total.v / data.total.vn)}` : "ma’lumot yo‘q"),
    kpi("r", "Reaksiya va izohlar", data.total.l + data.total.c, short, data.total.ln ? `har postga o‘rtacha ${decimal((data.total.l + data.total.c) / data.total.ln, 1)}` : "ma’lumot yo‘q"),
    kpi("a", "Post chiqargan hisoblar", data.active, full, `kuzatilayotgan ${full(data.reachable)} tadan`)));

  const ids = [...state.platforms].sort(), [measureName, valueOf] = MEASURES[state.measure];
  const bins = timeBins(data.posts, data.range, ids, (i) => A.p[X.a[i]], valueOf);
  const activity = figure({
    title: data.range.days === 1 ? "Kun davomidagi faollik" : "Kunlik faollik",
    note: data.range.days === 90 && LAST_INDEX < 89 ? `Ma’lumot ${dayLabel(0)}dan boshlab bor.` : state.measure === "posts" ? null : "Postlar chiqqan kuni bo‘yicha. Yangi postlar hali ko‘rish yig‘ishda davom etadi.",
    tools: switcher("Ko‘rsatkich", Object.entries(MEASURES).map(([id, m]) => [id, m[0]]), state.measure, (id) => { state.measure = id; update(); }),
    draw: (box) => (data.posts.length ? columns(box, "activity", bins, ids.map((p) => PLATFORMS[p]), innerWidth > 1000 ? 380 : 270) : box.append(h("p", { class: "empty" }, "Bu tanlovda post yo‘q. Davrni kengaytiring yoki boshqa tarmoqni qo‘shing."))),
    legend: () => platformLegend(ids),
    table: () => dataTable([data.range.days === 1 ? "Soat" : "Kun", ...ids.map((p) => PLATFORMS[p].name), "Jami"],
      bins.map((b) => [b.label, ...b.values.map(full), full(b.values.reduce((x, y) => x + y, 0))]).reverse()),
  });
  nodes.push(h("section", { class: "sheet cols" }, h("div", { class: "cell s8" }, activity),
    h("div", { class: "cell s4" }, h("div", { class: "head" }, h("h2", null, "E’tiborga loyiq")), findings(data))));

  const perPlatform = ids.map((p) => {
    const t = emptyTotals(); data.perAccount.forEach((v, a) => { if (A.p[a] === p) for (const k in t) t[k] += k === "last" ? 0 : v[k]; });
    const list = data.accounts.filter((a) => A.p[a] === p);
    return { p, accounts: list.filter((a) => A.f[a] >= 0).length, followers: list.reduce((n, a) => n + Math.max(0, A.f[a]), 0), t };
  });
  const maxFollowers = Math.max(...perPlatform.map((r) => r.followers), 1);
  const everywhere = state.sector < 0 ? data : slice(state.platforms, -1);
  const sectors = D.meta.sectors.map((name, i) => {
    const rows = everywhere.rows.filter((r) => r.org.s === i && r.followers !== null), posts = rows.reduce((n, r) => n + (r.posts || 0), 0);
    return { i, name, count: rows.length, followers: rows.reduce((n, r) => n + r.followers, 0), perOrg: rows.length ? posts / rows.length : 0,
      rate: median(rows.filter((r) => r.rate !== null).map((r) => r.rate)), engagement: median(rows.filter((r) => r.engagement !== null).map((r) => r.engagement)) };
  }).filter((r) => r.count);
  const best = (key) => Math.max(...sectors.map((r) => r[key] || 0), 0.0001);
  const cell = (row, key, text) => h("td", { class: "bar-cell" }, text, h("span", { class: "mini" }, h("b", { "data-w": ((row[key] || 0) / best(key) * 100).toFixed(1) })));
  const sectorTable = h("div", { class: "scroll" }, h("table", null,
    h("thead", null, h("tr", null, ["Soha", "Tashkilot", "Obunachilar", "Post / tashkilot", "Ko‘rish darajasi", "Faollik darajasi"].map((c) => h("th", { scope: "col" }, c)))),
    h("tbody", null, sectors.map((r) => h("tr", { class: r.i === state.sector ? "on" : null }, h("td", null, h("button", { class: "link", type: "button", onclick: () => { state.sector = state.sector === r.i ? -1 : r.i; update(); } }, r.name)),
      h("td", null, r.count), cell(r, "followers", short(r.followers)), cell(r, "perOrg", decimal(r.perOrg, 1)), cell(r, "rate", percent(r.rate)), cell(r, "engagement", percent(r.engagement)))))));
  nodes.push(h("section", { class: "sheet cols" },
    h("div", { class: "cell s7" }, h("div", { class: "head" }, h("div", null, h("h2", null, "Sohalar"), h("p", { class: "note" }, "Darajalar: sohadagi o‘rtadagi (mediana) tashkilot. Soha nomini bossangiz, hamma bo‘lim shu sohaga o‘tadi, yana bossangiz, hammasi qaytadi."))), sectorTable),
    h("div", { class: "cell s5" }, h("div", { class: "head" }, h("h2", null, "Tarmoqlar")), h("div", { class: "rows" }, perPlatform.map((r) => barRow({
      name: PLATFORMS[r.p].name, small: `${r.accounts} hisob, ${full(r.t.n)} post`, value: short(r.followers), share: r.followers / maxFollowers, color: PLATFORMS[r.p].color }))),
      h("p", { class: "note" }, livePlatforms.every(Boolean) ? "" : `Hali ulanmagan: ${PLATFORMS.filter((p) => !livePlatforms[p.i]).map((p) => p.name).join(", ")}.`))));

  const LEADERS = { views: ["Ko‘rishlar", (r) => r.views, short], followers: ["Obunachilar", (r) => r.followers, short], posts: ["Postlar", (r) => r.posts, full], reactions: ["Reaksiyalar", (r) => r.reactions, short] };
  const [, get, format] = LEADERS[state.leader];
  const leaders = data.rows.filter((r) => get(r) > 0).sort((a, b) => get(b) - get(a)).slice(0, 12);
  const leaderRows = (part) => h("div", { class: "rows" }, part.map((r) => barRow({
    name: r.org.n, small: D.meta.sectors[r.org.s], value: format(get(r)), share: get(r) / get(leaders[0]), onclick: () => openProfile(r.org.i) })));
  nodes.push(h("section", { class: "sheet" }, h("div", { class: "cell" }, h("div", { class: "head" }, h("div", null, h("h2", null, "Yetakchilar"), h("p", { class: "note" }, rangeText(data.range))),
    h("div", { class: "tools" }, switcher("Yetakchilar ko‘rsatkichi", Object.entries(LEADERS).map(([id, l]) => [id, l[0]]), state.leader, (id) => { state.leader = id; update(); }),
      h("button", { class: "plain", type: "button", onclick: () => go("reyting") }, "To‘liq reyting"))),
    leaders.length ? h("div", { class: "versus" }, leaderRows(leaders.slice(0, 6)), leaders.length > 6 ? leaderRows(leaders.slice(6)) : null) : h("p", { class: "empty" }, "Bu tanlovda ma’lumot yo‘q."))));
  return nodes;
}

const COLUMNS = [
  ["followers", "Obunachilar", short, true], ["growth", "O‘sish", (v) => (v === null ? "–" : signed(v) || "0")], ["posts", "Postlar", full, true],
  ["rhythm", "Kunlar bo‘yicha"], ["views", "Ko‘rishlar", short, true], ["average", "Postga o‘rtacha", short], ["rate", "Ko‘rish darajasi", percent, true],
  ["engagement", "Faollik darajasi", percent, true], ["last", "So‘nggi post", (v) => (v < 0 ? "–" : dayLabel(Math.floor(v / DAY_MIN)))],
];
function sortRows(rows) {
  const [key, way] = state.sort;
  const empty = (v) => v === null || v === undefined || v === -1;
  return rows.slice().sort((a, b) => {
    if (key === "name") return way * a.org.n.localeCompare(b.org.n, "uz");
    if (empty(a[key]) !== empty(b[key])) return empty(a[key]) ? 1 : -1;
    return way * ((a[key] || 0) - (b[key] || 0)) || a.org.n.localeCompare(b.org.n, "uz");
  });
}
function exportCsv(rows, range) {
  const quote = (v) => { const t = v === null || v === undefined ? "" : String(v); return /[";\n]/.test(t) ? `"${t.replace(/"/g, '""')}"` : t; };
  const number = (v, d) => (v === null ? "" : v.toFixed(d).replace(".", ","));
  const head = ["Tashkilot", "Soha", "Obunachilar", "O'sish", "Postlar", "Ko'rishlar", "Postga o'rtacha ko'rish", "Ko'rish darajasi, %", "Reaksiya va izohlar", "Faollik darajasi, %", "So'nggi post"];
  const body = rows.map((r) => [r.org.n, D.meta.sectors[r.org.s], r.followers, r.growth, r.posts, r.views, number(r.average, 0), number(r.rate, 2), r.reactions, number(r.engagement, 3),
    r.last < 0 ? "" : dateOf(Math.floor(r.last / DAY_MIN)).toISOString().slice(0, 10)]);
  const text = "\ufeff" + [head, ...body].map((r) => r.map(quote).join(";")).join("\r\n");
  const link = h("a", { href: URL.createObjectURL(new Blob([text], { type: "text/csv" })), download: `reyting_${D.meta.day}_${range.days}-kun.csv` });
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 2000);
}
function spark(counts) {
  const max = Math.max(...counts, 1), w = 104 / counts.length, svg = s("svg", { class: "spark", viewBox: "0 0 104 26", "aria-hidden": "true" });
  counts.forEach((c, i) => { const tall = c ? Math.max(2, c / max * 25) : 1; svg.append(s("rect", { class: c ? "" : "zero", x: i * w, y: 26 - tall, width: Math.max(0.8, w - Math.min(1, w * 0.25)), height: tall })); });
  return svg;
}
function viewRanking(data) {
  const bins = Math.min(data.range.to - data.range.from + 1, 45), size = (data.range.to - data.range.from + 1) / bins, rhythm = new Map();
  data.posts.forEach((i) => orgsOfAccount[X.a[i]].forEach((o) => {
    if (!rhythm.has(o)) rhythm.set(o, new Array(bins).fill(0));
    rhythm.get(o)[Math.min(bins - 1, Math.floor((dayOf[i] - data.range.from) / size))]++;
  }));
  const top = {}; COLUMNS.forEach(([key, , , bar]) => { if (bar) top[key] = Math.max(...data.rows.map((r) => r[key] || 0), 0.0001); });
  /* Kichik hisoblarning katta foizlari qolgan chiziqlarni ko'rinmas qilib qo'ymasin. */
  ["rate", "engagement"].forEach((key) => { const list = data.rows.map((r) => r[key]).filter((v) => v !== null).sort((a, b) => a - b); if (list.length > 10) top[key] = list[Math.floor(list.length * 0.9)]; });
  const body = h("tbody");
  const makeRow = (r) => {
    const tr = h("tr", null, h("td", null, orgLink(r.org), h("span", { class: "sub" }, D.meta.sectors[r.org.s])), COLUMNS.map(([key, , format, bar]) => {
      if (key === "rhythm") return h("td", null, r.posts ? spark(rhythm.get(r.org.i) || [0]) : h("span", { class: "muted" }, r.posts === 0 ? "post yo‘q" : "–"));
      const value = r[key], tone = key === "growth" && value ? (value > 0 ? "up" : "down") : "";
      return h("td", { class: (bar ? "bar-cell " : "") + tone }, format(value), bar ? h("span", { class: "mini" }, h("b", { "data-w": Math.min(100, (value || 0) / top[key] * 100).toFixed(1) })) : null);
    }));
    tr.org = r.org.i;
    return tr;
  };
  const rowNodes = new Map(data.rows.map((r) => [r.org.i, makeRow(r)]));
  const headRow = h("tr");
  const arrange = (animate) => {
    const before = new Map();
    if (animate && !still()) body.childNodes.forEach((n) => before.set(n, n.getBoundingClientRect().top));
    body.replaceChildren(...sortRows(data.rows).map((r) => rowNodes.get(r.org.i)));
    before.forEach((old, n) => {
      const now = n.getBoundingClientRect().top;
      if (old !== now && ((now > -100 && now < innerHeight + 100) || (old > -100 && old < innerHeight + 100))) {
        const shift = Math.max(-500, Math.min(500, old - now));
        n.animate([{ transform: `translateY(${shift}px)` }, { transform: "none" }], { duration: 420, easing: "cubic-bezier(.2,.8,.2,1)" });
      }
    });
    headRow.replaceChildren(...[["name", "Tashkilot"], ...COLUMNS].map(([key, text]) => h("th", { scope: "col", "aria-sort": state.sort[0] === key ? (state.sort[1] < 0 ? "descending" : "ascending") : null },
      key === "rhythm" ? text : h("button", { type: "button", onclick: () => { state.sort = state.sort[0] === key ? [key, -state.sort[1]] : [key, key === "name" ? 1 : -1]; arrange(true); headRow.querySelector("[aria-sort] button").focus(); } }, text))));
  };
  arrange(false);
  return [h("section", { class: "sheet" }, h("div", { class: "cell" }, h("div", { class: "head" },
    h("div", null, h("h2", null, "Tashkilotlar reytingi"), h("p", { class: "note" }, `${data.rows.length} tashkilot, ${rangeText(data.range)}. Saralash uchun ustun nomini, batafsil ko‘rish uchun tashkilotni bosing.`)),
    h("div", { class: "tools" }, h("button", { class: "plain", type: "button", onclick: () => exportCsv(sortRows(data.rows), data.range) }, "CSV yuklab olish"))),
  h("div", { class: "scroll rank-table" }, h("table", null, h("thead", null, headRow), body))))];
}

const HEAT = ["var(--h1)", "var(--h2)", "var(--h3)", "var(--h4)", "var(--h5)", "var(--h6)"];
function heatmap(data) {
  const byIndex = state.heat === "index", cells = Array.from({ length: 7 }, () => Array.from({ length: 24 }, () => []));
  data.posts.forEach((i) => {
    const value = byIndex ? (dayOf[i] < LAST_INDEX ? postIndex(i) : null) : 1;
    if (value !== null) cells[weekday(dayOf[i])][hourOf(i)].push(value);
  });
  const value = (list) => (byIndex ? (list.length >= 5 ? median(list) : null) : list.length || null);
  const flat = cells.flat().map(value).filter((v) => v !== null).sort((a, b) => a - b);
  const cuts = HEAT.slice(1).map((_, i) => flat[Math.floor(flat.length * (i + 1) / HEAT.length)] || 0);
  const tone = (v) => HEAT[cuts.filter((c) => v >= c).length];
  const text = (v) => (v === null ? "kam ma’lumot" : byIndex ? relative(v) : full(v));
  return figure({
    title: "Qaysi vaqtda post chiqarish yaxshiroq",
    note: byIndex ? `Postlar shu hisobning odatdagi postiga nisbatan qancha ${verb()}. Rangsiz katakda 5 tadan kam post bor.` : "Hafta kuni va soat bo‘yicha chiqqan postlar soni.",
    tools: switcher("Xarita turi", [["index", "Natijasi"], ["count", "Postlar soni"]], state.heat, (id) => { state.heat = id; update(); }),
    draw: (box) => {
      if (!flat.length) return box.append(h("p", { class: "empty" }, "Xarita uchun post yetarli emas. Davrni kengaytiring."));
      const grid = h("div", { class: "heat" }, h("span"), Array.from({ length: 24 }, (_, k) => h("span", { class: "hour" }, k % 3 ? "" : String(k).padStart(2, "0"))));
      cells.forEach((row, d) => {
        grid.append(h("b", null, WEEKDAYS_SHORT[d]));
        row.forEach((list, k) => {
          const v = value(list), hour = String(k).padStart(2, "0");
          const button = h("button", { type: "button", tabindex: k === 0 ? "0" : "-1", "aria-label": `${WEEKDAYS[d]} ${hour}:00, ${text(v)}`, style: { "--c": v === null ? "var(--wash)" : tone(v) } });
          button.addEventListener("keydown", (e) => {
            const move = { ArrowRight: 1, ArrowLeft: -1, ArrowDown: 24, ArrowUp: -24 }[e.key];
            if (!move) return;
            e.preventDefault();
            const all = [...grid.querySelectorAll("button")], next = all[all.indexOf(button) + move];
            if (next) next.focus();
          });
          grid.append(withTip(button, () => [`${WEEKDAYS[d]}, ${hour}:00–${hour}:59`, [...(byIndex ? [["Odatdagiga nisbatan", text(v)]] : []), ["Postlar", full(list.length)]]]));
        });
      });
      box.append(grid, h("div", { class: "scale" }, h("span", null, byIndex ? `kam ${verb()}` : "kam"), h("div", null, HEAT.map((c) => swatch(c))), h("span", null, byIndex ? `ko‘p ${verb()}` : "ko‘p")));
      if (!still()) grid.animate([{ opacity: 0, clipPath: "inset(0 100% 0 0)" }, { opacity: 1, clipPath: "inset(0 0 0 0)" }], { duration: 600, easing: "ease-out" });
    },
    table: () => dataTable(["Soat", ...WEEKDAYS_SHORT], Array.from({ length: 24 }, (_, k) => [`${String(k).padStart(2, "0")}:00`, ...cells.map((row) => { const v = value(row[k]); return v === null ? "–" : text(v); })])),
  });
}
function typePerformance(data) {
  const rows = groupedIndex(data.posts, (i) => X.k[i]).filter((g) => g.n >= 20).sort((a, b) => b.value - a.value);
  const reach = Math.max(...rows.map((r) => Math.abs(Math.log2(r.value || 0.1))), 0.2);
  return figure({
    title: "Qaysi format yaxshi ishlaydi",
    note: `Shu hisobning odatdagi postiga nisbatan. Ko‘k: ko‘proq ${verb()}, qizil: kamroq.`,
    draw: (box) => {
      if (rows.length < 2) return box.append(h("p", { class: "empty" }, "Solishtirish uchun kamida ikki format va har formatdan kamida 20 ta post kerak. Davrni kengaytiring."));
      const width = Math.max(280, box.clientWidth), line = 42, height = rows.length * line + 24, left = 150, right = 54, mid = left + (width - left - right) / 2;
      const svg = s("svg", { viewBox: `0 0 ${width} ${height}`, height, role: "img", "aria-label": "Formatlar samaradorligi" });
      svg.append(s("line", { class: "base-line", x1: mid, x2: mid, y1: 0, y2: height - 20 }), Object.assign(s("text", { x: mid, y: height - 4, "text-anchor": "middle" }), { textContent: "odatdagi post" }));
      rows.forEach((r, i) => {
        const y = i * line + 8, far = Math.log2(r.value || 0.1) / reach * ((width - left - right) / 2 - 8), up = far >= 0, w = Math.max(1.5, Math.abs(far));
        const bar = s("rect", { x: up ? mid : mid - w, y, width: w, height: 18, rx: 3 });
        bar.style.fill = `var(--${up ? "above" : "below"})`; bar.style.transformOrigin = `${mid}px 0`;
        const name = Object.assign(s("text", { class: "strong", x: 0, y: y + 13 }), { textContent: TYPE_NAMES[D.meta.types[r.key]] || "Boshqa" });
        const value = Object.assign(s("text", { class: "strong", x: up ? mid + w + 8 : mid - w - 8, y: y + 13, "text-anchor": up ? "start" : "end" }), { textContent: relative(r.value) });
        const hit = s("rect", { class: "hit", x: 0, y: y - 8, width, height: line });
        withTip(hit, () => [TYPE_NAMES[D.meta.types[r.key]], [["Odatdagiga nisbatan", relative(r.value)], ["Postlar", full(r.n)]]]);
        svg.append(bar, name, value, hit);
        if (!still()) bar.animate([{ transform: "scaleX(0)" }, { transform: "scaleX(1)" }], { duration: 550, delay: i * 45, fill: "backwards", easing: "cubic-bezier(.2,.8,.2,1)" });
      });
      box.append(svg);
    },
    table: () => dataTable(["Format", "Odatdagiga nisbatan", "Postlar"], rows.map((r) => [TYPE_NAMES[D.meta.types[r.key]], relative(r.value), full(r.n)])),
  });
}
function audienceFacets(data) {
  const facets = [...state.platforms].sort().map((p) => {
    const lists = new Map();
    data.posts.forEach((i) => { const a = X.a[i]; if (A.p[a] === p && X.v[i] >= 0 && A.f[a] > 0) { if (!lists.has(a)) lists.set(a, []); lists.get(a).push(X.v[i]); } });
    return { p, dots: [...lists].map(([a, l]) => ({ a, f: A.f[a], v: Math.max(1, median(l)), n: l.length })).filter((d) => d.n >= 3) };
  }).filter((f) => f.dots.length >= 5);
  const draw = (box, { p, dots }) => {
    const width = Math.max(260, box.clientWidth), height = 300, left = 52, bottom = 40, top = 8, right = 10;
    const decades = (list) => [Math.floor(Math.log10(Math.min(...list))), Math.ceil(Math.log10(Math.max(...list) * 1.01))];
    const [x0, x1] = decades(dots.map((d) => d.f)), [y0, y1] = decades(dots.map((d) => d.v));
    const x = (v) => left + (width - left - right) * (Math.log10(v) - x0) / (x1 - x0 || 1), y = (v) => top + (height - top - bottom) * (1 - (Math.log10(v) - y0) / (y1 - y0 || 1));
    const svg = s("svg", { viewBox: `0 0 ${width} ${height}`, height, role: "img", "aria-label": `${PLATFORMS[p].name}: obunachilar va odatdagi ko‘rishlar` });
    for (let e = y0; e <= y1; e++) svg.append(s("line", { class: e === y0 ? "base-line" : "grid-line", x1: left, x2: width - right, y1: y(10 ** e), y2: y(10 ** e) }), Object.assign(s("text", { x: left - 8, y: y(10 ** e) + 4, "text-anchor": "end" }), { textContent: short(10 ** e) }));
    for (let e = x0; e <= x1; e++) svg.append(Object.assign(s("text", { x: x(10 ** e), y: height - 22, "text-anchor": e === x0 ? "start" : e === x1 ? "end" : "middle" }), { textContent: short(10 ** e) }));
    svg.append(Object.assign(s("text", { x: (left + width) / 2, y: height - 4, "text-anchor": "middle" }), { textContent: "obunachilar" }));
    const ring = s("circle", { r: 8, fill: "none", "stroke-width": 2, visibility: "hidden" }); ring.style.stroke = "var(--ink)";
    dots.forEach((d, i) => {
      const dot = s("circle", { cx: x(d.f), cy: y(d.v), r: 4.5, "stroke-width": 1.5, "fill-opacity": 0.85 }); dot.style.fill = PLATFORMS[p].color; dot.style.stroke = "var(--surface)"; svg.append(dot);
      if (!still()) dot.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 300, delay: 100 + i * 5, fill: "backwards" });
    });
    const hit = s("rect", { class: "hit", x: left, y: 0, width: width - left, height: height - bottom });
    const near = (e) => { const r = svg.getBoundingClientRect(), px = (e.clientX - r.left) * width / r.width, py = (e.clientY - r.top) * height / r.height; return dots.reduce((m, d) => { const gap = Math.hypot(x(d.f) - px, y(d.v) - py); return gap < m.gap ? { d, gap } : m; }, { gap: 40, d: null }).d; };
    hit.addEventListener("pointermove", (e) => {
      const d = near(e); hit.style.cursor = d ? "pointer" : "";
      if (!d) { ring.setAttribute("visibility", "hidden"); return hideTip(); }
      ring.setAttribute("cx", x(d.f)); ring.setAttribute("cy", y(d.v)); ring.setAttribute("visibility", "visible");
      showTip(e.clientX, e.clientY, D.orgs[orgsOfAccount[d.a][0]].n, [["Obunachilar", full(d.f)], ["Odatdagi ko‘rish", full(d.v)], ["Ko‘rish darajasi", percent(d.v / d.f * 100)]]);
    });
    hit.addEventListener("pointerleave", () => { ring.setAttribute("visibility", "hidden"); hideTip(); });
    hit.addEventListener("click", (e) => { const d = near(e); if (d) openProfile(orgsOfAccount[d.a][0]); });
    svg.append(ring, hit); box.append(svg);
  };
  return figure({
    title: "Auditoriya va ko‘rishlar", note: "Har nuqta bitta hisob, tik o‘qda odatdagi postining ko‘rishlari. Yuqoriroqdagi hisob obunachisiga nisbatan ko‘proq ko‘riladi. Shkala logarifmik.",
    draw: (box) => {
      if (!facets.length) return box.append(h("p", { class: "empty" }, "Kamida 3 ta posti bor hisoblar yetarli emas. Davrni kengaytiring."));
      const grid = h("div", { class: "facets" }); box.append(grid);
      const boxes = facets.map((f) => { const inner = h("div"); grid.append(h("div", null, h("h3", null, swatch(PLATFORMS[f.p].color), PLATFORMS[f.p].name), inner)); return inner; });
      facets.forEach((f, i) => draw(boxes[i], f));
    },
    table: () => dataTable(["Tashkilot", "Tarmoq", "Obunachilar", "Odatdagi ko‘rish", "Ko‘rish darajasi"], facets.flatMap((f) => f.dots).sort((a, b) => b.v / b.f - a.v / a.f)
      .map((d) => [D.orgs[orgsOfAccount[d.a][0]].n, PLATFORMS[A.p[d.a]].name, full(d.f), full(d.v), percent(d.v / d.f * 100)])),
  });
}
function postList(list, metric, limit, showOrg = true) {
  const main = { views: (i) => [short(X.v[i]), "ko‘rish"], likes: (i) => [short(X.l[i]), "reaksiya"], index: (i) => [times(viewIndex(i)), `${short(X.v[i])} ko‘rish`] }[metric];
  if (!list.length) return h("p", { class: "empty" }, "Bu tanlovda mos post yo‘q.");
  return h("ol", { class: "posts" }, list.slice(0, limit).map((i, k) => {
    const [value, unit] = main(i), url = postUrl(i), p = PLATFORMS[A.p[X.a[i]]], org = orgOfPost(i);
    return h("li", null, h("span", { class: "rank" }, k + 1),
      h("div", null, url ? h("a", { class: "body", href: url, target: "_blank", rel: "noopener" }, postTitle(i)) : h("span", { class: "body" }, postTitle(i)),
        h("p", { class: "by" }, org && showOrg ? orgLink(org) : null, h("span", { class: "tag" }, swatch(p.color), p.name), h("span", null, `${dayLabel(dayOf[i])}, ${clock(X.t[i])}`))),
      h("span", { class: "nums" }, value, h("small", null, unit)));
  }));
}
function viewContent(data) {
  const readable = data.posts.filter((i) => topText.has(i));
  const lists = { views: readable.filter((i) => X.v[i] >= 0).sort((a, b) => X.v[b] - X.v[a]), likes: readable.filter((i) => X.l[i] > 0).sort((a, b) => X.l[b] - X.l[a]), index: unusual(data.posts) };
  return [
    h("section", { class: "sheet cols" }, h("div", { class: "cell s7" }, heatmap(data)), h("div", { class: "cell s5" }, typePerformance(data))),
    h("section", { class: "sheet" }, h("div", { class: "cell" }, audienceFacets(data))),
    h("section", { class: "sheet" }, h("div", { class: "cell" }, h("div", { class: "head" },
      h("div", null, h("h2", null, "Eng yaxshi postlar"), h("p", { class: "note" }, state.top === "index" ? "Hisobning odatdagi postidan kamida 3 barobar ko‘p ko‘rilgan postlar." : rangeText(data.range))),
      h("div", { class: "tools" }, switcher("Saralash", [["views", "Ko‘rishlar"], ["likes", "Reaksiyalar"], ["index", "Kutilmagan natija"]], state.top, (id) => { state.top = id; update(); }))),
    postList(lists[state.top], state.top, 20))),
  ];
}

const SEATS = ["var(--p0)", "var(--p1)", "var(--p2)", "var(--p3)"];
function viewCompare(data) {
  const everyone = slice(state.platforms, -1), byOrg = new Map(everyone.rows.map((r) => [r.org.i, r]));
  if (!state.picks) state.picks = data.rows.filter((r) => r.followers).sort((a, b) => b.followers - a.followers).slice(0, 3).map((r) => r.org.i);
  const picks = state.picks.map((i) => byOrg.get(i)).filter(Boolean);
  const choose = h("select", { "aria-label": "Tashkilot qo‘shish", onchange: (e) => { if (e.target.value) { state.picks = [...state.picks, Number(e.target.value)]; update(); } } },
    h("option", { value: "" }, "Tashkilot qo‘shish…"), D.orgs.filter((o) => !state.picks.includes(o.i) && byOrg.get(o.i).followers !== null).map((o) => h("option", { value: o.i }, o.n)));
  const nodes = [h("section", { class: "sheet" }, h("div", { class: "cell" }, h("h2", null, "Tashkilotlarni taqqoslash"), h("p", { class: "note" }, `To‘rttagacha tashkilot tanlang. ${rangeText(data.range)}.`),
    h("div", { class: "picks" }, picks.map((r, k) => h("span", { class: "pick" }, swatch(SEATS[k]), orgLink(r.org), h("button", { type: "button", "aria-label": `${r.org.n}ni olib tashlash`, onclick: () => { state.picks = state.picks.filter((i) => i !== r.org.i); update(); } }, "×"))),
      picks.length < 4 ? choose : null)))];
  if (!picks.length) return nodes;
  const metrics = [["Obunachilar", "followers", full], ["Postlar", "posts", full], ["Ko‘rishlar", "views", full], ["Postga o‘rtacha ko‘rish", "average", full], ["Ko‘rish darajasi", "rate", percent], ["Faollik darajasi", "engagement", percent]];
  nodes.push(h("section", { class: "sheet" }, h("div", { class: "cell" }, h("div", { class: "versus" }, metrics.map(([name, key, format]) => {
    const max = Math.max(...picks.map((r) => r[key] || 0), 0.0001);
    return h("div", null, h("h3", null, name), h("div", { class: "rows" }, picks.map((r, k) => barRow({ name: r.org.n, value: r[key] === null ? "–" : format(r[key]), share: (r[key] || 0) / max, color: SEATS[k] }))));
  })))));
  const ids = picks.map((r) => r.org.i), posts = everyone.posts.filter((i) => orgsOfAccount[X.a[i]].some((o) => ids.includes(o)));
  const [measureName, valueOf] = MEASURES[state.measure];
  const bins = timeBins(posts, data.range, ids, (i) => orgsOfAccount[X.a[i]].find((o) => ids.includes(o)), valueOf);
  nodes.push(h("section", { class: "sheet" }, h("div", { class: "cell" }, figure({
    title: `${measureName}, ${data.range.days === 1 ? "soatlar" : "kunlar"} bo‘yicha`,
    tools: switcher("Ko‘rsatkich", Object.entries(MEASURES).map(([id, m]) => [id, m[0]]), state.measure, (id) => { state.measure = id; update(); }),
    draw: (box) => (posts.length ? lines(box, picks.map((r, k) => ({ name: r.org.n, color: SEATS[k], points: bins.map((b) => b.values[k]) })), bins.map((b) => b.tick)) : box.append(h("p", { class: "empty" }, "Bu davrda tanlangan tashkilotlar post chiqarmagan."))),
    legend: () => h("ul", { class: "legend" }, picks.map((r, k) => h("li", null, h("i", { class: "line", style: { "--c": SEATS[k] } }), r.org.n))),
    table: () => dataTable([data.range.days === 1 ? "Soat" : "Kun", ...picks.map((r) => r.org.n)], bins.map((b) => [b.label, ...b.values.map(full)]).reverse()),
  }))));
  return nodes;
}

function viewHealth() {
  const groups = [["ok", "#0a7d1c", "#fff"], ["partial", "#fbb315", "#14203a"], ["no_data", "#8796b3", "#14203a"], ["not_found", "#dc3c3d", "#fff"], ["error", "#dc3c3d", "#fff"], ["", "var(--line-strong)", "var(--ink)"]];
  const runs = new Map(D.meta.runs.map((r) => [r.platform, r]));
  const lines = PLATFORMS.map((p) => {
    const list = A.p.map((v, a) => a).filter((a) => A.p[a] === p.i), run = runs.get(p.id);
    const parts = groups.map(([id, color, ink]) => ({ id, color, ink, n: list.filter((a) => (id === "error" ? ["error", "blocked"].includes(A.st[a]) : A.st[a] === id)).length })).filter((g) => g.n);
    const when = run ? run.finished_at.slice(0, 16).split("T") : null;
    return h("div", null, h("div", { class: "line" }, h("h3", { class: "tag" }, swatch(p.color), p.name), h("p", null, run && run.state === "skipped" ? `Ulanmagan: ${run.message}` : when ? `Oxirgi yig‘ish: ${isoLabel(when[0])}, ${when[1]}` : "")),
      h("div", { class: "segbar", role: "img", "aria-label": parts.map((g) => `${STATUS[g.id]}: ${g.n}`).join(", ") }, parts.map((g) => withTip(h("span", { style: { "--n": g.n, "--c": g.color, "--t": g.ink } }, g.n / list.length > 0.05 ? String(g.n) : ""), () => [STATUS[g.id], [["Hisoblar", full(g.n)], ["Ulushi", percent(g.n / list.length * 100)]]]))),
      h("ul", { class: "legend" }, parts.map((g) => h("li", null, swatch(g.color), `${STATUS[g.id]}: ${g.n}`))));
  });
  const broken = A.p.map((_, a) => a).filter((a) => ["not_found", "no_data", "error", "blocked"].includes(A.st[a]) && (state.sector < 0 || orgsOfAccount[a].some((o) => D.orgs[o].s === state.sector)) && state.platforms.has(A.p[a]))
    .sort((a, b) => (A.st[a] === "not_found" ? 0 : 1) - (A.st[b] === "not_found" ? 0 : 1) || A.p[a] - A.p[b]);
  const terms = [
    ["Obunachilar", "Oxirgi kun oxiridagi son. YouTube uni yaxlitlab beradi."],
    ["Ko‘rishlar", "Davr ichida chiqqan postlarning hozirgacha yig‘ilgan ko‘rishlari. Telegram 1 000 dan katta sonni yaxlitlaydi, Instagram faqat Reels ko‘rishlarini beradi va reklama orqali ko‘rishlarni ham qo‘shadi."],
    ["Ko‘rish darajasi", "Post ko‘rishlari ÷ obunachilar. Tashkilotning o‘rtadagi (mediana) posti olinadi. 100% dan yuqori bo‘lsa, postni obuna bo‘lmaganlar ham ko‘rgan."],
    ["Faollik darajasi", "(Reaksiya + izoh) ÷ obunachilar, har post uchun o‘rtacha. Telegram izohlar sonini ochiq bermaydi."],
    ["Odatdagiga nisbatan", "Post ko‘rishlari ÷ shu hisob postlarining medianasi. Faqat Instagram tanlansa, ko‘rishlar o‘rniga reaksiyalar olinadi. Kamida 5 ta posti bor hisoblar uchun. Oxirgi kun postlari kirmaydi, ular hali ko‘rish yig‘yapti."],
    ["Umumiy hisob", "Bitta sahifani ikki tashkilot ko‘rsatgan bo‘lsa, u ikkalasining qatorida turadi, umumiy sonlarda esa bir marta hisoblanadi."],
  ];
  return [
    h("section", { class: "sheet cols" }, h("div", { class: "cell s6" }, h("div", { class: "head" }, h("div", null, h("h2", null, "Yig‘ish holati"), h("p", { class: "note" }, `Ma’lumot ${isoLabel(D.meta.day)} kuni oxiriga. Har kecha 00:01 da yangilanadi.`))), h("div", { class: "health" }, lines)),
      h("div", { class: "cell s6" }, h("div", { class: "head" }, h("h2", null, "Ko‘rsatkichlar qanday hisoblanadi")), h("dl", { class: "terms" }, terms.map(([t, d]) => h("div", null, h("dt", null, t), h("dd", null, d)))))),
    h("section", { class: "sheet" }, h("div", { class: "cell" }, h("div", { class: "head" }, h("div", null, h("h2", null, "Tekshirish kerak bo‘lgan hisoblar"), h("p", { class: "note" }, "Havolani repo’dagi config papkasidagi Excel ro‘yxatida to‘g‘rilang."))),
      broken.length ? h("div", { class: "scroll" }, h("table", null, h("thead", null, h("tr", null, ["Tashkilot", "Tarmoq", "Hisob", "Holat", "Izoh"].map((c) => h("th", { class: "left", scope: "col" }, c)))),
        h("tbody", null, broken.map((a) => h("tr", null, h("td", { class: "left" }, orgsOfAccount[a].map((o) => D.orgs[o].n).join(", ")), h("td", { class: "left" }, h("span", { class: "tag" }, swatch(PLATFORMS[A.p[a]].color), PLATFORMS[A.p[a]].name)),
          h("td", { class: "left" }, h("a", { href: safeUrl(A.u[a]), target: "_blank", rel: "noopener" }, A.h[a])), h("td", { class: "left" }, STATUS[A.st[a]]), h("td", { class: "left muted" }, KIND_NAMES[A.k[a]] ? `Bu ${KIND_NAMES[A.k[a]]}` : A.m[a])))))) : h("p", { class: "empty" }, "Hamma havola ishlayapti."))),
  ];
}

/* ------------------------------------------------------------------ 9. Tashkilot oynasi */

const dialog = document.getElementById("profile");
function openProfile(index) {
  hideTip();
  const org = D.orgs[index], data = slice(new Set(PLATFORMS.map((p) => p.i)), org.s), row = data.rows.find((r) => r.org.i === index);
  const posts = data.posts.filter((i) => org.a.includes(X.a[i])), ids = [...new Set(org.a.filter((a) => collected[a]).map((a) => A.p[a]))].sort();
  const place = (key) => { const list = data.rows.filter((r) => r[key] !== null && r[key] !== undefined).sort((a, b) => b[key] - a[key]); const at = list.indexOf(row); return at < 0 || !row[key] ? "" : `sohada ${at + 1}-o‘rin, ${list.length} tadan`; };
  const fact = (name, value, foot) => h("div", null, h("dt", null, name), h("dd", null, value), h("p", null, foot));
  const maxFollowers = Math.max(...org.a.map((a) => A.f[a]), 1);
  const bins = timeBins(posts, data.range, ids, (i) => A.p[X.a[i]], () => 1);
  const chart = h("div", { class: "chart" }), trend = h("div", { class: "chart" });
  const readable = posts.filter((i) => topText.has(i) && X.v[i] >= 0).sort((a, b) => X.v[b] - X.v[a]);
  dialog.replaceChildren(...[
    h("header", null, h("div", null, h("h2", { id: "profile-title" }, org.n), h("p", null, `${D.meta.sectors[org.s]}, ${rangeText(data.range)}`)), h("button", { class: "ghost", type: "button", onclick: () => dialog.close() }, "Yopish")),
    h("section", null, h("dl", { class: "facts" }, fact("Obunachilar", short(row.followers), place("followers")), fact("Postlar", full(row.posts), place("posts")), fact("Ko‘rishlar", short(row.views), place("views")),
      fact("Postga o‘rtacha", short(row.average), place("average")), fact("Ko‘rish darajasi", percent(row.rate), place("rate")), fact("Faollik darajasi", percent(row.engagement), place("engagement")))),
    h("section", null, h("h3", null, "Hisoblari"), h("div", { class: "rows" }, org.a.slice().sort((a, b) => A.p[a] - A.p[b]).map((a) => {
      const value = A.f[a] >= 0 ? short(A.f[a]) : STATUS[A.st[a]];
      const item = barRow({ name: PLATFORMS[A.p[a]].name, small: A.h[a], value, share: Math.max(0, A.f[a]) / maxFollowers, color: PLATFORMS[A.p[a]].color });
      const url = safeUrl(A.u[a]), link = item.querySelector(".name small");
      if (url) link.replaceChildren(h("a", { href: url, target: "_blank", rel: "noopener" }, A.h[a]));
      return item;
    }))),
    D.days.length > 1 ? h("section", null, h("h3", null, "Obunachilar o‘zgarishi"), trend) : null,
    h("section", null, h("h3", null, data.range.days === 1 ? "Postlar, soatlar bo‘yicha" : "Postlar, kunlar bo‘yicha"), chart, ids.length > 1 ? platformLegend(ids) : null),
    h("section", null, h("h3", null, "Eng ko‘p ko‘rilgan postlari"), postList(readable, "views", 5, false)),
    h("section", null, h("button", { class: "plain", type: "button", onclick: () => { dialog.close(); state.picks = [...new Set([...(state.picks || []).slice(0, 3), index])]; go("taqqoslash"); } }, "Taqqoslashga qo‘shish")),
  ].filter(Boolean));
  if (!dialog.open) dialog.showModal();
  dialog.scrollTop = 0;
  dialog.append(tip);
  if (posts.length) columns(chart, "profile", bins, ids.map((p) => PLATFORMS[p])); else chart.append(h("p", { class: "empty" }, "Bu davrda post yo‘q."));
  if (D.days.length > 1) {
    const from = Math.max(0, D.days.length - Math.max(7, state.period) - 1), days = D.days.slice(from);
    const points = days.map((_, k) => { let sum = 0, all = true; org.a.forEach((a) => { if (A.f[a] >= 0) { const v = followerHistory(a)[from + k]; if (v < 0) all = false; else sum += v; } }); return all ? sum : null; });
    if (points.some((v) => v !== null)) lines(trend, [{ name: "Obunachilar", color: "var(--p0)", points }], days.map(isoLabel), { height: 200, zero: false, format: full });
  }
  grow(dialog);
}
dialog.addEventListener("close", () => { hideTip(); document.body.append(tip); });
dialog.addEventListener("click", (e) => { if (e.target === dialog) dialog.close(); });

/* ------------------------------------------------------------------ 10. Boshqaruv */

const root = document.getElementById("view");
function renderControls() {
  document.getElementById("tabs").replaceChildren(...VIEWS.map(([id, text]) => h("button", { type: "button", "aria-current": state.view === id ? "page" : null, onclick: () => go(id) }, text)));
  const live = PLATFORMS.filter((p) => livePlatforms[p.i]).length;
  const filters = document.getElementById("filters"), focused = filters.contains(document.activeElement) ? [...filters.querySelectorAll("button,select")].indexOf(document.activeElement) : -1;
  const sector = h("select", { "aria-label": "Soha", onchange: (e) => { state.sector = Number(e.target.value); update(); } }, h("option", { value: -1 }, "Hamma sohalar"), D.meta.sectors.map((name, i) => h("option", { value: i }, name)));
  sector.value = state.sector;
  const bar = [
    h("div", { class: "seg", role: "group", "aria-label": "Davr" }, PERIODS.map(([n, text]) => h("button", { type: "button", "aria-pressed": String(state.period === n), onclick: () => { state.period = n; update(); } }, text))),
    h("div", { class: "chips", role: "group", "aria-label": "Tarmoqlar" }, PLATFORMS.map((p) => h("button", {
      type: "button", "aria-pressed": String(state.platforms.has(p.i)), disabled: !livePlatforms[p.i], title: livePlatforms[p.i] ? null : "Hali ulanmagan", style: { "--c": p.color },
      onclick: () => {
        const next = new Set(state.platforms), all = next.size === live;
        if (all && live > 1) { next.clear(); next.add(p.i); } else if (next.has(p.i)) next.delete(p.i); else next.add(p.i);
        if (!next.size) PLATFORMS.forEach((q) => livePlatforms[q.i] && next.add(q.i));
        state.platforms = next; update();
      } }, h("i", { "aria-hidden": "true" }), p.name))),
    sector,
  ];
  filters.replaceChildren(...bar, searchBox);
  if (focused >= 0) { const again = filters.querySelectorAll("button,select")[focused]; if (again) again.focus(); }
}
const searchBox = (() => {
  const list = h("ul", { class: "options", id: "options", role: "listbox", hidden: true });
  const input = h("input", { type: "search", placeholder: "Tashkilotni qidirish", role: "combobox", "aria-label": "Tashkilotni qidirish", "aria-expanded": "false", "aria-controls": "options", autocomplete: "off" });
  const keys = D.orgs.map((o) => plainKey([o.n, ...o.a.map((a) => `${A.h[a]} ${A.t[a]}`)].join(" ")));
  let found = [], at = 0;
  const close = () => { list.hidden = true; input.setAttribute("aria-expanded", "false"); input.removeAttribute("aria-activedescendant"); };
  const pick = (org) => { close(); input.value = ""; input.blur(); openProfile(org.i); };
  const draw = () => {
    list.replaceChildren(...(found.length ? found.map((o, k) => h("li", { id: `option-${k}`, role: "option", "aria-selected": String(k === at), onpointerdown: (e) => { e.preventDefault(); pick(o); } }, o.n, h("span", null, D.meta.sectors[o.s]))) : [h("li", { class: "none" }, "Bunday tashkilot topilmadi")]));
    list.hidden = false; input.setAttribute("aria-expanded", "true");
    if (found.length) { input.setAttribute("aria-activedescendant", `option-${at}`); list.children[at].scrollIntoView({ block: "nearest" }); }
  };
  input.addEventListener("input", () => {
    const words = plainKey(input.value).split(/\s+/).filter(Boolean);
    if (!words.length) return close();
    found = D.orgs.filter((o, i) => words.every((w) => keys[i].includes(w))).sort((a, b) => plainKey(b.n).startsWith(words[0]) - plainKey(a.n).startsWith(words[0])).slice(0, 12); at = 0; draw();
  });
  input.addEventListener("keydown", (e) => {
    if (e.key === "Escape") return close();
    if (list.hidden || !found.length) return;
    if (e.key === "ArrowDown" || e.key === "ArrowUp") { e.preventDefault(); at = (at + (e.key === "ArrowDown" ? 1 : found.length - 1)) % found.length; draw(); }
    if (e.key === "Enter") { e.preventDefault(); pick(found[at]); }
  });
  input.addEventListener("blur", close);
  return h("div", { class: "search" }, input, list);
})();

function update() {
  hideTip(); writeHash(); renderControls();
  const data = slice(), build = { umumiy: viewOverview, reyting: viewRanking, kontent: viewContent, taqqoslash: viewCompare, holat: viewHealth }[state.view];
  const keep = scrollY;
  mounted = [];
  root.style.minHeight = root.offsetHeight + "px";
  root.replaceChildren(...build(data));
  mounted.forEach((run) => run());
  root.style.minHeight = "";
  scrollTo({ top: keep, behavior: "instant" });
  grow(root);
}
function go(view) {
  state.view = view;
  const change = () => { update(); scrollTo({ top: 0, behavior: "instant" }); };
  if (document.startViewTransition && !still()) document.startViewTransition(change); else change();
}

/* ------------------------------------------------------------------ 11. Agentlik, slogan va ko'rinish */

const AGENCY = D.meta.agency;
const GLYPHS = {
  plane: "M21 4 3 11l6 2.2M21 4l-3.2 15.5L9 13.2M21 4 9 13.2V19l3.2-3.4",
  globe: "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18M3.3 9.5h17.4M3.3 14.5h17.4M12 3c-5 5.6-5 12.4 0 18 5-5.6 5-12.4 0-18",
  sliders: "M4 7h9M17 7h3M4 17h3M11 17h9M15 4.5v5M9 14.5v5",
  sun: "M12 7.5a4.5 4.5 0 1 0 0 9 4.5 4.5 0 0 0 0-9M12 2v2.5M12 19.5V22M2 12h2.5M19.5 12H22M4.9 4.9l1.8 1.8M17.3 17.3l1.8 1.8M4.9 19.1l1.8-1.8M17.3 6.7l1.8-1.8",
  moon: "M20 14.2A8.2 8.2 0 0 1 9.8 4 8.2 8.2 0 1 0 20 14.2",
};
const glyph = (id) => s("svg", { viewBox: "0 0 24 24", class: "glyph", "aria-hidden": "true" }, s("path", { d: GLYPHS[id] }));
const agencyLinks = () => [["plane", "Telegram", " kanalimiz", AGENCY.telegram], ["globe", "Sayt", "imiz", AGENCY.sayt]]
  .filter(([, , , url]) => safeUrl(url || ""))
  .map(([icon, text, extra, url]) => h("a", { class: "ghost", href: url, target: "_blank", rel: "noopener" }, glyph(icon), h("span", null, text, h("span", { class: "extra" }, extra))));

const store = {
  get(key) { try { return localStorage.getItem(key); } catch (error) { return null; } },
  set(key, value) { try { if (value === null) localStorage.removeItem(key); else localStorage.setItem(key, value); } catch (error) { /* xotira yopiq bo'lsa ham ishlaydi */ } },
};
const page = document.documentElement;
const themeButton = h("button", { class: "ghost", type: "button", onclick: () => { const next = page.dataset.theme === "dark" ? "light" : "dark"; store.set("rejim", next); setTheme(next); } });
function setTheme(theme) {
  page.dataset.theme = theme;
  themeButton.replaceChildren(glyph(theme === "dark" ? "sun" : "moon"), h("span", { class: "text" }, theme === "dark" ? "Kun" : "Tun", h("span", { class: "extra" }, " rejimi")));
  field.recolor();
}

const COLORS = [["", "SNS ko‘k", "#1d71b8"], ["firuza", "Firuza", "#0b8a94"], ["yashil", "Yashil", "#1f8a4c"], ["binafsha", "Binafsha", "#6a4cc4"],
  ["anor", "Anor", "#a8324a"], ["zar", "Zarg‘aldoq", "#c25a12"], ["grafit", "Grafit", "#4a5563"]];
function setColor(id) {
  if (id) page.dataset.rang = id; else delete page.dataset.rang;
  field.recolor();
}
const look = document.getElementById("look");
const lookButton = h("button", { class: "ghost", type: "button", popovertarget: "look" }, glyph("sliders"), h("span", { class: "text" }, "Ko‘rinish"));
function drawLook() {
  const current = COLORS.find(([id]) => id === (page.dataset.rang || "")) || COLORS[0], on = page.dataset.slogan !== "off";
  const pick = (id) => { store.set("rang", id || null); setColor(id); drawLook(); look.querySelector('[aria-pressed="true"]').focus(); };
  look.replaceChildren(
    h("h2", { id: "look-title" }, "Ko‘rinish"),
    h("h3", null, "Asosiy rang", h("span", null, current[1])),
    h("div", { class: "colors", role: "group", "aria-label": "Asosiy rang" }, COLORS.map(([id, name, color]) =>
      h("button", { type: "button", title: name, "aria-label": name, "aria-pressed": String(id === current[0]), style: { "--c": color }, onclick: () => pick(id) }))),
    h("label", null, h("input", { type: "checkbox", checked: on, onchange: (e) => { store.set("slogan", e.target.checked ? null : "off"); setSlogans(e.target.checked); } }), "Sloganlar almashib tursin"),
    h("button", { class: "plain", type: "button", onclick: () => { store.set("rang", null); store.set("slogan", null); setColor(""); setSlogans(true); drawLook(); } }, "Asl holatiga qaytarish"),
    h("p", { class: "note" }, "Tanlov faqat shu brauzerda saqlanadi."));
}
look.addEventListener("beforetoggle", (e) => {
  if (e.newState !== "open") return;
  drawLook();
  const box = lookButton.getBoundingClientRect();
  look.style.top = box.bottom + 8 + "px";
  look.style.right = Math.max(12, document.documentElement.clientWidth - box.right) + "px";
});

/* Yuqoridagi va pastdagi slogan bir vaqtda almashadi, lekin matni har xil. */
const SLOGAN_TIME = 7000;
const sloganNodes = [document.getElementById("slogan"), h("p", { class: "slogan" })];
let sloganAt = Math.floor(Math.random() * (AGENCY.sloganlar.length || 1)), sloganHold = false;
function setSlogans(on) { if (on) delete page.dataset.slogan; else page.dataset.slogan = "off"; }
function drawSlogan() {
  const list = AGENCY.sloganlar;
  sloganNodes.forEach((node, k) => {
    const text = list[(sloganAt + k * (list.length >> 1)) % list.length] || "";
    node.replaceChildren(h("span", null, text.split(" ").flatMap((word, i) => [i ? " " : null, h("span", { class: "word" }, h("span", { style: { "--i": i } }, word))])));
    node.classList.remove("out"); node.classList.add("in");
  });
  field.ripple(sloganNodes[0]);
}
function nextSlogan() {
  if (sloganHold || document.hidden || page.dataset.slogan === "off" || AGENCY.sloganlar.length < 2) return;
  sloganAt = (sloganAt + 1) % AGENCY.sloganlar.length;
  if (still()) return drawSlogan();
  sloganNodes.forEach((node) => { node.classList.remove("in"); node.classList.add("out"); });
  setTimeout(drawSlogan, 620);
}
sloganNodes.forEach((node) => { // o'qib olish uchun to'xtaydi
  node.addEventListener("pointerenter", () => { sloganHold = true; });
  node.addEventListener("pointerleave", () => { sloganHold = false; });
});

const logo = document.getElementById("logo"), home = document.getElementById("home");
home.href = AGENCY.sayt; logo.alt = AGENCY.nom;
document.getElementById("asof").textContent = `Ma’lumot: ${isoLabel(D.meta.day)} oxiriga`;
document.getElementById("actions").append(...agencyLinks(), lookButton, themeButton);
const made = D.meta.generated.slice(0, 16).split("T");
document.getElementById("foot").append(
  h("div", { class: "foot-main" },
    h("a", { class: "logo", href: AGENCY.sayt, target: "_blank", rel: "noopener" }, h("img", { src: logo.src, width: 224, height: 74, alt: AGENCY.nom })),
    sloganNodes[1], h("div", { class: "foot-links" }, agencyLinks())),
  h("div", { class: "foot-line" },
    h("p", { class: "copy" }, `© ${Math.max(2027, Number(made[0].slice(0, 4)))} ${AGENCY.nom}`),
    h("p", null, `Sahifa yangilangan: ${isoLabel(made[0])}, ${made[1]}`),
    h("p", null, "Manba: tashkilotlarning ochiq sahifalari va rasmiy API’lar")));

const savedColor = store.get("rang");
if (COLORS.some(([id]) => id === savedColor)) setColor(savedColor);
setSlogans(store.get("slogan") !== "off");
setTheme(store.get("rejim") || (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light"));

readHash();
addEventListener("hashchange", () => { readHash(); update(); });
let lastWidth = innerWidth, resizeTimer;
addEventListener("resize", () => { clearTimeout(resizeTimer); resizeTimer = setTimeout(() => { if (innerWidth !== lastWidth) { lastWidth = innerWidth; mounted.slice(state.view === "umumiy" ? 1 : 0).forEach((run) => run()); } }, 150); });
update();
drawSlogan();
setInterval(nextSlogan, SLOGAN_TIME);

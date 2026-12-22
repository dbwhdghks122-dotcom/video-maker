/* 영상 만들기 v3.5 — 폰 우선 화면 (즉시 반응 · 되돌리기 · 사진 크게 보기 · 튜토리얼) */
(() => {
const m = location.hash.match(/t=([0-9a-f]+)/);
if (m) { try { localStorage.setItem("tok", m[1]); } catch (e) {} history.replaceState(null, "", location.pathname); }
const TOKEN = m ? m[1] : (() => { try { return localStorage.getItem("tok") || ""; } catch (e) { return ""; } })();
const $ = (s, el = document) => el.querySelector(s);
const IS_PC = () => window.matchMedia("(min-width: 900px)").matches;
const LS = { get: (k, d) => { try { const v = localStorage.getItem(k); return v === null ? d : v; } catch (e) { return d; } }, set: (k, v) => { try { localStorage.setItem(k, v); } catch (e) {} } };

function h(tag, props, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(props || {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k === "class") el.className = v;
    else if (k === "style" && typeof v === "object") Object.assign(el.style, v);
    else if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else if (k === "html") el.innerHTML = v;
    else if (k in el && !["list", "type"].includes(k)) el[k] = v;
    else el.setAttribute(k, v === true ? "" : v);
  }
  for (const c of kids.flat(9)) { if (c === null || c === undefined || c === false) continue; el.append(c instanceof Node ? c : document.createTextNode(String(c))); }
  return el;
}
const svg = (d) => { const s = document.createElementNS("http://www.w3.org/2000/svg", "svg"); s.setAttribute("viewBox", "0 0 24 24"); s.innerHTML = d; return s; };
const P_ = (d, w = 2) => `<path d="${d}" fill="none" stroke="currentColor" stroke-width="${w}" stroke-linecap="round" stroke-linejoin="round"/>`;
const ICON = {
  search: P_("M10.5 4a6.5 6.5 0 1 0 0 13 6.5 6.5 0 0 0 0-13zM15.5 15.5L20 20"),
  photos: '<rect x="3" y="5" width="18" height="14" rx="3" fill="none" stroke="currentColor" stroke-width="2"/><circle cx="9" cy="10" r="1.8" fill="currentColor"/>' + P_("M5 17l4.5-4.5 3 3 2.5-2.5L19 17"),
  kids: '<circle cx="9" cy="9" r="3.2" fill="none" stroke="currentColor" stroke-width="2"/><circle cx="16.5" cy="10" r="2.6" fill="none" stroke="currentColor" stroke-width="2"/>' + P_("M3.5 19c.8-3 3-4.5 5.5-4.5s4.7 1.5 5.5 4.5M14.5 15.2c.6-.3 1.3-.5 2-.5 2 0 3.6 1.3 4.2 3.8"),
  story: '<rect x="3" y="4" width="8" height="7" rx="2" fill="none" stroke="currentColor" stroke-width="2"/><rect x="13" y="4" width="8" height="7" rx="2" fill="none" stroke="currentColor" stroke-width="2"/><rect x="3" y="13" width="8" height="7" rx="2" fill="none" stroke="currentColor" stroke-width="2"/><rect x="13" y="13" width="8" height="7" rx="2" fill="none" stroke="currentColor" stroke-width="2"/>',
  music: P_("M9 18V6l11-2v12") + '<circle cx="6.5" cy="18" r="2.6" fill="none" stroke="currentColor" stroke-width="2"/><circle cx="17.5" cy="16" r="2.6" fill="none" stroke="currentColor" stroke-width="2"/>',
  make: '<rect x="3" y="5" width="18" height="14" rx="3" fill="none" stroke="currentColor" stroke-width="2"/><path d="M10 9.2v5.6l4.8-2.8z" fill="currentColor"/>',
  close: P_("M6 6l12 12M18 6L6 18", 2.2), back: P_("M15 5l-7 7 7 7", 2.4), chev: P_("M9 6l6 6-6 6", 2.2), more: '<circle cx="5" cy="12" r="1.8" fill="currentColor"/><circle cx="12" cy="12" r="1.8" fill="currentColor"/><circle cx="19" cy="12" r="1.8" fill="currentColor"/>',
  big: '<rect x="4" y="5" width="16" height="14" rx="2.5" fill="none" stroke="currentColor" stroke-width="2"/>',
  grid4: '<rect x="4" y="4" width="7" height="7" rx="1.6" fill="none" stroke="currentColor" stroke-width="2"/><rect x="13" y="4" width="7" height="7" rx="1.6" fill="none" stroke="currentColor" stroke-width="2"/><rect x="4" y="13" width="7" height="7" rx="1.6" fill="none" stroke="currentColor" stroke-width="2"/><rect x="13" y="13" width="7" height="7" rx="1.6" fill="none" stroke="currentColor" stroke-width="2"/>',
  off: '<circle cx="12" cy="12" r="8.5" fill="none" stroke="currentColor" stroke-width="2"/>' + P_("M6 18L18 6"),
  focus: '<circle cx="12" cy="12" r="3" fill="none" stroke="currentColor" stroke-width="2"/>' + P_("M4 8V5a1 1 0 011-1h3M16 4h3a1 1 0 011 1v3M20 16v3a1 1 0 01-1 1h-3M8 20H5a1 1 0 01-1-1v-3"),
  trash: P_("M5 7h14M10 11v6M14 11v6M7 7l1 12h8l1-12M9 7V4h6v3"),
  up: P_("M12 16V4M7 9l5-5 5 5M5 20h14", 2.2), play: '<path d="M8 5.5v13l11-6.5z" fill="currentColor"/>',
  warn: P_("M12 8v5M12 16.5v.5") + P_("M10.3 3.9L2.6 17.5A2 2 0 004.3 20.5h15.4a2 2 0 001.7-3L13.7 3.9a2 2 0 00-3.4 0z"),
  help: '<circle cx="12" cy="12" r="9" fill="none" stroke="currentColor" stroke-width="2"/>' + P_("M9.5 9.5a2.5 2.5 0 114 2c-.9.6-1.5 1.1-1.5 2.2M12 17v.3"),
  qr: '<path d="M4 4h6v6H4zM14 4h6v6h-6zM4 14h6v6H4zM14 14h2v2h-2zM18 14h2v2h-2zM14 18h2v2h-2zM18 18h2v2h-2z" fill="currentColor"/>',
  folder: P_("M3 7a2 2 0 012-2h4l2 2h8a2 2 0 012 2v8a2 2 0 01-2 2H5a2 2 0 01-2-2z"), check: P_("M5 12.5l4.5 4.5L19 7.5", 2.6),
  select: '<circle cx="12" cy="12" r="8.5" fill="none" stroke="currentColor" stroke-width="2"/>' + P_("M8 12.3l2.8 2.8L16 9.6", 2.2),
  cal: '<rect x="3.5" y="5" width="17" height="15.5" rx="3" fill="none" stroke="currentColor" stroke-width="2"/>' + P_("M3.5 10h17M8 3v4M16 3v4", 2),
  sparkle: P_("M12 3v4M12 17v4M3 12h4M17 12h4M6 6l2.5 2.5M15.5 15.5L18 18M6 18l2.5-2.5M15.5 8.5L18 6"),
};
const TABS = [["photos", "사진"], ["kids", "아이"], ["story", "구성"], ["music", "노래"], ["make", "완성"]];
const NEXT = { photos: ["kids", "아이 얼굴에 이름 붙이기"], kids: ["story", "구성 보고 자막 넣기"], story: ["music", "노래 넣기"], music: ["make", "영상 만들기"] };

/* ------------------------------------------------------------ 통신 */
const net = { down: false };
function setNet(ok) {
  if (ok === !net.down) return;
  net.down = !ok;
  let b = $("#netbar");
  if (!b) { b = h("div", { id: "netbar", class: "netbar hidden" }, "PC와 연결이 끊겼어요 · 다시 연결하는 중…"); document.body.append(b); }
  b.classList.toggle("hidden", ok);
  if (ok) refresh().then(() => { staleAll(); refreshView(); });
}
async function api(path, body, raw) {
  const opt = { headers: { "X-Token": TOKEN } };
  if (raw) { opt.method = "POST"; Object.assign(opt.headers, raw.headers); opt.body = raw.body; }
  else if (body !== undefined) { opt.method = "POST"; opt.headers["Content-Type"] = "application/json"; opt.body = JSON.stringify(body); }
  let r;
  try { r = await fetch(path, opt); } catch (e) { setNet(false); throw new Error("PC와 연결이 안 돼요. PC 프로그램이 켜져 있고 같은 와이파이인지 확인해주세요"); }
  setNet(true);
  const j = await r.json().catch(() => ({}));
  if (r.status === 403) { needToken(); throw new Error(j.error || "접속 권한이 없어요"); }
  if (!r.ok) throw new Error(j.error || "오류가 났어요");
  return j;
}
const media = (u) => u + (u.includes("?") ? "&" : "?") + "t=" + TOKEN;
function toast(msg, o = {}) {
  const t = h("div", { class: "toast" + (o.bad ? " bad" : "") }, h("span", {}, msg));
  if (o.undo) t.append(h("button", { onclick: () => { t.remove(); o.undo(); } }, "되돌리기"));
  if (o.one) { document.querySelectorAll("#toasts .one").forEach((x) => x.remove()); t.classList.add("one"); }     // 연달아 누를 때 쌓이지 않게
  $("#toasts").append(t);
  while ($("#toasts").children.length > 3) $("#toasts").firstChild.remove();
  setTimeout(() => t.remove(), o.ms || (o.undo ? 6000 : o.bad ? 5000 : 2300));
}
async function copyText(t) {
  try { if (navigator.clipboard && window.isSecureContext) { await navigator.clipboard.writeText(t); return true; } } catch (e) {}
  const ta = h("textarea", { readonly: true, style: { position: "fixed", left: "0", top: "0", opacity: "0", fontSize: "16px" } });
  ta.value = t; document.body.append(ta); ta.focus(); ta.select(); ta.setSelectionRange(0, t.length);
  let ok = false; try { ok = document.execCommand("copy"); } catch (e) {}
  ta.remove(); return ok;
}
// 어려운 오류 글은 쉬운 말로 (자세한 내용은 PC 기록(log.txt)에 남아 있어요)
const easyErr = (m) => {
  m = String(m || "");
  const f = /^([^:]{2,30}?) ?실패: /.exec(m);
  if (f) return `${f[1]}에 실패했어요. 한 번 더 해보고, 계속되면 PC 프로그램을 껐다 켜주세요.`;
  if (/Traceback|Errno|WinError|PermissionError|NoneType|KeyError|IndexError|ValueError|TypeError|Exception/.test(m) || !/[가-힣]/.test(m))
    return "문제가 생겼어요. 한 번 더 해보고, 계속되면 PC 프로그램을 껐다 켜주세요.";
  return m.length > 140 ? m.slice(0, 140) + "…" : m;
};
const fail = (e) => toast(easyErr(e.message || String(e)), { bad: true });
const fmt = (s) => { s = Math.max(0, Math.round(s || 0)); return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`; };
const fmtL = (s) => { s = Math.round(s || 0); const mm = Math.floor(s / 60), r = s % 60; return mm ? (r ? `${mm}분 ${r}초` : `${mm}분`) : `${r}초`; };
const debounce = (fn, ms) => { let t; return (...a) => { clearTimeout(t); t = setTimeout(() => fn(...a), ms); }; };
const editing = () => stack.length > 0 || (document.activeElement && document.activeElement.matches("input,textarea,select"));
const dt = (s) => new Date(s);
const WD = "일월화수목금토";

/* ------------------------------------------------------------ 데이터: 있던 것 먼저 보여주고 새것은 뒤에서 */
const S = { st: null, tab: LS.get("tab", "photos"), rev: -1, which: "intro", up: null, showSmall: false, dirty: false, makeSeg: LS.get("mseg", "make") };
const URLS = { groups: "/api/groups", clusters: "/api/clusters", plan: "/api/plan", songs: "/api/songs", outputs: "/api/outputs", meta: "/api/meta", cleanup: "/api/cleanup", recommend: "/api/songs/recommend" };
const TAB_KEYS = { photos: ["groups", "cleanup"], kids: ["clusters", "plan"], story: ["plan", "groups"], music: ["songs", "plan", "recommend"], make: ["plan", "outputs", "meta", "groups", "clusters", "songs"] };
const D = {};
const data = (k) => D[k] && D[k].data;
const fresh = (k) => D[k] && D[k].data && (k === "meta" || D[k].rev === S.rev);
function load(k) {
  const d = D[k] || (D[k] = {});
  if (d.p) return d.p;
  const rev = S.rev;
  d.p = api(URLS[k]).then((x) => {
    const sig = JSON.stringify(x);
    d.changed = sig !== d.sig; d.sig = sig;
    if (d.changed || !d.data) d.data = x;
    d.rev = rev; return d.data;
  }).finally(() => { d.p = null; });
  return d.p;
}
function stale(...ks) { ks.forEach((k) => { if (D[k]) D[k].rev = -2; }); }
function staleAll() { Object.keys(D).forEach((k) => { if (k !== "meta") stale(k); }); }
function dropAll() { Object.keys(D).forEach((k) => { if (k !== "meta") delete D[k]; }); }
async function need(...ks) {
  const missing = ks.filter((k) => !data(k));
  if (missing.length) await Promise.all(missing.map(load));
  const old = ks.filter((k) => !fresh(k));
  if (old.length) Promise.all(old.map(load)).then(() => { if (old.some((k) => D[k].changed)) rerender(); }).catch(() => {});
  return ks.map(data);
}
function rerender() { if (!editing()) { S.keepScroll = true; render(); } else S.dirty = true; }
function refreshView() {
  if (!S.st || !S.st.analyzed) { if (!editing()) render(); else S.dirty = true; return; }
  const ks = TAB_KEYS[S.tab] || [];
  stale(...ks);
  Promise.all(ks.map(load)).then(() => { if (ks.some((k) => D[k].changed)) rerender(); }).catch(() => {});
}
function prefetch() {
  if (!S.st || !S.st.analyzed) return;
  ["plan", "groups", "clusters", "songs", "outputs", "meta", "cleanup"].reduce((p, k) => p.then(() => (fresh(k) ? null : load(k).catch(() => {}))), Promise.resolve());
}

/* ------------------------------------------------------------ 시트 (뒤로가기·아래로 쓸어서 닫기) */
const stack = [];
let skipPop = 0, afterPop = null;
/** 한 칸 뒤로 간 다음 바로 fn (정해진 시간을 기다리지 않음) */
function backThen(fn) { afterPop = fn; history.back(); }
/** 열려 있는 시트를 닫지 않고 내용만 바꾸기 (깜빡임 없이 다음 것으로) */
function swapSheet(title, body, opts = {}) {
  if (!stack.length) return openSheet(title, body, opts);
  stack[stack.length - 1] = { title, body, opts };
  paintSheet();
}
function openSheet(title, body, opts = {}) {
  stack.push({ title, body, opts });
  history.pushState({ sheet: stack.length }, "");
  paintSheet();
}
function paintSheet() {
  const top = stack[stack.length - 1];
  const wrap = $("#sheetWrap");
  if (!top) { wrap.classList.add("hidden"); wrap.classList.remove("viewer"); document.body.classList.remove("lock"); return; }
  wrap.classList.toggle("viewer", !!top.opts.viewer);
  document.body.classList.add("lock");
  const sb0 = $("#sheet .sb");
  const scroll = sb0 ? sb0.scrollTop : 0;
  const content = typeof top.body === "function" ? top.body() : top.body;
  if (top.opts.viewer) { $("#sheet").replaceChildren(content); }
  else {
    const back = stack.length > 1 ? h("button", { class: "icon-btn", "aria-label": "뒤로", onclick: () => history.back() }, svg(ICON.back)) : null;
    $("#sheet").replaceChildren(h("div", { class: "grab" }),
      h("div", { class: "sh" }, back, h("h3", {}, top.title), top.opts.right || null, h("button", { class: "icon-btn", "aria-label": "닫기", onclick: closeSheet }, svg(ICON.close))),
      h("div", { class: "sb" }, content));
    if (top.keepScroll) $("#sheet .sb").scrollTop = scroll;
    dragClose($("#sheet"));
  }
  top.keepScroll = true;
  wrap.classList.remove("hidden");
}
function popSheet() {
  const top = stack.pop();
  const v = $("#sheet video, #sheet audio"); if (v) v.pause();
  if (top && top.opts.onClose) top.opts.onClose();
  if (stack.length) { stack[stack.length - 1].keepScroll = true; paintSheet(); }
  else { paintSheet(); afterSheets(); }
}
function closeSheet(then) {
  const fn = typeof then === "function" ? then : null;     // 버튼에 바로 걸면 클릭 정보가 들어옴
  const n = stack.length;
  if (!n) { if (fn) fn(); return; }
  const v = $("#sheet video, #sheet audio"); if (v) v.pause();
  const cbs = stack.map((s) => s.opts.onClose).filter(Boolean);
  stack.length = 0; paintSheet(); cbs.forEach((f) => f());
  skipPop++; if (fn) afterPop = fn; history.go(-n);   // 여러 칸을 한 번에 되돌려도 popstate는 한 번만 옴
  afterSheets();
}
function afterSheets() { if (S.dirty) { S.dirty = false; S.keepScroll = true; render(); } }
window.addEventListener("popstate", () => {
  if (skipPop > 0) skipPop--; else if (stack.length) popSheet();
  if (afterPop) { const f = afterPop; afterPop = null; f(); }
});
$("#sheetWrap").addEventListener("click", (e) => { if (e.target.id === "sheetWrap" && !$("#sheetWrap").classList.contains("viewer")) closeSheet(); });
function dragClose(sheet) {
  if (IS_PC()) return;
  const zones = [sheet.querySelector(".grab"), sheet.querySelector(".sh")];
  let y0 = null, dy = 0, t0 = 0;
  const down = (e) => { if (e.target.closest("button,input")) return; y0 = e.clientY; dy = 0; t0 = Date.now(); sheet.style.transition = "none"; e.currentTarget.setPointerCapture(e.pointerId); };
  const move = (e) => { if (y0 === null) return; dy = Math.max(0, e.clientY - y0); sheet.style.transform = `translateY(${dy}px)`; };
  const up = () => {
    if (y0 === null) return; y0 = null;
    const fast = dy > 40 && dy / Math.max(1, Date.now() - t0) > 0.6;
    sheet.style.transition = "transform .2s ease-out";
    if (dy > 120 || fast) { sheet.style.transform = "translateY(100%)"; setTimeout(() => { sheet.style.transform = ""; sheet.style.transition = ""; history.back(); }, 160); }
    else { sheet.style.transform = ""; setTimeout(() => { sheet.style.transition = ""; }, 220); }
  };
  zones.forEach((z) => { if (!z) return; z.addEventListener("pointerdown", down); z.addEventListener("pointermove", move); z.addEventListener("pointerup", up); z.addEventListener("pointercancel", up); });
}
function confirmSheet(title, msg, okLabel, onOk, danger) {
  openSheet(title, h("div", { class: "col" }, h("p", { class: "muted", style: { margin: "0 0 6px", lineHeight: "1.55" } }, msg),
    h("button", { class: "btn big " + (danger ? "dangerfill" : "pri"), onclick: () => closeSheet(onOk) }, okLabel),
    h("button", { class: "btn big gray", onclick: () => history.back() }, "취소")));
}
function needToken() {
  if (stack.length && stack[0].title === "접속 확인") return;
  openSheet("접속 확인", h("div", { class: "col" },
    h("p", { class: "muted" }, "PC 화면 왼쪽 아래(또는 오른쪽 위 QR 버튼)의 QR 코드를 폰 카메라로 찍어서 다시 들어와 주세요."),
    h("p", { class: "small muted" }, "한 번 들어온 뒤 크롬 메뉴 ⋮ → '홈 화면에 추가'를 하면 다음부터는 아이콘으로 바로 열려요.")));
}

/* ------------------------------------------------------------ 진행 상황 */
function progress() {
  const st = S.st || {};
  const out = { photos: st.analyzed ? "ok" : "", kids: "", story: "", music: "", make: "" };
  if (st.analyzed) {
    out.kids = st.kids ? "ok" : "todo";
    out.music = st.songs ? "ok" : "todo";
    const O = data("outputs");
    out.make = O && O.outputs && O.outputs.length ? "ok" : "";
    const P = data("plan");
    out.story = P && !P.empty && !P.warnings.length && st.songs ? "ok" : "";
  }
  return out;
}

/* ------------------------------------------------------------ 기본 틀 */
async function refresh() {
  try { S.st = await api("/api/state"); S.rev = S.st.rev; } catch (e) { return; }
  paintChrome();
}
function jobPct(j) { return Math.round(100 * j.progress / Math.max(1, j.total)); }
function paintChrome() {
  const st = S.st;
  if (!st) return;
  const pg = progress();
  $("#projName").textContent = st.name || "프로젝트 고르기";
  $("#railProj").textContent = st.name || "";
  $("#tabs").replaceChildren(...TABS.map(([id, label]) => h("button", { class: S.tab === id ? "on" : "", disabled: id !== "photos" && !st.analyzed, onclick: () => go(id) },
    h("span", { class: "ti" }, svg(ICON[id])), h("span", {}, label),
    pg[id] === "todo" && S.tab !== id ? h("i", { class: "st todo" }) : null)));
  $("#railNav").replaceChildren(...TABS.map(([id, label], k) => h("button", { class: S.tab === id ? "on" : "", disabled: id !== "photos" && !st.analyzed, onclick: () => go(id) },
    svg(ICON[id]), `${k + 1}. ${label}`, h("span", { class: "cnt" + (pg[id] === "ok" ? " ok" : "") },
      id === "photos" && st.photos ? st.photos + st.videos + "장" : id === "kids" && st.kids ? st.kids + "명" : id === "music" && st.songs ? st.songs + "곡" : pg[id] === "ok" ? "✓" : ""))));
  const j = st.job, a = st.aux;
  const run = j && !j.done, arun = a && !a.done;
  $("#jobPill").classList.toggle("hidden", !run && !arun);
  if (run || arun) $("#jobPill").textContent = run ? `${j.label} ${jobPct(j)}%` : `${a.label} ${jobPct(a)}%`;
  const rq = $("#railQr");
  if (IS_PC() && st.lan && !rq.dataset.ok) {
    rq.dataset.ok = "1";
    rq.replaceChildren(h("b", {}, "폰으로 열기"), h("img", { src: media("/api/qr.png"), alt: "QR" }), "같은 와이파이에서 폰 카메라로 찍으세요");
    rq.classList.remove("hidden");
  }
}
function go(tab) {
  if (tab !== "photos" && !(S.st && S.st.analyzed)) tab = "photos";
  S.tab = tab; LS.set("tab", tab); window.scrollTo(0, 0); render();
}
let renderN = 0;
function render() {
  if (S.tab !== "photos" && !(S.st && S.st.analyzed)) S.tab = "photos";
  paintChrome();
  const n = ++renderN;
  return { photos: viewPhotos, kids: viewKids, story: viewStory, music: viewMusic, make: viewMake }[S.tab](n);
}
function setView(n, ...nodes) {
  if (n !== undefined && n !== renderN) return false;
  const y = window.scrollY;
  $("#view").replaceChildren(...nodes.filter((x) => x !== null && x !== undefined && x !== false));
  if (S.keepScroll) { window.scrollTo(0, y); S.keepScroll = false; }
  Tour.soon();
  return true;
}
const skeleton = (n, head) => setView(n, head, h("div", { class: "skel card" }), h("div", { class: "skel card", style: { height: "86px" } }), h("div", { class: "skel card", style: { height: "150px" } }));
const ph = (tab, title, sub) => h("div", { class: "ph" }, h("div", { class: "grow" }, h("h1", {}, title), sub ? h("p", {}, sub) : null),
  h("span", { class: "step" }, `${TABS.findIndex((t) => t[0] === tab) + 1} / 5`));
const nextBtn = (tab) => NEXT[tab] ? h("button", { class: "next", onclick: () => go(NEXT[tab][0]) },
  h("div", {}, h("small", {}, "다음 단계"), h("b", {}, NEXT[tab][1])), h("span", { class: "arr" }, svg(ICON.chev))) : null;
const errBox = (e) => h("div", { class: "empty" }, e.message, h("br"), h("button", { class: "btn sm", style: { marginTop: "10px" }, onclick: () => { staleAll(); render(); } }, "다시 시도"));
window.addEventListener("scroll", () => $("#bar").classList.toggle("scrolled", window.scrollY > 4), { passive: true });

$("#projBtn").onclick = projectSheet;
$("#qrBtn").onclick = qrSheet;
$("#jobPill").onclick = () => { const k = (S.st.job && !S.st.job.done) ? S.st.job.kind : (S.st.aux && S.st.aux.kind); go(k === "analyze" ? "photos" : k === "youtube" || k === "update" ? "music" : "make"); };

function qrSheet() {
  const all = S.st.lan_all || [S.st.lan];
  let cur = 0;
  const body = () => h("div", { class: "qrbox" }, h("img", { src: media("/api/qr.png" + (cur ? "?ip=" + encodeURIComponent(all[cur].replace(/^http:\/\/|:\d+$/g, "")) : "")), alt: "QR" }),
    h("p", {}, "폰과 PC가 같은 와이파이에 있어야 해요. 폰 카메라로 찍으면 바로 열려요."), h("code", {}, all[cur]),
    all.length > 1 ? h("div", { style: { marginTop: "14px" } }, h("p", { class: "small muted" }, "QR로 열리지 않으면 다른 주소를 눌러보세요"),
      h("div", { class: "chips", style: { justifyContent: "center" } }, all.map((u, i) => h("button", { class: "chip" + (i === cur ? " on" : ""), onclick: () => { cur = i; paintSheet(); } }, u.replace(/^http:\/\//, ""))))) : null,
    h("p", { class: "small muted", style: { marginTop: "14px" } }, "처음 한 번 열고 크롬 ⋮ → '홈 화면에 추가'를 누르면 다음부터 아이콘으로 열려요."));
  openSheet("폰으로 열기", body);
}

/* ------------------------------------------------------------ 프로젝트 · 도움말 */
const afterOpen = (st) => { S.st = st; S.rev = st.rev; dropAll(); S.openAct = null; };
/* 새 영상: 기간(달력) + 이름 */
function newVideoBox(btn, close) {
  const name = h("input", { class: "input", placeholder: defaultName(), enterkeyhint: "done", onkeydown: (e) => { if (e.key === "Enter") create(); } });
  const nr = { a: null, z: null };
  const cal = rangeBox(nr, { onChange: (x, z) => { name.placeholder = x && z ? rangeName({ from: x, to: z }) : defaultName(); } });
  const create = async () => {
    if (nr.a && !nr.z) { toast("끝나는 날도 골라주세요"); return; }
    const rg = nr.a && nr.z ? { from: nr.a, to: nr.z } : {};
    try {
      afterOpen(await api("/api/project/new", { name: name.value.trim() || (rg.from ? rangeName(rg) : defaultName()), ...rg }));
      if (close) closeSheet(() => go("photos")); else go("photos");
      toast(rg.from ? `${rangeText(rg)} 사진으로 새 영상을 시작했어요` : "새 영상을 시작했어요");
    } catch (e) { fail(e); }
  };
  return h("div", { class: "newvideo" }, cal, h("div", { class: "row", style: { marginTop: "12px" } }, name, h("button", { class: "btn pri", onclick: create }, btn)));
}
function newVideoSheet() {
  openSheet("새 영상 만들기", h("div", {}, h("p", { class: "desc" }, "사진 기간을 고르면 그 날짜에 찍은 사진만 들어가요. 우리 반 이름과 아이 명단은 저절로 들어가요."), newVideoBox("만들기", true)));
}
const openProject = async (path) => { try { afterOpen(await api("/api/project/open", { path })); closeSheet(); render(); prefetch(); } catch (e) { fail(e); } };
async function projectSheet() {
  let list = [];
  try { list = (await api("/api/projects")).projects; } catch (e) {}
  const cur = S.st && S.st.folder ? list.find((p) => p.current) : null;
  const rn = cur ? h("input", { class: "input", value: cur.name }) : null;
  const K = S.st.klass || { name: "", kids: [] };
  openSheet("영상 프로젝트", h("div", {},
    h("button", { class: "classline", onclick: classSheet }, h("span", { class: "ic" }, svg(ICON.kids)),
      h("div", { class: "grow" }, h("b", {}, K.name || "우리 반 정하기"), h("small", {}, K.kids.length ? `아이 ${K.kids.length}명 · 눌러서 고치기` : "반 이름과 아이들을 한 번만 적어두면 돼요")), h("span", { class: "chev" }, svg(ICON.chev))),
    h("button", { class: "btn pri big newbtn", onclick: newVideoSheet }, "+ 새 영상 만들기"),
    cur ? h("div", { class: "card" }, h("h3", {}, "지금 프로젝트"),
      S.st.in_project ? h("div", { class: "row", style: { marginTop: "8px" } }, rn, h("button", { class: "btn", onclick: async () => {
        try { afterOpen(await api("/api/project/rename", { name: rn.value.trim() })); closeSheet(); render(); toast("이름을 바꿨어요"); } catch (e) { fail(e); } } }, "바꾸기"))
        : h("p", { class: "desc" }, cur.path),
      h("div", { class: "row wrap", style: { marginTop: "10px" } },
        h("button", { class: "btn sm soft", onclick: rangeSheet }, S.st.range ? `기간 ${rangeText(S.st.range)} · 바꾸기` : "기간 정하기"),
        h("button", { class: "btn sm ghost", onclick: tidyProject }, "작업 파일 정리"))) : null,
    list.length ? h("div", { class: "card" }, h("h3", { style: { marginBottom: "6px" } }, "프로젝트 목록"),
      h("div", { class: "plist" }, list.map((p) => h("div", { class: "prow" + (p.current ? " cur" : "") },
        h("button", { class: "grow", onclick: () => openProject(p.path) }, h("b", {}, p.name), h("small", {}, (p.current ? "지금 여는 중 · " : "") + (p.range ? `사진 ${rangeText(p.range)} · ` : "") + new Date(p.mtime * 1000).toLocaleDateString("ko-KR"))),
        p.in_app ? h("button", { class: "icon-btn", "aria-label": "지우기", onclick: () => confirmSheet("프로젝트 지우기", `'${p.name}'을(를) 지울까요? 사진과 만든 영상도 함께 휴지통 폴더로 옮겨져요. 완전히 지우려면 그 폴더에서 지우면 돼요.`, "지우기", async () => {
          try { await api("/api/project/delete", { path: p.path }); toast("지웠어요"); if (p.current) { await refresh(); dropAll(); render(); } projectSheet(); } catch (e) { fail(e); } }, true) },
          svg(ICON.trash)) : null)))) : null,
    h("div", { class: "menu" },
      h("button", { onclick: () => yearSheet() }, svg(ICON.make), "1년 모음 영상 만들기 (종업식용)"),
      h("button", { onclick: settingSheet }, svg(ICON.sparkle), "설정 · 도움말"))));
}
function settingSheet() {
  openSheet("설정 · 도움말", h("div", { class: "menu" },
    h("button", { onclick: helpSheet }, svg(ICON.help), "사용법 · 카톡으로 보내는 법"),
    h("button", { onclick: () => sysSheet() }, svg(ICON.sparkle), "업데이트 · AI 기능"),
    h("button", { onclick: () => storageSheet() }, svg(ICON.folder), "저장 위치 (프로젝트 · 완성 영상)"),
    !IS_PC() ? h("button", { onclick: qrSheet }, svg(ICON.qr), "다른 폰으로 열기 (QR)") : null,
    h("button", { onclick: () => closeSheet(() => Tour.restart()) }, svg(ICON.sparkle), "튜토리얼 다시 보기"),
    h("button", { onclick: () => folderSheet({ title: "PC 사진 폴더를 그대로 열기", desc: "PC에 이미 정리해 둔 폴더를 복사하지 않고 그대로 프로젝트로 써요.", pickLabel: "이 폴더로 영상 만들기", onPick: openProject }) }, svg(ICON.folder), "PC 사진 폴더를 그대로 열기")));
}
/* ------------------------------------------------------------ 우리 반 (이름·아이 명단은 한 번만) */
/** 붙여넣은 글에서 이름들: 줄바꿈·쉼표로 나누고, 한글 이름끼리 띄어 쓴 것도 나눔 ("김 하늘"처럼 성만 띄면 그대로) */
function splitNames(t) {
  return t.split(/[\n,\t/·]+|\s{2,}/).map((x) => x.replace(/^\s*\d+[.)]?\s*/, "").trim()).filter(Boolean)
    .flatMap((x) => { const w = x.split(/\s+/); return w.length > 1 && w.every((y) => /^[가-힣]{2,4}$/.test(y)) ? w : [x]; });
}
/** 반 이름 + 아이 명단 칸. save()를 부르면 저장 */
function classForm(K, onCount) {
  const kids = K.kids.map((n) => ({ was: n, n }));
  let edit = null;
  const name = h("input", { class: "input", value: K.name, placeholder: "예: 햇살반", "data-c": "name", enterkeyhint: "next" });
  const add = h("textarea", { class: "textarea", rows: 3, "data-c": "kids", placeholder: "아이 이름을 적거나 붙여넣으세요\n예: 김하늘, 이서준, 박지우", oninput: () => { addBtn.disabled = !add.value.trim(); } });
  const put = () => {
    const xs = splitNames(add.value); let n = 0;
    xs.forEach((x) => { if (x !== "어른" && !kids.some((k) => k.n === x)) { kids.push({ was: null, n: x }); n++; } });
    add.value = ""; addBtn.disabled = true; paint();
    if (xs.length && xs.length > n) toast(`이미 있는 이름 ${xs.length - n}개는 넘어갔어요`);
  };
  const addBtn = h("button", { class: "btn sm", disabled: true, onclick: put }, "명단에 넣기");
  const list = h("div", { class: "kidlist" });
  const paint = () => {
    list.replaceChildren(h("div", { class: "klh" }, h("b", {}, `아이 ${kids.length}명`), kids.length ? h("small", {}, "이름을 누르면 고치거나 뺄 수 있어요") : null),
      h("div", { class: "chips" }, kids.map((k) => k === edit ? editRow(k) : h("button", { class: "chip", onclick: () => { edit = k; paint(); const i = list.querySelector("input"); i.focus(); i.select(); } }, k.n))));
    if (onCount) onCount(kids.length);
  };
  const editRow = (k) => {
    const i = h("input", { class: "input", value: k.n, enterkeyhint: "done", onkeydown: (e) => { if (e.key === "Enter") ok(); } });
    const ok = () => { const v = i.value.trim(); if (v && kids.some((x) => x !== k && x.n === v)) return toast("같은 이름이 이미 있어요. 뒤에 A, B를 붙여주세요"); if (v) k.n = v; edit = null; paint(); };
    return h("div", { class: "kedit" }, i, h("button", { class: "btn sm pri", onclick: ok }, "고치기"), h("button", { class: "btn sm gray", onclick: () => { kids.splice(kids.indexOf(k), 1); edit = null; paint(); } }, "빼기"));
  };
  paint();
  const save = async () => {
    if (add.value.trim()) put();
    if (edit) { const i = list.querySelector(".kedit input"); if (i && i.value.trim()) edit.n = i.value.trim(); edit = null; }
    const renames = {}; kids.forEach((k) => { if (k.was && k.was !== k.n) renames[k.was] = k.n; });
    S.st.klass = await api("/api/class/save", { name: name.value.trim(), kids: kids.map((k) => k.n), renames });
    staleAll(); await refresh();
  };
  const el = h("div", {},
    h("div", { class: "field" }, h("label", {}, "반 이름"), name),
    h("div", { class: "field" }, h("label", {}, "아이들"), list, add, h("div", { style: { marginTop: "8px", textAlign: "right" } }, addBtn)));
  return { el, save };
}
function classSheet() {
  const K = S.st.klass || { name: "", kids: [], past: [] };
  const f = classForm(K);
  const past = (K.past || [])[0];
  const restore = async () => { try { S.st.klass = await api("/api/class/restore", {}); await refresh(); toast(`${S.st.klass.name || "지난 반"}으로 되돌렸어요`); closeSheet(() => { staleAll(); render(); }); } catch (e) { fail(e); } };
  openSheet("우리 반", h("div", {},
    h("p", { class: "desc" }, "한 번만 적어두면 모든 영상에 저절로 들어가요. 아이가 새로 오거나 이름이 틀렸으면 언제든 고치세요."),
    S.st.folder && !K.mine && (K.name || K.kids.length) ? h("div", { class: "note" }, "지금 열려 있는 영상은 다른 반 영상이라, 여기서 고쳐도 바뀌지 않아요.") : null,
    f.el,
    h("div", { class: "sheet-cta" }, h("button", { class: "btn pri big", onclick: async () => { try { await f.save(); toast("우리 반을 저장했어요"); closeSheet(() => render()); } catch (e) { fail(e); } } }, "저장")),
    K.name || K.kids.length ? h("button", { class: "btn ghost sm resetbtn", onclick: () => confirmSheet("새 학년 시작 (반 초기화)",
      `${K.name || "우리 반"}의 반 이름, 아이 ${K.kids.length}명의 이름, 기억한 얼굴을 비워요. 지금까지 만든 영상과 사진은 그대로 있어요.`, "비우고 새 반 적기", async () => {
        try { S.st.klass = await api("/api/class/reset", {}); await refresh(); render(); classSheet(); toast("반을 비웠어요", { undo: restore }); } catch (e) { fail(e); } }, true) }, "새 학년 시작 (반 초기화)")
      : past ? h("button", { class: "btn ghost sm resetbtn", onclick: restore }, `지난 반(${past.name || "이름 없음"} · ${past.n}명)으로 되돌리기`) : null));
}
function defaultName() {
  const d = new Date(); const mo = d.getMonth() + 1;
  const season = mo >= 3 && mo <= 5 ? "봄" : mo >= 6 && mo <= 8 ? "여름" : mo >= 9 && mo <= 11 ? "가을" : "겨울";
  return `${d.getFullYear()} ${season}`;
}
/* ------------------------------------------------------------ 기간 (달력) */
const p2 = (k) => String(k).padStart(2, "0");
const ymd = (d) => `${d.getFullYear()}-${p2(d.getMonth() + 1)}-${p2(d.getDate())}`;
const pday = (s) => { const [y, m, d] = s.split("-").map(Number); return new Date(y, m - 1, d); };
const mdw = (s) => { const d = pday(s); return `${d.getMonth() + 1}월 ${d.getDate()}일 (${WD[d.getDay()]})`; };
const md = (s) => { const d = pday(s); return `${d.getMonth() + 1}.${d.getDate()}`; };
const addDays = (d, n) => new Date(d.getFullYear(), d.getMonth(), d.getDate() + n);
const daysOf = (a, z) => Math.round((pday(z) - pday(a)) / 864e5) + 1;
function seasonOf(d) {
  const y = d.getFullYear(), m = d.getMonth() + 1;
  if (m >= 3 && m <= 5) return [new Date(y, 2, 1), new Date(y, 5, 0)];
  if (m >= 6 && m <= 8) return [new Date(y, 5, 1), new Date(y, 8, 0)];
  if (m >= 9 && m <= 11) return [new Date(y, 8, 1), new Date(y, 11, 0)];
  const y0 = m === 12 ? y : y - 1;
  return [new Date(y0, 11, 1), new Date(y0 + 1, 2, 0)];
}
function rangeName(r) {
  if (!r || !(r.from || r.to)) return defaultName();
  const a = r.from ? pday(r.from) : null, z = r.to ? pday(r.to) : null;
  const mid = a && z ? new Date((+a + +z) / 2) : (a || z), m = mid.getMonth() + 1;
  const season = m >= 3 && m <= 5 ? "봄" : m >= 6 && m <= 8 ? "여름" : m >= 9 && m <= 11 ? "가을" : "겨울";
  return `${(a || z).getFullYear()} ${season} (${r.from ? md(r.from) : ""}~${r.to ? md(r.to) : ""})`;
}
const rangeText = (r) => r && (r.from || r.to) ? `${r.from ? md(r.from) : "처음"} ~ ${r.to ? md(r.to) : "끝"}` : "";
/* 달력: st = {a, z, view}. 시작일 → 끝일 순으로 누르고, 빠른 버튼도 있음. opt.dots = {날짜: 사진 수} */
function rangeBox(st, opt = {}) {
  const box = h("div", { class: "rangebox" });
  const today = new Date();
  if (!st.view) { const b = st.a ? pday(st.a) : today; st.view = new Date(b.getFullYear(), b.getMonth(), 1); }
  const lastMonth = new Date(today.getFullYear(), today.getMonth() - 1, 1);
  const [sa, sz] = seasonOf(today), [pa, pz] = seasonOf(addDays(sa, -1));
  const quick = [
    ["이번 달", () => [new Date(today.getFullYear(), today.getMonth(), 1), new Date(today.getFullYear(), today.getMonth() + 1, 0)]],
    ["지난달", () => [lastMonth, new Date(lastMonth.getFullYear(), lastMonth.getMonth() + 1, 0)]],
    ["최근 3개월", () => [new Date(today.getFullYear(), today.getMonth() - 2, 1), today]],
    [`이번 계절 (${sa.getMonth() + 1}~${sz.getMonth() + 1}월)`, () => [sa, sz]],
    [`지난 계절 (${pa.getMonth() + 1}~${pz.getMonth() + 1}월)`, () => [pa, pz]],
  ];
  const fire = () => opt.onChange && opt.onChange(st.a, st.z);
  const pick = (s) => {
    if (!st.a || st.z) { st.a = s; st.z = null; }
    else if (s < st.a) { st.z = st.a; st.a = s; }
    else st.z = s;
    paint(); fire();
  };
  const paint = () => {
    const y = st.view.getFullYear(), m = st.view.getMonth();
    const first = new Date(y, m, 1), n = new Date(y, m + 1, 0).getDate(), td = ymd(today);
    const cells = [];
    for (let i = 0; i < first.getDay(); i++) cells.push(h("i"));
    for (let d = 1; d <= n; d++) {
      const dd = new Date(y, m, d), s = ymd(dd), wd = dd.getDay(), c = opt.dots ? opt.dots[s] || 0 : 0;
      const inR = st.a && st.z && s > st.a && s < st.z;
      cells.push(h("button", { class: "cd" + (inR ? " in" : "") + (s === st.a ? " a" : "") + (s === st.z ? " z" : "") + (st.a && st.z && st.a !== st.z ? " span" : "")
        + (s === td ? " today" : "") + (wd === 0 ? " sun" : wd === 6 ? " sat" : ""), onclick: () => pick(s) }, h("span", {}, d), c ? h("em", {}, c > 99 ? "99+" : c) : null));
    }
    const sum = st.a && st.z ? h("span", {}, h("b", {}, `${mdw(st.a)} ~ ${mdw(st.z)}`), ` · ${daysOf(st.a, st.z)}일`)
      : st.a ? h("span", {}, h("b", {}, mdw(st.a)), " ~ 끝나는 날을 눌러주세요") : h("span", {}, "시작하는 날과 끝나는 날을 차례로 눌러요");
    box.replaceChildren(
      h("div", { class: "chips scroll rq" }, quick.map(([l, f]) => h("button", { class: "chip", onclick: () => { const [a, z] = f(); st.a = ymd(a); st.z = ymd(z); st.view = new Date(a.getFullYear(), a.getMonth(), 1); paint(); fire(); } }, l))),
      h("div", { class: "cal-h" }, h("button", { class: "icon-btn", "aria-label": "이전 달", onclick: () => { st.view = new Date(y, m - 1, 1); paint(); } }, svg(ICON.back)),
        h("b", {}, `${y}년 ${m + 1}월`),
        h("button", { class: "icon-btn flip", "aria-label": "다음 달", onclick: () => { st.view = new Date(y, m + 1, 1); paint(); } }, svg(ICON.back))),
      h("div", { class: "cal-w" }, [..."일월화수목금토"].map((c) => h("span", {}, c))),
      h("div", { class: "cal-g" }, cells),
      h("div", { class: "cal-s" }, sum, st.a ? h("button", { class: "btn xs ghost", onclick: () => { st.a = st.z = null; paint(); fire(); } }, "지우기") : null));
  };
  paint();
  return box;
}
/* 프로젝트 기간 바꾸기 (사진이 있는 날은 숫자로 보여줌) */
async function rangeSheet() {
  const r = S.st.range || {};
  const st = { a: r.from || null, z: r.to || null };
  let dots = null;
  try {
    const G = data("groups") || (await need("groups"))[0];
    dots = {};
    [...G.groups.flatMap((g) => g.items), ...(G.outside || [])].forEach((it) => { const k = it.date.slice(0, 10); dots[k] = (dots[k] || 0) + 1; });
  } catch (e) {}
  const save = async (clear) => {
    if (!clear && !(st.a && st.z)) { toast("시작일과 끝일을 모두 골라주세요"); return; }
    try { S.st = await api("/api/project/range", clear ? { clear: true } : { from: st.a, to: st.z }); stale("groups", "plan", "cleanup"); closeSheet(); render(); toast(clear ? "기간을 없앴어요. 올린 사진이 모두 들어가요" : `기간을 ${rangeText(S.st.range)}로 정했어요`); } catch (e) { fail(e); }
  };
  openSheet("사진 기간", h("div", {},
    h("p", { class: "desc" }, "이 기간에 찍은 사진만 영상에 들어가요. 기간 밖 사진은 지우지 않고 '기간 밖' 칸에 모아둬요.", dots ? " 숫자는 그날 사진 수예요." : ""),
    rangeBox(st, { dots }),
    h("div", { class: "row", style: { marginTop: "12px" } }, r.from || r.to ? h("button", { class: "btn ghost", onclick: () => save(true) }, "기간 없애기") : null,
      h("button", { class: "btn pri grow", onclick: () => save(false) }, "이 기간으로 정하기"))));
}
/* 기간 밖 사진: 눌러서 '그래도 넣기' */
function outsideSheet() {
  const body = () => {
    const G = data("groups"); const out = (G && G.outside) || [];
    if (!out.length) return h("p", { class: "desc" }, "기간 밖 사진이 없어요.");
    const byDay = {};
    out.forEach((it) => { (byDay[it.date.slice(0, 10)] = byDay[it.date.slice(0, 10)] || []).push(it); });
    return h("div", {},
      h("p", { class: "desc" }, `${rangeText(G.range)} 밖에 찍힌 사진이에요. 영상에는 안 들어가고, 지우지도 않았어요. 넣고 싶은 사진만 눌러 '그래도 넣기' 하세요.`),
      h("button", { class: "btn soft", style: { width: "100%", marginBottom: "12px" }, onclick: () => keep(out) }, `${out.length}장 모두 넣기`),
      Object.keys(byDay).sort().map((k) => h("div", { class: "oday" }, h("div", { class: "oh" }, h("b", {}, mdw(k)), h("button", { class: "btn xs ghost", onclick: () => keep(byDay[k]) }, "이날 모두 넣기")),
        h("div", { class: "ogrid" }, byDay[k].map((it) => h("button", { class: "oimg", onclick: () => keep([it]) }, h("img", { src: media(it.thumb), loading: "lazy", alt: "" }), it.kind === "video" ? h("span", { class: "vid" }, "▶") : null, h("span", { class: "plus" }, "+")))))));
  };
  const keep = async (items) => {
    try { await api("/api/item", { paths: items.map((x) => x.path), keep: true }); stale("groups", "plan", "cleanup"); await need("groups"); await refresh(); paintSheet(); S.dirty = true; toast(`${items.length}장을 넣었어요`); } catch (e) { fail(e); }
  };
  openSheet("기간 밖 사진", body);
}

/* ------------------------------------------------------------ PC 폴더 둘러보기 (폰에서도) */
function folderSheet(o) {
  let cur = o.start || "", L = null, err = null, mk = false;
  const nm = h("input", { class: "input", placeholder: "새 폴더 이름" });
  const load2 = async (p) => { try { L = await api("/api/fs/list", { path: p }); cur = L.path; err = null; } catch (e) { err = easyErr(e.message); } paintSheet(); };
  const body = () => {
    if (!L && !err) return h("p", { class: "desc" }, "불러오는 중…");
    const top = [];
    if (err) top.push(h("div", { class: "warnbox" }, err));
    if (!L || !L.path) {
      const pl = (L && L.places) || [];
      return h("div", {}, ...top, o.desc ? h("p", { class: "desc" }, o.desc) : null,
        h("div", { class: "menu" }, pl.map((x) => h("button", { onclick: () => load2(x.path) }, svg(ICON.folder), x.label, x.free != null ? h("small", { class: "muted", style: { marginLeft: "auto" } }, `남은 공간 ${x.free}GB`) : null))));
    }
    return h("div", {}, ...top,
      h("div", { class: "fpath" }, h("button", { class: "icon-btn", "aria-label": "위로", onclick: () => load2(L.parent || "") }, svg(ICON.back)), h("div", { class: "grow" }, h("b", {}, L.name), h("small", {}, L.path))),
      h("div", { class: "small muted", style: { margin: "2px 0 8px" } }, L.media ? `이 폴더에 사진·동영상 ${L.media}개` : "이 폴더에는 사진이 없어요", L.free != null ? ` · 남은 공간 ${L.free}GB` : ""),
      h("div", { class: "menu flist" }, L.dirs.length ? L.dirs.map((d) => h("button", { onclick: () => load2(d.path) }, svg(ICON.folder), d.name)) : h("p", { class: "small muted", style: { padding: "8px 4px" } }, "안에 폴더가 없어요")),
      o.mkdir ? (mk ? h("div", { class: "row", style: { marginTop: "10px" } }, nm, h("button", { class: "btn", onclick: async () => { try { const r = await api("/api/fs/mkdir", { path: L.path, name: nm.value.trim() }); nm.value = ""; mk = false; load2(r.path); } catch (e) { fail(e); } } }, "만들기"))
        : h("button", { class: "btn sm ghost", style: { marginTop: "8px" }, onclick: () => { mk = true; paintSheet(); setTimeout(() => nm.focus(), 50); } }, "+ 새 폴더")) : null,
      h("div", { class: "sticky-act" }, h("button", { class: "btn pri big", style: { width: "100%" }, onclick: () => backThen(() => o.onPick(L.path, L)) }, o.pickLabel || "이 폴더 고르기")));
  };
  openSheet(o.title || "폴더 고르기", body);
  load2(cur);
}
function importFolder() {
  const r = S.st.range;
  folderSheet({ title: "PC 폴더에서 가져오기", desc: r ? `고른 폴더(안쪽 폴더까지)에서 ${rangeText(r)}에 찍은 사진·동영상만 가져와요. 원본은 그대로 둬요.` : "고른 폴더(안쪽 폴더까지)의 사진·동영상을 가져와요. 원본은 그대로 둬요. 기간을 정해두면 그 기간 사진만 가져와요.",
    pickLabel: r ? `여기서 ${rangeText(r)} 사진 가져오기` : "이 폴더 사진 가져오기",
    onPick: async (p) => { try { LS.set("pstep:" + S.st.folder, "up"); await api("/api/import_folder", { path: p }); toast("사진을 찾아서 가져오는 중이에요"); await refresh(); render(); poll(); } catch (e) { fail(e); } } });
}

/* ------------------------------------------------------------ 저장 위치 */
async function storageSheet() {
  let I = null;
  const load2 = async (sizes) => { try { I = await api("/api/storage", sizes ? { sizes: true } : {}); } catch (e) { fail(e); } paintSheet(); };
  const set = async (kind, path) => { try { I = await api("/api/storage/set", { kind, path }); toast(kind === "out" ? (path ? "완성 영상을 여기에 모을게요" : "완성 영상은 프로젝트 안에 저장해요") : "새 프로젝트를 여기에 만들게요"); await refresh(); load2(true); } catch (e) { fail(e); } };
  const body = () => {
    if (!I) return h("p", { class: "desc" }, "불러오는 중…");
    const away = (I.projects || []).filter((p) => !p.here);
    return h("div", {},
      I.proj_missing ? h("div", { class: "warnbox" }, `저장 위치(${I.proj_missing})를 찾을 수 없어서 기본 위치를 쓰고 있어요. 외장하드가 연결돼 있는지 확인해주세요.`) : null,
      h("div", { class: "card flat" }, h("h3", {}, "프로젝트 저장 위치"), h("p", { class: "desc" }, "새로 만드는 프로젝트(사진 · 작업 파일)가 여기에 생겨요."),
        h("div", { class: "fbox" }, svg(ICON.folder), h("div", { class: "grow" }, h("b", {}, I.is_default ? "기본 위치 (문서)" : I.proj_dir.split(/[\\/]/).filter(Boolean).pop()), h("small", {}, I.proj_dir)),
          I.free_proj != null ? h("span", { class: "badge" + (I.free_proj < 10 ? " warn" : "") }, `${I.free_proj}GB 남음`) : null),
        h("div", { class: "row", style: { marginTop: "10px" } },
          h("button", { class: "btn soft grow", onclick: () => folderSheet({ title: "프로젝트 저장 위치", mkdir: true, desc: "큰 드라이브(예: D)를 고르고, 안에 폴더를 하나 만들어 고르면 좋아요.", pickLabel: "여기에 저장하기", onPick: (p) => set("proj", p) }) }, "바꾸기"),
          I.is_default ? null : h("button", { class: "btn ghost", onclick: () => set("proj", "") }, "기본으로"))),
      away.length ? h("div", { class: "card flat" }, h("h3", {}, "다른 위치에 있는 프로젝트"), h("p", { class: "desc" }, "전 위치에 있는 프로젝트도 목록에는 그대로 보여요. 한곳에 모으려면 옮기세요."),
        away.map((p) => h("div", { class: "row", style: { padding: "6px 0" } }, h("span", { class: "grow" }, p.name), h("small", { class: "muted" }, `${p.mb >= 1000 ? (p.mb / 1000).toFixed(1) + "GB" : p.mb + "MB"}`))),
        h("button", { class: "btn soft", style: { width: "100%", marginTop: "8px" }, onclick: () => confirmSheet("프로젝트 옮기기", `${away.length}개 프로젝트를 '${I.proj_dir}'로 옮길까요? 드라이브가 다르면 시간이 걸려요.`, "옮기기", async () => {
          try { await api("/api/storage/move", { paths: away.map((p) => p.path) }); toast("옮기는 중이에요. 끝나면 알려드릴게요"); poll(); closeSheet(); } catch (e) { fail(e); } }) }, "지금 위치로 모두 옮기기")) : null,
      h("div", { class: "card flat" }, h("h3", {}, "완성 영상 저장 위치"), h("p", { class: "desc" }, I.out_dir ? "완성 영상이 이 폴더 안 '프로젝트 이름' 폴더에 모여요." : "지금은 각 프로젝트 안 '완성' 폴더에 저장해요. 바탕화면처럼 찾기 쉬운 곳으로 바꿀 수 있어요."),
        I.out_missing ? h("div", { class: "warnbox" }, "이 폴더를 찾을 수 없어서 프로젝트 안 '완성' 폴더에 저장하고 있어요.") : null,
        h("div", { class: "fbox" }, svg(ICON.folder), h("div", { class: "grow" }, h("b", {}, I.out_dir ? I.out_dir.split(/[\\/]/).filter(Boolean).pop() : "프로젝트 안 '완성' 폴더"), h("small", {}, I.out_dir || I.cur_out || "")),
          I.free_out != null ? h("span", { class: "badge" }, `${I.free_out}GB 남음`) : null),
        h("div", { class: "row", style: { marginTop: "10px" } },
          h("button", { class: "btn soft grow", onclick: () => folderSheet({ title: "완성 영상 저장 위치", mkdir: true, pickLabel: "여기에 모으기", onPick: (p) => set("out", p) }) }, "바꾸기"),
          I.out_dir ? h("button", { class: "btn ghost", onclick: () => set("out", "") }, "기본으로") : null)));
  };
  openSheet("저장 위치", body);
  load2(true);
}
async function tidyProject() {
  let r;
  try { r = await api("/api/project/tidy", { dry: true }); } catch (e) { return fail(e); }
  if (!r.mb) { toast("정리할 작업 파일이 없어요"); return; }
  confirmSheet("작업 파일 정리", `미리보기 · 화면 캐시 같은 작업용 파일 ${r.mb}MB를 지워요. 사진, 완성 영상, 고른 내용은 그대로예요. 다시 만들 때는 조금 더 걸려요.`, "정리하기", async () => {
    try { const x = await api("/api/project/tidy", {}); toast(`${x.mb}MB 정리했어요`); } catch (e) { fail(e); } });
}

function helpSheet() {
  openSheet("사용법", h("div", { class: "help" },
    h("h4", {}, "카카오톡으로 보내기"),
    h("div", { class: "how" }, h("div", {}, "'완성' 탭 → 만든 영상의 '폰에 저장'"), h("div", {}, "카톡 단톡방 → + → 파일 → 다운로드 폴더에서 영상 고르기"),
      h("div", {}, "'파일'로 보내야 화질이 그대로 가요. (앨범으로 보내면 카톡이 화질을 낮춰요)")),
    h("h4", {}, "순서"),
    h("div", { class: "how" }, h("div", {}, "사진: 3개월 치를 한 번에 올리면 PC가 활동별로 묶어요. 활동 이름을 붙여주세요"),
      h("div", {}, "아이: 얼굴 묶음에 이름을 붙이면 아이마다 고르게 나오고 엔딩에 이름이 나와요"),
      h("div", {}, "구성: 사진 수에 맞춰 자동으로 배치돼요. 화면을 눌러 자막을 넣어요"),
      h("div", {}, "노래: 유튜브 주소로 4~5곡. 활동이 바뀌는 곳에서 곡이 바뀌어요"),
      h("div", {}, "완성: 확인 목록을 보고 '영상 만들기'")),
    h("h4", {}, "자주 묻는 것"),
    h("p", {}, h("b", {}, "사진을 크게 보고 고르고 싶어요 · "), "활동을 열고 사진을 누르면 크게 보여요. 옆으로 넘기면서 '크게/4컷/빼기'를 고르세요."),
    h("p", {}, h("b", {}, "얼굴이 잘려요 · "), "사진 크게 보기 → '초점' → 중요한 곳을 누르면 그곳을 중심으로 잘라요."),
    h("p", {}, h("b", {}, "실수로 뺐어요 · "), "아래에 뜨는 '되돌리기'를 누르거나, 사진을 다시 열어 '다시 넣기'."),
    h("p", {}, h("b", {}, "폰이 연결이 안 돼요 · "), "PC와 폰이 같은 와이파이인지 확인하고, PC 폴더의 '폰_접속_허용(관리자).bat'을 관리자 권한으로 실행해 주세요.")));
}

/* ------------------------------------------------------------ 되돌릴 수 있는 사진 설정 */
function findItem(path) { const G = data("groups"); if (!G) return null; for (const g of G.groups) { const x = g.items.find((y) => y.path === path); if (x) return x; } return null; }
function applyLocal(path, patch, extra) {
  for (const o of new Set([findItem(path), ...(extra || [])].filter((x) => x && x.path === path)))
    for (const [k, v] of Object.entries(patch)) o[k] = v === null ? (k === "off" ? false : null) : v;
}
/** items: 사진 객체 목록 · patch: {single/off/focus/caption} · 바로 반영 → 뒤에서 저장 → 되돌리기 */
function setItems(items, patch, msg, noUndo) {
  const prev = items.map((it) => { const p = {}; for (const k of Object.keys(patch)) p[k] = k === "off" ? (it.off ? true : null) : (it[k] === undefined ? null : it[k]); return [it, p]; });
  items.forEach((it) => applyLocal(it.path, patch, [it]));
  S.dirty = true; stale("plan", "cleanup"); if ("card" in patch) stale("groups");
  api("/api/item", Object.assign({ paths: items.map((it) => it.path) }, patch)).catch((e) => { fail(e); stale("groups"); });
  const undo = () => {
    const by = {};
    prev.forEach(([it, p]) => { const k = JSON.stringify(p); (by[k] = by[k] || { p, its: [] }).its.push(it); });
    Object.values(by).forEach(({ p, its }) => { its.forEach((it) => applyLocal(it.path, p, [it])); api("/api/item", Object.assign({ paths: its.map((x) => x.path) }, p)).catch(fail); });
    stale("plan", "cleanup", "groups"); S.dirty = true; if (stack.length) paintSheet(); else rerender();
    toast("되돌렸어요");
  };
  if (msg) toast(msg, noUndo ? {} : { undo });
}
async function deletePhotos(items) {
  try {
    const r = await api("/api/photo/delete", { paths: items.map((x) => x.path) });
    const G = data("groups");
    if (G) G.groups.forEach((g) => { const n0 = g.items.length; g.items = g.items.filter((x) => !items.some((y) => y.path === x.path)); g.count -= n0 - g.items.length; });
    stale("groups", "plan", "cleanup"); S.dirty = true;
    toast(`${r.deleted}장 지웠어요`, { undo: async () => { try { await api("/api/photo/restore", { names: r.trash }); toast("다시 넣었어요. 잠시 뒤 목록에 보여요"); refresh(); poll(); } catch (e) { fail(e); } } });
  } catch (e) { fail(e); }
}

/* ------------------------------------------------------------ 1. 사진 */
async function viewPhotos(n) {
  const st = S.st;
  if (!st.folder) {
    const K = st.klass || { name: "", kids: [] };
    const has = !!(K.name || K.kids.length), first = !has && !S.skipClass;
    const bar = h("div", { class: "substeps" }, [["우리 반", has], ["사진 기간", false]].map(([l, ok], i) => h("div", { class: "ss" + (first === (i === 0) ? " on" : "") + (ok ? " done" : "") }, h("i", {}, ok ? "✓" : i + 1), h("span", {}, l))));
    const hero = h("div", { class: "hero mini" }, h("div", { class: "art" }, h("i"), h("i"), h("i", {}, svg(ICON.play))), h("h2", {}, first ? "우리 반을 알려주세요" : "어떤 사진으로 만들까요?"),
      h("p", {}, first ? "처음 한 번만 적으면 1년 내내 저절로 들어가요." : "사진 기간을 고르면 그 날짜 사진만 들어가요. 안 골라도 돼요."));
    if (first) {
      const f = classForm(K);
      setView(n, bar, hero, h("div", { class: "card classcard" }, f.el,
        h("button", { class: "btn pri big", style: { width: "100%" }, onclick: async () => { try { await f.save(); S.skipClass = true; window.scrollTo(0, 0); render(); } catch (e) { fail(e); } } }, "저장하고 다음")),
        h("button", { class: "btn ghost", style: { width: "100%" }, onclick: () => { S.skipClass = true; render(); } }, "나중에 적을게요"),
        h("button", { class: "btn ghost sm", style: { width: "100%" }, onclick: projectSheet }, "전에 만든 영상 열기"));
    } else setView(n, bar, hero,
      h("button", { class: "classline", onclick: classSheet }, h("span", { class: "ic" }, svg(ICON.kids)), h("div", { class: "grow" }, h("b", {}, K.name || "우리 반 정하기"), h("small", {}, K.kids.length ? `아이 ${K.kids.length}명 · 눌러서 고치기` : "아직 안 적었어요 · 눌러서 적기")), h("span", { class: "chev" }, svg(ICON.chev))),
      h("div", { class: "card startcard" }, newVideoBox("시작하기")),
      h("button", { class: "btn ghost", style: { width: "100%" }, onclick: projectSheet }, "전에 만든 영상 열기"));
    return;
  }
  const j = st.job;
  const analyzing = j && !j.done && (j.kind === "analyze" || j.kind === "import");
  /* 사진 탭은 두 걸음: ① 사진 올리기 → ② 활동별 사진 확인 (다 올리면 넘어가요) */
  const step = photoStep();
  const busyUp = !!S.up || analyzing;
  const subs = stepBar([["up", "사진 올리기"], ["act", "활동별 사진 확인", !!st.analyzed && !busyUp]], step, setPhotoStep);
  const head = ph("photos", "사진", step === "up" ? (st.range ? `${rangeText(st.range)}에 찍은 사진을 올려주세요` : "기간을 고르고 사진을 한 번에 올려주세요") : "활동별로 묶었어요. 이름을 붙이고 사진을 골라요");
  const top = [head, subs];
  const nb = noticeBar(); if (nb) top.push(nb);
  if (step === "up") {
    if (!busyUp) top.push(rangeChip(st));
    if (S.up) top.push(uploadCard());
    else if (analyzing) top.push(analyzeCard(j));
    else top.push(uploadButtonCard());
    if (!busyUp && st.files && !st.analyzed) top.push(h("div", { class: "card" }, h("p", { class: "desc" }, `사진 ${st.files}장이 올라와 있어요.`), h("button", { class: "btn pri big", onclick: analyze }, "분석 시작")));
    if (!busyUp && st.analyzed) {
      if (st.new_files > 0) top.push(h("div", { class: "warnbox" }, h("span", { class: "grow" }, `분석 안 된 사진 ${st.new_files}장이 있어요.`), h("button", { class: "btn xs pri", onclick: analyze }, "분석하기")));
      top.push(h("div", { class: "readycard" }, h("b", {}, `사진 ${st.photos + st.videos}장 준비됐어요`),
        h("small", {}, (st.outside ? `기간 밖 ${st.outside}장은 따로 모아뒀어요 · ` : "") + "더 올릴 사진이 없으면 다음으로 가요")));
      top.push(h("button", { class: "next upnext", onclick: () => setPhotoStep("act") },
        h("div", {}, h("small", {}, "다 올렸어요"), h("b", {}, "활동별 사진 확인하기")), h("span", { class: "arr" }, svg(ICON.chev))), draftBtn());
    }
    setView(n, ...top); return;
  }
  if (!data("groups")) skeleton(n, head);
  let G, C;
  try { [G, C] = await need("groups", "cleanup"); } catch (e) { return setView(n, ...top, errBox(e)); }
  const groups = G.groups;
  const named = groups.filter((g) => g.name).length;
  const offN = groups.reduce((a, g) => a + (g.count - g.active), 0);
  const outN = (G.outside || []).length;
  top.push(h("div", { class: "metabar" },
    h("button", { class: "mrange" + (st.range ? "" : " none"), onclick: rangeSheet }, svg(ICON.cal), st.range ? rangeText(st.range) : "기간 정하기"),
    h("div", { class: "mstat grow" }, h("b", {}, `${st.photos + st.videos}장`), ` · 활동 ${groups.length}개`, offN ? h("span", { class: "muted" }, ` · ${offN}장 뺌`) : null),
    h("button", { class: "btn sm soft addbtn", onclick: () => setPhotoStep("up") }, svg(ICON.up), "더 올리기")));
  /* 할 일: 정리 제안 · 기간 밖 · AI 이름 */
  const todo = [];
  const trow = (icon, tone, title, sub, fn) => h("button", { class: "trow", onclick: fn }, h("span", { class: "ic " + tone }, svg(icon)),
    h("div", { class: "grow" }, h("b", {}, title), sub ? h("small", {}, sub) : null), h("span", { class: "chev" }, svg(ICON.chev)));
  const sure = C ? (C.bursts || []).filter((b) => !b.unsure && b.items.some((x) => !x.keep)) : [];
  const unsureQ = C ? [...(C.bursts || []).filter((b) => b.unsure).map((b) => ({ t: "b", b })), ...(C.maybe || []).map((m) => ({ t: "m", m }))] : [];
  if (unsureQ.length) todo.push(trow(ICON.select, "acc", `선별이 필요한 사진 ${unsureQ.length}개`, "비슷하거나 조금 흐린 사진을 하나씩 보여드려요. 넣을 것만 골라주세요", () => pickFlow(unsureQ)));
  if (C && (C.items.length || sure.length)) {
    const blur = C.items.length, bs = sure.length;
    const bd = sure.reduce((a, b) => a + b.items.filter((x) => !x.keep).length, 0);
    todo.push(trow(ICON.sparkle, "warn", bs ? `비슷한 사진 ${bs}묶음 정리` : `흐린 사진 ${blur}장 정리`,
      [bs ? `잘 나온 한 장만 남기기 (${bd}장 빼기)` : "", bs && blur ? `흐린 사진 ${blur}장` : ""].filter(Boolean).join(" · "), () => cleanupSheet(C.items, sure)));
  }
  if (outN) todo.push(trow(ICON.off, "", `기간 밖 사진 ${outN}장`, "영상에 안 들어가요 · 넣을 사진 고르기", outsideSheet));
  if (st.ai && st.ai.scene && named < groups.length) {
    const hasAi = groups.some((g) => (g.ai_names || []).length);
    todo.push(trow(ICON.sparkle, "acc", hasAi ? "AI 활동 이름 다시 찾기" : "AI로 활동 이름 찾기", hasAi ? "활동을 누르면 'AI 추천' 이름이 맨 위에 있어요" : "사진을 보고 '고구마 캐기' 같은 이름을 추천해요",
      async () => { try { await api("/api/ai/names", {}); toast("AI가 사진을 보고 활동 이름을 찾고 있어요"); poll(); } catch (e) { fail(e); } }));
  }
  const nodes = [...top];
  if (todo.length) nodes.push(h("div", { class: "todo" }, todo));
  const byDate = LS.get("photo_view") === "date";
  nodes.push(h("div", { class: "sec-title sec-seg" }, h("h2", {}, byDate ? "날짜별 사진" : "활동별 사진"),
    h("div", { class: "seg mini" }, h("button", { class: byDate ? "" : "on", onclick: () => { LS.set("photo_view", ""); rerender(); } }, "활동별"),
      h("button", { class: byDate ? "on" : "", onclick: () => { LS.set("photo_view", "date"); rerender(); } }, "날짜별"))));
  if (byDate) nodes.push(...dateView(groups, st.range));
  else {
    nodes.push(h("p", { class: "sec-hint" }, named < groups.length ? `이름 붙인 활동 ${named}/${groups.length} · 이름을 붙이면 영상에 장면 제목으로 나와요` : "모든 활동에 이름을 붙였어요 · 눌러서 사진 고르기"));
    groups.forEach((g) => nodes.push(groupCard(g)));
  }
  nodes.push(h("button", { class: "btn ghost sm", style: { width: "100%", marginTop: "6px" }, onclick: exportSheet }, svg(ICON.folder), "사진을 활동별·아이별 폴더로 내보내기"));
  nodes.push(nextBtn("photos"), draftBtn());
  setView(n, ...nodes);
}
function photoStep() {
  const st = S.st;
  if (!st.analyzed || S.up || (st.job && !st.job.done && (st.job.kind === "analyze" || st.job.kind === "import"))) return "up";
  return LS.get("pstep:" + st.folder, "act") === "up" ? "up" : "act";
}
function setPhotoStep(k) { LS.set("pstep:" + S.st.folder, k); window.scrollTo(0, 0); S.keepScroll = false; render(); }

const rangeChip = (st) => h("button", { class: "rangechip" + (st.range ? "" : " none"), onclick: rangeSheet }, svg(ICON.cal),
  h("span", { class: "grow" }, st.range ? h("b", {}, `${mdw(st.range.from)} ~ ${mdw(st.range.to)}`) : h("b", {}, "사진 기간 정하기"),
    h("small", {}, st.range ? `${daysOf(st.range.from, st.range.to)}일 · 이 기간에 찍은 사진만 들어가요` : "고르면 그 날짜에 찍은 사진만 들어가요")), h("span", { class: "badge" }, "바꾸기"));

function uploadButtonCard() {
  const inp = h("input", { type: "file", multiple: true, accept: "image/*,video/*", onchange: (e) => { const f = [...e.target.files]; e.target.value = ""; if (f.length) uploadFiles(f); } });
  const first = !S.st.analyzed && !S.st.files;
  return h("div", { class: "card" + (first ? " hero" : "") },
    first ? h("div", { class: "art" }, h("i"), h("i"), h("i", {}, svg(ICON.photos))) : null,
    first ? h("h2", {}, "사진을 올려주세요") : h("div", { class: "card-h" }, h("h3", {}, "사진 더 올리기"), h("span", { class: "small muted" }, "이미 올린 사진은 건너뛰어요")),
    first ? h("p", {}, "갤러리에서 3개월 치 사진을 한꺼번에 고르세요.", h("br"), "올라가는 동안 PC가 바로 분석해요. 촬영 날짜는 그대로예요.") : null,
    h("label", { class: "btn " + (first ? "pri big" : "soft") + " filebtn", style: first ? null : { width: "100%" } }, svg(ICON.up), IS_PC() ? "사진 고르기" : "갤러리에서 고르기", inp),
    h("button", { class: "btn " + (first ? "soft" : "ghost") + " sm", style: { width: "100%", marginTop: "8px" }, onclick: importFolder }, svg(ICON.folder), S.st.range ? `PC 폴더에서 ${rangeText(S.st.range)} 사진만 가져오기` : "PC 폴더에서 가져오기"),
    IS_PC() ? h("div", { class: "row", style: { marginTop: "10px", justifyContent: "center" } },
      h("button", { class: "btn sm ghost", onclick: () => api("/api/open_path", { path: S.st.folder }) }, "PC 폴더 열기 (직접 복사)"),
      h("button", { class: "btn sm ghost", onclick: analyze }, "다시 분석")) : null);
}
function uploadCard() {
  const u = S.up;
  const pct = Math.round(100 * u.done / Math.max(1, u.total));
  const el = (Date.now() - u.t0) / 1000, eta = u.done > 2 ? el / u.done * (u.total - u.done) : null;
  return h("div", { class: "card upcard", id: "upcard" },
    h("div", { class: "row" }, h("div", { class: "grow" }, h("div", { class: "muted small" }, "사진 올리는 중 · 이 화면을 켜두세요"), h("div", { class: "big" }, `${u.done} / ${u.total}`)),
      h("button", { class: "btn sm", onclick: () => { u.cancel = true; } }, "중지")),
    h("div", { class: "bar-p" }, h("i", { style: { width: pct + "%" } })),
    h("div", { class: "small muted" }, eta != null ? `약 ${fmtL(eta)} 남음` : "준비 중…", u.failed ? ` · 실패 ${u.failed}장` : "", u.skipped ? ` · 이미 있는 ${u.skipped}장 건너뜀` : "", " · PC가 올라온 사진부터 분석해요"));
}
function analyzeCard(j) {
  const pct = jobPct(j);
  return h("div", { class: "card upcard", id: "ancard" },
    h("div", { class: "row" }, h("div", { class: "grow" }, h("div", { class: "muted small" }, j.kind === "import" ? "PC 폴더에서 기간에 맞는 사진을 가져오는 중" : "PC가 얼굴과 장면을 분석하는 중"), h("div", { class: "big" }, pct + "%")),
      h("button", { class: "btn sm", onclick: () => api("/api/cancel", { slot: "main" }) }, "중지")),
    h("div", { class: "bar-p" }, h("i", { style: { width: pct + "%" } })),
    h("div", { class: "small muted" }, j.msg && j.msg.length < 26 ? j.msg : `${j.progress} / ${j.total}`, j.eta != null ? ` · 약 ${fmtL(j.eta)} 남음` : ""));
}

/* 업로드 (폰에서 줄여서 · 촬영 날짜 · 화면 꺼짐 방지) */
async function exifDate(file) {
  try {
    const buf = await file.slice(0, 256 * 1024).arrayBuffer();
    const v = new DataView(buf);
    if (v.getUint16(0) !== 0xFFD8) return null;
    let o = 2;
    while (o < v.byteLength - 4) {
      const mk = v.getUint16(o), len = v.getUint16(o + 2);
      if (mk === 0xFFE1 && v.getUint32(o + 4) === 0x45786966) {
        const t = o + 10, le = v.getUint16(t) === 0x4949;
        const u16 = (p) => v.getUint16(t + p, le), u32 = (p) => v.getUint32(t + p, le);
        const readStr = (p, k) => { let s = ""; for (let i = 0; i < k - 1; i++) s += String.fromCharCode(v.getUint8(t + p + i)); return s; };
        const ifd = (p, want) => { const k = u16(p); for (let i = 0; i < k; i++) { const e = p + 2 + i * 12; if (u16(e) === want) return e; } return null; };
        let d = null;
        const ex = ifd(u32(4), 0x8769);
        if (ex) { const e = ifd(u32(ex + 8), 0x9003); if (e) d = readStr(u32(e + 8), u32(e + 4)); }
        if (!d) { const e = ifd(u32(4), 0x0132); if (e) d = readStr(u32(e + 8), u32(e + 4)); }
        if (d && /^\d{4}:\d\d:\d\d \d\d:\d\d:\d\d/.test(d)) return d.slice(0, 10).replace(/:/g, "-") + "T" + d.slice(11, 19);
        return null;
      }
      if ((mk & 0xFF00) !== 0xFF00) break;
      o += 2 + len;
    }
  } catch (e) {}
  return null;
}
function localIso(ms) { const d = new Date(ms); const p = (k) => String(k).padStart(2, "0"); return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}T${p(d.getHours())}:${p(d.getMinutes())}:${p(d.getSeconds())}`; }
async function shrink(file) {
  if (!file.type.startsWith("image/") || /heic|heif/i.test(file.type) || file.size < 900 * 1024 || !window.createImageBitmap) return null;
  try {
    const bmp = await createImageBitmap(file, { imageOrientation: "from-image" });
    const sc = Math.min(1, 2400 / Math.max(bmp.width, bmp.height));
    const w = Math.round(bmp.width * sc), hh = Math.round(bmp.height * sc);
    let blob;
    if (window.OffscreenCanvas) {
      const c = new OffscreenCanvas(w, hh); c.getContext("2d").drawImage(bmp, 0, 0, w, hh);
      blob = await c.convertToBlob({ type: "image/jpeg", quality: 0.9 });
    } else {
      const c = document.createElement("canvas"); c.width = w; c.height = hh; c.getContext("2d").drawImage(bmp, 0, 0, w, hh);
      blob = await new Promise((res) => c.toBlob(res, "image/jpeg", 0.9)); c.width = c.height = 0;
    }
    bmp.close && bmp.close();
    return blob;
  } catch (e) { return null; }
}
const AWAKE = "data:video/mp4;base64,AAAAIGZ0eXBpc29tAAACAGlzb21pc28yYXZjMW1wNDEAAAMzbW9vdgAAAGxtdmhkAAAAAAAAAAAAAAAAAAAD6AAAB9AAAQAAAQAAAAAAAAAAAAAAAAEAAAAAAAAAAAAAAAAAAAABAAAAAAAAAAAAAAAAAABAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAgAAAl10cmFrAAAAXHRraGQAAAADAAAAAAAAAAAAAAABAAAAAAAAB9AAAAAAAAAAAAAAAAAAAAAAAAEAAAAAAAAAAAAAAAAAAAABAAAAAAAAAAAAAAAAAABAAAAAABAAAAAQAAAAAAAkZWR0cwAAABxlbHN0AAAAAAAAAAEAAAfQAAAAAAABAAAAAAHVbWRpYQAAACBtZGhkAAAAAAAAAAAAAAAAAABAAAAAgABVxAAAAAAALWhkbHIAAAAAAAAAAHZpZGUAAAAAAAAAAAAAAABWaWRlb0hhbmRsZXIAAAABgG1pbmYAAAAUdm1oZAAAAAEAAAAAAAAAAAAAACRkaW5mAAAAHGRyZWYAAAAAAAAAAQAAAAx1cmwgAAAAAQAAAUBzdGJsAAAAwHN0c2QAAAAAAAAAAQAAALBhdmMxAAAAAAAAAAEAAAAAAAAAAAAAAAAAAAAAABAAEABIAAAASAAAAAAAAAABFUxhdmM2MC4zMS4xMDIgbGlieDI2NAAAAAAAAAAAAAAAGP//AAAANmF2Y0MBZAAK/+EAGWdkAAqscgRewEQAAAMABAAAAwAIPEiWEYABAAZo6EOyyLD9+PgAAAAAEHBhc3AAAAABAAAAAQAAABRidHJ0AAAAAAAAC3QAAAt0AAAAGHN0dHMAAAAAAAAAAQAAAAIAAEAAAAAAFHN0c3MAAAAAAAAAAQAAAAEAAAAcc3RzYwAAAAAAAAABAAAAAQAAAAIAAAABAAAAHHN0c3oAAAAAAAAAAAAAAAIAAALRAAAADAAAABRzdGNvAAAAAAAAAAEAAANjAAAAYnVkdGEAAABabWV0YQAAAAAAAAAhaGRscgAAAAAAAAAAbWRpcmFwcGwAAAAAAAAAAAAAAAAtaWxzdAAAACWpdG9vAAAAHWRhdGEAAAABAAAAAExhdmY2MC4xNi4xMDAAAAAIZnJlZQAAAuVtZGF0AAACvAYF//+43EXpvebZSLeWLNgg2SPu73gyNjQgLSBjb3JlIDE2NCByMzEwOCAzMWUxOWY5IC0gSC4yNjQvTVBFRy00IEFWQyBjb2RlYyAtIENvcHlsZWZ0IDIwMDMtMjAyMyAtIGh0dHA6Ly93d3cudmlkZW9sYW4ub3JnL3gyNjQuaHRtbCAtIG9wdGlvbnM6IGNhYmFjPTEgcmVmPTE2IGRlYmxvY2s9MTowOjAgYW5hbHlzZT0weDM6MHgxMzMgbWU9dW1oIHN1Ym1lPTEwIHBzeT0xIHBzeV9yZD0xLjAwOjAuMDAgbWl4ZWRfcmVmPTEgbWVfcmFuZ2U9MjQgY2hyb21hX21lPTEgdHJlbGxpcz0yIDh4OGRjdD0xIGNxbT0wIGRlYWR6b25lPTIxLDExIGZhc3RfcHNraXA9MSBjaHJvbWFfcXBfb2Zmc2V0PS0yIHRocmVhZHM9MSBsb29rYWhlYWRfdGhyZWFkcz0xIHNsaWNlZF90aHJlYWRzPTAgbnI9MCBkZWNpbWF0ZT0xIGludGVybGFjZWQ9MCBibHVyYXlfY29tcGF0PTAgc3RpdGNoYWJsZT0xIGNvbnN0cmFpbmVkX2ludHJhPTAgYmZyYW1lcz04IGJfcHlyYW1pZD0yIGJfYWRhcHQ9MiBiX2JpYXM9MCBkaXJlY3Q9MyB3ZWlnaHRiPTEgb3Blbl9nb3A9MCB3ZWlnaHRwPTIga2V5aW50PTI1MCBrZXlpbnRfbWluPTEgc2NlbmVjdXQ9NDAgaW50cmFfcmVmcmVzaD0wIHJjX2xvb2thaGVhZD02MCByYz1jcmYgbWJ0cmVlPTEgY3JmPTUxLjAgcWNvbXA9MC42MCBxcG1pbj0wIHFwbWF4PTY5IHFwc3RlcD00IGlwX3JhdGlvPTEuNDAgYXE9MToxLjAwAIAAAAANZYiBABv//RjvApNwGQAAAAhBmggtiI++gA==";
let awakeEl = null;
function keepAwake(on) {  // 업로드 중 폰 화면이 꺼지면 전송이 멈춰서, 소리 없는 작은 영상을 돌려 화면을 켜둠
  try {
    if (on) {
      if (!awakeEl) { awakeEl = h("video", { muted: true, playsInline: true, loop: true, src: AWAKE, style: { position: "fixed", width: "1px", height: "1px", opacity: "0.01", left: "0", bottom: "0", pointerEvents: "none" } }); awakeEl.setAttribute("playsinline", ""); document.body.append(awakeEl); }
      awakeEl.play().catch(() => {});
    } else if (awakeEl) awakeEl.pause();
  } catch (e) {}
}
async function uploadFiles(files) {
  if (S.up) return;
  let have = new Set();
  try { have = new Set((await api("/api/upload_index")).keys); } catch (e) {}
  const key = (f) => `${f.name}|${f.size}|${f.lastModified}`;
  const todo = files.filter((f) => !have.has(key(f)));
  if (!todo.length) { toast("모두 이미 올라와 있어요"); return; }
  LS.set("pstep:" + S.st.folder, "up");     // 다 올릴 때까지 '사진 올리기' 걸음에 머무름
  S.up = { total: todo.length, done: 0, failed: 0, skipped: files.length - todo.length, t0: Date.now(), cancel: false };
  keepAwake(true);
  render();
  const paint = () => { const c = $("#upcard"); if (c && S.up) c.replaceWith(uploadCard()); };
  const R = S.st.range;
  const one = async (f) => {
    const date0 = await exifDate(f);
    if (R && date0 && (date0.slice(0, 10) < R.from || date0.slice(0, 10) > R.to)) { S.up.outside = (S.up.outside || 0) + 1; return true; }
    const [date, small] = [date0, await shrink(f)];
    const name = small ? f.name.replace(/\.[^.]+$/, "") + ".jpg" : f.name;
    for (let a = 0; a < 3; a++) {
      try {
        await api("/api/upload", undefined, { headers: { "X-Name": encodeURIComponent(name), "X-Key": encodeURIComponent(key(f)), "X-Date": date || (f.lastModified ? localIso(f.lastModified) : ""), "X-Cam": f.type.startsWith("image/") ? (date ? "1" : "0") : "" }, body: small || f });
        return true;
      } catch (e) { if (a === 2) return false; await new Promise((r) => setTimeout(r, 900)); }
    }
  };
  const q = todo.slice();
  const worker = async () => { while (q.length && !S.up.cancel) { const f = q.shift(); const ok = await one(f); if (!ok) S.up.failed++; S.up.done++; paint(); } };
  await Promise.all([worker(), worker(), worker(), worker()]);
  const res = S.up; S.up = null;
  keepAwake(false);
  const sent = res.done - res.failed - (res.outside || 0), ot = res.outside ? ` · 기간 밖 ${res.outside}장은 안 올렸어요` : "";
  toast(res.cancel ? `${sent}장 올리고 멈췄어요` : res.failed ? `${sent}장 올렸어요. ${res.failed}장은 실패해서 다시 골라주세요` : `${sent}장 올렸어요${ot}. PC가 마무리 분석을 해요`, { bad: !!res.failed, ms: res.outside ? 5000 : undefined });
  await refresh(); render(); poll();
}
async function analyze() {
  try { const r = await api("/api/analyze", {}); if (r.queued) toast("지금 하는 일이 끝나면 바로 분석할게요"); await refresh(); render(); poll(); } catch (e) { fail(e); }
}

/* 바로 초안: 노래·테마·길이를 자동으로 두고 먼저 한 편 만들어 보기 */
const draftBtn = () => h("button", { class: "tipcard soft draftbtn", onclick: draftSheet }, h("span", { class: "ic" }, svg(ICON.make)),
  h("div", { class: "grow" }, h("b", {}, "바로 초안 만들기"), h("small", {}, "나머지는 자동으로. 한 편 보고 나서 고쳐도 돼요")), h("span", { class: "chev" }, svg(ICON.chev)));
async function draftSheet() {
  let P, L, C;
  try { [P, L, C] = await need("plan", "songs", "cleanup"); } catch (e) { return fail(e); }
  if (P.empty) return toast("사진을 먼저 올려주세요");
  const drop = [...new Set([...(C.items || []).map((x) => x.path), ...(C.bursts || []).flatMap((b) => b.items.filter((x) => !x.keep).map((x) => x.path))])];
  let clean = drop.length > 0;
  const K = S.st.klass || {}, nSong = L.chosen.length || Math.min(3, L.library.length);
  const row = (ok, t, s, fn, act) => h("div", { class: "drow" }, h("span", { class: "ci" + (ok ? " ok" : "") }, ok ? "✓" : "!"), h("div", { class: "grow" }, h("b", {}, t), s ? h("small", {}, s) : null), fn ? h("button", { class: "btn xs gray", onclick: fn }, act) : null);
  openSheet("바로 초안 만들기", () => h("div", {},
    h("p", { class: "desc" }, "지금 상태 그대로 한 편을 먼저 만들어요. 화질을 낮춰서 빨리 만들고, 다 보고 나서 고칠 곳만 고치면 돼요."),
    h("div", { class: "card flat" },
      row(true, `길이 약 ${fmt(P.total)}`, `사진 ${P.counts.photos}장에 맞춘 길이예요`),
      row(nSong > 0, nSong ? (L.chosen.length ? `고른 노래 ${nSong}곡` : `받아둔 노래 ${nSong}곡을 알아서`) : "노래가 아직 없어요", nSong ? null : "지금 만들면 소리 없이 나와요", nSong ? null : () => closeSheet(() => go("music")), "노래 받기"),
      row(!!(S.st.style.class_name || K.name), S.st.style.class_name || K.name || "반 이름이 없어요", S.st.style.class_name || K.name ? "제목과 마무리 인사에 들어가요" : "제목이 비어 보여요", S.st.style.class_name || K.name ? null : classSheet, "적기"),
      drop.length ? h("label", { class: "drow" }, h("input", { type: "checkbox", checked: clean, onchange: (e) => { clean = e.target.checked; } }), h("div", { class: "grow" }, h("b", {}, `비슷하거나 흐린 사진 ${drop.length}장 빼기`), h("small", {}, "잘 나온 사진만 남겨요. 지우는 건 아니고 언제든 다시 넣을 수 있어요"))) : null),
    h("div", { class: "sheet-cta" }, h("button", { class: "btn pri big", onclick: async () => {
      try {
        if (clean && drop.length) { await api("/api/item", { paths: drop, off: true }); drop.forEach((p) => applyLocal(p, { off: true })); stale("groups", "plan", "cleanup"); }
        await api("/api/render", { draft: true }); stale("songs", "plan"); await refresh();
        S.makeSeg = "make"; closeSheet(() => { go("make"); poll(); }); toast("초안을 만들기 시작했어요. 다 되면 알려드릴게요", { ms: 3500 });
      } catch (e) { fail(e); } } }, "초안 만들기"))));
}
/* 고른 사진을 폴더로 */
function exportSheet() {
  let by = "act", split = true;
  const run = async (path) => { try { await api("/api/export", { path, by, split }); toast("폴더로 내보내는 중이에요"); poll(); closeSheet(); } catch (e) { fail(e); } };
  openSheet("폴더로 내보내기", () => h("div", {},
    h("p", { class: "desc" }, "영상에 넣기로 한 사진만 PC 폴더에 나눠 담아요. 사본이라 원본은 그대로예요."),
    h("div", { class: "pick2" }, [["act", "활동별로", "12.03_고구마캐기", ICON.photos], ["kid", "아이별로", "김하늘", ICON.kids]].map(([v, t, ex, ic]) =>
      h("button", { class: by === v ? "on" : "", onclick: () => { by = v; paintSheet(); } }, svg(ic), h("b", {}, t), h("small", {}, `예: ${ex}`)))),
    by === "kid" ? h("p", { class: "hint" }, "여럿이 나온 사진은 나온 아이 폴더마다 들어가요. 이름을 붙인 아이만 돼요.") : null,
    h("label", { class: "sw", style: { margin: "6px 0 14px" } }, h("div", { class: "l" }, "100장씩 나누기", h("small", {}, "키즈노트 앨범은 한 번에 100장까지라, 넘으면 (1), (2)로 나눠요")), h("span", { class: "tg" }, h("input", { type: "checkbox", checked: split, onchange: (e) => { split = e.target.checked; } }), h("span"))),
    h("button", { class: "btn pri big", style: { width: "100%" }, onclick: () => run("") }, "완성 영상 폴더 안에 만들기"),
    h("button", { class: "btn soft", style: { width: "100%", marginTop: "8px" }, onclick: () => folderSheet({ title: "내보낼 곳", mkdir: true, pickLabel: "여기에 내보내기", onPick: (p) => run(p) }) }, "다른 폴더 고르기")));
}
/* 날짜별 보기 + 사진 없는 평일 */
function dateView(groups, range) {
  const all = groups.flatMap((g) => g.items.map((it) => ({ ...it, gid: g.id, gname: g.name, gnamed: !!g.name })));
  const byDay = {};
  all.forEach((it) => { const k = it.date.slice(0, 10); (byDay[k] = byDay[k] || []).push(it); });
  const days = Object.keys(byDay).sort();
  const out = [];
  if (days.length) {
    const a = range && range.from ? range.from : days[0], z0 = range && range.to ? range.to : days[days.length - 1];
    const z = z0 > ymd(new Date()) ? ymd(new Date()) : z0;
    const empty = [];
    for (let d = pday(a); ymd(d) <= z; d = addDays(d, 1)) { const wd = d.getDay(); if (wd && wd < 6 && !byDay[ymd(d)]) empty.push(ymd(d)); }
    const open = !!S.emptyOpen;
    if (empty.length) out.push(h("div", { class: "emptydays" + (open ? " open" : "") },
      h("button", { class: "trow", onclick: () => { S.emptyOpen = !open; rerender(); } }, h("span", { class: "ic warn" }, svg(ICON.cal)),
        h("div", { class: "grow" }, h("b", {}, `사진 없는 평일 ${empty.length}일`), h("small", {}, open ? "공휴일·방학이면 괜찮아요" : "빠뜨린 날이 있는지 눌러서 확인")), h("span", { class: "chev" }, svg(ICON.chev))),
      open ? h("div", { class: "chips edchips" }, empty.slice(0, 40).map((k) => h("span", { class: "chip ed" }, `${md(k)} ${WD[pday(k).getDay()]}`)), empty.length > 40 ? h("span", { class: "chip ed" }, `외 ${empty.length - 40}일`) : null) : null));
  }
  out.push(h("p", { class: "sec-hint" }, `${days.length}일 · 날짜를 눌러 크게 보기`));
  days.forEach((k) => {
    const its = byDay[k].sort((x, y) => (x.date < y.date ? -1 : 1));
    const acts = [...new Set(its.filter((it) => it.gnamed).map((it) => it.gname))];
    const strip = its.slice(0, 7).map((it) => h("img", { src: media(it.thumb), loading: "lazy", decoding: "async", alt: "" }));
    if (its.length > 7) strip.push(h("div", { class: "more" }, `+${its.length - 7}`));
    const d = pday(k), off = its.filter((it) => it.off).length;
    out.push(h("div", { class: "group", onclick: () => viewer(its, 0, {}) },
      h("div", { class: "gh" }, h("div", { class: "gi" }, `${d.getMonth() + 1}.${d.getDate()}`, h("small", {}, WD[d.getDay()])),
        h("div", { class: "grow" }, h("div", { class: "gn" }, mdw(k)),
          h("div", { class: "gm" }, `${its.length}장`, acts.length ? ` · ${acts.slice(0, 2).join(", ")}${acts.length > 2 ? ` 외 ${acts.length - 2}` : ""}` : "", off ? ` · ${off}장 뺌` : ""))),
      h("div", { class: "strip" }, strip)));
  });
  return out;
}
function groupCard(g) {
  const its = g.items;
  const strip = its.slice(0, 7).map((it) => h("img", { src: media(it.thumb), loading: "lazy", decoding: "async", alt: "" }));
  if (its.length > 7) strip.push(h("div", { class: "more" }, `+${its.length - 7}`));
  const d = dt(g.start), d2 = dt(g.end);
  const tm = (x) => `${x.getHours() < 12 ? "오전" : "오후"} ${((x.getHours() + 11) % 12) + 1}:${String(x.getMinutes()).padStart(2, "0")}`;
  return h("div", { class: "group", onclick: () => groupSheet(g.id) },
    h("div", { class: "gh" }, h("div", { class: "gi" + (g.name ? "" : " none") }, `${d.getMonth() + 1}.${d.getDate()}`, h("small", {}, WD[d.getDay()])),
      h("div", { class: "grow" }, h("div", { class: "gn" + (g.name ? "" : " auto") }, g.name || g.label || g.auto_name, g.ai_label ? h("span", { class: "aitag" }, " AI") : null),
        h("div", { class: "gm" }, `${tm(d)}~${tm(d2)} · ${g.count}장`, g.active < g.count ? ` · ${g.count - g.active}장 뺌` : "")),
      g.name ? null : h("span", { class: "badge acc namebtn" }, "이름 붙이기")),
    h("div", { class: "strip" }, strip));
}
const DECOS = [["", "자동"], ["christmas", "크리스마스"], ["snow", "겨울"], ["autumn", "가을"], ["rainbow", "무지개"], ["party", "생일·파티"], ["spring", "봄"], ["summer", "여름"]];
const findGroup = (gid) => (data("groups") ? data("groups").groups.find((g) => g.id === gid) : null);
const SHAPES = [["cloud", "구름"], ["ribbon", "리본"], ["scallop", "꽃잎 테두리"], ["stitch", "바느질 알약"], ["bubble", "말풍선"], ["tape", "마스킹테이프"], ["wood", "나무 팻말"], ["marker", "형광펜"]];
const LCOLORS = [["", "계절 색", "linear-gradient(135deg,#f6a06e,#64bea5)"], ["pink", "분홍", "#f48caa"], ["peach", "살구", "#f6a06e"], ["butter", "노랑", "#f0b93c"], ["mint", "민트", "#64bea5"], ["sky", "하늘", "#6eaaeb"], ["lilac", "보라", "#aa8ce1"]];
const picUrl = (n, s = 120) => media(`/api/pic.png?n=${encodeURIComponent(n)}&s=${s}`);
const seasonKey = (d) => { const m = d ? +String(d).slice(5, 7) : 10; return [12, 1, 2].includes(m) ? "snow" : m <= 5 ? "spring" : m <= 8 ? "summer" : "autumn"; };
const labUrl = (shape, key, text) => media(`/api/label.png?shape=${shape}&key=${key || "autumn"}&color=${S.st.style.label_color || ""}&text=${encodeURIComponent((text || "우리 반").slice(0, 8))}`);
let PICS = null;
const picsData = () => PICS ? Promise.resolve(PICS) : api("/api/pics").then((r) => (PICS = r));

/* 활동마다: 제목 모양 + 활동 그림 (고르면 바로 미리보기에 반영) */
function lookRows(gid, after) {
  const g = findGroup(gid);
  if (!g) return null;
  if (!PICS) picsData().then(() => { if (stack.length) paintSheet(); }).catch(() => {});
  const L = g.look || {};
  const key = g.deco || seasonKey(g.start);
  const set = async (b, msg) => {
    const g2 = findGroup(gid) || g;
    const nl = Object.assign({}, g2.look || {});
    if ("shape" in b) { if (b.shape) nl.shape = b.shape; else delete nl.shape; }
    if ("pic" in b) { if (b.pic === null) delete nl.pic; else nl.pic = b.pic; }
    g2.look = nl; if (stack.length) paintSheet();
    try { D.groups.data = await api("/api/group", Object.assign({ op: "look", id: gid }, b)); stale("plan"); S.dirty = true; toast(msg); if (stack.length) paintSheet(); if (after) after(); } catch (e) { fail(e); }
  };
  const curPic = "pic" in L ? L.pic : null;
  const sug = [...new Set([...(g.pic_sug || [])].filter((n) => n !== g.pic_auto))].slice(0, 6);
  if (curPic && curPic !== g.pic_auto && !sug.includes(curPic)) sug.unshift(curPic);
  const pchip = (n, label, on, b, msg, cls) => h("button", { class: "pchip" + (on ? " on" : "") + (cls ? " " + cls : ""), onclick: () => set(b, msg) },
    n ? h("img", { src: picUrl(n, 96), alt: "", loading: "lazy" }) : h("span", { class: "pnone" }, "✕"), h("small", {}, label));
  const style = S.st.style;
  return h("div", {},
    style.act_pics === false ? h("p", { class: "hint", style: { margin: "0 0 10px" } }, "활동 그림이 꺼져 있어요 (꾸미기 → 활동 그림 넣기)") : null,
    h("div", { class: "field" }, h("label", {}, "활동 그림"),
      h("div", { class: "chips scroll pchips" },
        g.pic_auto ? pchip(g.pic_auto, "자동 추천", curPic === null, { pic: null }, "이름에 맞춰 자동으로 골라요", "auto") : pchip("", "자동 (맞는 그림 없음)", curPic === null, { pic: null }, "자동으로 둘게요"),
        sug.map((n) => pchip(n, (PICS && (PICS.pics.find((x) => x.n === n) || {}).l) || "", curPic === n, { pic: n }, "그림을 바꿨어요")),
        pchip("", "그림 없이", curPic === "", { pic: "" }, "그림 없이 계절 장식만 넣을게요"),
        h("button", { class: "pchip more", onclick: () => picSheet(g, curPic, (n) => set({ pic: n }, "그림을 바꿨어요")) }, h("span", { class: "pnone" }, "···"), h("small", {}, `전체 ${PICS ? PICS.pics.length : 200}개`)))),
    h("div", { class: "field" }, h("label", {}, "제목 모양"),
      h("div", { class: "chips scroll lchips" },
        h("button", { class: "lchip txt" + (!L.shape ? " on" : ""), onclick: () => set({ shape: "" }, style.label_shape && style.label_shape !== "auto" ? "전체 설정을 따라요" : "활동마다 돌아가며 골라요") }, "자동"),
        SHAPES.map(([v, l]) => h("button", { class: "lchip" + (L.shape === v ? " on" : ""), title: l, onclick: () => set({ shape: v }, `'${l}' 모양으로 바꿨어요`) },
          h("img", { src: labUrl(v, key, g.label), alt: l, loading: "lazy" }))))));
}
function picSheet(g, cur, onPick) {
  let q = "";
  const body = () => {
    if (!PICS) { picsData().then(paintSheet).catch(fail); return h("div", { class: "spin" }); }
    const qq = q.replace(/\s/g, "");
    const list = PICS.pics.filter((p) => !qq || p.l.replace(/[\s·]/g, "").includes(qq));
    const inp = h("input", { class: "input", value: q, placeholder: "찾기 (예: 고구마, 소풍, 눈)", oninput: (e) => { q = e.target.value; paintSheet(); const i2 = $("#sheet .sb input"); if (i2) { i2.focus(); i2.setSelectionRange(q.length, q.length); } } });
    const pick = (n) => backThen(() => onPick(n));
    return h("div", {}, inp,
      PICS.cats.map((c) => { const xs = list.filter((p) => p.c === c); return xs.length ? h("div", {}, h("div", { class: "sec-title" }, h("h2", { style: { fontSize: "14px" } }, c)),
        h("div", { class: "pgrid2" }, xs.map((p) => h("button", { class: "pcell" + (p.n === cur ? " on" : ""), onclick: () => pick(p.n) }, h("img", { src: picUrl(p.n, 96), alt: "", loading: "lazy" }), h("small", {}, p.l))))) : null; }),
      list.length ? null : h("p", { class: "muted small" }, "찾는 그림이 없어요. 다른 낱말로 찾아보세요"));
  };
  openSheet(`활동 그림 · ${g.label || ""}`, body);
}
const tagOf = (it) => it.off ? h("span", { class: "tag off" }, "뺌") : it.card ? h("span", { class: "tag card" }, "카드") : it.single === true ? h("span", { class: "tag" }, "크게") : it.single === false ? h("span", { class: "tag c4" }, "4컷") : null;

function groupSheet(gid) {
  const sel = new Set();
  let selecting = false;
  const body = () => {
    const G = data("groups"); const groups = G.groups;
    const k = groups.findIndex((g) => g.id === gid), g = groups[k];
    if (!g) { setTimeout(closeSheet); return h("div"); }
    const inp = h("input", { class: "input", value: g.name, placeholder: "직접 쓰기 (예: 고구마 캐기)", enterkeyhint: "done", onkeydown: (e) => { if (e.key === "Enter") save(e.target.value.trim()); } });
    const save = (name) => {
      const G2 = data("groups"), g2 = findGroup(gid) || g;
      g2.name = name; g2.label = name || g2.auto_name;
      if (name && !G2.presets.includes(name)) G2.presets.unshift(name);
      paintSheet(); S.dirty = true;
      toast(name ? `'${name}'(으)로 정했어요` : "이름을 지웠어요");
      api("/api/group", { op: "rename", id: gid, name }).then((r) => { const mine = findGroup(gid); if (!mine || mine.name === name) D.groups.data = r; stale("plan"); }).catch((e) => { fail(e); stale("groups"); });
    };
    const op = async (o, extra) => { try { D.groups.data = await api("/api/group", Object.assign({ op: o, id: gid }, extra || {})); stale("plan"); S.dirty = true; if (o === "merge") closeSheet(); else paintSheet(); } catch (e) { fail(e); } };
    const selItems = () => g.items.filter((it) => sel.has(it.path));
    const done = () => { sel.clear(); selecting = false; paintSheet(); };
    return h("div", {},
      h("div", { class: "field" }, h("label", {}, "활동 이름"),
        (g.ai_names || []).length ? h("div", { class: "chips scroll", style: { marginBottom: "8px" } }, h("span", { class: "aitag" }, "AI 추천"),
          g.ai_names.map((p) => h("button", { class: "chip acc ai" + (g.name === p ? " on" : ""), onclick: () => save(g.name === p ? "" : p) }, p))) : null,
        h("div", { class: "chips scroll" }, [...new Set([...(g.suggest || []), ...(G.presets || [])])].map((p) => h("button", { class: "chip acc" + (g.name === p ? " on" : "") + ((g.suggest || []).includes(p) ? " sug" : ""), onclick: () => save(g.name === p ? "" : p) }, p))),
        h("div", { class: "row", style: { marginTop: "10px" } }, inp, h("button", { class: "btn pri", onclick: () => save(inp.value.trim()) }, "저장"))),
      ["kids", "story"].includes(S.st.style.theme) ? h("div", { class: "field" }, h("label", {}, "카드 장식"),
        h("div", { class: "chips scroll" }, DECOS.map(([v, l]) => h("button", { class: "chip" + ((g.deco || "") === v ? " on" : ""), onclick: async () => {
          g.deco = v; paintSheet();
          try { D.groups.data = await api("/api/group", { op: "deco", id: gid, deco: v }); stale("plan"); S.dirty = true; toast(v ? `'${l}' 장식으로 바꿨어요` : "날짜·이름에 맞춰 자동으로 골라요"); } catch (e) { fail(e); } } }, l)))) : null,
      ["kids", "story"].includes(S.st.style.theme) ? lookRows(gid) : null,
      h("div", { class: "row wrap", style: { margin: "4px 0 16px" } },
        k > 0 ? h("button", { class: "btn sm gray", onclick: () => op("merge") }, "앞 활동과 합치기") : null,
        h("button", { class: "btn sm gray", disabled: k === 0, onclick: () => op("order", { delta: -1 }) }, "▲ 앞으로"),
        h("button", { class: "btn sm gray", disabled: k === groups.length - 1, onclick: () => op("order", { delta: 1 }) }, "▼ 뒤로")),
      h("div", { class: "sec-title", style: { marginTop: 0 } }, h("h2", { style: { fontSize: "15px" } }, selecting ? `${sel.size}장 선택` : `사진 ${g.count}장`),
        h("div", { class: "row" },
          selecting ? h("button", { class: "btn xs gray", onclick: () => { if (sel.size === g.items.length) sel.clear(); else g.items.forEach((x) => sel.add(x.path)); paintSheet(); } }, sel.size === g.items.length ? "모두 풀기" : "모두 선택") : null,
          h("button", { class: "btn xs " + (selecting ? "dark" : "gray"), onclick: () => { selecting = !selecting; sel.clear(); paintSheet(); } }, selecting ? "완료" : "여러 장 고르기"))),
      h("div", { class: "pgrid" + (selecting ? " selecting" : "") }, g.items.map((it, i) => h("div", { class: "p" + (it.off ? " off" : "") + (sel.has(it.path) ? " sel" : ""),
        onclick: () => { if (selecting) { sel.has(it.path) ? sel.delete(it.path) : sel.add(it.path); paintSheet(); } else viewer(g.items, i, { gid }); } },
        h("img", { src: media(it.thumb), loading: "lazy", decoding: "async", alt: "" }), tagOf(it),
        it.focus && !selecting ? h("span", { class: "fo" }) : null,
        it.kind === "video" ? h("span", { class: "vid" }, "▶") : null,
        selecting ? h("span", { class: "check" }, sel.has(it.path) ? "✓" : "") : null))),
      selecting && sel.size ? h("div", { class: "selbar" },
        h("button", { class: "btn sm", onclick: () => { setItems(selItems(), { single: true }, `${sel.size}장 크게 보여줄게요`); done(); } }, "크게"),
        h("button", { class: "btn sm", onclick: () => { setItems(selItems(), { single: false }, `${sel.size}장 4컷에 넣을게요`); done(); } }, "4컷"),
        h("button", { class: "btn sm", onclick: () => { setItems(selItems(), { single: null }, "자동으로 되돌렸어요"); done(); } }, "자동"),
        h("button", { class: "btn sm", onclick: () => { const its = selItems(); const allOff = its.every((x) => x.off); setItems(its, { off: allOff ? null : true }, allOff ? `${its.length}장 다시 넣었어요` : `${its.length}장 영상에서 뺐어요`); done(); } },
          selItems().every((x) => x.off) ? "다시 넣기" : "빼기"),
        h("button", { class: "btn sm", onclick: () => moveSheet(selItems(), gid, done) }, "옮기기"),
        h("button", { class: "btn sm danger", onclick: () => confirmSheet("사진 지우기", `잘못 올린 사진 ${sel.size}장을 지울까요? 바로 뒤에 '되돌리기'로 살릴 수 있어요.`, "지우기", () => { deletePhotos(selItems()); done(); }, true) }, "지우기")) : null);
  };
  openSheet("활동", body);
}
function moveSheet(items, gid, after) {
  const others = data("groups").groups.filter((x) => x.id !== gid);
  openSheet("어느 활동으로 옮길까요?", h("div", { class: "actions" }, others.map((o) => h("button", { onclick: async () => {
    try {
      const paths = items.map((it) => it.path);
      D.groups.data = await api("/api/group", { op: "move", paths, to: o.id }); stale("plan"); S.dirty = true;
      backThen(() => { if (after) after(); else if (stack.length) paintSheet(); });
      toast(`${items.length}장을 '${o.label}'(으)로 옮겼어요`, { undo: async () => { try { D.groups.data = await api("/api/group", { op: "move", paths, to: gid }); stale("plan"); rerender(); if (stack.length) paintSheet(); } catch (e) { fail(e); } } });
    } catch (e) { fail(e); } } }, o.label, h("small", {}, `${o.count}장`)))));
}

/* 사진 크게 보기: 옆으로 넘기기 · 크게/4컷/빼기 · 초점 */
function viewer(list, index, ctx = {}) {
  let i = index, focusMode = false;
  const body = () => {
    const it = list[i];
    if (!it) { setTimeout(() => history.back()); return h("div"); }
    const d = dt(it.date);
    const img = h("img", { src: media(it.thumb), alt: "", draggable: false });
    const hi = new Image(); hi.onload = () => { if (list[i] === it) img.src = hi.src; }; hi.src = media(it.mid || it.thumb);
    const box = h("div", { class: "imgbox" }, img, it.focus ? h("span", { class: "dotf", style: { left: it.focus[0] * 100 + "%", top: it.focus[1] * 100 + "%" } }) : null);
    const stage = h("div", { class: "stage" }, box,
      list.length > 1 ? h("button", { class: "navb l", onclick: () => nav(-1) }, "‹") : null, list.length > 1 ? h("button", { class: "navb r", onclick: () => nav(1) }, "›") : null,
      focusMode ? h("div", { class: "focushint" }, "중요한 곳(얼굴)을 누르세요 · 그곳을 중심으로 잘라요") : null);
    swipe(stage, img, box, it);
    const btn = (label, icon, on, fn) => h("button", { class: on ? "on" : "", onclick: fn }, svg(icon), label);
    return h("div", { class: "vw" },
      h("div", { class: "vtop" }, h("button", { class: "icon-btn", "aria-label": "닫기", onclick: () => history.back() }, svg(ICON.close)),
        h("div", { class: "ttl" }, `${d.getMonth() + 1}월 ${d.getDate()}일 (${WD[d.getDay()]}) ${d.getHours() < 12 ? "오전" : "오후"} ${((d.getHours() + 11) % 12) + 1}:${String(d.getMinutes()).padStart(2, "0")}`,
          h("small", {}, `${i + 1} / ${list.length}`, it.off ? " · 영상에서 뺀 사진" : it.card ? " · 완성된 카드" : it.single === true ? " · 크게" : it.single === false ? " · 4컷" : " · 자동")),
        focusMode ? h("button", { class: "btn sm", onclick: () => { setItems([it], { focus: null }, "초점을 자동(얼굴)으로 되돌렸어요", true); paintSheet(); } }, "자동") : null,
        focusMode ? h("button", { class: "btn sm pri", onclick: () => { focusMode = false; paintSheet(); } }, "완료") :
          h("button", { class: "icon-btn", "aria-label": "더보기", onclick: () => moreSheet(it) }, svg(ICON.more))),
      stage,
      it.kind === "video" ? h("div", { class: "vbar", style: { gridTemplateColumns: "1fr" } }, btn(it.off ? "다시 넣기" : "영상에서 빼기", ICON.off, it.off, () => toggle({ off: it.off ? null : true }, it.off ? "다시 넣었어요" : "영상에서 뺐어요"))) :
      h("div", { class: "vbar" },
        btn("크게", ICON.big, it.single === true && !it.off, () => toggle({ single: it.single === true ? null : true, off: null }, it.single === true ? "자동으로 되돌렸어요" : "크게 한 장으로 보여줄게요")),
        btn("4컷", ICON.grid4, it.single === false && !it.off, () => toggle({ single: it.single === false ? null : false, off: null }, it.single === false ? "자동으로 되돌렸어요" : "4컷에 넣을게요")),
        btn(it.off ? "다시 넣기" : "빼기", ICON.off, it.off, () => toggle({ off: it.off ? null : true }, it.off ? "다시 넣었어요" : "영상에서 뺐어요")),
        btn("초점", ICON.focus, focusMode || !!it.focus, () => { focusMode = !focusMode; paintSheet(); }),
        btn("다음", ICON.chev, false, () => nav(1))));
  };
  const toggle = (patch, msg) => { setItems([list[i]], patch, msg); paintSheet(); };
  const nav = (d) => { const j = i + d; if (j < 0 || j >= list.length) { toast(d > 0 ? "마지막 사진이에요" : "첫 사진이에요"); return; } i = j; focusMode = false; paintSheet(); };
  const swipe = (stage, img, box, it) => {
    let x0 = null, y0 = 0, dx = 0, dy = 0, axis = null;
    stage.addEventListener("pointerdown", (e) => { if (e.target.closest("button")) return; x0 = e.clientX; y0 = e.clientY; dx = dy = 0; axis = null; img.style.transition = "none"; });
    stage.addEventListener("pointermove", (e) => {
      if (x0 === null || focusMode) return;
      dx = e.clientX - x0; dy = e.clientY - y0;
      if (!axis && Math.hypot(dx, dy) > 10) axis = Math.abs(dx) > Math.abs(dy) ? "x" : "y";
      if (axis === "x") img.style.transform = `translateX(${dx}px)`;
      if (axis === "y" && dy > 0) { img.style.transform = `translateY(${dy}px) scale(${1 - Math.min(0.2, dy / 1500)})`; img.style.opacity = String(1 - Math.min(0.6, dy / 500)); }
    });
    const end = (e) => {
      if (x0 === null) return;
      const tap = Math.hypot(dx, dy) < 8;
      x0 = null; img.style.transition = "";
      if (focusMode && tap) {
        const r = img.getBoundingClientRect();
        const fx = (e.clientX - r.left) / r.width, fy = (e.clientY - r.top) / r.height;
        if (fx >= 0 && fx <= 1 && fy >= 0 && fy <= 1) { setItems([it], { focus: [fx, fy] }, "초점을 정했어요. 이곳을 중심으로 잘라요", true); paintSheet(); }
        return;
      }
      if (axis === "x" && Math.abs(dx) > 60) { img.style.transform = `translateX(${dx > 0 ? 100 : -100}%)`; img.style.opacity = "0"; setTimeout(() => nav(dx > 0 ? -1 : 1), 120); return; }
      if (axis === "y" && dy > 120) { history.back(); return; }
      img.style.transform = ""; img.style.opacity = "";
    };
    stage.addEventListener("pointerup", end); stage.addEventListener("pointercancel", () => { x0 = null; img.style.transform = ""; img.style.opacity = ""; });
  };
  const moreSheet = (it) => {
    const gid = ctx.gid || (data("groups") ? (data("groups").groups.find((g) => g.items.some((x) => x.path === it.path)) || {}).id : null);
    openSheet("사진", h("div", { class: "col" },
      h("div", { class: "actions" },
        gid ? h("button", { onclick: async () => {
          try { D.groups.data = await api("/api/group", { op: "split", path: it.path }); stale("plan"); S.dirty = true; closeSheet();
            toast("여기서부터 새 활동으로 나눴어요", { undo: async () => { const ng = data("groups").groups.find((g) => g.items.length && g.items[0].path === it.path); if (ng) { try { D.groups.data = await api("/api/group", { op: "merge", id: ng.id }); stale("plan"); rerender(); } catch (e) { fail(e); } } } });
          } catch (e) { fail(e); } } }, "이 사진부터 새 활동으로 나누기") : null,
        gid ? h("button", { onclick: () => moveSheet([it], gid, () => { list.splice(i, 1); if (i >= list.length) i = list.length - 1; paintSheet(); }) }, "다른 활동으로 옮기기") : null,
        it.kind === "photo" ? h("button", { onclick: () => { setItems([it], { card: !it.card }, it.card ? "일반 사진으로 바꿨어요 (잘라서 4컷에도 들어가요)" : "완성된 카드로 쓸게요 (자르지 않고 한 장으로)"); history.back(); } },
          it.card ? "✓ 완성된 카드 (이미 꾸민 사진)" : "완성된 카드로 쓰기 (이미 꾸민 사진)", h("small", {}, "자르지 않고 한 장으로")) : null,
        it.kind === "video" ? h("button", { onclick: () => { setItems([it], { sound: !it.sound }, it.sound ? "이 영상은 소리 없이 넣어요" : "이 영상의 원래 소리를 살려요 (그동안 노래는 작아져요)"); history.back(); } },
          it.sound ? "✓ 원래 소리 살리기 (아이들 목소리)" : "원래 소리 살리기 (지금은 소리 없이)", h("small", {}, "켜면 이 영상이 나오는 동안 노래가 작아져요")) : null,
        it.kind === "photo" && S.st.style.year ? h("div", { class: "row", style: { gap: "8px" } },
          ["a", "b"].map((k) => h("button", { class: "grow", onclick: async () => { const tn = Object.assign({}, S.st.style.then_now || {}, { [k]: it.path });
            try { await api("/api/style", { then_now: tn }); S.st.style.then_now = tn; stale("plan"); history.back(); toast(k === "a" ? "'그때' 사진으로 정했어요" : "'지금' 사진으로 정했어요"); } catch (e) { fail(e); } } },
            ((S.st.style.then_now || {})[k] === it.path ? "✓ " : "") + (k === "a" ? "'그때' 사진으로" : "'지금' 사진으로")))) : null,
        it.kind === "photo" ? h("button", { onclick: async () => { try { await api("/api/style", { cover: it.path }); S.st.style.cover = it.path; stale("plan"); history.back(); toast("오프닝 대표 사진으로 정했어요"); } catch (e) { fail(e); } } },
          S.st.style.cover === it.path ? "✓ 오프닝 대표 사진" : "오프닝 대표 사진으로 쓰기") : null),
      h("div", { class: "actions" }, h("button", { class: "danger", onclick: () => confirmSheet("사진 지우기", "잘못 올린 사진이면 지워주세요. 바로 뒤에 '되돌리기'로 살릴 수 있어요.", "지우기", () => { deletePhotos([it]); }, true) }, "사진 지우기 (잘못 올린 사진)"))));
  };
  const key = (e) => { if (stack.length && stack[stack.length - 1].opts.viewer) { if (e.key === "ArrowRight") nav(1); if (e.key === "ArrowLeft") nav(-1); } };
  document.addEventListener("keydown", key);
  openSheet("", body, { viewer: true, onClose: () => { document.removeEventListener("keydown", key); S.dirty = true; } });
}
/* 선별이 필요한 사진 하나씩 고르기: 비슷한 사진 중 고르기 / 넣을지 말지 */
function pickFlow(queue) {
  let i = 0, done = 0;
  const pick = new Map();      // 묶음별로 고른 사진
  const coach = () => !LS.get("pick_coach") ? h("div", { class: "coach" }, h("b", {}, "★는 프로그램이 고른 사진이에요."), " 더 마음에 드는 사진을 눌러서 바꾸고 '이걸로'를 눌러요. 여러 장 눌러도 돼요.",
    h("button", { class: "btn xs", onclick: () => { LS.set("pick_coach", "1"); paintSheet(); } }, "알겠어요")) : null;
  const finish = () => { closeSheet(); stale("groups", "plan", "cleanup"); S.dirty = true; afterSheets(); toast(done ? `${done}개 골랐어요` : "다음에 골라도 돼요"); };
  const next = () => { i++; done++; if (i >= queue.length) finish(); else paintSheet(); };
  const send = async (paths, patch) => { if (!paths.length) return; await api("/api/item", { paths, ...patch }); paths.forEach((p) => applyLocal(p, patch)); };
  const body = () => {
    const q = queue[i];
    if (!q) return h("div");
    const head = h("div", { class: "pickhead" }, h("div", { class: "pdots" }, queue.map((_, k) => h("i", { class: k < i ? "was" : k === i ? "on" : "" }))), h("small", {}, `${i + 1} / ${queue.length}`));
    if (q.t === "b") {
      const b = q.b;
      if (!pick.has(b.id)) pick.set(b.id, new Set([b.items[0].path]));
      const sel = pick.get(b.id);
      return h("div", {}, head, h("h3", { class: "pickq" }, `비슷한 사진 ${b.items.length}장 · 어떤 걸 넣을까요?`),
        h("p", { class: "small muted", style: { margin: "0 0 10px" } }, "차이가 작아서 프로그램이 못 정했어요. 고르지 않은 사진은 영상에서 빠져요 (지우지는 않아요)."),
        coach(),
        h("div", { class: "pickgrid" + (b.items.length > 4 ? " many" : "") }, b.items.map((x) => h("button", { class: "pk" + (sel.has(x.path) ? " on" : ""), onclick: () => {
          if (sel.has(x.path)) { if (sel.size > 1) sel.delete(x.path); } else sel.add(x.path); paintSheet(); } },
          h("img", { src: media(x.mid || x.thumb), alt: "" }), x.best ? h("span", { class: "rec" }, "★ 추천") : null,
          x.note ? h("span", { class: "why" + (x.bad ? " bad" : "") }, x.note) : null, h("span", { class: "ck2" }, sel.has(x.path) ? "✓" : "")))),
        h("div", { class: "pickact" },
          h("button", { class: "btn ghost", onclick: async () => { try { await send(b.items.map((x) => x.path), { bkeep: true }); next(); } catch (e) { fail(e); } } }, "다 넣기"),
          h("button", { class: "btn pri grow big", onclick: async () => { try { const others = b.items.filter((x) => !sel.has(x.path)).map((x) => x.path);
            await send(others, { off: true }); await send([...sel], { bkeep: true }); api("/api/pick_log", { chosen: [...sel], others }).catch(() => {}); next(); } catch (e) { fail(e); } } },
            sel.size > 1 ? `${sel.size}장 넣기 · 다음` : "이걸로 · 다음")),
        h("button", { class: "btn xs ghost", style: { width: "100%", marginTop: "6px" }, onclick: () => { i++; if (i >= queue.length) finish(); else paintSheet(); } }, "나중에 정할게요"));
    }
    const m = q.m;
    return h("div", {}, head, h("h3", { class: "pickq" }, "이 사진, 넣을까요?"),
      h("p", { class: "small muted", style: { margin: "0 0 10px" } }, `${m.reason} · 아이 표정이 좋으면 넣어도 괜찮아요.`),
      h("div", { class: "pickone" }, h("img", { src: media(m.mid || m.thumb), alt: "" })),
      h("div", { class: "pickact" },
        h("button", { class: "btn gray grow big", onclick: async () => { try { await send([m.path], { off: true }); next(); } catch (e) { fail(e); } } }, "빼기"),
        h("button", { class: "btn pri grow big", onclick: async () => { try { await send([m.path], { bkeep: true }); next(); } catch (e) { fail(e); } } }, "넣기")),
      h("button", { class: "btn xs ghost", style: { width: "100%", marginTop: "6px" }, onclick: () => { i++; if (i >= queue.length) finish(); else paintSheet(); } }, "나중에 정할게요"));
  };
  openSheet("선별이 필요한 사진", body, { onClose: () => { stale("groups", "plan", "cleanup"); S.dirty = true; } });
}
function cleanupSheet(items, bursts) {
  bursts = bursts || [];
  const sel = new Set(items.map((x) => x.path));                 // 흐린 사진: 뺄 것
  const keep = new Map(bursts.map((b) => [b.id, new Set(b.items.filter((x) => x.keep).map((x) => x.path))]));
  const skip = new Set();                                            // 이 묶음은 그대로 두기
  const drops = () => { const out = [...sel]; bursts.forEach((b) => { if (skip.has(b.id)) return; const k = keep.get(b.id); b.items.forEach((x) => { if (!k.has(x.path)) out.push(x.path); }); }); return out; };
  const tapBurst = (b, x) => {
    const k = keep.get(b.id);
    if (k.has(x.path)) { if (k.size > 1) k.delete(x.path); else toast("한 장은 남겨야 해요"); }
    else k.add(x.path);
    skip.delete(b.id); paintSheet();
  };
  const body = () => {
    const n = drops().length;
    return h("div", {},
      bursts.length ? h("div", {},
        h("div", { class: "cl-h" }, h("b", {}, `비슷한 사진 묶음 ${bursts.length}개`), h("small", {}, "★ 잘 나온 사진을 남겨요 · 눌러서 바꿀 수 있어요")),
        bursts.map((b) => {
          const k = keep.get(b.id), sk = skip.has(b.id);
          const best = b.items.find((x) => k.has(x.path)) || b.items[0];
          return h("div", { class: "burst" + (sk ? " skip" : "") },
            h("div", { class: "bstrip" }, b.items.map((x) => h("button", { class: "bt" + (k.has(x.path) || sk ? " keep" : " drop"), onclick: () => tapBurst(b, x) },
              h("img", { src: media(x.thumb), loading: "lazy", alt: "" }),
              k.has(x.path) && !sk ? h("span", { class: "star" }, x.best ? "★ 남김" : "남김") : sk ? null : h("span", { class: "dropl" }, x.bad ? x.note : "뺌"),
              x.only && k.has(x.path) ? h("span", { class: "onlyk" }, "이 사진에만 나온 아이") : x.diff && k.has(x.path) ? h("span", { class: "onlyk" }, "표정이 달라요") : null))),
            h("div", { class: "bfoot" }, h("small", {}, sk ? "이 묶음은 그대로 둬요" : (best.why && best.why.length ? "남긴 사진: " + best.why.join(" · ") : "")),
              h("button", { class: "chip" + (sk ? " on" : ""), onclick: () => { sk ? skip.delete(b.id) : skip.add(b.id); paintSheet(); } }, sk ? "추천대로" : "그대로 두기")));
        })) : null,
      items.length ? h("div", { style: { marginTop: bursts.length ? "18px" : 0 } },
        h("div", { class: "cl-h" }, h("b", {}, `흐린 사진 ${items.length}장`), h("small", {}, "눌러서 선택을 풀 수 있어요")),
        h("div", { class: "pgrid" }, items.map((x) => h("div", { class: "p" + (sel.has(x.path) ? " sel" : ""), onclick: () => { sel.has(x.path) ? sel.delete(x.path) : sel.add(x.path); paintSheet(); } },
          h("img", { src: media(x.thumb), loading: "lazy", alt: "" }), h("span", { class: "tag off" }, x.reason),
          x.pair ? h("img", { class: "pair", src: media(x.pair), alt: "" }) : null, h("span", { class: "check" }, sel.has(x.path) ? "✓" : ""))))) : null,
      h("div", { class: "sheet-cta" }, h("button", { class: "btn pri big", disabled: !n, onclick: async () => {
        const paths = drops();
        bursts.forEach((b) => { if (skip.has(b.id)) return; const k = keep.get(b.id); const def = new Set(b.items.filter((x) => x.keep).map((x) => x.path));
          if ([...k].some((p) => !def.has(p)) || [...def].some((p) => !k.has(p))) api("/api/pick_log", { chosen: [...k], others: b.items.filter((x) => !k.has(x.path)).map((x) => x.path) }).catch(() => {}); });
        try { await api("/api/item", { paths, off: true }); paths.forEach((p) => applyLocal(p, { off: true })); stale("groups", "plan", "cleanup"); S.dirty = true; closeSheet();
          toast(`${paths.length}장 뺐어요`, { undo: async () => { try { await api("/api/item", { paths, off: null }); paths.forEach((p) => applyLocal(p, { off: null })); stale("groups", "plan", "cleanup"); refreshView(); toast("되돌렸어요"); } catch (e) { fail(e); } } });
        } catch (e) { fail(e); } } }, n ? `추천대로 정리하기 · ${n}장 빼기` : "뺄 사진이 없어요")));
  };
  openSheet("정리 제안", body);
}

/* ------------------------------------------------------------ 2. 아이 */
/* 걸음 표시 (사진·아이 탭 공통) */
function stepBar(items, cur, pick) {
  const ci = items.findIndex((x) => x[0] === cur);
  return h("div", { class: "substeps" + (items.length > 2 ? " three" : "") }, items.map(([k, l, can], i) =>
    h("button", { class: "ss" + (k === cur ? " on" : "") + (i < ci ? " done" : ""), disabled: can === false, onclick: () => pick(k) },
      h("i", {}, i < ci ? "✓" : i + 1), h("span", {}, l))));
}
const kStepKey = () => "kstep:" + S.st.folder;
function setKidStep(k) { LS.set(kStepKey(), k); window.scrollTo(0, 0); S.keepScroll = false; render(); }
async function viewKids(n) {
  const head0 = ph("kids", "아이", "");
  if (!data("clusters")) skeleton(n, head0);
  let C, P;
  try { [C, P] = await need("clusters", "plan"); } catch (e) { return setView(n, head0, errBox(e)); }
  const roster = C.roster || [];
  const minCnt = Math.max(4, Math.min(10, Math.round((S.st.photos || 0) * 0.02)));
  const main = C.clusters.filter((c) => c.name || c.count >= minCnt);
  const todoFaces = main.filter((c) => !c.name);
  let step = LS.get(kStepKey(), "");
  if (step === "list" && roster.length) step = "";      // 명단은 '우리 반'에 이미 있음
  if (!step) step = !roster.length ? "list" : todoFaces.length ? "name" : "check";
  const head = ph("kids", "아이", step === "list" ? "반 명단을 넣으면 이름을 눌러서 고를 수 있어요" : step === "name" ? "얼굴을 누르고 이름을 골라요. 다 하면 다음 얼굴로 넘어가요" : "아이들이 골고루 나오는지 확인해요");
  const bar = stepBar([...(roster.length ? [] : [["list", "반 명단"]]), ["name", "얼굴에 이름"], ["check", "골고루 확인"]], step, setKidStep);
  const nodes = [head, bar];
  const cnt = {}; C.clusters.forEach((c) => { if (c.name) cnt[c.name] = (cnt[c.name] || 0) + 1; });
  autoN = C.auto_named || [];
  if (step === "list") {
    const ta = h("textarea", { class: "textarea", rows: 8, placeholder: "반 아이들 이름을 붙여넣으세요\n(줄바꿈·쉼표·띄어쓰기 모두 괜찮아요)" });
    ta.value = roster.join("\n");
    const save = async () => {
      const names = [...new Set(splitNames(ta.value))];
      try { await api("/api/roster", { roster: names }); D.clusters.data.roster = names; stale("clusters", "plan"); toast(names.length ? `${names.length}명 저장했어요` : "명단 없이 갈게요"); setKidStep("name"); } catch (e) { fail(e); }
    };
    nodes.push(h("div", { class: "card rostercard" }, h("h3", {}, "반 명단"), h("p", { class: "desc" }, "한 번만 적으면 다음 영상에도 저절로 들어가요. 얼굴에 이름을 붙일 때 눌러서 고를 수 있어요."), ta,
      h("button", { class: "btn pri big", style: { width: "100%", marginTop: "12px" }, onclick: save }, roster.length ? "저장하고 다음" : "저장하고 얼굴에 이름 붙이기")),
      h("button", { class: "btn ghost", style: { width: "100%" }, onclick: () => setKidStep("name") }, "명단 없이 하기"));
    return setView(n, ...nodes);
  }
  if (step === "name") {
    const named = main.filter((c) => c.name).length;
    const small = C.clusters.length - main.length;
    nodes.push(h("div", { class: "metabar" }, h("div", { class: "mstat grow", style: { paddingLeft: "6px" } }, h("b", {}, `이름 ${named} / ${main.length}`), todoFaces.length ? ` · 남은 얼굴 ${todoFaces.length}` : " · 다 붙였어요"),
      todoFaces.length ? h("button", { class: "btn sm pri", onclick: () => namePicker(todoFaces[0], cnt) }, "차례로 붙이기") : null));
    if (autoN.length) nodes.push(h("div", { class: "note" }, h("b", {}, `지난번 얼굴로 ${autoN.length}명을 채웠어요. `), "'자동' 표시가 맞는지 확인해 주세요."));
    const list = S.showSmall ? C.clusters : main;
    nodes.push(h("div", { class: "faces3" }, list.map((c) => faceCard(c, cnt))),
      small ? h("button", { class: "btn gray", style: { width: "100%", marginTop: "10px" }, onclick: () => { S.showSmall = !S.showSmall; S.keepScroll = true; render(); } }, S.showSmall ? "사진이 적은 묶음 접기" : `사진이 적은 묶음 ${small}개 더 보기`) : null,
      S.st.klass && S.st.klass.mine && roster.length ? h("button", { class: "btn ghost sm", style: { width: "100%", marginTop: "8px" }, onclick: classSheet }, `명단 ${roster.length}명 고치기 (새로 온 친구 넣기)`) : null,
      h("p", { class: "sec-hint", style: { textAlign: "center", marginTop: "10px" } }, "같은 아이가 두 칸이면 같은 이름을 고르면 합쳐져요. 선생님·어른은 '어른'을 골라요."),
      h("button", { class: "next upnext", onclick: () => setKidStep("check") }, h("div", {}, h("small", {}, todoFaces.length ? "나머지는 나중에 해도 돼요" : "이름을 다 붙였어요"), h("b", {}, "골고루 나오는지 확인하기")), h("span", { class: "arr" }, svg(ICON.chev))));
    return setView(n, ...nodes);
  }
  const missing = roster.filter((r) => !C.kids[r]);
  const stats = (P && P.stats) || [];
  if (missing.length) nodes.push(h("div", { class: "todo" }, h("button", { class: "trow", onclick: () => setKidStep("name") }, h("span", { class: "ic warn" }, svg(ICON.kids)),
    h("div", { class: "grow" }, h("b", {}, `사진에서 못 찾은 아이 ${missing.length}명`), h("small", {}, missing.join(", "))), h("span", { class: "chev" }, svg(ICON.chev)))));
  if (stats.length) {
    const mx = Math.max(...stats.map((x) => x.weight), 1);
    nodes.push(h("div", { class: "sec-title" }, h("h2", {}, "아이별 등장"), h("span", {}, "눌러서 사진 보기")),
      h("div", { class: "card", style: { padding: "8px 12px" } }, h("div", { class: "fair" },
        stats.map((x) => h("div", { class: "k" + (x.low ? " low" : ""), onclick: () => kidSheet(x.name) }, h("b", {}, x.name),
          h("div", { class: "bar-p" }, h("i", { style: { width: Math.round(100 * x.weight / mx) + "%" } })),
          x.low ? h("span", { class: "badge warn" }, "적게 나와요") : h("span", {}, `${x.single} / ${x.photos}장`), svg(ICON.chev)))),
        stats.some((x) => x.low) ? h("p", { class: "hint", style: { padding: "0 4px 6px" } }, "적게 나오는 아이를 누르고 '잘 나온 사진 크게'를 누르면 더 나와요.") : null));
  } else nodes.push(h("div", { class: "card" }, h("p", { class: "desc", style: { margin: 0 } }, "얼굴에 이름을 붙이면 아이별로 몇 장 나오는지 보여줘요.")));
  if (stats.length) nodes.push(h("button", { class: "tipcard soft", style: { marginTop: "12px" }, onclick: kidVideoSheet }, h("span", { class: "ic" }, svg(ICON.make)),
    h("div", { class: "grow" }, h("b", {}, "아이별 짧은 영상 만들기"), h("small", {}, "그 아이가 나온 사진만으로 1분 안팎 · 부모님께 따로 보낼 때")), h("span", { class: "badge acc" }, "새로")));
  nodes.push(nextBtn("kids"));
  setView(n, ...nodes);
}
let autoN = [];
function faceCard(c, cnt) {
  return h("button", { class: "fc3" + (c.name ? " named" : ""), onclick: () => namePicker(c, cnt) },
    h("div", { class: "face" }, h("img", { src: media(c.faces[0]), loading: "lazy", decoding: "async", alt: "" }),
      c.name && cnt[c.name] > 1 ? h("span", { class: "mg" }, "합쳐짐") : c.name && (autoN || []).includes(c.name) ? h("span", { class: "mg auto" }, "자동") : null,
      h("span", { class: "cnt" }, c.count)),
    h("span", { class: "nm" + (c.name ? "" : " none") }, c.name || "이름 고르기"));
}
async function kidVideoSheet() {
  let K;
  try { K = await api("/api/kid_list", {}); } catch (e) { return fail(e); }
  const sel = new Set(K.kids.filter((k) => k.photos >= 5 && !k.made).map((k) => k.name));
  const body = () => h("div", {},
    h("p", { class: "desc" }, "아이마다 그 아이가 나온 사진만 모아 짧은 영상을 만들어요. 제목은 '하늘이의 가을 이야기'처럼 나오고, 노래·꾸미기는 반 영상과 같아요. 사진 5장 이상인 아이만 돼요."),
    h("div", { class: "kvlist" }, K.kids.map((k) => h("button", { class: "kv" + (sel.has(k.name) ? " on" : ""), disabled: k.photos < 5, onclick: () => { sel.has(k.name) ? sel.delete(k.name) : sel.add(k.name); paintSheet(); } },
      h("span", { class: "ck2" }, sel.has(k.name) ? "✓" : ""), h("div", { class: "grow" }, h("b", {}, k.name), h("small", {}, `${k.photos}장` + (k.made ? " · 만든 적 있음" : "") + (k.photos < 5 ? " · 사진 부족" : "")))))),
    h("div", { class: "sheet-cta" }, h("button", { class: "btn pri big", disabled: !sel.size, onclick: async () => {
      try { await api("/api/kid_videos", { names: [...sel] }); toast(`${sel.size}명 영상을 만드는 중이에요. 다 되면 알려드릴게요`); closeSheet(); poll(); } catch (e) { fail(e); } } },
      sel.size ? `${sel.size}명 영상 만들기 (약 ${Math.max(1, Math.round(sel.size * 1.5))}분)` : "아이를 골라주세요")));
  openSheet("아이별 짧은 영상", body);
}
let nameSeq = 0;
/** 이름을 화면에 바로 반영하고 저장은 뒤에서 */
function saveName(c, name) {
  const mine = data("clusters").clusters.find((x) => x.cluster === c.cluster), old = mine ? mine.name : "";
  if (mine) mine.name = name;
  stale("plan"); S.dirty = true;
  const seq = ++nameSeq;
  api("/api/names", { names: { [c.cluster]: name } }).then((r) => {
    if (seq !== nameSeq) return;                    // 그사이 다른 이름을 더 붙였으면 마지막 답만 씀
    D.clusters.data = r; refresh(); rerender();
  }).catch((e) => { if (mine) mine.name = old; stale("clusters"); fail(e); rerender(); });
}
/* 얼굴 하나에 이름 고르기 → 고르면 바로 다음 이름 없는 얼굴로 */
function namePicker(c, cnt, swap) {
  const C = data("clusters"), roster = C.roster || [];
  const minCnt = Math.max(4, Math.min(10, Math.round((S.st.photos || 0) * 0.02)));
  const rest = C.clusters.filter((x) => !x.name && x.cluster !== c.cluster && (x.count >= minCnt || S.showSmall));
  const at = C.clusters.findIndex((x) => x.cluster === c.cluster);
  const next = (list) => { if (list.length) namePicker(list[0], cnt, true); else history.back(); };
  const used = new Set(C.clusters.filter((x) => x.name && x.cluster !== c.cluster).map((x) => x.name));
  const inp = h("input", { class: "input", value: c.name || "", placeholder: "이름 직접 쓰기", enterkeyhint: "done", onkeydown: (e) => { if (e.key === "Enter") setName(inp.value.trim()); } });
  const setName = (name) => {
    saveName(c, name);
    if (name) toast(name === "어른" ? "어른으로 표시했어요 (영상 이름에서 빠져요)" : `${name} 이름을 붙였어요`, { one: true, ms: 1300 });
    next(rest);
  };
  const face = (u) => h("img", { src: media(u), alt: "" });
  const faces = h("div", { class: "pfaces" }, c.faces.slice(0, 8).map(face));
  api("/api/cluster_faces?c=" + c.cluster).then((r) => {
    const f = r.faces.filter((x) => !x.off).slice(0, 8);
    if (f.length > c.faces.length) faces.append(...f.filter((x) => !c.faces.includes(x.url)).slice(0, 8 - faces.children.length).map((x) => face(x.url)));
  }).catch(() => {});
  if (rest[0]) rest[0].faces.slice(0, 8).forEach((u) => { new Image().src = media(u); });      // 다음 얼굴 그림을 미리 받아둠
  const chips = [...roster.filter((r) => !used.has(r)), ...roster.filter((r) => used.has(r))];
  (swap ? swapSheet : openSheet)(c.name ? `${c.name} 얼굴` : "이 친구는 누구예요?", h("div", {}, faces,
    h("p", { class: "small muted", style: { margin: "6px 0 10px" } }, `사진 ${c.count}장에 나왔어요. 다른 얼굴이 섞였으면 `, h("a", { href: "#", onclick: (e) => { e.preventDefault(); backThen(() => faceSheet(c)); } }, "섞인 얼굴 빼기")),
    chips.length ? h("div", { class: "chips namechips" }, chips.map((r) => h("button", { class: "chip" + (r === c.name ? " on" : used.has(r) ? " used" : ""), onclick: () => setName(r) }, r, used.has(r) ? h("small", {}, " 합치기") : null))) : null,
    h("div", { class: "row", style: { marginTop: "12px" } }, inp, h("button", { class: "btn", onclick: () => setName(inp.value.trim()) }, "확인")),
    h("div", { class: "row", style: { marginTop: "10px" } },
      h("button", { class: "btn ghost grow", onclick: () => setName("어른") }, "선생님·어른"),
      h("button", { class: "btn ghost grow", onclick: () => next(rest.filter((x) => C.clusters.indexOf(x) > at)) }, "모르겠어요 · 다음"))));
}
async function faceSheet(c) {
  let faces = [];
  try { faces = (await api("/api/cluster_faces?c=" + c.cluster)).faces; } catch (e) { return fail(e); }
  openSheet(c.name ? `${c.name} 얼굴 확인` : "얼굴 묶음 확인", h("div", {},
    h("p", { class: "muted small", style: { marginTop: 0 } }, "다른 아이 얼굴이 섞여 있으면 눌러서 빼주세요. 다시 누르면 되돌려요."),
    c.name ? h("button", { class: "btn sm soft", style: { marginBottom: "10px" }, onclick: () => kidSheet(c.name) }, `${c.name}이(가) 나온 사진 보기`) : null,
    h("div", { class: "fgrid" }, faces.map((f) => { const el = h("div", { class: "ff" + (f.off ? " off" : "") }, h("img", { src: media(f.url), loading: "lazy", alt: "" }));
      el.onclick = () => { const off = !el.classList.contains("off"); el.classList.toggle("off", off); api("/api/face_toggle", { uids: [f.uid], off }).then(() => stale("clusters", "plan")).catch(fail); S.dirty = true; };
      return el; }))));
}
async function kidSheet(name) {
  let K;
  try { K = await api("/api/kid_photos?name=" + encodeURIComponent(name)); } catch (e) { return fail(e); }
  const C = data("clusters");
  const face = C ? (C.clusters.find((c) => c.name === name) || {}).faces : null;
  const body = () => {
    const mode = K.mode || "";
    const its = K.items;
    const singles = its.filter((x) => x.single === true && !x.off).length;
    return h("div", {},
      h("div", { class: "kidhead" }, face ? h("img", { src: media(face[0]), alt: "" }) : null,
        h("div", {}, h("div", { class: "n" }, name), h("div", { class: "small muted" }, `나온 사진 ${its.length}장 · 크게 지정 ${singles}장`))),
      mode ? h("div", { class: "warnbox" }, h("span", { class: "grow" }, mode === "out" ? "예전에 이 아이 사진을 빼기로 정해뒀어요." : "예전에 이 아이 얼굴을 가리기로 정해뒀어요."),
        h("button", { class: "btn xs pri", onclick: async () => { try { await api("/api/privacy", { name }); K.mode = null; stale("plan", "groups"); S.dirty = true; paintSheet(); toast("다시 평소처럼 나와요"); } catch (e) { fail(e); } } }, "풀기")) : null,
      !mode ? h("button", { class: "btn soft", style: { width: "100%", marginBottom: "14px" }, onclick: async (e) => {
        e.target.disabled = true;
        try { const r = await api("/api/kid_boost", { name }); stale("plan", "groups"); S.dirty = true;
          (r.paths || []).forEach((p) => { applyLocal(p, { single: true }, its.filter((x) => x.path === p)); });
          paintSheet();
          toast(r.picked ? `잘 나온 사진 ${r.picked}장을 크게 보여줄게요` : "더 크게 할 사진을 찾지 못했어요", r.picked ? { undo: () => { setItems(its.filter((x) => (r.paths || []).includes(x.path)), { single: null }, "", true); paintSheet(); } } : {});
        } catch (er) { fail(er); e.target.disabled = false; } } }, "잘 나온 사진 2장 크게 보여주기") : null,
      h("div", { class: "pgrid" }, its.map((it, i) => h("div", { class: "p" + (it.off ? " off" : ""), onclick: () => viewer(its, i) },
        h("img", { src: media(it.thumb), loading: "lazy", decoding: "async", alt: "" }), tagOf(it)))));
  };
  openSheet(`${name}`, body);
}

/* ------------------------------------------------------------ 3. 구성 */
/** 노래 한 구간 안에서 같은 활동끼리 묶기 (달 표지는 따로) */
function actRuns(sec) {
  const out = [];
  sec.slides.forEach((s) => {
    const last = out[out.length - 1];
    if (s.kind === "month") out.push({ month: true, slides: [s] });
    else if (last && !last.month && last.slides[0].group === s.group) last.slides.push(s);
    else out.push({ key: `${sec.i}:${s.group}`, slides: [s] });
  });
  return out;
}
/* 아이별 그때 · 지금 화면 보기 */
function kidTnSheet(P) {
  const T = P.kid_tn;
  const set = async (v) => { try { await api("/api/style", { kid_tn: v }); S.st.style.kid_tn = v; stale("plan"); closeSheet(); await load("plan"); rerender(); toast(v ? "아이별 그때 · 지금을 넣었어요" : "아이별 그때 · 지금을 뺐어요"); } catch (e) { fail(e); } };
  openSheet("아이별 그때 · 지금", h("div", { class: "col" },
    h("p", { class: "desc", style: { margin: 0 } }, "아이마다 처음 무렵과 마지막 무렵 얼굴을 나란히 보여줘요. 사진은 얼굴이 크고 또렷한 걸로 저절로 골라요. 기간이 4달을 넘으면 저절로 들어가요."),
    T.on ? T.pages.map((_, i) => h("img", { class: "tnimg", src: media(`/api/still?w=kidtn&i=${i}&px=760&n=${S.rev}`), loading: "lazy", alt: "" })) : null,
    h("button", { class: "btn big " + (T.on ? "gray" : "pri"), onclick: () => set(!T.on) }, T.on ? "영상에서 빼기" : "영상에 넣기")));
}
async function viewStory(n) {
  const head0 = ph("story", "구성", "사진 전부를 사진 수에 맞는 길이로 배치했어요");
  if (!data("plan")) skeleton(n, head0);
  let P;
  try { [P] = await need("plan"); } catch (e) { return setView(n, head0, errBox(e)); }
  if (P.empty) { setView(n, head0, h("div", { class: "empty" }, "사진을 먼저 올려주세요")); return; }
  const port = { "9:16": "port", "1:1": "sq", "4:3": "l43", "3:4": "p34" }[P.aspect || realAsp((S.st.style || {}).aspect)] || "";
  const cur = P.auto ? "auto" : P.target;
  const lenCard = h("div", { class: "card" },
    h("div", { class: "row" }, h("div", { class: "grow" }, h("div", { class: "muted small" }, "영상 길이"), h("div", { class: "bigtime" }, fmt(P.total))),
      h("div", { style: { textAlign: "right" } }, h("div", { class: "small muted" }, `사진 ${P.counts.photos}장 → 화면 ${P.counts.slides}개`), h("div", { class: "small muted" }, `크게 ${P.counts.single} · 4컷 ${P.counts.collage}`),
        P.hidden_out ? h("div", { class: "small muted" }, `초상권으로 ${P.hidden_out}장 뺌`) : null)),
    h("button", { class: "lenmore", onclick: () => { S.lenOpen = !S.lenOpen; S.keepScroll = true; render(); } }, h("span", { class: "grow" }, `길이 ${P.auto ? "자동" : P.target ? fmtL(P.target) : "노래 길이"} · 템포 ${{ slow: "느긋하게", normal: "보통", fast: "조금 빠르게" }[S.st.style.tempo || "normal"]}`), S.lenOpen ? "접기" : "바꾸기"),
    !S.lenOpen ? null : h("div", { class: "chips", style: { marginTop: "12px" } }, [["auto", "자동"], [420, "7분"], [480, "8분"], [540, "9분"], [0, "노래 길이"]].map(([v, l]) =>
      h("button", { class: "chip acc" + (cur === v ? " on" : ""), onclick: (e) => {
        [...e.target.parentNode.children].forEach((b) => b.classList.toggle("on", b === e.target));
        const body = v === "auto" ? { auto_len: true } : { auto_len: false, target: v };
        Object.assign(S.st.style, body);
        api("/api/style", body).then(() => { stale("plan"); S.keepScroll = true; render(); }).catch(fail); } }, l))),
    !S.lenOpen ? null : h("div", { class: "row", style: { marginTop: "12px", gap: "8px", alignItems: "center" } }, h("span", { class: "small muted" }, "템포"),
      h("div", { class: "seg grow tempo" }, [["slow", "느긋하게"], ["normal", "보통"], ["fast", "조금 빠르게"]].map(([v, l]) =>
        h("button", { class: (S.st.style.tempo || "normal") === v ? "on" : "", onclick: (e) => {
          [...e.target.parentNode.children].forEach((b) => b.classList.toggle("on", b === e.target));
          S.st.style.tempo = v; api("/api/style", { tempo: v }).then(() => { stale("plan"); S.keepScroll = true; render(); }).catch(fail); } }, l)))),
    !S.lenOpen ? null : h("p", { class: "hint" }, `화면 하나 평균 ${P.counts.slides ? (P.slides.reduce((a, s) => a + (s.kind === "month" ? 0 : s.dur), 0) / Math.max(1, P.slides.filter((s) => s.kind !== "month").length)).toFixed(1) : "-"}초 · ` + (P.auto ? `사진 ${P.counts.photos}장을 모두 넣었을 때 자연스러운 길이예요 (보통 7~9분). 노래는 이 길이에 맞춰 끝을 줄여요.`
      : P.target ? "정한 길이에 맞춰 사진을 크게/4컷으로 조절해요." : "넣은 노래가 끝날 때까지 사진을 배치해요.")));
  const nodes = [head0, lenCard, ...P.warnings.map((w) => h("div", { class: "warnbox" }, w))];
  const tr = P.tracks;
  nodes.push(flowBand(P));
  const sections = tr.length ? tr.map((t, i) => ({ t, i, slides: P.slides.filter((s) => s.song === i) })) : [{ t: null, i: 0, slides: P.slides }];
  const bookIntro = h("div", { class: "slides", style: { marginTop: "10px" } }, h("div", { class: "sl bookend", onclick: () => { S.which = "intro"; S.makeSeg = "style"; go("make"); } }, h("div", {}, h("b", {}, "오프닝"), `0:00 · ${fmtL(P.intro)}`)));
  nodes.push(bookIntro);
  for (const sec of sections) {
    if (sec.t) nodes.push(h("div", { class: "songhead", id: "sec" + sec.i }, h("span", { class: "n" }, sec.i + 1), h("b", { class: "grow" }, sec.t.title),
      sec.t.mood ? h("span", { class: "badge " + moodCls(sec.t.mood) }, sec.t.mood) : null, h("span", {}, `${fmt(sec.t.t0)}–${fmt(sec.t.t1)}`)));
    actRuns(sec).forEach((r) => {
      if (r.month) { nodes.push(h("div", { class: "slides", style: { margin: "8px 0" } }, slideCard(r.slides[0], port))); return; }
      if (!S.openAct) S.openAct = new Set([r.key]);            // 처음엔 맨 앞 활동만 펼침
      const open = S.openAct.has(r.key), a0 = r.slides[0], z = r.slides[r.slides.length - 1];
      nodes.push(h("div", { class: "actbox" + (open ? " open" : "") },
        h("button", { class: "acth", onclick: () => { open ? S.openAct.delete(r.key) : S.openAct.add(r.key); S.keepScroll = true; render(); } },
          h("div", { class: "actt" }, r.slides.slice(0, 3).map((s) => h("img", { src: media(s.thumb), loading: "lazy", decoding: "async", alt: "" }))),
          h("div", { class: "grow" }, h("b", {}, a0.label), h("small", {}, `${fmt(a0.start)}–${fmt(z.start + z.dur)} · 화면 ${r.slides.length}개${r.slides.some((s) => s.caption) ? " · 자막 " + r.slides.filter((s) => s.caption).length : ""}`)),
          h("span", { class: "chev" + (open ? " up" : "") }, svg(ICON.chev))),
        open ? h("div", { class: "slides" }, r.slides.map((s) => slideCard(s, port))) : null));
    });
  }
  const allRuns = sections.flatMap(actRuns).filter((r) => !r.month), allOpen = allRuns.every((r) => S.openAct && S.openAct.has(r.key));
  if (allRuns.length > 1) nodes.splice(nodes.indexOf(bookIntro), 0, h("div", { class: "sec-title" }, h("h2", {}, `활동 ${new Set(allRuns.map((r) => r.slides[0].group)).size}개`),
    h("button", { class: "btn xs gray", onclick: () => { S.openAct = new Set(allOpen ? [] : allRuns.map((r) => r.key)); S.keepScroll = true; render(); } }, allOpen ? "모두 접기" : "모두 펼치기")));
  nodes.push(h("div", { class: "slides", style: { marginTop: "10px" } },
    P.then_now ? h("div", { class: "sl bookend tn", onclick: () => toast("사진 크게 보기 → 더보기(⋯)에서 '그때'·'지금' 사진을 바꿀 수 있어요", { ms: 4000 }) },
      h("div", { class: "tnp" }, h("img", { src: media(P.then_now.a), alt: "" }), h("img", { src: media(P.then_now.b), alt: "" })),
      h("div", {}, h("b", {}, "그때와 지금"), `${P.then_now.la} ↔ ${P.then_now.lb} · ${fmtL(P.then_now.dur)}`)) : (P.year ? h("div", { class: "sl bookend", onclick: () => toast("사진 크게 보기 → 더보기(⋯)에서 '그때'·'지금' 사진을 골라주세요", { ms: 4000 }) }, h("div", {}, h("b", {}, "그때와 지금"), "사진 두 장을 골라주세요")) : null),
    (P.stats || []).length ? h("div", { class: "sl bookend" + (P.kid_tn.on ? "" : " offb"), id: "kidtn", onclick: () => kidTnSheet(P) }, h("div", {}, h("b", {}, "아이별 그때 · 지금"),
      P.kid_tn.on ? `${P.kid_tn.pages.reduce((x, p) => x + p.length, 0)}명 · ${fmtL(P.kid_tn.dur)}` : "눌러서 넣기")) : null,
    P.credits ? h("div", { class: "sl bookend", onclick: () => { S.which = "credits"; S.makeSeg = "style"; go("make"); } }, h("div", {}, h("b", {}, "우리 반 친구들"), `${fmt(P.end_start)} · ${fmtL(P.credits)}`)) : null,
    P.message ? h("div", { class: "sl bookend", onclick: () => { S.which = "message"; S.makeSeg = "style"; go("make"); } }, h("div", {}, h("b", {}, "마무리 인사"), fmtL(P.message))) : null),
    nextBtn("story"));
  setView(n, ...nodes);
}
/* 1년 모음: 분기 프로젝트들을 골라 활동마다 잘 나온 사진만 모아 새 프로젝트로 */
/* ------------------------------------------------------------ 알림 한 줄 (새 버전 · AI 설치) — 하루 한 번 저절로 확인 */
let UPN = null;
async function autoCheckUpdate() {
  const last = +LS.get("upchk") || 0;
  if (Date.now() - last < 6 * 3600 * 1000) { try { UPN = JSON.parse(LS.get("upn") || "null"); } catch (e) {} return; }
  try { const r = await api("/api/update/check", { quiet: true }); LS.set("upchk", Date.now()); UPN = r.newer ? r : null; LS.set("upn", JSON.stringify(UPN)); if (UPN) rerender(); } catch (e) { LS.set("upchk", Date.now()); }
}
function noticeBar() {
  const st = S.st || {};
  if (st.proj_missing)
    return h("button", { class: "tipcard", onclick: storageSheet }, h("span", { class: "ic" }, svg(ICON.warn)),
      h("div", { class: "grow" }, h("b", {}, "저장 위치를 찾을 수 없어요"), h("small", {}, "외장하드가 연결돼 있는지 확인해주세요. 지금은 기본 위치를 써요.")), h("span", { class: "badge warn" }, "확인"));
  const now = new Date(), K = st.klass || {};
  if (K.since && [3, 4].includes(now.getMonth() + 1) && K.since * 1000 < +new Date(now.getFullYear(), 2, 1) && LS.get("newyear") !== String(now.getFullYear()))
    return h("div", { class: "tipcard" }, h("span", { class: "ic" }, svg(ICON.kids)),
      h("div", { class: "grow", onclick: classSheet }, h("b", {}, "새 학년이 됐나요?"), h("small", {}, `지금은 ${K.name || "지난 반"} · 아이 ${K.kids.length}명이에요. 눌러서 새 반으로 바꿔요`)),
      h("button", { class: "icon-btn", "aria-label": "닫기", onclick: (e) => { e.stopPropagation(); LS.set("newyear", String(now.getFullYear())); rerender(); } }, svg(ICON.close)));
  if (UPN && UPN.newer && UPN.latest !== st.version)
    return h("button", { class: "tipcard", onclick: () => sysSheet() }, h("span", { class: "ic" }, svg(ICON.sparkle)),
      h("div", { class: "grow" }, h("b", {}, `새 버전 v${UPN.latest}이 있어요`), h("small", {}, "눌러서 업데이트 (1분이면 끝나요)")), h("span", { class: "badge acc" }, "업데이트"));
  const ax = st.aux;
  if (ax && !ax.done && ax.kind === "ai_install")
    return h("button", { class: "tipcard soft", onclick: () => sysSheet() }, h("span", { class: "ic" }, svg(ICON.sparkle)),
      h("div", { class: "grow" }, h("b", {}, `AI 기능 준비 중 · ${jobPct(ax)}%`), h("small", {}, "처음 한 번만 받아요. 그동안 다른 일을 해도 돼요")), h("span", { class: "badge acc" }, "AI"));
  if (st.gpu_hint && !LS.get("gpuhint_off"))
    return h("div", { class: "tipcard" }, h("span", { class: "ic" }, svg(ICON.sparkle)),
      h("div", { class: "grow", onclick: () => sysSheet() }, h("b", {}, "AI 기능 설치가 덜 됐어요"), h("small", {}, "눌러서 다시 설치하거나 점검해요")),
      h("button", { class: "icon-btn", "aria-label": "닫기", onclick: (e) => { e.stopPropagation(); LS.set("gpuhint_off", 1); rerender(); } }, svg(ICON.close)));
  return null;
}
setTimeout(() => { if (typeof TOKEN !== "undefined" && TOKEN) autoCheckUpdate(); }, 4000);

/* ------------------------------------------------------------ 업데이트 · AI 기능 */
async function sysSheet() {
  let U = null, A = null, chk = null, busy = "", tick = null, test = null, err = "", size = "g", showCfg = false, detail = false;
  const load2 = async () => { try { [U, A] = await Promise.all([api("/api/update/info"), api("/api/ai/info")]); err = ""; } catch (e) { err = easyErr(e.message); } if (stack.length) paintSheet(); };
  const auxJob = async () => { try { const st = await api("/api/state"); return st.aux; } catch (e) { return null; } };
  const follow = (kind, onDone) => {
    clearInterval(tick);
    tick = setInterval(async () => {
      const j = await auxJob();
      if (!j || j.kind !== kind) return;
      busy = j.done ? "" : (j.msg || "하는 중");
      if (kind === "ai_install") { A = A || {}; A._log = j.log || []; A._pct = j.total ? Math.round(100 * j.progress / j.total) : 0; }
      if (stack.length) paintSheet();
      if (j.done) { clearInterval(tick); onDone(j); }
    }, 1200);
  };
  const waitRestart = (ver) => {
    busy = "다시 켜는 중이에요… (몇 초)"; paintSheet();
    const t0 = Date.now();
    const iv = setInterval(async () => {
      try { const st = await api("/api/state"); if (st.version !== ver || Date.now() - t0 > 60000) { clearInterval(iv); toast(`v${st.version}(으)로 바꿨어요`); setTimeout(() => location.reload(), 600); } } catch (e) {}
    }, 2000);
  };
  const check = async () => { busy = "확인 중"; paintSheet(); try { chk = await api("/api/update/check", {}); UPN = chk.newer ? chk : null; LS.set("upn", JSON.stringify(UPN)); LS.set("upchk", Date.now()); } catch (e) { chk = { err: easyErr(e.message) }; } busy = ""; paintSheet(); };
  const doUpdate = async () => {
    try { await api("/api/update/apply", {}); busy = "받는 중"; paintSheet();
      follow("app_update", (j) => { if (j.error) { fail(new Error(j.error)); busy = ""; paintSheet(); } else if (j.result && j.result.restart) waitRestart(U.version); else { toast((j.result && j.result.msg) || "이미 최신이에요"); busy = ""; paintSheet(); } });
    } catch (e) { fail(e); }
  };
  const zipIn = h("input", { type: "file", accept: ".zip", style: { display: "none" }, onchange: async (e) => {
    const f = e.target.files[0]; if (!f) return; busy = "패치 적용 중"; paintSheet();
    try { const r = await api("/api/update/zip", null, { headers: { "Content-Type": "application/zip" }, body: f }); if (r.restart) waitRestart(U.version); else { toast("바뀐 게 없어요"); busy = ""; paintSheet(); } } catch (er) { fail(er); busy = ""; paintSheet(); } } });
  const repo = h("input", { class: "input", placeholder: "예: 내아이디/video-maker" });
  const tok = h("input", { class: "input", type: "password", placeholder: "비공개 저장소면 열쇠(토큰)", autocomplete: "off" });
  const saveCfg = async () => { try { U = await api("/api/update/config", { repo: repo.value, token: tok.value || null }); tok.value = ""; toast("저장했어요"); showCfg = false; paintSheet(); } catch (e) { fail(e); } };
  const install = async () => {
    try { await api("/api/ai/install", { scene_size: size }); busy = "AI 기능 설치 중"; paintSheet();
      follow("ai_install", (j) => { busy = ""; if (j.error) fail(new Error(j.error)); else { const er = Object.keys((j.result || {}).errors || {}); toast(er.length ? `설치했어요 (안 된 것: ${er.length}개)` : "AI 기능을 모두 설치했어요", { ms: 4000 }); } load2(); });
    } catch (e) { fail(e); }
  };
  const runTest = async () => { try { await api("/api/ai/test", {}); busy = "점검 중"; paintSheet(); follow("ai_test", (j) => { busy = ""; test = j.result || { error: j.error }; paintSheet(); }); } catch (e) { fail(e); } };
  const testText = () => test ? [`영상 만들기 v${U ? U.version : "?"}`, `Python ${test.python}`, `GPU: ${test.gpu && test.gpu.cuda ? test.gpu.name + " (" + test.gpu.vram_gb + "GB)" : "사용 안 됨" + (test.gpu && test.gpu.error ? " · " + test.gpu.error : "")}`,
    `영상 인코딩: ${test.encoder}`, ...(test.tests || []).map((t) => `${t.ok ? "OK" : "실패"} ${t.name} ${t.sec}초 ${t.note || ""}`)].join("\n") : "";
  const body = () => {
    if (!U || !A) return h("div", {}, err ? h("p", { class: "muted" }, err) : h("div", { class: "spin" }));
    const totalGb = A.parts.filter((p) => !p.ok && !p.off).reduce((a, p) => a + (p.key === "scene" ? (size === "g" ? 4 : 2) : p.gb), 0);
    return h("div", {},
      busy ? h("div", { class: "card upbusy" }, h("div", { class: "spin" }), h("b", {}, busy),
        A._pct ? h("div", { class: "bar" }, h("i", { style: { width: A._pct + "%" } })) : null,
        A._log && A._log.length ? h("pre", { class: "ailog" }, A._log.slice(-6).join("\n")) : null) : null,
      h("div", { class: "card" }, h("h3", {}, "프로그램 업데이트"),
        h("p", { class: "small muted", style: { margin: "4px 0 10px" } }, `지금 v${U.version}` + (U.repo ? ` · ${U.repo}` : " · 저장소를 아직 안 넣었어요")),
        chk && chk.err ? h("div", { class: "upbox" }, h("b", {}, "확인하지 못했어요"), h("p", { class: "small" }, /열쇠|거절|찾지/.test(chk.err) ? "저장소가 비공개라서 열쇠가 필요해요. GitHub에서 저장소를 공개(Public)로 바꾸면 열쇠 없이 바로 돼요. (사진은 올라가지 않아요)" : chk.err)) :
        chk ? h("div", { class: "upbox" + (chk.newer ? " new" : "") }, h("b", {}, chk.newer ? `새 버전 v${chk.latest}` : "최신 버전이에요"),
          chk.newer && chk.notes ? h("p", { class: "small" }, chk.notes.slice(0, 400)) : null,
          chk.newer ? h("button", { class: "btn pri block", disabled: !!busy, onclick: doUpdate }, `지금 업데이트 (${Math.max(1, Math.round(chk.size / 1024))}KB)`) : null) : null,
        h("div", { class: "row wrap", style: { gap: "8px", marginTop: "10px" } },
          h("button", { class: "btn sm", disabled: !!busy || !U.repo, onclick: check }, "다시 확인"),
          h("button", { class: "btn sm gray", onclick: () => { showCfg = !showCfg; repo.value = U.repo || ""; paintSheet(); } }, showCfg ? "고급 접기" : "고급"), zipIn),
        showCfg ? h("div", { class: "row wrap", style: { gap: "8px", marginTop: "8px" } },
          h("button", { class: "btn sm gray", disabled: !!busy, onclick: () => zipIn.click() }, "패치 파일로 업데이트"),
          U.backup ? h("button", { class: "btn sm gray", disabled: !!busy, onclick: () => confirmSheet("이전 버전으로", `v${U.backup.from}(으)로 되돌릴까요?`, "되돌리기", async () => { try { await api("/api/update/rollback", {}); waitRestart(U.version); } catch (e) { fail(e); } }) }, `v${U.backup.from}(으)로 되돌리기`) : null) : null,
        showCfg ? h("div", { class: "field", style: { marginTop: "12px" } }, h("label", {}, "GitHub 저장소"), repo,
          h("label", { style: { marginTop: "8px" } }, "열쇠(토큰)" + (U.has_token ? " · 저장돼 있어요" : "")), tok,
          h("p", { class: "hint" }, "비공개 저장소면 GitHub에서 '읽기 전용' 열쇠를 한 번 만들어 넣어요. 사진은 올라가지 않아요."),
          h("button", { class: "btn pri", onclick: saveCfg }, "저장")) : null),
      h("div", { class: "card" }, h("h3", {}, "AI 기능"),
        h("p", { class: "small muted", style: { margin: "4px 0 10px" } },
          A.gpu && A.gpu.cuda ? `그래픽카드: ${A.gpu.name} (${A.gpu.vram_gb}GB)` : A.gpu && A.gpu.torch ? "GPU 계산 엔진이 있지만 그래픽카드를 못 썼어요" : "그래픽카드 AI는 아직 설치 전이에요", ` · 영상 인코딩: ${A.encoder}`),
        h("div", { class: "aisum" }, h("b", {}, `자동 · ${A.parts.filter((p) => p.ok).length}/${A.parts.length}개 켜짐`),
          h("small", {}, "설치된 건 저절로 켜져서 알아서 써요. 따로 고를 필요 없어요"),
          h("button", { class: "btn xs gray", onclick: () => { detail = !detail; paintSheet(); } }, detail ? "접기" : "자세히")),
        !detail ? null : [["기본", A.parts.slice(0, 5)], ["추가", A.parts.slice(5)]].map(([t, ps]) => h("div", { class: "ailist" }, h("div", { class: "aisec" }, t), ps.map((p) => h("div", { class: "airow" },
          h("span", { class: "aidot " + (p.ok ? "ok" : p.off ? "" : p.error ? "bad" : "") }),
          h("div", { class: "grow" }, h("b", {}, p.name), h("small", {}, p.error && !p.ok ? "설치 안 됨: " + p.error.slice(0, 80) : p.desc)),
          p.ok || p.off ? h("button", { class: "btn xs " + (p.off ? "gray" : ""), disabled: p.key === "gpu", onclick: async () => { try { A = Object.assign(await api("/api/ai/off", { part: p.key, off: !p.off }), { _log: A._log }); paintSheet(); } catch (e) { fail(e); } } }, p.off ? "꺼짐" : "켜짐")
            : h("small", { class: "muted" }, p.key === "scene" ? (size === "g" ? "약 4GB" : "약 2GB") : `약 ${p.gb}GB`))))),
        detail && A.parts.some((p) => p.key === "scene" && !p.ok) ? h("div", { class: "field", style: { marginTop: "10px" } }, h("label", {}, "활동 이름 맞히기 모델 크기"),
          h("div", { class: "seg" }, [["g", "가장 큼 (정확)"], ["so400m", "큼 (가벼움)"]].map(([v, l]) => h("button", { class: size === v ? "on" : "", onclick: () => { size = v; paintSheet(); } }, l)))) : null,
        A.parts.some((p) => !p.ok && !p.off) ? h("button", { class: "btn pri block", style: { marginTop: "12px" }, disabled: !!busy, onclick: () => confirmSheet("AI 기능 설치",
          `안 깔린 것만 받아요 (모두 약 ${totalGb.toFixed(1)}GB, 처음 한 번). 받는 곳: PyTorch·Hugging Face·Google 공식 배포처. 사진은 밖으로 나가지 않아요. 설치하는 동안에도 프로그램은 쓸 수 있어요.`, "설치 시작", install) },
          `AI 기능 설치 (약 ${totalGb.toFixed(1)}GB)`) : h("p", { class: "hint" }, "모두 설치돼 있어요"),
        h("div", { class: "row wrap", style: { gap: "8px", marginTop: "10px" } },
          h("button", { class: "btn sm gray", disabled: !!busy, onclick: runTest }, "AI 점검"),
          test ? h("button", { class: "btn sm gray", onclick: async () => toast(await copyText(testText()) ? "점검 결과를 복사했어요" : "복사가 안 돼요. 아래 글을 길게 눌러 복사해 주세요") }, "결과 복사") : null),
        test ? h("pre", { class: "ailog", style: { marginTop: "10px", userSelect: "text" } }, testText()) : null));
  };
  openSheet("업데이트 · AI 기능", body, { onClose: () => clearInterval(tick) });
  load2().then(() => { if (U && U.repo && !chk) check(); });
  const st = await auxJob(); if (st && !st.done && ["ai_install", "app_update", "ai_test"].includes(st.kind)) follow(st.kind, () => load2());
}
async function yearSheet() {
  let list = null, err = null;
  const sel = new Set();
  const name = h("input", { class: "input", value: `${new Date().getFullYear()} ${(S.st.style || {}).class_name || "우리 반"} 1년 모음`, placeholder: "이름" });
  const body = () => {
    if (err) return h("div", {}, errBox(err));
    if (!list) return h("div", { class: "center muted", style: { padding: "30px 0" } }, h("div", { class: "spin" }), h("p", {}, "지난 프로젝트를 살펴보는 중…"));
    const ch = list.filter((p) => sel.has(p.path));
    const picks = ch.reduce((a, p) => a + (p.picks || 0), 0), acts = ch.reduce((a, p) => a + (p.acts || 0), 0);
    const estS = picks ? 6 + picks * 1.6 + 25 : 0;
    return h("div", {},
      h("p", { class: "muted small", style: { marginTop: 0, lineHeight: 1.55 } }, "분기 영상 프로젝트를 고르면, 활동마다 잘 나온 사진만 골라서 새 프로젝트 하나로 모아요. 길이는 고른 사진 수에 맞춰 정해져요. 원래 프로젝트는 그대로 둬요."),
      list.length ? h("div", { class: "ylist" }, list.map((p) => h("label", { class: "yrow" + (sel.has(p.path) ? " on" : "") },
        h("input", { type: "checkbox", checked: sel.has(p.path), onchange: (e) => { e.target.checked ? sel.add(p.path) : sel.delete(p.path); paintSheet(); } }),
        h("div", { class: "grow" }, h("b", {}, p.name),
          h("small", {}, p.error ? "읽을 수 없어요" : `${p.start ? p.start.replace(/-/g, ".") + " ~ " + p.end.replace(/-/g, ".") + " · " : ""}사진 ${p.total}장 → 고를 사진 ${p.picks}장 · 활동 ${p.acts}개${p.analyzed ? "" : " · 분석 정보가 없어서 날짜로 골라요"}`)))))
        : h("div", { class: "empty" }, "지난 프로젝트가 없어요"),
      ch.length ? h("div", { class: "ysum" }, h("b", {}, `사진 ${picks}장 · 활동 ${acts}개`), h("small", {}, `영상 약 ${fmtL(estS)} (사진 수에 맞춰 정해져요) · '그때와 지금' 장면과 친구들 이름이 들어가요`)) : null,
      h("div", { class: "field", style: { marginTop: "12px" } }, h("label", {}, "새 프로젝트 이름"), name),
      h("div", { class: "sheet-cta" }, h("button", { class: "btn pri big", disabled: !ch.length, onclick: async () => {
        try { await api("/api/year/create", { paths: [...sel], name: name.value }); closeSheet(); staleAll(); toast("1년 모음을 만드는 중이에요. 고른 사진을 모아서 분석까지 해요", { ms: 4000 }); go("photos"); poll(); }
        catch (e) { fail(e); } } }, ch.length ? `${ch.length}개 프로젝트로 1년 모음 만들기` : "프로젝트를 골라주세요")));
  };
  openSheet("1년 모음 영상", body);
  try { list = (await api("/api/year/preview", {})).projects; list.sort((a, b) => (a.start || "").localeCompare(b.start || "")); list.forEach((p) => { if (!p.error && p.picks) sel.add(p.path); }); }
  catch (e) { err = e; }
  if (sel.size > 4) [...sel].slice(0, sel.size - 4).forEach((p) => sel.delete(p));
  paintSheet();
}

/* 영상이 다 만들어지면 화면 위에 초록 띠 (누를 때까지 남아 있음) */
function doneBar(r) {
  const old = $("#doneBar"); if (old) old.remove();
  const bar = h("div", { class: "donebar", id: "doneBar" },
    h("div", { class: "grow" }, h("b", {}, r.draft ? "초안이 완성됐어요!" : "영상이 완성됐어요!"), h("small", {}, r.parts && r.parts.length ? `${fmtL(r.seconds)} · 카톡 한도(300MB)를 넘어서 ${r.parts.length}부로 나눴어요` : r.draft ? "보고 나서 고칠 곳만 고친 뒤 '영상 만들기'를 누르세요" : `${fmtL(r.seconds)} · ${r.mb}MB · 폰에 저장해서 카톡으로 보내세요`)),
    h("button", { onclick: () => { bar.remove(); S.makeSeg = "make"; LS.set("mseg", "make"); go("make"); } }, "보러 가기"),
    h("button", { class: "x", "aria-label": "닫기", onclick: () => bar.remove() }, "✕"));
  document.body.append(bar);
}

/* 전체 흐름 띠: 노래 구간(위)과 활동(아래)을 한눈에. 누르면 그곳으로 */
const SONG_C = ["#ff8a5c", "#5aa9f0", "#6cc070", "#f3b63f", "#b783ea", "#ff6f9f"];
function flowBand(P) {
  const T = Math.max(1, P.total), w = (a, b) => `${Math.max(0.4, ((b - a) / T) * 100)}%`;
  const jump = async (id) => {
    if (!document.getElementById(id) && id.startsWith("sl")) {       // 접혀 있으면 펼치고 감
      const s = P.slides[+id.slice(2)]; (S.openAct = S.openAct || new Set()).add(`${s.song == null ? 0 : s.song}:${s.group}`); S.keepScroll = true; await render();
    }
    const el = document.getElementById(id); if (el) el.scrollIntoView({ behavior: "smooth", block: "center" });
  };
  const songRow = [h("i", { class: "fb-s gray", style: { width: w(0, P.intro) } })];
  P.tracks.forEach((t, i) => songRow.push(h("button", { class: "fb-s", style: { width: w(t.t0, t.t1), background: SONG_C[i % SONG_C.length] }, onclick: () => jump("sec" + i), title: t.title },
    h("span", {}, `${i + 1} ${t.title}`))));
  if (!P.tracks.length) songRow.push(h("i", { class: "fb-s none", style: { width: w(P.intro, P.end_start) } }, h("span", {}, "노래를 넣으면 여기에 구간이 보여요")));
  songRow.push(h("i", { class: "fb-s gray", style: { width: w(P.end_start, P.total) } }));
  const runs = [];
  P.slides.forEach((s) => {
    const last = runs[runs.length - 1];
    if (s.kind === "month") { runs.push({ month: true, label: s.label, a: s.start, b: s.start + s.dur, i: s.i }); return; }
    if (last && !last.month && last.group === s.group) { last.b = s.start + s.dur; last.n++; }
    else runs.push({ group: s.group, label: s.label, a: s.start, b: s.start + s.dur, i: s.i, n: 1 });
  });
  let alt = 0;
  const actRow = [h("i", { class: "fb-a gray", style: { width: w(0, P.intro) } }),
    ...runs.map((r) => r.month ? h("button", { class: "fb-a mon", style: { width: w(r.a, r.b) }, onclick: () => jump("sl" + r.i), title: r.label })
      : h("button", { class: "fb-a t" + (alt++ % 2), style: { width: w(r.a, r.b) }, onclick: () => jump("sl" + r.i), title: r.label }, h("span", {}, r.label))),
    h("i", { class: "fb-a gray", style: { width: w(P.end_start, P.total) } })];
  return h("div", { class: "card fbcard" },
    h("div", { class: "row", style: { alignItems: "baseline" } }, h("b", { class: "grow" }, "전체 흐름"), h("small", { class: "muted" }, "눌러서 그곳으로")),
    h("div", { class: "fb" }, h("div", { class: "fb-row" }, songRow), h("div", { class: "fb-row acts" }, actRow)),
    h("div", { class: "fb-tick" }, h("span", {}, "0:00"), h("span", {}, "노래 " + P.tracks.length + "곡 · 활동 " + runs.filter((r) => !r.month).length + "개"), h("span", {}, fmt(P.total))));
}
const moodCls = (m) => (m === "잔잔" ? "calm" : m === "신나는" ? "up" : "mid");
function slideCard(s, port) {
  if (s.kind === "month") return h("div", { class: "sl month", id: "sl" + s.i, onclick: () => monthSheet(s) }, h("span", { class: "mn" }, s.label),
    h("div", { class: "grow" }, h("div", { class: "small" }, "달 표지 · " + fmt(s.start)), s.sub ? h("small", {}, s.sub) : null));
  return h("div", { class: "sl" + (port ? " " + port : ""), id: "sl" + s.i, onclick: () => slideSheet(s) },
    h("div", { class: "im" }, h("img", { src: media(s.thumb), loading: "lazy", decoding: "async", alt: "" }), h("span", { class: "t" }, `${fmt(s.start)} · ${s.dur.toFixed(1)}초`),
      h("span", { class: "k" }, s.card ? "카드" : s.kind === "collage" ? `${s.n}컷` : s.kind === "clip" ? "▶ 영상" : "크게")),
    h("div", { class: "meta" }, s.chapter ? h("div", { class: "ch" }, s.chapter[0]) : null,
      h("div", { class: "cp" + (s.caption ? "" : " none") }, s.caption || "+ 자막")));
}
function monthSheet(s) {
  openSheet(`${s.label} 표지`, h("div", { class: "col" },
    h("img", { src: media(s.thumb), style: { width: "100%", borderRadius: "14px", display: "block" }, alt: "" }),
    h("p", { class: "muted small", style: { margin: "4px 0" } }, "달이 바뀌는 곳에 짧게(약 3초) 나와요. 그 달에 이름 붙인 활동이 아래에 함께 나와요."),
    h("button", { class: "btn big gray", onclick: async () => { try { await api("/api/style", { months: false }); S.st.style.months = false; stale("plan"); closeSheet(); rerender(); toast("달 표지를 껐어요. '완성 → 꾸미기'에서 다시 켤 수 있어요"); } catch (e) { fail(e); } } }, "달 표지 끄기")));
}
function captionIdeas(s) {
  const nm = s.chapter && s.chapter[1] ? s.chapter[0] : (s.label && !/^\d+월/.test(s.label) ? s.label : "");
  const a = nm ? [`즐거운 ${nm}`, `다 함께 ${nm}!`, `${nm}, 최고였어요!`] : [];
  const kw = [[/쌓|블록|휴지심|컵/, ["높이 높이 쌓아요!", "멋진 성을 만들었어요!", "나만의 길을 만들어요!"]], [/썰매|눈|겨울/, ["친구와 함께 썰매 타요!", "차가운 눈, 신기해요!", "씽씽 달려요!"]],
    [/크리스마스|트리|산타/, ["반짝반짝 트리 완성!", "메리 크리스마스!", "산타 할아버지 기다려요!"]], [/요리|샌드위치|김장|떡|과자|급식/, ["내가 만든 건 더 맛있어요!", "냠냠 맛있게 먹어요!", "조물조물 만들어요"]],
    [/생일|파티|축하/, ["생일 축하해!", "후~ 촛불을 불어요!", "모두 함께 축하해요!"]], [/고구마|허수아비|가을|낙엽/, ["영차영차 고구마 캐요!", "가을이 왔어요!", "알록달록 단풍잎!"]],
    [/무지개|색|미술|그림|물감/, ["알록달록 예뻐요!", "내가 그린 그림이에요!", "어떤 색이 좋아?"]], [/놀이터|바깥|산책|운동|공/, ["신나게 뛰어요!", "햇살 아래 놀아요!", "달리기 시합!"]]];
  const t = nm || s.label || "";
  const hit = kw.filter(([re]) => re.test(t)).flatMap(([, v]) => v);
  return [...new Set(hit.concat(a, ["친구들과 함께라서 좋아요", "하나, 둘, 셋 찰칵!", "무럭무럭 자라는 중", "오늘도 신나는 하루", "우리 반 최고!", "엄지 척!"]))];
}
function slideSheet(s) {
  const cap = h("input", { class: "input", value: s.caption, placeholder: "예: 처음 해본 고구마 캐기!", enterkeyhint: "done" });
  const img = h("img", { class: "ld", src: media(s.thumb), style: { width: "100%", borderRadius: "14px", background: "#111", display: "block" }, alt: "" });
  const full = new Image(); full.onload = () => { img.src = full.src; img.classList.remove("ld"); }; full.src = media(`/api/still?w=slide&i=${s.i}&px=760&r=${data("plan").rev}`);
  const patch = (b, msg) => { setItems(s.items, b, msg); closeSheet(); stale("plan", "groups"); load("plan").then(rerender).catch(() => {}); };
  const saveCap = (v) => {
    v = (v === undefined ? cap.value : v).trim(); s.caption = v; S.keepScroll = true; render(); closeSheet();
    const old = s.items.length ? s.items[0].caption : "";
    toast(v ? "자막을 넣었어요" : "자막을 지웠어요", { undo: () => { api("/api/item", { path: s.key, caption: old || null }).then(() => { stale("plan"); load("plan").then(rerender); }).catch(fail); } });
    api("/api/item", { path: s.key, caption: v }).then(() => stale("plan")).catch(fail);
  };
  const lay = async () => {
    try { await api("/api/item", { path: s.key, lay: (s.lay || 0) + 1 }); s.lay = (s.lay || 0) + 1; stale("plan"); await load("plan");
      const P = data("plan"); const ns = P.slides[s.i]; if (ns) { img.classList.add("ld"); const f2 = new Image(); f2.onload = () => { img.src = f2.src; img.classList.remove("ld"); }; f2.src = media(`/api/still?w=slide&i=${s.i}&px=760&r=${P.rev}`); }
      S.dirty = true;
    } catch (e) { fail(e); }
  };
  const refreshImg = async () => {
    try { await load("plan"); const P = data("plan"); img.classList.add("ld"); const f2 = new Image(); f2.onload = () => { img.src = f2.src; img.classList.remove("ld"); }; f2.src = media(`/api/still?w=slide&i=${s.i}&px=760&r=${P.rev}&k=${Date.now()}`); } catch (e) {}
  };
  const isCard = s.first && s.group && ["kids", "story"].includes(S.st.style.theme) && s.kind !== "clip";
  let aiCaps = [], aiBusy = false;
  if (isCard && (!data("groups") || !PICS)) Promise.all([need("groups"), picsData()]).then(() => paintSheet()).catch(() => {});
  openSheet(s.chapter ? s.chapter[0] : s.label, () => h("div", { class: "col" }, img,
    isCard && data("groups") ? h("div", { class: "lookbox" }, lookRows(s.group, refreshImg)) : null,
    s.n > 1 ? h("div", { class: "collrow" }, s.items.map((it, i) => h("img", { src: media(it.thumb), alt: "", onclick: () => viewer(s.items, i) }))) : null,
    h("div", { class: "field", style: { margin: "4px 0 0" } }, h("label", {}, "자막"), h("div", { class: "row" }, cap, h("button", { class: "btn pri", onclick: () => saveCap() }, "저장")),
      h("div", { class: "sugg" }, [...aiCaps, ...captionIdeas(s)].map((t) => h("button", { class: aiCaps.includes(t) ? "ai" : "", onclick: () => saveCap(t) }, t))),
      (S.st.ai || {}).caption && s.kind !== "clip" ? h("button", { class: "btn sm gray", style: { marginTop: "8px" }, disabled: aiBusy, onclick: async () => {
        aiBusy = true; paintSheet();
        try { const r = await api("/api/ai/caption", { i: s.i }); aiCaps = r.captions || []; if (!aiCaps.length) toast("이번엔 못 썼어요. 다시 눌러보세요"); } catch (e) { fail(e); }
        aiBusy = false; paintSheet(); } }, aiBusy ? "AI가 쓰는 중…" : "AI 자막 초안 받기") : null,
      (S.st.ai || {}).speech && s.kind === "clip" ? h("button", { class: "btn sm gray", style: { marginTop: "8px" }, disabled: aiBusy, onclick: async () => {
        aiBusy = true; paintSheet();
        try { const r = await api("/api/ai/transcribe", { i: s.i }); if (r.text) { aiCaps = [r.text.slice(0, 40)]; cap.value = r.text.slice(0, 40); } else toast("말소리를 못 찾았어요"); } catch (e) { fail(e); }
        aiBusy = false; paintSheet(); } }, aiBusy ? "듣는 중…" : "아이가 한 말로 자막 만들기") : null),
    h("div", { class: "actions" },
      s.kind === "collage" ? h("button", { onclick: lay }, "다른 배치로 바꾸기", h("small", {}, "누를 때마다 바뀌어요")) : null,
      s.kind !== "clip" && s.n ? h("button", { onclick: () => viewer(s.items, 0) }, "사진 크게 보고 초점 맞추기") : null,
      h("button", { onclick: () => { closeSheet(); make(true, s.i); } }, "여기서부터 미리보기", h("small", {}, "20초")),
      s.kind === "collage" ? h("button", { onclick: () => patch({ single: true }, `${s.n}장 모두 크게 보여줄게요`) }, `${s.n}장 모두 크게 보여주기`) : null,
      s.kind === "single" ? h("button", { onclick: () => patch({ single: false }, "4컷에 넣을게요") }, "4컷에 넣기") : null,
      s.kind !== "clip" && s.items.some((x) => x.single !== null && x.single !== undefined) ? h("button", { onclick: () => patch({ single: null }, "자동으로 되돌렸어요") }, "자동으로 되돌리기") : null,
      h("button", { class: "danger", onclick: () => patch({ off: true }, s.n > 1 ? `${s.n}장을 영상에서 뺐어요` : "영상에서 뺐어요") }, s.n > 1 ? `이 ${s.n}장 영상에서 빼기` : "영상에서 빼기")),
    h("p", { class: "small muted", style: { margin: "2px 4px" } }, "자막은 이 화면이 나올 때 아래에 나와요. {반} {계절}도 쓸 수 있어요.")));
  cap.addEventListener("keydown", (e) => { if (e.key === "Enter") saveCap(); });
}

/* ------------------------------------------------------------ 4. 노래 */
async function viewMusic(n) {
  const head = ph("music", "노래", "동요 4~5곡 · 활동이 바뀌는 곳에서 다음 곡으로 넘어가요");
  if (!data("songs")) skeleton(n, head);
  let L, P;
  try { [L] = await need("songs"); if (L.chosen.length) [P] = await need("plan"); } catch (e) { return setView(n, head, errBox(e)); }
  const ch = L.chosen;
  const trk = (i) => P && !P.empty && P.tracks ? P.tracks[i] : null;
  const total = ch.reduce((a, s) => a + (s.dur - (s.start || 0)), 0) - Math.max(0, ch.length - 1) * 1.4;
  const nodes = [head];
  const a = S.st.aux;
  if (a && !a.done) nodes.push(h("div", { class: "card upcard", id: "auxcard" }, h("div", { class: "row" }, h("div", { class: "grow muted small" }, a.label, a.msg ? ` · ${a.msg}` : ""),
    h("button", { class: "btn sm", onclick: () => api("/api/cancel", { slot: "aux" }) }, "중지")), h("div", { class: "bar-p" }, h("i", { style: { width: jobPct(a) + "%" } }))));
  const url = h("input", { class: "input", id: "ytUrl", placeholder: "유튜브 주소 붙여넣기", inputmode: "url", enterkeyhint: "go", autocomplete: "off", onkeydown: (e) => { if (e.key === "Enter") yt(); } });
  const yt = async () => { const u = url.value.trim(); if (!u) return toast("유튜브 주소를 붙여넣어 주세요", { bad: true }); try { await api("/api/songs/youtube", { url: u }); url.value = ""; toast("노래를 받는 중이에요. 다른 일을 해도 돼요"); await refresh(); render(); poll(); } catch (e) { fail(e); } };
  const paste = navigator.clipboard && navigator.clipboard.readText ? h("button", { class: "btn gray", onclick: async () => { try { url.value = (await navigator.clipboard.readText()).trim(); if (url.value) yt(); } catch (e) { url.focus(); } } }, "붙여넣기") : null;
  const fileIn = h("input", { type: "file", accept: "audio/*,.mp3,.m4a,.wav", multiple: true, onchange: async (e) => {
    const fs = [...e.target.files]; e.target.value = "";
    for (const f of fs) { try { toast(`'${f.name}' 올리는 중`); await api("/api/songs/upload", undefined, { headers: { "X-Name": encodeURIComponent(f.name) }, body: f }); } catch (er) { fail(er); } }
    stale("songs", "plan"); refresh(); render(); } });
  const chosenAt = nodes.length;
  nodes.push(h("div", { class: "card" }, h("h3", { style: { marginBottom: "10px" } }, "노래 넣기"),
    h("div", { class: "row" }, url, paste, h("button", { class: "btn pri", onclick: yt, disabled: !!(a && !a.done && a.kind === "update") }, "받기")),
    h("div", { class: "row wrap", style: { marginTop: "10px" } }, h("label", { class: "btn sm gray filebtn" }, "폰에 있는 노래 파일", fileIn),
      IS_PC() ? h("button", { class: "btn sm gray", onclick: async () => { try { D.songs.data = await api("/api/songs/pc", {}); stale("plan"); render(); } catch (e) { fail(e); } } }, "PC에 있는 노래 파일") : null)));
  nodes.push(ytSearchCard(L, P));
  const R = data("recommend");
  need("recommend").then(() => { if (!R && S.tab === "music") { S.keepScroll = true; rerender(); } }).catch(() => {});
  if (R) nodes.push(recommendCard(R, L));
  const cn = [];   // 영상에 들어갈 노래 → 맨 위에
  cn.push(h("div", { class: "sec-title", style: { marginTop: "6px" } }, h("h2", {}, "영상에 들어갈 노래"), h("span", {}, ch.length ? `${ch.length}곡 · ${fmt(total)}` : "")));
  const libN = L.library.length;
  if (!ch.length) cn.push(h("div", { class: "card empty" }, h("div", { class: "ic" }, svg(ICON.music)),
    libN ? h("span", {}, h("b", {}, "안 골라도 괜찮아요."), h("br"), `영상을 만들 때 보관함 ${libN}곡 중 어울리는 3곡을 알아서 넣어요.`, h("br"), "직접 고르려면 아래에서 받거나 '+ 넣기'를 눌러요.")
      : h("span", {}, "노래를 4~5곡 받아주세요.", h("br"), "순서대로 흐르고, 활동이 바뀌는 곳에서 다음 곡으로 넘어가요.")));
  else {
    const moods = ch.map((s, i) => (trk(i) && trk(i).mood) || s.mood || "");
    cn.push(h("div", { class: "card" },
      P && !P.empty && P.tracks.length ? h("div", { class: "timeline" }, P.tracks.map((t, i) => h("div", { style: { flex: `${t.t1 - t.t0}` } }, i + 1))) : null,
      P && !P.empty ? h("div", { class: "small muted", style: { marginBottom: "4px" } }, `영상 ${fmt(P.total)} · 노래 합계 ${fmt(total)}`, total > P.total + 3 ? ` · 끝부분을 ${fmtL(total - P.total)} 줄여서 맞춰요` : "") : null,
      ch.map((s, i) => { const t = trk(i); return h("div", { class: "song" }, h("span", { class: "n" }, i + 1),
        h("div", { class: "tt", onclick: () => songSheet(s, i) }, h("b", {}, s.title),
          h("small", {}, moods[i] ? h("span", { class: "badge " + moodCls(moods[i]) }, moods[i]) : null,
            t ? `${fmt(t.t0)}–${fmt(t.t1)}` + (t.cut > 1 ? ` · 끝 ${fmtL(t.cut)} 줄임` : "") + (t.short > 2 ? ` · ${fmtL(t.short)} 모자람` : "") : fmt(s.dur), s.start ? ` · ${fmt(s.start)}부터` : "")),
        h("button", { class: "icon-btn", "aria-label": "위로", disabled: i === 0, onclick: () => moveSong(i, -1) }, "▲"),
        h("button", { class: "icon-btn", "aria-label": "아래로", disabled: i === ch.length - 1, onclick: () => moveSong(i, 1) }, "▼"),
        h("button", { class: "icon-btn", "aria-label": "빼기", onclick: () => moveSong(i, 0) }, svg(ICON.close))); }),
      ch.length >= 3 && P && !P.empty && P.tracks.length === ch.length ? h("button", { class: "btn sm gray", style: { marginTop: "10px", width: "100%" }, onclick: () => suggestOrder(P) }, "분위기 흐름에 맞게 순서 추천") : null));
  }
  nodes.splice(chosenAt, 0, ...cn);
  if (!(a && !a.done)) nodes.splice(chosenAt + cn.length, 0, h("div", { class: "sec-title" }, h("h2", {}, "노래 찾기 · 받기"), h("span", {}, "유튜브 · 파일 · 추천")));
  const rest = L.library.filter((x) => !x.used);
  if (rest.length) {
    nodes.push(h("div", { class: "sec-title" }, h("h2", {}, "노래 보관함"), h("span", {}, "지난번에 받은 노래")),
      h("div", { class: "card" }, rest.map((x) => h("div", { class: "song" }, h("div", { class: "tt", onclick: () => songSheet(x, -1) }, h("b", {}, x.title),
        h("small", {}, x.mood ? h("span", { class: "badge " + moodCls(x.mood) }, x.mood) : null, fmt(x.dur))),
        h("button", { class: "btn sm soft", onclick: () => setChosen([...ch.map((c) => ({ id: c.id, start: c.start })), { id: x.id, start: 0 }]) }, "+ 넣기")))));
  }
  nodes.push(nextBtn("music"),
    h("p", { class: "small muted", style: { textAlign: "center", marginTop: "18px" } }, `유튜브 받기 기능 ${L.downloader || "미설치"} · `,
      h("a", { href: "#", onclick: async (e) => { e.preventDefault(); try { await api("/api/ytdlp/update", {}); toast("업데이트 중이에요"); await refresh(); render(); poll(); } catch (er) { fail(er); } } }, "업데이트")));
  setView(n, ...nodes);
}
/* 유튜브에서 찾기: 검색 → 미리보기 → 받기 */
const ytId = (u) => { const m = /(?:[?&]v=|youtu\.be\/|\/embed\/)([A-Za-z0-9_-]{11})/.exec(u || ""); return m ? m[1] : ""; };
const fmtViews = (v) => (v == null ? "" : v >= 1e8 ? `조회수 ${(v / 1e8).toFixed(1)}억회` : v >= 1e4 ? `조회수 ${Math.round(v / 1e4).toLocaleString()}만회` : `조회수 ${v.toLocaleString()}회`);
async function ytSearch(q) {
  q = (q || "").trim();
  if (!q) return toast("찾을 노래 이름을 써주세요", { bad: true });
  S.yt = { q, loading: true, items: (S.yt && S.yt.q === q && S.yt.items) || [] };
  S.keepScroll = true; render();
  try { const r = await api("/api/songs/search", { q }); S.yt = { q, items: r.items }; }
  catch (e) { S.yt = { q, err: e.message || String(e), items: [] }; }
  S.keepScroll = true; render();
}
function ytState(it, L) {
  const lib = [...L.chosen, ...L.library];
  const inLib = lib.find((x) => ytId(x.src) === it.id);
  if (inLib && L.chosen.some((c) => c.id === inLib.id)) return { st: "used" };
  if (inLib) return { st: "have", sid: inLib.id };
  const a = S.st.aux;
  if (S.ytPending && S.ytPending[it.id] && a && !a.done) return { st: "busy" };
  return { st: "new" };
}
async function ytAdd(it) {
  const L = data("songs");
  const s0 = ytState(it, L);
  if (s0.st === "used") return;
  if (s0.st === "have") return setChosen([...L.chosen.map((c) => ({ id: c.id, start: c.start })), { id: s0.sid, start: 0 }]);
  try {
    await api("/api/songs/youtube", { url: it.url });
    S.ytPending = Object.assign(S.ytPending || {}, { [it.id]: 1 });
    toast(`'${it.title.slice(0, 18)}' 받는 중이에요. 다 받으면 영상 노래에 들어가요`);
    await refresh(); S.keepScroll = true; render(); poll();
  } catch (e) { fail(e); }
}
function ytBtn(it, L, big) {
  const s0 = ytState(it, L);
  const cls = "btn " + (big ? "pri big" : "sm ") + (s0.st === "used" ? " ok" : s0.st === "busy" ? " gray" : big ? "" : " soft");
  const label = s0.st === "used" ? "넣었어요" : s0.st === "busy" ? "받는 중…" : s0.st === "have" ? "+ 넣기" : "+ 받아서 넣기";
  return h("button", { class: cls, disabled: s0.st === "used" || s0.st === "busy", onclick: (e) => { e.stopPropagation(); ytAdd(it).then(() => { if (big) closeSheet(); }); } }, label);
}
function ytPreview(it) {
  const L = data("songs");
  openSheet("미리 듣기", h("div", {},
    h("div", { class: "ytplayer" }, h("iframe", { src: `https://www.youtube-nocookie.com/embed/${it.id}?autoplay=1&playsinline=1&rel=0&modestbranding=1`,
      allow: "autoplay; encrypted-media; picture-in-picture", allowfullscreen: true, referrerpolicy: "strict-origin-when-cross-origin", title: it.title })),
    h("b", { class: "yt-t" }, it.title),
    h("div", { class: "small muted", style: { margin: "4px 0 14px" } }, [it.channel, it.dur ? fmt(it.dur) : "", fmtViews(it.views)].filter(Boolean).join(" · ")),
    it.dur > 600 ? h("div", { class: "warnbox", style: { marginBottom: "12px" } }, "10분이 넘는 영상이에요. 여러 곡을 모은 영상이면 한 곡만 들어가지 않아요. 넣은 뒤 노래를 눌러 시작 위치를 고를 수 있어요.") : null,
    h("div", { style: { display: "grid" } }, ytBtn(it, L, true)),
    h("p", { class: "hint", style: { textAlign: "center" } }, "재생이 안 되면 ", h("a", { href: it.url, target: "_blank", rel: "noopener" }, "유튜브에서 보기"))));
}
/* 추천 동요: 활동 이름·계절에 맞는 노래 (내부 자료) */
const ROLE_CLS = { "시작": "up", "활동": "mid", "계절": "mid", "마무리": "calm" };
function recSong(x, L, showRole) {
  const inSong = x.sid ? L.chosen.some((c) => c.id === x.sid) : L.chosen.some((c) => c.title.replace(/\s/g, "").includes(x.title.replace(/\s/g, "")));
  const addMine = () => { if (!inSong) setChosen([...L.chosen.map((c) => ({ id: c.id, start: c.start })), { id: x.sid, start: 0 }]); };
  if (x.sid) return h("div", { class: "rec mine", onclick: addMine },
    showRole && x.role ? h("span", { class: "rrole " + (ROLE_CLS[x.role] || "") }, x.role) : null,
    h("div", { class: "grow" },
      h("div", { class: "rt" }, h("b", {}, x.title), h("span", { class: "badge mine" }, "내 노래"), x.mood ? h("span", { class: "badge " + moodCls(x.mood) }, x.mood) : null),
      h("small", {}, (x.why && x.why[0]) || x.feel)),
    inSong ? h("span", { class: "badge ok" }, "넣음") : h("button", { class: "btn xs soft", onclick: (e) => { e.stopPropagation(); addMine(); } }, "+ 넣기"));
  return h("div", { class: "rec", onclick: () => recFind(x) },
    showRole && x.role ? h("span", { class: "rrole " + (ROLE_CLS[x.role] || "") }, x.role) : null,
    h("div", { class: "grow" },
      h("div", { class: "rt" }, h("b", {}, x.title), h("span", { class: "badge " + moodCls(x.mood) }, x.mood), x.age ? h("span", { class: "badge age" }, x.age) : null, inSong ? h("span", { class: "badge ok" }, "넣음") : x.have ? h("span", { class: "badge" }, "보관함") : null),
      h("small", {}, x.feel)),
    h("button", { class: "btn xs soft", onclick: (e) => { e.stopPropagation(); recFind(x); } }, svg(ICON.search), "찾기"));
}
function recFind(x) {
  const q = typeof x === "string" ? x : x.q;
  const inp = $("#ytQ"); if (inp) inp.value = q;
  ytSearch(q).then(() => { const c = $("#ytCard"); if (c) c.scrollIntoView({ behavior: "smooth", block: "start" }); });
  const c = $("#ytCard"); if (c) c.scrollIntoView({ behavior: "smooth", block: "start" });
}
function recommendCard(R, L) {
  if (!R.flow.length && !R.by_group.length) return null;
  const open = S.recOpen || "flow";
  const tabs = [["flow", "영상 흐름 추천"], ["group", `활동별${R.by_group.length ? " " + R.by_group.length : ""}`], ["season", `${R.season_name || "계절"} 노래`]];
  let body;
  if (open === "flow") body = h("div", {}, h("p", { class: "hint", style: { margin: "0 0 8px" } }, "시작은 신나게 → 활동에 맞는 노래 → 끝은 잔잔하게. 눌러서 찾아 들어보세요." + (R.learned ? "" : " 영상을 만들면 넣은 노래를 기억해서 다음에 먼저 추천해요.")),
    R.flow.map((x) => recSong(x, L, true)));
  else if (open === "group") body = R.by_group.length ? h("div", {}, R.by_group.map((g) => h("div", { class: "recg" },
      h("div", { class: "rgh" }, h("b", {}, g.group), h("small", {}, `사진 ${g.count}장`)),
      g.songs.map((x) => recSong(x, L, false)),
      g.search ? h("button", { class: "chip", style: { marginTop: "6px" }, onclick: () => recFind(g.search) }, svg(ICON.search), `'${g.search}' 찾아보기`) : null)))
    : h("p", { class: "hint" }, R.named ? "이름 붙인 활동에 딱 맞는 노래가 아직 없어요. 계절 노래를 보세요" : "사진 탭에서 활동에 이름을 붙이면 활동마다 어울리는 노래를 골라줘요");
  else body = h("div", {}, R.season.map((x) => recSong(x, L, false)));
  return h("div", { class: "card", id: "recCard" },
    h("div", { class: "card-h" }, h("h3", {}, "어울리는 동요 추천"), h("span", { class: "small muted" }, `동요 ${R.total || ""}곡` + (R.learned ? ` · 내 노래 ${R.learned}곡` : "") + (R.named < R.groups ? ` · 활동 이름 ${R.named}/${R.groups}` : ""))),
    h("div", { class: "agerow" }, h("span", { class: "small muted" }, "우리 반"),
      h("div", { class: "chips scroll" }, [["", "전체"], ["1", "0~1세"], ["2", "2세"], ["3", "3세"], ["4", "4세"], ["5", "5세"]].map(([v, l]) =>
        h("button", { class: "chip" + (String(S.st.style.class_age ?? "") === v ? " on" : ""), onclick: () => {
          S.st.style.class_age = v; api("/api/style", { class_age: v }).then(() => { stale("recommend"); S.keepScroll = true; render(); }).catch(fail); } }, l)))),
    h("div", { class: "seg", style: { margin: "10px 0 12px" } }, tabs.map(([k, l]) => h("button", { class: open === k ? "on" : "", onclick: () => { S.recOpen = k; S.keepScroll = true; render(); } }, l))),
    body);
}
function ytSearchCard(L, P) {
  const y = S.yt || {};
  const q = h("input", { class: "input", id: "ytQ", type: "search", placeholder: "노래 이름으로 찾기 (예: 눈사람 동요)", enterkeyhint: "search", autocomplete: "off", value: y.q || "",
    onkeydown: (e) => { if (e.key === "Enter") { e.preventDefault(); q.blur(); ytSearch(q.value); } } });
  const season = P && !P.empty && P.season ? P.season : ((data("recommend") || {}).season_name || "");
  const sugg = [...new Set([season ? `${season} 동요` : "계절 동요", season === "겨울" ? "크리스마스 동요" : null, "신나는 동요", "율동 동요", "잔잔한 동요", "생일 축하 노래"].filter(Boolean))];
  let body;
  if (y.loading && !(y.items || []).length) body = h("div", { class: "ytres" }, [0, 1, 2].map(() => h("div", { class: "yti skel" }, h("div", { class: "yth" }), h("div", { class: "ytm" }, h("i"), h("i")))));
  else if (y.err) body = h("div", { class: "warnbox" }, y.err);
  else if (y.q && !(y.items || []).length) body = h("p", { class: "hint" }, "찾은 노래가 없어요. 다른 말로 찾아보세요");
  else if ((y.items || []).length) body = h("div", { class: "ytres" + (y.loading ? " dim" : "") }, y.items.map((it) =>
    h("div", { class: "yti", onclick: () => ytPreview(it) },
      h("div", { class: "yth" }, h("img", { src: it.thumb, loading: "lazy", decoding: "async", alt: "", referrerpolicy: "no-referrer" }),
        it.dur ? h("span", { class: "d" }, fmt(it.dur)) : null, h("span", { class: "pl" }, svg(ICON.play))),
      h("div", { class: "ytm" }, h("b", {}, it.title),
        h("small", {}, [it.channel, fmtViews(it.views)].filter(Boolean).join(" · ")),
        it.dur > 600 ? h("span", { class: "badge warn", style: { alignSelf: "flex-start" } }, "긴 영상 · 여러 곡 모음일 수 있어요") : null,
        h("div", { class: "yta" }, ytBtn(it, L, false))))));
  return h("div", { class: "card", id: "ytCard" },
    h("div", { class: "card-h" }, h("h3", {}, "유튜브에서 찾기"), h("span", { class: "small muted" }, "눌러서 미리 듣기")),
    h("div", { class: "row" }, q, h("button", { class: "btn pri", onclick: () => ytSearch(q.value) }, svg(ICON.search), "찾기")),
    h("div", { class: "chips scroll", style: { marginTop: "10px" } }, sugg.map((t) => h("button", { class: "chip" + (y.q === t ? " on" : ""), onclick: () => { q.value = t; ytSearch(t); } }, t))),
    body ? h("div", { style: { marginTop: "12px" } }, body) : null);
}
function setChosen(list, msg) {
  const L = data("songs");
  const before = L.chosen.map((c) => ({ id: c.id, start: c.start }));
  const byId = Object.fromEntries([...L.chosen, ...L.library].map((x) => [x.id, x]));
  L.chosen = list.map((c) => Object.assign({}, byId[c.id], { start: c.start }));
  L.library.forEach((x) => { x.used = list.some((c) => c.id === x.id); });
  S.keepScroll = true; render();
  api("/api/songs/set", { chosen: list }).then((r) => { D.songs.data = r; stale("plan"); load("plan").then(() => { if (S.tab === "music") rerender(); }); refresh(); }).catch((e) => { fail(e); stale("songs"); });
  if (msg) toast(msg, { undo: () => setChosen(before) });
}
function moveSong(i, d) {
  const L = data("songs");
  const c = L.chosen.map((s) => ({ id: s.id, start: s.start }));
  if (d === 0) { const t = L.chosen[i].title; c.splice(i, 1); setChosen(c, `'${t}'을(를) 뺐어요`); }
  else { [c[i], c[i + d]] = [c[i + d], c[i]]; setChosen(c); }
}
function suggestOrder(P) {
  const L = data("songs");
  const en = Object.fromEntries(P.tracks.map((t) => [t.id, t.energy == null ? 0.5 : t.energy]));
  const arr = L.chosen.map((s) => ({ id: s.id, start: s.start, e: en[s.id] == null ? 0.5 : en[s.id] }));
  const by = arr.slice().sort((a, b) => a.e - b.e);
  const last = by.shift();                 // 가장 잔잔한 곡 → 마지막 (마무리)
  const first = by.splice(Math.floor(by.length / 2), 1)[0];   // 중간 정도 → 처음
  const mid = by.sort((a, b) => b.e - a.e);  // 신나는 곡 → 가운데
  const order = [first, ...mid, last].filter(Boolean).map(({ id, start }) => ({ id, start }));
  if (order.every((o, i) => o.id === L.chosen[i].id)) { toast("지금 순서가 이미 잘 맞아요"); return; }
  setChosen(order, "처음은 보통, 가운데는 신나게, 마지막은 잔잔하게 바꿨어요");
}
function songSheet(s, idx) {
  const au = h("audio", { src: media(s.url), controls: true, preload: "metadata" });
  const lab = h("b", {}, fmt(s.start || 0));
  const rng = h("input", { type: "range", min: 0, max: Math.max(0, Math.floor(s.dur - 15)), step: 0.5, value: s.start || 0, oninput: () => { lab.textContent = fmt(+rng.value); } });
  const title = h("input", { class: "input", value: s.title });
  const save = async () => {
    try {
      if (title.value.trim() && title.value.trim() !== s.title) await api("/api/songs/edit", { op: "rename", id: s.id, title: title.value.trim() });
      if (idx >= 0) { const c = data("songs").chosen.map((x) => ({ id: x.id, start: x.start })); c[idx].start = +rng.value; closeSheet(); setChosen(c); }
      else { stale("songs"); closeSheet(); render(); }
      toast("저장했어요");
    } catch (e) { fail(e); }
  };
  openSheet(s.title, h("div", { class: "col" },
    h("div", { class: "player" }, au,
      idx >= 0 ? h("div", { style: { marginTop: "12px" } }, h("div", { class: "row" }, h("span", { class: "grow small muted" }, "시작 지점 (전주가 길면 뒤로 옮기세요)"), lab), rng,
        h("div", { class: "row wrap", style: { marginTop: "6px" } },
          h("button", { class: "btn sm", onclick: () => { au.currentTime = +rng.value; au.play(); } }, "▶ 시작 지점부터 듣기"),
          h("button", { class: "btn sm", onclick: () => { rng.value = Math.min(+rng.max, Math.round(au.currentTime * 2) / 2); lab.textContent = fmt(+rng.value); } }, "지금 위치를 시작으로"))) : null),
    h("div", { class: "field" }, h("label", {}, "노래 이름"), title),
    h("button", { class: "btn pri big", onclick: save }, "저장"),
    h("button", { class: "btn danger", onclick: () => confirmSheet("노래 지우기", "보관함에서 이 노래를 지울까요?", "지우기", async () => { try { D.songs.data = await api("/api/songs/edit", { op: "remove", id: s.id }); stale("plan"); render(); } catch (e) { fail(e); } }, true) }, "보관함에서 지우기")));
}

/* ------------------------------------------------------------ 5. 완성 */
const SW = {
  story: '<div class="sw2" style="background:linear-gradient(#fde8d8,#f8d9c4)"><i style="left:16%;top:14%;width:68%;height:58%;background:#9ec3a8;border:3px solid #fff;border-radius:6px"></i><i style="left:24%;top:66%;width:56%;height:18%;background:#fff;border:2px solid #f4a5b8;border-radius:99px"></i><i style="left:18%;top:68%;width:12%;height:13%;background:#f06292;border-radius:50%"></i></div>',
  kids: '<div class="sw2" style="background:linear-gradient(#dcefff,#f6fbff)"><i style="left:22%;top:6%;width:56%;height:22%;background:#fff;border-radius:99px;border:2px solid #9cc8f0"></i><i style="left:18%;top:34%;width:30%;height:56%;background:#f3b28c;border:2px solid #fff;border-radius:6px"></i><i style="left:52%;top:34%;width:30%;height:26%;background:#a9cbe8;border:2px solid #fff;border-radius:6px"></i><i style="left:52%;top:64%;width:30%;height:26%;background:#b9dca4;border:2px solid #fff;border-radius:6px"></i><i style="left:4%;top:70%;width:14%;height:24%;background:#ffd24a;border-radius:50%"></i></div>',
  warm: '<div class="sw2" style="background:#f7efe2"><i style="left:14%;top:14%;width:34%;height:34%;background:#d9a98a;border:2px solid #fff"></i><i style="left:52%;top:14%;width:34%;height:34%;background:#c9b18a;border:2px solid #fff"></i><i style="left:14%;top:52%;width:34%;height:34%;background:#a9b98a;border:2px solid #fff"></i><i style="left:52%;top:52%;width:34%;height:34%;background:#e7b99a;border:2px solid #fff"></i></div>',
  clean: '<div class="sw2" style="background:linear-gradient(135deg,#6a7d8c,#2a3138)"><i style="left:16%;top:16%;width:30%;height:30%;background:#9db"></i><i style="left:54%;top:16%;width:30%;height:30%;background:#bcd"></i><i style="left:16%;top:54%;width:30%;height:30%;background:#cba"></i><i style="left:54%;top:54%;width:30%;height:30%;background:#abc"></i></div>',
  diary: '<div class="sw2" style="background:repeating-linear-gradient(#fcfaf4 0 8px,#e6d9c8 8px 9px)"><i style="left:14%;top:12%;width:32%;height:36%;background:#9db8a8;border:3px solid #fff;transform:rotate(-4deg)"></i><i style="left:54%;top:14%;width:32%;height:36%;background:#d8b8a8;border:3px solid #fff;transform:rotate(3deg)"></i><i style="left:16%;top:54%;width:32%;height:36%;background:#b8c8d8;border:3px solid #fff;transform:rotate(2deg)"></i><i style="left:54%;top:52%;width:32%;height:36%;background:#e8d098;border:3px solid #fff;transform:rotate(-3deg)"></i></div>',
  film: '<div class="sw2" style="background:#111"><i style="left:0;top:0;width:100%;height:12%;background:#000"></i><i style="left:18%;top:20%;width:30%;height:28%;background:#7a6a55"></i><i style="left:52%;top:20%;width:30%;height:28%;background:#5a4a3a"></i><i style="left:18%;top:52%;width:30%;height:28%;background:#8a7055"></i><i style="left:52%;top:52%;width:30%;height:28%;background:#6a5a45"></i></div>',
};
const realAsp = (a) => (a === "auto" ? ((data("plan") || {}).auto_aspect || "16:9") : a || "16:9");
const AR = (a) => realAsp(a).replace(":", "/");
const ASP_LABEL = { "16:9": "가로 16:9", "4:3": "가로 4:3", "1:1": "정사각형", "3:4": "세로 3:4", "9:16": "세로 9:16" };
const aspHint = (a) => (a === "auto" ? `사진 모양에 맞춰 골라요 → 지금은 ${ASP_LABEL[realAsp("auto")] || realAsp("auto")} (빈 곳이 가장 적어요)` : "사진은 자르지 않고, 남는 곳은 사진에 어울리는 색으로 채워요");
const pendStyle = {};
let styleT = 0;
async function flushStyle() {
  clearTimeout(styleT);
  const p = { ...pendStyle }; for (const k in pendStyle) delete pendStyle[k];
  if (!Object.keys(p).length) return;
  try { await api("/api/style", p); stale("plan"); if (Object.keys(p).some((k) => k !== "quality")) refreshPv(); } catch (e) { fail(e); refreshPv(); }
}
/** 꾸미기 값 바꾸기. typing: 글자를 쓰는 중이면 손이 멈춘 뒤에 한 번만 저장 */
function setStyle(k, v, typing) {
  S.st.style[k] = v; pendStyle[k] = v;
  const img = $("#pvImg"); if (img && k !== "quality") { pvN++; img.classList.add("ld"); $("#pvSpin").classList.remove("hidden"); }
  clearTimeout(styleT);
  if (typing) styleT = setTimeout(flushStyle, 350); else flushStyle();
}
async function viewMake(n) {
  const head = ph("make", "완성", "확인하고 만들어서 카톡으로 보내요");
  if (!data("meta") || !data("plan")) skeleton(n, head);
  let P, O, M;
  try { [P, O, M] = await need("plan", "outputs", "meta"); } catch (e) { return setView(n, head, errBox(e)); }
  const had = ["groups", "clusters", "songs"].every((k) => data(k));
  need("groups", "clusters", "songs").then(() => { if (!had && S.tab === "make" && S.makeSeg === "make") rerender(); }).catch(() => {});
  const seg = h("div", { class: "seg big", style: { marginBottom: "14px" } }, [["make", "만들기"], ["style", "꾸미기"]].map(([v, l]) =>
    h("button", { class: S.makeSeg === v ? "on" : "", onclick: () => { S.makeSeg = v; LS.set("mseg", v); render(); } }, l)));
  if (S.makeSeg === "style") return viewStyle(n, head, seg, P, M);
  const st = S.st.style;
  const j = S.st.job;
  const running = j && !j.done && (j.kind === "render" || j.kind === "preview" || j.kind === "kidvideo");
  const nodes = [head, seg, checklist(P)];
  nodes.push(h("div", { class: "card" },
    h("div", { class: "row" }, h("div", { class: "grow" }, h("div", { class: "muted small" }, "완성 영상 길이"), h("div", { class: "bigtime", style: { fontSize: "36px" } }, P && !P.empty ? fmt(P.total) : "-")),
      P && !P.empty ? h("div", { class: "small muted", style: { textAlign: "right" } }, `화면 ${P.counts.slides}개`, h("br"), `노래 ${P.tracks.length}곡`) : null),
    h("div", { class: "seg", style: { marginTop: "12px" } }, [["kakao", "카톡용"], ["high", "고화질"], ["small", "작게 · 빠르게"]].map(([v, l]) =>
      h("button", { class: st.quality === v ? "on" : "", onclick: (e) => { [...e.target.parentNode.children].forEach((b) => b.classList.toggle("on", b === e.target)); setStyle("quality", v); $("#qhint").textContent = QH[v]; const eh = $("#etaHint"); if (eh) eh.textContent = etaText(P.total); } }, l))),
    h("p", { class: "hint", id: "qhint" }, QH[st.quality] || QH.kakao),
    !running && P && !P.empty ? h("p", { class: "hint", id: "etaHint", style: { marginTop: "2px" } }, etaText(P.total)) : null,
    running ? jobBox(j) : h("div", { class: "col", style: { marginTop: "12px" } },
      h("button", { class: "btn pri big", id: "makeBtn", disabled: !!(j && !j.done), onclick: () => make(false) }, svg(ICON.play), j && !j.done ? `${j.label} 끝나면 만들 수 있어요` : "영상 만들기"),
      h("button", { class: "btn big gray", disabled: !!(j && !j.done), onclick: () => make(true) }, "앞부분 미리보기 (30초)"))));
  if (O.outputs.length) nodes.push(h("div", { class: "sec-title" }, h("h2", {}, "만든 영상"), h("a", { href: "#", class: "small", onclick: (e) => { e.preventDefault(); helpSheet(); } }, "카톡으로 보내는 법")),
    h("div", { class: "card" }, O.outputs.map((o) => h("div", { class: "out" }, h("button", { class: "vi", style: { border: 0 }, "aria-label": "재생", onclick: () => play(o.url, o.name) }, svg(ICON.play)),
      h("div", { class: "nm" }, h("b", {}, o.name), h("small", {}, `${o.time} · ${o.mb}MB`)),
      h("a", { class: "btn sm soft", href: media(o.download), download: o.name }, "폰에 저장"),
      h("button", { class: "icon-btn", "aria-label": "지우기", onclick: () => confirmSheet("영상 지우기", `'${o.name}'을(를) 지울까요?`, "지우기", async () => { try { D.outputs.data = await api("/api/output/delete", { name: o.name }); render(); } catch (e) { fail(e); } }, true) }, svg(ICON.trash))))));
  if (!running && P && !P.empty) nodes.push(h("div", { class: "makebar", id: "makeBar" },
    h("div", { class: "grow" }, h("b", {}, fmt(P.total)), h("small", {}, sizeText(P.total, true))),
    h("button", { class: "btn pri", disabled: !!(j && !j.done), onclick: () => make(false) }, svg(ICON.play), "영상 만들기")));
  setView(n, ...nodes);
  const mb = $("#makeBtn"), bar = $("#makeBar");
  if (mb && bar && "IntersectionObserver" in window) {
    const io = new IntersectionObserver(([e]) => bar.classList.toggle("show", !e.isIntersecting && e.boundingClientRect.top > 0), { threshold: 0 });
    io.observe(mb);
  }
}
function checklist(P) {
  const G = data("groups"), C = data("clusters"), L = data("songs"), st = S.st.style;
  const need = [], opt = [], ok = [];
  const row = (state, title, sub, fn) => h("div", { class: "ck " + state, onclick: fn }, h("span", { class: "ci" }, state === "ok" ? "✓" : state === "need" ? "!" : state === "warn" ? "!" : "·"),
    h("div", { class: "ct" }, h("b", {}, title), sub ? h("small", {}, sub) : null), svg(ICON.chev));
  const add = (lvl, title, sub, fn) => (lvl === "need" ? need : lvl === "opt" ? opt : ok).push({ lvl, title, sub, fn });
  // 꼭 할 것: 반 이름 (제목·인사에 들어감)
  add(st.class_name ? "ok" : "need", st.class_name ? `반 이름 ${st.class_name}` : "반 이름 넣기", st.class_name ? null : "제목과 마무리 인사에 들어가요 · 눌러서 적기", classSheet);
  if (G) { const un = G.groups.filter((g) => !g.name).length; add(un ? "opt" : "ok", un ? `이름 없는 활동 ${un}개` : "활동 이름", un ? "없으면 장면 제목에 날짜가 나와요" : null, () => go("photos")); }
  if (C) {
    const miss = (C.roster || []).filter((r) => !C.kids[r]);
    const low = P && P.stats ? P.stats.filter((x) => x.low) : [];
    const nk = Object.keys(C.kids).length;
    add(!nk || miss.length ? "opt" : "ok", !nk ? "아이 이름 붙이기" : miss.length ? `명단에서 못 찾은 아이 ${miss.length}명` : `아이 ${nk}명`,
      !nk ? "붙이면 엔딩에 '우리 반 친구들'이 나와요" : miss.length ? miss.slice(0, 6).join(", ") : null, () => go("kids"));
    if (low.length) add("opt", `적게 나오는 아이 ${low.length}명`, low.map((x) => x.name).slice(0, 6).join(", "), () => go("kids"));
  }
  if (L) {
    if (!L.chosen.length) add(L.library.length ? "ok" : "opt", L.library.length ? "노래는 자동으로 3곡" : "노래 받기", L.library.length ? null : "노래가 없으면 소리 없이 만들어져요", () => go("music"));
    else { const w = P && P.warnings.find((x) => x.includes("노래") || x.includes("짧아요")); add(w ? "opt" : "ok", `노래 ${L.chosen.length}곡`, w || null, () => go("music")); }
  }
  add("opt", "자막·인사 오타 확인", "꾸미기에서 오프닝·마무리 화면을 미리 봐요", () => { S.makeSeg = "style"; S.which = "message"; render(); });
  const sec = (t, list) => list.length ? [h("div", { class: "cksec" }, t), ...list.map((x) => row(x.lvl === "need" ? "need" : x.lvl === "opt" ? "warn" : "ok", x.title, x.sub, x.fn))] : [];
  return h("div", { class: "card", id: "checkl" }, h("div", { class: "card-h" }, h("h3", {}, "보내기 전 확인"), h("span", { class: "small muted" }, need.length ? `꼭 할 것 ${need.length}개` : "바로 만들 수 있어요")),
    ...sec("꼭 할 것", need), ...sec("하면 더 좋아요 · 안 해도 만들어져요", opt),
    ok.length ? h("div", { class: "okline" }, ok.map((x) => h("span", { class: "okchip", onclick: x.fn }, "✓ " + x.title))) : null);
}
const pickOn = (e) => { const b = e.currentTarget; [...b.parentNode.children].forEach((x) => x.classList.toggle("on", x === b)); };
function viewStyle(n, head, seg, P, M) {
  const st = S.st.style;
  const more = !!S.styleMore;
  const tabs = h("div", { class: "seg" }, [["intro", "오프닝"], ["slide", "사진"], ["credits", "친구들"], ["message", "마무리"]].map(([k, l]) =>
    h("button", { class: S.which === k ? "on" : "", onclick: (e) => { S.which = k; [...e.target.parentNode.children].forEach((b) => b.classList.toggle("on", b === e.target)); refreshPv(); } }, l)));
  const pv = h("div", { class: "card sticky" }, tabs, h("div", { class: "pv", style: { marginTop: "10px", aspectRatio: AR(st.aspect) } }, h("img", { id: "pvImg", alt: "" }), h("div", { class: "spin hidden", id: "pvSpin" })),
    h("p", { class: "hint" }, "바꾸면 바로 여기에 보여요"));
  const txt = (k, ph_) => { const i = h("input", { class: "input", value: st[k] || "", placeholder: ph_, oninput: (e) => setStyle(k, e.target.value, true), onfocus: (e) => (S.focus = e.target) }); i.dataset.k = k; return i; };
  const end = h("textarea", { class: "textarea", rows: 4, oninput: (e) => setStyle("ending", e.target.value, true), onfocus: (e) => { S.focus = e.target; if (S.which !== "message") { S.which = "message"; refreshPv(); } } }); end.value = st.ending || ""; end.dataset.k = "ending";
  const vars = h("div", { class: "vars" }, ["{반}", "{계절}", "{기간}"].map((v) => h("button", { onclick: () => insertVar(v) }, v)));
  const tog = (k, l, s, dflt = true) => h("label", { class: "sw" }, h("div", { class: "l" }, l, s ? h("small", {}, s) : null), h("span", { class: "tg" }, h("input", { type: "checkbox", checked: dflt ? st[k] !== false : !!st[k], onchange: (e) => setStyle(k, e.target.checked) }), h("span")));
  const coverIt = st.cover ? findItem(st.cover) : null;
  const right = h("div", {},
    h("div", { class: "card" }, h("h3", {}, "테마"), h("div", { class: "themes", style: { marginTop: "10px" } }, M.themes.map((t) =>
      h("button", { class: "theme" + (st.theme === t.id ? " on" : ""), onclick: (e) => { document.querySelectorAll(".theme").forEach((b) => b.classList.toggle("on", b === e.currentTarget)); setStyle("theme", t.id); } }, h("div", { html: SW[t.id] }), h("b", {}, t.label), h("small", {}, t.desc)))),
      h("div", { class: "field", style: { margin: "14px 0 0" } }, h("label", {}, "화면"), h("div", { class: "seg aspect" }, [["auto", "자동 맞춤"], ["16:9", "가로"], ["1:1", "정사각형"], ["9:16", "세로"]].map(([v, l]) =>
        h("button", { class: st.aspect === v ? "on" : "", onclick: (e) => { [...e.target.parentNode.children].forEach((b) => b.classList.toggle("on", b === e.target)); $(".pv").style.aspectRatio = AR(v); setStyle("aspect", v); stale("plan"); const hn = $("#aspHint"); if (hn) hn.textContent = aspHint(v); } }, l))),
        h("p", { class: "hint", id: "aspHint" }, aspHint(st.aspect)))),
    h("div", { class: "card" }, h("h3", { style: { marginBottom: "12px" } }, "오프닝"),
      h("div", { class: "coverpick" }, h("div", { class: "cv", style: coverIt ? { backgroundImage: `url("${media(coverIt.thumb)}")` } : null }, coverIt ? null : "사진 모음"),
        h("div", { class: "grow" }, h("b", { style: { fontSize: "14px" } }, coverIt ? "대표 사진 한 장" : "여러 사진이 흐르는 화면"), h("div", { class: "small muted" }, "반 단체 사진을 고르면 크게 나와요")),
        h("button", { class: "btn sm gray", onclick: coverSheet }, "고르기")),
      h("div", { class: "field", style: { margin: "14px 0 0" } }, h("label", {}, "제목"), txt("title", "{반} {계절} 이야기")),
      h("div", { class: "field", style: { margin: "10px 0 0" } }, h("label", {}, "부제"), txt("subtitle", "{기간}"))),
    h("div", { class: "card" }, h("h3", { style: { marginBottom: "12px" } }, "글자"),
      h("div", { class: "field" }, h("label", {}, "반 이름"), txt("class_name", "예: 햇살반")),
      h("div", { class: "field", style: { marginBottom: "4px" } }, h("label", {}, "마무리 인사"), end), vars,
      h("p", { class: "hint" }, `{반} ${st.class_name || "햇살반"} · {계절} ${P && P.season ? P.season : "가을"} (사진 날짜로 자동) · {기간} ${P && P.period ? P.period : "2026. 9. ~ 11."}`)),
    h("button", { class: "card morebtn", onclick: () => { S.styleMore = !more; S.keepScroll = true; render(); } },
      h("div", { class: "grow" }, h("b", {}, more ? "세부 설정 접기" : "세부 설정"), h("small", {}, "이름표 모양·활동 그림·화면 움직임·자막·글꼴 — 기본값 그대로도 충분해요")), h("span", { class: "chev" + (more ? " up" : "") }, "›")),
    !more ? null : ["kids", "story"].includes(st.theme) ? h("div", { class: "card", id: "lookCard" }, h("h3", { style: { marginBottom: "10px" } }, "제목 이름표·활동 그림"),
      h("div", { class: "field" }, h("label", {}, "제목 모양"),
        h("div", { class: "chips scroll lchips" },
          h("button", { class: "lchip txt" + ((st.label_shape || "auto") === "auto" ? " on" : ""), onclick: (e) => { pickOn(e); setStyle("label_shape", "auto"); stale("plan", "groups"); } }, "활동마다 섞기"),
          SHAPES.map(([v, l]) => h("button", { class: "lchip" + (st.label_shape === v ? " on" : ""), title: l, onclick: (e) => { pickOn(e); setStyle("label_shape", v); stale("plan", "groups"); } },
            h("img", { src: labUrl(v, seasonKey(P && P.slides && P.slides[0] && P.slides[0].items && P.slides[0].items[0] ? P.slides[0].items[0].date : ""), "우리 반"), alt: l, loading: "lazy" }))))),
      h("div", { class: "field" }, h("label", {}, "이름표 색"),
        h("div", { class: "chips" }, LCOLORS.map(([v, l, c]) => h("button", { class: "chip cdot" + ((st.label_color || "") === v ? " on" : ""), onclick: (e) => { pickOn(e); setStyle("label_color", v); stale("plan"); } },
          h("i", { style: { background: c } }), l)))),
      tog("act_pics", "활동 그림 넣기", "활동 이름에 맞는 귀여운 그림 (고구마 캐기 → 고구마). 활동마다 바꾸기: 구성 탭에서 카드 누르기"),
      h("p", { class: "hint" }, "활동마다 따로 고르려면 '구성' 탭에서 활동 카드를 눌러요")) : null,
    !more ? null : h("div", { class: "card" },
      tog("motion", "화면 살짝 움직이기", "끄면 사진이 딱 멈춰 있어요 (더 선명해요)", false),
      tog("chapters", "활동 이름 보여주기", "활동이 바뀔 때 왼쪽 위에 '가을 소풍 · 10월 7일'"),
      tog("months", "달 표지 넣기", "달이 바뀌는 곳에 '10월' 화면 (약 3초)"),
      tog("captions_on", "사진 자막 보여주기", "'구성' 탭에서 쓴 자막"),
      tog("credits", "우리 반 친구들 크레딧", "엔딩에 아이 얼굴과 이름 (아이 탭에서 이름 붙이기)"),
      h("label", { class: "sw" }, h("div", { class: "l" }, "아이별 그때 · 지금", h("small", {}, "아이마다 처음 무렵과 마지막 무렵 얼굴. 기간이 4달을 넘으면 저절로 들어가요")),
        h("span", { class: "tg" }, h("input", { type: "checkbox", checked: !!(P && P.kid_tn && P.kid_tn.on), onchange: (e) => setStyle("kid_tn", e.target.checked) }), h("span"))),
      tog("beat_sync", "노래 박자에 맞춰 넘기기"),
      tog("enhance", "사진 색 살짝 보정"),
      tog("videos", "동영상도 넣기", "짧게 (최대 5초쯤)"),
      tog("clip_sound", "동영상 원래 소리 살리기", "아이들 목소리·웃음이 들려요. 그동안 노래는 자동으로 작아져요")),
    !more ? null : h("div", { class: "card" }, h("h3", { style: { marginBottom: "10px" } }, "글꼴"),
      h("div", { class: "field" }, h("label", {}, "제목"), fontSel(M, "title_font")), h("div", { class: "field", style: { marginBottom: 0 } }, h("label", {}, "자막"), fontSel(M, "body_font"))),
    h("button", { class: "btn pri block", style: { width: "100%", marginTop: "6px" }, onclick: () => { S.makeSeg = "make"; LS.set("mseg", "make"); window.scrollTo(0, 0); render(); } }, "다 꾸몄어요 → 영상 만들기"));
  if (setView(n, head, seg, h("div", { class: "wide2" }, pv, right))) refreshPv();
}
function coverSheet() {
  const P = data("plan");
  const cands = [];
  const seen = new Set();
  if (P && !P.empty) P.slides.forEach((s) => s.items.forEach((it) => { if (it.kind === "photo" && !seen.has(it.path) && (it.w || 0) >= (it.h || 1)) { seen.add(it.path); cands.push(it); } }));
  const cur = S.st.style.cover;
  const pick = async (path) => { try { await api("/api/style", { cover: path }); S.st.style.cover = path; stale("plan"); S.which = "intro"; closeSheet(); rerender(); toast(path ? "오프닝 대표 사진을 정했어요" : "여러 사진이 흐르는 오프닝으로 바꿨어요"); } catch (e) { fail(e); } };
  openSheet("오프닝 대표 사진", h("div", {},
    h("button", { class: "btn gray", style: { width: "100%", marginBottom: "12px" }, onclick: () => pick("") }, cur ? "대표 사진 없이 (여러 사진이 흐르게)" : "✓ 대표 사진 없이 (여러 사진이 흐르게)"),
    h("p", { class: "small muted", style: { margin: "0 0 10px" } }, "가로 사진만 보여요. 반 단체 사진이나 가장 좋아하는 사진을 골라주세요."),
    h("div", { class: "pgrid" }, cands.map((it) => h("div", { class: "p" + (it.path === cur ? " sel" : ""), onclick: () => pick(it.path) },
      h("img", { src: media(it.thumb), loading: "lazy", alt: "" }), it.path === cur ? h("span", { class: "check" }, "✓") : null)))));
}
const QH = { kakao: "1080p · 300MB 이하로 만들어요. 카톡에서 '파일'로 보내면 화질이 그대로 가요.", high: "1080p 최고 화질 · 용량이 커서 카톡 파일 전송(300MB)을 넘을 수 있어요.", small: "720p · 빨리 만들어지고 용량이 작아요." };
const MBPS0 = { kakao: 0.16, high: 0.26, small: 0.07 };   // 처음엔 이만큼으로 어림 (영상 1초당 MB)
function sizeText(total, short) {
  const q = S.st.style.quality || "kakao";
  const r = (S.st.sizes || {})[q] || MBPS0[q] || 0.16;
  const mb = r * total, lo = Math.max(1, Math.round(mb * 0.8)), hi = Math.round(mb * 1.25);
  const s = `예상 용량 ${lo}~${hi}MB`;
  if (short) return s;
  return s + (hi > 290 ? " · 카톡 파일(300MB)을 넘을 수 있어요" : hi < 120 ? " · 부모님이 데이터로 받기에도 가벼워요" : "");
}
function etaText(total) {
  const sp = (S.st.speed || {})[S.st.style.quality || "kakao"];
  return (sp ? `이 PC에서 약 ${fmtL(Math.max(30, sp * total))} 걸려요. ` : "처음 만들 때는 PC 성능에 따라 몇 분 걸려요. ") + sizeText(total) + ". 그동안 폰은 꺼도 돼요.";
}
function fontSel(M, k) {
  const st = S.st.style;
  return h("select", { class: "select", onchange: (e) => setStyle(k, e.target.value) }, h("option", { value: "", selected: !st[k] }, "테마 기본"),
    M.fonts.map((f) => h("option", { value: f.value, selected: st[k] === f.value }, f.label)));
}
function insertVar(v) {
  const el = S.focus; if (!el || !document.body.contains(el)) return toast("먼저 글자 칸을 눌러주세요");
  const a = el.selectionStart ?? el.value.length, b = el.selectionEnd ?? el.value.length;
  el.value = el.value.slice(0, a) + v + el.value.slice(b); el.focus(); el.setSelectionRange(a + v.length, a + v.length); setStyle(el.dataset.k, el.value);
}
let pvN = 0;
function refreshPv() {
  const img = $("#pvImg"); if (!img) return;
  const k = ++pvN; $("#pvSpin").classList.remove("hidden"); img.classList.add("ld");
  if (Object.keys(pendStyle).length) return;       // 저장이 끝나면 그때 다시 불림
  const url = media(`/api/still?w=${S.which}&px=${IS_PC() ? 1100 : 760}&n=${S.rev}-${k}`);
  const t = new Image();
  t.onload = () => { if (k !== pvN) return; img.src = url; img.classList.remove("ld"); $("#pvSpin").classList.add("hidden"); };
  t.onerror = () => { if (k !== pvN) return; img.classList.remove("ld"); $("#pvSpin").classList.add("hidden"); };
  t.src = url;
}
function jobBox(j) {
  const pct = jobPct(j);
  return h("div", { class: "upcard", id: "jobbox", style: { marginTop: "12px" } }, h("div", { class: "row" }, h("b", { class: "grow" }, `${j.label} ${pct}%`),
    h("button", { class: "btn sm", onclick: () => api("/api/cancel", { slot: "main" }) }, "중지")), h("div", { class: "bar-p" }, h("i", { style: { width: pct + "%" } })),
    h("div", { class: "small muted" }, j.eta != null ? `약 ${fmtL(j.eta)} 남음 · 폰 화면을 꺼도 PC에서 계속 만들어요` : "준비 중…"));
}
async function make(preview, from) {
  try {
    const rr = await api("/api/render", from !== undefined ? { preview: true, from } : { preview });
    if (rr && rr.auto_songs) { stale("songs", "plan"); toast(`노래를 안 골라서 받아둔 노래 ${rr.auto_songs}곡을 알아서 넣었어요 (노래 탭에서 바꿀 수 있어요)`, { ms: 5000 }); }
    else toast(from !== undefined ? "이 화면부터 20초 미리보기를 만들어요" : preview ? "앞부분 미리보기를 만들어요" : "영상을 만들기 시작했어요");
    await refresh(); if (S.tab === "make") render(); poll();
  } catch (e) { fail(e); }
}
function play(url, title) {
  openSheet(title, h("div", { class: "col" }, h("video", { src: media(url) + "&r=" + Date.now(), controls: true, autoplay: true, playsinline: true })));
}

/* ------------------------------------------------------------ 작업 상태 따라가기 */
let pollT, polling = false, pollAgain = false;
const seen = { main: null, aux: null };
async function poll() {
  clearTimeout(pollT);
  if (polling) { pollAgain = true; return; }
  polling = true;
  let wait = 3000;
  try { wait = await pollOnce(); } catch (e) { wait = 3000; }
  polling = false;
  if (pollAgain) { pollAgain = false; return poll(); }
  pollT = setTimeout(poll, wait);
}
async function pollOnce() {
  let r;
  try { r = await api("/api/ping", {}); } catch (e) { return 3000; }
  if (!S.st) return 3000;
  S.st.job = r.job; S.st.aux = r.aux;
  const run = (j) => j && !j.done;
  if (r.rev !== S.rev) { S.rev = r.rev; refresh().then(() => { if (!run(r.job) || r.job.kind !== "analyze") refreshView(); }); }
  paintChrome();
  if (run(r.job)) {
    const j = r.job;
    if (S.tab === "photos" && (j.kind === "analyze" || j.kind === "import") && !S.up) { const c = $("#ancard"); if (c) c.replaceWith(analyzeCard(j)); else if (!editing()) render(); }
    if (S.tab === "make" && S.makeSeg === "make" && (j.kind === "render" || j.kind === "preview" || j.kind === "kidvideo")) { const b = $("#jobbox"); if (b) b.replaceWith(jobBox(j)); else if (!editing()) render(); }
  }
  if (run(r.aux) && S.tab === "music") { const c = $("#auxcard"); if (c) c.querySelector(".bar-p i").style.width = jobPct(r.aux) + "%"; else if (!editing()) render(); }
  for (const slot of ["main", "aux"]) {
    const j = slot === "main" ? r.job : r.aux;
    if (run(j)) seen[slot] = j.kind;
    else if (seen[slot] && j && j.done) {
      const kind = seen[slot]; seen[slot] = null;
      if (j.error) fail(new Error(j.error));
      else if (j.stopped) toast("중지했어요");
      else if (kind === "analyze") { const an = (j.result || {}).auto_names || []; toast(an.length ? `분석이 끝났어요. 지난번 얼굴로 아이 ${an.length}명 이름을 채웠어요` : S.st && LS.get("pstep:" + S.st.folder, "") === "up" ? "분석이 끝났어요. 다 올렸으면 '활동별 사진 확인하기'를 눌러요" : "분석이 끝났어요. 활동 이름을 붙여보세요", { ms: 4000 }); staleAll(); prefetch(); }
      else if (kind === "ai_names") { toast(j.error ? easyErr(j.error) : "AI 추천 이름을 찾았어요. 활동을 눌러 보세요", { ms: 4000 }); stale("groups", "plan"); }
      else if (kind === "import") { const x = j.result || {}; toast(x.got ? `${x.got}장 가져왔어요` + (x.outside ? ` · 기간 밖 ${x.outside}장은 두고 왔어요` : "") + (x.old ? ` · 이미 가져온 ${x.old}장 건너뜀` : "") : x.old ? "새로 가져올 사진이 없어요 (이미 다 가져왔어요)" : x.total ? `기간에 맞는 사진이 없어요 (${x.total}장 확인)` : "이 폴더에 사진이 없어요", { ms: 5000 }); staleAll(); }
      else if (kind === "export") { const x = j.result || {}; toast(x.files ? `${x.by === "kid" ? "아이별" : "활동별"} 폴더 ${x.folders}개에 ${x.files}장 담았어요` + (x.same ? ` · 이미 있는 ${x.same}장은 건너뜀` : "") : "이미 다 내보낸 사진이에요", { ms: 4500 }); }
      else if (kind === "kidvideo") { const x = j.result || {}; toast(`아이별 영상 ${(x.videos || []).length}개 완성! 완성 탭에서 받아요`, { ms: 5000 }); stale("outputs"); }
      else if (kind === "move") { toast(`프로젝트 ${(j.result || {}).moved || 0}개를 옮겼어요`); staleAll(); }
      else if (kind === "youtube") { toast(`'${(j.result || {}).title}' 받았어요`); stale("songs", "plan"); }
      else if (kind === "update") toast(`받기 기능 업데이트 완료 (${(j.result || {}).version || ""})`);
      else if (kind === "preview" && j.result) play(j.result.url, "미리보기");
      else if (kind === "render" && j.result) { doneBar(j.result); stale("outputs"); try { navigator.vibrate && navigator.vibrate([120, 80, 120]); } catch (e) {} }
      await refresh();
      if (!editing() || kind === "preview") render(); else S.dirty = true;
    }
  }
  const active = run(r.job) || run(r.aux) || S.up;
  return active ? 1000 : document.hidden ? 8000 : 2500;
}
document.addEventListener("visibilitychange", () => { if (!document.hidden) poll(); });
window.addEventListener("resize", debounce(() => paintChrome(), 300));

(async () => {
  if (!TOKEN) { needToken(); return; }
  await refresh();
  if (!S.st) { setNet(false); setTimeout(() => location.reload(), 4000); return; }
  if (!S.st.folder) render();
  else { render(); prefetch(); }
  poll();
})();
/* ------------------------------------------------------------ 튜토리얼 (게임처럼: 어둡게 + 여기만 밝게) */
const Tour = (() => {
  const navSel = () => (IS_PC() ? "#railNav" : "#tabs");
  // 단계: sel(밝게 할 곳) · t(제목) · d(설명) · tap(손가락 표시)
  const TOURS = {
    welcome: { when: () => true, steps: [
      { t: "반가워요!", d: "사진만 올리면 반 전체 영상을 만들어 줘요. 1분만 따라와 보세요." },
      { sel: ".classcard", t: "먼저 우리 반 적기", d: "반 이름과 아이들 이름은 한 번만 적으면 돼요. 다음 영상에도 저절로 들어가요." },
      { sel: navSel, t: "5단계만 하면 끝", d: "사진 → 아이 → 구성 → 노래 → 완성. 차례대로 하면 끝이에요." },
      { sel: "#projBtn", t: "영상마다 프로젝트 하나", d: "영상마다 하나씩 만들어요. 우리 반을 고치거나 새 학년으로 바꾸는 곳도 여기 있어요." },
      { sel: () => (IS_PC() ? "#railQr:not(.hidden)" : null), t: "폰으로도 똑같이", d: "같은 와이파이에서 QR을 찍으면 폰에서 이어서 해요." },
    ] },
    photos0: { need: ".filebtn", when: () => !document.querySelector(".group"), steps: [
      { sel: ".filebtn", tap: true, t: "1. 사진 올리기", d: "갤러리에서 사진을 한꺼번에 골라요. PC가 바로 정리해요." },
    ] },
    photosUp: { need: ".upnext", steps: [
      { sel: ".readycard", t: "사진이 준비됐어요", d: "더 올릴 사진이 있으면 계속 올려도 돼요. 이미 올린 사진은 건너뛰어요." },
      { sel: ".upnext", tap: true, t: "다 올렸으면 다음으로", d: "활동별로 묶은 사진을 보러 가요." },
    ] },
    photos: { need: ".group", steps: [
      { sel: ".group", tap: true, t: "활동별로 자동 정리", d: "비슷한 사진끼리 묶었어요. 눌러서 '허수아비'처럼 이름을 붙여주세요." },
      { sel: ".todo", t: "할 일", d: "비슷한 사진 중 잘 나온 한 장만 남기기, 기간 밖 사진 넣기 같은 걸 여기서 해요." },
      { sel: ".next", tap: true, t: "다 됐으면 다음 단계로", d: "이름은 나중에 붙여도 돼요." },
    ] },
    kids0: { need: ".rostercard", steps: [
      { sel: ".rostercard", t: "2. 반 명단 넣기", d: "이름을 붙여넣어 두면, 얼굴마다 이름을 눌러서 고를 수 있어요." },
      { sel: ".substeps", t: "세 걸음이면 끝", d: "명단 → 얼굴에 이름 → 골고루 확인 순서로 가요." },
    ] },
    kids: { need: ".fc3", steps: [
      { sel: ".fc3", tap: true, t: "얼굴을 눌러 이름 고르기", d: "같은 얼굴끼리 모았어요. 누르고 명단에서 이름을 고르면 다음 얼굴로 넘어가요." },
      { sel: ".metabar .btn", tap: true, t: "차례로 붙이기", d: "이름 없는 얼굴을 하나씩 차례로 보여줘요." },
    ] },
    story: { need: ".bigtime", steps: [
      { sel: () => document.querySelector(".bigtime") && document.querySelector(".bigtime").closest(".card"), t: "3. 영상 구성", d: "사진을 전부 넣어 순서를 짰어요. 길이는 사진 수에 맞춰요." },
      { sel: ".fbcard", t: "전체 흐름", d: "노래와 활동이 어디쯤인지 한눈에 봐요. 누르면 그곳으로 가요." },
      { sel: ".lenmore", t: "길이와 템포", d: "자동이면 충분해요. 바꾸고 싶을 때만 눌러요." },
      { sel: ".acth", t: "활동별로 접혀 있어요", d: "누르면 그 활동의 화면들이 펼쳐져요." },
      { sel: ".sl:not(.bookend):not(.month)", tap: true, t: "화면을 눌러 자막 넣기", d: "눌러서 자막을 넣고, 20초 미리보기도 해요." },
    ] },
    music: { need: "#ytUrl", steps: [
      { sel: () => document.querySelector("#ytUrl") && document.querySelector("#ytUrl").closest(".card"), tap: true, t: "4. 노래 넣기", d: "유튜브 주소를 붙여넣고 받기. 4~5곡이면 돼요." },
      { sel: "#recCard", t: "어울리는 동요 추천", d: "활동 이름·계절·반 나이에 맞는 동요를 골라줘요." },
      { sel: "#ytCard", t: "유튜브에서 찾기", d: "노래 이름으로 찾고, 미리 듣고, 넣어요." },
      { sel: ".song", t: "순서 정하기", d: "곡 길이는 영상에 맞게 자동으로 줄여요." },
    ] },
    make: { need: "#checkl", when: () => S.makeSeg !== "style", steps: [
      { sel: ".seg.big", t: "5. 완성", d: "'만들기'로 만들고, '꾸미기'로 모양을 바꿔요." },
      { sel: "#checkl", t: "보내기 전 확인", d: "빠진 게 있으면 여기 떠요." },
      { sel: "#makeBtn", tap: true, t: "영상 만들기", d: "PC가 만들어요. 다 되면 폰에 저장해서 카톡으로!" },
    ] },
    style: { need: ".themes", when: () => S.makeSeg === "style", steps: [
      { sel: ".pv", t: "꾸미기 미리보기", d: "바꾸면 바로 여기 보여요." },
      { sel: ".themes", t: "테마", d: "'카드+사진'이 지금까지 만들던 영상과 같아요." },
      { sel: ".seg.aspect", t: "화면 모양", d: "'자동 맞춤'이면 사진 모양에 맞춰 골라요." },
      { sel: "input[data-k=class_name]", t: "반 이름·제목", d: "반 이름을 쓰면 제목이 자동으로 채워져요." },
    ] },
  };
  let cur = null, timer = 0, root = null;
  const done = (k) => LS.get("tour_" + k, "") === "1";
  const mark = (k) => LS.set("tour_" + k, "1");
  const find = (sel) => {
    const q = typeof sel === "function" ? sel() : sel;
    if (!q) return null;
    const el = typeof q === "string" ? document.querySelector(q) : q;
    if (!el) return null;
    const r = el.getBoundingClientRect();
    return r.width > 4 && r.height > 4 ? el : null;
  };
  function soon() { clearTimeout(timer); timer = setTimeout(check, 650); }
  function check() {
    if (cur || !S.st) return;
    if (!$("#sheetWrap").classList.contains("hidden") || S.up) return;
    const order = ["welcome", S.tab === "photos" ? (document.querySelector(".group") ? "photos" : document.querySelector(".upnext") ? "photosUp" : "photos0") : S.tab === "make" ? (S.makeSeg === "style" ? "style" : "make") : S.tab === "kids" ? (document.querySelector(".rostercard") ? "kids0" : "kids") : S.tab];
    for (const k of order) {
      const T = TOURS[k];
      if (!T || done(k)) continue;
      if (T.need && !find(T.need)) continue;
      if (T.when && !T.when()) continue;
      start(k);
      return;
    }
  }
  function start(k) {
    const T = TOURS[k];
    const steps = T.steps.filter((st) => !st.sel || find(st.sel));
    if (!steps.length) { mark(k); return; }
    cur = { k, steps, i: 0 };
    root = h("div", { class: "tour" },
      h("div", { class: "tour-blk", onclick: () => next() }),
      h("div", { class: "tour-hole none" }),
      h("div", { class: "tour-hand hidden", html: '<svg viewBox="0 0 48 48"><path d="M19 6.5c-2 0-3.5 1.6-3.5 3.6V27l-2.6-2.7c-1.5-1.5-3.9-1.5-5.3 0-1.3 1.3-1.4 3.4-.2 4.9l8.8 11.3c1.9 2.4 4.7 3.8 7.8 3.8h7.2c5.3 0 9.6-4.3 9.6-9.6v-9.2c0-2-1.6-3.5-3.5-3.5-.8 0-1.6.3-2.2.8-.4-1.6-1.8-2.8-3.5-2.8-.9 0-1.7.3-2.3.9-.5-1.5-1.9-2.6-3.5-2.6-.7 0-1.4.2-1.9.6v-9.7c0-2-1.6-3.6-3.6-3.6z" fill="#fff" stroke="#3a2a20" stroke-width="2.4" stroke-linejoin="round"/></svg>' }),
      h("div", { class: "tour-tip" }));
    document.body.appendChild(root);
    requestAnimationFrame(() => root.classList.add("on"));
    window.addEventListener("resize", place); window.addEventListener("scroll", place, { passive: true });
    show();
  }
  function show() {
    const st = cur.steps[cur.i];
    const el = st.sel ? find(st.sel) : null;
    const tip = root.querySelector(".tour-tip");
    const last = cur.i === cur.steps.length - 1;
    tip.replaceChildren(
      h("div", { class: "mas", html: '<svg viewBox="0 0 56 56"><circle cx="28" cy="30" r="22" fill="#ff8a5c"/><circle cx="28" cy="30" r="22" fill="url(#tg)" opacity=".35"/><defs><radialGradient id="tg" cx=".35" cy=".3"><stop offset="0" stop-color="#fff"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></radialGradient></defs><path d="M16 12l5 7M40 12l-5 7" stroke="#ff8a5c" stroke-width="5" stroke-linecap="round"/><circle cx="20.5" cy="28" r="3.2" fill="#3a2a20"/><circle cx="35.5" cy="28" r="3.2" fill="#3a2a20"/><circle cx="21.6" cy="26.8" r="1" fill="#fff"/><circle cx="36.6" cy="26.8" r="1" fill="#fff"/><path d="M22.5 35.5c3 3.2 8 3.2 11 0" fill="none" stroke="#3a2a20" stroke-width="2.6" stroke-linecap="round"/><circle cx="15" cy="34" r="3.2" fill="#ff5f7e" opacity=".55"/><circle cx="41" cy="34" r="3.2" fill="#ff5f7e" opacity=".55"/></svg>' }),
      h("div", { class: "grow" },
        h("h4", {}, st.t), h("p", {}, st.d),
        h("div", { class: "ft" },
          h("div", { class: "dots" }, cur.steps.map((_, j) => h("i", { class: j === cur.i ? "on" : j < cur.i ? "was" : "" }))),
          h("span", { class: "grow" }),
          last ? null : h("button", { class: "skip", onclick: (e) => { e.stopPropagation(); end(true); } }, "건너뛰기"),
          h("button", { class: "go", onclick: (e) => { e.stopPropagation(); next(); } }, last ? "알겠어요" : "다음"))),
      h("i", { class: "arr" }));
    tip.classList.remove("pop"); void tip.offsetWidth; tip.classList.add("pop");
    if (el) {
      const r = el.getBoundingClientRect();
      if (r.top < 70 || r.bottom > window.innerHeight - 90) el.scrollIntoView({ block: "center", behavior: "smooth" });
      setTimeout(place, 380);
    }
    place();
  }
  function place() {
    if (!cur || !root) return;
    const st = cur.steps[cur.i];
    const el = st.sel ? find(st.sel) : null;
    const hole = root.querySelector(".tour-hole"), tip = root.querySelector(".tour-tip"), hand = root.querySelector(".tour-hand"), arr = tip.querySelector(".arr");
    const vw = window.innerWidth, vh = window.innerHeight;
    const tw = tip.offsetWidth, th = tip.offsetHeight;
    if (!el) {
      hole.classList.add("none");
      Object.assign(hole.style, { left: vw / 2 + "px", top: vh / 2 + "px", width: "0px", height: "0px" });
      Object.assign(tip.style, { left: (vw - tw) / 2 + "px", top: Math.max(16, (vh - th) / 2) + "px" });
      arr.style.display = "none"; hand.classList.add("hidden");
      return;
    }
    hole.classList.remove("none");
    const r = el.getBoundingClientRect();
    const pad = 8;
    const x = Math.max(4, r.left - pad), y = Math.max(4, r.top - pad);
    const w = Math.min(vw - 8, r.right + pad) - x, hgt = Math.min(vh - 4, r.bottom + pad) - y;
    const rad = Math.min(22, parseFloat(getComputedStyle(el).borderRadius) + pad || 14);
    Object.assign(hole.style, { left: x + "px", top: y + "px", width: w + "px", height: hgt + "px", borderRadius: rad + "px" });
    // 말풍선: 아래 공간이 넉넉하면 아래, 아니면 위, 둘 다 좁으면 옆(가운데)
    const below = vh - (y + hgt), above = y;
    let ty, up;
    if (below >= th + 26) { ty = y + hgt + 16; up = true; }
    else if (above >= th + 26) { ty = y - th - 16; up = false; }
    else { ty = Math.max(12, Math.min(vh - th - 12, y + hgt / 2 - th / 2)); up = null; }
    const cx = x + w / 2;
    const tx = Math.max(12, Math.min(vw - tw - 12, cx - tw / 2));
    Object.assign(tip.style, { left: tx + "px", top: ty + "px" });
    if (up === null) arr.style.display = "none";
    else {
      arr.style.display = "";
      arr.style.left = Math.max(22, Math.min(tw - 38, cx - tx - 8)) + "px";
      arr.style.top = up ? "-7px" : th - 9 + "px";
    }
    hand.classList.toggle("hidden", !st.tap);
    if (st.tap) Object.assign(hand.style, { left: Math.min(vw - 52, x + w * 0.62) + "px", top: Math.min(vh - 52, y + hgt * 0.45) + "px" });
  }
  function next() {
    if (!cur) return;
    if (cur.i < cur.steps.length - 1) { cur.i++; show(); } else end(false);
  }
  function end(skipAll) {
    if (!cur) return;
    mark(cur.k);
    if (skipAll) Object.keys(TOURS).forEach(mark);
    window.removeEventListener("resize", place); window.removeEventListener("scroll", place);
    const r = root; root = null; cur = null;
    r.classList.remove("on"); setTimeout(() => r.remove(), 250);
    if (!skipAll) soon();
  }
  function restart() {
    Object.keys(TOURS).forEach((k) => LS.set("tour_" + k, ""));
    if (cur) end(false);
    soon();
  }
  return { soon, restart };
})();
})();

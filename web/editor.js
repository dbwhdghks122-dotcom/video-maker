/* 시간 편집 화면: 위에서 보고 아래 띠에서 만짐. 가운데 선은 가만히 있고 띠가 움직임.
   app.js가 도구(K)를 넘겨줌 → TimelineEditor(K).open(시각) */
window.TimelineEditor = (K) => {
  "use strict";
  const { h, svg, ICON, api, media, toast, fail, fmt } = K;
  const MIN = 1.5, ZMIN = 4, ZMAX = 90;
  const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
  const sec = (v) => (Math.round(v * 10) / 10).toFixed(1).replace(/\.0$/, "") + "초";
  let P, items = [], sel = null, now = 0, pps = 22, playing = false, raf = 0, base = 0, shown = null, hiT = 0, changed = false, capOpen = false, dragging = false;
  let root, pvA, pvB, cap, time, playB, scr, inn, panel, bar, line, want = 0, queue = Promise.resolve(), stepT = 0;
  const au = new Map();

  /* ---------- 자료: 화면들을 시간 순서로 */
  function build(p) {
    P = p; items = [];
    let t = 0;
    const add = (o, d) => { items.push(Object.assign(o, { dur: d, t0: t, t1: t + d })); t += d; };
    add({ k: "intro", name: "오프닝" }, P.intro);
    P.slides.forEach((s) => add({ k: "slide", s, name: s.kind === "month" ? s.label : s.label }, s.dur));
    if (P.then_now) add({ k: "thennow", name: "그때와 지금" }, P.then_now.dur);
    P.kid_tn.pages.forEach((x, i) => add({ k: "kidtn", i, name: "아이별 그때 · 지금" }, P.kid_tn.dur / P.kid_tn.pages.length));
    if (P.credits) add({ k: "credits", name: "우리 반 친구들" }, P.credits);
    if (P.message) add({ k: "message", name: "마무리 인사" }, P.message);
  }
  const total = () => items[items.length - 1].t1;
  const retime = () => { let t = 0; items.forEach((x) => { x.t0 = t; t += x.dur; x.t1 = t; }); };
  const at = (t) => items.find((x) => t < x.t1) || items[items.length - 1];
  const cur = () => (sel && sel.k === "slide" ? items.find((x) => x.k === "slide" && x.s.key === sel.key) : null);
  const thumb = (x) => x.k === "slide" ? x.s.thumb : big(x);
  const big = (x) => x.k === "slide" ? `/api/still?w=slide&i=${x.s.i}&px=760&n=${P.rev}` : `/api/still?w=${x.k}&px=760&n=${P.rev}` + (x.k === "kidtn" ? `&i=${x.i}` : "");

  /* ---------- 미리보기 */
  function show() {
    const x = at(now), id = x.k + (x.s ? x.s.i : x.i || "") + ":" + P.rev;
    time.textContent = fmt(Math.floor(now));
    if (shown === id) return;
    shown = id;
    const top = pvA.classList.contains("on") ? pvB : pvA, old = top === pvA ? pvB : pvA;
    const flip = () => { if (shown !== id) return; top.classList.add("on"); old.classList.remove("on"); };
    top.onload = flip; top.src = media(thumb(x)); if (top.complete && top.naturalWidth) flip();
    cap.textContent = x.s && x.s.caption && !x.s.card ? x.s.caption : ""; cap.classList.toggle("hidden", !cap.textContent);
    clearTimeout(hiT);
    if (!playing && x.k === "slide") hiT = setTimeout(() => {          // 멈추면 자막까지 진짜 화면으로
      const im = new Image(); im.onload = () => { if (shown === id) { top.src = im.src; cap.classList.add("hidden"); } }; im.src = media(big(x));
    }, 220);
    if (playing) { const i = items.indexOf(x); items.slice(i + 1, i + 5).forEach((y) => { new Image().src = media(thumb(y)); }); }
  }

  /* ---------- 띠 그리기 */
  const el = {};
  function draw() {
    const runs = [];
    items.forEach((x) => {
      const last = runs[runs.length - 1], g = x.k === "slide" ? (x.s.kind === "month" ? null : x.s.group) : null;
      if (g !== null && last && last.g === g) last.to = x; else if (g !== null) runs.push({ g, name: x.name, from: x, to: x });
    });
    el.runs = runs.map((r, i) => Object.assign(r, { el: h("button", { class: "tl-act c" + (i % 2), onclick: () => pick(r.from) }, h("span", {}, r.name)) }));
    el.clips = items.map((x) => {
      const c = h("button", { class: "tl-clip " + x.k + (x.s && x.s.kind === "month" ? " month" : ""), "aria-label": `${x.name} ${sec(x.dur)}`, onclick: () => pick(x) },
        x.s && x.s.kind !== "month" ? null : h("b", {}, x.name), h("em", {}));
      if (x.s && x.s.kind !== "month") c.style.backgroundImage = `url("${media(x.s.thumb)}")`;
      if (x.s && x.s.own) c.classList.add("own");
      if (x.s && x.s.caption) c.append(h("i", { class: "cp" }, "가"));
      if (x.s && x.s.kind === "clip") c.append(h("i", { class: "vd" }, "▶"));
      return (x.el = c);
    });
    el.songs = P.tracks.map((t, i) => h("button", { class: "tl-song" + (t.short > 2 ? " short" : ""), style: { background: K.colors[i % K.colors.length] }, onclick: () => { select({ k: "song", n: i }); } }, h("span", {}, `${i + 1} ${t.title}`)));
    el.cuts = P.tracks.slice(1).map((t, i) => { const c = h("div", { class: "tl-cut" + (t.own ? " own" : ""), role: "slider", "aria-label": `${i + 2}번째 노래 시작` }, h("i")); dragCut(c, i + 1); return c; });
    el.handle = h("div", { class: "tl-handle hidden", role: "slider", "aria-label": "시간 늘리고 줄이기" }, h("i")); dragDur(el.handle);
    el.frame = h("div", { class: "tl-frame hidden" });
    el.ruler = h("div", { class: "tl-ruler" });
    el.tip = h("div", { class: "tl-tip hidden" });
    inn.replaceChildren(el.ruler, h("div", { class: "tl-row acts" }, el.runs.map((r) => r.el)), h("div", { class: "tl-row clips" }, el.clips, el.frame, el.handle),
      h("div", { class: "tl-row songs" }, P.tracks.length ? [el.songs, el.cuts] : h("div", { class: "tl-nosong" }, "노래를 넣으면 여기에 나와요")), el.tip);
    place(true); mark();
  }
  function box(e, a, z) { e.style.left = a * pps + "px"; e.style.width = Math.max(1, (z - a) * pps - 1) + "px"; }
  function place(ruler) {
    inn.style.width = total() * pps + "px";
    items.forEach((x) => { box(x.el, x.t0, x.t1); const w = x.dur * pps; x.el.lastChild && x.el.querySelector("em") && (x.el.querySelector("em").textContent = w > 38 ? sec(x.dur) : ""); });
    el.runs.forEach((r) => box(r.el, r.from.t0, r.to.t1));
    P.tracks.forEach((t, i) => box(el.songs[i], i ? t.t0 : 0, i === P.tracks.length - 1 ? total() : t.t1));
    el.cuts.forEach((c, i) => { c.style.left = P.tracks[i + 1].t0 * pps + "px"; });
    const c = cur();
    if (c) { box(el.frame, c.t0, c.t1); el.handle.style.left = c.t1 * pps + "px"; }
    if (ruler) {
      const st = [1, 2, 5, 10, 15, 30, 60].find((s) => s * pps >= 58) || 120, out = [];
      for (let t = 0; t <= total(); t += st) out.push(h("span", { style: { left: t * pps + "px" } }, fmt(t)));
      el.ruler.replaceChildren(...out);
    }
    root.querySelector(".tl-total").textContent = fmt(total());
  }
  function mark() {
    const c = cur();
    el.frame.classList.toggle("hidden", !c); el.handle.classList.toggle("hidden", !c);
    el.songs.forEach((s, i) => s.classList.toggle("on", !!sel && sel.k === "song" && sel.n === i));
    if (c) place(false);
    drawPanel();
  }
  function select(s) { stop(); want = scr.scrollLeft; now = clamp(want / pps, 0, total() - 0.02); sel = s; capOpen = false; show(); mark(); }
  /* 화면 하나 고르기: 그 화면 앞쪽으로 가운데 선이 오게 */
  function pick(x, quiet) {
    if (dragging) return;
    stop();
    sel = x.k === "slide" ? { k: "slide", key: x.s.key } : { k: "etc", x };
    capOpen = false; mark(); if (!quiet) seek(x.t0 + Math.min(0.9, x.dur / 2), true);
  }

  /* ---------- 움직이기 */
  function seek(t, smooth) {
    now = clamp(t, 0, total() - 0.02);
    want = Math.round(now * pps);
    if (smooth && Math.abs(scr.scrollLeft - want) < 3000) { glide = performance.now() + 450; scr.scrollTo({ left: want, behavior: "smooth" }); } else scr.scrollLeft = want;
    show();
  }
  let glide = 0;
  function onScroll() {
    if (playing || dragging || performance.now() < glide || Math.abs(scr.scrollLeft - want) < 2) return;
    now = clamp(scr.scrollLeft / pps, 0, total() - 0.02); want = scr.scrollLeft;
    show();
    const x = at(now);                       // 손으로 밀면 가운데 선에 걸린 화면이 골라짐
    if (x.k === "slide" ? !(sel && sel.key === x.s.key) : !(sel && sel.x === x)) { sel = x.k === "slide" ? { k: "slide", key: x.s.key } : { k: "etc", x }; capOpen = false; mark(); }
  }
  function zoom(z) { pps = clamp(z, ZMIN, ZMAX); place(true); want = Math.round(now * pps); scr.scrollLeft = want; }

  /* ---------- 재생 (영상을 만들지 않고 그림과 노래를 바로 이어서) */
  function sync() {
    P.tracks.forEach((t, i) => {
      if (!t.url) return;
      const p = now - t.tl_start, on = playing && p >= 0 && p < t.length;
      let a = au.get(i);
      if (!on) { if (a && !a.paused) a.pause(); return; }
      if (!a) { a = new Audio(media(t.url)); a.preload = "auto"; au.set(i, a); }
      a.volume = clamp(Math.min(p / Math.max(0.1, t.fade_in), (t.length - p) / Math.max(0.1, t.fade_out)), 0, 1);
      if (a.paused) { a.currentTime = t.src_start + p; a.play().catch(() => {}); } else if (Math.abs(a.currentTime - t.src_start - p) > 0.4 && a.readyState > 2) a.currentTime = t.src_start + p;
    });
  }
  function tick() {
    if (!playing) return;
    now = (performance.now() - base) / 1000;
    if (now >= total() - 0.05) { now = total() - 0.05; return stop(); }
    want = now * pps; scr.scrollLeft = want;
    show(); sync(); raf = requestAnimationFrame(tick);
  }
  function play() {
    if (now > total() - 0.5) now = 0;
    playing = true; shown = null; base = performance.now() - now * 1000; playB.replaceChildren(svg(ICON.pause)); root.classList.add("playing"); tick();
  }
  function stop() {
    if (!playing) return;
    playing = false; cancelAnimationFrame(raf); sync(); playB.replaceChildren(svg(ICON.play)); root.classList.remove("playing"); shown = null; show();
    const x = at(now); sel = x.k === "slide" ? { k: "slide", key: x.s.key } : { k: "etc", x }; mark();
  }
  const mute = () => { au.forEach((a) => { a.pause(); a.src = ""; }); au.clear(); };

  /* ---------- 저장: 순서대로 하나씩. 돌아온 구성으로 다시 그림 */
  function post(body, msg) {
    clearTimeout(stepT); stepT = 0;
    queue = queue.then(async () => {
      try {
        const c = cur(), off = c ? now - c.t0 : null;
        const p = await api("/api/timeline", body);
        if (stepT) return;                    // 그사이 또 눌렀으면 다음 저장 결과만 씀
        if (body.op !== "open") changed = true;
        if (JSON.stringify(p.tracks.map((t) => t.id)) !== JSON.stringify(P.tracks.map((t) => t.id))) mute();
        build(p); shown = null; draw();
        const n = cur();
        if (sel && sel.k === "slide" && !n) sel = null;
        if (sel && sel.k === "etc") sel = null;
        seek(n && off !== null ? n.t0 + clamp(off, 0, Math.max(0.1, n.dur - 0.15)) : now);
        if (!sel) { const x = at(now); sel = x.k === "slide" ? { k: "slide", key: x.s.key } : { k: "etc", x }; }
        mark(); buttons();
        if (msg) toast(msg, { one: true, ms: 1600 });
      } catch (e) { fail(e); }
    });
    return queue;
  }
  function buttons() {
    bar.querySelector("[data-b=undo]").disabled = !P.undo; bar.querySelector("[data-b=redo]").disabled = !P.redo;
    bar.querySelector("[data-b=reset]").classList.toggle("hidden", !P.edited);
  }
  /** 고른 화면의 시간 바꾸기 (바로 보이고, 손을 떼면 저장) */
  function setDur(x, d, later) {
    x.dur = Math.round(clamp(d, MIN, x.s.max || 60) * 10) / 10;
    const before = P.tracks.map((t) => t.t0), a = x.t1;
    retime(); const df = x.t1 - a;
    P.tracks.forEach((t, i) => { if (i && before[i] >= a - 0.05) t.t0 += df; if (t.t1 >= a - 0.05) t.t1 += df; });
    x.s.own = true; x.el.classList.add("own"); place(false);
    const v = panel.querySelector(".tl-val b"); if (v) { v.textContent = sec(x.dur); v.nextSibling.textContent = "직접 정함"; }
    clearTimeout(stepT); stepT = 0;
    if (later) stepT = setTimeout(() => post({ op: "durs", durs: { [x.s.key]: x.dur } }), 420);
  }

  /* ---------- 끌기 */
  const buzz = () => { try { if (navigator.vibrate) navigator.vibrate(6); } catch (e) {} };
  function drag(e, on) {
    e.addEventListener("pointerdown", (ev) => {
      ev.preventDefault(); ev.stopPropagation(); stop(); dragging = true; e.setPointerCapture(ev.pointerId); root.classList.add("drag");
      const x0 = ev.clientX, s0 = scr.scrollLeft; let px = ev.clientX, id = 0;
      on.start();
      const step = () => {                    // 화면 끝까지 끌면 띠가 저절로 따라감
        const r = scr.getBoundingClientRect(), v = px > r.right - 36 ? 7 : px < r.left + 36 ? -7 : 0;
        if (v) { scr.scrollLeft += v; on.move(px - x0 + scr.scrollLeft - s0); }
        id = requestAnimationFrame(step);
      };
      id = requestAnimationFrame(step);
      const mv = (m) => { px = m.clientX; on.move(px - x0 + scr.scrollLeft - s0); };
      const up = () => { cancelAnimationFrame(id); e.removeEventListener("pointermove", mv); e.removeEventListener("pointerup", up); e.removeEventListener("pointercancel", up);
        el.tip.classList.add("hidden"); root.classList.remove("drag"); on.end(); setTimeout(() => { dragging = false; want = scr.scrollLeft; }, 30); };
      e.addEventListener("pointermove", mv); e.addEventListener("pointerup", up); e.addEventListener("pointercancel", up);
    });
  }
  const tipAt = (t, txt, cls) => { el.tip.className = "tl-tip" + (cls ? " " + cls : ""); el.tip.textContent = txt; el.tip.style.left = t * pps + "px"; };
  function dragDur(e) {
    let x, d0, last;
    drag(e, {
      start() { x = cur(); d0 = last = x.dur; },
      move(dx) {
        let d = d0 + dx / pps; const r = Math.round(d);
        if (Math.abs(d - r) < Math.min(0.22, 5 / pps)) d = r;      // 딱 떨어지는 초에 살짝 붙음
        d = clamp(d, MIN, x.s.max || 60);
        if (Math.floor(d) !== Math.floor(last)) buzz();
        last = d; setDur(x, d); tipAt(x.t1, sec(x.dur) + (x.s.kind === "clip" && d >= x.s.max ? " (영상 끝)" : ""));
      },
      end() { if (Math.abs(x.dur - d0) > 0.04) { now = clamp(now, x.t0, x.t1 - 0.1); post({ op: "durs", durs: { [x.s.key]: x.dur } }); } },
    });
  }
  const starts = (n) => {                     // n번째 노래가 시작할 수 있는 화면들
    const a = P.tracks[n - 1].t0 + 5, z = (P.tracks[n + 1] ? P.tracks[n + 1].t0 : total()) - 5;
    return items.filter((x, i) => x.k === "slide" && i > 1 && x.t0 > a && x.t0 < z);
  };
  function dragCut(e, n) {
    let t0, list, hit;
    drag(e, {
      start() { t0 = P.tracks[n].t0; list = starts(n); hit = null; sel = { k: "song", n }; },
      move(dx) {
        const t = t0 + dx / pps; if (!list.length) return;
        const x = list.reduce((a, b) => (Math.abs(b.t0 - t) < Math.abs(a.t0 - t) ? b : a));
        if (x !== hit) { buzz(); hit = x; }
        P.tracks[n].t0 = P.tracks[n - 1].t1 = x.t0; place(false); tipAt(x.t0, `여기서 ${n + 1}번 노래`, "song");
      },
      end() { if (hit && Math.abs(hit.t0 - t0) > 0.05) post({ op: "song", n, key: hit.s.key }, `${n + 1}번 노래가 '${hit.name}'부터 나와요`); else mark(); },
    });
  }

  /* ---------- 아래 도구 */
  const btn = (ic, t, fn, o = {}) => h("button", { class: "tl-tool" + (o.cls ? " " + o.cls : ""), disabled: !!o.off, onclick: fn }, typeof ic === "string" && ic.length < 3 ? h("i", {}, ic) : svg(ic), h("span", {}, t));
  function hold(e, fn) {                      // 꾹 누르면 계속
    let t = 0, v = 0; const off = () => { clearTimeout(t); clearInterval(v); };
    e.addEventListener("pointerdown", (ev) => { ev.preventDefault(); fn(); t = setTimeout(() => { v = setInterval(fn, 90); }, 420); });
    ["pointerup", "pointerleave", "pointercancel"].forEach((k) => e.addEventListener(k, off));
    e.addEventListener("keydown", (ev) => { if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); ev.stopPropagation(); fn(); } });
    return e;
  }
  function drawPanel() {
    if (!sel) return panel.replaceChildren(h("p", { class: "tl-hint" }, "화면을 누르거나 띠를 밀어보세요"));
    if (sel.k === "song") return songPanel(sel.n);
    const x = cur();
    if (!x) { const e = sel.x || at(now); return panel.replaceChildren(h("div", { class: "tl-name" }, h("b", {}, e.name), h("small", {}, sec(e.dur))), h("p", { class: "tl-hint" }, "이 화면은 길이가 저절로 정해져요. 내용은 '완성 → 꾸미기'에서 바꿔요.")); }
    const s = x.s, ph = s.kind === "month" ? "달 표지" : s.kind === "clip" ? "동영상" : s.kind === "collage" ? `${s.n}컷` : s.card ? "카드" : "사진 한 장";
    const mates = items.filter((y) => y.k === "slide" && y.s.kind !== "month" && y.s.group === s.group), mi = mates.indexOf(x);
    const all = (list) => { const o = {}; list.forEach((y) => { o[y.s.key] = x.dur; }); return o; };
    const still = (y) => y.k === "slide" && y.s.kind !== "month" && y.s.kind !== "clip";
    const move = (d) => { const ks = mates.map((y) => y.s.key); [ks[mi], ks[mi + d]] = [ks[mi + d], ks[mi]]; post({ op: "order", group: s.group, keys: ks }, d < 0 ? "앞으로 옮겼어요" : "뒤로 옮겼어요"); };
    const kids = [h("div", { class: "tl-name" }, h("b", {}, s.kind === "month" ? `${s.label} 표지` : s.label), h("small", {}, `${ph} · ${fmt(Math.floor(x.t0))}부터`),
      s.own ? h("button", { class: "tl-auto", onclick: () => post({ op: "durs", durs: { [s.key]: null } }, "자동 시간으로 돌렸어요") }, "자동으로") : null)];
    if (capOpen) {
      const i = h("input", { class: "input", value: s.caption || "", placeholder: "자막 쓰기", enterkeyhint: "done", onkeydown: (e) => { e.stopPropagation(); if (e.key === "Enter") ok(i.value); } });
      const ok = (v) => { capOpen = false; post({ op: "caption", key: s.key, text: v }, v.trim() ? "자막을 넣었어요" : "자막을 지웠어요"); };
      kids.push(h("div", { class: "tl-cap" }, i, h("button", { class: "btn pri", onclick: () => ok(i.value) }, "넣기")), h("div", { class: "tl-ideas" }, K.ideas(s).slice(0, 8).map((t) => h("button", { onclick: () => ok(t) }, t))),
        h("button", { class: "tl-auto wide", onclick: () => { capOpen = false; drawPanel(); } }, "그만두기"));
      panel.replaceChildren(...kids); setTimeout(() => i.focus(), 30); return;
    }
    kids.push(h("div", { class: "tl-step" }, hold(h("button", { "aria-label": "0.5초 줄이기" }, "−"), () => setDur(x, x.dur - 0.5, true)), h("div", { class: "tl-val" }, h("b", {}, sec(x.dur)), h("small", {}, s.own ? "직접 정함" : "자동")),
      hold(h("button", { "aria-label": "0.5초 늘리기" }, "+"), () => setDur(x, x.dur + 0.5, true))));
    if (s.kind !== "month") {
      const v = sec(x.dur), g = mates.filter(still), a = items.filter(still);
      if (still(x)) kids.push(h("div", { class: "tl-all" }, g.length > 1 ? h("button", { onclick: () => post({ op: "durs", durs: all(g) }, `이 활동 화면 ${g.length}개를 모두 ${v}로 맞췄어요`) }, `이 활동 모두 ${v}`) : null,
        h("button", { onclick: () => post({ op: "durs", durs: all(a) }, `사진 화면 ${a.length}개를 모두 ${v}로 맞췄어요`) }, `전체 사진 모두 ${v}`)));
      kids.push(h("div", { class: "tl-tools" }, btn("가", s.caption ? "자막 고치기" : "자막", () => { capOpen = true; drawPanel(); }), btn("◀", "앞으로", () => move(-1), { off: mi < 1 }), btn("▶", "뒤로", () => move(1), { off: mi < 0 || mi >= mates.length - 1 }),
        btn(ICON.trash, "빼기", () => { const j = items.indexOf(x), y = items[j + 1] && items[j + 1].k === "slide" ? items[j + 1] : items[j - 1]; sel = y && y.s ? { k: "slide", key: y.s.key } : null;
          post({ op: "off", paths: s.items.map((it) => it.path) }, s.n > 1 ? `사진 ${s.n}장을 뺐어요 · ↶로 되돌려요` : "뺐어요 · ↶로 되돌려요"); }, { cls: "bad" })));
    }
    panel.replaceChildren(...kids);
  }
  function songPanel(n) {
    const t = P.tracks[n]; if (!t) { sel = null; return drawPanel(); }
    const list = n ? starts(n) : [], i = list.findIndex((x) => Math.abs(x.t0 - t.t0) < 0.3);
    const near = list.length ? list.reduce((a, b) => (Math.abs(b.t0 - t.t0) < Math.abs(a.t0 - t.t0) ? b : a)) : null, j = i >= 0 ? i : list.indexOf(near);
    const go = (x) => post({ op: "song", n, key: x.s.key }, `${n + 1}번 노래가 '${x.name}'부터 나와요`);
    panel.replaceChildren(...[h("div", { class: "tl-name" }, h("b", {}, `${n + 1}. ${t.title}`), h("small", {}, `${fmt(t.t0)}–${fmt(t.t1)}`), t.own ? h("button", { class: "tl-auto", onclick: () => post({ op: "song", n, key: null }, "자동으로 돌렸어요") }, "자동으로") : null),
      n ? h("p", { class: "tl-hint" }, "노래 띠 사이의 흰 막대를 끌거나, 아래 버튼으로 시작하는 곳을 옮겨요.") : h("p", { class: "tl-hint" }, "첫 노래는 영상 처음부터 나와요. 노래를 바꾸거나 순서를 바꾸는 건 '노래' 탭에서 해요."),
      t.short > 2 ? h("p", { class: "tl-warn" }, `노래가 ${sec(t.short)} 모자라서 뒤가 조용해요. 다음 노래를 더 앞에서 시작해 보세요.`) : null,
      n ? h("div", { class: "tl-tools two" }, btn("◀", "한 화면 앞에서", () => go(list[j - 1]), { off: j < 1 }), btn("▶", "한 화면 뒤에서", () => go(list[j + 1]), { off: j < 0 || j >= list.length - 1 })) : null].filter(Boolean));
  }

  /* ---------- 열기 */
  function key(e) {
    if (!K.isTop() || e.target.matches("input,textarea")) return;
    const x = cur(), i = x ? items.indexOf(x) : items.indexOf(at(now));
    if (e.key === " ") { e.preventDefault(); playing ? stop() : play(); }
    else if (e.key === "ArrowRight" && items[i + 1]) { e.preventDefault(); pick(items[i + 1]); }
    else if (e.key === "ArrowLeft" && items[i - 1]) { e.preventDefault(); pick(items[i - 1]); }
    else if (x && (e.key === "ArrowUp" || e.key === "+" || e.key === "=")) { e.preventDefault(); setDur(x, x.dur + 0.5, true); }
    else if (x && (e.key === "ArrowDown" || e.key === "-")) { e.preventDefault(); setDur(x, x.dur - 0.5, true); }
    else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "z") { e.preventDefault(); post({ op: e.shiftKey ? "redo" : "undo" }); }
  }
  async function open(t, slideKey, start) {
    let p; try { p = await api("/api/timeline", { op: "open" }); } catch (e) { return fail(e); }
    changed = false; shown = null; sel = null;
    pvA = h("img", { alt: "" }); pvB = h("img", { alt: "" }); cap = h("div", { class: "tl-sub hidden" }); time = h("b", {}, "0:00");
    playB = h("button", { class: "tl-play", "aria-label": "재생", onclick: () => (playing ? stop() : play()) }, svg(ICON.play));
    inn = h("div", { class: "tl-in" }); scr = h("div", { class: "tl-scr" }, inn); panel = h("div", { class: "tl-panel" }); line = h("div", { class: "tl-line" });
    bar = h("div", { class: "tl-bar" }, h("button", { class: "icon-btn", "aria-label": "닫기", onclick: () => history.back() }, svg(ICON.close)), h("h3", {}, "시간 편집"),
      h("button", { class: "tl-reset", "data-b": "reset", onclick: () => { stop(); post({ op: "reset" }, "시간·순서·노래 위치를 모두 자동으로 · ↶로 되돌려요"); } }, "처음대로"),
      h("button", { class: "icon-btn", "data-b": "undo", "aria-label": "되돌리기", onclick: () => post({ op: "undo" }) }, svg(ICON.undo)), h("button", { class: "icon-btn", "data-b": "redo", "aria-label": "다시 하기", onclick: () => post({ op: "redo" }) }, svg(ICON.redo)),
      h("button", { class: "btn pri sm", onclick: () => history.back() }, "완료"));
    root = h("div", { class: "tl" }, bar, h("div", { class: "tl-pv", onclick: () => (playing ? stop() : play()) }, pvA, pvB, cap),
      h("div", { class: "tl-ctl" }, h("div", { class: "tl-time" }, time, h("span", {}, " / "), h("span", { class: "tl-total" })), playB,
        h("div", { class: "tl-zoom" }, h("button", { "aria-label": "띠 줄이기", onclick: () => zoom(pps / 1.6) }, "−"), h("button", { "aria-label": "띠 늘리기", onclick: () => zoom(pps * 1.6) }, "+"))),
      h("div", { class: "tl-wrap" }, scr, line), panel);
    scr.addEventListener("scroll", onScroll, { passive: true });
    scr.addEventListener("pointerdown", () => { if (playing) stop(); glide = 0; });
    scr.addEventListener("wheel", (e) => { e.preventDefault(); stop(); glide = 0; if (e.ctrlKey) zoom(pps * (e.deltaY < 0 ? 1.15 : 0.87)); else scr.scrollLeft += Math.abs(e.deltaX) > Math.abs(e.deltaY) ? e.deltaX : e.deltaY; }, { passive: false });
    let pd = 0, pz = 0; const gap = (e) => Math.abs(e.touches[0].clientX - e.touches[1].clientX) + 1;          // 두 손가락으로 늘리고 줄이기
    scr.addEventListener("touchstart", (e) => { if (e.touches.length === 2) { pd = gap(e); pz = pps; } }, { passive: true });
    scr.addEventListener("touchmove", (e) => { if (e.touches.length === 2 && pd) { e.preventDefault(); zoom(pz * gap(e) / pd); } }, { passive: false });
    scr.addEventListener("touchend", (e) => { if (e.touches.length < 2) pd = 0; });
    build(p);
    let first = true;
    K.sheet(() => { requestAnimationFrame(() => { if (first) { first = false; draw(); buttons(); const x = slideKey ? items.find((y) => y.s && y.s.key === slideKey) : null; if (x) pick(x, true); seek(x ? x.t0 + Math.min(0.9, x.dur / 2) : t || 0); if (!sel) onPickAt(); if (start) play(); } else { scr.scrollLeft = want; } }); return root; },
      () => { if (stepT) { const x = cur(); if (x) post({ op: "durs", durs: { [x.s.key]: x.dur } }); } stop(); mute(); clearTimeout(hiT); document.removeEventListener("keydown", key); queue.then(() => K.closed(changed)); });
    document.addEventListener("keydown", key);
  }
  function onPickAt() { const x = at(now); sel = x.k === "slide" ? { k: "slide", key: x.s.key } : { k: "etc", x }; mark(); }
  return { open };
};

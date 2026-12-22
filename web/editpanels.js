/* 영상 편집 화면의 아래쪽 도구들: 글자·스티커, 색감, 자르기, 전환, 움직임, 동영상 구간·소리, 넣기, 목소리.
   editor.js가 E(지금 고른 화면, 저장하기 등)를 넘겨줌. 고르면 바로 보이고 바로 저장됨. 되돌리기는 editor.js가 맡음 */
window.EditPanels = (E) => {
  "use strict";
  const { h, svg, ICON, K } = E, { api, media, toast, fail, fmt } = K;
  const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
  const opt = () => E.options() || { tunes: [], trans: [], styles: [], fonts: [], colors: [], speeds: [1], deco: [] };
  const put = (v, msg, more) => E.post(Object.assign({ op: "put", keys: [E.cur().s.key], v }, more || {}), msg);
  const setOf = (s) => s.set || {};

  /* ---------- 작은 부품 */
  const head = (t, right) => h("div", { class: "tl-head" }, h("button", { class: "icon-btn", "aria-label": "도구로 돌아가기", onclick: () => E.mode(null) }, svg(ICON.back)), h("b", {}, t), right || null,
    h("button", { class: "tl-ok", onclick: () => E.mode(null) }, "확인"));
  const pill = (t, on, fn, cls) => h("button", { class: "tl-pill" + (on ? " on" : "") + (cls ? " " + cls : ""), onclick: fn }, t);
  /** 막대: 움직이는 동안 live, 손을 떼면 done */
  function slider(label, o) {
    const val = h("em", {}, o.show(o.value));
    const inp = h("input", { type: "range", min: o.min, max: o.max, step: o.step || 1, value: o.value, "aria-label": label });
    inp.addEventListener("input", () => { val.textContent = o.show(+inp.value); if (o.live) o.live(+inp.value); });
    inp.addEventListener("change", () => o.done(+inp.value));
    return h("label", { class: "tl-slide" }, h("span", {}, label), inp, val);
  }
  /** 색감을 화면에서 비슷하게 바로 보여주기 (진짜 색은 PC가 그려서 곧 바뀜) */
  function css(t) {
    if (!t) return "";
    const w = t.w || 0;
    return `brightness(${1 + (t.b || 0) * 0.006 + (t.soft || 0) * 0.002}) contrast(${1 + (t.c || 0) * 0.006 - (t.soft || 0) * 0.002}) saturate(${Math.max(0, 1 + (t.s || 0) / 100)})` + (w > 0 ? ` sepia(${w * 0.007})` : w < 0 ? ` hue-rotate(${-w * 0.25}deg)` : "");
  }

  /* ---------- 색감 */
  let fine = false;
  function tunePanel(x) {
    const s = x.s, t = Object.assign({}, setOf(s).tune || (s.n > 1 ? s.tune : null) || {}), src = media(s.items[0].thumb);
    const now = Object.keys(t).filter((k) => k !== "fx").length ? t.fx || "my" : "";
    const same = (y) => y.k === "slide" && y.s.items.length;
    const all = (list, msg) => E.post({ op: "put", keys: list.map((y) => y.s.key), v: { tune: Object.keys(t).length ? t : null } }, msg);
    const live = (k) => (v) => { t[k] = v; E.look(css(t)); };
    const done = (k) => (v) => { t[k] = v; delete t.fx; put({ tune: t }); };
    const row = (l, k, min) => slider(l, { min: min === undefined ? -100 : min, max: 100, value: t[k] || 0, show: (v) => (v > 0 ? "+" + v : v), live: live(k), done: done(k) });
    const mates = E.items().filter((y) => same(y) && y.s.group === s.group), every = E.items().filter(same);
    return [head("색감", pill(fine ? "간단히" : "세밀하게", fine, () => { fine = !fine; E.draw(); })),
      fine ? h("div", { class: "tl-sliders" }, row("밝기", "b"), row("또렷함", "c"), row("색 진하기", "s"), row("따뜻함", "w"), row("뽀얗게", "soft", 0))
        : h("div", { class: "tl-looks" }, opt().tunes.map(([k, l, v]) => h("button", { class: "tl-look" + (now === k ? " on" : ""), onclick: () => { E.look(css(v)); put({ tune: k ? Object.assign({ fx: k }, v) : null }); } },
          h("i", { style: { backgroundImage: `url("${src}")`, filter: css(v) } }), h("span", {}, l)))),
      h("div", { class: "tl-all" }, mates.length > 1 ? h("button", { onclick: () => all(mates, `이 활동 화면 ${mates.length}개를 같은 색감으로 했어요`) }, "이 활동 모두 이렇게") : null,
        h("button", { onclick: () => all(every, "영상 전체를 같은 색감으로 했어요") }, "전체 모두 이렇게"))];
  }

  /* ---------- 자르기: 확대·돌리기·뒤집기, 보여줄 곳 */
  let which = 0;
  function cropPanel(x) {
    const s = x.s; which = clamp(which, 0, s.items.length - 1);
    const it = s.items[which], c = s.n > 1 ? it.set || {} : setOf(s), rot = c.rot || 0, send = (v) => put(v, null, s.n > 1 ? { path: it.path } : null);
    let z = c.zoom || 1, f = (c.focus || it.focus) ? (c.focus || it.focus).slice() : null;
    const fwd = (p) => { let [a, b] = p; if (c.flip) a = 1 - a; for (let i = 0; i < rot; i++) [a, b] = [1 - b, a]; return [a, b]; };
    const inv = (p) => { let [a, b] = p; for (let i = 0; i < rot; i++) [a, b] = [b, 1 - a]; if (c.flip) a = 1 - a; return [a, b]; };
    const w0 = it.w || 4, h0 = it.h || 3, wide = rot % 2 ? h0 / w0 : w0 / h0, BH = 132, BW = Math.min(200, BH * wide), bh = BW / wide;
    const win = h("i", { class: "tl-win" });
    const img = h("img", { src: media(it.kind === "photo" ? it.mid : it.thumb), alt: "", draggable: false, style: { width: (rot % 2 ? bh : BW) + "px", height: (rot % 2 ? BW : bh) + "px", transform: `translate(-50%,-50%) rotate(${rot * 90}deg) scaleX(${c.flip ? -1 : 1})` } });
    const drawWin = () => {
      const [cx, cy] = f ? fwd(f) : [0.5, 0.5], w = 1 / z, a = clamp(cx - w / 2, 0, 1 - w), b = clamp(cy - w / 2, 0, 1 - w), dot = z <= 1.01;
      win.className = "tl-win" + (dot ? " dot" : ""); win.classList.toggle("hidden", dot && !f);
      Object.assign(win.style, dot ? { left: cx * 100 + "%", top: cy * 100 + "%", width: "", height: "" } : { left: a * 100 + "%", top: b * 100 + "%", width: w * 100 + "%", height: w * 100 + "%" });
    };
    const box = h("div", { class: "tl-crop", style: { width: BW + "px", height: bh + "px" } }, img, win);
    box.addEventListener("pointerdown", (e) => {
      e.preventDefault(); box.setPointerCapture(e.pointerId); const r = box.getBoundingClientRect();
      const mv = (m) => { f = inv([clamp((m.clientX - r.left) / r.width, 0, 1), clamp((m.clientY - r.top) / r.height, 0, 1)]); drawWin(); };
      const up = () => { box.removeEventListener("pointermove", mv); box.removeEventListener("pointerup", up); box.removeEventListener("pointercancel", up); send({ focus: f }); };
      mv(e); box.addEventListener("pointermove", mv); box.addEventListener("pointerup", up); box.addEventListener("pointercancel", up);
    });
    drawWin();
    return [head("자르기 · 돌리기"), s.n > 1 ? h("div", { class: "tl-picks" }, s.items.map((y, i) => h("button", { class: i === which ? "on" : "", "aria-label": `${i + 1}번 사진`, style: { backgroundImage: `url("${media(y.thumb)}")` }, onclick: () => { which = i; E.draw(); } }))) : null,
      h("div", { class: "tl-croprow" }, box, h("div", { class: "tl-cropbtn" }, pill("↻ 돌리기", false, () => send({ rot: (rot + 1) % 4 })), pill("⇋ 좌우 뒤집기", !!c.flip, () => send({ flip: !c.flip })), pill("처음대로", false, () => send({ rot: 0, flip: false, zoom: 1, focus: null })))),
      slider("확대", { min: 1, max: 4, step: 0.1, value: z, show: (v) => v.toFixed(1) + "배", live: (v) => { z = v; drawWin(); }, done: (v) => send({ zoom: v }) }),
      h("p", { class: "tl-hint small" }, z > 1.01 || s.n > 1 ? "사진을 눌러서 보여줄 곳을 정해요" : "확대한 뒤 사진을 누르면 보여줄 곳을 정할 수 있어요")];
  }

  /* ---------- 화면 전환 · 움직임 */
  const TI = { fade: "◐", none: "▮", slide: "⇠", up: "⇡", zoom: "⤢", circle: "●", heart: "♥", white: "✦" };
  function transPanel(x) {
    const s = x.s, now = s.trans || "fade";
    return [head("화면 전환"), h("p", { class: "tl-hint small" }, "앞 화면에서 이 화면으로 넘어올 때 모양이에요"),
      h("div", { class: "tl-grid4" }, opt().trans.map(([k, l]) => h("button", { class: "tl-card" + (now === k ? " on" : ""), onclick: () => put({ tr: k }).then(() => E.demo()) }, h("i", {}, TI[k] || "◇"), h("span", {}, l)))),
      h("div", { class: "tl-all" }, h("button", { onclick: () => E.post({ op: "trans", kind: now }, `모든 화면을 '${(opt().trans.find((t) => t[0] === now) || [0, ""])[1]}'(으)로 했어요`) }, "모든 화면에 이 모양으로"))];
  }
  function movePanel(x) {
    const now = setOf(x.s).mv || "";
    return [head("움직임"), h("div", { class: "tl-grid2" }, [["", "기본", "꾸미기에서 정한 대로"], ["none", "멈춰 있기", "움직이지 않아요"], ["in", "천천히 커지기", "가까이 다가가는 느낌"], ["out", "천천히 작아지기", "멀어지며 넓게"]].map(([k, l, d]) =>
      h("button", { class: "tl-card wide" + (now === k ? " on" : ""), onclick: () => put({ mv: k || null }) }, h("b", {}, l), h("span", {}, d)))), h("p", { class: "tl-hint small" }, "움직임은 만든 영상과 '미리보기'에서 보여요")];
  }

  /* ---------- 동영상: 구간·빠르기 / 소리 */
  function clipPanel(x) {
    const c = x.s.clip, sp = c.spd, end = Math.min(c.len, c.in + x.dur * sp);
    const f1 = (v) => (Math.round(v * 10) / 10).toFixed(1);
    return [head("구간 · 빠르기"), slider("시작", { min: 0, max: Math.max(0.1, Math.round((c.len - 1.5) * 10) / 10), step: 0.1, value: c.in, show: (v) => f1(v) + "초", live: (v) => E.scrub(v), done: (v) => put({ in: v }) }),
      h("p", { class: "tl-hint small" }, `원본 ${f1(c.len)}초 가운데 ${f1(c.in)}초부터 ${f1(end)}초까지 나와요. 길이는 노란 손잡이로 바꿔요`),
      h("div", { class: "tl-pills" }, opt().speeds.map((v) => pill(v < 1 ? `느리게 ${v}배` : v > 1 ? `빠르게 ${v}배` : "보통", sp === v, () => put({ spd: v }), "grow")))];
  }
  function volPanel(x) {
    const v = setOf(x.s).sound === false ? 0 : setOf(x.s).vol === undefined ? 100 : setOf(x.s).vol;
    return [head("동영상 소리"), slider("크기", { min: 0, max: 200, step: 5, value: v, show: (n) => (n ? n + "%" : "꺼짐"), done: (n) => put({ vol: n, sound: null }) }),
      h("div", { class: "tl-pills" }, pill("소리 끄기", v === 0, () => put({ vol: 0 }), "grow"), pill("원래대로", v === 100, () => put({ vol: 100, sound: null }), "grow")),
      h("p", { class: "tl-hint small" }, "소리가 나오는 동안 노래는 저절로 작아져요. 잡음뿐인 소리는 저절로 빠지고, 크기를 직접 정하면 꼭 나와요")];
  }

  /* ---------- 넣기 */
  function addPanel() {
    const b = (ic, t, d, fn) => h("button", { class: "tl-addb", onclick: fn }, h("span", {}, svg(ic)), h("div", {}, h("b", {}, t), h("small", {}, d)));
    return [head("지금 화면 뒤에 넣기"), h("div", { class: "tl-adds" }, b(ICON.photos, "사진 · 동영상", "빼 둔 사진도 다시 넣을 수 있어요", () => E.mode("pick")), b(ICON.text, "글자 화면", "활동 소개나 인사말만 있는 화면", () => E.mode("page")), b(ICON.mic, "목소리 · 소리", "녹음하거나 소리 파일을 넣어요", () => E.mode("voice")))];
  }
  let page = "";
  function pagePanel(x) {
    const edit = E.modeArg() === "edit" && x && x.s.kind === "text", ta = h("textarea", { class: "textarea", rows: 4, placeholder: "제목\n아래에 작은 글씨로 나올 내용", value: edit ? x.s.text : page, oninput: (e) => { if (!edit) page = e.target.value; }, onkeydown: (e) => e.stopPropagation() });
    const lb = x && x.s ? x.s.label : "", idea = [`${lb}`, `${lb}\n즐거웠던 하루를 모았어요`, "잠깐! 보너스 사진", "우리 반 최고!"].filter((t) => t.trim());
    return [head(edit ? "글자 화면 고치기" : "글자 화면 넣기"), ta, edit ? null : h("div", { class: "tl-ideas" }, idea.map((t) => h("button", { onclick: () => { ta.value = page = t; } }, t.replace("\n", " / ")))),
      h("button", { class: "btn pri tl-wide", onclick: () => { const t = ta.value.trim(); if (!t) return toast("글자를 적어주세요"); E.post(edit ? { op: "text", key: x.s.key, text: t } : { op: "text", after: E.near().s.key, text: t }, edit ? "고쳤어요" : "글자 화면을 넣었어요").then(() => { page = ""; E.mode(null); }); } }, edit ? "고치기" : "넣기")];
  }
  /* 사진 고르기: 넣기(여러 장) / 바꾸기(한 장) */
  let G = null, flt = "all", sel = [];
  function pickPanel(x) {
    const swap = E.modeArg() === "swap";
    if (!G) { api("/api/groups").then((r) => { G = r; if (E.modeName() === "pick") E.draw(); }).catch(fail); return [head("사진 고르기"), h("div", { class: "spin" })]; }
    const all = G.groups.flatMap((g) => g.items.map((it) => Object.assign({ gl: g.label, g: g.id }, it))), here = E.near() && E.near().s.group;
    const list = all.filter((it) => (flt === "off" ? it.off : flt === "video" ? it.kind === "video" : flt === "here" ? it.g === here : true));
    const go = h("button", { class: "btn pri tl-wide", disabled: !sel.length, onclick: () => { const ps = sel.slice(); E.post({ op: "insert", after: E.near().s.key, paths: ps }, `${ps.length}장을 넣었어요`).then(() => E.mode(null)); } }, "");
    const label = () => { go.textContent = sel.length ? `${sel.length}장 넣기` : "넣을 사진을 누르세요"; go.disabled = !sel.length; };
    label();
    return [head(swap ? "바꿀 사진 고르기" : "사진 고르기"), h("div", { class: "tl-pills" }, [["all", "전체"], ["here", "이 활동"], ["off", `빼 둔 사진 ${all.filter((i) => i.off).length}`], ["video", "동영상"]].map(([k, l]) => pill(l, flt === k, () => { flt = k; E.draw(); }))),
      list.length ? h("div", { class: "tl-pgrid" }, list.map((it) => {
        const b = h("button", { class: sel.includes(it.path) ? "on" : "", "aria-label": it.gl, onclick: () => {
          if (swap) return E.post({ op: "swap", key: x.s.key, path: it.path }, "사진을 바꿨어요").then(() => E.mode(null));
          sel = sel.includes(it.path) ? sel.filter((p) => p !== it.path) : sel.concat(it.path); b.classList.toggle("on"); label();
        } }, h("img", { src: media(it.thumb), loading: "lazy", decoding: "async", alt: "" }), it.kind === "video" ? h("i", {}, "▶") : null, it.off ? h("i", { class: "off" }, "빼 둠") : null);
        return b;
      })) : h("p", { class: "tl-hint" }, flt === "off" ? "빼 둔 사진이 없어요" : "여기에 맞는 사진이 없어요"), swap ? null : go];
  }

  /* ---------- 목소리 */
  let rec = null;
  async function send(blob, name, at) {
    try { await E.voice(blob, name, at); E.mode(null); } catch (e) { fail(e); E.draw(); }
  }
  const canRec = () => !!(window.isSecureContext && navigator.mediaDevices && window.MediaRecorder);
  function stopRec(keep) { if (!rec) return; const r = rec; rec = null; clearInterval(r.tick); r.keep = keep; try { r.m.stop(); } catch (e) {} r.st.getTracks().forEach((t) => t.stop()); }
  async function startRec() {
    try {
      const st = await navigator.mediaDevices.getUserMedia({ audio: true }), m = new MediaRecorder(st), part = [], r = { st, m, at: E.now(), t0: performance.now() };
      m.ondataavailable = (e) => part.push(e.data);
      m.onstop = () => { if (r.keep && part.length) send(new Blob(part, { type: m.mimeType }), "녹음", r.at); };
      m.start(); rec = r; E.playHush(); r.tick = setInterval(() => { const b = document.querySelector(".tl-rec b"); if (b) b.textContent = fmt((performance.now() - r.t0) / 1000); }, 250); E.draw();
    } catch (e) { toast("마이크를 쓸 수 없어요. 녹음한 파일을 골라주세요", { bad: true }); }
  }
  function voicePanel() {
    const file = (cap) => h("input", { type: "file", accept: "audio/*,video/*,.m4a,.mp3,.wav,.aac,.amr,.3gp", ...(cap ? { capture: "user", accept: "audio/*" } : {}), style: { display: "none" }, onchange: (e) => { const f = e.target.files[0]; e.target.value = ""; if (f) { busy = true; E.draw(); send(f, f.name.replace(/\.\w+$/, "")).finally(() => { busy = false; }); } } });
    if (busy) return [head("목소리 · 소리"), h("div", { class: "spin" }), h("p", { class: "tl-hint" }, "소리 크기를 맞추는 중이에요")];
    if (rec) return [head("녹음하는 중"), h("button", { class: "tl-rec on", onclick: () => { stopRec(true); E.stop(); busy = true; E.draw(); setTimeout(() => { busy = false; }, 9000); } }, h("i", {}), h("b", {}, "0:00"), h("span", {}, "눌러서 끝내기")), h("button", { class: "tl-auto wide", onclick: () => { stopRec(false); E.stop(); E.draw(); } }, "그만두기")];
    return [head("목소리 · 소리"), h("p", { class: "tl-hint" }, `가운데 흰 선이 있는 곳(${fmt(Math.floor(E.now()))})부터 나와요. 목소리가 나오는 동안 노래는 저절로 작아져요`),
      h("div", { class: "tl-adds" }, canRec() ? h("button", { class: "tl-addb", onclick: startRec }, h("span", {}, svg(ICON.mic)), h("div", {}, h("b", {}, "녹음하기"), h("small", {}, "화면을 보면서 말해요")))
        : h("label", { class: "tl-addb" }, h("span", {}, svg(ICON.mic)), h("div", {}, h("b", {}, "녹음하기"), h("small", {}, "폰 녹음 앱이 열려요")), file(true)),
      h("label", { class: "tl-addb" }, h("span", {}, svg(ICON.folder)), h("div", {}, h("b", {}, "소리 파일 고르기"), h("small", {}, "녹음한 파일이나 효과음")), file(false)))];
  }
  let busy = false;
  function voiceItem(v) {
    const go = (d) => E.post({ op: "voice", id: v.id, at: clamp(v.at + d, 0, 36000) });
    return [h("div", { class: "tl-name" }, h("b", {}, v.name), h("small", {}, `${fmt(v.at)}부터 ${Math.round(v.len)}초`)),
      slider("크기", { min: 0, max: 200, step: 5, value: v.vol, show: (n) => (n ? n + "%" : "꺼짐"), done: (n) => E.post({ op: "voice", id: v.id, vol: n }) }),
      h("div", { class: "tl-tools" }, E.btn("◀", "0.5초 앞으로", () => go(-0.5)), E.btn("▶", "0.5초 뒤로", () => go(0.5)), E.btn(ICON.play, "여기서 듣기", () => E.playFrom(v.at - 0.5)), E.btn(ICON.trash, "지우기", () => E.post({ op: "voice", id: v.id, del: true }, "지웠어요 · ↶로 되돌려요"), { cls: "bad" })),
      h("p", { class: "tl-hint small" }, "띠에서 끌어서 옮길 수도 있어요")];
  }

  /* ---------- 글자·스티커: 미리보기 위에서 끌고, 모서리 손잡이로 키우고 돌림 */
  let M = null;               // {key, list, i, layer}
  let PICS = null, cat = "", adding = false;
  const W0 = 760;
  const size = () => { const [a, b] = E.aspect(); return a >= b ? [W0, Math.round((W0 * b) / a)] : [Math.round((W0 * a) / b), W0]; };
  const saveMarks = (() => { let t = 0; return (nowait) => { clearTimeout(t); const m = M; if (!m) return; const f = () => E.post({ op: "put", keys: [m.key], v: { marks: m.list.map(({ el, ...o }) => o) } }, null, true); if (nowait) return f(); t = setTimeout(f, 450); m.flush = () => { clearTimeout(t); m.flush = null; return f(); }; }; })();
  function openMarks(x) { M = { key: x.s.key, list: (setOf(x.s).marks || []).map((o) => Object.assign({}, o)), i: -1 }; adding = false; drawMarks(); }
  function closeMarks() { if (!M) return; const m = M; if (m.flush) m.flush(); M = null; E.canvas().replaceChildren(); E.canvas().classList.remove("edit"); }
  function syncMarks(x) { if (!M || !x || x.s.key !== M.key) return; M.list = (setOf(x.s).marks || []).map((o) => Object.assign({}, o)); M.i = Math.min(M.i, M.list.length - 1); drawMarks(); }
  const markUrl = (o) => { const [w, hh] = size(), d = o.pic ? { pic: o.pic, s: o.s } : { text: o.text, s: o.s, st: o.st, c: o.c, f: o.f }; return media(`/api/mark.png?w=${w}&h=${hh}&d=${encodeURIComponent(JSON.stringify(d))}`); };
  function drawMarks() {
    const cv = E.canvas(); cv.classList.add("edit");
    cv.replaceChildren(...M.list.map((o, i) => {
      const img = h("img", { alt: o.text || "스티커", draggable: false }), el = h("div", { class: "tl-mark" + (i === M.i ? " on" : "") }, img);
      o.el = el; o.drawn = o.s;
      img.onload = () => { el.style.width = (img.naturalWidth / size()[0]) * 100 + "%"; put1(o); };
      img.src = markUrl(o);
      put1(o); grab(o, i, el, img);
      if (i === M.i) { el.append(h("button", { class: "del", "aria-label": "지우기", onclick: (e) => { e.stopPropagation(); drop(i); } }, "×"), h("i", { class: "rs" })); turner(o, el.querySelector(".rs")); }
      return el;
    }));
  }
  const put1 = (o) => { Object.assign(o.el.style, { left: o.x * 100 + "%", top: o.y * 100 + "%", transform: `translate(-50%,-50%) rotate(${o.r || 0}deg) scale(${o.s / o.drawn})` }); o.el.style.setProperty("--k", o.drawn / o.s); };
  function drop(i) { M.list.splice(i, 1); M.i = -1; drawMarks(); E.draw(); saveMarks(true); }
  function choose(i) { if (M.i === i) return; M.i = i; adding = false; drawMarks(); E.draw(); }
  function grab(o, i, el) {
    const ps = new Map(); let st = null, moved = false;
    const base = () => { const r = E.canvas().getBoundingClientRect(), a = [...ps.values()]; st = { r, x: o.x, y: o.y, s: o.s, a: o.r || 0, p: a.map((q) => q.slice()) }; };
    el.addEventListener("pointerdown", (e) => { if (e.target.closest(".del,.rs")) return; e.preventDefault(); e.stopPropagation(); el.setPointerCapture(e.pointerId); ps.set(e.pointerId, [e.clientX, e.clientY]); moved = false; base(); });
    el.addEventListener("pointermove", (e) => {
      if (!ps.has(e.pointerId) || !st) return; ps.set(e.pointerId, [e.clientX, e.clientY]); const a = [...ps.values()], b = st.p;
      if (a.length >= 2 && b.length >= 2) {
        const d = (q) => Math.hypot(q[1][0] - q[0][0], q[1][1] - q[0][1]) || 1, an = (q) => Math.atan2(q[1][1] - q[0][1], q[1][0] - q[0][0]);
        o.s = clamp((st.s * d(a)) / d(b), 0.3, 4); o.r = snap(st.a + ((an(a) - an(b)) * 180) / Math.PI);
      }
      const mx = a.reduce((v, q) => v + q[0], 0) / a.length - b.reduce((v, q) => v + q[0], 0) / b.length, my = a.reduce((v, q) => v + q[1], 0) / a.length - b.reduce((v, q) => v + q[1], 0) / b.length;
      if (Math.abs(mx) + Math.abs(my) > 4) moved = true; if (!moved && a.length < 2) return;
      o.x = near(clamp(st.x + mx / st.r.width, 0, 1)); o.y = near(clamp(st.y + my / st.r.height, 0, 1)); put1(o);
    });
    const up = (e) => { if (!ps.delete(e.pointerId)) return; if (ps.size) return base(); st = null; if (moved) { redo(o); saveMarks(); } if (M && M.list.indexOf(o) === i) choose(i); };
    el.addEventListener("pointerup", up); el.addEventListener("pointercancel", up);
  }
  const near = (v) => (Math.abs(v - 0.5) < 0.012 ? 0.5 : Math.round(v * 10000) / 10000);             // 가운데에 살짝 붙음
  const snap = (a) => { a = ((a + 540) % 360) - 180; const n = Math.round(a / 45) * 45; return Math.abs(a - n) < 4 ? n : Math.round(a); };
  function turner(o, e) {
    e.addEventListener("pointerdown", (ev) => {
      ev.preventDefault(); ev.stopPropagation(); e.setPointerCapture(ev.pointerId);
      const r = E.canvas().getBoundingClientRect(), cx = r.left + o.x * r.width, cy = r.top + o.y * r.height, d0 = Math.hypot(ev.clientX - cx, ev.clientY - cy) || 1, a0 = Math.atan2(ev.clientY - cy, ev.clientX - cx), s0 = o.s, r0 = o.r || 0;
      const mv = (m) => { o.s = clamp((s0 * Math.hypot(m.clientX - cx, m.clientY - cy)) / d0, 0.3, 4); o.r = snap(r0 + ((Math.atan2(m.clientY - cy, m.clientX - cx) - a0) * 180) / Math.PI); put1(o); };
      const up = () => { e.removeEventListener("pointermove", mv); e.removeEventListener("pointerup", up); e.removeEventListener("pointercancel", up); redo(o); saveMarks(); };
      e.addEventListener("pointermove", mv); e.addEventListener("pointerup", up); e.addEventListener("pointercancel", up);
    });
  }
  /** 많이 커졌으면 또렷하게 다시 받음 */
  function redo(o) { if (Math.abs(o.s / o.drawn - 1) < 0.15) return; const im = new Image(), s = o.s; im.onload = () => { if (!o.el.isConnected || o.s !== s) return; const g = o.el.querySelector("img"); o.drawn = s; g.onload = null; g.src = im.src; o.el.style.width = (im.naturalWidth / size()[0]) * 100 + "%"; put1(o); }; im.src = markUrl(o); }
  function addMark(o) { if (M.list.length >= 20) return toast("한 화면에 20개까지 넣을 수 있어요"); M.list.push(Object.assign({ x: 0.5, y: M.list.length % 2 ? 0.35 : 0.6, s: 1, r: 0 }, o)); M.i = M.list.length - 1; adding = false; drawMarks(); E.draw(); saveMarks(true); }
  function marksPanel(x) {
    if (!M || M.key !== x.s.key) { closeMarks(); openMarks(x); }
    const o = M.list[M.i], O = opt();
    if (adding) {
      if (!PICS) { api("/api/pics").then((r) => { PICS = r; if (adding) E.draw(); }).catch(fail); return [head("스티커 고르기"), h("div", { class: "spin" })]; }
      cat = cat || "꾸밈";
      const list = cat === "꾸밈" ? O.deco.map(([n, l]) => ({ n, l, u: `/api/mark.png?w=400&h=400&d=${encodeURIComponent(JSON.stringify({ pic: n }))}` })) : PICS.pics.filter((p) => p.c === cat).map((p) => ({ n: p.n, l: p.l, u: `/api/pic.png?n=${encodeURIComponent(p.n)}&s=96` }));
      return [head("스티커 고르기"), h("div", { class: "tl-pills" }, ["꾸밈", ...PICS.cats].map((c) => pill(c, c === cat, () => { cat = c; E.draw(); }))),
        h("div", { class: "tl-stk" }, list.map((p) => h("button", { "aria-label": p.l, onclick: () => addMark({ pic: p.n }) }, h("img", { src: media(p.u), loading: "lazy", alt: "" }))))];
    }
    const adds = h("div", { class: "tl-pills" }, pill("+ 글자", false, () => addMark({ text: "글자를 써요", st: "line", c: "#ffffff", f: O.fonts[0] && O.fonts[0][0] }), "acc"), pill("+ 스티커", false, () => { adding = true; E.draw(); }, "acc"), M.list.length ? h("span", { class: "tl-cnt" }, `${M.list.length}개 올렸어요`) : null);
    if (!o) return [head("글자 · 스티커"), adds, h("p", { class: "tl-hint" }, M.list.length ? "화면 위의 글자나 스티커를 누르면 옮기고 고칠 수 있어요" : "원하는 자리에 글자와 스티커를 올려요. 손가락으로 끌어서 옮기면 돼요")];
    if (o.pic) return [head("스티커"), adds, h("p", { class: "tl-hint" }, "끌어서 옮기고, 노란 손잡이로 크기와 방향을 바꿔요. 두 손가락으로도 돼요"), h("div", { class: "tl-all" }, h("button", { onclick: () => addMark({ pic: o.pic, s: o.s, r: o.r, x: clamp(o.x + 0.12, 0, 1), y: o.y }) }, "하나 더"), h("button", { onclick: () => { o.r = 0; drawMarks(); saveMarks(); } }, "똑바로"), h("button", { onclick: () => drop(M.i) }, "지우기"))];
    const ch = (k, v) => { o[k] = v; drawMarks(); E.draw(); saveMarks(); };
    let t = 0;
    const ta = h("textarea", { class: "textarea", rows: 2, value: o.text === "글자를 써요" ? "" : o.text, placeholder: "글자 쓰기", onkeydown: (e) => e.stopPropagation(), oninput: (e) => { clearTimeout(t); t = setTimeout(() => { const v = e.target.value.trim(); if (!v || !M) return; o.text = v; drawMarks(); saveMarks(); }, 260); } });
    return [head("글자"), adds, ta, h("div", { class: "tl-pills" }, O.styles.map(([k, l]) => pill(l, (o.st || "line") === k, () => ch("st", k))), h("span", { class: "sepr" }), O.fonts.map(([k, l]) => pill(l, (o.f || O.fonts[0][0]) === k, () => ch("f", k)))),
      h("div", { class: "tl-colors" }, O.colors.map((c) => h("button", { class: (o.c || "#ffffff") === c ? "on" : "", "aria-label": "글자색 " + c, style: { background: c }, onclick: () => ch("c", c) })))];
  }

  /* ---------- 노래 */
  function songMore(n, t) {
    return [slider("소리 크기", { min: 0, max: 200, step: 5, value: t.vol, show: (v) => (v ? v + "%" : "꺼짐"), live: (v) => E.trackVol(n, v), done: (v) => E.post({ op: "song", n, vol: v }) }),
      slider("노래 시작 부분", { min: 0, max: Math.max(1, Math.floor((t.dur || 60) - 10)), step: 0.5, value: t.src_start, show: (v) => fmt(v), done: (v) => E.post({ op: "song", n, start: v }).then(() => E.playFrom(E.track(n).t0, 6)) }),
      slider("전체 노래 소리", { min: 0, max: 200, step: 5, value: E.music(), show: (v) => (v ? v + "%" : "꺼짐"), done: (v) => E.post({ op: "music", vol: v }) })];
  }

  const PANELS = { tune: tunePanel, crop: cropPanel, trans: transPanel, move: movePanel, clip: clipPanel, vol: volPanel, add: addPanel, page: pagePanel, pick: pickPanel, voice: voicePanel, marks: marksPanel };
  return {
    has: (m) => m in PANELS, draw: (m, x) => PANELS[m](x).filter(Boolean), voiceItem, songMore, css,
    enter: () => { sel = []; G = null; which = 0; adding = false; }, leave: (m) => { if (m === "marks") closeMarks(); if (rec) { stopRec(false); E.stop(); } busy = false; }, syncMarks, back: () => { if (adding) { adding = false; E.draw(); return true; } return false; },
    relayout: () => { if (M) M.list.forEach((o) => o.el && put1(o)); },
  };
};

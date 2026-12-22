/* 튜토리얼: 게임처럼 어둡게 하고 누를 곳만 밝게. 손가락이 있는 곳은 진짜로 눌려서 다음 화면으로 이어짐.
   app.js가 도구(K)를 넘겨줌. 단계: sel(밝게 할 곳) · t(제목) · d(설명) · act(직접 누르는 곳, 맨 마지막 단계만) */
window.MakeTour = (K) => {
  "use strict";
  const { h, LS, S } = K, PC = K.isPC;
  const q = (s) => document.querySelector(s), has = (s) => !!q(s);
  const byText = (s, t) => () => [...document.querySelectorAll(s)].find((x) => x.textContent.includes(t));
  const TOURS = {
    /* ---- 시작 */
    welcome: { ch: "시작", need: ".classcard", steps: [
      { t: "반가워요!", d: "사진만 올리면 우리 반 영상이 만들어져요. 누를 곳을 하나씩 알려드릴게요." },
      { sel: ".classcard", t: "우리 반 적기", d: "반 이름과 아이들 이름을 적어주세요. 한 번만 적으면 다음 영상에도 저절로 들어가요.", go: "적어볼게요" },
    ] },
    period: { ch: "시작", need: ".startcard", steps: [
      { sel: ".rangebox", t: "사진 기간 고르기", d: "시작하는 날과 끝나는 날을 차례로 눌러요. '최근 3개월' 같은 버튼을 눌러도 돼요." },
      { sel: ".startcard .btn.pri", t: "다 골랐으면 시작하기", d: "기간 밖에 찍은 사진은 섞이지 않게 따로 모아둬요.", go: "골라볼게요" },
    ] },
    /* ---- 사진 */
    photos0: { ch: "1 사진", need: ".filebtn", when: () => !has(".group"), steps: [
      { sel: () => (PC() ? "#railNav" : "#tabs"), t: "다섯 걸음이면 끝", d: "사진 → 아이 → 구성 → 노래 → 완성. 왼쪽부터 차례대로 하면 돼요." },
      { sel: () => (PC() ? "#railQr:not(.hidden)" : null), t: "폰으로도 똑같이", d: "같은 와이파이에서 폰 카메라로 찍으면, 폰에서 이어서 할 수 있어요." },
      { sel: ".filebtn", act: true, t: "사진 올리기", d: "눌러서 사진을 한꺼번에 골라주세요. 정리는 PC가 해요." },
    ] },
    wait: { ch: "1 사진", need: "#ancard", steps: [
      { sel: "#ancard", t: "PC가 정리하고 있어요", d: "같은 활동끼리 묶고, 얼굴과 잘 나온 사진을 찾는 중이에요. 이제 폰은 꺼도 돼요.", go: "알겠어요" },
    ] },
    photosUp: { ch: "1 사진", need: ".upnext", steps: [
      { sel: ".readycard", t: "사진이 준비됐어요", d: "더 올려도 돼요. 이미 올린 사진은 알아서 건너뛰어요." },
      { sel: ".draftbtn", t: "급할 때는 초안부터", d: "나머지를 전부 자동으로 두고 한 편 먼저 만들어 볼 수 있어요." },
      { sel: ".upnext", act: true, t: "다음으로 가기", d: "여기를 눌러 활동별로 묶은 사진을 보러 가요." },
    ] },
    photos: { ch: "1 사진", need: ".group", steps: [
      { sel: ".todo", t: "먼저 할 일", d: "비슷하거나 흐린 사진이 있으면 여기 떠요. 하나씩 보면서 고르면 돼요." },
      { sel: ".group", act: true, t: "활동에 이름 붙이기", d: "같은 활동끼리 묶어뒀어요. 하나 눌러볼까요?" },
    ] },
    group: { ch: "1 사진", sheet: true, need: "#sheet .field", steps: [
      { sel: "#sheet .field", t: "이름 고르기", d: "맞는 이름이 있으면 누르고, 없으면 직접 적어요. 영상에 제목으로 나와요." },
      { sel: "#sheet .pgrid", t: "사진 고르기", d: "사진을 누르면 크게 보여요. 거기서 빼거나 크게 보여주기를 골라요." },
      { sel: () => q("#sheet .sh [aria-label=닫기]"), t: "다 했으면 닫기", d: "저장은 저절로 돼요. 다른 활동도 같은 방법으로 하면 돼요.", go: "해볼게요" },
    ] },
    photosNext: { ch: "1 사진", need: ".next", when: () => done("group") && has(".group"), steps: [
      { sel: ".next", t: "다음 단계는 여기", d: "이름을 붙였으면 맨 아래에서 다음으로 가요. 안 붙인 활동은 날짜로 나와요.", go: "알겠어요" },
    ] },
    /* ---- 아이 */
    kids0: { ch: "2 아이", need: ".rostercard", steps: [
      { sel: ".rostercard", t: "반 명단부터", d: "이름을 적어두면 얼굴마다 눌러서 고를 수 있어요.", go: "적어볼게요" },
    ] },
    kids: { ch: "2 아이", need: ".fc3", steps: [
      { sel: ".fc3", t: "같은 얼굴끼리 모았어요", d: "한 칸이 한 아이예요. 같은 아이가 두 칸이면 같은 이름을 고르면 합쳐져요." },
      { sel: ".metabar .btn", act: true, t: "차례로 이름 붙이기", d: "누르면 이름 없는 얼굴을 하나씩 보여줘요." },
    ] },
    name: { ch: "2 아이", sheet: true, need: "#sheet .pfaces", steps: [
      { sel: "#sheet .pfaces", t: "이 친구는 누구예요?", d: "같은 아이로 보이는 얼굴들이에요." },
      { sel: "#sheet .namechips", t: "이름 누르기", d: "고르면 바로 다음 얼굴이 나와요." },
      { sel: byText("#sheet .btn", "선생님"), t: "선생님이나 어른이면", d: "여기를 눌러요. 아이 이름 목록에서 빠져요. 모르겠으면 옆 버튼으로 넘어가요.", go: "해볼게요" },
    ] },
    kcheck: { ch: "2 아이", need: ".fair", steps: [
      { sel: ".fair", t: "골고루 나오는지", d: "'적게 나와요'가 붙은 아이를 누르면 그 아이 사진을 더 크게 보여줄 수 있어요." },
      { sel: ".next:not(.upnext)", act: true, t: "다음은 구성", d: "눌러서 영상이 어떻게 짜였는지 보러 가요." },
    ] },
    /* ---- 구성 */
    story: { ch: "3 구성", need: ".storyhero", steps: [
      { sel: ".shpic", t: "바로 보기", d: "▶를 누르면 영상을 만들지 않아도 사진과 노래가 이어서 나와요." },
      { sel: ".tlopen", t: "영상 편집", d: "시간, 색감, 글자, 스티커를 직접 만지고 싶을 때만 써요. 안 해도 괜찮아요." },
      { sel: ".actlist .acth", act: true, t: "활동 펼치기", d: "달별로 묶은 활동이에요. 하나 눌러볼까요?" },
    ] },
    slides: { ch: "3 구성", need: ".actbox.open .sl", steps: [
      { sel: ".actbox.open .sl", act: true, t: "화면 누르기", d: "이 활동에 나오는 화면들이에요. 눌러서 자막을 넣어봐요." },
    ] },
    slide: { ch: "3 구성", sheet: true, need: "#sheet .sugg", steps: [
      { sel: () => q("#sheet .sugg").closest(".field"), t: "자막 넣기", d: "직접 적거나, 아래 추천을 누르면 바로 들어가요." },
      { sel: "#sheet .actions", t: "다르게 보여주기", d: "크게 보여주기, 4컷에 넣기, 빼기도 여기서 해요.", go: "해볼게요" },
    ] },
    timeline: { ch: "영상 편집", sheet: true, need: ".tl-clip", when: () => !has(".tl.playing"), pre: () => { const c = [...document.querySelectorAll(".tl-clip")].find((x) => x.style.backgroundImage); if (c && !find(".tl-handle:not(.hidden)")) c.click(); }, steps: [
      { sel: ".tl-play", t: "재생", d: "사진과 노래를 이어서 보여줘요. 다시 누르면 멈춰요." },
      { sel: ".tl-scr", t: () => (PC() ? "마우스 휠로 움직이기" : "손가락으로 밀기"), d: () => "가운데 흰 선에 온 화면이 노랗게 골라져요. " + (PC() ? "화면을 바로 눌러도 돼요." : "두 손가락으로 벌리면 넓어져요.") },
      { sel: ".tl-handle:not(.hidden)", t: "노란 손잡이", d: "끌면 이 화면이 더 오래 나와요. 아래 −, + 를 눌러도 돼요." },
      { sel: ".tl-tools", t: "도구 줄", d: "자막, 글자·스티커, 색감, 자르기, 전환이 여기 있어요. 옆으로 밀면 더 나와요." },
      { sel: ".tl-plus", t: "더 넣기", d: "빼 둔 사진, 글자만 있는 화면, 목소리를 넣을 수 있어요." },
      { sel: () => (has(".tl-cut") ? ".tl-row.songs" : "#none"), t: "노래 띠", d: "색이 바뀌는 곳의 흰 막대를 끌면, 노래가 바뀌는 곳이 옮겨져요." },
      { sel: "[data-b=undo]", t: "잘못 눌러도 괜찮아요", d: "여기를 누르면 하나씩 되돌아가요. 마음껏 만져보세요.", go: "해볼게요" },
    ] },
    /* ---- 노래 */
    music0: { ch: "4 노래", need: "#ytUrl", steps: [
      { t: "노래는 4~5곡", d: "안 골라도 괜찮아요. 받아둔 노래가 있으면 어울리는 곡을 알아서 넣어요." },
      { sel: () => q("#ytUrl").closest(".card"), t: "주소가 있으면", d: "유튜브 주소를 붙여넣고 '받기'를 눌러요." },
      { sel: "#ytCard", t: "이름으로 찾기", d: "아는 노래면 이름을 적어서 찾아요." },
      { sel: "#recCard", t: "추천에서 고르기", d: "활동과 계절에 맞는 동요예요. '찾기'를 누르면 들어보고 넣을 수 있어요.", go: "알겠어요" },
    ] },
    music1: { ch: "4 노래", need: ".songedit", steps: [
      { sel: () => q(".song .tt") && q(".song .tt").closest(".song"), t: "노래 하나 누르면", d: "들어보고, 어디부터 나올지 정할 수 있어요." },
      { sel: ".songedit", t: "순서 바꾸기와 빼기", d: "여기를 누르면 화살표와 빼기 버튼이 나와요. 길이는 영상에 맞춰 저절로 줄어요.", go: "알겠어요" },
    ] },
    /* ---- 완성 */
    make: { ch: "5 완성", need: "#checkl", when: () => S.makeSeg !== "style", steps: [
      { sel: "#checkl", t: "보내기 전 확인", d: "빠진 게 있으면 여기 떠요. 눌러서 바로 고칠 수 있어요." },
      { sel: ".seg.big", t: "꾸미기", d: "테마, 제목, 마무리 인사는 '꾸미기'에서 바꿔요." },
      { sel: "#makeBtn", t: "영상 만들기", d: "준비됐으면 이 버튼이에요. PC가 만드는 동안 폰은 꺼도 돼요.", go: "알겠어요" },
    ] },
    style: { ch: "5 완성", need: ".themes", when: () => S.makeSeg === "style", steps: [
      { sel: ".pv", t: "바로바로 보여요", d: "아래에서 바꾸면 이 그림도 바로 바뀌어요." },
      { sel: ".themes", t: "테마", d: "처음 골라진 '카드+사진'도 충분히 예뻐요. 마음에 드는 걸로 눌러보세요." },
      { sel: "textarea[data-k=ending]", t: "마무리 인사", d: "부모님께 드리는 말이에요. 보내기 전에 꼭 한 번 읽어주세요.", go: "알겠어요" },
    ] },
    send: { ch: "5 완성", need: ".out", when: () => S.makeSeg !== "style", steps: [
      { sel: ".out", t: "영상이 완성됐어요!", d: "▶를 눌러 처음부터 끝까지 한 번 봐주세요. 이름이 틀린 아이가 없는지도요." },
      { sel: ".out a.btn", t: () => (PC() ? "컴퓨터에 저장" : "폰에 저장"), d: () => (PC() ? "누르면 컴퓨터 다운로드 폴더에 저장돼요." : "누르면 폰에 저장돼요.") },
      { t: "카톡으로 보내기", d: () => (PC() ? "PC 카톡 단톡방에 저장한 영상 파일을 끌어다 놓으면 돼요." : "단톡방에서 + → 파일 → 방금 저장한 영상을 골라요. '앨범'이 아니라 '파일'로 보내야 화질이 그대로예요."), go: "다 배웠어요" },
    ] },
  };
  /* 다시 보기에서 고르는 단원 */
  const CHAPTERS = [["사진", "올리기, 활동 이름, 사진 고르기", ["photos0", "wait", "photosUp", "photos", "group", "photosNext"], () => K.go("photos")],
    ["아이", "얼굴에 이름 붙이기, 골고루 확인", ["kids0", "kids", "name", "kcheck"], () => K.go("kids")],
    ["구성", "바로 보기, 자막 넣기", ["story", "slides", "slide"], () => K.go("story")],
    ["영상 편집", "시간, 도구, 더 넣기", ["timeline"], () => K.timeline()],
    ["노래", "찾기, 순서 바꾸기", ["music0", "music1"], () => K.go("music")],
    ["완성", "영상 만들기, 카톡으로 보내기", ["make", "send"], () => K.goMake("make")],
    ["꾸미기", "테마, 제목, 마무리 인사", ["style"], () => K.goMake("style")]];

  let cur = null, timer = 0, root = null, watch = 0, gone = 0, y0 = 0, shown = 0;
  const done = (k) => LS.get("tour_" + k, "") === "1" || LS.get("tour_off", "") === "1";
  const mark = (k) => LS.set("tour_" + k, "1");
  const txt = (v) => (typeof v === "function" ? v() : v);
  const find = (sel) => {
    const s = txt(sel), el = typeof s === "string" ? q(s) : s;
    if (!el || !el.isConnected) return null;
    const r = el.getBoundingClientRect();
    return r.width > 4 && r.height > 4 ? el : null;
  };
  function soon(ms) { clearTimeout(timer); timer = setTimeout(check, ms || 600); }
  function check() {
    if (cur || !S.st || document.hidden) return;
    const key = K.sheetKey();                        // null: 창 없음, "": 튜토리얼이 없는 창
    if (key !== null) { const T = TOURS[key]; if (T && !done(key) && find(T.need)) { if (T.when && !T.when()) soon(900); else start(key); } return; }
    if (S.up) return;
    const list = !S.st.folder ? ["welcome", "period"] : { photos: ["photos0", "wait", "photosUp", "photos", "photosNext"], kids: ["kids0", "kids", "kcheck"], story: ["slides", "story"], music: ["music0", "music1"], make: ["style", "send", "make"] }[S.tab] || [];
    const k = list.find((x) => !done(x) && find(TOURS[x].need) && (!TOURS[x].when || TOURS[x].when()));
    if (k) start(k);
  }
  function start(k) {
    if (TOURS[k].pre) TOURS[k].pre();
    const steps = TOURS[k].steps.filter((st) => !st.sel || find(st.sel));
    if (!steps.length) { mark(k); return; }
    cur = { k, steps, i: 0 }; y0 = window.scrollY; gone = 0;
    root = h("div", { class: "tour", role: "dialog", "aria-label": "튜토리얼" }, h("div", { class: "tour-blk", onclick: tap }), h("div", { class: "tour-hole none" }),
      h("div", { class: "tour-hand hidden", html: '<svg viewBox="0 0 48 48"><path d="M19 6.5c-2 0-3.5 1.6-3.5 3.6V27l-2.6-2.7c-1.5-1.5-3.9-1.5-5.3 0-1.3 1.3-1.4 3.4-.2 4.9l8.8 11.3c1.9 2.4 4.7 3.8 7.8 3.8h7.2c5.3 0 9.6-4.3 9.6-9.6v-9.2c0-2-1.6-3.5-3.5-3.5-.8 0-1.6.3-2.2.8-.4-1.6-1.8-2.8-3.5-2.8-.9 0-1.7.3-2.3.9-.5-1.5-1.9-2.6-3.5-2.6-.7 0-1.4.2-1.9.6v-9.7c0-2-1.6-3.6-3.6-3.6z" fill="#fff" stroke="#3a2a20" stroke-width="2.4" stroke-linejoin="round"/></svg>' }), h("div", { class: "tour-tip", "aria-live": "polite" }));
    document.body.appendChild(root);
    requestAnimationFrame(() => root && root.classList.add("on"));
    window.addEventListener("resize", place); window.addEventListener("scroll", place, { passive: true }); document.addEventListener("keydown", key, true);
    watch = setInterval(() => {                      // 화면이 다시 그려져도 밝은 곳이 따라가게. 사라지면 조용히 닫음
      const st = cur && cur.steps[cur.i]; if (!st) return;
      if (st.sel && !find(st.sel)) { if (++gone > 2) { close(); soon(700); } } else { gone = 0; place(); }
    }, 300);
    show();
  }
  function show() {
    const st = cur.steps[cur.i], el = st.sel ? find(st.sel) : null, tip = root.querySelector(".tour-tip"), last = cur.i === cur.steps.length - 1;
    tip.replaceChildren(h("div", { class: "mas", html: '<svg viewBox="0 0 56 56"><circle cx="28" cy="30" r="22" fill="#ff8a5c"/><circle cx="28" cy="30" r="22" fill="url(#tg)" opacity=".35"/><defs><radialGradient id="tg" cx=".35" cy=".3"><stop offset="0" stop-color="#fff"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></radialGradient></defs><path d="M16 12l5 7M40 12l-5 7" stroke="#ff8a5c" stroke-width="5" stroke-linecap="round"/><circle cx="20.5" cy="28" r="3.2" fill="#3a2a20"/><circle cx="35.5" cy="28" r="3.2" fill="#3a2a20"/><circle cx="21.6" cy="26.8" r="1" fill="#fff"/><circle cx="36.6" cy="26.8" r="1" fill="#fff"/><path d="M22.5 35.5c3 3.2 8 3.2 11 0" fill="none" stroke="#3a2a20" stroke-width="2.6" stroke-linecap="round"/><circle cx="15" cy="34" r="3.2" fill="#ff5f7e" opacity=".55"/><circle cx="41" cy="34" r="3.2" fill="#ff5f7e" opacity=".55"/></svg>' }),
      h("div", { class: "grow" }, h("div", { class: "tch" }, TOURS[cur.k].ch, cur.steps.length > 1 ? h("span", {}, `${cur.i + 1}/${cur.steps.length}`) : null), h("h4", {}, txt(st.t)), h("p", {}, txt(st.d)),
        h("div", { class: "ft" }, h("button", { class: "skip", onclick: (e) => { e.stopPropagation(); quit(); } }, "그만 볼래요"), h("span", { class: "grow" }),
          st.act ? h("button", { class: "skip", onclick: (e) => { e.stopPropagation(); end(); } }, "나중에") : null,
          h("button", { class: "go", onclick: (e) => { e.stopPropagation(); if (early()) return; st.act ? act() : next(); } }, st.act ? "눌러 보기" : st.go || (last ? "알겠어요" : "다음")))),
      h("i", { class: "arr" }));
    pop(tip); shown = performance.now();
    if (el && !el.closest(".tl")) {
      const r = el.getBoundingClientRect();
      if (r.top < 70 || r.bottom > window.innerHeight - 90) el.scrollIntoView({ block: r.height > window.innerHeight * 0.55 ? "start" : "center", behavior: Math.abs(r.top) > window.innerHeight * 1.5 ? "auto" : "smooth" });
    }
    place();
  }
  const pop = (tip) => { tip.classList.remove("pop"); void tip.offsetWidth; tip.classList.add("pop"); };
  function place() {
    if (!cur || !root) return;
    const st = cur.steps[cur.i], el = st.sel ? find(st.sel) : null;
    const hole = root.querySelector(".tour-hole"), tip = root.querySelector(".tour-tip"), hand = root.querySelector(".tour-hand"), arr = tip.querySelector(".arr");
    const vw = window.innerWidth, vh = window.innerHeight, tw = tip.offsetWidth, th = tip.offsetHeight;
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
    hand.classList.toggle("hidden", !st.act);
    if (st.act) Object.assign(hand.style, { left: Math.min(vw - 52, x + w * 0.62) + "px", top: Math.min(vh - 52, y + hgt * 0.45) + "px" });
  }
  /* 밝은 곳을 누르면 진짜로 눌림. 어두운 곳을 누르면 설명은 다음으로, 직접 누르는 단계에서는 다시 짚어줌 */
  const early = () => performance.now() - shown < 250;       // 연달아 두 번 눌려도 한 단계만
  function tap(e) {
    if (early()) return;
    const st = cur.steps[cur.i];
    if (!st.act) return next();
    const r = root.querySelector(".tour-hole").getBoundingClientRect();
    if (e.clientX >= r.left && e.clientX <= r.right && e.clientY >= r.top && e.clientY <= r.bottom) act(); else pop(root.querySelector(".tour-tip"));
  }
  function act() { const el = find(cur.steps[cur.i].sel); mark(cur.k); close(); if (el) el.click(); soon(700); }
  function next() { if (cur.i < cur.steps.length - 1) { cur.i++; gone = 0; show(); } else end(); }
  function close() {
    clearInterval(watch); window.removeEventListener("resize", place); window.removeEventListener("scroll", place); document.removeEventListener("keydown", key, true);
    const r = root; root = null; cur = null; if (r) { r.classList.remove("on"); r.style.pointerEvents = "none"; setTimeout(() => r.remove(), 220); }
  }
  function end() { const y = y0; mark(cur.k); close(); if (K.sheetKey() === null) window.scrollTo({ top: y, behavior: "smooth" }); soon(900); }
  function quit() { Object.keys(TOURS).forEach(mark); close(); K.toast("튜토리얼을 껐어요. 왼쪽 위 이름 → 설정 · 도움말에서 다시 볼 수 있어요", { ms: 4000 }); }
  function key(e) {
    if (!cur || !["Enter", " ", "ArrowRight", "Escape"].includes(e.key)) return;
    e.preventDefault(); e.stopPropagation();
    if (e.key === "Escape") return quit();
    cur.steps[cur.i].act ? act() : next();
  }
  function replay(i) {
    LS.set("tour_off", "");
    if (i === undefined) { Object.keys(TOURS).forEach((k) => LS.set("tour_" + k, "")); K.go("photos"); } else { CHAPTERS[i][2].forEach((k) => LS.set("tour_" + k, "")); CHAPTERS[i][3](); }
    soon(900);
  }
  document.addEventListener("visibilitychange", () => { if (!document.hidden) soon(); });
  return { soon, replay, chapters: CHAPTERS.map(([t, d]) => [t, d]), active: () => !!cur };
};

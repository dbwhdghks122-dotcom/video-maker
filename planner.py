"""구성 엔진: 사진 전부를 사진 수에 맞는 자연스러운 길이(보통 7~9분, 또는 정한 길이)에 단독/4컷으로 배치하고, 노래 구간을 활동 경계에 맞춘다."""
import math, datetime
import numpy as np

import core, groups, songs

INTRO = 6.0
MONTH_CARD = 2.8              # '10월' 표지 길이
AUTO_PER_PHOTO = 1.5          # 사진 300장 ≈ 8분 (크게 2할 · 4컷 8할 정도)
AUTO_MIN, AUTO_MAX = 420.0, 540.0   # 자동 길이: 7~9분


def fmt_s(x):
    x = int(round(x))
    return f"{x // 60}분 {x % 60}초" if x >= 60 else f"{x}초"
XF = 1.4             # 노래 사이 겹치는 시간
DBASE = {"single": 3.4, "c2": 3.9, "c3": 4.2, "c4": 4.6, "card": 4.6}
TEMPO = {"slow": 1.15, "normal": 1.0, "fast": 0.8}   # 장면 템포 (빠르게 ≈ 사진 한 장 2.5~3초)
CLIP_MAX = 5.5
MIN_SCALE, MAX_SCALE = 0.72, 1.6
MIN_SLIDE = 2.0


def _dt(it):
    return datetime.datetime.fromisoformat(it["date"])


def kid_index(data, pr):
    """item_id → {아이이름: 얼굴}"""
    names = core.cluster_names(data, pr)
    ex = set(pr.get("excluded", []))
    out = {}
    for f in data["faces"]:
        n = names.get(f["cluster"])
        if n and n != core.ADULT and f["uid"] not in ex and f.get("t") is None:
            cur = out.setdefault(f["item"], {})
            if n not in cur or f["box"][2] * f["box"][3] > cur[n]["box"][2] * cur[n]["box"][3]:
                cur[n] = f
    return out


def faces_of(data):
    out = {}
    for f in data["faces"]:
        out.setdefault(f["item"], []).append(f)
    return out


def base_score(it, fl):
    if it["kind"] == "video":
        return 0.0
    big = max([f["box"][2] * f["box"][3] for f in fl] or [0])
    prom = min(1.0, big / 0.025)
    n = len(fl)
    crowd = 1.0 if 1 <= n <= 3 else 0.6 if n <= 6 else 0.35 if n else 0.25
    sharp = min(1.0, it.get("sharp", 100) / 250)
    return 0.5 * prom + 0.3 * crowd + 0.2 * sharp


ASPECT_R = {"16:9": 16 / 9, "4:3": 4 / 3, "1:1": 1.0, "3:4": 3 / 4, "9:16": 9 / 16}


KID_TN_DAYS = 120         # 이보다 긴 기간이면 '아이별 그때 · 지금'을 저절로 넣음
KID_TN_DUR = 5.6          # 한 화면(아이 3~4명) 보여주는 시간


def kid_then_now(its, kidx, order, per):
    """아이마다 처음 무렵 / 마지막 무렵에서 얼굴이 가장 잘 나온 사진 한 장씩. 한 화면에 per명."""
    cells = []
    for name in order:
        fs = sorted(((it, kidx[it["id"]][name]) for it in its if it["kind"] == "photo" and name in kidx.get(it["id"], {})), key=lambda x: x[0]["date"])
        if not fs:
            continue

        def good(x):
            it, f = x
            bx = f["box"]
            cut = bx[0] < 0.01 or bx[1] < 0.01 or bx[0] + bx[2] > 0.99 or bx[1] + bx[3] > 0.99
            return min(0.22, math.sqrt(bx[2] * bx[3])) * min(1.0, f.get("fsharp", 50) / 60) * f.get("score", 1) / max(1, len(kidx[it["id"]])) ** 0.3 * (0.5 if cut else 1)
        d0, d1 = _dt(fs[0][0]), _dt(fs[-1][0])
        w = max(14, (d1 - d0).days * 0.25)
        a = max((x for x in fs if (_dt(x[0]) - d0).days <= w), key=good)
        z = max((x for x in fs if (d1 - _dt(x[0])).days <= w), key=good)
        da, dz = _dt(a[0]), _dt(z[0])
        if (dz - da).days < 21:             # 한때만 나온 아이도 빠지지 않게 한 장으로
            a, z = None, max(fs, key=good)
        same = a and (da.year, da.month) == (dz.year, dz.month)
        lab = lambda d: f"{d.month}.{d.day}" if same else f"{d.month}월"
        cells.append({"name": name, "a": a and {"it": a[0], "box": a[1]["box"]}, "b": {"it": z[0], "box": z[1]["box"]},
                      "la": lab(da) if a else "", "lb": lab(_dt(z[0]))})
    if not any(c["a"] for c in cells):
        return []
    n = math.ceil(len(cells) / per)
    cut = [round(len(cells) * i / n) for i in range(n + 1)]
    return [{"kids": cells[cut[i]:cut[i + 1]], "dur": KID_TN_DUR} for i in range(n)]


def auto_aspect(items):
    """사진 모양에 가장 잘 맞는 화면 (빈 곳이 가장 적은 것). 가로 4:3 사진이 많으면 4:3."""
    rs = [it["w"] / it["h"] for it in items if it.get("w") and it.get("h")]
    if not rs:
        return "16:9"
    best, bs = "16:9", 9.0
    for k, c in ASPECT_R.items():
        waste = sum(1 - min(r, c) / max(r, c) for r in rs) / len(rs)
        if waste < bs - 1e-6:
            best, bs = k, waste
    return best


def plan(folder, data, scene, pr):
    style = pr["style"]
    story = style.get("theme") == "story"
    tf = TEMPO.get(style.get("tempo") or "normal", 1.0)
    D = {k: v * tf for k, v in DBASE.items()}
    G = groups.build(data, scene, pr)
    icfg = pr.get("items", {})
    privacy = {k: v for k, v in (pr.get("privacy") or {}).items() if v in ("out", "blur")}
    kidx_all = kid_index(data, pr)
    # 초상권: "out" 아이가 나온 사진은 빼고, "blur" 아이는 얼굴을 가림. 크레딧·통계에서는 둘 다 뺌
    out_ids = {iid for iid, d in kidx_all.items() if any(privacy.get(n) == "out" for n in d)}
    blur = {}
    for iid, d in kidx_all.items():
        bx = [f["box"] for n, f in d.items() if privacy.get(n) == "blur"]
        if bx and iid not in out_ids:
            blur[iid] = bx
    kidx = {iid: {n: f for n, f in d.items() if n not in privacy} for iid, d in kidx_all.items()}
    fidx = faces_of(data)
    warnings = []

    # ---------- 노래
    S = []
    for s in pr.get("songs", []):
        m = songs.get(s["id"])
        if not m:
            continue
        p = songs.prepared(s["id"])
        start = float(min(max(0.0, s.get("start", 0.0)), max(0.0, p["dur"] - 10)))
        S.append({"id": s["id"], "title": m["title"], "wav": p["wav"], "dur": p["dur"], "start": start,
                  "L": p["dur"] - start, "beats": p["beats"], "energy": p["energy"], "bpm": p.get("bpm")})
    music_total = sum(s["L"] for s in S) - XF * max(0, len(S) - 1)

    # ---------- 엔딩 길이
    kids_all = sorted({n for d in kidx.values() for n in d})
    roster = [r for r in pr.get("roster", []) if r in kids_all]
    kids_order = roster + [k for k in kids_all if k not in roster]
    credits = max(6.5, 3.0 + 0.42 * len(kids_order)) if (style.get("credits", True) and kids_order) else 0.0
    message = 8.0 if style.get("ending", "").strip() else 0.0
    # 1년 모음: '그때와 지금' (처음 단체 사진 ↔ 마지막 단체 사진)
    then_now = None
    tn = style.get("then_now") or {}
    if tn.get("a") and tn.get("b"):
        byp = {it["path"]: it for it in data["items"]}
        a_, b_ = byp.get(tn["a"]), byp.get(tn["b"])
        if a_ and b_:
            then_now = {"a": a_, "b": b_, "dur": 6.5, "la": f"{_dt(a_).month}월", "lb": f"{_dt(b_).month}월"}
    # ---------- 넣을 사진
    active = []
    hidden_out = 0
    for g in G:
        its = [it for it in g["active"] if not (it["kind"] == "video" and not style.get("videos", True))]
        n0 = len(its)
        its = [it for it in its if it["id"] not in out_ids]
        hidden_out += n0 - len(its)
        active.append(its)
    photos_n = sum(1 for its in active for it in its if it["kind"] == "photo")
    clips = [it for its in active for it in its if it["kind"] == "video"]
    clip_time = sum(min(CLIP_MAX, max(3.0, it.get("dur", 4) - 0.3)) for it in clips)
    if photos_n + len(clips) == 0:
        return {"empty": True, "groups": G, "songs": S, "warnings": ["사진이 없어요"], "total": 0, "slides": []}
    asp = style.get("aspect") or "16:9"
    auto_asp = auto_aspect([it for its in active for it in its])
    if asp == "auto":
        asp = auto_asp

    # ---------- 아이별 그때 · 지금 (기간이 길면 저절로)
    kid_tn, want = [], style.get("kid_tn")
    if want is None:
        ds = [it["date"] for its in active for it in its]
        want = (datetime.datetime.fromisoformat(max(ds)) - datetime.datetime.fromisoformat(min(ds))).days >= KID_TN_DAYS
    if want and kids_order:
        kid_tn = kid_then_now([it for its in active for it in its], kidx, kids_order, 4 if ASPECT_R.get(asp, 1.78) >= 1.0 else 3)
        if not kid_tn and style.get("kid_tn"):
            warnings.append("'아이별 그때 · 지금'은 사진 기간이 3주보다 길어야 나와요.")
    E = credits + message + (then_now["dur"] if then_now else 0.0) + sum(p["dur"] for p in kid_tn)

    # ---------- 영상 길이: 기본은 '사진 수'로 자연스럽게 (사진 전부 넣기 → 보통 7~9분)
    auto = bool(style.get("auto_len", True))
    target = float(style.get("target") or 0)
    n_cards = 0
    if style.get("months", True):
        ms = {(_dt(its[0]).year, _dt(its[0]).month) for its in active if its}
        n_cards = len(ms) if len(ms) > 1 else 0
    if auto:
        natural = INTRO + E + photos_n * AUTO_PER_PHOTO + clip_time + n_cards * MONTH_CARD
        lo = min(AUTO_MIN, INTRO + E + photos_n * D["single"] + clip_time)   # 사진이 적으면 억지로 늘리지 않음
        if style.get("year"):   # 1년 모음: 정해진 길이 없이 고른 사진 수만큼
            T = max(90.0, min(1500.0, natural))
        else:
            T = min(AUTO_MAX, max(lo, natural))
    elif target <= 0:
        T = (music_total - 2.5) if S else INTRO + E + photos_n * AUTO_PER_PHOTO + clip_time
    else:
        T = target
    fill_max = INTRO + E + photos_n * D["single"] * 1.6 + clip_time   # 사진으로 채울 수 있는 최대 길이
    if S and (auto or target > 0) and music_total < T - 1 and fill_max > music_total:
        warnings.append(f"노래가 {fmt_s(T - music_total)} 모자라요. 곡을 하나 더 넣어주세요. "
                        f"지금은 노래 길이({fmt_s(music_total)})에 맞춰서 만들어요.")
        T = music_total - 2.5  # 마지막 곡이 끝나기 전에 부드럽게 마무리
    if not S:
        warnings.append("노래를 넣으면 노래에 맞춰 사진이 넘어가요.")
    B = max(30.0, T - INTRO - E)

    # 점수 (공평 가산점: 사진이 적은 아이일수록)
    kid_photo_cnt = {}
    for its in active:
        for it in its:
            for k in kidx.get(it["id"], {}):
                kid_photo_cnt[k] = kid_photo_cnt.get(k, 0) + 1
    avg_cnt = np.mean(list(kid_photo_cnt.values())) if kid_photo_cnt else 1
    score = {}
    for its in active:
        for it in its:
            kb = sum(0.25 * min(2.0, avg_cnt / max(1, kid_photo_cnt[k])) for k in kidx.get(it["id"], {}))
            score[it["id"]] = base_score(it, fidx.get(it["id"], [])) + min(0.4, kb * 0.3)

    # ---------- 4컷 개수 정하기
    all_single = photos_n * D["single"] + clip_time
    # 이미 꾸민 카드(GPT 등)는 자르거나 4컷에 넣지 않고 한 장으로
    card_paths = {it["path"] for its in active for it in its
                  if it["kind"] == "photo" and icfg.get(it["path"], {}).get("card", it.get("card", False))}
    pinned = {p for p, v in icfg.items() if v.get("single") is True} | card_paths
    nopin = {p for p, v in icfg.items() if v.get("single") is False} - card_paths
    caps = []
    for its in active:
        ph = [it for it in its if it["kind"] == "photo"]
        free = [it for it in ph if it["path"] not in pinned]
        n = len(ph)
        keep = 0 if n < 5 else max(1, round(0.12 * n))
        keep = max(0, keep - sum(1 for it in ph if it["path"] in pinned))
        caps.append(max(0, (len(free) - keep) // 4) if len(free) >= 4 else 0)
    forced_c = [sum(1 for it in its if it["path"] in nopin) for its in active]
    need = all_single - B
    C = max(0, math.ceil(need / (4 * D["single"] - D["c4"]))) if need > 0 else 0
    C = max(C, sum(math.ceil(f / 4) for f in forced_c))
    if C > sum(caps):  # 사진이 아주 많으면 단독을 줄여서라도 묶기
        caps = [max(0, (sum(1 for it in its if it["kind"] == "photo" and it["path"] not in pinned)) // 4) for its in active]
        if C > sum(caps):
            C = sum(caps)
    cg = [0] * len(active)
    if C > 0 and sum(caps) > 0:
        raw = [C * c / sum(caps) for c in caps]
        cg = [min(caps[i], int(math.floor(r))) for i, r in enumerate(raw)]
        for i in sorted(range(len(active)), key=lambda i: -(raw[i] - math.floor(raw[i]))):
            if sum(cg) >= C:
                break
            if cg[i] < caps[i]:
                cg[i] += 1
        for i in range(len(active)):
            cg[i] = max(cg[i], min(caps[i], math.ceil(forced_c[i] / 4)))

    # 카드+사진: 사진이 5장 이상인 활동은 맨 앞에 4컷 꾸민 카드 한 장 (이미 만든 카드가 있으면 그걸로)
    if story:
        for gi, its in enumerate(active):
            ph = [it for it in its if it["kind"] == "photo"]
            if any(it["path"] in card_paths for it in ph):
                continue
            if sum(1 for it in ph if it["path"] not in pinned) >= 5:
                cg[gi] = max(cg[gi], 1)

    # ---------- 활동마다 단독/4컷 나누기
    slides = []
    single_cnt = {}
    group_plan = []
    for gi, (g, its) in enumerate(zip(G, active)):
        ph = [it for it in its if it["kind"] == "photo"]
        m = 4 * cg[gi]
        must_c = [it for it in ph if it["path"] in nopin]
        must_s = [it for it in ph if it["path"] in pinned]
        fixed = {it["id"] for it in must_c + must_s}
        rest = sorted([it for it in ph if it["id"] not in fixed], key=lambda it: score[it["id"]])
        coll = must_c + rest[:max(0, m - len(must_c))]
        coll_ids = {it["id"] for it in coll}
        sing = [it for it in ph if it["id"] not in coll_ids]
        group_plan.append({"g": g, "single": sing, "coll": coll, "clips": [it for it in its if it["kind"] == "video"]})
        for it in sing:
            for k in kidx.get(it["id"], {}):
                single_cnt[k] = single_cnt.get(k, 0) + 1
    # 단독 사진이 한 장도 없는 아이 → 그 아이 사진 하나를 단독으로 바꿔줌 (대신 다른 사진을 4컷으로)
    for k in kids_order:
        if single_cnt.get(k, 0) > 0 or kid_photo_cnt.get(k, 0) < 3:
            continue
        best = None
        for gp in group_plan:
            for it in gp["coll"]:
                if k in kidx.get(it["id"], {}) and it["path"] not in nopin:
                    f = kidx[it["id"]][k]
                    sc = f["box"][2] * f["box"][3] / max(1, len(fidx.get(it["id"], [])))
                    if best is None or sc > best[0]:
                        best = (sc, gp, it)
        if not best:
            continue
        _, gp, it = best
        swap = None
        for s_it in sorted(gp["single"], key=lambda x: score[x["id"]]):
            if s_it["path"] in pinned:
                continue
            ks = kidx.get(s_it["id"], {})
            if all(single_cnt.get(x, 0) >= 2 for x in ks):
                swap = s_it
                break
        if swap:
            gp["single"].remove(swap); gp["coll"].remove(it)
            gp["single"].append(it); gp["coll"].append(swap)
            for x in kidx.get(swap["id"], {}):
                single_cnt[x] -= 1
            for x in kidx.get(it["id"], {}):
                single_cnt[x] = single_cnt.get(x, 0) + 1

    # ---------- 슬라이드 만들기 (활동 안에서는 시간순)
    for gi, gp in enumerate(group_plan):
        coll = sorted(gp["coll"], key=lambda it: it["date"])
        chunks = [coll[i:i + 4] for i in range(0, len(coll), 4)]
        if chunks and len(chunks[-1]) < 4 and len(chunks) > 1:
            last = chunks.pop()
            for k, it in enumerate(last):  # 남는 사진은 앞 묶음들에 나눠 넣지 않고 2~3컷으로
                pass
            chunks.append(last)
        units = []
        for it in gp["single"]:
            units.append({"kind": "single", "items": [it], "card": it["path"] in card_paths})
        for ch in chunks:
            if len(ch) == 1:
                units.append({"kind": "single", "items": ch})
            else:
                units.append({"kind": "collage", "items": ch})
        for it in gp["clips"]:
            units.append({"kind": "clip", "items": [it]})
        units.sort(key=lambda u: (0 if u.get("card") else 1, min(x["date"] for x in u["items"])))  # 카드는 활동 맨 앞
        mine = (pr.get("slide_order") or {}).get(str(gp["g"]["id"]))
        if mine:                            # 선생님이 정한 순서 (새로 생긴 화면은 바로 앞 화면 뒤에)
            at, rank = {k: i for i, k in enumerate(mine)}, {}
            last = -1.0
            for j, u in enumerate(units):
                last = at.get(u["items"][0]["path"], last + 0.001)
                rank[id(u)] = last
            units.sort(key=lambda u: rank[id(u)])
        elif story and units and not units[0].get("card"):   # 카드+사진: 활동 첫 화면은 꾸민 카드(4컷)
            ci = next((j for j, u in enumerate(units) if u["kind"] == "collage"), None)
            if ci:
                units.insert(0, units.pop(ci))
        for k, u in enumerate(units):
            u["group"] = gp["g"]["id"]
            u["group_label"] = gp["g"]["label"]
            u["first_in_group"] = k == 0
            if u["kind"] == "single":
                u["base"] = D["card"] if u.get("card") else D["single"]
            elif u["kind"] == "clip":
                u["base"] = min(CLIP_MAX, max(3.0, u["items"][0].get("dur", 4) - 0.3))
            else:
                u["base"] = D["c%d" % len(u["items"])]
            slides.append(u)

    # ---------- 달이 바뀌는 곳에 '10월' 표지
    if style.get("months", True) and slides:
        named = {}
        for g in G:
            if g["name"] and g["active"]:
                d = _dt(g["active"][0])
                named.setdefault((d.year, d.month), []).append(g["name"])
        months = {(_dt(it).year, _dt(it).month) for u in slides for it in u["items"]}
        out, prev = [], None
        for u in slides:
            if u["first_in_group"]:
                d = _dt(min(u["items"], key=lambda it: it["date"]))
                ym = (d.year, d.month)
                if len(months) > 1 and (prev is None or ym > prev):
                    names = list(dict.fromkeys(named.get(ym, [])))
                    out.append({"kind": "month", "items": [], "base": MONTH_CARD, "group": u["group"],
                                "group_label": u["group_label"], "first_in_group": True, "label": f"{d.month}월", "ym": ym,
                                "sub": " · ".join(names[:3]) + (" …" if len(names) > 3 else "")})
                    prev = ym
            out.append(u)
        slides = out

    # ---------- 길이 맞추기
    FIXED = ("clip", "month")
    body_fixed = sum(u["base"] for u in slides if u["kind"] in FIXED)
    body_var = sum(u["base"] for u in slides if u["kind"] not in FIXED)
    f = (B - body_fixed) / body_var if body_var else 1.0
    if f > MAX_SCALE:
        f = MAX_SCALE
        if S:
            warnings.append("사진이 적어서 목표 길이보다 짧게 끝나요. 노래는 끝에서 부드럽게 줄어들어요.")
    if f < MIN_SCALE:
        f = MIN_SCALE
        warnings.append("사진이 아주 많아서 목표 길이보다 길어져요. 사진을 조금 빼거나 목표 길이를 늘려주세요.")
    for u in slides:
        u["dur"] = u["base"] if u["kind"] in FIXED else u["base"] * f
        u["key"] = "month:%d-%02d" % u["ym"] if u["kind"] == "month" else u["items"][0]["path"]
        own = icfg.get(u["key"], {}).get("dur")       # 선생님이 정한 시간 (다른 화면은 그대로 두고 전체 길이가 바뀜)
        u["own"] = own is not None
        if u["own"]:
            u["dur"] = float(own)
            if u["kind"] == "clip":
                u["dur"] = max(1.5, min(u["dur"], u["items"][0].get("dur", 4) - 0.3))
    body = sum(u["dur"] for u in slides)
    T = INTRO + body + E
    bounds = list(np.cumsum([INTRO] + [u["dur"] for u in slides]))  # 각 슬라이드 시작 + 엔딩 시작

    # ---------- 노래 구간 (활동이 바뀌는 곳에서 노래도 바뀌게)
    sections = []
    if S:
        k = len(S)
        # 후보 경계: 슬라이드 시작 시각들 (첫 슬라이드 제외) + 엔딩 시작
        cand = list(range(1, len(slides) + 1))  # bounds 인덱스
        is_group = {j: (j == len(slides) or slides[j]["first_in_group"]) for j in cand}

        at = {u["key"]: j for j, u in enumerate(slides)}
        cuts = {int(n): at[key] for n, key in (pr.get("song_cuts") or {}).items() if at.get(key)}     # n번째 노래를 시작할 화면

        def cost(i, a, b):
            ta = 0.0 if a == 0 else bounds[a]
            tb = T if b == len(slides) + 1 else bounds[b]
            dur = tb - ta + (XF if i > 0 else 0)
            L = S[i]["L"]
            c = 0.0 if i not in cuts or a == cuts[i] else 1e7
            if dur > L - 0.3:
                c += 1000 + 60 * (dur - L)
            else:
                c += ((L - dur) / 18.0) ** 2  # 잘리는 시간을 곡마다 고르게
            if 0 < b <= len(slides) and not is_group.get(b, True):
                c += 3.0
            return c
        pts = [0] + cand + [len(slides) + 1]  # 0: 처음, len+1: 끝
        n = len(pts)
        INF = float("inf")
        dp = [[INF] * n for _ in range(k + 1)]
        back = [[-1] * n for _ in range(k + 1)]
        dp[0][0] = 0.0
        for i in range(k):
            for a in range(n):
                if dp[i][a] == INF:
                    continue
                lo = a + 1
                hi = n if i == k - 1 else n - 1
                rng = [n - 1] if i == k - 1 else range(lo, hi)
                for b in rng:
                    if b <= a:
                        continue
                    c = dp[i][a] + cost(i, pts[a], pts[b])
                    if c < dp[i + 1][b]:
                        dp[i + 1][b] = c
                        back[i + 1][b] = a
        idx = [n - 1]
        for i in range(k, 0, -1):
            idx.append(back[i][idx[-1]])
        idx = idx[::-1]
        if any(v < 0 for v in idx):
            idx = [0] + [min(n - 2, round((n - 1) * (i + 1) / k)) for i in range(k - 1)] + [n - 1]
        xs = [0.0 if pts[j] == 0 else (T if pts[j] == len(slides) + 1 else bounds[pts[j]]) for j in idx]
        for i in range(k):
            sections.append({"i": i, "t0": xs[i], "t1": xs[i + 1], "first_slide": pts[idx[i]] if i else 0})

    # ---------- 박자에 맞춰 슬라이드 경계 다듬기
    beat_on = bool(style.get("beat_sync", True)) and S

    def beats_at(t):
        for s in sections:
            if s["t0"] - 0.01 <= t <= s["t1"] + 0.01:
                so = S[s["i"]]
                p0 = s["t0"] - (XF if s["i"] > 0 else 0)
                return p0 + (so["beats"] - so["start"])
        return np.array([])

    new_bounds = list(bounds)
    if beat_on:
        prev = new_bounds[0]
        if sections:
            bt = beats_at(INTRO)
            c = bt[(bt > INTRO - 0.6) & (bt < INTRO + 0.6)] if len(bt) else []
            if len(c):
                new_bounds[0] = float(c[np.argmin(np.abs(c - INTRO))])
                prev = new_bounds[0]
        for j in range(1, len(new_bounds)):
            t = bounds[j]
            if slides[j - 1]["own"]:            # 직접 정한 시간은 박자에 맞추느라 바꾸지 않음
                prev = new_bounds[j] = prev + slides[j - 1]["dur"]
                continue
            bt = beats_at(t)
            c = bt[(bt > t - 0.4) & (bt < t + 0.4) & (bt > prev + MIN_SLIDE)] if len(bt) else []
            nb = float(c[np.argmin(np.abs(c - t))]) if len(c) else max(t, prev + MIN_SLIDE)
            new_bounds[j] = nb
            prev = nb
        # 노래가 바뀌는 지점도 같이 옮김
        for s in sections:
            for j, (ob, nb) in enumerate(zip(bounds, new_bounds)):
                if abs(s["t1"] - ob) < 1e-6 and s["t1"] < T:
                    s["t1"] = nb
            for j, (ob, nb) in enumerate(zip(bounds, new_bounds)):
                if abs(s["t0"] - ob) < 1e-6 and s["t0"] > 0:
                    s["t0"] = nb
    for j, u in enumerate(slides):
        u["start"] = new_bounds[j]
        u["dur"] = new_bounds[j + 1] - new_bounds[j]
    end_start = new_bounds[-1]
    T = end_start + E
    if sections:
        sections[-1]["t1"] = T

    # ---------- 노래 재생 정보
    tracks = []
    for s in sections:
        so = S[s["i"]]
        first, last = s["i"] == 0, s["i"] == len(sections) - 1
        p0 = 0.0 if first else s["t0"] - XF
        play_end = T if last else s["t1"] + 0.25
        length = play_end - p0
        avail = so["L"]
        tracks.append({"id": so["id"], "title": so["title"], "wav": so["wav"], "tl_start": round(p0, 3),
                       "src_start": round(so["start"], 3), "length": round(min(length, avail), 3),
                       "fade_in": 0.4 if first else XF, "fade_out": 3.5 if last else XF + 0.25,
                       "t0": round(s["t0"], 2), "t1": round(s["t1"], 2), "cut": round(max(0.0, avail - length), 1),
                       "short": round(max(0.0, length - avail), 1), "energy": so["energy"], "bpm": so.get("bpm")})
        s["title"] = so["title"]
    for t in tracks:
        if t["short"] > 2.0:
            warnings.append(f"'{t['title']}'이(가) {t['short']}초 짧아요. 뒤는 조용해져요.")

    # ---------- 자막·장 제목
    caps = {p: v.get("caption", "") for p, v in icfg.items() if v.get("caption")}
    for u in slides:
        if u["kind"] == "month":
            u["caption"], u["chapter"] = "", None
            u["song"] = next((s["i"] for s in sections if s["t0"] - 0.01 <= u["start"] < s["t1"]), None)
            continue
        u["caption"] = next((caps[it["path"]] for it in u["items"] if caps.get(it["path"])), "")
        d0 = _dt(u["items"][0])
        gname = next((g["name"] for g in G if g["id"] == u["group"]), "")
        u["chapter"] = ((gname, f"{d0.month}월 {d0.day}일") if gname else (u["group_label"], "")) if (u["first_in_group"] and style.get("chapters", True)) else None
        if u["kind"] == "collage":
            u["lay"] = int(icfg.get(u["key"], {}).get("lay", 0) or 0)
        u["song"] = next((s["i"] for s in sections if s["t0"] - 0.01 <= u["start"] < s["t1"]), None)

    # ---------- 아이별 통계
    stats = {}
    for u in slides:
        w = 1.0 if u["kind"] == "single" else 0.45
        for it in u["items"]:
            for k in kidx.get(it["id"], {}):
                st = stats.setdefault(k, {"name": k, "photos": 0, "single": 0, "collage": 0, "clip": 0, "weight": 0.0})
                st["photos"] += 1
                st[u["kind"] if u["kind"] != "single" else "single"] += 1
                st["weight"] += w
    for k in kids_order:
        stats.setdefault(k, {"name": k, "photos": 0, "single": 0, "collage": 0, "clip": 0, "weight": 0.0})
    if stats:
        mean_w = np.mean([s["weight"] for s in stats.values()])
        for s in stats.values():
            s["low"] = bool(s["weight"] < mean_w * 0.5)
            s["weight"] = round(float(s["weight"]), 2)
    dates = [it["date"] for g in G for it in g["active"]]
    return {"empty": False, "aspect": asp, "auto_aspect": auto_asp,
            "groups": G, "slides": slides, "songs": S, "tracks": tracks, "sections": sections,
            "intro": new_bounds[0], "end_start": end_start, "credits": credits, "message": message, "total": T,
            "then_now": then_now, "kid_tn": kid_tn,
            "kids": kids_order, "stats": [stats[k] for k in kids_order] if kids_order else [],
            "period": core.period_text(dates), "season": core.season_of(dates), "warnings": warnings,
            "counts": {"photos": photos_n, "clips": len(clips), "slides": len(slides),
                       "single": sum(1 for u in slides if u["kind"] == "single"),
                       "collage": sum(1 for u in slides if u["kind"] == "collage")},
            "kidx": kidx, "fidx": fidx, "blur": blur, "hidden_out": hidden_out,
            "privacy": privacy, "out_ids": sorted(out_ids)}

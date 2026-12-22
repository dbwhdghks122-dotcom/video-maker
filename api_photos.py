"""사진 탭·아이 탭: 분석, 활동 묶음, 사진 설정, 얼굴 이름, 정리 제안."""
import os, shutil, threading, traceback

import cv2
import numpy as np

import api_class, core, groups, planner, pics, ai
from app_state import DATA, S, _mc, _under, busy, run_job, work_url



# ---------------------------------------------------------------- 자동 분석 (업로드되는 대로)
def pre_analyze(folder, rel, key):
    pool = S.pool
    if not pool:
        return
    k = (folder, rel, key)
    if k in S.inflight:
        return
    try:
        fut = pool.submit(core.analyze_one, folder, rel, key)
    except Exception:
        S.reset_pool()
        return
    S.inflight[k] = fut
    fut.add_done_callback(lambda f, k=k: S.inflight.pop(k, None))


def schedule_auto_analyze(delay=2.5):
    if S.auto_timer:
        S.auto_timer.cancel()
    S.auto_timer = threading.Timer(delay, auto_analyze)
    S.auto_timer.daemon = True
    S.auto_timer.start()


def auto_analyze():
    if not S.folder:
        return
    if busy("main"):
        S.want_analyze = True
        return
    try:
        start_analyze()
    except Exception as e:
        print("자동 분석 실패:", e)


def find_ai_names(folder, gs, progress=None):
    """활동마다 AI가 사진 보고 고른 이름을 찾아 저장. 찾는 동안 다른 프로젝트를 열었으면 버림."""
    gi = {g["id"]: [os.path.join(folder, it["path"]) for it in g["active"] if it["kind"] == "photo"] for g in gs}
    if not gi:
        return 0
    r = ai.name_groups(folder, gi, progress)
    with S.lock:
        if S.folder != folder:
            return 0
        S.pr.setdefault("ai_names", {}).update({gid: [n for n, _ in v] for gid, v in r.items()})
        S.save()
    return len(r)


def start_analyze():
    folder = S.folder

    def job(j):
        def prog(i, n, name):
            j["progress"], j["total"], j["msg"] = i, max(1, n), name
        inflight = {(r, k): f for (fo, r, k), f in list(S.inflight.items()) if fo == folder}
        data = core.analyze_folder(folder, prog, lambda: S.cancel_flags["main"], pool=S.pool, inflight=inflight)
        if S._pool and getattr(S._pool, "_broken", False):   # 작업 프로세스가 죽었으면 다음엔 새로
            S.reset_pool()
        with S.lock:
            if S.folder == folder:
                S.data = data
                S.scene = core.load_scene(folder)
                S.pr = core.load_project(folder)
                try:
                    filled = core.auto_names(folder, data, S.pr)
                    if filled:
                        S.save()
                        j["result"] = {"auto_names": filled}
                except Exception as e:
                    print("이름 자동 채우기 실패:", repr(e)[:200])
                S.touch()
        if S.folder == folder:                         # 비슷한 사진은 AI가 미리 살펴봄 (눈 감음·웃음·점수)
            def looked(i, n):
                j["progress"], j["total"], j["msg"] = i, max(1, n), "잘 나온 사진 고르는 중"
            try:
                look_photos(folder, data, [it for g in core.burst_groups(data, core.load_scene(folder)) for it in g], looked, lambda: S.cancel_flags["main"])
            except Exception as e:
                print("사진 살펴보기 실패:", repr(e)[:200])
        if ai.ok("scene") and S.folder == folder:      # AI가 있으면 활동 이름도 바로 찾아둠 (자동)
            try:
                j["msg"] = "AI가 활동 이름 찾는 중"
                G = groups.build(S.data, S.scene, S.pr)
                find_ai_names(folder, [g for g in G if not g["name"]])
            except Exception as e:
                print("AI 활동 이름 실패:", repr(e)[:200])
        j["msg"] = "완료"
    run_job("analyze", job, "사진 분석")


def api_analyze(q, b):
    if not S.folder:
        raise RuntimeError("먼저 프로젝트를 만들어주세요")
    if busy("main"):
        S.want_analyze = True
        return {"ok": True, "queued": True}
    start_analyze()
    return {"ok": True}


def api_cancel(q, b):
    S.cancel_flags[b.get("slot", "main")] = True
    return {"ok": True}


# ---------------------------------------------------------------- 활동 묶음
def item_view(it):
    cfg = S.pr.get("items", {}).get(it["path"], {})
    return {"path": it["path"], "kind": it["kind"], "date": it["date"], "thumb": work_url("thumbs", it["uid"] + ".jpg"),
            "mid": work_url("mid", it["uid"] + ".jpg") if it["kind"] == "photo" else work_url("thumbs", it["uid"] + ".jpg"),
            "single": cfg.get("single"), "off": bool(cfg.get("off")), "caption": cfg.get("caption", ""),
            "focus": cfg.get("focus"), "w": it.get("w"), "h": it.get("h"),
            "card": bool(cfg.get("card", it.get("card", False))) if it["kind"] == "photo" else False,
            "sound": cfg.get("sound") is not False if it["kind"] == "video" else None, "keep": bool(cfg.get("keep"))}
_LABEL_CACHE = {}


def kcards_label(shape, key, color, text):
    import cards
    k = (shape, key, color, text)
    if k not in _LABEL_CACHE:
        if len(_LABEL_CACHE) > 300:
            _LABEL_CACHE.clear()
        _LABEL_CACHE[k] = cards.label_png(shape, key if key in cards.DECO else "rainbow", color, text or "우리 반", 260)
    return _LABEL_CACHE[k]


def _auto_pic(g):
    p = pics.pick(g["label"])
    if not p:
        for n in (S.pr.get("ai_names", {}) or {}).get(g["id"], []):
            p = pics.pick(n)
            if p:
                break
    return p


def _pic_sug(g):
    out = pics.suggest(g["label"], 8)
    for n in (S.pr.get("ai_names", {}) or {}).get(g["id"], []):
        out += [x for x in pics.suggest(n, 3) if x not in out]
    return out[:10]


def api_pics(q, b):
    import cards
    return {"pics": [{"n": n, "l": l, "c": c} for n, l, c in pics.catalog()], "cats": pics.CATS,
            "shapes": [{"v": v, "l": l} for v, l in cards.LABEL_SHAPES], "colors": [{"v": v, "l": l} for v, l in cards.LABEL_COLORS]}


def api_groups(q, b):
    G = groups.build(S.data, S.scene, S.pr)
    learned = activity_names()
    base = learned + [n for n in S.pr.get("custom_presets", []) if n not in learned]
    presets = base + [n for n in groups.ACTIVITY_PRESETS if n not in base]
    deco = S.pr.get("groups", {}).get("deco", {})
    look = S.pr.get("groups", {}).get("look", {})
    return {"groups": [{"id": g["id"], "name": g["name"], "label": g["label"], "auto_name": g["auto_name"],
                        "look": look.get(g["id"], {}), "pic_auto": _auto_pic(g), "pic_sug": _pic_sug(g),
                        "ai_names": (S.pr.get("ai_names", {}) or {}).get(g["id"], []),
                        "start": g["start"], "end": g["end"], "count": len(g["items"]), "active": len(g["active"]),
                        "suggest": groups.SEASONAL.get(int(g["start"][5:7]), []) if g.get("start") else [],
                        "deco": deco.get(g["id"], ""),
                        "items": [item_view(it) for it in g["items"]]} for g in G],
            "presets": presets, "range": S.pr.get("range"),
            "outside": [item_view(it) for it in groups.outside(S.data, S.pr)]}
ACT_STORE = os.path.join(DATA, "activity_names.json")


def activity_names():
    return core.read_json(ACT_STORE, [])[:16]


def remember_activity(name):
    core.write_json(ACT_STORE, ([name] + [n for n in core.read_json(ACT_STORE, []) if n != name])[:40])


def api_group(q, b):
    G = groups.build(S.data, S.scene, S.pr)
    op = b.get("op")
    if op == "rename":
        name = b.get("name", "").strip()
        groups.rename(G, S.pr, b["id"], name)
        if name:
            try:
                remember_activity(name)
            except Exception:
                pass
        if name and name not in groups.ACTIVITY_PRESETS:
            cp = S.pr.setdefault("custom_presets", [])
            if name not in cp:
                cp.insert(0, name)
                del cp[12:]
    elif op == "deco":     # 활동마다 장식 고르기 (자동이면 빈 값)
        d = S.pr["groups"].setdefault("deco", {})
        if b.get("deco"):
            d[b["id"]] = b["deco"]
        else:
            d.pop(b["id"], None)
    elif op == "look":     # 활동마다 제목 모양·활동 그림 (shape: ''=자동 / pic: None=자동, ''=없음)
        lk = S.pr["groups"].setdefault("look", {})
        cur = dict(lk.get(b["id"], {}))
        if "shape" in b:
            if b["shape"]:
                cur["shape"] = b["shape"]
            else:
                cur.pop("shape", None)
        if "pic" in b:
            if b["pic"] is None:
                cur.pop("pic", None)
            else:
                cur["pic"] = b["pic"]
        if cur:
            lk[b["id"]] = cur
        else:
            lk.pop(b["id"], None)
    elif op == "merge":
        groups.merge_prev(G, S.pr, b["id"])
    elif op == "split":
        groups.split_at(G, S.pr, b["path"])
    elif op == "move":
        for p in b.get("paths") or [b["path"]]:
            groups.move_item(G, S.pr, p, b["to"])
    elif op == "order":
        groups.reorder(G, S.pr, b["id"], int(b.get("delta", 0)))
    elif op == "reset":
        S.pr["groups"] = {"assign": {}, "labels": S.pr.get("groups", {}).get("labels", {}), "order": []}
    S.save()
    return api_groups(q, b)


def api_item(q, b):
    paths = [p for p in (b.get("paths") or [b.get("path")]) if p]
    cfgs = S.pr.setdefault("items", {})
    for p in paths:
        c = cfgs.setdefault(p, {})
        for k in ("single", "off", "caption", "focus", "lay", "card", "sound", "keep", "bkeep"):
            if k in b:
                v = b[k]
                if k == "focus" and v is not None:
                    v = [round(min(1.0, max(0.0, float(x))), 4) for x in v][:2]
                if k == "lay" and v is not None:
                    v = int(v) or None
                if k == "sound":   # 영상 조각 원래 소리: 기본 켜짐 → 끈 것만 기억
                    if v is False:
                        c[k] = False
                    else:
                        c.pop(k, None)
                    continue
                if v is None or v == "" or v is False and k not in ("single", "card"):
                    c.pop(k, None)
                else:
                    c[k] = v
        if not c:
            cfgs.pop(p, None)
    S.save()
    return {"ok": True}


# ---------------------------------------------------------------- 아이
def api_clusters(q, b):
    gs = core.cluster_summary(S.data, min_count=3)
    names = core.cluster_names(S.data, S.pr)
    ex = set(S.pr.get("excluded", []))
    out = []
    for g in gs:
        fl = [f for f in g["faces"] if f["uid"] not in ex] or g["faces"]
        out.append({"cluster": g["cluster"], "count": g["count"], "name": names.get(g["cluster"], ""),
                    "faces": [work_url("faces", f["uid"] + ".jpg") for f in fl[:4]]})
    kids = {k: len({f["item"] for f in v}) for k, v in core.children(S.data, S.pr).items()}
    return {"clusters": out, "kids": kids, "roster": S.pr.get("roster", []), "auto_named": S.pr.get("auto_named", [])}


def api_names(q, b):
    for c, n in b.get("names", {}).items():
        core.set_cluster_name(S.data, S.pr, int(c), n.strip())
    S.save()
    api_class.add_kids(b.get("names", {}).values())
    try:
        if api_class.mine():            # 작년 반 영상을 다시 열어 고쳐도 올해 아이들 기억에 섞이지 않게
            core.learn_names(S.folder, S.data, S.pr)
    except Exception as e:
        print("얼굴 기억 실패:", repr(e)[:200])
    return api_clusters(q, b)


def api_cluster_faces(q, b):
    c = int(q.get("c", ["-1"])[0])
    ex = set(S.pr.get("excluded", []))
    items = {it["id"]: it for it in S.data["items"]}
    fl = sorted([f for f in S.data["faces"] if f["cluster"] == c], key=lambda f: items[f["item"]]["date"])
    return {"faces": [{"uid": f["uid"], "url": work_url("faces", f["uid"] + ".jpg"), "off": f["uid"] in ex,
                       "date": items[f["item"]]["date"][:10]} for f in fl]}


def api_face_toggle(q, b):
    ex = set(S.pr.get("excluded", []))
    for u in b.get("uids", []):
        (ex.add if b.get("off") else ex.discard)(u)
    S.pr["excluded"] = sorted(ex)
    S.save()
    return {"ok": True}


def api_roster(q, b):
    if api_class.mine():
        api_class.api_class_save(q, {"kids": b.get("roster", [])})
    else:
        S.pr["roster"] = api_class.clean_names(b.get("roster", []))
        S.save()
    return {"roster": S.pr["roster"]}


# ---------------------------------------------------------------- 사진 지우기 (잘못 올린 사진)
def api_photo_delete(q, b):
    trash = os.path.join(core.work_dir(S.folder), "휴지통")
    os.makedirs(trash, exist_ok=True)
    n, names = 0, []
    for rel in b.get("paths", []):
        src = os.path.normpath(os.path.join(S.folder, rel))
        if not _under(src, S.folder) or not os.path.isfile(src):
            continue
        name = os.path.basename(src)
        base, ext = os.path.splitext(name)
        k = 1
        while os.path.exists(os.path.join(trash, name)):
            k += 1
            name = f"{base} ({k}){ext}"
        shutil.move(src, os.path.join(trash, name))
        cfg = S.pr.get("items", {}).pop(rel, None)
        S.pr.setdefault("trashed", {})[name] = {"path": rel, "cfg": cfg or {}}
        names.append(name)
        n += 1
    S.save()
    _mc["t"] = 0
    schedule_auto_analyze(0.2)
    return {"ok": True, "deleted": n, "trash": names}


def api_photo_restore(q, b):
    """지운 사진 되돌리기 (휴지통 → 원래 자리, 설정도 그대로)."""
    trash = os.path.join(core.work_dir(S.folder), "휴지통")
    tr = S.pr.setdefault("trashed", {})
    n = 0
    for name in b.get("names", []):
        info = tr.get(name)
        src = os.path.join(trash, os.path.basename(name))
        if not info or not os.path.isfile(src):
            continue
        dst = os.path.normpath(os.path.join(S.folder, info["path"]))
        if not _under(dst, S.folder) or os.path.exists(dst):
            continue
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.move(src, dst)
        if info.get("cfg"):
            S.pr.setdefault("items", {})[info["path"]] = info["cfg"]
        tr.pop(name, None)
        n += 1
    S.save()
    _mc["t"] = 0
    schedule_auto_analyze(0.2)
    return {"ok": True, "restored": n}


def api_privacy(q, b):
    """초상권: 아이를 영상에서 빼거나(out) 얼굴을 가림(blur). mode 없으면 해제."""
    name, mode = (b.get("name") or "").strip(), b.get("mode")
    pv = S.pr.setdefault("privacy", {})
    if not name:
        raise RuntimeError("아이 이름이 없어요")
    if mode in ("out", "blur"):
        pv[name] = mode
    else:
        pv.pop(name, None)
    S.save()
    return {"ok": True, "privacy": pv}


def api_kid_photos(q, b):
    """아이 한 명이 나온 사진 전부 (날짜순)."""
    name = q.get("name", [""])[0]
    kidx = planner.kid_index(S.data, S.pr)
    by = {it["id"]: it for it in S.data["items"]}
    out = []
    for iid, d in kidx.items():
        if name in d and iid in by:
            f = d[name]
            v = item_view(by[iid])
            v["box"] = f["box"]
            v["others"] = len(d) - 1
            out.append(v)
    out.sort(key=lambda v: v["date"])
    return {"name": name, "items": out, "mode": S.pr.get("privacy", {}).get(name)}


# ---------------------------------------------------------------- 정리 제안 (흐린 사진·거의 같은 사진)
def _exposure(it):
    """밝기: 너무 어둡거나 하얗게 날아갔는지 (작은 사본으로 빠르게)"""
    g = core.imread(os.path.join(core.work_dir(S.folder), "thumbs", it["uid"] + ".jpg"), cv2.IMREAD_GRAYSCALE)
    if g is None:
        return None
    return {"mean": round(float(g.mean()), 1), "hi": round(float((g > 248).mean()), 3), "lo": round(float((g < 12).mean()), 3)}


def _unseen(items, data):
    """AI가 아직 안 본 사진들 (사진 점수 / 눈·웃음 중 하나라도 빠진 것)"""
    has_face = {f["item"] for f in data["faces"]} if ai.ok("faces") else ()
    use_iqa = ai.ok("iqa")
    return [it for it in items if (use_iqa and "iqa" not in it) or (it["id"] in has_face and it.get("expr_v") != 2)]


def look_photos(folder, data, items, progress=None, cancel=lambda: False):
    """비슷한 사진 묶음에 든 사진만 AI로 살펴봄: 사진 점수 + 눈 감음·웃음. 한 번 계산하면 저장."""
    todo = _unseen(items, data)
    if not todo:
        return 0
    faces = {}
    for f in data["faces"]:
        faces.setdefault(f["item"], []).append(f)
    use_iqa, use_face = ai.ok("iqa"), ai.ok("faces")
    for k, it in enumerate(todo):
        if cancel():
            break
        src = os.path.join(folder, it["path"])
        if use_iqa and "iqa" not in it:
            try:
                it["iqa"] = ai.photo_quality(src)
            except Exception as e:
                print("사진 점수 실패:", e)
                it["iqa"] = None
        if use_face and faces.get(it["id"]) and it.get("expr_v") != 2:
            try:
                fs = sorted(faces[it["id"]], key=lambda f: -f["box"][2] * f["box"][3])[:6]
                it["expr"] = ai.face_expr(core.load_image(src, 1600), [f["box"] for f in fs])
            except Exception as e:
                print("눈·웃음 확인 실패:", e)
                it["expr"] = []
            it["expr_v"] = 2
        if progress:
            progress(k + 1, len(todo))
    core.save_analysis(folder, data)
    return len(todo)


_looking = threading.Lock()


def look_later(items):
    """아직 안 본 사진이 있으면 뒤에서 살펴보고, 끝나면 화면이 새로 고쳐지게 함 (그동안 화면은 바로 보여줌)"""
    folder, data = S.folder, S.data
    if not _unseen(items, data):
        return False

    def run():
        try:
            look_photos(folder, data, items, cancel=lambda: S.data is not data)
            if S.data is data:
                S.touch()
        except Exception:
            print(traceback.format_exc())
        finally:
            _looking.release()
    if _looking.acquire(blocking=False):
        threading.Thread(target=run, daemon=True).start()
    return True


def api_pick_log(q, b):
    """선생님이 선별이 필요한 사진 중 고른 것 → 다음부터 그 취향을 조금씩 반영"""
    byp = {it["path"]: it["id"] for it in S.data["items"]}
    ch = [byp[p] for p in b.get("chosen", []) if p in byp]
    ot = [byp[p] for p in b.get("others", []) if p in byp]
    n = core.learn_pick(S.data, ch, ot) if ch and ot else 0
    return {"ok": True, "n": n}


BAD_WHY = ("눈 감은 친구가 있어요", "얼굴이 가려졌어요", "어두워요", "너무 밝아요", "얼굴이 조금 잘렸어요")


def _note(sc, it, best):
    """이 사진을 고른(안 고른) 까닭 한마디 → (말, 아쉬운 점인지)"""
    me, top = sc.get(it["id"], {}), sc.get(best["id"], {})
    why = me.get("why", [])
    bad = [w for w in why if w in BAD_WHY]
    if bad:
        return bad[0], True
    if it is best:
        return (why[0] if why else "점수가 가장 높아요"), False
    f, g = me.get("feats") or {}, top.get("feats") or {}
    d = lambda k: g.get(k, 0) - f.get(k, 0)
    cand = [(d("smile"), 0.25, "표정이 덜 밝아요"), (d("sharp"), 0.12, "조금 덜 선명해요"), (d("face"), 0.15, "얼굴이 조금 흐려요"),
            (d("front"), 0.25, "카메라를 덜 봐요"), (d("size"), 0.15, "얼굴이 조금 작아요"), (d("many"), 0.15, "나온 친구가 적어요")]
    cand = [(v / lim, t) for v, lim, t in cand if v > lim]
    if cand:
        return max(cand)[1], True
    return "거의 똑같아요", False


def api_cleanup(q, b):
    icfg = S.pr.get("items", {})
    its = [it for it in S.data["items"] if it["kind"] == "photo" and not icfg.get(it["path"], {}).get("off") and core.in_range(S.pr, it)]
    if not its:
        return {"items": []}
    med = float(np.median([it["sharp"] for it in its]))
    out, maybe = [], []
    for it in its:
        if icfg.get(it["path"], {}).get("bkeep"):
            continue
        if it["sharp"] < max(20.0, med * 0.3):
            out.append({"path": it["path"], "thumb": work_url("thumbs", it["uid"] + ".jpg"), "reason": "흐려요"})
        elif it["sharp"] < med * 0.45:     # 조금 흐림: 넣을지 선생님이 정하게
            maybe.append({"path": it["path"], "thumb": work_url("thumbs", it["uid"] + ".jpg"), "mid": work_url("mid", it["uid"] + ".jpg"), "reason": "조금 흐려요"})
    # 비슷한 사진 묶음: 점수가 가장 높은 한 장을 남기고 나머지는 뺄 후보 (그 사진에만 나온 아이가 있으면 남김)
    blurred = {o["path"] for o in out}
    similar = core.burst_groups(S.data, S.scene)
    looked = [it for g in similar for it in g]
    for it in looked:
        if it.get("expo_v") != 2:           # v4.8은 윈도우 한글 경로를 못 읽어서 비어 있음 → 다시
            it["expo"], it["expo_v"] = _exposure(it), 2
    looking = look_later(looked)
    sc = core.photo_scores(S.data)
    kid_of = {}
    for f in S.data["faces"]:
        if f["cluster"] >= 0:
            kid_of.setdefault(f["item"], set()).add(f["cluster"])
    on = {it["id"] for it in its}
    # 아이 골고루: 전체에서 적게 나온 아이가 있는 사진을 조금 더 높게
    kc = {}
    for it in its:
        for c in kid_of.get(it["id"], ()):
            kc[c] = kc.get(c, 0) + 1
    low_cut = sorted(kc.values())[len(kc) // 4] if kc else 0
    rare = lambda it: any(kc.get(c, 0) <= low_cut for c in kid_of.get(it["id"], ()))
    rank = lambda it: sc.get(it["id"], {}).get("score", 0) + (0.05 if rare(it) else 0)
    smile = lambda it: (sc.get(it["id"], {}).get("feats") or {}).get("smile", 0)
    bursts = []
    for g in similar:
        g = [it for it in g if it["id"] in on and it["path"] not in blurred]
        if len(g) < 2 or all(icfg.get(it["path"], {}).get("bkeep") for it in g):
            continue
        g.sort(key=lambda it: -rank(it))
        keep = g[0]
        kept_kids = set(kid_of.get(keep["id"], set()))
        rows = []
        for j, it in enumerate(g):
            only = kid_of.get(it["id"], set()) - kept_kids
            diff = j > 0 and it.get("expr") and keep.get("expr") and abs(smile(it) - smile(keep)) > 0.4 and rank(keep) - rank(it) < 0.15
            drop = j > 0 and not only and not diff
            if j > 0 and only:
                kept_kids |= only
            note, bad = _note(sc, it, keep)
            rows.append({"note": note, "bad": bad, "path": it["path"], "thumb": work_url("thumbs", it["uid"] + ".jpg"),
                         "mid": work_url("mid", it["uid"] + ".jpg"),
                         "score": sc.get(it["id"], {}).get("score", 0), "why": sc.get(it["id"], {}).get("why", []),
                         "keep": not drop, "best": j == 0, "only": bool(j > 0 and only), "diff": bool(diff), "rare": rare(it)})
        s0, s1 = rank(g[0]), rank(g[1])
        unsure = s0 - s1 < 0.06          # 1등과 2등 차이가 작으면 선생님에게 물어봄
        if any(not r["keep"] for r in rows) or unsure:
            bursts.append({"id": keep["path"], "items": rows, "unsure": unsure, "gap": round(s0 - s1, 3)})
    mp = {o["path"] for b in bursts for o in b["items"]}
    maybe = [m for m in maybe if m["path"] not in mp]
    return {"items": out, "bursts": bursts, "maybe": maybe, "looking": looking}


# ---------------------------------------------------------------- 적게 나오는 아이 → 잘 나온 사진 크게
def api_kid_boost(q, b):
    name = b.get("name", "")
    P = S.plan()
    icfg = S.pr.setdefault("items", {})
    cands = []
    for iid, d in P["kidx"].items():
        f = d.get(name)
        if not f:
            continue
        it = S.data["items"][iid]
        c = icfg.get(it["path"], {})
        if c.get("off") or c.get("single") is True or it["kind"] != "photo":
            continue
        n_faces = len(P["fidx"].get(iid, []))
        cands.append((f["box"][2] * f["box"][3] * min(1.0, f.get("fsharp", 50) / 60) / max(1, n_faces) ** 0.5, it["path"]))
    cands.sort(reverse=True)
    picked = [p for _, p in cands[:int(b.get("n", 2))]]
    for p in picked:
        icfg.setdefault(p, {})["single"] = True
    S.save()
    return {"ok": True, "picked": len(picked), "paths": picked}


S.on_idle = auto_analyze

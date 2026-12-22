"""영상 편집 화면: 시간·순서·자막, 색·돌리기·확대, 글자·스티커, 화면 전환, 복사·나누기·넣기, 동영상 구간·빠르기·소리, 노래와 목소리.
바꾼 것은 모두 되돌리기·다시 하기가 된다."""
import io, json, os, secrets, subprocess, urllib.parse

import api_make, core, looks
from app_state import S

KEYS = ("items", "slide_order", "song_cuts", "extra", "voices", "edit")     # 되돌릴 때 함께 돌아가는 것
LISTS = ("extra", "voices")
OWN = ("tune", "rot", "flip", "zoom", "in", "vol", "spd", "mv", "tr", "marks")     # 편집 화면에서만 정하는 것 (처음대로에서 지움)
SLIDE_ONLY = ("mv", "tr", "marks", "vol", "spd", "in", "lay")                       # 사진이 아니라 화면에 붙는 것
_hist = {"folder": None, "undo": [], "redo": []}
SEC_MIN, SEC_MAX = 1.5, 60.0
REC = "녹음"


def _snap():
    d = {k: S.pr.get(k) or ([] if k in LISTS else {}) for k in KEYS}
    d["songs"] = {s["id"]: [s.get("start", 0.0), s.get("vol", 100)] for s in S.pr.get("songs", [])}
    return json.dumps(d, ensure_ascii=False)


def _load(s):
    d = json.loads(s)
    was = d.pop("songs", {})
    for x in S.pr.get("songs", []):            # 고른 노래 목록은 그대로 두고 (그사이 새로 받았을 수 있음) 시작·크기만
        if x["id"] in was:
            x["start"], x["vol"] = was[x["id"]]
    S.pr.update(d)
    S.save()


def _edited():
    cfg = S.pr.get("items", {})
    return any("dur" in c or any(k in c for k in OWN) for c in cfg.values()) or any(S.pr.get(k) for k in KEYS[1:])


def _view(sel=None):
    P = api_make.api_plan({}, {})
    P["undo"], P["redo"], P["edited"], P["sel"] = len(_hist["undo"]), len(_hist["redo"]), _edited(), sel
    return P


def _set(cfg, path, key, v):
    c = cfg.setdefault(path, {})
    if v is None or v == "" or v is False:
        c.pop(key, None)
    else:
        c[key] = v
    if not c:
        cfg.pop(path, None)


def _slide(key):
    """지금 구성에서 그 화면"""
    P = S.plan()
    u = next((u for u in P.get("slides") or [] if u["key"] == key), None)
    if u is None:
        raise RuntimeError("그 화면을 찾을 수 없어요. 화면을 다시 골라주세요")
    return P, u


def _targets(u, k):
    """설정이 붙을 곳: 화면 설정은 화면에, 사진 설정(색·돌리기)은 그 화면의 사진마다"""
    if k in SLIDE_ONLY or u["kind"] in ("month", "text") or len(u["items"]) < 2:
        return [u["key"]]
    return [it["path"] for it in u["items"]]


def _place(P, u):
    """화면 u 바로 뒤 자리 (달 표지 뒤면 그 활동 맨 앞)"""
    return {"after": None if u["kind"] == "month" else u["key"], "group": u["group"]}


def _relink(key, to):
    """화면 key가 없어지면, 그 뒤에 붙어 있던 화면들을 앞 화면(to)에 다시 붙임"""
    for e in S.pr.get("extra") or []:
        if e.get("after") == key:
            e["after"] = to


def _before(P, u):
    same = [x for x in P["slides"] if x["group"] == u["group"] and x["kind"] != "month"]
    i = same.index(u) if u in same else 0
    return same[i - 1]["key"] if i > 0 else None


def _add(e):
    S.pr["extra"] = (S.pr.get("extra") or []) + [e]
    return e["id"]


def _newid(p="x:"):
    return p + secrets.token_hex(4)


def _remove(key):
    P, u = _slide(key)
    _relink(key, _before(P, u))
    cfg = S.pr.setdefault("items", {})
    if u.get("extra"):
        S.pr["extra"] = [e for e in S.pr.get("extra") or [] if e["id"] != key]
        cfg.pop(key, None)
    else:
        for it in u["items"]:
            _set(cfg, it["path"], "off", True)
    prev = _before(P, u)
    return prev


# ---------------------------------------------------------------- 하나씩
def _durs(b, cfg):
    known = {u["key"] for u in S.plan().get("slides") or []}
    for k, v in (b.get("durs") or {}).items():
        if k in known:
            _set(cfg, k, "dur", None if v is None else round(min(SEC_MAX, max(SEC_MIN, float(v))), 2))


def _order(b, cfg):
    S.pr.setdefault("slide_order", {})[str(b["group"])] = [str(k) for k in b["keys"]]


def _song(b, cfg):
    """n번째 노래: 시작하는 화면(key, None이면 자동) / 소리 크기(vol) / 노래의 어디부터(start)"""
    n = int(b.get("n") or 0)
    if "vol" in b or "start" in b:
        ss = S.pr.get("songs", [])
        if not 0 <= n < len(ss):
            raise RuntimeError("노래를 다시 골라주세요")
        if "vol" in b:
            ss[n]["vol"] = int(min(200, max(0, float(b["vol"]))))
        if "start" in b:
            ss[n]["start"] = round(max(0.0, float(b["start"])), 1)
        return
    cuts = S.pr.setdefault("song_cuts", {})
    if b.get("key"):
        cuts[str(n)] = b["key"]
    else:
        cuts.pop(str(n), None)


def _caption(b, cfg):
    text = (b.get("text") or "").strip()
    P, u = _slide(b["key"])
    if not u.get("extra"):
        for it in u["items"]:                  # 4컷은 어느 사진에 적혀 있든 하나로
            _set(cfg, it["path"], "caption", None)
    _set(cfg, b["key"], "caption", text)


def _off(b, cfg):
    if b.get("key"):
        return _remove(b["key"])
    for p in b.get("paths") or []:
        _set(cfg, p, "off", True)


def _put(b, cfg):
    """화면(들)의 설정 바꾸기 {"keys": [...], "v": {설정: 값}}. path를 주면 4컷 가운데 그 사진만"""
    P = S.plan()
    us = {u["key"]: u for u in P.get("slides") or []}
    for key in b.get("keys") or [b.get("key")]:
        u = us.get(key)
        if not u:
            continue
        for k, v in (b.get("v") or {}).items():
            v = looks.clean(k, v)
            if k in ("in", "vol", "spd") and u["kind"] != "clip" or k in ("tune", "rot", "flip", "zoom", "focus") and not u["items"]:
                continue
            for t in ([b["path"]] if b.get("path") and k not in SLIDE_ONLY and any(b["path"] == it["path"] for it in u["items"]) and len(u["items"]) > 1 else _targets(u, k)):
                _set(cfg, t, k, v)


def _dup(b, cfg):
    P, u = _slide(b["key"])
    if u["kind"] == "month":
        raise RuntimeError("달 표지는 복사할 수 없어요")
    nid = _newid()
    e = {"id": nid, "kind": "text" if u["kind"] == "text" else "photo", **_place(P, u)}
    if u["kind"] == "text":
        e["text"] = u["text"]
    else:
        e["paths"] = [it["path"] for it in u["items"]]
    c = {k: v for k, v in (cfg.get(u["key"]) or {}).items() if k not in ("single", "off", "keep", "bkeep", "card")}
    if u["caption"]:
        c["caption"] = u["caption"]
    c["dur"] = round(u["dur"], 2)
    _relink(u["key"], nid)
    _add(e)
    cfg[nid] = c
    return nid


def _split(b, cfg):
    """고른 화면을 at초에서 둘로 나눔. 동영상은 이어지는 장면 그대로, 사진은 같은 사진 두 번 (자막·글자를 다르게 넣을 때)"""
    P, u = _slide(b["key"])
    at = float(b.get("at") or 0)
    if u["kind"] == "month":
        raise RuntimeError("달 표지는 나눌 수 없어요")
    if at < SEC_MIN or u["dur"] - at < SEC_MIN:
        raise RuntimeError(f"양쪽이 {SEC_MIN}초보다 길어야 나눌 수 있어요. 가운데 선을 조금 옮겨주세요")
    start, spd, whole = u.get("in"), u.get("spd", 1.0), u["dur"]
    nid = _dup(b, cfg)
    _set(cfg, u["key"], "dur", round(at, 2))
    cfg[nid]["dur"] = round(whole - at, 2)
    cfg[nid]["tr"] = "none"
    if u["kind"] == "clip":
        _set(cfg, u["key"], "in", round(start, 2))
        cfg[nid]["in"] = round(start + at * spd, 2)
    return nid


def _insert(b, cfg):
    """고른 화면 뒤에 사진·동영상 넣기. paths마다 화면 하나"""
    P, u = _slide(b["after"])
    byp = {it["path"] for it in S.data["items"]}
    place, last = _place(P, u), None
    old = u["key"] if u["kind"] != "month" else None
    tail = [e["id"] for e in S.pr.get("extra") or [] if old and e.get("after") == old]
    for p in (b.get("paths") or [])[:60]:
        if p in byp:
            last = _add({"id": _newid(), "kind": "photo", "paths": [p], "after": last or place["after"], "group": place["group"]})
    if last is None:
        raise RuntimeError("넣을 사진을 골라주세요")
    for e in S.pr["extra"]:
        if e["id"] in tail:
            e["after"] = last
    return last


def _text(b, cfg):
    """글자 화면 넣기(after) / 고치기(key)"""
    t = str(b.get("text") or "").strip()[:600]
    if not t:
        raise RuntimeError("글자를 적어주세요")
    if b.get("key"):
        for e in S.pr.get("extra") or []:
            if e["id"] == b["key"]:
                e["text"] = t
        return b["key"]
    P, u = _slide(b["after"])
    nid = _newid()
    if u["kind"] != "month":
        _relink(u["key"], nid)
    return _add({"id": nid, "kind": "text", "text": t, **_place(P, u)})


def _swap(b, cfg):
    """사진 바꾸기: 자리·시간·자막은 그대로 두고 사진만"""
    P, u = _slide(b["key"])
    p = b.get("path")
    if not any(it["path"] == p for it in S.data["items"]):
        raise RuntimeError("바꿀 사진을 골라주세요")
    if u["kind"] in ("month", "text"):
        raise RuntimeError("사진 화면에서만 돼요")
    keep = {k: v for k, v in (cfg.get(u["key"]) or {}).items() if k in ("caption", "mv", "tr", "marks")}
    if u["caption"]:
        keep["caption"] = u["caption"]
    keep["dur"] = round(u["dur"], 2)
    if u.get("extra"):
        for e in S.pr["extra"]:
            if e["id"] == u["key"]:
                e["paths"] = [p]
        cfg[u["key"]] = keep
        return u["key"]
    nid = _newid()
    before = _before(P, u)
    e = {"id": nid, "kind": "photo", "paths": [p], "after": before, "group": u["group"]}
    _relink(u["key"], nid)
    for it in u["items"]:
        _set(cfg, it["path"], "off", True)
    S.pr["extra"] = [e] + (S.pr.get("extra") or [])       # 같은 자리에 붙은 것들보다 앞에
    for x in S.pr["extra"][1:]:
        if before is not None and x.get("after") == before:
            x["after"] = nid
    order = (S.pr.get("slide_order") or {}).get(str(u["group"]))
    if order and u["key"] in order:
        order[order.index(u["key"])] = nid
    cfg[nid] = keep
    return nid


def _all_trans(b, cfg):
    k = looks.clean("tr", b.get("kind")) or "fade"
    for p in list(cfg):
        _set(cfg, p, "tr", None)
    _set_edit("trans", None if k == "fade" else k)


def _set_edit(k, v):
    e = S.pr.setdefault("edit", {})
    if v is None:
        e.pop(k, None)
    else:
        e[k] = v


def _music(b, cfg):
    v = int(min(200, max(0, float(b.get("vol", 100)))))
    _set_edit("music", None if v == 100 else v)


def _voice(b, cfg):
    """넣은 목소리: 옮기기(at 초)·크기(vol)·지우기(del)"""
    vs = S.pr.get("voices") or []
    v = next((x for x in vs if x["id"] == b.get("id")), None)
    if not v:
        raise RuntimeError("목소리를 다시 골라주세요")
    if b.get("del"):
        S.pr["voices"] = [x for x in vs if x is not v]
        return
    if "vol" in b:
        v["vol"] = int(min(200, max(0, float(b["vol"]))))
    if "at" in b:
        v.update(_anchor(float(b["at"])))


def _anchor(t):
    """영상의 t초 → 그때 나오는 화면에 붙임 (화면을 옮기거나 늘려도 같이 따라가게)"""
    P = S.plan()
    t = max(0.0, min(t, max(0.0, P["total"] - 0.5)))
    u = next((u for u in P["slides"] if u["start"] <= t < u["start"] + u["dur"]), None)
    return {"key": u["key"] if u else None, "off": round(t - u["start"], 2) if u else 0, "at": round(t, 2)}


def _reset(b, cfg):
    for p in list(cfg):
        if p.startswith("x:"):
            cfg.pop(p)
            continue
        for k in ("dur",) + OWN:
            _set(cfg, p, k, None)
    S.pr.update(slide_order={}, song_cuts={}, extra=[], voices=[], edit={})
    for s in S.pr.get("songs", []):
        s.pop("vol", None)


OPS = {"durs": _durs, "order": _order, "song": _song, "caption": _caption, "off": _off, "put": _put, "dup": _dup, "split": _split, "insert": _insert, "text": _text,
       "swap": _swap, "trans": _all_trans, "music": _music, "voice": _voice, "reset": _reset}


def api_timeline(q, b):
    """op: open / undo / redo / OPS의 하나 → 새 구성. 새 화면이 생기면 sel에 그 화면"""
    op = b.get("op")
    if op == "open" or _hist["folder"] != S.folder:
        _hist.update(folder=S.folder, undo=[], redo=[])
    if op == "open":
        return dict(_view(), options=looks.options())
    if op in ("undo", "redo"):
        a, z = _hist[op], _hist["redo" if op == "undo" else "undo"]
        if a:
            z.append(_snap())
            _load(a.pop())
        return _view()
    fn = OPS.get(op)
    if not fn:
        raise RuntimeError("잘못된 요청이에요")
    before = _snap()
    try:
        sel = fn(b, S.pr.setdefault("items", {}))
    except (KeyError, TypeError, ValueError):
        _load(before)
        raise RuntimeError("다시 한 번 해주세요")
    except Exception:
        _load(before)
        raise
    if _snap() != before:
        _hist["undo"] = (_hist["undo"] + [before])[-60:]
        _hist["redo"] = []
        S.save()
    return _view(sel)


# ---------------------------------------------------------------- 그림 하나 (편집 화면에서 끌어 옮길 글자·스티커)
def mark_png(q):
    g = lambda k, d="": q.get(k, [d])[0]
    W, H = max(100, min(1400, int(g("w", "760")))), max(100, min(1400, int(g("h", "428"))))
    im = looks.mark_image(json.loads(g("d", "{}")), W, H)
    if im is None:
        return None
    f = io.BytesIO()
    im.save(f, "PNG")
    return f.getvalue()


# ---------------------------------------------------------------- 목소리 넣기
def handle_voice_upload(h):
    """녹음·소리 파일을 받아 소리 크기를 맞추고 X-At초에 넣음"""
    n = int(h.headers.get("Content-Length") or 0)
    name = os.path.splitext(os.path.basename(urllib.parse.unquote(h.headers.get("X-Name", "목소리"))))[0][:40] or "목소리"
    at = float(h.headers.get("X-At") or 0)
    if n <= 0 or n > 300e6:
        raise RuntimeError("소리 파일을 읽지 못했어요")
    folder = S.folder
    d = os.path.join(core.work_dir(folder), REC)
    os.makedirs(d, exist_ok=True)
    vid = _newid("v:")
    tmp, wav = os.path.join(d, vid[2:] + ".part"), os.path.join(d, vid[2:] + ".wav")
    try:
        with open(tmp, "wb") as f:
            left = n
            while left > 0:
                c = h.rfile.read(min(1 << 20, left))
                if not c:
                    raise RuntimeError("전송이 끊겼어요")
                f.write(c)
                left -= len(c)
        r = subprocess.run([core.ffmpeg_exe(), "-y", "-hide_banner", "-loglevel", "error", "-i", tmp, "-vn", "-t", "600", "-af", "aresample=44100,loudnorm=I=-15:TP=-1.5:LRA=11",
                            "-ac", "2", "-ar", "44100", wav], capture_output=True, creationflags=core.NOWIN)
        dur = (os.path.getsize(wav) - 44) / (44100 * 4) if os.path.exists(wav) else 0
        if r.returncode != 0 or dur < 0.3:
            if os.path.exists(wav):
                os.remove(wav)
            raise RuntimeError("소리가 들어 있지 않거나 열 수 없는 파일이에요")
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
    with S.lock:
        if S.folder != folder or not S.data:
            raise RuntimeError("프로젝트가 바뀌었어요. 다시 넣어주세요")
        before = _snap()
        S.pr["voices"] = (S.pr.get("voices") or []) + [{"id": vid, "file": os.path.basename(wav), "name": name, "dur": round(dur, 2), "vol": 100, **_anchor(at)}]
        if _hist["folder"] != S.folder:
            _hist.update(folder=S.folder, undo=[], redo=[])
        _hist["undo"], _hist["redo"] = (_hist["undo"] + [before])[-60:], []
        S.save()
        return _view(vid)

"""시간 편집: 화면마다 보여주는 시간, 활동 안 순서, 노래가 바뀌는 곳을 직접 정함. 되돌리기·다시 하기 포함."""
import json

import api_make
from app_state import S

KEYS = ("items", "slide_order", "song_cuts")     # 되돌릴 때 함께 돌아가는 것
_hist = {"folder": None, "undo": [], "redo": []}
SEC_MIN, SEC_MAX = 1.5, 60.0


def _snap():
    return json.dumps({k: S.pr.get(k) or {} for k in KEYS}, ensure_ascii=False)


def _load(s):
    S.pr.update(json.loads(s))
    S.save()


def _view(sel=None):
    P = api_make.api_plan({}, {})
    P["undo"], P["redo"] = len(_hist["undo"]), len(_hist["redo"])
    cfg = S.pr.get("items", {})
    P["edited"] = any("dur" in c for c in cfg.values()) or bool(S.pr.get("slide_order")) or bool(S.pr.get("song_cuts"))
    P["sel"] = sel
    return P


def _set(cfg, path, key, v):
    c = cfg.setdefault(path, {})
    if v is None or v == "" or v is False:
        c.pop(key, None)
    else:
        c[key] = v
    if not c:
        cfg.pop(path, None)


def api_timeline(q, b):
    """op: open / durs / order / song / caption / off / reset / undo / redo → 새 구성"""
    op = b.get("op")
    if op == "open" or _hist["folder"] != S.folder:
        _hist.update(folder=S.folder, undo=[], redo=[])
    if op == "open":
        return _view()
    if op in ("undo", "redo"):
        a, z = _hist[op], _hist["redo" if op == "undo" else "undo"]
        if a:
            z.append(_snap())
            _load(a.pop())
        return _view()
    before = _snap()
    cfg = S.pr.setdefault("items", {})
    if op == "durs":                       # {화면: 초 또는 None(자동)}
        for k, v in (b.get("durs") or {}).items():
            _set(cfg, k, "dur", None if v is None else round(min(SEC_MAX, max(SEC_MIN, float(v))), 2))
    elif op == "order":                    # 활동 안에서 화면 순서
        S.pr.setdefault("slide_order", {})[str(b["group"])] = [str(k) for k in b["keys"]]
    elif op == "song":                     # n번째 노래가 시작하는 화면 (None이면 자동)
        cuts = S.pr.setdefault("song_cuts", {})
        if b.get("key"):
            cuts[str(int(b["n"]))] = b["key"]
        else:
            cuts.pop(str(int(b["n"])), None)
    elif op == "caption":
        _set(cfg, b["key"], "caption", (b.get("text") or "").strip())
    elif op == "off":
        for p in b.get("paths") or []:
            _set(cfg, p, "off", True)
    elif op == "reset":
        for p in list(cfg):
            _set(cfg, p, "dur", None)
        S.pr["slide_order"], S.pr["song_cuts"] = {}, {}
    else:
        raise RuntimeError("잘못된 요청이에요")
    if _snap() != before:
        _hist["undo"] = (_hist["undo"] + [before])[-60:]
        _hist["redo"] = []
        S.save()
    return _view()

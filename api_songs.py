"""노래 탭: 보관함, 유튜브 받기·찾기, 추천, 자동 고르기."""
import re, urllib.parse

import groups, songs, songdb
from app_state import DATA, S, _dialog, media_url, run_job



def auto_songs():
    """노래를 안 골랐으면: 추천 목록 중 이미 받아둔 노래 → 최근에 받은 노래 순으로 3곡 자동"""
    lib = songs.library()
    if not lib:
        return 0
    by_title = {m["title"]: m for m in lib}
    pick = []
    try:
        for x in api_song_recommend({}, {}).get("flow", []):
            m = by_title.get(x.get("title"))
            if m and m["id"] not in pick:
                pick.append(m["id"])
    except Exception:
        pass
    for m in sorted(lib, key=lambda m: -(m.get("added") or 0)):
        if len(pick) >= 3:
            break
        if m["id"] not in pick:
            pick.append(m["id"])
    S.pr["songs"] = [{"id": i, "start": 0.0} for i in pick[:3]]
    S.save()
    return len(S.pr["songs"])


def api_songs(q, b):
    sel = S.pr.get("songs", []) if S.pr else []
    lib = songs.library()
    by = {m["id"]: m for m in lib}
    chosen = []
    for s in sel:
        m = by.get(s["id"])
        if m:
            chosen.append({"id": m["id"], "title": m["title"], "dur": m["dur"], "start": s.get("start", 0),
                           "url": media_url(m["path"]), "src": m.get("src", ""), "mood": songs.cached_mood(m["id"])})
    return {"chosen": chosen, "library": [{"id": m["id"], "title": m["title"], "dur": m["dur"], "url": media_url(m["path"]),
                                           "src": m.get("src", ""), "used": any(c["id"] == m["id"] for c in chosen),
                                           "mood": songs.cached_mood(m["id"])} for m in lib],
            "downloader": songs.downloader_version()}


def api_songs_set(q, b):
    if "chosen" in b:
        old = [s["id"] for s in S.pr.get("songs", [])]
        vol = {s["id"]: s["vol"] for s in S.pr.get("songs", []) if "vol" in s}       # 편집 화면에서 정한 소리 크기는 그대로
        S.pr["songs"] = [{"id": c["id"], "start": max(0.0, float(c.get("start") or 0)), **({"vol": vol[c["id"]]} if c["id"] in vol else {})} for c in b["chosen"] if songs.get(c["id"])]
        if [s["id"] for s in S.pr["songs"]] != old:
            S.pr["song_cuts"] = {}          # 노래나 순서가 바뀌면 바뀌는 곳도 다시 자동으로
    S.save()
    return api_songs(q, b)


def api_song_youtube(q, b):
    url = b.get("url", "").strip()
    add = b.get("add", True)

    def job(j):
        def prog(done, tot):
            j["progress"], j["total"] = done, max(1, tot)
            j["msg"] = f"{done / 1e6:.1f} / {tot / 1e6:.1f}MB"
        m = songs.youtube(url, prog, lambda: S.cancel_flags["aux"])
        j["msg"] = "음량 맞추는 중"
        songs.prepared(m["id"])
        if add and S.pr is not None:
            with S.lock:
                if not any(s["id"] == m["id"] for s in S.pr.get("songs", [])):
                    S.pr.setdefault("songs", []).append({"id": m["id"], "start": 0.0})
                    S.save()
        j["result"] = {"title": m["title"], "id": m["id"]}
    run_job("youtube", job, "노래 받기", "aux")
    return {"ok": True}


def api_song_search(q, b):
    items = songs.search(b.get("q", ""), 15)
    have = {}
    chosen = {c["id"] for c in (S.pr.get("songs", []) if S.pr else [])}
    for m in songs.library():
        mm = re.search(r"[?&]v=([A-Za-z0-9_-]{11})|youtu\.be/([A-Za-z0-9_-]{11})", m.get("src") or "")
        if mm:
            have[mm.group(1) or mm.group(2)] = {"sid": m["id"], "used": m["id"] in chosen}
    for it in items:
        h_ = have.get(it["id"])
        it["have"] = bool(h_)
        it["sid"] = h_["sid"] if h_ else None
        it["used"] = bool(h_ and h_["used"])
    return {"q": b.get("q", ""), "items": items}


def api_song_recommend(q, b):
    """활동 이름·사진 날짜에 맞는 동요 추천 (가사 느낌 설명 포함)"""
    if not S.data:
        return {"flow": [], "by_group": [], "season": [], "season_name": ""}
    G = groups.build(S.data, S.scene, S.pr)
    gl = [(g["label"], len(g["active"])) for g in G if g.get("name") or g.get("ai_label")]
    cnt = {}
    for g in G:
        for it in g["active"]:
            m = int(it["date"][5:7])
            cnt[m] = cnt.get(m, 0) + 1
    months = [m for m, _ in sorted(cnt.items(), key=lambda x: -x[1])]
    libl = songs.library()
    have = [m["title"] for m in libl]
    lib = [{"id": m["id"], "title": m["title"], "mood": songs.cached_mood(m["id"])} for m in libl]
    ca = S.pr["style"].get("class_age")
    out = songdb.recommend(gl, months, have, memory=songdb.load_memory(DATA), library=lib,
                           age=int(ca) if str(ca).isdigit() else None)
    out["named"] = len(gl)
    out["groups"] = len(G)
    return out


def handle_song_upload(h):
    name = urllib.parse.unquote(h.headers.get("X-Name", "노래.mp3"))
    n = int(h.headers.get("Content-Length") or 0)
    data = h.rfile.read(n)
    if not data or len(data) < n:
        raise RuntimeError("전송이 끊겼어요. 다시 해주세요")
    m = songs.add_bytes(data, name)
    songs.prepared(m["id"])
    if S.pr is not None and not any(s["id"] == m["id"] for s in S.pr.get("songs", [])):
        S.pr.setdefault("songs", []).append({"id": m["id"], "start": 0.0})
        S.save()
    return {"ok": True, "title": m["title"]}


def api_song_pc(q, b):
    files = _dialog("music") or []
    for f in files:
        m = songs.add_file(f)
        songs.prepared(m["id"])
        if not any(s["id"] == m["id"] for s in S.pr.get("songs", [])):
            S.pr.setdefault("songs", []).append({"id": m["id"], "start": 0.0})
    S.save()
    return api_songs(q, b)


def api_song_edit(q, b):
    if b.get("op") == "remove":
        songs.remove(b["id"])
        S.pr["songs"] = [s for s in S.pr.get("songs", []) if s["id"] != b["id"]]
        S.save()
    elif b.get("op") == "rename":
        songs.rename(b["id"], b.get("title", ""))
        S.touch()
    return api_songs(q, b)


def api_ytdlp_update(q, b):
    def job(j):
        j["msg"] = "받기 기능을 업데이트하는 중"
        v = songs.update_downloader()
        j["result"] = {"version": v}
    run_job("update", job, "받기 기능 업데이트", "aux")
    return {"ok": True}

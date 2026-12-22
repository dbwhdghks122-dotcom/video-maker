"""구성·완성 탭: 구성표, 미리보기 그림, 영상 만들기, 아이별 영상, 활동별 폴더로 내보내기."""
import datetime, hashlib, json, os, re, shutil, subprocess, threading, time, traceback

import api_class, core, groups, planner, render, songs, songdb, ai
from api_photos import item_view
from api_songs import auto_songs
from app_state import DATA, S, _under, busy, media_url, run_job, work_url

# ---------------------------------------------------------------- 미리 그려두기 (썸네일·미리보기)
_warm_flag = threading.Event()


def warm_soon():
    _warm_flag.set()


def _warmer():
    while True:
        _warm_flag.wait()
        _warm_flag.clear()
        time.sleep(0.6)
        try:
            if not S.data or busy("main") and S.jobs["main"]["kind"] == "analyze":
                continue
            rev = S.rev
            P = S.plan()
            if P.get("empty"):
                continue
            still_bytes("intro", None, 760)     # '완성' 탭 첫 화면
            for i in range(len(P["slides"])):
                if S.rev != rev or _warm_flag.is_set():
                    break
                slide_thumb_bytes(P, i, only_if_missing=True)
            if S.rev == rev and not _warm_flag.is_set():
                for w in ("slide", "credits", "message"):
                    still_bytes(w, None, 760)
        except Exception:
            print(traceback.format_exc())


# ---------------------------------------------------------------- 구성
SHOWN = ("tune", "rot", "flip", "zoom", "focus", "in", "vol", "spd", "mv", "tr", "marks", "sound")      # 편집 화면이 알아야 하는 설정


def api_plan(q, b):
    P = S.plan()
    if P.get("empty"):
        return {"empty": True, "warnings": P["warnings"], "rev": S.rev}
    files = {t["id"]: songs.get(t["id"]) for t in P["tracks"]}
    tr = [dict({k: t[k] for k in ("id", "title", "t0", "t1", "cut", "short", "src_start", "length", "energy", "bpm", "tl_start", "fade_in", "fade_out", "vol", "gain", "dur")},
               mood=songs.mood_of(t["energy"]), url=media_url(files[t["id"]]["path"]) if files[t["id"]] else "",
               own=str(i) in (S.pr.get("song_cuts") or {})) for i, t in enumerate(P["tracks"])]
    slides, icfg = [], S.pr.get("items", {})
    keys = thumb_keys(P)
    for k, u in enumerate(P["slides"]):
        v = {"i": k, "kind": u["kind"], "n": len(u["items"]), "start": round(u["start"], 2), "dur": round(u["dur"], 2),
             "group": u["group"], "label": u["group_label"], "first": u["first_in_group"],
             "chapter": u["chapter"], "caption": u["caption"], "song": u["song"], "key": u["key"],
             "items": [dict(item_view(it), set={k: x for k, x in (icfg.get(it["path"]) or {}).items() if k in SHOWN[:5]}) for it in u["items"]], "lay": u.get("lay", 0), "card": bool(u.get("card")), "own": u["own"],
             "max": round(u["room"], 1) if u["kind"] == "clip" else 60,
             "extra": bool(u.get("extra")), "trans": u["trans"], "set": {k: x for k, x in (icfg.get(u["key"]) or {}).items() if k in SHOWN},
             "thumb": f"/api/slide_thumb?i={k}&k={keys[k]}"}
        if u["kind"] == "month":
            v["label"], v["sub"] = u["label"], u.get("sub", "")
        elif u["kind"] == "text":
            v["text"] = u["text"]
        elif u["kind"] == "clip":
            it = u["items"][0]
            v["clip"] = {"in": u["in"], "spd": u["spd"], "len": it.get("dur", 4), "url": media_url(os.path.join(S.folder, it["path"])),
                         "rect": render.clip_rect(it, icfg.get(u["key"]) or {}, S.pr["style"].get("theme"), P.get("aspect"))}
        slides.append(v)
    return {"rev": S.rev, "total": round(P["total"], 1), "intro": round(P["intro"], 2), "end_start": round(P["end_start"], 2),
            "credits": round(P["credits"], 1), "message": round(P["message"], 1), "tracks": tr, "slides": slides,
            "voices": [{**{k: v[k] for k in ("id", "name", "at", "len", "vol")}, "url": media_url(v["file"])} for v in P["voices"]], "trans": P["trans"], "music": P["music"], "lack": P["lack"], "clip_sound": S.pr["style"].get("clip_sound", True) is not False,
            "stats": P["stats"], "counts": P["counts"], "warnings": P["warnings"], "period": P["period"], "season": P["season"],
            "target": S.pr["style"].get("target", 480), "auto": S.pr["style"].get("auto_len", True), "photos": P["counts"].get("photos"),
            "hidden_out": P.get("hidden_out", 0), "privacy": P.get("privacy", {}), "blurred": len(P.get("blur") or {}),
            "aspect": P.get("aspect", "16:9"), "auto_aspect": P.get("auto_aspect", "16:9"),
            "year": bool(S.pr["style"].get("year")),
            "kid_tn": {"on": bool(P.get("kid_tn")), "dur": sum(p["dur"] for p in P.get("kid_tn") or []),
                       "pages": [[{"name": c["name"], "la": c["la"], "lb": c["lb"], "a": bool(c["a"])} for c in p["kids"]] for p in P.get("kid_tn") or []]},
            "then_now": ({"dur": P["then_now"]["dur"], "la": P["then_now"]["la"], "lb": P["then_now"]["lb"],
                          "a": work_url("thumbs", P["then_now"]["a"]["uid"] + ".jpg"), "b": work_url("thumbs", P["then_now"]["b"]["uid"] + ".jpg")}
                         if P.get("then_now") else None)}


def api_style(q, b):
    st = S.pr["style"]
    for k, v in b.items():
        if k in core.PROJECT_DEFAULTS["style"] and k not in ("class_name", "class_age"):
            st[k] = v
    for k, k2 in (("class_name", "name"), ("class_age", "age")):       # 반 이름·나이는 '우리 반'에도 같이
        if k in b:
            if api_class.mine():
                S.g["klass"][k2] = (b[k] or "").strip()
                S.pr["klass_id"] = S.g["klass"]["id"]
                S.save_global()
            st[k] = b[k]
    S.save()
    return {"style": st}
# ---------------------------------------------------------------- 그림
_thumb_lock = threading.Semaphore(2)
_still_lock = threading.Lock()          # 크게 보는 그림은 작은 그림들을 기다리지 않게 따로
THUMB_W = 420


def thumb_keys(P):
    """화면마다 그림 번호: 그림에 보이는 것이 바뀔 때만 달라짐 → 안 바뀐 그림은 폰이 다시 받지 않음"""
    if "_thumb_keys" in P:
        return P["_thumb_keys"]
    st, icfg = S.pr["style"], S.pr.get("items", {})
    gr = S.pr.get("groups", {})
    blur = P.get("blur") or {}
    cut = os.path.join(core.work_dir(S.folder), "cutout")
    cut = set(os.listdir(cut)) if os.path.isdir(cut) else ()     # 오린 아이 스티커가 생기면 그림도 새로
    first, out = {}, []
    for u in P["slides"]:
        first.setdefault(u.get("group"), len(first))     # 몇 번째 활동인지 (자동 이름표 모양이 여기에 맞춰 돌아감)
    for u in P["slides"]:
        g = u.get("group")
        mine = [icfg.get(it.get("xk") or it["path"], {}) for it in u["items"]]
        what = [[it["path"] for it in u["items"]], u["kind"], [[c.get(k) for k in ("tune", "rot", "flip", "zoom", "focus")] for c in mine], icfg.get(u["key"], {}).get("marks"),
                icfg.get(u["key"], {}).get("mv"), u.get("text"), u.get("in") if u["kind"] == "clip" else 0, st.get("theme"), P.get("aspect"), bool(st.get("motion")),
                st.get("enhance"), THUMB_W, u.get("lay", 0), u.get("label"), u.get("sub"),
                [icfg.get(it["path"], {}).get("focus") for it in u["items"]],
                [blur.get(it["id"]) for it in u["items"]], 5, u.get("group_label"),
                u.get("caption") if st.get("theme") in ("kids", "story") else "", u.get("first_in_group"),
                gr.get("deco", {}).get(g), bool(u.get("card")), gr.get("look", {}).get(g),
                st.get("label_shape"), st.get("label_color"), st.get("act_pics"), first[g] if g else 0,
                [icfg.get(it["path"], {}).get("card") for it in u["items"]], st.get("title_font"), st.get("body_font"),
                [it["uid"] + ".png" in cut for it in u["items"]] if u.get("first_in_group") else 0]
        out.append(hashlib.md5(json.dumps(what, ensure_ascii=False).encode("utf-8")).hexdigest()[:16])
    P["_thumb_keys"] = out
    return out


def _thumb_path(key):
    return os.path.join(core.work_dir(S.folder), "slide_cache", key + ".jpg")


def _read(p):
    with open(p, "rb") as f:
        return f.read()


def slide_thumb_bytes(P, i, only_if_missing=False):
    if i >= len(P["slides"]):
        return None
    p = _thumb_path(thumb_keys(P)[i])
    if not os.path.exists(p):
        with _thumb_lock:
            if not os.path.exists(p):
                jpg = render.slide_thumb(S.folder, S.data, S.pr, P, i, THUMB_W)
                os.makedirs(os.path.dirname(p), exist_ok=True)
                tmp = f"{p}.{threading.get_ident()}.tmp"
                with open(tmp, "wb") as f:
                    f.write(jpg)
                core.replace(tmp, p)
                return jpg
    return None if only_if_missing else _read(p)


def api_slide_thumb(q):
    key = q.get("k", [""])[0]
    if re.fullmatch(r"[0-9a-f]{16}", key) and os.path.exists(_thumb_path(key)):
        return _read(_thumb_path(key))
    P = S.plan()
    if P.get("empty"):
        return None
    i = int(q.get("i", ["0"])[0])
    if key and key in thumb_keys(P):            # 그사이 순서가 바뀌었어도 맞는 그림으로
        i = thumb_keys(P).index(key)
    elif key:
        return None
    return slide_thumb_bytes(P, i)


_ai_busy = threading.Lock()


def _ai_later(u):
    """이 화면에 쓸 AI 그림(오린 스티커·선명한 사진)이 아직 없으면 뒤에서 만들고, 되면 화면을 새로 고침"""
    if not (ai.ok("cutout") or ai.ok("sr")) or not _ai_busy.acquire(blocking=False):
        return
    folder, data, pr = S.folder, S.data, S.pr

    def run():
        try:
            if ai.prepare(folder, data, pr, [u]) and S.folder == folder:
                S.touch()
        except Exception as e:
            print("AI 준비 건너뜀:", e)
        finally:
            _ai_busy.release()
    threading.Thread(target=run, daemon=True).start()


def still_bytes(which, i, px, bare=False):
    rev = S.rev
    key = (rev, which, i, px, bare)
    if key in S.stills:
        return S.stills[key]
    P = S.plan()
    if P.get("empty"):
        return None
    with _still_lock:
        if key in S.stills:
            return S.stills[key]
        jpg = render.still3(S.folder, S.data, S.pr, P, which, px, i, bare=bare)
        if len(S.stills) > 40:
            for k in sorted(S.stills, key=lambda k: k[0])[:20]:
                S.stills.pop(k, None)
        if S.rev == rev:                # 그리는 동안 뭔가 바뀌었으면 기억하지 않음
            S.stills[key] = jpg
    if which == "slide" and i is not None and i < len(P["slides"]):
        _ai_later(P["slides"][i])
    return jpg


def api_still(q):
    which = q.get("w", ["intro"])[0]
    i = q.get("i", [None])[0]
    px = int(q.get("px", ["900"])[0])
    px = 760 if px <= 800 else 1100
    return still_bytes(which, int(i) if i not in (None, "") else None, px, q.get("bare", [""])[0] == "1")


# ---------------------------------------------------------------- 만들기
def api_render(q, b):
    preview = bool(b.get("preview"))
    draft = bool(b.get("draft")) and not preview      # 초안: 자동으로 정한 그대로, 작은 화질로 빨리
    pfrom = b.get("from")
    pfrom = int(pfrom) if (preview and pfrom is not None) else None
    auto_n = 0
    if S.folder and S.data and not S.pr.get("songs"):      # 노래를 안 골랐으면 알아서
        auto_n = auto_songs()
    P = S.plan()
    if P.get("empty"):
        raise RuntimeError("사진을 먼저 올려주세요")
    folder, data, pr = S.folder, S.data, json.loads(json.dumps(S.pr))
    name = render.safe_name(os.path.basename(folder))
    if preview:
        out = os.path.join(core.work_dir(folder), "미리보기.mp4")
    else:
        out = os.path.join(S.out_dir(), f"{name}_{datetime.datetime.now().strftime('%m%d_%H%M')}{'_초안' if draft else ''}.mp4")
        base, k = out[:-4], 2
        while os.path.exists(out):              # 같은 분에 또 만들어도 앞 영상을 덮어쓰지 않게
            out, k = f"{base}_{k}.mp4", k + 1

    def job(j):
        def prog(i, tot):
            j["progress"], j["total"] = i, max(1, tot)
        t0 = time.time()
        q = "small" if draft else pr["style"].get("quality", "kakao")
        try:          # AI(오린 스티커·선명한 사진)를 미리 만들어 둠 — 없으면 건너뜀
            sl = P["slides"] if not preview else P["slides"][(pfrom or 0):(pfrom or 0) + 12]
            def aprog(i, n):
                j["msg"] = f"AI 준비 중 {i}/{n}"
            ai.prepare(folder, data, pr, sl, aprog, lambda: S.cancel_flags["main"])
            j["msg"] = ""
        except InterruptedError:
            raise
        except Exception as e:
            print("AI 준비 건너뜀:", e)
        r = render.render3(folder, data, pr, P, out, q, preview, prog, lambda: S.cancel_flags["main"], preview_from=pfrom)
        if not preview and not S.cancel_flags["main"] and r.get("seconds"):
            sp = S.g.setdefault("speed", {})          # 영상 1초당 걸린 시간 → 다음번 예상 시간
            sp[q] = round((time.time() - t0) / r["seconds"], 3)
            if r.get("mb"):
                S.g.setdefault("mbps", {})[q] = round(r["mb"] / r["seconds"], 4)   # 다음번 예상 용량
            S.save_global()
            try:   # 이 영상에 넣은 노래를 활동 이름·달과 함께 기억 → 다음 추천에 먼저
                songdb.remember(DATA, P, {m["id"]: m["title"] for m in songs.library()})
            except Exception as e:
                print("노래 기억 실패:", e)
        r["url"] = media_url(out)
        r["download"] = media_url(out, dl=True)
        r["name"] = os.path.basename(out)
        r["preview"], r["draft"] = preview, draft
        if not preview and q == "kakao" and r.get("mb") and r["mb"] > KAKAO_MB:
            try:
                j["msg"] = "카톡용으로 나누는 중"
                r["parts"] = split_for_kakao(out, P, r["mb"])
            except Exception as e:
                print("나누기 실패:", e)
        j["result"] = r
    run_job("preview" if preview else "render", job, "미리보기" if preview else "초안 만들기" if draft else "영상 만들기")
    return {"ok": True, "auto_songs": auto_n}
# ---------------------------------------------------------------- 긴 영상 나누기 (카톡 300MB)
KAKAO_MB = 295


def split_for_kakao(path, P, mb, n=None):
    """카톡 한 파일 한도(300MB)를 넘으면 활동이 바뀌는 곳에서 1부·2부…로 나눔 (다시 인코딩 없이)"""
    n = n or int(mb // KAKAO_MB) + 1
    total = float(P.get("total") or 0)
    if n < 2 or total <= 0:
        return []
    cuts = sorted({float(s.get("start", 0)) for s in P.get("slides", []) if s.get("kind") == "month" or s.get("first_in_group")})
    marks = []
    for k in range(1, n):
        want = total * k / n
        near = min(cuts, key=lambda c: abs(c - want)) if cuts else want
        marks.append(near if abs(near - want) < total / n * 0.25 else want)     # 활동이 너무 길면 그냥 가운데서
    marks = [0.0] + sorted(set(m for m in marks if 5 < m < total - 5)) + [total]
    base, ext = os.path.splitext(path)
    files = []
    for k in range(len(marks) - 1):
        o = f"{base}_{k + 1}부{ext}"
        cmd = [core.ffmpeg_exe(), "-y", "-v", "error", "-ss", f"{marks[k]:.2f}", "-i", path, "-t", f"{marks[k + 1] - marks[k]:.2f}", "-c", "copy", "-movflags", "+faststart", o]
        subprocess.run(cmd, check=True, creationflags=core.NOWIN)
        files.append(o)
    if n < 12 and any(os.path.getsize(o) / 1e6 > KAKAO_MB for o in files):      # 그래도 큰 조각이 있으면 더 잘게
        for o in files:
            os.remove(o)
        return split_for_kakao(path, P, mb, n + 1)
    return [{"name": os.path.basename(o), "url": media_url(o), "download": media_url(o, dl=True), "mb": round(os.path.getsize(o) / 1e6, 1)} for o in files]


# ---------------------------------------------------------------- 활동별 폴더로 내보내기 (고른 사진만)
ALBUM_MAX = 100          # 키즈노트 앨범에 한 번에 올릴 수 있는 사진 수


def _same(o, st):
    have = os.stat(o)
    return have.st_size == st.st_size and abs(have.st_mtime - st.st_mtime) < 3


def _free_name(d, src):
    """폴더 d에 넣을 이름. 같은 사진이 이미 있으면 None, 이름만 같은 다른 사진이면 뒤에 번호."""
    st = os.stat(src)
    base, ext = os.path.splitext(os.path.basename(src))
    for k in range(1, 1000):
        o = os.path.join(d, base + (f"_{k}" if k > 1 else "") + ext)
        if not os.path.exists(o):
            return o
        if _same(o, st):
            return None
    return None


def _export_sets(by):
    """[(폴더 이름, 사진들)] — by: act 활동별 / kid 아이별"""
    if by == "kid":
        kidx = planner.kid_index(S.data, S.pr)
        cfg = S.pr.get("items", {})
        its = [it for it in S.data["items"] if it["kind"] == "photo" and core.in_range(S.pr, it) and not (cfg.get(it["path"]) or {}).get("off")]
        kids = core.children(S.data, S.pr)
        order = [k for k in S.pr.get("roster", []) if k in kids] + [k for k in kids if k not in S.pr.get("roster", [])]
        return [(songs.safe(k).strip(), [it for it in its if k in kidx.get(it["id"], {})]) for k in order]
    out = []
    for g in groups.build(S.data, S.scene, S.pr):
        d0 = datetime.datetime.fromisoformat(g["start"])
        name = songs.safe(g["name"] or g.get("label") or g.get("auto_name") or "활동").strip()
        out.append((f"{d0.month:02d}.{d0.day:02d}_{name}", g["active"]))
    return out


def api_export(q, b):
    """고른 사진만 폴더로. split이면 100장씩 나눠 담음 (키즈노트 앨범 한 번에 올리는 한도)"""
    if not S.data:
        raise RuntimeError("사진을 먼저 분석해 주세요")
    by = "kid" if b.get("by") == "kid" else "act"
    sets = [(n, sorted(its, key=lambda x: x["date"])) for n, its in _export_sets(by) if its]
    if not sets:
        raise RuntimeError("먼저 '아이' 탭에서 얼굴에 이름을 붙여주세요" if by == "kid" else "내보낼 사진이 없어요")
    dest = (b.get("path") or "").strip() or S.out_dir()
    dest = os.path.join(dest, "아이별 사진" if by == "kid" else "활동별 사진")
    folder, split = S.folder, b.get("split", True)

    def job(j):
        j["total"] = max(1, sum(len(its) for _, its in sets))
        k = n = made = 0
        for name, its in sets:
            size = ALBUM_MAX if split else len(its)
            parts = [its[i:i + size] for i in range(0, len(its), size)]
            dirs = [os.path.join(dest, name if len(parts) == 1 else f"{name} ({i + 1})") for i in range(len(parts))]
            have = {}                       # 전에 내보낸 사진이 다른 묶음 폴더에 있으면 또 넣지 않음
            for d in {os.path.join(dest, name)} | {os.path.join(dest, x) for x in (os.listdir(dest) if os.path.isdir(dest) else []) if re.fullmatch(re.escape(name) + r" \(\d+\)", x)}:
                if os.path.isdir(d):
                    for e in os.scandir(d):
                        have.setdefault((e.stat().st_size, int(e.stat().st_mtime)), e.path)
            for d, part in zip(dirs, parts):
                os.makedirs(d, exist_ok=True)
                made += 1
                for it in part:
                    if S.cancel_flags["main"]:
                        raise InterruptedError()
                    src = os.path.join(folder, it["path"])
                    k += 1
                    j["progress"] = k
                    st = os.stat(src)
                    o = None if (st.st_size, int(st.st_mtime)) in have else _free_name(d, src)
                    if o:
                        shutil.copy2(src, o)      # 사본이라 여기서 고치거나 지워도 원본은 그대로
                        n += 1
        j["result"] = {"folders": made, "files": n, "same": k - n, "dest": dest, "by": by}
        j["msg"] = f"{made}개 폴더에 {n}장"
    run_job("export", job, "아이별 폴더로 내보내기" if by == "kid" else "활동별 폴더로 내보내기")
    return {"ok": True, "dest": dest}


# ---------------------------------------------------------------- 아이별 짧은 영상
def kid_items(name):
    names = core.cluster_names(S.data, S.pr)
    ex = set(S.pr.get("excluded", []))
    ids = {f["item"] for f in S.data["faces"] if names.get(f["cluster"]) == name and f["uid"] not in ex}
    return [it for it in S.data["items"] if it["id"] in ids and core.in_range(S.pr, it) and not (S.pr.get("items", {}).get(it["path"]) or {}).get("off")]


def api_kid_videos(q, b):
    if not S.data:
        raise RuntimeError("사진을 먼저 분석해 주세요")
    kids = core.children(S.data, S.pr)
    want = [n for n in (b.get("names") or list(kids)) if n in kids]
    want = [n for n in want if len(kid_items(n)) >= 5]
    if not want:
        raise RuntimeError("사진이 5장 이상 나온 아이가 없어요")
    if not S.pr.get("songs"):
        auto_songs()
    folder, data = S.folder, S.data
    dest = os.path.join(S.out_dir(), "아이별")
    os.makedirs(dest, exist_ok=True)
    base_pr = json.loads(json.dumps(S.pr))

    def job(j):
        j["total"] = len(want) * 100
        done = []
        for k, name in enumerate(want):
            if S.cancel_flags["main"]:
                raise InterruptedError()
            keep = {it["path"] for it in kid_items(name)}
            pr = json.loads(json.dumps(base_pr))
            for it in data["items"]:
                if it["path"] not in keep:
                    pr.setdefault("items", {}).setdefault(it["path"], {})["off"] = True
            st = pr["style"]
            given = name[1:] if len(name) == 3 and re.fullmatch(r"[가-힣]{3}", name) else name   # 김하늘 → 하늘이의
            call = given + ("이" if re.fullmatch(r"[가-힣]+", given) and core.has_batchim(given) else "")
            st.update({"title": f"{call}의 {{계절}} 이야기", "auto_len": False, "target": max(40, min(100, len(keep) * 3.2)),
                       "credits": False, "chapters": True, "then_now": {}, "kid_tn": False})
            pr["roster"] = [name]
            pr["extra"] = [e for e in pr.get("extra") or [] if e.get("paths") and all(x in keep for x in e["paths"])]     # 다른 아이 사진·글자 화면·목소리는 빼고
            pr["voices"], pr["slide_order"], pr["song_cuts"] = [], {}, {}
            P = planner.plan(folder, data, S.scene, pr)
            if P.get("empty"):
                continue
            j["msg"] = f"{name} ({k + 1}/{len(want)})"
            out = os.path.join(dest, f"{render.safe_name(name)}_{datetime.datetime.now().strftime('%m%d')}.mp4")

            def prog(i, tot, k=k):
                j["progress"] = k * 100 + int(100 * i / max(1, tot))
            try:
                ai.prepare(folder, data, pr, P["slides"], None, lambda: S.cancel_flags["main"])
            except InterruptedError:
                raise
            except Exception as e:
                print("AI 준비 건너뜀:", e)
            render.render3(folder, data, pr, P, out, "kakao", False, prog, lambda: S.cancel_flags["main"])
            done.append({"name": name, "file": os.path.basename(out), "url": media_url(out), "download": media_url(out, dl=True)})
        j["progress"] = j["total"]
        j["result"] = {"videos": done, "dir": dest}
    run_job("kidvideo", job, "아이별 영상 만들기")
    return {"ok": True, "n": len(want)}


def api_kid_list(q, b):
    if not S.data:
        return {"kids": []}
    kids = core.children(S.data, S.pr)
    d = os.path.join(S.out_dir(), "아이별")
    have = {f.split("_")[0] for f in os.listdir(d)} if os.path.isdir(d) else set()
    return {"kids": [{"name": n, "photos": len(kid_items(n)), "made": render.safe_name(n) in have} for n in kids]}


def api_outputs(q, b):
    d = S.out_dir()
    out = []
    files = [(f, os.path.join(d, f)) for f in os.listdir(d)]
    kd = os.path.join(d, "아이별")
    if os.path.isdir(kd):
        files += [("아이별/" + f, os.path.join(kd, f)) for f in os.listdir(kd)]
    for f, p in sorted(files, key=lambda x: -os.path.getmtime(x[1])):
        if f.lower().endswith(".mp4"):
            out.append({"name": f, "url": media_url(p), "download": media_url(p, dl=True),
                        "mb": round(os.path.getsize(p) / 1e6, 1),
                        "time": datetime.datetime.fromtimestamp(os.path.getmtime(p)).strftime("%m/%d %H:%M")})
    return {"outputs": out, "dir": d}


def api_output_delete(q, b):
    d = S.out_dir()
    nm = b.get("name", "")
    sub = "아이별" if nm.startswith("아이별/") else ""
    p = os.path.normpath(os.path.join(d, sub, os.path.basename(nm)))
    if _under(p, d) and os.path.isfile(p):
        os.remove(p)
    return api_outputs(q, b)


S.on_plan = warm_soon
threading.Thread(target=_warmer, daemon=True).start()

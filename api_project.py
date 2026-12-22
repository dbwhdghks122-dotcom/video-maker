"""프로젝트: 만들기·열기·기간·저장 위치, PC 폴더 둘러보기·가져오기, 폰 업로드, 1년 모음."""
import datetime, os, re, shutil, sys, threading, time, traceback, urllib.parse

import core, songs, yearpack, ai
import api_class
from api_photos import pre_analyze, schedule_auto_analyze
from api_system import gpu_hint
from app_state import DATA, DEFAULT_PROJ, MEDIA_EXT, S, VERSION, _dialog, _mc, _under, busy, in_app, job_view, lan_ip, lan_ips, media_count, open_path, proj_bases, run_job, trash_dir



# ---------------------------------------------------------------- 1년 모음 영상
def api_year_preview(q, b):
    paths = [os.path.normpath(p) for p in (b.get("paths") or [])]
    if not paths:   # 후보 목록: 1년 모음이 아닌 프로젝트 전부
        cands = []
        for x in projects_list():
            pr = core.load_project(x["path"])
            if pr.get("style", {}).get("year"):
                continue
            cands.append(x)
        return {"projects": yearpack.summary([x["path"] for x in cands])}
    return {"projects": yearpack.summary(paths)}


def api_year_create(q, b):
    paths = [os.path.normpath(p) for p in (b.get("paths") or [])]
    if not paths:
        raise RuntimeError("프로젝트를 골라주세요")
    name = songs.safe(b.get("name", "")).strip() or (datetime.date.today().strftime("%Y") + " 1년 모음")
    dest = os.path.join(S.proj_dir, name)
    k = 2
    while os.path.exists(dest):
        dest = os.path.join(S.proj_dir, f"{name} ({k})")
        k += 1

    def job(j):
        def prog(i, n, msg):
            j["progress"], j["total"], j["msg"] = i, max(1, n), msg
        yearpack.create(paths, dest, prog, lambda: S.cancel_flags["main"])
        S.open(dest)
        S.want_analyze = True      # 끝나면 고른 사진만 바로 분석
        j["result"] = {"path": dest, "name": os.path.basename(dest)}
    run_job("year", job, "1년 모음 만들기")
    return {"ok": True, "path": dest}


def projects_list():
    out = []
    seen = set()
    cands = []
    for base in proj_bases():
        if os.path.isdir(base):
            cands += [os.path.join(base, d) for d in os.listdir(base) if d not in ("휴지통",) and not d.startswith(".")]
    cands += S.g.get("recent", [])
    for p in cands:
        p = os.path.normpath(p)
        if p in seen or not os.path.isdir(p):
            continue
        seen.add(p)
        a = os.path.join(core.work_dir(p), "analysis.json")
        out.append({"path": p, "name": os.path.basename(p), "mtime": os.path.getmtime(a) if os.path.exists(a) else os.path.getmtime(p),
                    "current": bool(S.folder and os.path.normpath(S.folder) == p),
                    "in_app": in_app(p), "range": (core.load_project(p).get("range") if in_app(p) else None)})
    out.sort(key=lambda x: -x["mtime"])
    return out


def api_state(q, b):
    out = {"version": VERSION, "folder": S.folder, "name": os.path.basename(S.folder) if S.folder else None,
           "analyzed": bool(S.data), "job": job_view("main"), "aux": job_view("aux"), "lan": f"http://{lan_ip()}:{S.port}", "lan_all": [f"http://{i}:{S.port}" for i in lan_ips()],
           "rev": S.rev, "speed": S.g.get("speed", {}), "gpu_hint": gpu_hint(), "ai": {k: ai.ok(k) for k in ("scene", "faces", "caption", "speech")}, "sizes": S.g.get("mbps", {}), "in_project": in_app(S.folder), "proj_missing": S.proj_missing, "klass": api_class.view()}
    if S.folder:
        out["style"] = S.pr["style"]
        out["roster"] = S.pr.get("roster", [])
        out["files"] = media_count()
        out["range"] = S.pr.get("range")
        if S.data:
            inr = [i for i in S.data["items"] if core.in_range(S.pr, i)]
            out["photos"] = sum(1 for i in inr if i["kind"] == "photo")
            out["videos"] = sum(1 for i in inr if i["kind"] == "video")
            out["outside"] = len(S.data["items"]) - len(inr)
            out["new_files"] = max(0, out["files"] - len(S.data["items"]))
            out["kids"] = len(core.children(S.data, S.pr))
            out["songs"] = len(S.pr.get("songs", []))
    return out


def api_projects(q, b):
    return {"projects": projects_list(), "base": S.proj_dir}


def _clean_range(b):
    a, z = (b.get("from") or "")[:10], (b.get("to") or "")[:10]
    for v in (a, z):
        if v:
            datetime.date.fromisoformat(v)     # 날짜 모양 확인
    if a and z and a > z:
        a, z = z, a
    return {"from": a, "to": z} if (a or z) else None


def range_name(r):
    """'2026 겨울 (11.1~12.31)' 처럼 기간으로 지은 이름"""
    a = datetime.date.fromisoformat(r["from"]) if r.get("from") else None
    z = datetime.date.fromisoformat(r["to"]) if r.get("to") else None
    mid = a + (z - a) / 2 if a and z else (a or z)
    m = mid.month
    season = "봄" if 3 <= m <= 5 else "여름" if 6 <= m <= 8 else "가을" if 9 <= m <= 11 else "겨울"
    f = lambda d: f"{d.month}.{d.day}" if d else ""
    return f"{(a or z).year} {season} ({f(a)}~{f(z)})"


def api_project_new(q, b):
    raw = (b.get("name") or "").strip()
    name = songs.safe(raw).strip() if raw else ""
    rng = _clean_range(b)
    if not name:
        name = range_name(rng) if rng else datetime.date.today().strftime("%Y년 %m월 영상")
    p = os.path.join(S.proj_dir, name)
    k = 2
    while os.path.exists(p) and os.listdir(p):
        p = os.path.join(S.proj_dir, f"{name} ({k})")
        k += 1
    os.makedirs(os.path.join(p, "사진"), exist_ok=True)
    S.open(p)
    if rng:
        S.pr["range"] = rng
        S.save()
    # 지난 프로젝트의 반 이름·명단·노래 설정을 이어받기
    prev = [x for x in projects_list() if x["path"] != os.path.normpath(p)]
    if prev:
        try:
            old = core.load_project(prev[0]["path"])
            for k2 in ("theme", "aspect", "ending", "title", "subtitle", "title_font", "body_font", "quality", "tempo", "motion",
                       "label_shape", "label_color", "act_pics"):
                if k2 in old["style"]:
                    S.pr["style"][k2] = old["style"][k2]
            if not S.g.get("auto_aspect_default"):   # v3.6부터: 화면 모양은 사진에 맞춰 자동, 움직임 없음
                S.pr["style"]["aspect"] = "auto"
                S.pr["style"]["motion"] = False
                S.g["auto_aspect_default"] = True
                S.save_global()
            if not S.g.get("story_default"):   # v3.4부터: 첫 새 프로젝트는 '카드+사진' 테마로
                S.pr["style"]["theme"] = "story"
                S.g["story_default"] = True
                S.g["kids_default"] = True
                S.save_global()
        except Exception:
            print(traceback.format_exc())
    api_class.adopt(S.pr)               # 반 이름·명단은 '우리 반'에서
    S.save()
    return api_state(q, b)


def api_project_open(q, b):
    p = b.get("path", "").strip().strip('"')
    if not os.path.isdir(p):
        raise RuntimeError("폴더를 찾을 수 없어요")
    fresh = not os.path.exists(os.path.join(core.work_dir(p), "project.json"))
    S.open(p)
    if fresh:
        api_class.adopt(S.pr)
        S.save()
    return api_state(q, b)


# ---------------------------------------------------------------- 기간 (프로젝트에 찍은 날짜 범위)
def api_project_range(q, b):
    if not S.folder:
        raise RuntimeError("먼저 프로젝트를 만들어주세요")
    rng = None if b.get("clear") else _clean_range(b)
    if rng:
        S.pr["range"] = rng
    else:
        S.pr.pop("range", None)
    S.save()
    return api_state(q, b)


# ---------------------------------------------------------------- 저장 위치 · PC 폴더 둘러보기 (폰에서도)
def _free_gb(p):
    try:
        while p and not os.path.exists(p):
            p = os.path.dirname(p)
        return round(shutil.disk_usage(p).free / 1e9, 1)
    except Exception:
        return None


def _places():
    home = os.path.expanduser("~")
    cand = [("바탕화면", os.path.join(home, "Desktop")), ("바탕화면 (OneDrive)", os.path.join(home, "OneDrive", "바탕 화면")),
            ("바탕화면 (OneDrive)", os.path.join(home, "OneDrive", "Desktop")), ("문서", os.path.join(home, "Documents")),
            ("사진", os.path.join(home, "Pictures")), ("다운로드", os.path.join(home, "Downloads")), ("영상 만들기 폴더", DATA)]
    out, seen = [], set()
    for label, p in cand:
        if os.path.isdir(p) and os.path.normcase(p) not in seen:
            seen.add(os.path.normcase(p))
            out.append({"label": label, "path": p})
    if sys.platform == "win32":
        import string
        for L in string.ascii_uppercase:
            d = f"{L}:\\"
            if os.path.exists(d):
                out.append({"label": f"{L} 드라이브", "path": d, "drive": True, "free": _free_gb(d)})
    else:
        out.append({"label": "/", "path": "/", "drive": True, "free": _free_gb("/")})
    return out
HIDE_DIRS = {"$Recycle.Bin", "System Volume Information", "Recovery", "PerfLogs", "AppData", "Windows", "ProgramData",
             "Program Files", "Program Files (x86)", core.WORK, "__pycache__", "node_modules"}


def api_fs_list(q, b):
    p = (b.get("path") or "").strip().strip('"')
    if not p:
        return {"path": "", "places": _places(), "dirs": [], "media": 0}
    p = os.path.normpath(p)
    if not os.path.isdir(p):
        raise RuntimeError("폴더를 찾을 수 없어요")
    dirs, media, n = [], 0, 0
    try:
        with os.scandir(p) as it:
            for e in it:
                n += 1
                if n > 20000:
                    break
                try:
                    if e.is_dir(follow_symlinks=False):
                        if e.name.startswith((".", "$", "~")) or e.name in HIDE_DIRS:
                            continue
                        dirs.append({"name": e.name, "path": e.path})
                    elif os.path.splitext(e.name)[1].lower() in MEDIA_EXT:
                        media += 1
                except OSError:
                    pass
    except PermissionError:
        raise RuntimeError("이 폴더는 열 수 없어요 (권한)")
    dirs.sort(key=lambda d: d["name"].lower())
    parent = os.path.dirname(p)
    return {"path": p, "name": os.path.basename(p) or p, "parent": parent if parent != p else "", "dirs": dirs[:800],
            "media": media, "free": _free_gb(p)}


def api_fs_mkdir(q, b):
    base = os.path.normpath((b.get("path") or "").strip())
    name = songs.safe(b.get("name", "")).strip()
    if not name or not os.path.isdir(base):
        raise RuntimeError("폴더 이름을 넣어주세요")
    d = os.path.join(base, name)
    os.makedirs(d, exist_ok=True)
    return {"path": d}


def _writable(d):
    try:
        os.makedirs(d, exist_ok=True)
        t = os.path.join(d, ".쓰기확인.tmp")
        open(t, "w").close()
        os.remove(t)
        return True
    except Exception:
        return False


def _dir_mb(p):
    tot = 0
    for root, ds, fs in os.walk(p):
        for f in fs:
            try:
                tot += os.path.getsize(os.path.join(root, f))
            except OSError:
                pass
    return round(tot / 1e6)


def api_storage(q, b):
    g = S.g.get("out_dir") or ""
    out = {"proj_dir": S.proj_dir, "default_proj": DEFAULT_PROJ, "is_default": os.path.normcase(S.proj_dir) == os.path.normcase(os.path.normpath(DEFAULT_PROJ)),
           "proj_missing": S.proj_missing, "free_proj": _free_gb(S.proj_dir),
           "out_dir": g, "out_missing": bool(g and not os.path.isdir(g)), "free_out": _free_gb(g) if g else None,
           "cur_out": S.out_dir() if S.folder else None}
    if b.get("sizes"):
        out["projects"] = [{"name": x["name"], "path": x["path"], "mb": _dir_mb(x["path"]), "here": _under(x["path"], S.proj_dir)}
                           for x in projects_list() if x["in_app"]]
    return out


def api_storage_set(q, b):
    kind, p = b.get("kind"), (b.get("path") or "").strip().strip('"')
    if kind == "out":
        if p and not _writable(p):
            raise RuntimeError("이 폴더에는 저장할 수 없어요")
        S.g["out_dir"] = os.path.normpath(p) if p else ""
    elif kind == "proj":
        p = os.path.normpath(p) if p else DEFAULT_PROJ
        if os.path.dirname(p) == p:
            raise RuntimeError("드라이브 바로 아래 말고, 폴더를 하나 만들어서 골라주세요")
        if _under(p, core.APP_DIR):
            raise RuntimeError("프로그램 폴더 안에는 저장할 수 없어요 (업데이트할 때 지워질 수 있어요)")
        if not _writable(p):
            raise RuntimeError("이 폴더에는 저장할 수 없어요")
        old = S.proj_dir
        bases = [x for x in S.g.get("proj_bases", []) if os.path.normcase(x) != os.path.normcase(p)]
        if os.path.normcase(old) != os.path.normcase(p) and old not in bases:
            bases.append(old)              # 전에 쓰던 위치의 프로젝트도 목록에 계속 보이게
        S.g["proj_bases"] = bases[-6:]
        S.g["proj_dir"] = "" if os.path.normcase(p) == os.path.normcase(os.path.normpath(DEFAULT_PROJ)) else p
        S.proj_dir = p
        S.proj_missing = None
    else:
        raise RuntimeError("잘못된 요청이에요")
    S.save_global()
    return api_storage(q, {})


def api_storage_move(q, b):
    """다른 위치에 있는 프로젝트들을 지금 저장 위치로 옮기기 (원본 폴더째)"""
    paths = [os.path.normpath(x) for x in (b.get("paths") or [])]
    paths = [x for x in paths if in_app(x) and os.path.isdir(x) and not _under(x, S.proj_dir)]
    if not paths:
        raise RuntimeError("옮길 프로젝트가 없어요")
    dest_base = S.proj_dir

    def job(j):
        j["total"] = len(paths)
        moved = []
        for k, src in enumerate(paths):
            if S.cancel_flags["main"]:
                raise InterruptedError()
            name = os.path.basename(src)
            j["progress"], j["msg"] = k, f"{name} 옮기는 중"
            dst = os.path.join(dest_base, name)
            n = 2
            while os.path.exists(dst):
                dst = os.path.join(dest_base, f"{name} ({n})")
                n += 1
            cur = S.folder and os.path.normcase(os.path.normpath(S.folder)) == os.path.normcase(src)
            if cur:
                S.reset_pool()
            shutil.move(src, dst)
            S.g["recent"] = [dst if os.path.normcase(os.path.normpath(r)) == os.path.normcase(src) else r for r in S.g.get("recent", [])]
            if cur:
                S.open(dst)
                if S.data:
                    S.data["folder"] = dst
            moved.append(dst)
        S.save_global()
        j["progress"] = len(paths)
        j["result"] = {"moved": len(moved)}
    run_job("move", job, "프로젝트 옮기기")
    return {"ok": True}


def api_import_folder(q, b):
    src = os.path.normpath((b.get("path") or "").strip().strip('"'))
    if not S.folder:
        raise RuntimeError("먼저 프로젝트를 만들어주세요")
    if not os.path.isdir(src):
        raise RuntimeError("폴더를 찾을 수 없어요")
    if _under(src, S.folder):
        raise RuntimeError("지금 프로젝트 폴더는 고를 수 없어요")
    rng = S.pr.get("range") or {}
    a, z = rng.get("from"), rng.get("to")
    sub = b.get("sub", True)
    dest = S.upload_dir()
    work = core.work_dir(S.folder)

    def job(j):
        j["msg"] = "사진 찾는 중"
        files = []
        for root, ds, fs in os.walk(src):
            ds[:] = [d for d in ds if not d.startswith((".", "$")) and d not in HIDE_DIRS and d != "휴지통"
                     and not _under(os.path.join(root, d), S.folder) and not in_app(os.path.join(root, d))]   # 다른 프로젝트 사진은 빼기
            files += [os.path.join(root, f) for f in fs if os.path.splitext(f)[1].lower() in MEDIA_EXT]
            if not sub:
                break
        files.sort()
        ip = os.path.join(work, "imports.json")
        done = core.read_json(ip, {})
        j["total"] = max(1, len(files))
        got = skip_old = outside = linked = 0
        for k, f in enumerate(files):
            if S.cancel_flags["main"]:
                break
            j["progress"] = k
            if k % 20 == 0:
                j["msg"] = f"{k}/{len(files)} 확인 · {got}장 가져옴"
            try:
                st = os.stat(f)
                key = f"{os.path.normcase(f)}|{st.st_size}"
                if key in done:
                    skip_old += 1
                    continue
                ok, d = core.date_in(f, a, z)
                if not ok:
                    outside += 1
                    continue
                base, ext = os.path.splitext(os.path.basename(f))
                p = os.path.join(dest, base + ext.lower())
                n = 2
                while os.path.exists(p):
                    if os.path.getsize(p) == st.st_size:     # 같은 사진이 이미 있음
                        break
                    p = os.path.join(dest, f"{base}_{n}{ext.lower()}")
                    n += 1
                if not os.path.exists(p):
                    try:
                        os.link(f, p)               # 같은 드라이브면 용량을 쓰지 않는 연결
                        linked += 1
                    except Exception:
                        shutil.copy2(f, p)
                    got += 1
                done[key] = os.path.basename(p)
            except Exception:
                print(traceback.format_exc())
        core.write_json(ip, done)
        _mc["t"] = 0
        j["progress"] = j["total"]
        j["result"] = {"got": got, "outside": outside, "old": skip_old, "total": len(files), "linked": linked}
        j["msg"] = f"{got}장 가져왔어요"
        if got:
            S.want_analyze = True
        if S.cancel_flags["main"]:
            raise InterruptedError()
    run_job("import", job, "PC 폴더에서 가져오기")
    return {"ok": True}
# ---------------------------------------------------------------- 다 만든 프로젝트 정리 (작업용 파일만)
TIDY = ["slide_cache", "cutout", "sr", "voice", "kidface", "미리보기.mp4"]


def _stale_uploads(w, hours=6):
    """올리다가 끊겨서 남은 조각 파일"""
    if not os.path.isdir(w):
        return []
    old = time.time() - hours * 3600
    return [x.path for x in os.scandir(w) if x.name.startswith("upload_") and x.name.endswith(".part") and x.stat().st_mtime < old]


def api_project_tidy(q, b):
    if not S.folder:
        raise RuntimeError("먼저 프로젝트를 열어주세요")
    w = core.work_dir(S.folder)
    paths = [os.path.join(w, x) for x in TIDY if os.path.exists(os.path.join(w, x))] + _stale_uploads(w)
    mb = sum(_dir_mb(x) if os.path.isdir(x) else round(os.path.getsize(x) / 1e6) for x in paths)
    if b.get("dry"):
        return {"mb": mb}
    if busy("main"):
        raise RuntimeError("영상 만들기가 끝난 뒤에 해주세요")
    for x in paths:
        shutil.rmtree(x, ignore_errors=True) if os.path.isdir(x) else os.remove(x)
    S.stills = {}
    S.touch()
    return {"ok": True, "mb": mb}


def api_pick(q, b):
    return {"value": _dialog(b.get("kind", "folder"), b.get("initial"))}


# ---------------------------------------------------------------- 업로드
def upload_index():
    return core.read_json(os.path.join(core.work_dir(S.folder), "uploads.json"), {})


def api_upload_index(q, b):
    return {"keys": list(upload_index().keys())}
_up_lock = threading.Lock()


def handle_upload(h):
    name = urllib.parse.unquote(h.headers.get("X-Name", "photo.jpg"))
    key = urllib.parse.unquote(h.headers.get("X-Key", ""))
    date = h.headers.get("X-Date", "")
    n = int(h.headers.get("Content-Length") or 0)
    base, ext = os.path.splitext(os.path.basename(name))
    base = re.sub(r'[\\/:*?"<>|]', "_", base)[:80] or "photo"
    ext = (ext or ".jpg").lower()
    if ext not in MEDIA_EXT:
        ext = ".jpg"
    folder, d = S.folder, S.upload_dir()       # 올리는 도중 다른 프로젝트를 열어도 원래 프로젝트로
    wd = core.work_dir(folder)
    os.makedirs(wd, exist_ok=True)
    # 다 받은 뒤에만 사진 폴더로 옮김 (반쯤 온 큰 동영상을 분석하지 않게)
    part = os.path.join(wd, f"upload_{threading.get_ident()}_{time.time_ns()}.part")
    left = n
    try:
        with open(part, "wb") as f:
            while left > 0:
                chunk = h.rfile.read(min(1 << 20, left))
                if not chunk:
                    break
                f.write(chunk)
                left -= len(chunk)
        if left > 0:
            raise RuntimeError("전송이 끊겼어요")
        with _up_lock:
            p = os.path.join(d, base + ext)
            k = 2
            while os.path.exists(p):
                p = os.path.join(d, f"{base}_{k}{ext}")
                k += 1
            core.replace(part, p)
    except BaseException:
        if os.path.exists(part):
            os.remove(part)
        raise
    if date:
        try:
            ts = datetime.datetime.fromisoformat(date[:19]).timestamp()
            os.utime(p, (ts, ts))
        except Exception:
            pass
    cam = h.headers.get("X-Cam")
    with _up_lock:
        if cam in ("0", "1"):   # 폰에서 줄여 보내면 촬영 정보가 사라져서, 폰이 알려준 값을 따로 적어둠
            mp = os.path.join(wd, "upload_meta.json")
            meta = core.read_json(mp, {})
            meta[os.path.relpath(p, folder).replace("\\", "/")] = {"cam": int(cam)}
            core.write_json(mp, meta)
        up = os.path.join(wd, "uploads.json")
        idx = core.read_json(up, {})
        idx[key or name] = os.path.basename(p)
        core.write_json(up, idx)
    _mc["t"] = 0
    try:
        rel = os.path.relpath(p, folder).replace("\\", "/")
        pre_analyze(folder, rel, core._key(p))
    except Exception:
        pass
    if S.folder == folder:
        schedule_auto_analyze()
    return {"ok": True, "file": os.path.basename(p)}


def api_open_path(q, b):
    p = b.get("path")
    if p == "out":
        p = S.out_dir()
    if p and os.path.exists(p):
        open_path(p)
    return {"ok": True}


def api_ping(q, b):
    S.last_ping = time.time()
    return {"ok": True, "rev": S.rev, "job": job_view("main"), "aux": job_view("aux"),
            "pending": len([k for k in S.inflight if k[0] == S.folder])}


# ---------------------------------------------------------------- 프로젝트 이름 바꾸기·지우기
def api_project_rename(q, b):
    name = songs.safe(b.get("name", "")).strip()
    old = S.folder
    if not name or not old:
        raise RuntimeError("이름을 입력해주세요")
    if not in_app(old):
        raise RuntimeError("PC 폴더로 연 프로젝트는 이름을 바꿀 수 없어요")
    if busy("main"):
        raise RuntimeError("분석이나 영상 만들기가 끝난 뒤에 바꿔주세요")
    new = os.path.join(os.path.dirname(os.path.normpath(old)), name)
    if os.path.exists(new):
        raise RuntimeError("같은 이름의 프로젝트가 있어요")
    S.reset_pool()
    os.rename(old, new)
    S.g["recent"] = [r for r in S.g.get("recent", []) if os.path.normpath(r) != os.path.normpath(old)]
    S.open(new)
    # 분석 결과 안의 폴더 경로도 갱신
    if S.data:
        S.data["folder"] = new
    return api_state(q, b)


def api_project_delete(q, b):
    p = os.path.normpath(b.get("path", ""))
    if not in_app(p) or not os.path.isdir(p):
        raise RuntimeError("앱에서 만든 프로젝트만 지울 수 있어요")
    if S.folder and os.path.normpath(S.folder) == p and busy("main"):
        raise RuntimeError("작업이 끝난 뒤에 지워주세요")
    trash = trash_dir(p)
    os.makedirs(trash, exist_ok=True)
    shutil.move(p, os.path.join(trash, os.path.basename(p) + time.strftime("_%Y%m%d_%H%M%S")))
    S.g["recent"] = [r for r in S.g.get("recent", []) if os.path.normpath(r) != p]
    S.save_global()
    if S.folder and os.path.normpath(S.folder) == p:
        S.folder = S.data = S.scene = S.pr = None
        S.touch()
    return {"ok": True}

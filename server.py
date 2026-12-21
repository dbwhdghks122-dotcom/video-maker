"""영상 만들기 v3.5 서버: PC에서 돌고, 같은 와이파이의 폰이 화면(web/)으로 접속한다."""
import os, sys, re, json, time, socket, threading, traceback, secrets, mimetypes, subprocess, urllib.parse, datetime, io, hashlib, gzip, shutil
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler

import core, groups, planner, render, songs, songdb, textkit, yearpack, pics, updater, ai

APP = core.APP_DIR
WEB = os.path.join(APP, "web")
DATA = core.DATA_DIR
DEFAULT_PROJ = os.path.join(DATA, "프로젝트")
PROJ_DIR = DEFAULT_PROJ          # 새 프로젝트를 만드는 곳 (설정 '저장 위치'로 바꿀 수 있음)
GLOBAL_P = os.path.join(DATA, "settings.json")
VERSION = "4.8"
DEFAULT_REPO = "dbwhdghks122-dotcom/video-maker"


_g_lock = threading.Lock()


class State:
    def __init__(self):
        global PROJ_DIR
        try:
            self.g = json.load(open(GLOBAL_P, encoding="utf-8"))
        except Exception:
            self.g = {}
        self.proj_missing = None
        pd = self.g.get("proj_dir")
        if pd:
            if os.path.isdir(pd):
                PROJ_DIR = os.path.normpath(pd)
            else:                       # 외장하드가 빠져 있으면 기본 위치로 (설정은 그대로 둠)
                self.proj_missing = pd
        os.makedirs(PROJ_DIR, exist_ok=True)
        self.g.setdefault("token", secrets.token_hex(10))
        self.g.setdefault("recent", [])
        self.save_global()
        self.folder = self.data = self.scene = self.pr = None
        self.restart = False            # 업데이트 후 다시 켜기
        self.jobs = {"main": None, "aux": None}      # 무거운 일(분석·영상) / 가벼운 일(노래 받기)
        self.cancel_flags = {"main": False, "aux": False}
        self.last_ping = time.time()
        self.lock = threading.RLock()
        self.rev = 0
        self._plan = None
        self._pool = None
        self.inflight = {}          # 업로드되자마자 미리 분석 중인 사진들
        self.auto_timer = None
        self.want_analyze = False
        self.stills = {}
        self.warm_lock = threading.Lock()
        self.warm_rev = -1

    @property
    def job(self):
        return self.jobs["main"]

    @property
    def pool(self):
        """사진 분석용 작업 프로세스들 (모델을 한 번만 올려두고 계속 씀)."""
        if self._pool is None:
            try:
                import concurrent.futures as cf, multiprocessing as mp
                self._pool = cf.ProcessPoolExecutor(max_workers=core.worker_count(), mp_context=mp.get_context("spawn"),
                                                    initializer=core._worker_init)
            except Exception as e:
                print("작업 프로세스를 만들지 못해서 한 장씩 분석해요:", e)
                self._pool = False
        return self._pool or None

    def reset_pool(self):
        try:
            if self._pool:
                self._pool.shutdown(wait=False, cancel_futures=True)
        except Exception:
            pass
        self._pool = None

    def save_global(self):
        os.makedirs(DATA, exist_ok=True)
        with _g_lock:                      # 여러 일이 동시에 저장해도 꼬이지 않게
            tmp = f"{GLOBAL_P}.{threading.get_ident()}.tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self.g, f, ensure_ascii=False, indent=1)
            os.replace(tmp, GLOBAL_P)

    @property
    def token(self):
        return self.g["token"]

    def open(self, folder):
        with self.lock:
            self.folder = folder
            self.data = core.load_analysis(folder)
            self.scene = core.load_scene(folder)
            self.pr = core.load_project(folder)
            self.touch()
            self.g["recent"] = [folder] + [r for r in self.g.get("recent", []) if r != folder][:9]
            self.save_global()

    def touch(self):
        self.rev += 1
        self._plan = None

    def save(self):
        core.save_project(self.folder, self.pr)
        self.touch()

    def plan(self):
        with self.lock:
            if self._plan is None or self._plan[0] != self.rev:
                self._plan = (self.rev, planner.plan(self.folder, self.data, self.scene, self.pr))
                warm_soon()
            return self._plan[1]

    def upload_dir(self):
        d = os.path.join(self.folder, "사진") if in_app(self.folder) else self.folder
        os.makedirs(d, exist_ok=True)
        return d

    def out_dir(self):
        d = self.pr["style"].get("out_dir")
        g = self.g.get("out_dir")
        if not d and g and os.path.isdir(g):        # 완성 영상 모으는 폴더 / 프로젝트 이름
            d = os.path.join(g, os.path.basename(os.path.normpath(self.folder)))
        if not d or not os.path.isdir(os.path.dirname(os.path.normpath(d)) or d):
            d = os.path.join(core.work_dir(self.folder), "완성")
        os.makedirs(d, exist_ok=True)
        return d


def _under(p, base):
    try:
        p, base = os.path.normcase(os.path.normpath(p)), os.path.normcase(os.path.normpath(base))
    except Exception:
        return False
    return p == base or p.startswith(base.rstrip(os.sep) + os.sep)


def proj_bases():
    """프로젝트가 있을 수 있는 곳 (지금 위치 + 기본 위치 + 전에 쓰던 위치)"""
    out = []
    for b in [PROJ_DIR, DEFAULT_PROJ] + S.g.get("proj_bases", []):
        b = os.path.normpath(b)
        if b not in out:
            out.append(b)
    return out


def in_app(p):
    return bool(p) and any(_under(p, b) for b in proj_bases())


def trash_dir(p):
    base = next((b for b in proj_bases() if _under(p, b)), DEFAULT_PROJ)
    return os.path.join(DATA, "휴지통") if os.path.normcase(base) == os.path.normcase(os.path.normpath(DEFAULT_PROJ)) else os.path.join(base, "휴지통")


S = State()


def lan_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


def lan_ips():
    """이 PC의 와이파이/유선 주소들 (QR이 안 될 때 고를 수 있게)."""
    ips = []
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = info[4][0]
            if not ip.startswith(("127.", "169.254.")) and ip not in ips:
                ips.append(ip)
    except Exception:
        pass
    main = lan_ip()
    return [main] + [i for i in ips if i != main]


def media_url(path, dl=False):
    return "/media?p=" + urllib.parse.quote(path) + ("&dl=1" if dl else "")


def work_url(sub, name):
    return media_url(os.path.join(core.work_dir(S.folder), sub, name))


def run_job(kind, fn, label="", slot="main"):
    j0 = S.jobs[slot]
    if j0 and not j0.get("done"):
        raise RuntimeError("지금 하고 있는 일이 끝나면 다시 해주세요 (" + j0.get("label", "") + ")")
    S.cancel_flags[slot] = False
    j = {"kind": kind, "label": label, "done": False, "progress": 0, "total": 1, "msg": "", "error": None,
         "started": time.time(), "result": None, "slot": slot}
    S.jobs[slot] = j

    def wrap():
        try:
            fn(j)
        except InterruptedError:
            j["msg"] = "중지했어요"
            j["stopped"] = True
        except Exception as e:
            j["error"] = str(e)
            print(traceback.format_exc())
        finally:
            j["done"] = True
            j["ended"] = time.time()
            if slot == "main" and S.want_analyze and S.folder:
                S.want_analyze = False
                threading.Timer(0.3, auto_analyze).start()
    threading.Thread(target=wrap, daemon=True).start()


def job_view(slot="main"):
    j = S.jobs.get(slot)
    if not j:
        return None
    v = {k: j.get(k) for k in ("kind", "label", "done", "progress", "total", "msg", "error", "result", "slot", "log", "auto")}
    v["stopped"] = j.get("stopped", False)
    el = time.time() - j["started"]
    frac = j["progress"] / max(1, j["total"])
    v["eta"] = int(el / frac - el) if frac > 0.05 and el > 2 and not j["done"] else None
    v["age"] = time.time() - j.get("ended", time.time())
    return v


def busy(slot="main"):
    j = S.jobs.get(slot)
    return bool(j and not j.get("done"))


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
        if ai.ok("scene") and S.folder == folder:      # AI가 있으면 활동 이름도 바로 찾아둠 (자동)
            try:
                j["msg"] = "AI가 활동 이름 찾는 중"
                G = groups.build(S.data, S.scene, S.pr)
                gi = {g["id"]: [os.path.join(folder, it["path"]) for it in g["active"] if it["kind"] == "photo"] for g in G if not g["name"]}
                if gi:
                    r = ai.name_groups(folder, gi)
                    S.pr.setdefault("ai_names", {}).update({gid: [n for n, _ in v] for gid, v in r.items()})
                    S.save()
            except Exception as e:
                print("AI 활동 이름 실패:", repr(e)[:200])
        j["msg"] = "완료"
    run_job("analyze", job, "사진 분석")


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


threading.Thread(target=_warmer, daemon=True).start()


# ---------------------------------------------------------------- 대화상자 (PC에서만)
def _dialog(kind, initial=None):
    res = {}

    def run():
        try:
            import tkinter as tk
            from tkinter import filedialog
            root = tk.Tk()
            root.withdraw()
            root.attributes("-topmost", True)
            root.update()
            if kind in ("folder", "outdir"):
                res["v"] = filedialog.askdirectory(parent=root, initialdir=initial or None,
                                                   title="사진 폴더 선택" if kind == "folder" else "저장 폴더 선택")
            else:
                res["v"] = list(filedialog.askopenfilenames(parent=root, title="노래 파일 선택", filetypes=[
                    ("노래", "*.mp3 *.m4a *.wav *.aac *.flac *.ogg *.wma"), ("모든 파일", "*.*")]))
            root.destroy()
        except Exception as e:
            res["err"] = str(e)
    t = threading.Thread(target=run)
    t.start()
    t.join()
    return res.get("v")


def open_path(p):
    if sys.platform == "win32":
        os.startfile(p)
    elif sys.platform == "darwin":
        subprocess.Popen(["open", p])
    else:
        subprocess.Popen(["xdg-open", p])


# ---------------------------------------------------------------- 상태/프로젝트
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


# ---------------------------------------------------------------- 업데이트 (원클릭)
def _upd_cfg():
    c = S.g.setdefault("update", {"repo": "", "token": ""})
    if not c.get("repo"):
        c["repo"] = DEFAULT_REPO
    return c


def api_update_info(q, b):
    c = _upd_cfg()
    return {"version": VERSION, "repo": c.get("repo", ""), "has_token": bool(c.get("token")), "backup": updater.last_backup(),
            "last_check": S.g.get("update_last")}


def api_update_config(q, b):
    c = _upd_cfg()
    if "repo" in b:
        c["repo"] = (b.get("repo") or "").strip().replace("https://github.com/", "").strip("/")
    if b.get("token") is not None:
        c["token"] = (b.get("token") or "").strip()
    S.save_global()
    return api_update_info(q, b)


def api_update_check(q, b):
    if b.get("quiet"):           # 저절로 확인할 때는 조용히 (안 되면 그냥 넘어감)
        try:
            r = updater.check(_upd_cfg(), VERSION)
        except Exception as e:
            return {"newer": False, "error": str(e)}
    else:
        r = updater.check(_upd_cfg(), VERSION)
    S.g["update_last"] = {"latest": r["latest"], "newer": r["newer"], "notes": r["notes"], "size": r["size"], "time": time.time()}
    S.save_global()
    return {k: r[k] for k in ("latest", "newer", "notes", "size", "files")}


def _restart_soon():
    S.restart = True


def api_update_apply(q, b):
    if busy("main"):
        raise RuntimeError("영상 만들기·분석이 끝난 뒤에 업데이트해 주세요")

    def job(j):
        def prog(f, msg):
            j["progress"], j["total"], j["msg"] = int(f * 100), 100, msg
        cfg = _upd_cfg()
        prog(0.02, "새 버전 확인 중")
        info = updater.check(cfg, VERSION)
        if not info["newer"]:
            j["result"] = {"version": VERSION, "changed": 0, "restart": False, "msg": "이미 최신 버전이에요"}
            return
        man, files = updater.download_files(cfg, info, lambda f, m: prog(0.05 + f * 0.6, m))
        r = updater.apply_files(man, files, VERSION, lambda f, m: prog(0.7 + f * 0.28, m))
        j["result"] = r
        if r.get("restart"):
            prog(1.0, "다시 켜는 중이에요")
            threading.Timer(1.5, _restart_soon).start()
    run_job("app_update", job, "프로그램 업데이트", slot="aux")
    return {"ok": True}


def api_update_rollback(q, b):
    if busy("main"):
        raise RuntimeError("하고 있는 일이 끝난 뒤에 해주세요")
    r = updater.rollback()
    threading.Timer(1.0, _restart_soon).start()
    return r


def handle_update_zip(h):
    """패치 zip을 직접 올려서 업데이트 (인터넷 저장소 없이)"""
    if busy("main"):
        raise RuntimeError("영상 만들기·분석이 끝난 뒤에 업데이트해 주세요")
    n = int(h.headers.get("Content-Length") or 0)
    if n <= 0 or n > 200 * 1024 * 1024:
        raise RuntimeError("파일 크기가 이상해요")
    data = h.rfile.read(n)
    r = updater.apply(data, VERSION)
    if r.get("restart"):
        threading.Timer(1.5, _restart_soon).start()
    return r


def api_year_create(q, b):
    paths = [os.path.normpath(p) for p in (b.get("paths") or [])]
    if not paths:
        raise RuntimeError("프로젝트를 골라주세요")
    name = songs.safe(b.get("name", "")).strip() or (datetime.date.today().strftime("%Y") + " 1년 모음")
    dest = os.path.join(PROJ_DIR, name)
    k = 2
    while os.path.exists(dest):
        dest = os.path.join(PROJ_DIR, f"{name} ({k})")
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


_mc = {"t": 0, "folder": None, "n": 0}


def media_count():
    """폴더 안 사진·동영상 수 (2초 동안은 다시 세지 않음)"""
    if _mc["folder"] == S.folder and time.time() - _mc["t"] < 2:
        return _mc["n"]
    try:
        n = len(core.list_media(S.folder))
    except Exception:
        n = 0
    _mc.update(t=time.time(), folder=S.folder, n=n)
    return n


def api_state(q, b):
    out = {"version": VERSION, "folder": S.folder, "name": os.path.basename(S.folder) if S.folder else None,
           "analyzed": bool(S.data), "job": job_view("main"), "aux": job_view("aux"), "lan": f"http://{lan_ip()}:{S.port}", "lan_all": [f"http://{i}:{S.port}" for i in lan_ips()],
           "rev": S.rev, "speed": S.g.get("speed", {}), "gpu_hint": gpu_hint(), "ai": {k: ai.ok(k) for k in ("scene", "faces", "caption", "speech")}, "sizes": S.g.get("mbps", {}), "in_project": in_app(S.folder), "proj_missing": S.proj_missing}
    if S.folder:
        out["style"] = S.pr["style"]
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
    return {"projects": projects_list(), "base": PROJ_DIR}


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
    p = os.path.join(PROJ_DIR, name)
    k = 2
    while os.path.exists(p) and os.listdir(p):
        p = os.path.join(PROJ_DIR, f"{name} ({k})")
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
            S.pr["roster"] = old.get("roster", [])
            for k2 in ("class_name", "theme", "aspect", "ending", "title", "subtitle", "title_font", "body_font", "quality", "tempo", "motion", "class_age"):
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
            S.save()
        except Exception:
            pass
    return api_state(q, b)


def api_project_open(q, b):
    p = b.get("path", "").strip().strip('"')
    if not os.path.isdir(p):
        raise RuntimeError("폴더를 찾을 수 없어요")
    S.open(p)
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
                    elif os.path.splitext(e.name)[1].lower() in core.PHOTO_EXTS | core.VIDEO_EXTS | {".heic", ".heif"}:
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
    out = {"proj_dir": PROJ_DIR, "default_proj": DEFAULT_PROJ, "is_default": os.path.normcase(PROJ_DIR) == os.path.normcase(os.path.normpath(DEFAULT_PROJ)),
           "proj_missing": S.proj_missing, "free_proj": _free_gb(PROJ_DIR),
           "out_dir": g, "out_missing": bool(g and not os.path.isdir(g)), "free_out": _free_gb(g) if g else None,
           "cur_out": S.out_dir() if S.folder else None}
    if b.get("sizes"):
        out["projects"] = [{"name": x["name"], "path": x["path"], "mb": _dir_mb(x["path"]), "here": _under(x["path"], PROJ_DIR)}
                           for x in projects_list() if x["in_app"]]
    return out


def api_storage_set(q, b):
    global PROJ_DIR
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
        old = PROJ_DIR
        bases = [x for x in S.g.get("proj_bases", []) if os.path.normcase(x) != os.path.normcase(p)]
        if os.path.normcase(old) != os.path.normcase(p) and old not in bases:
            bases.append(old)              # 전에 쓰던 위치의 프로젝트도 목록에 계속 보이게
        S.g["proj_bases"] = bases[-6:]
        S.g["proj_dir"] = "" if os.path.normcase(p) == os.path.normcase(os.path.normpath(DEFAULT_PROJ)) else p
        PROJ_DIR = p
        S.proj_missing = None
    else:
        raise RuntimeError("잘못된 요청이에요")
    S.save_global()
    return api_storage(q, {})


def api_storage_move(q, b):
    """다른 위치에 있는 프로젝트들을 지금 저장 위치로 옮기기 (원본 폴더째)"""
    paths = [os.path.normpath(x) for x in (b.get("paths") or [])]
    paths = [x for x in paths if in_app(x) and os.path.isdir(x) and not _under(x, PROJ_DIR)]
    if not paths:
        raise RuntimeError("옮길 프로젝트가 없어요")
    dest_base = PROJ_DIR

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


# ---------------------------------------------------------------- PC 폴더에서 기간 안 사진만 가져오기
MEDIA_EXT = core.PHOTO_EXTS | core.VIDEO_EXTS | {".heic", ".heif"}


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
        try:
            done = json.load(open(ip, encoding="utf-8"))
        except Exception:
            done = {}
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
        os.makedirs(work, exist_ok=True)
        json.dump(done, open(ip, "w", encoding="utf-8"), ensure_ascii=False)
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


def api_project_tidy(q, b):
    if not S.folder:
        raise RuntimeError("먼저 프로젝트를 열어주세요")
    w = core.work_dir(S.folder)
    paths = [os.path.join(w, x) for x in TIDY if os.path.exists(os.path.join(w, x))]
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
    p = os.path.join(core.work_dir(S.folder), "uploads.json")
    try:
        return json.load(open(p, encoding="utf-8"))
    except Exception:
        return {}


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
    if ext not in core.PHOTO_EXTS | core.VIDEO_EXTS | {".heic", ".heif"}:
        ext = ".jpg"
    d = S.upload_dir()
    with _up_lock:
        p = os.path.join(d, base + ext)
        k = 2
        while os.path.exists(p):
            p = os.path.join(d, f"{base}_{k}{ext}")
            k += 1
        open(p, "wb").close()
    left = n
    with open(p, "wb") as f:
        while left > 0:
            chunk = h.rfile.read(min(1 << 20, left))
            if not chunk:
                break
            f.write(chunk)
            left -= len(chunk)
    if left > 0:
        os.remove(p)
        raise RuntimeError("전송이 끊겼어요")
    if date:
        try:
            ts = datetime.datetime.fromisoformat(date[:19]).timestamp()
            os.utime(p, (ts, ts))
        except Exception:
            pass
    cam = h.headers.get("X-Cam")
    with _up_lock:
        if cam in ("0", "1"):   # 폰에서 줄여 보내면 촬영 정보가 사라져서, 폰이 알려준 값을 따로 적어둠
            mp = os.path.join(core.work_dir(S.folder), "upload_meta.json")
            try:
                meta = json.load(open(mp, encoding="utf-8"))
            except Exception:
                meta = {}
            meta[os.path.relpath(p, S.folder).replace("\\", "/")] = {"cam": int(cam)}
            os.makedirs(core.work_dir(S.folder), exist_ok=True)
            json.dump(meta, open(mp, "w", encoding="utf-8"), ensure_ascii=False)
        idx = upload_index()
        idx[key or name] = os.path.basename(p)
        os.makedirs(core.work_dir(S.folder), exist_ok=True)
        json.dump(idx, open(os.path.join(core.work_dir(S.folder), "uploads.json"), "w", encoding="utf-8"), ensure_ascii=False)
    _mc["t"] = 0
    try:
        rel = os.path.relpath(p, S.folder).replace("\\", "/")
        pre_analyze(S.folder, rel, core._key(p))
    except Exception:
        pass
    schedule_auto_analyze()
    return {"ok": True, "file": os.path.basename(p)}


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


# ---------------------------------------------------------------- AI 기능
_GPU_HINT = None


def gpu_hint():
    """NVIDIA 그래픽카드가 있는데 AI 기능을 아직 안 깔았으면 한 번 알려주기"""
    global _GPU_HINT
    if _GPU_HINT is None:
        has = bool(shutil.which("nvidia-smi")) or os.path.exists(r"C:\Windows\System32\nvidia-smi.exe")
        _GPU_HINT = has
    return _GPU_HINT and not ai.ok("gpu", False) and not ai.ok("scene", False)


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


def api_ai_info(q, b):
    out = ai.summary()
    out["busy"] = bool(S.jobs.get("aux") and not S.jobs["aux"].get("done") and S.jobs["aux"].get("kind") in ("ai_install", "ai_test"))
    return out


def api_ai_sizes(q, b):
    return ai.plan_sizes(b.get("scene_size", "g"))


def auto_ai_install():
    """AI는 기본: NVIDIA 그래픽카드가 있는데 아직 안 깐 부분이 있으면 알아서 설치 (버전마다 한 번만 다시 시도)"""
    try:
        if S.g.get("ai_auto") is False or not (shutil.which("nvidia-smi") or os.path.exists(r"C:\Windows\System32\nvidia-smi.exe")):
            return
        st = ai._status()
        miss = [p for p in ai.ALL_PARTS if not ai.ok(p, False) and not st.get("off", {}).get(p)]
        if not miss:
            return
        tried = S.g.get("ai_auto_tried", {})
        if tried.get(VERSION) and set(miss) <= set(tried.get(VERSION) or []):
            return                         # 이 버전에서 이미 해봤는데 안 된 것만 남음 → 다음 업데이트 때 다시
        if busy("aux"):
            threading.Timer(60, auto_ai_install).start()
            return
        tried[VERSION] = miss
        S.g["ai_auto_tried"] = {VERSION: miss}
        S.save_global()
        api_ai_install({}, {"parts": miss, "auto": True})
        S.jobs["aux"]["auto"] = True
    except Exception:
        print(traceback.format_exc())


def api_ai_install(q, b):
    parts = [p for p in (b.get("parts") or ai.ALL_PARTS) if p in ai.ALL_PARTS]
    size = b.get("scene_size", "g") if b.get("scene_size") in ai.SCENE_MODELS else "g"

    def job(j):
        def prog(f, msg):
            if f is not None:
                j["progress"], j["total"] = int(f * 100), 100
            j["msg"] = msg
            j.setdefault("log", []).append(msg)
            del j["log"][:-80]
        j["result"] = ai.install(parts, size, prog, lambda: S.cancel_flags["aux"])
        j["progress"] = 100
    run_job("ai_install", job, "AI 기능 설치", slot="aux")
    return {"ok": True}


def api_ai_test(q, b):
    def job(j):
        j["msg"] = "AI 점검 중"
        j["result"] = ai.self_test()
    run_job("ai_test", job, "AI 점검", slot="aux")
    return {"ok": True}


def api_ai_off(q, b):
    ai.set_off(b["part"], b.get("off", True))
    return ai.summary()


def api_ai_caption(q, b):
    """화면 하나의 자막 초안 3개 (Kanana) — 활동 이름·AI가 본 장면·아이 수만 넘김"""
    if not ai.ok("caption"):
        raise RuntimeError("먼저 'AI 기능'에서 자막 초안 쓰기를 설치해 주세요")
    P = S.plan()
    u = P["slides"][int(b["i"])]
    its = [it for it in u["items"] if it["kind"] == "photo"]
    tags = []
    if its and ai.ok("scene"):
        try:
            r = ai.name_groups(S.folder, {"x": [os.path.join(S.folder, its[0]["path"])]})
            tags = [n for n, _ in r.get("x", [])]
        except Exception as e:
            print("장면 보기 실패:", e)
    fids = {it["id"] for it in its[:1]}
    kids = sum(1 for f in S.data["faces"] if f["item"] in fids)
    ex = [e for e in ((its[0].get("expr") if its else None) or []) if e]
    smile = bool(ex) and sum(e["smile"] for e in ex) / len(ex) > 0.5
    return {"captions": ai.captions(u.get("group_label") or "", tags, kids, smile)}


def api_ai_transcribe(q, b):
    """동영상 조각의 말소리 → 자막 후보 (Whisper)"""
    if not ai.ok("speech"):
        raise RuntimeError("먼저 'AI 기능'에서 말소리 → 자막을 설치해 주세요")
    P = S.plan()
    u = P["slides"][int(b["i"])]
    it = u["items"][0]
    if it["kind"] != "video":
        raise RuntimeError("동영상 화면에서만 돼요")
    B = render.Builder3(S.folder, S.data, S.pr, P, render.Ctx(S.pr["style"], 0.3, P.get("aspect")))
    cs = [c for c in B.clip_sounds() if c["path"] == os.path.join(S.folder, it["path"])]
    ss, ln = (cs[0]["ss"], cs[0]["len"]) if cs else (0.0, min(u["dur"], 8.0))
    return {"text": ai.transcribe(os.path.join(S.folder, it["path"]), ss, ln)}


def api_ai_names(q, b):
    """사진 보고 활동 이름 추천 (SigLIP 2)"""
    if not ai.ok("scene"):
        raise RuntimeError("먼저 'AI 기능'에서 활동 이름 맞히기를 설치해 주세요")
    if not S.data:
        raise RuntimeError("사진 분석이 끝난 뒤에 해주세요")
    G = groups.build(S.data, S.scene, S.pr)
    gi = {g["id"]: [os.path.join(S.folder, it["path"]) for it in g["active"] if it["kind"] == "photo"] for g in G}

    def job(j):
        def prog(i, n):
            j["progress"], j["total"], j["msg"] = i, max(1, n), f"사진 살펴보는 중 {i}/{n}"
        r = ai.name_groups(S.folder, gi, prog)
        S.pr["ai_names"] = {gid: [n for n, _ in v] for gid, v in r.items()}
        S.save()
        S.rev += 1
        j["result"] = {"groups": len(r)}
    run_job("ai_names", job, "AI 활동 이름 찾기")
    return {"ok": True}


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
    try:
        return json.load(open(ACT_STORE, encoding="utf-8"))[:16]
    except Exception:
        return []


def remember_activity(name):
    lst = [n for n in activity_names() if n != name]
    try:
        lst = [n for n in json.load(open(ACT_STORE, encoding="utf-8")) if n != name]
    except Exception:
        pass
    json.dump(([name] + lst)[:40], open(ACT_STORE, "w", encoding="utf-8"), ensure_ascii=False)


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
        groups.move_item(G, S.pr, b["path"], b["to"])
    elif op == "order":
        groups.reorder(G, S.pr, b["id"], int(b.get("delta", 0)))
    elif op == "reset":
        S.pr["groups"] = {"assign": {}, "labels": S.pr.get("groups", {}).get("labels", {}), "order": []}
    S.save()
    return api_groups(q, b)


def api_item(q, b):
    paths = b.get("paths") or [b.get("path")]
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
    try:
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
    S.pr["roster"] = [n.strip() for n in b.get("roster", []) if n.strip()]
    S.save()
    return {"roster": S.pr["roster"]}


# ---------------------------------------------------------------- 구성
def api_plan(q, b):
    P = S.plan()
    if P.get("empty"):
        return {"empty": True, "warnings": P["warnings"], "rev": S.rev}
    tr = [dict({k: t[k] for k in ("id", "title", "t0", "t1", "cut", "short", "src_start", "length", "energy", "bpm")},
               mood=songs.mood_of(t["energy"])) for t in P["tracks"]]
    slides = []
    for k, u in enumerate(P["slides"]):
        v = {"i": k, "kind": u["kind"], "n": len(u["items"]), "start": round(u["start"], 2), "dur": round(u["dur"], 2),
             "group": u["group"], "label": u["group_label"], "first": u["first_in_group"],
             "chapter": u["chapter"], "caption": u["caption"], "song": u["song"], "key": u["key"],
             "items": [item_view(it) for it in u["items"]], "lay": u.get("lay", 0), "card": bool(u.get("card")),
             "thumb": f"/api/slide_thumb?i={k}&r={S.rev}"}
        if u["kind"] == "month":
            v["label"], v["sub"] = u["label"], u.get("sub", "")
        slides.append(v)
    return {"rev": S.rev, "total": round(P["total"], 1), "intro": round(P["intro"], 2), "end_start": round(P["end_start"], 2),
            "credits": round(P["credits"], 1), "message": round(P["message"], 1), "tracks": tr, "slides": slides,
            "stats": P["stats"], "counts": P["counts"], "warnings": P["warnings"], "period": P["period"], "season": P["season"],
            "target": S.pr["style"].get("target", 480), "auto": S.pr["style"].get("auto_len", True), "photos": P["counts"].get("photos"),
            "hidden_out": P.get("hidden_out", 0), "privacy": P.get("privacy", {}), "blurred": len(P.get("blur") or {}),
            "aspect": P.get("aspect", "16:9"), "auto_aspect": P.get("auto_aspect", "16:9"),
            "year": bool(S.pr["style"].get("year")),
            "then_now": ({"dur": P["then_now"]["dur"], "la": P["then_now"]["la"], "lb": P["then_now"]["lb"],
                          "a": work_url("thumbs", P["then_now"]["a"]["uid"] + ".jpg"), "b": work_url("thumbs", P["then_now"]["b"]["uid"] + ".jpg")}
                         if P.get("then_now") else None)}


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
        S.pr["songs"] = [{"id": c["id"], "start": float(c.get("start", 0))} for c in b["chosen"] if songs.get(c["id"])]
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


def api_style(q, b):
    st = S.pr["style"]
    for k, v in b.items():
        if k in core.PROJECT_DEFAULTS["style"]:
            st[k] = v
    S.save()
    return {"style": st}


_fonts = {"list": None}


def font_list():
    """설치된 한글 글꼴 목록 (윈도우 글꼴 폴더를 한 번만 읽고 디스크에 저장)."""
    if _fonts["list"] is None:
        cp = os.path.join(DATA, "fonts_cache.json")
        sig = ""
        if sys.platform == "win32":
            try:
                sig = str(int(os.path.getmtime("C:/Windows/Fonts"))) + str(len(os.listdir("C:/Windows/Fonts")))
            except Exception:
                pass
        try:
            c = json.load(open(cp, encoding="utf-8"))
            if c.get("sig") == sig and c.get("v") == 2:
                _fonts["list"] = [tuple(x) for x in c["fonts"]]
        except Exception:
            pass
        if _fonts["list"] is None:
            _fonts["list"] = textkit.korean_fonts()
            try:
                json.dump({"sig": sig, "v": 2, "fonts": _fonts["list"]}, open(cp, "w", encoding="utf-8"), ensure_ascii=False)
            except Exception:
                pass
    return _fonts["list"]


def _prewarm():
    """처음 미리보기가 느리지 않게 글꼴을 미리 읽어 둠."""
    try:
        font_list()
        for f in textkit.BUNDLED:
            p = textkit.resolve(f)
            if p:
                textkit.cmap(p)
                textkit.font(p, 40)
        for f in textkit.FALLBACK:
            p = textkit.resolve(f)
            if p:
                textkit.cmap(p)
    except Exception:
        pass


threading.Thread(target=_prewarm, daemon=True).start()


def api_meta(q, b):
    fonts = [{"value": p, "label": n} for p, n in font_list()]
    themes = [{"id": k, "label": v["label"], "desc": v["desc"], "title_font": v["title_font"], "body_font": v["body_font"]}
              for k, v in render.THEMES.items()]
    return {"fonts": fonts, "themes": themes, "presets": groups.ACTIVITY_PRESETS}


# ---------------------------------------------------------------- 그림
_thumb_lock = threading.Semaphore(2)
THUMB_W = 420


def slide_thumb_bytes(P, i, only_if_missing=False):
    if i >= len(P["slides"]):
        return None
    u = P["slides"][i]
    st = S.pr["style"]
    icfg = S.pr.get("items", {})
    blur = P.get("blur") or {}
    key = hashlib.md5(json.dumps([[it["path"] for it in u["items"]], u["kind"], st.get("theme"), P.get("aspect"), bool(st.get("motion")),
                                  st.get("enhance"), THUMB_W, u.get("lay", 0), u.get("label"), u.get("sub"),
                                  [icfg.get(it["path"], {}).get("focus") for it in u["items"]],
                                  [blur.get(it["id"]) for it in u["items"]], 3, u.get("group_label"), u.get("caption") if st.get("theme") in ("kids", "story") else "", u.get("first_in_group"),
                                  S.pr.get("groups", {}).get("deco", {}).get(u.get("group")), bool(u.get("card")),
                                  S.pr.get("groups", {}).get("look", {}).get(u.get("group")), st.get("label_shape"), st.get("label_color"), st.get("act_pics"),
                                  [g.get("group") for g in P["slides"]].index(u.get("group")) if u.get("group") else 0,
                                  [icfg.get(it["path"], {}).get("card") for it in u["items"]]], ensure_ascii=False).encode("utf-8")).hexdigest()[:16]
    d = os.path.join(core.work_dir(S.folder), "slide_cache")
    p = os.path.join(d, key + ".jpg")
    if os.path.exists(p):
        return None if only_if_missing else open(p, "rb").read()
    with _thumb_lock:
        if os.path.exists(p):
            return None if only_if_missing else open(p, "rb").read()
        jpg = render.slide_thumb(S.folder, S.data, S.pr, P, i, THUMB_W)
        os.makedirs(d, exist_ok=True)
        tmp = p + ".tmp"
        open(tmp, "wb").write(jpg)
        os.replace(tmp, p)
    return jpg


def api_slide_thumb(q):
    i = int(q.get("i", ["0"])[0])
    return slide_thumb_bytes(S.plan(), i)


def still_bytes(which, i, px):
    key = (S.rev, which, i, px)
    if key in S.stills:
        return S.stills[key]
    P = S.plan()
    if P.get("empty"):
        return None
    with _thumb_lock:
        if key in S.stills:
            return S.stills[key]
        if which == "slide" and i is not None and i < len(P["slides"]):
            try:
                ai.prepare(S.folder, S.data, S.pr, [P["slides"][i]])
            except Exception as e:
                print("AI 준비 건너뜀:", e)
        jpg = render.still3(S.folder, S.data, S.pr, P, which, px, i)
    if len(S.stills) > 40:
        for k in sorted(S.stills, key=lambda k: k[0])[:20]:
            S.stills.pop(k, None)
    S.stills[key] = jpg
    return jpg


def api_still(q):
    which = q.get("w", ["intro"])[0]
    i = q.get("i", [None])[0]
    px = int(q.get("px", ["900"])[0])
    px = 760 if px <= 800 else 1100
    return still_bytes(which, int(i) if i not in (None, "") else None, px)


def api_qr(q):
    import qrcode
    ip = q.get("ip", [""])[0]
    if ip not in lan_ips():
        ip = lan_ip()
    url = f"http://{ip}:{S.port}/#t={S.token}"
    img = qrcode.make(url, box_size=8, border=2)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


# ---------------------------------------------------------------- 만들기
def api_render(q, b):
    preview = bool(b.get("preview"))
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
        out = os.path.join(S.out_dir(), f"{name}_{datetime.datetime.now().strftime('%m%d_%H%M')}.mp4")

    def job(j):
        def prog(i, tot):
            j["progress"], j["total"] = i, max(1, tot)
        t0 = time.time()
        q = pr["style"].get("quality", "kakao")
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
        r["preview"] = preview
        if not preview and q == "kakao" and r.get("mb") and r["mb"] > KAKAO_MB:
            try:
                j["msg"] = "카톡용으로 나누는 중"
                r["parts"] = split_for_kakao(out, P, r["mb"])
            except Exception as e:
                print("나누기 실패:", e)
        j["result"] = r
    run_job("preview" if preview else "render", job, "미리보기" if preview else "영상 만들기")
    return {"ok": True, "auto_songs": auto_n}


# ---------------------------------------------------------------- 긴 영상 나누기 (카톡 300MB)
KAKAO_MB = 295


def split_for_kakao(path, P, mb):
    """카톡 한 파일 한도(300MB)를 넘으면 활동이 바뀌는 곳에서 1부·2부…로 나눔 (다시 인코딩 없이)"""
    n = int(mb // KAKAO_MB) + 1
    total = float(P.get("total") or 0)
    if n < 2 or total <= 0:
        return []
    cuts = sorted({float(s.get("start", 0)) for s in P.get("slides", []) if s.get("kind") == "month" or s.get("first_in_group")})
    marks = []
    for k in range(1, n):
        want = total * k / n
        marks.append(min(cuts, key=lambda c: abs(c - want)) if cuts else want)
    marks = [0.0] + sorted(set(m for m in marks if 5 < m < total - 5)) + [total]
    base, ext = os.path.splitext(path)
    parts = []
    for k in range(len(marks) - 1):
        o = f"{base}_{k + 1}부{ext}"
        cmd = [core.ffmpeg_exe(), "-y", "-v", "error", "-ss", f"{marks[k]:.2f}", "-i", path, "-t", f"{marks[k + 1] - marks[k]:.2f}", "-c", "copy", "-movflags", "+faststart", o]
        subprocess.run(cmd, check=True, creationflags=core.NOWIN)
        parts.append({"name": os.path.basename(o), "url": media_url(o), "download": media_url(o, dl=True), "mb": round(os.path.getsize(o) / 1e6, 1)})
    return parts


# ---------------------------------------------------------------- 활동별 폴더로 내보내기 (고른 사진만)
def api_export(q, b):
    if not S.data:
        raise RuntimeError("사진을 먼저 분석해 주세요")
    dest = (b.get("path") or "").strip() or os.path.join(S.out_dir(), "활동별 사진")
    G = groups.build(S.data, S.scene, S.pr)

    def job(j):
        j["total"] = max(1, sum(len(g["active"]) for g in G))
        k = n = linked = 0
        made = []
        for g in G:
            d0 = datetime.datetime.fromisoformat(g["start"])
            name = songs.safe(g["name"] or g.get("label") or g.get("auto_name") or "활동").strip()
            d = os.path.join(dest, f"{d0.month:02d}.{d0.day:02d}_{name}")
            os.makedirs(d, exist_ok=True)
            made.append(d)
            for it in sorted(g["active"], key=lambda x: x["date"]):
                if S.cancel_flags["main"]:
                    raise InterruptedError()
                src = os.path.join(S.folder, it["path"])
                o = os.path.join(d, os.path.basename(src))
                k += 1
                j["progress"] = k
                if os.path.exists(o):
                    continue
                try:
                    os.link(src, o)
                    linked += 1
                except Exception:
                    shutil.copy2(src, o)
                n += 1
        j["result"] = {"folders": len(made), "files": n, "dest": dest}
        j["msg"] = f"{len(made)}개 폴더에 {n}장"
    run_job("export", job, "활동별 폴더로 내보내기")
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
                       "credits": False, "chapters": True, "then_now": {}})
            pr["roster"] = [name]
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


# ---------------------------------------------------------------- 사진 지우기 (잘못 올린 사진)
def api_photo_delete(q, b):
    trash = os.path.join(core.work_dir(S.folder), "휴지통")
    os.makedirs(trash, exist_ok=True)
    n, names = 0, []
    for rel in b.get("paths", []):
        src = os.path.normpath(os.path.join(S.folder, rel))
        if not src.startswith(os.path.normpath(S.folder)) or not os.path.isfile(src):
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
        if not dst.startswith(os.path.normpath(S.folder)) or os.path.exists(dst):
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
    import planner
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
def _ensure_expr(items):
    """비슷한 사진 묶음에 든 사진만 AI로 봄: 사진 점수 + 눈 감음·웃음 (설치돼 있을 때, 한 번 계산하면 저장)"""
    if ai.ok("iqa"):
        n = 0
        for it in items:
            if "iqa" not in it:
                try:
                    it["iqa"] = ai.photo_quality(os.path.join(S.folder, it["path"]))
                except Exception as e:
                    print("사진 점수 실패:", e)
                    it["iqa"] = None
                n += 1
        if n:
            try:
                core.save_analysis(S.folder, S.data)
            except Exception:
                pass
    expo_changed = False
    for it in items:                       # 밝기: 너무 어둡거나 하얗게 날아갔는지 (작은 사진으로 빠르게)
        if "expo" in it:
            continue
        try:
            import cv2, numpy as np
            g = cv2.imread(os.path.join(core.work_dir(S.folder), "thumbs", it["uid"] + ".jpg"), cv2.IMREAD_GRAYSCALE)
            it["expo"] = {"mean": round(float(g.mean()), 1), "hi": round(float((g > 248).mean()), 3), "lo": round(float((g < 12).mean()), 3)} if g is not None else None
        except Exception:
            it["expo"] = None
        expo_changed = True
    if expo_changed and not ai.ok("faces"):
        try:
            core.save_analysis(S.folder, S.data)
        except Exception:
            pass
    if not ai.ok("faces"):
        return
    faces = {}
    for f in S.data["faces"]:
        faces.setdefault(f["item"], []).append(f)
    changed = False
    for it in items:
        if not faces.get(it["id"]) or ("expr" in it and it.get("expr_v") == 2):
            continue
        try:
            img = core.load_image(os.path.join(S.folder, it["path"]), 1600) if hasattr(core, "load_image") else None
            if img is None:
                import cv2
                img = cv2.imread(os.path.join(S.folder, it["path"]))
            fs = sorted(faces[it["id"]], key=lambda f: -f["box"][2] * f["box"][3])[:6]
            it["expr"] = ai.face_expr(img, [f["box"] for f in fs]) if img is not None else []
            it["expr_v"] = 2
            changed = True
        except Exception as e:
            print("눈·웃음 확인 실패:", e)
            it["expr"] = []
    if changed or expo_changed:
        try:
            core.save_analysis(S.folder, S.data)
        except Exception:
            pass


def api_pick_log(q, b):
    """선생님이 애매한 사진 중 고른 것 → 다음부터 그 취향을 조금씩 반영"""
    byp = {it["path"]: it["id"] for it in S.data["items"]}
    ch = [byp[p] for p in b.get("chosen", []) if p in byp]
    ot = [byp[p] for p in b.get("others", []) if p in byp]
    n = core.learn_pick(S.data, ch, ot) if ch and ot else 0
    return {"ok": True, "n": n}


def api_cleanup(q, b):
    import numpy as np
    if not S.data:
        return {"items": []}
    icfg = S.pr.get("items", {})
    its = [it for it in S.data["items"] if it["kind"] == "photo" and not icfg.get(it["path"], {}).get("off") and core.in_range(S.pr, it)]
    if not its:
        return {"items": []}
    med = float(np.median([it["sharp"] for it in its]))
    faces = {}
    for f in S.data["faces"]:
        faces.setdefault(f["item"], []).append(f)

    def quality(it):
        big = max([f["box"][2] * f["box"][3] for f in faces.get(it["id"], [])] or [0])
        return it["sharp"] / max(1.0, med) + big * 20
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
    _ensure_expr([it for g in core.burst_groups(S.data, S.scene) for it in g])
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
    for g in core.burst_groups(S.data, S.scene):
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
            rows.append({"path": it["path"], "thumb": work_url("thumbs", it["uid"] + ".jpg"),
                         "mid": work_url("mid", it["uid"] + ".jpg"),
                         "score": sc.get(it["id"], {}).get("score", 0), "why": sc.get(it["id"], {}).get("why", []),
                         "keep": not drop, "best": j == 0, "only": bool(j > 0 and only), "diff": bool(diff), "rare": rare(it)})
        s0, s1 = rank(g[0]), rank(g[1])
        unsure = s0 - s1 < 0.06          # 1등과 2등 차이가 작으면 선생님에게 물어봄
        if any(not r["keep"] for r in rows) or unsure:
            bursts.append({"id": keep["path"], "items": rows, "unsure": unsure, "gap": round(s0 - s1, 3)})
    mp = {o["path"] for b in bursts for o in b["items"]}
    maybe = [m for m in maybe if m["path"] not in mp]
    return {"items": out, "bursts": bursts, "maybe": maybe}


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


def api_output_delete(q, b):
    d = S.out_dir()
    nm = b.get("name", "")
    sub = "아이별" if nm.startswith("아이별/") else ""
    p = os.path.normpath(os.path.join(d, sub, os.path.basename(nm)))
    if p.startswith(os.path.normpath(d)) and os.path.isfile(p):
        os.remove(p)
    return api_outputs(q, b)


GET = {"/api/state": api_state, "/api/projects": api_projects, "/api/upload_index": api_upload_index, "/api/cleanup": api_cleanup,
       "/api/groups": api_groups, "/api/clusters": api_clusters, "/api/cluster_faces": api_cluster_faces,
       "/api/plan": api_plan, "/api/songs": api_songs, "/api/meta": api_meta, "/api/outputs": api_outputs,
       "/api/kid_photos": api_kid_photos, "/api/songs/recommend": api_song_recommend, "/api/pics": api_pics,
       "/api/update/info": api_update_info, "/api/ai/info": api_ai_info}
POST = {"/api/export": api_export, "/api/kid_videos": api_kid_videos, "/api/kid_list": api_kid_list, "/api/pick_log": api_pick_log, "/api/project/range": api_project_range, "/api/fs/list": api_fs_list, "/api/fs/mkdir": api_fs_mkdir,
        "/api/storage": api_storage, "/api/storage/set": api_storage_set, "/api/storage/move": api_storage_move,
        "/api/import_folder": api_import_folder, "/api/project/tidy": api_project_tidy,
        "/api/project/new": api_project_new, "/api/project/open": api_project_open, "/api/pick": api_pick,
        "/api/analyze": api_analyze, "/api/cancel": api_cancel, "/api/group": api_group, "/api/item": api_item,
        "/api/names": api_names, "/api/face_toggle": api_face_toggle, "/api/roster": api_roster,
        "/api/songs/set": api_songs_set, "/api/songs/youtube": api_song_youtube, "/api/songs/search": api_song_search, "/api/year/preview": api_year_preview, "/api/year/create": api_year_create,
        "/api/update/config": api_update_config, "/api/update/check": api_update_check, "/api/update/apply": api_update_apply,
        "/api/update/rollback": api_update_rollback, "/api/ai/install": api_ai_install, "/api/ai/test": api_ai_test,
        "/api/ai/off": api_ai_off, "/api/ai/names": api_ai_names, "/api/ai/sizes": api_ai_sizes,
        "/api/ai/caption": api_ai_caption, "/api/ai/transcribe": api_ai_transcribe, "/api/songs/pc": api_song_pc,
        "/api/songs/edit": api_song_edit, "/api/ytdlp/update": api_ytdlp_update, "/api/style": api_style,
        "/api/render": api_render, "/api/open_path": api_open_path, "/api/ping": api_ping,
        "/api/project/rename": api_project_rename, "/api/project/delete": api_project_delete,
        "/api/photo/delete": api_photo_delete, "/api/photo/restore": api_photo_restore, "/api/privacy": api_privacy, "/api/kid_boost": api_kid_boost, "/api/output/delete": api_output_delete}
NEEDS_PROJECT = {api_upload_index, api_analyze, api_group, api_item, api_names, api_face_toggle, api_roster,
                 api_songs_set, api_song_pc, api_style, api_render, api_outputs, api_groups, api_clusters,
                 api_cluster_faces, api_plan}
NEEDS_DATA = {api_group, api_item, api_names, api_face_toggle, api_groups, api_clusters, api_cluster_faces, api_plan, api_render,
              api_cleanup, api_kid_boost}
NEEDS_PROJECT |= {api_project_rename, api_photo_delete, api_output_delete, api_cleanup, api_kid_boost}


class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def _send(self, code, body, ctype="application/json; charset=utf-8", extra=None):
        if isinstance(body, (dict, list)):
            body = json.dumps(body, ensure_ascii=False, default=lambda o: o.item() if hasattr(o, "item") else str(o)).encode("utf-8")
        elif isinstance(body, str):
            body = body.encode("utf-8")
        extra = dict(extra or {})
        if len(body) > 4096 and ctype.startswith(("application/json", "text/", "application/javascript")) \
                and "gzip" in (self.headers.get("Accept-Encoding") or ""):
            body = gzip.compress(body, 5)
            extra["Content-Encoding"] = "gzip"
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        if "Cache-Control" not in extra:
            self.send_header("Cache-Control", "no-store" if ctype.startswith(("application/json", "text/html")) else "max-age=86400")
        for k, v in extra.items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            try:
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                pass

    def _auth(self, q):
        return secrets.compare_digest(self.headers.get("X-Token", "") or q.get("t", [""])[0], S.token)

    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        q = urllib.parse.parse_qs(u.query)
        if u.path in ("/", "/index.html"):
            return self._static("index.html")
        if u.path in ("/manifest.json", "/icon.png", "/favicon.ico"):
            return self._static(u.path.lstrip("/").replace("favicon.ico", "icon.png"))
        if u.path.startswith("/static/"):
            return self._static(u.path[len("/static/"):])
        if not self._auth(q):
            return self._send(403, {"error": "접속 권한이 없어요. PC 화면의 QR을 다시 찍어주세요"})
        S.last_ping = time.time()
        try:
            if u.path == "/media":
                return self._media(q.get("p", [""])[0], q.get("dl", ["0"])[0] == "1")
            if u.path in ("/api/pic.png", "/api/label.png"):
                g1 = lambda k, d="": q.get(k, [d])[0]
                if u.path == "/api/pic.png":
                    img = pics.png(g1("n"), max(48, min(400, int(g1("s", "120") or 120))))
                else:
                    img = kcards_label(g1("shape", "cloud"), g1("key", "rainbow"), g1("color"), g1("text", "우리 반")[:20])
                if img is None:
                    return self._send(404, {"error": "없음"})
                return self._send(200, img, "image/png", {"Cache-Control": "max-age=86400"})
            if u.path in ("/api/slide_thumb", "/api/still", "/api/qr.png"):
                if u.path != "/api/qr.png" and not S.data:
                    return self._send(404, {"error": "no data"})
                img = {"/api/slide_thumb": api_slide_thumb, "/api/still": api_still, "/api/qr.png": api_qr}[u.path](q)
                if img is None:
                    return self._send(404, {"error": "없음"})
                return self._send(200, img, "image/png" if u.path.endswith(".png") else "image/jpeg")
        except Exception as e:
            print(traceback.format_exc())
            return self._send(500, {"error": str(e)})
        fn = GET.get(u.path)
        if not fn:
            return self._send(404, {"error": "not found"})
        self._call(fn, q, {})

    def do_POST(self):
        u = urllib.parse.urlparse(self.path)
        q = urllib.parse.parse_qs(u.query)
        if not self._auth(q):
            return self._send(403, {"error": "접속 권한이 없어요. PC 화면의 QR을 다시 찍어주세요"})
        S.last_ping = time.time()
        if u.path == "/api/update/zip":
            try:
                return self._send(200, handle_update_zip(self))
            except Exception as e:
                print(traceback.format_exc())
                return self._send(400, {"error": str(e)})
        if u.path in ("/api/upload", "/api/songs/upload"):
            try:
                if not S.folder:
                    raise RuntimeError("먼저 프로젝트를 만들어주세요")
                r = handle_upload(self) if u.path == "/api/upload" else handle_song_upload(self)
                return self._send(200, r)
            except Exception as e:
                print(traceback.format_exc())
                return self._send(400, {"error": str(e)})
        n = int(self.headers.get("Content-Length") or 0)
        try:
            b = json.loads(self.rfile.read(n) or b"{}")
        except Exception:
            b = {}
        fn = POST.get(u.path)
        if not fn:
            return self._send(404, {"error": "not found"})
        self._call(fn, q, b)

    def _call(self, fn, q, b):
        try:
            if fn in NEEDS_PROJECT and not S.folder:
                raise RuntimeError("먼저 프로젝트를 만들어주세요")
            if fn in NEEDS_DATA and not S.data:
                raise RuntimeError("먼저 사진을 올리고 분석해주세요")
            self._send(200, fn(q, b))
        except Exception as e:
            print(traceback.format_exc())
            self._send(400, {"error": str(e)})

    def _static(self, name):
        p = os.path.normpath(os.path.join(WEB, name))
        if not p.startswith(os.path.normpath(WEB)) or not os.path.isfile(p):
            return self._send(404, "not found", "text/plain")
        ext = os.path.splitext(p)[1].lower()
        ctype = {".js": "application/javascript", ".css": "text/css", ".html": "text/html", ".json": "application/manifest+json",
                 ".png": "image/png", ".woff2": "font/woff2"}.get(ext) or mimetypes.guess_type(p)[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype.endswith(("javascript", "json")):
            ctype += "; charset=utf-8"
        st = os.stat(p)
        etag = f'"{int(st.st_mtime)}-{st.st_size}"'
        if self.headers.get("If-None-Match") == etag:
            self.send_response(304)
            self.send_header("ETag", etag)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        data = open(p, "rb").read()
        self._send(200, data, ctype, {"Cache-Control": "no-cache", "ETag": etag})

    def _media(self, p, dl):
        p = os.path.normpath(p)
        norm = lambda x: os.path.normcase(os.path.normpath(x))
        allowed = [norm(DATA)]
        if S.folder:
            allowed += [norm(S.folder), norm(S.out_dir())]
        if not any(norm(p).startswith(a) for a in allowed) or not os.path.isfile(p):
            return self._send(404, "not found", "text/plain")
        size = os.path.getsize(p)
        ctype = mimetypes.guess_type(p)[0] or "application/octet-stream"
        if p.lower().endswith(".m4a"):
            ctype = "audio/mp4"
        rng = self.headers.get("Range")
        start, end, code = 0, size - 1, 200
        if rng and rng.startswith("bytes="):
            a, _, bb = rng[6:].partition("-")
            start = int(a) if a else max(0, size - int(bb))
            end = min(int(bb) if (a and bb) else size - 1, size - 1)
            code = 206
        length = end - start + 1
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(length))
        self.send_header("Cache-Control", "no-cache" if p.lower().endswith((".mp4", ".m4a", ".mp3")) else "max-age=86400")
        if dl:
            fn = urllib.parse.quote(os.path.basename(p))
            self.send_header("Content-Disposition", f"attachment; filename*=UTF-8''{fn}")
        if code == 206:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.end_headers()
        if self.command == "HEAD":
            return
        try:
            with open(p, "rb") as f:
                f.seek(start)
                left = length
                while left > 0:
                    chunk = f.read(min(1 << 16, left))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    left -= len(chunk)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass

    do_HEAD = do_GET


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, request, client_address):
        e = sys.exc_info()[1]
        if isinstance(e, (ConnectionError, TimeoutError)):   # 폰 화면이 꺼지거나 창을 닫으면 흔히 생김
            return
        super().handle_error(request, client_address)


def serve(port=8765, host="0.0.0.0"):
    last = None
    for p in [port] + list(range(port + 1, port + 12)) + [0]:
        try:
            httpd = Server((host, p), H)
            httpd.daemon_threads = True
            S.port = httpd.server_address[1]
            threading.Timer(25, auto_ai_install).start()     # AI는 기본으로 (그래픽카드가 있으면 알아서 설치)
            return httpd
        except OSError as e:
            last = e
    raise last

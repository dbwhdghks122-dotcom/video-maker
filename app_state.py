"""프로그램 상태: 열린 프로젝트, 설정, 하는 일(작업), 저장 위치. 다른 api_* 파일이 모두 같이 씀."""
import os, secrets, socket, subprocess, sys, threading, time, traceback, urllib.parse

import core, planner

APP = core.APP_DIR
DATA = core.DATA_DIR
DEFAULT_PROJ = os.path.join(DATA, "프로젝트")
GLOBAL_P = os.path.join(DATA, "settings.json")
VERSION = "5.2"
DEFAULT_REPO = "dbwhdghks122-dotcom/video-maker"
_g_lock = threading.Lock()


class State:
    def __init__(self):
        self.g = core.read_json(GLOBAL_P, {})
        self.proj_dir = DEFAULT_PROJ    # 새 프로젝트를 만드는 곳 (설정 '저장 위치'로 바꿀 수 있음)
        self.proj_missing = None
        pd = self.g.get("proj_dir")
        if pd:
            if os.path.isdir(pd):
                self.proj_dir = os.path.normpath(pd)
            else:                       # 외장하드가 빠져 있으면 기본 위치로 (설정은 그대로 둠)
                self.proj_missing = pd
        os.makedirs(self.proj_dir, exist_ok=True)
        self.g.setdefault("token", secrets.token_hex(10))
        self.g.setdefault("recent", [])
        self.save_global()
        self.folder = self.data = self.scene = self.pr = None
        self.port = 0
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
        self.on_plan = None             # 구성이 새로 계산되면 부를 것 (화면 그림 미리 그리기)
        self.on_idle = None             # 큰 일이 끝났는데 기다리던 분석이 있으면 부를 것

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
        with _g_lock:                      # 여러 일이 동시에 저장해도 꼬이지 않게
            core.write_json(GLOBAL_P, self.g, indent=1)

    @property
    def token(self):
        return self.g["token"]

    def open(self, folder):
        with self.lock:
            self.folder = folder
            self.data = core.load_analysis(folder)
            self.scene = core.load_scene(folder)
            self.pr = core.load_project(folder)
            self.stills = {}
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
                if self.on_plan:
                    self.on_plan()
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
    for b in [S.proj_dir, DEFAULT_PROJ] + S.g.get("proj_bases", []):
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


_lan = {"t": 0.0, "ips": []}


def lan_ips():
    """이 PC의 와이파이/유선 주소들 (QR이 안 될 때 고를 수 있게). 윈도우는 이름 찾기가 느릴 때가 있어 20초 기억."""
    if _lan["ips"] and time.time() - _lan["t"] < 20:
        return _lan["ips"]
    ips = []
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = info[4][0]
            if not ip.startswith(("127.", "169.254.")) and ip not in ips:
                ips.append(ip)
    except Exception:
        pass
    main = lan_ip()
    _lan.update(t=time.time(), ips=[main] + [i for i in ips if i != main])
    return _lan["ips"]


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
                if S.on_idle:
                    threading.Timer(0.3, S.on_idle).start()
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
# ---------------------------------------------------------------- PC 폴더에서 기간 안 사진만 가져오기
MEDIA_EXT = core.PHOTO_EXTS | core.VIDEO_EXTS | {".heic", ".heif"}

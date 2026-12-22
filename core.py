"""분석 엔진: 사진·동영상 스캔, 얼굴 검출/분류, 프로젝트 저장, 아이별 사진 선별."""
import os, time, re, json, hashlib, datetime, threading, subprocess, shutil
import numpy as np
import cv2
from PIL import Image, ImageOps

try:
    import pillow_heif
    pillow_heif.register_heif_opener()
    HEIC = True
except Exception:
    HEIC = False

APP_DIR = os.path.dirname(os.path.abspath(__file__))
MODEL_DIR = os.path.join(APP_DIR, "models")
DET_MODEL = os.path.join(MODEL_DIR, "face_detection_yunet_2023mar.onnx")
REC_MODEL = os.path.join(MODEL_DIR, "face_recognition_sface_2021dec.onnx")
SCENE_MODEL = os.path.join(MODEL_DIR, "image_classification_mobilenetv2_2022apr.onnx")
DATA_DIR = os.path.join(os.path.expanduser("~"), "Documents", "성장영상메이커")

PHOTO_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"} | ({".heic", ".heif"} if HEIC else set())
VIDEO_EXTS = {".mp4", ".mov", ".m4v", ".avi", ".mkv", ".3gp"}
WORK = "_영상작업"
DET_LONG = 1600
MIN_FACE = 40
CLUSTER_SIM = 0.55
MERGE_SIM = 0.60
BLUR_FACE = 10.0
VIDEO_SAMPLES = 6
ANALYSIS_VERSION = 4
SEEN_KEYS = ("iqa", "expr", "expr_v", "expo", "expo_v")   # 분석 뒤에 덧붙인 정보


def work_dir(folder):
    return os.path.join(folder, WORK)


def uid_of(text, n=16):
    return hashlib.md5(text.encode("utf-8")).hexdigest()[:n]


# ---------------------------------------------------------------- 파일 읽기
def load_image(path, max_side=None):
    im = Image.open(path)
    if max_side and im.format == "JPEG":
        im.draft("RGB", (max_side, max_side))
    im = ImageOps.exif_transpose(im).convert("RGB")
    if max_side and max(im.size) > max_side:
        s = max_side / max(im.size)
        im = im.resize((max(1, round(im.width * s)), max(1, round(im.height * s))), Image.LANCZOS)
    return cv2.cvtColor(np.asarray(im), cv2.COLOR_RGB2BGR)


def imread(path, flags=cv2.IMREAD_COLOR):
    """작은 사본(썸네일 등) 바로 읽기. cv2.imread는 윈도우 한글 경로를 못 열어서 이걸로."""
    try:
        return cv2.imdecode(np.fromfile(path, np.uint8), flags)
    except (OSError, cv2.error):
        return None


def replace(tmp, dst):
    """다 쓴 임시 파일을 제자리로. 윈도우에서는 다른 쪽이 읽는 순간 막힐 수 있어서 잠깐씩 다시 해봄."""
    for k in range(12):
        try:
            return os.replace(tmp, dst)
        except PermissionError:
            if k == 11:
                raise
            time.sleep(0.02 * (k + 1))


def read_json(path, default=None):
    for k in range(6):
        try:
            with open(path, encoding="utf-8") as f:
                return json.load(f)
        except PermissionError:         # 윈도우: 백신·다른 저장과 겹친 순간
            time.sleep(0.02 * (k + 1))
        except (OSError, ValueError):
            return default
    return default


def write_json(path, obj, indent=None):
    """쓰다가 꺼져도 예전 파일이 남도록: 임시 파일에 다 쓴 뒤 바꿔치기 (여러 곳에서 동시에 저장해도 안전)."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = f"{path}.{os.getpid()}-{threading.get_ident()}.tmp"
    text = json.dumps(obj, ensure_ascii=False, indent=indent)
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(text)
    replace(tmp, path)


def imwrite(path, img, q=88):
    ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, q])
    if ok:
        buf.tofile(path)


NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def ffmpeg_exe():
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return "ffmpeg"


def video_duration(path):
    """동영상 길이(초). 한글 경로도 되도록 ffmpeg로 읽음."""
    r = subprocess.run([ffmpeg_exe(), "-hide_banner", "-i", path], capture_output=True, creationflags=NOWIN)
    m = re.search(rb"Duration:\s*(\d+):(\d+):(\d+\.?\d*)", r.stderr)
    if not m or b"Video:" not in r.stderr:
        return 0.0
    h, mi, se = m.groups()
    return int(h) * 3600 + int(mi) * 60 + float(se)


def video_frame(path, t, max_side=None):
    vf = []
    if max_side:
        vf = ["-vf", f"scale='if(gt(iw,ih),min({max_side},iw),-2)':'if(gt(iw,ih),-2,min({max_side},ih))'"]
    r = subprocess.run([ffmpeg_exe(), "-hide_banner", "-loglevel", "error", "-ss", f"{max(0.0, t):.3f}", "-i", path,
                        "-frames:v", "1"] + vf + ["-f", "image2pipe", "-c:v", "png", "-"],
                       capture_output=True, creationflags=NOWIN)
    if r.returncode != 0 or not r.stdout:
        return None
    return cv2.imdecode(np.frombuffer(r.stdout, np.uint8), cv2.IMREAD_COLOR)


class VideoReader:
    """구간을 일정 fps로 순서대로 읽기 (ffmpeg 파이프)."""
    def __init__(self, path, start, length, fps, size, vf=(), speed=1.0):
        self.w, self.h = size
        length *= speed
        self.proc = subprocess.Popen(
            [ffmpeg_exe(), "-hide_banner", "-loglevel", "error", "-ss", f"{start:.3f}", "-t", f"{length + 0.5:.3f}",
             "-i", path, "-an", "-vf", ",".join(list(vf) + [f"fps={fps}", f"scale={self.w}:{self.h}"]), "-f", "rawvideo", "-pix_fmt", "bgr24", "-"],
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, creationflags=NOWIN)
        self.last = None

    def read(self):
        n = self.w * self.h * 3
        buf = self.proc.stdout.read(n) if self.proc.stdout else b""
        if len(buf) == n:
            self.last = np.frombuffer(buf, np.uint8).reshape(self.h, self.w, 3)
        return self.last

    def close(self):
        try:
            self.proc.kill()
            self.proc.stdout.close()
        except Exception:
            pass


def item_date(path):
    try:
        ex = Image.open(path).getexif()
        v = ex.get_ifd(0x8769).get(36867) or ex.get(306)
        if v:
            return datetime.datetime.strptime(str(v).strip()[:19], "%Y:%m:%d %H:%M:%S").isoformat()
    except Exception:
        pass
    # 파일명에 날짜가 있으면 사용 (예: 20261005_123045, 2026-10-05)
    m = re.search(r"(20\d\d)[-_.]?([01]\d)[-_.]?([0-3]\d)(?:[-_ ]?([0-2]\d)([0-5]\d)([0-5]\d))?", os.path.basename(path))
    if m:
        try:
            y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
            hh, mm, ss = (int(m.group(4)), int(m.group(5)), int(m.group(6))) if m.group(4) else (12, 0, 0)
            return datetime.datetime(y, mo, d, hh, mm, ss).isoformat()
        except ValueError:
            pass
    return datetime.datetime.fromtimestamp(os.path.getmtime(path)).isoformat()


def in_range(pr, it):
    """프로젝트 기간(pr["range"]) 안에 찍은 사진인지. 선생님이 '그래도 넣기'한 사진은 늘 안."""
    r = (pr or {}).get("range") or {}
    a, b = r.get("from"), r.get("to")
    if not (a or b):
        return True
    if (pr.get("items", {}).get(it["path"]) or {}).get("keep"):
        return True
    d = (it.get("date") or "")[:10]
    return (not a or d >= a) and (not b or d <= b)


def date_in(path, a, b):
    """파일 하나가 기간 안인지 (찍은 날 → 파일 이름 날짜 → 파일 날짜 순으로 판단)"""
    d = item_date(path)[:10]
    return (not a or d >= a) and (not b or d <= b), d


def sharpness(bgr):
    g = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    s = 512 / max(g.shape)
    g = cv2.resize(g, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
    return float(cv2.Laplacian(g, cv2.CV_64F).var())


def dhash(bgr):
    g = cv2.resize(cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY), (9, 8), interpolation=cv2.INTER_AREA)
    bits = (g[:, 1:] > g[:, :-1]).flatten()
    return int("".join("1" if b else "0" for b in bits), 2)


def hamming(a, b):
    return bin(int(a) ^ int(b)).count("1")


def list_media(folder):
    out = []
    for root, dirs, files in os.walk(folder):
        dirs[:] = sorted(d for d in dirs if d != WORK and not d.startswith((".", "_")) and d not in ("완성", "노래"))
        for f in sorted(files):
            ext = os.path.splitext(f)[1].lower()
            if ext in PHOTO_EXTS or ext in VIDEO_EXTS:
                out.append(os.path.join(root, f))
    return out


# ---------------------------------------------------------------- 분석
def _model_buf(path):
    """한글 폴더 경로에서도 열리도록 모델을 메모리로 읽어서 넘김 (OpenCV는 윈도우 한글 경로를 못 엶)."""
    return np.fromfile(path, np.uint8)


class Analyzer:
    def __init__(self):
        empty = np.array([], np.uint8)
        self.det = cv2.FaceDetectorYN.create("onnx", _model_buf(DET_MODEL), empty, (320, 320), 0.75, 0.3, 5000)
        self.rec = cv2.FaceRecognizerSF.create("onnx", _model_buf(REC_MODEL), empty)
        self.scene = cv2.dnn.readNetFromONNX(_model_buf(SCENE_MODEL))

    def scene_vec(self, bgr):
        """장면 특징: 사물 인식 점수(1000) + 색 분포(128) → 정규화 벡터"""
        rgb = cv2.cvtColor(cv2.resize(bgr, (224, 224), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2RGB).astype(np.float32) / 255.0
        rgb = (rgb - np.array([0.485, 0.456, 0.406], np.float32)) / np.array([0.229, 0.224, 0.225], np.float32)
        self.scene.setInput(rgb.transpose(2, 0, 1)[None].copy())
        logit = self.scene.forward().flatten().astype(np.float32)
        logit = logit - logit.mean()
        logit /= (np.linalg.norm(logit) + 1e-9)
        hsv = cv2.cvtColor(cv2.resize(bgr, (96, 96), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2HSV)
        hist = cv2.calcHist([hsv], [0, 1, 2], None, [8, 4, 4], [0, 180, 0, 256, 0, 256]).flatten()
        hist = np.sqrt(hist / (hist.sum() + 1e-9))
        hist /= (np.linalg.norm(hist) + 1e-9)
        v = np.concatenate([logit * 0.75, hist * 0.66]).astype(np.float32)
        return v / (np.linalg.norm(v) + 1e-9)

    def faces(self, bgr):
        h, w = bgr.shape[:2]
        self.det.setInputSize((w, h))
        _, f = self.det.detect(bgr)
        return [] if f is None else f

    def describe(self, img, rel, key, t, fdir):
        """이미지 한 장의 얼굴들 → (faces, embs)"""
        h, w = img.shape[:2]
        out, embs = [], []
        for fa in self.faces(img):
            fw, fh = fa[2], fa[3]
            if min(fw, fh) < MIN_FACE:
                continue
            aligned = self.rec.alignCrop(img, fa)
            fsharp = float(cv2.Laplacian(cv2.cvtColor(aligned, cv2.COLOR_BGR2GRAY), cv2.CV_64F).var())
            e = self.rec.feature(aligned).flatten().astype(np.float32)
            e /= (np.linalg.norm(e) + 1e-9)
            uid = uid_of(f"{rel}|{key}|{t}|{fa[0]:.0f}|{fa[1]:.0f}")
            x0, y0 = max(0, int(fa[0] - fw * .3)), max(0, int(fa[1] - fh * .3))
            x1, y1 = min(w, int(fa[0] + fw * 1.3)), min(h, int(fa[1] + fh * 1.3))
            imwrite(os.path.join(fdir, uid + ".jpg"),
                    cv2.resize(img[y0:y1, x0:x1], (160, 160), interpolation=cv2.INTER_AREA))
            out.append({"uid": uid, "t": t,
                        "box": [float(fa[0] / w), float(fa[1] / h), float(fw / w), float(fh / h)],
                        "score": float(fa[14]), "fsharp": fsharp})
            embs.append(e)
        return out, embs


def _key(path):
    st = os.stat(path)
    return f"{st.st_size}-{int(st.st_mtime)}"


# ---------------------------------------------------------------- 사진 한 장 분석 (작업 프로세스에서 실행)
_AN = None


def _worker_init():
    global _AN
    try:
        cv2.setNumThreads(1)
    except Exception:
        pass
    _AN = Analyzer()


def cache_path(folder, rel, key):
    return os.path.join(work_dir(folder), "items", uid_of(f"{rel}|{key}", 20) + ".npz")


def analyze_one(folder, rel, key):
    """한 장(또는 동영상 하나)을 분석해 캐시 파일로 저장. 이미 있으면 바로 돌아감. → 캐시 경로 또는 None"""
    global _AN
    cp = cache_path(folder, rel, key)
    if os.path.exists(cp):
        return cp
    if _AN is None:
        _AN = Analyzer()
    an = _AN
    wd = work_dir(folder)
    fdir, tdir = os.path.join(wd, "faces"), os.path.join(wd, "thumbs")
    os.makedirs(fdir, exist_ok=True)
    os.makedirs(tdir, exist_ok=True)
    os.makedirs(os.path.dirname(cp), exist_ok=True)
    path = os.path.join(folder, rel)
    ext = os.path.splitext(path)[1].lower()
    parent = os.path.dirname(rel)
    it = {"path": rel, "key": key, "uid": uid_of(rel, 12), "folder": parent.split("/")[-1] if parent else "",
          "kind": "video" if ext in VIDEO_EXTS else "photo"}
    try:
        if it["kind"] == "photo":
            img = load_image(path, DET_LONG)
            it["date"] = item_date(path)
            samples = [(None, img)]
        else:
            dur = video_duration(path)
            if dur < 1.0:
                return None
            it["date"] = item_date(path)
            it["dur"] = round(dur, 2)
            ts = [round(dur * (k + 0.5) / VIDEO_SAMPLES, 2) for k in range(VIDEO_SAMPLES)]
            samples = [(t, fr) for t in ts for fr in [video_frame(path, t, DET_LONG)] if fr is not None]
            if not samples:
                return None
            img = samples[len(samples) // 2][1]
    except Exception:
        return None
    h, w = img.shape[:2]
    it.update(w=w, h=h, sharp=sharpness(img), hash=str(dhash(img)))
    if it["kind"] == "photo":
        try:
            it["card"] = is_made_card(folder, rel, img)
        except Exception:
            it["card"] = False
    s = 360 / max(h, w)
    imwrite(os.path.join(tdir, it["uid"] + ".jpg"), cv2.resize(img, None, fx=s, fy=s, interpolation=cv2.INTER_AREA), 84)
    # 중간 크기 사본 (미리보기·썸네일을 빨리 만들려고)
    mdir = os.path.join(wd, "mid")
    os.makedirs(mdir, exist_ok=True)
    s2 = min(1.0, 1280 / max(h, w))
    imwrite(os.path.join(mdir, it["uid"] + ".jpg"), cv2.resize(img, None, fx=s2, fy=s2, interpolation=cv2.INTER_AREA) if s2 < 1 else img, 88)
    scene = an.scene_vec(img)
    faces, embs = [], []
    for t, fr in samples:
        fl, el = an.describe(fr, rel, key, t, fdir)
        faces += fl
        embs += el
    tmp = cp + ".tmp.npz"
    np.savez(tmp, meta=np.frombuffer(json.dumps({"item": it, "faces": faces}, ensure_ascii=False).encode("utf-8"), np.uint8),
             emb=np.array(embs, np.float32).reshape(-1, 128), scene=scene.astype(np.float32))
    os.replace(tmp, cp)
    return cp


def _upload_meta(folder):
    return read_json(os.path.join(work_dir(folder), "upload_meta.json"), {})


def has_camera_exif(path):
    try:
        ex = Image.open(path).getexif()
        return bool(ex.get(271) or ex.get(272) or ex.get_ifd(0x8769).get(36867))
    except Exception:
        return False


def card_look(img):
    """GPT 등으로 꾸민 카드처럼 보이는지: 가장자리가 밝고 매끈한 무늬(테두리·배경 그림)."""
    h, w = img.shape[:2]
    s = cv2.resize(img, (480, max(1, int(480 * h / w))), interpolation=cv2.INTER_AREA)
    g = cv2.cvtColor(s, cv2.COLOR_BGR2GRAY)
    lap = np.abs(cv2.Laplacian(g, cv2.CV_32F))
    hh, ww = g.shape
    b = max(4, int(min(hh, ww) * 0.06))
    sides = [lap[:b], lap[-b:], lap[:, :b], lap[:, -b:]]
    sm = [float((x < 6).mean()) for x in sides]
    m = np.zeros_like(g, bool); m[:b] = 1; m[-b:] = 1; m[:, :b] = 1; m[:, -b:] = 1
    return float(np.mean(sm)) >= 0.45 and min(sm) >= 0.3 and float(g[m].mean()) >= 185


def is_made_card(folder, rel, img):
    """카메라로 찍은 사진이 아니고(촬영 정보 없음) 꾸민 카드처럼 보이면 True."""
    meta = _upload_meta(folder).get(rel, {})
    if meta.get("cam") == 1:
        return False
    if meta.get("cam") is None and has_camera_exif(os.path.join(folder, rel)):
        return False
    return card_look(img)


def _read_cache(cp):
    z = np.load(cp)
    meta = json.loads(bytes(z["meta"]).decode("utf-8"))
    return meta["item"], meta["faces"], z["emb"], z["scene"]


def worker_count():
    return max(1, min(6, (os.cpu_count() or 2) - 1))


def analyze_folder(folder, progress=None, cancel=None, pool=None, inflight=None):
    """폴더 전체 분석. 사진마다 캐시(_영상작업/items)가 있으면 재사용, 없으면 작업 프로세스들이 나눠서 분석."""
    wd = work_dir(folder)
    os.makedirs(os.path.join(wd, "items"), exist_ok=True)
    paths = list_media(folder)
    todo, entries = [], []
    for p in paths:
        rel = os.path.relpath(p, folder).replace("\\", "/")
        try:
            key = _key(p)
        except OSError:
            continue
        entries.append((rel, key))
        if not os.path.exists(cache_path(folder, rel, key)):
            todo.append((rel, key))
    n, done = len(entries), len(entries) - len(todo)
    if progress:
        progress(done, n, "")
    if todo:
        if pool is not None:
            inflight = inflight or {}
            import concurrent.futures as cf
            fmap, failed = {}, []
            for rel, key in todo:
                f = inflight.get((rel, key))
                if f is None:
                    try:
                        f = pool.submit(analyze_one, folder, rel, key)
                    except Exception:          # 작업 프로세스가 망가짐 → 아래에서 한 장씩
                        failed.append((rel, key))
                        continue
                fmap[f] = (rel, key)
            for f in cf.as_completed(list(fmap)):
                if cancel and cancel():
                    for x in fmap:
                        x.cancel()
                    raise InterruptedError
                if f.cancelled() or f.exception() is not None:
                    failed.append(fmap[f])
                    continue
                done += 1
                if progress:
                    progress(done, n, "")
            # 작업 프로세스가 중간에 죽었거나(보안 프로그램 등) 실패한 사진은 여기서 한 장씩 다시
            for rel, key in failed:
                if cancel and cancel():
                    raise InterruptedError
                try:
                    analyze_one(folder, rel, key)
                except Exception as e:
                    print("분석 실패:", rel, repr(e)[:200])
                done += 1
                if progress:
                    progress(done, n, os.path.basename(rel))
        else:
            for rel, key in todo:
                if cancel and cancel():
                    raise InterruptedError
                try:
                    analyze_one(folder, rel, key)
                except Exception as e:
                    print("분석 실패:", rel, repr(e)[:200])
                done += 1
                if progress:
                    progress(done, n, os.path.basename(rel))
    if progress:
        progress(n, n, "얼굴 분류 중")
    items, faces, embs, scenes, bad = [], [], [], [], []
    for rel, key in entries:
        cp = cache_path(folder, rel, key)
        if not os.path.exists(cp):
            bad.append(rel)                    # 깨졌거나 열 수 없는 파일 (1초 안 되는 동영상 포함)
            continue
        try:
            it, fl, em, sc = _read_cache(cp)
        except Exception:
            continue
        if it.get("kind") == "photo" and "card" not in it:   # 예전 분석 결과: 중간 크기 사본으로 판단
            try:
                mid = imread(os.path.join(wd, "mid", it["uid"] + ".jpg"))
                it["card"] = bool(mid is not None and is_made_card(folder, rel, mid))
            except Exception:
                it["card"] = False
        kb = re.search(r"KakaoTalk_(\d{8}_\d{6,9})", os.path.basename(rel))
        if kb:      # 카톡으로 받은 사진: 같이 저장한 묶음 = 보통 같은 활동
            it["batch"] = kb.group(1)
        iid = len(items)
        items.append(dict(it, id=iid))
        scenes.append(sc)
        for f, e in zip(fl, em):
            faces.append(dict(f, id=len(faces), item=iid))
            embs.append(e)
    emb = np.array(embs, dtype=np.float32).reshape(-1, 128)
    labels = cluster(emb, faces)
    for f, l in zip(faces, labels):
        f["cluster"] = int(l)
    data = {"version": ANALYSIS_VERSION, "folder": folder, "items": items, "faces": faces, "bad": bad,
            "analyzed_at": datetime.datetime.now().isoformat(timespec="seconds")}
    np.save(os.path.join(wd, "emb.npy"), emb)
    np.save(os.path.join(wd, "scene.npy"), np.array(scenes, dtype=np.float32).reshape(-1, 1128))
    # 지난번에 AI가 살펴본 결과(눈·웃음·사진 점수)는 이어받기 → 사진을 더 올려도 다시 보지 않음
    old = {(x["path"], x.get("key")): x for x in (load_analysis(folder) or {}).get("items", [])}
    for it in items:
        o = old.get((it["path"], it.get("key")))
        if o:
            it.update({k: o[k] for k in SEEN_KEYS if k in o})
    save_analysis(folder, data)
    return data


def load_scene(folder):
    try:
        return np.load(os.path.join(work_dir(folder), "scene.npy"))
    except Exception:
        return None


def save_analysis(folder, data):
    """분석 결과를 다시 저장 (나중에 덧붙인 정보: 눈·웃음 등)"""
    write_json(os.path.join(work_dir(folder), "analysis.json"), data)


def load_analysis(folder):
    d = read_json(os.path.join(work_dir(folder), "analysis.json"))
    return d if isinstance(d, dict) and d.get("version") == ANALYSIS_VERSION else None


def cluster(emb, faces, sim=CLUSTER_SIM, merge=MERGE_SIM):
    n = len(emb)
    if n == 0:
        return []
    fs = np.array([f.get("fsharp", 100.0) for f in faces])
    ok = fs >= max(BLUR_FACE, 0.3 * float(np.median(fs)))
    size = np.array([f["box"][2] * f["box"][3] * f["score"] for f in faces])
    order = [i for i in np.argsort(-size) if ok[i]]
    if not order:
        return [-1] * n
    cents, members = [], []
    for i in order:
        if cents:
            sims = np.array(cents) @ emb[i]
            j = int(np.argmax(sims))
            if sims[j] >= sim:
                members[j].append(i)
                c = emb[members[j]].mean(0)
                cents[j] = c / np.linalg.norm(c)
                continue
        cents.append(emb[i].copy())
        members.append([i])
    while len(cents) > 1:
        C = np.array(cents)
        S = C @ C.T
        np.fill_diagonal(S, -1)
        a, b = np.unravel_index(np.argmax(S), S.shape)
        if S[a, b] < merge:
            break
        a, b = min(a, b), max(a, b)
        members[a] += members[b]
        c = emb[members[a]].mean(0)
        cents[a] = c / np.linalg.norm(c)
        del cents[b], members[b]
    C = np.array(cents)
    sims = emb @ C.T
    labels = np.full(n, -1)
    groups = {}
    for i, f in enumerate(faces):
        groups.setdefault((f["item"], f.get("t")), []).append(i)
    for idxs in groups.values():
        pairs = sorted(((sims[i, c], i, c) for i in idxs if ok[i] for c in range(len(C))), reverse=True)
        uf, uc = set(), set()
        for s, i, c in pairs:
            if s < sim:
                break
            if i in uf or c in uc:
                continue
            labels[i] = c
            uf.add(i); uc.add(c)
    ids, cnt = np.unique(labels[labels >= 0], return_counts=True)
    remap = {int(c): k for k, c in enumerate(ids[np.argsort(-cnt)])}
    return [remap.get(int(l), -1) for l in labels]


# ---------------------------------------------------------------- 프로젝트
PROJECT_DEFAULTS = {
    "face_names": {}, "excluded": [], "roster": [],
    "items": {},                                   # 사진 경로 → {"single": True/False, "off": True, "caption": ""}
    "groups": {"assign": {}, "labels": {}, "order": []},
    "slide_order": {},                             # 활동 → 화면 순서 (영상 편집에서 바꾼 것만)
    "song_cuts": {},                               # n번째 노래 → 시작할 화면
    "songs": [],                                   # [{"id": 노래ID, "start": 시작초, "vol": 소리 크기 %}]
    "extra": [],                                   # 직접 넣은 화면 [{"id": "x:…", "kind": "photo"|"text", "paths": [], "text": "", "after": 앞 화면, "group": 활동}]
    "voices": [],                                  # 넣은 목소리 [{"id", "file", "name", "dur", "key": 화면, "off": 초, "vol": %}]
    "edit": {},                                    # 영상 전체 {"trans": 화면 전환, "music": 노래 소리 %}
    "privacy": {},                                 # {아이이름: "out"(사진 빼기) | "blur"(얼굴 가리기)}
    "trashed": {},                                 # 지운 사진 되돌리기용 {휴지통 파일명: {"path", "cfg"}}
    "style": {
        "theme": "story", "tempo": "normal", "motion": False, "class_age": "", "clip_sound": True, "aspect": "auto", "title_font": "", "body_font": "",
        "class_name": "", "title": "{반} {계절} 이야기", "subtitle": "{기간}",
        "ending": "한 계절 동안 함께해서 정말 행복했어요.\n늘 믿고 보내주셔서 감사합니다.\n\n- {반} 선생님 드림 -",
        "auto_len": True, "target": 480, "months": True, "cover": "", "beat_sync": True, "chapters": True, "credits": True, "captions_on": True,
        "videos": True, "enhance": True, "quality": "kakao", "out_dir": "",
        "year": False, "then_now": {}, "kid_tn": None,     # 아이별 그때·지금: None=자동(기간이 4달 넘으면) / True / False
         "label_shape": "auto", "label_color": "", "act_pics": True,
    },
}

_lock = threading.Lock()


def load_project(folder):
    p = os.path.join(work_dir(folder), "project.json")
    pr = json.loads(json.dumps(PROJECT_DEFAULTS))
    if os.path.exists(p) or os.path.exists(p + ".bak"):
        for f in (p, p + ".bak"):               # 저장하다 꺼져서 파일이 망가졌으면 하루 전 사본으로
            try:
                with open(f, encoding="utf-8") as fp:
                    d = json.load(fp)
                st = dict(pr["style"])
                st.update(d.get("style", {}))
                pr.update(d)
                pr["style"] = st
                break
            except Exception as e:
                print("프로젝트 파일을 읽지 못했어요:", f, repr(e)[:120])
    else:  # v1 names.json 이어받기
        old = os.path.join(work_dir(folder), "names.json")
        if os.path.exists(old):
            try:
                o = json.load(open(old, encoding="utf-8"))
                pr["face_names"] = o.get("face_names", {})
            except Exception:
                pass
    return pr


def save_project(folder, pr):
    p = os.path.join(work_dir(folder), "project.json")
    with _lock:
        try:                                    # 하루에 한 번 사본을 남겨 둠
            if os.path.exists(p) and (not os.path.exists(p + ".bak") or time.time() - os.path.getmtime(p + ".bak") > 86400):
                with open(p, encoding="utf-8") as fp:
                    json.load(fp)
                shutil.copyfile(p, p + ".bak")
        except Exception:
            pass
        write_json(p, pr, indent=1)


def cluster_summary(data, min_count=2):
    groups = {}
    for f in data["faces"]:
        if f["cluster"] >= 0:
            groups.setdefault(f["cluster"], []).append(f)
    out = []
    for c, fl in groups.items():
        fl.sort(key=lambda f: -(f["box"][2] * f["box"][3] * f["score"] * min(1, f["fsharp"] / 40)))
        n_items = len({f["item"] for f in fl})
        if n_items >= min_count:
            out.append({"cluster": c, "count": n_items, "faces": fl})
    out.sort(key=lambda g: -g["count"])
    return out


def cluster_names(data, pr):
    fn = pr.get("face_names", {})
    votes = {}
    for f in data["faces"]:
        n = fn.get(f["uid"])
        if f["cluster"] >= 0 and n:
            votes.setdefault(f["cluster"], {}).setdefault(n, 0)
            votes[f["cluster"]][n] += 1
    return {c: max(v, key=v.get) for c, v in votes.items()}


def set_cluster_name(data, pr, cluster, name):
    fn = pr.setdefault("face_names", {})
    for f in data["faces"]:
        if f["cluster"] == cluster:
            if name:
                fn[f["uid"]] = name
            else:
                fn.pop(f["uid"], None)


ADULT = "어른"          # 선생님·어른 얼굴 묶음 (아이 목록·엔딩 이름에서 빠짐)


def children(data, pr):
    ex = set(pr.get("excluded", []))
    nm = cluster_names(data, pr)
    out = {}
    for f in data["faces"]:
        n = nm.get(f["cluster"])
        if n and n != ADULT and f["uid"] not in ex:
            out.setdefault(n, []).append(f)
    return dict(sorted(out.items()))


# ---------------------------------------------------------------- 한글
def has_batchim(name):
    if not name:
        return False
    ch = name[-1]
    if "가" <= ch <= "힣":
        return (ord(ch) - 0xAC00) % 28 != 0
    return False


def fill_template(text, name="", extra=None):
    b = has_batchim(name)
    vals = {"이름": name, "이름이": name + ("이" if b else ""), "이름아": name + ("아" if b else "야")}
    vals.update(extra or {})
    for k in ("이름이", "이름아", "이름"):
        text = text.replace("{" + k + "}", vals[k])
    for k, v in (extra or {}).items():
        text = text.replace("{" + k + "}", str(v))
    # 모르는 {글자}나 빈 {}는 괄호만 지움 (예: "{1반}" → "1반")
    text = re.sub(r"\{([^{}]*)\}", r"\1", text)
    return re.sub(r"[ \t]{2,}", " ", text)


def season_of(dates):
    ds = [datetime.datetime.fromisoformat(d) for d in dates]
    if not ds:
        return ""
    months = [d.month for d in ds]
    m = max(set(months), key=months.count)
    return "봄" if m in (3, 4, 5) else "여름" if m in (6, 7, 8) else "가을" if m in (9, 10, 11) else "겨울"


def period_text(dates):
    ds = [datetime.datetime.fromisoformat(d) for d in dates]
    if not ds:
        return ""
    a, b = min(ds), max(ds)
    if (a.year, a.month) == (b.year, b.month):
        return f"{a.year}. {a.month}."
    if a.year == b.year:
        return f"{a.year}. {a.month}. ~ {b.month}."
    return f"{a.year}. {a.month}. ~ {b.year}. {b.month}."


# ---------------------------------------------------------------- 아이 얼굴 기억 (다음 분기에 이름 자동으로)
KID_STORE = os.path.join(DATA_DIR, "kid_faces.json")
AUTO_NAME_SIM = 0.47


def _load_kids_store():
    return read_json(KID_STORE, {})


def _cluster_centroids(folder, data, pr):
    try:
        emb = np.load(os.path.join(work_dir(folder), "emb.npy"))
    except Exception:
        return {}
    ex = set(pr.get("excluded", []))
    groups = {}
    for f in data["faces"]:
        if f["cluster"] >= 0 and f["uid"] not in ex and f["id"] < len(emb):
            groups.setdefault(f["cluster"], []).append(emb[f["id"]])
    out = {}
    for c, v in groups.items():
        m = np.mean(np.array(v, np.float32), 0)
        n = np.linalg.norm(m)
        if n > 0:
            out[c] = (m / n, len(v))
    return out


def learn_names(folder, data, pr):
    """이름 붙인 얼굴들을 기억해 둠 (PC 안 문서\\성장영상메이커\\kid_faces.json)."""
    cents = _cluster_centroids(folder, data, pr)
    names = cluster_names(data, pr)
    by = {}
    for c, nm in names.items():
        if c in cents:
            by.setdefault(nm, []).append(cents[c])
    if not by:
        return 0
    store = _load_kids_store()
    now = int(time.time())
    for nm, lst in by.items():
        w = np.array([n for _, n in lst], np.float32)
        v = (np.array([v for v, _ in lst]) * w[:, None]).sum(0)
        v /= max(1e-6, np.linalg.norm(v))
        old = store.get(nm)
        if old and len(old.get("v", [])) == len(v):
            o = np.array(old["v"], np.float32)
            v = 0.6 * v + 0.4 * o
            v /= max(1e-6, np.linalg.norm(v))
        store[nm] = {"v": [round(float(x), 5) for x in v], "t": now, "class": pr.get("style", {}).get("class_name", "")}
    write_json(KID_STORE, store)
    return len(by)


def edit_kid_store(renames, gone):
    """명단에서 이름을 고치거나 뺀 아이: 얼굴 기억도 맞춤"""
    if not renames and not gone:
        return
    store = _load_kids_store()
    out = {}
    for nm, v in store.items():
        if nm not in gone:
            out[renames.get(nm, nm)] = v
    write_json(KID_STORE, out)


def auto_names(folder, data, pr, min_count=2):
    """이름이 하나도 없는 새 프로젝트: 기억해 둔 얼굴과 비교해서 이름을 채움. → 채운 이름 목록"""
    if any(cluster_names(data, pr).values()):
        return []
    store = _load_kids_store()
    year_ago = time.time() - 400 * 86400
    known = [(nm, np.array(v["v"], np.float32)) for nm, v in store.items() if v.get("t", 0) > year_ago and v.get("v")]
    if not known:
        return []
    cents = {c: v for c, v in _cluster_centroids(folder, data, pr).items() if v[1] >= min_count}
    pairs = []
    for c, (v, n) in cents.items():
        for nm, kv in known:
            if len(kv) == len(v):
                pairs.append((float(v @ kv), c, nm))
    pairs.sort(reverse=True)
    used_c, used_n, done = set(), set(), []
    for sim, c, nm in pairs:
        if sim < AUTO_NAME_SIM:
            break
        if c in used_c or nm in used_n:
            continue
        set_cluster_name(data, pr, c, nm)
        used_c.add(c); used_n.add(nm); done.append(nm)
    if done:
        pr["auto_named"] = sorted(done)
    return done


# ---------------------------------------------------------------- 비슷한 사진 묶음 → 잘 나온 한 장
FEATS = ["sharp", "face", "size", "many", "cut", "smile", "closed", "front", "hidden", "iqa", "dark", "bright"]
PICK_STORE = os.path.join(DATA_DIR, "pick_learn.json")


def _feats(it, fl, med):
    """사진 하나의 특징 (0~1쯤). 점수와 '선생님 고르기 배우기'에 같이 씀"""
    f = dict.fromkeys(FEATS, 0.0)
    f["sharp"] = min(1.5, it["sharp"] / med) / 1.5
    if fl:
        fs = sorted(fl, key=lambda x: -x["box"][2] * x["box"][3])[:6]
        f["face"] = float(np.mean([min(1.0, x.get("fsharp", 50) / 80) for x in fs]))
        f["size"] = min(1.0, (fs[0]["box"][2] * fs[0]["box"][3]) / 0.06)
        f["many"] = min(1.0, len(fl) / 4)
        f["cut"] = sum(1 for x in fs if x["box"][0] < 0.01 or x["box"][1] < 0.01 or x["box"][0] + x["box"][2] > 0.99 or x["box"][1] + x["box"][3] > 0.99) / len(fs)
        f["hidden"] = sum(1 for x in fs if x.get("score", 1) < 0.72) / len(fs)       # 손·친구에 가린 얼굴은 찾은 확신이 낮음
        ex = [e for e in (it.get("expr") or []) if e]
        if ex:
            f["closed"] = sum(1 for e in ex if e["blink"] > 0.55) / len(ex)
            f["smile"] = float(np.mean([e["smile"] for e in ex]))
            fr = [e["front"] for e in ex if e.get("front") is not None]
            f["front"] = float(np.mean(fr)) if fr else 0.5
        else:
            f["front"] = 0.5
    e = it.get("expo")
    if e:
        f["dark"] = max(0.0, min(1.0, (70 - e["mean"]) / 50)) + min(1.0, e["lo"] * 2)
        f["bright"] = max(0.0, min(1.0, (e["mean"] - 200) / 40)) + min(1.0, e["hi"] * 3)
    f["iqa"] = (it["iqa"] - 0.5) if it.get("iqa") is not None else 0.0
    return f


def _learned():
    d = read_json(PICK_STORE, {})
    return d.get("w", {}) if d.get("n", 0) >= 8 else {}


def photo_scores(data):
    """사진마다 점수(0~1쯤)와 이유. 선명도·얼굴·웃음·눈 감음·카메라 보기·가림·밝기 + 선생님이 고른 걸로 배운 만큼."""
    its = [it for it in data["items"] if it["kind"] == "photo"]
    if not its:
        return {}
    med = float(np.median([it["sharp"] for it in its])) or 1.0
    faces = {}
    for f in data["faces"]:
        faces.setdefault(f["item"], []).append(f)
    W = _learned()
    out = {}
    for it in its:
        fl = faces.get(it["id"], [])
        f = _feats(it, fl, med)
        why = []
        if fl:
            sc = 0.32 * f["sharp"] + 0.28 * f["face"] + 0.18 * f["size"] + 0.12 * f["many"] + 0.1 - 0.25 * f["cut"]
            if it.get("expr"):
                sc += 0.2 * f["smile"] - 0.35 * f["closed"] + 0.14 * (f["front"] - 0.5)
                if f["closed"]:
                    why.append("눈 감은 친구가 있어요")
                elif f["smile"] > 0.5:
                    why.append("활짝 웃었어요")
                if f["front"] > 0.78 and not f["closed"]:
                    why.append("카메라를 봐요")
                ex = [e for e in it["expr"] if e]
                n_open = sum(1 for e in ex if e["blink"] <= 0.55)
                sc += 0.03 * min(n_open, 6)                 # 단체 사진: 눈 뜬 친구가 많을수록
            sc -= 0.12 * f["hidden"]
            if f["hidden"] >= 0.5:
                why.append("얼굴이 가려졌어요")
            if f["face"] > 0.75:
                why.append("얼굴이 또렷해요")
            if f["size"] > 0.7:
                why.append("얼굴이 크게 나왔어요")
            if len(fl) >= 3:
                why.append(f"{len(fl)}명이 함께 나왔어요")
            if f["cut"]:
                why.append("얼굴이 조금 잘렸어요")
        else:
            sc = 0.32 * f["sharp"] + 0.05
        sc -= 0.12 * min(1.0, f["dark"]) + 0.1 * min(1.0, f["bright"])
        if f["dark"] > 0.5:
            why.append("어두워요")
        elif f["bright"] > 0.5:
            why.append("너무 밝아요")
        if it.get("iqa") is not None:
            sc += 0.3 * f["iqa"]
            if it["iqa"] > 0.7 and len(why) < 2:
                why.append("사진이 잘 나왔어요")
        if W:                                               # 선생님이 고른 사진으로 배운 취향
            sc += max(-0.15, min(0.15, sum(W.get(k, 0) * v for k, v in f.items())))
        if f["sharp"] > 0.8 and not why:
            why.append("가장 선명해요")
        bad = [w for w in why if w in ("눈 감은 친구가 있어요", "얼굴이 가려졌어요", "어두워요", "너무 밝아요", "얼굴이 조금 잘렸어요")]
        good = [w for w in why if w not in bad]
        out[it["id"]] = {"score": round(float(sc), 3), "why": (bad[:1] + good)[:2] if bad else good[:2], "feats": f}
    return out


def learn_pick(data, chosen_ids, other_ids):
    """선생님이 비슷한 사진 중 고른 것 → 고른 사진과 안 고른 사진의 특징 차이로 취향을 조금씩 배움 (PC 안에만 저장)"""
    sc = photo_scores(data)
    d = read_json(PICK_STORE) or {"pairs": [], "w": {}, "n": 0}
    for c in chosen_ids:
        for o in other_ids:
            if c in sc and o in sc:
                d["pairs"].append([round(sc[c]["feats"][k] - sc[o]["feats"][k], 4) for k in FEATS])
    d["pairs"] = d["pairs"][-400:]
    d["n"] = len(d["pairs"])
    if d["n"] >= 8:                                         # 작은 로지스틱 회귀 (고른 쪽이 이기도록)
        X = np.array(d["pairs"], dtype=float)
        w = np.zeros(len(FEATS))
        for _ in range(300):
            p = 1 / (1 + np.exp(-(X @ w)))
            w -= 0.5 * (X.T @ (p - 1) / len(X) + 0.05 * w)
        d["w"] = {k: round(float(v) * 0.1, 4) for k, v in zip(FEATS, w)}   # 작게 반영
    write_json(PICK_STORE, d)
    return d["n"]


def burst_groups(data, scene=None, max_gap=150, ham=9, sim=0.93):
    """연속으로 찍은 비슷한 사진 묶음 (2장 이상). 시간이 가깝고 그림이 비슷한 것끼리 이어 붙임."""
    its = sorted([it for it in data["items"] if it["kind"] == "photo"], key=lambda it: (it["date"], it["path"]))
    S = scene if scene is not None and len(scene) == len(data["items"]) else None
    groups_, cur = [], []

    def near(a, b):
        try:
            dt = abs((datetime.datetime.fromisoformat(b["date"]) - datetime.datetime.fromisoformat(a["date"])).total_seconds())
        except Exception:
            return False
        if dt > max_gap:
            return False
        if a.get("batch") and b.get("batch") and a["batch"] != b["batch"]:
            return False
        if hamming(a["hash"], b["hash"]) <= ham:
            return True
        return S is not None and float(S[a["id"]] @ S[b["id"]]) >= sim
    for it in its:
        if cur and (near(cur[-1], it) or (len(cur) > 1 and near(cur[0], it))):
            cur.append(it)
        else:
            if len(cur) >= 2:
                groups_.append(cur)
            cur = [it]
    if len(cur) >= 2:
        groups_.append(cur)
    return groups_

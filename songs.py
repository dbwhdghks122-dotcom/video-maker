"""노래 보관함: 유튜브 주소로 받기, 파일 올리기, 음량 맞춘 사본·박자 캐시."""
import os, re, sys, json, time, shutil, hashlib, threading, subprocess, glob
import numpy as np

import core, audio

LIB = os.path.join(core.DATA_DIR, "노래")
CACHE = os.path.join(LIB, "_cache")
INDEX = os.path.join(LIB, "library.json")
NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
AUDIO_EXTS = (".mp3", ".m4a", ".aac", ".wav", ".flac", ".ogg", ".wma", ".opus", ".webm")
_lock = threading.Lock()


def _load():
    try:
        return json.load(open(INDEX, encoding="utf-8"))
    except Exception:
        return {}


def _save(idx):
    os.makedirs(LIB, exist_ok=True)
    tmp = INDEX + ".tmp"
    json.dump(idx, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    os.replace(tmp, INDEX)


def safe(s):
    s = re.sub(r'[\\/:*?"<>|\r\n\t]', " ", s or "").strip()
    return re.sub(r"\s+", " ", s)[:80] or "노래"


def library():
    idx = _load()
    out = []
    for sid, m in idx.items():
        p = os.path.join(LIB, m["file"])
        if os.path.exists(p):
            out.append(dict(m, id=sid, path=p))
    out.sort(key=lambda m: m.get("added", 0), reverse=True)
    return out


def get(sid):
    m = _load().get(sid)
    if not m:
        return None
    p = os.path.join(LIB, m["file"])
    return dict(m, id=sid, path=p) if os.path.exists(p) else None


def _register(path, title, src=""):
    dur = audio.duration(path)
    if dur < 3:
        raise RuntimeError("소리를 읽을 수 없는 파일이에요")
    sid = hashlib.md5(f"{title}|{os.path.getsize(path)}|{dur:.1f}".encode("utf-8")).hexdigest()[:10]
    with _lock:
        idx = _load()
        idx[sid] = {"title": title, "file": os.path.basename(path), "dur": round(dur, 2), "src": src, "added": time.time()}
        _save(idx)
    return dict(idx[sid], id=sid, path=path)


def _unique(name, ext):
    os.makedirs(LIB, exist_ok=True)
    base = safe(name)
    p = os.path.join(LIB, base + ext)
    k = 2
    while os.path.exists(p):
        p = os.path.join(LIB, f"{base} ({k}){ext}")
        k += 1
    return p


def add_bytes(data, filename):
    title, ext = os.path.splitext(os.path.basename(filename))
    ext = ext.lower() if ext.lower() in AUDIO_EXTS else ".mp3"
    p = _unique(title, ext)
    with open(p, "wb") as f:
        f.write(data)
    try:
        return _register(p, title)
    except Exception:
        os.remove(p)
        raise


def add_file(path):
    title, ext = os.path.splitext(os.path.basename(path))
    p = _unique(title, ext.lower())
    shutil.copy2(path, p)
    return _register(p, title)


def rename(sid, title):
    with _lock:
        idx = _load()
        if sid in idx:
            idx[sid]["title"] = safe(title)
            _save(idx)


def remove(sid):
    with _lock:
        idx = _load()
        m = idx.pop(sid, None)
        _save(idx)
    if m:
        try:
            os.remove(os.path.join(LIB, m["file"]))
        except Exception:
            pass


# ---------------------------------------------------------------- 유튜브
def _deno_path():
    try:
        import deno
        return deno.find_deno_bin()
    except Exception:
        return shutil.which("deno")


def youtube(url, progress=None, cancel=None):
    """유튜브 주소 → 보관함에 m4a로 저장."""
    try:
        import yt_dlp
    except ImportError:
        raise RuntimeError("유튜브 받기 기능이 설치되지 않았어요. 노래 화면의 '받기 기능 업데이트'를 눌러주세요")
    url = url.strip()
    if not re.match(r"https?://", url):
        raise RuntimeError("주소가 올바르지 않아요. https:// 로 시작하는 유튜브 주소를 붙여넣어 주세요")
    tmpdir = os.path.join(CACHE, "dl_" + hashlib.md5(url.encode()).hexdigest()[:8])
    os.makedirs(tmpdir, exist_ok=True)

    def hook(d):
        if cancel and cancel():
            raise yt_dlp.utils.DownloadCancelled("취소")
        if progress and d.get("status") == "downloading":
            tot = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            progress(d.get("downloaded_bytes", 0), tot or 1)

    opts = {
        "format": "bestaudio[ext=m4a]/bestaudio/best",
        "outtmpl": os.path.join(tmpdir, "%(id)s.%(ext)s"),
        "noplaylist": True, "quiet": True, "no_warnings": True, "progress_hooks": [hook],
        "ffmpeg_location": audio.ffmpeg_exe(), "retries": 3,
    }
    dp = _deno_path()
    if dp:
        opts["js_runtimes"] = {"deno": {"path": dp}}
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=True)
    except Exception as e:
        msg = str(e)
        low = msg.lower()
        if "not a bot" in low or "sign in to confirm you" in low and "age" not in low:
            raise RuntimeError("유튜브가 잠시 다운로드를 막았어요. 몇 분 뒤 다시 하거나 아래 '업데이트'를 눌러보세요")
        if "confirm your age" in low or "age-restricted" in low or "age restricted" in low:
            raise RuntimeError("연령 제한 영상이라 받을 수 없어요. 다른 영상 주소로 해주세요")
        if "private video" in low:
            raise RuntimeError("비공개 영상이라 받을 수 없어요")
        if "unavailable" in low and "video" in low:
            raise RuntimeError("볼 수 없는 영상이에요. 주소를 확인해주세요")
        if any(k in low for k in ("unable to connect", "getaddrinfo", "timed out", "network is unreachable", "connection")):
            raise RuntimeError("인터넷에 연결되지 않았어요. PC 인터넷 연결을 확인해주세요")
        raise RuntimeError("받지 못했어요. 주소를 확인하거나 아래 '업데이트'를 누른 뒤 다시 해보세요. (" + msg[-160:] + ")")
    if info.get("_type") == "playlist" and info.get("entries"):
        info = info["entries"][0]
    title = info.get("title") or "유튜브 노래"
    files = [f for f in glob.glob(os.path.join(tmpdir, "*")) if not f.endswith(".part")]
    if not files:
        raise RuntimeError("받은 파일을 찾지 못했어요")
    src = max(files, key=os.path.getsize)
    dst = _unique(title, ".m4a")
    r = subprocess.run([audio.ffmpeg_exe(), "-y", "-hide_banner", "-loglevel", "error", "-i", src, "-vn",
                        "-c:a", "aac", "-b:a", "192k", dst], capture_output=True, creationflags=NOWIN)
    shutil.rmtree(tmpdir, ignore_errors=True)
    if r.returncode != 0:
        raise RuntimeError("소리 변환에 실패했어요")
    return _register(dst, safe(title), url)


_search_cache = {}


def _yt_error(e):
    low = str(e).lower()
    if any(k in low for k in ("unable to connect", "getaddrinfo", "timed out", "network is unreachable", "connection", "urlopen")):
        return "인터넷에 연결되지 않았어요. PC 인터넷 연결을 확인해주세요"
    if "not a bot" in low or "sign in to confirm" in low:
        return "유튜브가 잠시 막았어요. 몇 분 뒤 다시 하거나 아래 '업데이트'를 눌러보세요"
    return "찾지 못했어요. 잠시 뒤 다시 해보거나 아래 '업데이트'를 눌러보세요"


def parse_search(info):
    """yt-dlp 검색 결과 → [{id,title,dur,channel,views,thumb,url}] (영상만, 쇼츠·채널·재생목록 빼고)"""
    out = []
    for e in (info or {}).get("entries") or []:
        if not e:
            continue
        vid = e.get("id") or ""
        url = e.get("url") or e.get("webpage_url") or ""
        if not re.fullmatch(r"[A-Za-z0-9_-]{11}", vid) or "/shorts/" in url:
            continue
        if e.get("ie_key") not in (None, "Youtube") or e.get("_type") not in (None, "url", "video"):
            continue
        dur = e.get("duration")
        if dur is not None and dur < 40:      # 너무 짧은 건(쇼츠 등) 빼기
            continue
        out.append({"id": vid, "title": e.get("title") or "", "dur": float(dur) if dur else None,
                    "channel": e.get("channel") or e.get("uploader") or "", "views": e.get("view_count"),
                    "thumb": f"https://i.ytimg.com/vi/{vid}/mqdefault.jpg",
                    "url": f"https://www.youtube.com/watch?v={vid}", "live": bool(e.get("live_status") == "is_live")})
    return [x for x in out if not x["live"]]


def search(q, n=15):
    """유튜브에서 노래 찾기 (내려받지 않고 목록만). 10분 동안 같은 검색은 저장해 둔 결과."""
    q = (q or "").strip()
    if not q:
        return []
    key = q.lower()
    hit = _search_cache.get(key)
    if hit and time.time() - hit[0] < 600:
        return hit[1]
    try:
        import yt_dlp
    except ImportError:
        raise RuntimeError("유튜브 받기 기능이 설치되지 않았어요. 아래 '업데이트'를 눌러주세요")
    opts = {"quiet": True, "no_warnings": True, "extract_flat": "in_playlist", "skip_download": True, "retries": 2}
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(f"ytsearch{int(n)}:{q}", download=False)
    except Exception as e:
        raise RuntimeError(_yt_error(e))
    res = parse_search(info)
    _search_cache[key] = (time.time(), res)
    return res


def update_downloader(log=None):
    cmd = [sys.executable, "-m", "pip", "install", "-U", "-q", "yt-dlp[default]", "deno"]
    r = subprocess.run(cmd, capture_output=True, text=True, creationflags=NOWIN)
    if r.returncode != 0:
        raise RuntimeError("업데이트 실패: " + (r.stderr or r.stdout)[-300:])
    try:
        out = subprocess.run([sys.executable, "-c", "import yt_dlp.version as v; print(v.__version__)"],
                             capture_output=True, text=True, creationflags=NOWIN).stdout.strip()
    except Exception:
        out = ""
    return out


def downloader_version():
    try:
        import yt_dlp.version as v
        return v.__version__
    except Exception:
        return None


# ---------------------------------------------------------------- 분석 (음량 맞춘 사본 + 박자 + 세기)
def prepared(sid):
    """→ {"wav", "dur", "beats", "energy"}  (곡마다 한 번만 계산)"""
    m = get(sid)
    if not m:
        raise RuntimeError("노래 파일을 찾을 수 없어요")
    os.makedirs(CACHE, exist_ok=True)
    key = hashlib.md5(f"{m['path']}|{os.path.getsize(m['path'])}|{int(os.path.getmtime(m['path']))}".encode("utf-8")).hexdigest()[:12]
    wav = os.path.join(CACHE, f"{key}.wav")
    meta = os.path.join(CACHE, f"{key}.json")
    if os.path.exists(wav) and os.path.exists(meta):
        j = json.load(open(meta))
        if j.get("engine") != "ai" and _ai_beats_ok():          # AI 박자 찾기가 새로 설치됐으면 박자만 다시
            b = _ai_beats(wav)
            if b is not None:
                j["beats"], j["engine"] = [round(float(v), 3) for v in b], "ai"
                json.dump(j, open(meta, "w"))
        return {"wav": wav, "dur": j["dur"], "beats": np.array(j["beats"]), "energy": j.get("energy", 0.5),
                "bpm": j.get("bpm")}
    r = subprocess.run([audio.ffmpeg_exe(), "-y", "-hide_banner", "-loglevel", "error", "-i", m["path"],
                        "-af", "aresample=44100,loudnorm=I=-16:TP=-1.5:LRA=11", "-ac", "2", "-ar", "44100", wav],
                       capture_output=True, creationflags=NOWIN)
    if r.returncode != 0:
        raise RuntimeError("노래를 처리하지 못했어요: " + r.stderr.decode("utf-8", "ignore")[-200:])
    x = audio.decode_mono(m["path"])
    ab = _ai_beats(wav) if _ai_beats_ok() else None
    beats = ab if ab is not None and len(ab) > 8 else audio.beat_track(x)
    dur = len(audio.decode_mono(wav)) / audio.SR
    # 곡의 활기: 박자 빠르기 + 소리 변화량
    env, dt = audio.onset_envelope(x)
    bpm = float(60 / np.median(np.diff(beats))) if len(beats) > 4 else None
    energy = float(np.clip((env.mean() / (np.abs(x).mean() + 1e-9)) / 40, 0, 1))
    if bpm:
        energy = float(np.clip(0.5 * energy + 0.5 * np.clip((bpm - 70) / 80, 0, 1), 0, 1))
    json.dump({"dur": dur, "beats": [round(float(b), 3) for b in beats], "energy": energy, "bpm": bpm,
               "engine": "ai" if ab is not None and len(ab) > 8 else "basic"}, open(meta, "w"))
    return {"wav": wav, "dur": dur, "beats": beats, "energy": energy, "bpm": bpm}


def _ai_beats_ok():
    try:
        import ai
        return ai.ok("beats")
    except Exception:
        return False


def _ai_beats(path):
    try:
        import ai
        b = ai.beats(path)
        return b if len(b) > 8 else None
    except Exception as e:
        print("AI 박자 찾기 실패 (기본 방식으로):", e)
        return None


def mood_of(energy):
    if energy is None:
        return ""
    return "잔잔" if energy < 0.4 else "신나는" if energy > 0.62 else "보통"


def cached_mood(sid):
    """이미 분석해 둔 곡만 분위기 표시 (새로 계산하지 않음)."""
    m = get(sid)
    if not m:
        return ""
    try:
        key = hashlib.md5(f"{m['path']}|{os.path.getsize(m['path'])}|{int(os.path.getmtime(m['path']))}".encode("utf-8")).hexdigest()[:12]
        meta = os.path.join(CACHE, f"{key}.json")
        if os.path.exists(meta):
            return mood_of(json.load(open(meta)).get("energy"))
    except Exception:
        pass
    return ""

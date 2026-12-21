"""음악: 여러 곡 이어붙이기(크로스페이드)·음량 맞추기·박자 분석."""
import os, re, json, hashlib, subprocess
import numpy as np

NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
SR = 22050


def ffmpeg_exe():
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return "ffmpeg"


def duration(path):
    r = subprocess.run([ffmpeg_exe(), "-hide_banner", "-i", path], capture_output=True,
                       creationflags=NOWIN)
    m = re.search(rb"Duration:\s*(\d+):(\d+):(\d+\.?\d*)", r.stderr)
    if not m:
        return 0.0
    h, mi, s = m.groups()
    return int(h) * 3600 + int(mi) * 60 + float(s)


def prepare(tracks, cache_dir):
    """곡 목록 → (합친 wav 경로, 길이, 박자 시각 배열). 같은 곡 조합은 캐시."""
    tracks = [t for t in tracks if t and os.path.exists(t)]
    if not tracks:
        return None, 0.0, np.array([])
    sig = json.dumps([(t, os.path.getsize(t), int(os.path.getmtime(t))) for t in tracks], ensure_ascii=False)
    h = hashlib.md5(sig.encode("utf-8")).hexdigest()[:12]
    os.makedirs(cache_dir, exist_ok=True)
    wav = os.path.join(cache_dir, f"music_{h}.wav")
    meta = os.path.join(cache_dir, f"music_{h}.json")
    if os.path.exists(wav) and os.path.exists(meta):
        m = json.load(open(meta, encoding="utf-8"))
        return wav, m["dur"], np.array(m["beats"])
    cmd = [ffmpeg_exe(), "-y", "-hide_banner", "-loglevel", "error"]
    for t in tracks:
        cmd += ["-i", t]
    n = len(tracks)
    if n == 1:
        fc = "[0:a]aresample=44100,loudnorm=I=-16:TP=-1.5:LRA=11[out]"
    else:
        fc, prev = "", "[0:a]"
        for k in range(1, n):
            o = f"[x{k}]" if k < n - 1 else "[mix]"
            fc += f"{prev}[{k}:a]acrossfade=d=2.5:c1=tri:c2=tri{o};"
            prev = o
        fc += "[mix]aresample=44100,loudnorm=I=-16:TP=-1.5:LRA=11[out]"
    cmd += ["-filter_complex", fc, "-map", "[out]", "-ac", "2", "-ar", "44100", wav]
    r = subprocess.run(cmd, capture_output=True, creationflags=NOWIN)
    if r.returncode != 0:
        raise RuntimeError("음악 파일을 처리하지 못했어요: " + r.stderr.decode("utf-8", "ignore")[-300:])
    dur = len(decode_mono(wav)) / SR
    # 박자는 곡마다 따로 분석해서 이어붙인 위치로 옮김
    beats, start, XF = [], 0.0, 2.5
    for k, t in enumerate(tracks):
        x = decode_mono(t)
        d = len(x) / SR
        b = beat_track(x) + start
        lo = start + (XF / 2 if k > 0 else 0)
        hi = start + d - (XF / 2 if k < n - 1 else 0)
        beats += [v for v in b if lo <= v < hi]
        start += d - XF
    beats = np.array(beats)
    json.dump({"dur": dur, "beats": [round(float(b), 3) for b in beats]}, open(meta, "w"))
    return wav, dur, beats


def decode_mono(path):
    r = subprocess.run([ffmpeg_exe(), "-hide_banner", "-loglevel", "error", "-i", path,
                        "-ac", "1", "-ar", str(SR), "-f", "s16le", "-"], capture_output=True,
                       creationflags=NOWIN)
    return np.frombuffer(r.stdout, dtype=np.int16).astype(np.float32) / 32768.0


def onset_envelope(x, hop=512, n=2048):
    if len(x) < n:
        return np.zeros(1), hop / SR
    x = np.concatenate([np.zeros(n // 2, np.float32), x])  # 프레임 중심 = k*hop
    frames = np.lib.stride_tricks.sliding_window_view(x, n)[::hop]
    win = np.hanning(n).astype(np.float32)
    env = []
    prev = None
    for k in range(0, len(frames), 512):  # 메모리 아끼려고 나눠서
        S = np.abs(np.fft.rfft(frames[k:k + 512] * win, axis=1))
        S = np.log1p(10 * S)
        if prev is not None:
            S = np.vstack([prev[None], S])
            d = np.maximum(0, np.diff(S, axis=0)).sum(1)
        else:
            d = np.concatenate([[0], np.maximum(0, np.diff(S, axis=0)).sum(1)])
        prev = S[-1]
        env.append(d)
    e = np.concatenate(env)
    e = e - np.convolve(e, np.ones(16) / 16, mode="same")
    return np.maximum(e, 0), hop / SR


def beat_track(x):
    """일정한 템포 가정: 자기상관으로 템포, 위상 맞춰 박자 격자. 박자가 약하면 빈 배열."""
    env, dt = onset_envelope(x)
    if env.max() <= 0 or len(env) < 200:
        return np.array([])
    env[: int(0.5 / dt)] = 0  # 곡 시작 잡음 무시
    env = np.minimum(env, np.percentile(env, 99.5))
    env = env / (env.std() + 1e-9)
    envm = np.maximum(env, np.maximum(np.roll(env, 1), np.roll(env, -1)))  # ±1프레임 여유
    lo, hi = int(round(60 / 180 / dt)), int(round(60 / 60 / dt))
    ac = np.correlate(env, env, mode="full")[len(env) - 1:]
    lags = np.arange(lo, min(hi, len(ac) - 2))
    if len(lags) == 0:
        return np.array([])
    bpm = 60 / (lags * dt)
    weight = np.exp(-0.5 * (np.log2(bpm / 110) / 0.9) ** 2)
    k = int(np.argmax(ac[lags] * weight))
    lag = lags[k]
    y0, y1, y2 = ac[lag - 1], ac[lag], ac[lag + 1]
    den = (y0 - 2 * y1 + y2)
    period = lag + (0.5 * (y0 - y2) / den if den != 0 else 0.0)
    best, best_s, best_avg = None, -1.0, 1e-9
    for p in np.linspace(period * 0.985, period * 1.015, 61):
        phs = np.linspace(0, p, 40, endpoint=False)
        scores = [envm[np.round(np.arange(ph, len(env) - 1, p)).astype(int)].mean() for ph in phs]
        j = int(np.argmax(scores))
        if scores[j] > best_s:
            best_s, best_avg, best = scores[j], float(np.mean(scores)) + 1e-9, (p, phs[j])
    p, ph = best
    if best_s / best_avg < 2.0:
        return np.array([])
    return np.arange(ph, len(env), p) * dt


def snap(t, beats, lo=None, hi=None):
    if beats is None or len(beats) == 0:
        return t
    cand = beats
    if lo is not None:
        cand = cand[cand >= lo]
    if hi is not None:
        cand = cand[cand <= hi]
    if len(cand) == 0:
        return t
    return float(cand[np.argmin(np.abs(cand - t))])


def clip_loudness(path, ss, dur):
    """영상 조각 소리 크기 → {has: 들을 만한 소리가 있는지, gain: 맞출 dB}. 소리 트랙이 없으면 None."""
    import numpy as np
    cmd = [ffmpeg_exe(), "-hide_banner", "-loglevel", "error", "-ss", f"{ss:.3f}", "-t", f"{dur:.3f}", "-i", path,
           "-vn", "-ac", "1", "-ar", "16000", "-f", "s16le", "-"]
    try:
        r = subprocess.run(cmd, capture_output=True, timeout=60, creationflags=NOWIN)
    except Exception:
        return None
    if r.returncode != 0 or len(r.stdout) < 3200:
        return None
    x = np.frombuffer(r.stdout, np.int16).astype(np.float32) / 32768.0
    win = 1600   # 0.1초 단위
    n = len(x) // win
    if n < 3:
        return None
    rms = np.sqrt(np.mean(x[: n * win].reshape(n, win) ** 2, axis=1) + 1e-12)
    db = 20 * np.log10(rms)
    loud = np.percentile(db, 90)     # 시끄러운 쪽 10%의 크기 (말소리·웃음)
    has = bool(loud > -42 and (np.percentile(db, 90) - np.percentile(db, 20)) > 4)
    gain = float(np.clip(-18.0 - loud, -6.0, 14.0))   # 크기를 노래와 비슷하게
    return {"has": has, "gain": round(gain, 1), "loud": round(float(loud), 1)}

# -*- coding: utf-8 -*-
"""AI 추가 기능 (선택 설치). 설치 전에는 모든 함수가 '없음'을 돌려주고 프로그램은 예전처럼 돈다.

  faces : 눈 감음·웃음 (Google MediaPipe Face Landmarker)
  beats : 노래 박자 (Beat This!, MIT)
  voice : 동영상 속 목소리 잡음 줄이기 (DeepFilterNet3, MIT/Apache)
  scene : 사진 보고 활동 이름 맞히기 (Google SigLIP 2)
  gpu   : PyTorch GPU (RTX 그래픽카드)

모델·패키지는 모두 이 PC에 받아 두고 PC 안에서만 돌린다. 사진은 밖으로 나가지 않는다.
"""
import importlib
import importlib.util
import json
import os
import subprocess
import sys
import threading
import time
import urllib.request

import numpy as np

import core

AI_DIR = os.path.join(core.DATA_DIR, "ai")
STATUS_P = os.path.join(AI_DIR, "status.json")
os.environ.setdefault("HF_HOME", os.path.join(AI_DIR, "hf"))
os.environ.setdefault("TORCH_HOME", os.path.join(AI_DIR, "torch"))
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")

FACE_TASK_URL = "https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task"
SCENE_MODELS = {"g": "google/siglip2-giant-opt-patch16-384", "so400m": "google/siglip2-so400m-patch16-384"}
TORCH_INDEXES = ["https://download.pytorch.org/whl/cu128", "https://download.pytorch.org/whl/cu130"]

PARTS = [  # (키, 이름, 설명, 예상 크기 GB)
    ("gpu", "GPU 계산 엔진 (PyTorch, CUDA 12.8)", "RTX 그래픽카드로 AI를 돌려요", 4.5),
    ("faces", "눈 감음·웃음 찾기 (MediaPipe)", "잘 나온 한 장 고르기가 정확해져요", 0.1),
    ("beats", "노래 박자 찾기 (Beat This!)", "사진이 박자에 딱 맞게 넘어가요", 0.1),
    ("voice", "목소리 잡음 줄이기 (DeepFilterNet3)", "동영상 속 아이 목소리가 또렷해져요", 0.05),
    ("scene", "활동 이름 맞히기 (SigLIP 2)", "사진만 보고 활동 이름을 추천해요", 4.0),
]
NOWIN = 0x08000000 if os.name == "nt" else 0
_lock = threading.Lock()
_cache = {}


# ---------------------------------------------------------------- 상태
def _status():
    try:
        return json.load(open(STATUS_P, encoding="utf-8"))
    except Exception:
        return {}


def _save_status(st):
    os.makedirs(AI_DIR, exist_ok=True)
    json.dump(st, open(STATUS_P, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def _has(mod):
    try:
        importlib.invalidate_caches()
        return importlib.util.find_spec(mod) is not None
    except Exception:
        return False


def ok(part):
    """그 기능을 지금 쓸 수 있는지 (설치돼 있고 꺼두지 않았으면)"""
    st = _status()
    if st.get("off", {}).get(part):
        return False
    if part == "faces":
        return _has("mediapipe") and os.path.exists(os.path.join(AI_DIR, "face_landmarker.task"))
    if part == "beats":
        return _has("beat_this") and _has("torch")
    if part == "voice":
        return _has("df") and _has("torch")
    if part == "scene":
        return _has("transformers") and _has("torch") and bool(st.get("scene_path")) and os.path.isdir(st.get("scene_path", ""))
    if part == "gpu":
        return gpu_info().get("cuda", False)
    return False


def gpu_info():
    if "gpu" in _cache:
        return _cache["gpu"]
    info = {"torch": None, "cuda": False, "name": None, "error": None}
    if _has("torch"):
        try:
            import torch
            info["torch"] = torch.__version__
            if torch.cuda.is_available():
                info["name"] = torch.cuda.get_device_name(0)
                x = torch.ones(64, 64, device="cuda")       # 이 그래픽카드용 계산이 실제로 되는지
                float((x @ x).sum())
                info["cuda"] = True
                info["vram_gb"] = round(torch.cuda.get_device_properties(0).total_memory / 1024 ** 3, 1)
        except Exception as e:
            info["error"] = str(e)[:200]
    _cache["gpu"] = info
    return info


def device():
    return "cuda" if gpu_info().get("cuda") else "cpu"


def summary():
    st = _status()
    g = gpu_info()
    parts = []
    for k, name, desc, gb in PARTS:
        parts.append({"key": k, "name": name, "desc": desc, "gb": gb, "ok": ok(k), "error": st.get("errors", {}).get(k),
                      "off": bool(st.get("off", {}).get(k))})
    try:
        import render
        enc = render.encoder_name()
    except Exception:
        enc = "?"
    return {"parts": parts, "gpu": g, "encoder": enc, "scene_size": st.get("scene_size", "g"), "installed_at": st.get("installed_at"),
            "python": sys.version.split()[0], "dir": AI_DIR}


def set_off(part, off):
    st = _status()
    st.setdefault("off", {})[part] = bool(off)
    _save_status(st)


# ---------------------------------------------------------------- 설치 (버튼 한 번)
def _py():
    py = sys.executable
    if py.lower().endswith("pythonw.exe"):
        py = py[: -len("pythonw.exe")] + "python.exe"
    return py


def _constraints():
    """이미 쓰고 있는 기본 부품(numpy·opencv·pillow)은 버전을 바꾸지 않게 고정 — 기존 기능이 깨지지 않도록"""
    from importlib import metadata
    lines = []
    for pkg in ("numpy", "opencv-python", "pillow"):
        try:
            lines.append(f"{pkg}=={metadata.version(pkg)}")
        except Exception:
            pass
    os.makedirs(AI_DIR, exist_ok=True)
    p = os.path.join(AI_DIR, "constraints.txt")
    open(p, "w").write("\n".join(lines) + "\n")
    return p


def _pip(args, log):
    cmd = [_py(), "-m", "pip", "install", "--disable-pip-version-check", "--progress-bar", "off", "-c", _constraints()] + args
    log("  $ pip install " + " ".join(args))
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", creationflags=NOWIN)
    tail = []
    for line in p.stdout:
        line = line.rstrip()
        if line:
            tail = (tail + [line])[-30:]
            if line.startswith(("Downloading", "Collecting", "Installing", "Successfully")):
                log("  " + line[:160])
    p.wait()
    if p.returncode != 0:
        raise RuntimeError("설치 실패: " + " / ".join(tail[-4:])[:400])


def _download(url, dest, log):
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    tmp = dest + ".part"
    have = os.path.getsize(tmp) if os.path.exists(tmp) else 0       # 끊기면 이어받기
    req = urllib.request.Request(url, headers={"User-Agent": "video-maker", **({"Range": f"bytes={have}-"} if have else {})})
    with urllib.request.urlopen(req, timeout=60) as r, open(tmp, "ab" if have and r.status == 206 else "wb") as f:
        while True:
            b = r.read(1 << 20)
            if not b:
                break
            f.write(b)
    os.replace(tmp, dest)
    log(f"  받음: {os.path.basename(dest)} ({os.path.getsize(dest) // 1024}KB)")


def plan_sizes(scene_size="g"):
    """설치 전에 보여줄 크기(GB). SigLIP은 저장소에서 실제 크기를 물어본다."""
    out = {k: gb for k, _, _, gb in PARTS}
    try:
        from huggingface_hub import HfApi
        info = HfApi().model_info(SCENE_MODELS[scene_size], files_metadata=True)
        tot = sum((s.size or 0) for s in info.siblings if s.rfilename.endswith((".safetensors", ".json", ".model", ".txt")))
        if tot:
            out["scene_download"] = round(tot / 1024 ** 3, 1)
    except Exception:
        pass
    return out


def install(parts, scene_size="g", progress=None, cancel=lambda: False):
    """parts 중 아직 없는 것만 설치. 하나가 실패해도 나머지는 계속."""
    st = _status()
    st["errors"] = {}
    logs = []

    def log(m):
        logs.append(m)
        print("[AI 설치]", m)
        if progress:
            progress(None, m)

    steps = [p for p in ["gpu", "faces", "beats", "voice", "scene"] if p in parts]
    for i, part in enumerate(steps):
        if cancel():
            raise InterruptedError
        if progress:
            progress(i / len(steps), f"{i + 1}/{len(steps)} · {dict((k, n) for k, n, _, _ in PARTS)[part]}")
        try:
            if part == "gpu":
                if not gpu_info().get("cuda"):
                    last = None
                    for idx in TORCH_INDEXES:
                        try:
                            _pip(["--upgrade", "torch", "torchvision", "torchaudio", "--index-url", idx], log)
                            last = None
                            break
                        except Exception as e:
                            last = e
                    if last:
                        raise last
                    _cache.pop("gpu", None)
            elif part == "faces":
                _pip(["--no-deps", "mediapipe"], log)          # 무거운 부속(jax·opencv 중복) 없이
                _pip(["absl-py", "attrs", "flatbuffers", "protobuf", "sentencepiece", "sounddevice", "matplotlib"], log)
                _download(FACE_TASK_URL, os.path.join(AI_DIR, "face_landmarker.task"), log)
            elif part == "beats":
                _pip(["beat-this", "soxr", "einops"], log)
                _beat_model()                       # 처음 한 번 모델 받기
            elif part == "voice":
                _pip(["deepfilternet"], log)
                _df_model()
            elif part == "scene":
                _pip(["transformers>=4.49", "sentencepiece", "protobuf", "huggingface_hub", "safetensors"], log)
                from huggingface_hub import snapshot_download
                repo = SCENE_MODELS.get(scene_size, SCENE_MODELS["g"])
                log(f"  모델 받는 중: {repo} (수 GB, 시간이 걸려요)")
                path = snapshot_download(repo, allow_patterns=["*.json", "*.safetensors", "*.model", "*.txt", "*.py"])
                st["scene_path"], st["scene_size"] = path, scene_size
                _save_status(st)
            log(f"✓ {part}")
        except InterruptedError:
            raise
        except Exception as e:
            st.setdefault("errors", {})[part] = str(e)[:300]
            log(f"✗ {part}: {str(e)[:200]}")
        _save_status(st)
    st["installed_at"] = time.time()
    _save_status(st)
    _cache.clear()
    return {"logs": logs[-60:], "errors": st.get("errors", {})}


# ---------------------------------------------------------------- ② 눈 감음·웃음
def _landmarker():
    if "lm" not in _cache:
        import mediapipe as mp
        from mediapipe.tasks import python as mpp
        from mediapipe.tasks.python import vision
        opts = vision.FaceLandmarkerOptions(base_options=mpp.BaseOptions(model_asset_path=os.path.join(AI_DIR, "face_landmarker.task")),
                                            output_face_blendshapes=True, num_faces=1, running_mode=vision.RunningMode.IMAGE)
        _cache["lm"] = (mp, vision.FaceLandmarker.create_from_options(opts))
    return _cache["lm"]


def face_expr(img_bgr, boxes):
    """boxes(정규화 x,y,w,h) 얼굴마다 {"blink": 0~1, "smile": 0~1} — 얼굴을 잘라서 하나씩 보면 작은 얼굴도 잘 잡힘"""
    import cv2
    with _lock:
        mp, lm = _landmarker()
        H, W = img_bgr.shape[:2]
        out = []
        for (x, y, w, h) in boxes:
            cx, cy, s = (x + w / 2) * W, (y + h / 2) * H, max(w * W, h * H) * 1.7
            x0, y0, x1, y1 = int(max(0, cx - s / 2)), int(max(0, cy - s / 2)), int(min(W, cx + s / 2)), int(min(H, cy + s / 2))
            if x1 - x0 < 24 or y1 - y0 < 24:
                out.append(None)
                continue
            crop = cv2.cvtColor(cv2.resize(img_bgr[y0:y1, x0:x1], (256, 256)), cv2.COLOR_BGR2RGB)
            res = lm.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(crop)))
            if not res.face_blendshapes:
                out.append(None)
                continue
            bs = {c.category_name: c.score for c in res.face_blendshapes[0]}
            out.append({"blink": round(min(bs.get("eyeBlinkLeft", 0), bs.get("eyeBlinkRight", 0)), 3),
                        "smile": round((bs.get("mouthSmileLeft", 0) + bs.get("mouthSmileRight", 0)) / 2, 3)})
        return out


# ---------------------------------------------------------------- ③ 박자
def _beat_model():
    if "beat" not in _cache:
        from beat_this.inference import File2Beats
        _cache["beat"] = File2Beats(checkpoint_path="final0", device=device(), dbn=False)
    return _cache["beat"]


def beats(path):
    """노래 파일 → 박자 시각(초) 배열"""
    with _lock:
        b, _down = _beat_model()(path)
    return np.asarray(b, dtype=float)


# ---------------------------------------------------------------- ④ 목소리 잡음
def _df_model():
    if "df" not in _cache:
        from df.enhance import init_df
        _cache["df"] = init_df()[:2]
    return _cache["df"]


def denoise(src, ss, length, out_wav):
    """동영상 소리 일부 → 잡음 줄인 wav"""
    import audio as _a
    from df.enhance import enhance, load_audio, save_audio
    tmp = out_wav + ".in.wav"
    subprocess.run([_a.ffmpeg_exe(), "-y", "-hide_banner", "-loglevel", "error", "-ss", f"{ss:.3f}", "-t", f"{length:.3f}", "-i", src,
                    "-vn", "-ac", "1", "-ar", "48000", tmp], capture_output=True, creationflags=NOWIN)
    with _lock:
        model, st = _df_model()
        x, _ = load_audio(tmp, sr=st.sr())
        y = enhance(model, st, x, atten_lim_db=18)       # 너무 깎지 않게 (아이 목소리 살림)
        save_audio(out_wav, y, st.sr())
    try:
        os.remove(tmp)
    except OSError:
        pass
    return out_wav


# ---------------------------------------------------------------- ⑤ 활동 이름 맞히기
def _siglip():
    if "sig" not in _cache:
        import torch
        from transformers import AutoModel, AutoProcessor
        path = _status()["scene_path"]
        dt = torch.float16 if device() == "cuda" else torch.float32
        try:
            model = AutoModel.from_pretrained(path, torch_dtype=dt).to(device()).eval()
        except RuntimeError:      # 그래픽 메모리가 모자라면 CPU로
            model = AutoModel.from_pretrained(path, torch_dtype=torch.float32).eval()
        _cache["sig"] = (model, AutoProcessor.from_pretrained(path), torch)
    return _cache["sig"]


def image_emb(paths, batch=8):
    import cv2
    from PIL import Image
    model, proc, torch = _siglip()
    out = []
    for i in range(0, len(paths), batch):
        ims = []
        for p in paths[i:i + batch]:
            im = cv2.imread(p)
            if im is None:
                try:
                    im = cv2.cvtColor(np.asarray(Image.open(p).convert("RGB")), cv2.COLOR_RGB2BGR)
                except Exception:
                    im = np.zeros((64, 64, 3), np.uint8)
            s = 512 / max(im.shape[:2])
            if s < 1:
                im = cv2.resize(im, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
            ims.append(Image.fromarray(cv2.cvtColor(im, cv2.COLOR_BGR2RGB)))
        with _lock, torch.no_grad():
            x = proc(images=ims, return_tensors="pt").to(model.device)
            x["pixel_values"] = x["pixel_values"].to(model.dtype)
            e = model.get_image_features(**x)
        e = torch.nn.functional.normalize(e.float(), dim=-1).cpu().numpy()
        out.append(e)
    return np.concatenate(out) if out else np.zeros((0, 1))


def text_emb(texts):
    model, proc, torch = _siglip()
    with _lock, torch.no_grad():
        x = proc(text=texts, padding="max_length", max_length=64, return_tensors="pt").to(model.device)
        e = model.get_text_features(**x)
    return torch.nn.functional.normalize(e.float(), dim=-1).cpu().numpy()


PROMPTS = ["{} 하는 어린이집 아이들", "어린이집 활동 사진: {}"]


def candidate_names():
    import groups
    import pics
    names = list(groups.ACTIVITY_PRESETS)
    for v in groups.SEASONAL.values():
        names += v
    for n, label, cat in pics.catalog():
        names += [x.strip() for x in label.replace("·", " ").split() if len(x.strip()) >= 2]
    seen, out = set(), []
    for n in names:
        if n not in seen:
            seen.add(n)
            out.append(n)
    return out


def name_groups(folder, groups_items, progress=None, topk=3):
    """{그룹 id: [사진 경로…]} → {그룹 id: [(이름, 점수)…]}  (사진 특징은 폴더에 저장해 두고 다시 씀)"""
    cache_p = os.path.join(core.work_dir(folder), "ai_scene.npz")
    have = {}
    if os.path.exists(cache_p):
        try:
            z = np.load(cache_p, allow_pickle=True)
            if str(z["model"]) == _status().get("scene_path", ""):
                have = dict(zip(list(z["paths"]), list(z["emb"])))
        except Exception:
            have = {}
    need = sorted({p for ps in groups_items.values() for p in ps[:16] if p not in have})
    for i in range(0, len(need), 16):
        e = image_emb(need[i:i + 16])
        have.update(zip(need[i:i + 16], e))
        if progress:
            progress(min(len(need), i + 16), len(need))
    if need:
        np.savez(cache_p, paths=np.array(list(have.keys()), dtype=object), emb=np.stack(list(have.values())), model=_status().get("scene_path", ""))
    names = candidate_names()
    T = np.mean([text_emb([t.format(n) for n in names]) for t in PROMPTS], axis=0)
    T /= np.linalg.norm(T, axis=1, keepdims=True)
    out = {}
    for gid, ps in groups_items.items():
        E = np.stack([have[p] for p in ps[:16] if p in have]) if ps else None
        if E is None or not len(E):
            continue
        sims = (E @ T.T)
        sc = sims.mean(0) + 0.5 * sims.max(0)          # 여러 장이 고르게 맞는 이름 + 확실히 맞는 한 장
        idx = np.argsort(-sc)[:topk]
        out[gid] = [(names[j], round(float(sc[j]), 3)) for j in idx]
    return out


# ---------------------------------------------------------------- 점검
def self_test():
    """설치된 것마다 실제로 한 번 돌려 보고 걸린 시간을 알려줌 (결과는 화면에서 복사 가능)"""
    rep = {"python": sys.version.split()[0], "gpu": gpu_info()}
    try:
        import render
        rep["encoder"] = render.encoder_name()
    except Exception as e:
        rep["encoder"] = f"오류: {e}"
    tests = []

    def run(name, fn):
        t = time.time()
        try:
            r = fn()
            tests.append({"name": name, "ok": True, "sec": round(time.time() - t, 2), "note": r or ""})
        except Exception as e:
            tests.append({"name": name, "ok": False, "sec": round(time.time() - t, 2), "note": str(e)[:200]})
    img = np.full((480, 640, 3), 200, np.uint8)
    if ok("faces"):
        run("눈·웃음", lambda: str(face_expr(img, [(0.4, 0.3, 0.2, 0.3)])))
    if ok("beats"):
        def _b():
            import audio as _a
            p = os.path.join(AI_DIR, "_beat_test.wav")
            sr = 22050
            t = np.arange(sr * 6) / sr
            x = (np.sin(2 * np.pi * 220 * t) * (np.mod(t, 0.5) < 0.05)).astype(np.float32)
            import wave
            with wave.open(p, "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(sr)
                w.writeframes((x * 32000).astype(np.int16).tobytes())
            return f"박자 {len(beats(p))}개"
        run("박자", _b)
    if ok("scene"):
        run("활동 이름", lambda: f"특징 길이 {text_emb(['물놀이']).shape[1]}")
    rep["tests"] = tests
    return rep

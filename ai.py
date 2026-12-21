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
    ("caption", "자막 초안 쓰기 (카카오 Kanana-2 3B)", "활동·장면에 맞는 귀여운 자막을 3개씩 써줘요", 6.0),
    ("iqa", "사진 잘 나왔는지 점수 (pyiqa TOPIQ)", "잘 나온 한 장 고르기가 더 정확해져요", 0.3),
    ("speech", "동영상 말소리 → 자막 (Whisper)", "아이가 한 말을 자막 후보로 보여줘요", 1.6),
    ("cutout", "아이 오려서 스티커 (BiRefNet)", "활동 카드에 아이를 오린 스티커를 붙여요", 0.9),
    ("sr", "작은 사진 선명하게 (Real-ESRGAN)", "카톡으로 작아진 사진을 2배로 또렷하게", 0.1),
]
EXTRA_MODELS = {"caption": "kakaocorp/kanana-2-3b-instruct", "speech": "openai/whisper-large-v3-turbo",
                "cutout": "ZhengPeng7/BiRefNet"}
SR_URLS = ["https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.1/RealESRGAN_x2plus.pth",
           "https://github.com/xinntao/Real-ESRGAN/releases/download/v0.1.0/RealESRGAN_x4plus.pth"]
ALL_PARTS = [k for k, *_ in PARTS]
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


def ok(part, respect_off=True):
    """그 기능을 지금 쓸 수 있는지 (설치돼 있고 꺼두지 않았으면)"""
    st = _status()
    if respect_off and st.get("off", {}).get(part):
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
    if part in ("caption", "speech", "cutout"):
        return _has("transformers") and _has("torch") and os.path.isdir(st.get(part + "_path", "") or "-")
    if part == "iqa":
        return _has("pyiqa") and _has("torch")
    if part == "sr":
        return _has("spandrel") and _has("torch") and os.path.exists(st.get("sr_path", "") or "-")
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
        parts.append({"key": k, "name": name, "desc": desc, "gb": gb, "ok": ok(k), "installed": ok(k, False), "error": st.get("errors", {}).get(k),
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

    steps = [p for p in ALL_PARTS if p in parts and not ok(p, respect_off=False) and not st.get("off", {}).get(p)]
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
            elif part in ("caption", "speech", "cutout"):
                extra = {"caption": ["transformers>=4.57", "accelerate", "safetensors", "huggingface_hub"],
                         "speech": ["transformers>=4.49", "accelerate", "huggingface_hub"],
                         "cutout": ["transformers>=4.49", "timm", "kornia", "einops", "huggingface_hub"]}[part]
                _pip(extra, log)
                from huggingface_hub import snapshot_download
                log(f"  모델 받는 중: {EXTRA_MODELS[part]}")
                st[part + "_path"] = snapshot_download(EXTRA_MODELS[part], allow_patterns=["*.json", "*.safetensors", "*.model", "*.txt", "*.py", "*.tiktoken"])
                _save_status(st)
            elif part == "iqa":
                _pip(["pyiqa"], log)
                _iqa()                                  # 처음 한 번 모델 받기
            elif part == "sr":
                _pip(["spandrel"], log)
                dest = os.path.join(AI_DIR, "RealESRGAN_x2.pth")
                for u in SR_URLS:
                    try:
                        _download(u, dest, log)
                        st["sr_path"], st["sr_scale_src"] = dest, (4 if "x4" in u else 2)
                        break
                    except Exception as e:
                        log(f"  다른 곳에서 받아볼게요 ({e})")
                if not st.get("sr_path"):
                    raise RuntimeError("Real-ESRGAN 모델을 받지 못했어요")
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
            # 카메라를 보는지: 고개 돌림(코가 두 눈 가운데서 얼마나 벗어났나) + 눈동자 방향
            front = None
            try:
                L = res.face_landmarks[0]
                lx, rx, nx = L[33].x, L[263].x, L[1].x
                yaw = abs((nx - lx) / max(1e-3, rx - lx) - 0.5) * 2.4
                gaze = max(bs.get(k, 0) for k in ("eyeLookOutLeft", "eyeLookOutRight", "eyeLookInLeft", "eyeLookInRight", "eyeLookUpLeft", "eyeLookDownLeft"))
                front = round(max(0.0, 1 - min(1.0, yaw) * 0.7 - max(0.0, gaze - 0.35) * 0.8), 3)
            except Exception:
                pass
            out.append({"blink": round(min(bs.get("eyeBlinkLeft", 0), bs.get("eyeBlinkRight", 0)), 3),
                        "smile": round((bs.get("mouthSmileLeft", 0) + bs.get("mouthSmileRight", 0)) / 2, 3), "front": front})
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


# ---------------------------------------------------------------- ⑥ 자막 초안 (Kanana)
def _llm():
    if "llm" not in _cache:
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer
        path = _status()["caption_path"]
        tok = AutoTokenizer.from_pretrained(path, trust_remote_code=True)
        kw = {"torch_dtype": torch.bfloat16 if device() == "cuda" else torch.float32}
        if device() == "cuda":
            kw["device_map"] = "auto"          # 그래픽 메모리가 모자라면 일부는 CPU로
        model = AutoModelForCausalLM.from_pretrained(path, trust_remote_code=True, **kw).eval()
        _cache["llm"] = (tok, model, torch)
    return _cache["llm"]


def captions(activity, tags=(), kids=0, smile=False, n=3):
    """활동 이름·AI가 본 장면 → 귀여운 자막 n개 (사진 자체는 보내지 않음)"""
    tok, model, torch = _llm()
    info = [f"활동: {activity or '어린이집 활동'}"]
    if tags:
        info.append("사진 속 장면: " + ", ".join(tags[:3]))
    if kids:
        info.append(f"사진 속 아이 수: {kids}명" + (" (활짝 웃고 있음)" if smile else ""))
    msg = [{"role": "system", "content": "너는 어린이집 선생님이야. 학부모에게 보낼 반 영상의 사진 자막을 쓴다."},
           {"role": "user", "content": "\n".join(info) + f"\n\n위 사진에 어울리는 귀엽고 따뜻한 한국어 자막을 {n}개 써줘. "
            "각각 한 줄, 18자 이내, 아이 이름·이모지·번호 없이, 줄바꿈으로만 구분해."}]
    ids = tok.apply_chat_template(msg, add_generation_prompt=True, return_tensors="pt").to(model.device)
    with _lock, torch.no_grad():
        out = model.generate(ids, max_new_tokens=120, do_sample=True, temperature=0.8, top_p=0.9, pad_token_id=tok.eos_token_id)
    text = tok.decode(out[0][ids.shape[1]:], skip_special_tokens=True)
    lines = []
    for l in text.splitlines():
        l = l.strip().lstrip("-•*0123456789.) ").strip().strip('"').strip()
        if 2 <= len(l) <= 30 and l not in lines:
            lines.append(l)
    return lines[:n]


# ---------------------------------------------------------------- ⑦ 사진 점수 (pyiqa)
def _iqa():
    if "iqa" not in _cache:
        import pyiqa
        _cache["iqa"] = pyiqa.create_metric("topiq_nr", device=device())
    return _cache["iqa"]


def photo_quality(path):
    """0~1 (높을수록 잘 나온 사진)"""
    import cv2
    import torch
    img = core.load_image(path, 1024)
    x = torch.from_numpy(cv2.cvtColor(img, cv2.COLOR_BGR2RGB)).permute(2, 0, 1).float().div(255).unsqueeze(0)
    with _lock, torch.no_grad():
        v = float(_iqa()(x.to(device())).item())
    return round(max(0.0, min(1.0, v)), 3)


# ---------------------------------------------------------------- ⑧ 말소리 → 자막 (Whisper)
def _asr():
    if "asr" not in _cache:
        import torch
        from transformers import pipeline
        _cache["asr"] = pipeline("automatic-speech-recognition", model=_status()["speech_path"],
                                 torch_dtype=torch.float16 if device() == "cuda" else torch.float32, device=0 if device() == "cuda" else -1)
    return _cache["asr"]


def transcribe(src, ss, length):
    import audio as _a
    r = subprocess.run([_a.ffmpeg_exe(), "-hide_banner", "-loglevel", "error", "-ss", f"{ss:.3f}", "-t", f"{min(length, 30):.3f}", "-i", src,
                        "-vn", "-ac", "1", "-ar", "16000", "-f", "s16le", "-"], capture_output=True, creationflags=NOWIN)
    x = np.frombuffer(r.stdout, np.int16).astype(np.float32) / 32768
    if len(x) < 1600:
        return ""
    with _lock:
        out = _asr()({"raw": x, "sampling_rate": 16000}, generate_kwargs={"language": "korean", "task": "transcribe"})
    return (out.get("text") or "").strip()


# ---------------------------------------------------------------- ⑨ 아이 오리기 (BiRefNet)
def _bire():
    if "bire" not in _cache:
        import torch
        from transformers import AutoModelForImageSegmentation
        m = AutoModelForImageSegmentation.from_pretrained(_status()["cutout_path"], trust_remote_code=True)
        m = m.to(device()).eval()
        if device() == "cuda":
            m = m.half()
        _cache["bire"] = (m, torch)
    return _cache["bire"]


def cutout(img_bgr, box=None):
    """사진(또는 얼굴 주변) → 배경을 지운 RGBA (numpy, BGRA)"""
    import cv2
    m, torch = _bire()
    H, W = img_bgr.shape[:2]
    if box is not None:      # 얼굴 주변 상반신만
        x, y, w, h = box
        cx, cy = (x + w / 2) * W, (y + h / 2) * H
        s = max(w * W, h * H)
        x0, x1 = int(max(0, cx - s * 1.6)), int(min(W, cx + s * 1.6))
        y0, y1 = int(max(0, cy - s * 1.3)), int(min(H, cy + s * 2.6))
        img_bgr = img_bgr[y0:y1, x0:x1]
    rgb = cv2.cvtColor(cv2.resize(img_bgr, (1024, 1024)), cv2.COLOR_BGR2RGB).astype(np.float32) / 255
    rgb = (rgb - [0.485, 0.456, 0.406]) / [0.229, 0.224, 0.225]
    x = torch.from_numpy(rgb.transpose(2, 0, 1)).unsqueeze(0).to(device())
    x = x.half() if device() == "cuda" else x.float()
    with _lock, torch.no_grad():
        pred = m(x)[-1].sigmoid().float().cpu().numpy()[0, 0]
    a = cv2.resize((pred * 255).astype(np.uint8), (img_bgr.shape[1], img_bgr.shape[0]))
    return np.dstack([img_bgr, a])


# ---------------------------------------------------------------- ⑩ 작은 사진 선명하게 (Real-ESRGAN)
def _sr():
    if "sr" not in _cache:
        import torch
        from spandrel import ModelLoader
        st = _status()
        m = ModelLoader().load_from_file(st["sr_path"]).model.to(device()).eval()
        if device() == "cuda":
            m = m.half()
        _cache["sr"] = (m, torch, int(st.get("sr_scale_src", 2)))
    return _cache["sr"]


def upscale2(img_bgr, tile=384):
    """2배 키우기 (조각내서 처리 → 그래픽 메모리 적게). 원본과 살짝 섞어 얼굴이 달라 보이지 않게."""
    import cv2
    m, torch, sc = _sr()
    H, W = img_bgr.shape[:2]
    out = np.zeros((H * sc, W * sc, 3), np.float32)
    rgb = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2RGB).astype(np.float32) / 255
    pad = 16
    for y in range(0, H, tile):
        for x in range(0, W, tile):
            y0, x0, y1, x1 = max(0, y - pad), max(0, x - pad), min(H, y + tile + pad), min(W, x + tile + pad)
            t = torch.from_numpy(rgb[y0:y1, x0:x1].transpose(2, 0, 1)).unsqueeze(0).to(device())
            t = t.half() if device() == "cuda" else t
            with _lock, torch.no_grad():
                r = m(t).float().clamp(0, 1).cpu().numpy()[0].transpose(1, 2, 0)
            oy, ox = (y - y0) * sc, (x - x0) * sc
            hh, ww = min(tile, H - y) * sc, min(tile, W - x) * sc
            out[y * sc:y * sc + hh, x * sc:x * sc + ww] = r[oy:oy + hh, ox:ox + ww]
    res = cv2.cvtColor((out * 255).astype(np.uint8), cv2.COLOR_RGB2BGR)
    if sc != 2:
        res = cv2.resize(res, (W * 2, H * 2), interpolation=cv2.INTER_AREA)
    base = cv2.resize(img_bgr, (W * 2, H * 2), interpolation=cv2.INTER_LANCZOS4)
    return cv2.addWeighted(res, 0.75, base, 0.25, 0)


# ---------------------------------------------------------------- 영상 만들기 전 준비 (오린 스티커·선명한 사진)
def prepare(folder, data, pr, slides, progress=None, cancel=lambda: False):
    """만들 화면에 필요한 AI 결과물을 미리 만들어 폴더에 저장 (영상 만드는 작업자들은 파일만 읽음)"""
    import cv2
    import render
    st = pr.get("style", {})
    wd = core.work_dir(folder)
    jobs = []
    if ok("sr") and st.get("ai_sr", True):
        seen = set()
        for u in slides:
            for it in u.get("items", []):
                if it["kind"] == "photo" and it["uid"] not in seen and max(it.get("w") or 9999, it.get("h") or 9999) < 1400:
                    seen.add(it["uid"])
                    p = os.path.join(wd, "sr", it["uid"] + ".jpg")
                    if not os.path.exists(p):
                        jobs.append(("sr", it, p))
    if ok("cutout") and st.get("ai_cutout", True):
        for u in slides:
            c = render.cutout_candidate(data, u)
            if c:
                it, box = c
                p = os.path.join(wd, "cutout", it["uid"] + ".png")
                if not os.path.exists(p):
                    jobs.append(("cut", (it, box), p))
    for i, (kind, x, p) in enumerate(jobs):
        if cancel():
            raise InterruptedError
        try:
            os.makedirs(os.path.dirname(p), exist_ok=True)
            if kind == "sr":
                img = core.load_image(os.path.join(folder, x["path"]), None)
                cv2.imencode(".jpg", upscale2(img), [cv2.IMWRITE_JPEG_QUALITY, 94])[1].tofile(p)
            else:
                it, box = x
                img = core.load_image(os.path.join(folder, it["path"]), 1600)
                rgba = cutout(img, box)
                ys, xs = np.where(rgba[:, :, 3] > 40)
                if len(xs) > 400:
                    rgba = rgba[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
                    cv2.imencode(".png", rgba)[1].tofile(p)
        except Exception as e:
            print("AI 준비 실패:", kind, e)
        if progress:
            progress(i + 1, len(jobs))
    return len(jobs)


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
    if ok("caption"):
        run("자막 초안", lambda: " / ".join(captions("고구마 캐기", ["고구마", "흙놀이"], 3, True)))
    if ok("iqa"):
        def _q():
            p = os.path.join(AI_DIR, "_iqa_test.jpg")
            import cv2
            cv2.imwrite(p, (np.random.default_rng(0).random((480, 640, 3)) * 255).astype(np.uint8))
            return f"점수 {photo_quality(p)}"
        run("사진 점수", _q)
    if ok("cutout"):
        run("아이 오리기", lambda: f"크기 {cutout(img).shape}")
    if ok("sr"):
        run("선명하게", lambda: f"크기 {upscale2(img[:120, :160]).shape}")
    rep["tests"] = tests
    return rep

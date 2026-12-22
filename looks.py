"""화면 손보기: 색·돌리기·확대, 올려놓는 글자와 스티커, 화면이 넘어가는 모양. 그림 계산만 하고 저장은 하지 않는다."""
import json
import math
import threading
from functools import lru_cache

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import cards
import pics
from textkit import Stack, text_image, wrap

FADE = 0.7                  # 화면이 겹치는 시간 (render와 같은 값)
SPEEDS = (0.5, 0.75, 1.0, 1.5, 2.0)

# 색 고르기: b 밝기, c 또렷함, s 색 진하기, w 따뜻함, soft 뽀얗게 (-100~100)
TUNES = [("", "원래대로", {}), ("bright", "밝게", {"b": 26, "c": 4}), ("fresh", "화사하게", {"b": 14, "c": 10, "s": 26}), ("warm", "따뜻하게", {"b": 6, "s": 8, "w": 34}),
         ("cool", "시원하게", {"b": 6, "w": -30}), ("soft", "뽀얗게", {"b": 14, "c": -8, "soft": 60}), ("clear", "또렷하게", {"c": 30, "s": 12}),
         ("memory", "추억", {"b": 4, "c": -10, "s": -48, "w": 40}), ("mono", "흑백", {"c": 8, "s": -100})]
TUNE_KEYS = ("b", "c", "s", "w", "soft")
TRANS = [("fade", "부드럽게"), ("none", "바로"), ("slide", "옆으로"), ("up", "위로"), ("zoom", "커지며"), ("circle", "동그라미"), ("heart", "하트"), ("white", "반짝")]
TRANS_KEYS = [k for k, _ in TRANS]
TEXT_STYLES = [("line", "테두리"), ("pill", "이름표"), ("plain", "그림자")]
FONTS = [("Jua-Regular.ttf", "동글"), ("GowunDodum-Regular.ttf", "또박"), ("NanumPenScript-Regular.ttf", "손글씨"), ("GowunBatang-Bold.ttf", "명조")]
DECO = [("deco:" + k, v) for k, v in (("heart", "하트"), ("star", "별"), ("flower", "꽃"), ("sun", "해"), ("rainbow", "무지개"), ("balloons", "풍선"), ("cake", "케이크"), ("gift", "선물"), ("snowman", "눈사람"),
                                       ("flake", "눈송이"), ("tree", "트리"), ("mitten", "장갑"), ("leaf", "단풍잎"), ("leaf2", "낙엽"), ("acorn", "도토리"))]
COLORS = ["#ffffff", "#5a3f32", "#ec5a78", "#ff8a3d", "#ffc93c", "#58b368", "#3f8fd8", "#8a63d2"]


def options():
    """화면(편집)에서 쓰는 고를 거리"""
    return {"tunes": TUNES, "trans": TRANS, "styles": TEXT_STYLES, "fonts": FONTS, "colors": COLORS, "speeds": SPEEDS, "deco": DECO}


def _num(v, lo, hi, d=0.0):
    try:
        v = float(v)
    except (TypeError, ValueError):
        return d
    return d if v != v else min(hi, max(lo, v))


# ---------------------------------------------------------------- 값 확인 (화면에서 온 값을 저장하기 전에)
def clean_tune(v):
    if not isinstance(v, dict):
        return None
    out = {k: int(_num(v.get(k), -100 if k != "soft" else 0, 100)) for k in TUNE_KEYS}
    out = {k: x for k, x in out.items() if x}
    if out and v.get("fx") in [t[0] for t in TUNES]:
        out["fx"] = v["fx"]
    return out or None


def clean_marks(v):
    """올려놓은 글자·스티커 목록 (한 화면에 20개까지)"""
    out = []
    for o in (v or [])[:20]:
        if not isinstance(o, dict):
            continue
        r = {"x": round(_num(o.get("x"), 0, 1, 0.5), 4), "y": round(_num(o.get("y"), 0, 1, 0.5), 4), "s": round(_num(o.get("s"), 0.3, 4, 1.0), 3), "r": round(_num(o.get("r"), -180, 180), 1)}
        if o.get("pic"):
            if o["pic"] not in pics._BY and o["pic"] not in [k for k, _ in DECO]:
                continue
            r["pic"] = o["pic"]
        else:
            t = str(o.get("text") or "").strip()[:120]
            if not t:
                continue
            c = str(o.get("c") or COLORS[0])
            r.update(text=t, c=c if len(c) == 7 and c[0] == "#" and all(x in "0123456789abcdefABCDEF" for x in c[1:]) else COLORS[0],
                     st=o.get("st") if o.get("st") in [k for k, _ in TEXT_STYLES] else "line", f=o.get("f") if o.get("f") in [k for k, _ in FONTS] else FONTS[0][0])
        out.append(r)
    return out or None


def clean(k, v):
    """사진·화면 설정 하나를 바른 값으로. 기본값이면 None(지움)"""
    if k == "tune":
        return clean_tune(v)
    if k == "marks":
        return clean_marks(v)
    if k == "rot":
        return int(_num(v, -8, 8)) % 4 or None
    if k == "flip":
        return True if v else None
    if k == "zoom":
        z = round(_num(v, 1, 4, 1), 2)
        return z if z > 1.01 else None
    if k == "focus":
        return [round(_num(x, 0, 1, 0.5), 4) for x in v[:2]] if isinstance(v, (list, tuple)) and len(v) >= 2 else None
    if k == "in":
        return None if v is None else round(_num(v, 0, 36000), 2)
    if k == "vol":
        x = int(_num(v, 0, 200, 100))
        return None if x == 100 else x
    if k == "spd":
        x = min(SPEEDS, key=lambda s: abs(s - _num(v, 0.25, 4, 1)))
        return None if x == 1.0 else x
    if k == "mv":
        return v if v in ("in", "out", "none") else None
    if k == "tr":
        return v if v in TRANS_KEYS else None
    if k == "sound":                    # 예전 '소리 끔' 표시를 지울 때만
        return None
    if k == "lay":
        return int(_num(v, 0, 99)) or None
    raise RuntimeError("모르는 설정이에요: " + str(k)[:20])


# ---------------------------------------------------------------- 돌리기·뒤집기·확대
def has_turn(c):
    return bool(c and (c.get("rot") or c.get("flip") or (c.get("zoom") or 1) > 1.01))


def _fwd(c, x, y):
    """원래 사진 자리 → 뒤집고 돌린 뒤의 자리 (0~1)"""
    if c.get("flip"):
        x = 1 - x
    for _ in range(int(c.get("rot") or 0) % 4):
        x, y = 1 - y, x
    return x, y


def window(c, center=None):
    """확대했을 때 보이는 창 (x0, y0, w, h) — 돌린 뒤 좌표"""
    z = max(1.0, float(c.get("zoom") or 1))
    f = c.get("focus")
    cx, cy = _fwd(c, *f) if isinstance(f, (list, tuple)) and len(f) == 2 else (center or (0.5, 0.5))
    w = 1 / z
    return min(max(cx - w / 2, 0), 1 - w), min(max(cy - w / 2, 0), 1 - w), w, w


def dims(it, c):
    w, h = it.get("w") or 4, it.get("h") or 3
    return (h, w) if int((c or {}).get("rot") or 0) % 2 else (w, h)


def turn(img, c, center=None):
    if not has_turn(c):
        return img
    if c.get("flip"):
        img = cv2.flip(img, 1)
    r = int(c.get("rot") or 0) % 4
    if r:
        img = cv2.rotate(img, {1: cv2.ROTATE_90_CLOCKWISE, 2: cv2.ROTATE_180, 3: cv2.ROTATE_90_COUNTERCLOCKWISE}[r])
    x, y, w, h = window(c, center)
    if w < 0.99:
        ih, iw = img.shape[:2]
        x0, y0 = int(x * iw), int(y * ih)
        img = img[y0:max(y0 + 2, int((y + h) * ih)), x0:max(x0 + 2, int((x + w) * iw))]
    return np.ascontiguousarray(img)


def turn_box(b, c, center=None):
    """얼굴 상자 (x, y, w, h)를 돌리고 확대한 사진 위의 자리로. 창 밖이면 None"""
    (ax, ay), (bx, by) = _fwd(c, b[0], b[1]), _fwd(c, b[0] + b[2], b[1] + b[3])
    x0, x1, y0, y1 = min(ax, bx), max(ax, bx), min(ay, by), max(ay, by)
    wx, wy, ww, wh = window(c, center)
    if not (wx <= (x0 + x1) / 2 <= wx + ww and wy <= (y0 + y1) / 2 <= wy + wh):
        return None
    return [(x0 - wx) / ww, (y0 - wy) / wh, (x1 - x0) / ww, (y1 - y0) / wh]


def turn_point(p, c):
    x, y = _fwd(c, *p)
    wx, wy, ww, wh = window(c)
    return [min(1.0, max(0.0, (x - wx) / ww)), min(1.0, max(0.0, (y - wy) / wh))]


def video_filter(c):
    """동영상도 같은 방법으로 (ffmpeg 필터)"""
    vf = []
    sp = float((c or {}).get("spd") or 1)
    if sp != 1:
        vf.append(f"setpts=(PTS-STARTPTS)/{sp:g}")
    if has_turn(c):
        if c.get("flip"):
            vf.append("hflip")
        vf += ["transpose=1"] * (int(c.get("rot") or 0) % 4)
        x, y, w, h = window(c)
        if w < 0.99:
            vf.append(f"crop=iw*{w:.4f}:ih*{h:.4f}:iw*{x:.4f}:ih*{y:.4f}")
    return vf


# ---------------------------------------------------------------- 색
@lru_cache(64)
def _luts(b, c, w):
    x = np.arange(256, dtype=np.float32) / 255
    x = x ** (2.0 ** (-b / 100 * 1.15))
    x = np.clip((x - 0.5) * (1 + c / 100 * 0.75) + 0.5, 0, 1)
    out = np.zeros((256, 1, 3), np.uint8)
    for ch, k in ((0, 1 - w * 0.0022), (1, 1 + w * 0.0002), (2, 1 + w * 0.0014)):
        out[:, 0, ch] = np.clip(x * k * 255, 0, 255).astype(np.uint8)
    return out


def tune(img, t):
    if not t:
        return img
    b, c, w, s, soft = (int(t.get(k) or 0) for k in ("b", "c", "w", "s", "soft"))
    if b or c or w:
        img = cv2.LUT(img, _luts(b, c, w))
    if s:
        g = cv2.cvtColor(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), cv2.COLOR_GRAY2BGR)
        k = 1 + s / 100 * (0.9 if s > 0 else 1.0)
        img = cv2.addWeighted(img, k, g, 1 - k, 0)
    if soft:
        h, wd = img.shape[:2]
        q = cv2.resize(img, (max(2, wd // 4), max(2, h // 4)), interpolation=cv2.INTER_AREA)
        q = cv2.resize(cv2.GaussianBlur(q, (0, 0), max(1.0, min(h, wd) / 4 * 0.022)), (wd, h), interpolation=cv2.INTER_LINEAR)
        a = soft / 100 * 0.5
        img = cv2.addWeighted(img, 1 - a, q, a, 9 * soft / 100)
    return img


# ---------------------------------------------------------------- 글자·스티커 한 장
def _rgb(c):
    return tuple(int(c[i:i + 2], 16) for i in (1, 3, 5))


_mark_lock = threading.Lock()


@lru_cache(160)
def _mark(js, W, H):
    o = json.loads(js)
    m = min(W, H)
    if o.get("pic"):
        px = max(12, int(m * 0.22 * o["s"]))
        im = cards.sticker(o["pic"][5:], px) if o["pic"].startswith("deco:") else pics.sticker(o["pic"], px)
        if im is None:
            return None
    else:
        size = max(8, int(m * 0.082 * o["s"]))
        st = Stack(o.get("f") or FONTS[0][0], int(size * (1.3 if "Pen" in (o.get("f") or "") else 1)))
        lines = []
        for ln in o["text"].split("\n"):
            lines += wrap(ln, st, W * 0.94) if ln.strip() else [""]
        col, lum = _rgb(o["c"]), sum(a * b for a, b in zip(_rgb(o["c"]), (0.3, 0.59, 0.11)))
        k = o.get("st") or "line"
        if k == "pill":
            ink = (90, 63, 50, 255) if lum > 170 else (255, 255, 255, 255)
            t, _ = text_image([(x, st, ink) for x in lines], line_gap=0.18, pad=0)
            px, py, sh = int(size * 0.6), int(size * 0.3), max(2, int(size * 0.14))
            im = Image.new("RGBA", (t.width + px * 2 + sh * 2, t.height + py * 2 + sh * 2), (0, 0, 0, 0))
            box = [sh, sh, im.width - sh - 1, im.height - sh - 1]
            rad = int(min(box[3] - box[1], size * 1.7) / 2)
            s = Image.new("RGBA", im.size, (60, 40, 20, 0))
            ImageDraw.Draw(s).rounded_rectangle([box[0], box[1] + sh // 2, box[2], box[3] + sh // 2], radius=rad, fill=(60, 40, 20, 80))
            im = Image.alpha_composite(im, s.filter(ImageFilter.GaussianBlur(sh * 0.6)))
            ImageDraw.Draw(im).rounded_rectangle(box, radius=rad, fill=col + (255,))
            im.alpha_composite(t, (sh + px, sh + py))
        elif k == "plain":
            im, _ = text_image([(x, st, col + (255,)) for x in lines], line_gap=0.18, pad=int(size * 0.3), shadow=(0, max(1, size // 22), max(2, size // 9), (0, 0, 0, 170)))
        else:
            edge = (255, 255, 255, 255) if lum < 185 else (90, 63, 50, 255)
            im, _ = text_image([(x, st, col + (255,)) for x in lines], line_gap=0.18, pad=int(size * 0.3), stroke=max(2, int(size * 0.1)), stroke_fill=edge,
                               shadow=(0, max(1, size // 20), max(2, size // 12), (40, 25, 15, 90)))
    if o.get("r"):
        im = im.rotate(-o["r"], expand=True, resample=Image.BICUBIC)
    return im


def mark_image(o, W, H):
    """올려놓을 그림 (RGBA). 글자가 하나도 안 그려지면 None"""
    d = clean_marks([o])
    if not d:
        return None
    d = d[0]
    d.pop("x"), d.pop("y")
    with _mark_lock:
        im = _mark(json.dumps(d, ensure_ascii=False, sort_keys=True), int(W), int(H))
    return im if im is not None and im.width > 1 and im.height > 1 else None


# ---------------------------------------------------------------- 화면이 넘어가는 모양 (p: 0 → 1)
@lru_cache(4)
def _heart(n):
    t = np.linspace(0, 2 * math.pi, n, endpoint=False)
    x, y = 16 * np.sin(t) ** 3, -(13 * np.cos(t) - 5 * np.cos(2 * t) - 2 * np.cos(3 * t) - np.cos(4 * t))
    return np.stack([x, y], 1) / 16.0


def _reveal(a, b, mask):
    n = mask.shape
    inside = cv2.merge([mask, mask, mask])
    if n[0] * n[1] == 0:
        return b
    return cv2.add(cv2.multiply(a, cv2.bitwise_not(inside), scale=1 / 255), cv2.multiply(b, inside, scale=1 / 255))


def blend(kind, a, b, p):
    """앞 화면 a → 다음 화면 b"""
    p = min(1.0, max(0.0, p))
    e = p * p * (3 - 2 * p)
    H, W = a.shape[:2]
    if kind == "none":
        return a
    if kind == "slide":
        x = int(W * e)
        return a if x <= 0 else b if x >= W else np.concatenate([a[:, x:], b[:, :x]], axis=1)
    if kind == "up":
        y = int(H * e)
        return a if y <= 0 else b if y >= H else np.concatenate([a[y:], b[:y]], axis=0)
    if kind == "zoom":
        z = 1 + 0.35 * e
        M = np.float32([[z, 0, W / 2 * (1 - z)], [0, z, H / 2 * (1 - z)]])
        return cv2.addWeighted(cv2.warpAffine(a, M, (W, H), flags=cv2.INTER_LINEAR), 1 - e, b, e, 0)
    if kind in ("circle", "heart"):
        m = np.zeros((H, W), np.uint8)
        if e >= 0.999:
            return b
        if kind == "circle":
            cv2.circle(m, (W // 2, H // 2), int(math.hypot(W, H) / 2 * e), 255, -1, cv2.LINE_AA)
        else:
            pts = _heart(90) * (math.hypot(W, H) * 1.25 * e ** 1.3) + np.array([W / 2, H / 2])
            cv2.fillPoly(m, [np.round(pts).astype(np.int32)], 255, cv2.LINE_AA)
        return _reveal(a, b, m)
    if kind == "white":
        k = 1 - abs(2 * p - 1)
        return cv2.convertScaleAbs(a if p < 0.5 else b, alpha=1 - k, beta=255 * k)
    return cv2.addWeighted(a, 1 - e, b, e, 0)

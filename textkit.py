"""한글 글꼴 처리: 글자별 대체 글꼴, 줄바꿈, 그림자/외곽선 텍스트 레이어."""
import os, glob, sys
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter

APP_DIR = os.path.dirname(os.path.abspath(__file__))
FONT_DIR = os.path.join(APP_DIR, "fonts")

BUNDLED = {
    "Jua-Regular.ttf": "주아 (둥글고 귀여운)",
    "GowunDodum-Regular.ttf": "고운돋움 (부드러운)",
    "NanumPenScript-Regular.ttf": "나눔손글씨 펜",
    "GowunBatang-Bold.ttf": "고운바탕 (명조)",
}
SYSTEM_BOLD = ["C:/Windows/Fonts/malgunbd.ttf", "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"]
SYSTEM_REG = ["C:/Windows/Fonts/malgun.ttf", "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"]
FALLBACK = ["GowunDodum-Regular.ttf"] + SYSTEM_REG

_cmap_cache, _font_cache = {}, {}


def resolve(name):
    """'Jua-Regular.ttf' / 절대경로 / 'system-bold' → 실제 경로."""
    if not name:
        return None
    if name == "system-bold":
        return next((p for p in SYSTEM_BOLD if os.path.exists(p)), resolve("GowunDodum-Regular.ttf"))
    if name == "system":
        return next((p for p in SYSTEM_REG if os.path.exists(p)), resolve("GowunDodum-Regular.ttf"))
    p = os.path.join(FONT_DIR, name)
    if os.path.exists(p):
        return p
    return name if os.path.exists(name) else None


def _ttc_index(path):
    return 1 if path.lower().endswith(".ttc") and "CJK" in path else 0


def cmap(path):
    if path not in _cmap_cache:
        try:
            from fontTools.ttLib import TTFont
            t = TTFont(path, lazy=True, fontNumber=_ttc_index(path)) if path.lower().endswith(".ttc") else TTFont(path, lazy=True)
            _cmap_cache[path] = set(t.getBestCmap().keys())
        except Exception:
            _cmap_cache[path] = None  # 알 수 없음 → 전부 지원한다고 가정
    return _cmap_cache[path]


def font(path, size):
    k = (path, int(size))
    if k not in _font_cache:
        _font_cache[k] = ImageFont.truetype(path, int(size), index=_ttc_index(path))
    return _font_cache[k]


def korean_fonts():
    """설치된 한글 글꼴 목록 [(경로, 이름)] — 번들 + 시스템."""
    out = [(n, label) for n, label in BUNDLED.items() if os.path.exists(os.path.join(FONT_DIR, n))]
    out.insert(0, ("system-bold", "맑은 고딕 굵게 (윈도우 기본)"))
    out.insert(1, ("system", "맑은 고딕 (윈도우 기본)"))
    dirs = []
    if sys.platform == "win32":
        dirs = ["C:/Windows/Fonts", os.path.join(os.environ.get("LOCALAPPDATA", ""), "Microsoft/Windows/Fonts")]
    seen = set()
    try:
        from fontTools.ttLib import TTFont
    except Exception:
        return out
    for d in dirs:
        for p in sorted(glob.glob(os.path.join(d, "*.tt[fc]")) + glob.glob(os.path.join(d, "*.otf"))):
            base = os.path.basename(p).lower()
            if base.startswith(("malgun",)) or base in seen:
                continue
            try:
                t = TTFont(p, lazy=True, fontNumber=0) if p.lower().endswith(".ttc") else TTFont(p, lazy=True)
                cm = t.getBestCmap() or {}
                if 0xAC00 not in cm or sum(1 for c in (0xB2E4, 0xD55C, 0xC9C0) if c in cm) < 3:
                    continue
                nm = t["name"]
                name = (nm.getName(4, 3, 1, 0x412) or nm.getName(4, 3, 1, 0x409) or nm.getName(4, 1, 0, 0))
                name = str(name) if name else os.path.basename(p)
                out.append((p, name))
                seen.add(base)
            except Exception:
                continue
    return out


class Stack:
    """주 글꼴 + 대체 글꼴. 주 글꼴에 없는 글자는 대체 글꼴로, 어디에도 없는 글자(이모지 등)는 생략."""
    def __init__(self, primary, size):
        paths = [resolve(primary)] + [resolve(f) for f in FALLBACK]
        self.paths = [p for i, p in enumerate(paths) if p and p not in paths[:i]]
        self.size = size
        self.fonts = [font(p, size) for p in self.paths]
        asc, desc = self.fonts[0].getmetrics()
        self.ascent, self.descent = asc, desc

    def runs(self, text):
        out = []
        for ch in text:
            fi = None
            if ch in " \t":
                fi = 0
            else:
                for i, p in enumerate(self.paths):
                    cm = cmap(p)
                    if cm is None or ord(ch) in cm:
                        fi = i
                        break
            if fi is None:
                continue
            if out and out[-1][0] == fi:
                out[-1][1] += ch
            else:
                out.append([fi, ch])
        return [(self.fonts[i], s) for i, s in out]

    def width(self, text, spacing=0):
        return sum(f.getlength(s) for f, s in self.runs(text)) + spacing * max(0, len(text) - 1)

    def draw(self, d, x, baseline, text, fill, stroke=0, stroke_fill=None, spacing=0):
        for f, s in self.runs(text):
            if spacing:
                for ch in s:
                    d.text((x, baseline), ch, font=f, fill=fill, anchor="ls",
                           stroke_width=stroke, stroke_fill=stroke_fill)
                    x += f.getlength(ch) + spacing
            else:
                d.text((x, baseline), s, font=f, fill=fill, anchor="ls",
                       stroke_width=stroke, stroke_fill=stroke_fill)
                x += f.getlength(s)


def wrap(text, stack, max_w, spacing=0):
    lines = []
    for para in text.split("\n"):
        if not para.strip():
            lines.append("")
            continue
        cur = ""
        for word in para.split(" "):
            cand = (cur + " " + word) if cur else word
            if stack.width(cand, spacing) <= max_w:
                cur = cand
                continue
            if cur:
                lines.append(cur)
            cur = word
            while stack.width(cur, spacing) > max_w and len(cur) > 1:  # 한 단어가 너무 길면 글자 단위
                k = len(cur)
                while k > 1 and stack.width(cur[:k], spacing) > max_w:
                    k -= 1
                lines.append(cur[:k])
                cur = cur[k:]
        lines.append(cur)
    return lines


class Layer:
    """RGBA 그림 한 장을 프레임 위에 투명도/이동과 함께 합성."""
    def __init__(self, rgba, x=0, y=0):
        a = np.asarray(rgba.convert("RGBA") if isinstance(rgba, Image.Image) else rgba)
        self.h, self.w = a.shape[:2]
        self.x, self.y = int(x), int(y)
        self.bgr = cv2.cvtColor(np.ascontiguousarray(a[:, :, :3]), cv2.COLOR_RGB2BGR).astype(np.float32)
        self.a = a[:, :, 3:4].astype(np.float32) / 255.0

    def draw(self, frame, opacity=1.0, dx=0, dy=0):
        if opacity <= 0.003:
            return frame
        H, W = frame.shape[:2]
        x0, y0 = self.x + int(dx), self.y + int(dy)
        sx0, sy0 = max(0, -x0), max(0, -y0)
        fx0, fy0 = max(0, x0), max(0, y0)
        fx1, fy1 = min(W, x0 + self.w), min(H, y0 + self.h)
        if fx1 <= fx0 or fy1 <= fy0:
            return frame
        sx1, sy1 = sx0 + (fx1 - fx0), sy0 + (fy1 - fy0)
        a = self.a[sy0:sy1, sx0:sx1] * opacity
        reg = frame[fy0:fy1, fx0:fx1].astype(np.float32)
        frame[fy0:fy1, fx0:fx1] = (reg + (self.bgr[sy0:sy1, sx0:sx1] - reg) * a).astype(np.uint8)
        return frame


def text_image(lines, align="center", line_gap=0.42, shadow=None, stroke=0, stroke_fill=None,
               pad=None, spacing=0):
    """lines: [(text, Stack, (r,g,b,a))] → (RGBA 이미지, 왼쪽 여백). 그림자: (dx,dy,blur,(r,g,b,a))"""
    widths = [st.width(t, spacing) if t else 0 for t, st, _ in lines]
    heights = [st.ascent + st.descent for _, st, _ in lines]
    gaps = [st.size * line_gap for _, st, _ in lines]
    tw = int(max(widths + [1]))
    th = int(sum(h if t else h * 0.55 for (t, _, _), h in zip(lines, heights)) + sum(gaps[:-1]))
    pad = int(pad if pad is not None else max(st.size for _, st, _ in lines) * 0.6)
    W, H = tw + pad * 2, th + pad * 2
    txt = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(txt)
    y = pad
    for (t, st, col), w, h, g in zip(lines, widths, heights, gaps):
        if not t:
            y += h * 0.55 + g
            continue
        x = pad + (0 if align == "left" else (tw - w) / 2 if align == "center" else tw - w)
        st.draw(d, x, y + st.ascent, t, col, stroke, stroke_fill, spacing)
        y += h + g
    if shadow:
        dx, dy, blur, sc = shadow
        a = np.asarray(txt)[:, :, 3]
        sh = Image.new("RGBA", (W, H), sc[:3] + (0,))
        sh.putalpha(Image.fromarray((a.astype(np.float32) * sc[3] / 255).astype(np.uint8)))
        sh = sh.filter(ImageFilter.GaussianBlur(blur))
        base = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        base.alpha_composite(sh, (int(dx), int(dy)))
        base.alpha_composite(txt)
        txt = base
    return txt, pad

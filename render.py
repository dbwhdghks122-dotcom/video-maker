"""아이별 영상 렌더러 — 테마, 화면비, 박자 맞춤, 콜라주, 동영상 클립, 자막 애니메이션."""
import os, re, math, random, datetime, subprocess, zlib
import cards as kcards
import pics as actpics
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFilter

import core, audio, looks
from textkit import Stack, Layer, text_image, wrap

FPS = 30
FADE = looks.FADE
INTRO = 4.6
ASPECTS = {"16:9": (1920, 1080), "9:16": (1080, 1920), "1:1": (1080, 1080), "4:3": (1440, 1080), "3:4": (1080, 1440)}
QUALITY = {"high": (1.0, 20), "kakao": (2 / 3, 23)}
NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)

THEMES = {
    "story": dict(label="카드+사진", desc="활동마다 꾸민 카드 한 장 → 사진은 자르지 않고 어울리는 색 배경, 귀여운 자막",
                  title_font="Jua-Regular.ttf", body_font="Jua-Regular.ttf", fscale=1.0,
                  bg="harmony", paper=(255, 248, 240), ink=(88, 64, 50), accent=(236, 90, 120),
                  full=False, frame="round", caption="cute", chapter="panel", chip="accent",
                  grade="none", ending_overlay=((255, 248, 240), 0.86), title_portrait="circle", cards=True, story=True),
    "kids": dict(label="알록달록 카드", desc="활동 이름 구름 배너, 계절 장식, 말풍선 (꾸미기 카드 자동)",
                 title_font="Jua-Regular.ttf", body_font="Jua-Regular.ttf", fscale=1.0,
                 bg="paper", paper=(255, 246, 236), ink=(88, 64, 50), accent=(236, 90, 120),
                 full=False, frame="round", caption="bubble", chapter="panel", chip="accent",
                 grade="none", ending_overlay=((255, 246, 236), 0.86), title_portrait="circle", cards=True),
    "warm": dict(label="포근한", desc="크림색 종이 위 둥근 사진, 말풍선 자막",
                 title_font="Jua-Regular.ttf", body_font="GowunDodum-Regular.ttf", fscale=1.0,
                 bg="paper", paper=(250, 244, 234), ink=(84, 64, 52), accent=(234, 124, 88),
                 full=True, frame="round", caption="bubble", chapter="panel", chip="accent",
                 grade="warm", ending_overlay=((250, 244, 234), 0.86), title_portrait="circle"),
    "clean": dict(label="깔끔한", desc="사진이 꽉 차는 기본형, 흰 글씨",
                  title_font="system-bold", body_font="system-bold", fscale=1.0,
                  bg="blur", paper=(20, 20, 22), ink=(255, 255, 255), accent=(255, 205, 96),
                  full=True, frame="float", caption="shadow", chapter="shadow", chip="white",
                  grade="none", ending_overlay=((12, 12, 14), 0.58), title_portrait="circle"),
    "diary": dict(label="그림일기", desc="공책 위 폴라로이드, 손글씨 자막",
                  title_font="NanumPenScript-Regular.ttf", body_font="NanumPenScript-Regular.ttf", fscale=1.35,
                  bg="notebook", paper=(252, 250, 244), ink=(52, 56, 70), accent=(226, 92, 92),
                  full=False, frame="polaroid", caption="pen", chapter="marker", chip="tape",
                  grade="soft", ending_overlay=((252, 250, 244), 0.88), title_portrait="polaroid"),
    "film": dict(label="영화처럼", desc="위아래 검은 띠, 명조 자막, 필름 색감",
                 title_font="GowunBatang-Bold.ttf", body_font="GowunBatang-Bold.ttf", fscale=1.0,
                 bg="black", paper=(10, 10, 10), ink=(242, 236, 226), accent=(222, 194, 146),
                 full=True, frame="letterbox", caption="subtitle", chapter="film", chip="none",
                 grade="film", ending_overlay=((8, 8, 8), 0.64), title_portrait="circle"),
}


def ease(x):
    x = min(1.0, max(0.0, x))
    return 1 - (1 - x) ** 3


def clamp01(x):
    return min(1.0, max(0.0, x))


def bgr(c):
    return (c[2], c[1], c[0])


# ---------------------------------------------------------------- 색 보정
def build_lut(img, enhance, grade):
    x = np.arange(256, dtype=np.float32)
    chans = []
    small = cv2.resize(img, (160, max(1, int(160 * img.shape[0] / img.shape[1]))), interpolation=cv2.INTER_AREA)
    for c in range(3):
        y = x.copy()
        if enhance:
            lo, hi = np.percentile(small[:, :, c], [0.7, 99.6])
            lo, hi = min(lo, 40), max(hi, 190)
            s = min(1.25, 255.0 / max(1.0, hi - lo))
            y = (y - lo) * s
            y = 0.65 * y + 0.35 * x  # 너무 세지 않게
        chans.append(y)
    b, g, r = chans
    if grade == "warm":
        r, b = r * 1.035 + 3, b * 0.955
    elif grade == "soft":
        b, g, r = [12 + v * 0.94 for v in (b, g, r)]
    elif grade == "film":
        def curve(v):
            v = np.clip(v, 0, 255) / 255.0
            return (v + 0.12 * np.sin((v - 0.5) * 2 * np.pi) * -0.5 + 0.03) * 255 * 0.97 + 6
        r, g, b = curve(r) * 1.02, curve(g), curve(b) * 0.95
    lut = np.stack([np.clip(v, 0, 255) for v in (b, g, r)], axis=1).astype(np.uint8)
    return lut.reshape(1, 256, 3)


def apply_grade(img, lut, grade):
    out = cv2.LUT(img, lut)
    if grade in ("film", "soft"):
        g = cv2.cvtColor(cv2.cvtColor(out, cv2.COLOR_BGR2GRAY), cv2.COLOR_GRAY2BGR)
        out = cv2.addWeighted(out, 0.8 if grade == "film" else 0.9, g, 0.2 if grade == "film" else 0.1, 0)
    return out


# ---------------------------------------------------------------- 렌더 문맥
class Ctx:
    def __init__(self, style, scale=1.0, aspect=None):
        self.style = style
        self.th = dict(THEMES.get(style.get("theme"), THEMES["warm"]))
        bw, bh = ASPECTS.get(aspect or style.get("aspect"), ASPECTS["16:9"])
        self.W, self.H = int(round(bw * scale / 2) * 2), int(round(bh * scale / 2) * 2)
        self.U = min(self.W, self.H) / 1080.0
        self.landscape = self.W > self.H * 1.1
        self.portrait = self.H > self.W * 1.1
        self.motion = bool(style.get("motion", False))   # 기본: 화면이 멈춰 있음 (확대/이동 없음)
        self.zdir = None                                 # 화면마다 정한 움직임: True 커지기 / False 작아지기
        self.tf = style.get("title_font") or self.th["title_font"]
        self.bf = style.get("body_font") or self.th["body_font"]
        self._bg = {}
        self.grain = None               # 필름 입자 (필요할 때 한 번 만듦)
        self.rng = random.Random(7)

    def Z(self, z):
        """움직임이 없으면 합성 그림을 화면 크기 그대로 (다시 늘리지 않아서 선명)."""
        return z if self.motion else 1.0

    def S(self, px):
        return max(1, int(px * self.U))

    def tstack(self, px):
        return Stack(self.tf, self.S(px * (self.th["fscale"] if self.tf == self.th["title_font"] else 1.0)))

    def bstack(self, px):
        return Stack(self.bf, self.S(px * (self.th["fscale"] if self.bf == self.th["body_font"] else 1.0)))

    def ink(self, a=255):
        return tuple(self.th["ink"]) + (a,)

    # -- 배경
    def paper_bg(self, w, h, lines=False):
        key = ("paper", w, h, lines)
        if key in self._bg:
            return self._bg[key]
        base = np.zeros((h, w, 3), np.float32)
        base[:] = bgr(self.th["paper"])
        rs = np.random.RandomState(3)
        low = cv2.resize(rs.randn(4, 6).astype(np.float32), (w, h), interpolation=cv2.INTER_CUBIC)
        base += (low * 2.5)[:, :, None]  # 아주 은은한 얼룩만 (잔노이즈는 압축 때 지저분해짐)
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        v = ((xx / w - 0.5) ** 2 + (yy / h - 0.5) ** 2)
        base *= (1 - 0.14 * v)[:, :, None]
        img = np.clip(base, 0, 255).astype(np.uint8)
        if lines:
            step = int(62 * self.U)
            col = (232, 214, 196)
            for y in range(int(130 * self.U), h, step):
                cv2.line(img, (0, y), (w, y), col, max(1, int(2 * self.U)), cv2.LINE_AA)
            mx = int((150 if self.landscape else 90) * self.U)
            cv2.line(img, (mx, 0), (mx, h), (170, 170, 236), max(1, int(2 * self.U)), cv2.LINE_AA)
        self._bg[key] = img
        return img

    def blur_bg(self, img, w, h, dim=0.5):
        small = cover(img, max(8, w // 5), max(8, h // 5))
        small = cv2.GaussianBlur(small, (0, 0), 7)
        big = cv2.resize(small, (w, h), interpolation=cv2.INTER_LINEAR)
        return cv2.convertScaleAbs(big, alpha=dim)

    def theme_bg(self, w, h, photo=None):
        b = self.th["bg"]
        if b == "paper":
            return self.paper_bg(w, h).copy()
        if b == "notebook":
            return self.paper_bg(w, h, lines=True).copy()
        if b == "black":
            return self.blur_bg(photo, w, h, 0.22) if photo is not None else np.full((h, w, 3), 10, np.uint8)
        # 흐린 배경 대신: 사진에서 뽑은 어울리는 파스텔 색
        if photo is None:
            return np.full((h, w, 3), bgr(self.th["paper"]), np.uint8)
        return kcards.soft_bg(w, h, kcards.palette(photo), 3)

    def finish(self, frame):
        """테마 마무리: 필름 띠·입자."""
        if self.th["frame"] == "letterbox" and self.landscape:
            bar = int(self.H * 0.085)
            frame[:bar] = 0
            frame[-bar:] = 0
        if self.th["grade"] == "film":
            if self.grain is None:
                rs = np.random.RandomState(5)
                self.grain = []
                for _ in range(4):
                    n = cv2.resize((rs.randn(self.H // 2, self.W // 2) * 3).astype(np.float32), (self.W, self.H))
                    p, m = np.clip(n, 0, 255).astype(np.uint8), np.clip(-n, 0, 255).astype(np.uint8)
                    self.grain.append((cv2.merge([p, p, p]), cv2.merge([m, m, m])))
            self.gi = (getattr(self, "gi", 0) + 1) % 12  # 입자는 3프레임마다 바뀜 (인코딩 부담 줄이기)
            p, m = self.grain[self.gi // 3]
            cv2.add(frame, p, dst=frame)
            cv2.subtract(frame, m, dst=frame)
        return frame

    # -- 글자 요소
    def caption_layer(self, text, bottom_space=0, pal=None):
        if not text:
            return None
        cs = self.th["caption"]
        W, H = self.W, self.H
        st = self.bstack(46 if not self.portrait else 50)
        lines = wrap(text, st, W * (0.78 if not self.portrait else 0.84))[:3]
        if cs == "cute":
            img = kcards.cute_caption(text, W, H, self.bf if self.bf.endswith(".ttf") else "Jua-Regular.ttf", pal)
            return Layer(img, (W - img.width) / 2, H - H * 0.045 - bottom_space - img.height)
        if cs == "bubble":
            img, _ = text_image([(l, st, self.ink()) for l in lines], line_gap=0.3, pad=0)
            img = pill(img, (255, 251, 244, 238), int(st.size * 0.95), int(st.size * 0.55), shadow=True, U=self.U)
        elif cs == "shadow":
            img, _ = text_image([(l, st, (255, 255, 255, 255)) for l in lines], line_gap=0.3,
                                shadow=(0, self.S(3), self.S(9), (0, 0, 0, 230)))
        elif cs == "pen":
            img, _ = text_image([(l, st, self.ink()) for l in lines], line_gap=0.2, pad=0)
            img = pill(img, (255, 247, 205, 235), int(st.size * 0.7), int(st.size * 0.35), radius=6, tape=True, U=self.U)
        else:  # subtitle
            img, _ = text_image([(l, st, (250, 248, 240, 255)) for l in lines], line_gap=0.25,
                                stroke=max(1, self.S(2)), stroke_fill=(0, 0, 0, 255),
                                shadow=(0, self.S(2), self.S(4), (0, 0, 0, 200)))
        margin = (H * 0.105 if self.th["frame"] == "letterbox" and self.landscape else H * 0.06) + bottom_space
        return Layer(img, (W - img.width) / 2, H - margin - img.height)

    def chapter_layer(self, title, date):
        cs = self.th["chapter"]
        st_t = self.tstack(70)
        st_d = self.bstack(34)
        m = self.S(64)
        if cs == "panel":
            img, _ = text_image(([(date, st_d, tuple(self.th["accent"]) + (255,))] if date else []) + [(title, st_t, self.ink())],
                                align="left", line_gap=0.25, pad=0)
            img = pill(img, (255, 251, 244, 236), self.S(40), self.S(26), radius=self.S(30), shadow=True, U=self.U)
        elif cs == "marker":
            img, _ = text_image(([(date, st_d, self.ink(200))] if date else []) + [(title, st_t, self.ink())], align="left", line_gap=0.1, pad=0)
            hl = Image.new("RGBA", (img.width + self.S(30), img.height + self.S(16)), (0, 0, 0, 0))
            d = ImageDraw.Draw(hl)
            hy = int(img.height * 0.55)
            d.rounded_rectangle([0, hy, hl.width, hl.height - self.S(4)], radius=self.S(10), fill=(255, 226, 110, 190))
            hl.alpha_composite(img, (self.S(15), self.S(8)))
            img = hl
        elif cs == "film":
            img, _ = text_image([(title, self.tstack(50), self.ink())] + ([(date, self.bstack(28), tuple(self.th["accent"]) + (255,))] if date else []),
                                align="left", line_gap=0.4, spacing=self.S(4), shadow=(0, self.S(2), self.S(6), (0, 0, 0, 220)))
        else:
            img, _ = text_image(([(date, st_d, (255, 255, 255, 235))] if date else []) + [(title, st_t, (255, 255, 255, 255))],
                                align="left", line_gap=0.2, shadow=(0, self.S(3), self.S(10), (0, 0, 0, 220)))
        top = m + (self.H * 0.085 if self.th["frame"] == "letterbox" and self.landscape else 0)
        return Layer(img, m - (0 if cs in ("panel", "marker") else self.S(20)), top)

    def chip_layer(self, text):
        cs = self.th["chip"]
        if cs == "none":
            img, _ = text_image([(text, self.bstack(34), self.ink(230))], spacing=self.S(3),
                                shadow=(0, self.S(2), self.S(5), (0, 0, 0, 200)))
        else:
            st = self.bstack(38)
            col = (255, 255, 255, 255) if cs == "accent" else self.ink() if cs == "tape" else (40, 40, 46, 255)
            img, _ = text_image([(text, st, col)], pad=0)
            bgc = tuple(self.th["accent"]) + (240,) if cs == "accent" else (255, 236, 160, 225) if cs == "tape" else (255, 255, 255, 226)
            img = pill(img, bgc, int(st.size * 0.8), int(st.size * 0.38), radius=6 if cs == "tape" else None,
                       tape=cs == "tape", U=self.U)
        m = self.S(60)
        top = m + (self.H * 0.085 if self.th["frame"] == "letterbox" and self.landscape else 0)
        return Layer(img, m, top)


def pill(img, color, px, py, radius=None, shadow=False, tape=False, U=1.0):
    w, h = img.width + px * 2, img.height + py * 2
    s = int(18 * U) if shadow else int(4 * U)
    out = Image.new("RGBA", (w + s * 2, h + s * 2), (0, 0, 0, 0))
    r = h // 2 if radius is None else radius
    if shadow:
        sh = Image.new("RGBA", out.size, (0, 0, 0, 0))
        ImageDraw.Draw(sh).rounded_rectangle([s, s + int(5 * U), s + w, s + h + int(5 * U)], radius=r, fill=(60, 40, 20, 70))
        out = Image.alpha_composite(out, sh.filter(ImageFilter.GaussianBlur(int(10 * U) or 1)))
    ImageDraw.Draw(out).rounded_rectangle([s, s, s + w, s + h], radius=r, fill=color)
    out.alpha_composite(img, (s + px, s + py))
    if tape:
        t = Image.new("RGBA", (int(70 * U), int(24 * U)), (235, 220, 190, 170))
        t = t.rotate(-12, expand=True, resample=Image.BICUBIC)
        out.alpha_composite(t, (max(0, s - int(10 * U)), 0))
    return out


def cover(img, w, h, cx=0.5, cy=0.5):
    ih, iw = img.shape[:2]
    s = max(w / iw, h / ih)
    nw, nh = max(w, int(math.ceil(iw * s))), max(h, int(math.ceil(ih * s)))
    r = cv2.resize(img, (nw, nh), interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_LINEAR)
    x0 = int(min(max(cx * nw - w / 2, 0), nw - w))
    y0 = int(min(max(cy * nh - h / 2, 0), nh - h))
    return r[y0:y0 + h, x0:x0 + w]


def fit(img, w, h):
    ih, iw = img.shape[:2]
    s = min(w / iw, h / ih)
    return cv2.resize(img, (max(1, int(iw * s)), max(1, int(ih * s))), interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_LINEAR)


def to_rgba(bgr_img):
    return Image.fromarray(cv2.cvtColor(bgr_img, cv2.COLOR_BGR2RGBA))


def framed(ctx, img, kind, caption_text=None, rot=0.0):
    """사진에 테마 테두리 → RGBA(PIL). kind: round / float / polaroid"""
    U = ctx.U
    p = to_rgba(img)
    w, h = p.size
    if kind in ("polaroid", "snap"):
        b = int(max(w, h) * (0.045 if kind == "polaroid" else 0.03))
        bottom = int(max(w, h) * (0.17 if kind == "polaroid" else 0.03))
        card = Image.new("RGBA", (w + b * 2, h + b + bottom), (253, 253, 250, 255))
        card.alpha_composite(p, (b, b))
        if caption_text:
            st = ctx.bstack(44)
            lines = wrap(caption_text, st, card.width - b * 2)[:2]
            if len(lines) == 2 or st.width(lines[0]) > card.width - b * 2:
                st = ctx.bstack(36)
                lines = wrap(caption_text, st, card.width - b * 2)[:2]
            ti, _ = text_image([(l, st, ctx.ink()) for l in lines], line_gap=0.05, pad=0)
            card.alpha_composite(ti, ((card.width - ti.width) // 2, h + b + (bottom - ti.height) // 2))
        if kind == "snap" and rot == 0:
            p, radius = card, 0
            sp = int(18 * U)
            out = Image.new("RGBA", (p.width + sp * 2, p.height + sp * 2), (0, 0, 0, 0))
            a = np.asarray(p)[:, :, 3]
            sh = Image.new("RGBA", p.size, (40, 28, 18, 0))
            sh.putalpha(Image.fromarray((a * 0.35).astype(np.uint8)))
            out.alpha_composite(sh, (sp, sp + int(7 * U)))
            out = out.filter(ImageFilter.GaussianBlur(int(10 * U) or 1))
            out.alpha_composite(p, (sp, sp))
            return out
        # 테이프
        tw, th_ = int(card.width * 0.26), int(34 * U * (card.width / 700) + 18 * U)
        tape = Image.new("RGBA", (tw, th_), (238, 226, 196, 175))
        tape = tape.rotate(ctx.rng.uniform(-6, 6), expand=True, resample=Image.BICUBIC)
        full = Image.new("RGBA", (card.width, card.height + tape.height // 2), (0, 0, 0, 0))
        full.alpha_composite(card, (0, tape.height // 2))
        full.alpha_composite(tape, ((card.width - tape.width) // 2, 0))
        p, radius = full, 0
    else:
        radius = int(min(w, h) * 0.045) if kind == "round" else int(6 * U)
        mask = Image.new("L", (w, h), 0)
        ImageDraw.Draw(mask).rounded_rectangle([0, 0, w - 1, h - 1], radius=radius, fill=255)
        p.putalpha(mask)
        if kind == "round":
            bw = max(2, int(10 * U))
            card = Image.new("RGBA", (w + bw * 2, h + bw * 2), (0, 0, 0, 0))
            ImageDraw.Draw(card).rounded_rectangle([0, 0, card.width - 1, card.height - 1], radius=radius + bw, fill=(255, 255, 255, 255))
            card.alpha_composite(p, (bw, bw))
            p = card
    if rot:
        p = p.rotate(rot, expand=True, resample=Image.BICUBIC)
    # 그림자
    sp = int(26 * U)
    out = Image.new("RGBA", (p.width + sp * 2, p.height + sp * 2), (0, 0, 0, 0))
    a = np.asarray(p)[:, :, 3]
    sh = Image.new("RGBA", p.size, (40, 28, 18, 0))
    sh.putalpha(Image.fromarray((a * (0.42 if kind != "float" else 0.6)).astype(np.uint8)))
    out.alpha_composite(sh, (sp, sp + int(10 * U)))
    out = out.filter(ImageFilter.GaussianBlur(int(14 * U) or 1))
    out.alpha_composite(p, (sp, sp))
    return out


def paste_rgba(dst_bgr, rgba, x, y):
    lay = Layer(rgba, x, y)
    return lay.draw(dst_bgr)


# ---------------------------------------------------------------- 장면
class Overlay:
    def __init__(self, layer, t_in, t_out, rise=0):
        self.layer, self.t_in, self.t_out, self.rise = layer, t_in, t_out, rise

    def draw(self, frame, u):
        a = ease((u - self.t_in) / 0.5) * clamp01((self.t_out - u) / 0.35)
        if a > 0:
            self.layer.draw(frame, a, 0, self.rise * (1 - ease((u - self.t_in) / 0.6)))


class Scene:
    moving = False                      # 바탕 그림이 계속 바뀌는지

    def __init__(self, dur):
        self.dur = dur
        self.overlays = []

    def add(self, layer, t_in, t_out=None, rise=None):
        if layer is not None:
            self.overlays.append(Overlay(layer, t_in, self.dur if t_out is None else t_out,
                                         rise if rise is not None else 14))

    def frame(self, u):
        f = self.base(u)
        for o in self.overlays:
            o.draw(f, u)
        return f

    def still_key(self, u):
        """움직이는 게 없으면 지금 화면의 이름(같으면 같은 그림), 움직이는 중이면 None"""
        if self.moving:
            return None
        k = []
        for o in self.overlays:
            if u <= o.t_in or u >= o.t_out:
                k.append(0)
            elif u >= o.t_in + 0.6 and u <= o.t_out - 0.35:
                k.append(1)
            else:
                return None
        return tuple(k)


class ZoomComp(Scene):
    """미리 합성한 큰 그림을 천천히 확대/이동."""
    def __init__(self, ctx, comp, dur, zin=True, drift=(0.0, 0.0)):
        super().__init__(dur)
        self.moving = ctx.motion
        self.ctx, self.comp, self.drift = ctx, comp, drift
        self.zin = zin if ctx.zdir is None else ctx.zdir

    def base(self, u):
        W, H = self.ctx.W, self.ctx.H
        ch, cw = self.comp.shape[:2]
        if not self.moving:
            if (cw, ch) == (W, H):
                return self.comp.copy()
            s = min(W / cw, H / ch)
            x0, y0 = (cw - W / s) / 2, (ch - H / s) / 2
            M = np.float32([[s, 0, -x0 * s], [0, s, -y0 * s]])
            return cv2.warpAffine(self.comp, M, (W, H), flags=cv2.INTER_AREA, borderMode=cv2.BORDER_REFLECT)
        p = clamp01(u / (self.dur + FADE))
        z0 = W / cw
        z = z0 * ((1.0 + 0.045 * p) if self.zin else (1.045 - 0.045 * p))
        cx = cw / 2 + self.drift[0] * cw * (p - 0.5)
        cy = ch / 2 + self.drift[1] * ch * (p - 0.5)
        M = np.float32([[z, 0, W / 2 - cx * z], [0, z, H / 2 - cy * z]])
        return cv2.warpAffine(self.comp, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)


class KenBurns(Scene):
    def __init__(self, ctx, img, box, dur, zin=True):
        super().__init__(dur)
        self.moving = ctx.motion
        self.ctx = ctx
        W, H = ctx.W, ctx.H
        ih, iw = img.shape[:2]
        fx = (box[0] + box[2] / 2) * iw if box else iw / 2
        fy = (box[1] + box[3] / 2) * ih if box else ih / 2
        rw = iw if iw / ih <= W / H else ih * W / H
        s = min(1.0, (W * 1.18) / rw)
        if s < 1.0:
            img = cv2.resize(img, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
            ih, iw = img.shape[:2]; fx *= s; fy *= s
        self.img = img
        rw = iw if iw / ih <= W / H else ih * W / H
        rh = rw * H / W
        z = 1.13
        a = self._rect(fx, fy - rh * 0.06, rw, rh, iw, ih)
        b = self._rect(fx, fy - rh * 0.05, rw / z, rh / z, iw, ih)
        self.r0, self.r1 = (a, b) if (zin if ctx.zdir is None else ctx.zdir) else (b, a)
        if not ctx.motion:
            self.r0 = self.r1 = a

    @staticmethod
    def _rect(cx, cy, w, h, iw, ih):
        return (min(max(cx - w / 2, 0), iw - w), min(max(cy - h / 2, 0), ih - h), w, h)

    def base(self, u):
        p = clamp01(u / (self.dur + FADE))
        p = p * p * (3 - 2 * p) * 0.35 + p * 0.65
        r = [a + (b - a) * p for a, b in zip(self.r0, self.r1)]
        s = self.ctx.W / r[2]
        M = np.float32([[s, 0, -r[0] * s], [0, s, -r[1] * s]])
        return cv2.warpAffine(self.img, M, (self.ctx.W, self.ctx.H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)


def clip_rect(it, c, theme, aspect):
    """동영상이 화면에서 놓이는 네모 [x, y, w, h] (0~1). Clip이 그리는 자리와 같음 → 편집 화면에서 진짜 동영상을 같은 곳에 틀기"""
    th = THEMES.get(theme) or THEMES["warm"]
    W, H = ASPECTS.get(aspect) or ASPECTS["16:9"]
    w, h = looks.dims(it, c)
    s = max(W * 1.03 / w, H * 1.03 / h) if th["full"] and not is_mismatch(it, W, H, c) else min(W * 0.9 / w, H * 0.86 / h)
    return [round((1 - w * s / W) / 2, 4), round((1 - h * s / H) / 2, 4), round(w * s / W, 4), round(h * s / H, 4)]


class Clip(Scene):
    moving = True

    def __init__(self, ctx, path, start, dur, lut, grade, full, first, cfg=None, spd=1.0):
        super().__init__(dur)
        self.tune = (cfg or {}).get("tune")
        self.ctx, self.lut, self.grade, self.full = ctx, lut, grade, full
        W, H = ctx.W, ctx.H
        fh, fw = first.shape[:2]
        if full:
            s = max(W * 1.03 / fw, H * 1.03 / fh)
        else:
            s = min(W * 0.9 / fw, H * 0.86 / fh)
            self.bg = ctx.theme_bg(W, H, first) if ctx.th["bg"] == "black" else kcards.soft_bg(W, H, kcards.palette(first), 3)
        size = (max(2, int(fw * s) // 2 * 2), max(2, int(fh * s) // 2 * 2))
        self.mask = None
        self.pal = kcards.palette(first)
        if not full and ctx.th["bg"] != "black":   # 둥근 모서리 + 흰 테두리
            w_, h_ = size
            rad = int(min(w_, h_) * 0.045)
            bw = max(2, int(10 * ctx.U))
            y0, x0 = (H - h_) // 2, (W - w_) // 2
            sh = np.zeros((H, W), np.uint8)
            cv2.rectangle(sh, (x0, y0 + int(8 * ctx.U)), (x0 + w_, y0 + h_ + int(8 * ctx.U)), 255, -1)
            sh = cv2.GaussianBlur(sh, (0, 0), 12 * ctx.U + 1)
            a = (sh.astype(np.float32) / 255 * 0.32)[:, :, None]
            self.bg = (self.bg.astype(np.float32) * (1 - a) + np.array([30, 40, 50], np.float32) * a).astype(np.uint8)
            R = rad + bw
            X0, Y0, X1, Y1 = x0 - bw, y0 - bw, x0 + w_ + bw, y0 + h_ + bw
            cv2.rectangle(self.bg, (X0 + R, Y0), (X1 - R, Y1), (255, 255, 255), -1)
            cv2.rectangle(self.bg, (X0, Y0 + R), (X1, Y1 - R), (255, 255, 255), -1)
            for cx, cy in ((X0 + R, Y0 + R), (X1 - R, Y0 + R), (X0 + R, Y1 - R), (X1 - R, Y1 - R)):
                cv2.circle(self.bg, (cx, cy), R, (255, 255, 255), -1, cv2.LINE_AA)
            fm = np.zeros((h_, w_), np.uint8)
            cv2.rectangle(fm, (rad, 0), (w_ - rad, h_), 255, -1)
            cv2.rectangle(fm, (0, rad), (w_, h_ - rad), 255, -1)
            for cx, cy in ((rad, rad), (w_ - rad - 1, rad), (rad, h_ - rad - 1), (w_ - rad - 1, h_ - rad - 1)):
                cv2.circle(fm, (cx, cy), rad, 255, -1, cv2.LINE_AA)
            self.mask = fm > 127
        self.reader = self.reading(path, start, dur + FADE, FPS, size, looks.video_filter(cfg), spd)
        self.n = 0
        self.frame0 = cv2.resize(first, size)

    def reading(self, *a):
        return core.VideoReader(*a)

    def base(self, u):
        W, H = self.ctx.W, self.ctx.H
        want = int(u * FPS)
        while self.reader and self.n <= want:
            self.reader.read()
            self.n += 1
        fr = self.reader.last if self.reader and self.reader.last is not None else self.frame0
        fr = looks.tune(apply_grade(fr, self.lut, self.grade), self.tune)
        fh, fw = fr.shape[:2]
        if self.full:
            y0, x0 = (fh - H) // 2, (fw - W) // 2
            return fr[y0:y0 + H, x0:x0 + W].copy()
        out = self.bg.copy()
        y0, x0 = (H - fh) // 2, (W - fw) // 2
        if self.mask is not None and self.mask.shape == (fh, fw):
            np.copyto(out[y0:y0 + fh, x0:x0 + fw], fr, where=self.mask[:, :, None])
        else:
            out[y0:y0 + fh, x0:x0 + fw] = fr
        return out

    def close(self):
        if self.reader:
            self.reader.close()


class ClipStill(Clip):
    """동영상 화면의 정지 그림: 영상에 나올 모양(테두리·배경) 그대로 첫 장면만"""
    moving = False

    def reading(self, *a):
        return None


# ---------------------------------------------------------------- 4컷 템플릿
# 가로 화면 기준 단위 좌표 (x, y, w, h). 세로 화면에서는 가로세로를 바꿔서 씀.
def is_mismatch(item, W, H, cfg=None):
    w, h = looks.dims(item, cfg)
    a = (w / h) / (W / H)
    return a < 0.7 or a > 1.45


def _tpl():
    g = 0.035
    L, P = 4 / 3, 3 / 4
    t = {}
    # 4장
    t["grid"] = [(0, 0, L, 1), (L + g, 0, L, 1), (0, 1 + g, L, 1), (L + g, 1 + g, L, 1)]
    t["row4p"] = [(i * (P + g), 0, P, 1) for i in range(4)]
    h3 = (1 - 2 * g) / 3
    t["big_p3"] = [(0, 0, P, 1)] + [(P + g, i * (h3 + g), h3 * L, h3) for i in range(3)]
    t["p2l2"] = [(0, 0, P, 1), (P + g, 0, P, 1), (2 * (P + g), 0, ((1 - g) / 2) * L, (1 - g) / 2),
                 (2 * (P + g), (1 - g) / 2 + g, ((1 - g) / 2) * L, (1 - g) / 2)]
    # 3장
    t["row3p"] = [(i * (P + g), 0, P, 1) for i in range(3)]
    t["row3l"] = [(i * (L + g), 0, L, 1) for i in range(3)]
    h2 = (1 - g) / 2
    t["big_p2"] = [(0, 0, P, 1), (P + g, 0, h2 * L, h2), (P + g, h2 + g, h2 * L, h2)]
    t["big_l2"] = [(0, 0, L, 1), (L + g, 0, h2 * L, h2), (L + g, h2 + g, h2 * L, h2)]
    # 2장
    t["pair_p"] = [(0, 0, P, 1), (P + g, 0, P, 1)]
    t["pair_l"] = [(0, 0, L, 1), (L + g, 0, L, 1)]
    t["pl"] = [(0, 0, P, 1), (P + g, 0, L, 1)]
    return t


TEMPLATES = _tpl()


def layout_cells(n, aspects, W, H, margin, choice=0):
    """사진 n장 → (셀 사각형 목록[픽셀], 사진 순서). 자를 부분이 가장 적은 템플릿부터, choice번째 배치."""
    import itertools
    portrait = H > W * 1.1
    cands = []
    for name, cells in TEMPLATES.items():
        if len(cells) != n:
            continue
        cs = [(y, x, h, w) for (x, y, w, h) in cells] if portrait else cells
        x1 = max(c[0] + c[2] for c in cs)
        y1 = max(c[1] + c[3] for c in cs)
        aw, ah = W - 2 * margin, H - 2 * margin
        s = min(aw / x1, ah / y1)
        fill = (x1 * s * y1 * s) / (aw * ah)
        best = None
        for perm in itertools.permutations(range(n)):
            loss = sum(abs(math.log(aspects[perm[k]] / (cs[k][2] / cs[k][3]))) for k in range(n))
            thin = sum(max(0.0, 0.3 - min(cs[k][2], cs[k][3]) / min(W, H)) for k in range(n))  # 너무 가는 칸은 피하기
            sc = loss - 0.6 * fill + 6.0 * thin
            if best is None or sc < best[0]:
                best = (sc, cs, perm, s, x1, y1)
        cands.append(best)
    cands.sort(key=lambda c: c[0])
    _, cs, perm, s, x1, y1 = cands[choice % len(cands)]
    ox, oy = (W - x1 * s) / 2, (H - y1 * s) / 2
    rects = [(int(ox + c[0] * s), int(oy + c[1] * s), int(c[2] * s), int(c[3] * s)) for c in cs]
    return rects, list(perm)


def face_crop(img, faces, cw, ch, focus=None):
    """셀 비율(cw:ch)로 자르되 얼굴들이 최대한 들어가게. focus(0~1 좌표)를 정했으면 그곳을 가운데로."""
    ih, iw = img.shape[:2]
    a = cw / ch
    if iw / ih > a:
        wh, hh = ih * a, ih
    else:
        wh, hh = iw, iw / a
    if focus:
        cx, cy = focus[0] * iw, focus[1] * ih
    elif faces:
        xs0 = min(f["box"][0] for f in faces) * iw
        ys0 = min(f["box"][1] for f in faces) * ih
        xs1 = max(f["box"][0] + f["box"][2] for f in faces) * iw
        ys1 = max(f["box"][1] + f["box"][3] for f in faces) * ih
        if xs1 - xs0 <= wh and ys1 - ys0 <= hh * 0.92:
            cx, cy = (xs0 + xs1) / 2, (ys0 + ys1) / 2 + (hh * 0.08)
        else:
            big = max(faces, key=lambda f: f["box"][2] * f["box"][3])
            cx = (big["box"][0] + big["box"][2] / 2) * iw
            cy = (big["box"][1] + big["box"][3] / 2) * ih + hh * 0.12
    else:
        cx, cy = iw / 2, ih / 2
    x0 = int(min(max(cx - wh / 2, 0), iw - wh))
    y0 = int(min(max(cy - hh / 2, 0), ih - hh))
    crop = img[y0:y0 + int(hh), x0:x0 + int(wh)]
    return cv2.resize(crop, (max(2, int(cw)), max(2, int(ch))), interpolation=cv2.INTER_AREA)


# ---------------------------------------------------------------- v3 장면들
class Cover(Scene):
    """오프닝: 고른 대표 사진을 크게 + 아래쪽에 제목."""
    def __init__(self, ctx, img, box, lines, dur):
        super().__init__(dur)
        self.ctx = ctx
        W, H = ctx.W, ctx.H
        self.moving = ctx.motion
        self.kb = KenBurns(ctx, img, box, dur, zin=False)
        g = np.linspace(0, 1, H, dtype=np.float32)
        a = np.clip((g - 0.35) / 0.65, 0, 1) ** 1.4 * 0.78 + 0.12
        self.shade = (1 - a)[:, None, None]
        st_t = ctx.tstack(96 if not ctx.portrait else 84)
        imgs = []
        for kind, text in lines:
            if kind == "title":
                for fct in (1.0, 0.9, 0.8, 0.7):
                    st_t = ctx.tstack((96 if not ctx.portrait else 84) * fct)
                    if st_t.width(text) <= W * 0.86:
                        break
                for ln in wrap(text, st_t, W * 0.86)[:2]:
                    imgs.append(text_image([(ln, st_t, (255, 255, 255, 255))], shadow=(0, ctx.S(3), ctx.S(12), (0, 0, 0, 210)),
                                           pad=int(st_t.size * 0.25))[0])
            else:
                st = ctx.bstack(42)
                imgs.append(text_image([(text, st, (240, 240, 240, 240))], shadow=(0, ctx.S(2), ctx.S(8), (0, 0, 0, 200)),
                                       pad=int(st.size * 0.3), spacing=ctx.S(2))[0])
        total = sum(i.height for i in imgs)
        y = H * (0.9 if not ctx.portrait else 0.84) - total
        t0 = FADE + 0.5
        for i in imgs:
            self.add(Layer(i, (W - i.width) / 2, y), t0, dur + FADE + 5, ctx.S(16))
            y += i.height
            t0 += 0.4

    def base(self, u):
        f = self.kb.base(u).astype(np.float32)
        return (f * self.shade).astype(np.uint8)


class Montage(Scene):
    """사진 타일이 천천히 흐르는 배경 + 글자 줄들 (오프닝/엔딩 메시지)."""
    def __init__(self, ctx, thumbs, lines, dur, overlay=None, panel=False):
        super().__init__(dur)
        self.moving = ctx.motion
        self.ctx = ctx
        W, H = ctx.W, ctx.H
        T = int(min(W, H) / (4.0 if not ctx.portrait else 3.0))
        g = max(4, int(T * 0.06))
        cols = int(math.ceil(W / (T + g))) + 1
        rows = int(math.ceil(H * 1.4 / (T + g))) + 1
        paper = ctx.th["bg"] in ("paper", "notebook")
        mont = np.full((rows * (T + g) + g, W, 3), 245 if paper else 18, np.uint8)
        tiles, k = {}, 0
        for r in range(rows):
            off = (T // 2) if r % 2 else 0
            for c in range(cols):
                if not thumbs:
                    break
                j = (k * 7 + r) % len(thumbs)
                k += 1
                if j not in tiles:
                    tiles[j] = cover(thumbs[j], T, T)
                x, y = g + c * (T + g) - off, g + r * (T + g)
                x0, x1 = max(0, x), min(W, x + T)
                if x1 > x0:
                    mont[y:y + T, x0:x1] = tiles[j][:, x0 - x:x1 - x]
        col, alpha = overlay or ctx.th["ending_overlay"]
        ov = np.zeros_like(mont)
        ov[:] = bgr(col)
        self.mont = cv2.addWeighted(mont, 1 - alpha, ov, alpha, 0)
        if self.mont.shape[0] < H + 2:
            self.mont = cv2.resize(self.mont, (W, H + 40))
        tcol = ctx.ink() if paper else (255, 255, 255, 255)
        shadow = None if paper else (0, ctx.S(2), ctx.S(8), (0, 0, 0, 200))
        imgs = []
        for kind, text in lines:
            if kind == "gap":
                imgs.append(None)
                continue
            if kind in ("title", "big"):
                base = (96 if not ctx.portrait else 88) * (1.6 if kind == "big" else 1.0)
                st = ctx.tstack(base)
                for fct in (1.0, 0.9, 0.8, 0.7):
                    st = ctx.tstack(base * fct)
                    if st.width(text) <= W * 0.84:
                        break
                c = tcol
            elif kind == "sub":
                st, c = ctx.bstack(42), (tuple(ctx.th["accent"]) + (255,)) if paper else (235, 235, 235, 240)
            elif kind == "head":
                st, c = ctx.tstack(64), tuple(ctx.th["accent"]) + (255,)
            else:
                st, c = ctx.bstack(50), tcol
            for ln in wrap(text, st, W * 0.84):
                imgs.append(text_image([(ln, st, c)], shadow=shadow, pad=int(st.size * 0.3),
                                       spacing=ctx.S(2) if kind == "sub" else 0)[0])
        gap = ctx.S(24)
        total = sum(i.height if i else gap for i in imgs)
        y = (H - total) / 2
        t0 = FADE + 0.45
        if panel and imgs:
            pw = max(i.width for i in imgs if i) + ctx.S(90)
            ph = total + ctx.S(60)
            pnl = Image.new("RGBA", (int(pw), int(ph)), (0, 0, 0, 0))
            ImageDraw.Draw(pnl).rounded_rectangle([0, 0, pnl.width - 1, pnl.height - 1], radius=ctx.S(36),
                                                  fill=(255, 251, 244, 228) if paper else (0, 0, 0, 120))
            self.add(Layer(pnl, (W - pnl.width) / 2, y - ctx.S(30)), FADE * 0.5, dur + FADE + 5, 0)
        for i in imgs:
            if i is None:
                y += gap
                t0 += 0.2
                continue
            self.add(Layer(i, (W - i.width) / 2, y), t0, dur + FADE + 5, ctx.S(14))
            y += i.height
            t0 += 0.38

    def base(self, u):
        H = self.ctx.H
        p = clamp01(u / (self.dur + FADE)) if self.ctx.motion else 0.3
        y = int((self.mont.shape[0] - H) * p)
        return self.mont[y:y + H].copy()


class Credits(Scene):
    """우리 반 친구들: 얼굴 동그라미 + 이름이 차례로."""
    def __init__(self, ctx, kids, dur, title="우리 반 친구들"):
        super().__init__(dur)
        self.ctx = ctx
        W, H = ctx.W, ctx.H
        paper = ctx.th["bg"] in ("paper", "notebook")
        self.bg = ctx.theme_bg(W, H, None) if paper else np.full((H, W, 3), 16, np.uint8)
        if not paper and kids:
            self.bg = ctx.blur_bg(kids[0][1], W, H, 0.25)
        n = max(1, len(kids))
        head_h = ctx.S(150)
        aw, ah = W * 0.9, H - head_h - ctx.S(60)
        name_h = ctx.S(62)
        best = None
        for cols in range(2, 13):
            rows = math.ceil(n / cols)
            d = min(aw / cols * 0.76, (ah / rows - name_h) / 1.16)
            if best is None or d > best[0]:
                best = (d, cols, rows)
        D, cols, rows = best
        D = int(max(40, min(D, min(W, H) * 0.26)))
        cw, ch = aw / cols, D * 1.16 + name_h
        st_t = ctx.tstack(68)
        ti, _ = text_image([(title, st_t, ctx.ink() if paper else (255, 255, 255, 255))],
                           shadow=None if paper else (0, ctx.S(2), ctx.S(8), (0, 0, 0, 200)))
        top = (H - (head_h + rows * ch)) / 2
        self.add(Layer(ti, (W - ti.width) / 2, top + (head_h - ti.height) / 2), FADE * 0.6, dur + FADE + 5, ctx.S(12))
        st_n = ctx.bstack(max(26, min(44, D * 0.2 / ctx.U)))
        ncol = ctx.ink() if paper else (255, 255, 255, 255)
        for k, (name, face) in enumerate(kids):
            r, c = divmod(k, cols)
            in_row = min(cols, n - r * cols)
            x0 = (W - in_row * cw) / 2 + c * cw
            y0 = top + head_h + r * ch
            circ = to_rgba(cv2.resize(face, (D, D), interpolation=cv2.INTER_AREA))
            m = Image.new("L", (D * 3, D * 3), 0)
            ImageDraw.Draw(m).ellipse([0, 0, D * 3 - 1, D * 3 - 1], fill=255)
            circ.putalpha(m.resize((D, D), Image.LANCZOS))
            ring = max(3, int(D * 0.045))
            card = Image.new("RGBA", (D + ring * 2 + ctx.S(20), D + ring * 2 + ctx.S(20)), (0, 0, 0, 0))
            rm = Image.new("L", (card.width * 3, card.height * 3), 0)
            ImageDraw.Draw(rm).ellipse([ctx.S(10) * 3, ctx.S(10) * 3, (ctx.S(10) + D + ring * 2) * 3 - 1, (ctx.S(10) + D + ring * 2) * 3 - 1], fill=255)
            white = Image.new("RGBA", card.size, (255, 255, 255, 255) if paper else (250, 246, 238, 255))
            white.putalpha(rm.resize(card.size, Image.LANCZOS))
            sh = white.copy()
            sh = Image.new("RGBA", card.size, (40, 28, 18, 0))
            sh.putalpha(Image.fromarray((np.asarray(white)[:, :, 3] * 0.35).astype(np.uint8)))
            card2 = Image.new("RGBA", card.size, (0, 0, 0, 0))
            card2.alpha_composite(sh.filter(ImageFilter.GaussianBlur(ctx.S(6))), (0, ctx.S(4)))
            card2.alpha_composite(white)
            card2.alpha_composite(circ, (ctx.S(10) + ring, ctx.S(10) + ring))
            ni, _ = text_image([(name, st_n, ncol)], pad=int(st_n.size * 0.2),
                               shadow=None if paper else (0, ctx.S(2), ctx.S(5), (0, 0, 0, 200)))
            whole = Image.new("RGBA", (max(card2.width, ni.width), card2.height + ni.height), (0, 0, 0, 0))
            whole.alpha_composite(card2, ((whole.width - card2.width) // 2, 0))
            whole.alpha_composite(ni, ((whole.width - ni.width) // 2, card2.height - ctx.S(2)))
            t_in = FADE + 0.6 + k * min(0.3, (dur - 3.5) / max(1, n))
            self.add(Layer(whole, x0 + (cw - whole.width) / 2, y0), t_in, dur + FADE + 5, ctx.S(18))

    def base(self, u):
        return self.bg.copy()


# ---------------------------------------------------------------- 만들기
class Builder3:
    def __init__(self, folder, data, pr, P, ctx):
        self.folder, self.data, self.pr, self.P, self.ctx = folder, data, pr, P, ctx
        self.style = pr["style"]
        self.extra = {"기간": P["period"], "반": self.style.get("class_name", ""), "계절": P["season"]}
        sc = [("intro", None, P["intro"])]
        for k, u in enumerate(P["slides"]):
            sc.append(("slide", k, u["dur"]))
        if P.get("then_now"):
            sc.append(("thennow", None, P["then_now"]["dur"]))
        for k, pg in enumerate(P.get("kid_tn") or []):
            sc.append(("kidtn", k, pg["dur"]))
        if P["credits"]:
            sc.append(("credits", None, P["credits"]))
        if P["message"]:
            sc.append(("message", None, P["message"]))
        self.scenes = sc
        self.starts = np.cumsum([0] + [s[2] for s in sc[:-1]])
        self._thumbs = None

    def path(self, it):
        return os.path.join(self.folder, it["path"])

    def clip_sounds(self):
        """영상 조각 원래 소리: [{path, ss, len, at, gain}] (소리 끈 조각·소리 없는 조각은 빼고)"""
        if not self.style.get("clip_sound", True):
            return []
        icfg = self.pr.get("items", {})
        out = []
        for i, (kind, k, dur) in enumerate(self.scenes):
            if kind != "slide":
                continue
            u = self.P["slides"][k]
            if u["kind"] != "clip":
                continue
            it = u["items"][0]
            if icfg.get(it["path"], {}).get("sound") is False:
                continue
            vol = int(self.cfg(it).get("vol", 100))
            if vol <= 0:
                continue
            vd, start, spd = it.get("dur", 4), u["in"], u["spd"]
            L = min(dur + FADE * 0.6, max(0.5, (vd - start) / spd))
            info = audio.clip_loudness(self.path(it), start, L * spd)
            if not info or not (info["has"] or "vol" in self.cfg(it)):       # 잡음뿐이면 빼지만, 크기를 직접 정했으면 꼭 넣음
                continue
            out.append({"path": self.path(it), "ss": round(float(start), 3), "len": round(float(L), 3), "spd": spd,
                        "at": round(float(self.starts[i]) + FADE * 0.5, 3), "gain": info["gain"] + 20 * math.log10(vol / 100)})
        return out

    def voice_sounds(self):
        """넣은 목소리·소리 파일"""
        return [{"path": v["file"], "ss": 0.0, "len": v["len"], "at": v["at"], "gain": 20 * math.log10(v["vol"] / 100), "ready": True}
                for v in self.P.get("voices") or [] if v["vol"] > 0 and v["len"] > 0.2 and os.path.exists(v["file"])]

    def cfg(self, it):
        """이 사진(또는 복사한 화면)에 정해 둔 설정"""
        return self.pr.get("items", {}).get(it.get("xk") or it["path"]) or {}

    def center(self, it):
        """확대했을 때 볼 곳을 안 정했으면 얼굴 쪽으로"""
        fs = [f for f in self.P["fidx"].get(it["id"], []) if f.get("t") is None]
        if not fs:
            return None
        b = max(fs, key=lambda f: f["box"][2] * f["box"][3])["box"]
        return looks._fwd(self.cfg(it), b[0] + b[2] / 2, b[1] + b[3] / 2)

    def load(self, it, max_side):
        """영상에 나올 모습 그대로의 사진 (색·돌리기·확대까지)"""
        c = self.cfg(it)
        if not c:
            return self.photo(it, max_side)
        z = min(3.0, float(c.get("zoom") or 1))
        return looks.tune(looks.turn(self.photo(it, int(max_side * z)), c, self.center(it)), c.get("tune"))

    def photo(self, it, max_side):
        sr = os.path.join(core.work_dir(self.folder), "sr", it["uid"] + ".jpg")
        if max_side > 1300 and os.path.exists(sr):     # AI로 선명하게 키워 둔 사본
            img = core.load_image(sr, max_side)
            lut = build_lut(img, self.style.get("enhance", True), self.ctx.th["grade"])
            return self.hide_faces(apply_grade(img, lut, self.ctx.th["grade"]), it)
        mid = os.path.join(core.work_dir(self.folder), "mid", it["uid"] + ".jpg")
        if max_side <= 1300 and os.path.exists(mid):  # 4컷 칸·미리보기는 중간 사본으로 충분 (빠름)
            img = cv2.imdecode(np.fromfile(mid, np.uint8), cv2.IMREAD_COLOR)
            if max(img.shape[:2]) > max_side:
                sc = max_side / max(img.shape[:2])
                img = cv2.resize(img, None, fx=sc, fy=sc, interpolation=cv2.INTER_AREA)
        else:
            img = core.load_image(self.path(it), max_side)
        lut = build_lut(img, self.style.get("enhance", True), self.ctx.th["grade"])
        img = apply_grade(img, lut, self.ctx.th["grade"])
        return self.hide_faces(img, it)

    def hide_faces(self, img, it):
        """초상권: 가리기로 정한 아이 얼굴을 모자이크."""
        boxes = (self.P.get("blur") or {}).get(it["id"])
        if not boxes:
            return img
        img = img.copy()
        ih, iw = img.shape[:2]
        for b in boxes:
            cx, cy = (b[0] + b[2] / 2) * iw, (b[1] + b[3] / 2) * ih
            w, h = b[2] * iw * 1.45, b[3] * ih * 1.55
            x0, y0 = int(max(0, cx - w / 2)), int(max(0, cy - h / 2))
            x1, y1 = int(min(iw, cx + w / 2)), int(min(ih, cy + h / 2))
            if x1 - x0 < 4 or y1 - y0 < 4:
                continue
            roi = img[y0:y1, x0:x1]
            k = max(4, int(min(x1 - x0, y1 - y0) / 7))
            small = cv2.resize(roi, (max(1, (x1 - x0) // k), max(1, (y1 - y0) // k)), interpolation=cv2.INTER_AREA)
            pix = cv2.resize(small, (x1 - x0, y1 - y0), interpolation=cv2.INTER_NEAREST)
            m = np.zeros((y1 - y0, x1 - x0), np.uint8)
            cv2.ellipse(m, ((x1 - x0) // 2, (y1 - y0) // 2), ((x1 - x0) // 2, (y1 - y0) // 2), 0, 0, 360, 255, -1)
            m = cv2.GaussianBlur(m, (0, 0), max(1, k / 2))[:, :, None] / 255.0
            img[y0:y1, x0:x1] = (pix * m + roi * (1 - m)).astype(np.uint8)
        return img

    def focus(self, it):
        c = self.cfg(it)
        f = c.get("focus")
        if not (isinstance(f, (list, tuple)) and len(f) == 2):
            return None
        return looks.turn_point(f, c) if looks.has_turn(c) else f

    def thumbs(self):
        if self._thumbs is None:
            tdir = os.path.join(core.work_dir(self.folder), "thumbs")
            out = []
            blur = self.P.get("blur") or {}
            sing = [u["items"][0] for u in self.P["slides"] if u["kind"] == "single"]
            pool = sing + [it for u in self.P["slides"] if u["kind"] != "single" for it in u["items"]]
            pool = [it for it in pool if it["id"] not in blur]
            for it in pool[:60]:
                p = os.path.join(tdir, it["uid"] + ".jpg")
                im = cv2.imdecode(np.fromfile(p, np.uint8), cv2.IMREAD_COLOR) if os.path.exists(p) else None
                if im is not None:
                    out.append(im)
            self._thumbs = out
        return self._thumbs

    def faces(self, it):
        fs, c = [f for f in self.P["fidx"].get(it["id"], []) if f.get("t") is None], self.cfg(it)
        if not looks.has_turn(c):
            return fs
        ctr = self.center(it)
        return [dict(f, box=b) for f in fs for b in [looks.turn_box(f["box"], c, ctr)] if b]

    def caption(self, u):
        if not self.style.get("captions_on", True) or not u.get("caption"):
            return ""
        return core.fill_template(u["caption"], "", self.extra)

    def kid_faces(self):
        """아이마다 가장 잘 나온 얼굴 한 장 (크고 선명한 것)"""
        best = {}
        items = {it["id"]: it for it in self.data["items"]}
        for iid, d in self.P["kidx"].items():
            for name, f in d.items():
                sc = f["box"][2] * f["box"][3] * min(1.0, f.get("fsharp", 50) / 60) * f["score"]
                if name not in best or sc > best[name][0]:
                    best[name] = (sc, items[iid], f)
        out = []
        for name in self.P["kids"]:
            if name not in best:
                continue
            _, it, f = best[name]
            cdir = os.path.join(core.work_dir(self.folder), "kidface")
            cp = os.path.join(cdir, f["uid"] + ".jpg")
            if os.path.exists(cp):
                out.append((name, cv2.imdecode(np.fromfile(cp, np.uint8), cv2.IMREAD_COLOR)))
                continue
            img = self.photo(it, 1280)          # 얼굴 자리는 원래 사진 기준
            ih, iw = img.shape[:2]
            cx, cy = (f["box"][0] + f["box"][2] / 2) * iw, (f["box"][1] + f["box"][3] / 2) * ih
            side = max(f["box"][2] * iw, f["box"][3] * ih) * 1.9
            side = min(side, iw, ih)
            x0 = int(min(max(cx - side / 2, 0), iw - side))
            y0 = int(min(max(cy - side * 0.45, 0), ih - side))
            crop = img[y0:y0 + int(side), x0:x0 + int(side)]
            crop = cv2.resize(crop, (360, 360), interpolation=cv2.INTER_AREA) if crop.shape[0] > 360 else crop
            os.makedirs(cdir, exist_ok=True)
            core.imwrite(cp, crop, 90)
            out.append((name, crop))
        return out

    def build(self, i):
        ctx = self.ctx
        ctx.rng = random.Random(9173 + i * 31)
        kind, arg, dur = self.scenes[i]
        W, H = ctx.W, ctx.H
        st = self.style
        if kind == "intro":
            title = core.fill_template(st.get("title", ""), "", self.extra).strip()
            sub = core.fill_template(st.get("subtitle", ""), "", self.extra).strip(" ·")
            lines = [("title", title)] + ([("sub", sub)] if sub else [])
            if ctx.th.get("cards"):
                return self.compose_title(lines, dur)
            cov = self.cover_item()
            if cov is not None:
                img = self.load(cov, int(max(W, H) * 1.5))
                return Cover(ctx, img, self.focus_box(cov), lines, dur)
            ov = (ctx.th["ending_overlay"][0], min(0.8, ctx.th["ending_overlay"][1] - 0.04))
            return Montage(ctx, self.thumbs(), lines, dur, ov, panel=ctx.th["bg"] in ("paper", "notebook"))
        if kind == "thennow":
            return self.compose_thennow(self.P["then_now"], dur)
        if kind == "kidtn":
            return self.compose_kidtn(self.P["kid_tn"][arg], dur, arg)
        if kind == "credits":
            return Credits(ctx, self.kid_faces(), dur)
        if kind == "message":
            lines = []
            for ln in core.fill_template(st.get("ending", ""), "", self.extra).split("\n"):
                lines.append(("body", ln) if ln.strip() else ("gap", ""))
            if ctx.th.get("cards") and any(t.strip() for _, t in lines):
                return self.compose_title(lines, dur, ending=True)
            return Montage(ctx, self.thumbs()[::-1], lines, dur)
        u = self.P["slides"][arg]
        sc = self.moved_scene(u, arg, dur)
        if u.get("chapter") and not getattr(sc, "no_chapter", False):
            sc.add(ctx.chapter_layer(*u["chapter"]), FADE * 0.6, dur - 0.05, ctx.S(10))
        cap = self.caption(u)
        if cap and not getattr(sc, "cap_baked", False):
            sc.add(ctx.caption_layer(cap, pal=getattr(sc, "pal", None)), FADE + 0.3, dur - 0.1, ctx.S(16))
        self.put_marks(sc, u, dur)
        return sc

    def moved_scene(self, u, k, dur, still=False):
        """화면마다 정한 움직임(커지기·작아지기·멈춤)을 적용해 장면을 만듦"""
        ctx, mv = self.ctx, (self.pr.get("items", {}).get(u["key"]) or {}).get("mv")
        old = ctx.motion
        if mv:
            ctx.motion, ctx.zdir = mv != "none", None if mv == "none" else mv == "in"
        try:
            return self.slide_scene(u, k, dur, still)
        finally:
            ctx.motion, ctx.zdir = old, None

    def put_marks(self, sc, u, dur):
        """올려놓은 글자·스티커 (맨 위에, 화면이 나오는 내내)"""
        W, H = self.ctx.W, self.ctx.H
        for o in (self.pr.get("items", {}).get(u["key"]) or {}).get("marks") or []:
            im = looks.mark_image(o, W, H)
            if im is not None:
                sc.add(Layer(im, o["x"] * W - im.width / 2, o["y"] * H - im.height / 2), -2.0, dur + FADE + 5, 0)

    def trans(self, i):
        """i번째 장면으로 넘어올 때 모양"""
        kind, k, _ = self.scenes[i]
        return self.P["slides"][k].get("trans") if kind == "slide" else self.P.get("trans") or "fade"

    def cover_item(self):
        p = self.style.get("cover") or ""
        if not p:
            return None
        it = next((x for x in self.data["items"] if x["path"] == p and x["kind"] == "photo"), None)
        if it is None or it["id"] in set(self.P.get("out_ids") or []):
            return None
        return it

    def focus_box(self, it):
        fo = self.focus(it)
        if fo:
            return (fo[0] - 0.05, fo[1] - 0.05, 0.1, 0.1)
        fs = self.faces(it)
        return max(fs, key=lambda f: f["box"][2] * f["box"][3])["box"] if fs else None

    def month_thumbs(self, u):
        ym = u.get("ym")
        blur = self.P.get("blur") or {}
        its = [it for v in self.P["slides"] if v["kind"] in ("single", "collage") for it in v["items"]
               if it["id"] not in blur and datetime.datetime.fromisoformat(it["date"]).timetuple()[:2] == tuple(ym)]
        tdir = os.path.join(core.work_dir(self.folder), "thumbs")
        out = []
        for it in its[:: max(1, len(its) // 24)][:24]:
            p = os.path.join(tdir, it["uid"] + ".jpg")
            im = cv2.imdecode(np.fromfile(p, np.uint8), cv2.IMREAD_COLOR) if os.path.exists(p) else None
            if im is not None:
                out.append(im)
        return out or self.thumbs()

    def slide_scene(self, u, k, dur, still=False):
        ctx, th = self.ctx, self.ctx.th
        W, H = ctx.W, ctx.H
        if u["kind"] == "month":
            lines = [("big", u["label"])] + ([("sub", u["sub"])] if u.get("sub") else [])
            ov = (ctx.th["ending_overlay"][0], min(0.82, ctx.th["ending_overlay"][1]))
            return Montage(ctx, self.month_thumbs(u), lines, dur, ov, panel=ctx.th["bg"] in ("paper", "notebook"))
        if u["kind"] == "text":
            t = [x.strip() for x in core.fill_template(u.get("text") or "", "", self.extra).strip().split("\n")]
            if th.get("cards"):
                return self.compose_text(t[0], [x for x in t[1:] if x], dur, self.deco_key(u), zlib.crc32(u["key"].encode("utf-8")) & 0xff)
            ov = (th["ending_overlay"][0], min(0.82, th["ending_overlay"][1]))
            return Montage(ctx, self.thumbs(), [("title", t[0])] + [("sub", x) for x in t[1:] if x], dur, ov, panel=th["bg"] in ("paper", "notebook"))
        it = u["items"][0]
        if u["kind"] == "clip":
            c, start = self.cfg(it), u["in"]
            fr = core.video_frame(self.path(it), start, 1600)
            if fr is None:
                fr = np.zeros((720, 1280, 3), np.uint8)
            fr = looks.turn(fr, c)
            lut = build_lut(fr, st_enh(self.style), th["grade"])
            full = th["full"] and not is_mismatch(it, W, H, c)
            if still:
                return ClipStill(ctx, self.path(it), start, dur, lut, th["grade"], full, fr, c)
            return Clip(ctx, self.path(it), start, dur, lut, th["grade"], full, fr, c, u["spd"])
        if u["kind"] == "single" and u.get("card"):
            return self.compose_madecard(u, dur, k)
        if th.get("story") and u["kind"] == "single" and not u.get("first_in_group"):
            return self.compose_fit(u, dur, k)
        if th.get("cards") and u["kind"] in ("single", "collage"):
            return self.compose_kids(u, dur, k)
        if u["kind"] == "single":
            if th["full"] and not is_mismatch(it, W, H, self.cfg(it)):
                img = self.load(it, int(max(W, H) * 1.5))
                return KenBurns(ctx, img, self.focus_box(it), dur, zin=k % 2 == 0)
            img = self.load(it, int(max(W, H) * 1.2))
            return self.compose_single(img, dur, k, self.caption(u))
        return self.compose_collage(u, dur, k)

    def deco_key(self, u):
        st = self.style.get("deco") or "auto"
        if st != "auto" and st in kcards.DECO:
            return st
        gk = (self.pr.get("groups", {}).get("deco", {}) or {}).get(u.get("group"))
        if gk in kcards.DECO:
            return gk
        src = u["items"] or [it for x in self.P["slides"] if x.get("group") == u.get("group") for it in x["items"]]
        d = datetime.datetime.fromisoformat(src[0]["date"])
        return kcards.deco_for(u.get("group_label", ""), d.month, d.day)

    def look(self, gid):
        return ((self.pr.get("groups", {}) or {}).get("look", {}) or {}).get(gid) or {}

    def label_color(self):
        return self.style.get("label_color") or ""

    def label_shape(self, u=None, role="card"):
        """제목 이름표 모양: 활동별로 고른 것 → 전체 설정 → 자동(활동마다 돌아가며)."""
        if u is not None:
            o = self.look(u.get("group")).get("shape")
            if o:
                return o
        st = self.style.get("label_shape") or "auto"
        if st != "auto":
            return st
        if u is None:
            return {"title": "cloud", "ending": "cloud", "thennow": "ribbon"}.get(role, "cloud")
        order = []
        for x in self.P["slides"]:
            g = x.get("group")
            if g not in order:
                order.append(g)
        i = order.index(u.get("group")) if u.get("group") in order else 0
        return kcards.auto_shape(i)

    def act_pic(self, u):
        """활동 그림: 활동별로 고른 것('' = 없음) → 활동 이름으로 자동."""
        if self.style.get("act_pics") is False:
            return None
        o = self.look(u.get("group"))
        if "pic" in o:
            return o["pic"] or None
        p = actpics.pick(u.get("group_label") or "")
        if not p:       # 이름으로 못 찾으면 AI가 사진 보고 추천한 이름으로
            for n in (self.pr.get("ai_names", {}) or {}).get(u.get("group"), []):
                p = actpics.pick(n)
                if p:
                    break
        return p

    def card_title(self, u):
        t = u.get("group_label") or ""
        return t

    def compose_kids(self, u, dur, k):
        """꾸미기 카드: 구름 배너(활동 이름) + 둥근 액자 + 계절 장식 + 말풍선."""
        ctx = self.ctx
        W, H = ctx.W, ctx.H
        Z = ctx.Z(1.05)
        cw, ch = int(W * Z), int(H * Z)
        key = self.deco_key(u)
        seed = zlib.crc32(u["items"][0]["path"].encode("utf-8")) & 0xffff
        comp = kcards.background(cw, ch, key, seed)
        U = min(cw, ch) / 1080
        ox, oy = (cw - W) / 2, (ch - H) / 2
        portrait = H > W
        banner = kcards.title_banner(self.card_title(u), key, W, H, ctx.tf if ctx.tf.endswith(".ttf") else "Jua-Regular.ttf",
                                     1.0, self.label_shape(u), self.label_color())
        by = oy + H * 0.012
        area_top = by + banner.height * 0.97          # 이름표가 사진을 덮지 않게
        area_bot = oy + H * (0.965 if not portrait else 0.93)
        ax0, ax1 = ox + W * (0.05 if not portrait else 0.05), ox + W * (0.95 if not portrait else 0.95)
        aw, ah = ax1 - ax0, area_bot - area_top
        items = u["items"]
        imgs = [self.load(it, 1280 if W >= 1200 else 900) for it in items]
        if len(items) == 1:
            im = imgs[0]
            s0 = min(aw * 0.96 / im.shape[1], ah * 0.96 / im.shape[0])
            w, h = int(im.shape[1] * s0), int(im.shape[0] * s0)
            crop = cv2.resize(im, (w, h), interpolation=cv2.INTER_AREA)
            card = framed(ctx, crop, "round", None, 0)
            paste_rgba(comp, card, ax0 + aw / 2 - card.width / 2, area_top + ah / 2 - card.height / 2)
        else:
            margin = int(min(W, H) * 0.012)
            rects, perm = layout_cells(len(items), [im.shape[1] / im.shape[0] for im in imgs], int(aw), int(ah), margin,
                                       int(u.get("lay", 0) or 0))
            for cell, j in zip(rects, perm):
                x, y, w, h = cell
                crop = face_crop(imgs[j], self.faces(items[j]), w, h, self.focus(items[j]))
                card = framed(ctx, crop, "round", None, 0)
                paste_rgba(comp, card, ax0 + x + w / 2 - card.width / 2, area_top + y + h / 2 - card.height / 2)
        # 활동 그림: 이름표 왼쪽에 (자리가 없으면 왼쪽 아래 큰 자리에)
        ap, apos, skip = self.act_pic(u), None, None
        if ap:
            bx0 = ox + (W - banner.width) / 2
            sz = int(min(banner.height * 1.15, 210 * U))
            spr = actpics.sticker(ap, sz)
            if spr is not None:
                cxp = bx0 - spr.width * 0.22
                if cxp - spr.width / 2 >= ox + W * 0.01:
                    apos, skip = (spr, cxp - spr.width / 2, by + banner.height * 0.5 - spr.height / 2), 2
                else:
                    spr = actpics.sticker(ap, int(200 * U))
                    apos, skip = (spr, ox + W * 0.075 - spr.width / 2, oy + H * (0.86 if not portrait else 0.93) - spr.height / 2), 0
        # AI로 오린 아이 스티커 (설치돼 있고 미리 만들어 둔 것만) → 오른쪽 아래 자리
        kid = None
        cc = cutout_candidate(self.data, u)
        if cc:
            cp = os.path.join(core.work_dir(self.folder), "cutout", cc[0]["uid"] + ".png")
            if os.path.exists(cp):
                rgba = cv2.imdecode(np.fromfile(cp, np.uint8), cv2.IMREAD_UNCHANGED)
                if rgba is not None and rgba.shape[2] == 4:
                    kid = kid_sticker(rgba, int(min(W, H) * (0.30 if not portrait else 0.22)))
        # 장식 스티커 (네 모서리)
        for j, (name, size, sx, sy) in enumerate(kcards.sticker_slots(key, W, H, seed)):
            if j == skip or (kid is not None and j == 1):
                continue
            sp = kcards.sticker(name, size)
            paste_rgba(comp, sp, ox + sx - sp.width / 2, oy + sy - sp.height / 2)
        # 제목 배너 (가운데 위)
        paste_rgba(comp, banner, ox + (W - banner.width) / 2, by)
        if apos:
            paste_rgba(comp, *apos)
        if kid is not None:
            paste_rgba(comp, kid, ox + W * (0.985 if not portrait else 0.98) - kid.width, oy + H * 0.995 - kid.height)
        cap = self.caption(u)
        if cap:
            bb = kcards.bubble(cap, key, W, H, ctx.bf if ctx.bf.endswith(".ttf") else "Jua-Regular.ttf")
            bx = ox + W * (0.975 if not portrait else 0.97) - bb.width
            byy = area_top + ah * (0.06 if not portrait else 0.02)
            paste_rgba(comp, bb, bx, byy)
        sc = ZoomComp(ctx, comp, dur, zin=k % 2 == 0, drift=(0, 0))
        sc.cap_baked = True
        sc.no_chapter = True
        return sc

    def compose_fit(self, u, dur, k):
        """카드+사진: 사진은 자르지 않고 크게, 둘레는 사진에서 뽑은 어울리는 색 + 귀여운 자막."""
        ctx = self.ctx
        W, H = ctx.W, ctx.H
        Z = ctx.Z(1.04)
        cw, ch = int(W * Z), int(H * Z)
        ox, oy = (cw - W) / 2, (ch - H) / 2
        it = u["items"][0]
        img = self.load(it, int(max(W, H) * 1.2))
        pal = kcards.palette(img)
        seed = zlib.crc32(it["path"].encode("utf-8")) & 0xffff
        comp = kcards.soft_bg(cw, ch, pal, seed)
        cap = self.caption(u)
        pill = kcards.cute_caption(cap, W, H, ctx.bf if ctx.bf.endswith(".ttf") else "Jua-Regular.ttf", pal) if cap else None
        m = min(W, H) * 0.045
        aw = W - 2 * m
        ah = H - 2 * m - (pill.height * 0.55 if pill is not None else 0)
        f = fit(img, int(aw), int(ah))
        card = framed(ctx, f, "round", None, 0)
        py = oy + m + (ah - f.shape[0]) / 2
        paste_rgba(comp, card, ox + W / 2 - card.width / 2, py + f.shape[0] / 2 - card.height / 2)
        if pill is not None:
            y = min(oy + H - m * 0.6 - pill.height, py + f.shape[0] - pill.height * 0.45)
            paste_rgba(comp, pill, ox + (W - pill.width) / 2, y)
        sc = ZoomComp(ctx, comp, dur, zin=k % 2 == 0, drift=(0, 0))
        sc.cap_baked = True
        sc.no_chapter = True
        return sc

    def season_key(self, title=""):
        ms = [datetime.datetime.fromisoformat(it["date"]) for u in self.P["slides"] for it in u["items"]]
        if not ms:
            return "rainbow"
        mm = max(set((d.month for d in ms)), key=lambda x: sum(1 for d in ms if d.month == x))
        st = self.style.get("deco") or "auto"
        if st != "auto" and st in kcards.DECO:
            return st
        return kcards.deco_for(title, mm, 15)

    def compose_text(self, title, body, dur, key, seed=0, pics=()):
        """글자가 주인공인 카드: 이름표 제목 + 하얀 종이에 여러 줄 (줄이 많으면 글자를 줄여서 모두 넣음)"""
        ctx = self.ctx
        W, H = ctx.W, ctx.H
        Z = ctx.Z(1.04)
        cw, ch = int(W * Z), int(H * Z)
        ox, oy = (cw - W) / 2, (ch - H) / 2
        comp = kcards.background(cw, ch, key, seed)
        portrait = H > W
        tf = ctx.tf if ctx.tf.endswith(".ttf") else "Jua-Regular.ttf"
        bf = ctx.bf if ctx.bf.endswith(".ttf") else "Jua-Regular.ttf"
        banner = kcards.title_banner(title, key, W, H, tf, 1.35 if len(body) < 5 else 1.1, self.label_shape(None, "ending"), self.label_color())
        for name, size, sx, sy in kcards.sticker_slots(key, W, H, 5 + seed % 7):
            sp = kcards.sticker(name, int(size * 1.1))
            paste_rgba(comp, sp, ox + sx - sp.width / 2, oy + sy - sp.height / 2)
        gap = H * 0.035
        room = H * (0.9 if not portrait else 0.8) - banner.height - gap
        paper = None
        if body:
            px, py = ctx.S(54), ctx.S(38)
            for size in (52, 47, 42, 37, 33, 29, 25, 22, 19):
                st = Stack(bf, ctx.S(size))
                ls = [x for b in body for x in wrap(b, st, W * (0.72 if not portrait else 0.78))]
                t, _ = text_image([(x, st, (88, 64, 50, 255)) for x in ls], line_gap=0.42, pad=0)
                if t.height + py * 2 <= room:
                    break
            paper = pill(t, (255, 253, 248, 238), px, py, radius=ctx.S(34), shadow=True, U=ctx.U)
        total = banner.height + (gap + paper.height if paper is not None else 0)
        y = oy + (H - total) / 2
        paste_rgba(comp, banner, ox + (W - banner.width) / 2, y)
        if paper is not None:
            paste_rgba(comp, paper, ox + (W - paper.width) / 2, y + banner.height + gap)
        sc = ZoomComp(ctx, comp, dur, zin=False, drift=(0, 0))
        sc.cap_baked = sc.no_chapter = True
        return sc

    def compose_title(self, lines, dur, ending=False):
        """오프닝·마무리 카드: 계절 장식 배경 + 큰 구름 제목 + 사진 몇 장 + 스티커."""
        ctx = self.ctx
        W, H = ctx.W, ctx.H
        Z = ctx.Z(1.04)
        cw, ch = int(W * Z), int(H * Z)
        ox, oy = (cw - W) / 2, (ch - H) / 2
        texts = [t for kd, t in lines if kd != "gap" and t.strip()]
        title = texts[0] if texts else ""
        rest = texts[1:]
        key = self.season_key(title)
        if ending and len(rest) > 2:            # 길게 쓴 인사말은 사진 대신 글로 (줄이 빠지지 않게)
            return self.compose_text(title, rest, dur, key, 23)
        comp = kcards.background(cw, ch, key, 11 if not ending else 23)
        portrait = H > W
        font = ctx.tf if ctx.tf.endswith(".ttf") else "Jua-Regular.ttf"
        banner = kcards.title_banner(title, key, W, H, font, 1.35, self.label_shape(None, "ending" if ending else "title"), self.label_color())
        # 사진 (대표 사진이 있으면 한 장 크게, 없으면 3장 기울여서)
        cov = None if ending else self.cover_item()
        if cov is not None:
            pics = [self.load(cov, 1280)]
        else:
            pool = [u["items"][0] for u in self.P["slides"] if u["kind"] == "single" and not u.get("card")]
            pool = [it for it in pool if it["id"] not in (self.P.get("blur") or {})]
            if ending:
                pool = pool[::-1]
            npic = 3 if W / H >= 1.3 else 4
            step = max(1, len(pool) // npic)
            pics = [self.load(it, 900) for it in pool[::step][:npic]]
        band_top = oy + H * (0.30 if not portrait else 0.26)
        band_top = max(band_top, oy + H * (0.03 if not portrait else 0.06) + banner.height + H * 0.03)   # 이름표 아래로
        band_bot = oy + H * (0.80 if not portrait else 0.74)
        bh = band_bot - band_top
        if len(pics) == 1:
            f = fit(pics[0], int(W * 0.62), int(bh))
            card = framed(ctx, f, "round", None, 0)
            paste_rgba(comp, card, ox + W / 2 - card.width / 2, band_top + bh / 2 - card.height / 2)
        elif pics:
            n = len(pics)
            rots = [-6, 4, 5, -4]
            if W / H >= 1.3:          # 가로: 한 줄로 3장
                cell = (W * 0.86) / n
                pos = [(ox + W * 0.07 + cell * (j + 0.5), band_top + bh / 2 + (j % 2) * H * 0.02) for j in range(n)]
                side = int(min(cell * 0.9, bh * 0.92))
            else:                     # 정사각형·세로: 2×2
                band_top = oy + H * (0.255 if not portrait else 0.17)
                band_top = max(band_top, oy + H * (0.03 if not portrait else 0.06) + banner.height + H * 0.015)   # 제목에 사진이 가리지 않게
                band_bot = oy + H * (0.845 if not portrait else 0.86)
                bh = band_bot - band_top
                side = int(min(W * (0.37 if not portrait else 0.44), bh * 0.44))
                pos = [(ox + W * (0.3 if j % 2 == 0 else 0.7) + (j // 2) * W * 0.02, band_top + bh * (0.26 if j < 2 else 0.74))
                       for j in range(n)]
            for j, im in enumerate(pics):
                f = cover(im, side, side)
                card = framed(ctx, f, "round", None, rots[j % 4])
                cx, cy = pos[j]
                paste_rgba(comp, card, cx - card.width / 2, cy - card.height / 2)
        for name, size, sx, sy in kcards.sticker_slots(key, W, H, 5 if not ending else 9):
            sp = kcards.sticker(name, int(size * 1.1))
            paste_rgba(comp, sp, ox + sx - sp.width / 2, oy + sy - sp.height / 2)
        paste_rgba(comp, banner, ox + (W - banner.width) / 2, oy + H * (0.03 if not portrait else 0.06))
        if rest:
            pill = kcards.cute_caption("  ".join(rest[:2]) if not ending else " ".join(rest[:2]), W, H,
                                       ctx.bf if ctx.bf.endswith(".ttf") else "Jua-Regular.ttf", None, key)
            paste_rgba(comp, pill, ox + (W - pill.width) / 2, oy + H * (0.95 if not portrait else 0.9) - pill.height)
        sc = ZoomComp(ctx, comp, dur, zin=not ending, drift=(0, 0))
        sc.cap_baked = True
        sc.no_chapter = True
        return sc

    def compose_thennow(self, tn, dur):
        """1년 모음: 처음 단체 사진과 마지막 단체 사진을 나란히 — '우리 이만큼 자랐어요'"""
        ctx = self.ctx
        W, H = ctx.W, ctx.H
        Z = ctx.Z(1.04)
        cw, ch = int(W * Z), int(H * Z)
        ox, oy = (cw - W) / 2, (ch - H) / 2
        key = self.season_key("")
        comp = kcards.background(cw, ch, key, 31)
        font = ctx.tf if ctx.tf.endswith(".ttf") else "Jua-Regular.ttf"
        banner = kcards.title_banner("우리 이만큼 자랐어요!", key, W, H, font, 1.15, self.label_shape(None, "thennow"), self.label_color())
        land = W / H >= 1.15
        top = max(oy + H * (0.27 if land else 0.24), oy + H * 0.035 + banner.height + H * 0.015)
        bot = oy + H * (0.86 if land else 0.9)
        pics = [(self.load(tn["a"], 1400), tn["la"], -3), (self.load(tn["b"], 1400), tn["lb"], 3)]
        pills = []
        for j, (img, lab, rot) in enumerate(pics):
            if land:
                aw, ah = W * 0.42, (bot - top) * 0.8
                cx = ox + W * (0.27 if j == 0 else 0.73)
                cy = top + (bot - top) * 0.45
            else:
                aw, ah = W * 0.86, (bot - top) * 0.39
                cx = ox + W / 2
                cy = top + (bot - top) * (0.21 if j == 0 else 0.71)
            f = fit(img, int(aw), int(ah))
            card = framed(ctx, f, "round", None, rot)
            paste_rgba(comp, card, cx - card.width / 2, cy - card.height / 2)
            pill = kcards.cute_caption(lab + (" 처음 만난 날" if j == 0 else " 지금 우리"), W, H, font, None, key)
            pills.append((pill, cx - pill.width / 2, cy + f.shape[0] / 2 - pill.height * 0.3))
        for pill, px, py in pills:          # 이름표는 사진을 다 붙인 뒤에 — 다음 사진에 가리지 않게
            paste_rgba(comp, pill, px, py)
        if land:
            arrow = kcards.sticker("heart", int(min(W, H) * 0.09))
            paste_rgba(comp, arrow, ox + W / 2 - arrow.width / 2, top + (bot - top) * 0.45 - arrow.height / 2)
        paste_rgba(comp, banner, ox + (W - banner.width) / 2, oy + H * 0.035)
        sc = ZoomComp(ctx, comp, dur, zin=True, drift=(0, 0))
        sc.cap_baked = True
        sc.no_chapter = True
        return sc

    def face_square(self, c, side):
        """아이 얼굴을 가운데 둔 네모 사진 (어깨까지 보이게)"""
        img = self.photo(c["it"], 1600)
        ih, iw = img.shape[:2]
        bx = c["box"]
        s = int(min(max(bx[2] * iw, bx[3] * ih) * 2.15, iw, ih))
        cx, cy = (bx[0] + bx[2] / 2) * iw, (bx[1] + bx[3] * 0.62) * ih
        x0, y0 = int(min(max(cx - s / 2, 0), iw - s)), int(min(max(cy - s / 2, 0), ih - s))
        crop = img[y0:y0 + s, x0:x0 + s]
        return cv2.resize(crop, (side, side), interpolation=cv2.INTER_AREA if s > side else cv2.INTER_CUBIC)

    def compose_kidtn(self, pg, dur, k):
        """아이별 그때 · 지금: 한 화면에 아이 3~4명, 처음 무렵 얼굴 → 마지막 무렵 얼굴"""
        ctx = self.ctx
        W, H = ctx.W, ctx.H
        Z = ctx.Z(1.04)
        cw, ch = int(W * Z), int(H * Z)
        ox, oy = (cw - W) / 2, (ch - H) / 2
        key = self.season_key("")
        comp = kcards.background(cw, ch, key, 47 + k)
        font = ctx.tf if ctx.tf.endswith(".ttf") else "Jua-Regular.ttf"
        banner = kcards.title_banner("그때 그리고 지금", key, W, H, font, 0.8, self.label_shape(None, "thennow"), self.label_color())
        kids = pg["kids"]
        n = len(kids)
        cols = 1 if W / H < 0.95 or n <= 1 else 2
        rows = math.ceil(n / cols)
        top = oy + H * 0.03 + banner.height + H * 0.01
        aw, ah = W * 0.95 / cols, (oy + H * 0.975 - top) / rows
        nst = Stack(font, max(16, int(min(ah * 0.13, aw * 0.075))))
        lst = Stack(font, max(12, int(nst.size * 0.62)))
        ink = kcards.DECO[key]["title"][0] if key in kcards.DECO else (88, 64, 50)
        for i, c in enumerate(kids):
            r_, c_ = divmod(i, cols)
            in_row = min(cols, n - r_ * cols)
            cx = ox + W / 2 + (c_ - (in_row - 1) / 2) * aw
            y0 = top + r_ * ah
            nm, _ = text_image([(c["name"], nst, ink + (255,))], pad=0)
            nm = pill(nm, (255, 255, 255, 240), int(nst.size * 0.7), int(nst.size * 0.22), shadow=True, U=ctx.U)
            gap = aw * 0.035
            side = int(min(aw * 0.44, ah * 0.93 - nm.height * 0.8))
            cy = y0 + nm.height * 0.55 + side / 2
            pics = ([(c["a"], c["la"], -1)] if c["a"] else []) + [(c["b"], c["lb"], 1 if c["a"] else 0)]
            for src, lab, pos in pics:
                card = framed(ctx, self.face_square(src, side), "round", None, 0)
                px = cx + pos * (side + gap) / 2
                paste_rgba(comp, card, px - card.width / 2, cy - card.height / 2)
                li, _ = text_image([(lab, lst, (255, 255, 255, 255))], pad=0)
                li = pill(li, (60, 44, 36, 190), int(lst.size * 0.55), int(lst.size * 0.2), U=ctx.U)
                paste_rgba(comp, li, px - li.width / 2, cy + side / 2 - li.height * 1.12)
            if c["a"]:
                ht = kcards.sticker("heart", int(side * 0.24))
                paste_rgba(comp, ht, cx - ht.width / 2, cy - ht.height / 2)
            paste_rgba(comp, nm, cx - nm.width / 2, y0 - nm.height * 0.08)
        paste_rgba(comp, banner, ox + (W - banner.width) / 2, oy + H * 0.02)
        sc = ZoomComp(ctx, comp, dur, zin=True, drift=(0, 0))
        sc.cap_baked = True
        sc.no_chapter = True
        return sc

    def compose_madecard(self, u, dur, k):
        """GPT 등으로 이미 꾸민 카드: 자르지 않고 화면에 꽉 맞춰서."""
        ctx = self.ctx
        W, H = ctx.W, ctx.H
        Z = ctx.Z(1.04)
        cw, ch = int(W * Z), int(H * Z)
        it = u["items"][0]
        img = self.load(it, int(max(W, H) * 1.2))
        if ctx.th.get("cards"):
            comp = kcards.background(cw, ch, self.deco_key(u), 7)
        else:
            comp = ctx.theme_bg(cw, ch, img)
        f = fit(img, int(W * 0.95), int(H * 0.95))
        card = framed(ctx, f, "round", None, 0)
        paste_rgba(comp, card, (cw - card.width) / 2, (ch - card.height) / 2)
        sc = ZoomComp(ctx, comp, dur, zin=k % 2 == 0, drift=(0, 0))
        sc.cap_baked = True
        sc.no_chapter = True
        return sc

    def compose_single(self, img, dur, k, cap):
        ctx = self.ctx
        W, H = ctx.W, ctx.H
        Z = ctx.Z(1.06)
        cw, ch = int(W * Z), int(H * Z)
        comp = ctx.theme_bg(cw, ch, img)
        kind = ctx.th["frame"] if ctx.th["frame"] in ("round", "polaroid") else "float"
        if kind == "polaroid":
            pw, ph = W * 0.62, H * 0.68
        else:
            pw, ph = W * (0.84 if not ctx.portrait else 0.92), H * (0.8 if not cap else 0.74)
        f = fit(img, int(pw), int(ph))
        rot = ctx.rng.uniform(-2.6, 2.6) if kind == "polaroid" else 0
        card = framed(ctx, f, kind, cap if kind == "polaroid" else None, rot)
        x = (cw - card.width) / 2
        y = (ch - card.height) / 2 - (H * 0.02 if cap and kind != "polaroid" else 0)
        paste_rgba(comp, card, x, y)
        sc = ZoomComp(ctx, comp, dur, zin=k % 2 == 0, drift=(ctx.rng.uniform(-0.02, 0.02), ctx.rng.uniform(-0.015, 0.015)))
        sc.cap_baked = kind == "polaroid"
        return sc

    def compose_collage(self, u, dur, k):
        ctx = self.ctx
        W, H = ctx.W, ctx.H
        Z = ctx.Z(1.05)
        cw, ch = int(W * Z), int(H * Z)
        items = u["items"]
        imgs = [self.load(it, 1280 if ctx.W >= 1200 else 900) for it in items]
        comp = ctx.theme_bg(cw, ch, imgs[0])
        cap = self.caption(u)
        top_extra = ctx.S(40) if u.get("chapter") else 0
        bottom_extra = ctx.S(70) if cap else 0
        margin = int(min(W, H) * 0.075)
        rects, perm = layout_cells(len(items), [im.shape[1] / im.shape[0] for im in imgs], W, H - top_extra - bottom_extra, margin,
                                   int(u.get("lay", 0) or 0))
        frame = ctx.th["frame"]
        kind = "snap" if frame in ("polaroid",) else "round" if frame == "round" else "float"
        offx, offy = (cw - W) / 2, (ch - H) / 2 + top_extra
        rng = random.Random(zlib.crc32(items[0]["path"].encode("utf-8")) & 0xffff)  # 프로세스마다 같은 기울기
        for cell, j in zip(rects, perm):
            x, y, w, h = cell
            crop = face_crop(imgs[j], self.faces(items[j]), w, h, self.focus(items[j]))
            if kind == "snap":
                card = framed(ctx, crop, "snap", None, rng.uniform(-2.2, 2.2))
            elif kind == "round":
                card = framed(ctx, crop, "round", None, 0)
            else:
                card = framed(ctx, crop, "float", None, 0)
            paste_rgba(comp, card, offx + x + w / 2 - card.width / 2, offy + y + h / 2 - card.height / 2)
        return ZoomComp(ctx, comp, dur, zin=k % 2 == 0, drift=(0, 0))


def st_enh(style):
    return style.get("enhance", True)


# ---------------------------------------------------------------- 소리
DUCK = 0.25      # 영상 조각 소리가 나는 동안 노래 크기 (원래의 25%)
DUCK_RAMP = 0.45  # 줄이고 올리는 데 걸리는 시간(초)


def clean_voices(folder, clips):
    """AI(목소리 잡음 줄이기)가 설치돼 있으면 동영상 소리를 깨끗하게 한 사본으로 바꿔 씀. 한 번 만든 건 다시 씀."""
    if not clips:
        return clips
    try:
        import ai
        if not ai.ok("voice"):
            return clips
    except Exception:
        return clips
    d = os.path.join(core.work_dir(folder), "voice")
    os.makedirs(d, exist_ok=True)
    out = []
    for c in clips:
        if c.get("ready"):                      # 따로 넣은 목소리·소리는 그대로
            out.append(c)
            continue
        src = c["len"] * c.get("spd", 1.0)
        key = zlib.crc32(f"{c['path']}|{c['ss']:.2f}|{src:.2f}|{os.path.getmtime(c['path']) if os.path.exists(c['path']) else 0}".encode("utf-8"))
        wav = os.path.join(d, f"{key:08x}.wav")
        try:
            if not os.path.exists(wav):
                ai.denoise(c["path"], c["ss"], src, wav)
            out.append(dict(c, path=wav, ss=0.0))
        except Exception as e:
            print("목소리 잡음 줄이기 실패 (원래 소리로):", e)
            out.append(c)
    return out


def cutout_candidate(data, u):
    """활동 카드(첫 장)에 붙일 '오린 아이 스티커' 후보: 혼자 크게 나온 사진 → (item, 얼굴 상자)"""
    if not u.get("first_in_group") or u.get("kind") not in ("single", "collage"):
        return None
    ids = {it["id"]: it for it in u.get("items", []) if it["kind"] == "photo"}
    faces = {}
    for f in data.get("faces", []):
        if f["item"] in ids:
            faces.setdefault(f["item"], []).append(f)
    best = None
    for iid, fs in faces.items():
        if len(fs) != 1:
            continue
        a = fs[0]["box"][2] * fs[0]["box"][3]
        if a >= 0.02 and (best is None or a > best[0]):
            best = (a, ids[iid], fs[0]["box"])
    return (best[1], best[2]) if best else None


def kid_sticker(rgba_bgra, height):
    """오린 아이 → 흰 테두리 + 그림자 스티커 (PIL RGBA)"""
    h0, w0 = rgba_bgra.shape[:2]
    s = height / h0
    im = cv2.resize(rgba_bgra, (max(1, int(w0 * s)), max(1, int(h0 * s))), interpolation=cv2.INTER_AREA)
    a = im[:, :, 3]
    pad = max(6, int(height * 0.06))
    A = cv2.copyMakeBorder(a, pad, pad, pad, pad, cv2.BORDER_CONSTANT, value=0)
    k = max(5, int(height * 0.045)) | 1
    dil = cv2.dilate((A > 100).astype(np.uint8) * 255, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k)))
    dil = cv2.GaussianBlur(dil, (3, 3), 0)
    out = Image.new("RGBA", (A.shape[1], A.shape[0] + pad // 2), (0, 0, 0, 0))
    sh = np.zeros((A.shape[0], A.shape[1], 4), np.uint8)
    sh[..., :3] = (70, 50, 40)
    sh[..., 3] = (cv2.GaussianBlur(dil, (0, 0), max(2, height * 0.015)) * 0.3).astype(np.uint8)
    out.alpha_composite(Image.fromarray(sh), (0, pad // 2))
    wt = np.zeros_like(sh)
    wt[..., :3] = 255
    wt[..., 3] = dil
    out.alpha_composite(Image.fromarray(wt))
    body = cv2.cvtColor(im, cv2.COLOR_BGRA2RGBA)
    out.alpha_composite(Image.fromarray(body), (pad, pad))
    return out


def duck_expr(clips):
    """노래 볼륨 식: 영상 조각 구간에서만 부드럽게 DUCK까지 내려갔다가 다시 올라옴."""
    if not clips:
        return None
    r = DUCK_RAMP
    terms = [f"clip((t-{c['at'] - r:.3f})/{r},0,1)*clip(({c['at'] + c['len'] + r * 0.4:.3f}-t)/{r},0,1)" for c in clips]
    env = terms[0]
    for tm in terms[1:]:
        env = f"max({env},{tm})"
    return f"1-{1 - DUCK:.2f}*{env}"


def build_audio(P, out_path, total, clips=None):
    tr = P["tracks"]
    clips = clips or []
    if not tr and not clips:
        return None
    cmd = [audio.ffmpeg_exe(), "-y", "-hide_banner", "-loglevel", "error"]
    for t in tr:
        cmd += ["-i", t["wav"]]
    for c in clips:
        cmd += ["-ss", f"{c['ss']:.3f}", "-t", f"{c['len'] * c.get('spd', 1.0) + 0.1:.3f}", "-i", c["path"]]
    parts = []
    for k, t in enumerate(tr):
        L = max(0.5, t["length"])
        fo = min(t["fade_out"], L * 0.5)
        delay = int(t["tl_start"] * 1000)
        parts.append(f"[{k}:a]atrim=start={t['src_start']:.3f}:duration={L:.3f},asetpts=PTS-STARTPTS,volume={t.get('gain', 1.0):.3f},"
                     f"afade=t=in:st=0:d={t['fade_in']:.2f},afade=t=out:st={max(0, L - fo):.3f}:d={fo:.2f},"
                     f"adelay={delay}|{delay}[s{k}]")
    n = len(tr)
    if n:
        mix = "".join(f"[s{k}]" for k in range(n))
        de = duck_expr(clips)
        duck = f",volume='{de}':eval=frame" if de else ""
        parts.append(f"{mix}amix=inputs={n}:normalize=0:dropout_transition=0{duck}[music]")
    else:
        parts.append(f"anullsrc=r=44100:cl=stereo,atrim=0:{total:.3f}[music]")
    for j, c in enumerate(clips):
        L = c["len"]
        d = int(c["at"] * 1000)
        parts.append(f"[{n + j}:a]aresample=44100,aformat=channel_layouts=stereo,{'atempo=%g,' % c['spd'] if c.get('spd', 1.0) != 1.0 else ''}atrim=0:{L:.3f},asetpts=PTS-STARTPTS,"
                     f"highpass=f=90,volume={c['gain']:.1f}dB,afade=t=in:st=0:d=0.25,afade=t=out:st={max(0, L - 0.5):.3f}:d=0.5,"
                     f"adelay={d}|{d}[c{j}]")
    cm = "".join(f"[c{j}]" for j in range(len(clips)))
    fc = ";".join(parts) + f";[music]{cm}amix=inputs={1 + len(clips)}:normalize=0:dropout_transition=0,atrim=0:{total:.3f},alimiter=limit=0.95[out]"
    cmd += ["-filter_complex", fc, "-map", "[out]", "-c:a", "aac", "-b:a", "160k", "-ar", "44100", out_path]
    r = subprocess.run(cmd, capture_output=True, creationflags=NOWIN)
    if r.returncode != 0:
        raise RuntimeError("노래 합치기 실패: " + r.stderr.decode("utf-8", "ignore")[-300:])
    return out_path


QUALITY3 = {  # 크기 배율, crf, 최대 비트레이트(kbps) — kakao: 파일 300MB 이하
    "kakao": (1.0, 21, 4300),
    "high": (1.0, 19, None),
    "small": (2 / 3, 23, 2200),
}


def render_workers():
    v = os.environ.get("YC_RENDER_WORKERS")
    if v:
        return max(1, int(v))
    return max(1, min(4, (os.cpu_count() or 2) // 2))


_NV = None


def nvenc_ok():
    """그래픽카드(NVIDIA) 영상 인코더를 쓸 수 있는지 한 번만 시험해 본다."""
    global _NV
    if _NV is None:
        _NV = False
        if not os.environ.get("YC_NO_NVENC"):
            try:
                r = subprocess.run([audio.ffmpeg_exe(), "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=black:s=256x256:r=30:d=0.3",
                                    "-frames:v", "5", "-c:v", "h264_nvenc", "-f", "null", "-"],
                                   capture_output=True, timeout=20, creationflags=0x08000000 if os.name == "nt" else 0)
                _NV = r.returncode == 0
            except Exception:
                _NV = False
    return _NV


def encoder_name():
    return "GPU (NVENC)" if nvenc_ok() else "CPU (x264)"


def _encode_cmd(W, H, crf, maxrate, out_path, nframes, audio_path=None, total=None, audio_ss=0.0):
    cmd = [audio.ffmpeg_exe(), "-y", "-hide_banner", "-loglevel", "error",
           "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-"]
    if audio_path:
        if audio_ss > 0:
            cmd += ["-ss", f"{audio_ss:.3f}", "-i", audio_path, "-map", "0:v", "-map", "1:a", "-c:a", "aac", "-b:a", "160k"]
        else:
            cmd += ["-i", audio_path, "-map", "0:v", "-map", "1:a", "-c:a", "copy"]
    if nvenc_ok():      # RTX 그래픽카드: 빠르고 CPU는 사진 합성에 씀
        cmd += ["-c:v", "h264_nvenc", "-preset", "p5", "-tune", "hq", "-rc", "vbr", "-cq", str(crf), "-b:v", "0",
                "-profile:v", "high", "-pix_fmt", "yuv420p"]
    else:
        cmd += ["-c:v", "libx264", "-preset", "veryfast", "-crf", str(crf), "-pix_fmt", "yuv420p"]
    if maxrate:
        cmd += ["-maxrate", f"{maxrate}k", "-bufsize", f"{maxrate * 2}k"]
    cmd += ["-frames:v", str(nframes)]
    if total:
        cmd += ["-t", f"{total:.3f}"]
    cmd += ["-movflags", "+faststart", out_path]
    return cmd


def _settings(pr, P, quality, preview):
    scale, crf, maxrate = QUALITY3.get(quality, QUALITY3["kakao"])
    if preview:
        scale, crf, maxrate = 2 / 3, 24, None
    total = P["total"]
    if maxrate:  # 길이가 길어도 300MB 안 넘게
        maxrate = int(min(maxrate, 285 * 8 * 1000 / max(60.0, total) - 170))
    return scale, crf, maxrate


def _frame_loop(B, ctx, f0, f1, total, sink, tick=None, cancel=None, t_origin=0.0):
    """프레임 f0~f1을 만들어 sink(bytes)로 보냄. 다음 장면은 옆 스레드에서 미리 만들어 둠."""
    from concurrent.futures import ThreadPoolExecutor
    ex = ThreadPoolExecutor(1)
    futs = {}

    def want(i):
        if 0 <= i < len(B.scenes) and i not in futs:
            futs[i] = ex.submit(B.build, i)

    def get(i):
        want(i)
        want(i + 1)
        want(i + 2)
        for k in [k for k in futs if k < i - 1]:
            f = futs.pop(k)
            try:
                sc = f.result()
                if isinstance(sc, Clip):
                    sc.close()
            except Exception:
                pass
        return futs[i].result()
    try:
        last = (None, None)
        grainy = ctx.th["grade"] == "film"          # 필름 입자는 매번 바뀌므로 그대로 다시 쓰지 않음
        for k in range(f0, f1):
            if cancel and k % 10 == 0 and cancel():
                raise InterruptedError
            t = k / FPS
            i = int(np.searchsorted(B.starts, t, side="right") - 1)
            sc, u = get(i), t - B.starts[i] + FADE
            nxt = B.starts[i + 1] if i + 1 < len(B.scenes) else None
            fading = nxt is not None and t >= nxt - FADE
            g = min(1.0, (t - t_origin) / (0.8 if t_origin == 0 else 0.4), (total - t) / 1.8)
            key = None if (fading or grainy or g < 1.0) else sc.still_key(u)
            if key is not None and last[0] == (i, key):
                sink(last[1])
                if tick and k % 15 == 0:
                    tick(k - f0)
                continue
            fr = sc.frame(u)
            if fading:
                fr = looks.blend(B.trans(i + 1), fr, get(i + 1).frame(t - nxt + FADE), (t - (nxt - FADE)) / FADE)
            ctx.gi = (k // 3) % 12 * 3  # 필름 입자: 프레임 번호로 고정
            fr = ctx.finish(fr)
            if g < 1.0:
                fr = cv2.convertScaleAbs(fr, alpha=max(0.0, g))
            buf = np.ascontiguousarray(fr).data
            last = ((i, key), buf) if key is not None else (None, None)
            sink(buf)
            if tick and k % 15 == 0:
                tick(k - f0)
    finally:
        for f in futs.values():
            try:
                sc = f.result()
                if isinstance(sc, Clip):
                    sc.close()
            except Exception:
                pass
        ex.shutdown(wait=False)


def _run_encoder(cmd, frames_fn):
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=NOWIN)
    try:
        frames_fn(proc.stdin.write)
        proc.stdin.close()
        err = proc.stderr.read().decode("utf-8", "ignore")
        if proc.wait() != 0:
            raise RuntimeError("인코딩 실패: " + err[-400:])
    except BaseException:
        try:
            proc.stdin.close()
        except Exception:
            pass
        proc.kill()
        raise


def render_segment(folder, data, pr, P, quality, preview, f0, f1, out_path, prog_path, cancel_path):
    """작업 프로세스에서 프레임 구간 하나를 영상 파일로."""
    scale, crf, maxrate = _settings(pr, P, quality, preview)
    ctx = Ctx(pr["style"], scale, P.get("aspect"))
    B = Builder3(folder, data, pr, P, ctx)
    total = P["total"]

    def tick(n):
        try:
            with open(prog_path, "w") as f:
                f.write(str(n))
        except Exception:
            pass
    cancel = lambda: os.path.exists(cancel_path)
    _run_encoder(_encode_cmd(ctx.W, ctx.H, crf, maxrate, out_path, f1 - f0),
                 lambda w: _frame_loop(B, ctx, f0, f1, total, w, tick, cancel))
    tick(f1 - f0)
    return out_path


def render3(folder, data, pr, P, out_path, quality="kakao", preview=False, progress=None, cancel=None, pool=None,
            preview_from=None):
    if P.get("empty") or not P["slides"]:
        raise RuntimeError("영상에 넣을 사진이 없어요")
    scale, crf, maxrate = _settings(pr, P, quality, preview)
    ctx = Ctx(pr["style"], scale, P.get("aspect"))
    B = Builder3(folder, data, pr, P, ctx)
    total = P["total"]
    if preview and preview_from is not None:   # 고른 화면부터 20초
        i0 = max(1, min(len(B.scenes) - 1, int(preview_from) + 1))
        t0 = max(0.0, float(B.starts[i0]) - 0.6)
        t1 = min(total, t0 + 20.0)
        f0 = int(round(t0 * FPS))
        nfr = int((t1 - t0) * FPS)
        wav = None
        cs = clean_voices(folder, B.clip_sounds() + B.voice_sounds())
        if P["tracks"] or cs:
            wav = out_path + ".audio.m4a"
            build_audio(P, wav, t1 + 0.5, cs)
        try:
            _run_encoder(_encode_cmd(ctx.W, ctx.H, crf, maxrate, out_path, nfr, wav, t1 - t0, audio_ss=t0),
                         lambda w: _frame_loop(B, ctx, f0, f0 + nfr, t1, w,
                                               (lambda n: progress(n, nfr)) if progress else None, cancel, t_origin=t0))
        finally:
            if wav and os.path.exists(wav):
                os.remove(wav)
        return {"seconds": round(t1 - t0, 1), "slides": 0, "path": out_path,
                "mb": round(os.path.getsize(out_path) / 1e6, 1), "workers": 1}
    if preview:
        total = min(total, float(B.starts[min(8, len(B.starts) - 1)]) + FADE)
    nframes = int(total * FPS)
    W, H = ctx.W, ctx.H
    wav = None
    cs = clean_voices(folder, B.clip_sounds() + B.voice_sounds())
    if P["tracks"] or cs:
        wav = out_path + ".audio.m4a"
        build_audio(P, wav, total, cs)
    nw = 1 if preview or total < 60 else render_workers()
    tmpdir = out_path + ".parts"

    def single():
        _run_encoder(_encode_cmd(W, H, crf, maxrate, out_path, nframes, wav, total),
                     lambda w: _frame_loop(B, ctx, 0, nframes, total, w,
                                           (lambda n: progress(n, nframes)) if progress else None, cancel))
    try:
        if nw <= 1:
            single()
        else:
            try:
                # 장면 경계에서 구간을 나눠 여러 프로세스가 동시에 만들고 이어붙이기
                import concurrent.futures as cf, multiprocessing as mp, time as _t
                os.makedirs(tmpdir, exist_ok=True)
                bounds_f = [int(round(s * FPS)) for s in B.starts[1:]]
                cuts = [0]
                for k in range(1, nw):
                    target = nframes * k / nw
                    c = min(bounds_f, key=lambda b: abs(b - target)) if bounds_f else int(target)
                    if cuts[-1] + FPS * 5 < c < nframes - FPS * 5:
                        cuts.append(c)
                cuts.append(nframes)
                segs = []
                for k in range(len(cuts) - 1):
                    segs.append((cuts[k], cuts[k + 1], os.path.join(tmpdir, f"part{k}.mp4"),
                                 os.path.join(tmpdir, f"prog{k}.txt")))
                cancel_path = os.path.join(tmpdir, "cancel")
                own = pool is None
                ex = pool or cf.ProcessPoolExecutor(max_workers=len(segs), mp_context=mp.get_context("spawn"))
                try:
                    futs = [ex.submit(render_segment, folder, data, pr, P, quality, preview, a, b, o, pp, cancel_path)
                            for a, b, o, pp in segs]
                    while True:
                        done = all(f.done() for f in futs)
                        n = 0
                        for a, b, o, pp in segs:
                            try:
                                n += int(open(pp).read() or 0)
                            except Exception:
                                pass
                        if progress:
                            progress(min(n, nframes), nframes)
                        if cancel and cancel():
                            open(cancel_path, "w").close()
                        if done:
                            break
                        _t.sleep(0.5)
                    for f in futs:
                        f.result()
                    if cancel and cancel():
                        raise InterruptedError
                finally:
                    if own:
                        ex.shutdown(wait=True)
                lst = os.path.join(tmpdir, "list.txt")
                with open(lst, "w", encoding="utf-8") as f:
                    for a, b, o, pp in segs:
                        f.write("file '" + o.replace("\\", "/").replace("'", "'\\''") + "'\n")
                cmd = [audio.ffmpeg_exe(), "-y", "-hide_banner", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst]
                if wav:
                    cmd += ["-i", wav, "-map", "0:v", "-map", "1:a"]
                cmd += ["-c", "copy", "-t", f"{total:.3f}", "-movflags", "+faststart", out_path]
                r = subprocess.run(cmd, capture_output=True, creationflags=NOWIN)
                if r.returncode != 0:
                    raise RuntimeError("영상 이어붙이기 실패: " + r.stderr.decode("utf-8", "ignore")[-300:])
            except (InterruptedError, KeyboardInterrupt):
                raise
            except Exception as e:
                if cancel and cancel():
                    raise InterruptedError
                # 여러 프로세스로 만들기가 안 되는 PC(보안 프로그램 등): 한 프로세스로 다시
                print("나눠 만들기 실패, 한 번에 만들어요:", repr(e)[:300])
                import shutil
                shutil.rmtree(tmpdir, ignore_errors=True)
                single()
    except BaseException:
        try:
            os.remove(out_path)
        except Exception:
            pass
        raise
    finally:
        if wav and os.path.exists(wav):
            try:
                os.remove(wav)
            except Exception:
                pass
        if os.path.isdir(tmpdir):
            import shutil
            shutil.rmtree(tmpdir, ignore_errors=True)
    return {"seconds": total, "slides": len(P["slides"]), "path": out_path, "mb": round(os.path.getsize(out_path) / 1e6, 1),
            "workers": nw}


def still3(folder, data, pr, P, which, width=900, index=None, sample_caption="여기에 사진 설명이 들어가요", bare=False):
    """정지 화면 (JPEG bytes). which: intro / slide / credits / message. bare: 올려놓은 글자·스티커 없이"""
    bw, bh = ASPECTS.get(P.get("aspect") or pr["style"].get("aspect"), ASPECTS["16:9"])
    ctx = Ctx(pr["style"], width / max(bw, bh), P.get("aspect"))
    B = Builder3(folder, data, pr, P, ctx)
    kinds = [s[0] for s in B.scenes]
    if which == "slide":
        sample = index is None              # 꾸미기 탭의 본보기 화면
        if index is None:
            index = next((k for k, u in enumerate(P["slides"]) if u["kind"] == "collage" and u.get("chapter")),
                         next((k for k, u in enumerate(P["slides"]) if u["kind"] == "collage"), 0))
        index = min(max(0, index), len(P["slides"]) - 1)
        i = index + 1
        dur = B.scenes[i][2]
        u = P["slides"][index]
        if sample and pr["style"].get("captions_on", True) and not u.get("caption"):
            u = dict(u, caption=sample_caption)     # 본보기 글씨는 이 그림에만 (진짜 구성은 건드리지 않음)
        sc = B.moved_scene(u, index, dur, still=True)
        if u.get("chapter") and not getattr(sc, "no_chapter", False):
            sc.add(ctx.chapter_layer(*u["chapter"]), FADE * 0.6, dur - 0.05, ctx.S(10))
        cap = B.caption(u)
        if cap and not getattr(sc, "cap_baked", False):
            sc.add(ctx.caption_layer(cap, pal=getattr(sc, "pal", None)), FADE + 0.3, dur - 0.1, ctx.S(16))
        if not bare:
            B.put_marks(sc, u, dur)
        fr = sc.frame(FADE + dur * 0.55)
    else:
        if which not in kinds:
            which = "intro"
        i = kinds.index(which) + (min(index or 0, kinds.count(which) - 1) if which == "kidtn" else 0)
        fr = B.build(i).frame(B.scenes[i][2] - 0.2 + FADE * 0.5)
    fr = ctx.finish(fr)
    return cv2.imencode(".jpg", fr, [cv2.IMWRITE_JPEG_QUALITY, 85])[1].tobytes()


def slide_thumb(folder, data, pr, P, index, width=480):
    """구성 화면 썸네일 (움직임·글자 없이 합성 결과만)."""
    bw, bh = ASPECTS.get(P.get("aspect") or pr["style"].get("aspect"), ASPECTS["16:9"])
    ctx = Ctx(pr["style"], width / max(bw, bh), P.get("aspect"))
    B = Builder3(folder, data, pr, P, ctx)
    u = P["slides"][index]
    sc = B.moved_scene(u, index, u["dur"], still=True)
    B.put_marks(sc, u, u["dur"])
    fr = ctx.finish(sc.frame(FADE + u["dur"] * (0.3 if u["kind"] not in ("text", "month") else 0.8)))
    return cv2.imencode(".jpg", fr, [cv2.IMWRITE_JPEG_QUALITY, 80])[1].tobytes()


def safe_name(s):
    return re.sub(r'[\\/:*?"<>|]', "", s).strip() or "영상"

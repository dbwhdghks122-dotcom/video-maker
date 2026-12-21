"""꾸미기 카드: 구름 배너 제목 + 계절·행사 장식 + 둥근 액자 + 말풍선 (GPT로 꾸미던 카드를 자동으로).

그림은 전부 코드로 그려서 PC 안에서만 만든다. 스티커는 한 번 그린 뒤 캐시."""
import math, random, zlib
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFilter
from textkit import Stack, wrap

SS = 3  # 스티커 슈퍼샘플

# ---------------------------------------------------------------- 장식 세트
DECO = {
    # 배경 위·아래 색, 제목 글자 색들, 무늬, 스티커
    "christmas": dict(bg=((236, 247, 239), (255, 246, 236)), title=[(214, 48, 49), (34, 139, 84), (226, 140, 16)],
                      line=(214, 48, 49), pattern="star", stickers=["tree", "gift", "star", "star"], ground="snow"),
    "snow": dict(bg=((222, 238, 253), (244, 249, 255)), title=[(37, 99, 180), (226, 72, 140), (58, 140, 222)],
                 line=(120, 170, 230), pattern="flake", stickers=["snowman", "flake", "flake", "mitten"], ground="snow"),
    "autumn": dict(bg=((255, 238, 218), (255, 250, 238)), title=[(214, 96, 32), (156, 92, 40), (200, 62, 62)],
                   line=(230, 150, 80), pattern="dot", stickers=["leaf", "acorn", "leaf2", "acorn"], ground="leaves"),
    "rainbow": dict(bg=((222, 241, 255), (250, 252, 240)), title=[(236, 64, 100), (246, 136, 28), (40, 168, 90), (60, 120, 220), (150, 80, 210)],
                    line=(120, 190, 240), pattern="dot", stickers=["rainbow", "sun", "flower", "flower"], ground="grass"),
    "party": dict(bg=((255, 232, 242), (244, 236, 255)), title=[(230, 70, 140), (120, 90, 220), (30, 150, 220)],
                  line=(240, 150, 190), pattern="heart", stickers=["balloons", "cake", "heart", "star"], ground=None, bunting=True),
    "summer": dict(bg=((216, 242, 255), (255, 251, 232)), title=[(20, 140, 220), (240, 120, 40), (20, 170, 150)],
                   line=(110, 190, 235), pattern="dot", stickers=["sun", "flower", "heart", "star"], ground="waves"),
    "spring": dict(bg=((236, 248, 226), (255, 248, 238)), title=[(236, 90, 120), (90, 170, 70), (246, 150, 40)],
                   line=(160, 210, 120), pattern="dot", stickers=["flower", "sun", "flower", "heart"], ground="grass"),
}
DECO_LABEL = {"christmas": "크리스마스", "snow": "겨울", "autumn": "가을", "rainbow": "무지개", "party": "생일·파티",
              "summer": "여름", "spring": "봄"}
KEYWORDS = [
    ("christmas", ["크리스마스", "성탄", "트리", "산타", "루돌프", "캐롤"]),
    ("party", ["생일", "파티", "축하", "잔치", "발표회", "졸업"]),
    ("snow", ["눈", "썰매", "겨울", "얼음", "스케이트", "장갑"]),
    ("autumn", ["고구마", "허수아비", "낙엽", "가을", "단풍", "밤 ", "도토리", "김장", "추석", "감"]),
    ("rainbow", ["무지개", "색깔", "알록달록", "풍선", "색안경", "물감", "미술"]),
    ("summer", ["물놀이", "여름", "수박", "바다", "수영", "비눗방울"]),
    ("spring", ["꽃", "봄", "나비", "새싹", "텃밭", "소풍"]),
]


def deco_for(title, month, day=15):
    t = title or ""
    for key, words in KEYWORDS:
        if any(w.strip() in t for w in words):
            return key
    if month == 12 and day >= 10:
        return "christmas"
    if month in (12, 1, 2):
        return "snow"
    if month in (3, 4, 5):
        return "spring"
    if month in (6, 7, 8):
        return "summer"
    return "autumn"


# ---------------------------------------------------------------- 스티커 (코드로 그림)
def _star_pts(cx, cy, r, n=5, inner=0.48, rot=-90):
    pts = []
    for i in range(n * 2):
        a = math.radians(rot + i * 180 / n)
        rr = r if i % 2 == 0 else r * inner
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    return pts


def _draw(name, d, s):
    """s×s 캔버스에 그림. 선 두께는 s 비율."""
    lw = max(2, int(s * 0.03))
    dark = (90, 60, 40)
    c = s / 2
    if name == "star":
        d.polygon(_star_pts(c, c * 1.04, s * 0.46), fill=(255, 205, 50), outline=(220, 150, 20), width=lw)
        d.ellipse([c - s * .18, c - s * .02, c - s * .1, c + s * .06], fill=dark)
        d.ellipse([c + s * .1, c - s * .02, c + s * .18, c + s * .06], fill=dark)
        d.arc([c - s * .1, c, c + s * .1, c + s * .14], 20, 160, fill=dark, width=lw)
    elif name == "heart":
        r = s * 0.22
        d.ellipse([c - 2 * r, s * .22, c, s * .22 + 2 * r], fill=(255, 110, 150))
        d.ellipse([c, s * .22, c + 2 * r, s * .22 + 2 * r], fill=(255, 110, 150))
        d.polygon([(c - 2 * r + s * .01, s * .22 + r * 1.25), (c + 2 * r - s * .01, s * .22 + r * 1.25), (c, s * .9)], fill=(255, 110, 150))
        d.ellipse([c - r * 1.3, s * .3, c - r * .8, s * .36], fill=(255, 220, 230))
    elif name == "flake":
        col = (110, 170, 235)
        for k in range(6):
            a = math.radians(k * 60)
            x2, y2 = c + math.cos(a) * s * .44, c + math.sin(a) * s * .44
            d.line([(c, c), (x2, y2)], fill=col, width=lw * 2)
            for f in (0.55, 0.78):
                bx, by = c + math.cos(a) * s * .44 * f, c + math.sin(a) * s * .44 * f
                for da in (-50, 50):
                    b = a + math.radians(da)
                    d.line([(bx, by), (bx + math.cos(b) * s * .12, by + math.sin(b) * s * .12)], fill=col, width=lw * 2)
        d.ellipse([c - s * .06, c - s * .06, c + s * .06, c + s * .06], fill=col)
    elif name == "tree":
        g1, g2 = (46, 150, 80), (32, 120, 64)
        for k, (yy, ww) in enumerate([(0.22, 0.3), (0.42, 0.4), (0.62, 0.48)]):
            d.polygon([(c, s * (yy - 0.12)), (c - s * ww / 2 * 1.4 / 1.4 - s * .05 * k, s * (yy + 0.2)), (c + s * ww / 2 + s * .05 * k, s * (yy + 0.2))],
                      fill=g1 if k % 2 == 0 else g2)
        d.rectangle([c - s * .06, s * .82, c + s * .06, s * .95], fill=(140, 90, 50))
        d.polygon(_star_pts(c, s * .1, s * .09), fill=(255, 205, 50))
        rnd = random.Random(3)
        for _ in range(7):
            yy = rnd.uniform(.3, .78)
            half = (yy - .1) * 0.42
            x = c + rnd.uniform(-half, half) * s
            col = rnd.choice([(230, 60, 60), (255, 200, 40), (80, 140, 240), (255, 255, 255)])
            d.ellipse([x - s * .035, yy * s - s * .035, x + s * .035, yy * s + s * .035], fill=col)
    elif name == "gift":
        d.rectangle([s * .14, s * .4, s * .86, s * .9], fill=(230, 70, 80))
        d.rectangle([s * .1, s * .3, s * .9, s * .44], fill=(240, 90, 96))
        d.rectangle([c - s * .07, s * .3, c + s * .07, s * .9], fill=(255, 210, 60))
        d.ellipse([c - s * .26, s * .12, c, s * .32], outline=(255, 210, 60), width=lw * 2)
        d.ellipse([c, s * .12, c + s * .26, s * .32], outline=(255, 210, 60), width=lw * 2)
    elif name == "snowman":
        d.ellipse([s * .2, s * .42, s * .8, s * .96], fill=(255, 255, 255), outline=(170, 200, 230), width=lw)
        d.ellipse([s * .3, s * .16, s * .7, s * .54], fill=(255, 255, 255), outline=(170, 200, 230), width=lw)
        d.rectangle([s * .32, s * .03, s * .68, s * .1], fill=(60, 60, 80))
        d.rectangle([s * .38, s * -.1, s * .62, s * .08], fill=(60, 60, 80))
        d.ellipse([s * .4, s * .28, s * .45, s * .33], fill=dark)
        d.ellipse([s * .55, s * .28, s * .6, s * .33], fill=dark)
        d.polygon([(c, s * .36), (c + s * .16, s * .39), (c, s * .41)], fill=(245, 140, 40))
        d.rectangle([s * .3, s * .5, s * .7, s * .57], fill=(220, 60, 70))
        d.rectangle([s * .58, s * .5, s * .66, s * .7], fill=(220, 60, 70))
    elif name == "mitten":
        d.rounded_rectangle([s * .25, s * .2, s * .72, s * .78], radius=s * .2, fill=(80, 140, 230))
        d.ellipse([s * .12, s * .38, s * .38, s * .6], fill=(80, 140, 230))
        d.rectangle([s * .25, s * .72, s * .72, s * .9], fill=(255, 255, 255))
    elif name in ("leaf", "leaf2"):
        col = (236, 120, 40) if name == "leaf" else (214, 70, 50)
        pts = _star_pts(c, c * .95, s * .44, n=5, inner=0.62)
        d.polygon(pts, fill=col)
        d.line([(c, c * .95), (c, s * .97)], fill=(150, 80, 40), width=lw * 2)
        for k in range(5):
            a = math.radians(-90 + k * 72)
            d.line([(c, c * .95), (c + math.cos(a) * s * .3, c * .95 + math.sin(a) * s * .3)], fill=(255, 190, 120), width=lw)
    elif name == "acorn":
        d.ellipse([s * .26, s * .34, s * .74, s * .94], fill=(196, 130, 70))
        d.pieslice([s * .18, s * .16, s * .82, s * .62], 180, 360, fill=(130, 84, 46))
        d.rectangle([c - s * .03, s * .06, c + s * .03, s * .2], fill=(110, 70, 40))
    elif name == "sun":
        for k in range(12):
            a = math.radians(k * 30)
            d.line([(c + math.cos(a) * s * .3, c + math.sin(a) * s * .3), (c + math.cos(a) * s * .47, c + math.sin(a) * s * .47)], fill=(255, 190, 40), width=lw * 3)
        d.ellipse([c - s * .3, c - s * .3, c + s * .3, c + s * .3], fill=(255, 214, 60))
        d.ellipse([c - s * .13, c - s * .08, c - s * .07, c - s * .01], fill=dark)
        d.ellipse([c + s * .07, c - s * .08, c + s * .13, c - s * .01], fill=dark)
        d.arc([c - s * .12, c - s * .04, c + s * .12, c + s * .16], 20, 160, fill=dark, width=lw)
        d.ellipse([c - s * .24, c + s * .02, c - s * .15, c + s * .08], fill=(255, 150, 120))
        d.ellipse([c + s * .15, c + s * .02, c + s * .24, c + s * .08], fill=(255, 150, 120))
    elif name == "rainbow":
        cols = [(240, 80, 90), (250, 150, 50), (255, 210, 60), (90, 190, 100), (80, 150, 235), (150, 100, 210)]
        for k, col in enumerate(cols):
            r = s * (.46 - k * .055)
            d.pieslice([c - r, s * .62 - r, c + r, s * .62 + r], 180, 360, fill=col)
        r = s * (.46 - 6 * .055)
        d.pieslice([c - r, s * .62 - r, c + r, s * .62 + r], 180, 360, fill=(0, 0, 0, 0))
        for cx in (s * .14, s * .86):
            for dx, dy, rr in ((0, 0, .12), (-.09, .04, .09), (.09, .04, .09)):
                d.ellipse([cx + s * dx - s * rr, s * .64 + s * dy - s * rr, cx + s * dx + s * rr, s * .64 + s * dy + s * rr], fill=(255, 255, 255))
    elif name == "flower":
        cols = [(255, 140, 170), (255, 180, 70), (170, 140, 240)]
        col = cols[zlib.crc32(name.encode()) % 3]
        for k in range(6):
            a = math.radians(k * 60)
            px, py = c + math.cos(a) * s * .2, c * .8 + math.sin(a) * s * .2
            d.ellipse([px - s * .15, py - s * .15, px + s * .15, py + s * .15], fill=col)
        d.ellipse([c - s * .12, c * .8 - s * .12, c + s * .12, c * .8 + s * .12], fill=(255, 220, 70))
        d.line([(c, c * .8 + s * .2), (c, s * .98)], fill=(80, 170, 80), width=lw * 2)
        d.ellipse([c, s * .74, c + s * .22, s * .84], fill=(90, 180, 90))
    elif name == "balloons":
        for x, y, col in ((.3, .3, (255, 110, 140)), (.62, .22, (100, 170, 255)), (.5, .44, (255, 200, 60))):
            d.line([(s * x, s * (y + .18)), (s * .48, s * .98)], fill=(150, 150, 150), width=lw)
            d.ellipse([s * (x - .16), s * (y - .2), s * (x + .16), s * (y + .18)], fill=col)
            d.ellipse([s * (x - .09), s * (y - .13), s * (x - .04), s * (y - .05)], fill=(255, 255, 255))
    elif name == "cake":
        d.rounded_rectangle([s * .14, s * .55, s * .86, s * .92], radius=s * .05, fill=(255, 190, 200))
        d.rounded_rectangle([s * .22, s * .36, s * .78, s * .58], radius=s * .05, fill=(255, 236, 214))
        for k in range(5):
            x = s * (.2 + k * .15)
            d.ellipse([x - s * .05, s * .51, x + s * .05, s * .61], fill=(255, 255, 255))
        for x in (.35, .5, .65):
            d.rectangle([s * x - s * .02, s * .18, s * x + s * .02, s * .36], fill=(120, 170, 255))
            d.ellipse([s * x - s * .035, s * .08, s * x + s * .035, s * .2], fill=(255, 190, 40))


_SPR = {}


def sticker(name, size):
    """스티커 한 장 (흰 테두리 + 그림자). RGBA PIL"""
    key = (name, int(size))
    if key in _SPR:
        return _SPR[key]
    n = int(size) * SS
    pad = int(n * 0.12)
    im = Image.new("RGBA", (n + pad * 2, n + pad * 2), (0, 0, 0, 0))
    inner = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    _draw(name, ImageDraw.Draw(inner), n)
    im.alpha_composite(inner, (pad, pad))
    a = im.split()[3]
    ow = max(3, int(n * 0.05)) | 1
    outline = a.filter(ImageFilter.MaxFilter(ow)).filter(ImageFilter.MaxFilter(ow))
    base = Image.new("RGBA", im.size, (0, 0, 0, 0))
    sh = Image.new("RGBA", im.size, (60, 40, 30, 0))
    sh.putalpha(outline.point(lambda v: v * 0.28))
    sh = sh.filter(ImageFilter.GaussianBlur(n * 0.02))
    base.alpha_composite(sh, (0, int(n * 0.025)))
    wl = Image.new("RGBA", im.size, (255, 255, 255, 0))
    wl.putalpha(outline)
    base.alpha_composite(wl)
    base.alpha_composite(im)
    out = base.resize((base.width // SS, base.height // SS), Image.LANCZOS)
    _SPR[key] = out
    return out


# ---------------------------------------------------------------- 배경
def background(w, h, key, seed=0):
    dc = DECO[key]
    top, bot = np.array(dc["bg"][0][::-1], np.float32), np.array(dc["bg"][1][::-1], np.float32)
    g = np.linspace(0, 1, h, dtype=np.float32)[:, None, None]
    img = (top * (1 - g) + bot * g).astype(np.uint8)
    img = np.repeat(img, w, axis=1)
    pil = Image.fromarray(cv2.cvtColor(img, cv2.COLOR_BGR2RGB)).convert("RGBA")
    lay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    rnd = random.Random(seed)
    U = min(w, h) / 1080
    pat = dc["pattern"]
    for _ in range(int(w * h / (110 * 110 * U * U))):
        x, y = rnd.uniform(0, w), rnd.uniform(0, h)
        r = rnd.uniform(5, 13) * U
        col = (255, 255, 255, rnd.randint(90, 170))
        if pat == "star":
            d.polygon(_star_pts(x, y, r * 1.3), fill=(255, 236, 160, rnd.randint(80, 150)))
        elif pat == "heart":
            d.ellipse([x - r, y - r, x, y], fill=(255, 255, 255, 110)); d.ellipse([x, y - r, x + r, y], fill=(255, 255, 255, 110))
            d.polygon([(x - r, y - r / 2), (x + r, y - r / 2), (x, y + r)], fill=(255, 255, 255, 110))
        elif pat == "flake":
            for k in range(3):
                a = math.radians(k * 60)
                d.line([(x - math.cos(a) * r, y - math.sin(a) * r), (x + math.cos(a) * r, y + math.sin(a) * r)], fill=col, width=max(1, int(2 * U)))
        else:
            d.ellipse([x - r * .5, y - r * .5, x + r * .5, y + r * .5], fill=col)
    gr = dc.get("ground")
    if gr:
        col = {"snow": (255, 255, 255, 235), "grass": (170, 220, 140, 220), "leaves": (246, 200, 150, 200), "waves": (150, 210, 245, 200)}[gr]
        for k, amp in enumerate((0.05, 0.035)):
            pts = [(0, h)]
            ph = rnd.uniform(0, 6)
            for x in range(0, w + 20, 20):
                pts.append((x, h * (0.93 - k * 0.025) + math.sin(x / w * 6.3 * (1.5 + k) + ph) * h * amp * 0.5))
            pts.append((w, h))
            c2 = col if k == 0 else tuple(list(col[:3]) + [int(col[3] * 0.55)])
            d.polygon(pts, fill=c2)
    if dc.get("bunting"):
        cols = [(255, 120, 150), (255, 200, 70), (120, 190, 255), (150, 220, 140), (190, 150, 240)]
        n = 14
        for side in (0, 1):
            for k in range(n // 2):
                t0 = k / n + side * 0.5
                x0, x1 = w * t0, w * (t0 + 1 / n)
                sag = lambda t: h * 0.012 + math.sin((t - side * 0.5) * 2 * math.pi) * h * 0.03
                y0, y1 = sag(t0), sag(t0 + 1 / n)
                d.polygon([(x0, y0), (x1, y1), ((x0 + x1) / 2, (y0 + y1) / 2 + h * 0.07)], fill=cols[(k + side) % len(cols)] + (230,))
    pil.alpha_composite(lay)
    return cv2.cvtColor(np.asarray(pil.convert("RGB")), cv2.COLOR_RGB2BGR)


# ---------------------------------------------------------------- 구름 배너 + 알록달록 제목
def _cloud_mask(w, h, scale=2, bumps=True):
    W, H = w * scale, h * scale
    m = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(m)
    r = H * 0.36
    d.rounded_rectangle([r * 0.4, H * 0.18, W - r * 0.4, H * 0.86], radius=H * 0.3, fill=255)
    if bumps:
        n = max(3, int(W / (r * 1.5)))
        for k in range(n):
            x = r * 0.9 + (W - r * 1.8) * k / max(1, n - 1)
            rr = r * (0.78 if k % 2 else 0.95)
            d.ellipse([x - rr, H * 0.3 - rr, x + rr, H * 0.3 + rr], fill=255)
            rr2 = r * (0.6 if k % 2 == 0 else 0.7)
            d.ellipse([x - rr2, H * 0.76 - rr2, x + rr2, H * 0.76 + rr2], fill=255)
    return m.resize((w, h), Image.LANCZOS)


def _pill_dashes(d, x0, y0, x1, y1, dash, gap, fill, width):
    """알약 모양 둘레를 따라 바느질 점선."""
    r = (y1 - y0) / 2
    cxl, cxr, cy = x0 + r, x1 - r, (y0 + y1) / 2
    L1 = cxr - cxl
    per = 2 * L1 + 2 * math.pi * r

    def pt(s):
        s %= per
        if s < L1:
            return cxl + s, y0
        s -= L1
        if s < math.pi * r:
            a = -math.pi / 2 + s / r
            return cxr + math.cos(a) * r, cy + math.sin(a) * r
        s -= math.pi * r
        if s < L1:
            return cxr - s, y1
        s -= L1
        a = math.pi / 2 + s / r
        return cxl + math.cos(a) * r, cy + math.sin(a) * r
    n = max(8, int(per / (dash + gap)))
    step = per / n
    for k in range(n):
        s0 = k * step
        pts = [pt(s0 + dash * t / 4) for t in range(5)]
        d.line(pts, fill=fill, width=width, joint="curve")


LABEL_SHAPES = [("cloud", "구름"), ("ribbon", "리본"), ("scallop", "꽃잎 테두리"), ("stitch", "바느질 알약"),
                ("bubble", "말풍선"), ("tape", "마스킹테이프"), ("wood", "나무 팻말"), ("marker", "형광펜")]
LABEL_COLORS = [("", "계절 색"), ("pink", "분홍"), ("peach", "살구"), ("butter", "노랑"), ("mint", "민트"), ("sky", "하늘"), ("lilac", "보라")]
_LC = {"pink": (244, 140, 170), "peach": (246, 160, 110), "butter": (240, 185, 60), "mint": (100, 190, 165),
       "sky": (110, 170, 235), "lilac": (170, 140, 225)}
AUTO_SHAPES = ["cloud", "ribbon", "scallop", "stitch", "bubble", "tape", "wood", "marker"]


def _mx(a, b, t):
    return tuple(int(a[i] * (1 - t) + b[i] * t) for i in range(3))


def label_pal(key, color=""):
    dc = DECO.get(key) or DECO["rainbow"]
    if color in _LC:
        acc = _LC[color]
        deep = _mx(acc, (70, 50, 40), 0.55)
    else:
        acc = tuple(dc["line"])
        deep = _mx(tuple(dc["title"][0]), (78, 54, 42), 0.38)
    return {"acc": acc, "deep": deep, "light": _mx(acc, (255, 255, 255), 0.58), "soft": _mx(acc, (255, 255, 255), 0.32)}


def auto_shape(seed):
    return AUTO_SHAPES[int(seed) % len(AUTO_SHAPES)]


def title_banner(title, key, W, H, font="Jua-Regular.ttf", scale=1.0, shape="stitch", color=""):
    """제목 이름표. shape: LABEL_SHAPES 중 하나. 도형마다 효과는 한 가지씩만 — 겹치지 않게.
    둘레에 여백을 넉넉히 둬서 어떤 도형도 잘리지 않음."""
    if shape not in dict(LABEL_SHAPES):
        shape = "stitch"
    pal = label_pal(key, color)
    U = min(W, H) / 1080
    portrait = H > W
    size = int((100 if not portrait else 88) * U * scale)
    max_w = W * min(0.86, (0.6 if not portrait else 0.8) * (1 + (scale - 1) * 0.6))
    extra = {"cloud": 1.9, "ribbon": 3.0, "scallop": 1.8, "stitch": 1.7, "bubble": 1.6, "tape": 1.9, "wood": 1.6, "marker": 0.7}[shape]
    words = (title or "").split()
    text = " ".join(words)
    while True:
        st = Stack(font, size)
        tw = st.width(text)
        if tw + extra * size <= max_w or size < 40 * U:
            break
        size = int(size * 0.92)
    fs = size
    th = st.ascent + st.descent
    if shape == "stitch":
        return _stitch(st, text, tw, th, fs, U, pal)
    SS = 3
    # 몸통 크기(글자 둘레)와 여백(그림자·꼬리·끈·돌기까지)
    if shape == "cloud":
        bw, bh = tw + fs * 1.3, th + fs * 0.8
        r = bh * 0.3
        ml, mr, mt, mb = r * .6, r * .6, r * .55 + 6 * U, r * .55 + bh * .1 + 8 * U
    elif shape == "ribbon":
        bw, bh = tw + fs * 1.2, th + fs * 0.55
        tail = fs * 0.9
        ml = mr = tail - fs * .25
        mt, mb = 6 * U, bh * .26 + 6 * U
    elif shape == "scallop":
        bw, bh = tw + fs * 1.2, th + fs * 0.75
        r = fs * 0.15
        ml = mr = mt = mb = r + 4 * U
    elif shape == "bubble":
        bw, bh = tw + fs * 1.1, th + fs * 0.62
        ml = mr = mt = 6 * U
        mb = fs * 0.5
    elif shape == "tape":
        bw, bh = tw + fs * 1.4, th + fs * 0.6
        ml = mr = fs * .25
        mt = mb = fs * .25
    elif shape == "wood":
        bw, bh = tw + fs * 1.1, th + fs * 0.6
        ml = mr = mb = 6 * U
        mt = fs * 0.62
    else:  # marker
        bw, bh = tw + fs * 0.5, th + fs * 0.2
        ml = mr = mt = mb = 6 * U
    CW, CH = int(bw + ml + mr + 2), int(bh + mt + mb + 2)
    x0, y0 = ml, mt
    cx, cy = x0 + bw / 2, y0 + bh / 2
    big = Image.new("RGBA", (CW * SS, CH * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    S = lambda v: v * SS
    tcol = pal["deep"]
    if shape == "cloud":
        def blob(dy, c):
            d.rounded_rectangle([S(x0), S(y0 + dy), S(x0 + bw), S(y0 + bh + dy)], radius=S(bh / 2), fill=c)
            n = max(2, int((bw - bh) / (bh * 0.55)))
            for k in range(n + 1):
                x = x0 + bh / 2 + k * (bw - bh) / n
                for yy in (y0 + r * .55, y0 + bh - r * .55):
                    d.ellipse([S(x - r), S(yy - r + dy), S(x + r), S(yy + r + dy)], fill=c)
        blob(bh * 0.1, pal["light"] + (255,))           # 효과 하나: 번지지 않는 색 그림자
        blob(0, (255, 255, 255, 255))
    elif shape == "ribbon":
        dark = _mx(pal["acc"], (0, 0, 0), 0.18)
        off = bh * .26
        for sx in (-1, 1):
            xa, xb = cx + sx * (bw / 2 - fs * .25), cx + sx * (bw / 2 + tail - fs * .25)
            d.polygon([(S(xa), S(y0 + off)), (S(xb), S(y0 + off)), (S(xb - sx * fs * .35), S(cy + off)), (S(xb), S(y0 + bh + off)),
                       (S(xa), S(y0 + bh + off))], fill=dark + (255,))
            d.polygon([(S(cx + sx * bw / 2), S(y0 + bh)), (S(cx + sx * (bw / 2 - fs * .25)), S(y0 + bh + off)),
                       (S(cx + sx * (bw / 2 - fs * .25)), S(y0 + bh))], fill=_mx(dark, (0, 0, 0), .25) + (255,))
        d.rectangle([S(x0), S(y0), S(x0 + bw), S(y0 + bh)], fill=pal["acc"] + (255,))
        lum = 0.3 * pal["acc"][0] + 0.59 * pal["acc"][1] + 0.11 * pal["acc"][2]
        tcol = (255, 255, 255) if lum < 205 else pal["deep"]
    elif shape == "scallop":
        per = 2 * (bw + bh)
        n = int(per / (r * 1.7))
        for k in range(n):
            s_ = k * per / n
            if s_ < bw:
                x, y = x0 + s_, y0
            elif s_ < bw + bh:
                x, y = x0 + bw, y0 + s_ - bw
            elif s_ < 2 * bw + bh:
                x, y = x0 + bw - (s_ - bw - bh), y0 + bh
            else:
                x, y = x0, y0 + bh - (s_ - 2 * bw - bh)
            d.ellipse([S(x - r), S(y - r), S(x + r), S(y + r)], fill=pal["light"] + (255,))
        d.rectangle([S(x0), S(y0), S(x0 + bw), S(y0 + bh)], fill=pal["light"] + (255,))
    elif shape == "bubble":
        lw = max(3, fs * .075)
        tx = x0 + bw * 0.28
        tail = [(tx - fs * .22, y0 + bh - lw), (tx + fs * .2, y0 + bh - lw), (tx - fs * .3, y0 + bh + fs * .42)]
        d.polygon([(S(a), S(b)) for a, b in tail], fill=pal["acc"] + (255,))
        d.rounded_rectangle([S(x0), S(y0), S(x0 + bw), S(y0 + bh)], radius=S(bh / 2), fill=pal["acc"] + (255,))
        d.rounded_rectangle([S(x0 + lw), S(y0 + lw), S(x0 + bw - lw), S(y0 + bh - lw)], radius=S(bh / 2 - lw), fill=(255, 255, 255, 255))
        inner = [(tail[0][0] + lw * .9, tail[0][1] - 1), (tail[1][0] - lw * 1.5, tail[1][1] - 1), (tail[2][0] + lw * .9, tail[2][1] - lw * 2.2)]
        d.polygon([(S(a), S(b)) for a, b in inner], fill=(255, 255, 255, 255))
    elif shape == "tape":
        t = Image.new("RGBA", (int(bw * SS) + 4, int(bh * SS) + 4), (0, 0, 0, 0))
        td = ImageDraw.Draw(t)
        zz = fs * .1 * SS
        W2, H2 = bw * SS, bh * SS
        pts = [(zz, 0), (W2 - zz, 0)]
        for k in range(8):
            pts.append((W2 - zz + (zz if k % 2 == 0 else 0), H2 * (k + 1) / 8))
        pts.append((zz, H2))
        for k in range(8):
            pts.append((zz + (-zz if k % 2 == 0 else 0), H2 - H2 * (k + 1) / 8))
        m = Image.new("L", t.size, 0)
        ImageDraw.Draw(m).polygon(pts, fill=235)
        fillc = _mx(pal["acc"], (255, 255, 255), 0.45)
        td.rectangle([0, 0, t.width, t.height], fill=fillc + (255,))
        step = fs * .45 * SS
        k = -int(H2 / step) - 1
        while k * step < W2 + H2:
            x = k * step
            td.line([(x, 0), (x + H2, H2)], fill=_mx(fillc, (255, 255, 255), 0.45) + (255,), width=max(2, int(fs * .1 * SS)))
            k += 1
        t.putalpha(m)
        t = t.rotate(-2.0, expand=True, resample=Image.BICUBIC)
        big.alpha_composite(t, (int(S(cx) - t.width / 2), int(S(cy) - t.height / 2)))
        tcol = _mx(pal["acc"], (40, 40, 40), 0.55)
    elif shape == "wood":
        for sx in (-1, 1):
            d.line([(S(cx + sx * bw * .3), S(y0 + fs * .1)), (S(cx), S(y0 - fs * .5))], fill=(150, 110, 80, 255), width=max(2, int(S(fs * .05))))
        d.ellipse([S(cx - fs * .09), S(y0 - fs * .59), S(cx + fs * .09), S(y0 - fs * .41)], fill=pal["acc"] + (255,))
        d.rounded_rectangle([S(x0), S(y0), S(x0 + bw), S(y0 + bh)], radius=S(fs * .22), fill=(214, 164, 112, 255))
        for k_, (xa, xb) in ((0.16, (0.06, 0.2)), (0.86, (0.76, 0.93)), (0.86, (0.1, 0.16))):
            y = y0 + bh * k_
            d.line([(S(x0 + bw * xa), S(y)), (S(x0 + bw * xb), S(y))], fill=(196, 144, 94, 255), width=max(2, int(S(fs * .04))))
        tcol = (255, 250, 240)
    else:  # marker
        rnd = random.Random(len(text))
        pts = []
        for k in range(30):
            x = x0 + bw * k / 29
            pts.append((S(x), S(y0 + bh * 0.68 + math.sin(k * 0.6) * fs * .03 + rnd.uniform(-1, 1) * fs * .012)))
        d.line(pts, fill=_mx(pal["acc"], (255, 230, 120), 0.45) + (210,), width=int(S(fs * .42)), joint="curve")
        tcol = pal["deep"]
    out = big.resize((CW, CH), Image.LANCZOS)
    d2 = ImageDraw.Draw(out)
    st.draw(d2, cx - tw / 2, _ink_base(st, text, cy + (fs * 0.06 if shape == "marker" else 0)), text, tuple(tcol) + (255,))
    return out


def _ink_base(st, text, cy):
    """글자 잉크(실제 보이는 부분)가 cy 가운데 오도록 하는 기준선."""
    try:
        l, t, r, b = st.fonts[0].getbbox(text or "가", anchor="ls")
        return cy - (t + b) / 2
    except Exception:
        return cy - (st.ascent + st.descent) / 2 + st.ascent


def _stitch(st, text, tw, th, size, U, pal):
    """바느질 알약 (v4.1.1 모양)"""
    pad_y = int(size * 0.42)
    bh = int(th + pad_y * 2)
    pad_x = int(max(size * 0.8, bh * 0.55))
    bw = int(tw + pad_x * 2)
    sp = int(26 * U) + 4
    SS = 3
    out = Image.new("RGBA", (bw + sp * 2, bh + sp * 2), (0, 0, 0, 0))
    m = Image.new("L", out.size, 0)
    ImageDraw.Draw(m).rounded_rectangle([sp, sp, sp + bw, sp + bh], radius=bh / 2, fill=255)
    shc = Image.new("RGBA", out.size, (110, 80, 60, 0)); shc.putalpha(m.point(lambda v: v * 0.18))
    out.alpha_composite(shc.filter(ImageFilter.GaussianBlur(9 * U)), (0, int(7 * U)))
    big = Image.new("RGBA", ((bw + sp * 2) * SS, (bh + sp * 2) * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    line = pal["acc"]
    x0, y0, x1, y1 = sp * SS, sp * SS, (sp + bw) * SS, (sp + bh) * SS
    d.rounded_rectangle([x0, y0, x1, y1], radius=bh * SS / 2, fill=(255, 253, 248, 255), outline=line + (255,), width=max(2, int(3.5 * U * SS)))
    ins = max(4, int(bh * 0.13)) * SS
    _pill_dashes(d, x0 + ins, y0 + ins, x1 - ins, y1 - ins, dash=int(14 * U * SS), gap=int(10 * U * SS),
                 fill=line + (170,), width=max(2, int(2.6 * U * SS)))
    out.alpha_composite(big.resize(out.size, Image.LANCZOS))
    d2 = ImageDraw.Draw(out)
    st.draw(d2, sp + (bw - tw) / 2, _ink_base(st, text, sp + bh / 2), text, pal["deep"] + (255,))
    return out


def label_png(shape, key="rainbow", color="", text="우리 반", px=320):
    """화면 고르기용 작은 미리보기."""
    import io
    im = title_banner(text, key, px * 3, px * 2, "Jua-Regular.ttf", 1.0, shape, color)
    b = io.BytesIO()
    im.save(b, "PNG")
    return b.getvalue()


# ---------------------------------------------------------------- 말풍선
def bubble(text, key, W, H, font="Jua-Regular.ttf", tail="left"):
    dc = DECO[key]
    U = min(W, H) / 1080
    size = int(56 * U)
    st = Stack(font, size)
    mw = min(W, H) * 0.24
    lines = wrap(text, st, mw)[:3]
    if len(lines) == 1 and " " in text.strip() and st.width(text) > mw * 0.7:   # 한 줄로 길면 두 줄로
        words = text.split()
        h_ = (len(words) + 1) // 2
        lines = [" ".join(words[:h_]), " ".join(words[h_:])]
    lh = st.ascent + st.descent
    tw = max(st.width(l) for l in lines)
    th = lh * len(lines) + lh * 0.15 * (len(lines) - 1)
    bw, bh = int(max(tw * 1.35, th * 1.35) + size * 1.2), int(th * 1.35 + size * 1.0)
    sp = int(18 * U)
    tl = int(size * 0.9)
    out = Image.new("RGBA", (bw + sp * 2, bh + tl + sp * 2), (0, 0, 0, 0))
    m = Image.new("L", (out.width * 2, out.height * 2), 0)
    d = ImageDraw.Draw(m)
    d.ellipse([sp * 2, sp * 2, (sp + bw) * 2, (sp + bh) * 2], fill=255)
    tx = (sp + bw * (0.28 if tail == "left" else 0.72)) * 2
    d.polygon([(tx - size, (sp + bh * 0.82) * 2), (tx + size * 0.6, (sp + bh * 0.88) * 2), (tx - size * (1.6 if tail == "left" else -1.6), (sp + bh + tl) * 2)], fill=255)
    m = m.resize(out.size, Image.LANCZOS)
    sh = Image.new("RGBA", out.size, (80, 60, 40, 0)); sh.putalpha(m.point(lambda v: v * 0.25))
    out.alpha_composite(sh.filter(ImageFilter.GaussianBlur(8 * U)), (0, int(6 * U)))
    edge = Image.new("RGBA", out.size, tuple(dc["line"]) + (0,)); edge.putalpha(m.filter(ImageFilter.MaxFilter(max(3, int(7 * U)) | 1)))
    out.alpha_composite(edge)
    body = Image.new("RGBA", out.size, (255, 255, 255, 0)); body.putalpha(m)
    out.alpha_composite(body)
    dd = ImageDraw.Draw(out)
    y = sp + (bh - th) / 2 + st.ascent
    hi = tuple(dc["title"][0])
    for k, l in enumerate(lines):
        x = sp + (bw - st.width(l)) / 2
        st.draw(dd, x, y, l, (hi if k == len(lines) - 1 and len(lines) > 1 else (88, 64, 50)) + (255,))
        y += lh * 1.15
    return out


# ---------------------------------------------------------------- 카드에서 쓸 스티커 위치
def sticker_slots(key, W, H, seed):
    """[(이름, 크기px, x중심, y중심)]"""
    dc = DECO[key]
    U = min(W, H) / 1080
    rnd = random.Random(seed)
    names = dc["stickers"]
    big, small = 210 * U, 120 * U
    if H > W:
        return [(names[0], big, W * 0.15, H * 0.93), (names[1], big * 0.85, W * 0.86, H * 0.94),
                (names[2], small, W * 0.1, H * 0.07), (names[3], small, W * 0.9, H * 0.07)]
    j = lambda a: a + rnd.uniform(-0.012, 0.012)
    return [(names[0], big, W * j(0.075), H * j(0.86)), (names[1], big * 0.82, W * j(0.93), H * j(0.88)),
            (names[2], small, W * j(0.16), H * j(0.1)), (names[3], small * 0.9, W * j(0.84), H * j(0.1))]


# ---------------------------------------------------------------- 사진에 어울리는 색 (흐린 배경 대신)
def _hsv2rgb(h, s, v):
    """h: 0~360, s·v: 0~1 → (r,g,b) 0~255"""
    import colorsys
    r, g, b = colorsys.hsv_to_rgb((h % 360) / 360.0, max(0.0, min(1.0, s)), max(0.0, min(1.0, v)))
    return (int(r * 255), int(g * 255), int(b * 255))


def palette(img):
    """사진의 주된 색 → 파스텔 팔레트. 회색 사진이면 따뜻한 크림색.
    반환: dict(light, mid, deep, hue) (RGB)"""
    small = cv2.resize(img, (48, 48), interpolation=cv2.INTER_AREA)
    hsv = cv2.cvtColor(small, cv2.COLOR_BGR2HSV).reshape(-1, 3).astype(np.float32)
    h, s, v = hsv[:, 0] * 2.0, hsv[:, 1] / 255.0, hsv[:, 2] / 255.0
    w = s * np.clip((v - 0.15) / 0.5, 0, 1) * (1.0 - np.clip((v - 0.97) / 0.03, 0, 1))
    if w.sum() < 48 * 48 * 0.035:          # 색이 거의 없는 사진
        hue, sat = 32.0, 0.5
    else:
        hist = np.zeros(24, np.float32)
        np.add.at(hist, (h / 15).astype(int) % 24, w)
        hist = hist + 0.5 * (np.roll(hist, 1) + np.roll(hist, -1))
        b = int(hist.argmax())
        m = (np.abs(((h - (b * 15 + 7.5)) + 180) % 360 - 180) < 22) & (w > 0)
        ang = np.radians(h[m])
        hue = float(np.degrees(np.arctan2((np.sin(ang) * w[m]).sum(), (np.cos(ang) * w[m]).sum())) % 360)
        sat = float(min(1.0, (s * w).sum() / max(1e-6, w.sum())))
    # 초록·누런 색은 칙칙해 보이기 쉬워서 살짝 밝은 쪽으로
    base_s = 0.16 + 0.12 * sat
    return {"hue": hue,
            "light": _hsv2rgb(hue, base_s, 0.985),
            "mid": _hsv2rgb(hue, base_s + 0.12, 0.95),
            "deep": _hsv2rgb(hue, 0.62, 0.66),
            "accent": _hsv2rgb(hue, 0.42, 0.93)}


def soft_bg(w, h, pal, seed=0):
    """파스텔 그라데이션 + 은은한 물방울 무늬 (BGR)."""
    top = np.array(pal["light"][::-1], np.float32)
    bot = np.array(pal["mid"][::-1], np.float32)
    g = np.linspace(0, 1, h, dtype=np.float32)[:, None, None]
    img = np.repeat((top * (1 - g) + bot * g).astype(np.uint8), w, axis=1)
    lay = img.copy()
    rnd = random.Random(seed)
    U = min(w, h) / 1080
    step = int(78 * U) or 8
    off = rnd.randint(0, step)
    for row, y in enumerate(range(-step + off % step, h + step, step)):
        for x in range(-step + (step // 2 if row % 2 else 0), w + step, step):
            r = int((7 + 3 * ((x // step + row) % 2)) * U) or 2
            cv2.circle(lay, (x, y), r, (255, 255, 255), -1, cv2.LINE_AA)
    cv2.addWeighted(lay, 0.45, img, 0.55, 0, dst=img)
    # 가장자리를 아주 살짝 진하게 (사진에 눈이 가도록)
    yy, xx = np.ogrid[:h, :w]
    vig = ((xx / w - 0.5) ** 2 + (yy / h - 0.5) ** 2).astype(np.float32)
    vig = np.clip(1.0 - vig * 0.22, 0.9, 1.0)[:, :, None]
    return (img.astype(np.float32) * vig).astype(np.uint8)


def cute_caption(text, W, H, font="Jua-Regular.ttf", pal=None, key=None):
    """귀여운 자막: 흰 알약 + 색 테두리 + 하트 스티커. RGBA PIL"""
    U = min(W, H) / 1080
    if pal is not None:
        line, ink = pal["accent"], pal["deep"]
    elif key in DECO:
        line, ink = DECO[key]["line"], DECO[key]["title"][0]
    else:
        line, ink = (255, 170, 190), (200, 70, 110)
    size = int(52 * U)
    st = Stack(font, size)
    lines = wrap(text, st, W * 0.74)[:2]
    lh = st.ascent + st.descent
    tw = max(st.width(l) for l in lines)
    th = lh * len(lines) + lh * 0.12 * (len(lines) - 1)
    pad_x, pad_y = size * 0.95, size * 0.42
    bw, bh = int(tw + pad_x * 2 + size * 0.5), int(th + pad_y * 2)
    sp = int(20 * U)
    stk = sticker("heart", int(size * 1.25))
    out = Image.new("RGBA", (bw + sp * 2 + stk.width // 2, bh + sp * 2 + int(8 * U)), (0, 0, 0, 0))
    x0 = sp + stk.width // 2
    m = Image.new("L", out.size, 0)
    ImageDraw.Draw(m).rounded_rectangle([x0, sp, x0 + bw, sp + bh], radius=bh // 2, fill=255)
    sh = Image.new("RGBA", out.size, (70, 50, 40, 0)); sh.putalpha(m.point(lambda v: v * 0.22))
    out.alpha_composite(sh.filter(ImageFilter.GaussianBlur(7 * U)), (0, int(6 * U)))
    edge = Image.new("RGBA", out.size, tuple(line) + (0,)); edge.putalpha(m.filter(ImageFilter.MaxFilter(max(3, int(9 * U)) | 1)))
    out.alpha_composite(edge)
    body = Image.new("RGBA", out.size, (255, 255, 255, 0)); body.putalpha(m)
    out.alpha_composite(body)
    d = ImageDraw.Draw(out)
    y = sp + (bh - th) / 2 + st.ascent
    for l in lines:
        x = x0 + size * 0.25 + (bw - st.width(l)) / 2
        st.draw(d, x, y, l, tuple(ink) + (255,))
        y += lh * 1.12
    out.alpha_composite(stk, (max(0, x0 - stk.width // 2 - int(4 * U)), max(0, sp + bh // 2 - stk.height // 2 - int(10 * U))))
    return out

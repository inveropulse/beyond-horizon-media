"""Canvas, type, easing and brand chrome shared by every video scene.

Everything is authored in design units on a 1080x1920 canvas and drawn at
SS x that size, then box-downsampled. Pillow's line and ellipse drawing has no
anti-aliasing of its own; drawing at 2x and reducing is what makes the stick
figures and rounded shapes look clean.
"""
from __future__ import annotations

import math
import os
import re
from dataclasses import dataclass
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

W, H = 1080, 1920
FPS = 30
SS = 2  # supersampling factor

# Brand, identical to renderer/src/design.ts
NAVY = (5, 29, 59)
NAVY_LIFT = (10, 43, 84)
NAVY_DEEP = (3, 20, 42)
WHITE = (255, 255, 255)
MUTED = (143, 166, 196)
GREEN = (91, 215, 72)
# One warm colour, used only for "the number you are not proud of".
CORAL = (255, 122, 107)

# Layout. Same anchors as the reel layout in renderer/src/design.ts, plus the
# platform safe area: TikTok and Reels draw captions and buttons over the bottom
# ~400 px and an action rail over the right ~130 px.
MARGIN = 84
RIGHT_KEEPOUT = 30
CONTENT_W = W - MARGIN * 2 - RIGHT_KEEPOUT
LOGO_TOP, LOGO_H = 96, 92
CONTENT_TOP, CONTENT_BOTTOM = 300, 1520
BAR_Y, BAR_H = 1600, 8

# Motion: one entrance for everything (rise 26 px, cubic ease-out, 11 frames).
ENTER = 11
RISE = 26

FONTS = {
    ("display", 600): "poppins-latin-600-normal.woff",
    ("display", 700): "poppins-latin-700-normal.woff",
    ("body", 400): "inter-latin-400-normal.woff",
    ("body", 500): "inter-latin-500-normal.woff",
    ("body", 600): "inter-latin-600-normal.woff",
    ("body", 700): "inter-latin-700-normal.woff",
}


@lru_cache(maxsize=256)
def font(family: str, weight: int, size: float) -> ImageFont.FreeTypeFont:
    path = os.path.join(ROOT, "fonts", FONTS[(family, weight)])
    return ImageFont.truetype(path, max(1, int(round(size * SS))))


# ---------------------------------------------------------------- easing

def clamp(x, lo=0.0, hi=1.0):
    return lo if x < lo else hi if x > hi else x


def ease_out(t):
    t = clamp(t)
    return 1 - (1 - t) ** 3


def ease_in_out(t):
    t = clamp(t)
    return 3 * t * t - 2 * t * t * t


def lerp(a, b, t):
    return a + (b - a) * t


def progress(frame, start, length):
    return clamp((frame - start) / max(1, length))


def enter(frame, start=0):
    """(opacity, dy) for the house entrance starting at `start`."""
    e = ease_out((frame - start) / ENTER)
    op = clamp((frame - start) / (ENTER - 3))
    return op, (1 - e) * RISE


def mix(c1, c2, t):
    return tuple(int(round(lerp(a, b, t))) for a, b in zip(c1, c2))


# ---------------------------------------------------------------- numbers

def rand(n: float) -> str:
    """SA format: R18 400 (space thousands separator, never a comma)."""
    n = int(round(n))
    s = f"{abs(n):,}".replace(",", " ")
    return ("-R" if n < 0 else "R") + s


NBSP = "\u00a0"


def protect(s: str) -> str:
    """Keep 'R18 400' and 'p/m' attached so wrapping never splits an amount."""
    s = re.sub(r"(?<=\d) (?=\d)", NBSP, s)
    return s.replace(" p/m", NBSP + "p/m")


# ---------------------------------------------------------------- canvas

class Canvas:
    """A frame. All coordinates are design units; scaling is internal."""

    def __init__(self, bg=NAVY):
        self.img = Image.new("RGB", (W * SS, H * SS), bg)
        self.d = ImageDraw.Draw(self.img, "RGBA")

    # coordinates
    @staticmethod
    def s(v):
        return v * SS

    def _c(self, color, alpha=1.0):
        a = int(round(255 * clamp(alpha)))
        return (*color[:3], a)

    # primitives
    def rect(self, x, y, w, h, color, alpha=1.0, r=0):
        if w <= 0 or h <= 0 or alpha <= 0:
            return
        box = [self.s(x), self.s(y), self.s(x + w), self.s(y + h)]
        self.d.rounded_rectangle(box, radius=self.s(min(r, w / 2, h / 2)), fill=self._c(color, alpha))

    def outline_rect(self, x, y, w, h, color, alpha=1.0, r=0, width=3):
        box = [self.s(x), self.s(y), self.s(x + w), self.s(y + h)]
        self.d.rounded_rectangle(box, radius=self.s(r), outline=self._c(color, alpha), width=int(self.s(width)))

    def circle(self, cx, cy, r, color, alpha=1.0, width=0):
        box = [self.s(cx - r), self.s(cy - r), self.s(cx + r), self.s(cy + r)]
        if width:
            self.d.ellipse(box, outline=self._c(color, alpha), width=int(self.s(width)))
        else:
            self.d.ellipse(box, fill=self._c(color, alpha))

    def line(self, pts, color, width, alpha=1.0):
        """Polyline with round caps and joints."""
        c = self._c(color, alpha)
        sp = [(self.s(x), self.s(y)) for x, y in pts]
        self.d.line(sp, fill=c, width=int(self.s(width)), joint="curve")
        r = width / 2
        for x, y in (pts[0], pts[-1]):
            self.circle(x, y, r, color, alpha)

    def arc(self, cx, cy, r, start, end, color, width, alpha=1.0):
        box = [self.s(cx - r), self.s(cy - r), self.s(cx + r), self.s(cy + r)]
        self.d.arc(box, start, end, fill=self._c(color, alpha), width=int(self.s(width)))

    def check(self, cx, cy, size, color, width=8, alpha=1.0):
        """A drawn tick (the brand fonts have no check glyph)."""
        self.line(
            [(cx - size * 0.45, cy), (cx - size * 0.12, cy + size * 0.32), (cx + size * 0.5, cy - size * 0.36)],
            color, width, alpha,
        )

    def paste(self, im: Image.Image, x, y, h, alpha=1.0):
        w = im.width * h / im.height
        im2 = im.resize((int(self.s(w)), int(self.s(h))), Image.LANCZOS)
        if alpha < 1:
            a = im2.getchannel("A").point(lambda v: int(v * alpha))
            im2.putalpha(a)
        self.img.paste(im2, (int(self.s(x)), int(self.s(y))), im2)

    # text
    def text(self, x, y, s, fam="display", weight=700, size=80, color=WHITE, alpha=1.0, anchor="la"):
        if alpha <= 0 or not s:
            return
        f = font(fam, weight, size)
        self.d.text((self.s(x), self.s(y)), s.replace(NBSP, " "), font=f, fill=self._c(color, alpha), anchor=anchor)

    def finish(self) -> bytes:
        return self.img.reduce(SS).tobytes()

    def finish_image(self) -> Image.Image:
        return self.img.reduce(SS)


def text_w(s, fam, weight, size):
    return font(fam, weight, size).getlength(s.replace(NBSP, " ")) / SS


# ---------------------------------------------------------------- rich text
# Copy may mark a span *like this* to draw it in the accent colour, or
# !like this! for the warm "not proud of" colour. Lines break where the
# author put \n and, if a line is still too wide, between words -- never
# inside a protected amount.

TOKEN = re.compile(r"(\*[^*]+\*|![^!]+!)")


def _runs(line, base):
    out = []
    for part in TOKEN.split(line):
        if not part:
            continue
        if part.startswith("*") and part.endswith("*"):
            out.append((part[1:-1], GREEN))
        elif part.startswith("!") and part.endswith("!"):
            out.append((part[1:-1], CORAL))
        else:
            out.append((part, base))
    return out


@dataclass
class Laid:
    lines: list  # list of list[(text, color)]
    size: float
    line_h: float

    @property
    def height(self):
        return len(self.lines) * self.line_h


def _wrap_runs(runs, fam, weight, size, width):
    words = []  # (word, color, trailing_space)
    for text, color in runs:
        parts = re.split(r"( +)", text)
        for p in parts:
            if not p:
                continue
            if p.strip() == "":
                if words:
                    w, c, _ = words[-1]
                    words[-1] = (w, c, True)
                continue
            words.append((p, color, False))
    lines, cur, cur_w = [], [], 0.0
    sp = text_w(" ", fam, weight, size)
    for w, c, trailing in words:
        ww = text_w(w, fam, weight, size)
        add = ww + (sp if cur and cur[-1][2] else 0)
        if cur and cur_w + add > width:
            lines.append(cur)
            cur, cur_w = [], 0.0
            add = ww
        cur.append((w, c, trailing))
        cur_w += add
    if cur:
        lines.append(cur)
    out = []
    for ln in lines:
        segs = []
        for i, (w, c, trailing) in enumerate(ln):
            txt = w + (" " if trailing and i < len(ln) - 1 else "")
            if segs and segs[-1][1] == c:
                segs[-1] = (segs[-1][0] + txt, c)
            else:
                segs.append((txt, c))
        out.append(segs)
    return out


def layout(text, fam="display", weight=700, size=96, width=CONTENT_W, color=WHITE,
           max_lines=None, line_h=1.16, min_size=36):
    """Fit copy to `width`, stepping the size down rather than overflowing."""
    text = protect(text)
    # Authored line breaks are the design: first try to keep them by shrinking
    # (to no less than 72% of the asked size); only then wrap between words.
    floor = max(min_size, size * 0.72)
    trial = size
    while trial >= floor:
        lines = [l for raw in text.split("\n") for l in [_runs(raw, color)]]
        widest = max(sum(text_w(t, fam, weight, trial) for t, _ in ln) for ln in lines)
        if widest <= width and (max_lines is None or len(lines) <= max_lines):
            return Laid(lines, trial, trial * line_h)
        trial -= 2
    while True:
        lines = []
        for raw in text.split("\n"):
            lines += _wrap_runs(_runs(raw, color), fam, weight, size, width)
        widest = max(sum(text_w(t, fam, weight, size) for t, _ in ln) for ln in lines)
        too_many = max_lines is not None and len(lines) > max_lines
        if (widest <= width and not too_many) or size <= min_size:
            return Laid(lines, size, size * line_h)
        size -= 2


def draw_laid(cv: Canvas, laid: Laid, x, y, fam, weight, alpha=1.0, align="left", width=CONTENT_W):
    for i, ln in enumerate(laid.lines):
        lw = sum(text_w(t, fam, weight, laid.size) for t, _ in ln)
        cx = x if align == "left" else x + (width - lw) / 2
        for t, c in ln:
            cv.text(cx, y + i * laid.line_h, t, fam, weight, laid.size, c, alpha)
            cx += text_w(t, fam, weight, laid.size)


# ---------------------------------------------------------------- chrome

@lru_cache(maxsize=1)
def logo():
    return Image.open(os.path.join(ROOT, "logo.png")).convert("RGBA")


def chrome(cv: Canvas, frame: int, total: int):
    """Logo and progress bar, mounted once for the whole video, never animated."""
    cv.paste(logo(), MARGIN, LOGO_TOP, LOGO_H)
    bw = W - MARGIN * 2
    cv.rect(MARGIN, BAR_Y, bw, BAR_H, NAVY_LIFT, r=BAR_H / 2)
    cv.rect(MARGIN, BAR_Y, bw * clamp(frame / max(1, total - 1)), BAR_H, GREEN, r=BAR_H / 2)


def count_to(frame, start, length, a, b):
    """Animated counter value: eases from a to b, whole rands only."""
    return round(lerp(a, b, ease_in_out(progress(frame, start, length))))


def polar(cx, cy, r, deg):
    a = math.radians(deg)
    return cx + r * math.cos(a), cy + r * math.sin(a)


def stamp(cv: Canvas, cx, cy, label, color, angle=-8.0, scale=1.0, alpha=1.0, size=64):
    """A rubber-stamp label: outlined box with text, rotated, popped in by scale."""
    if alpha <= 0 or scale <= 0:
        return
    f = font("display", 700, size * scale)
    tw = f.getlength(label)
    pad = 26 * SS * scale
    bw, bh = int(tw + pad * 2), int(size * SS * scale * 1.5)
    im = Image.new("RGBA", (bw + 20, bh + 20), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    a = int(255 * clamp(alpha))
    d.rounded_rectangle([10, 10, 10 + bw, 10 + bh], radius=int(14 * SS * scale),
                        outline=(*color, a), width=max(2, int(7 * SS * scale)))
    d.text((10 + bw / 2, 10 + bh / 2), label, font=f, fill=(*color, a), anchor="mm")
    im = im.rotate(angle, resample=Image.BICUBIC, expand=True)
    cv.img.paste(im, (int(cv.s(cx) - im.width / 2), int(cv.s(cy) - im.height / 2)), im)

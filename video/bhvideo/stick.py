"""A procedurally posed stick figure.

A pose is a dict of joint angles in degrees, measured from straight down
(0 = hanging, 90 = pointing right on screen, -90 = left, 180 = straight up).
Forearm and shin angles are absolute, not relative to the parent bone, which
keeps poses readable when you write them by hand. Poses blend by lerping every
angle, so any pose can move to any other.
"""
from __future__ import annotations

import math

from .core import CORAL, GREEN, NAVY, WHITE, Canvas, ease_in_out, lerp, progress

TORSO = 150
NECK = 18
HEAD_R = 44
UPPER_ARM, FOREARM = 86, 80
THIGH, SHIN = 100, 96
STROKE = 13

BASE = dict(lean=0, head=0, l_up=-14, l_lo=-8, r_up=14, r_lo=8,
            l_th=-9, l_sh=-6, r_th=9, r_sh=6, drop=0, mouth=0.5, brow=0, phone=0)

POSES = {
    "stand": {},
    "cheer": dict(l_up=-150, l_lo=-170, r_up=150, r_lo=170, mouth=1.0, head=-4),
    "phone": dict(r_up=28, r_lo=160, l_up=-12, l_lo=-6, head=8, phone=1, mouth=0.55),
    "phone_happy": dict(r_up=28, r_lo=160, l_up=-130, l_lo=-160, head=4, phone=1, mouth=1.0),
    "phone_worry": dict(r_up=22, r_lo=165, l_up=-40, l_lo=-150, head=14, phone=1, mouth=0.15, brow=1),
    "wince": dict(l_up=-35, l_lo=-150, r_up=35, r_lo=150, head=10, mouth=0.15, brow=1, drop=6),
    "slump": dict(lean=12, head=26, l_up=-4, l_lo=-2, r_up=4, r_lo=2,
                  l_th=-6, l_sh=4, r_th=10, r_sh=16, drop=14, mouth=0.0, brow=1),
    "shrug": dict(l_up=-38, l_lo=-115, r_up=38, r_lo=115, head=-8, mouth=0.35, brow=0.5),
    "point": dict(r_up=118, r_lo=128, l_up=-12, l_lo=-6, mouth=0.8, head=-6),
    "think": dict(r_up=30, r_lo=168, l_up=-30, l_lo=40, head=12, mouth=0.4),
}


def pose(name: str) -> dict:
    p = dict(BASE)
    p.update(POSES[name])
    return p


def blend(a: dict, b: dict, t: float) -> dict:
    return {k: lerp(a[k], b[k], t) for k in a}


def timeline_pose(frame: int, keys: list, blend_frames: int = 8) -> dict:
    """keys: [(frame, pose_name), ...] sorted. Holds each pose, eases between."""
    cur = pose(keys[0][1])
    for i in range(1, len(keys)):
        f, name = keys[i]
        if frame < f:
            break
        t = ease_in_out(progress(frame, f, blend_frames))
        cur = blend(cur, pose(name), t)
    return cur


def _seg(x, y, deg, length):
    a = math.radians(deg)
    return x + math.sin(a) * length, y + math.cos(a) * length


def draw(cv: Canvas, hip_x: float, ground_y: float, p: dict, frame: int = 0,
         color=WHITE, alpha: float = 1.0, scale: float = 1.0):
    """Draw the figure standing on `ground_y`. Returns the right hand position."""
    k = scale
    breathe = math.sin(frame / 30 * 2 * math.pi * 0.45) * 2.5  # idle, ~0.45 Hz
    leg = (THIGH + SHIN) * k
    hip = (hip_x, ground_y - leg + p["drop"] * k)

    # legs
    lk = _seg(*hip, p["l_th"], THIGH * k)
    lf = _seg(*lk, p["l_sh"], SHIN * k)
    rk = _seg(*hip, p["r_th"], THIGH * k)
    rf = _seg(*rk, p["r_sh"], SHIN * k)
    cv.line([hip, lk, lf], color, STROKE * k, alpha)
    cv.line([hip, rk, rf], color, STROKE * k, alpha)

    # torso (lean tilts it forward, i.e. to the figure's right on screen)
    sh = _seg(*hip, 180 - p["lean"], TORSO * k + breathe * 0.4)
    cv.line([hip, sh], color, STROKE * k, alpha)

    # arms
    a_l = p["l_up"] - breathe * 0.6
    a_r = p["r_up"] + breathe * 0.6
    le = _seg(*sh, a_l, UPPER_ARM * k)
    lh = _seg(*le, p["l_lo"], FOREARM * k)
    re = _seg(*sh, a_r, UPPER_ARM * k)
    rh = _seg(*re, p["r_lo"], FOREARM * k)
    cv.line([sh, le, lh], color, STROKE * k, alpha)
    cv.line([sh, re, rh], color, STROKE * k, alpha)

    # head
    neck = _seg(*sh, 180 - p["lean"], NECK * k)
    hc = _seg(*neck, 180 - p["lean"] - p["head"] * 0.3, HEAD_R * k)
    hc = (hc[0] + p["head"] * 0.35 * k, hc[1] + abs(p["head"]) * 0.25 * k)
    cv.line([sh, neck], color, STROKE * k, alpha)
    cv.circle(*hc, HEAD_R * k, color, alpha, width=STROKE * k * 0.85)

    # face: looks a little toward where the head tilts
    fx = hc[0] + p["head"] * 0.25 * k
    fy = hc[1] + max(0, p["head"]) * 0.18 * k
    ex, ey = 14 * k, -6 * k
    for sx in (-1, 1):
        cv.circle(fx + sx * ex, fy + ey, 4.6 * k, color, alpha)
        if p["brow"] > 0.05:
            bx = fx + sx * ex
            by = fy + ey - 13 * k
            tilt = 5 * k * p["brow"] * sx
            cv.line([(bx - 8 * k, by - tilt), (bx + 8 * k, by + tilt)], color, 3.5 * k, alpha * min(1, p["brow"]))
    # mouth: 1 = smile, 0.5 = flat, 0 = frown
    m = p["mouth"]
    my = fy + 16 * k
    if abs(m - 0.5) < 0.12:
        cv.line([(fx - 11 * k, my), (fx + 11 * k, my)], color, 4 * k, alpha)
    elif m > 0.5:
        r = 14 * k
        cv.arc(fx, my - r * 0.7, r, 30, 150, color, 4 * k, alpha)
    else:
        r = 14 * k
        cv.arc(fx, my + r * 0.9, r, 215, 325, color, 4 * k, alpha)

    # phone in the right hand
    if p["phone"] > 0.05:
        pw, ph = 34 * k, 58 * k
        cv.rect(rh[0] - pw / 2, rh[1] - ph * 0.8, pw, ph, NAVY, alpha * p["phone"], r=7 * k)
        cv.outline_rect(rh[0] - pw / 2, rh[1] - ph * 0.8, pw, ph, color, alpha * p["phone"], r=7 * k, width=4 * k)
        cv.rect(rh[0] - pw / 2 + 7 * k, rh[1] - ph * 0.8 + 9 * k, pw - 14 * k, ph - 22 * k, GREEN, alpha * p["phone"] * 0.8, r=3 * k)
    return rh, lh, hc


def sweat(cv: Canvas, hc, frame: int, start: int, k: float = 1.0):
    """A drop sliding off the forehead -- the 'day 12' tell."""
    t = progress(frame, start, 24)
    if t <= 0 or t >= 1:
        return
    x = hc[0] + 40 * k
    y = hc[1] - 20 * k + t * 40 * k
    a = 1 - t ** 2
    cv.circle(x, y + 6 * k, 7 * k, (140, 200, 255), a)
    cv.d.polygon([(cv.s(x - 6 * k), cv.s(y + 4 * k)), (cv.s(x + 6 * k), cv.s(y + 4 * k)),
                  (cv.s(x), cv.s(y - 10 * k))], fill=(140, 200, 255, int(255 * a)))


def note(cv: Canvas, x, y, scale=1.0, alpha=1.0, color=GREEN, rot=0.0):
    """A banknote. Drawn as a rotated polygon so it can tumble."""
    w, h = 70 * scale, 40 * scale
    c, s = math.cos(math.radians(rot)), math.sin(math.radians(rot))
    pts = []
    for dx, dy in ((-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)):
        pts.append((cv.s(x + dx * c - dy * s), cv.s(y + dx * s + dy * c)))
    a = int(255 * max(0, min(1, alpha)))
    cv.d.polygon(pts, fill=(*color, a))
    cv.circle(x, y, 9 * scale, NAVY, alpha * 0.55)


__all__ = ["draw", "pose", "blend", "timeline_pose", "sweat", "note", "CORAL"]

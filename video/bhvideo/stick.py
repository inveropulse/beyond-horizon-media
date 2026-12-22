"""A procedurally posed cartoon character (it started life as a stick figure).

A pose is a dict of joint angles in degrees, measured from straight down
(0 = hanging, 90 = pointing right on screen, -90 = left, 180 = straight up).
Forearm and shin angles are absolute, not relative to the parent bone, which
keeps poses readable when you write them by hand. Poses blend by lerping every
angle, so any pose can move to any other.
"""
from __future__ import annotations

import math

from .core import CORAL, GREEN, NAVY, WHITE, Canvas, ease_in_out, lerp, progress  # noqa: F401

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


SKIN = (176, 112, 72)
HAIR = (34, 24, 20)
SHIRT = GREEN
PANTS = (66, 104, 160)
SHOE = WHITE
INK = (24, 16, 14)


def draw(cv: Canvas, hip_x: float, ground_y: float, p: dict, frame: int = 0,
         color=WHITE, alpha: float = 1.0, scale: float = 1.0):
    """Draw the character standing on `ground_y`. Returns (right hand, left hand, head centre).

    A flat cartoon person rather than a line figure: filled limbs, a shirt in
    brand green, a face with eyes that blink. It keeps breathing and bobbing so
    it is never frozen on screen.
    """
    k = scale
    tsec = frame / 30
    breathe = math.sin(tsec * 2 * math.pi * 0.55)
    bob = abs(math.sin(tsec * 2 * math.pi * 0.55)) * 5 * k
    leg = (THIGH + SHIN) * k
    hip = (hip_x, ground_y - leg + p["drop"] * k - bob * 0.4)

    # legs and shoes
    lk = _seg(*hip, p["l_th"], THIGH * k)
    lf = _seg(*lk, p["l_sh"], SHIN * k)
    rk = _seg(*hip, p["r_th"], THIGH * k)
    rf = _seg(*rk, p["r_sh"], SHIN * k)
    for knee, foot, side in ((lk, lf, -1), (rk, rf, 1)):
        cv.line([hip, knee, foot], PANTS, 30 * k, alpha)
        cv.d.ellipse([cv.s(foot[0] - 10 * k + side * 8 * k), cv.s(foot[1] - 9 * k),
                      cv.s(foot[0] + 22 * k + side * 8 * k - 12 * k), cv.s(foot[1] + 9 * k)],
                     fill=(*SHOE, int(255 * alpha)))

    # torso: a shirt-coloured capsule
    sh = _seg(*hip, 180 - p["lean"], TORSO * 0.82 * k + breathe * 1.5 * k)
    cv.line([hip, sh], SHIRT, 66 * k, alpha)

    # arms: sleeve, forearm, hand
    a_l = p["l_up"] - breathe * 2
    a_r = p["r_up"] + breathe * 2
    sh_l = (sh[0] - 22 * k, sh[1] + 10 * k)
    sh_r = (sh[0] + 22 * k, sh[1] + 10 * k)
    le = _seg(*sh_l, a_l, UPPER_ARM * k)
    lh = _seg(*le, p["l_lo"], FOREARM * k)
    re = _seg(*sh_r, a_r, UPPER_ARM * k)
    rh = _seg(*re, p["r_lo"], FOREARM * k)
    for s_, e_, h_ in ((sh_l, le, lh), (sh_r, re, rh)):
        cv.line([e_, h_], SKIN, 19 * k, alpha)
        cv.line([s_, e_], SHIRT, 26 * k, alpha)
        cv.circle(*h_, 13 * k, SKIN, alpha)

    # neck and head
    neck = _seg(*sh, 180 - p["lean"], NECK * k)
    cv.line([sh, neck], SKIN, 18 * k, alpha)
    r = HEAD_R * 1.38 * k
    hc = _seg(*neck, 180 - p["lean"] - p["head"] * 0.25, r * 0.92)
    hc = (hc[0] + p["head"] * 0.12 * k, hc[1] + abs(p["head"]) * 0.2 * k)
    cv.circle(*hc, r + 3 * k, WHITE, alpha * 0.9)
    cv.circle(*hc, r, SKIN, alpha)
    # hair: a cap over the top of the head
    cv.d.chord([cv.s(hc[0] - r * 1.02), cv.s(hc[1] - r * 1.08), cv.s(hc[0] + r * 1.02), cv.s(hc[1] + r * 0.62)],
               188, 352, fill=(*HAIR, int(255 * alpha)))

    # face looks a little toward where the head tilts
    fx = hc[0] + p["head"] * 0.3 * k
    fy = hc[1] + 8 * k + max(0, p["head"]) * 0.2 * k
    blink = (frame % 78) < 4
    ex = 19 * k
    for sx in (-1, 1):
        x0, y0 = fx + sx * ex, fy - 4 * k
        if blink:
            cv.line([(x0 - 7 * k, y0), (x0 + 7 * k, y0)], INK, 3.5 * k, alpha)
        else:
            cv.d.ellipse([cv.s(x0 - 8 * k), cv.s(y0 - 10 * k), cv.s(x0 + 8 * k), cv.s(y0 + 10 * k)],
                         fill=(255, 255, 255, int(255 * alpha)))
            cv.circle(x0 + p["head"] * 0.05 * k, y0 + 2 * k, 5 * k, INK, alpha)
        if p["brow"] > 0.05:
            by = y0 - 17 * k
            tilt = 5 * k * p["brow"] * sx
            cv.line([(x0 - 9 * k, by - tilt), (x0 + 9 * k, by + tilt)], INK, 4 * k, alpha * min(1, p["brow"]))
    m = p["mouth"]
    my = fy + 18 * k
    if m > 0.62:
        w = 15 * k
        cv.d.chord([cv.s(fx - w), cv.s(my - w * 0.9), cv.s(fx + w), cv.s(my + w * 0.9)], 0, 180,
                   fill=(*INK, int(255 * alpha)))
    elif m > 0.38:
        cv.line([(fx - 9 * k, my), (fx + 9 * k, my)], INK, 4 * k, alpha)
    else:
        cv.arc(fx, my + 12 * k, 12 * k, 215, 325, INK, 4 * k, alpha)

    # phone in the right hand
    if p["phone"] > 0.05:
        pw, ph = 36 * k, 62 * k
        a = alpha * p["phone"]
        cv.rect(rh[0] - pw / 2, rh[1] - ph * 0.85, pw, ph, INK, a, r=8 * k)
        cv.rect(rh[0] - pw / 2 + 5 * k, rh[1] - ph * 0.85 + 6 * k, pw - 10 * k, ph - 14 * k, GREEN, a, r=4 * k)
        cv.circle(*rh, 13 * k, SKIN, alpha)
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

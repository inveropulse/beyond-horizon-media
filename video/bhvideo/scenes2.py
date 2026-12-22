"""More formats: myth vs fact, quiz with a countdown, and a money word with a
chart. Same brand, same motion rules, different shapes on screen, so a week of
posts doesn't look like one template seven times.
"""
from __future__ import annotations

import math

from . import stick
from .core import (
    CONTENT_TOP, CONTENT_W, CORAL, FPS, GREEN, MARGIN, MUTED, NAVY, NAVY_LIFT, WHITE,
    Canvas, clamp, count_to, draw_laid, ease_out, enter, layout, lerp, progress, rand,
    stamp, text_w,
)

S = lambda sec: int(round(sec * FPS))  # noqa: E731
OUT = 6


def _a(f, dur, sc):
    return clamp((dur - f) / OUT) if sc.get("fade_out", True) else 1.0


def _pill(cv, x, y, label, bg, fg=NAVY, alpha=1.0, size=34):
    w = text_w(label, "body", 700, size) + 48
    cv.rect(x, y, w, size * 1.75, bg, alpha, r=size)
    cv.text(x + w / 2, y + size * 0.36, label, "body", 700, size, fg, alpha, anchor="ma")
    return w


def _pop(f, start, frames=7, over=0.35):
    """Scale for a stamp landing: starts big, settles to 1 with a small bounce."""
    t = (f - start) / frames
    if t < 0:
        return 0.0
    if t >= 1:
        return 1.0
    return 1 + over * (1 - t) * math.cos(t * math.pi * 1.5)


# ====================================================================
# myth vs fact

def myth(cv: Canvas, f, sc, dur, ctx):
    a = _a(f, dur, sc)
    op, dy = enter(f)
    if sc.get("counter"):
        cv.text(MARGIN, CONTENT_TOP + dy, sc["counter"], "body", 600, 34, MUTED, op * a)
    y = CONTENT_TOP + 70
    _pill(cv, MARGIN, y + dy, "MYTH", CORAL, alpha=op * a)
    y += 100
    laid = layout(sc["myth"], "display", 700, sc.get("size", 96))
    strike_at = S(sc.get("strike_at", 2.0))
    dim = 1 - 0.5 * clamp((f - strike_at) / 6)
    draw_laid(cv, laid, MARGIN, y + dy, "display", 700, op * a * dim)
    # strike-through, line by line
    for i, ln in enumerate(laid.lines):
        lw = sum(text_w(t, "display", 700, laid.size) for t, _ in ln)
        p = ease_out(progress(f, strike_at + i * 4, 8))
        if p > 0:
            ly = y + i * laid.line_h + laid.size * 0.62
            cv.line([(MARGIN - 6, ly), (MARGIN - 6 + (lw + 12) * p, ly)], CORAL, 9, a)
    sc_ = _pop(f, strike_at + 4)
    if sc_ > 0:
        stamp(cv, MARGIN + CONTENT_W - 170, y + laid.height + 45, sc.get("stamp", "NOT QUITE"),
              CORAL, angle=-9, scale=sc_, alpha=a, size=50)
    y += laid.height + 130
    fact_at = S(sc.get("fact_at", 2.7))
    if f >= fact_at:
        o2, d2 = enter(f, fact_at)
        _pill(cv, MARGIN, y + d2, "FACT", GREEN, alpha=o2 * a)
    y += 100
    every = S(sc.get("every", 0.9))
    ft = [S(t) for t in sc["fact_times"]] if sc.get("fact_times") else None
    for i, txt in enumerate(sc["fact"]):
        t0 = ft[i] if ft else fact_at + 6 + i * every
        fl = layout(txt, "display", 600, sc.get("fact_size", 66))
        if f >= t0:
            o3, d3 = enter(f, t0)
            draw_laid(cv, fl, MARGIN, y + d3, "display", 600, o3 * a)
        y += fl.height + 26


def myth_cues(sc):
    s, fa, ev = sc.get("strike_at", 2.0), sc.get("fact_at", 2.7), sc.get("every", 0.9)
    cues = [(0.0, "pop"), (s, "whoosh"), (s + 4 / FPS, "thud"), (fa, "ding")]
    cues += [(t, "tick") for t in (sc.get("fact_times") or [fa + 6 / FPS + i * ev for i in range(len(sc["fact"]))])]
    return cues


# ====================================================================
# quiz

def quiz(cv: Canvas, f, sc, dur, ctx):
    a = _a(f, dur, sc)
    op, dy = enter(f)
    if sc.get("counter"):
        cv.text(MARGIN, CONTENT_TOP + dy, sc["counter"], "body", 600, 34, MUTED, op * a)
    q = layout(sc.get("question", "Which costs more\nin a year?"), "display", 700, 84)
    draw_laid(cv, q, MARGIN, CONTENT_TOP + 60 + dy, "display", 700, op * a)
    top = CONTENT_TOP + 60 + q.height + 60
    timer_at, secs = S(sc.get("timer_at", 1.2)), sc.get("timer", 3)
    reveal = timer_at + S(secs) + 3
    win = sc["winner"]
    card_h, gap = 300, 36
    for i, opt in enumerate(sc["options"]):
        letter = "AB"[i]
        t0 = S(0.35) + i * 5
        if f < t0:
            continue
        o, d = enter(f, t0)
        x, y = MARGIN, top + i * (card_h + gap) + d
        after = f >= reveal
        is_win = letter == win
        fade = 1 - 0.45 * clamp((f - reveal) / 8) if not is_win else 1.0
        oo = o * a * fade
        cv.rect(x, y, CONTENT_W, card_h, NAVY_LIFT, oo, r=28)
        if after and is_win:
            cv.outline_rect(x, y, CONTENT_W, card_h, GREEN, a * clamp((f - reveal) / 6), r=28, width=6)
        cv.circle(x + 70, y + 72, 38, GREEN if (after and is_win) else WHITE, oo)
        cv.text(x + 70, y + 72, letter, "display", 700, 44, NAVY, oo, anchor="mm")
        lab = layout(opt["label"], "display", 600, 54, width=CONTENT_W - 170)
        draw_laid(cv, lab, x + 130, y + 40, "display", 600, oo, width=CONTENT_W - 170)
        if not after:
            cv.text(x + 130, y + 40 + lab.height + 14, opt.get("detail", ""), "body", 400, 38, MUTED, oo)
        else:
            yearly = opt["yearly"]
            n = count_to(f, reveal, S(0.9), 0, yearly)
            cv.text(x + 130, y + 40 + lab.height + 6, opt["sum"], "body", 500, 38, MUTED, oo)
            cv.text(x + CONTENT_W - 40, y + card_h - 96, rand(n) + " a year", "display", 700, 64,
                    GREEN if is_win else WHITE, oo, anchor="ra")
        if after and is_win:
            s = _pop(f, reveal + 10)
            if s > 0:
                stamp(cv, x + 250, y + card_h - 62, sc.get("win_label", "COSTS MORE"), GREEN,
                      angle=-6, scale=s, alpha=a, size=34)
    # countdown ring
    cx, cy, r = MARGIN + CONTENT_W - 110, top + 2 * (card_h + gap) + 150, 78
    if timer_at <= f < reveal + 4:
        p = clamp((f - timer_at) / S(secs))
        ring_a = a * (1 - clamp((f - reveal) / 4))
        cv.circle(cx, cy, r, NAVY_LIFT, ring_a, width=16)
        if p < 1:
            cv.arc(cx, cy, r - 1, -90 + 360 * p, 270, GREEN if p < 0.67 else CORAL, 16, ring_a)
        left = max(1, secs - int((f - timer_at) / FPS))
        cv.text(cx, cy, str(left), "display", 700, 72, WHITE, ring_a, anchor="mm")
    # a small figure reacting
    keys = [(0, "think"), (reveal, sc.get("react", "cheer"))]
    p = stick.timeline_pose(f, keys)
    if ctx.get("pose_in") is not None:
        p = stick.blend(ctx["pose_in"], p, ease_out(progress(f, 0, 10)))
    ground = top + 2 * (card_h + gap) + 290
    stick.draw(cv, MARGIN + 150, ground, p, ctx["frame"], scale=0.62)
    ctx["pose_out"] = p


def quiz_cues(sc):
    t, secs = sc.get("timer_at", 1.2), sc.get("timer", 3)
    cues = [(0.0, "pop"), (0.35, "tick"), (0.52, "tick")]
    cues += [(t + i, "tick") for i in range(secs)]
    rv = t + secs + 0.1
    return cues + [(rv, "ding"), (rv + 0.33, "thud")]


# ====================================================================
# money word

def word(cv: Canvas, f, sc, dur, ctx):
    a = _a(f, dur, sc)
    op, dy = enter(f)
    _pill(cv, MARGIN, CONTENT_TOP + 40 + dy, sc.get("kicker", "MONEY WORD"), GREEN, alpha=op * a)
    w = layout(sc["word"], "display", 700, sc.get("size", 140))
    y = CONTENT_TOP + 160
    draw_laid(cv, w, MARGIN, y + dy, "display", 700, op * a)
    y += w.height + 10
    o2, d2 = enter(f, S(0.5))
    if f >= S(0.5):
        cv.text(MARGIN, y + d2, sc.get("pos", "noun"), "body", 400, 44, MUTED, o2 * a)
    y += 90
    cv.rect(MARGIN, y, CONTENT_W * ease_out(progress(f, S(0.6), 14)), 4, GREEN, a)
    y += 50
    t_def = S(sc.get("def_at", 1.1))
    d = layout(sc["definition"], "body", 500, 56, line_h=1.3)
    if f >= t_def:
        o3, d3 = enter(f, t_def)
        draw_laid(cv, d, MARGIN, y + d3, "body", 500, o3 * a)


def word_cues(sc):
    return [(0.0, "ding"), (0.5, "tick"), (sc.get("def_at", 1.1), "pop")]


def bars(cv: Canvas, f, sc, dur, ctx):
    """Grouped bars, one group at a time, with a 'left over' figure under each."""
    a = _a(f, dur, sc)
    tl = layout(sc["title"], "display", 700, sc.get("title_size", 76))
    op, dy = enter(f)
    draw_laid(cv, tl, MARGIN, CONTENT_TOP + dy, "display", 700, op * a)
    # legend
    ly = CONTENT_TOP + tl.height + 40
    lx = MARGIN
    for lab, col in ((sc["a_label"], GREEN), (sc["b_label"], WHITE)):
        cv.rect(lx, ly + dy + 8, 30, 30, col, op * a, r=6)
        cv.text(lx + 44, ly + dy, lab, "body", 500, 38, MUTED, op * a)
        lx += 70 + text_w(lab, "body", 500, 38) + 30
    groups = sc["groups"]
    vmax = max(max(g["a"], g["b"]) for g in groups)
    base_y = sc.get("base_y", 1110)
    chart_h = base_y - (ly + 110)
    gw = CONTENT_W / len(groups)
    bw = gw * 0.3
    first, every = S(sc.get("first_at", 0.6)), S(sc.get("every", 1.8))
    cv.rect(MARGIN, base_y, CONTENT_W, 3, MUTED, op * a * 0.6)
    gt = [S(t) for t in sc["times"]] if sc.get("times") else [first + i * every for i in range(len(groups))]
    for i, g in enumerate(groups):
        t0 = gt[i]
        if f < t0:
            continue
        gx = MARGIN + i * gw + gw * 0.1
        for j, (key, col) in enumerate((("a", GREEN), ("b", WHITE))):
            p = ease_out(progress(f, t0 + j * 4, 14))
            h = chart_h * g[key] / vmax * p
            x = gx + j * (bw + 10)
            cv.rect(x, base_y - h, bw, h, col, a, r=8)
        o, d = enter(f, t0 + 6)
        cv.text(gx, base_y + 24 + d, g["label"], "body", 600, 34, MUTED, o * a)
        cv.text(gx, base_y + 72 + d, f"{rand(g['a'])} in", "body", 500, 30, GREEN, o * a)
        cv.text(gx, base_y + 112 + d, f"{rand(g['b'])} out", "body", 500, 30, WHITE, o * a)
        left = g["a"] - g["b"]
        cv.text(gx, base_y + 160 + d, f"Left {rand(left)}", "display", 700, 40, CORAL if i else WHITE, o * a)


def bars_cues(sc):
    first, every = sc.get("first_at", 0.6), sc.get("every", 1.8)
    times = sc.get("times") or [first + i * every for i in range(len(sc["groups"]))]
    return [(0.0, "pop")] + [(t, "whoosh") for t in times]


REGISTRY2 = {
    "myth": (myth, myth_cues),
    "quiz": (quiz, quiz_cues),
    "word": (word, word_cues),
    "bars": (bars, bars_cues),
}

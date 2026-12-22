"""Scene types. Each scene draws itself for a local frame and declares the
sound cues it wants. A spec is just a list of these with durations.

Informative (kinetic type, no character):
  title, list, calendar, bigstat, upload, question
Stick figure:
  stick_beat, stick_story
"""
from __future__ import annotations

from . import stick
from .core import (
    CONTENT_TOP, CONTENT_W, CORAL, FPS, GREEN, MARGIN, MUTED, NAVY, NAVY_LIFT, W,
    WHITE, Canvas, clamp, count_to, draw_laid, ease_out, enter, layout, lerp,
    progress, rand, text_w,
)

S = lambda sec: int(round(sec * FPS))  # noqa: E731

GROUND = 1570
FIG_X = 470
OUT = 6  # frames of fade-out at the end of each scene


def out_alpha(f, dur):
    return clamp((dur - f) / OUT)


def _laid_block(cv, f, start, text, y, size, fam="display", weight=700, color=WHITE,
                align="left", alpha=1.0, max_lines=None, line_h=1.16):
    laid = layout(text, fam, weight, size, color=color, max_lines=max_lines, line_h=line_h)
    if f < start:
        return laid
    op, dy = enter(f, start)
    draw_laid(cv, laid, MARGIN, y + dy, fam, weight, op * alpha, align)
    return laid


def _centre_stack(blocks, top, bottom):
    total = sum(b.height for b in blocks) + 40 * (len(blocks) - 1)
    return top + max(0, (bottom - top - total) / 2)


# ====================================================================
# informative scenes


def title(cv: Canvas, f, sc, dur, ctx):
    """Hook or statement. Optional counter fills `{n}` in the text."""
    text = sc["text"]
    if "count" in sc:
        c = sc["count"]
        n = count_to(f, S(c.get("at", 0)), S(c.get("over", 1.0)), c["from"], c["to"])
        text = text.replace("{n}", rand(n))
        final = sc["text"].replace("{n}", rand(c["to"]))
    else:
        final = text
    a = out_alpha(f, dur)
    size = sc.get("size", 112)
    # lay out against the final number so the block doesn't reflow while counting
    head_final = layout(final, "display", 700, size)
    blocks = [head_final]
    sub = sc.get("sub")
    if sub:
        blocks.append(layout(sub, "body", 500, sc.get("sub_size", 52), color=MUTED))
    y = _centre_stack(blocks, CONTENT_TOP, 1300)
    head = layout(text, "display", 700, head_final.size)
    head.size = head_final.size
    op, dy = enter(f)
    draw_laid(cv, head, MARGIN, y + dy, "display", 700, op * a)
    if sub:
        _laid_block(cv, f, S(sc.get("sub_at", 0.6)), sub, y + head_final.height + 40,
                    sc.get("sub_size", 52), "body", 500, MUTED, alpha=a)


def title_cues(sc):
    cues = [(0.0, "pop")]
    if "count" in sc:
        c = sc["count"]
        cues.append((c.get("at", 0) + c.get("over", 1.0), "ding"))
    if sc.get("sub"):
        cues.append((sc.get("sub_at", 0.6), "tick"))
    return cues


def list_(cv: Canvas, f, sc, dur, ctx):
    """Items stack in one by one; a running total counts up beneath them."""
    a = out_alpha(f, dur)
    tl = _laid_block(cv, f, 0, sc["title"], CONTENT_TOP, sc.get("title_size", 84), alpha=a)
    items = sc["items"]
    first = S(sc.get("first_at", 0.7))
    every = S(sc.get("every", 0.85))
    row_h = sc.get("row_h", 100)
    top = max(sc.get("top", 470), CONTENT_TOP + tl.height + 70)
    total = 0
    right = MARGIN + CONTENT_W
    times = [S(t) for t in sc["times"]] if sc.get("times") else [first + i * every for i in range(len(items))]
    for i, it in enumerate(items):
        t0 = times[i]
        y = top + i * row_h
        if f >= t0:
            op, dy = enter(f, t0)
            op *= a
            cv.text(MARGIN, y + dy, it["label"], "body", 500, 48, WHITE, op)
            amt = rand(it["amount"])
            cv.text(right, y + dy, amt, "display", 600, 52, GREEN, op, anchor="ra")
            if it.get("note"):
                cv.text(MARGIN, y + dy + 56, it["note"], "body", 400, 30, MUTED, op)
            cv.rect(MARGIN, y + row_h - 18, CONTENT_W, 2, NAVY_LIFT, op)
            total += it["amount"]
    # running total, eased so it reads as a count rather than a jump
    prev = sum(it["amount"] for i, it in enumerate(items) if f >= times[i] + 8)
    shown = prev
    for i, it in enumerate(items):
        t0 = times[i]
        if t0 <= f < t0 + 8:
            shown += round(it["amount"] * ease_out((f - t0) / 8))
    ty = top + len(items) * row_h + 40
    if f >= first:
        op, _ = enter(f, first)
        cv.text(MARGIN, ty + 18, sc.get("total_label", "Every month"), "body", 500, 44, MUTED, op * a)
        cv.text(right, ty, rand(shown), "display", 700, 96, WHITE, op * a, anchor="ra")


def list_cues(sc):
    first, every = sc.get("first_at", 0.7), sc.get("every", 0.85)
    times = sc.get("times") or [first + i * every for i in range(len(sc["items"]))]
    return [(0.0, "pop")] + [(t, "tick") for t in times]


def calendar(cv: Canvas, f, sc, dur, ctx):
    """A month grid; marked days light up one by one with their amounts."""
    a = out_alpha(f, dur)
    tl = _laid_block(cv, f, 0, sc["title"], CONTENT_TOP, sc.get("title_size", 84), alpha=a)
    days, start_wd = sc.get("days", 31), sc.get("start_weekday", 0)
    cols, gap = 7, 10
    cell = (CONTENT_W - gap * (cols - 1)) / cols
    top = max(sc.get("top", 520), CONTENT_TOP + tl.height + 110)
    op_g, dy_g = enter(f, S(0.25))
    for i, h in enumerate("MTWTFSS"):
        cv.text(MARGIN + i * (cell + gap) + cell / 2, top - 52 + dy_g, h, "body", 600, 30, MUTED,
                op_g * a, anchor="ma")
    marks = {m["day"]: (j, m) for j, m in enumerate(sc["marks"])}
    first, every = S(sc.get("first_at", 0.8)), S(sc.get("every", 0.45))
    for d in range(1, days + 1):
        idx = start_wd + d - 1
        r, c = divmod(idx, cols)
        x = MARGIN + c * (cell + gap)
        y = top + r * (cell + gap)
        cv.rect(x, y + dy_g, cell, cell, NAVY_LIFT, op_g * a, r=16)
        lit = d in marks and f >= first + marks[d][0] * every
        col = NAVY if lit else MUTED
        if lit:
            t = (f - (first + marks[d][0] * every)) / 7
            pop = 1 + 0.18 * max(0, 1 - abs(t - 1)) if t < 2 else 1
            pad = (1 - pop) * cell / 2
            cv.rect(x + pad, y + pad, cell * pop, cell * pop, GREEN, a * clamp(t * 2), r=16)
            cv.text(x + cell / 2, y + cell - 22, rand(marks[d][1]["amount"]), "display", 700, 27,
                    NAVY, a * clamp(t * 2), anchor="ms")
        cv.text(x + 12, y + 10 + dy_g, str(d), "body", 600, 26, col, op_g * a)
    rows = (start_wd + days + cols - 1) // cols
    y_sub = top + rows * (cell + gap) + 40
    if sc.get("sub"):
        _laid_block(cv, f, S(sc.get("sub_at", 3.6)), sc["sub"], y_sub, sc.get("sub_size", 56),
                    "display", 600, WHITE, alpha=a)


def calendar_cues(sc):
    first, every = sc.get("first_at", 0.8), sc.get("every", 0.45)
    cues = [(0.0, "pop")] + [(first + j * every, "tick") for j in range(len(sc["marks"]))]
    if sc.get("sub"):
        cues.append((sc.get("sub_at", 3.6), "pop"))
    return cues


def bigstat(cv: Canvas, f, sc, dur, ctx):
    """Monthly figure -> x12 -> yearly figure, with a filling bar."""
    a = out_alpha(f, dur)
    m, mult = sc["monthly"], sc.get("times", 12)
    yearly = m * mult
    _laid_block(cv, f, 0, f"*{rand(m)}* a month", 360, 96, alpha=a)
    t_x = S(sc.get("x_at", 0.9))
    if f >= t_x:
        op, dy = enter(f, t_x)
        cv.text(MARGIN, 520 + dy, f"× {mult} months", "body", 500, 56, MUTED, op * a)
    t_y = S(sc.get("year_at", 1.6))
    if f >= t_y:
        op, dy = enter(f, t_y)
        n = count_to(f, t_y, S(1.2), m, yearly)
        cv.text(MARGIN, 660 + dy, rand(n), "display", 700, 190, GREEN, op * a)
        cv.text(MARGIN, 900 + dy, "a year", "display", 600, 76, WHITE, op * a)
        bw = CONTENT_W
        cv.rect(MARGIN, 1050, bw, 22, NAVY_LIFT, op * a, r=11)
        cv.rect(MARGIN, 1050, bw * ease_out(progress(f, t_y, S(1.2))), 22, GREEN, op * a, r=11)
    if sc.get("foot"):
        _laid_block(cv, f, S(sc.get("foot_at", 3.2)), sc["foot"], 1130, 54, "body", 500, WHITE, alpha=a)


def bigstat_cues(sc):
    x, y = sc.get("x_at", 0.9), sc.get("year_at", 1.6)
    return [(0.0, "pop"), (x, "tick"), (y, "whoosh"), (y + 1.2, "ding"), (sc.get("foot_at", 3.2), "pop")]


def upload(cv: Canvas, f, sc, dur, ctx):
    """Statement -> phone. The product moment, shown not claimed."""
    a = out_alpha(f, dur)
    laid = _laid_block(cv, f, 0, sc["title"], CONTENT_TOP, sc.get("title_size", 84), alpha=a)
    y0 = CONTENT_TOP + laid.height + 50
    # a bank statement: a page of grey lines
    t_doc = S(0.4)
    px, py, pw, ph = MARGIN, y0 + 50, 300, 400
    if f >= t_doc:
        op, dy = enter(f, t_doc)
        slide = ease_out(progress(f, S(1.3), S(0.6)))
        dx = slide * 300
        op_doc = op * (1 - slide * 0.8) * a
        cv.rect(px + dx, py + dy, pw, ph, WHITE, op_doc, r=14)
        cv.text(px + dx + 26, py + dy + 26, "Statement", "body", 700, 32, NAVY, op_doc)
        for i in range(8):
            lw = pw - 48 - (i * 37 % 80)
            cv.rect(px + dx + 26, py + dy + 90 + i * 36, lw, 12, MUTED, op_doc * 0.6, r=6)
    # the phone with recurring items
    fx, fy, fw, fh = MARGIN + 376, y0, 506, 470
    t_ph = S(0.7)
    if f >= t_ph:
        op, dy = enter(f, t_ph)
        op *= a
        cv.rect(fx, fy + dy, fw, fh, NAVY_LIFT, op, r=40)
        cv.outline_rect(fx, fy + dy, fw, fh, MUTED, op * 0.6, r=40, width=3)
        cv.text(fx + 40, fy + dy + 40, "Recurring", "body", 700, 38, WHITE, op)
        for i, (lab, amt) in enumerate(sc.get("rows", [])):
            t_r = S(1.9) + i * 5
            if f < t_r:
                continue
            o2, d2 = enter(f, t_r)
            ry = fy + dy + 120 + i * 72 + d2
            cv.text(fx + 40, ry, lab, "body", 500, 34, WHITE, o2 * a)
            cv.text(fx + fw - 40, ry, rand(amt), "display", 600, 34, GREEN, o2 * a, anchor="ra")
    by = y0 + 520
    if sc.get("body"):
        lb = _laid_block(cv, f, S(sc.get("body_at", 2.4)), sc["body"], by, 48, "body", 400, MUTED,
                         alpha=a, line_h=1.3)
        by += lb.height + 34
    if sc.get("footer"):
        _laid_block(cv, f, S(sc.get("footer_at", 3.0)), sc["footer"], by, 50, "display", 600, GREEN, alpha=a)


def upload_cues(sc):
    return [(0.0, "pop"), (1.3, "whoosh")] + [(1.9 + i * 5 / FPS, "tick") for i in range(len(sc.get("rows", [])))]


def question(cv: Canvas, f, sc, dur, ctx):
    a = out_alpha(f, dur) if sc.get("fade_out") else 1.0
    head = layout(sc["text"], "display", 700, sc.get("size", 100))
    blocks = [head]
    if sc.get("sub"):
        blocks.append(layout(sc["sub"], "body", 500, 48, color=MUTED))
    y = _centre_stack(blocks, CONTENT_TOP, 1300)
    op, dy = enter(f)
    draw_laid(cv, head, MARGIN, y + dy, "display", 700, op * a)
    if sc.get("sub"):
        _laid_block(cv, f, S(0.7), sc["sub"], y + head.height + 40, 48, "body", 500, MUTED, alpha=a)


def question_cues(sc):
    return [(0.0, "pop")]


# ====================================================================
# stick figure scenes


def _figure(cv, f, sc, ctx, ground=None, x=FIG_X):
    ground = sc.get("ground", 1370 if ground is None else ground)
    g_in = ctx.get("ground_in")
    if g_in is not None:
        ground = lerp(g_in, ground, ease_out(progress(f, 0, 12)))
    ctx["ground_out"] = ground
    keys = [(S(t), name) for t, name in sc.get("poses", [[0, "stand"]])]
    start = ctx.get("pose_in")
    if start is not None:
        # ease in from wherever the previous scene left the figure
        p = stick.timeline_pose(f, keys)
        t = ease_out(progress(f, 0, 10))
        p = stick.blend(start, p, t)
    else:
        p = stick.timeline_pose(f, keys)
    k = sc.get("fig_scale", 1.2)
    k_in = ctx.get("scale_in")
    if k_in is not None:
        k = lerp(k_in, k, ease_out(progress(f, 0, 12)))
    cv.rect(x - 150 * k, ground + 2, 300 * k, 6, NAVY_LIFT, r=3)
    rh, lh, hc = stick.draw(cv, x, ground, p, ctx["frame"], scale=k)
    if sc.get("sweat_at") is not None:
        stick.sweat(cv, hc, f, S(sc["sweat_at"]), k)
    ctx["pose_out"] = p
    ctx["scale_out"] = k
    return rh, lh, hc


def stick_beat(cv: Canvas, f, sc, dur, ctx):
    """Caption lines appear over a posed figure. Used for hook, turn and close."""
    a = out_alpha(f, dur) if sc.get("fade_out", True) else 1.0
    y = sc.get("top", CONTENT_TOP + 20)
    for ln in sc.get("lines", []):
        size = ln.get("size", 96)
        fam = ln.get("family", "display")
        weight = ln.get("weight", 700 if fam == "display" else 500)
        color = {"muted": MUTED, "green": GREEN}.get(ln.get("color"), WHITE)
        laid = layout(ln["text"], fam, weight, size, color=color, line_h=ln.get("line_h", 1.16))
        if f >= S(ln.get("at", 0)):
            op, dy = enter(f, S(ln.get("at", 0)))
            draw_laid(cv, laid, MARGIN, y + dy, fam, weight, op * a)
        y += laid.height + ln.get("gap", 34)
    if sc.get("strip"):
        _checkin_strip(cv, f, sc["strip"], y + 10, a)
    _figure(cv, f, sc, ctx)


def stick_beat_cues(sc):
    cues = [(ln.get("at", 0), ln.get("sfx", "pop")) for ln in sc.get("lines", [])]
    if sc.get("sweat_at") is not None:
        cues.append((sc["sweat_at"], "thud"))
    if sc.get("strip"):
        st = sc["strip"]
        cues += [(st.get("at", 1.0) + i * st.get("every", 0.22), "tick") for i in range(st.get("checked", 5))]
    return [c for c in cues if c[1]]


def _checkin_strip(cv, f, st, y, a):
    """A week of daily check-ins ticking off, with debit orders and payday marked."""
    days = st.get("labels", ["M", "T", "W", "T", "F", "S", "S"])
    n = len(days)
    gap = 14
    cell = (CONTENT_W - gap * (n - 1)) / n
    t0 = S(st.get("at", 1.0))
    every = S(st.get("every", 0.22))
    op, dy = enter(f, t0 - 6)
    for i, lab in enumerate(days):
        x = MARGIN + i * (cell + gap)
        cv.rect(x, y + dy, cell, cell * 1.25, NAVY_LIFT, op * a, r=18)
        cv.text(x + cell / 2, y + dy + 14, lab, "body", 600, 28, MUTED, op * a, anchor="ma")
        tag = st.get("tags", {}).get(str(i))
        if tag:
            cv.text(x + cell / 2, y + dy + cell * 1.25 - 16, tag, "body", 700, 20, GREEN, op * a, anchor="ms")
        if i < st.get("checked", 5) and f >= t0 + i * every:
            t = clamp((f - t0 - i * every) / 6)
            cv.circle(x + cell / 2, y + dy + cell * 0.66, 30 * (0.6 + 0.4 * t), GREEN, t * a)
            cv.check(x + cell / 2, y + dy + cell * 0.68, 30, NAVY, 6, t * a)


def stick_story(cv: Canvas, f, sc, dur, ctx):
    """Payday balance drains event by event; each event flies money off the
    figure and lands as a line in the ledger."""
    events = sc["events"]
    lead, every = S(sc.get("lead", 1.2)), S(sc.get("every", 2.3))
    et = [S(t) for t in sc["times"]] if sc.get("times") else [lead + i * every for i in range(len(events))]
    start_bal = sc["balance"]
    right = MARGIN + CONTENT_W

    # where are we in the story
    k = sum(1 for i in range(len(events)) if f >= et[i])
    day = events[k - 1]["day"] if k else events[0]["day"]

    # balance: counts down as each event's money lands
    bal = start_bal
    for i, ev in enumerate(events):
        t0 = et[i] + 10
        bal -= ev["amount"] * ease_out(progress(f, t0, 14))
    bal = round(bal)
    low = bal < sc.get("low_at", 2000)

    op_h, dy_h = enter(f)
    # day pill
    label = f"Day {day}"
    pw = text_w(label, "body", 700, 34) + 48
    cv.rect(MARGIN, CONTENT_TOP + dy_h, pw, 60, GREEN if not low else CORAL, op_h, r=30)
    cv.text(MARGIN + pw / 2, CONTENT_TOP + 12 + dy_h, label, "body", 700, 34, NAVY, op_h, anchor="ma")
    status = sc.get("status_start", "Payday") if k == 0 else (
        sc.get("status_end") if k == len(events) and f >= S(sc.get("status_end_at", 0)) and f >= et[-1] + 30 else None)
    if status:
        cv.text(MARGIN + pw + 24, CONTENT_TOP + 12 + dy_h, status, "body", 600, 36,
                CORAL if k else MUTED, op_h)
    cv.text(MARGIN, CONTENT_TOP + 78 + dy_h, rand(bal), "display", 700, 150,
            CORAL if low else WHITE, op_h)

    # ledger
    top, row_h = sc.get("ledger_top", 560), sc.get("row_h", 70)
    for i, ev in enumerate(events):
        t_land = et[i] + 12
        if f < t_land:
            continue
        op, dy = enter(f, t_land)
        y = top + i * row_h + dy
        cv.text(MARGIN, y + 8, f"Day {ev['day']}", "body", 500, 32, MUTED, op)
        cv.text(MARGIN + 140, y, ev["label"], "body", 500, 42, WHITE, op)
        cv.text(right, y, "−" + rand(ev["amount"]), "display", 600, 42, WHITE, op, anchor="ra")

    # figure, then money on top of it
    rh, lh, hc = _figure(cv, f, sc, ctx)
    for i, ev in enumerate(events):
        t0 = et[i]
        for j in range(3):
            tt = (f - t0 - j * 3) / 14
            if 0 <= tt <= 1:
                e = ease_out(tt)
                sx, sy = rh
                ex, ey = right - 60, top + i * row_h + 20
                cx, cy = lerp(sx, ex, 0.5) + 60, min(sy, ey) - 120
                x = (1 - e) ** 2 * sx + 2 * (1 - e) * e * cx + e * e * ex
                y = (1 - e) ** 2 * sy + 2 * (1 - e) * e * cy + e * e * ey
                stick.note(cv, x, y, scale=1.0 - 0.45 * e, alpha=1 - e ** 3, rot=-20 + 140 * e + j * 25)


def stick_story_cues(sc):
    lead, every = sc.get("lead", 1.2), sc.get("every", 2.3)
    cues = [(0.0, "ding")]
    times = sc.get("times") or [lead + i * every for i in range(len(sc["events"]))]
    cues += [(t, "whoosh") for t in times]
    if sc.get("sweat_at") is not None:
        cues.append((sc["sweat_at"], "thud"))
    return cues


REGISTRY = {
    "title": (title, title_cues),
    "list": (list_, list_cues),
    "calendar": (calendar, calendar_cues),
    "bigstat": (bigstat, bigstat_cues),
    "upload": (upload, upload_cues),
    "question": (question, question_cues),
    "stick_beat": (stick_beat, stick_beat_cues),
    "stick_story": (stick_story, stick_story_cues),
}

__all__ = ["REGISTRY", "S", "W"]

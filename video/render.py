#!/usr/bin/env python3
"""Render a Beyond Horizon short-form video from a JSON spec.

    python3 video/render.py video/specs/money-myths.json out/
    python3 video/render.py video/specs/money-myths.json out/ --stills   # key frames only

Writes <out>/<name>.mp4 (1080x1920, 30 fps, h264 + AAC), <name>_cover.jpg and
<name>_caption.txt. Needs Python 3 with Pillow and numpy, ffmpeg on PATH, and
for voiceover kokoro-onnx plus its model files (see bhvideo/voice.py).
No browser, so it runs anywhere ffmpeg does.

Timing. A scene with `vo` lines lasts as long as its voiceover needs. Any time
field in the scene (at, sub_at, strike_at, times, poses...) may be written as
`vo2` (when line 2 starts), `vo2e` (when it ends) or `vo2+0.4`, so what's on
screen lands on the word that's being said.
"""
from __future__ import annotations

import argparse
import copy
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import time

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from bhvideo import audio  # noqa: E402
from bhvideo.core import (  # noqa: E402
    BAR_H, BAR_Y, FPS, GREEN, H, LOGO_H, LOGO_TOP, MARGIN, NAVY, NAVY_LIFT, ROOT, W, WHITE,
    Canvas, FONTS, clamp, ease_out, logo,
)
from bhvideo.scenes import REGISTRY, S  # noqa: E402
from bhvideo.scenes2 import REGISTRY2  # noqa: E402

REGISTRY.update(REGISTRY2)
FIGURE = {"stick_beat", "stick_story", "quiz"}
TRANSITION = 9  # frames of slide between scenes
TOKEN = re.compile(r"^vo(\d+)(e?)([+-][\d.]+)?$")


# ---------------------------------------------------------------- planning

def _resolve(node, marks):
    if isinstance(node, dict):
        return {k: _resolve(v, marks) for k, v in node.items()}
    if isinstance(node, list):
        return [_resolve(v, marks) for v in node]
    if isinstance(node, str):
        m = TOKEN.match(node)
        if m:
            key = f"vo{m.group(1)}{m.group(2)}"
            if key not in marks:
                sys.exit(f"time token {node} refers to a voiceover line that doesn't exist")
            return marks[key] + float(m.group(3) or 0)
    return node


def plan(spec, with_voice=True):
    from bhvideo import voice as tts
    vname, speed = spec.get("voice", "af_heart"), spec.get("speed", 1.15)
    scenes, vo, t = [], [], 0
    for sc in spec["scenes"]:
        if sc["type"] not in REGISTRY:
            sys.exit(f"unknown scene type {sc['type']}")
        marks, cur = {}, sc.get("vo_lead", 0.3)
        for i, ln in enumerate(sc.get("vo", [])):
            text, gap = (ln["say"], ln.get("gap", 0)) if isinstance(ln, dict) else (ln, 0)
            if i:
                cur += 0.16
            cur += gap
            if with_voice:
                x = tts.say(text, vname, speed)
                d = len(x) / audio.SR
            else:
                x, d = None, 0.065 * len(text)  # rough, for --stills without a model
            marks[f"vo{i}"], marks[f"vo{i}e"] = cur, cur + d
            vo.append({"start": t / FPS + cur, "dur": d, "samples": x, "text": text,
                       "captions": sc.get("captions", True)})
            cur += d
        secs = max(sc.get("seconds", 0), cur + sc.get("vo_tail", 0.6)) if sc.get("vo") else sc["seconds"]
        rsc = _resolve(copy.deepcopy(sc), marks)
        d = S(secs)
        scenes.append((t, d, rsc))
        t += d
    return scenes, t, vo


def cues(scenes):
    out = []
    for i, (start, _, sc) in enumerate(scenes):
        _, cue_fn = REGISTRY[sc["type"]]
        out += [(start / FPS + t, name) for t, name in cue_fn(sc)]
        if i:
            out.append((start / FPS, "whoosh"))
    return out


# ---------------------------------------------------------------- captions

def caption_chunks(vo):
    """Split each spoken line into 1-4 word chunks with per-word times."""
    chunks = []
    for line in vo:
        if not line["captions"]:
            continue
        words = line["text"].split()
        groups, cur = [], []
        for w in words:
            cur.append(w)
            if len(cur) >= 4 or w[-1] in ".,?!:;" or (len(cur) >= 3 and len(" ".join(cur)) > 16):
                groups.append(cur)
                cur = []
        if cur:
            groups.append(cur)
        total = sum(len(w) + 1 for w in words)
        t = line["start"]
        for g in groups:
            ws = []
            for w in g:
                d = line["dur"] * (len(w) + 1) / total
                ws.append((w, t, t + d))
                t += d
            chunks.append({"start": ws[0][1], "end": ws[-1][2], "words": ws})
    return chunks


_F1 = {}


def font1x(size):
    if size not in _F1:
        _F1[size] = ImageFont.truetype(os.path.join(ROOT, "fonts", FONTS[("display", 700)]), size)
    return _F1[size]


def draw_caption(img, chunks, tsec, y):
    active = None
    for i, c in enumerate(chunks):
        nxt = chunks[i + 1]["start"] if i + 1 < len(chunks) else c["end"] + 0.4
        if c["start"] <= tsec < min(nxt, c["end"] + 0.4):
            active = c
            break
    if not active:
        return
    d = ImageDraw.Draw(img, "RGBA")
    size = 64
    f = font1x(size)
    texts = [w for w, _, _ in active["words"]]
    space = f.getlength(" ")
    widths = [f.getlength(w) for w in texts]
    total = sum(widths) + space * (len(texts) - 1)
    if total > W - 2 * MARGIN - 40:
        size = int(size * (W - 2 * MARGIN - 40) / total)
        f = font1x(size)
        widths = [f.getlength(w) for w in texts]
        space = f.getlength(" ")
        total = sum(widths) + space * (len(texts) - 1)
    pop = ease_out((tsec - active["start"]) / 0.12)
    dy = (1 - pop) * 14
    x0 = (W - total) / 2
    pad_x, pad_y = 30, 18
    d.rounded_rectangle([x0 - pad_x, y - pad_y + dy, x0 + total + pad_x, y + size * 1.1 + pad_y + dy],
                        radius=22, fill=(3, 20, 42, int(225 * pop)))
    x = x0
    for (w, a, b), ww in zip(active["words"], widths):
        on = a <= tsec < b + 0.05
        col = GREEN if on else WHITE
        d.text((x, y + dy), w, font=f, fill=(*col, int(255 * pop)))
        x += ww + space


# ---------------------------------------------------------------- compositing

def background(cv: Canvas, g):
    """Slow drifting rings and glows so the frame is never dead still."""
    t = g / FPS
    for i, (bx, by, r, sp, col, a) in enumerate((
        (180, 420, 420, 0.11, GREEN, 0.045),
        (930, 1350, 520, 0.08, NAVY_LIFT, 0.9),
        (820, 260, 260, 0.15, GREEN, 0.03),
    )):
        x = bx + 60 * math.sin(t * sp * 2 * math.pi + i)
        y = by + 80 * math.cos(t * sp * 2 * math.pi * 0.8 + i * 2)
        cv.circle(x, y, r, col, a)
    for i in range(3):
        x = 540 + 380 * math.sin(t * 0.07 * 2 * math.pi + i * 2.1)
        y = 960 + 700 * math.cos(t * 0.05 * 2 * math.pi + i * 1.7)
        cv.circle(x, y, 140 + 40 * i, GREEN, 0.06, width=3)


def zoom(img, z, cy=960):
    if z <= 1.0005:
        return img
    w, h = W / z, H / z
    x0, y0 = (W - w) / 2, clamp(cy - h / 2, 0, H - h)
    return img.resize((W, H), Image.BILINEAR, box=(x0, y0, x0 + w, y0 + h))


def overlay_chrome(img, g, total):
    lg = logo()
    lw = int(lg.width * LOGO_H / lg.height)
    img.paste(lg.resize((lw, LOGO_H), Image.LANCZOS), (MARGIN, LOGO_TOP), lg.resize((lw, LOGO_H), Image.LANCZOS))
    d = ImageDraw.Draw(img)
    bw = W - MARGIN * 2
    d.rounded_rectangle([MARGIN, BAR_Y, MARGIN + bw, BAR_Y + BAR_H], radius=4, fill=NAVY_LIFT)
    d.rounded_rectangle([MARGIN, BAR_Y, MARGIN + max(BAR_H, bw * g / max(1, total - 1)), BAR_Y + BAR_H],
                        radius=4, fill=GREEN)


def frames(scenes, total, vo, only=None):
    ctx = {"pose_in": None}
    chunks = caption_chunks(vo)
    prev_last = None
    for si, (start, dur, sc) in enumerate(scenes):
        draw, cue_fn = REGISTRY[sc["type"]]
        fig = sc["type"] in FIGURE
        for key in ("pose", "scale", "ground"):
            ctx[f"{key}_in"] = ctx.get(f"{key}_out") if fig else None
            ctx.pop(f"{key}_out", None)
        punches = [S(t) for t, n in cue_fn(sc) if n in ("ding", "thud")] + [S(t) for t in sc.get("punch", [])]
        last = None
        for f in range(dur):
            g = start + f
            ctx["frame"] = g
            need = only is None or g in only or f == dur - 1
            if not need:
                continue
            cv = Canvas()
            background(cv, g)
            draw(cv, f, sc, dur, ctx)
            img = cv.finish_image()
            z = 1 + 0.035 * (f / max(1, dur))
            for p in punches:
                if f >= p:
                    z += 0.05 * math.exp(-(f - p) / 7) * min(1, (f - p + 1) / 3)
            img = zoom(img, z, sc.get("zoom_y", 900))
            if si and f < TRANSITION and prev_last is not None:
                e = ease_out((f + 1) / TRANSITION)
                comp = Image.new("RGB", (W, H), NAVY)
                comp.paste(prev_last, (int(-W * e), 0))
                comp.paste(img, (int(W * (1 - e)), 0))
                img = comp
            if f == dur - 1:
                last = img.copy()
            if only is not None and g not in only:
                continue
            draw_caption(img, chunks, g / FPS, sc.get("cap_y", 1395))
            overlay_chrome(img, g, total)
            yield g, img
        prev_last = last


# ---------------------------------------------------------------- checks

def check(spec, scenes, total):
    problems = []
    secs = total / FPS
    if not 8 <= secs <= 75:
        problems.append(f"duration {secs:.1f}s outside 8-75s")
    if not spec.get("caption", "").strip().endswith("?"):
        problems.append("caption must end in a question")
    if len(spec.get("hashtags", [])) != 5:
        problems.append("exactly 5 hashtags")
    if re.search(r"R\d{1,3},\d{3}", json.dumps(spec)):
        problems.append("amounts use a space as the thousands separator, never a comma")
    for _, _, sc in scenes:
        if sc["type"] == "stick_story":
            spent = sum(e["amount"] for e in sc["events"])
            if sc["balance"] - spent != sc["ends_at"]:
                problems.append(f"story arithmetic: {sc['balance']} - {spent} != {sc['ends_at']}")
        if sc["type"] == "quiz":
            for o in sc["options"]:
                a_, b_ = o["calc"]
                if a_ * b_ != o["yearly"]:
                    problems.append(f"quiz: {a_} x {b_} != {o['yearly']}")
            top = max(sc["options"], key=lambda o: o["yearly"])
            if "AB"[sc["options"].index(top)] != sc["winner"]:
                problems.append("quiz winner is not the bigger yearly figure")
        if sc["type"] == "list" and "total" in sc:
            got = sum(i["amount"] for i in sc["items"])
            if got != sc["total"]:
                problems.append(f"list items sum to {got}, spec says {sc['total']}")
    return problems


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("spec")
    ap.add_argument("out")
    ap.add_argument("--stills", action="store_true", help="write key frames as JPEG, no video")
    ap.add_argument("--no-voice", action="store_true", help="skip TTS (timings estimated)")
    a = ap.parse_args()

    spec = json.load(open(a.spec))
    name = os.path.splitext(os.path.basename(a.spec))[0]
    os.makedirs(a.out, exist_ok=True)
    scenes, total, vo = plan(spec, with_voice=not a.no_voice)
    problems = check(spec, scenes, total)
    if problems:
        sys.exit("spec problems:\n  " + "\n  ".join(problems))
    print(f"{name}: {len(scenes)} scenes, {total / FPS:.1f}s, {total} frames, {len(vo)} voice lines")

    cover_at = S(spec.get("cover_at", 1.5))
    if a.stills:
        picks = {s + int(d * q) for s, d, _ in scenes for q in (0.35, 0.8)} | {cover_at}
        for g, img in frames(scenes, total, vo, only=picks):
            img.save(os.path.join(a.out, f"{name}_f{g:04d}.jpg"), quality=90)
        print("stills written")
        return

    with tempfile.TemporaryDirectory() as tmp:
        wav = os.path.join(tmp, "audio.wav")
        audio.build(total / FPS, cues(scenes), wav, style=spec.get("music", "amapiano"), voice=vo)
        mp4 = os.path.join(a.out, f"{name}.mp4")
        cmd = [
            "ffmpeg", "-y", "-loglevel", "error",
            "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
            "-i", wav,
            "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p",
            "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
            "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", "44100",
            "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", mp4,
        ]
        p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        t0 = time.time()
        for g, img in frames(scenes, total, vo):
            p.stdin.write(img.tobytes())
            if g == cover_at:
                img.save(os.path.join(a.out, f"{name}_cover.jpg"), quality=92)
            if g % 300 == 0:
                print(f"  frame {g}/{total}  {time.time() - t0:.0f}s")
        p.stdin.close()
        if p.wait():
            sys.exit("ffmpeg failed")

    with open(os.path.join(a.out, f"{name}_caption.txt"), "w") as fh:
        fh.write(spec.get("caption", "").strip() + "\n\n" + " ".join(spec.get("hashtags", [])) + "\n")
    print(f"wrote {mp4}")


if __name__ == "__main__":
    main()

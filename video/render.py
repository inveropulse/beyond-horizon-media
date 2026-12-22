#!/usr/bin/env python3
"""Render a Beyond Horizon short-form video from a JSON spec.

    python3 video/render.py video/specs/debit-orders.json out/
    python3 video/render.py video/specs/debit-orders.json out/ --stills   # key frames only

Writes <out>/<name>.mp4 (1080x1920, 30 fps, h264 + AAC), <name>_cover.jpg and
<name>_caption.txt. Needs Python 3 with Pillow and numpy, and ffmpeg on PATH.
No browser, so it runs anywhere ffmpeg does.
"""
from __future__ import annotations

import argparse
import json
import re
import os
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from bhvideo import audio  # noqa: E402
from bhvideo.core import FPS, H, W, Canvas, chrome  # noqa: E402
from bhvideo.scenes import REGISTRY, S  # noqa: E402
from bhvideo.scenes2 import REGISTRY2  # noqa: E402

REGISTRY.update(REGISTRY2)
FIGURE = {"stick_beat", "stick_story", "quiz"}


def plan(spec):
    out, t = [], 0
    for sc in spec["scenes"]:
        if sc["type"] not in REGISTRY:
            sys.exit(f"unknown scene type {sc['type']}")
        d = S(sc["seconds"])
        out.append((t, d, sc))
        t += d
    return out, t


def frames(spec, only=None):
    scenes, total = plan(spec)
    ctx = {"pose_in": None}
    for start, dur, sc in scenes:
        draw, _ = REGISTRY[sc["type"]]
        is_stick = sc["type"] in FIGURE
        ctx["pose_in"] = ctx.get("pose_out") if is_stick else None
        ctx["scale_in"] = ctx.get("scale_out") if is_stick else None
        ctx.pop("pose_out", None)
        ctx.pop("scale_out", None)
        for f in range(dur):
            g = start + f
            ctx["frame"] = g
            if only is not None and g not in only:
                # still advance pose state for continuity
                if sc["type"] in FIGURE and f == dur - 1:
                    cv = Canvas()
                    draw(cv, f, sc, dur, ctx)
                continue
            cv = Canvas()
            draw(cv, f, sc, dur, ctx)
            chrome(cv, g, total)
            yield g, cv


def cues(spec):
    scenes, _ = plan(spec)
    out = []
    for start, _, sc in scenes:
        _, cue_fn = REGISTRY[sc["type"]]
        out += [(start / FPS + t, name) for t, name in cue_fn(sc)]
    return out


def check(spec):
    """Gates, in the spirit of scripts/validate.py."""
    problems = []
    _, total = plan(spec)
    secs = total / FPS
    if not 8 <= secs <= 60:
        problems.append(f"duration {secs:.1f}s outside 8-60s")
    cap = spec.get("caption", "").strip()
    if not cap.endswith("?"):
        problems.append("caption must end in a question")
    if len(spec.get("hashtags", [])) != 5:
        problems.append("exactly 5 hashtags")
    if re.search(r"R\d{1,3},\d{3}", json.dumps(spec)):
        problems.append("amounts use a space as the thousands separator, never a comma")
    for sc in spec["scenes"]:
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
                problems.append(f"quiz winner should be {'AB'[sc['options'].index(top)]}")
        if sc["type"] == "bars":
            pass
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
    a = ap.parse_args()

    spec = json.load(open(a.spec))
    name = os.path.splitext(os.path.basename(a.spec))[0]
    os.makedirs(a.out, exist_ok=True)
    problems = check(spec)
    if problems:
        sys.exit("spec problems:\n  " + "\n  ".join(problems))
    scenes, total = plan(spec)
    print(f"{name}: {len(scenes)} scenes, {total / FPS:.1f}s, {total} frames")

    cover_at = S(spec.get("cover_at", 1.5))
    if a.stills:
        picks = {s + int(d * q) for s, d, _ in scenes for q in (0.35, 0.8)} | {cover_at}
        for g, cv in frames(spec, only=picks):
            cv.finish_image().save(os.path.join(a.out, f"{name}_f{g:04d}.jpg"), quality=90)
        print("stills written")
        return

    with tempfile.TemporaryDirectory() as tmp:
        wav = os.path.join(tmp, "audio.wav")
        audio.build(total / FPS, cues(spec), wav, style=spec.get("music", "amapiano"))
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
        for g, cv in frames(spec):
            p.stdin.write(cv.finish())
            if g == cover_at:
                cv.finish_image().save(os.path.join(a.out, f"{name}_cover.jpg"), quality=92)
            if g % 150 == 0:
                print(f"  frame {g}/{total}  {time.time() - t0:.0f}s")
        p.stdin.close()
        if p.wait():
            sys.exit("ffmpeg failed")

    tags = " ".join(spec.get("hashtags", []))
    with open(os.path.join(a.out, f"{name}_caption.txt"), "w") as fh:
        fh.write(spec.get("caption", "").strip() + "\n\n" + tags + "\n")
    print(f"wrote {mp4}")


if __name__ == "__main__":
    main()

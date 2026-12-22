"""Synthesised sound: a soft pad bed plus UI effects on the scene cues.

Everything here is generated, so there is nothing to license. The music bed
comes from music.py; a trending sound can still be layered on in the TikTok or
Instagram app, or attached through Buffer's Instagram audio search.
"""
from __future__ import annotations

import wave

import numpy as np

SR = 44100


def _env(n, attack, release):
    a = max(1, int(attack * SR))
    e = np.ones(n)
    e[:a] = np.linspace(0, 1, a)
    e *= np.exp(-np.arange(n) / (release * SR))
    return e


def sfx(name: str) -> np.ndarray:
    if name == "pop":
        n = int(0.09 * SR)
        t = np.arange(n) / SR
        f = 900 * np.exp(-t * 30) + 300
        return 0.35 * np.sin(2 * np.pi * np.cumsum(f) / SR) * _env(n, 0.002, 0.03)
    if name == "tick":
        n = int(0.05 * SR)
        t = np.arange(n) / SR
        return 0.22 * np.sin(2 * np.pi * 1800 * t) * _env(n, 0.001, 0.012)
    if name == "ding":
        n = int(0.9 * SR)
        t = np.arange(n) / SR
        s = sum(a * np.sin(2 * np.pi * f * t) for f, a in ((1318.5, 1), (1975.5, 0.45), (2637, 0.2)))
        return 0.22 * s * _env(n, 0.003, 0.28)
    if name == "whoosh":
        n = int(0.35 * SR)
        rng = np.random.default_rng(7)
        noise = rng.standard_normal(n)
        # crude band sweep: smooth the noise with a moving window that shrinks
        out = np.zeros(n)
        k = np.linspace(40, 6, n).astype(int)
        cs = np.cumsum(np.concatenate([[0], noise]))
        idx = np.arange(n)
        lo = np.clip(idx - k, 0, n)
        out = (cs[idx + 1] - cs[lo]) / np.maximum(1, idx + 1 - lo)
        env = np.sin(np.linspace(0, np.pi, n)) ** 2
        return 0.5 * out * env
    if name == "thud":
        n = int(0.5 * SR)
        t = np.arange(n) / SR
        f = 110 * np.exp(-t * 6) + 45
        return 0.6 * np.sin(2 * np.pi * np.cumsum(f) / SR) * _env(n, 0.002, 0.16)
    raise ValueError(f"unknown sfx {name}")


def pad(seconds: float, bpm: float = 84) -> np.ndarray:
    """Four soft chords, looped. Am - F - C - G, one bar each."""
    n = int(seconds * SR)
    out = np.zeros(n)
    bar = 4 * 60 / bpm
    chords = [(220.0, 261.63, 329.63), (174.61, 220.0, 261.63), (196.0, 261.63, 329.63), (196.0, 246.94, 293.66)]
    t_all = np.arange(n) / SR
    i = 0
    start = 0.0
    while start < seconds:
        a, b = int(start * SR), min(n, int((start + bar + 0.6) * SR))
        t = t_all[a:b] - start
        ch = chords[i % 4]
        s = sum(np.sin(2 * np.pi * f * t) + 0.3 * np.sin(2 * np.pi * 2 * f * t) for f in ch)
        s += 0.6 * np.sin(2 * np.pi * ch[0] / 2 * t)
        env = np.minimum(1, t / 0.5) * np.minimum(1, np.maximum(0, (bar + 0.6 - t) / 0.6))
        out[a:b] += s * env
        start += bar
        i += 1
    # gentle tremolo so it breathes
    out *= 0.85 + 0.15 * np.sin(2 * np.pi * 0.25 * t_all)
    return out / np.max(np.abs(out)) * 0.12


def build(seconds: float, cues: list, path: str, style: str | None = "amapiano", voice: list | None = None):
    """Music bed, ducked under the voiceover, plus effects on the cues."""
    from .music import bed
    n = int(seconds * SR)
    music = bed(style, seconds) if style else np.zeros(n)
    vox = np.zeros(n)
    duck = np.ones(n)
    for line in voice or []:
        x = line.get("samples")
        if x is None:
            continue
        a = int(line["start"] * SR)
        b = min(n, a + len(x))
        vox[a:b] += x[: b - a]
        duck[max(0, a - int(0.08 * SR)):min(n, b + int(0.25 * SR))] = 0.32
    # smooth the ducking so the music breathes rather than jumps
    k = int(0.12 * SR)
    c = np.cumsum(np.concatenate([[0.0], duck]))
    sm = (c[k:] - c[:-k]) / k
    duck = np.concatenate([sm, np.full(n - len(sm), duck[-1])])
    fx = np.zeros(n)
    for t, name in cues:
        e = sfx(name)
        a = int(t * SR)
        if a >= n:
            continue
        b = min(n, a + len(e))
        fx[a:b] += e[: b - a]
    has_voice = np.any(vox)
    mix = music * duck * (0.55 if has_voice else 1.0) + fx * (0.7 if has_voice else 1.4) + vox * 1.0
    f = int(0.5 * SR)
    mix[-f:] *= np.linspace(1, 0, f)
    # gentle saturation as a limiter so the loudness pass has headroom
    mix = mix / (np.max(np.abs(mix)) + 1e-9)
    mix = np.tanh(mix * 1.8) / np.tanh(1.8) * 0.92
    pcm = (mix * 32767).astype(np.int16)
    stereo = np.repeat(pcm[:, None], 2, axis=1)
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(stereo.tobytes())

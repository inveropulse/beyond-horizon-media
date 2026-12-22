"""Synthesised music beds with drums, bass, chords and a hook.

The first version used soft low sine pads, which phone speakers barely
reproduce, so the videos sounded silent. These beds put their energy where a
phone can play it (claps, hats, shakers, plucked chords with harmonics, a
saturated log-drum bass) and the final mix is loudness-normalised in ffmpeg.

All generated, nothing to license. Styles:
  amapiano  112 BPM, log drum, shaker, airy chords
  gameshow  124 BPM, four-on-the-floor, bright plucks
  lofi       86 BPM, swung boom-bap, mellow keys, vinyl hiss
"""
from __future__ import annotations

import numpy as np

SR = 44100
RNG = np.random.default_rng(11)


def _t(sec):
    return np.arange(int(sec * SR)) / SR


def _hp(x, n=1):
    for _ in range(n):
        x = np.diff(x, prepend=0.0)
    return x


def _lp(x, k):
    """Moving-average low-pass, k samples."""
    if k <= 1:
        return x
    c = np.cumsum(np.concatenate([[0.0], x]))
    out = (c[k:] - c[:-k]) / k
    return np.concatenate([out, np.zeros(len(x) - len(out))])


def note_hz(n):
    return 440.0 * 2 ** ((n - 69) / 12)


# ---------------------------------------------------------------- voices

def kick(level=1.0):
    t = _t(0.35)
    f = 48 + 110 * np.exp(-t * 32)
    body = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 9)
    click = _hp(RNG.standard_normal(len(t))) * np.exp(-t * 400) * 0.25
    return level * np.tanh(1.6 * (body + click))


def clap(level=1.0):
    t = _t(0.22)
    n = _hp(RNG.standard_normal(len(t)), 1)
    env = np.zeros(len(t))
    for d in (0.0, 0.011, 0.022):
        i = int(d * SR)
        env[i:] += np.exp(-(t[: len(t) - i]) * (90 if d < 0.02 else 22))
    return level * 0.5 * n * env


def hat(level=1.0, open_=False):
    t = _t(0.18 if open_ else 0.05)
    n = _hp(RNG.standard_normal(len(t)), 2)
    return level * 0.18 * n * np.exp(-t * (18 if open_ else 85))


def shaker(level=1.0):
    t = _t(0.07)
    n = _hp(RNG.standard_normal(len(t)), 2)
    env = np.minimum(1, t / 0.015) * np.exp(-t * 55)
    return level * 0.12 * n * env


def log_drum(midi, level=1.0, dur=0.42):
    """The amapiano log drum: a pitched, gliding, saturated bass hit."""
    t = _t(dur)
    f0 = note_hz(midi)
    f = f0 * (1 + 0.5 * np.exp(-t * 40))
    ph = 2 * np.pi * np.cumsum(f) / SR
    x = np.sin(ph) + 0.35 * np.sin(2 * ph)
    return level * 0.55 * np.tanh(2.8 * x) * np.exp(-t * 6.5) * np.minimum(1, t / 0.004)


def sub_bass(midi, dur, level=1.0):
    t = _t(dur)
    f = note_hz(midi)
    x = np.sin(2 * np.pi * f * t) + 0.25 * np.sin(4 * np.pi * f * t)
    env = np.minimum(1, t / 0.01) * np.minimum(1, (dur - t) / 0.05)
    return level * 0.45 * np.tanh(1.5 * x) * env


def keys(midis, dur, level=1.0, bright=1.0):
    """Electric-piano-ish chord: decaying harmonics, audible on small speakers."""
    t = _t(dur)
    out = np.zeros(len(t))
    for m in midis:
        f = note_hz(m)
        for h, a in ((1, 1.0), (2, 0.45 * bright), (3, 0.22 * bright), (4, 0.12 * bright)):
            out += a * np.sin(2 * np.pi * f * h * t) * np.exp(-t * (2.2 + h * 1.4))
    env = np.minimum(1, t / 0.006) * np.minimum(1, (dur - t) / 0.04)
    return level * 0.11 * out * env


def pluck(midi, dur=0.3, level=1.0):
    t = _t(dur)
    f = note_hz(midi)
    x = sum(a * np.sin(2 * np.pi * f * h * t) for h, a in ((1, 1), (2, 0.5), (3, 0.3), (5, 0.12)))
    return level * 0.16 * x * np.exp(-t * 9) * np.minimum(1, t / 0.003)


# ---------------------------------------------------------------- arrangement

def _place(buf, x, at):
    a = int(at * SR)
    if a >= len(buf):
        return
    b = min(len(buf), a + len(x))
    buf[a:b] += x[: b - a]


STYLES = {
    "amapiano": dict(bpm=112, prog=[(57, 60, 64, 67), (50, 57, 60, 65), (55, 59, 62, 65), (48, 55, 59, 64)],
                     roots=[45, 38, 43, 36], hook=[76, 74, 72, 69, 72, 74, 72, 67]),
    "gameshow": dict(bpm=124, prog=[(60, 64, 67, 72), (57, 60, 64, 69), (53, 57, 60, 65), (55, 59, 62, 67)],
                     roots=[48, 45, 41, 43], hook=[79, 76, 79, 81, 79, 76, 74, 76]),
    "lofi": dict(bpm=86, prog=[(53, 57, 60, 64), (52, 55, 59, 62), (50, 53, 57, 60), (55, 59, 62, 65)],
                 roots=[41, 40, 38, 43], hook=[72, 69, 67, 69, 72, 74, 72, 69]),
}


def bed(style: str, seconds: float) -> np.ndarray:
    st = STYLES[style]
    beat = 60 / st["bpm"]
    bar = 4 * beat
    n = int(seconds * SR) + SR
    drums, bass, harm, lead = (np.zeros(n) for _ in range(4))
    bars = int(seconds / bar) + 1
    for b in range(bars):
        t0 = b * bar
        ci = b % 4
        chord = st["prog"][ci]
        root = st["roots"][ci]
        intro = b == 0  # first bar lighter, so the hook line lands on its own
        if style == "amapiano":
            for q in range(4):
                _place(drums, kick(0.4), t0 + q * beat)
            for q in (1, 3):
                _place(drums, clap(0.8), t0 + q * beat)
            for s in range(16):
                _place(drums, shaker(1.0 if s % 2 else 0.55), t0 + s * beat / 4)
            for off, iv in ((0.0, 0), (0.75, 0), (1.5, 7), (2.5, 0), (3.25, 12)):
                if not intro:
                    _place(bass, log_drum(root + iv - 12 + 12), t0 + off * beat)
            for off in (0.5, 1.75, 2.5, 3.5):
                _place(harm, keys(chord, beat * 0.9, 1.0), t0 + off * beat)
        elif style == "gameshow":
            for q in range(4):
                _place(drums, kick(0.45), t0 + q * beat)
                _place(drums, hat(0.9, open_=True), t0 + (q + 0.5) * beat)
            for q in (1, 3):
                _place(drums, clap(0.9), t0 + q * beat)
            for e in range(8):
                _place(bass, sub_bass(root + (12 if e % 2 else 0), beat / 2 * 0.9, 0.9), t0 + e * beat / 2)
            for q in range(4):
                _place(harm, keys([m + 12 for m in chord], beat * 0.45, 0.8, bright=1.4), t0 + (q + 0.5) * beat)
        else:  # lofi
            sw = beat / 2 * 1.18
            for off in (0.0, 1.5 * beat, 2.5 * beat):
                _place(drums, kick(0.45), t0 + off)
            for q in (1, 3):
                _place(drums, clap(0.7), t0 + q * beat)
            for e in range(8):
                pos = (e // 2) * beat + (sw if e % 2 else 0)
                _place(drums, hat(0.7 if e % 2 else 1.0), t0 + pos)
            _place(bass, sub_bass(root, bar * 0.95, 0.9), t0)
            _place(harm, keys(chord, bar * 0.98, 1.3, bright=1.1), t0)
        if b % 2 == 1 and not intro:
            for i, m in enumerate(st["hook"]):
                _place(lead, pluck(m, beat * 0.45, 0.9), t0 + i * beat / 2)
    mix = 1.0 * drums + 0.5 * bass + 2.2 * harm + 1.4 * lead
    if style == "lofi":
        mix += 0.012 * _lp(RNG.standard_normal(n), 3)
    mix = mix[: int(seconds * SR)]
    return mix / (np.max(np.abs(mix)) + 1e-9) * 0.5

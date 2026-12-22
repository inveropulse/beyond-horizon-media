"""Voiceover with Kokoro (open-weights TTS, Apache-2.0), run locally.

Each line of a scene's `vo` is synthesised on its own. That gives exact start
and end times per line, which drive the on-screen events and the captions,
with no speech-to-text alignment step.

Model files (about 350 MB, downloaded once):
    https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx
    https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin
Put them in $BH_TTS_DIR (default ~/.cache/kokoro). `pip install kokoro-onnx`.

Write VO the way it should be said: "fifteen hundred rand", not "R1 500".
"""
from __future__ import annotations

import hashlib
import os

import numpy as np

SR = 44100
_K = None


def _model():
    global _K
    if _K is None:
        from kokoro_onnx import Kokoro
        d = os.environ.get("BH_TTS_DIR", os.path.expanduser("~/.cache/kokoro"))
        _K = Kokoro(os.path.join(d, "kokoro-v1.0.onnx"), os.path.join(d, "voices-v1.0.bin"))
    return _K


def _resample(x, sr_in):
    if sr_in == SR:
        return x
    n = int(len(x) * SR / sr_in)
    return np.interp(np.linspace(0, len(x) - 1, n), np.arange(len(x)), x)


def _trim(x, thresh=0.01):
    idx = np.where(np.abs(x) > thresh)[0]
    if not len(idx):
        return x
    a = max(0, idx[0] - int(0.02 * SR))
    b = min(len(x), idx[-1] + int(0.06 * SR))
    return x[a:b]


def say(text: str, voice: str = "af_heart", speed: float = 1.08) -> np.ndarray:
    cache = os.path.join(os.environ.get("BH_TTS_CACHE", "/tmp/bh-tts-cache"))
    os.makedirs(cache, exist_ok=True)
    key = hashlib.sha1(f"{voice}|{speed}|{text}".encode()).hexdigest()[:16]
    path = os.path.join(cache, key + ".npy")
    if os.path.exists(path):
        return np.load(path)
    lang = "en-gb" if voice.startswith("b") else "en-us"
    samples, sr = _model().create(text, voice=voice, speed=speed, lang=lang)
    x = _trim(_resample(np.asarray(samples, dtype=np.float64), sr))
    x = x / (np.max(np.abs(x)) + 1e-9) * 0.9
    np.save(path, x)
    return x

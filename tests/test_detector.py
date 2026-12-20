"""Simulated alarms and household noise against the real detector code.

Run: uv run --with numpy --with scipy tests/test_detector.py
Simulation only: it does not replace holding the test button on every alarm.
"""

import pathlib
import re
import subprocess
import sys
import tempfile

import numpy as np
from scipy.signal import fftconvolve, lfilter

HERE = pathlib.Path(__file__).parent
FS = 16000
rng = np.random.default_rng(7)


def tone(seconds, hz, harmonics=True):
    t = np.arange(int(seconds * FS)) / FS
    x = np.sin(2 * np.pi * hz * t) + (
        0.3 * np.sin(4 * np.pi * hz * t) if harmonics and hz < 3900 else 0
    )
    ramp = min(len(x) // 4, 48)
    x[:ramp] *= np.linspace(0, 1, ramp)
    x[-ramp:] *= np.linspace(1, 0, ramp)
    return x


def beeps(hz, n, on, off, pause, secs, start=1.0):
    out = np.zeros(int(secs * FS))
    t = start
    while t < secs:
        for _ in range(n):
            x = tone(on, hz)
            i = int(t * FS)
            if i + len(x) < len(out):
                out[i : i + len(x)] += x
            t += on + off
        t += pause - off
    return out


def smoke(hz=3200, secs=25, s=1.0, start=1.0):
    return beeps(hz, 3, 0.5 * s, 0.5 * s, 1.5 * s, secs, start)


def co(hz=3200, secs=25, s=1.0, start=1.0):
    return beeps(hz, 4, 0.1 * s, 0.1 * s, 5 * s, secs, start)


def gain(x, db):
    return x * 10 ** (db / 20)


def room(x, rt60):
    n = int(rt60 * FS)
    ir = rng.standard_normal(n) * 10 ** (-3 * np.arange(n) / n)
    ir /= np.sqrt((ir**2).sum())
    ir *= 0.7
    ir[0] = 1
    return fftconvolve(x, ir)[: len(x)]


def noise(secs, db):
    return gain(rng.standard_normal(int(secs * FS)), db)


def speech(secs, db):
    """Speech-like: pitched buzz through moving formants, in syllables."""
    n = int(secs * FS)
    f0 = 120 + 40 * np.sin(2 * np.pi * 0.7 * np.arange(n) / FS)
    buzz = np.sign(np.sin(np.cumsum(2 * np.pi * f0 / FS))) + 0.3 * rng.standard_normal(n)
    buzz = lfilter([1], [1, -1.3, 0.8], buzz)
    env = np.clip(np.sin(2 * np.pi * 3.5 * np.arange(n) / FS), 0, 1)
    x = buzz * env
    return gain(x / np.abs(x).max(), db)


def music(secs, db):
    out = np.zeros(int(secs * FS))
    t = 0.0
    while t < secs - 1:
        d = rng.choice([0.125, 0.25, 0.5])
        x = tone(d * 0.9, 440 * 2 ** (rng.integers(-12, 40) / 12))
        i = int(t * FS)
        out[i : i + len(x)] += x
        t += d
    return gain(out, db)


def run(binary, x):
    pcm = (np.clip(x, -1, 1) * 32767).astype("<i2").tobytes()
    out = subprocess.run([binary], input=pcm, capture_output=True, check=True).stdout.decode()
    m = re.match(r"smoke=(\S+) co=(\S+) (.*)", out)
    s, c = float(m[1]), float(m[2])
    return ("smoke" if s > 0 else "") + ("co" if c > 0 else ""), max(s, c), m[3]


cases = []
for hz in (2900, 3030, 3100, 3200, 3315, 3400, 3500):
    cases += [
        (f"smoke {hz} Hz", "smoke", gain(smoke(hz), -20) + noise(25, -65)),
        (f"CO {hz} Hz", "co", gain(co(hz), -20) + noise(25, -65)),
    ]
for s in (0.9, 1.1):
    cases += [
        (f"smoke timing x{s}", "smoke", gain(smoke(s=s, secs=30), -20) + noise(30, -65)),
        (f"CO timing x{s}", "co", gain(co(s=s, secs=30), -20) + noise(30, -65)),
    ]
for lv in (-40, -50, -60):
    cases += [
        (f"smoke, faint {lv} dB", "smoke", gain(smoke(), lv) + noise(25, -70)),
        (f"CO, faint {lv} dB", "co", gain(co(), lv) + noise(25, -70)),
    ]
cases += [
    ("smoke, clipping loud", "smoke", gain(smoke(), 12)),
    ("CO, clipping loud", "co", gain(co(), 12)),
    ("smoke over talking", "smoke", gain(smoke(), -25) + speech(25, -20)),
    ("CO over talking", "co", gain(co(), -25) + speech(25, -20)),
    ("smoke over music", "smoke", gain(smoke(secs=40), -15) + music(40, -30)),
    (
        "two smoke alarms in step",
        "smoke",
        gain(smoke(3100), -25) + gain(smoke(3350), -40) + noise(25, -65),
    ),
    (
        "two smoke alarms out of step, one far",
        "smoke",
        gain(smoke(3100), -25) + gain(smoke(3350, start=1.7), -40) + noise(25, -65),
    ),
    (
        "two smoke alarms out of step, same loudness",
        "smoke",
        gain(smoke(3100, 60), -25) + gain(smoke(3350, 60, start=1.7), -25) + noise(60, -65),
    ),
    (
        "CO slowing to one pattern a minute",
        "co",
        gain(np.r_[co(secs=30), beeps(3200, 4, 0.1, 0.1, 60, 180)], -20) + noise(210, -65),
    ),
    ("quiet room", "", noise(60, -65)),
    ("loud hiss", "", noise(60, -20)),
    ("talking", "", speech(120, -15)),
    ("music", "", music(600, -20)),
    ("steady 3.2 kHz tone", "", gain(tone(60, 3200), -20)),
    ("low-battery chirp", "", gain(beeps(3200, 1, 0.05, 0, 30, 120), -20)),
    (
        "microwave: 3 long beeps, once",
        "",
        gain(np.r_[beeps(2900, 3, 0.5, 0.5, 99, 5), np.zeros(20 * FS)], -20),
    ),
    ("microwave: 3 long beeps every minute", "", gain(beeps(2900, 3, 0.5, 0.5, 60, 240), -20)),
    ("timer: 4 quick beeps every second", "", gain(beeps(3000, 4, 0.06, 0.06, 0.6, 60), -20)),
    ("timer: steady beeping", "", gain(beeps(3000, 1, 0.5, 0, 0.5, 60), -20)),
    ("dryer: 5 half-second beeps", "", gain(beeps(3000, 5, 0.5, 0.5, 5, 60), -20)),
    ("smoke test button, one pattern", "", gain(np.r_[smoke(secs=4), np.zeros(20 * FS)], -20)),
]

with tempfile.TemporaryDirectory() as tmp:
    binary = f"{tmp}/run"
    subprocess.run(
        ["c++", "-std=c++17", "-O2", "-Wall", str(HERE / "run.cpp"), "-o", binary], check=True
    )
    bad = 0
    for name, want, x in cases:
        got, when, extra = run(binary, x)
        ok = got == want
        bad += not ok
        print(
            f"{'ok  ' if ok else 'FAIL'} {name:46} got={got or 'nothing':9} {f'after {when - 1:.1f}s' if got else '':13} {extra}"
        )
print(f"{len(cases) + 8 - bad}/{len(cases) + 8} passed")
sys.exit(bool(bad))

"""Simulated alarms and household noise against the real detector code.

Run: uv run --with numpy --with scipy tests/test_detector.py
Simulation only: it does not replace holding the test button on every alarm.
"""

import pathlib
import re
import subprocess
import sys
import tempfile
import wave
from concurrent.futures import ThreadPoolExecutor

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


def sweeping(n, on, off, pause, secs, rate):
    """First Alert "spread spectrum" horn: sweeps 2200-3400 Hz. The manuals give
    the range but not the speed, so the tests try a wide spread of speeds."""
    out = np.zeros(int(secs * FS))
    at = 1.0
    k = np.arange(int(on * FS)) / FS
    x = np.sin(2 * np.pi * np.cumsum(2200 + 1200 * ((k * rate) % 1)) / FS)
    while at < secs - on:
        for _ in range(n):
            i = int(at * FS)
            if i + len(x) < len(out):
                out[i : i + len(x)] += x
            at += on + off
        at += pause - off
    return out


def recorded(n, on, off, pause, secs):
    """A real warbling horn, cut into beeps. Each beep starts elsewhere in the clip."""
    with wave.open(str(HERE / "audio" / "warbling-horn.wav")) as w:
        clip = np.frombuffer(w.readframes(w.getnframes()), "<i2") / 32768
    out = np.zeros(int(secs * FS))
    at, beep = 1.0, 0
    while at < secs - on:
        for _ in range(n):
            j = int((beep * 0.37 % 4) * FS)
            x = clip[j : j + int(on * FS)]
            i = int(at * FS)
            if i + len(x) < len(out):
                out[i : i + len(x)] += x
            at += on + off
            beep += 1
        at += pause - off
    return out


def clip(name):
    with wave.open(str(HERE / "audio" / name)) as w:
        return np.frombuffer(w.readframes(w.getnframes()), "<i2") / 32768


def gain(x, db):
    return x * 10 ** (db / 20)


def room(x, rt60, echo=0.7):
    """echo is how loud the echo is next to the sound itself: 0.7 is close to the
    alarm, 2 is far away or round a corner, where most of what arrives is echo."""
    n = int(rt60 * FS)
    ir = rng.standard_normal(n) * 10 ** (-3 * np.arange(n) / n)
    ir /= np.sqrt((ir**2).sum())
    ir *= echo
    ir[0] = 1
    return fftconvolve(x, ir)[: len(x)]


def closed_door(x):
    """An alarm heard from the far side of a shut inside door: the room's echo, then
    the door, which takes about 30 dB off a 3 kHz tone and more off anything higher.
    An assumed door, not a measured one."""
    b = 1 - np.exp(-2 * np.pi * 1000 / FS)
    return gain(lfilter([b], [1, b - 1], room(x, 0.5)), -20)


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
cases.append(("smoke timing x0.82", "smoke", gain(smoke(s=0.82, secs=30), -20) + noise(30, -65)))
for rate in (1, 2, 4, 7, 15, 30, 60, 120):
    for kind, (count, on, off, pause) in (("smoke", (3, 0.5, 0.5, 1.5)), ("co", (4, 0.1, 0.1, 5))):
        x = gain(sweeping(count, on, off, pause, 30, rate), -20) + noise(30, -65)
        cases.append((f"{kind}, sweeping pitch {rate}/s", kind, x))
cases += [
    ("smoke, real warbling horn", "smoke", recorded(3, 0.5, 0.5, 1.5, 30) + noise(30, -65)),
    ("CO, real warbling horn", "co", recorded(4, 0.1, 0.1, 5, 30) + noise(30, -65)),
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
    (
        "combination alarm test button: 2 smoke, 2 CO",
        "smokeco",
        gain(np.r_[smoke(secs=8), co(secs=13), np.zeros(5 * FS)], -20) + noise(26, -65),
    ),
    ("real recording: two alarms, same pitch, out of step", "smoke", clip("two-alarms.wav")),
    ("real recording: X-Sense SC07 test button", "smokeco", clip("xsense-sc07.wav")),
    ("real recording: SC07 across the house", "smokeco", clip("xsense-sc07-hall.wav")),
    ("real recording: Onelink, smoke", "smoke", clip("onelink-smoke.wav")),
    ("real recording: Onelink, CO", "co", clip("onelink-co.wav")),
    ("real recording: SMCO210V, smoke", "smoke", clip("smco210v-smoke.wav")),
    # Each short press plays one pattern, 7.7 s apart, so it is not reported.
    ("real recording: Kidde, two short presses", "", clip("kidde-i9040-hall.wav")),
    (
        "real recording: Kidde, repeating every 3.4 s",
        "smoke",
        np.r_[
            np.zeros(6 * FS),
            np.tile(clip("kidde-i9040-hall.wav")[int(4.7 * FS) : int(8.1 * FS)], 4),
        ],
    ),
    (
        "timer: 3 quarter-second beeps, short pause",
        "",
        gain(beeps(3000, 3, 0.25, 0.5, 1.5, 60), -20),
    ),
    ("timer: 3 half-second beeps, long pause", "", gain(beeps(3000, 3, 0.5, 0.5, 5, 60), -20)),
    *[
        (
            f"steady beeping, {n} beeps {on}/{off} s",
            "",
            gain(beeps(2900, n, on, off, pause, 120), -20) + noise(120, -70),
        )
        for n, on, off, pause in (
            (7, 0.3, 0.6, 5),
            (8, 0.3, 0.8, 3),
            (7, 0.4, 0.5, 3),
            (1, 0.3, 0, 0.6),
        )
    ],
    ("real recording: cricket at 2.1 kHz", "", clip("cricket.wav")),
    ("quiet room", "", noise(60, -65)),
    ("loud hiss", "", noise(60, -20)),
    ("talking", "", speech(1200, -15)),
    ("music", "", music(3600, -20)),
    ("steady sweeping tone", "", gain(sweeping(1, 60, 0, 1, 62, 7), -20)),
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

# Added last, so the random noise in the cases above stays the same.
for kind, alarm in (("smoke", smoke), ("CO", co)):
    shut = closed_door(gain(alarm(), -20))
    cases += [
        (f"{kind} behind a closed door", kind.lower(), shut + noise(25, -65)),
        (f"{kind} behind a closed door, TV on", kind.lower(), shut + speech(25, -35)),
    ]

# Echo and noise, in several made-up rooms each. Some of these are too blurred to
# hear every time, so each has the number of rooms out of ROOMS it must be heard
# in. A number below ROOMS is a known gap, not a pass mark to be proud of.
ROOMS = 8
KINDS = {
    "smoke": ("smoke", lambda: smoke(rng.choice([2900, 3100, 3200, 3400]), 60)),
    "CO": ("co", lambda: co(rng.choice([2900, 3100, 3200, 3400]), 60)),
    "smoke, sweeping": ("smoke", lambda: sweeping(3, 0.5, 0.5, 1.5, 60, rng.choice([2, 7, 30]))),
    "CO, sweeping": ("co", lambda: sweeping(4, 0.1, 0.1, 5, 60, rng.choice([2, 7, 30]))),
    "smoke, warbling": ("smoke", lambda: recorded(3, 0.5, 0.5, 1.5, 60)),
    "CO, warbling": ("co", lambda: recorded(4, 0.1, 0.1, 5, 60)),
}
PLACES = {
    "in a room": (0.5, 0.7, lambda: noise(60, -65)),
    "far down a hall": (0.8, 2, lambda: noise(60, -65)),
    "in a bare, echoey room": (1.2, 2, lambda: noise(60, -65)),
    "with a fan on": (0.5, 1, lambda: noise(60, -45)),
    "with a shower on": (0.5, 1, lambda: noise(60, -35)),
    "over talking": (0.5, 1, lambda: speech(60, -20)),
    "over music": (0.5, 1, lambda: music(60, -30)),
}
# In the order of PLACES.
NEEDED = {
    "smoke": [8, 8, 8, 8, 8, 8, 8],
    "CO": [8, 8, 8, 8, 8, 8, 8],
    "smoke, sweeping": [8, 8, 8, 8, 8, 8, 7],
    "CO, sweeping": [8, 8, 8, 8, 8, 8, 8],
    "smoke, warbling": [8, 8, 8, 8, 1, 0, 2],
    "CO, warbling": [8, 3, 1, 8, 3, 5, 0],
}


def level(x, db):
    return gain(x / np.abs(x).max(), db)


hard = [
    (
        f"{kind} {place}",
        want,
        NEEDED[kind][i],
        [level(room(make(), rt60, echo), -25) + back() for _ in range(ROOMS)],
    )
    for kind, (want, make) in KINDS.items()
    for i, (place, (rt60, echo, back)) in enumerate(PLACES.items())
]

# A combination alarm's test button plays each pattern only twice. From across the
# house it is barely louder than the background, which once hid the CO part. Loud
# enough not to count as faint: fainter than that, two CO patterns are ignored.
for place, rt60, echo, need in (("same floor", 0.5, 0.7, 7), ("through a door", 0.7, 2, 4)):
    button = [
        np.r_[np.zeros(5 * FS), smoke(3125, 8), co(3125, 12.4), np.zeros(5 * FS)]
        for _ in range(ROOMS)
    ]
    hard.append(
        (
            f"faint test button, {place}",
            "smokeco",
            need,
            [level(room(x, rt60, echo), -40) + noise(len(x) / FS, -40)[: len(x)] for x in button],
        )
    )

# The CO half of a real X-Sense test, heard from further away. It was missed twice
# from across the house: echo fills the gaps, and one extra beep ends the test.
sc07_co = np.r_[np.zeros(5 * FS), clip("xsense-sc07.wav")[11 * FS :], np.zeros(2 * FS)]
for place, rt60, echo, db, need in (
    ("same floor", 0.5, 0.7, -75, 8),
    ("through a door", 0.7, 2, -75, 5),
    ("through a door, some noise", 0.7, 2, -60, 5),
):
    hard.append(
        (
            f"real SC07 CO, {place}",
            "co",
            need,
            [
                level(room(sc07_co, rt60, echo), -25) + noise(len(sc07_co) / FS, db + 25)
                for _ in range(ROOMS)
            ],
        )
    )

# The same echo must not turn household sounds into alarms.
for rt60 in (0.3, 0.8, 1.2):
    for name, x in (
        ("talking", speech(300, 0)),
        ("music", music(300, 0)),
        ("dryer: 5 half-second beeps", beeps(3000, 5, 0.5, 0.5, 5, 60)),
        ("timer: steady beeping", beeps(3000, 1, 0.5, 0, 0.5, 60)),
        ("timer: 4 quick beeps every second", beeps(3000, 4, 0.06, 0.06, 0.6, 60)),
        ("pairs of beeps", beeps(3000, 2, 0.3, 0.2, 1.8, 60)),
        ("8 beeps", beeps(3000, 8, 0.1, 0.9, 3, 60)),
        (
            "microwave: 3 long beeps, once",
            np.r_[beeps(2900, 3, 0.5, 0.5, 99, 5), np.zeros(20 * FS)],
        ),
    ):
        x = level(room(x, rt60, 1.4), -15)
        cases.append((f"{name}, {rt60} s echo", "", x + noise(len(x) / FS, -65)))

# Low-pitched First Alert horns (2475 and 2625 Hz), heard from further away.
for name, want, needs in (
    ("onelink-smoke", "smoke", (8, 8, 6)),
    ("onelink-co", "co", (8, 5, 3)),  # only two CO patterns, so one lost to echo is a miss
    ("smco210v-smoke", "smoke", (8, 8, 6)),
):
    x = np.r_[np.zeros(5 * FS), clip(f"{name}.wav"), np.zeros(2 * FS)]
    for (place, rt60, echo, db), need in zip(
        (
            ("same floor", 0.5, 0.7, -75),
            ("through a door", 0.7, 2, -75),
            ("through a door, some noise", 0.7, 2, -60),
        ),
        needs,
        strict=True,
    ):
        up = 25 if want == "co" else 0  # two faint CO patterns are ignored on purpose
        far = [
            level(room(x, rt60, echo), -50 + up) + noise(len(x) / FS, db + up) for _ in range(ROOMS)
        ]
        hard.append((f"real {name}, {place}", want, need, far))

# A song in another room: four quick notes that come round again two or three times,
# at the CO spacing, among other notes. A song did this on 2026-12-30.
for times in (2, 3):
    for hz in (2475, 3000):
        riff = np.r_[np.zeros(5 * FS), co(hz, 5.6 * times + 1), np.zeros(20 * FS)]
        cases.append(
            (
                f"faint song, 4 quick {hz} Hz notes {times} times",
                "",
                gain(riff, -58) + noise(len(riff) / FS, -75),
            )
        )
# The same thing, but loud, is what a real alarm's test button plays.
cases.append(
    (
        "CO test button, 2 patterns, loud",
        "co",
        gain(np.r_[co(2475, 12.2), np.zeros(8 * FS)], -40) + noise(20.2, -75),
    )
)
# The real recordings again, faint, but repeating for a minute as a real CO alarm does.
for name, begin, period, needs in (
    ("xsense-sc07", 12.77, 5.66, (8, 8, 8)),
    ("onelink-co", 0.0, 5.97, (8, 8, 5)),
):
    one = clip(f"{name}.wav")[int(begin * FS) : int((begin + period) * FS)]
    x = np.r_[np.zeros(5 * FS), np.tile(one, 10), np.zeros(2 * FS)]
    for (place, rt60, echo, db), need in zip(
        (
            ("same floor", 0.5, 0.7, -80),
            ("through a door", 0.7, 2, -80),
            ("through a door, some noise", 0.7, 2, -65),
        ),
        needs,
        strict=True,
    ):
        far = [level(room(x, rt60, echo), -55) + noise(len(x) / FS, db) for _ in range(ROOMS)]
        hard.append((f"faint real {name} repeating, {place}", "co", need, far))
# A faint alarm that keeps going must still be reported, even if one pattern is lost.
faint = co(3100, 40)
faint[int(12 * FS) : int(14 * FS)] = 0
cases.append(("CO, faint -60 dB, one pattern lost", "co", gain(faint, -60) + noise(40, -75)))

# A microphone drowned in static, and sounds that must not be mistaken for it.
# Levels follow a bad and a good INMP441 measured on December 31, 2026.
LONG = 11 * 60
wander = np.repeat(rng.uniform(-6, 6, LONG), FS)
static = noise(LONG, -30) * 10 ** (wander / 20)
hum = noise(LONG, -72)


def often(x):
    return np.tile(x, LONG * FS // len(x) + 1)[: LONG * FS]


mics = [
    ("bad microphone: static", True, static),
    ("bad microphone: static while an alarm sounds", True, static + gain(smoke(secs=LONG), -40)),
    ("quiet room", False, hum),
    ("talking, 11 minutes", False, often(speech(60, -10)) + hum),
    ("loud music, 11 minutes", False, often(music(60, -6)) + hum),
    ("smoke alarm, 11 minutes", False, gain(smoke(secs=LONG), -6) + hum),
    ("smoke alarm, 11 minutes, heavy echo", False, level(room(smoke(secs=LONG), 1.2, 2), -6) + hum),
    ("CO alarm, 11 minutes", False, gain(co(secs=LONG), -6) + hum),
    ("vacuum, 9 minutes", False, np.r_[noise(540, -25), hum[: 120 * FS]]),
]

with tempfile.TemporaryDirectory() as tmp:
    binary = f"{tmp}/run"
    subprocess.run(
        ["c++", "-std=c++17", "-O2", "-Wall", str(HERE / "run.cpp"), "-o", binary], check=True
    )
    bad = 0
    with ThreadPoolExecutor(8) as pool:
        results = list(pool.map(lambda case: run(binary, case[2]), cases))
        checked = list(pool.map(lambda m: run(binary, m[2])[2], mics))
        heard = [list(pool.map(lambda x: run(binary, x)[0], h[3])) for h in hard]
    for (name, want, _), (got, when, extra) in zip(cases, results, strict=True):
        ok = got == want
        bad += not ok
        print(
            f"{'ok  ' if ok else 'FAIL'} {name:46} got={got or 'nothing':9} {f'after {when - 1:.1f}s' if got else '':13} {extra}"
        )
    for (name, want, need, _), got in zip(hard, heard, strict=True):
        right = got.count(want)
        wrong = [g for g in got if g not in want]
        ok = right >= need and not wrong
        bad += not ok
        gap = f", known gap: {ROOMS - need} may be missed" if need < ROOMS else ""
        print(
            f"{'ok  ' if ok else 'FAIL'} {name:46} heard in {right} of {ROOMS} rooms{gap} {wrong or ''}"
        )
    for (name, drowned, _), extra in zip(mics, checked, strict=True):
        after = float(extra.split("static=")[1])
        ok = (after > 0) == drowned
        bad += not ok
        said = f"problem after {after / 60:.0f} min" if after > 0 else "microphone OK"
        print(f"{'ok  ' if ok else 'FAIL'} {name:46} {said}")
total = len(cases) + len(hard) + len(mics)
print(f"{total - bad}/{total} passed")
sys.exit(bool(bad))

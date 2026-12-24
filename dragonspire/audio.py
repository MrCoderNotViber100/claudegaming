"""Procedural audio for Dragonspire.

Every sound effect and music loop is synthesized with numpy the first time it is
needed - the game ships no audio files.  Without an audio device ``Audio`` is a
silent no-op, so the game (and the tests) run anywhere.
"""

from __future__ import annotations

import math
import threading

import numpy as np

RATE = 22050
TAU = 2.0 * math.pi

_SFX_CACHE: dict = {}
_MUSIC_CACHE: dict = {}
_NOTE_CACHE: dict = {}


# ------------------------------------------------------------------ helpers
def _n(dur: float) -> int:
    return max(1, int(dur * RATE))


def _time(n: int) -> np.ndarray:
    return np.arange(n, dtype=np.float64) / RATE


def _rng(name: str, variant: int) -> np.random.Generator:
    seed = (sum(ord(c) * (i + 1) for i, c in enumerate(name)) * 7919 + variant * 104729) % (2 ** 32)
    return np.random.default_rng(seed)


def _norm(x: np.ndarray, peak: float = 1.0) -> np.ndarray:
    m = float(np.abs(x).max()) if len(x) else 0.0
    return x * (peak / m) if m > 1e-9 else x


def _band(x: np.ndarray, lo: float = 0.0, hi: float = RATE / 2, order: int = 2) -> np.ndarray:
    """Zero-phase band-pass through the FFT with a smooth Butterworth-like response."""
    n = len(x)
    spec = np.fft.rfft(x)
    f = np.fft.rfftfreq(n, 1.0 / RATE)
    h = np.ones_like(f)
    if hi < RATE / 2:
        h /= np.sqrt(1.0 + (f / hi) ** (2 * order))
    if lo > 0:
        r = (f / lo) ** (2 * order)
        h *= np.sqrt(r / (1.0 + r))
    return np.fft.irfft(spec * h, n)


def _noise(rng, n: int, lo: float = 0.0, hi: float = RATE / 2, order: int = 2) -> np.ndarray:
    return _norm(_band(rng.uniform(-1.0, 1.0, n), lo, hi, order))


def _decay(t: np.ndarray, rate: float, attack: float = 0.002) -> np.ndarray:
    return np.minimum(1.0, t / max(attack, 1e-4)) * np.exp(-t * rate)


def _bump(n: int, power: float = 1.0) -> np.ndarray:
    """0 -> 1 -> 0 half-sine envelope."""
    return np.sin(np.linspace(0.0, math.pi, n)) ** power


def _phase(freq: np.ndarray) -> np.ndarray:
    return TAU * np.cumsum(freq) / RATE


def _place(total: int, *parts) -> np.ndarray:
    """Mix (start_seconds, clip, gain) parts into a buffer of `total` samples."""
    out = np.zeros(total)
    for start, clip, gain in parts:
        i = int(start * RATE)
        if i >= total:
            continue
        m = min(len(clip), total - i)
        out[i:i + m] += clip[:m] * gain
    return out


NOTE_INDEX = {"C": -9, "D": -7, "E": -5, "F": -4, "G": -2, "A": 0, "B": 2}


def note(name: str) -> float:
    """Frequency of a note name such as 'D4', 'F#3' or 'Bb2'."""
    base = NOTE_INDEX[name[0]]
    rest = name[1:]
    if rest.startswith("#"):
        base += 1
        rest = rest[1:]
    elif rest.startswith("b"):
        base -= 1
        rest = rest[1:]
    octave = int(rest)
    return 440.0 * 2.0 ** ((base + (octave - 4) * 12) / 12.0)


# --------------------------------------------------------------- instruments
def pluck(freq: float, dur: float, bright: float = 0.55, decay: float = 2.0, pos: float = 0.2) -> np.ndarray:
    """Plucked gut string (lute / harp): decaying harmonics, the upper ones dying first."""
    key = ("pluck", round(freq, 3), round(dur, 3), bright, decay, pos)
    hit = _NOTE_CACHE.get(key)
    if hit is not None:
        return hit
    n = _n(dur)
    t = _time(n)
    out = np.zeros(n)
    kmax = max(1, min(14, int((RATE / 2.3) / freq)))
    d0 = decay * (freq / 220.0) ** 0.35
    for k in range(1, kmax + 1):
        amp = abs(math.sin(k * math.pi * pos)) / k ** (2.0 - bright)
        out += amp * np.sin(TAU * freq * k * (1 + 0.0003 * k * k) * t) * np.exp(-t * d0 * (0.55 + 0.4 * k))
    out *= np.minimum(1.0, t / 0.0025)
    tail = min(n, _n(0.03))
    out[-tail:] *= np.linspace(1.0, 0.0, tail)
    out = _norm(out)
    _NOTE_CACHE[key] = out
    return out


def brass(freq: float, dur: float, vib: float = 0.005, bright: float = 1.0) -> np.ndarray:
    """Natural trumpet / sackbut: harmonics that bloom in after the attack."""
    key = ("brass", round(freq, 3), round(dur, 3), vib, bright)
    hit = _NOTE_CACHE.get(key)
    if hit is not None:
        return hit
    n = _n(dur)
    t = _time(n)
    env = np.minimum(1.0, t / 0.03) * np.clip((dur - t) / 0.09, 0.0, 1.0)
    wobble = 1.0 + vib * np.sin(TAU * 5.3 * t) * np.minimum(1.0, t / 0.35)
    ph = _phase(freq * wobble)
    out = np.zeros(n)
    kmax = max(1, min(12, int((RATE / 2.3) / freq)))
    for k in range(1, kmax + 1):
        bloom = np.minimum(1.0, t / (0.015 + 0.012 * k))
        out += np.sin(k * ph) * bloom / k ** (1.45 - 0.35 * bright)
    out = _norm(out * env)
    _NOTE_CACHE[key] = out
    return out


def kick(dur: float = 0.4) -> np.ndarray:
    n = _n(dur)
    t = _time(n)
    f = 44.0 + 100.0 * np.exp(-t * 26.0)
    return _norm(np.sin(_phase(f)) * _decay(t, 8.0, 0.001))


def tom(rng, pitch: float = 100.0, dur: float = 0.35) -> np.ndarray:
    n = _n(dur)
    t = _time(n)
    f = pitch + pitch * 0.45 * np.exp(-t * 22.0)
    body = np.sin(_phase(f)) * _decay(t, 10.0, 0.001)
    skin = _noise(rng, n, 150, 1100) * _decay(t, 34.0, 0.001) * 0.35
    return _norm(body + skin)


def tabor(rng, dur: float = 0.25) -> np.ndarray:
    """Small snare drum."""
    n = _n(dur)
    t = _time(n)
    rattle = _noise(rng, n, 900, 7000) * _decay(t, 19.0, 0.001)
    body = np.sin(TAU * 196 * t) * _decay(t, 24.0, 0.001) * 0.6
    return _norm(rattle + body)


# --------------------------------------------------------------------- sfx
def _sfx_step(rng, v):
    n = _n(0.075 + 0.012 * (v % 3))
    t = _time(n)
    lo = 180 + 60 * (v % 4)
    scuff = _noise(rng, n, lo, 1500 + 300 * (v % 3)) * _decay(t, 55.0, 0.003)
    thump = np.sin(TAU * (82 + 9 * v) * t) * _decay(t, 45.0, 0.002)
    return _norm(scuff * 0.7 + thump * 0.6, 0.5)


def _sfx_jump(rng, v):
    n = _n(0.17)
    t = _time(n)
    huff = _noise(rng, n, 500, 3200) * _bump(n, 1.5)
    grunt = np.sin(_phase(170 - 60 * t / t[-1])) * _bump(n, 2.0) * 0.25
    return _norm(huff + grunt, 0.38)


def _sfx_land(rng, v):
    n = _n(0.22)
    t = _time(n)
    thud = np.sin(_phase(45 + 45 * np.exp(-t * 22))) * _decay(t, 16.0, 0.001)
    grit = _noise(rng, n, 120, 900) * _decay(t, 32.0, 0.001) * 0.5
    return _norm(thud + grit, 0.65)


def _sfx_land_hard(rng, v):
    n = _n(0.42)
    t = _time(n)
    thud = np.sin(_phase(38 + 60 * np.exp(-t * 18))) * _decay(t, 9.0, 0.001)
    crunch = _noise(rng, n, 90, 2400) * _decay(t, 20.0, 0.001) * 0.7
    oof = np.sin(_phase(200 - 70 * t / t[-1])) * _bump(n, 2) * 0.25
    return _norm(thud + crunch + oof, 0.9)


def _sfx_roll(rng, v):
    n = _n(0.45)
    tumble = _noise(rng, n, 120, 900) * _bump(n, 0.8) * 0.6
    hits = _place(n, (0.0, _sfx_land(rng, v), 0.8), (0.24, _sfx_step(rng, v + 1), 0.9))
    return _norm(tumble + hits, 0.6)


def _sfx_slide(rng, v):
    n = _n(0.55)
    scrape = _noise(rng, n, 700, 5200) * _bump(n, 0.7)
    grain = _noise(rng, n, 2000, 8000) * rng.uniform(0.3, 1.0, n) * 0.25
    return _norm(scrape + grain * _bump(n), 0.33)


def _sfx_wallrun(rng, v):
    n = _n(0.3)
    a = _place(n, (0.0, _sfx_step(rng, v), 1.0), (0.13, _sfx_step(rng, v + 2), 0.8))
    return _norm(a + _noise(rng, n, 1200, 6000) * _bump(n) * 0.15, 0.45)


def _sfx_vault(rng, v):
    n = _n(0.2)
    t = _time(n)
    slap = _noise(rng, n, 900, 4200) * _decay(t, 70.0, 0.001)
    thump = np.sin(TAU * 120 * t) * _decay(t, 35.0, 0.001) * 0.5
    return _norm(slap + thump, 0.5)


def _sfx_splash(rng, v):
    n = _n(0.75)
    t = _time(n)
    body = _noise(rng, n, 300, 6500) * np.exp(-t * 5.5) * (1.0 - np.exp(-t * 90))
    parts = []
    for _ in range(9):
        bn = _n(rng.uniform(0.03, 0.07))
        bt = _time(bn)
        f0 = rng.uniform(350, 900)
        parts.append((rng.uniform(0.05, 0.6), np.sin(_phase(f0 + f0 * 1.6 * bt / bt[-1])) * _bump(bn), 0.25))
    return _norm(body + _place(n, *parts), 0.6)


def _ping(freq: float, dur: float, rate: float, partials=((1.0, 1.0), (2.0, 0.25))) -> np.ndarray:
    n = _n(dur)
    t = _time(n)
    return sum(a * np.sin(TAU * freq * m * t) for m, a in partials) * _decay(t, rate, 0.001)


def _sfx_coin(rng, v):
    n = _n(0.45)
    a = _place(n, (0.0, _ping(1568, 0.1, 30), 0.6), (0.075, _ping(2093, 0.37, 9), 1.0))
    return _norm(a, 0.42)


def _sfx_pickup(rng, v):
    n = _n(0.6)
    parts = [(i * 0.07, _ping(note(nm), 0.35, 9, ((1, 1), (3, 0.12))), 1.0)
             for i, nm in enumerate(("C5", "E5", "G5", "C6"))]
    return _norm(_place(n, *parts), 0.42)


def _sfx_quest(rng, v):
    n = _n(1.3)
    parts = [(i * 0.13, pluck(note(nm), 1.0), 1.0) for i, nm in enumerate(("D4", "A4", "D5"))]
    return _norm(_place(n, *parts), 0.55)


def _sfx_fanfare(rng, v):
    n = _n(2.0)
    seq = [(0.0, "D4", 0.17), (0.2, "D4", 0.17), (0.4, "A4", 0.27), (0.7, "D5", 1.2)]
    parts = [(t0, brass(note(nm), d), 1.0) for t0, nm, d in seq]
    parts.append((0.7, brass(note("A4"), 1.2), 0.6))
    parts.append((0.7, brass(note("D4"), 1.2), 0.45))
    return _norm(_place(n, *parts), 0.6)


def _sfx_click(rng, v):
    n = _n(0.03)
    t = _time(n)
    return _norm(np.sin(TAU * 1800 * t) * _decay(t, 160.0, 0.0005) + _noise(rng, n, 2000) * _decay(t, 300.0) * 0.3,
                 0.3)


def _sfx_tick(rng, v):
    n = _n(0.045)
    t = _time(n)
    return _norm((np.sin(TAU * 1250 * t) + 0.3 * np.sin(TAU * 2500 * t)) * _decay(t, 110.0, 0.0005), 0.25)


def _sfx_deny(rng, v):
    n = _n(0.22)
    t = _time(n)
    f = np.where(t < 0.1, 185.0, 147.0)
    sq = np.sign(np.sin(_phase(f))) * 0.5 + np.sin(_phase(f)) * 0.5
    return _norm(_band(sq, 0, 1800) * np.minimum(1, (0.22 - t) / 0.03), 0.3)


def _sfx_page(rng, v):
    n = _n(0.26)
    rough = np.abs(_band(rng.uniform(-1, 1, n), 0, 60)) + 0.1
    return _norm(_noise(rng, n, 1800, 8000) * rough * _bump(n, 0.6), 0.28)


def _sfx_type(rng, v):
    n = _n(0.022)
    t = _time(n)
    return _norm(np.sin(TAU * (2300 + 200 * v) * t) * _decay(t, 380.0, 0.0003), 0.1)


def _sfx_bell(rng, v):
    n = _n(3.6)
    t = _time(n)
    f0 = 233.0
    ratios = [(0.5, 0.55, 0.5), (1.0, 1.0, 0.9), (1.2, 0.55, 1.3), (1.5, 0.4, 1.6), (2.0, 0.75, 2.0),
              (2.51, 0.3, 2.8), (2.66, 0.25, 3.2), (3.01, 0.2, 3.8), (4.07, 0.14, 5.0), (5.2, 0.08, 6.5)]
    out = np.zeros(n)
    for r, a, d in ratios:
        out += a * np.sin(TAU * f0 * r * t + r) * np.exp(-t * d)
    strike = _noise(rng, n, 1500, 7000) * _decay(t, 60.0, 0.0005) * 0.4
    return _norm((out + strike) * np.minimum(1.0, t / 0.002), 0.85)


def _sfx_gate(rng, v):
    n = _n(1.7)
    rumble = _noise(rng, n, 30, 220) * _bump(n, 0.5)
    parts = []
    for _ in range(38):
        parts.append((rng.uniform(0.0, 1.35), _ping(rng.uniform(1800, 4200), 0.03, 120, ((1, 1),)),
                      rng.uniform(0.1, 0.3)))
    chain = _place(n, *parts)
    clunk = _place(n, (1.4, _sfx_land_hard(rng, 0), 1.0))
    return _norm(rumble * 0.8 + chain + clunk * 0.9, 0.8)


def _sfx_hurt(rng, v):
    n = _n(0.3)
    t = _time(n)
    burst = _noise(rng, n, 300, 3200) * _decay(t, 26.0, 0.001)
    oof = np.sin(_phase(230 - 90 * t / t[-1])) * _decay(t, 11.0, 0.004) * 0.8
    return _norm(burst * 0.6 + oof, 0.6)


def _sfx_death(rng, v):
    n = _n(1.5)
    t = _time(n)
    f = 190 * np.exp(-t * 1.1) + 45
    ph = _phase(f)
    tone = (np.sin(ph) + 0.4 * np.sin(2 * ph) + 0.2 * np.sin(3 * ph)) * _decay(t, 1.8, 0.01)
    rumble = _noise(rng, n, 30, 300) * _decay(t, 2.5, 0.05) * 0.5
    return _norm(tone + rumble, 0.6)


def _sfx_drink(rng, v):
    n = _n(0.62)
    parts = []
    for t0 in (0.04, 0.24, 0.42):
        gn = _n(0.09)
        gt = _time(gn)
        parts.append((t0, np.sin(_phase(290 + 260 * gt / gt[-1])) * _bump(gn, 1.5), 1.0))
    liquid = _noise(rng, n, 300, 2400) * _bump(n) * 0.12
    return _norm(_place(n, *parts) + liquid, 0.45)


def _sfx_lute(rng, v):
    n = _n(1.8)
    chords = [("D3", "A3", "D4", "F4", "A4"), ("C3", "G3", "C4", "E4", "G4"), ("A2", "E3", "A3", "C4", "E4")]
    chord = chords[v % len(chords)]
    parts = [(i * 0.028, pluck(note(nm), 1.6, bright=0.45), 1.0 - i * 0.08) for i, nm in enumerate(chord)]
    return _norm(_place(n, *parts), 0.6)


def _sfx_hum(rng, v):
    """Four notes of a lullaby, with the mouth shut."""
    tune = (("A3", 0.0, 0.5), ("C4", 0.45, 0.5), ("B3", 0.9, 0.45), ("G3", 1.3, 0.9))
    parts = []
    for name, at, long in tune:
        t = _time(_n(long + 0.2))
        f = note(name) * (1.0 + 0.006 * np.sin(2 * math.pi * 5.2 * t))
        tone = np.sin(_phase(f)) + 0.42 * np.sin(2 * _phase(f)) + 0.10 * np.sin(3 * _phase(f))
        parts.append((at, tone * np.clip(t / 0.09, 0, 1) * np.clip((long + 0.2 - t) / 0.2, 0, 1), 1.0))
    return _norm(_place(_n(2.5), *parts), 0.5)


def _sfx_swing(rng, v):
    n = _n(0.3)
    low = _noise(rng, n, 400, 1400)
    high = _noise(rng, n, 1500, 4500)
    k = np.linspace(0.0, 1.0, n)
    return _norm((low * (1 - k) + high * k) * _bump(n, 2.0), 0.5)


def _sfx_hit(rng, v):
    n = _n(0.38)
    t = _time(n)
    thud = np.sin(_phase(70 + 70 * np.exp(-t * 25))) * _decay(t, 20.0, 0.001)
    crack = _noise(rng, n, 400, 6000) * _decay(t, 45.0, 0.0005) * 0.7
    ring = sum(np.sin(TAU * f * t) for f in (1250, 1860, 2730)) * _decay(t, 13.0, 0.001) * 0.15
    return _norm(thud + crack + ring, 0.8)


def _sfx_roar(rng, v):
    dur = 2.1
    n = _n(dur)
    t = _time(n)
    f = (92 - 22 * t / dur) * (1 + 0.05 * np.sin(TAU * 6.5 * t)) * (1 + 0.04 * _band(rng.uniform(-1, 1, n), 0, 40))
    ph = _phase(f)
    saw = sum(np.sin(k * ph) / k for k in range(1, 26))
    rough = 0.65 + 0.35 * _norm(_band(rng.uniform(-1, 1, n), 0, 70))
    breath = _noise(rng, n, 200, 2600) * 0.45
    voice = _band(saw * rough, 120, 1300, 1) + breath
    env = np.minimum(1.0, t / 0.16) * np.clip((dur - t) / 0.7, 0.0, 1.0)
    return _norm(voice * env, 0.95)


def _sfx_fireball(rng, v):
    n = _n(0.9)
    t = _time(n)
    whoosh = _noise(rng, n, 80, 1300) * np.minimum(1.0, t / 0.12) * np.exp(-t * 2.8)
    crackle = _band(rng.uniform(-1, 1, n) * (rng.uniform(0, 1, n) > 0.985), 900, 6500) * 6.0
    return _norm(whoosh + crackle * np.exp(-t * 3.0), 0.6)


def _sfx_explosion(rng, v):
    n = _n(1.5)
    t = _time(n)
    blast = _noise(rng, n, 20, 900) * _decay(t, 3.0, 0.004)
    boom = np.sin(_phase(38 + 50 * np.exp(-t * 6))) * _decay(t, 3.5, 0.002)
    crackle = _band(rng.uniform(-1, 1, n) * (rng.uniform(0, 1, n) > 0.99), 1000, 6000) * 5 * np.exp(-t * 2)
    return _norm(blast + boom * 0.9 + crackle, 0.95)


def _sfx_ballista(rng, v):
    n = _n(0.75)
    t = _time(n)
    twang = pluck(98.0, 0.75, bright=0.9, decay=4.0)
    thunk = _noise(rng, n, 180, 1300) * _decay(t, 40.0, 0.0005)
    whoosh = _noise(rng, n, 600, 3000) * _bump(n, 3) * 0.25
    return _norm(twang * 0.8 + thunk + whoosh, 0.85)


def _sfx_wing(rng, v):
    n = _n(0.45)
    t = _time(n)
    whomp = _noise(rng, n, 40, 420) * _bump(n, 1.6)
    low = np.sin(TAU * 52 * t) * _bump(n, 2) * 0.6
    return _norm(whomp + low, 0.7)


def _sfx_checkpoint(rng, v):
    n = _n(0.55)
    a = _place(n, (0.0, _ping(1319, 0.5, 7, ((1, 1), (2, 0.3))), 1.0),
               (0.06, _ping(1760, 0.45, 7, ((1, 1), (2, 0.2))), 0.8))
    return _norm(a, 0.45)


def _sfx_beep(rng, v):
    n = _n(0.16)
    t = _time(n)
    env = np.minimum(1.0, t / 0.005) * np.clip((0.16 - t) / 0.03, 0, 1)
    return _norm((np.sin(TAU * 880 * t) + 0.25 * np.sin(TAU * 1760 * t)) * env, 0.38)


def _sfx_go(rng, v):
    return _norm(_ping(1760, 0.5, 5, ((1, 1), (0.5, 0.6), (2, 0.2))), 0.45)


def _sfx_bird(rng, v):
    n = _n(0.6)
    parts = []
    t0 = 0.0
    for i in range(2 + v % 3):
        cn = _n(rng.uniform(0.04, 0.09))
        ct = _time(cn)
        f0, f1 = rng.uniform(2400, 3400), rng.uniform(3200, 4800)
        if (v + i) % 2:
            f0, f1 = f1, f0
        parts.append((t0, np.sin(_phase(f0 + (f1 - f0) * ct / ct[-1])) * _bump(cn, 1.2), 1.0))
        t0 += rng.uniform(0.08, 0.16)
    return _norm(_place(n, *parts), 0.22)


def _sfx_heal(rng, v):
    n = _n(1.0)
    parts = [(i * 0.09, _ping(note(nm), 0.6, 4, ((1, 1), (2, 0.15))) * np.minimum(1, _time(_n(0.6)) / 0.04), 1.0)
             for i, nm in enumerate(("C5", "E5", "G5", "C6", "E6"))]
    return _norm(_place(n, *parts), 0.4)


def _sfx_shop(rng, v):
    n = _n(0.6)
    parts = [(rng.uniform(0, 0.3), _ping(rng.uniform(1900, 3200), 0.25, 14, ((1, 1), (2.7, 0.3))), 1.0)
             for _ in range(6)]
    return _norm(_place(n, *parts), 0.42)


def _sfx_breath(rng, v):
    n = _n(2.0)
    t = _time(n)
    roar = _noise(rng, n, 90, 3200) * np.minimum(1.0, t / 0.2) * np.clip((2.0 - t) / 0.5, 0, 1)
    crackle = _band(rng.uniform(-1, 1, n) * (rng.uniform(0, 1, n) > 0.98), 1200, 7000) * 4.0
    return _norm(roar + crackle * 0.6, 0.7)


def _sfx_stomp(rng, v):
    n = _n(0.9)
    t = _time(n)
    boom = np.sin(_phase(30 + 40 * np.exp(-t * 10))) * _decay(t, 5.0, 0.001)
    rumble = _noise(rng, n, 20, 400) * _decay(t, 4.0, 0.002)
    return _norm(boom + rumble * 0.7, 0.95)


def _sfx_blip(rng, v):
    return _norm(pluck(note("A5"), 0.3, bright=0.7, decay=6.0), 0.22)


def _voices(rng, dur: float, count: int, lo: float, hi: float, glide, rough: float = 0.03) -> np.ndarray:
    """A crowd shouting "aah": every voice has its own pitch, start and vowel."""
    n = _n(dur)
    out = np.zeros(n)
    for _ in range(count):
        m = _n(dur * rng.uniform(0.55, 0.95))
        t = _time(m)
        k = t / t[-1]
        f = rng.uniform(lo, hi) * glide(k) * (1 + rough * _norm(_band(rng.uniform(-1, 1, m), 0, 9)))
        ph = _phase(f)
        voice = sum(np.sin(h * ph) / h ** 1.1 for h in range(1, 9))
        vowel = rng.uniform(650, 950)
        voice = _band(voice, vowel * 0.55, vowel * 1.8, 1) + 0.12 * _noise(rng, m, 1200, 4200)
        i = int(rng.uniform(0, n - m))
        out[i:i + m] += _norm(voice) * _bump(m, 0.7) * rng.uniform(0.5, 1.0)
    return out


def _sfx_cheer(rng, v):
    """The whole village at once, with some clapping."""
    dur = 2.8
    crowd = _voices(rng, dur, 26, 150, 420, lambda k: 0.86 + 0.24 * np.sin(k * math.pi))
    n = len(crowd)
    claps = np.zeros(n)
    for _ in range(90):
        m = _n(0.05)
        i = int(rng.uniform(0, n - m))
        claps[i:i + m] += _noise(rng, m, 900, 3800) * _decay(_time(m), 90.0, 0.001) * rng.uniform(0.3, 1.0)
    return _norm(_norm(crowd) + 0.35 * claps, 0.75)


def _sfx_scream(rng, v):
    """Frightened people, near and far."""
    return _norm(_voices(rng, 1.7, 5, 420, 760, lambda k: 1.12 - 0.3 * k, 0.05), 0.5)


def _sfx_strain(rng, v):
    """Steel grinding against bone."""
    n = _n(2.4)
    t = _time(n)
    grind = _noise(rng, n, 500, 2600) * np.clip(_norm(_band(rng.uniform(-1, 1, n), 2, 14)), 0, 1) ** 1.5
    creak = np.sin(_phase(180 + 60 * np.sin(TAU * 1.3 * t))) * 0.12
    return _norm((grind + creak) * _bump(n, 0.6), 0.4)


def _sfx_unsheathe(rng, v):
    """A sword comes free and goes on ringing."""
    n = _n(2.6)
    t = _time(n)
    k = np.minimum(1.0, t / 0.35)
    scrape = _noise(rng, n, 2200, 9000) * k * np.exp(-np.maximum(0.0, t - 0.3) * 16) * 0.5
    late = np.maximum(0.0, t - 0.3)
    ring = sum(a * np.sin(TAU * f * t) * np.exp(-late * d) for f, a, d in
               ((1318, 0.5, 1.7), (2637, 0.7, 2.2), (3951, 0.5, 3.0), (5920, 0.3, 4.5))) * (t > 0.24)
    return _norm(scrape + ring * np.minimum(1.0, np.maximum(0.0, t - 0.24) / 0.02), 0.6)


def _sfx_swim(rng, v):
    n = _n(0.3)
    return _norm(_noise(rng, n, 250, 2200) * _bump(n, 1.3), 0.3)


def _sfx_growl(rng, v):
    n = _n(1.0)
    t = _time(n)
    f = (70 + 10 * v - 12 * t) * (1 + 0.06 * _band(rng.uniform(-1, 1, n), 0, 30))
    voice = sum(np.sin(k * _phase(f)) / k for k in range(1, 18)) * (0.6 + 0.4 * np.sin(TAU * 27 * t))
    return _norm((_band(voice, 90, 900, 1) + _noise(rng, n, 150, 1200) * 0.3) * _bump(n, 0.8), 0.6)


def _sfx_bleat(rng, v):
    n = _n(0.62 + 0.1 * v)
    t = _time(n)
    shake = np.sin(TAU * (8.5 + v) * t)
    f = (330 + 45 * v) * (1 + 0.035 * shake) * (1 - 0.12 * t)
    voice = sum(np.sin(k * _phase(f)) / k ** 0.8 for k in range(1, 14)) * (0.62 + 0.38 * shake)
    throat = _band(voice, 550, 1300, 2) + 0.35 * _band(voice, 2200, 3200, 2) + 0.12 * _noise(rng, n, 800, 3000)
    return _norm(throat * np.minimum(1.0, t / 0.05) * np.minimum(1.0, (t[-1] - t) / 0.16), 0.45)


def _sfx_crumble(rng, v):
    """A tower comes down: one blow, then stone after stone."""
    n = _n(2.4)
    t = _time(n)
    out = _noise(rng, n, 25, 700) * _decay(t, 2.4, 0.01) + np.sin(_phase(34 + 46 * np.exp(-t * 8))) * _decay(t, 3.0, 0.002)
    for _ in range(26):
        i = int(n * rng.uniform(0.02, 0.8) ** 1.3)
        m = min(n - i, _n(rng.uniform(0.05, 0.16)))
        out[i:i + m] += _noise(rng, m, 120, rng.uniform(700, 2600)) * _decay(_time(m), 30.0, 0.001) * rng.uniform(0.4, 1.3)
    return _norm(out, 0.95)


def _sfx_egg_knock(rng, v):
    """Something small knocks on the inside of something hard."""
    n = _n(0.9)

    def tap(f):
        m = _n(0.14)
        t = _time(m)
        return (np.sin(TAU * f * t) + 0.5 * np.sin(TAU * f * 2.76 * t)) * _decay(t, 38.0, 0.001) + _noise(rng, m, 900, 4000) * _decay(t, 90.0, 0.0005) * 0.3
    return _norm(_place(n, (0.0, tap(430), 0.8), (0.19, tap(460), 1.0), (0.52, tap(410), 0.7)), 0.7)


def _sfx_egg_stir(rng, v):
    n = _n(0.9)
    t = _time(n)
    hum = np.sin(TAU * 98 * t + 2.0 * np.sin(TAU * 7 * t)) * _bump(n, 1.4)
    return _norm(hum + _noise(rng, n, 300, 1600) * _bump(n, 2.0) * 0.3, 0.5)


def _sfx_set_down(rng, v):
    """Something heavy laid on straw, with care."""
    n = _n(0.7)
    t = _time(n)
    straw = _noise(rng, n, 1500, 6000) * _bump(n, 1.6) * (0.5 + 0.5 * np.abs(_band(rng.uniform(-1, 1, n), 0, 40)))
    return _norm(straw * 0.5 + np.sin(TAU * 82 * t) * _decay(t, 14.0, 0.02), 0.45)


SFX = {
    "step": _sfx_step, "jump": _sfx_jump, "land": _sfx_land, "land_hard": _sfx_land_hard, "roll": _sfx_roll,
    "slide": _sfx_slide, "wallrun": _sfx_wallrun, "vault": _sfx_vault, "splash": _sfx_splash, "coin": _sfx_coin,
    "pickup": _sfx_pickup, "quest": _sfx_quest, "fanfare": _sfx_fanfare, "click": _sfx_click, "tick": _sfx_tick,
    "deny": _sfx_deny, "page": _sfx_page, "type": _sfx_type, "bell": _sfx_bell, "gate": _sfx_gate,
    "hurt": _sfx_hurt, "death": _sfx_death, "drink": _sfx_drink, "lute": _sfx_lute, "hum": _sfx_hum, "swing": _sfx_swing,
    "hit": _sfx_hit, "roar": _sfx_roar, "fireball": _sfx_fireball, "explosion": _sfx_explosion,
    "ballista": _sfx_ballista, "wing": _sfx_wing, "checkpoint": _sfx_checkpoint, "beep": _sfx_beep,
    "go": _sfx_go, "bird": _sfx_bird, "heal": _sfx_heal, "shop": _sfx_shop, "breath": _sfx_breath,
    "stomp": _sfx_stomp, "swim": _sfx_swim, "blip": _sfx_blip,
    "bleat": _sfx_bleat, "growl": _sfx_growl, "crumble": _sfx_crumble, "egg_knock": _sfx_egg_knock, "egg_stir": _sfx_egg_stir, "set_down": _sfx_set_down,
    "cheer": _sfx_cheer, "scream": _sfx_scream, "strain": _sfx_strain, "unsheathe": _sfx_unsheathe,
}
SOUND_NAMES = tuple(SFX)
VARIANTS = {"bleat": 3, "step": 4, "bird": 4, "lute": 3, "swim": 2, "wallrun": 2, "type": 3, "cheer": 2, "scream": 3}


def synth(name: str, variant: int = 0) -> np.ndarray:
    """Mono float32 clip in [-1, 1] for a sound effect (cached)."""
    key = (name, variant)
    hit = _SFX_CACHE.get(key)
    if hit is None:
        a = SFX[name](_rng(name, variant), variant)
        hit = np.clip(np.asarray(a, dtype=np.float64), -1.0, 1.0).astype(np.float32)
        _SFX_CACHE[key] = hit
    return hit


# ------------------------------------------------------------------- music
def _loop(length: float, events) -> np.ndarray:
    """Mix (start_seconds, clip, gain) events into a seamless loop: tails wrap to the start."""
    L = _n(length)
    tail = max((len(a) for _, a, _ in events), default=0)
    buf = np.zeros(L + tail)
    for start, clip, gain in events:
        i = int(round(start * RATE)) % L
        buf[i:i + len(clip)] += clip * gain
    out = buf[:L].copy()
    rest = buf[L:]
    k = 0
    while k < len(rest):
        m = min(L, len(rest) - k)
        out[:m] += rest[k:k + m]
        k += L
    return out


def _drone(length: float, freqs, gain: float, swell: int = 2) -> np.ndarray:
    """Hurdy-gurdy style drone, periodic in the loop length so the seam is invisible."""
    L = _n(length)
    t = _time(L)
    out = np.zeros(L)
    for f in freqs:
        f = round(f * length) / length                     # whole number of cycles per loop
        ph = TAU * f * t
        out += sum(np.sin(k * ph) / k ** 1.6 for k in range(1, 9))
    lfo = 0.75 + 0.25 * np.sin(TAU * swell * t / length)
    return _band(out, 0, 1400) * lfo * gain


def _melody(events, line, beat: float, start: float = 0.0, gain: float = 1.0, inst=pluck, octave: int = 0,
            ring: float = 0.7):
    t = start
    for name, beats in line:
        if name != "-":
            f = note(name) * 2.0 ** octave
            dur = beats * beat + ring
            events.append((t, inst(f, dur) if inst is not brass else brass(f, beats * beat * 0.95), gain))
        t += beats * beat
    return t


TOWN_A = [("D4", 1), ("F4", 1), ("A4", 1), ("G4", 1.5), ("F4", .5), ("E4", 1), ("D4", 1), ("E4", 1), ("F4", 1),
          ("E4", 2), ("A3", 1), ("D4", 1), ("F4", 1), ("A4", 1), ("B4", 1), ("C5", 1), ("A4", 1),
          ("G4", 1), ("F4", .5), ("E4", .5), ("C4", 1), ("D4", 3)]
TOWN_B = [("A4", 1), ("C5", 1), ("D5", 1), ("C5", 1), ("A4", 1), ("G4", 1), ("F4", 1), ("G4", 1), ("A4", 1),
          ("E4", 2), ("-", 1), ("D4", 1), ("F4", 1), ("A4", 1), ("G4", 1), ("F4", .5), ("E4", .5), ("D4", 1),
          ("C4", 1), ("E4", 1), ("G4", 1), ("D4", 3)]
TOWN_BASS = ["D3", "C3", "D3", "A2", "D3", "G2", "C3", "D3", "A2", "C3", "F2", "A2", "D3", "G2", "C3", "D3"]


def _music_town() -> np.ndarray:
    beat = 0.6
    bar = 3 * beat
    length = 16 * bar
    ev: list = []
    t = _melody(ev, TOWN_A, beat, 0.0, 0.5)
    _melody(ev, TOWN_B, beat, t, 0.5)
    for i, nm in enumerate(TOWN_BASS):
        f = note(nm)
        t0 = i * bar
        ev.append((t0, pluck(f, 2.4, bright=0.3, decay=1.2), 0.42))
        ev.append((t0 + beat, pluck(f * 3.0, 0.9, bright=0.4), 0.13))
        ev.append((t0 + 2 * beat, pluck(f * 2.0, 0.9, bright=0.4), 0.13))
    out = _loop(length, ev) + _drone(length, (note("D2"), note("A2")), 0.05)
    return _norm(out, 0.72)


BOSS_RIFF = [("D3", 1), ("D3", .5), ("D3", .5), ("Eb3", 1), ("D3", 1), ("C3", 1), ("D3", 1), ("A2", 2)]
BOSS_HORNS = [("D4", 2), ("F4", 1), ("E4", 1), ("D4", 1), ("C4", 1), ("Bb3", 1), ("A3", 1),
              ("D4", 2), ("F4", 1), ("G4", 1), ("A4", 2), ("Bb4", 1), ("A4", 1),
              ("G4", 2), ("F4", 1), ("E4", 1), ("F4", 1), ("E4", 1), ("D4", 1), ("C#4", 1),
              ("D4", 2), ("A3", 1), ("Bb3", 1), ("A3", 4)]


def _music_boss() -> np.ndarray:
    beat = 60.0 / 132.0
    bar = 4 * beat
    length = 8 * bar
    rng = _rng("boss", 0)
    ev: list = []
    k = kick()
    toms = [tom(rng, 92), tom(rng, 120), tom(rng, 76)]
    snare = tabor(rng)
    for b in range(8):
        t0 = b * bar
        for s in range(8):                                  # eighth notes
            t = t0 + s * beat / 2
            if s in (0, 3, 4):
                ev.append((t, k, 0.9))
            if s in (2, 6):
                ev.append((t, snare, 0.45))
            if s in (1, 5, 7):
                ev.append((t, toms[(b + s) % 3], 0.35))
        if b % 2 == 1:
            ev.append((t0 + 3.5 * beat, toms[2], 0.5))
    for rep in range(4):
        _melody(ev, BOSS_RIFF, beat, rep * 2 * bar, 0.42, inst=lambda f, d: pluck(f, d, bright=0.85, decay=3.0),
                ring=0.2)
    _melody(ev, BOSS_HORNS, beat, 0.0, 0.36, inst=brass)
    out = _loop(length, ev) + _drone(length, (note("D2"), note("A2")), 0.09, swell=4)
    return _norm(out, 0.8)


VICTORY_MEL = [("A4", 1), ("D5", 1), ("F#5", 1), ("E5", 1), ("D5", 2), ("A4", 2), ("B4", 1), ("G5", 1), ("F#5", 1),
               ("E5", 1), ("F#5", 4), ("G5", 1), ("F#5", 1), ("E5", 1), ("D5", 1), ("C#5", 2), ("E5", 2),
               ("D5", 1), ("A4", 1), ("F#4", 1), ("A4", 1), ("D5", 4)]
VICTORY_BASS = ["D3", "D3", "G2", "D3", "G2", "A2", "D3", "D3"]


def _music_victory() -> np.ndarray:
    beat = 60.0 / 104.0
    bar = 4 * beat
    length = 8 * bar
    ev: list = []
    _melody(ev, VICTORY_MEL, beat, 0.0, 0.5)
    _melody(ev, VICTORY_MEL[:8], beat, 0.0, 0.18, inst=brass, octave=-1)
    for i, nm in enumerate(VICTORY_BASS):
        f = note(nm)
        for s in range(4):
            ev.append((i * bar + s * beat, pluck(f * (1.0 if s % 2 == 0 else 1.5), 1.2, bright=0.35), 0.3))
    out = _loop(length, ev) + _drone(length, (note("D2"), note("A2")), 0.04)
    return _norm(out, 0.72)


EMBER_RIFF = [("D3", .5), ("D3", .5), ("A3", .5), ("D3", .5), ("Bb3", .5), ("A3", .5), ("F3", .5), ("E3", .5)]
EMBER_CRY = [("A4", 3), ("Bb4", 1), ("A4", 2), ("F4", 2), ("G4", 3), ("A4", 1), ("E4", 4),
             ("D5", 3), ("C5", 1), ("Bb4", 2), ("G4", 2), ("A4", 3), ("C#4", 1), ("D4", 4)]


def _music_ember() -> np.ndarray:
    """A town on fire: running strings, a bell that will not stop, one long cry above it."""
    beat = 60.0 / 146.0
    bar = 4 * beat
    length = 16 * bar
    rng = _rng("ember", 0)
    ev: list = []
    low, drum = kick(), tom(rng, 84)
    bell = _norm(synth("bell") * 1.0)
    for b in range(16):
        t0 = b * bar
        shift = (1.0, 1.0, 2 ** (-2 / 12), 2 ** (-2 / 12), 2 ** (-4 / 12), 2 ** (-4 / 12), 2 ** (-5 / 12), 1.0)[(b // 2) % 8]
        for i, (nm, beats) in enumerate(EMBER_RIFF):
            ev.append((t0 + i * beat * beats, pluck(note(nm) * shift, 0.5, bright=0.85, decay=3.5), 0.42 if i % 4 else 0.55))
        for s, g in ((0, 0.9), (1.5, 0.5), (2, 0.8), (3.5, 0.4)):
            ev.append((t0 + s * beat, low if s in (0, 2) else drum, g * 0.75))
        if b % 4 == 0:
            ev.append((t0, bell, 0.34))
    _melody(ev, EMBER_CRY, beat * 2, 0.0, 0.32, inst=brass)
    out = _loop(length, ev) + _drone(length, (note("D2"), note("A2")), 0.08, swell=8)
    return _norm(out, 0.78)


LAMENT_AIR = [("A4", 3), ("G4", 1), ("F4", 2), ("D4", 2), ("Bb4", 3), ("A4", 1), ("F4", 4), ("G4", 3), ("F4", 1), ("E4", 2),
              ("C4", 2), ("D4", 6), ("-", 2), ("D5", 3), ("C5", 1), ("A4", 2), ("F4", 2), ("G4", 3), ("A4", 1), ("Bb4", 4),
              ("A4", 2), ("G4", 2), ("F4", 2), ("E4", 2), ("D4", 6), ("-", 2)]
LAMENT_BASS = ["D3", "Bb2", "G2", "F2", "C3", "A2", "D3", "D3", "D3", "F2", "G2", "G2", "A2", "A2", "D3", "D3"]


def _music_lament() -> np.ndarray:
    """After a fire: one lute, slowly."""
    beat = 0.7
    bar = 4 * beat
    length = 16 * bar
    ev: list = []
    _melody(ev, LAMENT_AIR, beat, 0.0, 0.5, inst=lambda f, d: pluck(f, d, bright=0.45, decay=1.1), ring=1.6)
    for i, nm in enumerate(LAMENT_BASS):
        f = note(nm)
        for s, k, g in ((0, 1.0, 0.34), (1, 1.5, 0.12), (2, 2.0, 0.14), (3, 1.5, 0.10)):
            ev.append((i * bar + s * beat, pluck(f * k, 2.6, bright=0.3, decay=1.1), g))
    out = _loop(length, ev) + _drone(length, (note("D2"), note("A2")), 0.05, swell=4)
    return _norm(out, 0.66)


HUSH_STEPS = ["D3", "Eb3", "D3", "C3", "D3", "F3", "Eb3", "D3"]
HUSH_CALL = [("-", 4), ("A4", 1), ("Bb4", 3), ("-", 4), ("A4", 1), ("G4", 3), ("-", 4), ("D5", 1), ("Eb5", 3),
             ("-", 2), ("D5", 2), ("A4", 4)]


def _music_hush() -> np.ndarray:
    """Holding one's breath on a mountain road: a heart that beats, and few notes, each with room round it."""
    beat = 60.0 / 66.0
    bar = 4 * beat
    length = 8 * bar
    ev: list = []
    heart = _band(kick(), 0, 160)
    heart *= np.minimum(1.0, np.arange(len(heart)) / _n(0.02))    # no click where it sets in
    for b in range(8):
        t0 = b * bar
        for s in (0, 2):
            ev.append((t0 + s * beat, heart, 0.60))
            ev.append((t0 + s * beat + 0.24, heart, 0.36))
        f = note(HUSH_STEPS[b])
        ev.append((t0, pluck(f, 3.4, bright=0.22, decay=0.8), 0.36))
        ev.append((t0 + 1.5 * beat, pluck(f * 1.5, 2.6, bright=0.2, decay=0.9), 0.13))
        ev.append((t0 + 3 * beat, pluck(f * 2.0, 2.6, bright=0.2, decay=0.9), 0.11))
    _melody(ev, HUSH_CALL, beat, 0.0, 0.26, inst=lambda f, d: pluck(f, d, bright=0.35, decay=0.9), ring=2.2)
    out = _loop(length, ev) + _drone(length, (note("D2"), note("Eb3") / 2, note("A2")), 0.05, swell=2)
    return _norm(out, 0.6)


CINDRATH_RIFF = [("D3", .5), ("D3", .5), ("F3", .5), ("D3", .5), ("Bb2", .5), ("C3", .5), ("D3", 1),
                 ("D3", .5), ("D3", .5), ("A3", .5), ("G3", .5), ("F3", .5), ("E3", .5), ("C3", 1)]


def _music_cindrath() -> np.ndarray:
    """The lament again, but shouted: its melody on horns over war drums."""
    beat = 60.0 / 144.0
    bar = 4 * beat
    length = 16 * bar
    rng = _rng("cindrath", 0)
    ev: list = []
    low, snare = kick(), tabor(rng)
    toms = [tom(rng, p) for p in (88, 112, 72)]
    for b in range(16):
        t0 = b * bar
        for s in range(8):
            t = t0 + s * beat / 2
            if s in (0, 3, 6):                              # three against four: she never lands where one expects
                ev.append((t, low, 0.85))
            if s in (2, 6):
                ev.append((t, snare, 0.38))
            if s in (1, 4, 7):
                ev.append((t, toms[(b + s) % 3], 0.36))
        if b % 4 == 3:
            for i in range(4):
                ev.append((t0 + (3 + i / 4) * beat, toms[i % 3], 0.3 + 0.06 * i))
    for rep in range(8):
        _melody(ev, CINDRATH_RIFF, beat, rep * 2 * bar, 0.38, inst=lambda f, d: pluck(f, d, bright=0.85, decay=3.2), ring=0.2)
    _melody(ev, LAMENT_AIR, beat, 0.0, 0.36, inst=brass)
    out = _loop(length, ev) + _drone(length, (note("D2"), note("A2")), 0.08, swell=8)
    return _norm(out, 0.8)


def _music_wind() -> np.ndarray:
    length = 12.0
    L = _n(length)
    rng = _rng("wind", 0)
    # noise synthesized in the frequency domain is exactly periodic -> seamless
    f = np.fft.rfftfreq(L, 1.0 / RATE)
    spec = (rng.normal(size=len(f)) + 1j * rng.normal(size=len(f))) / np.sqrt(1.0 + (f / 380.0) ** 4)
    spec *= np.sqrt((f / 60.0) ** 2 / (1.0 + (f / 60.0) ** 2))
    base = np.fft.irfft(spec, L)
    t = _time(L)
    gust = 0.6 + 0.4 * np.sin(TAU * 3 * t / length) * np.sin(TAU * 2 * t / length + 1.0)
    return _norm(base * gust, 0.6)


MUSIC = {"town": _music_town, "boss": _music_boss, "victory": _music_victory, "ember": _music_ember, "lament": _music_lament,
         "hush": _music_hush, "cindrath": _music_cindrath}
AMBIENCE = {"wind": _music_wind}
MUSIC_NAMES = tuple(MUSIC)


def music(name: str) -> np.ndarray:
    """Mono float32 seamless loop for a music track or ambience (cached)."""
    hit = _MUSIC_CACHE.get(name)
    if hit is None:
        fn = MUSIC.get(name) or AMBIENCE[name]
        hit = np.clip(fn(), -1.0, 1.0).astype(np.float32)
        _MUSIC_CACHE[name] = hit
    return hit


# ------------------------------------------------------------------ player
class Audio:
    """Mixer front-end. Every method is safe to call when audio is unavailable."""

    def __init__(self, enabled: bool = True, warm: bool = False):
        self.ok = False
        self.master = 0.8
        self.music_volume = 0.5
        self.sfx_volume = 0.8
        self._sounds: dict = {}
        self._music_want = None
        self._music_now = None
        self._music_slot = 0
        self._music_channels = []
        self._amb_channel = None
        self._amb_level = 0.0
        self._amb_target = 0.0
        self._amb_sound = None
        self._preparing: set = set()
        if not enabled:
            return
        try:
            import pygame
            self.pg = pygame
            if pygame.mixer.get_init() is None:
                pygame.mixer.init(RATE, -16, 2, 512)
            self.freq, self.fmt, self.chans = pygame.mixer.get_init()
            if self.fmt not in (-16, 16, -8, 8, 32, -32):
                return
            pygame.mixer.set_num_channels(28)
            pygame.mixer.set_reserved(3)
            self._music_channels = [pygame.mixer.Channel(0), pygame.mixer.Channel(1)]
            self._amb_channel = pygame.mixer.Channel(2)
            self.ok = True
        except Exception:          # no device, no driver, odd platform: stay silent
            self.ok = False
            return
        if warm:
            threading.Thread(target=self._warm, daemon=True).start()

    # ---------------------------------------------------------- internals
    def _warm(self) -> None:
        try:
            music("town")
            for name in SOUND_NAMES:
                for v in range(VARIANTS.get(name, 1)):
                    synth(name, v)
            music("wind")
        except Exception:
            pass

    def _to_sound(self, mono: np.ndarray):
        a = mono
        if self.freq != RATE:
            m = max(1, int(round(len(a) * self.freq / RATE)))
            a = np.interp(np.linspace(0.0, len(mono) - 1.0, m), np.arange(len(mono)), mono)
        a = np.clip(a, -1.0, 1.0)
        if self.fmt == -16:
            data = (a * 32767).astype(np.int16)
        elif self.fmt == 16:
            data = (a * 32767 + 32768).astype(np.uint16)
        elif self.fmt == -8:
            data = (a * 127).astype(np.int8)
        elif self.fmt == 8:
            data = (a * 127 + 128).astype(np.uint8)
        elif self.fmt == -32:
            data = (a * 2147483647).astype(np.int32)
        else:
            data = a.astype(np.float32)
        if self.chans > 1:
            data = np.repeat(data[:, None], self.chans, axis=1)
        return self.pg.sndarray.make_sound(np.ascontiguousarray(data))

    def _sound(self, name: str, variant: int):
        key = (name, variant)
        snd = self._sounds.get(key)
        if snd is None:
            snd = self._to_sound(synth(name, variant))
            self._sounds[key] = snd
        return snd

    # ------------------------------------------------------------- public
    def set_volumes(self, master: float, music_volume: float, sfx_volume: float) -> None:
        self.master = max(0.0, min(1.0, master))
        self.music_volume = max(0.0, min(1.0, music_volume))
        self.sfx_volume = max(0.0, min(1.0, sfx_volume))
        if self.ok:
            for ch in self._music_channels:
                if ch.get_busy() and ch.get_sound() is not None:
                    ch.set_volume(self.master * self.music_volume)

    def play(self, name: str, volume: float = 1.0, pan: float = 0.0, variant: int | None = None) -> None:
        if not self.ok or name not in SFX:
            return
        if variant is None:
            n = VARIANTS.get(name, 1)
            variant = int(np.random.randint(n)) if n > 1 else 0
        try:
            ch = self._sound(name, variant).play()
        except Exception:
            return
        if ch is None:
            return
        v = max(0.0, min(1.0, volume * self.master * self.sfx_volume))
        pan = max(-1.0, min(1.0, pan)) * 0.8
        ch.set_volume(v * min(1.0, 1.0 - pan), v * min(1.0, 1.0 + pan))

    def play_at(self, name: str, x: float, y: float, listener, volume: float = 1.0, ref: float = 5.0,
                max_dist: float = 70.0) -> None:
        """Positional one-shot: distance fall-off and stereo pan from the listener (x, y, yaw)."""
        if not self.ok:
            return
        lx, ly, yaw = listener
        dx, dy = x - lx, y - ly
        d = math.hypot(dx, dy)
        if d > max_dist:
            return
        g = volume * min(1.0, ref / max(d, 0.01)) * max(0.0, 1.0 - d / max_dist)
        if g < 0.01:
            return
        pan = 0.0 if d < 0.3 else (dx * -math.sin(yaw) + dy * math.cos(yaw)) / d
        self.play(name, g, pan)

    def play_music(self, name: str | None, fade_ms: int = 1500) -> None:
        self._music_want = name
        if not self.ok or name == self._music_now:
            return
        if name is None:
            self.stop_music(fade_ms)
            return
        self._music_fade = fade_ms
        if name in _MUSIC_CACHE:
            self._start_music(name)
        else:
            self._prepare(name)

    def _prepare(self, name: str) -> None:
        if name in self._preparing:
            return
        self._preparing.add(name)
        threading.Thread(target=self._prepare_music, args=(name,), daemon=True).start()

    def _prepare_music(self, name: str) -> None:
        try:
            music(name)
        except Exception:
            pass

    def _start_music(self, name: str) -> None:
        try:
            snd = self._to_sound(music(name))
        except Exception:
            return
        old = self._music_channels[self._music_slot]
        old.fadeout(getattr(self, "_music_fade", 1500))
        self._music_slot = 1 - self._music_slot
        ch = self._music_channels[self._music_slot]
        ch.play(snd, loops=-1, fade_ms=getattr(self, "_music_fade", 1500))
        ch.set_volume(self.master * self.music_volume)
        self._music_now = name

    def stop_music(self, fade_ms: int = 1000) -> None:
        self._music_want = None
        self._music_now = None
        if self.ok:
            for ch in self._music_channels:
                ch.fadeout(fade_ms)

    def set_ambience(self, level: float) -> None:
        self._amb_target = max(0.0, min(1.0, level))

    def update(self, dt: float) -> None:
        if not self.ok:
            return
        want = self._music_want
        if want is not None and want != self._music_now and want in _MUSIC_CACHE:
            self._start_music(want)
        # wind ambience follows the requested level smoothly
        self._amb_level += (self._amb_target - self._amb_level) * min(1.0, dt * 1.5)
        if self._amb_sound is None and self._amb_target > 0.01:
            if "wind" in _MUSIC_CACHE:
                try:
                    self._amb_sound = self._to_sound(music("wind"))
                    self._amb_channel.play(self._amb_sound, loops=-1)
                except Exception:
                    self._amb_sound = False
            else:
                self._prepare("wind")
        if self._amb_sound:
            self._amb_channel.set_volume(self._amb_level * self.master * self.sfx_volume * 0.5)

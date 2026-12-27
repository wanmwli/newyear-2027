"""Synthesize original 48kHz stereo soundtrack & SFX synced to timeline.json."""

from __future__ import annotations

import json
import math
import wave
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
TIMELINE_PATH = ROOT / "src" / "timeline.json"
OUT_WAV = ROOT / "build" / "audio_20s.wav"

SR = 48000

# D major pentatonic frequencies
NOTE = {
    "D2": 73.42, "G2": 98.00, "A2": 110.00, "B2": 123.47,
    "D3": 146.83, "E3": 164.81, "F#3": 185.00, "G3": 196.00, "A3": 220.00, "B3": 246.94, "C#4": 277.18,
    "D4": 293.66, "E4": 329.63, "F#4": 369.99, "G4": 392.00, "A4": 440.00, "B4": 493.88, "C#5": 554.37,
    "D5": 587.33, "E5": 659.25, "F#5": 739.99, "G5": 783.99, "A5": 880.00, "B5": 987.77,
    "D6": 1174.66, "E6": 1318.51, "F#6": 1479.98, "A6": 1760.00,
}


def add_stereo(buf: np.ndarray, start_s: float, sig_l: np.ndarray, sig_r: np.ndarray | None = None) -> None:
    if sig_r is None:
        sig_r = sig_l
    i0 = int(round(start_s * SR))
    if i0 >= buf.shape[0]:
        return
    if i0 < 0:
        sig_l = sig_l[-i0:]
        sig_r = sig_r[-i0:]
        i0 = 0
    n = min(len(sig_l), len(sig_r), buf.shape[0] - i0)
    if n <= 0:
        return
    buf[i0:i0 + n, 0] += sig_l[:n]
    buf[i0:i0 + n, 1] += sig_r[:n]


def pan_gains(pan: float) -> tuple[float, float]:
    """Equal-power pan in [-1, 1]."""
    p = max(-1.0, min(1.0, pan))
    angle = (p + 1.0) * (math.pi * 0.25)
    return math.cos(angle), math.sin(angle)


def one_pole_lowpass(x: np.ndarray, cutoff_hz: float) -> np.ndarray:
    alpha = 1.0 - math.exp(-2.0 * math.pi * cutoff_hz / SR)
    y = np.empty_like(x)
    acc = 0.0
    for i in range(len(x)):
        acc += alpha * (x[i] - acc)
        y[i] = acc
    return y


def one_pole_highpass(x: np.ndarray, cutoff_hz: float) -> np.ndarray:
    return x - one_pole_lowpass(x, cutoff_hz)


def soft_attack_env(n: int, attack_s: float = 0.002) -> np.ndarray:
    env = np.ones(n, dtype=np.float64)
    na = min(n, max(1, int(attack_s * SR)))
    env[:na] = 0.5 * (1.0 - np.cos(np.linspace(0.0, math.pi, na)))
    return env


def synth_pad_chord(freqs: list[float], dur_s: float, amp: float = 0.08, attack_s: float = 0.55, release_s: float = 0.9) -> tuple[np.ndarray, np.ndarray]:
    n = int(round(dur_s * SR))
    t = np.arange(n, dtype=np.float64) / SR
    l = np.zeros(n, dtype=np.float64)
    r = np.zeros(n, dtype=np.float64)
    for idx, f in enumerate(freqs):
        # Gentle detuned chorus oscillators with warm 2nd harmonic
        det = 1.0 + 0.0022 * ((idx % 2) * 2 - 1)
        vib = 0.0012 * np.sin(2.0 * math.pi * (0.45 + 0.07 * idx) * t)
        phase_l = 2.0 * math.pi * np.cumsum(f * (1.0 + vib)) / SR
        phase_r = 2.0 * math.pi * np.cumsum(f * det * (1.0 - vib)) / SR
        wl = np.sin(phase_l) + 0.24 * np.sin(2.0 * phase_l) + 0.08 * np.sin(3.0 * phase_l)
        wr = np.sin(phase_r) + 0.24 * np.sin(2.0 * phase_r) + 0.08 * np.sin(3.0 * phase_r)
        l += wl
        r += wr
    norm = max(1.0, len(freqs) * 1.1)
    l /= norm
    r /= norm
    # Smooth amplitude envelope
    env = np.ones(n, dtype=np.float64)
    na = min(n, max(1, int(attack_s * SR)))
    nr = min(n, max(1, int(release_s * SR)))
    env[:na] = np.sin(np.linspace(0.0, math.pi * 0.5, na)) ** 1.6
    env[-nr:] *= np.cos(np.linspace(0.0, math.pi * 0.5, nr)) ** 1.5
    # Subtle slow filter swell via mixing warm sine-like filtered version
    l = one_pole_lowpass(l, 1250.0) * env * amp
    r = one_pole_lowpass(r, 1250.0) * env * amp
    return l, r


def synth_tick(rng: np.random.Generator, pan: float = 0.0, pitch_scale: float = 1.0, amp: float = 0.34) -> tuple[np.ndarray, np.ndarray]:
    dur_s = 0.14
    n = int(dur_s * SR)
    t = np.arange(n, dtype=np.float64) / SR
    noise = one_pole_highpass(rng.standard_normal(n), 2100.0) * np.exp(-t * 95.0)
    wood = (
        0.65 * np.sin(2.0 * math.pi * 1750.0 * pitch_scale * t) * np.exp(-t * 58.0)
        + 0.45 * np.sin(2.0 * math.pi * 920.0 * pitch_scale * t) * np.exp(-t * 44.0)
        + 0.18 * np.sin(2.0 * math.pi * 3100.0 * pitch_scale * t) * np.exp(-t * 110.0)
    )
    mono = (0.55 * wood + 0.45 * noise) * soft_attack_env(n, 0.0012) * amp
    gl, gr = pan_gains(pan)
    return mono * gl, mono * gr


def synth_flip_clack(rng: np.random.Generator, amp: float = 0.36) -> tuple[np.ndarray, np.ndarray]:
    dur_s = 0.22
    n = int(dur_s * SR)
    t = np.arange(n, dtype=np.float64) / SR
    snap1 = one_pole_highpass(rng.standard_normal(n), 1400.0) * np.exp(-t * 75.0)
    body = np.sin(2.0 * math.pi * (280.0 * np.exp(-t * 12.0) + 110.0) * t) * np.exp(-t * 28.0)
    # Double mechanical flap snap
    s2 = np.zeros(n, dtype=np.float64)
    off = int(0.055 * SR)
    t2 = t[:n - off]
    s2[off:] = 0.7 * np.sin(2.0 * math.pi * 1420.0 * t2) * np.exp(-t2 * 70.0) + 0.5 * one_pole_highpass(rng.standard_normal(n - off), 1900.0) * np.exp(-t2 * 90.0)
    mono = (0.5 * body + 0.35 * snap1 + 0.45 * s2) * soft_attack_env(n, 0.001) * amp
    return mono * 0.96, mono * 1.0


def synth_tubular_bell(freq: float, dur_s: float = 4.2, amp: float = 0.26) -> tuple[np.ndarray, np.ndarray]:
    n = int(dur_s * SR)
    t = np.arange(n, dtype=np.float64) / SR
    ratios = [1.0, 2.0, 2.76, 4.07, 5.40]
    weights = [1.0, 0.58, 0.36, 0.22, 0.13]
    decays = [0.78, 1.15, 1.65, 2.40, 3.25]
    l = np.zeros(n, dtype=np.float64)
    r = np.zeros(n, dtype=np.float64)
    for idx, (rat, w, dec) in enumerate(zip(ratios, weights, decays)):
        det_l = 1.0 - 0.0016 * (idx + 1)
        det_r = 1.0 + 0.0018 * (idx + 1)
        env = np.exp(-t * dec)
        l += w * np.sin(2.0 * math.pi * freq * rat * det_l * t) * env
        r += w * np.sin(2.0 * math.pi * freq * rat * det_r * t) * env
    # Subtle mallet strike transient
    strike = np.sin(2.0 * math.pi * freq * 3.1 * t) * np.exp(-t * 48.0) * 0.18
    env_a = soft_attack_env(n, 0.0025)
    l = (l + strike) * env_a * amp * 0.52
    r = (r + strike) * env_a * amp * 0.52
    return l, r


def synth_pluck(freq: float, dur_s: float = 1.35, amp: float = 0.15, pan: float = 0.0, bright: float = 1.0) -> tuple[np.ndarray, np.ndarray]:
    """Warm guzheng/marimba-like plucked tone with faster harmonic decay."""
    n = int(dur_s * SR)
    t = np.arange(n, dtype=np.float64) / SR
    sig = (
        1.00 * np.sin(2.0 * math.pi * freq * t) * np.exp(-t * 2.7)
        + 0.45 * bright * np.sin(2.0 * math.pi * freq * 2.0 * t) * np.exp(-t * 5.2)
        + 0.22 * bright * np.sin(2.0 * math.pi * freq * 3.0 * t) * np.exp(-t * 8.5)
        + 0.10 * bright * np.sin(2.0 * math.pi * freq * 4.01 * t) * np.exp(-t * 12.8)
    )
    # Soft wooden pluck body
    sig += 0.12 * np.sin(2.0 * math.pi * freq * 1.5 * t) * np.exp(-t * 22.0)
    sig *= soft_attack_env(n, 0.002) * amp * 0.65
    gl, gr = pan_gains(pan)
    return sig * gl, sig * gr


def synth_stamp_impact(rng: np.random.Generator, amp: float = 0.42) -> tuple[np.ndarray, np.ndarray]:
    dur_s = 0.75
    n = int(dur_s * SR)
    t = np.arange(n, dtype=np.float64) / SR
    # 95Hz -> 45Hz tight thud
    f_sweep = 45.0 + 50.0 * np.exp(-t * 28.0)
    thud = np.sin(2.0 * math.pi * np.cumsum(f_sweep) / SR) * np.exp(-t * 11.0)
    slap = one_pole_lowpass(one_pole_highpass(rng.standard_normal(n), 380.0), 3200.0) * np.exp(-t * 36.0)
    # Crisp sparkle chime after stamp lands
    sparkle = (
        0.55 * np.sin(2.0 * math.pi * NOTE["A5"] * t) * np.exp(-t * 5.2)
        + 0.45 * np.sin(2.0 * math.pi * NOTE["D6"] * t) * np.exp(-t * 4.0)
        + 0.25 * np.sin(2.0 * math.pi * NOTE["F#6"] * t) * np.exp(-t * 6.0)
    )
    mono = (0.72 * thud + 0.34 * slap + 0.30 * sparkle) * soft_attack_env(n, 0.0015) * amp
    return mono, mono * 0.98


def synth_fw_launch(rng: np.random.Generator, pan: float, dur_s: float = 0.48, amp: float = 0.09) -> tuple[np.ndarray, np.ndarray]:
    n = int(dur_s * SR)
    t = np.arange(n, dtype=np.float64) / SR
    # Filtered upward air whoosh + faint whistle
    noise = rng.standard_normal(n)
    whoosh = one_pole_highpass(noise, 1100.0)
    # Rising whistle
    f_w = 520.0 + 1350.0 * (t / dur_s) ** 1.3
    whistle = np.sin(2.0 * math.pi * np.cumsum(f_w) / SR) * 0.22
    env = np.sin(np.linspace(0.0, math.pi, n)) ** 1.4
    mono = (0.55 * whoosh * 0.35 + whistle) * env * amp
    gl, gr = pan_gains(pan)
    return mono * gl, mono * gr


def synth_fw_burst(rng: np.random.Generator, pan: float, is_text: bool = False, amp: float = 0.30) -> tuple[np.ndarray, np.ndarray]:
    dur_s = 1.9 if is_text else 1.45
    n = int(dur_s * SR)
    t = np.arange(n, dtype=np.float64) / SR
    # Deep boom 120Hz -> 36Hz
    f_boom = 36.0 + 84.0 * np.exp(-t * 14.0)
    boom = np.sin(2.0 * math.pi * np.cumsum(f_boom) / SR) * np.exp(-t * (4.2 if is_text else 5.8))
    puff = one_pole_lowpass(rng.standard_normal(n), 950.0) * np.exp(-t * 8.5)
    mono = (0.85 * boom + 0.42 * puff) * soft_attack_env(n, 0.002) * amp
    gl, gr = pan_gains(pan)
    l = mono * gl
    r = mono * gr

    # 25-40 sparkling high-frequency crackles spread around the burst pan
    n_crack = 40 if is_text else 28
    for _ in range(n_crack):
        delay_s = float(rng.uniform(0.04, 1.05 if is_text else 0.78))
        ci = int(delay_s * SR)
        clen = int(rng.uniform(0.012, 0.032) * SR)
        if ci + clen >= n:
            continue
        ct = np.arange(clen, dtype=np.float64) / SR
        cr = one_pole_highpass(rng.standard_normal(clen), 3200.0) * np.exp(-ct * rng.uniform(90.0, 210.0))
        c_amp = float(rng.uniform(0.035, 0.095)) * (1.0 - delay_s * 0.45) * (1.15 if is_text else 1.0)
        cpan = max(-1.0, min(1.0, pan + float(rng.uniform(-0.38, 0.38))))
        cgl, cgr = pan_gains(cpan)
        l[ci:ci + clen] += cr * c_amp * cgl
        r[ci:ci + clen] += cr * c_amp * cgr

    if is_text:
        # Radiant chordal shimmer for the "2027" text firework
        for f_sh, d_sh in [(NOTE["D5"], 0.02), (NOTE["F#5"], 0.07), (NOTE["A5"], 0.12), (NOTE["D6"], 0.17), (NOTE["F#6"], 0.24)]:
            si = int(d_sh * SR)
            slen = min(n - si, int(1.5 * SR))
            st = np.arange(slen, dtype=np.float64) / SR
            sh = np.sin(2.0 * math.pi * f_sh * st) * np.exp(-st * 2.5) * soft_attack_env(slen, 0.004) * 0.075
            l[si:si + slen] += sh * 0.92
            r[si:si + slen] += sh * 1.0

    return l, r


def synth_windchime_gliss(dur_s: float = 1.6, amp: float = 0.085) -> tuple[np.ndarray, np.ndarray]:
    notes = ["D5", "E5", "F#5", "A5", "B5", "D6", "E6", "F#6", "A6"]
    n = int((dur_s + 1.4) * SR)
    l = np.zeros(n, dtype=np.float64)
    r = np.zeros(n, dtype=np.float64)
    for i, nm in enumerate(notes):
        t0 = i * 0.085
        f = NOTE[nm]
        ml = int(1.4 * SR)
        t = np.arange(ml, dtype=np.float64) / SR
        tone = (
            np.sin(2.0 * math.pi * f * t) * np.exp(-t * 2.4)
            + 0.35 * np.sin(2.0 * math.pi * f * 2.75 * t) * np.exp(-t * 6.5)
        ) * soft_attack_env(ml, 0.002) * amp
        pan = -0.65 + 1.3 * (i / max(1, len(notes) - 1))
        gl, gr = pan_gains(pan)
        i0 = int(t0 * SR)
        m = min(ml, n - i0)
        l[i0:i0 + m] += tone[:m] * gl
        r[i0:i0 + m] += tone[:m] * gr
    return l, r


def apply_reverb(dry: np.ndarray) -> np.ndarray:
    """Algorithmic multi-tap stereo reverb with damped feedback."""
    delays_s = [0.037, 0.061, 0.089, 0.127, 0.173]
    gains = [0.34, 0.30, 0.27, 0.23, 0.20]
    wet = np.zeros_like(dry)
    for idx, (ds, g) in enumerate(zip(delays_s, gains)):
        d = int(round(ds * SR))
        # Cross-feed L/R subtly for wide space
        src_l = dry[:, 0] if idx % 2 == 0 else dry[:, 1]
        src_r = dry[:, 1] if idx % 2 == 0 else dry[:, 0]
        tap_l = np.zeros(dry.shape[0], dtype=np.float64)
        tap_r = np.zeros(dry.shape[0], dtype=np.float64)
        tap_l[d:] = src_l[:-d] * g
        tap_r[d:] = src_r[:-d] * g
        # Second damped reflection pass
        d2 = d * 2
        if d2 < dry.shape[0]:
            tap_l[d2:] += src_r[:-d2] * (g * 0.42)
            tap_r[d2:] += src_l[:-d2] * (g * 0.42)
        wet[:, 0] += tap_l
        wet[:, 1] += tap_r
    # Smooth high-frequency damping on reverb tail
    wet[:, 0] = one_pole_lowpass(wet[:, 0], 4200.0)
    wet[:, 1] = one_pole_lowpass(wet[:, 1], 4200.0)
    return dry * 0.84 + wet * 0.42


def main() -> None:
    timeline = json.loads(TIMELINE_PATH.read_text(encoding="utf-8"))
    duration = float(timeline["duration"])
    n_samples = int(round(duration * SR))
    buf = np.zeros((n_samples, 2), dtype=np.float64)
    rng = np.random.default_rng(20270101)

    # 1. Opening anticipation pad (0.0s - 3.3s)
    pl, pr = synth_pad_chord([NOTE["D3"], NOTE["A3"], NOTE["E4"], NOTE["F#4"]], 3.5, amp=0.11, attack_s=0.65, release_s=0.75)
    add_stereo(buf, 0.0, pl, pr)
    # Rising airy breath swell before the flip
    sw_len = int(2.6 * SR)
    sw_t = np.arange(sw_len, dtype=np.float64) / SR
    sw_n = one_pole_lowpass(one_pole_highpass(rng.standard_normal(sw_len), 500.0), 2600.0)
    sw_env = (sw_t / 2.6) ** 2.4 * np.exp(-np.maximum(0.0, sw_t - 2.35) * 14.0)
    add_stereo(buf, 0.65, sw_n * sw_env * 0.08, sw_n * sw_env * 0.08)

    # 2. Mechanical clock ticks (0.60, 1.45, 2.30)
    for i, ts in enumerate(timeline["ticks"]):
        tl, tr = synth_tick(rng, pan=-0.22 + 0.22 * i, pitch_scale=0.96 + 0.05 * i, amp=0.38)
        add_stereo(buf, ts, tl, tr)

    # 3. Flip lock + monumental New Year tubular bell (3.20s)
    flip_t = float(timeline["flipTime"])
    cl, cr = synth_flip_clack(rng, amp=0.40)
    add_stereo(buf, flip_t, cl, cr)
    for nm, off, a in [("D4", 0.0, 0.34), ("A4", 0.06, 0.24), ("D5", 0.14, 0.22), ("F#5", 0.26, 0.16)]:
        bl, br = synth_tubular_bell(NOTE[nm], dur_s=4.4, amp=a)
        add_stereo(buf, flip_t + off, bl, br)

    # Warm bass anchor on reveal
    bl_pad, br_pad = synth_pad_chord([NOTE["D2"], NOTE["D3"], NOTE["A3"], NOTE["D4"], NOTE["F#4"]], 4.8, amp=0.14, attack_s=0.06, release_s=1.2)
    add_stereo(buf, flip_t, bl_pad, br_pad)

    # 4. Act 2: Starry guzheng / marimba arpeggio (4.0s - 8.5s)
    arp_notes = [
        "D4", "F#4", "A4", "D5", "E5", "F#5", "A5", "F#5",
        "E5", "D5", "B4", "D5", "E5", "A5", "B5", "A5",
        "D5", "E5", "F#5", "A5", "D6", "B5", "A5", "F#5",
        "E5", "F#5", "A5",
    ]
    for idx, nm in enumerate(arp_notes):
        t_n = 4.02 + idx * 0.165
        if t_n > 8.38:
            break
        pan = math.sin(idx * 0.55) * 0.55
        plk_l, plk_r = synth_pluck(NOTE[nm], dur_s=1.45, amp=0.145 if idx % 4 != 0 else 0.19, pan=pan, bright=1.05)
        add_stereo(buf, t_n, plk_l, plk_r)

    # Soft pad behind boarding pass
    p2l, p2r = synth_pad_chord([NOTE["G3"], NOTE["B3"], NOTE["D4"], NOTE["F#4"]], 4.2, amp=0.095, attack_s=0.5, release_s=1.0)
    add_stereo(buf, 4.4, p2l, p2r)

    # 5. Stamp impact (7.35s)
    sl, sr = synth_stamp_impact(rng, amp=0.45)
    add_stereo(buf, float(timeline["stampTime"]), sl, sr)

    # 6. Act 3: Fireworks symphony climax (8.5s - 16.8s)
    chords = [
        (8.50, 2.25, ["D3", "F#3", "A3", "C#4", "E4"]),   # Dmaj9
        (10.55, 2.25, ["B2", "F#3", "A3", "D4", "F#4"]),  # Bm7
        (12.60, 2.35, ["G2", "D3", "F#3", "B3", "D4"]),   # Gmaj7
        (14.70, 2.30, ["A2", "E3", "G3", "D4", "E4"]),    # A7sus4
    ]
    for cs, cd, nms in chords:
        chl, chr_ = synth_pad_chord([NOTE[nm] for nm in nms], cd, amp=0.145, attack_s=0.35, release_s=0.75)
        add_stereo(buf, cs, chl, chr_)

    # Joyful pentatonic melody over fireworks
    melody = [
        (8.55, "A4", 0.17), (8.95, "B4", 0.16), (9.35, "D5", 0.21), (9.80, "E5", 0.18),
        (10.20, "F#5", 0.22), (10.65, "E5", 0.17), (11.05, "D5", 0.20), (11.45, "B4", 0.17),
        (11.85, "D5", 0.20), (12.25, "E5", 0.18), (12.65, "F#5", 0.22), (13.05, "A5", 0.25),
        (13.55, "B5", 0.22), (13.95, "A5", 0.19), (14.35, "F#5", 0.21), (14.75, "E5", 0.19),
        (15.15, "F#5", 0.22), (15.55, "A5", 0.24),
    ]
    for idx, (tm, nm, amp) in enumerate(melody):
        pan = math.cos(idx * 0.6) * 0.35
        ml, mr = synth_pluck(NOTE[nm], dur_s=1.6, amp=amp, pan=pan, bright=1.2)
        add_stereo(buf, tm, ml, mr)

    # Gentle warm bass pulse on beat
    bass_seq = [
        (8.50, "D2"), (9.50, "D2"), (10.55, "B2"), (11.55, "B2"),
        (12.60, "G2"), (13.60, "G2"), (14.70, "A2"), (15.50, "D2"),
    ]
    for bt, nm in bass_seq:
        bn = int(0.85 * SR)
        t = np.arange(bn, dtype=np.float64) / SR
        bs = np.sin(2.0 * math.pi * NOTE[nm] * t) * np.exp(-t * 3.8) * soft_attack_env(bn, 0.015) * 0.22
        add_stereo(buf, bt, bs, bs)

    # Frame-synced fireworks SFX from timeline.json
    for fw in timeline["fireworks"]:
        x = float(fw["x"])
        pan = (x - 0.5) * 1.65
        burst_t = float(fw["burstTime"])
        launch_t = max(0.0, burst_t - 0.48)
        is_text = fw.get("style") == "text2027"
        ll, lr = synth_fw_launch(rng, pan, dur_s=0.48, amp=0.11 if is_text else 0.085)
        add_stereo(buf, launch_t, ll, lr)
        fbl, fbr = synth_fw_burst(rng, pan, is_text=is_text, amp=0.38 if is_text else 0.29)
        add_stereo(buf, burst_t, fbl, fbr)

    # 7. Finale grand resolve (16.5s - 20.0s)
    fl_pad, fr_pad = synth_pad_chord([NOTE["D3"], NOTE["A3"], NOTE["D4"], NOTE["F#4"], NOTE["A4"], NOTE["E5"]], 3.55, amp=0.165, attack_s=0.42, release_s=1.2)
    add_stereo(buf, 16.45, fl_pad, fr_pad)
    fb_l, fb_r = synth_tubular_bell(NOTE["D5"], dur_s=3.4, amp=0.22)
    add_stereo(buf, 16.50, fb_l, fb_r)
    wl, wr = synth_windchime_gliss(dur_s=1.35, amp=0.095)
    add_stereo(buf, 16.65, wl, wr)

    # Apply stereo reverb
    master = apply_reverb(buf)

    # Master smooth fade out 19.3s -> 20.0s
    f0 = int(19.3 * SR)
    flen = n_samples - f0
    fade = np.cos(np.linspace(0.0, math.pi * 0.5, flen)) ** 1.6
    master[f0:, 0] *= fade
    master[f0:, 1] *= fade

    # Verify finite
    if not np.all(np.isfinite(master)):
        raise RuntimeError("Audio buffer contains NaN or Inf!")

    # Gentle RMS target + tanh soft limiter (peak <= -1.0 dBFS ≈ 0.891)
    rms = float(np.sqrt(np.mean(master ** 2)))
    target_rms = 0.145
    if rms > 1e-6:
        master *= (target_rms / rms)
    master = np.tanh(master * 1.15) * 0.86

    peak = float(np.max(np.abs(master)))
    final_rms = float(np.sqrt(np.mean(master ** 2)))

    OUT_WAV.parent.mkdir(parents=True, exist_ok=True)
    pcm = np.clip(master * 32767.0, -32767.0, 32767.0).astype(np.int16)
    with wave.open(str(OUT_WAV), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())

    actual_dur = n_samples / SR
    print(f"WAV generated: {OUT_WAV}")
    print(f"Duration: {actual_dur:.2f}s | SR: {SR}Hz | Stereo 16-bit")
    print(f"RMS: {final_rms:.4f} | Peak: {peak:.4f} ({20*math.log10(max(peak, 1e-9)):.2f} dBFS)")
    assert abs(actual_dur - 20.0) < 0.001
    assert 0.08 <= final_rms <= 0.25, f"RMS out of range: {final_rms}"
    assert peak <= 0.96, f"Peak too high: {peak}"


if __name__ == "__main__":
    main()

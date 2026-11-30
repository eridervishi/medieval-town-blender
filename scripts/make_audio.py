"""Synthesise the stereo soundscape. Every sound is generated here; nothing is sampled.

Sources are panned and attenuated from the film camera's per-frame position (camera_path.json),
and timed with the same numbers that drive the wheel, gusts and bell in the scene.

    python3 scripts/make_audio.py out/bellford_audio.wav
"""
import json
import math
import os
import sys
import wave

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bf_layout as L  # noqa: E402

SR = 48000
DUR = L.FRAMES / L.FPS
N = int(SR * DUR)
T = np.arange(N) / SR
rng = np.random.default_rng(1415)

path = np.array(json.load(open(os.path.join(HERE, "camera_path.json"))))
frame_t = np.arange(L.FRAMES) / L.FPS
CAM = np.stack([np.interp(T, frame_t, path[:, i]) for i in range(6)], axis=1)


def noise():
    return rng.standard_normal(N)


def band(x, lo=None, hi=None, order=2):
    """Zero-phase band shaping in the frequency domain."""
    n = len(x)
    spec = np.fft.rfft(x, n * 2)
    f = np.fft.rfftfreq(n * 2, 1 / SR)
    g = np.ones_like(f)
    if lo:
        g *= 1 / np.sqrt(1 + (lo / np.maximum(f, 1e-3)) ** (2 * order))
    if hi:
        g *= 1 / np.sqrt(1 + (f / hi) ** (2 * order))
    return np.fft.irfft(spec * g)[:n]


def unit(x):
    return x / (np.sqrt(np.mean(x * x)) + 1e-12)


def slow(rate, lo=0.0, hi=1.0):
    """Smooth random control signal with about `rate` changes a second."""
    k = max(4, int(DUR * rate) + 4)
    pts = rng.uniform(lo, hi, k)
    x = np.linspace(0, k - 3, N)
    i = x.astype(int)
    f = x - i
    f = f * f * (3 - 2 * f)
    return pts[i] * (1 - f) + pts[i + 1] * f


def gust(delay):
    ts = np.arange(0, DUR + 0.01, 0.01)
    v = np.array([L.gust(t, delay) for t in ts])
    return np.interp(T, ts, v)


mix = np.zeros((N, 2))
reverb_send = np.zeros((N, 2))


STEMS = os.environ.get("BF_STEMS")


def place(x, source, gain, ref=10.0, rolloff=1.0, wet=0.0, width=0.85):
    """Pan and attenuate a mono signal for a source at `source`, following the camera."""
    d = np.array(source) - CAM[:, :3]
    dist = np.linalg.norm(d, axis=1)
    fwd = CAM[:, 3:5] / np.linalg.norm(CAM[:, 3:5], axis=1, keepdims=True)
    right = np.stack([fwd[:, 1], -fwd[:, 0]], axis=1)
    side = (d[:, 0] * right[:, 0] + d[:, 1] * right[:, 1]) / np.maximum(np.hypot(d[:, 0], d[:, 1]), 0.5)
    pan = np.clip(side * width, -0.95, 0.95)
    ang = (pan + 1) * math.pi / 4
    att = (ref / np.maximum(dist, ref * 0.6)) ** rolloff
    y = x * att * gain
    stereo = np.stack([y * np.cos(ang), y * np.sin(ang)], axis=1)
    mix[:] += stereo * (1 - wet * 0.5)
    reverb_send[:] += stereo * wet
    if STEMS:
        def level(a, b):
            seg = stereo[int(a * SR):int(b * SR)]
            win = SR // 20
            frames = seg[: len(seg) // win * win].reshape(-1, win, 2)
            rms = np.sqrt((frames ** 2).mean(axis=(1, 2)))
            return 20 * math.log10(np.percentile(rms, 95) + 1e-9)
        print("stem gain=%.3f at=%s  0-3s %.1f  7-9s %.1f  9-12s %.1f" % (gain, tuple(source), level(0, 3), level(7, 9), level(9, 12)))


def event(buffer, at, sound, gain=1.0):
    i = int(at * SR)
    if i >= len(buffer):
        return
    j = min(len(buffer), i + len(sound))
    buffer[i:j] += sound[: j - i] * gain


def env(dur, attack, decay):
    t = np.arange(int(dur * SR)) / SR
    return np.minimum(1, t / attack) * np.exp(-t / decay), t


def filtered_burst(dur, lo, hi, attack, decay):
    e, t = env(dur, attack, decay)
    return unit(band(rng.standard_normal(len(t)), lo, hi)) * e


# --- the river: broad current either side, with gurgles --------------------------------------
for ch in (0, 1):
    low = unit(band(noise(), 70, 420)) * (0.75 + 0.25 * slow(0.9))
    mid = unit(band(noise(), 450, 2200)) * (0.5 + 0.5 * slow(2.5)) ** 2
    mix[:, ch] += (low * 0.021 + mid * 0.009) * (0.95 - 0.30 * np.clip((T - 3) / 8, 0, 1))

for _ in range(70):
    at = rng.uniform(0, DUR - 0.2)
    f0 = rng.uniform(280, 950)
    e, t = env(0.12, 0.008, rng.uniform(0.015, 0.04))
    blip = np.sin(2 * math.pi * (f0 * t + f0 * rng.uniform(1.5, 5) * t * t)) * e
    buf = np.zeros(N)
    event(buf, at, blip, rng.uniform(0.15, 1.0))
    src = (rng.uniform(-3, 3), rng.uniform(1, 12), 0.0)
    place(buf, src, 0.022, ref=7, rolloff=1.2)

# --- the launder emptying into the wheel -----------------------------------------------------
fall = unit(band(noise(), 700, 7500)) * (0.72 + 0.28 * slow(9)) + 0.6 * unit(band(noise(), 180, 700)) * (0.7 + 0.3 * slow(5))
place(fall, (L.FLUME_X, 1.3, 3.2), 0.040, ref=9.5, rolloff=1.15, wet=0.08)
drip = np.zeros(N)
for at in np.cumsum(rng.exponential(0.035, 420)):
    if at >= DUR:
        break
    f0 = rng.uniform(1400, 4200)
    e, t = env(0.03, 0.001, rng.uniform(0.003, 0.009))
    event(drip, at, np.sin(2 * math.pi * f0 * (t + 4 * t * t)) * e, rng.uniform(0.1, 0.7) ** 2)
place(drip, (-4.0, 2.0, 0.6), 0.055, ref=8, rolloff=1.1)

# --- paddles entering the water, one every third of a second ----------------------------------
omega_deg = L.WHEEL_RPM * 6.0
spacing = 360.0 / L.WHEEL_PADDLES / omega_deg
t0 = (142.4 % (360.0 / L.WHEEL_PADDLES)) / omega_deg
wash = np.zeros(N)
n = 0
while t0 + n * spacing < DUR:
    at = t0 + n * spacing + rng.normal(0, 0.008)
    amp = rng.uniform(0.6, 1.0) * (1.18 if n % 3 == 0 else 1.0)
    event(wash, max(0, at), filtered_burst(0.34, 300, 3800, 0.012, rng.uniform(0.05, 0.085)), 0.75 * amp)
    event(wash, max(0, at), filtered_burst(0.30, 60, 260, 0.025, 0.07), 1.0 * amp)
    event(wash, max(0, at + 0.14), filtered_burst(0.25, 1500, 8000, 0.03, 0.05), 0.20 * amp)
    n += 1
place(wash, (-4.0, 1.6, 0.0), 0.062, ref=9.5, rolloff=1.2, wet=0.10)

# --- oak axle: a groan as each spoke comes round ----------------------------------------------
creak = np.zeros(N)


def groan(dur, base, bend):
    t = np.arange(int(dur * SR)) / SR
    rate = base * (1 + bend * np.sin(math.pi * t / dur)) * (1 + 0.06 * np.convolve(rng.standard_normal(len(t)), np.ones(400) / 20, "same"))
    phase = np.cumsum(rate) / SR
    pulses = np.diff(np.floor(phase), prepend=0.0) * (0.5 + 0.5 * rng.random(len(t)))     # stick and slip
    ir_t = np.arange(int(0.03 * SR)) / SR
    ir = sum(a * np.sin(2 * math.pi * f * ir_t) * np.exp(-ir_t / d) for f, a, d in
             ((196, 1.0, 0.012), (341, 0.8, 0.008), (587, 0.5, 0.005), (1130, 0.2, 0.003)))
    out = np.convolve(pulses, ir)[: len(t)]
    return out * np.sin(math.pi * np.clip(t / dur, 0, 1)) ** 0.8


period_spoke = 360.0 / L.WHEEL_SPOKES / omega_deg
n = 0
while n * period_spoke < DUR:
    at = n * period_spoke + 0.12 + rng.normal(0, 0.04)
    strong = 1.0 if n % 2 == 0 else 0.55
    event(creak, max(0, at), groan(rng.uniform(0.28, 0.55), rng.uniform(34, 62), rng.uniform(-0.25, 0.45)), strong)
    event(creak, max(0, at + 0.55), filtered_burst(0.12, 90, 420, 0.004, 0.025), 0.28 * strong)     # peg knock
    n += 1
creak /= np.abs(creak).max() + 1e-9
place(creak, (-3.2, 3.0, 1.9), 0.25, ref=9.5, rolloff=1.1, wet=0.12)

# --- wind: two uneven gusts, felt at the quay first -------------------------------------------
g_quay, g_town, g_leaf = gust(0.0), gust(L.GUST_DELAY["market"]), gust(L.GUST_DELAY["foliage"])
for ch in (0, 1):
    body = unit(band(noise(), 120, 650)) * (0.7 + 0.3 * slow(3))
    hiss = unit(band(noise(), 900, 3200)) * (0.6 + 0.4 * slow(6))
    lean = np.clip((T - 3.5) / 5, 0, 1) * (0.25 if ch else -0.1) + 1
    mix[:, ch] += (body * (0.006 + 0.040 * g_quay ** 1.3) + hiss * (0.001 + 0.014 * g_town ** 2)) * lean

# sail: soft slaps in time with the cloth's ripple
slaps = np.zeros(N)
at = 0.2
while at < DUR:
    g = L.gust(at)
    if g > 0.06:
        event(slaps, at, filtered_burst(0.22, 110, 1300, 0.008, 0.045), g * rng.uniform(0.6, 1.0))
        event(slaps, at + 0.09, filtered_burst(0.14, 600, 4000, 0.006, 0.025), g * 0.4)
    at += rng.uniform(0.28, 0.46)
place(slaps, (1.35, 5.0, 2.0), 0.15, ref=9, rolloff=0.9, wet=0.1)
rig = np.zeros(N)
for at in (4.35, 4.95, 7.55, 8.2, 9.1):
    event(rig, at, groan(0.4, rng.uniform(70, 110), 0.3), 0.8)
rig /= np.abs(rig).max() + 1e-9
place(rig, (1.35, 5.0, 3.4), 0.055, ref=9, rolloff=1.0)

# leaves, then the market canvas and pennants
leaves = unit(band(noise(), 2200, 9000)) * (0.45 + 0.55 * slow(14)) ** 2 * (0.03 + g_leaf ** 1.4)
place(leaves, (-9.0, 16.0, 4.0), 0.019, ref=22, rolloff=0.8, wet=0.1)
leaves2 = unit(band(noise(), 1800, 8000)) * (0.45 + 0.55 * slow(12)) ** 2 * (0.03 + g_leaf ** 1.4)
place(leaves2, (28.0, 12.0, 4.0), 0.017, ref=28, rolloff=0.8, wet=0.1)
canvas = np.zeros(N)
at = 0.5
while at < DUR:
    g = L.gust(at, L.GUST_DELAY["market"])
    if g > 0.08:
        event(canvas, at, filtered_burst(0.2, 200, 2400, 0.01, 0.04), g * rng.uniform(0.4, 1.0))
    at += rng.uniform(0.12, 0.3)
place(canvas, (23.0, 29.0, 5.0), 0.10, ref=30, rolloff=0.8, wet=0.35)

# --- the town beyond --------------------------------------------------------------------------
presence = 0.55 + 0.45 * np.clip((T - 3.0) / 7.0, 0, 1)      # opens up as the view does
murmur = np.zeros(N)
for _ in range(14):
    f1, f2 = rng.uniform(280, 750), rng.uniform(900, 1900)
    voice = unit(band(noise(), f1 * 0.8, f1 * 1.25, 3)) + 0.45 * unit(band(noise(), f2 * 0.85, f2 * 1.18, 3))
    syll = np.clip(slow(rng.uniform(3.5, 6.0), -0.7, 1.0), 0, None) * np.clip(slow(0.55, -0.35, 1.0), 0, None)
    murmur += voice * syll
place(unit(murmur) * presence, (24.0, 31.0, 4.0), 0.020, ref=34, rolloff=0.7, wet=0.7, width=0.6)

hammer = np.zeros(N)
for at in (1.7, 2.35, 3.0, 6.25, 6.85, 7.45, 10.35, 10.98):
    e, t = env(0.5, 0.001, 0.09)
    ring = sum(a * np.sin(2 * math.pi * f * t) * np.exp(-t / d) for f, a, d in
               ((1180, 1.0, 0.11), (2710, 0.6, 0.06), (4630, 0.3, 0.03))) * np.minimum(1, t / 0.001)
    event(hammer, at, ring + 0.9 * filtered_burst(0.5, 200, 3000, 0.001, 0.012), rng.uniform(0.7, 1.0))
place(hammer * presence, (31.0, 47.0, 8.0), 0.045, ref=45, rolloff=0.8, wet=0.9)

# the bell strikes as the clapper meets each end of the swing modelled in the scene
bell = np.zeros(N)
t = np.arange(int(5.0 * SR)) / SR
partials = ((0.5, 0.45, 3.4), (1.0, 0.8, 2.4), (1.19, 0.65, 1.9), (1.5, 0.35, 1.3), (2.0, 1.0, 1.1), (2.51, 0.3, 0.7),
            (3.01, 0.22, 0.5), (4.17, 0.12, 0.3))
strike = sum(a * np.sin(2 * math.pi * 262.0 * r * t + rng.uniform(0, 6)) * np.exp(-t / d) * (1 + 0.12 * np.sin(2 * math.pi * rng.uniform(1, 4) * t))
             for r, a, d in partials) * np.minimum(1, t / 0.004)
k = 1
while 0.725 + 1.45 * k < DUR:
    at = 0.725 + 1.45 * k
    event(bell, at, strike, 1.0 if k % 2 else 0.8)
    k += 1
place(unit(bell) * presence, (41.5, 71.0, 27.0), 0.020, ref=70, rolloff=0.8, wet=0.8, width=0.7)

rooks = np.zeros(N)
for at in (5.6, 5.92, 8.45, 9.9, 10.16, 11.2):
    tt = np.arange(int(0.24 * SR)) / SR
    f0 = rng.uniform(430, 520) * (1 - 0.25 * tt / 0.24)
    ph = 2 * math.pi * np.cumsum(f0) / SR
    caw = np.tanh(3 * (np.sin(ph) + 0.6 * np.sin(2.02 * ph) + 0.5 * rng.standard_normal(len(tt)) * 0.5))
    caw = band(caw, 700, 2800) * np.sin(math.pi * tt / 0.24) ** 0.6
    event(rooks, at, caw, rng.uniform(0.6, 1.0))
place(rooks * presence, (36.0, 64.0, 32.0), 0.030, ref=60, rolloff=0.8, wet=0.7)

chirps = np.zeros(N)
for at in (0.9, 1.08, 2.55, 4.1, 8.9, 9.02):
    tt = np.arange(int(0.09 * SR)) / SR
    f0 = rng.uniform(3600, 5200)
    sound = np.sin(2 * math.pi * (f0 * tt + 9000 * tt * tt * rng.choice((-1, 1)))) * np.sin(math.pi * tt / 0.09) ** 2
    event(chirps, at, sound, rng.uniform(0.5, 1.0))
place(chirps, (-12.0, 14.0, 6.0), 0.016, ref=18, rolloff=0.8, wet=0.5)

# --- a short open-air tail on the distant things ----------------------------------------------
ir_len = int(1.6 * SR)
tt = np.arange(ir_len) / SR
for ch in (0, 1):
    ir = rng.standard_normal(ir_len) * np.exp(-tt / 0.42)
    ir[: int(0.035 * SR)] *= 0.1
    ir = np.fft.irfft(np.fft.rfft(ir) * (1 / np.sqrt(1 + (np.fft.rfftfreq(ir_len, 1 / SR) / 3200) ** 2)), ir_len)
    ir /= np.sqrt(np.sum(ir ** 2))
    n_fft = 1 << int(np.ceil(np.log2(N + ir_len)))
    mix[:, ch] += 0.55 * np.fft.irfft(np.fft.rfft(reverb_send[:, ch], n_fft) * np.fft.rfft(ir, n_fft), n_fft)[:N]

# --- master -----------------------------------------------------------------------------------
for ch in (0, 1):
    mix[:, ch] = band(mix[:, ch], 38, 15000)
fade = np.minimum(1, T / 0.35) * np.minimum(1, (DUR - T) / 0.55)
mix *= fade[:, None]
rms = np.sqrt(np.mean(mix ** 2))
mix *= 10 ** (-22.0 / 20) / rms
limit = 10 ** (-2.0 / 20)
knee = 0.5 * limit
over = np.abs(mix) > knee
mix[over] = np.sign(mix[over]) * (knee + (limit - knee) * np.tanh((np.abs(mix[over]) - knee) / (limit - knee)))

out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "out", "bellford_audio.wav")
os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
data = np.clip(mix + (rng.random(mix.shape) - rng.random(mix.shape)) / 32768.0, -1, 1)
with wave.open(out, "wb") as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes((data * 32767).astype("<i2").tobytes())
print("wrote", out, "peak dBFS", round(20 * math.log10(np.abs(mix).max()), 2), "rms dBFS",
      round(20 * math.log10(np.sqrt(np.mean(mix ** 2))), 2))

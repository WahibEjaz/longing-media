"""Original sound design for the reels, made from scratch with numpy (no samples, nothing to license).

- bed:    a soft low space hum under the whole reel
- swoosh: a short air sweep on every picture change
- riser:  a 1.6 s build-up that ends exactly on a reveal line
- impact: a deep hit on the first frame and on every reveal line ("hit": true in the script)

build_track(duration, events, voice_rms, voice_peak) returns a float32 mono track at 48 kHz.
"""
import numpy as np

SR = 48000
RNG = np.random.default_rng(7)


def _onepole_sweep(x, cut0, cut1, shape=None):
    """Low-pass filter whose cutoff glides from cut0 to cut1 Hz (or follows shape 0..1)."""
    n = len(x)
    k = np.linspace(0, 1, n) if shape is None else shape
    cut = cut0 * (cut1 / cut0) ** k
    a = 1 - np.exp(-2 * np.pi * cut / SR)
    y = np.empty(n, np.float32)
    acc = 0.0
    for i in range(n):
        acc += a[i] * (x[i] - acc)
        y[i] = acc
    return y


def _norm(x, peak=1.0):
    m = np.max(np.abs(x)) or 1.0
    return (x / m * peak).astype(np.float32)


def impact(dur=1.3):
    t = np.arange(int(SR * dur)) / SR
    f = 38 + 34 * np.exp(-t * 9)                       # pitch drops 72 -> 38 Hz
    boom = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 3.2)
    click = _onepole_sweep(RNG.standard_normal(len(t)).astype(np.float32), 3000, 300) * np.exp(-t * 60)
    tail = _onepole_sweep(RNG.standard_normal(len(t)).astype(np.float32), 900, 120) * np.exp(-t * 5) * 0.35
    return _norm(boom + 0.5 * click + tail)


def swoosh(dur=0.55):
    n = int(SR * dur)
    k = np.linspace(0, 1, n)
    shape = np.sin(np.pi * k)                          # cutoff opens then closes
    y = _onepole_sweep(RNG.standard_normal(n).astype(np.float32), 250, 5000, shape)
    env = np.sin(np.pi * k) ** 2
    return _norm(y * env)


def riser(dur=1.6):
    n = int(SR * dur)
    t = np.arange(n) / SR
    k = t / dur
    noise = _onepole_sweep(RNG.standard_normal(n).astype(np.float32), 200, 6000)
    f = 180 + 520 * k ** 2
    tone = np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.35
    env = k ** 2.2
    env[-int(SR * 0.03):] *= np.linspace(1, 0, int(SR * 0.03))   # cut clean into the hit
    return _norm((noise + tone) * env)


def bed(dur):
    n = int(SR * dur)
    t = np.arange(n) / SR
    lfo = 0.75 + 0.25 * np.sin(2 * np.pi * t / 7.0)
    drone = (np.sin(2 * np.pi * 55 * t) + 0.6 * np.sin(2 * np.pi * 82.4 * t + 1.1)
             + 0.35 * np.sin(2 * np.pi * 110.3 * t + 2.3)) * lfo
    air = _onepole_sweep(RNG.standard_normal(n).astype(np.float32), 400, 400) * 0.25
    y = drone + air
    fade_in, fade_out = int(SR * 1.0), int(SR * 1.2)
    y[:fade_in] *= np.linspace(0, 1, fade_in)
    y[-fade_out:] *= np.linspace(1, 0, fade_out)
    return (y / (np.sqrt(np.mean(y ** 2)) or 1)).astype(np.float32)   # RMS 1


def build_track(duration, events, voice_rms, voice_peak):
    """events: list of (kind, time_s). kind in impact / swoosh / riser_to (riser that ENDS at time)."""
    n = int(SR * duration)
    out = np.zeros(n, np.float32)
    out += bed(duration) * voice_rms * 10 ** (-21 / 20)
    sounds = {"impact": (impact(), voice_peak * 0.85), "swoosh": (swoosh(), voice_peak * 0.32),
              "riser_to": (riser(), voice_peak * 0.30)}
    for kind, at in events:
        snd, level = sounds[kind]
        start = int(SR * (at - (len(snd) / SR if kind == "riser_to" else 0)))
        if start < 0:
            snd, start = snd[-start:], 0
        end = min(n, start + len(snd))
        if end > start:
            out[start:end] += snd[: end - start] * level
    return out

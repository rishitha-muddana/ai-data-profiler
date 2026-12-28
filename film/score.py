"""The soundtrack, made from nothing but maths: a light groove, and small sounds placed on the film's own cues.

  python film/score.py out.wav
"""

import json
import sys
import wave
from pathlib import Path

import numpy as np

C = json.loads((Path(__file__).parent / "timeline.json").read_text())
RATE = 48_000
N = int(C["length"] * RATE)
rng = np.random.default_rng(7)
mix = np.zeros((N, 2))
echo = np.zeros((N, 2))


def hz(note):
    return 440 * 2 ** ((note - 69) / 12)


def span(seconds):
    return np.arange(int(seconds * RATE)) / RATE


def put(sound, when, volume, side=0.0, wet=0.25):
    """Add a sound at a time. side runs from -1 (left) to 1 (right)."""
    i = int(when * RATE)
    sound = sound[: max(0, N - i)]
    if i < 0 or not len(sound):
        return
    angle = (side + 1) * np.pi / 4
    both = np.stack([sound * np.cos(angle), sound * np.sin(angle)], 1) * volume
    mix[i : i + len(sound)] += both
    echo[i : i + len(sound)] += both * wet


def marimba(note, seconds=0.9):
    t, f = span(seconds), hz(note)
    return (np.sin(2 * np.pi * f * t) * np.exp(-t * 5) + 0.3 * np.sin(2 * np.pi * 3.93 * f * t) * np.exp(-t * 20)) * np.minimum(1, t * 600)


def bass(note, seconds=0.5):
    t, f = span(seconds), hz(note)
    return (np.sin(2 * np.pi * f * t) + 0.35 * np.sin(4 * np.pi * f * t)) * np.exp(-t * 6) * np.minimum(1, t * 300)


def pad(notes, seconds):
    t = span(seconds)
    swell = np.minimum(1, t / 0.7) * np.minimum(1, (seconds - t) / 0.9)
    return sum(np.sin(2 * np.pi * hz(n) * t + 0.6 * np.sin(1.3 * t + n)) for n in notes) * swell / len(notes)


def noise(seconds, soft):
    raw = rng.standard_normal(int(seconds * RATE))
    return raw - np.convolve(raw, np.ones(soft) / soft, "same")


def tick():
    return noise(0.03, 6) * np.exp(-span(0.03) * 150)


def shaker():
    return noise(0.07, 4) * np.exp(-span(0.07) * 60)


def thump():
    t = span(0.3)
    return np.sin(2 * np.pi * (52 + 70 * np.exp(-t * 32)) * t) * np.exp(-t * 14)


def printer(seconds):
    """A receipt coming out of a printer."""
    t = span(seconds)
    return noise(seconds, 10) * (0.5 + 0.5 * np.sign(np.sin(2 * np.pi * 27 * t))) * np.minimum(1, t * 40) * np.minimum(1, (seconds - t) * 20)


# The groove. It drops out for the "13 million rows" scene and again when the film owns up to its mistakes.
BEAT = 60 / 104
CHORDS = [(45, [57, 60, 64, 67]), (50, [57, 60, 65, 69]), (43, [55, 59, 62, 67]), (48, [55, 60, 64, 67])]
scenes = C["scenes"]
quiet = [(scenes[3] + 0.6, C["squash"] + 0.4), (scenes[6], scenes[7])]
for step in range(int((scenes[7] - 0.1) / (BEAT / 2))):
    t = step * BEAT / 2
    root, notes = CHORDS[int(t // (4 * BEAT)) % 4]
    s = step % 8
    hush = any(a <= t < b for a, b in quiet)
    if s in (0, 3, 5) and not hush:
        put(bass(root - 12 + (12 if s == 5 else 0)), t, 0.30, 0, 0.05)
    if s in (0, 2, 3, 6) and not hush:
        put(marimba(notes[(step * 3 + s) % 4] + 12), t, 0.17, 0.35 * (-1) ** step)
    if s in (0, 4) and t > scenes[1] and not hush:
        put(thump(), t, 0.34, 0, 0.02)
    if s % 2 and t > scenes[2] and not hush:
        put(shaker(), t, 0.05, 0.4)
for bar in range(int(scenes[7] / (4 * BEAT)) + 1):
    put(pad([n for n in CHORDS[bar % 4][1]], 4 * BEAT + 0.8), bar * 4 * BEAT, 0.09, 0, 0.5)

# Sounds on the picture.
put(printer(0.5), C["ride"] + 0.35, 0.10, 0.3)
put(printer(0.45), C["record"], 0.10, 0.5)
put(marimba(52, 1.2), C["zero"], 0.40, 0.4)
for i in range(44):
    put(tick(), C["flip"] + 0.25 + 1.4 * (i / 44), 0.14, -0.2 + i / 60)
for t in C["fields"]:
    put(tick(), t, 0.22)
put(marimba(76), C["join"] + 0.5, 0.26)
put(marimba(45, 1.3), C["stop"], 0.42)
put(marimba(46, 1.3), C["stop"] + 0.02, 0.34)
put(printer(2.4), C["rows"], 0.05)
put(thump(), C["squash"] + 0.6, 0.6)
for t, n in zip(C["facts"], (69, 72, 76)):
    put(marimba(n), t, 0.26)
put(marimba(79, 1.4), C["facts"][2] + 0.5, 0.24, 0, 0.6)
for i in range(30):
    put(tick(), C["answer"] + i * 0.095, 0.10, 0.3)
for i, n in enumerate((72, 76, 79)):
    put(marimba(n, 1.2), C["caught"] + i * 0.09, 0.26, 0, 0.6)
for times in (C["bars"], C["traps"]):
    for t, n in zip(times, (60, 64, 72)):
        put(marimba(n, 1.1), t + 0.35, 0.30, -0.2)
put(marimba(50, 1.6), C["missed"], 0.28, 0, 0.5)
put(marimba(53, 1.6), C["remember"], 0.28, 0, 0.5)
for i, n in enumerate((48, 55, 60, 64, 67, 72)):
    put(marimba(n, 2.6), C["name"] + 0.1 + i * 0.06, 0.28, -0.3 + i * 0.12, 0.7)
put(pad([48, 55, 60, 64], C["length"] - C["name"]), C["name"], 0.16, 0, 0.6)

# A small room, then fade the last second.
room = span(1.1)
tail = rng.standard_normal((len(room), 2)) * np.exp(-room * 6)[:, None]
tail /= np.sqrt((tail**2).sum(0))
size = 1 << (N + len(room)).bit_length()
for side in (0, 1):
    mix[:, side] += 0.8 * np.fft.irfft(np.fft.rfft(echo[:, side], size) * np.fft.rfft(tail[:, side], size), size)[:N]
fade = int(1.2 * RATE)
mix[-fade:] *= np.linspace(1, 0, fade)[:, None]
mix = np.tanh(1.3 * mix / np.abs(mix).max()) * 0.82

with wave.open(sys.argv[1], "wb") as f:
    f.setnchannels(2)
    f.setsampwidth(2)
    f.setframerate(RATE)
    f.writeframes((mix * 32767).astype("<i2").tobytes())

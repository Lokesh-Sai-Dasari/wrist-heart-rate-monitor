"""Reads the public recordings (WFDB files): wrist light sensor, wrist accelerometer, and heartbeats marked on a chest ECG."""
import os
import urllib.request
from dataclasses import dataclass

import numpy as np

URL = "https://physionet.org/files/wrist/1.0.0/"
RECORDS = ["s1_high_resistance_bike", "s1_low_resistance_bike", "s1_walk", "s2_high_resistance_bike", "s2_low_resistance_bike", "s2_walk",
           "s3_high_resistance_bike", "s3_low_resistance_bike", "s3_run", "s3_walk", "s4_run", "s5_low_resistance_bike", "s5_run",
           "s6_low_resistance_bike", "s6_run", "s6_walk", "s8_run", "s8_walk", "s9_walk"]
DEVICE_HZ = 32


@dataclass
class Recording:
    name: str
    ppg: np.ndarray      # light sensor, 32 samples a second
    accel: np.ndarray    # n x 3, same clock
    beats: np.ndarray    # seconds, from the ECG: the truth the estimate is compared with

    @property
    def person(self): return self.name.split("_")[0]

    @property
    def activity(self): return self.name.split("_")[-1]


def fetch(name, folder="data"):
    os.makedirs(folder, exist_ok=True)
    for ext in (".hea", ".dat", ".atr"):
        path = os.path.join(folder, name + ext)
        if not os.path.exists(path):
            urllib.request.urlretrieve(URL + name + ext, path + ".part")
            os.replace(path + ".part", path)
    return os.path.join(folder, name)


def read_beats(raw, hz):
    """MIT annotation format: 16-bit words, 6 bits of type and 10 bits of time since the last one."""
    w = np.frombuffer(raw, "<u2")
    t, i, out = 0, 0, []
    while i < len(w):
        kind, step = int(w[i]) >> 10, int(w[i]) & 1023
        i += 1
        if kind == 0 and step == 0:
            break
        if kind == 59:                      # a long gap: the next two words hold it, high half first
            t += (int(w[i]) << 16 | int(w[i + 1])) - (1 << 32 if w[i] >> 15 else 0)
            i += 2
        elif kind in (60, 61, 62):          # extra fields, no time
            pass
        elif kind == 63:                    # text, padded to whole words
            i += (step + 1) // 2
        else:
            t += step
            out.append(t / hz)
    return np.array(out)


def slow_down(x, factor):
    """Low-pass filter and keep every `factor`-th sample, as the device itself would."""
    n = np.arange(-4 * factor, 4 * factor + 1)
    h = np.sinc(n / factor) * np.hamming(len(n))
    h /= h.sum()
    pad = 4 * factor
    return np.convolve(np.pad(x, pad, mode="edge"), h, "valid")[::factor]


def load(name, folder="data"):
    base = fetch(name, folder)
    lines = open(base + ".hea").read().splitlines()
    _, channels, hz = lines[0].split()[:3]
    channels, hz = int(channels), int(hz)
    raw = np.fromfile(base + ".dat", "<i2").reshape(-1, channels).astype(float)
    fields = [l.split() for l in lines[1:1 + channels]]
    names = [f[-1] for f in fields]

    def channel(want):
        i = names.index(want)
        gain = float(fields[i][2].split("(")[0].split("/")[0])
        return slow_down(raw[:, i] / gain, hz // DEVICE_HZ)
    accel = np.stack([channel(f"wrist_low_noise_accelerometer_{a}") if f"wrist_low_noise_accelerometer_{a}" in names
                      else channel(f"wrist_wide_range_accelerometer_{a}") for a in "xyz"], axis=1)
    return Recording(name, channel("wrist_ppg"), accel, read_beats(open(base + ".atr", "rb").read(), hz))


def true_rate(beats, start, end):
    b = beats[(beats >= start) & (beats < end)]
    return 60 * (len(b) - 1) / (b[-1] - b[0]) if len(b) >= 4 and b[-1] - b[0] > (end - start) / 2 else np.nan

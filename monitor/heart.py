"""Heart rate from a wrist light sensor while the arm is moving.

Each heartbeat changes how much light the skin reflects, but so does every swing of the arm, often more strongly.
Three steps deal with that:
1. `remove_motion` fits the light signal as a mix of the arm's acceleration, slightly earlier and later copies included,
   and keeps only what the movement cannot explain.
2. `rhythms` measures how strong each possible heart rate is in what is left, counting its first overtone as well.
3. `Tracker` keeps a running belief about the rate, because a heart cannot jump by 40 beats in 2 seconds.
"""
import numpy as np

WINDOW, STEP, HZ = 8, 2, 32
GRID = np.arange(45, 201, 1.0)         # beats a minute
FFT = 4096
FREQ = np.fft.rfftfreq(FFT, 1 / HZ)
LAGS = range(-8, 9, 2)                 # samples; a quarter of a second each way


def clean(x):
    """Remove slow drift and fast noise, keeping 0.6 to 7 Hz (36 to 420 a minute, so overtones survive)."""
    t = np.vander(np.linspace(-1, 1, len(x)), 4)
    x = x - t @ np.linalg.lstsq(t, x, rcond=None)[0]
    s, f = np.fft.rfft(x), np.fft.rfftfreq(len(x), 1 / HZ)
    s[(f < .6) | (f > 7)] = 0
    return np.fft.irfft(s, len(x))


def fill(x):
    """Bridge samples from lost packets with straight lines."""
    ok, t = ~np.isnan(x), np.arange(len(x))
    return np.interp(t, t[ok], x[ok])


def limit(x):
    """Cut spikes at three typical deviations from the middle."""
    m = np.median(x)
    d = 3 * 1.48 * np.median(np.abs(x - m)) + 1e-9
    return np.clip(x, m - d, m + d)


def remove_motion(x, accel, ridge=0.05):
    moves = [clean(fill(accel[:, k])) for k in range(3)]
    c = np.column_stack([np.roll(m, lag) for m in moves for lag in LAGS])
    c = c / (c.std(axis=0) + 1e-9)
    return x - c @ np.linalg.solve(c.T @ c + ridge * len(x) * np.eye(c.shape[1]), c.T @ x)


def rhythms(ppg, accel=None):
    """Strength of each rate in GRID, or None when over 40% of the window was lost."""
    if np.isnan(ppg).mean() > 0.4:
        return None
    x = clean(limit(fill(ppg)))
    if accel is not None:
        x = remove_motion(x, accel)
    p = np.abs(np.fft.rfft(x * np.hanning(len(x)), FFT))
    s = np.interp(GRID / 60, FREQ, p) + 0.5 * np.interp(2 * GRID / 60, FREQ, p)
    return s / (s.max() + 1e-12)


class SimplePeak:
    """The baseline: the strongest rhythm in the last 8 seconds, whatever caused it."""

    def update(self, ppg, accel):
        s = rhythms(ppg)
        return (np.nan, 0.0) if s is None else (float(GRID[s.argmax()]), 1.0)


class Tracker:
    def __init__(self, sharp=1.5, drift=2.0, use_motion=True):
        self.sharp, self.use_motion = sharp, use_motion
        d = GRID[:, None] - GRID[None, :]
        self.move = np.exp(-0.5 * (d / drift) ** 2) + 1e-4     # small chance of any jump, so a wrong lock can be left
        self.move /= self.move.sum(axis=0)
        # People start from rest, so slow rates are more likely before any data has been seen.
        self.belief = np.exp(-0.5 * ((GRID - 85) / 25) ** 2)
        self.belief /= self.belief.sum()

    def update(self, ppg, accel):
        """Returns (beats a minute, confidence 0..1)."""
        self.belief = self.move @ self.belief
        s = rhythms(ppg, accel if self.use_motion else None)
        if s is not None:
            self.belief = self.belief * np.exp(self.sharp * (s - 1))
            self.belief /= self.belief.sum()
        i = int(self.belief.argmax())
        return float(GRID[i]), float(self.belief[max(0, i - 5):i + 6].sum())


class Stream:
    """Keeps the last 8 seconds and calls the estimator every 2 seconds."""

    def __init__(self, estimator):
        self.estimator, self.blocks = estimator, []

    def add(self, number, block):
        self.blocks = (self.blocks + [np.full((HZ, 4), np.nan) if block is None else block])[-WINDOW:]
        if len(self.blocks) < WINDOW or (number + 1 - WINDOW) % STEP:
            return None
        x = np.concatenate(self.blocks)
        rate, sure = self.estimator.update(x[:, 0], x[:, 1:])
        return number + 1 - WINDOW, rate, sure        # start second of the window

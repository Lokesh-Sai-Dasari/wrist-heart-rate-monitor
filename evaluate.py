"""python evaluate.py [--smoke]   Settings are chosen on people s1 to s3; the reported numbers come from s4 to s9."""
import argparse
import itertools
import json
import os
import time

import numpy as np

from monitor import heart, packets, recordings
from monitor.live import bad_radio, device_packets

TUNE = ("s1", "s2", "s3")


def estimate(rec, make, **radio):
    order, stream, rows = packets.Reorder(), heart.Stream(make()), []
    for p in bad_radio(device_packets(rec), **radio):
        for n, block in order.push(p):
            got = stream.add(n, block)
            if got:
                rows.append((got[1], recordings.true_rate(rec.beats, got[0], got[0] + heart.WINDOW), got[2]))
    r = np.array(rows)
    return r[~np.isnan(r[:, 1]) & ~np.isnan(r[:, 0])]


def score(parts):
    r = np.concatenate(parts)
    e = np.abs(r[:, 0] - r[:, 1])
    sure = r[:, 2] > .5
    return {"windows": len(r), "mean_error_bpm": round(float(e.mean()), 2), "within_5_bpm": round(float((e <= 5).mean()), 3),
            "sure_share": round(float(sure.mean()), 3), "mean_error_when_sure": round(float(e[sure].mean()), 2) if sure.any() else None}


ap = argparse.ArgumentParser()
ap.add_argument("--smoke", action="store_true")
a = ap.parse_args()
names = ["s1_walk", "s9_walk"] if a.smoke else recordings.RECORDS
recs = [recordings.load(n) for n in names]
tune, test = [r for r in recs if r.person in TUNE], [r for r in recs if r.person not in TUNE]
grid = [dict(sharp=1.5, drift=2.)] if a.smoke else [dict(sharp=s, drift=d) for s, d in itertools.product((.75, 1.5, 3., 6.), (1., 2., 4.))]
best = min(grid, key=lambda g: score([estimate(r, lambda: heart.Tracker(**g)) for r in tune])["mean_error_bpm"])
plain = min(grid, key=lambda g: score([estimate(r, lambda: heart.Tracker(**g, use_motion=False)) for r in tune])["mean_error_bpm"])
methods = {"strongest rhythm": heart.SimplePeak, "tracking only": lambda: heart.Tracker(**plain, use_motion=False), "tracking + motion": lambda: heart.Tracker(**best)}
out = {"settings": best, "settings_without_motion": plain, "test_people": sorted({r.person for r in test}), "test": {}, "tune": {}, "radio": {}, "by_recording": {}}
for m, make in methods.items():
    out["test"][m] = {"all": score([estimate(r, make) for r in test])}
    out["tune"][m] = score([estimate(r, make) for r in tune])
    for act in sorted({r.activity for r in test}):
        out["test"][m][act] = score([estimate(r, make) for r in test if r.activity == act])
for r in test:
    out["by_recording"][r.name] = score([estimate(r, methods["tracking + motion"])])["mean_error_bpm"]
for loss in (0, .05, .1, .2, .3):
    out["radio"][f"{loss:.0%} lost"] = score([estimate(r, methods["tracking + motion"], loss=loss, damage=.02 if loss else 0, swap=.05 if loss else 0, repeat=.02 if loss else 0, seed=s) for r in test for s in range(1 if a.smoke else 5)])
walks = [r for r in test if r.activity == "walk"]
for loss in (0, .05, .1, .2, .3):
    out["radio"][f"walking, {loss:.0%} lost"] = score([estimate(r, methods["tracking + motion"], loss=loss, damage=.02 if loss else 0, swap=.05 if loss else 0, repeat=.02 if loss else 0, seed=s) for r in walks for s in range(1 if a.smoke else 5)])
tr, x = heart.Tracker(**best), np.random.default_rng(0).normal(size=(256, 4))
t = time.perf_counter()
for _ in range(200):
    tr.update(x[:, 0], x[:, 1:])
out["ms_per_update"] = round((time.perf_counter() - t) * 5, 2)
os.makedirs("out", exist_ok=True)
json.dump(out, open("out/metrics.json", "w"), indent=1)
print(json.dumps(out, indent=1))

import asyncio
import struct

import numpy as np
import pytest

from monitor import heart, live, packets, recordings


def block(seed=0):
    return np.random.default_rng(seed).normal(size=(32, 4)) * [5, .1, 10, 1]


def test_a_packet_survives_the_trip():
    n, got = packets.decode(packets.encode(70000, block()))
    assert n == 70000 and np.allclose(got, block(), atol=1e-3 * 10)


def test_any_flipped_bit_is_noticed():
    p = packets.encode(3, block())
    for i in range(len(p)):
        bad = bytearray(p)
        bad[i] ^= 4
        assert packets.decode(bytes(bad)) is None
    assert packets.decode(b"") is None and packets.decode(p + b"x") is None


def test_packets_are_put_back_in_order_and_gaps_are_marked():
    p = [packets.encode(i, block(i)) for i in range(6)]
    r, out = packets.Reorder(patience=2), []
    for i in (0, 2, 1, 1, 4, 5):            # 1 is late and repeated, 3 never arrives
        out += r.push(p[i])
    assert [n for n, _ in out] == [0, 1, 2, 3, 4, 5]
    assert [n for n, b in out if b is None] == [3]
    assert (r.lost, r.repeated, r.damaged) == (1, 1, 0)


def signal(bpm, seconds, swing=0, arm=0.0, seed=0):
    t = np.arange(seconds * 32) / 32
    noise = np.random.default_rng(seed).normal(size=(len(t), 4)) * .05
    move = np.sin(2 * np.pi * swing / 60 * t)
    late = np.sin(2 * np.pi * swing / 60 * (t - .1))       # the light sensor feels the swing a moment later
    return np.column_stack([np.sin(2 * np.pi * bpm / 60 * t) + arm * late, move * arm, .3 * move * arm, 0 * t]) + noise


def follow(x, est):
    s, out = heart.Stream(est), []
    for i in range(len(x) // 32):
        got = s.add(i, x[i * 32:(i + 1) * 32])
        out += [got[1]] if got else []
    return out


def test_finds_a_clean_pulse():
    assert abs(follow(signal(72, 30), heart.Tracker())[-1] - 72) <= 2


def test_arm_swing_fools_the_simple_method_but_not_the_tracker():
    x = signal(90, 40, swing=150, arm=2.5)
    assert abs(follow(x, heart.SimplePeak())[-1] - 150) <= 3
    assert abs(follow(x, heart.Tracker())[-1] - 90) <= 3


def test_long_gap_gives_no_new_evidence():
    est = heart.Tracker()
    follow(signal(80, 30), est)
    sure = [est.update(np.full(256, np.nan), np.full((256, 3), np.nan))[1] for _ in range(20)]
    assert sure[-1] < sure[0]               # it becomes less certain instead of inventing a reading


def test_beat_times_are_read_from_the_annotation_format():
    raw = struct.pack("<6H", 1 << 10 | 100, 59 << 10, 0, 2000, 1 << 10 | 0, 1 << 10 | 256) + b"\0\0"
    assert recordings.read_beats(raw, 256) == pytest.approx([100 / 256, 2100 / 256, 2356 / 256])
    assert recordings.true_rate(np.arange(0, 10, .5), 0, 8) == pytest.approx(120)
    assert np.isnan(recordings.true_rate(np.array([1., 2.]), 0, 8))


def test_live_over_udp(monkeypatch):
    x = signal(100, 40)
    rec = recordings.Recording("s0_test", x[:, 0], x[:, 1:], np.arange(0, 40, .6))
    monkeypatch.setattr(recordings, "load", lambda name: rec)
    rows, order = asyncio.run(live.run("s0_test", loss=0, speed=2000, show=lambda s: None))
    assert len(rows) >= 15 and abs(rows[-1][1] - 100) <= 2 and order.damaged == 0

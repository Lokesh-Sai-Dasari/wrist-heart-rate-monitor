"""A device and a receiver talking over UDP on this computer.  python -m monitor.live s3_run --loss 0.1 --speed 60"""
import argparse
import asyncio

import numpy as np

from . import heart, packets, recordings


def device_packets(rec):
    x = np.column_stack([rec.ppg, rec.accel])
    return [packets.encode(i, x[i * 32:(i + 1) * 32]) for i in range(len(x) // 32)]


def bad_radio(data, loss=0.0, damage=0.0, swap=0.0, repeat=0.0, seed=0):
    """What a poor wireless link does to a list of packets."""
    rng, out = np.random.default_rng(seed), []
    for p in data:
        if rng.random() < loss:
            continue
        if rng.random() < damage:
            p = bytearray(p)
            p[rng.integers(len(p))] ^= 1 << rng.integers(8)
            p = bytes(p)
        out += [p, p] if rng.random() < repeat else [p]
    for i in range(len(out) - 1):
        if rng.random() < swap:
            out[i], out[i + 1] = out[i + 1], out[i]
    return out


class Receiver(asyncio.DatagramProtocol):
    def __init__(self, on_rate):
        self.order, self.stream, self.on_rate = packets.Reorder(), heart.Stream(heart.Tracker()), on_rate

    def datagram_received(self, data, addr):
        for number, block in self.order.push(data):
            got = self.stream.add(number, block)
            if got:
                self.on_rate(*got)


async def run(name, loss, speed, limit=None, show=print):
    rec = recordings.load(name)
    rows = []

    def on_rate(start, rate, sure):
        truth = recordings.true_rate(rec.beats, start, start + heart.WINDOW)
        rows.append((start, rate, truth, sure))
        show(f"{start + heart.WINDOW:4d} s   {rate:5.0f} bpm   chest sensor {truth:5.0f}   {'' if sure > .5 else 'not sure'}")
    loop = asyncio.get_running_loop()
    server, receiver = await loop.create_datagram_endpoint(lambda: Receiver(on_rate), local_addr=("127.0.0.1", 0))
    client, _ = await loop.create_datagram_endpoint(asyncio.DatagramProtocol, remote_addr=server.get_extra_info("sockname"))
    for p in bad_radio(device_packets(rec)[:limit], loss=loss):
        client.sendto(p)
        await asyncio.sleep(1 / speed)
    await asyncio.sleep(0.1)
    client.close(), server.close()
    return rows, receiver.order


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("record", choices=recordings.RECORDS)
    ap.add_argument("--loss", type=float, default=0.0)
    ap.add_argument("--speed", type=float, default=20, help="how many times faster than real time")
    a = ap.parse_args()
    asyncio.run(run(a.record, a.loss, a.speed))

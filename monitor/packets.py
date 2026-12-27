"""The radio link: one packet a second, with a number to spot gaps and a checksum to spot damage."""
import struct
import zlib

import numpy as np

SAMPLES = 32
HEAD = struct.Struct("<2sBI")          # marker, format version, packet number
BODY = struct.Struct("<4f128h")        # one scale per channel, then 32 samples x 4 channels
SIZE = HEAD.size + BODY.size + 4


def encode(number, block):
    """block: 32 x 4 (light sensor, accelerometer x, y, z). Each channel is sent as 16-bit numbers with its own scale."""
    scale = np.maximum(np.abs(block).max(axis=0), 1e-9) / 32767
    data = HEAD.pack(b"HR", 1, number) + BODY.pack(*scale, *np.round(block / scale).astype(int).ravel())
    return data + struct.pack("<I", zlib.crc32(data))


def decode(data):
    """(number, 32 x 4 block), or None when the packet is damaged or is something else."""
    if len(data) != SIZE or struct.unpack("<I", data[-4:])[0] != zlib.crc32(data[:-4]):
        return None
    marker, version, number = HEAD.unpack_from(data)
    if marker != b"HR" or version != 1:
        return None
    v = BODY.unpack_from(data, HEAD.size)
    return number, np.array(v[4:], float).reshape(SAMPLES, 4) * np.array(v[:4])


class Reorder:
    """Puts packets back in order. Waits for at most `patience` later packets, then gives the missing second up as None."""

    def __init__(self, patience=2):
        self.next, self.held, self.patience = 0, {}, patience
        self.lost = self.damaged = self.repeated = 0

    def push(self, data):
        got = decode(data)
        if got is None:
            self.damaged += 1
            return []
        n, block = got
        if n < self.next or n in self.held:
            self.repeated += 1
            return []
        self.held[n] = block
        out = []
        while self.next in self.held or (self.held and max(self.held) - self.next >= self.patience):
            block = self.held.pop(self.next, None)
            self.lost += block is None
            out.append((self.next, block))
            self.next += 1
        return out

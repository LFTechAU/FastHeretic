"""WAD writing and Doom picture (patch) encoding."""
import struct
import numpy as np


class Wad:
    def __init__(self):
        self.lumps = []          # (name, bytes)
        self.names = set()

    def add(self, name, data=b''):
        name = name.upper()[:8]   # the engine compares 8 characters
        self.lumps.append((name, bytes(data)))
        self.names.add(name)

    def has(self, name):
        return name.upper() in self.names

    def write(self, path, kind=b'IWAD'):
        body = bytearray()
        dirent = bytearray()
        pos = 12
        for name, data in self.lumps:
            dirent += struct.pack('<ii8s', pos if data else 0, len(data), name.encode())
            body += data
            pos += len(data)
        with open(path, 'wb') as f:
            f.write(kind + struct.pack('<ii', len(self.lumps), pos))
            f.write(body)
            f.write(dirent)


def patch(img, left=None, top=None, transparent=-1):
    """img: 2D uint8/int array of palette indices; pixels == transparent
    (or < 0) are holes. Returns Doom picture format bytes."""
    a = np.asarray(img, dtype=np.int32)
    h, w = a.shape
    if left is None:
        left = w // 2
    if top is None:
        top = h
    cols = []
    for x in range(w):
        col = bytearray()
        y = 0
        c = a[:, x]
        while y < h:
            if c[y] < 0 or c[y] == transparent:
                y += 1
                continue
            start = y
            while y < h and c[y] >= 0 and c[y] != transparent and y - start < 254:
                y += 1
            run = c[start:y]
            # posts above row 254 cannot be addressed in vanilla; clip
            if start > 254:
                continue
            col += bytes([start, len(run), 0]) + bytes(run.astype(np.uint8)) + b'\0'
        col += b'\xff'
        cols.append(bytes(col))
    head = struct.pack('<hhhh', w, h, left, top)
    offs = []
    pos = 8 + 4 * w
    for c in cols:
        offs.append(pos)
        pos += len(c)
    return head + struct.pack('<%di' % w, *offs) + b''.join(cols)


def flat(img):
    a = np.asarray(img, dtype=np.uint8)
    assert a.shape == (64, 64)
    return a.tobytes()


def raw(img):
    return np.asarray(img, dtype=np.uint8).tobytes()

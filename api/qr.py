"""Pure-Python QR Code encoder: byte mode, ECC level M, versions 1-25, mask selection.

No third-party libraries. Output is an inline SVG with a single <path>.
"""
from __future__ import annotations

from typing import List, Optional, Tuple

# version -> (ec codewords per block, [(block count, data codewords per block), ...])
_ECC_M = {
    1: (10, [(1, 16)]),
    2: (16, [(1, 28)]),
    3: (26, [(1, 44)]),
    4: (18, [(2, 32)]),
    5: (24, [(2, 43)]),
    6: (16, [(4, 27)]),
    7: (18, [(4, 31)]),
    8: (22, [(2, 38), (2, 39)]),
    9: (22, [(3, 36), (2, 37)]),
    10: (26, [(4, 43), (1, 44)]),
    11: (30, [(1, 50), (4, 51)]),
    12: (22, [(6, 36), (2, 37)]),
    13: (22, [(8, 37), (1, 38)]),
    14: (24, [(4, 40), (5, 41)]),
    15: (24, [(5, 41), (5, 42)]),
    16: (28, [(7, 45), (3, 46)]),
    17: (28, [(10, 46), (1, 47)]),
    18: (26, [(9, 43), (4, 44)]),
    19: (26, [(3, 44), (11, 45)]),
    20: (26, [(3, 41), (13, 42)]),
    21: (26, [(17, 42)]),
    22: (28, [(17, 46)]),
    23: (28, [(4, 47), (14, 48)]),
    24: (28, [(6, 45), (14, 46)]),
    25: (28, [(8, 47), (13, 48)]),
}


def _align_positions(version: int) -> List[int]:
    if version == 1:
        return []
    n = version // 7 + 2
    size = version * 4 + 17
    step = (version * 8 + n * 3 + 5) // (n * 4 - 4) * 2
    return [6] + [size - 7 - (n - 2 - i) * step for i in range(n - 1)]


_ALIGN = {v: _align_positions(v) for v in _ECC_M}
_FORMAT_ECC_M = 0  # 2-bit indicator for level M
MAX_VERSION = 25


def _data_capacity_bytes(version: int) -> int:
    data_cw = sum(c * d for c, d in _ECC_M[version][1])
    cc_bits = 8 if version <= 9 else 16
    return (data_cw * 8 - 4 - cc_bits) // 8


MAX_BYTES = _data_capacity_bytes(MAX_VERSION)


def _gf_mul(x: int, y: int) -> int:
    z = 0
    for i in range(7, -1, -1):
        z = (z << 1) ^ ((z >> 7) * 0x11D)
        z ^= ((y >> i) & 1) * x
    return z


def _rs_divisor(degree: int) -> List[int]:
    result = [0] * (degree - 1) + [1]
    root = 1
    for _ in range(degree):
        for j in range(degree):
            result[j] = _gf_mul(result[j], root)
            if j + 1 < degree:
                result[j] ^= result[j + 1]
        root = _gf_mul(root, 0x02)
    return result


def _rs_remainder(data: List[int], divisor: List[int]) -> List[int]:
    result = [0] * len(divisor)
    for b in data:
        factor = b ^ result.pop(0)
        result.append(0)
        for i, coef in enumerate(divisor):
            result[i] ^= _gf_mul(coef, factor)
    return result


def _bit(x: int, i: int) -> bool:
    return ((x >> i) & 1) != 0


def _build_codewords(data: bytes, version: int) -> List[int]:
    ec_len, groups = _ECC_M[version]
    data_cw = sum(c * d for c, d in groups)
    cc_bits = 8 if version <= 9 else 16
    bits: List[int] = []

    def put(val: int, n: int) -> None:
        for i in range(n - 1, -1, -1):
            bits.append((val >> i) & 1)

    put(0b0100, 4)
    put(len(data), cc_bits)
    for b in data:
        put(b, 8)
    cap = data_cw * 8
    put(0, min(4, cap - len(bits)))
    while len(bits) % 8:
        bits.append(0)
    cw = [int("".join(map(str, bits[i:i + 8])), 2) for i in range(0, len(bits), 8)]
    pad = 0xEC
    while len(cw) < data_cw:
        cw.append(pad)
        pad ^= 0xEC ^ 0x11

    blocks: List[List[int]] = []
    pos = 0
    for count, size in groups:
        for _ in range(count):
            blocks.append(cw[pos:pos + size])
            pos += size
    divisor = _rs_divisor(ec_len)
    ecs = [_rs_remainder(b, divisor) for b in blocks]
    out: List[int] = []
    for i in range(max(len(b) for b in blocks)):
        for b in blocks:
            if i < len(b):
                out.append(b[i])
    for i in range(ec_len):
        for e in ecs:
            out.append(e[i])
    return out


class _Matrix:
    def __init__(self, version: int):
        self.version = version
        self.size = version * 4 + 17
        self.mod = [[False] * self.size for _ in range(self.size)]
        self.fn = [[False] * self.size for _ in range(self.size)]
        self._draw_function_patterns()

    def _set_fn(self, x: int, y: int, dark: bool) -> None:
        self.mod[y][x] = dark
        self.fn[y][x] = True

    def _draw_function_patterns(self) -> None:
        n = self.size
        for i in range(n):
            self._set_fn(6, i, i % 2 == 0)
            self._set_fn(i, 6, i % 2 == 0)
        for cx, cy in ((3, 3), (n - 4, 3), (3, n - 4)):
            for dy in range(-4, 5):
                for dx in range(-4, 5):
                    xx, yy = cx + dx, cy + dy
                    if 0 <= xx < n and 0 <= yy < n:
                        dist = max(abs(dx), abs(dy))
                        self._set_fn(xx, yy, dist not in (2, 4))
        pos = _ALIGN[self.version]
        last = len(pos) - 1
        for i, py in enumerate(pos):
            for j, px in enumerate(pos):
                if (i == 0 and j == 0) or (i == 0 and j == last) or (i == last and j == 0):
                    continue
                for dy in range(-2, 3):
                    for dx in range(-2, 3):
                        self._set_fn(px + dx, py + dy, max(abs(dx), abs(dy)) != 1)
        self._draw_format(0)  # reserve
        self._draw_version()

    def _draw_format(self, mask: int) -> None:
        n = self.size
        data = _FORMAT_ECC_M << 3 | mask
        rem = data
        for _ in range(10):
            rem = (rem << 1) ^ ((rem >> 9) * 0x537)
        bits = (data << 10 | rem) ^ 0x5412
        for i in range(0, 6):
            self._set_fn(8, i, _bit(bits, i))
        self._set_fn(8, 7, _bit(bits, 6))
        self._set_fn(8, 8, _bit(bits, 7))
        self._set_fn(7, 8, _bit(bits, 8))
        for i in range(9, 15):
            self._set_fn(14 - i, 8, _bit(bits, i))
        for i in range(0, 8):
            self._set_fn(n - 1 - i, 8, _bit(bits, i))
        for i in range(8, 15):
            self._set_fn(8, n - 15 + i, _bit(bits, i))
        self._set_fn(8, n - 8, True)

    def _draw_version(self) -> None:
        if self.version < 7:
            return
        rem = self.version
        for _ in range(12):
            rem = (rem << 1) ^ ((rem >> 11) * 0x1F25)
        bits = self.version << 12 | rem
        for i in range(18):
            bit = _bit(bits, i)
            a, b = self.size - 11 + i % 3, i // 3
            self._set_fn(a, b, bit)
            self._set_fn(b, a, bit)

    def place_data(self, codewords: List[int]) -> None:
        n = self.size
        i = 0
        total = len(codewords) * 8
        right = n - 1
        while right >= 1:
            if right == 6:
                right = 5
            for vert in range(n):
                for j in range(2):
                    x = right - j
                    upward = ((right + 1) & 2) == 0
                    y = n - 1 - vert if upward else vert
                    if not self.fn[y][x] and i < total:
                        self.mod[y][x] = _bit(codewords[i >> 3], 7 - (i & 7))
                        i += 1
            right -= 2

    def apply_mask(self, mask: int) -> None:
        for y in range(self.size):
            for x in range(self.size):
                if self.fn[y][x]:
                    continue
                if mask == 0:
                    inv = (x + y) % 2 == 0
                elif mask == 1:
                    inv = y % 2 == 0
                elif mask == 2:
                    inv = x % 3 == 0
                elif mask == 3:
                    inv = (x + y) % 3 == 0
                elif mask == 4:
                    inv = (x // 3 + y // 2) % 2 == 0
                elif mask == 5:
                    inv = x * y % 2 + x * y % 3 == 0
                elif mask == 6:
                    inv = (x * y % 2 + x * y % 3) % 2 == 0
                else:
                    inv = ((x + y) % 2 + x * y % 3) % 2 == 0
                if inv:
                    self.mod[y][x] = not self.mod[y][x]

    def penalty(self) -> int:
        n = self.size
        m = self.mod
        score = 0
        lines = [row for row in m] + [[m[y][x] for y in range(n)] for x in range(n)]
        pats = ([True, False, True, True, True, False, True, False, False, False, False],
                [False, False, False, False, True, False, True, True, True, False, True])
        for line in lines:
            run = 1
            for i in range(1, n):
                if line[i] == line[i - 1]:
                    run += 1
                else:
                    if run >= 5:
                        score += 3 + run - 5
                    run = 1
            if run >= 5:
                score += 3 + run - 5
            for i in range(n - 10):
                seg = line[i:i + 11]
                if seg == pats[0] or seg == pats[1]:
                    score += 40
        for y in range(n - 1):
            for x in range(n - 1):
                c = m[y][x]
                if c == m[y][x + 1] == m[y + 1][x] == m[y + 1][x + 1]:
                    score += 3
        dark = sum(row.count(True) for row in m)
        total = n * n
        k = (abs(dark * 20 - total * 10) + total - 1) // total - 1
        return score + k * 10


def encode(data: bytes, mask: Optional[int] = None, version: Optional[int] = None) -> Tuple[int, List[List[bool]]]:
    """Return (version, module matrix). Raises ValueError if data exceeds version 25-M."""
    if len(data) > MAX_BYTES:
        raise ValueError(f"data too long for QR v{MAX_VERSION}-M ({len(data)} > {MAX_BYTES} bytes)")
    if version is None:
        version = next(v for v in range(1, MAX_VERSION + 1) if len(data) <= _data_capacity_bytes(v))
    elif len(data) > _data_capacity_bytes(version):
        raise ValueError("data too long for requested version")
    codewords = _build_codewords(data, version)
    best = None
    masks = [mask] if mask is not None else range(8)
    for mk in masks:
        q = _Matrix(version)
        q.place_data(codewords)
        q.apply_mask(mk)
        q._draw_format(mk)
        p = q.penalty()
        if best is None or p < best[0]:
            best = (p, q)
    return version, best[1].mod


def to_svg(data: str, border: int = 4, scale: int = 6) -> str:
    version, mod = encode(data.encode("utf-8"))
    n = len(mod)
    dim = n + border * 2
    cmds = []
    for y, row in enumerate(mod):
        x = 0
        while x < n:
            if row[x]:
                start = x
                while x < n and row[x]:
                    x += 1
                cmds.append(f"M{start + border} {y + border}h{x - start}v1h-{x - start}z")
            else:
                x += 1
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {dim} {dim}" '
        f'width="{dim * scale}" height="{dim * scale}" shape-rendering="crispEdges" '
        f'role="img" aria-label="QR code"><title>QR code</title>'
        f'<rect width="{dim}" height="{dim}" fill="#ffffff"/>'
        f'<path d="{"".join(cmds)}" fill="#000000"/></svg>'
    )

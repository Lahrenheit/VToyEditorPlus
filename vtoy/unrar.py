"""A small RAR reader in pure Python (no unrar needed): RAR 4.x (methods 2.9 / 3.x, LZ blocks and the standard
filters E8, E8E9, delta, RGB, audio) and RAR 5.x (LZ and its filters delta, E8, E8E9, ARM).  Stored files too, solid
archives too.  Not supported: encryption, multi-volume sets, RAR 1.5 / 2.0 compression, RAR 3 PPMd blocks.

    entries(path)              -> [Entry(name, size, is_dir, ...)]
    extract(path, outdir, only=None, progress=None)  -> [written paths]
    python tools/unrar_min.py archive.rar out/
"""
from __future__ import annotations

import os
import struct
import sys
import zlib
from dataclasses import dataclass
from typing import Callable, List, Optional


class RarError(Exception):
    pass


# ----------------------------------------------------------------------------------------------- bit input
class Bits:
    __slots__ = ("d", "p", "end")

    def __init__(self, data: bytes, start: int = 0, end: Optional[int] = None):
        self.end = len(data) if end is None else end
        self.d = bytes(data[start:self.end]) + b"\0" * 8
        self.end -= start
        self.p = 0                                       # bit position

    def get16(self) -> int:
        p = self.p
        b = p >> 3
        return (int.from_bytes(self.d[b:b + 3], "big") >> (8 - (p & 7))) & 0xFFFF

    def get32(self) -> int:
        p = self.p
        b = p >> 3
        return (int.from_bytes(self.d[b:b + 5], "big") >> (8 - (p & 7))) & 0xFFFFFFFF

    def add(self, n: int) -> None:
        self.p += n

    def bits(self, n: int) -> int:
        if n == 0:
            return 0
        v = self.get32() >> (32 - n)
        self.p += n
        return v

    def align(self) -> None:
        self.p = (self.p + 7) & ~7


def make_table(lengths) -> Optional[tuple]:
    """Canonical Huffman decode table (15 bit lookup): (symbols list, lengths list) indexed by the next 15 bits."""
    import numpy as np
    L = np.asarray(lengths, np.int64)
    sym_of = np.zeros(1 << 15, np.int64)
    len_of = np.zeros(1 << 15, np.int64)
    code = 0
    for ln in range(1, 16):
        syms = np.nonzero(L == ln)[0]
        for s in syms:
            lo = code << (15 - ln)
            hi = (code + 1) << (15 - ln)
            if hi > (1 << 15):
                break
            sym_of[lo:hi] = s
            len_of[lo:hi] = ln
            code += 1
        code <<= 1
    return sym_of.tolist(), len_of.tolist()


def decode(b: Bits, t) -> int:
    i = b.get16() >> 1
    n = t[1][i]
    if n == 0:
        raise RarError("bad Huffman code (damaged data)")
    b.p += n
    return t[0][i]


def read_bit_lengths(b: Bits) -> list:
    out = []
    while len(out) < 20:
        ln = b.bits(4)
        if ln == 15:
            z = b.bits(4)
            if z == 0:
                out.append(15)
            else:
                out += [0] * min(z + 2, 20 - len(out))
        else:
            out.append(ln)
    return out


def read_lengths(b: Bits, bd, size: int, old=None) -> list:
    t = []
    while len(t) < size:
        n = decode(b, bd)
        if n < 16:
            t.append(((n + old[len(t)]) & 15) if old is not None else n)
        elif n < 18:
            cnt = (b.bits(3) + 3) if n == 16 else (b.bits(7) + 11)
            if not t:
                raise RarError("bad table")
            t += [t[-1]] * min(cnt, size - len(t))
        else:
            cnt = (b.bits(3) + 3) if n == 18 else (b.bits(7) + 11)
            t += [0] * min(cnt, size - len(t))
    return t


def copy_match(out: bytearray, length: int, dist: int) -> None:
    n = len(out)
    if dist > n or dist <= 0:
        raise RarError("match before the start of the data (damaged or solid archive)")
    src = n - dist
    if dist >= length:
        out += out[src:src + length]
    else:
        chunk = out[src:n]
        reps, rest = divmod(length, dist)
        out += chunk * reps + chunk[:rest]


# ---------------------------------------------------------------------------------------- filters (shared)
def e8_filter(data: bytearray, start: int, length: int, file_offset: int, e9: bool, wrap: bool) -> None:
    size = 0x1000000
    end = start + length - 4
    p = start
    cur = 0
    while p < end:
        c = data[p]
        p += 1
        cur += 1
        if c == 0xE8 or (e9 and c == 0xE9):
            off = cur + file_offset
            if wrap:
                off %= size
            addr = struct.unpack_from("<I", data, p)[0]
            if addr & 0x80000000:
                if ((addr + off) & 0x80000000) == 0:
                    struct.pack_into("<I", data, p, (addr + size) & 0xFFFFFFFF)
            elif ((addr - size) & 0x80000000) != 0:
                struct.pack_into("<I", data, p, (addr - off) & 0xFFFFFFFF)
            p += 4
            cur += 4


def delta_filter(src: bytes, channels: int) -> bytearray:
    n = len(src)
    out = bytearray(n)
    sp = 0
    for ch in range(channels):
        prev = 0
        for i in range(ch, n, channels):
            prev = (prev - src[sp]) & 0xFF
            out[i] = prev
            sp += 1
    return out


def rgb_filter(src: bytes, width: int, pos_r: int) -> bytearray:
    n = len(src)
    out = bytearray(n)
    sp = 0
    for ch in range(3):
        prev = 0
        for i in range(ch, n, 3):
            if i >= width + 3:
                up = out[i - width]
                ul = out[i - width - 3]
                pred = prev + up - ul
                pa, pb, pc = abs(pred - prev), abs(pred - up), abs(pred - ul)
                if pa <= pb and pa <= pc:
                    pred = prev
                elif pb <= pc:
                    pred = up
                else:
                    pred = ul
            else:
                pred = prev
            prev = (pred - src[sp]) & 0xFF
            out[i] = prev
            sp += 1
    for i in range(pos_r, n - 2, 3):
        g = out[i + 1]
        out[i] = (out[i] + g) & 0xFF
        out[i + 2] = (out[i + 2] + g) & 0xFF
    return out


def audio_filter(src: bytes, channels: int) -> bytearray:
    n = len(src)
    out = bytearray(n)
    sp = 0

    def sb(x):
        x &= 0xFF
        return x - 256 if x > 127 else x
    for ch in range(channels):
        prev = prev_delta = 0
        dif = [0] * 7
        d1 = d2 = d3 = 0
        k1 = k2 = k3 = 0
        count = 0
        for i in range(ch, n, channels):
            d3 = d2
            d2 = prev_delta - d1
            d1 = prev_delta
            pred = ((8 * prev + k1 * d1 + k2 * d2 + k3 * d3) >> 3) & 0xFF
            cur = src[sp]
            sp += 1
            pred = (pred - cur) & 0xFF
            out[i] = pred
            prev_delta = sb(pred - prev)
            prev = pred
            d = sb(cur) << 3
            dif[0] += abs(d); dif[1] += abs(d - d1); dif[2] += abs(d + d1); dif[3] += abs(d - d2)
            dif[4] += abs(d + d2); dif[5] += abs(d - d3); dif[6] += abs(d + d3)
            if (count & 0x1F) == 0:
                m, k = dif[0], 0
                dif[0] = 0
                for j in range(1, 7):
                    if dif[j] < m:
                        m, k = dif[j], j
                    dif[j] = 0
                if k == 1 and k1 >= -16: k1 -= 1
                elif k == 2 and k1 < 16: k1 += 1
                elif k == 3 and k2 >= -16: k2 -= 1
                elif k == 4 and k2 < 16: k2 += 1
                elif k == 5 and k3 >= -16: k3 -= 1
                elif k == 6 and k3 < 16: k3 += 1
            count += 1
    return out


# ------------------------------------------------------------------------------------------------ RAR 2.9
LDECODE = [0, 1, 2, 3, 4, 5, 6, 7, 8, 10, 12, 14, 16, 20, 24, 28, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224]
LBITS = [0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 2, 2, 2, 2, 3, 3, 3, 3, 4, 4, 4, 4, 5, 5, 5, 5]
DBITS30, DDECODE30 = [], []
_d = 0
for _bits, _cnt in zip(range(19), [4] + [2] * 15 + [14, 0, 12]):
    for _ in range(_cnt):
        DDECODE30.append(_d); DBITS30.append(_bits); _d += 1 << _bits
SDDECODE = [0, 4, 8, 16, 32, 64, 128, 192]
SDBITS = [2, 2, 3, 4, 5, 6, 6, 6]
NC30, DC30, LDC30, RC30 = 299, 60, 17, 28
STD_FILTERS = {(53, 0xAD576887): "e8", (57, 0x3CD7E57E): "e8e9", (120, 0x3769893F): "itanium",
               (29, 0x0E06077D): "delta", (149, 0x1C2C5DC8): "rgb", (216, 0xBC85E701): "audio"}


def _vm_data(b: Bits) -> int:
    d = b.get16()
    k = d & 0xC000
    if k == 0:
        b.add(6)
        return (d >> 10) & 15
    if k == 0x4000:
        if (d & 0x3C00) == 0:
            b.add(14)
            return 0xFFFFFF00 | ((d >> 2) & 0xFF)
        b.add(10)
        return (d >> 6) & 0xFF
    if k == 0x8000:
        b.add(2)
        v = b.get16()
        b.add(16)
        return v
    b.add(2)
    v = b.get16() << 16
    b.add(16)
    v |= b.get16()
    b.add(16)
    return v


class Unpack29:
    def __init__(self):
        self.out = bytearray()
        self.old_table = [0] * (NC30 + DC30 + LDC30 + RC30)
        self.tables = None
        self.old_dist = [0, 0, 0, 0]
        self.last_length = 0
        self.prev_low = 0
        self.low_rep = 0
        self.filters = []                 # programs: {"type", "last_len"}
        self.stack = []                   # pending: (start, length, type, regs)
        self.last_filter = 0
        self.done_filters = []

    def read_tables(self, b: Bits) -> None:
        b.align()
        bf = b.get16()
        if bf & 0x8000:
            raise RarError("this RAR uses PPMd compression (not supported: repack it as ZIP or 7z)")
        self.prev_low = 0
        self.low_rep = 0
        if not bf & 0x4000:
            self.old_table = [0] * len(self.old_table)
        b.add(2)
        bd = make_table(read_bit_lengths(b))
        t = read_lengths(b, bd, NC30 + DC30 + LDC30 + RC30, self.old_table)
        self.old_table = t
        self.tables = (make_table(t[:NC30]), make_table(t[NC30:NC30 + DC30]),
                       make_table(t[NC30 + DC30:NC30 + DC30 + LDC30]), make_table(t[NC30 + DC30 + LDC30:]))

    def read_vm_code(self, b: Bits) -> None:
        first = b.bits(8)
        length = (first & 7) + 1
        if length == 7:
            length = b.bits(8) + 7
        elif length == 8:
            length = b.bits(16)
        code = bytes(b.bits(8) for _ in range(length))
        self.add_vm_code(first, code)

    def add_vm_code(self, first: int, code: bytes) -> None:
        v = Bits(code)
        if first & 0x80:
            pos = _vm_data(v)
            if pos == 0:
                self.filters = []
                self.stack = [s for s in self.stack]
            else:
                pos -= 1
        else:
            pos = self.last_filter
        if pos > len(self.filters):
            raise RarError("bad filter")
        self.last_filter = pos
        new = pos == len(self.filters)
        if new:
            self.filters.append({"type": None, "last_len": 0})
        flt = self.filters[pos]
        start = _vm_data(v)
        if first & 0x40:
            start += 258
        start = (start + len(self.out)) & 0xFFFFFFFF
        if first & 0x20:
            length = _vm_data(v)
            flt["last_len"] = length
        else:
            length = flt["last_len"]
        regs = [0] * 7
        regs[4] = length
        if first & 0x10:
            mask = v.get16() >> 9
            v.add(7)
            for i in range(7):
                if mask & (1 << i):
                    regs[i] = _vm_data(v)
        if new:
            size = _vm_data(v)
            if size == 0 or size >= 0x10000:
                raise RarError("bad filter code")
            prg = bytes(v.bits(8) for _ in range(size))
            key = (size, zlib.crc32(prg) & 0xFFFFFFFF)
            flt["type"] = STD_FILTERS.get(key, "unknown")
        if first & 8:
            size = _vm_data(v)
            for _ in range(min(size, 0x2000)):
                v.bits(8)
        self.done_filters.append((start, length, flt["type"], regs))

    def end_of_block(self, b: Bits) -> bool:
        """True: the file ends here."""
        bf = b.get16()
        if bf & 0x8000:
            new_table, new_file = True, False
            b.add(1)
        else:
            new_file = True
            new_table = bool(bf & 0x4000)
            b.add(2)
        if new_file:
            return True
        if new_table:
            self.read_tables(b)
        return False

    def unpack(self, data: bytes, size: int, solid: bool, progress=None) -> bytes:
        b = Bits(data)
        base = len(self.out)
        self.done_filters = []
        if not solid or self.tables is None:
            self.read_tables(b)
        out = self.out
        ld, dd, ldd, rd = self.tables
        target = base + size
        od = self.old_dist
        nxt = 1 << 20
        while len(out) < target:
            if b.p >> 3 > b.end + 4:
                raise RarError("data ended too early")
            i = b.get16() >> 1
            n = ld[1][i]
            if n == 0:
                raise RarError("bad Huffman code (damaged data)")
            b.p += n
            num = ld[0][i]
            if num < 256:
                out.append(num)
                continue
            if num >= 271:
                num -= 271
                length = LDECODE[num] + 3
                bits = LBITS[num]
                if bits:
                    length += b.bits(bits)
                dn = decode(b, dd)
                dist = DDECODE30[dn] + 1
                bits = DBITS30[dn]
                if bits:
                    if dn > 9:
                        if bits > 4:
                            dist += b.bits(bits - 4) << 4
                        if self.low_rep > 0:
                            self.low_rep -= 1
                            dist += self.prev_low
                        else:
                            low = decode(b, ldd)
                            if low == 16:
                                self.low_rep = 15
                                dist += self.prev_low
                            else:
                                dist += low
                                self.prev_low = low
                    else:
                        dist += b.bits(bits)
                if dist >= 0x2000:
                    length += 1
                    if dist >= 0x40000:
                        length += 1
                od[3], od[2], od[1], od[0] = od[2], od[1], od[0], dist
                self.last_length = length
                copy_match(out, length, dist)
            elif num == 256:
                if self.end_of_block(b):
                    break
                ld, dd, ldd, rd = self.tables
            elif num == 257:
                self.read_vm_code(b)
            elif num == 258:
                if self.last_length:
                    copy_match(out, self.last_length, od[0])
            elif num < 263:
                k = num - 259
                dist = od[k]
                for j in range(k, 0, -1):
                    od[j] = od[j - 1]
                od[0] = dist
                ln = decode(b, rd)
                length = LDECODE[ln] + 2
                bits = LBITS[ln]
                if bits:
                    length += b.bits(bits)
                self.last_length = length
                copy_match(out, length, dist)
            else:
                k = num - 263
                dist = SDDECODE[k] + 1
                bits = SDBITS[k]
                if bits:
                    dist += b.bits(bits)
                od[3], od[2], od[1], od[0] = od[2], od[1], od[0], dist
                self.last_length = 2
                copy_match(out, 2, dist)
            if progress is not None and len(out) - base > nxt:
                nxt += 1 << 20
                progress((len(out) - base) / max(size, 1))
        raw = bytes(out[base:target])
        return self.apply_filters(raw, base)

    def apply_filters(self, raw: bytes, base: int) -> bytes:
        if not self.done_filters:
            return raw
        res = bytearray(raw)
        for start, length, kind, regs in self.done_filters:
            s = start - base
            if s < 0 or s + length > len(res) or length <= 0:
                continue
            block = bytes(res[s:s + length])
            if kind in ("e8", "e8e9"):
                tmp = bytearray(block)
                e8_filter(tmp, 0, length, s, kind == "e8e9", False)
                res[s:s + length] = tmp
            elif kind == "delta":
                res[s:s + length] = delta_filter(block, regs[0])
            elif kind == "rgb":
                res[s:s + length] = rgb_filter(block, regs[0] - 3, regs[1])
            elif kind == "audio":
                res[s:s + length] = audio_filter(block, regs[0])
            else:
                raise RarError(f"RAR filter '{kind}' is not supported")
        return bytes(res)


# ------------------------------------------------------------------------------------------------ RAR 5
NC5, DC5, LDC5, RC5 = 306, 64, 16, 44


def _slot_length(b: Bits, slot: int) -> int:
    if slot < 8:
        return 2 + slot
    lb = slot // 4 - 1
    return 2 + ((4 | (slot & 3)) << lb) + b.bits(lb)


class Unpack50:
    def __init__(self, dist_slots: int = DC5):
        self.out = bytearray()
        self.dc = dist_slots
        self.tables = None
        self.old_dist = [0, 0, 0, 0]
        self.last_length = 0

    def _block_header(self, b: Bits):
        b.align()
        flags = b.bits(8)
        nbytes = ((flags >> 3) & 3) + 1
        if nbytes == 4:
            raise RarError("bad block header")
        check = b.bits(8)
        size = 0
        for i in range(nbytes):
            size += b.bits(8) << (8 * i)
        if check != (0x5A ^ flags ^ size ^ (size >> 8) ^ (size >> 16)) & 0xFF:
            raise RarError("bad block checksum (damaged data)")
        start = b.p >> 3
        return {"start": start, "size": size, "bitsize": (flags & 7) + 1, "last": bool(flags & 0x40),
                "table": bool(flags & 0x80)}

    def _tables(self, b: Bits) -> None:
        bd = make_table(read_bit_lengths(b))
        t = read_lengths(b, bd, NC5 + self.dc + LDC5 + RC5)
        a, c = NC5, NC5 + self.dc
        self.tables = (make_table(t[:a]), make_table(t[a:c]), make_table(t[c:c + LDC5]), make_table(t[c + LDC5:]))

    def unpack(self, data: bytes, size: int, solid: bool, progress=None) -> bytes:
        b = Bits(data)
        out = self.out
        base = len(out)
        target = base + size
        filters = []
        hdr = self._block_header(b)
        if hdr["table"]:
            self._tables(b)
        if self.tables is None:
            raise RarError("no Huffman tables")
        ld, dd, ldd, rd = self.tables
        od = self.old_dist
        nxt = 1 << 20

        def block_over():
            last = hdr["start"] + hdr["size"] - 1
            byte, bit = b.p >> 3, b.p & 7
            return byte > last or (byte == last and bit >= hdr["bitsize"])
        while len(out) < target:
            if block_over():
                if hdr["last"]:
                    break
                hdr = self._block_header(b)
                if hdr["table"]:
                    self._tables(b)
                    ld, dd, ldd, rd = self.tables
                continue
            i = b.get16() >> 1
            n = ld[1][i]
            if n == 0:
                raise RarError("bad Huffman code (damaged data)")
            b.p += n
            num = ld[0][i]
            if num < 256:
                out.append(num)
                continue
            if num >= 262:
                length = _slot_length(b, num - 262)
                ds = decode(b, dd)
                if ds < 4:
                    dbits, dist = 0, 1 + ds
                else:
                    dbits = ds // 2 - 1
                    dist = 1 + ((2 | (ds & 1)) << dbits)
                if dbits:
                    if dbits >= 4:
                        if dbits > 4:
                            dist += b.bits(dbits - 4) << 4
                        dist += decode(b, ldd)
                    else:
                        dist += b.bits(dbits)
                if dist > 0x100:
                    length += 1
                    if dist > 0x2000:
                        length += 1
                        if dist > 0x40000:
                            length += 1
                od[3], od[2], od[1], od[0] = od[2], od[1], od[0], dist
                self.last_length = length
                copy_match(out, length, dist)
            elif num == 256:
                def fdata():
                    cnt = b.bits(2) + 1
                    v = 0
                    for k in range(cnt):
                        v += b.bits(8) << (8 * k)
                    return v
                fs = fdata()
                fl = fdata()
                ft = b.bits(3)
                ch = b.bits(5) + 1 if ft == 0 else 0
                filters.append((len(out) + fs, fl, ft, ch))
            elif num == 257:
                if self.last_length:
                    copy_match(out, self.last_length, od[0])
            else:
                k = num - 258
                dist = od[k]
                for j in range(k, 0, -1):
                    od[j] = od[j - 1]
                od[0] = dist
                length = _slot_length(b, decode(b, rd))
                self.last_length = length
                copy_match(out, length, dist)
            if progress is not None and len(out) - base > nxt:
                nxt += 1 << 20
                progress((len(out) - base) / max(size, 1))
        res = bytearray(out[base:target])
        for start, length, ft, ch in filters:
            s = start - base
            if s < 0 or length <= 0 or s + length > len(res):
                continue
            if ft == 0:
                res[s:s + length] = delta_filter(bytes(res[s:s + length]), ch)
            elif ft in (1, 2):
                tmp = bytearray(res[s:s + length])
                e8_filter(tmp, 0, length, s, ft == 2, True)
                res[s:s + length] = tmp
            elif ft == 3:                                 # ARM BL
                for p in range(s, s + length - 3, 4):
                    if res[p + 3] == 0xEB:
                        off = res[p] | (res[p + 1] << 8) | (res[p + 2] << 16)
                        off = (off - (p - s + s) // 4) & 0xFFFFFF
                        res[p], res[p + 1], res[p + 2] = off & 255, (off >> 8) & 255, off >> 16
            else:
                raise RarError(f"RAR5 filter {ft} is not supported")
        return bytes(res)


# ------------------------------------------------------------------------------------------------ archives
@dataclass
class Entry:
    name: str
    size: int
    packed: int
    is_dir: bool
    offset: int                 # where its packed data starts
    method: int                 # 0 stored, else compressed
    version: int                # 29 (RAR 2.9 / 3.x), 50 (RAR 5), 20 ...
    solid: bool
    crc: Optional[int]
    encrypted: bool = False


def _vint(d: bytes, p: int):
    v = s = 0
    while True:
        c = d[p]
        p += 1
        v |= (c & 0x7F) << s
        s += 7
        if not c & 0x80:
            return v, p


def entries(path: str) -> List[Entry]:
    with open(path, "rb") as f:
        d = f.read()
    if d[:7] == b"Rar!\x1a\x07\x00":
        return _entries4(d)
    if d[:8] == b"Rar!\x1a\x07\x01\x00":
        return _entries5(d)
    raise RarError("not a RAR archive")


def _entries4(d: bytes) -> List[Entry]:
    out = []
    p = 7
    while p + 7 <= len(d):
        _crc, typ, flags, size = struct.unpack_from("<HBHH", d, p)
        if size < 7:
            break
        add = 0
        if typ == 0x73 and flags & 0x80:
            raise RarError("encrypted RAR headers are not supported")
        if typ == 0x74:
            packed, unp, _host, fcrc, _t, ver, method, nsize, _attr = struct.unpack_from("<IIBIIBBHI", d, p + 7)
            off = 32
            if flags & 0x100:
                hp, hu = struct.unpack_from("<II", d, p + 32)
                packed |= hp << 32; unp |= hu << 32; off = 40
            raw = d[p + off:p + off + nsize]
            if flags & 0x200 and b"\0" in raw:
                raw = raw.split(b"\0")[0]
            name = raw.decode("utf-8", "replace") if flags & 0x200 else raw.decode("cp437", "replace")
            out.append(Entry(name.replace("\\", "/"), unp, packed, (flags & 0xE0) == 0xE0, p + size, method - 0x30, ver,
                             bool(flags & 0x10), fcrc, bool(flags & 4)))
            add = packed
        elif flags & 0x8000:
            add = struct.unpack_from("<I", d, p + 7)[0]
        if typ == 0x7B:
            break
        p += size + add
    return out


def _entries5(d: bytes) -> List[Entry]:
    out = []
    p = 8
    while p + 4 < len(d):
        hsize, q = _vint(d, p + 4)
        hstart = q
        htype, q = _vint(d, q)
        hflags, q = _vint(d, q)
        extra = data = 0
        if hflags & 1:
            extra, q = _vint(d, q)
        if hflags & 2:
            data, q = _vint(d, q)
        if htype == 4:
            raise RarError("encrypted RAR archives are not supported")
        if htype == 2:
            fflags, q = _vint(d, q)
            usize, q = _vint(d, q)
            _attr, q = _vint(d, q)
            if fflags & 2:
                q += 4
            crc = None
            if fflags & 4:
                crc = struct.unpack_from("<I", d, q)[0]
                q += 4
            comp, q = _vint(d, q)
            _host, q = _vint(d, q)
            nlen, q = _vint(d, q)
            name = d[q:q + nlen].decode("utf-8", "replace")
            enc = False
            if extra:                                   # extra records: encryption = type 1
                e = hstart + hsize - extra
                while e < hstart + hsize:
                    rs, e2 = _vint(d, e)
                    rt, _ = _vint(d, e2)
                    if rt == 1:
                        enc = True
                    e = e2 + rs
            out.append(Entry(name, usize, data, bool(fflags & 1), hstart + hsize, (comp >> 7) & 7, 50 + (comp & 0x3F),
                             bool((comp >> 6) & 1), crc, enc))
        if htype == 5:
            break
        p = hstart + hsize + data
    return out


def read_all(path: str, only=None, progress: Optional[Callable[[float, str], None]] = None):
    """Yields (entry, bytes) of every file (``only``: names wanted, matched without case; the files a solid archive
    needs before them are decoded too)."""
    with open(path, "rb") as f:
        d = f.read()
    ents = entries(path)
    files = [e for e in ents if not e.is_dir]
    total = sum(e.size for e in files) or 1
    done = 0
    want = None if only is None else {n.lower().replace("\\", "/") for n in only}
    dec4 = dec5 = None
    for e in files:
        if e.encrypted:
            raise RarError(f"{e.name}: encrypted")
        raw = d[e.offset:e.offset + e.packed]
        needed = want is None or e.name.lower() in want
        if e.method == 0:
            data = raw[:e.size]
        elif e.version >= 50:
            if not e.solid or dec5 is None:
                dec5 = Unpack50(DC5 if e.version == 50 else 80)
            if not needed and not any(x.solid for x in files[files.index(e) + 1:]):
                done += e.size
                continue
            data = dec5.unpack(raw, e.size, e.solid,
                               None if progress is None else (lambda f, e=e, b=done: progress((b + f * e.size) / total, e.name)))
            if len(dec5.out) > (64 << 20) and not any(x.solid for x in files[files.index(e) + 1:]):
                dec5.out = bytearray()
        elif e.version in (29, 36):
            if not e.solid or dec4 is None:
                dec4 = Unpack29()
            if not needed and not any(x.solid for x in files[files.index(e) + 1:]):
                done += e.size
                continue
            data = dec4.unpack(raw, e.size, e.solid,
                               None if progress is None else (lambda f, e=e, b=done: progress((b + f * e.size) / total, e.name)))
        else:
            raise RarError(f"{e.name}: RAR {e.version / 10:.1f} compression is not supported")
        if e.crc is not None and (zlib.crc32(data) & 0xFFFFFFFF) != e.crc:
            raise RarError(f"{e.name}: CRC error (the archive is damaged, or a part of the RAR format is not supported)")
        done += e.size
        if needed:
            yield e, data
    if progress is not None:
        progress(1.0, "")


def extract(path: str, outdir: str, only=None, progress=None) -> List[str]:
    written = []
    root = os.path.abspath(outdir)
    for e in entries(path):
        if e.is_dir:
            os.makedirs(os.path.join(root, *[x for x in e.name.split("/") if x not in ("", ".", "..")]), exist_ok=True)
    for e, data in read_all(path, only, progress):
        parts = [x for x in e.name.split("/") if x not in ("", ".", "..")]
        dst = os.path.join(root, *parts)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        with open(dst, "wb") as f:
            f.write(data)
        written.append(dst)
    return written


if __name__ == "__main__":
    for p in extract(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "."):
        print(p)

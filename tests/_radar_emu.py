"""Run the minimap code of a patched mp_Radar.dll in unicorn with stub imports, then draw its sprites."""
import math, struct, sys
import numpy as np
import pefile
from unicorn import *
from unicorn.x86_const import *
from vtoy import minimap_code as mc

W, H = 1920, 1080
BASE = 0x10000000
STUB = 0x01000000
HEAP = 0x02000000
STK = 0x03000000


class Emu:
    def __init__(self, dll_path, textures):
        pe = pefile.PE(dll_path)
        img = bytearray(pe.get_memory_mapped_image())
        self.mu = mu = Uc(UC_ARCH_X86, UC_MODE_32)
        mu.mem_map(BASE, (len(img) + 0xfff) & ~0xfff)
        self.iat = {}
        names = {"?ObjectByName@@YAPBVCObject@@AAVCString@@@Z": "obj", "?ActorGetPosition@@YAAAUvtVector@@H@Z": "pos",
                 "?ActorGetDirectionVector@@YA?AUvtVector@@H@Z": "dir", "?AddSprite@@YAHABVCString@@HHHHHMMMM@Z": "add",
                 "?RemoveSprite@@YAXH@Z": "rem", "?ConvertPixelToRender@@YAXHHAAH0HH@Z": "conv"}
        mu.mem_map(STUB, 0x10000)
        self.stubs = {}
        k = 0
        for e in pe.DIRECTORY_ENTRY_IMPORT:
            for i in e.imports:
                a = STUB + 0x10 * k
                k += 1
                struct.pack_into("<I", img, i.address - BASE, a)
                mu.mem_write(a, b"\xc3")
                self.stubs[a] = names.get((i.name or b"").decode(), (i.name or b"?").decode())
        mu.mem_write(BASE, bytes(img))
        mu.mem_map(HEAP, 0x100000)
        mu.mem_map(STK, 0x100000)
        self.heap = HEAP + 0x1000
        self.sprites = []
        self.textures = textures
        mu.hook_add(UC_HOOK_CODE, self.hook, begin=STUB, end=STUB + 0x10000)
        self.player = (0.0, 0.0, 0.0)
        self.dir = (0.0, 0.0, 1.0)
        # the Radar
        self.radar = self.alloc(0x100)
        name = self.alloc(16)
        mu.mem_write(name, b"Torrente\0")
        mu.mem_write(self.radar + 0x44, struct.pack("<II", name, 9))
        self.circle = self.sprite("RADAR-CIRCULO.tex", 12, 9, 290, 218, 9)
        self.arrow = self.sprite("RADAR-FLECHA.tex", 132, 99, 50, 38, 8)
        self.dots = [self.sprite("RADAR-PUNTO.tex", 0, 0, 19, 14, 8) for _ in range(2)]
        mu.mem_write(self.radar + 0x74, struct.pack("<II", self.circle, self.arrow))
        mu.mem_write(self.radar + 0x90, struct.pack("<II", *self.dots))
        mu.mem_write(self.radar + 0x98, b"\x01")
        self.pobj = self.alloc(0x100)
        mu.mem_write(self.pobj + 0xa0, struct.pack("<I", 7))
        self.pvec = self.alloc(16)

    def alloc(self, n):
        a = self.heap
        self.heap += (n + 15) & ~15
        return a

    def sprite(self, tex, x, y, w, h, prio, uv=(0, 0, 1, 1)):
        p = self.alloc(0x118)
        o = bytearray(0x118)
        struct.pack_into("<iiiii", o, 0x20, x, y, w, h, prio)
        struct.pack_into("<I", o, 0x34, 0xffffffff)
        struct.pack_into("<f", o, 0x38, 0.0)
        struct.pack_into("<ffff", o, 0x3c, *uv)
        o[0x1c] = 1
        self.mu.mem_write(p, bytes(o))
        self.sprites.append((p, tex))
        return p

    def arg(self, i):
        sp = self.mu.reg_read(UC_X86_REG_ESP)
        return struct.unpack("<I", self.mu.mem_read(sp + 4 + 4 * i, 4))[0]

    def farg(self, i):
        sp = self.mu.reg_read(UC_X86_REG_ESP)
        return struct.unpack("<f", self.mu.mem_read(sp + 4 + 4 * i, 4))[0]

    def hook(self, mu, addr, size, _ud):
        what = self.stubs.get(addr)
        if what == "obj":
            mu.reg_write(UC_X86_REG_EAX, self.pobj)
        elif what == "pos":
            mu.mem_write(self.pvec, struct.pack("<fff", *self.player))
            mu.reg_write(UC_X86_REG_EAX, self.pvec)
        elif what == "dir":
            out = self.arg(0)
            mu.mem_write(out, struct.pack("<fff", *self.dir))
            mu.reg_write(UC_X86_REG_EAX, out)
        elif what == "add":
            cs = self.arg(0)
            ptr, n = struct.unpack("<II", mu.mem_read(cs, 8))
            tex = bytes(mu.mem_read(ptr, n)).split(b"\0")[0].decode()
            x, y, w, h, prio = (struct.unpack("<i", struct.pack("<I", self.arg(i)))[0] for i in range(1, 6))
            uv = tuple(self.farg(i) for i in range(6, 10))
            mu.reg_write(UC_X86_REG_EAX, self.sprite(tex, x, y, w, h, prio, uv))
        elif what == "rem":
            p = self.arg(0)
            self.sprites = [s for s in self.sprites if s[0] != p]
        elif what == "conv":
            x, y, ox, oy, w, h = (self.arg(i) for i in range(6))
            mu.mem_write(ox, struct.pack("<i", x * W // w))
            mu.mem_write(oy, struct.pack("<i", y * H // h))
        else:
            raise RuntimeError(f"unexpected import {what}")

    def update(self, player, direction, targets=()):
        self.player, self.dir = player, direction
        for i, t in enumerate(targets):
            self.mu.mem_write(self.radar + 0x5c + 12 * i, struct.pack("<fff", *t))
        for i in range(2):
            self.mu.mem_write(self.dots[i] + 0x1c, b"\x01" if i < len(targets) else b"\x00")
        sp = STK + 0x80000
        self.mu.mem_write(sp, struct.pack("<I", 0xdead0000))
        self.mu.reg_write(UC_X86_REG_ESP, sp)
        self.mu.reg_write(UC_X86_REG_ECX, self.radar)
        try:
            self.mu.mem_map(0xdead0000, 0x1000)
        except UcError:
            pass
        self.mu.emu_start(mc.SEC_VA + mc.ENTRY_TEST, 0xdead0000)

    def state(self):
        out = []
        for p, tex in self.sprites:
            r = bytes(self.mu.mem_read(p, 0x118))
            x, y, w, h, prio = struct.unpack_from("<iiiii", r, 0x20)
            col, ang = struct.unpack_from("<If", r, 0x34)
            uv = struct.unpack_from("<ffff", r, 0x3c)
            out.append(dict(tex=tex, x=x, y=y, w=w, h=h, prio=prio, color=col, angle=ang, uv=uv, shown=r[0x1c]))
        return out


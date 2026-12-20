"""A small Counter-Strike: Source map (.bsp "VBSP" v20) written from scratch for the tests: a room (floor, 4 walls, a
nodraw ceiling), a bumpy displacement floor in the middle, its material in the map's own zip (pakfile), a sky texinfo,
player starts and a props_static game lump."""
import io
import struct
import zipfile

import numpy as np


def vtf_rgba(w=8, h=8, color=(200, 40, 40, 255)) -> bytes:
    head = bytearray(80)
    head[0:4] = b"VTF\0"
    struct.pack_into("<III", head, 4, 7, 2, 80)
    struct.pack_into("<HHIHH", head, 16, w, h, 0, 1, 0)
    struct.pack_into("<i", head, 52, 0)                   # RGBA8888
    head[56] = 1
    struct.pack_into("<i", head, 57, -1)
    struct.pack_into("<H", head, 63, 1)
    return bytes(head) + bytes(color) * (w * h)


def make(lzma_planes: bool = False, brushes: bool = False, sky: bool = False, skyname: str = "") -> bytes:
    S = 512.0
    V = [(-S, -S, 0), (S, -S, 0), (S, S, 0), (-S, S, 0),             # floor (z = 0), looking up
         (-S, -S, 256), (S, -S, 256), (S, S, 256), (-S, S, 256),     # ceiling
         (-64, -64, 0.5), (64, -64, 0.5), (64, 64, 0.5), (-64, 64, 0.5)]   # displacement base
    planes, faces, edges, surf = [], [], [(0, 0)], []

    def face(idx, normal, d, ti, disp=-1):
        planes.append((normal, d))
        first = len(surf)
        for k in range(len(idx)):
            edges.append((idx[k], idx[(k + 1) % len(idx)]))
            surf.append(len(edges) - 1)
        faces.append((len(planes) - 1, first, len(idx), ti, disp))
    # floor, seen from above: normal (0,0,1); Source winding: clockwise seen from the front
    face([0, 3, 2, 1], (0, 0, 1), 0.0, 0)
    face([0, 1, 5, 4], (0, 1, 0), -S, 0)                            # walls (inward normals)
    face([1, 2, 6, 5], (-1, 0, 0), -S, 0)
    face([2, 3, 7, 6], (0, -1, 0), -S, 0)
    face([3, 0, 4, 7], (1, 0, 0), -S, 0)
    face([4, 5, 6, 7], (0, 0, -1), -256.0, 1)                       # ceiling: tools/toolsnodraw
    face([8, 11, 10, 9], (0, 0, 1), 0.5, 0, disp=0)                 # the bump
    face([0, 1, 2], (0, 0, 1), 0.0, 2)                              # a sky face: not drawn
    if sky:                                                         # the 3D skybox: a little room far above
        base = len(V)
        V += [(-100, -100, 5000), (100, -100, 5000), (100, 100, 5000), (-100, 100, 5000)]
        face([base, base + 3, base + 2, base + 1], (0, 0, 1), 5000.0, 0)
    names = [b"DE_TEST/FLOOR01", b"TOOLS/TOOLSNODRAW", b"TOOLS/TOOLSSKYBOX"]
    sdata, stable = b"", []
    for n in names:
        stable.append(len(sdata)); sdata += n + b"\0"
    texdata = b"".join(struct.pack("<3fiiiii", 0.5, 0.5, 0.5, i, 64, 64, 64, 64) for i in range(3))
    texinfo = b""
    for k, flags in enumerate((0, 0x80, 0x4)):
        texinfo += struct.pack("<8f", 1, 0, 0, 0, 0, 1, 0, 0) + struct.pack("<8f", *([0.0] * 8)) + struct.pack("<ii", flags, k)
    lumps = {}
    lumps[1] = b"".join(struct.pack("<3ffi", *n, d, 0) for n, d in planes)
    lumps[2] = texdata
    lumps[3] = np.asarray(V, "<f4").tobytes()
    lumps[6] = texinfo
    lumps[7] = b"".join(struct.pack("<HBBihhhh4Bif2i2iiHHI", p, 0, 0, first, n, ti, disp, -1, 0, 0, 0, 0, -1, 0.0, 0, 0,
                                    0, 0, -1, 0, 0, 0) for p, first, n, ti, disp in faces)
    lumps[12] = np.asarray(edges, "<u2").tobytes()
    lumps[13] = np.asarray(surf, "<i4").tobytes()
    lumps[14] = struct.pack("<9fiii", -S, -S, 0, S, S, 256, 0, 0, 0, 0, 0, len(faces))
    power = 2
    n = (1 << power) + 1
    di = bytearray(176)
    struct.pack_into("<3fiii", di, 0, -64.0, -64.0, 0.5, 0, 0, power)
    struct.pack_into("<H", di, 36, 6)
    lumps[26] = bytes(di)
    dv = []
    for i in range(n):
        for j in range(n):
            bump = 32.0 if (i, j) == (2, 2) else 0.0
            dv.append((0, 0, 1, bump, 0))
    lumps[33] = np.asarray(dv, "<f4").tobytes()
    if brushes:
        bl, sides = [], []

        def box(lo, hi, contents):
            first = len(sides)
            for n, d in (((1, 0, 0), hi[0]), ((-1, 0, 0), -lo[0]), ((0, 1, 0), hi[1]), ((0, -1, 0), -lo[1]),
                         ((0, 0, 1), hi[2]), ((0, 0, -1), -lo[2])):
                planes.append((n, d))
                sides.append(struct.pack("<Hhhh", len(planes) - 1, 0, 0, 0))
            bl.append(struct.pack("<iii", first, 6, contents))
        box((-S, -S, -16), (S, S, 0), 1)                             # the floor
        box((S, -S, 0), (S + 16, S, 256), 0x8000001)                 # a wall (detail + solid)
        box((-200, -200, 0), (-100, -100, 300), 0x10000)             # a player clip
        box((-64, -64, -16), (64, 64, 0.5), 1)                       # the brush under the displacement
        box((-300, 200, 0), (-280, 220, 50), 0x20)                   # water: not solid
        box((-100, -100, 4990), (100, 100, 5000), 1)                 # the sky room's floor
        lumps[18] = b"".join(bl)
        lumps[19] = b"".join(sides)
        planes.append(((0, 0, 1), 1000.0))                           # the tree: z < 1000 the map, above the sky
        sp = len(planes) - 1
        lumps[5] = struct.pack("<iii3h3hHHhh", sp, -2, -1, -600, -600, -20, 600, 600, 6000, 0, 0, 0, 0)
        lumps[10] = (struct.pack("<ihh3h3hHHHHhh", 1, 0, 1, -600, -600, -20, 600, 600, 400, 0, 0, 0, 5, 0, 0)
                     + struct.pack("<ihh3h3hHHHHhh", 1, 1, 2, -200, -200, 4900, 200, 200, 5100, 0, 0, 5, 1, 0, 0))
        lumps[17] = np.arange(6, dtype="<u2").tobytes()
        lumps[1] = b"".join(struct.pack("<3ffi", *n, d, 0) for n, d in planes)
    lumps[43] = sdata
    lumps[44] = np.asarray(stable, "<i4").tobytes()
    ents = ('{\n"classname" "worldspawn"\n' + (f'"skyname" "{skyname}"\n' if skyname else '') + '}\n'
            '{\n"classname" "info_player_counterterrorist"\n"origin" "-300 0 40"\n"angles" "0 0 0"\n}\n'
            '{\n"classname" "info_player_terrorist"\n"origin" "300 0 40"\n"angles" "0 180 0"\n}\n')
    if sky:
        ents += '{\n"classname" "sky_camera"\n"origin" "0 0 5050"\n"scale" "16"\n}\n'
    lumps[0] = ents.encode() + b"\0"
    z = io.BytesIO()
    with zipfile.ZipFile(z, "w") as zf:
        zf.writestr("materials/de_test/floor01.vmt", '"LightmappedGeneric"\n{\n "$basetexture" "de_test/floor01_c"\n}\n')
        zf.writestr("materials/de_test/floor01_c.vtf", vtf_rgba())
        for side in ("rt", "lf", "ft", "bk", "up", "dn") if skyname else ():
            zf.writestr(f"materials/skybox/{skyname}{side}.vtf", vtf_rgba(16, 16, (90, 140, 230, 255)))
    lumps[40] = z.getvalue()
    # game lump with props_static v5 (one model, two props)
    names_ = [b"models/props/de_test/crate.mdl".ljust(128, b"\0")]
    sp = struct.pack("<i", 1) + b"".join(names_) + struct.pack("<i", 0) + struct.pack("<i", 2)
    for org, yaw in (((100.0, 100.0, 0.0), 0.0), ((-100.0, 50.0, 0.0), 90.0)):
        rec = bytearray(60)
        struct.pack_into("<3f3fH", rec, 0, *org, 0.0, yaw, 0.0, 0)
        sp += bytes(rec)
    lumps[35] = None                                                # filled in below (needs its own offset)
    order = sorted(lumps)
    head = bytearray(8 + 64 * 16 + 4)
    head[0:4] = b"VBSP"
    struct.pack_into("<i", head, 4, 20)
    body = b""
    off = len(head)
    for k in order:
        if k == 35:
            gl_off = off + len(body)
            data_at = gl_off + 4 + 16
            blob = struct.pack("<i", 1) + struct.pack("<iHHii", 0x73707270, 0, 5, data_at, len(sp)) + sp
        else:
            blob = lumps[k]
        struct.pack_into("<iiii", head, 8 + 16 * k, off + len(body), len(blob), 0, 0)
        body += blob
        while len(body) % 4:
            body += b"\0"
    return bytes(head) + body

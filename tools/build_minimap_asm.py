"""Assembles the minimap code put into a copy of mp_Radar.dll (vtoy/minimap.py) and writes vtoy/minimap_code.py.

Needs keystone-engine (pip install keystone-engine) - only to rebuild the code; the editor uses the bytes it wrote.

The code is one block, assembled for the new section at 0x10006000 (the stock mp_Radar.dll ends at RVA 0x6000).  It is
position independent: ``getbase`` puts in ebx the load delta (0 at the preferred base) and every address is
``[ebx + absolute]``; jumps and calls into the DLL's own code are relative.  Layout of the block:

  +0x000  jmp run_hook      the Radar vtable's Run slot points here: the original Run, then the minimap
  +0x005  jmp dtor_hook     the destructor slot: the minimap's sprites go, then the original destructor
  +0x00A  jmp test_update   (tests: the minimap alone, ecx = the Radar)
  +0x010  getbase
  ...     code
  +DATA   parameters (the editor writes them) and state - see minimap.py for the fields
"""
import os
import sys

SEC_VA = 0x10006000
DATA = 0xC00
IAT = {"ObjectByName": 0x1000306C, "ActorGetPosition": 0x10003068, "ActorGetDirectionVector": 0x10003064,
       "AddSprite": 0x1000309C, "RemoveSprite": 0x10003088, "ConvertPixelToRender": 0x10003098}
RUN, DTOR = 0x100016C0, 0x10002160

# data fields (offsets in the data block)
F = dict(magic=0x00, version=0x04, inited=0x08, cs_map=0x0C, cs_ring=0x14, cs_mark=0x1C, x0=0x24, z1=0x28,
         inv_sx=0x2C, inv_sz=0x30, k=0x34, r800=0x38, cx800=0x3C, cy800=0x40, rot_sign=0x44, rot_add=0x48,
         map_color=0x4C, ring_r=0x50, mark_half=0x54, nstrips=0x58, dot_r2=0x5C, s=0x60, cxr=0x64, cyr=0x68,
         ring_id=0x6C, mark_id=0x70, dir=0x74, ang=0x80, cos=0x84, sin=0x88, uP=0x8C, vP=0x90, ku=0x94, kv=0x98,
         outx=0x9C, outy=0xA0, px=0xA4, pz=0xA8, tmpx=0xB0, tmpy=0xB4, c800=0xB8, c600=0xBC, arrow_r=0xC0,
         sx=0xC4, ids=0x100, strips=0x180, s_map=0x300, s_ring=0x360, s_mark=0x3A0)
MAXSTRIPS = 32


def source() -> str:
    D = lambda f: f"[ebx + {SEC_VA + DATA + F[f]:#x}]"
    A = lambda f: f"{SEC_VA + DATA + F[f]:#x}"
    I = lambda n: f"dword ptr [ebx + {IAT[n]:#x}]"
    return f"""
    jmp run_hook
    jmp dtor_hook
    jmp test_update
    nop
    nop
    nop
getbase:
    call gb1
gb1:
    pop ebx
    sub ebx, gb1
    ret

run_hook:
    push ecx
    call {RUN:#x}
    pop ecx
    push ebp
    push ebx
    push esi
    push edi
    mov esi, ecx
    call getbase
    call mm_update
    pop edi
    pop esi
    pop ebx
    pop ebp
    ret

test_update:
    push ebp
    push ebx
    push esi
    push edi
    mov esi, ecx
    call getbase
    call mm_update
    pop edi
    pop esi
    pop ebx
    pop ebp
    ret

dtor_hook:
    push ecx
    push ebx
    push esi
    push edi
    call getbase
    call mm_free
    pop edi
    pop esi
    pop ebx
    pop ecx
    jmp {DTOR:#x}

; ---------------------------------------------------------------- remove the sprites
mm_free:
    cmp dword ptr {D('inited')}, 0
    je free_done
    mov dword ptr {D('inited')}, 0
    xor edi, edi
free_loop:
    cmp edi, dword ptr {D('nstrips')}
    jge free_rest
    mov eax, dword ptr [ebx + edi*4 + {SEC_VA + DATA + F['ids']:#x}]
    test eax, eax
    jz free_next
    push eax
    call {I('RemoveSprite')}
    add esp, 4
    mov dword ptr [ebx + edi*4 + {SEC_VA + DATA + F['ids']:#x}], 0
free_next:
    inc edi
    jmp free_loop
free_rest:
    mov eax, dword ptr {D('ring_id')}
    test eax, eax
    jz free_r2
    push eax
    call {I('RemoveSprite')}
    add esp, 4
    mov dword ptr {D('ring_id')}, 0
free_r2:
    mov eax, dword ptr {D('mark_id')}
    test eax, eax
    jz free_done
    push eax
    call {I('RemoveSprite')}
    add esp, 4
    mov dword ptr {D('mark_id')}, 0
free_done:
    ret

; ---------------------------------------------------------------- create the sprites (esi = the Radar)
; AddSprite(const CString& tex, int x, int y, int w, int h, int prio, float u0, v0, u1, v1) -> the vtSprite
mm_init:
    lea eax, [ebx + {A('s_map')}]
    mov dword ptr {D('cs_map')}, eax
    lea eax, [ebx + {A('s_ring')}]
    mov dword ptr {D('cs_ring')}, eax
    lea eax, [ebx + {A('s_mark')}]
    mov dword ptr {D('cs_mark')}, eax
    ; the render size of the 800 x 600 screen: ConvertPixelToRender(800, 600, &w, &h, 800, 600)
    push 600
    push 800
    lea eax, [ebx + {A('outy')}]
    push eax
    lea eax, [ebx + {A('outx')}]
    push eax
    push 600
    push 800
    call {I('ConvertPixelToRender')}
    add esp, 0x18
    fild dword ptr {D('outy')}
    fdiv dword ptr {D('c600')}
    fst dword ptr {D('s')}
    fmul dword ptr {D('cy800')}
    fstp dword ptr {D('cyr')}
    fild dword ptr {D('outx')}
    fdiv dword ptr {D('c800')}
    fst dword ptr {D('sx')}
    fmul dword ptr {D('cx800')}
    fstp dword ptr {D('cxr')}
    xor edi, edi
init_loop:
    cmp edi, dword ptr {D('nstrips')}
    jge init_rest
    push 0x3f800000
    push 0x3f800000
    push 0
    push 0
    push 9
    push 1
    push 1
    push 0
    push 0
    lea eax, [ebx + {A('cs_map')}]
    push eax
    call {I('AddSprite')}
    add esp, 0x28
    mov dword ptr [ebx + edi*4 + {SEC_VA + DATA + F['ids']:#x}], eax
    test eax, eax
    jz init_next
    mov ecx, dword ptr {D('map_color')}
    mov dword ptr [eax + 0x34], ecx
    mov byte ptr [eax + 0x1c], 0
init_next:
    inc edi
    jmp init_loop
init_rest:
    push 0x3f800000
    push 0x3f800000
    push 0
    push 0
    push 8
    push 1
    push 1
    push 0
    push 0
    lea eax, [ebx + {A('cs_ring')}]
    push eax
    call {I('AddSprite')}
    add esp, 0x28
    mov dword ptr {D('ring_id')}, eax
    test eax, eax
    jz init_r2
    mov byte ptr [eax + 0x1c], 0
init_r2:
    push 0x3f800000
    push 0x3f800000
    push 0
    push 0
    push 7
    push 1
    push 1
    push 0
    push 0
    lea eax, [ebx + {A('cs_mark')}]
    push eax
    call {I('AddSprite')}
    add esp, 0x28
    mov dword ptr {D('mark_id')}, eax
    test eax, eax
    jz init_r3
    mov byte ptr [eax + 0x1c], 0
init_r3:
    mov eax, dword ptr [esi + 0x74]          ; the radar's own circle: see-through (the minimap is the circle now)
    test eax, eax
    jz init_done
    mov dword ptr [eax + 0x34], 0
init_done:
    mov dword ptr {D('inited')}, 1
    ret

; ---------------------------------------------------------------- hide them all
mm_hide:
    xor edi, edi
hide_loop:
    cmp edi, dword ptr {D('nstrips')}
    jge hide_rest
    mov eax, dword ptr [ebx + edi*4 + {SEC_VA + DATA + F['ids']:#x}]
    test eax, eax
    jz hide_next
    mov byte ptr [eax + 0x1c], 0
hide_next:
    inc edi
    jmp hide_loop
hide_rest:
    mov eax, dword ptr {D('ring_id')}
    test eax, eax
    jz hide_r2
    mov byte ptr [eax + 0x1c], 0
hide_r2:
    mov eax, dword ptr {D('mark_id')}
    test eax, eax
    jz hide_done
    mov byte ptr [eax + 0x1c], 0
hide_done:
    ret

; ---------------------------------------------------------------- every frame (esi = the Radar)
mm_update:
    cmp dword ptr {D('inited')}, 0
    jne upd_1
    call mm_init
upd_1:
    cmp byte ptr [esi + 0x98], 0
    je mm_hide
    lea eax, [esi + 0x44]                   ; "Torrente": the local player
    push eax
    call {I('ObjectByName')}
    add esp, 4
    test eax, eax
    jz mm_hide
    mov edi, dword ptr [eax + 0xa0]          ; its actor
    push edi
    call {I('ActorGetPosition')}
    add esp, 4
    mov ecx, dword ptr [eax]
    mov dword ptr {D('px')}, ecx
    mov ecx, dword ptr [eax + 8]
    mov dword ptr {D('pz')}, ecx
    push edi
    lea eax, [ebx + {A('dir')}]
    push eax
    call {I('ActorGetDirectionVector')}
    add esp, 8
    ; the map turns so that where the player looks is up: angle = -atan2(dir.x, dir.z) * rot_sign + rot_add
    fld dword ptr {D('dir')}
    fld dword ptr [ebx + {SEC_VA + DATA + F['dir'] + 8:#x}]
    fpatan
    fmul dword ptr {D('rot_sign')}
    fchs
    fadd dword ptr {D('rot_add')}
    fst dword ptr {D('ang')}
    fsincos
    fstp dword ptr {D('cos')}
    fstp dword ptr {D('sin')}
    ; where the player is on the texture, and the texture per 800-screen pixel
    fld dword ptr {D('px')}
    fsub dword ptr {D('x0')}
    fmul dword ptr {D('inv_sx')}
    fstp dword ptr {D('uP')}
    fld dword ptr {D('z1')}
    fsub dword ptr {D('pz')}
    fmul dword ptr {D('inv_sz')}
    fstp dword ptr {D('vP')}
    fld dword ptr {D('k')}
    fmul dword ptr {D('inv_sx')}
    fstp dword ptr {D('ku')}
    fld dword ptr {D('k')}
    fmul dword ptr {D('inv_sz')}
    fstp dword ptr {D('kv')}
    ; the strips: each a band of the disc {{ym, half height, half width}} (800-screen pixels), turned with the map
    xor edi, edi
strip_loop:
    cmp edi, dword ptr {D('nstrips')}
    jge strips_done
    mov edx, dword ptr [ebx + edi*4 + {SEC_VA + DATA + F['ids']:#x}]
    test edx, edx
    jz strip_next
    mov eax, edi
    imul eax, eax, 12
    lea ecx, [ebx + eax + {A('strips')}]
    fld dword ptr [ecx + 8]
    fadd st(0), st(0)
    fmul dword ptr {D('s')}
    fistp dword ptr [edx + 0x28]
    fld dword ptr [ecx + 4]
    fadd st(0), st(0)
    fmul dword ptr {D('s')}
    fistp dword ptr [edx + 0x2c]
    fld dword ptr [ecx]
    fmul dword ptr {D('sin')}
    fchs
    fmul dword ptr {D('s')}
    fadd dword ptr {D('cxr')}
    fistp dword ptr {D('tmpx')}
    fld dword ptr [ecx]
    fmul dword ptr {D('cos')}
    fmul dword ptr {D('s')}
    fadd dword ptr {D('cyr')}
    fistp dword ptr {D('tmpy')}
    mov eax, dword ptr [edx + 0x28]
    sar eax, 1
    neg eax
    add eax, dword ptr {D('tmpx')}
    mov dword ptr [edx + 0x20], eax
    mov eax, dword ptr [edx + 0x2c]
    sar eax, 1
    neg eax
    add eax, dword ptr {D('tmpy')}
    mov dword ptr [edx + 0x24], eax
    mov eax, dword ptr {D('ang')}
    mov dword ptr [edx + 0x38], eax
    fld dword ptr [ecx + 8]
    fmul dword ptr {D('ku')}
    fld dword ptr {D('uP')}
    fsub st(0), st(1)
    fstp dword ptr [edx + 0x3c]
    fadd dword ptr {D('uP')}
    fstp dword ptr [edx + 0x44]
    fld dword ptr [ecx]
    fsub dword ptr [ecx + 4]
    fmul dword ptr {D('kv')}
    fadd dword ptr {D('vP')}
    fstp dword ptr [edx + 0x40]
    fld dword ptr [ecx]
    fadd dword ptr [ecx + 4]
    fmul dword ptr {D('kv')}
    fadd dword ptr {D('vP')}
    fstp dword ptr [edx + 0x48]
    mov byte ptr [edx + 0x1c], 1
strip_next:
    inc edi
    jmp strip_loop
strips_done:
    ; the frame round the disc and the player's arrow in the middle: centred, not turned
    mov edx, dword ptr {D('ring_id')}
    test edx, edx
    jz ring_done
    fld dword ptr {D('ring_r')}
    call centre_square
ring_done:
    mov edx, dword ptr {D('mark_id')}
    test edx, edx
    jz mark_done
    fld dword ptr {D('mark_half')}
    call centre_square
mark_done:
    ; the radar's own points (the targets in range): where they are on this map
    xor edi, edi
dot_loop:
    cmp edi, 2
    jge dots_done
    mov edx, dword ptr [esi + edi*4 + 0x90]
    test edx, edx
    jz dot_next
    cmp byte ptr [edx + 0x1c], 0
    je dot_next
    mov eax, edi
    imul eax, eax, 12
    lea ecx, [esi + eax + 0x5c]
    fld dword ptr [ecx]
    fsub dword ptr {D('px')}
    fdiv dword ptr {D('k')}
    fld dword ptr [ecx + 8]
    fsub dword ptr {D('pz')}
    fdiv dword ptr {D('k')}
    fchs
    call turn                                ; st0 = y, st1 = x on the screen (800 pixels from the centre)
    fld st(0)
    fmul st(0), st(0)
    fld st(2)
    fmul st(0), st(0)
    faddp st(1), st(0)
    fcomp dword ptr {D('dot_r2')}
    fnstsw ax
    test ah, 0x41
    jz dot_far
    call put_centred
    jmp dot_next
dot_far:
    fstp st(0)
    fstp st(0)
    mov byte ptr [edx + 0x1c], 0
dot_next:
    inc edi
    jmp dot_loop
dots_done:
    ; the radar's arrow to the target (turned by the radar itself): to the edge of the disc, pointing out
    mov edx, dword ptr [esi + 0x78]
    test edx, edx
    jz arrow_done
    fld dword ptr [edx + 0x38]
    fsincos
    fmul dword ptr {D('arrow_r')}
    fchs
    fxch st(1)
    fmul dword ptr {D('arrow_r')}
    fxch st(1)
    call put_centred
arrow_done:
    ret

; st0 = map y, st1 = map x (800 px)  ->  st0 = screen y, st1 = screen x, turned by the map's angle
turn:
    fld st(1)
    fmul dword ptr {D('cos')}
    fld st(1)
    fmul dword ptr {D('sin')}
    fsubp st(1), st(0)
    fld st(2)
    fmul dword ptr {D('sin')}
    fld st(2)
    fmul dword ptr {D('cos')}
    faddp st(1), st(0)
    fstp st(2)
    fstp st(2)
    ret

; st0 = y, st1 = x (800 px from the centre): the sprite edx centred there (both popped)
put_centred:
    fmul dword ptr {D('s')}
    fadd dword ptr {D('cyr')}
    fistp dword ptr {D('tmpy')}
    fmul dword ptr {D('s')}
    fadd dword ptr {D('cxr')}
    fistp dword ptr {D('tmpx')}
    mov eax, dword ptr [edx + 0x28]
    sar eax, 1
    neg eax
    add eax, dword ptr {D('tmpx')}
    mov dword ptr [edx + 0x20], eax
    mov eax, dword ptr [edx + 0x2c]
    sar eax, 1
    neg eax
    add eax, dword ptr {D('tmpy')}
    mov dword ptr [edx + 0x24], eax
    ret

; st0 = half size (800 px): the sprite edx a square that size round the centre, shown (popped)
centre_square:
    fadd st(0), st(0)
    fmul dword ptr {D('s')}
    fistp dword ptr [edx + 0x28]
    mov eax, dword ptr [edx + 0x28]
    mov dword ptr [edx + 0x2c], eax
    fldz
    fldz
    call put_centred
    mov byte ptr [edx + 0x1c], 1
    ret
"""


def build() -> bytes:
    from keystone import KS_ARCH_X86, KS_MODE_32, Ks
    ks = Ks(KS_ARCH_X86, KS_MODE_32)
    text = "\n".join(ln.split(";")[0].rstrip() for ln in source().splitlines())
    text = "\n".join(ln for ln in text.splitlines() if ln.strip())
    enc, _n = ks.asm(text, SEC_VA)
    code = bytes(enc)
    if len(code) > DATA:
        raise SystemExit(f"code too long: {len(code):#x}")
    return code


if __name__ == "__main__":
    code = build()
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "vtoy", "minimap_code.py")
    with open(out, "w", encoding="utf-8") as f:
        f.write('"""Machine code of the minimap (tools/build_minimap_asm.py writes this file: do not edit)."""\n')
        f.write(f"SEC_VA = {SEC_VA:#x}\nDATA = {DATA:#x}\nMAXSTRIPS = {MAXSTRIPS}\n")
        import capstone
        md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_32)
        ins = list(md.disasm(code[:16], SEC_VA))[:3]
        assert [i.mnemonic for i in ins] == ["jmp"] * 3
        f.write(f"ENTRY_RUN = {ins[0].address - SEC_VA}\nENTRY_DTOR = {ins[1].address - SEC_VA}\n"
                f"ENTRY_TEST = {ins[2].address - SEC_VA}\n")
        f.write(f"FIELDS = {F!r}\n")
        f.write("CODE = bytes.fromhex(\n")
        h = code.hex()
        for i in range(0, len(h), 96):
            f.write(f'    "{h[i:i + 96]}"\n')
        f.write(")\n")
    print(f"{len(code)} bytes of code -> {out}")

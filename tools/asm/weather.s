# Code of the ".vtoyw" section that patch_weather (vtoy/dllpatch.py) adds to a copy of a mode DLL that makes Marbella's
# rain (mp_deathMatch, mp_deathMatchTeam, mp_CaptureTheFlag ...: AddShower when the map is its rain map - the copy's
# map name is this map's, patch_map_name).  Its one "call [AddShower]" calls wstub instead: AddShower as before, then
# fix_shower (shower.inc) on the shower it made - calm rain, the map's quieter sounds.  Position independent (call/pop),
# addresses of the DLL kept as distances from the section (PARAMS, written by the patcher).
        .intel_syntax noprefix
        .code32
        .text
        .set P,       0x800
        .set P_SHOW,  P+0x00         # IAT slot of AddShower - section
        .set W_CALM,  P+0x04         # 1 = calm rain
        .set W_LOAD,  P+0x08         # IAT slot of LoadSound (new import) - section; 0: none
        .set W_REL,   P+0x0c         # IAT slot of ReleaseSound (new import) - section; 0: none
        .set V,       0xa00
        .set V_RET,   V+0x00         # the caller's return address
        .set W_CS,    V+0x08         # a CString {ptr, len}
        .set W_SND,   0xc00          # 7 x 64 bytes: the shower's sounds this map changes
        .set W_DROPS, 0xe00          # drops (0: the game's 3000)
        .set W_SNOW,  0xe04          # 1 = snow
        .set W_GTEX,  0xe08          # IAT slot of vtEngine::GetTexture (new import) - section; 0: none
        .set W_SSPD,  0xe10          # 3 floats: the flakes' speed
        .set W_SNAME, 0xe20          # the flake's texture name (NUL ended, 32 bytes)
        .set W_AREA,  0xed8          # width, depth and middle (x, y, z) of the shower, 5 floats (0: the game's, 300 x 300 m
                                     # round the middle of the world); vtShower's heights of floor and roofs are of that area
wbase:
wstub:                                             # instead of "call [AddShower]": its arguments are on the stack
        call    1f
1:      pop     eax
        sub     eax, offset 1b - wbase
        pop     ecx                                # the caller's return address, kept aside
        mov     [eax+V_RET], ecx
        mov     edx, [eax+W_AREA]                  # this map is somewhere else, or bigger: its rain over it
        test    edx, edx
        jz      4f
        mov     [esp+8], edx
        mov     edx, [eax+W_AREA+4]
        mov     [esp+12], edx
        mov     ecx, [esp+4]
        mov     edx, [eax+W_AREA+8]
        mov     [ecx], edx
        mov     edx, [eax+W_AREA+12]
        mov     [ecx+4], edx
        mov     edx, [eax+W_AREA+16]
        mov     [ecx+8], edx
4:      mov     ecx, [eax+P_SHOW]
        call    dword ptr [eax+ecx]                # AddShower(scene, &pos, w, d, &speed) -> eax = the shower
        pushad
        call    2f
2:      pop     ebp
        sub     ebp, offset 2b - wbase
        test    eax, eax
        jz      3f
        call    fix_shower
3:      mov     ecx, [ebp+V_RET]
        mov     [esp+24], ecx                      # popad gives it back in ecx (caller-saved)
        popad
        jmp     ecx                                # the caller takes its arguments off, as after the real call
        .set SB, wbase
        .include "shower.inc"
wend:
        .org    0x7f0
        .long   wend - wbase                       # how long the code is

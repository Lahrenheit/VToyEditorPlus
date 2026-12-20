# fix_shower: what a map wants of Marbella's shower (vtKernel's vtShower, as AddShower returns it), right after it is
# made.  Shared by bombzones.s (the DO copies) and weather.s (any other mode DLL).  In: eax = the shower (not 0),
# ebp = the section's start.  Keeps every register.  Needs (offsets from the section's start): W_CALM (dword: 1 = calm
# rain), W_LOAD / W_REL (IAT slots of LoadSound / ReleaseSound - section; 0: none), W_SND (7 x 64 bytes: strlen + 1, then
# the name of the sound to use instead of the shower's own: +0xB0 the rain, +0xB4..+0xC8 the six thunders; 0: keep),
# W_CS (8 bytes: a CString).
#   calm:   no lightning flashes (+0xE8 = 0) and no thunder: the six thunder sounds released and emptied (every use of a
#           sound in vtShower skips an empty one).
#   sounds: the shower's own sound released and the map's quieter copy loaded instead, as vtShower loads its own
#           (LoadSound(name, false, 0, 1e6)); vtShower releases it at its end as it does its own.
#   drops:  W_DROPS (dword, 0: keep): fewer drops (lighter rain) - vtShower makes room for 3000 (+0x98) and draws +0x98
#           of them every frame, so a smaller number is safe (a bigger one is not: there is no room).
#   snow:   W_SNOW (dword, 1 = snow): no thunder and no flashes, and no rain sound - unless W_SND has one for +0xB0
#           (the wind of the snow, a blizzard): that one replaces the rain's loop; the drops fall at
#           W_SSPD (3 floats, +0x80) and look like W_SNAME (the flake's .tex, loaded with vtEngine::GetTexture - IAT slot
#           W_GTEX - section, 0: keep the drop) put in the shower's texture slot ([+0x1C]).
#   log:    W_LOGF (4 dwords: IAT slots of kernel32's CreateFileA, SetFilePointer, WriteFile, CloseHandle - section; 0:
#           no log) - each step writes one letter at the end of W_LOGN (the file, in the game's folder): A start, D drops,
#           S snow, T / t / n the flake's picture asked / got / not found, C calm, V / v a sound of the map asked / got,
#           Z done. A log that ends in Z: the shower was made; a crash after it is in the game's drawing of it.
        .set W_LOGF,  0xe40
        .set W_LOGN,  0xe50          # the log file's name (32 bytes)
        .set W_LOGB,  0xe70          # the letter written
        .set W_LOGW,  0xe74          # bytes written
.macro LOG c
        push    eax
        mov     al, \c
        call    wlog
        pop     eax
.endm
wlog:                                              # al = the letter; keeps every register
        pushad
        cmp     dword ptr [ebp+W_LOGF], 0
        je      wl_out
        mov     [ebp+W_LOGB], al
        push    0
        push    0x80
        push    4                                  # OPEN_ALWAYS
        push    0
        push    3                                  # share read / write
        push    0x40000000                         # GENERIC_WRITE
        lea     eax, [ebp+W_LOGN]
        push    eax
        mov     eax, [ebp+W_LOGF]
        call    dword ptr [ebp+eax]                # CreateFileA (stdcall)
        cmp     eax, -1
        je      wl_out
        mov     ebx, eax
        push    2                                  # FILE_END
        push    0
        push    0
        push    ebx
        mov     eax, [ebp+W_LOGF+4]
        call    dword ptr [ebp+eax]                # SetFilePointer
        push    0
        lea     eax, [ebp+W_LOGW]
        push    eax
        push    1
        lea     eax, [ebp+W_LOGB]
        push    eax
        push    ebx
        mov     eax, [ebp+W_LOGF+8]
        call    dword ptr [ebp+eax]                # WriteFile
        push    ebx
        mov     eax, [ebp+W_LOGF+12]
        call    dword ptr [ebp+eax]                # CloseHandle
wl_out:
        popad
        ret
fix_shower:
        pushad
        mov     esi, eax
        LOG 'A'
        mov     eax, [ebp+W_DROPS]
        test    eax, eax
        jz      fs_ns
        cmp     eax, [esi+0x98]
        jae     fs_ns
        mov     [esi+0x98], eax
        LOG 'D'
fs_ns:
        cmp     dword ptr [ebp+W_SNOW], 0
        je      fs_rain
        LOG 'S'
        mov     byte ptr [esi+0xe8], 0
        mov     ebx, 0xb0
        cmp     dword ptr [ebp+W_SND], 0           # a sound for the snow (wind): the shower's own loop stays, and
        je      fs_sm                              # fs_vol below puts the map's wind in its place
        mov     ebx, 0xb4
fs_sm:
        mov     eax, [esi+ebx]
        mov     dword ptr [esi+ebx], 0
        test    eax, eax
        jz      fs_smn
        cmp     dword ptr [ebp+W_REL], 0
        je      fs_smn
        push    eax
        mov     eax, [ebp+W_REL]
        call    dword ptr [ebp+eax]
        add     esp, 4
fs_smn:
        add     ebx, 4
        cmp     ebx, 0xcc
        jb      fs_sm
        mov     eax, [ebp+W_SSPD]
        mov     [esi+0x80], eax
        mov     eax, [ebp+W_SSPD+4]
        mov     [esi+0x84], eax
        mov     eax, [ebp+W_SSPD+8]
        mov     [esi+0x88], eax
        cmp     dword ptr [ebp+W_GTEX], 0
        je      fs_rain
        LOG 'T'
        push    1
        push    1
        lea     eax, [ebp+W_SNAME]
        push    eax
        mov     eax, [ebp+W_GTEX]
        call    dword ptr [ebp+eax]
        add     esp, 12
        test    eax, eax
        jnz     fs_tok
        LOG 'n'
        jmp     fs_rain
fs_tok:
        LOG 't' 
        mov     ecx, [esi+0x1c]
        test    ecx, ecx
        jz      fs_rain
        mov     [ecx], eax
fs_rain:
        cmp     dword ptr [ebp+W_CALM], 0
        je      fs_vol
        LOG 'C'
        mov     byte ptr [esi+0xe8], 0
        mov     ebx, 0xb4
fs_c:
        mov     eax, [esi+ebx]
        mov     dword ptr [esi+ebx], 0
        test    eax, eax
        jz      fs_cn
        cmp     dword ptr [ebp+W_REL], 0
        je      fs_cn
        push    eax
        mov     eax, [ebp+W_REL]
        call    dword ptr [ebp+eax]
        add     esp, 4
fs_cn:
        add     ebx, 4
        cmp     ebx, 0xcc
        jb      fs_c
fs_vol:
        cmp     dword ptr [ebp+W_LOAD], 0
        je      fs_done
        cmp     dword ptr [ebp+W_REL], 0
        je      fs_done
        xor     ebx, ebx
fs_v:
        mov     edi, ebx
        shl     edi, 6
        cmp     dword ptr [ebp+edi+W_SND], 0
        je      fs_vn
        mov     eax, [esi+ebx*4+0xb0]
        test    eax, eax                           # calm: its thunder is gone already - it stays gone
        jz      fs_vn
        push    eax
        mov     eax, [ebp+W_REL]
        call    dword ptr [ebp+eax]
        add     esp, 4
        lea     eax, [ebp+edi+W_SND+4]
        mov     [ebp+W_CS], eax
        mov     eax, [ebp+edi+W_SND]
        mov     [ebp+W_CS+4], eax
        LOG 'V'
        push    0x49742400                         # 1e6
        push    0
        push    0
        lea     eax, [ebp+W_CS]
        push    eax
        mov     eax, [ebp+W_LOAD]
        call    dword ptr [ebp+eax]
        add     esp, 16
        mov     [esi+ebx*4+0xb0], eax
        LOG 'v' 
fs_vn:
        inc     ebx
        cmp     ebx, 7
        jb      fs_v
fs_done:
        LOG 'Z'
        popad
        ret

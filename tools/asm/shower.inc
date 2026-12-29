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
#           P the new loop started, Z done, m the flake's file is not there (the drop stays), w a sound's file is not there (kept the shower's).
#           A log that ends in Z: the shower was made; a crash after it is in the game's drawing of it.
#   files:  W_FATTR (GetFileAttributesA): the flake's picture (W_TPATH) and each sound of the map are asked for only
#           if their file is there - vtEngine::GetTexture and LoadSound end the game (an error, no log) on a missing one
#           (a game folder that got the DLL but not texs\vtoy_copo_hd.tex / the map's wavs).
        .set W_LOGF,  0xe40
        .set W_LOGN,  0xe50          # the log file's name (32 bytes)
        .set W_LOGB,  0xe70          # the letter written
        .set W_LOGW,  0xe74          # bytes written
        .set W_FATTR, 0xe78          # IAT slot of kernel32's GetFileAttributesA - section; 0: files not looked for
        .set W_TPATH, 0xe80          # the flake's file as the game opens it (texs\\vtoy_copo_hd.tex, 48 bytes)
        .set W_SCOL,  0xeb0          # snow: 2 colours of the flakes (vtShower +0x8C far, +0x90 near; 0: keep the rain's)
        .set W_PACK,  0xebc          # IAT slot of vtEngine::GetWorkPack (new import) - section; 0: none
        .set W_SSIZE, 0xec0          # snow: the flakes' size (vtShower +0x94, float; 0: keep the rain's 10)
        .set W_TICK,  0xec4          # IAT slot of kernel32's GetTickCount - section; 0: none
        .set W_ON,    0xec8          # snow that stops now and then: ms it snows ...
        .set W_OFF,   0xecc          # ... and ms it does not (0: it never stops)
        .set W_ORIG,  0xed4          # vtShower's own Render
        .set W_FLK,   0x2000         # the flakes' code (tools/snow/flakes.c) ...
        .set W_FST,   0x2f00         # ... and what it keeps
        .set W_PLAY,  0xeb8          # IAT slot of PlaySoundA (new import) - section; 0: none - the loop put in +0xB0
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
fexists:                                           # edx = a file's name (texs\\x.tex) -> eax = 0 if the game has not got
        push    ecx                                # it, else not 0; keeps ebx, esi, edi, ebp, ecx, edx.  The game reads
        push    edx                                # its files from demo.vpk (vtEngine's pack), not loose: asked there, as
        push    esi                                # CPacker does (its name table, pack+0x44; CAPITALS, back slashes)
        push    edi
        mov     eax, [ebp+W_PACK]
        test    eax, eax
        jz      fe_loose
        call    dword ptr [ebp+eax]                # vtEngine::GetWorkPack()
        test    eax, eax
        jz      fe_loose                           # (the data unpacked: loose files)
        mov     edx, [eax+0x44]
        mov     esi, [esp+8]
        sub     esp, 72
        mov     edi, esp
fe_cp:
        lodsb
        cmp     al, 0x2f
        jne     fe_c1
        mov     al, 0x5c
fe_c1:
        cmp     al, 0x61
        jb      fe_c2
        cmp     al, 0x7a
        ja      fe_c2
        sub     al, 0x20
fe_c2:
        stosb
        test    al, al
        jnz     fe_cp
        mov     esi, esp
        mov     ecx, edx
        mov     eax, [ebp+W_PACK]
        mov     eax, [ebp+eax]
        sub     eax, 0x73e0                        # the table's search (vtKernel 0x16a0; GetWorkPack is 0x8a80)
        cmp     dword ptr [eax], 0x5308ec83        # its first bytes (another vtKernel: as if not there)
        push    -1
        jne     fe_px
        mov     [esp], esi
        call    eax                                # thiscall, takes its argument off: -1 = not there
        push    eax
fe_px:
        pop     eax
        add     esp, 72
        jmp     fe_yes
fe_loose:
        mov     eax, [ebp+W_FATTR]
        test    eax, eax
        jz      fe_yes
        push    dword ptr [esp+8]
        call    dword ptr [ebp+eax]                # GetFileAttributesA (stdcall): -1 = not there
fe_yes:
        inc     eax
        pop     edi
        pop     esi
        pop     edx
        pop     ecx
        ret
sndexists:                                         # edx = wavs/x.wav -> eax = not 0 if the files the game opens for
        push    esi                                # it are there: hqwavs/x.ogg and lqwavs/x.ogg (LoadSound: "hq" / "lq"
        push    edi                                # by the sound quality + the name with "ogg" over its last 3 letters)
        sub     esp, 72
        mov     esi, edx
        mov     edi, esp
        mov     ax, 0x7168                         # "hq"
        stosw
se_cp:
        lodsb
        stosb
        test    al, al
        jnz     se_cp
        mov     dword ptr [edi-4], 0x0067676f      # "ogg"
        mov     edx, esp
        call    fexists
        test    eax, eax
        jz      se_out
        mov     byte ptr [esp], 0x6c               # "lq"
        call    fexists
se_out:
        add     esp, 72
        pop     edi
        pop     esi
        ret
snow_vt:                                           # the shower's table, its Render = snow_tick
        .fill   23, 4, 0
snow_tick:                                         # vtShower::Render(engine, ...) - ecx = the shower: its flakes are
        pushad                                     # moved by tools/snow/flakes.c (W_FLK), then its Render draws them
        call    7f
7:      pop     ebp
        sub     ebp, offset 7b - SB
        push    [esp+36]                           # the engine
        push    ecx
        push    ebp
        lea     eax, [ebp+W_FLK]
        call    eax                                # flakes(section, shower, engine), cdecl
        add     esp, 12
        mov     eax, [ebp+W_ORIG]
        mov     [esp+28], eax                      # popad gives it back in eax
        popad
        jmp     eax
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
        cmp     dword ptr [ebp+W_SNOW], 2          # rain with a picture of its own: its sounds and its storm stay
        je      fs_smd
        mov     byte ptr [esi+0xe8], 0
        mov     ebx, 0xb0
        cmp     dword ptr [ebp+W_SND], 0           # a sound for the snow (wind): the shower's own loop stays, and
        je      fs_sm                              # fs_vol below puts the map's wind in its place
        lea     edx, [ebp+W_SND+4]
        call    sndexists
        test    eax, eax                           # (its file not there: the rain's loop goes too)
        jz      fs_sm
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
fs_smd:
        mov     eax, [ebp+W_SSPD]
        mov     [esi+0x80], eax
        mov     eax, [ebp+W_SSPD+4]
        mov     [esi+0x84], eax
        mov     eax, [ebp+W_SSPD+8]
        mov     [esi+0x88], eax
        mov     eax, [ebp+W_SCOL]                  # white flakes (the rain's drops are drawn nearly black)
        test    eax, eax
        jz      fs_ncol
        mov     [esi+0x8c], eax
        mov     eax, [ebp+W_SCOL+4]
        mov     [esi+0x90], eax
fs_ncol:
        mov     eax, [ebp+W_SSIZE]                 # the drop's quad is 0x94 wide and speed x 0.004 x 0x94 long: a
        test    eax, eax                           # slow flake gets a wider quad (its picture drawn narrow to match)
        jz      fs_nsz
        mov     [esi+0x94], eax
fs_nsz:
        mov     dword ptr [esi+0xcc], 0x3f800000   # steady: vtShower's strength (sound volume, x 2000 drops) starts at
        mov     dword ptr [esi+0xd0], 0x4e6e6b28   # -0.1 (silent) and wanders -0.2..1 - the snow stays at 1: the next
        and     dword ptr [esi+0xd4], 0            # change in 1e9 frames, no slope
                                                   # this shower's Render goes through snow_tick, with a copy of its
                                                   # class' table (23 functions, Render the 10th)
        cmp     dword ptr [ebp+W_TICK], 0
        je      fs_nst
        mov     eax, [ebp+W_PACK]
        test    eax, eax
        jz      fs_nst
        mov     eax, [ebp+eax]
        add     eax, 0x90588                       # vtShower's table (vtKernel 0x99008; GetWorkPack is 0x8a80)
        cmp     [esi], eax
        jne     fs_nst                             # (another vtKernel: it snows without stopping)
        push    esi
        push    edi
        push    ecx
        mov     esi, eax
        lea     edi, [ebp+snow_vt-SB]
        mov     ecx, 23
        rep movsd
        pop     ecx
        pop     edi
        pop     esi
        lea     eax, [ebp+snow_tick-SB]
        xchg    eax, [ebp+snow_vt-SB+36]
        mov     [ebp+W_ORIG], eax
        lea     eax, [ebp+snow_vt-SB]
        mov     [esi], eax
        and     dword ptr [ebp+W_FST], 0           # (flakes.c: a new shower)
        LOG 'I'
fs_nst:
        cmp     dword ptr [ebp+W_GTEX], 0
        je      fs_rain
        lea     edx, [ebp+W_TPATH]
        call    fexists
        test    eax, eax
        jnz     fs_thas
        LOG 'm'
        jmp     fs_rain
fs_thas:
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
        cmp     dword ptr [ebp+W_SNOW], 0
        je      fs_nfl
        cmp     dword ptr [ebp+W_ORIG], 0          # (hooked)
        je      fs_nfl
        push    0
        push    esi
        push    ebp
        lea     eax, [ebp+W_FLK]
        call    eax                                # flakes(section, shower, 0): its picture registered, here
        add     esp, 12
        LOG 'F'
fs_nfl:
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
        lea     edx, [ebp+edi+W_SND+4]
        call    sndexists
        test    eax, eax
        jnz     fs_vhas
        LOG 'w'
        jmp     fs_vn
fs_vhas:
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
        test    ebx, ebx                           # the loop (+0xB0): vtShower started its own when shown
        jnz     fs_vn                              # (SetVisible) - the new one is started here, looping
        test    eax, eax
        jz      fs_vn
        cmp     dword ptr [ebp+W_PLAY], 0
        je      fs_vn
        cmp     byte ptr [esi+0x6c], 0             # not shown yet: SetVisible will start it
        je      fs_vn
        push    1
        push    eax
        mov     eax, [ebp+W_PLAY]
        call    dword ptr [ebp+eax]
        add     esp, 8
        LOG 'P'
fs_vn:
        inc     ebx
        cmp     ebx, 7
        jb      fs_v
fs_done:
        LOG 'Z'
        popad
        ret

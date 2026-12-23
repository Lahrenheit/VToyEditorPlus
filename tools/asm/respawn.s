# Code of the ".vtoyr" section that patch_floor_weapon (vtoy/dllpatch.py) adds to a copy of a weapon DLL
# (mp_Cetme.dll -> mp_Cetme@g.dll, mp_Cetme@r30.dll ...) for the weapons a map puts on the floor.  Assembled with GNU as
# (tools/asm/build_r.sh); the bytes are pasted into dllpatch.py (_WR_CODE).
#
# 1. Taking it never leaves a weapon at the player's feet (every copy).  Every player carries one weapon of each group
# (pistol / rifles / heavy / mines: the mode hands them out).  Taking a weapon of a group he already has swaps it:
# CTorrente::AddWeapon asks the server to make the old one at his feet (CREATE_NEW_WEAPON) - and the server gives it
# back to him at once (he is standing on it), which drops the other one, and so on without end: the game closes.
# Get (vtable slot 7) is hooked: for the player of this machine (CGame::mainCharacter), the weapon of the same group
# he carries gets 0 ammo first; AddWeapon drops nothing with 0 ammo and swaps as always.
#
# 2. Weapons that come back some seconds after they are taken, like the health packs (DELAY > 0).
# How: the map stacks several copies of the weapon at the same place (the editor does it).  Each copy registers in a
# table when the game sets it up (InitBonus).  The first one of a place is ACTIVE (seen, can be taken); the others
# WAIT: hidden (ActorSetVisible 0 every frame) and CheckGet does nothing for them, so nobody can take them.
# The game takes an active weapon as always (CWeapon::Get: it goes to the player's hands, the server tells the
# others); its entry is then TAKEN (Get marks [w+0x1b4], the hands are [w+0x190]; or the object is destroyed).
# The copy waiting behind it sees that, waits DELAY seconds (GetTime, its own clock on every machine: no message)
# and becomes active: shown again.  Weapons dropped by dead players are the game's own ones: not touched.
# DELAY 0: copies at one place do not wait for each other (a plain weapon on the floor).
#
# Position independent: ebx = start of the section (call/pop); every address of the DLL is kept as a distance from
# the section (the PARAMS block, written by the patcher).  Hooks: the class' vtable slots 0 (deleting destructor),
# 1 (Run), 7 (Get), 8 (InitBonus), 9 (CheckGet) point here; the originals are called from here.
        .intel_syntax noprefix
        .code32
        .text
        .set P,        0x800         # PARAMS (written by the patcher)
        .set P_RUN,    P+0x00        # original Run - section
        .set P_INIT,   P+0x04        # original InitBonus - section
        .set P_CHECK,  P+0x08        # original CheckGet - section
        .set P_DTOR,   P+0x0c        # original deleting destructor - section
        .set P_GT,     P+0x10        # IAT slot of GetTime - section
        .set P_ASV,    P+0x14        # IAT slot of ActorSetVisible - section
        .set P_DELAY,  P+0x18        # float: seconds before the next copy shows
        .set P_MAXN,   P+0x1c        # entries in the table
        .set P_TOL,    P+0x20        # float: same place when every coordinate differs less than this
        .set P_N,      P+0x24        # entries used
        .set P_MINUS1, P+0x28        # float -1.0
        .set P_GET,    P+0x2c        # original Get - section
        .set P_MC,     P+0x30        # IAT slot of CGame::mainCharacter (Script.dll data) - section
        .set T,        0x2000        # the table: 32 bytes an entry
        .set E_OBJ,    0x00          # the weapon (0: gone)
        .set E_POS,    0x04          # x, y, z
        .set E_PRED,   0x10          # 1 + index of the copy it waits for (0: none)
        .set E_STATE,  0x14          # 0 waiting, 1 active, 2 taken / gone
        .set E_T0,     0x18          # float: when the one before was seen taken (-1: not yet)
        .set E_SUCC,   0x1c          # 1: a copy waits behind this one
        .set W_ACTOR,  0xa0          # CEntity: the 3D actor
        .set W_PARENT, 0x190         # CWeapon: the character holding it
        .set W_TAKEN,  0x1b4         # CWeapon::Get sets this byte
        .set W_TYPE,   0x180         # CWeapon: 5 pistol ... 16 Cetme (SetType)
        .set W_GROUP,  0x1b8         # CFireArm: 1 pistol, 2 rifles, 3 heavy, 4 mines (SetType)
        .set W_AMMO,   0x1d0
        .set C_HEALTH, 0x1b4         # CCharacter: float
        .set C_CUR,    0x1e0         # CTorrente: the weapon in the hands
        .set C_HAS,    0x560         # CTorrente: 19 x {byte has, CWeapon* weapon} (8 bytes), index = type
        .set C_SLOT,   0x564

        .globl _start, hook_dtor, hook_run, hook_init, hook_check, hook_get
_start:

# ebx = start of the section
base:
        call    1f
1:      pop     ebx
        sub     ebx, OFFSET 1b
        ret

# eax = entry of the weapon ecx (0: none); keeps ecx; uses edx
find:
        mov     edx, [ebx+P_N]
        lea     eax, [ebx+T]
2:      test    edx, edx
        jz      3f
        cmp     [eax+E_OBJ], ecx
        je      4f
        add     eax, 32
        dec     edx
        jmp     2b
3:      xor     eax, eax
4:      ret

# ---------------------------------------------------------------- CheckGet (thiscall): a waiting copy cannot be taken
hook_check:
        push    ebx
        call    base
        call    find
        test    eax, eax
        jz      5f
        cmp     DWORD PTR [eax+E_STATE], 0
        jne     5f
        pop     ebx
        ret
5:      mov     eax, [ebx+P_CHECK]
        add     eax, ebx
        pop     ebx
        jmp     eax

# ---------------------------------------------------------------- deleting destructor (thiscall, flags): gone = taken
hook_dtor:
        push    ebx
        call    base
        call    find
        test    eax, eax
        jz      6f
        mov     DWORD PTR [eax+E_STATE], 2
        mov     DWORD PTR [eax+E_OBJ], 0
6:      mov     eax, [ebx+P_DTOR]
        add     eax, ebx
        pop     ebx
        jmp     eax

# ---------------------------------------------------------------- InitBonus (thiscall, vtVector& pos): register
hook_init:
        push    ebx
        push    esi
        push    edi
        push    ebp
        mov     esi, ecx
        mov     edi, [esp+20]        # pos
        call    base
        push    edi
        mov     ecx, esi
        mov     eax, [ebx+P_INIT]
        add     eax, ebx
        call    eax                  # the original (pops pos)
        mov     ecx, esi
        call    find
        test    eax, eax
        jz      10f
        # set up again (a new round): waiting again if it waits for one, else active
        mov     DWORD PTR [eax+E_STATE], 1
        cmp     DWORD PTR [eax+E_PRED], 0
        je      9f
        mov     DWORD PTR [eax+E_STATE], 0
9:      mov     edx, [ebx+P_MINUS1]
        mov     [eax+E_T0], edx
        jmp     19f
10:     # every entry gone (a new map): start the table again
        mov     ecx, [ebx+P_N]
        lea     edx, [ebx+T]
11:     test    ecx, ecx
        jz      12f
        cmp     DWORD PTR [edx+E_OBJ], 0
        jne     13f
        add     edx, 32
        dec     ecx
        jmp     11b
12:     mov     DWORD PTR [ebx+P_N], 0
13:     mov     ecx, [ebx+P_N]
        cmp     ecx, [ebx+P_MAXN]
        jae     19f                  # full: this one stays a plain weapon
        mov     ebp, ecx
        shl     ebp, 5
        lea     ebp, [ebx+T+ebp]     # the new entry
        inc     DWORD PTR [ebx+P_N]
        mov     [ebp+E_OBJ], esi
        mov     eax, [edi]
        mov     [ebp+E_POS], eax
        mov     eax, [edi+4]
        mov     [ebp+E_POS+4], eax
        mov     eax, [edi+8]
        mov     [ebp+E_POS+8], eax
        mov     DWORD PTR [ebp+E_PRED], 0
        mov     DWORD PTR [ebp+E_STATE], 1
        mov     eax, [ebx+P_MINUS1]
        mov     [ebp+E_T0], eax
        mov     DWORD PTR [ebp+E_SUCC], 0
        # DELAY 0: no copy waits for another
        fld     DWORD PTR [ebx+P_DELAY]
        ftst
        fnstsw  ax
        fstp    st(0)
        test    ah, 0x41             # C0 / C3: delay <= 0
        jnz     19f
        # the last copy at the same place that has nobody behind it yet: wait for it
        lea     edx, [ebp-32]        # entry ecx-1 .. 0
14:     test    ecx, ecx
        jz      19f
        cmp     DWORD PTR [edx+E_OBJ], 0
        je      17f
        cmp     DWORD PTR [edx+E_SUCC], 0
        jne     17f
        xor     edi, edi             # the coordinate 0 .. 2
15:     fld     DWORD PTR [edx+E_POS+edi*4]
        fsub    DWORD PTR [ebp+E_POS+edi*4]
        fabs
        fcomp   DWORD PTR [ebx+P_TOL]
        fnstsw  ax
        test    ah, 1                # C0: |difference| < tolerance
        jz      17f                  # another place
        inc     edi
        cmp     edi, 3
        jb      15b
        mov     DWORD PTR [edx+E_SUCC], 1
        mov     [ebp+E_PRED], ecx    # 1 + index (ecx - 1)
        mov     DWORD PTR [ebp+E_STATE], 0
        jmp     19f
17:     sub     edx, 32
        dec     ecx
        jmp     14b
19:     pop     ebp
        pop     edi
        pop     esi
        pop     ebx
        ret     4

# ---------------------------------------------------------------- Run (thiscall)
hook_run:
        push    ebx
        push    esi
        push    edi
        mov     esi, ecx
        call    base
        mov     ecx, esi
        mov     eax, [ebx+P_RUN]
        add     eax, ebx
        call    eax                  # the original
        mov     ecx, esi
        call    find
        test    eax, eax
        jz      29f
        mov     edi, eax
        mov     eax, [edi+E_STATE]
        cmp     eax, 1
        jne     22f
        # active: taken?
        cmp     BYTE PTR [esi+W_TAKEN], 0
        jne     21f
        cmp     DWORD PTR [esi+W_PARENT], 0
        je      29f
21:     mov     DWORD PTR [edi+E_STATE], 2
        jmp     29f
22:     test    eax, eax
        jnz     29f
        # waiting: keep it hidden
        push    0
        push    DWORD PTR [esi+W_ACTOR]
        mov     eax, [ebx+P_ASV]
        add     eax, ebx
        call    [eax]
        add     esp, 8
        mov     eax, [edi+E_PRED]
        test    eax, eax
        jz      29f
        dec     eax
        shl     eax, 5
        lea     eax, [ebx+T+eax]
        cmp     DWORD PTR [eax+E_STATE], 2
        jne     29f
        mov     eax, [ebx+P_GT]
        add     eax, ebx
        call    [eax]                # st0 = now
        fld     DWORD PTR [edi+E_T0] # st0 = t0, st1 = now
        ftst
        fnstsw  ax
        fstp    st(0)                # st0 = now
        test    ah, 1                # C0: t0 < 0, not seen taken before
        jz      25f
        fstp    DWORD PTR [edi+E_T0] # t0 = now
        jmp     29f
25:     fsub    DWORD PTR [edi+E_T0] # st0 = now - t0
        fcomp   DWORD PTR [ebx+P_DELAY]
        fnstsw  ax
        test    ah, 1                # C0: not long enough yet
        jnz     29f
        mov     DWORD PTR [edi+E_STATE], 1
        push    1
        push    DWORD PTR [esi+W_ACTOR]
        mov     eax, [ebx+P_ASV]
        add     eax, ebx
        call    [eax]
        add     esp, 8
29:     pop     edi
        pop     esi
        pop     ebx
        ret

# ---------------------------------------------------------------- Get (thiscall, CCharacter* who): nothing left at his feet
# The same tests CWeapon::Get and CTorrente::AddWeapon make, so the ammo is only cleared when the swap does happen.
hook_get:
        push    ebx
        push    esi
        push    edi
        mov     esi, ecx             # the weapon
        mov     edi, [esp+16]        # who takes it
        call    base
        test    edi, edi
        jz      39f
        mov     eax, [ebx+P_MC]
        add     eax, ebx
        mov     eax, [eax]           # &CGame::mainCharacter
        test    eax, eax
        jz      39f
        cmp     [eax], edi           # only the player of this machine (a CTorrente)
        jne     39f
        cmp     BYTE PTR [esi+W_TAKEN], 0
        jne     39f
        cmp     DWORD PTR [esi+W_PARENT], 0
        jne     39f
        fld     DWORD PTR [edi+C_HEALTH]
        ftst
        fnstsw  ax
        fstp    st(0)
        test    ah, 0x41             # dead: Get does not give it
        jnz     39f
        mov     edx, [esi+W_TYPE]
        test    edx, edx
        jz      39f
        cmp     edx, 18
        ja      39f
        cmp     BYTE PTR [edi+edx*8+C_HAS], 0
        jne     39f                  # he has that one: only ammo
        mov     eax, [edi+C_CUR]
        test    eax, eax
        jz      39f
        cmp     edx, [eax+W_TYPE]
        je      39f
        mov     ecx, [esi+W_GROUP]
        mov     eax, 1               # the first weapon he has of that group (AddWeapon swaps that one)
31:     cmp     BYTE PTR [edi+eax*8+C_HAS], 0
        je      32f
        mov     edx, [edi+eax*8+C_SLOT]
        test    edx, edx
        jz      32f
        cmp     [edx+W_GROUP], ecx
        jne     32f
        mov     DWORD PTR [edx+W_AMMO], 0
        jmp     39f
32:     inc     eax
        cmp     eax, 19
        jb      31b
39:     mov     ecx, esi
        mov     eax, [ebx+P_GET]
        add     eax, ebx
        pop     edi
        pop     esi
        pop     ebx
        jmp     eax                  # the original (who is still on the stack)

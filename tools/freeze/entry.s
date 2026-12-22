# A Freeze Tag copy: its scene's vtable points here.  +0: Run - the rules, then the game's own Run; +8: the end of the
# scene (its deleting destructor) - the server left as it was, then the game's own; +16: what the server's table of
# functions has in place of its SendHit; +24: of its SendDead; +32: the clock's Run.
        .intel_syntax noprefix
        .code32
        .text
        .globl start
start:
        jmp     run
        .org    8
        jmp     bye
        .org    16
        jmp     hit
        .org    24
        jmp     dead
        .org    32
        jmp     clock
hit:    pushad                                     # Servidor::SendHit (ecx: the server; 0x34 bytes of arguments)
        call    2f
2:      pop     ebp
        sub     ebp, offset 2b - start
        lea     eax, [esp+36]
        mov     esi, esp
        and     esp, -16
        sub     esp, 8
        push    eax
        push    ebp
        call    freeze_hit                         # -> 1: not sent
        mov     esp, esi
        test    eax, eax
        mov     eax, [ebp+0x4000+HIT]
        mov     [esp+28], eax
        popad
        jnz     3f
        jmp     eax
3:      ret     0x34
clock:  pushad                                     # the round's clock (ContadorTiempo): before its own Run
        call    5f
5:      pop     ebp
        sub     ebp, offset 5b - start
        mov     esi, esp
        and     esp, -16
        sub     esp, 8
        push    ecx
        push    ebp
        call    freeze_clock
        mov     esp, esi
        mov     eax, [ebp+0x4000+CRUN]
        mov     [esp+28], eax
        popad
        jmp     eax
dead:   pushad                                     # Servidor::SendDead (ecx: the server; 12 bytes of arguments)
        call    4f
4:      pop     ebp
        sub     ebp, offset 4b - start
        lea     eax, [esp+36]
        mov     esi, esp
        and     esp, -16
        sub     esp, 4
        push    eax
        push    ecx
        push    ebp
        call    freeze_dead
        mov     esp, esi
        popad
        ret     12
.macro BEFORE what, then
        pushad
        call    1f
1:      pop     ebp
        sub     ebp, offset 1b - start
        mov     esi, esp
        and     esp, -16
        sub     esp, 8
        push    ecx
        push    ebp
        call    \what
        mov     esp, esi
        mov     eax, [ebp+0x4000+\then]
        add     eax, ebp
        mov     [esp+28], eax
        popad
        jmp     eax
.endm
run:    BEFORE  freeze_tick, RUN
bye:    BEFORE  freeze_bye, DTOR

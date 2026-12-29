# A mode's copy with lightning: its scene's vtable points here.  +0: Run - the bolts, then the scene's own Run; +8: the end
# of the scene (its deleting destructor); +16: the client's Run; +24: the drawing (a sprite's Render); +32: a sprite that draws nothing itself.
        .intel_syntax noprefix
        .code32
        .text
        .globl start
start:
        jmp     run
        .org    8
        jmp     bye
        .org    16
        jmp     queue
        .org    24
        jmp     draw
        .org    32
        ret     8
.macro BEFORE what, then, add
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
        mov     eax, [ebp+0x9000+\then]
        .if \add
        add     eax, ebp
        .endif
        mov     [esp+28], eax
        popad
        jmp     eax
.endm
run:    BEFORE  bolt_tick, RUN, 1
bye:    BEFORE  bolt_bye, DTOR, 1
queue:  BEFORE  bolt_queue, CRUN, 0
draw:   pushad
        call    2f
2:      pop     ebp
        sub     ebp, offset 2b - start
        mov     eax, [esp+36]
        mov     esi, esp
        and     esp, -16
        sub     esp, 8
        push    eax
        push    ebp
        call    bolt_draw
        mov     esp, esi
        popad
        ret     8

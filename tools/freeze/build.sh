#!/bin/sh
# Compiles the Freeze Tag code into vtoy/assets/freezetag.bin (gcc -m32, binutils).
set -e
cd "$(dirname "$0")"
T=$(mktemp -d)
at() { printf '#include "freeze.h"\nint x=__builtin_offsetof(P,%s); _Static_assert(sizeof(P)<=0x1000,"too long");' $1 | gcc -m32 -I. -x c -S -o - - | sed -n 's/.*\.long\s*\([0-9]*\).*/\1/p'; }
as --32 --defsym RUN=$(at run) --defsym DTOR=$(at dtor) --defsym HIT=$(at hit) --defsym CRUN=$(at crun) --defsym CAMRUN=$(at camrun) -o $T/e.o entry.s
gcc -m32 -Os -march=i686 -mpreferred-stack-boundary=2 -Oz -fno-inline-small-functions -mno-sse -mfpmath=387 -ffreestanding -fno-pic -fno-pie -fno-stack-protector -fno-jump-tables -fno-asynchronous-unwind-tables -fno-builtin -Wall -Werror -c -o $T/f.o freeze.c
if objdump -h $T/f.o | grep -E '\.(rodata|data|bss)' | awk '$3!="00000000"{exit 1}'; then :; else echo "data in memory: not position independent"; objdump -h $T/f.o; exit 1; fi
ld -m elf_i386 -Ttext 0 -e start --oformat binary -o ../../vtoy/assets/freezetag.bin $T/e.o $T/f.o
ls -l ../../vtoy/assets/freezetag.bin; rm -r $T

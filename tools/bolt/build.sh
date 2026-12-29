#!/bin/sh
# Compiles the lightning into vtoy/assets/bolt.bin (gcc -m32, binutils).
set -e
cd "$(dirname "$0")"
T=$(mktemp -d)
at() { printf '#include "bolt.h"\nint x=__builtin_offsetof(P,%s); _Static_assert(sizeof(P)<=0xc00,"too long");' $1 | gcc -m32 -I. -x c -S -o - - | sed -n 's/.*\.long\s*\([0-9]*\).*/\1/p'; }
as --32 --defsym RUN=$(at run) --defsym DTOR=$(at dtor) --defsym CRUN=$(at crun) -o $T/e.o entry.s
gcc -m32 -Os -march=i686 -mno-sse -mfpmath=387 -ffreestanding -fno-pic -fno-pie -fno-stack-protector -fno-jump-tables -fno-asynchronous-unwind-tables -fno-builtin -fno-toplevel-reorder -Wall -Werror -c -o $T/f.o bolt.c
if objdump -h $T/f.o | grep -E '\.(rodata|data|bss)' | awk '$3!="00000000"{exit 1}'; then :; else echo "data in memory: not position independent"; objdump -h $T/f.o; exit 1; fi
ld -m elf_i386 -Ttext 0 -e start --oformat binary -o ../../vtoy/assets/bolt.bin $T/e.o $T/f.o
ls -l ../../vtoy/assets/bolt.bin; rm -r $T

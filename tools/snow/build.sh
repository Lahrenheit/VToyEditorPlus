#!/bin/sh
# Compiles the snow's flakes into vtoy/assets/flakes.bin (gcc -m32, binutils).
set -e
cd "$(dirname "$0")"
T=$(mktemp -d)
gcc -m32 -Os -march=i686 -mno-sse -mfpmath=387 -ffreestanding -fno-pic -fno-pie -fno-stack-protector -fno-jump-tables -fno-asynchronous-unwind-tables -fno-builtin -fno-toplevel-reorder -Wall -Werror -c -o $T/f.o flakes.c
if objdump -h $T/f.o | grep -E '\.(rodata|data|bss)' | awk '$3!="00000000"{exit 1}'; then :; else echo "data in memory: not position independent"; objdump -h $T/f.o; exit 1; fi
printf '.globl start\nstart: jmp flakes\n' | as --32 -o $T/e.o -
ld -m elf_i386 -Ttext 0 -e start --oformat binary -o ../../vtoy/assets/flakes.bin $T/e.o $T/f.o
ls -l ../../vtoy/assets/flakes.bin; rm -r $T

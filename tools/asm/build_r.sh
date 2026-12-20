#!/bin/sh
# Assemble respawn.s and print the bytes for _WR_CODE in vtoy/dllpatch.py (needs GNU as / objcopy / nm, 32-bit).
set -e
cd "$(dirname "$0")"
as --32 -o /tmp/wr.o respawn.s
objcopy -O binary -j .text /tmp/wr.o /tmp/wr.bin
python3 - <<'PY'
import subprocess
b = open('/tmp/wr.bin', 'rb').read()
sym = {l.split()[2]: int(l.split()[0], 16) for l in subprocess.run(['nm', '/tmp/wr.o'], capture_output=True, text=True).stdout.splitlines() if len(l.split()) == 3}
for k in ('hook_dtor', 'hook_run', 'hook_init', 'hook_check', 'hook_get'):
    print(f"_WR_{k[5:].upper()} = {hex(sym[k])}")
h = b.hex()
print('_WR_CODE = bytes.fromhex(')
for i in range(0, len(h), 100): print('    "' + h[i:i+100] + '"')
print(')')
PY

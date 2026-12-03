#!/bin/sh
# Rebuild payload.bin and meta.json from inj.c.
#
# The payload links against the PLT addresses of the stock module (inj.ld) so
# that the rel32 calls are well formed; patch_gmod_fonts.py rewrites those
# relocations for the build it is patching.
set -eu
cd "$(dirname "$0")"
cc -c -O2 -fPIC -fno-stack-protector -fno-asynchronous-unwind-tables \
   -mno-red-zone -o inj.o inj.c
ld -T inj.ld -o inj.elf inj.o
python3 gen_meta.py inj.elf
rm -f inj.o inj.elf

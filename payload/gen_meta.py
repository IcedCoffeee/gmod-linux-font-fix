#!/usr/bin/env python3
"""Emit payload/meta.json and payload/payload.bin from the linked payload.

The payload is position independent; meta.json lists the byte offsets the
patcher needs:

  symbols     byte offset of each payload symbol from the start of the blob
  calls       offsets of call/jmp rel32 instructions that target module
              functions, with the symbol name the patcher must resolve
  disp_off    offset of the weight displacement byte in gmod_call_getfile

Requires pyelftools (development only; patching does not).
"""
import json
import struct
import sys
from pathlib import Path

from elftools.elf.elffile import ELFFile


def main():
    elf_path = Path(sys.argv[1])
    out = elf_path.parent
    with open(elf_path, "rb") as f:
        elf = ELFFile(f)
        text = elf.get_section_by_name(".text")
        base = text["sh_addr"]
        blob = text.data()
        symbols = {}
        external = {}
        for sym in elf.get_section_by_name(".symtab").iter_symbols():
            if not sym.name or not sym["st_value"]:
                continue
            if base <= sym["st_value"] < base + len(blob):
                symbols[sym.name] = sym["st_value"] - base
            elif sym["st_shndx"] == "SHN_ABS":
                external[sym["st_value"]] = sym.name

    # Every external call in the payload is a rel32 call or tail jump. A few
    # bytes inside data could also look like one, so only record a target
    # that is an absolute linker-script symbol.
    calls = []
    for i in range(len(blob) - 5):
        if blob[i] not in (0xE8, 0xE9):
            continue
        target = base + i + 5 + struct.unpack_from("<i", blob, i + 1)[0]
        if target in external:
            calls.append([i, external[target]])

    start = symbols["gmod_call_getfile"]
    disp_off = next(
        i + 2 for i in range(start, start + 16)
        if blob[i] == 0x8B and blob[i + 1] == 0x45
    )

    (out / "payload.bin").write_bytes(blob)
    (out / "meta.json").write_text(json.dumps({
        "symbols": symbols,
        "calls": calls,
        "disp_off": disp_off,
    }, indent=2, sort_keys=True) + "\n")
    print("payload: %d bytes, %d symbols, %d external calls"
          % (len(blob), len(symbols), len(calls)))


if __name__ == "__main__":
    main()

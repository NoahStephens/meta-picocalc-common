#!/usr/bin/env python3
"""Validate Cortex-M startup vectors and the remoteproc ELF load contract."""
from pathlib import Path
from struct import unpack_from
from elftools.elf.elffile import ELFFile

root = Path(__file__).resolve().parents[1] / "firmware"

def check(ok, what):
    if not ok:
        raise ValueError(what)

for target in ("plain", "shield"):
    directory = root / "zephyr-luckfox-lyra/build" / target / "zephyr"
    with (directory / "zephyr.elf").open("rb") as stream:
        elf = ELFFile(stream)
        segments = list(elf.iter_segments(type="PT_LOAD"))
        check(elf["e_machine"] == "EM_ARM" and elf.elfclass == 32 and elf.little_endian, target)
        check(len(segments) == 1, "expected a single TCM segment")
        seg = segments[0]
        check(seg["p_paddr"] == seg["p_vaddr"] == 0 and
              8 <= seg["p_filesz"] <= seg["p_memsz"] <= 16384, "invalid TCM layout")
        sp, reset = unpack_from("<II", seg.data())
        check(0 < sp <= 16384 and sp % 8 == 0, "M0 stack")
        check(reset == elf["e_entry"] and reset & 1 and reset < seg["p_filesz"], "M0 reset")
        check((b'MCHN'[::-1] in seg.data()) == (target == "shield"), "heartbeat magic")
        print(target, seg["p_memsz"], "bytes TCM", hex(reset))

binary = (root / "zephyr-picocalc/build/stm32/zephyr/zephyr.bin").read_bytes()
sp, reset = unpack_from("<II", binary)
check(0x20000000 < sp <= 0x20005000 and sp % 8 == 0, "STM32 stack")
check(reset & 1 and 0x08000000 <= reset < 0x08000000 + len(binary) <= 0x08010000, "STM32 reset")
print("STM32", len(binary), "bytes flash", hex(reset))

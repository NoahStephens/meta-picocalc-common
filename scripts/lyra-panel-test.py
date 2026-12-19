#!/usr/bin/env python3
"""Temporary LCD color bars on a stock RK3506G Lyra installed in a PicoCalc V2."""
import fcntl
import os
import struct
import time
from pathlib import Path

# Linux gpio v1 line handle. Request only the five unused GPIO0 lines.
# Order is reset, D/C, CS, MOSI, clock. The kernel rejects busy lines.
def claim():
    if b"rockchip,rk3506g-demo-display-control" not in Path("/proc/device-tree/compatible").read_bytes():
        raise SystemExit("Expected the stock Lyra RK3506G device tree")
    if Path("/sys/class/gpio/gpiochip0/label").read_text().strip() != "gpio0":
        raise SystemExit("Unexpected GPIO bank")
    req = bytearray(364)
    struct.pack_into("5I", req, 0, 2, 3, 4, 6, 7)
    struct.pack_into("I", req, 256, 2)  # output
    req[260:265] = bytes([1, 0, 1, 0, 0])
    req[324:332] = b"pc-panel"
    struct.pack_into("I", req, 356, 5)
    with open("/dev/gpiochip0", "rb", buffering=0) as chip:
        fcntl.ioctl(chip, 0xc16cb403, req)
    return struct.unpack_from("i", req, 360)[0]


def show(fd):
    set_lines = 0xc040b409
    def pins(reset=1, dc=1, cs=0, data=0, clock=0):
        return bytearray([reset, dc, cs, data, clock] + [0] * 59)

    def send(buf, dc=1):
        levels = [[pins(dc=dc, data=b, clock=c) for c in (0, 1)] for b in (0, 1)]
        for byte in buf:
            for bit in range(7, -1, -1):
                lo, hi = levels[(byte >> bit) & 1]
                fcntl.ioctl(fd, set_lines, lo)
                fcntl.ioctl(fd, set_lines, hi)

    def command(code, *data):
        send([code], 0)
        send(data)

    try:
        for value in (1, 0, 1):
            fcntl.ioctl(fd, set_lines, pins(reset=value, cs=1))
            time.sleep(0.15)
        # ILI9488, 16-bit SPI pixel format as used by the PicoCalc BSP.
        command(0x36, 0x48)
        command(0x3a, 0x55)
        command(0x21)
        command(0x11)
        time.sleep(0.15)
        command(0x29)
        time.sleep(0.15)
        command(0x2a, 0, 0, 1, 63)
        command(0x2b, 0, 0, 1, 63)
        command(0x2c)
        row = b"".join(struct.pack(">H", c) * 40 for c in
                       (0xffff, 0xffe0, 0x07ff, 0x07e0, 0xf81f, 0xf800, 0x001f, 0))
        for y in range(320):
            send(row if 4 <= y < 316 else b"\xff" * 640)
            if y % 80 == 79:
                print("Rows sent:", y + 1, flush=True)
    finally:
        fcntl.ioctl(fd, set_lines, pins(cs=1))
        os.close(fd)


if __name__ == "__main__":
    show(claim())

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


def pixel_writer(fd):
    """Optional RK3506 fast path, limited to the GPIO lines claimed above."""
    import ctypes
    import mmap

    lib = Path(__file__).with_name("pixels.so")
    if not lib.exists():
        return None
    reg = Path("/proc/device-tree/pinctrl/gpio@ff940000/reg").read_bytes()
    if reg != struct.pack(">II", 0xff940000, 0x200):
        raise RuntimeError("Unexpected GPIO0 register range")
    dev = os.open("/dev/mem", os.O_RDWR | os.O_SYNC)
    try:
        mem = mmap.mmap(dev, 4096, offset=0xff940000)
    finally:
        os.close(dev)
    if struct.unpack_from("<I", mem, 0x78)[0] != 0x010219c8:
        raise RuntimeError("Expected RK3506 GPIO v2.2")
    port = ctypes.c_uint.from_buffer(mem)
    write = ctypes.CDLL(str(lib.resolve())).send_pixels
    write.argtypes = [ctypes.POINTER(ctypes.c_uint), ctypes.c_char_p, ctypes.c_uint]
    write.restype = None

    def pixels(data):
        # Enter data mode with clock low before handing off to the transfer loop.
        fcntl.ioctl(fd, 0xc040b409, bytearray([1, 1, 0, 0, 0] + [0] * 59))
        write(ctypes.byref(port), data, len(data))

    return pixels


def init_panel(fd):
    pixels = pixel_writer(fd)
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

    def window(x, y, width, height):
        if not (0 <= x < x + width <= 320 and 0 <= y < y + height <= 320):
            raise ValueError("Invalid panel window")
        command(0x2a, *struct.pack(">HH", x, x + width - 1))
        command(0x2b, *struct.pack(">HH", y, y + height - 1))
        command(0x2c)
        return pixels or send

    return window


def release(fd):
    fcntl.ioctl(fd, 0xc040b409, bytearray([1, 1, 1, 0, 0] + [0] * 59))
    os.close(fd)


def show(fd):
    try:
        send = init_panel(fd)(0, 0, 320, 320)
        row = b"".join(struct.pack(">H", c) * 40 for c in
                       (0xffff, 0xffe0, 0x07ff, 0x07e0, 0xf81f, 0xf800, 0x001f, 0))
        for y in range(320):
            send(row if 4 <= y < 316 else b"\xff" * 640)
            if y % 80 == 79:
                print("Rows sent:", y + 1, flush=True)
    finally:
        release(fd)


if __name__ == "__main__":
    show(claim())

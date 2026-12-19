#!/usr/bin/env python3
"""Read the PicoCalc companion on the stock Lyra, optionally set both backlights."""
import fcntl
import os
import struct
import sys
from pathlib import Path


def request(pin):
    # Linux gpiohandle_request, output with open drain and initial value high.
    req = bytearray(364)
    struct.pack_into("I", req, 0, pin)
    struct.pack_into("I", req, 256, 2 | 8)
    req[260] = 1
    req[324:330] = b"pc-i2c"
    struct.pack_into("I", req, 356, 1)
    with open("/dev/gpiochip0", "rb", buffering=0) as chip:
        fcntl.ioctl(chip, 0xc16cb403, req)
    return struct.unpack_from("i", req, 360)[0]


def get(pin):
    data = bytearray(64)
    fcntl.ioctl(pin, 0xc040b408, data)
    return data[0]


def put(pin, value):
    data = bytearray(64)
    data[0] = value
    fcntl.ioctl(pin, 0xc040b409, data)
    if pin == scl and value:
        for _ in range(1000):
            if get(pin):
                return
        raise RuntimeError("SCL held low")


def start():
    put(sda, 1)
    put(scl, 1)
    if not get(sda):
        raise RuntimeError("SDA held low")
    put(sda, 0)
    put(scl, 0)


def stop():
    put(scl, 0)
    put(sda, 0)
    put(scl, 1)
    put(sda, 1)


def bit(value):
    put(sda, value)
    put(scl, 1)
    result = get(sda)
    put(scl, 0)
    return result


def send(value):
    for shift in range(7, -1, -1):
        bit((value >> shift) & 1)
    if bit(1):
        raise RuntimeError("No ACK for " + hex(value))


def read(last):
    value = 0
    for _ in range(8):
        value = value * 2 + bit(1)
    bit(int(last))
    return value


def transaction(reg, value=None):
    start()
    try:
        send(0x1f << 1)
        if value is not None:
            if reg not in (5, 10) or not 0 <= value <= 255:
                raise ValueError("Only 0-255 brightness writes are supported")
            send(reg | 0x80)
            send(value)
            return
        send(reg)
        start()
        send(0x1f << 1 | 1)
        return read(False), read(True)
    finally:
        stop()


if __name__ == "__main__":
    if len(sys.argv) not in (1, 3):
        raise SystemExit("Usage: lyra-companion-test.py [lcd keyboard]")
    if b"rockchip,rk3506g-demo-display-control" not in Path("/proc/device-tree/compatible").read_bytes():
        raise SystemExit("Expected the stock Lyra RK3506G device tree")
    if Path("/sys/class/gpio/gpiochip0/label").read_text().strip() != "gpio0":
        raise SystemExit("Unexpected GPIO bank")
    scl, sda = request(10), request(11)
    try:
        if transaction(1) != (1, 0):
            raise SystemExit("Expected the Zephyr companion")
        levels = [int(arg) for arg in sys.argv[1:]]
        if any(not 0 <= v <= 255 for v in levels):
            raise SystemExit("Brightness must be 0-255")
        for reg, value in zip((5, 10), levels):
            transaction(reg, value)
            if transaction(reg) != (reg, value):
                raise SystemExit("Brightness readback mismatch")
        battery = transaction(11)[1]
        print("Battery", battery & 127, "% charging", bool(battery & 128))
        print("LCD", transaction(5)[1], "keyboard", transaction(10)[1])
        print("Key queue depth", transaction(4)[0])
    finally:
        os.close(sda)
        os.close(scl)

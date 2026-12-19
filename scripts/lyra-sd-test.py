#!/usr/bin/env python3
"""Read the PicoCalc SPI SD card twice on a stock Lyra. No filesystem writes."""
import binascii
import fcntl
import os
import struct
import time
from pathlib import Path


def claim(pins, outputs=None):
    req = bytearray(364)
    struct.pack_into(f"{len(pins)}I", req, 0, *pins)
    struct.pack_into("I", req, 256, (1 | 32) if outputs is None else 2)
    if outputs:
        req[260:260 + len(pins)] = bytes(outputs)
    req[324:329] = b"pc-sd"
    struct.pack_into("I", req, 356, len(pins))
    with open("/dev/gpiochip1", "rb", buffering=0) as chip:
        fcntl.ioctl(chip, 0xc16cb403, req)
    return struct.unpack_from("i", req, 360)[0]


def inputs():
    data = bytearray(64)
    fcntl.ioctl(rx, 0xc040b408, data)
    return data[0], data[1]


def transfer(value=255, cs=0):
    result = 0
    data = bytearray(64)
    data[2] = cs
    for bit in range(7, -1, -1):
        data[0] = (value >> bit) & 1
        data[1] = 0
        fcntl.ioctl(tx, 0xc040b409, data)
        data[1] = 1
        fcntl.ioctl(tx, 0xc040b409, data)
        result = result * 2 + inputs()[0]
    data[1] = 0
    fcntl.ioctl(tx, 0xc040b409, data)
    return result


def command(index, arg=0):
    transfer(cs=1)
    transfer()
    for byte in bytes([64 + index]) + arg.to_bytes(4, 'big') + bytes([{0: 0x95, 8: 0x87}.get(index, 1)]):
        transfer(byte)
    for _ in range(16):
        response = transfer()
        if response < 128:
            return response
    raise RuntimeError(f"CMD{index} timed out")


def receive(size):
    return bytes(transfer() for _ in range(size))


def block(index, size, arg=0):
    status = command(index, arg)
    if status:
        raise RuntimeError(f"CMD{index} error {status:#x}")
    end = time.monotonic() + 2
    while True:
        token = transfer()
        if token == 0xfe:
            break
        if token != 255 or time.monotonic() >= end:
            raise RuntimeError(f"CMD{index} data token {token:#x}")
    data = receive(size)
    if binascii.crc_hqx(data, 0) != int.from_bytes(receive(2), "big"):
        raise RuntimeError(f"CMD{index} CRC mismatch")
    return data


def test():
    for _ in range(12):
        transfer(cs=1)
    for _ in range(5):
        if command(0) == 1:
            break
    else:
        raise RuntimeError("Card did not enter SPI idle")
    version = command(8, 0x1aa)
    if version == 1:
        if receive(4)[2:] != b'\x01\xaa':
            raise RuntimeError("Unexpected CMD8 echo")
    elif version != 5:
        raise RuntimeError("Invalid card response")
    for _ in range(150):
        if command(55) > 1:
            raise RuntimeError("Not an SD card")
        if command(41, 0x40000000 if version == 1 else 0) == 0:
            break
        time.sleep(0.01)
    else:
        raise RuntimeError("Card did not become ready")
    if command(58):
        raise RuntimeError("Cannot read OCR")
    hc = receive(4)[0] & 64
    if not hc and command(16, 512):
        raise RuntimeError("Cannot set sector size")
    csd = int.from_bytes(block(9, 16), 'big')
    if csd >> 126 == 1:
        capacity = (((csd >> 48) & 0x3fffff) + 1) * 524288
    else:
        capacity = (((csd >> 62) & 4095) + 1) << (((csd >> 47) & 7) + 2 + ((csd >> 80) & 15))
    print("Capacity in bytes:", capacity, flush=True)
    data = block(17, 512)
    if data != block(17, 512):
        raise RuntimeError("Sector reads disagree")
    print("Two matching CRC-verified sector reads. Boot signature:", data[510:].hex())
    if data[510:] != b'\x55\xaa' or data[450] not in (11, 12):
        return
    first, count = struct.unpack_from("<II", data, 454)
    if not first or not count or first + count > capacity // 512:
        raise RuntimeError("Invalid FAT partition bounds")
    scale = 1 if hc else 512
    boot = block(17, 512, first * scale)
    if boot[82:90] != b"FAT32   " or boot[510:] != b'\x55\xaa':
        raise RuntimeError("Invalid FAT32 boot sector")
    size, sectors, reserved, fats = struct.unpack_from("<HBHB", boot, 11)
    fat_size, _, _, root = struct.unpack_from("<IHHI", boot, 36)
    offset = reserved + fats * fat_size + (root - 2) * sectors
    if size != 512 or root < 2 or not 0 < offset < count:
        raise RuntimeError("Invalid FAT32 root directory")
    directory = block(17, 512, (first + offset) * scale)
    print("FAT32 partition at sector", first, "boot label", repr(boot[71:82]))
    for pos in range(0, 512, 32):
        if not directory[pos]:
            break
        if directory[pos + 11] == 8 and directory[pos] != 0xe5:
            print("Volume label:", repr(directory[pos:pos+11].rstrip()))
            break


if __name__ == "__main__":
    if b'rockchip,rk3506g-demo-display-control' not in Path('/proc/device-tree/compatible').read_bytes():
        raise SystemExit('Expected stock Lyra')
    if Path('/sys/class/gpio/gpiochip32/label').read_text().strip() != 'gpio1':
        raise SystemExit('Expected GPIO1')
    if Path('/sys/bus/spi/devices/spi1.0').exists():
        raise SystemExit('SPI1 already has a kernel driver')
    rx = claim([27, 10])  # GPIO1_D3 MISO, GPIO1_B2 active-low card detect
    print("Card detect:", "empty" if inputs()[1] else "inserted", flush=True)
    tx = claim([19, 25, 26], [1, 0, 1])  # GPIO1_C3 MOSI, D1 SCK, D2 CS
    try:
        test()
    finally:
        transfer(cs=1)
        os.close(tx)
        os.close(rx)

#!/usr/bin/env python3
"""Local 32-column Linux console for the stock Lyra RK3506G2 and PicoCalc V2."""
import fcntl
from functools import lru_cache
import importlib
import os
from pathlib import Path
import pty
import select
import struct
import termios
import time
import sys

import pyte

panel = importlib.import_module("lyra-panel-test")
bus = importlib.import_module("lyra-companion-test")
font = Path(__file__).with_name("font.bin").read_bytes()
if len(font) != 95 * 20:
    raise ValueError("Need the Zephyr 10x16 CFB font")
COLS, ROWS = 32, 19
FG, BG, TITLE = b'\xe7\xff', b'\x00\x22', b'\x06\x55'


@lru_cache(maxsize=256)
def glyph(char, inverse, title):
    code = ord(char) if len(char) == 1 else 63
    offset = 20 * ((code if 32 <= code <= 126 else 63) - 32)
    fg, bg = (BG, TITLE) if title else (FG, BG)
    if inverse:
        fg, bg = bg, fg
    return [b''.join(fg if font[offset + 2*x + y//8] & (1 << (y % 8))
                     else bg for x in range(10)) for y in range(16)]


class Display:
    def __init__(self, window):
        self.window = window
        self.old = [[None] * COLS for _ in range(ROWS + 1)]

    def draw(self, y, text, cursor=-1):
        cells = [(c, x == cursor) for x, c in enumerate(text[:COLS].ljust(COLS))]
        old = self.old[y]
        dirty = [x for x in range(COLS) if cells[x] != old[x]]
        if not dirty:
            return
        left, right = dirty[0], dirty[-1] + 1
        chars = [glyph(c, inv, y == 0) for c, inv in cells[left:right]]
        send = self.window(left*10, y*16, (right-left)*10, 16)
        send(b''.join(b''.join(line) for line in zip(*chars)))
        self.old[y] = cells


special = {
    8: b'\x7f', 9: b'\t', 10: b'\r', 0xb1: b'\x1b', 0xd4: b'\x1b[3~',
    0xb4: b'\x1b[D', 0xb5: b'\x1b[A', 0xb6: b'\x1b[B', 0xb7: b'\x1b[C',
}
shifted = dict(zip("1234567890-[];'/.,`\\+", '!@#$%^&*()_{}:"?><~|='))


def keyboard(held):
    for _ in range(min(bus.transaction(4)[0], 31)):
        state, key = bus.transaction(9)
        if state == 3:
            held.discard(key)
            continue
        if state != 1:
            continue
        held.add(key)
        if key in special:
            yield special[key]
        elif 32 <= key <= 126:
            c = chr(key)
            if held.intersection((0xa2, 0xa3)):
                c = shifted.get(c, c.upper())
            if 0xa5 in held and c.isalpha():
                c = chr(ord(c.upper()) & 31)
            yield c.encode()


def run(display):
    screen = pyte.Screen(COLS, ROWS)
    stream = pyte.ByteStream(screen)
    pid, master = pty.fork()
    if pid == 0:
        fcntl.ioctl(0, termios.TIOCSWINSZ, struct.pack("HHHH", ROWS, COLS, 0, 0))
        os.chdir("/tmp")
        os.environ.update(TERM="linux", PS1="lyra:\\w# ", HISTFILE="/dev/null")
        if "--shell" not in sys.argv:
            os.execl("/bin/login", "login")
        os.execl('/bin/sh', 'sh', '-c',
                 'uname -sr; hostname; echo; exec /bin/bash --noprofile --norc -i')
    started = time.monotonic()
    display.draw(0, "  PicoCalc   /   Luckfox Lyra")
    held = set()
    ready = False
    try:
        while True:
            changed = select.select([master], [], [], 0.025)[0]
            if changed:
                try:
                    buf = os.read(master, 8192)
                except OSError as err:
                    if err.errno == 5:  # PTY closed
                        break
                    raise
                if not buf:
                    break
                stream.feed(buf)
            if changed or not ready:
                cursor = screen.cursor
                for y, text in enumerate(screen.display):
                    col = cursor.x if y == cursor.y and not cursor.hidden else -1
                    display.draw(y + 1, text, col)
            if not ready:
                # Never execute stale keystrokes collected before the prompt was visible.
                for _ in range(32):
                    if bus.transaction(9)[0] == 0:
                        break
                else:
                    if bus.transaction(4)[0]:
                        raise RuntimeError("Keyboard FIFO did not drain")
                ready = True
                print("Console ready, full frame %.3fs" % (time.monotonic() - started), flush=True)
            for key in keyboard(held):
                os.write(master, key)
    finally:
        os.close(master)


if __name__ == "__main__":
    fd = panel.claim()
    try:
        bus.scl, bus.sda = bus.request(10), bus.request(11)
        if bus.transaction(1) != (1, 0):
            raise SystemExit("Expected Zephyr companion")
        bus.transaction(5, 190)
        run(Display(panel.init_panel(fd)))
    finally:
        panel.release(fd)

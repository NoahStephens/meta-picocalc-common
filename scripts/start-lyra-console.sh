#!/usr/bin/env bash
# Start or install a local terminal on a stock Buildroot Lyra over ADB.
set -euo pipefail
cd "$(dirname "$0")"
: "${ZEPHYR_BASE:?Set ZEPHYR_BASE to your Zephyr checkout for the Droid Sans Mono font}"
cc=${CC:-arm-zephyr-eabi-gcc}
if [[ -n ${ZEPHYR_SDK_INSTALL_DIR:-} && -z ${CC:-} ]]; then
    cc="$ZEPHYR_SDK_INSTALL_DIR/gnu/arm-zephyr-eabi/bin/arm-zephyr-eabi-gcc"
fi
[[ $# == 0 || ( $# == 1 && ( $1 == --shell || $1 == --install ) ) ]] || { echo 'Usage: start-lyra-console.sh [--shell|--install]' >&2; exit 2; }
adb shell 'grep -q "^Luckfox Lyra" /proc/device-tree/model && test -c /dev/gpiochip0'
stage=$(mktemp -d)
trap 'rm -rf "$stage"' EXIT
python3 -m pip install --target "$stage" --no-compile --only-binary=:all: --platform any --abi none --implementation py pyte==0.8.2 wcwidth==0.9.6
python3 - "$ZEPHYR_BASE/subsys/fb/cfb_fonts.c" "$stage/font.bin" <<'PY'
from pathlib import Path
import re, sys
data = Path(sys.argv[1]).read_text().split('cfb_font_1016')[1].split('};')[0]
font = bytes(int(v, 16) for v in re.findall(r'0x[0-9a-fA-F]{2}', data))
if len(font) != 1900:
    raise SystemExit("Expected Zephyr's 10x16 Droid Sans Mono font")
Path(sys.argv[2]).write_bytes(font)
PY
"$cc" -mcpu=cortex-a7 -mfloat-abi=hard -O3 -Wall -Wextra -fPIC -nostdlib -ffreestanding \
    -shared -Wl,-soname,pixels.so -o "$stage/pixels.so" lyra-pixels.c
cp lyra-{panel-test,companion-test,console,sd-test}.py "$stage/"
if [[ ${1:-} == --install ]]; then
    adb shell 'test "$(id -u)" = 0 && grep -q "^tty1::respawn:" /etc/inittab && test ! -e /opt/picocalc && mkdir -m 700 /opt/picocalc'
    cp lyra-login "$stage/"
    adb push "$stage/." /opt/picocalc/
    adb shell 'set -e
        chmod -R go-rwx /opt/picocalc
        chmod 755 /opt/picocalc/lyra-login
        grep -qxF "null::respawn:/opt/picocalc/lyra-login" /etc/inittab ||
            echo "null::respawn:/opt/picocalc/lyra-login" >>/etc/inittab
        sync'
    echo "Installed PicoCalc login. Reboot the Lyra to start it."
    exit
fi
# Keep native code private and refuse to replace any running terminal.
dest=$(adb shell 'umask 077; mktemp -d /tmp/lyra-term.XXXXXX' | tr -d '\r')
[[ "$dest" =~ ^/tmp/lyra-term\.[a-zA-Z0-9]+$ ]] || exit 1
adb push "$stage/." "$dest/"
adb shell "cd '$dest' || exit 1; setsid python3 -u lyra-console.py ${1:-} </dev/null >console.log 2>&1 & echo \$! > console.pid"
sleep 4
adb shell "cd '$dest' && cat console.log && grep -q 'Console ready' console.log"
echo "Running on the Lyra in $dest"

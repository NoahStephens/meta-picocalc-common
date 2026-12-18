#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
root=$PWD
lyra=$(cd firmware/zephyr-luckfox-lyra && pwd)
pico=$(cd firmware/zephyr-picocalc && pwd)
out=$root/recipes-bsp/zephyr-firmware/files
case ${1:-all} in
    all|firmware)
        : "${ZEPHYR_BASE:?Activate your Zephyr west workspace and set ZEPHYR_BASE}"
        west build -p auto -d "$lyra/build/plain" -b luckfox_lyra "$lyra/samples/heartbeat" -- \
            -DZEPHYR_EXTRA_MODULES="$lyra"
        west build -p auto -d "$lyra/build/shield" -b luckfox_lyra_picocalc "$lyra/samples/heartbeat" -- \
            "-DZEPHYR_EXTRA_MODULES=$lyra;$pico" -DSHIELD=picocalc
        west build -p auto -d "$pico/build/stm32" -b picocalc "$pico/samples/companion" -- \
            -DZEPHYR_EXTRA_MODULES="$pico"
        python3 scripts/verify.py
        mkdir -p "$out"
        objcopy=$(sed -n 's/^CMAKE_OBJCOPY:FILEPATH=//p' "$lyra/build/shield/CMakeCache.txt")
        "$objcopy" --strip-debug "$lyra/build/shield/zephyr/zephyr.elf" "$out/rk3506-m0.elf"
        chmod 0644 "$out/rk3506-m0.elf"
        install -m 0644 "$pico/build/stm32/zephyr/zephyr.bin" "$out/picocalc-stm32.bin"
        [[ ${1:-all} == firmware ]] && exit 0
        ;;
    image) ;;
    *) echo "Usage: $0 [firmware|image|all]" >&2; exit 2 ;;
esac
[[ -s "$out/rk3506-m0.elf" && -s "$out/picocalc-stm32.bin" ]] || {
    echo "Run the firmware stage first" >&2; exit 1
}
exec kas build kas/picocalc-lyra.yml

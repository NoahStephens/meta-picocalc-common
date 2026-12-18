#!/bin/sh
# Run on the booted Lyra. Read-only, no /dev/mem access or remoteproc writes.
set -eu
mcu=/sys/bus/platform/devices/fff88000.mcu
status=$mcu/m0_status
if [ ! -r "$status" ]; then
    echo "Missing M0 status. Check the Lyra device tree and rk3506_rproc module." >&2
    exit 1
fi

sample() {
    line=$(cat "$status")
    echo "$line" >&2
    for field in $line; do
        case $field in
            loops=*) echo "${field#loops=}"; return 0 ;;
        esac
    done
    echo "No valid Zephyr heartbeat" >&2
    return 1
}

first=$(sample)
sleep 3
second=$(sample)
if [ "$second" -le "$first" ]; then
    echo "M0 counter stalled or reset" >&2
    exit 1
fi
echo "M0 heartbeat advanced by $((second - first)) in three seconds"

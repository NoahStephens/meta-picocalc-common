# Luckfox Lyra RK3506G2 Cortex-M0

This Zephyr module targets Linux remoteproc on a Lyra. Both targets run
from 16 KiB SRAM mapped at local address zero. HCLK_M0 defaults to 187.5 MHz
as observed on the attached Lyra under Linux 6.1.99. Check hclk_m0 in
/sys/kernel/debug/clk/clk_summary on the deployed kernel and adjust
CONFIG_SYS_CLOCK_HW_CYCLES_PER_SEC if the clock tree differs.

With an active west workspace and ZEPHYR_BASE set, run here.

```sh
west build -b luckfox_lyra -d build/plain samples/heartbeat -- \
  -DZEPHYR_EXTRA_MODULES="$PWD"
west build -b luckfox_lyra_picocalc -d build/shield samples/heartbeat -- \
  "-DZEPHYR_EXTRA_MODULES=$PWD;$PWD/../zephyr-picocalc" -DSHIELD=picocalc
```

Use zephyr/zephyr.elf with the matching 16 KiB remoteproc driver. The plain
sample increments a local counter. The shield sample also publishes a status
block to DDR at 0x03c00000. **Boot the matching meta-picocalc device tree
before loading the shield sample.** Ordinary Linux images can allocate this
address for other purposes.

The shield describes the connector and reserves its buses for Linux. The M0
port supports core execution and SysTick only. There is no M0 GPIO, pinmux,
console, external IRQ routing or flash runner. The STM32 is a separate west
build. See ../../README.md for the integrated build and Linux checks.

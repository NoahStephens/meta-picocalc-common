# PicoCalc Lyra

This Yocto layer targets the **Luckfox Lyra RK3506G2 in a ClockworkPi PicoCalc V2**.
The machine, image, kas profile and build script follow the layout of
[meta-seeed-cm4](https://github.com/Seeed-Studio/meta-seeed-cm4).
The pinned [PicoCalc BSP](https://github.com/0xd61/meta-picocalc/tree/9140767771ae07695e71effa7ed419a6ebd27643)
supplies the Lyra boot chain, Linux 6.1, PicoCalc drivers and Walnascar distro.

| Processor | Image | Responsibility |
| --- | --- | --- |
| Three Cortex-A7 cores | picocalc-lyra-image | Linux, display, audio, storage, I²C controller and remoteproc |
| RK3506 Cortex-M0 | rk3506-m0.elf | Zephyr SysTick and a once-per-second shared-memory heartbeat |
| STM32F103x8 | picocalc-stm32.bin | Zephyr host power enable, key scanning and an I²C keyboard target |

[Zephyr PR 125984](https://github.com/zephyrproject-rtos/zephyr/pull/125984) targets
A7 execution. This project uses the out-of-tree M0 port in zephyr-luckfox-lyra.
The standalone Lyra target omits all shared DDR writes.

## GitHub Actions

Open [PicoCalc Lyra builds](https://github.com/NoahStephens/meta-picocalc-common/actions/workflows/picocalc.yml)
and select **Run workflow** on master. Choose **all** for firmware and
a compressed Yocto SD image, or **firmware** for just Zephyr. Cold cache
skips the Yocto shared-state restore. Runs are manual. Download the artifacts
from the run summary within 14 days and verify them with `sha256sum -c SHA256SUMS`
after extracting each archive into its own directory.

The firmware artifact includes the STM32 BIN and HEX, the PicoCalc M0 ELF
and the standalone Lyra ELF. The Linux job verifies the same run's firmware
and packages the PicoCalc images. It never programs attached hardware.
The source modules under firmware/ are the inputs to both CI and local builds.

## Local build

Activate a west workspace with Zephyr, CMSIS and STM32 HAL
modules. The local build used Zephyr af17c0c8aa2a82a0b714a423915ad3610063ee68,
SDK 1.0.1 with arm-zephyr-eabi, and west 1.5.0. Set ZEPHYR_BASE to its Zephyr
checkout. Run in this layer.

```sh
./build-picocalc-lyra-image.sh firmware
./build-picocalc-lyra-image.sh image
```

The first command builds three targets, checks stack and reset vectors and
stages two generated files in recipes-bsp/zephyr-firmware/files. The second
runs kas on a Linux Yocto builder. Use kas 5.5 and allow ample disk space
(100 GiB or more recommended). When switching machines, include the two
ignored firmware files. With both toolchains available, omit the argument
to run both stages. Expected output is under build/tmp/deploy/images/picocalc-lyra/.
The base image inherits development credentials and SSH from the pinned BSP.
Change the accounts before connecting to an untrusted network.

## Test the stock Lyra before replacing Linux

With a Lyra RK3506G2 seated in a PicoCalc V2, the Zephyr companion running
and only one ADB device connected, the stock Buildroot image can run two
temporary GPIO tests. Use these only with stock pin assignments and free
GPIO0 lines 2, 3, 4, 6, 7, 10 and 11. The panel test replaces the current
LCD contents. Neither command changes the boot configuration.

```sh
adb push scripts/lyra-companion-test.py scripts/lyra-panel-test.py /tmp/
adb shell python3 /tmp/lyra-companion-test.py 210 70
adb shell python3 /tmp/lyra-panel-test.py
```

The optional 0–255 arguments set LCD and keyboard brightness. Omit them for
read-only register checks. Expect eight vertical color bars with white top
and bottom edges. The slow row-by-row update checks wiring, not SPI throughput.
The panel retains the test image until power loss or another display update.

### Interactive console and SD test on stock Buildroot

The stock image has no PicoCalc framebuffer or shield MMC device. On the
RK3506G2 with the V2 shield, use the following commands from a configured
Zephyr development host with ADB, Python 3, pip and the ARM Zephyr SDK.
The console uses the 10x16 Droid Sans Mono font from Zephyr's CFB source.
Set ZEPHYR_BASE and ZEPHYR_SDK_INSTALL_DIR as for the firmware build.

```sh
adb push scripts/lyra-sd-test.py /tmp/
adb shell python3 /tmp/lyra-sd-test.py
./scripts/start-lyra-console.sh
```

The SD test uses GPIO1 C3, D1, D2, D3 and B2. It initializes SPI mode,
reads the card capacity, checks the data CRCs and compares two reads of LBA 0.
It neither mounts nor modifies the card. Only use it with SPI1 and UART1
unclaimed. Power-cycle the card before changing back to native SD mode.

The console launches a 32×19 character terminal with an extra title row.
It uses the stock login prompt by default. On a trusted development device
`--shell` starts a local shell with the ADB user's privileges without login.
Exit the shell before running the standalone brightness or panel tests.
By default the files live in /tmp and disappear at reboot.

For persistent login on stock Buildroot, run `./scripts/start-lyra-console.sh --install`
once and reboot the Lyra. BusyBox init starts /opt/picocalc/lyra-login and
respawns the login prompt after logout. Check /run/picocalc-console.log.
To disable it, remove the corresponding line from /etc/inittab and reboot.
Do not run another panel or keyboard test while this console owns the pins.

The fast pixel transfer routine is specific to GPIO0 v2.2 on this Lyra.
It requires access to /dev/mem and holds the kernel GPIO line handles while
writing only MOSI and clock using the GPIO bank's write mask. This is a
bring-up tool, not a substitute for the hardware SPI display driver in Yocto.

## Bring-up

Boot the WIC image from the Lyra's own microSD slot.
The PicoCalc slot is secondary SPI1 storage (mmc1, card detect GPIO1_B2).
The board powers it via AXP2101 ALDO1. Insert a FAT32 card labeled
`PICODATA` before boot. The image starts a login on tty1 using the SPI
framebuffer and I²C keyboard and mounts the card at `/mnt/sdcard`.
The data card is optional. The system keeps /etc, /root, /var and /home
on the root filesystem. Boot never formats the card. Verify with
`findmnt /mnt/sdcard` and unmount before removal with `umount /mnt/sdcard`.
If inserted after boot, run `mount /mnt/sdcard` as root.

Stock Buildroot lacks the shield SPI MMC driver. Its GPIO diagnostics can
verify the FAT32 boot sector, but only the Yocto configuration above enables
a Linux mount through the shield. Use a separate card for the WIC image.

Confirm Linux sees the reserved memory and a
running remote processor, then check that loops and micros both advance.

```sh
cat /sys/class/remoteproc/remoteproc*/state
cat /sys/bus/platform/devices/fff88000.mcu/m0_status
sleep 3
cat /sys/bus/platform/devices/fff88000.mcu/m0_status
dmesg | grep -Ei 'remoteproc|rk3506_rproc|picocalc'
```

Run `sh scripts/check-m0.sh` on the target for an automated heartbeat check.

The Linux driver requests /lib/firmware/rk3506-m0.elf on probe. The secure
firmware must support the Rockchip MCU mapping call. The M0 sees 16 KiB
at zero (physical 0xfff88000). Linux reserves 1 MiB at 0x03c00000 for
the status block. **Do not run the shield ELF on a kernel missing this
reservation.** Disable any U-Boot AMP autostart first. Cold boot to change
the ELF. Stop/start reuses the resident image. Avoid unloading and reloading
the module after the secure firmware takes ownership of SRAM.

The module uses [nvitya/rk3506-mcu](https://github.com/nvitya/rk3506-mcu/tree/606d60451964697a31b5b6d0a0993f84d00fc541)
with patches 0002–0004 from [firepinn](https://github.com/firepinn/meta-luckfox-lyra/tree/81ececcc0ed8c1abf828f69df2e5b9ad7d3266f9/recipes-kernel/rk3506-rproc/files)
(licenses/firepinn.MIT). The local patch restricts ELF loads to TCM.
The G2 keeps the driver's smaller SRAM window.

**The STM32 binary is experimental.** Linux stages it under /usr/share/picocalc/
without flashing it. Verify a backup and ROM UART recovery first. The power
overlay disables SWD/JTAG to drive PA13. The keyboard responds at 0x1f
with a two-byte event FIFO at register 9. The [companion](firmware/zephyr-picocalc/samples/companion/README.md)
reports battery state and supports brightness, audio muting and delayed shutdown.
It leaves charge limits and protection settings to the PMIC.
After separate STM32 programming, check USART1 at 115200 for registration
result 0 and test key presses and releases with Linux evtest if installed.

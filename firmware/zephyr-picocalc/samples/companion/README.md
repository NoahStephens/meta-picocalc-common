# PicoCalc V2 Lyra companion

Build from zephyr-picocalc with west and the Zephyr SDK.

```sh
west build -b picocalc -d build/stm32 samples/companion -- -DZEPHYR_EXTRA_MODULES="$PWD"
```

The application enables PICO_VSYS on PA13 and **disables SWD and JTAG**.
Verify a backup and ROM UART recovery before programming. USART1 at 115200
reports target registration, PWM settings, gauge readiness and SD rail state.
A power button press toggles the display, keyboard backlight and D201 power LED together. Linux keeps running. The separate charging indicator D101 remains under PMIC control. Inserting headphones
mutes the speakers. The PMIC retains its charging limits and protection settings.
This firmware does not configure cell-specific charge profiles or implement
the factory firmware's alternate keyboard modes.

The Linux driver uses I²C address 0x1f. Set bit 7 of the register to write a byte.
Read the following words low byte first.

| Register | Read | Write |
| --- | --- | --- |
| 1 | Protocol version 1 in low byte | — |
| 4 | Queue depth capped at 31 | — |
| 5, 10 | Register then LCD or keyboard PWM level | 0–255 |
| 9 | Press 1 or release 3, then scan code (empty returns zeroes) | — |
| 11 | Register then battery percentage with charging in bit 7 | — |
| 14 | Register then shutdown pending flag | Shutdown delay in seconds, minimum 6 |

The queue holds 32 events. Excess events are dropped. The right control key
uses the Linux driver's control scan code. Always shut Linux down cleanly
before removing power.

require recipes-core/image/picocalc-image.bb

SUMMARY = "PicoCalc Linux with Zephyr on the Lyra M0 and STM32 companion firmware"
COMPATIBLE_MACHINE = "^picocalc-lyra$"
IMAGE_INSTALL:append = " rk3506-rproc zephyr-firmware"

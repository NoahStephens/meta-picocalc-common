SUMMARY = "Lyra remoteproc firmware and separately flashable PicoCalc companion"
LICENSE = "Apache-2.0"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/Apache-2.0;md5=89aea4e17d99a7cacdbeed46a0096b10"
COMPATIBLE_MACHINE = "^picocalc-lyra$"
SRC_URI = "file://rk3506-m0.elf file://picocalc-stm32.bin"
S = "${UNPACKDIR}"
PACKAGE_ARCH = "${MACHINE_ARCH}"
INHIBIT_PACKAGE_STRIP = "1"
INHIBIT_PACKAGE_DEBUG_SPLIT = "1"
INSANE_SKIP:${PN} += "arch"

do_install() {
    install -Dm0644 rk3506-m0.elf ${D}${nonarch_base_libdir}/firmware/rk3506-m0.elf
    install -Dm0644 picocalc-stm32.bin ${D}${datadir}/picocalc/picocalc-stm32.bin
}
FILES:${PN} = "${nonarch_base_libdir}/firmware/rk3506-m0.elf ${datadir}/picocalc"

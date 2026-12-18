SUMMARY = "RK3506 Cortex-M0 remote processor module"
LICENSE = "GPL-2.0-only"
LIC_FILES_CHKSUM = "file://rk3506_rproc.c;beginline=1;endline=1;md5=50d2ba0afecd20f74c12a4bdbcfcfe61"
COMPATIBLE_MACHINE = "^picocalc-lyra$"
inherit module
SRC_URI = "git://github.com/nvitya/rk3506-mcu.git;protocol=https;nobranch=1 file://Makefile \
    file://0002-restart-without-reloading-tcm.patch \
    file://0003-publish-m0-heartbeat-via-sysfs.patch \
    file://0004-fix-panic-on-module-unload.patch \
    file://0005-tcm-only.patch \
"
SRCREV = "606d60451964697a31b5b6d0a0993f84d00fc541"
S = "${UNPACKDIR}/git/rk3506_rproc"
KERNEL_MODULE_AUTOLOAD += "rk3506_rproc"
RDEPENDS:${PN} += "zephyr-firmware"

do_configure() {
    install -m 0644 ${UNPACKDIR}/Makefile ${S}/Makefile
}

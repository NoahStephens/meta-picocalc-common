FILESEXTRAPATHS:prepend := "${THISDIR}/files:"
SRC_URI:append:picocalc-lyra = " file://lyra-m0.dtsi file://lyra-m0.cfg file://picocalc-fb-write.patch"

do_patch:append:picocalc-lyra() {
    cat ${UNPACKDIR}/lyra-m0.dtsi >> ${S}/arch/arm/boot/dts/rk3506g-luckfox-lyra.dts
}

do_configure:append:picocalc-lyra() {
    grep -qx 'CONFIG_REMOTEPROC=y' ${B}/.config || bbfatal "Missing remoteproc support"
    grep -qx 'CONFIG_MODULES=y' ${B}/.config || bbfatal "Missing module support"
}

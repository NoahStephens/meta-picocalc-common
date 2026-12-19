require recipes-core/image/picocalc-image.bb

SUMMARY = "PicoCalc Linux with Zephyr on the Lyra M0 and STM32 companion firmware"
COMPATIBLE_MACHINE = "^picocalc-lyra$"
IMAGE_INSTALL:append = " rk3506-rproc zephyr-firmware"

# Keep system configuration off the removable FAT data card.
IMAGE_FEATURES:remove = "overlayfs-etc"
IMAGE_INSTALL:append = " util-linux-agetty"
ROOTFS_POSTPROCESS_COMMAND += "picocalc_console_storage; "

picocalc_console_storage() {
    wants=${IMAGE_ROOTFS}${sysconfdir}/systemd/system/getty.target.wants
    install -d "$wants" ${IMAGE_ROOTFS}/mnt/sdcard
    test -f ${IMAGE_ROOTFS}${systemd_system_unitdir}/getty@.service || bbfatal "Missing virtual console getty"
    ln -sfn ${systemd_system_unitdir}/getty@.service "$wants/getty@tty1.service"
    echo 'LABEL=PICODATA /mnt/sdcard vfat nofail,nodev,nosuid,noexec,noatime,umask=0022,x-systemd.device-timeout=15s 0 0' >> ${IMAGE_ROOTFS}${sysconfdir}/fstab
}

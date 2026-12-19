# The data card is optional. Boot systemd directly and keep the serial console.
python do_create_boot_scr_sh:append:picocalc-lyra() {
    from pathlib import Path
    script = Path(d.getVar("UBOOT_BOOTSCR"))
    data = script.read_text()
    if data.count("init=/sbin/preinit") != 1:
        bb.fatal("Unexpected Lyra boot arguments")
    script.write_text(data.replace("init=/sbin/preinit", "console=tty1 fbcon=map:0"))
}

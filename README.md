# Galaxy Tab S7+ Wi-Fi mainline Linux

Target: **Samsung SM-T970 (`gts7xlwifi`)**, Qualcomm SM8250. This is not the
SM-T976B (`gts7xl`) 5G port. The first milestone is a board DTB for an
upstream kernel with board-specific DTS patches. A compiled DTB is not
proof that the device boots.

See [pre-hardware bring-up](BRINGUP.md) for a diagnostic initramfs, QEMU
smoke test, and the GPIO, logging, panel and firmware checks.
The active first-boot path now extends the pinned Nura 5G port
(`~/work/galaxy-tab-s7plus-nura`, branch `gts7xlwifi`) and wraps its
SM-T970 Wi-Fi kernel/DTB/initramfs with the 5G sibling's recovery shim
tools; see [first-boot gates](BOOT-PLAN.md) for candidates, validation
and the planned RECOVERY-only test. The built Nura Plasma Mobile rootfs,
device overlay, T970 firmware/hexagonrpcd packaging, 4096-byte-sector rootfs
image and host-side kernel/boot update flow are described in
[rootfs and kernel updates](ROOTFS-PLAN.md). Packaging for reproducible
installation and APK kernel updates is in
[packaging](PACKAGING.md).

## References

- [Linux v7.4](https://git.kernel.org/pub/scm/linux/kernel/git/torvalds/linux.git/tag/?h=v7.4)
  (`87b69755cfd30f028f8f8822a7f1ea88036f7d88`).
- [Official LineageOS device tree](https://github.com/LineageOS/android_device_samsung_gts7xlwifi/tree/ec04b4047a68d152b085f8b5f2bbedc8a1de5032)
  and [shared boot-image configuration](https://github.com/LineageOS/android_device_samsung_sm8250-common/blob/54e65dd2285e7135e9f26782f902eb7d27dd992a/BoardConfigCommon.mk#L52-L79).
- [Exact downstream Wi-Fi DTS family](https://github.com/LineageOS/android_kernel_samsung_sm8250/tree/9ac73d6d2540da4708564b26e6e8a800136523e4/arch/arm64/boot/dts/samsung/gts7xl).
  `kona-sec-gts7xlwifi-eur-overlay-r02.dts` through `r06.dts` name board-ID
  tuples `<8 2>` through `<8 6>` and include corresponding Wi-Fi DTSIs.
- [Nura 5G kernel and pmaports patches](https://github.com/tarpediem/gts7xl-pmaports/tree/5ec4993b254dc8e34c974dbd4d61b729c90842d6/device/testing/linux-samsung-gts7xl).
  The sibling's DT and driver work are references, not SM-T970 test results.

## Build the board DTB

With LLVM and the kernel host-build prerequisites, start from a clean Linux
v7.4 source tree (a separate checkout or release-tarball extraction):

```sh
port="$HOME/work/galaxy-tab-s7plus-mainline"
# Run from the Linux source tree.
git apply --check "$port/patches/0001-arm64-dts-qcom-add-gts7xlwifi.patch"
git apply "$port/patches/0001-arm64-dts-qcom-add-gts7xlwifi.patch"
git apply --check "$port/patches/0002-arm64-dts-qcom-gts7xlwifi-carveouts.patch"
git apply "$port/patches/0002-arm64-dts-qcom-gts7xlwifi-carveouts.patch"
out="$(mktemp -d)"
make O="$out" ARCH=arm64 LLVM=1 defconfig
make O="$out" ARCH=arm64 LLVM=1 qcom/sm8250-samsung-gts7xlwifi.dtb
dtb="$out/arch/arm64/boot/dts/qcom/sm8250-samsung-gts7xlwifi.dtb"
fdtget "$dtb" / model
fdtget "$dtb" / compatible
```

Expect `Samsung Galaxy Tab S7+ Wi-Fi` and
`samsung,gts7xlwifi qcom,sm8250` from the last two commands. This builds only
the DTB, not a Linux `Image`, initramfs or Samsung boot image.
The patches do not inherit the Samsung S20 framebuffer or the 5G port's
bootloader selectors. The second patch uses the released Wi‑Fi LineageOS
fixed carveouts; see the [first-boot gates](BOOT-PLAN.md) for what remains
unverified.

The initial peripheral in this tree is UFS. The [LineageOS Kona base
DTSI](https://github.com/LineageOS/android_kernel_samsung_sm8250/blob/9ac73d6d2540da4708564b26e6e8a800136523e4/arch/arm64/boot/dts/vendor/qcom/kona-mtp.dtsi#L65-L95)
wires L17, L6 and S4 to the controller and L5 and L9 to the PHY. The
[Nura DTS](https://github.com/tarpediem/gts7xl-linux/blob/0df3ff73651234ad302feb19a77d90c3f2acb7a2/arch/arm64/boot/dts/qcom/sm8250-samsung-gts7xl.dts#L1442-L1458)
uses the same rails with the mainline SM8250 controller and PHY. USB gadget,
panel, input and radio support are not enabled by this patch.

Initial UFS validation passed against Linux v7.4: patch application check, LLVM
DTB build, focused Qualcomm/UFS/RPMh schema validation, and compiled DTB
checks for the model and enabled UFS controller and PHY. Disabling UFS in a
scratch DTB made the last check fail as intended. No hardware was tested.

## Hardware validation

1. Establish the exact model and runtime DT from working stock Android or
   LineageOS. With USB debugging authorized, these ADB commands are read-only:

   ```sh
   adb shell getprop ro.product.model
   adb shell getprop ro.product.device
   adb exec-out cat /proc/device-tree/qcom,board-id > board-id.bin
   od -An -tx1 board-id.bin
   adb shell cat /sys/class/lcd/panel/lcd_type
   ```

   An absent or unreadable `qcom,board-id`, or a value of `<0 0>`,
   does not establish a board revision. See the [official release image
   inspection](LINEAGE-BOOT.md) for what BOOT and DTBO can establish. The
   last command asks the downstream display driver for the panel type,
   where exposed. Inspect any locally captured DT before sharing it; it may
   contain unit-specific data.
2. Verify the SM-T970 boot image, DTB selection and a recovery path before
   preparing a device test. The LineageOS build uses Android boot-image
   header v2, embeds a DTB and builds a separate DTBO. Those settings alone do
   not prove that the Samsung bootloader will select our tree or accept a
   particular DTBO. Do not use the SM-T976B flashing script or storage layout.
3. First runtime pass: obtain a unique success marker from an initramfs over a
   verified console or USB gadget. Only then add a read-only UFS probe with
   positive log evidence. No internal partition writes are needed for either
   check. Do not count a blank screen, a bootloader logo or the absence of a
   reboot as a successful boot.
4. Bring up peripherals in separate, measured changes, reusing mainline
   subsystems first and porting only missing support. Verify display, touch
   and S Pen per board revision, then Wi-Fi/Bluetooth, audio, charging/battery,
   suspend/resume and remaining peripherals. Nothing in this list is claimed
   to work on SM-T970 until a hardware test proves it.

## Driver porting order

The numbers below refer to the pinned Nura patch directory above.

| Area | Downstream evidence and next step |
| --- | --- |
| WLAN / Bluetooth | The r02 Wi-Fi DTSI uses PCIe0, WLAN-enable GPIO 90 and PM8150 S6. The shared Bluetooth DTSI uses BT-enable GPIO 76 and the same PMIC rail. Use Linux's existing QCA6390 `ath11k`, WCN power sequencing and Qualcomm Bluetooth support; compare Nura `0019` with the exact Wi-Fi board's reset, supplies and firmware/calibration before enabling it. |
| OLED | The Wi-Fi DTSI includes `drivers/kona-sec-gts7xl-display-r01.dtsi`, which has four AMSA24VU01 controller variants (S6TUUM0–3). Identify the installed panel; Nura `0005`/`0007` address S6TUUM3, not all four. Confirm modes and power sequencing before switching on the panel. |
| Touch | Downstream `drivers/input_gts7xl_common.dtsi` has `stm,fts_touch` at I²C `0x49` on QUP SE5, IRQ GPIO 15. The Wi-Fi r05 DTSI changes touch settings. Review Nura `0009`–`0012` once the exact controller is known. Investigate `0015`–`0017` only if SM-T970 actually needs the GPI EE-offset change. |
| S Pen | The same input DTSI describes `wacom,w90xx` at I²C `0x56` on QUP SE17, with IRQ GPIO 136 and PDCT GPIO 7; Wi-Fi r02 adds the GPIO 93 pen supply. Compare the W9021 driver/behavior in Nura `0035`, `0039`, `0040`. |
| Battery / charging | Reuse mainline MAX77705 and MAX17042 support where applicable. Verify the chip revision, battery profile and thermal/cable limits before carrying over any charging policy or enabling charging. |
| Audio, USB-C DisplayPort, sensors, cameras | Follow the shared and exact Wi-Fi DTS includes to confirm codecs, USB/DP routing and sensor part numbers. Port only changes still required after testing against existing upstream subsystems. |

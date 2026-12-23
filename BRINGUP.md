# SM-T970 pre-hardware bring-up

[sm8250-mainline](https://github.com/sm8250-mainline/linux) and the
[postmarketOS SM8250 page](https://wiki.postmarketos.org/wiki/Qualcomm_Snapdragon_865/865%2B/870_(SM8250))
are references for SoC enablement. Keep the existing board patch on upstream
v7.4 unless a specific required fix calls for a backport. The
[M52 mainline project](https://github.com/korryasdlerto-lgtm/samsung-m52xq-mainline)
uses SM7325; neither its partition map nor the Nura SM-T976B boot settings are
an SM-T970 boot recipe.

## Diagnostic initramfs

The diagnostic PID 1 prints `GTS7XLWIFI_INITRAMFS_OK` on the console and writes
`GTS7XLWIFI_INITRAMFS_KMSG_OK` to `/dev/kmsg` if it can open it. It doesn't
mount or write internal storage, start networking, or reboot. The markers prove
only that Linux reached and ran `/init`.

Build without root using Clang, LLD, a host C compiler and gzip:

```sh
port="$HOME/work/galaxy-tab-s7plus-mainline"
# linux points to the local Linux v7.4 source tree.
sh "$port/diagnostics/build-initramfs.sh" "$linux" ./diagnostic.cpio.gz
```

Independent smoke test on QEMU `virt`, not the Samsung DTB or bootloader:

```sh
out="$(mktemp -d)"
make -C "$linux" O="$out" ARCH=arm64 LLVM=1 allnoconfig
"$linux/scripts/config" --file "$out/.config" \
  -e BINFMT_ELF -e BLK_DEV_INITRD -e RD_GZIP -e PRINTK -e TTY \
  -e SERIAL_AMBA_PL011 -e SERIAL_AMBA_PL011_CONSOLE
make -C "$linux" O="$out" ARCH=arm64 LLVM=1 olddefconfig
make -C "$linux" O="$out" ARCH=arm64 LLVM=1 -j8 Image
qemu-system-aarch64 -M virt -cpu cortex-a57 -m 256 \
  -display none -serial stdio -monitor none -no-reboot \
  -kernel "$out/arch/arm64/boot/Image" -initrd ./diagnostic.cpio.gz \
  -append 'console=ttyAMA0 rdinit=/init printk.devkmsg=on panic=-1'
```

Stop QEMU with Ctrl‑C after both markers appear. Without `-initrd`, neither
marker should appear. `ttyAMA0` here is an emulator setting.

Local Linux v7.4/QEMU validation: both markers appeared; the no-initrd
control reached a root-mount panic and emitted neither. Rebuilding the
archive produced identical bytes. The Samsung boot path is untested.

## Boot image, GPIO and logging gates

- **Boot image:** inspect the matching SM-T970 BOOT offline with
  `unpack_bootimg --boot_img <image> --out <directory>`. Compare the header and
  DTB entries to matching DTBO and runtime board ID. LineageOS's v2 header
  config does not prove that the Samsung bootloader will select our DTB.
  Establish the model-specific supported unlock/recovery path before any
  device write. See the [official Lineage BOOT/DTBO inspection](LINEAGE-BOOT.md)
  and the [first-boot gates](BOOT-PLAN.md) for what the release establishes
  and what still needs to be checked on the tablet.
- **GPIO ownership:** the inspected Lineage Wi-Fi r02/r03 pinctrl files and
  Kona pinctrl gave no explicit secure GPIO range. Ordinary consumer GPIOs
  and TLMM-to-PDC interrupt maps aren't secure-ownership masks. Don't copy
  the S20's reserved ranges or probe unidentified pins. Check the exact
  runtime DT and revision includes before enabling a pin group. Missing
  source declarations do not prove a pin can be accessed.
- **Early logging:** shared downstream `kona-sec-uart-common.dtsi` describes
  a UART pinmux, not confirmed USB-C SBU routing, a usable debug header, or
  logic levels. For [ramoops](https://docs.kernel.org/admin-guide/ramoops.html),
  use built-in `CONFIG_PSTORE`, `CONFIG_PSTORE_RAM` and
  `CONFIG_PSTORE_CONSOLE` if the exact reservation is established. The test
  and recovery kernels must agree on the reservation and log layout, and
  the reset must preserve it. Check recovery's `/sys/fs/pstore` for
  `console-ramoops-*` or `dmesg-ramoops-*`; a missing file is inconclusive.
  The board patch uses the [Lineage ramoops layout](BOOT-PLAN.md#reserved-memory-and-pstore).
  The running rootfs archived the recovery console across kexec in
  `/var/lib/systemd/pstore/console-ramoops-0`. Retention across power-off,
  normal BOOT logging, and a supported UART connection remain unverified.

## Firmware inventory

The [Lineage common extraction list](https://github.com/LineageOS/android_device_samsung_sm8250-common/blob/54e65dd2285e7135e9f26782f902eb7d27dd992a/proprietary-files.txt)
and [TheMuppets manifest](https://github.com/TheMuppets/proprietary_vendor_samsung_sm8250-common/blob/2fcc23b5d956bf2742e6c2d5f69ca14acf3268d6/sm8250-common-vendor.mk)
identify candidates, not interchangeable files. Start with upstream
`linux-firmware` for files it provides. None of these are needed by `/init`.

| Area | Android reference | Linux v7.4 lookup / remaining check |
| --- | --- | --- |
| QCA6390 WLAN | `vendor/firmware/qca6390/`: `amss20.bin`, `m3.bin`, `regdb.bin`, `bdwlan.elf*` | `ath11k/QCA6390/hw2.0/`: `amss.bin`, `m3.bin`, `regdb.bin`, `board-2.bin`, and fallback `board.bin`. Verify the PCI/board match; `bdwlan.elf` is not a drop-in `board-2.bin`. |
| Qualcomm Bluetooth | `vendor/firmware/htbtfw20.tlv`, `htnv20.bin` | `btqca` requests `qca/htbtfw%02x.tlv` and `qca/htnv%02x.bin` for the applicable controller family, with a suffix selected by ROM version. Verify on SM-T970. |
| Adreno 650 | `vendor/firmware/a650_gmu.bin`, `a650_sqe.fw` | Upstream Adreno uses the same basenames and tries `qcom/` first. |
| ADSP/CDSP/SLPI | Common Android manifest identifies DSP services/modules, not a verified list of SM-T970 remoteproc images. | Upstream Samsung DTs use per-model `firmware-name` paths. Confirm SM-T970 firmware and packaging before enabling its remoteprocs; don't assume a signed sibling payload is appropriate. |

Don't treat `persist` or EFS as generic firmware archives; they can contain
unit-specific data. No proprietary files were fetched into this project.

## Panel source check

The pinned [Lineage display include](https://github.com/LineageOS/android_kernel_samsung_sm8250/blob/9ac73d6d2540da4708564b26e6e8a800136523e4/arch/arm64/boot/dts/samsung/gts7xl/drivers/kona-sec-gts7xl-display-r01.dtsi)
selects among S6TUUM0–3 variants of AMSA24VU01. The variant DTSIs are under
`techpack/display/msm/samsung/S6TUUM*_AMSA24VU01/`. They differ in panel modes
and initialization. For example, the first `qcom,mdss-dsi-on-command` array
in S6TUUM2 encodes 20 packets after preprocessing; S6TUUM3 encodes 34. Keep
command type, payload, delays and LP/HS semantics in a port. Don't send the
Qualcomm headers as DCS payload bytes or treat the on-command array as a
complete power-on sequence. Identify the installed panel before choosing a
variant and reusing Nura's S6TUUM3 driver.

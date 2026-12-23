# SM-T970 first-boot gates

This is an offline bring-up record, not a boot image or flashing recipe.
See [LINEAGE-BOOT.md](LINEAGE-BOOT.md) for the verified LineageOS 24.0
2026-12-17 inputs. The 5G sibling is a cross-check, not the authority for
Wi-Fi selectors or memory ownership.

The active port now starts from Nura’s 5G pmaports branch, in
`~/work/galaxy-tab-s7plus-nura`. The active first-boot route wraps its
exported kernel, DTB and initramfs with the pinned 5G sibling's shim
tooling (below). The direct-DTB recovery candidate was uploaded but never
produced a Nura boot; its path is retired. The tablet was restored to
stock recovery and then factory-reset; the owner confirmed stock Android
works again.

The Nura checkout uses branch `gts7xlwifi`, based on pmaports
`5ec4993b254dc8e34c974dbd4d61b729c90842d6`. The new device package selects
the Wi-Fi DTB from the existing `linux-samsung-gts7xl` kernel package.
All 60 patches were replayed on the package's Linux 7.3.4 source. Both
DTBs built; the Wi-Fi DTB reports Kona v2.1 and board ID `<8 6>`, while
the 5G DTB retains its original selector list. Package release is `32`.
The shared DTS reserves the stock 2 MiB RKP span but marks it `no-map`,
unlike stock. No runtime conclusion follows from this offline check.
The isolated pmbootstrap work directory is
`~/work/galaxy-tab-s7plus-nura-build`. A normal package build reached
pmbootstrap's `sudo losetup --json --list` step but could not authenticate
without an interactive terminal. Neither an APK nor an install image was
produced by that invocation.

To build in a terminal that can answer sudo prompts, use the isolated
profile (do not run pmbootstrap itself as root):

```sh
pmbootstrap -c /tmp/opencode/tab-s7plus/nura-wifi.cfg install --no-sshd
pmbootstrap -c /tmp/opencode/tab-s7plus/nura-wifi.cfg export --no-install \
  "$HOME/work/galaxy-tab-s7plus-nura-export"
```

This command builds to files, not a physical disk. The Wi-Fi package has
`deviceinfo_flash_method="none"`. Do not use the 5G port's flashing script
on SM-T970. The owner reports having a backup and stock recovery and
confirming the OEM unlocking change in the bootloader. The stock r06
overlay passed a host merge against the stock base but failed against
the symbol-enabled Nura Wi-Fi DTB (`FDT_ERR_NOTFOUND`; 153 of 169 fixup
labels missing). Do not assume the stock DTBO can be paired with the
Nura image; bootloader handling of a complete standalone DTB remains
unverified.
A first hardware boot counts as successful only when the
tablet reaches the Nura console login or presents equivalent positive
boot evidence, not just a splash screen.

### First successful export (2026-12-22)

`~/work/galaxy-tab-s7plus-nura-export/boot.img` is 30,183,424 bytes,
SHA-256 `6f1de6c9599c5f084b7fe8f7318f73eba37cb04930b27fcc011292374175cebf`.
`unpack_bootimg` shows v2, 4096-byte pages and matching stock load
addresses. Its kernel, ramdisk and SM-T970 DTB match the exported
components byte-for-byte; both compressed payloads passed integrity
checks. The initramfs contains `/init`, the MUIC hook and `i2ctransfer`.
There is no exported DTBO. The embedded DTB has no overlay symbol
table; adding symbols alone is not sufficient, as the independent
stock r06 merge test above shows.

The [5G sibling's DTBO helper](https://github.com/tarpediem/gts7xl-mainline/blob/d9a5409c8caca775bdefdee37da22a615e05bf81/tools/dtbo.py)
documents inert overlays for its recovery image, not replacing the stock
DTBO partition. In an offline check, this approach preserved all five
stock SM-T970 revision selectors; every generated overlay merged into the
exported Nura DTB without changing it. The stock DTBO was not modified.
This tests overlay compatibility, not Samsung bootloader acceptance.

### Recovery-mode test candidate

The matching stock AP also contains a v2 `recovery.img` with an embedded
`recovery_dtbo`. Its selector order matches the standalone stock DTBO,
including r06 at index 3. Using standard `mkbootimg` and the exported
Nura image's header arguments, we built
`/tmp/opencode/tab-s7plus/nura-export-check/gts7xlwifi-recovery-test.img`
(30,187,520 bytes; SHA-256
`abcb6cfd4f908cbc4fd067d7c39275cf8284b333d3d39dbe36e935af1f9605a3`).
The recovered kernel, initramfs, and board DTB compare byte-for-byte with
the original export. Its 1,965-byte embedded table uses the recovery
selectors and all five revision entries merge without changing the DTB.
This is an unsigned local test candidate, not a boot-tested image.

After explicit approval, Heimdall 2.2.2 read the tablet's PIT and found
`RECOVERY` at ID 23 (21,213 UFS blocks). The recovery-only transfer
reported `RECOVERY upload successful` at 100%, then failed to receive
the session-end confirmation (exit 1). The write state is therefore
unconfirmed; do not retry before observing the tablet. BOOT, DTBO and
USERDATA were not targeted. Local evidence:
`/tmp/opencode/tab-s7plus/nura-export-check/recovery-only-flash.log`.

The owner then reported that the first transfer preceded finalizing OEM
unlock and explicitly requested a retry after finalizing it. Heimdall on
the new USB session again reported a successful upload at 100%, then
timed out waiting for session-end confirmation (exit 1).
`/tmp/opencode/tab-s7plus/nura-export-check/recovery-only-flash-unlocked.log`
records that attempt; recovery boot remains unobserved.

The owner subsequently reported Download Mode saying “only official
released binaries are allowed to be flashed”, with OEM LOCK off and
Qualcomm Secure Boot / Secure Download enabled. Treat this as a device-side
rejection of the unsigned candidate, not a Linux boot failure. The reported
flags do not identify which vendor policy caused the rejection. Stop
retrying the candidate; use matching official firmware if rollback is
needed. No stock or verification partition was targeted by this test.
The owner then confirmed `FRP LOCK: OFF` and `KG STATUS: PRENORMAL`.
Hardware testing remains blocked while the device reports that state and
rejects custom recovery; another transfer in that same state is not useful.
After completing stock Android setup, the owner reported `KG STATUS:
CHECKING` and `OEM LOCK: OFF` and approved a recovery-only retry.
Heimdall reported `RECOVERY upload successful` at 100%, ended the session
without error, and exited 0 (`recovery-only-flash-kg-checking.log`).
BOOT, DTBO, and USERDATA were not targeted. The recovery boot remains
unobserved; the transfer alone does not establish that the kernel ran.
On the next observed attempt the owner saw a splash with bootloader text
and a QR code. The host logged a disconnect followed by the same Samsung
Download Mode USB identity (`04e8:685d`); it did not see a Nura network
gadget. The exact on-screen text is needed to distinguish a bootloader
rejection from returning to Download Mode without attempting recovery.
The owner clarified that the splash recurs after a shutdown and restart
without holding any buttons, with no error line. This supersedes the
earlier assumption about simply remaining in the `--no-reboot` session.
The owner next reported that it does not stay off and immediately
loops back to the same screen. The host logged a USB disconnect with
no current Download Mode enumeration. The stock recovery rollback
artifact still verifies; rollback is blocked on stable Download Mode
and no further Nura write is planned. The owner regained Download Mode.
The SHA-256-verified stock `T970XXS7DXH1` recovery then uploaded to
RECOVERY only; Heimdall ended cleanly and exited 0
(`stock-recovery-rollback.log`). The owner reached stock Android recovery
after two failed automatic Android boot attempts. Recovery is confirmed
restored. The owner later authorized and completed a factory reset and
confirmed Android works again; no wipe or reset is pending.

The supplied recovery photos show `prompt_and_wipe_data`, a successful
`/cache` mount, and `clear BCB message`. The shown pages do not establish
`/data` corruption. The kernel excerpts contain Samsung downstream
driver output, not a Nura boot marker or a visible fatal Android error.
The owner tried **Try again** once and got the same behavior. They had a
PC backup and no important local data; the factory reset subsequently
completed. The direct-DTB attempt is not the active route. The
5G sibling project documents both a recovery-first test and a full
Linux install to internal storage. Its recovery build is not identical
to our direct-kernel candidate: the current sibling tooling also
supports a small first-stage loader. That does not establish why our
image failed. The new shim candidate below follows that sibling route.

For a first recovery-only test, do not install the rootfs to internal
storage. The positive milestone is the Nura `PMOS STAGE 1` console
message or a retained log with the same evidence; a wait for the Nura
boot filesystem is then expected. Stock recovery remains the rollback
artifact; no test requires changing BOOT, DTBO, or USERDATA.

The exported rootfs is a GPT image with ext2 `/boot` and ext4 `/` whose
UUIDs match the boot image's command line. It was generated with
512-byte logical sectors. Nura's 5G package instead specifies 4096 for
its internal-UFS layout; verify the SM-T970 target's logical sector size
before choosing how to build a rootfs for it. The exported DTB enables
UFS but leaves its SD controller disabled. Do not write this image to
internal storage based on the 5G layout.

### Recovery shim candidate (2026-12-22)

The 5G sibling repository at
`~/work/galaxy-tab-s7plus-5g-reference` (commit
`d9a5409c8caca775bdefdee37da22a615e05bf81`) documents a recovery-first
path that uses a small shim in the RECOVERY kernel slot instead of a
direct mainline DTB. Its README targets SM-T976B and explicitly leaves
SM-T970 untested. The tools were reused unmodified at that pinned
commit; only the Nura Wi-Fi kernel/DTB/initramfs inputs were changed.
The sibling runbook says Samsung's bootloader expects a stock vendor DTB,
while the shim copies the runtime memory layout and chosen boot handoff
fields into its embedded mainline DTB. The shim can show green for
handoff or color-coded failures (yellow invalid DTB, red overlap, magenta
overflow, cyan memory/patch failure). None of this has yet been observed
on SM-T970.

All test inputs and built candidates live in
`~/work/galaxy-tab-s7plus-recovery-test` with `SHA256SUMS` recording the
artifacts, scripts, logs and input copies. Snapshotted inputs include the
SHA-verified stock `T970XXS7DXH1` boot and recovery, and the Nura Wi-Fi
export (`boot.img`, `vmlinuz`, and `sm8250-samsung-gts7xlwifi.dtb`).

The **first RECOVERY-only candidate** is `recovery-shim.img` (86,888,448
bytes, SHA-256 `ed1e0e2284e24e0423790cbd4d63eb51ff9844752dac4e11440a1ded40351b52`).
It has the shim in the kernel slot, the xz-repacked Nura ramdisk, the
stock recovery DTB and recovery DTBO byte-for-byte, the original command
line, and the stock recovery footer/vbmeta blob at the original offset.
Its hash does not match the stock recovery's vbmeta hash: the sibling
tooling expects an unlocked bootloader to tolerate this for RECOVERY,
while leaving normal boot untouched. That tolerance is an assumption on
SM-T970, not established hardware behavior. Its companion
`recovery-shim-signed.img` has a local test-key AVB footer and requires
the sibling's separate disabled-vbmeta route; it is not the first test.
`boot-shim.img` is the future normal-BOOT variant; it is not touched in
the RECOVERY-only test.

Offline validation has passed:
- `verify-artifacts.py` independently verifies the shim header and
  embedded Image/DTB placement, the xz repack preserves the original
  cpio, AVB test-key signatures for `boot-signed.img` and
  `recovery-shim-signed.img`, both recovery candidates' components and
  stock footer/vbmeta retention, and the future `boot-shim.img` layout.
  Its output is in `verify-artifacts.log`.
- The pinned tooling's tests passed 42/42 under `/tmp/opencode/tab-s7plus/tooling-ref-test`
  (`/tmp/opencode/tab-s7plus/tooling-tests.log`). They include
  aarch64 Unicorn emulation of shim handoff/failure colors and
  round-trip tests for recovery, boot and AVB helpers, using synthetic
  fixtures rather than this tablet.

The next hardware step, once the tablet is confirmed in stable Download
Mode with the expected unlocked state, is a **RECOVERY-only** Heimdall
write of `recovery-shim.img`, preserving BOOT, DTBO, USERDATA and all
other partitions. Verify the PIT still reports `RECOVERY` ID 23 and
21,213 blocks; after upload expect 100% and a clean session exit. The
first positive boot signal is the Nura `PMOS STAGE 1` console message
(or equivalent retained console/pstore evidence from the same test),
not merely a green bar or a splash. If no positive marker appears, the
screen color and a captured console/photo determine the next bounded
diagnostic; restore the SHA-verified stock `inputs/stock/recovery.img`
to RECOVERY if needed. Do not install the rootfs to internal storage in
this test.

### First successful boot (2026-12-22)

After the owner entered Download Mode, `heimdall print-pit --no-reboot`
showed the same 87-entry layout and `RECOVERY` entry (`Identifier: 23`,
`Partition Block Count: 21213`; log
`/tmp/opencode/tab-s7plus/nura-export-check/print-pit-shim-20261222.log`).
Heimdall uploaded `recovery-shim.img` to RECOVERY only (SHA-256 matched
the manifest above), reached 100%, printed `RECOVERY upload successful`,
and exited 0 (`/tmp/opencode/tab-s7plus/nura-export-check/recovery-shim-flash-20261222.log`).
BOOT, DTBO, USERDATA and vbmeta were not targeted.

The owner booted recovery with the button combination and reported that
the Linux kernel was booting on the tablet. On the host immediately
afterward, `lsusb` showed `18d1:d001` (Google Inc. gadget ID) and a new
network interface `enp2s0f0u7u4` appeared in `UP,LOWER_UP` state. This
is positive evidence that the shim handed off to the mainline Nura
kernel and that the Nura initramfs brought up its USB gadget, not just
a splash. The host did not assign the debug-shell address due to
password-protected `sudo`; no interactive shell session or rootfs boot
has yet been captured. Stock Android remains intact on the untouched
BOOT partition.

The owner then configured the host interface and reached the telnet
debug shell. Captured in that shell (owner-pasted output, 2026-12-22):
- `Linux version 7.3.4-r32 (pmos@Main-PC) ... #33-samsung-gts7xl SMP
  PREEMPT`. The shim passed the stock vendor command line plus our
  `console=tty0` and postmarketOS command line. `androidboot.dtbo_idx=3`,
  `androidboot.dtb_idx=0`, `androidboot.revision=6`, and
  `msm_drm.dsi_display0=ss_dsi_panel_S6TUUM3_AMSA24VU01_WQXGA:
  lcd_id=0x80141A window_color=ZS` were present.
- `/proc/device-tree/model` is `Samsung Galaxy Tab S7+ Wi-Fi`;
  compatible is `samsung,gts7xlwifi qcom,sm8250`; selector cells decoded
  to `qcom,msm-id = <0x164 0x20001>` and `qcom,board-id = <8 6>`.
  `/proc/meminfo` reports 7,534,276 kB total; `/proc/iomem` shows the
  tablet reservations from the patched DTB.
- `/proc/partitions` enumerates UFS `sda` (~238 GiB in KiB) with
  `sda1`..`sda36`; the large trailing userdata-equivalent is `sda36`
  (237,291,500 KiB), not 5G `sda37`. `sdb/sdc/sdd` are also present. Do
  not install using the 5G package's partition assumption.
- `/proc/mounts` shows only initramfs rootfs, proc, sysfs, dev, tmpfs,
  configfs, devpts, pstore and debugfs. The initramfs logs show
  `PMOS STAGE 1`, `PMOS STAGE 2`, USB gadget setup and `Entering debug
  shell` after the expected failure to mount userdata subpartitions
  (no rootfs was written). The rootfs mount failure is expected for this
  RECOVERY-only boot test.
- Display: `panel-samsung-s6tuum3` reported TCON ready after 333 ms;
  `msm_dpu` registered `msmdrmfb`, and the console switched to a
  350x109 colour framebuffer. `max77705-charger` reported charging at
  25% and USB role device; the MUIC hook switched the USB data lines to
  the SoC.
- Warnings/outstanding probe: repeated `qcom-pcie 1c00000.pcie` messages
  (`supply vdda not found, using dummy regulator`,
  `supply vddpe-3v3 not found, using dummy regulator`) appear; audio
  `3370000.codec` remains deferred waiting on a DMIC pinctrl supplier and
  `No soundcards found`; `ufshcd-qcom` reports write-booster Query RSP
  `fd` / `idn 31` `-22` retries after logs-disk setup. Wi-Fi modules
  (`ATH11K=m`, `ATH11K_PCI=m`, `BT_QCA=m`, `BT_HCIUART=m`) are not in
  this initramfs, so absence of Wi-Fi/Bluetooth probe output is not a
  hardware conclusion. Touch and S Pen were not yet checked.

Next read-only diagnostics before building a changed image: list deferred
devices, input devices, DRM/backlight, I2C clients, PCIe devices,
regulator state, initramfs modules, and filtered `dmesg` for touch/pen/
PCIe/audio/UFS. Then exercise touch, S Pen and the display with the
user-visible shell before deciding any board patch. A rootfs install to
the T970 partition layout is a separate approved phase and is not yet
performed.

### Module-loading follow-up (2026-12-22)

The second debug-shell capture showed DRM `card1-DSI-1 connected`,
`card1-DP-1 disconnected`, backlight and `fb0=msmdrmfb`; I2C clients
`max77705` at `0-0066`, charger `0-0069`, battery `0-0036`, four
`cs35l41` codecs (`11-0040..43`), `ps5169` (`14-0028`), touch
`fts1ba90a` (`5-0049`) and S Pen `w9021-samsung` (`17-0056`). Input
contained power key, resin, gpio keys, hall sensor and buffyboard, but no
touchscreen. PCI bus was empty; `1c00000.pcie` still failed to
initialize with dummy `vdda`/`vddpe-3v3` supplies and `3370000.codec`
still waited on `dmic23-active-state`. `max17042` tries IRQ `-ENXIO`
then discards it (same code as the 5G tree); UFS write-booster `idn 31`
query `-22` retries remain nonfatal.

The kernel package already had the 5G drivers built (`ATH11K_PCI=m`,
`PINCTRL_SM8250_LPASS_LPI=m`, `CS35L41=m`, `WCD938X=m`,
`TOUCHSCREEN_STMFTS1B=m`, `TOUCHSCREEN_WACOM_W90XX=m`,
`BATTERY_MAX17042=y`, ...). The Wi-Fi device package was missing the
5G initramfs module list/hook `30-gts7xl.modules`,
`50-gts7xl-modules.sh`, blacklist `initramfs-modprobe.conf`, the full
`30-gts7xl.files` and power key hook. Those files are now copied into
`device-samsung-gts7xlwifi`; its APKBUILD installs them and depends on
`kexec-tools`, `iw` and `bluez-btmgmt`. `deviceinfo` now records
`deviceinfo_rootfs_image_sector_size="4096"` for the UFS. A pmbootstrap
rebuild was blocked by its noninteractive `sudo` requirement, so a test
initramfs was assembled from the built rootfs module tree instead.

New recovery test candidate: `v2-modules/recovery-shim-v2.img`
(86,888,448 bytes; SHA-256
`e51fc9468b349724d4cdf4cde071fcf65cae8a2f14b15914927b6bf8d360180a`)
under `~/work/galaxy-tab-s7plus-recovery-test`. It adds the 15-module
dependency closure (`stmfts1b`, `pwrseq-qcom-wcn`,
`pci-pwrctrl-pwrseq`, `ath11k_pci`, `qrtr-mhi`, `hci_uart` and their
dependencies), the two hooks, the initramfs-only blacklist, and the
ath11k QCA6390 firmware and QCA Bluetooth payloads (`ath11k/QCA6390/hw2.0/`
and `qca/`). The stock T970 WLAN node names `qca6490` while the 5G
mainline tree uses QCA6390; verify that naming and board calibration
during the next probe. `v2-modules/verify-v2.py` passes: additions are present, old
paths remain, Nura kernel/DTB/cmdline and stock recovery DTB/DTBO/vbmeta
footer are preserved, test-key AVB signature verifies, and host `modprobe
-d ... -S 7.3.4-r32 --show-depends` resolves all hooks' modules. Hashes
are in `v2-modules/SHA256SUMS`; logs are beside the script. Heimdall
reported `RECOVERY upload successful` and exited 0
(`recovery-shim-v2-flash-now.log`); no other partition was written.

The v2 initramfs module hook timed out after 30 seconds; fallback
`telnetd` only started around 57 seconds. The owner then manually loaded
`stmfts1b pwrseq_qcom_wcn pci_pwrctrl_pwrseq ath11k_pci qrtr_mhi hci_uart`.
Touch worked (`STM FTS1BA90A Touchscreen`); PCIe trained at Gen 2 x1 and
enumerated `17cb:1101`; `ath11k` identified QCA6390 hw2.0 and created
`wlan0`; `hci0` completed QCA setup on UART. The reported Wi-Fi board ID
was `0xff`. This confirms manual bring-up, not Wi-Fi association,
Bluetooth pairing, or T970-specific RF calibration.

The v3 candidate adds `pmos.debug-shell` to the command line and changes
nothing else in the v2 stack. `v3-debugcmdline/recovery-shim-v3.img`
(86,888,448 bytes; SHA-256
`7d7b0eb44eae898cee6212d241739984ac30a1f4987a87cd140f9a2b1772562a`)
passes `verify-v3.py`: the cmdline contains `pmos.debug-shell`, the
kernel/DTB/initramfs/module closure are unchanged, and the stock
recovery footer/vbmeta layout is preserved. It has not booted yet. After a
first successful `heimdall print-pit --no-reboot`, the RECOVERY-only
flash attempts returned `Protocol initialisation failed!` or
`Failed to send handshake!`. The owner then established that each
Download Mode session allows only one Heimdall protocol command; the
earlier `print-pit` had consumed that handshake. A fresh Download Mode
session (USB Device 061, `04e8:685d`, Volume Up accepted) then flashed
v3 successfully: Heimdall reported `RECOVERY upload successful` and
exited 0 (`v3-debugcmdline/flash-attempt2.log`); no other partition was
written.
Runtime acceptance requires `gts7xl-modules: loaded ...` and touch,
PCIe/Wi-Fi and Bluetooth without `modprobe`, followed separately by
Wi-Fi association and Bluetooth pairing.

The v3 RECOVERY test met the automatic bring-up gate. `PMOS_LOGS`
showed USB MUIC switching at 4.0 s, then `gts7xl-modules` loading all
six requested modules between 7.17 s and 9.22 s; touch worked, PCIe
trained Gen. 2 x1, `ath11k` bound QCA6390 hw2.0 and `hci0` completed
QCA UART setup at 10.85 s. Association and pairing were not possible from
the v3 shell because its initramfs lacked `iw`, `btmgmt`, WPA and DHCP
tools.

A v4 experiment (`v4-tools/recovery-shim.img`, SHA-256
`95e59a8cad2be56a40d6872e0f6e56f6fc9d753e90cd16441c94aa24f1dbe95f`)
added test tools to the initramfs and trimmed unused filesystem support.
On boot it confirmed Wi-Fi scanning (with `ip link set wlan0 up` first),
WPA2 association and DHCP exchange (`udhcpc` leased 192.168.1.122 from
192.168.1.1, but the absent default udhcpc script did not apply it),
manual static IPv4/route pings to the gateway and 1.1.1.1 with 0% loss,
and Bluetooth BLE discovery with `btmgmt -i 0` after hci0 was ready. The
owner rejected those initramfs additions: the source device package was
returned to the exact 5G baseline (pkgrel 6, `30-gts7xl.files` identical
to the 5G port, restored initramfs support files), and the rootfs chroot
was cleaned back to that baseline.

The clean v5 candidate (`v5-clean/recovery-shim.img`, SHA-256
`62e24115f3b8bec33f2ef8cebf77c51609b89fff63cfe2370a39dec62849ff42`)
uses the restored 413-entry 5G-baseline initramfs (only `iw`, `btmgmt`,
`i2ctransfer`, `kexec`) plus `pmos.debug-shell`. It was flashed
RECOVERY-only (`v5-clean/flash-v5-recovery.log`) and the owner confirmed it
boots and works. Runtime WPA testing should follow the 5G workflow (push
wpa_supplicant/libs to `/tmp/w`, with a bound udhcpc script), not place
those tools in the initramfs. No BOOT, DTBO, USERDATA or vbmeta write has
occurred.

### Rootfs packages and future kernel updates (2026-12-22)

The Wi-Fi device package (r6) and local Nura overlay packages are built into
a fresh Plasma Mobile rootfs and a verified 4096-byte-sector rootfs image;
see [rootfs and kernel updates](ROOTFS-PLAN.md). The rootfs includes the T970
GPU/ADSP/SLPI/Venus firmware packages, ALSA UCM, hexagonrpcd, and the
linux-gts7xlwifi boot/update package. Builds used a rootless user-namespace
pmbootstrap wrapper because interactive sudo is unavailable; the image was
not written to USERDATA and no internal partition writes were performed.

## Reserved memory and pstore

The Lineage DTBs describe a tablet firmware map, not an enlarged upstream
carveout in isolation. For example, XBL/AOP moves to
`[0x80603000, 0x80860000)`, CDSP moves to
`[0x8e300000, 0x8fd00000)`, and ADSP moves to
`[0x8a700000, 0x8d300000)`. Relocate the corresponding upstream labels
with their consumers still disabled; the overlaps disappear when
`removed_mem` grows to `[0x80b00000, 0x88400000)`. A single larger splash
reservation covers the overlapping display ramdump span without enabling
a framebuffer.

The static address audit does not establish what Samsung's bootloader or
secure firmware changes at runtime. In particular, do not assume all
downstream dynamic reservations (for example QSEE, CMA, and the mailbox)
are unnecessary. The Android-specific
`sec_debug_rdx_bootdev@0` reservation at 4 GiB, flagged `no-ship` in the
release DT, is also not ported. Its runtime applicability is unverified.
The release's `/memory` is a zero-size placeholder, as is mainline's
`/memory@80000000`. Confirm Samsung's RAM fixups, including which node
gets populated, before relying on the mainline memory description.

To repeat the static audit, use Python with `pylibfdt` (also installed by
`dtschema`) and the 15 `fdtoverlay` outputs described in
[LINEAGE-BOOT.md](LINEAGE-BOOT.md):

```sh
python3 diagnostics/check-tablet-map.py "$mainline_dtb" "$merged_dir"/base*-r*.dtb
```

The checker verifies fixed address coverage, `no-map` where the release
uses it, no overlaps, the unit addresses, retained phandle targets,
disabled firmware consumers, and the ramoops layout.
It does not compare the dynamic reservations or simulate firmware.
Locally it passed for the patched DTB (26 fixed regions) and rejected the
original board DTB. The patched DTB also passed full schema validation.

For a future diagnostic kernel, merge [`diagnostics/pstore.config`](diagnostics/pstore.config)
with the diagnostic kernel config and run `olddefconfig`. It builds ramoops
and console capture into the kernel so PID 1's `/dev/kmsg` marker does not
depend on loading a module. The 1 MiB DT region preserves the four equal
Lineage partitions; the fragment enables console capture, not pmsg or
persistent tracing. Neither warm-reset retention nor whether recovery can
read the record is proven on SM-T970.

## Device-tree selection

The working candidate is one complete **SM-T970 mainline DTB**, without
the incompatible Lineage revision overlays. The release's base DTB
selectors are SoC IDs, while its DTBO payloads carry separate board
selectors. Android documents [concatenated FDTs in BOOT][dtb] and
[bootloader-selected DTOs][dto]; neither specifies Samsung ABL behavior on
this tablet. We do not yet know whether ABL accepts one complete DTB with
no board overlay, insists on a separate matching DTBO entry, or uses
additional selector logic. We have not added guessed `qcom,msm-id` or
`qcom,board-id` values.

When an SM-T970 is available running stock Android or LineageOS, use these
read-only commands after authorizing USB debugging:

```sh
adb shell getprop ro.product.model
adb shell getprop ro.product.device
adb shell 'getprop ro.boot.dtbo_idx; getprop ro.boot.dtb_idx'
adb shell 'for f in /proc/bootconfig /proc/cmdline; do
  if [ -r "$f" ]; then
    grep -oE "androidboot\.(dtbo|dtb)_idx[[:space:]]*=[[:space:]]*\"?[0-9,]+\"?" "$f"
  fi
done'
adb exec-out cat /proc/device-tree/qcom,msm-id | od -An -tx1
adb exec-out cat /proc/device-tree/qcom,board-id | od -An -tx1
adb shell 'for d in /proc/device-tree/memory /proc/device-tree/memory@*; do
  if [ -r "$d/reg" ]; then printf "%s\n" "$d"; od -An -tx1 "$d/reg"; fi
done'
```

Android [specifies `androidboot.dtbo_idx`][idx] for reporting selected
overlay indices. Samsung may not expose it, and `dtb_idx` is only an
optional clue. A blank index or `<0 0>` board ID is not a revision. Only
map indices to the 2026-12-17 artifact table if the running images match
that build.

### SM-T970 runtime report

The tablet runs **stock One UI (Android 13)** and reports `SM-T970`,
`gts7xlwifi`, `ro.boot.dtbo_idx=3`, and `ro.boot.dtb_idx=0`. Both device-tree
ID reads returned `Permission denied` (the hex output was the error text,
not DT cells). No RAM ranges were reported. The indices must not be mapped
to the LineageOS artifact table. Both `ro.build.PDA` and
`ro.build.version.incremental` report `T970XXS7DXH1`.
[Samsung's update notes](https://doc.samsungmobile.com/SM-T970/014615200924/fin.html)
confirm that build for Android 13. The
[matching stock AP archive supplied by the device owner](STOCK-BOOT.md)
confirms **DTB 0 = Kona v2.1** and **DTBO 3 = r06 (`<8 6>`)**. Its merged
tree also exposes two stock-only fixed reservations (HDM and RKP) to
review before test-image packaging. The bootloader's runtime RAM fixups
and acceptance of a replacement DTB remain unverified.

If ABL requires an overlay, evaluate a **mainline-specific** DTBO with
revision selectors and a harmless observable property, not the downstream
board overlays. A host merge can verify resulting properties but can't
verify that ABL chose or applied the overlay. Keep boot packaging blocked
until the memory and selection uncertainties have a bounded test plan.

[dtb]: https://source.android.com/docs/core/architecture/bootloader/dtb-images
[dto]: https://source.android.com/docs/core/architecture/dto/multiple
[idx]: https://source.android.com/docs/core/architecture/dto/compile

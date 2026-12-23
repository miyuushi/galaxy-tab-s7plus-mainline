# Nura rootfs, device overlay and future kernel updates (SM-T970)

Status (2026-12-23): offline rootfs, device overlay, T970 firmware packages
and a 4096-byte-sector rootfs disk image have been built and verified.
RECOVERY-only v1/v2/v3 and v4/v5 test images were flashed; clean v5 uses the
exact 5G initramfs baseline and booted successfully. The owner approved the
r6 installation, and USERDATA and BOOT both passed SHA-256 readback.
After the owner-approved diagnostic BOOT upload, normal power-on boots
the rootfs: SSH confirmed `androidboot.boot_recovery=0`, ext4 root and
Plasma Mobile. The kexec path remains available for development. The
PipeWire backend, UCM alias, SWH limiter and exact 5G speaker-protection
graph are integrated and validated on the live rootfs, including A2DP
Bluetooth playback and fallback to protected speakers. The sensor stack
is integrated (r9 plus `hexagonfs-samsung-gts7xlwifi` r1), live
accelerometer/magnetometer/compass readings and Plasma rotation are
verified. A new offline r9 rootfs image includes the audio/sensor
integrations. Packaging for clean pmbootstrap builds and APK kernel
updates is documented in `PACKAGING.md`; device r12, clean kernel r32
and updater r34 APKs plus a reproducible clean r12 rootfs image were
built from a clean checkout and two-pass install test.

## Artifacts

| Item | Path / hash |
| --- | --- |
| Rootfs image (r6, flashed; raw GPT, 4096-byte sectors) | `~/work/galaxy-tab-s7plus-nura-wifi-rootfs/samsung-gts7xlwifi-rootfs.img` |
| Rootfs image (r6) size / SHA-256 | 7,356,809,216 bytes (7016 MiB, sparse 3.3G allocated); `465729e37c05235adf8241a2d0c140b4dfafdbbedc29f6b08c2b6418e2cbc3ef` |
| Clean reproducible offline image (r12 device, kernel r32, updater r34; not flashed) | `~/work/galaxy-tab-s7plus-nura-wifi-rootfs/samsung-gts7xlwifi-rootfs-r12.img` |
| r12 clean image size / SHA-256 | 7,364,149,248 bytes (7023 MiB); `d488b5cb6c572f7345a60b17b7096049070bae195f2342fa7d4f00e07ac40871` |
| Clean packaging APKs and BOOT shim | `~/work/gts7xl-pack-clean-artifacts/` (`SHA256SUMS`; boot shim `e6be08cd...c1a9`) |
| Previous offline rootfs image (r9, audio and sensors; not flashed) | `~/work/galaxy-tab-s7plus-nura-wifi-rootfs/samsung-gts7xlwifi-rootfs-r9.img` |
| r9 image size / SHA-256 | 7,357,857,792 bytes (7017 MiB); `33d128ce2fe8a637a90572abbc7cfb093c4a9658d740fbbe97817c31e389301d` |
| Previous offline image (r8, superseded; not flashed) | `~/work/galaxy-tab-s7plus-nura-wifi-rootfs/samsung-gts7xlwifi-rootfs-r8.img` |
| r8 image size / SHA-256 | 7,348,420,608 bytes (7008 MiB); `afdfbeba87c80104e186955a231f39dbabbe54a15d0b722132c1d834c76b251f` |
| Image build log / layout | `build-rootfs-r9.log` and image `.sfdisk.txt`/`.sha256` sidecars in the same directory |
| Boot shim for the current kernel/rootfs | `~/work/galaxy-tab-s7plus-recovery-test/boot-image-wifi-r32/boot-shim.img` (SHA-256 `b5274f42c52e7c8336662e54cf52cdac91cbcbdb5a4ae8dfd8c4687d056aa430`) |
| Rootfs chroot | `~/work/galaxy-tab-s7plus-nura-userns/chroot_rootfs_samsung-gts7xlwifi` |
| Latest clean recovery shim (v5, exact 5G initramfs) | `~/work/galaxy-tab-s7plus-recovery-test/v5-clean/recovery-shim.img` (SHA-256 `62e24115f3b8bec33f2ef8cebf77c51609b89fff63cfe2370a39dec62849ff42`); flashed RECOVERY-only 2026-12-23, log `v5-clean/flash-v5-recovery.log` |
| Experimental v4 recovery shim (superseded; initramfs additions reverted) | `v4-tools/recovery-shim.img` (SHA-256 `95e59a8cad2be56a40d6872e0f6e56f6fc9d753e90cd16441c94aa24f1dbe95f`); verification/hardware-test records in `v4-tools/` |
| Export symlinks | `~/work/galaxy-tab-s7plus-nura-wifi-export/` (`samsung-gts7xlwifi.img`, `boot.img`, `initramfs`, `vmlinuz`, `dtbs/sm8250-samsung-gts7xlwifi.dtb`, `boot-shim.img`) |
| Build scripts | `scripts/build-t970-boot.py`, `scripts/build-t970-rootfs-image.sh`, `scripts/pmb-userns.sh`, `scripts/nura-wifi-userns.cfg` |

Firmware binaries are locally extracted from the owner's T970 stock packages
and intentionally ignored by git. The T970 files differ from T976B where
expected (GPU zap and ADSP differ; JSNS maps match; SLPI/Venus extracted from
the T970 packages).

## Packages and overlay

Nura aports repository: `~/work/galaxy-tab-s7plus-nura` (branch `gts7xlwifi`,
local commits; packaging/install workflow in `PACKAGING.md`).

- `device-samsung-gts7xlwifi` (source `pkgrel=12`): existing Nura kernel
  dependency, initramfs hooks/modules/firmware, `alsa-ucm-conf-samsung-gts7xlwifi`,
  `iio-sensor-proxy`, `hexagonrpcd`, `python3`, and `linux-firmware-qcom`.
  The BOOT updater is installed separately via `--add linux-gts7xlwifi` so
  a clean pmbootstrap rootfs pass isn't circular. Subpackages:
  - `device-samsung-gts7xlwifi-audio` (`install_if` the device package and
    `postmarketos-base-ui-audio`): installs the exact 5G
    `60-gts7xl-speaker-protection.conf` in
    `/usr/share/pipewire/pipewire.conf.d/`, and depends on
    `!postmarketos-base-ui-audio-backend-pulseaudio`,
    `postmarketos-base-ui-audio-backend-pipewire`,
    `pipewire-filter-graph`, `pipewire-filter-graph-builtin`,
    `pipewire-filter-graph-ladspa`, and `swh-fast-lookahead-limiter`.
  - `device-samsung-gts7xlwifi-nonfree-firmware` (auto-installed by
    pmbootstrap): depends on `linux-firmware-qcom` and the four local T970
    packages `firmware-samsung-gts7xlwifi-gpu`, `-adsp`, `-slpi`, `-venus`,
    plus the local `hexagonfs-samsung-gts7xlwifi`.
  - `device-samsung-gts7xlwifi-plasma-mobile` (`install_if` the Plasma Mobile
    UI): user defaults installed under `/etc/skel/.config/` for
    `powerdevilrc`, `kscreenlockerrc`, and `kwinrc` (no auto-suspend, screen
    timeout 300 s, no autolock, Plasma OSK InputMethod).
  - `-sshd-keyonly`, `-polkit`, `-console`.
- Main package overlay: udev hwdb (`61-gts7xl-touch.hwdb`,
  `70-bt-keyboard-esc.hwdb`), udev rules (`79-gts7xl-sensors.rules`,
  `80-gts7xl-otg.rules`, `81-gts7xl-rtc.rules`, `82-gts7xl-pen-touch.rules`,
  `90-gts7xl-udisks-ignore.rules`), logind drop-ins, UPower drop-in, RTC offset
  script/systemd units, stable Bluetooth address script/service/drop-in/HID
  modules, SSH key-only drop-in, polkit wheel rules, console power-key
  helper and sysctl, and on-device boot-image writer with
  `gts7xlwifi-patch-cmdline.py` (rewrites the packaged BOOT header's
  `pmos_*` UUID/options from the active system before a write).
- `alsa-ucm-conf-samsung-gts7xlwifi` (`1-r1`): copies the 5G UCM/HiFi
  mappings and WirePlumber speaker format rule, installed for the WiFi card
  name `Samsung Galaxy Tab S7+ Wi-Fi` (`usr/share/alsa/ucm2/conf.d/sm8250/`).
  The r1 package also installs the relative alias
  `Samsung Galaxy Tab S7+ 5G.conf -> Samsung Galaxy Tab S7+ Wi-Fi.conf` so
  ALSA card `S5G` resolves the same UCM profile.
- `hexagonrpcd` (`0.5.0-r0`): upstream commit
  `da7a3742ab8d5273a281b70ee11f16fb2cb6a690`, Samsung gts7xl path patch,
  `/usr/lib/systemd/system/hexagonrpcd-sdsp.service`, sysusers, tmpfiles and
  `80-fastrpc.rules`. The service requires `/dev/fastrpc-sdsp`.
- `hexagonfs-samsung-gts7xlwifi` (`20261223-r1`, local only): serves
  `/usr/share/qcom/sm8250/Samsung/gts7xlwifi`, with `sensors/registry`
  linked to writable `/var/lib/hexagonrpcd/sensors-registry`. Install and
  upgrade scripts restore stock mtimes after APK timestamp normalization
  (`sns_reg.conf`: `1230735600`). Do not distribute the tablet's registry
  or add it or the proprietary firmware to Git.
- `linux-gts7xlwifi` (`7.3.4-r33`, `_kernelrel=32`): ships
  `/usr/lib/gts7xlwifi/boot-shim.img` and `.sha256`, trigger and
  post-install calling `/usr/libexec/gts7xlwifi-write-boot`. Its package
  release is independent of the shared kernel release so a BOOT-only
  refresh can be delivered; `_kernelrel` keeps the shared
  `linux-samsung-gts7xl` r32 dependency pinned. The current kernel is
  the shared `linux-samsung-gts7xl` r32 with WiFi patch `0060`.

The r9 rootfs image uses `postmarketos-ui-plasma-mobile` (Config `ui =
plasma-mobile`), `device-samsung-gts7xlwifi` r9, all four T970 firmware
packages, HexagonFS r1, `hexagonrpcd`, `linux-gts7xlwifi`, the PipeWire audio provider
(`postmarketos-base-ui-audio-backend-pipewire` 72-r0) with
`pipewire-pulse`, `pipewire-spa-bluez`, `pipewire-filter-graph` (plus
`-builtin`/`-ladspa`), `swh-fast-lookahead-limiter` 0.4.17-r0, UCM r1, and
the Plasma Mobile dependency set. Standalone PulseAudio and its backend are
absent. The image's `/home/user` was populated from `/etc/skel` and owned by
uid/gid 10000; `/etc/apk/keys` and `/var/cache/apk` contain the pmbootstrap
signing keys and remote indexes. The chroot and image were cleaned after
integration; `/etc/apk/world` matches the r6 backup and audio/UCM are
pulled by device dependencies/`install_if`.

## Rootless pmbootstrap build workflow

The installed pmbootstrap 3.13.0 requires root/sudo for its chroot operations.
On this host interactive sudo is unavailable, so builds were done through an
unprivileged user namespace wrapper (`scripts/pmb-userns.sh`) with
`/etc/subuid` mapping (`1000` maps to ns root; `100000..165535` are
subuids/gids), QEMU binfmt, and a per-chroot fake `/dev`, `/proc`, `/sys`.
Workdir: `~/work/galaxy-tab-s7plus-nura-userns`; config:
`scripts/nura-wifi-userns.cfg`.

Example commands (always `--no-cross` because crossdirect's `cc1` fails in this
namespace setup, and `--lax` for builds):

```sh
cfg=~/work/galaxy-tab-s7plus-mainline/scripts/nura-wifi-userns.cfg
wrap=~/work/galaxy-tab-s7plus-mainline/scripts/pmb-userns.sh
unshare --user --map-users=0:1000:1 --map-users=1:100000:65536 \
  --map-groups=0:1000:1 --map-groups=1:100000:65536 \
  --mount --pid --fork "$wrap" "$cfg" -y --no-cross --details-to-stdout \
  build --lax hexagonrpcd
unshare --user --map-users=0:1000:1 --map-users=1:100000:65536 \
  --map-groups=0:1000:1 --map-groups=1:100000:65536 \
  --mount --pid --fork "$wrap" "$cfg" -y --no-cross --details-to-stdout \
  install --no-image --password 147147 --sector-size 4096
```

`install --no-image` builds the rootfs chroot but skips fstab, the final
`mkinitfs`, home-from-skel, APK keys/indexes, and image creation. Those steps
were finished manually/finalized inside the rootfs using the same userns:

1. Write `/etc/fstab` with root UUID
   `94f79a6d-c7d1-4039-90b3-6151b698fd78` and boot UUID
   `170495c7-c514-49d9-898f-8ade45fd060a` (the UUIDs hardcoded in the built
   boot cmdline), then run `mkinitfs` in the rootfs chroot so `/boot/boot.img`
   carries `pmos_boot_uuid`/`pmos_root_uuid`.
2. Remove `/in-pmbootstrap`, `/usr/bin/qemu-aarch64-static`,
   `/tmp/apk_progress_fifo`, `/mnt/pmbootstrap`, `/mnt/appstream-data`; keep
   only the five remote lines in `/etc/apk/repositories`; populate
   `/etc/apk/keys` and `/var/cache/apk`; copy `/etc/skel` to `/home/user`
   with uid/gid 10000; clear `/tmp` and `/run`.
3. Build the disk image with

```sh
unshare --user --map-users=0:1000:1 --map-users=1:100000:65536 \
  --map-groups=0:1000:1 --map-groups=1:100000:65536 \
  sh scripts/build-t970-rootfs-image.sh \
  --rootfs ~/work/galaxy-tab-s7plus-nura-userns/chroot_rootfs_samsung-gts7xlwifi \
  --out ~/work/galaxy-tab-s7plus-nura-wifi-rootfs/samsung-gts7xlwifi-rootfs-r9.img
```

The image builder uses `mke2fs -d` + `sfdisk --sector-size 4096` + `dd`, not
loop devices: p1 is ext2 480 MiB (`pmOS_boot`, UUID
`170495c7-c514-49d9-898f-8ade45fd060a`) at LBA 2048, p2 is ext4
`pmOS_root` (UUID `94f79a6d-c7d1-4039-90b3-6151b698fd78`) after it; the GPT
header is at byte offset 4096. The r9 image reports rootfs used 3441 MiB,
root partition 6521 MiB, total image 7017 MiB; e2fsck:
`pmOS_boot 431/122880 files, 40308/122880 blocks`;
`pmOS_root 101563/834768 files, 895779/1669376 blocks`.
The 413-entry 5G-baseline initramfs was rebuilt after the r9 integration
(`/boot/initramfs` 19,240,313 bytes, `/boot/boot.img` 35,004,416 bytes).
The image builder only produces the offline image; installation is separate.

## Future kernel updates

Kernel sources live in the Nura `linux-samsung-gts7xl` package (shared 5G/WiFi
r32, `0060` WiFi DTS patch). The boot/update package `linux-gts7xlwifi` and
the on-device writer are separate:

1. Change/build the kernel and rootfs through pmbootstrap (rootless userns
   wrapper above), rebuild the rootfs so `/boot/vmlinuz`, `/boot/initramfs`,
   `/boot/sm8250-samsung-gts7xlwifi.dtb` and `/boot/boot.img` are refreshed,
   and run the final `mkinitfs` with the UUID fstab.
2. Refresh the export symlinks from the new rootfs `/boot` (as in
   `~/work/galaxy-tab-s7plus-nura-wifi-export`), then rebuild the signed boot
   shim and update the package source with:

```sh
python3 scripts/build-t970-boot.py \
  --export ~/work/galaxy-tab-s7plus-nura-wifi-export \
  --build-recovery \
  --out-dir ~/work/galaxy-tab-s7plus-recovery-test/boot-image-wifi-r32 \
  --update-package ~/work/galaxy-tab-s7plus-nura/device/testing/linux-gts7xlwifi
```

   The builder reads the stock T970 `inputs/stock/boot.img`/`recovery.img`,
   uses pinned 5G tools and `tools/libfdt`, writes `boot-shim.img` and
   `recovery-shim.img`, and updates `linux-gts7xlwifi` pkgver/pkgrel/sha512.
3. Rebuild `linux-gts7xlwifi` and refresh/reinstall the rootfs; the package's
   APK trigger/post-install runs `gts7xlwifi-write-boot`. The default
   `/etc/gts7xlwifi/write-boot.conf` is dry-run (`WRITE_BOOT=no`); enabling
   it writes only BOOT with a verified readback, backs up BOOT to
   `/var/lib/gts7xlwifi/boot-*.img`, and never touches RECOVERY.
   The enabled path was exercised on the tablet with owner approval on
   2026-12-23: a live-export test updater wrote BOOT (`4a89...` →
   expected `d410...`), saved the old image as backup, left RECOVERY
   (`62e...`) unchanged, restored `WRITE_BOOT=no`, and rebooted normally
   into graphical Nura. See `PACKAGING.md` and
   `/tmp/opencode/gts7xl-boot-write-test/`.

## Remaining blockers and hardware validation

- RECOVERY tests: v3 proved automatic module loading, touch, PCIe/Wi-Fi
  and Bluetooth initialization. The v4 experiment proved Wi-Fi scanning
  (with `ip link set wlan0 up` first), WPA2 association and DHCP exchange
  (`udhcpc` leased 192.168.1.122 from 192.168.1.1; the missing default
  udhcpc script prevented applying it), manual static IPv4/route pings to
  the gateway and 1.1.1.1 at 0% loss, and Bluetooth BLE discovery using the
  5G `btmgmt -i 0` sequence after hci0 was ready. The v4 initramfs additions
  and filesystem trim were rejected and reverted to the exact 5G baseline;
  source device package pkgrel is back to 6 and the rootfs chroot cleaned.
  The clean v5 candidate (413-entry 5G-baseline initramfs plus
  `pmos.debug-shell`) was flashed RECOVERY-only and confirmed working.
  Runtime WPA testing should follow the 5G `/tmp/w` wpa_supplicant method
  with a bound udhcpc script.
- Install: Heimdall reported BOOT success but USERDATA transfer failed.
  The 5G `write-userdata.sh` then wrote 7,356,809,216 bytes to the T970's
  `PARTNAME=userdata` (`/dev/sda36`) from v5 RECOVERY over USB and verified
  the full image hash. BOOT (`/dev/sda22`) also matched its artifact on
  readback. Logs: `flash-rootfs-20261223.log`, `write-userdata-20261223.log`
  and `write-userdata-notes.md` next to the rootfs image. DTBO and vbmeta
  were not changed.
- Recovery shutdown (owner-confirmed): unplug USB and any charger first,
  then run `poweroff -f` on the tablet's local RECOVERY shell (not over
  Telnet). With USB connected, shutdown appeared to reboot; disappearance
  of the USB gadget alone is not proof of power-off.
- Boot blocker: after a true cold power-on with Power alone, the owner saw
  corrupted yellow pulsing before the RECOVERY debug shell, distinct from
  the brief display garbage seen on direct RECOVERY entry. This suggests
  a different startup path but does not locate the failure. The paired
  normal BOOT cmdline has no `pmos.debug-shell`; v5 RECOVERY adds it.
  The resulting shell reports `androidboot.boot_recovery=1` and
  `pmos.debug-shell`; pstore was empty. Earlier read-only checks showed
  the first 32 bytes of `misc` were zero and both nested GPT partitions
  were visible. Offline `unpack_bootimg`/`cmp` confirmed identical kernel
  slots, embedded stock DTBs, and decompressed initramfs contents in BOOT
  and v5 RECOVERY; the latter also match the successful kexec export.
  BOOT has no embedded recovery DTBO section; v5 has a 2,040,129-byte
  section. The bootloader's runtime DT and initrd handoff for normal BOOT
  is unobserved. The shim paints a solid yellow error and halts for an
  invalid incoming DTB; a green bar marks Linux handoff. The owner's
  report of corrupted yellow pulsing did not conclusively match either.
  In the owner's cold-start recording (`PXL_20261223_042435926.mp4`),
  the green bar appears around 21 s, then display corruption/blanking,
  visible initramfs logs around 25 s and the debug shell by 27 s. There is
  no visible second Samsung splash after the bar. Readback from that exact
  shell confirmed `androidboot.boot_recovery=1` and `pmos.debug-shell`.
  The initramfs goes straight to `Entering debug shell` after USB setup
  without a root-mount error, pstore is empty, and `misc`'s 32-byte command
  field is still zero. This points to recovery selection before Linux;
  the reason for that selection and whether a normal BOOT ever starts
  are unproven. A temporary `EVIOCGKEY` probe in RECOVERY reported
  Volume Up, Volume Down and Power released on all three input devices
  (`pm8941_pwrkey`, `pm8941_resin`, and `gpio-keys`); this does not
  sample keys at bootloader time. No persistent files changed on the
  tablet. The next discriminator is a normal restart from the Download
  Mode entry screen's Cancel option, without flashing or changing
  bootloader settings. The owner tried it; that exact session again
  reported `androidboot.boot_recovery=1`, `pmos.debug-shell`, intentional
  debug-shell entry and empty pstore. Neither start path has demonstrated
  execution of normal BOOT. A separate offline `unpack_bootimg` comparison
  against T970 stock BOOT found only the kernel size (53,596,172 →
  51,773,440 bytes), ramdisk size (810,678 → 15,339,772 bytes), and
  command line changed among the reported header fields. Both have a v2
  header with 4096-byte pages, identical load fields, no recovery DTBO,
  and a byte-identical embedded stock DTB section (`cmp` exit 0).
  This matches the documented 5G BOOT construction (5G `NOTES.md`,
  r15 recipe and r20 normal-boot result); the archived 5G r20 binary
  was not locally available for a direct comparison. The static DTB
  does not establish the runtime `/memory/reg` or `/chosen` initrd
  bounds that the shim consumes. If supported normal-boot diagnostics
  are available, compare those values with a known-good capture and
  check whether the ramdisk intersects the shim's reserved range.
  No normal-BOOT handoff capture is available yet.

  Read-only follow-up on the kexec-booted rootfs: although `/sys/fs/pstore`
  contains no files, `/var/lib/systemd/pstore/console-ramoops-0` contains
  61,380 bytes and one early kernel boot banner. It records
  `androidboot.boot_recovery=1`, `pmos.debug-shell`, `dtb_idx=0`,
  `dtbo_idx=3`, debug-shell entry and `kexec_core: Starting new kernel`.
  This confirms that the recovery console survived kexec, not that any
  normal BOOT log survived power-off or that BOOT did or did not execute.
  The owner has no early-console capture setup. The public
  [Nura serial guide](https://wiki.postmarketos.org/wiki/Serial_debugging)
  is generic; no supported SM-T970 routing or voltage was found. The
  [SM-T970 UniXNU log example](https://unixnu.com/devices/gts7xlwifi)
  reads a payload log from TWRP after boot, not stock partition selection
  before handoff. Do not retry the same recovery capture or probe
  undocumented pins. The observed green bar proves a shim handed off,
  not that BOOT ran: BOOT and v5 RECOVERY contain the same shim and paint
  the same green completion bar, while this session reports recovery
  cmdline state (`androidboot.boot_recovery=1` and `pmos.debug-shell`).
  An offline BOOT-only diagnostic candidate was prepared at
  `~/work/galaxy-tab-s7plus-recovery-test/boot-diagnostic-blue/`
  (`boot-shim.img` 71,303,168 bytes, SHA-256
  `4a89aa00c51855d93862918b2dd98e66abd8a689158656f9792c18c7592f805b`).
  Its scratch shim paints a blue top bar on successful handoff rather
  than green; failure colours and logic are unchanged. After separate
  explicit owner approval, Heimdall flashed BOOT only in a fresh Download
  Mode session (exit 0, `BOOT upload successful`, `--no-reboot`, log
  `flash-boot-20261223.log`); no BOOT readback has been done yet.
  RECOVERY/USERDATA/vbmeta were not touched. Compare the whole image
  with the baseline: the only changes are kernel shim byte `0x821`
  (colour immediate) and the 20-byte boot-header id field; kernel, DTB,
  ramdisk, cmdline, footer/vbmeta and trailer are unchanged. Unicorn
  emulation of this shim source reached the Image with blue pixels on
  rows 0–63 only. A blue observation would prove normal BOOT executed;
  green would indicate the unchanged recovery shim; no blue is not by
  itself proof that BOOT did not start. After the BOOT-only upload, the
  owner reported Plasma booted; live USB SSH confirmed
  `androidboot.boot_recovery=0`, no `pmos.debug-shell`, and the ext4 root
  filesystem on `/dev/loop0p2`. This confirms a normal rootfs boot,
  not why the earlier image entered RECOVERY. Evidence: `build.log`,
  `verification.log`, `emulator-test.log`, `flash-boot-20261223.log`,
  and `README.md` in that directory.
  See `/tmp/opencode/tab-s7plus/normal-boot-retained-evidence-verified.log`.

- Plasma rotation: the owner reports that auto-rotation swaps landscape
  and portrait. On the live tablet, `kscreen-doctor -o` showed DSI-1 at
  logical `876x1400` with `inTabletMode` auto-rotation. Applying
  `kscreen-doctor output.DSI-1.autoRotatePolicy.never output.DSI-1.rotation.none`
  changed it to `1400x876` with policy `never`; KWin saved `Never` and
  `Normal`. This is a user-session workaround, not a sensor calibration
  fix. The owner confirmed the locked display is upright and touch aligns.
  In that landscape check, SensorProxy reported `left-up`, while `ssccli`
  reported approximately X=7.73, Y=0.16, Z=6.42 m/s². A subsequent pose
  sweep captured +X in landscape and +Y in clockwise portrait, but
  SensorProxy stayed `undefined` after its restart. Debug logs established
  that Nura tags ADSP and SDSP as `ssc-accel` and SensorProxy selected
  ADSP, where the r9 rule had no mount matrix and the proxy used identity.
  A temporary SDSP-only rule confirmed the alternate discovery path and
  was removed. The locally built r10 APK supplies the same correction on
  both nodes. Extracted r9/r10 payloads differ only in the main package's
  sensor rule; `udevadm verify` passed and all four subpackage payloads
  match. Build and validation logs are under
  `/tmp/opencode/gts7xl-sensors-build/` (`build-device-r10.log` and
  `r10-verify.mZnt3s/final-validation.log`). After owner approval, the
  main package and the three already-installed subpackages were upgraded
  to r10 on the live tablet (`tablet-r10-install.log`); they are not in the
  offline r9 image. Both kernel packages remained at 7.3.4-r32,
  `WRITE_BOOT=no` remained in effect, and the regenerated `/boot/initramfs`
  was byte-identical to the exported 413-entry baseline. A normal reboot
  completed without flashing a partition: SSH confirmed a new boot ID,
  `androidboot.boot_recovery=0`, ext4 root, r10 installed, and the same
  matrix on both FastRPC nodes. The sensor services were active.
  The upstream 3.9 orientation code classifies the captured
  samples as `normal` and `left-up` with the correction; the identity
  control returns `left-up` and `bottom-up`. After re-enabling Plasma
  auto-rotation, the live landscape pose reported `normal` and KWin
  reported `1400x876` with policy `inTabletMode`. The owner confirmed
  auto-rotation works as expected; the live portrait sample was
  `left-up`, `876x1400`, policy `inTabletMode`. Host logs:
  `/tmp/opencode/gts7xl-sensors-build/{pose-sweep.eFXNjf.log,sensor-node-selection.log}`.

- Boot services: the owner reported two red lines. `systemctl --failed`
  found no failed system units. The user journal shows the two Plasma
  helpers (`plasma-gmenudbusmenuproxy` and `plasma-xembedsniproxy`) aborted
  with `could not connect to display` and hit their restart limits. KWin's
  wrapper reported `Failed to create Xwayland connection sockets` earlier
  in the same boot. No Xwayland executable or `DISPLAY` was present.
  Separately, user-session `vvmd` exited after losing D-Bus. The owner
  accepted these as non-blocking; Xwayland was not installed and the
  services were not changed. Host logs:
  `/tmp/opencode/gts7xl-sensors-build/tablet-r10-{rotation-and-boot-failures,boot-unit-journal,proxy-environment}.log`.

  A fresh v6 build repeated the 5G `tools/build-recovery-shim.sh`
  sequence (the same five Python tools, with T970's stock BOOT/DTB and
  export paths) into `~/work/galaxy-tab-s7plus-recovery-test/v6-exact-recipe`
  (`run.log`, exit 0). Its `boot-shim.img` is bit-for-bit identical to the
  flashed image (SHA-256 `b5274f42c52e7c8336662e54cf52cdac91cbcbdb5a4ae8dfd8c4687d056aa430`). This rules out a local
  packaging drift but does not change the normal-boot result; the fresh
  artifact was not flashed.

  For the rootfs test, the owner ran the 5G runbook's
  RECOVERY-to-rootfs
  kexec test with the matching T970 payload and normal BOOT cmdline.
  Plasma Mobile reached the login screen and accepted the PIN; the owner
  confirmed Wi-Fi association, Bluetooth operation, and a working battery
  indicator. No sound was heard. This demonstrates that the installed
  USERDATA rootfs can boot; it does not validate normal BOOT, speaker
  routing, or the remaining peripherals. Runtime audio evidence: ALSA
  registered card 0 (`S5G`, `Samsung Galaxy Tab S7+ 5G`), but WirePlumber
  reported no audio devices, sinks, or sources. The shipped UCM entry is
  named for the Wi-Fi card. The owner confirmed `alsaucm -c hw:0 list
  _verbs` failed with ENOENT on the installed mapping and returned `HiFi`
  with a 5G-name alias in a temporary UCM tree. The owner still saw no
  sinks after adding the alias to the live system and restarting
  WirePlumber. The alias fixed UCM lookup, but WirePlumber was not the
  active audio backend.
  The runtime exposes three playback PCMs and udev marks card 0 initialized.
  The built rootfs installs `pulseaudio-wireplumber` (its
  `51-pulseaudio.conf` disables `hardware.audio` and `hardware.bluetooth`
  in the main profile) alongside an enabled `pipewire-pulse.socket`.
  WirePlumber's debug trace shows V4L2 enumeration but not ALSA monitor
  activation. Runtime `pactl info` identified standalone `pulseaudio`
  (not PipeWire's PulseAudio server), with only the `auto_null` sink.
  WirePlumber's empty audio list is expected for that backend choice;
  its startup journal shows `module-udev-detect` found `platform-sound`,
  but `module-alsa-card` with `use_ucm=yes` failed to find a working
  profile before the alias was added. After reloading PulseAudio's
  `module-udev-detect` with the alias in place, the owner confirmed
  `alsa_card.platform-sound` and
  `alsa_output.platform-sound.HiFi__Speaker__sink` appeared (S16LE,
  stereo, 44.1 kHz, IDLE), and the Plasma speaker icon recovered.
  The owner confirmed audible playback from the tablet speakers.
  The UCM package recipe (`1-r1`) now ships the same alias alongside
  the Wi-Fi card entry; the live r8 rootfs and r8 image now install it.
- Audio/GPU/video/SLPI firmware were packaged from T970 stock. The current 5G
  tuning (`arch/gts7xl-device/files/60-gts7xl-speaker-protection.conf` in
  the 5G reference) is a native PipeWire graph, not a standalone PulseAudio
  profile. It uses SWH LADSPA `fast_lookahead_limiter_1913`
  (`fastLookaheadLimiter`). The cached aarch64 indexes have
  `pipewire-filter-graph`, `-builtin`, and `-ladspa` 1.6.12-r3 but no
  `swh-plugins`. Upstream SWH v0.4.17 commit
  `8b50f3434b8b30dff16020d17608ced9ee04477b` was checked in scratch:
  generation and host compilation of the single limiter succeeded, and
  `ladspa_descriptor(0)` returned ID 1913 and label `fastLookaheadLimiter`.
  The focused `device/testing/swh-fast-lookahead-limiter/APKBUILD` now
  builds `swh-fast-lookahead-limiter-0.4.17-r0.apk` for aarch64 in the
  rootless pmbootstrap package cache (`packages/edge/aarch64/`). It
  contains `/usr/lib/ladspa/fast_lookahead_limiter_1913.so`. Running
  that exact packaged `.so` under QEMU aarch64 measured both channel
  peaks at 0.473151 with the −6.5 dBFS limit, versus 0.900000 with the
  0 dBFS control. This verifies the limiter offline, not the full graph
  or physical speakers.

  The missing module was then staged without touching the rootfs:
  `libpipewire-module-filter-chain.so` is in `pipewire-pulse` 1.6.12-r3,
  not in the filter-graph package. Fetching `pipewire-pulse`,
  `pipewire-filter-graph`, `pipewire-filter-graph-builtin`,
  `pipewire-filter-graph-ladspa`, and `pipewire-tools` (1.6.12-r3),
  extracting them into `/tmp/opencode/gts7xl-audio/staged/overlay`, and
  running the aarch64 binaries under QEMU in a separate runtime directory
  exercised the unchanged 5G fragment (SHA-256 matches the reference:
  `04a27313...98ca6`). WirePlumber selected
  `effect_input.gts7xl_speakers` as `default.audio.sink`, linked
  `effect_output.gts7xl_speakers` to a simulated
  `alsa_output.platform-sound.HiFi__Speaker__sink`, and activated stereo
  FL/FR links through the filter. `diagnostics/test-speaker-graph.py`
  passed on that live `pw-dump` snapshot. A 440 Hz stereo 0.9 full-scale
  playback recorded at the simulated speaker (`captured.raw`) peaked at
  15504 (0.9 × 0.47315 full scale, RMS 10908), matching the limiter
  ceiling. With the graph fragment absent but the same simulated sink
  and playback (`captured-negative.raw`), the default reverted to the raw
  speaker, the verifier failed with `wrong default sink`, and the monitor
  recorded peak 29490 (0.9 full scale, RMS 20853). This verifies the
  complete filter graph and routing offline; at that point the tablet
  still used standalone PulseAudio and no filter was active or installed
  there. Switching the backend and validating physical speakers was done
  later as described below. Keep the existing UCM amplifier gain cap.

  On 2026-12-23 the owner booted the existing r6 rootfs by kexec and
  provided SSH access on `172.16.42.1` for a non-persistent hardware
  test. The staged overlay and exact 5G fragment were copied to
  `/tmp/gts7xl-audio-test`; PipeWire and WirePlumber ran from transient
  user units (`gts7xl-audio-pw`, `gts7xl-audio-wp`) with a private
  runtime directory, leaving system PulseAudio, PipeWire and
  WirePlumber running. WirePlumber created the real
  `alsa_output.platform-sound.HiFi__Speaker__sink` in S16LE at 48 kHz,
  made `effect_input.gts7xl_speakers` the default sink, and linked the
  stereo filter path to that hardware node. During default-target
  playback, `diagnostics/test-speaker-graph.py` passed on live
  `pw-dump` snapshots (`rc=0`) and showed active FL/FR links from
  `pw-play` through the filter to the speaker with no bypass link.
  Monitoring the speaker sink recorded a 440 Hz tone at input amplitude
  0.05 as peak 1888/RMS 1141 per channel (dominant 439.76 Hz), and at
  amplitude 0.5 as peak 15504/RMS 10872 (dominant 440.08 Hz), matching
  the limiter ceiling. The 0 dBFS control offline was 29490. Both
  tones were played to the physical sink, but audible confirmation by
  ear is still pending. `bluez_output` was not linked: the fragment has
  a single `target.object` naming the speaker sink and no global
  redirect. No Bluetooth audio device was paired (`bluetoothctl
  devices` empty), while the adapter remained powered and existing
  system services and PulseAudio sink stayed active. The staged
  `pipewire-spa-bluez` was fetched because it is absent from the
  rootfs; isolated WirePlumber then loaded its BlueZ SPA but got
  `org.bluez.Error.NotPermitted` while PulseAudio still owned BlueZ
  profiles. At that stage real Bluetooth audio through PipeWire remained
  untested and a future backend switch needed to handle that conflict.
  Transient units were stopped and `/tmp/gts7xl-audio-test` removed;
  no package, configuration or rootfs file was changed. Evidence:
  `/tmp/opencode/gts7xl-audio/tablet/evidence/` (captures and dumps).
  Nura already offers `postmarketos-base-ui-audio-backend-pipewire`
  (`72-r0` in the cache) with `pipewire-pulse` (`1.6.12-r3`), ALSA,
  BlueZ, and tools. The existing PulseAudio provider explicitly conflicts
  with `pipewire-pulse`; the two providers are alternatives, not additive.
  The offline `diagnostics/test-speaker-limiter.py` uses stereo sample
  buffers to test the limiter independently of either backend.

  On 2026-12-23 the backend was switched and integration completed in the
  r8 chroot and live rootfs. `device-samsung-gts7xlwifi` r8 ships the
  audio subpackage (`install_if` device + base-ui-audio) that installs the
  exact 5G fragment at `/usr/share/pipewire/pipewire.conf.d/` and depends on
  the PipeWire backend, all three filter-graph packages and the SWH limiter.
  UCM r1 ships the 5G card-name alias. In the chroot rootfs standalone
  PulseAudio and `postmarketos-base-ui-audio-backend-pulseaudio` were
  removed; `postmarketos-base-ui-audio-backend-pipewire` 72-r0,
  `pipewire-pulse`, `pipewire-alsa`, `pipewire-spa-bluez`,
  `pipewire-tools`, `pipewire-filter-graph`/`-builtin`/`-ladspa` 1.6.12-r3,
  `liblc3` 1.0.4-r0 and `swh-fast-lookahead-limiter` 0.4.17-r0 were
  installed, and `/etc/apk/world` restored to the r6 baseline. The PipeWire
  drop-in in `/usr/share/pipewire/pipewire.conf.d/` is loaded automatically;
  the earlier filter failure was missing SPA plugins
  (`libspa-filter-graph*.so`), not the config path. No `/etc/pipewire`
  symlink remains (duplicating `/usr/share` config was unnecessary).
  The r7/r8 packages were also installed on the live kexec rootfs. After
  restarting user PipeWire/WirePlumber and starting `pipewire-pulse.socket`,
  `pipewire`, `wireplumber`, and `pipewire-pulse.socket` were active;
  `pactl info` showed `PulseAudio (on PipeWire 1.6.12)`, default sink
  `effect_input.gts7xl_speakers`, default source
  `alsa_input.platform-sound.HiFi__Mic__source`. `pw-dump` showed the tuned
  sink, `effect_output.gts7xl_speakers`, physical
  `alsa_output.platform-sound.HiFi__Speaker__sink`, microphone, and
  `bluez_midi.server`. `diagnostics/test-speaker-route-live.sh` played raw
  440 Hz stereo tones into the default sink while recording the physical
  speaker monitor:
  - low (`amp=0.05`): captured peak 1888, RMS 1143 per channel;
  - high (`amp=0.5`): captured peak 15504, RMS 10886 per channel, matching
    the -6.5 dBFS limiter ceiling.
  `diagnostics/test-speaker-graph.py` passed on both live dumps (`rc=0`;
  active FL/FR links `pw-play -> effect_input -> effect_output -> speaker`,
  no bypass). Evidence:
  `/tmp/opencode/gts7xl-audio/tablet/evidence-r8/gts7xl-audio-r8-test/`
  (`dump-*.json`, `captured-*.raw`), run log
  `/tmp/opencode/gts7xl-audio/run-route-live-r8.log`, script
  `diagnostics/test-speaker-route-live.sh`. The earlier live PulseAudio test
  had owner ear confirmation; audible confirmation of the integrated
  filtered tones was not separately reported, though the monitor captures
  prove the signal reached the physical speaker sink.
- Bluetooth audio (normal-boot r10): a paired headset exposed an A2DP
  sink. Both channels of the PipeWire tone linked to that sink, it reached
  `RUNNING`, `pw-play` exited 0, and the owner heard the tone. With the
  headset selected as default, disconnecting it (without unpairing)
  removed the Bluetooth sink and restored `effect_input.gts7xl_speakers`
  as the default. Logs:
  `/tmp/opencode/gts7xl-sensors-build/tablet-r10-bt-{playback,fallback}.log`.
- Sensors: 200 registry files were recovered from this tablet's persist
  partition using read-only `debugfs`, not the empty factory image. With
  r9 and HexagonFS r1 live, `ssccli` returned accelerometer, magnetometer
  and compass measurements, and SensorProxy reported `HasAccelerometer`
  true. `hexagonrpcd-sdsp` stayed active without further SLPI crashes
  during the observation window. Ambient light was not exposed by the
  tested stack. The firmware matrix falls back to identity; the r10
  SensorProxy correction and live Plasma rotation are recorded above. See
  `/tmp/opencode/gts7xl-sensors-build/tablet-sensors-test.log` and
  `tablet-final-state.log` in the same directory.
- GPU: on the kexec-booted r9 rootfs, an EGL/GLES shader draw on Mesa
  Freedreno `FD650` returned the expected RGBA values for all 128 pixels.
  Forcing `llvmpipe` failed the hardware check (exit 1). The running KWin
  compositor separately reported OpenGL ES on Freedreno `FD650`, with
  nonzero GPU cycles on its `msm` render node. Evidence:
  `/tmp/opencode/gts7xl-gpu-live/{results,kwin-drm}.log`.
- Venus: FFmpeg explicitly used `h264_v4l2m2m` on `/dev/video1` to encode
  a 320×240 test pattern and `/dev/video0` to decode it; both selected
  `qcom-venus` and exited 0. The independent verification run produced
  118,355 bytes of H.264 and 10 decoded NV12 frames with distinct
  checksums. The decoder reported 384×256, so this is a frame-processing
  smoke test, not a crop, format-compatibility, or playback test.
  Evidence: `/tmp/opencode/gts7xl-venus-live/codec-run.log`.

Verification evidence: `build-rootfs-image.log`,
`build-rootfs-r9.log`, `samsung-gts7xlwifi-rootfs.img.sfdisk.txt`,
`samsung-gts7xlwifi-rootfs-r9.img.sfdisk.txt`, `.sha256`, e2fsck logs,
chroot package/config/file checks, boot-shim structural verifier
(header v2, stock vbmeta/vbmeta footer, `SEANDROIDENFORCE`,
kernel/DTB/initramfs byte equality), and
`~/work/galaxy-tab-s7plus-nura-wifi-export` symlink checks. The r9 image
e2fsck reported clean; the rebuilt `/boot/initramfs` has 413 entries with
`iw`, `btmgmt`, `i2ctransfer`, `kexec`, no WPA/IP/udhcpc tools, and
btrfs/xfs/f2fs support present. Live audio evidence is under
`/tmp/opencode/gts7xl-audio/tablet/evidence-r8/`.

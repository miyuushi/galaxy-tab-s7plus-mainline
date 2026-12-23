# Packaging the SM-T970 (`gts7xlwifi`) port

This is the Nura/pmbootstrap packaging model for the Wi-Fi Tablet S7+.
The 5G port's pmaports split is the base: a device package plus the
shared kernel package and its DTB patch.  The Wi-Fi port additionally
ships local firmware/HexagonFS packages, an audio-limiter package and
the BOOT-image updater package for APK kernel updates.

Nothing in this document says that the development image has been
flashed to USERDATA.  BOOT/USERDATA writes remain a separate, explicit
owner operation and erase existing USERDATA contents.

## Repositories and reusable tooling

- Main port repository:
  <https://github.com/miyuushi/galaxy-tab-s7plus-mainline.git> (branch
  `main`).  It holds the port notes, host scripts and a pinned submodule
  at `tools/gts7xl-port` for
  `https://github.com/tarpediem/gts7xl-mainline.git`
  (commit `d9a5409c8caca775bdefdee37da22a615e05bf81`, GPL-2.0).  The
  former `/tmp/...` and `~/work/...5g-reference` checkouts are not
  build prerequisites.
- Nura pmaports fork for this port:
  <https://github.com/miyuushi/gts7xlwifi-pmaports.git>, branch
  `gts7xlwifi` (local checkout
  `~/work/galaxy-tab-s7plus-nura`): the shared `linux-samsung-gts7xl`
  r32 (with 0060 Wi-Fi DTB), device/firmware/UCM/HexagonFS/audio
  packages, patched `hexagonrpcd`, and `linux-gts7xlwifi`.
- `tools/libfdt` is a copy of the upstream kernel `scripts/dtc/libfdt`
  sources, not 5G port work.  The submodule's `mkshim.py` consumes it.
- Clone/check out with submodules before running host tools:

  ```sh
  git clone --recurse-submodules \
    https://github.com/miyuushi/galaxy-tab-s7plus-mainline.git
  git clone -b gts7xlwifi \
    https://github.com/miyuushi/gts7xlwifi-pmaports.git
  # or in an existing checkout:
  git submodule update --init --recursive
  ```

## Local-only inputs (never commit)

Samsung firmware, the per-tablet sensor registry and the prebuilt BOOT
image are kept out of Git and out of package feeds.  Populate them from
the owner's SM-T970 stock firmware and this tablet's read-only persist
backup using the pinned 5G extraction tools:

```sh
scripts/prepare-t970-local-inputs.py \
  --aports ~/work/galaxy-tab-s7plus-nura \
  --bl /path/to/T970/BL_*.tar.md5 \
  --ap /path/to/T970/AP_*.tar.md5 \
  --persist-registry /path/to/device-persist-sensors-registry.tar
```

Use `--vendor vendor.img` instead of `--ap` if `vendor.img` is already
extracted.  The helper writes:

- `firmware-samsung-gts7xlwifi-{gpu,adsp,slpi,venus}/` local firmware;
- `hexagonfs-samsung-gts7xlwifi/hexagonfs.tar.gz`, containing the DSP
  files, matching socinfo, stock `sns_reg.conf`/version and the
  tablet's registry (never `config.stock`).

The HexagonFS archive is deterministic for identical input metadata.
After populating, update hashes if your stock firmware differs:

```sh
pmbootstrap checksum \
  firmware-samsung-gts7xlwifi-gpu firmware-samsung-gts7xlwifi-adsp \
  firmware-samsung-gts7xlwifi-slpi firmware-samsung-gts7xlwifi-venus \
  hexagonfs-samsung-gts7xlwifi
```

The registry backup can be made with read-only `debugfs` from a saved
persist image; the factory persist image does not contain runtime
sensor calibration.  Keep the archive private.

## Reproducible pmbootstrap installation

Use the Nura `systemd-edge` channel with a pmaports checkout containing
the `gts7xlwifi` branch.  Select device `samsung-gts7xlwifi` and UI
`plasma-mobile`.  `deviceinfo_flash_method="none"` intentionally blocks
pmbootstrap from flashing the tablet; a host installer performs the
Samsung BOOT assembly and the explicitly approved USERDATA write.

### 1. Build packages and initial rootfs

```sh
pmbootstrap build --lax --arch aarch64 \
  firmware-samsung-gts7xlwifi-gpu firmware-samsung-gts7xlwifi-adsp \
  firmware-samsung-gts7xlwifi-slpi firmware-samsung-gts7xlwifi-venus \
  hexagonfs-samsung-gts7xlwifi hexagonrpcd swh-fast-lookahead-limiter \
  alsa-ucm-conf-samsung-gts7xlwifi linux-samsung-gts7xl \
  device-samsung-gts7xlwifi
pmbootstrap install --no-image --sector-size 4096 --password <dummy>
```

The device package does not depend on `linux-gts7xlwifi` during this
pass: the BOOT updater package needs the finished initramfs before its
shim can be built.  This avoids a circular build.

Finalize the rootfs with the SM-T970 partition UUID contract.  The
builder scripts use these UUIDs and require matching `/etc/fstab`:

```sh
ROOTFS="$(pmbootstrap config work)/chroot_rootfs_samsung-gts7xlwifi"
WORK="$(pmbootstrap config work)"
pmbootstrap chroot -r -- sh -ec '
cat > /etc/fstab <<EOF
UUID=94f79a6d-c7d1-4039-90b3-6151b698fd78 / ext4 defaults 0 0
UUID=170495c7-c514-49d9-898f-8ade45fd060a /boot ext2 nodev,nosuid,noexec 0 0
EOF
mkinitfs
'
```

`install --no-image` skips pmbootstrap's normal key/index copy. Populate
them so future APK updates work on the installed system:

```sh
mkdir -p "$ROOTFS/etc/apk/keys" "$ROOTFS/var/cache/apk"
cp -L "$WORK/config_apk_keys/"*.pub "$ROOTFS/etc/apk/keys/"
cp -L "$WORK/cache_apk_aarch64/APKINDEX."*.tar.gz "$ROOTFS/var/cache/apk/"
```

Remove pmbootstrap-only state before creating the image (`in-pmbootstrap`,
qemu binary, `/tmp/apk_progress_fifo`, `/mnt/pmbootstrap`,
`/mnt/appstream-data`, `/run/*`, `/tmp/*`), as described in
`ROOTFS-PLAN.md`.

### 2. Build the matching BOOT image and updater APK

The rootfs chroot's `/boot` now contains the finalized `boot.img`,
`vmlinuz` and Wi-Fi DTB.  Build the Samsung BOOT shim from it using
the submodule tools and the owner's stock BOOT/RECOVERY images:

```sh
python3 scripts/build-t970-boot.py \
  --export "$ROOTFS/boot" \
  --stock-dir /path/to/stock/boot-recovery \
  --out-dir ~/work/gts7xlwifi-boot \
  --update-package ~/work/galaxy-tab-s7plus-nura/device/testing/linux-gts7xlwifi
pmbootstrap build --lax --arch aarch64 linux-gts7xlwifi
```

`--update-package` packs the new BOOT image and updates
`pkgver`/`pkgrel` (`_kernelrel` stays pinned to the shared kernel
release).  The BOOT refresh gets its own companion package release.

### 3. Install the updater into a clean rootfs pass

```sh
pmbootstrap install --no-image --sector-size 4096 --add linux-gts7xlwifi
```

Re-apply the fixed `/etc/fstab`, `mkinitfs`, and cleanup above, then
build the 4096-byte-sector GPT image:

```sh
sh scripts/build-t970-rootfs-image.sh \
  --rootfs "$ROOTFS" \
  --out ~/work/samsung-gts7xlwifi-rootfs.img
```

Flash the matching BOOT and the rootfs image only after explicit
approval; writing USERDATA erases it.  The existing 5G tools/reference
remain the flashing procedure for the stock bootloader.

## Kernel updates through APK

1. Update `linux-samsung-gts7xl` (patches/config/version) and build it
   with pmbootstrap; build a fresh rootfs so `/boot/boot.img` has the
   new kernel and initramfs.
2. Run `scripts/build-t970-boot.py --export "$ROOTFS/boot" ... --update-package`
   and build `linux-gts7xlwifi`.  Its dependency is pinned to
   `linux-samsung-gts7xl=<pkgver>-r<_kernelrel>`.
3. Deliver the two APKs to the tablet (local repository or
   `pmbootstrap sideload`).  The shared kernel APK refreshes
   `/boot/vmlinuz`, `/boot/boot.img`, etc.; the updater's APK trigger
   invokes `/usr/libexec/gts7xlwifi-write-boot`.

The updater defaults to dry-run (`WRITE_BOOT=no` in
`/etc/gts7xlwifi/write-boot.conf`).  When enabled, it:

- verifies the packaged image checksum;
- rewrites only the Android boot-header `pmos_*` cmdline parameters to
  the running system's UUIDs (`gts7xlwifi-patch-cmdline.py`), so the
  same APK works with any pmbootstrap-generated filesystem UUIDs;
- checks the partition size and Android magic;
- backs up the old BOOT under `/var/lib/gts7xlwifi/`, writes BOOT, and
  verifies readback; it never touches RECOVERY.

The APK path was dry-run tested on the live normal-boot tablet with
`device-samsung-gts7xlwifi` r11 and `linux-gts7xlwifi` r33: the trigger
logged the patched cmdline and `dry run: would ...`, while the BOOT
partition readback stayed at
`4a89aa00c51855d93862918b2dd98e66abd8a689158656f9792c18c7592f805b`.
Logs are under `/tmp/opencode/gts7xl-*`; do not enable writes without
the owner's explicit partition-write approval.

The full two-pass installation was validated in a disposable pmbootstrap
work directory from a clean pmaports checkout at commit `7fc0e73`,
with local inputs extracted from the owner's T970 firmware:

- The fast packages (firmware, UCM, HexagonFS, hexagonrpcd, limiter and
  device r12) built successfully.  The shared kernel was compiled from
  the clean source with the host ARM64 LLVM toolchain using the exact
  config/patches (kernel release `7.3.4-r32`) and packaged into
  `linux-samsung-gts7xl-7.3.4-r32.apk`
  (`sha256 fa0cae37...20a5`).  `linux-gts7xlwifi` r34 was built from
  the pass-1 rootfs export (`sha256 3a9c18a3...8718`).
- Pass 1 (`pmbootstrap install --no-image --sector-size 4096`) installed
  device r12 with no updater package.  After writing the fixed fstab and
  running `mkinitfs`, `/boot/boot.img` had SHA-256
  `7b8fabaafe...d52` and cmdline UUIDs matching the fstab.  The generated
  Samsung BOOT shim (`e6be08cd...c1a9`) carried the same UUIDs;
  `--update-package` bumped `linux-gts7xlwifi` 33 → 34 while pinning
  `_kernelrel=32`.
- Pass 2 (`pmbootstrap install --no-image --sector-size 4096 --add linux-gts7xlwifi`)
  built a fresh rootfs containing `device-samsung-gts7xlwifi` r12 and
  `linux-gts7xlwifi` r34.  Its `/boot/boot.img` was byte-identical to
  pass 1 (`7b8fabaafe...d52`), the packaged updater's embedded BOOT shim
  was byte-identical to the pass-1 BOOT (`e6be08cd...c1a9`), and both
  cmdlines carried the fixed UUIDs.  The rootfs had 21 APK keys, 10
  cached APKINDEX files, `WRITE_BOOT=no`, and both kernel packages.
- The 4096-byte-sector GPT rootfs image built by
  `scripts/build-t970-rootfs-image.sh` is saved at
  `~/work/galaxy-tab-s7plus-nura-wifi-rootfs/samsung-gts7xlwifi-rootfs-r12.img`
  (7,364,149,248 bytes, SHA-256
  `d488b5cb...0871`); `e2fsck` reported `pmOS_boot 431/122880 files,
  40291/122880 blocks` and `pmOS_root 101734/835584 files,
  896671/1670912 blocks`; GPT check passed with p1 at LBA 2048 and p2 at
  124928.  The matching clean APKs and BOOT shim are in
  `~/work/gts7xl-pack-clean-artifacts/` with `SHA256SUMS`; logs are
  `/tmp/opencode/gts7xl-pack-clean-*.log`.

Earlier evidence also showed: deterministic HexagonFS archive across two
extractions (`sha512 cb0d0ca2...c277`); a fresh clone of the main port
plus its pinned submodule rebuilt the Wi-Fi BOOT shim to
`b5274f42...a430`; the UUID patcher changed only the header cmdline
fields (image ID and kernel/ramdisk/DTB/footer unchanged); and the live
APK dry-run above left BOOT unchanged.

The real APK BOOT write was then tested on the live normal-boot tablet
with explicit owner approval.  A temporary r34 updater was built from
the tablet's exact live `/boot` export (blue diagnostic shim plus a
test-only `loglevel=7` cmdline) and installed; its install-time trigger
still respected `WRITE_BOOT=no`.  After setting `WRITE_BOOT=yes`, the
writer logged the patched cmdline, wrote `/dev/sda22`, and verified
readback:

- before BOOT SHA-256:
  `4a89aa00c51855d93862918b2dd98e66abd8a689158656f9792c18c7592f805b`
- after BOOT SHA-256:
  `d410e408167e8eb82f19f1ba6b50a6cdb4459fae14c42b25bcf7fd8389c9e258`
  (matches the packaged image)
- saved backup SHA-256:
  `4a89aa00c51855d93862918b2dd98e66abd8a689158656f9792c18c7592f805b`
- RECOVERY before and after:
  `62e24115f3b8bec33f2ef8cebf77c51609b89fff63cfe2370a39dec62849ff42`

`WRITE_BOOT` was restored to `no`.  After a normal reboot, SSH confirmed
a new boot ID, `androidboot.boot_recovery=0`, ext4 root,
`graphical.target` active, the new cmdline (`loglevel=7` and fixed
UUIDs), installed `linux-gts7xlwifi` r34, and BOOT still `d410...`.
Evidence: `/tmp/opencode/gts7xl-boot-write*.log` and
`/tmp/opencode/gts7xl-boot-write-test/`.

## Local development

The existing rootless development loop remains available and does not
require the release packaging path:

- `scripts/nura-wifi-userns.cfg` + `scripts/pmb-userns.sh` build
  packages and `install --no-image` in unprivileged user namespaces.
- `scripts/build-t970-boot.py` builds BOOT/RECOVERY shims offline;
  `--tools` now defaults to `tools/gts7xl-port/tools`.
- `scripts/build-t970-rootfs-image.sh` creates the 4096-byte-sector
  disk image without loop devices; `ROOTFS-PLAN.md` has current r9
  artifact details and kexec/SSH test workflow.
- The shared kernel and `linux-gts7xlwifi` remain separate packages so
  kernel work can be rebuilt and kexec-tested without reflashing; the
  updater is only installed into the rootfs when packaging a release
  or testing the APK path.

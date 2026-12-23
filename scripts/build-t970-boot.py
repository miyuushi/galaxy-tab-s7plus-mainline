#!/usr/bin/env python3
"""Build a T970 BOOT (and optionally RECOVERY) boot-shim image from a Nura export.

The T970 bootloader needs the stock Samsung boot header/DTB and accepts the
mainline kernel only through the gts7xl boot shim. This is the Wi-Fi/T970
counterpart of the 5G port's tools/build-recovery-shim.sh, using the same
offline boot-image tools and the stock T970 boot/recovery images.

Inputs:
  --export DIR       pmbootstrap export with boot.img, vmlinuz and
                     dtbs/sm8250-samsung-gts7xlwifi.dtb
  --stock-dir DIR    directory with boot.img and recovery.img (default:
                     ~/work/galaxy-tab-s7plus-recovery-test/inputs/stock)
  --cmdline-from IMG Use the cmdline of an existing boot/recovery-shim image
                     instead of the export boot.img (needed for kernel updates
                     on an existing root filesystem; preserves root/boot UUIDs)
  --drop-param WORD  remove an exact cmdline word after --cmdline-from
  --append-cmdline ARGS
                     append cmdline args (exact duplicates are skipped)
  --build-recovery   also build recovery-shim.img from the stock recovery.img
  --update-package DIR
                     copy boot-shim.img to a Nura linux-gts7xlwifi package dir
                     and update pkgver/pkgrel/sha512sums there
  --out-dir DIR      directory for outputs (default:
                     ~/work/galaxy-tab-s7plus-recovery-test/boot-image)

Nothing here talks to the tablet. No BOOT/RECOVERY/USERDATA partition is written.
"""
import argparse
import hashlib
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

HOME = Path.home()
HERE = Path(__file__).resolve().parent.parent
DEFAULT_TOOLS = HERE / "tools" / "gts7xl-port" / "tools"
DEFAULT_STOCK = Path(os.environ.get(
    "GTS7XL_STOCK", HOME / "work" / "galaxy-tab-s7plus-recovery-test" / "inputs" / "stock"))
DEFAULT_LIBFDT = HERE / "tools" / "libfdt"
DEFAULT_OUT = HOME / "work" / "galaxy-tab-s7plus-recovery-test" / "boot-image"


def fail(msg):
    sys.exit(f"build-t970-boot: {msg}")


def run(cmd, log):
    cmd = [str(c) for c in cmd]
    log.write("+ " + " ".join(cmd) + "\n")
    log.flush()
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.stdout:
        log.write(res.stdout)
        log.flush()
    if res.stderr:
        log.write(res.stderr)
        log.flush()
    if res.returncode:
        sys.stderr.write(res.stdout)
        sys.stderr.write(res.stderr)
        fail(f"command failed ({res.returncode}): {' '.join(cmd)}")
    return res


def find_dtb(export_dir, override):
    if override:
        path = Path(override)
        if not path.is_file():
            fail(f"DTB not found: {path}")
        return path
    for rel in (
        "dtbs/sm8250-samsung-gts7xlwifi.dtb",
        "dtbs/qcom/sm8250-samsung-gts7xlwifi.dtb",
        "sm8250-samsung-gts7xlwifi.dtb",
    ):
        path = export_dir / rel
        if path.is_file():
            return path
    fail(f"sm8250-samsung-gts7xlwifi.dtb not found under {export_dir}")


def find_libfdt(args):
    if args.libfdt:
        path = Path(args.libfdt)
        if (path / "fdt.c").is_file():
            return path
        fail(f"libfdt sources not found at {path}")
    env = os.environ.get("GTS7XLWIFI_LIBFDT")
    candidates = []
    if env:
        candidates.append(Path(env))
    candidates += [
        DEFAULT_LIBFDT,
        HERE / "linux" / "scripts" / "dtc" / "libfdt",
        Path("/tmp/opencode/tab-s7plus/nura-kernel/linux-7.3.4/scripts/dtc/libfdt"),
        Path("/tmp/opencode/tab-s7plus/linux-7.4/scripts/dtc/libfdt"),
    ]
    for path in candidates:
        if (path / "fdt.c").is_file():
            return path
    fail("libfdt sources not found; pass --libfdt or set GTS7XLWIFI_LIBFDT")


def find_kernel_release(export_dir, vmlinuz, override):
    candidates = []
    if override:
        candidates.append(Path(override))
    candidates.append(export_dir / "kernel.release")
    rootfs = Path(os.path.realpath(vmlinuz)).parent.parent
    candidates.append(rootfs / "usr" / "share" / "kernel" / "samsung-gts7xl" / "kernel.release")
    for path in candidates:
        if path.is_file():
            rel = path.read_text().strip()
            if rel:
                return rel
    fail("kernel release not found; pass --kernel-release-file")


def parse_release(release):
    m = re.match(r"^(.+)-r([0-9]+)$", release)
    if not m:
        fail(f"unexpected kernel release {release!r} (expected <pkgver>-r<pkgrel>)")
    return m.group(1), m.group(2)


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha512_file(path):
    h = hashlib.sha512()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def update_package(pkg_dir, image, release):
    pkg_dir = Path(pkg_dir)
    apkbuild = pkg_dir / "APKBUILD"
    if not apkbuild.is_file():
        fail(f"package APKBUILD not found: {apkbuild}")
    pkgver, kernelrel = parse_release(release)
    digest = sha512_file(image)
    s = apkbuild.read_text()

    def value(name):
        m = re.search(rf"^{re.escape(name)}=([0-9]+)$", s, flags=re.M)
        return int(m.group(1)) if m else None

    old_pkgrel = value("pkgrel")
    old_kernelrel = value("_kernelrel")
    old_sha = re.search(r'^([0-9a-f]{128})  boot-shim\.img$', s, flags=re.M)
    old_digest = old_sha.group(1) if old_sha else None
    changed = (old_digest != digest or old_kernelrel != int(kernelrel))
    # A BOOT-only image refresh gets its own package release; kernel updates
    # also update _kernelrel (which pins the matching shared kernel package).
    if old_pkgrel is None:
        fail(f"cannot find pkgrel in {apkbuild}")
    new_pkgrel = old_pkgrel + 1 if changed else old_pkgrel

    shutil.copy2(image, pkg_dir / "boot-shim.img")
    s = re.sub(r"^pkgver=.*$", f"pkgver={pkgver}", s, count=1, flags=re.M)
    s = re.sub(r"^pkgrel=.*$", f"pkgrel={new_pkgrel}", s, count=1, flags=re.M)
    if old_kernelrel is None:
        s = re.sub(r"^(pkgrel=.*)$", rf"\1\n_kernelrel={kernelrel}", s, count=1, flags=re.M)
    else:
        s = re.sub(r"^_kernelrel=.*$", f"_kernelrel={kernelrel}", s, count=1, flags=re.M)
    s = re.sub(
        r'sha512sums=".*?"\s*$',
        'sha512sums="\n' + f"{digest}  boot-shim.img\n" + '"\n',
        s,
        count=1,
        flags=re.S,
    )
    apkbuild.write_text(s)
    print(f"updated {apkbuild}: pkgver={pkgver} pkgrel={new_pkgrel} "
          f"_kernelrel={kernelrel}, sha512={digest}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--export", required=True, help="pmbootstrap export directory")
    ap.add_argument("--stock-dir", default=str(DEFAULT_STOCK))
    ap.add_argument("--tools", default=str(DEFAULT_TOOLS))
    ap.add_argument("--libfdt", help="libfdt source directory (default: tools/libfdt)")
    ap.add_argument("--kernel", help="override kernel path (default: EXPORT/vmlinuz)")
    ap.add_argument("--dtb", help="override DTB path")
    ap.add_argument("--cmdline-from", help="use cmdline from this existing boot image")
    ap.add_argument("--drop-param", action="append", default=[],
                    help="remove this exact cmdline word (requires --cmdline-from)")
    ap.add_argument("--append-cmdline", action="append", default=[],
                    help="append these cmdline args")
    ap.add_argument("--build-recovery", action="store_true")
    ap.add_argument("--kernel-release-file", help="override kernel release file")
    ap.add_argument("--update-package", help="Nura linux-gts7xlwifi package directory to update")
    ap.add_argument("--out-dir", default=str(DEFAULT_OUT))
    args = ap.parse_args(argv)

    export_dir = Path(args.export)
    stock_dir = Path(args.stock_dir)
    tools = Path(args.tools)
    out_dir = Path(args.out_dir)
    vmlinuz = Path(args.kernel) if args.kernel else export_dir / "vmlinuz"
    boot_img = export_dir / "boot.img"
    stock_boot = stock_dir / "boot.img"
    stock_recovery = stock_dir / "recovery.img"
    for path, label in (
        (vmlinuz, "kernel"),
        (boot_img, "export boot.img"),
        (stock_boot, "stock boot.img"),
    ):
        if not path.is_file():
            fail(f"{label} not found: {path}")
    dtb = find_dtb(export_dir, args.dtb)
    libfdt = find_libfdt(args)
    for name in ("mkshim.py", "xz_ramdisk.py", "sign_boot.py", "mkboot.py", "mkrecovery.py"):
        if not (tools / name).is_file():
            fail(f"missing boot tool: {tools / name}")
    if args.build_recovery and not stock_recovery.is_file():
        fail(f"stock recovery.img not found: {stock_recovery}")
    if args.drop_param and not args.cmdline_from:
        fail("--drop-param requires --cmdline-from")

    sys.path.insert(0, str(tools))
    import sign_boot  # type: ignore

    cmdline_base = sign_boot.get_cmdline(
        Path(args.cmdline_from).read_bytes() if args.cmdline_from else boot_img.read_bytes()
    )
    words = cmdline_base.split()
    for word in args.drop_param:
        if word not in words:
            fail(f"cmdline word not present: {word}")
        words = [w for w in words if w != word]
    present = set(words)
    for extra in args.append_cmdline:
        for word in extra.split():
            if word not in present:
                words.append(word)
                present.add(word)
    cmdline = " ".join(words)

    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "cmdline.txt").write_text(cmdline + "\n")
    log = open(out_dir / "build.log", "w")
    try:
        shim = out_dir / "shim-Image"
        boot_xz = out_dir / "boot-xz.img"
        boot_signed = out_dir / "boot-signed.img"
        boot_shim = out_dir / "boot-shim.img"
        run([
            sys.executable, tools / "mkshim.py", "--kernel", vmlinuz, "--dtb", dtb,
            "--libfdt", libfdt, "-o", shim,
        ], log)
        run([sys.executable, tools / "xz_ramdisk.py", boot_img, boot_xz], log)
        run([
            sys.executable, tools / "sign_boot.py", "--stock", stock_boot,
            "--replace-cmdline", cmdline, boot_xz, boot_signed,
        ], log)
        run([
            sys.executable, tools / "mkboot.py", "--stock-boot", stock_boot,
            "--kernel", shim, "--relocate-vbmeta", boot_signed, boot_shim,
        ], log)
        outputs = [shim, boot_shim]
        if args.build_recovery:
            recovery_shim = out_dir / "recovery-shim.img"
            run([
                sys.executable, tools / "mkrecovery.py", "--stock-recovery", stock_recovery,
                "--stock-dt", "--kernel", shim, "--stock-footer", boot_signed, recovery_shim,
            ], log)
            outputs.append(recovery_shim)
        (out_dir / "boot-shim.img.sha256").write_text(
            f"{sha256_file(boot_shim)}  boot-shim.img\n"
        )
        sums = []
        for path in outputs:
            sums.append(f"{sha256_file(path)}  {path.name}")
        for extra in (vmlinuz, dtb, boot_img):
            sums.append(f"{sha256_file(extra)}  {extra.name}")
        (out_dir / "SHA256SUMS").write_text("\n".join(sums) + "\n")
    finally:
        log.close()

    print(f"cmdline: {cmdline}")
    print(f"OK {out_dir / 'boot-shim.img'} sha256 {sha256_file(boot_shim)}")
    if args.build_recovery:
        print(f"OK {out_dir / 'recovery-shim.img'} sha256 {sha256_file(out_dir / 'recovery-shim.img')}")
    if args.update_package:
        release = find_kernel_release(export_dir, vmlinuz, args.kernel_release_file)
        update_package(args.update_package, boot_shim, release)
    print(f"logs and outputs: {out_dir}")


if __name__ == "__main__":
    main()

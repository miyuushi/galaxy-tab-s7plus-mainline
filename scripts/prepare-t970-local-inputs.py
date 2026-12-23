#!/usr/bin/env python3
"""Populate the local-only inputs of the SM-T970 Nura packages.

The proprietary T970 firmware, sensor registry and HexagonFS tree are not
tracked in pmaports.  This script extracts them from firmware the owner
supplies, using the pinned 5G port tools in tools/gts7xl-port.  It writes:

  firmware-samsung-gts7xlwifi-{gpu,adsp,slpi,venus}/  extracted firmware
  hexagonfs-samsung-gts7xlwifi/hexagonfs.tar.gz       DSP files + registry

The output stays local and is ignored by Git.  Stock images and the
per-device registry backup never leave the machine.

usage:
  scripts/prepare-t970-local-inputs.py \\
    --aports ~/work/galaxy-tab-s7plus-nura \\
    --bl BL_*.tar.md5 --ap AP_*.tar.md5 \\
    --persist-registry device-persist-sensors-registry.tar

  # If vendor.img was already extracted, pass it instead of --ap:
  scripts/prepare-t970-local-inputs.py --aports DIR --bl BL.tar.md5 \\
    --vendor vendor.img --persist-registry registry.tar

Run `pmbootstrap checksum <package>` for the five packages afterwards when
the supplied firmware differs from the hashes already in APKBUILD.
"""
import argparse
import gzip
import io
import os
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
TOOLS = HERE / "tools" / "gts7xl-port" / "tools"


def fail(msg):
    sys.exit(f"prepare-t970-local-inputs: {msg}")


def run(cmd, cwd=None):
    print("+", " ".join(str(x) for x in cmd), flush=True)
    start = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if start.stdout:
        print(start.stdout, end="")
    if start.stderr:
        print(start.stderr, end="", file=sys.stderr)
    if start.returncode:
        fail(f"command failed ({start.returncode}): {' '.join(str(x) for x in cmd)}")


def require_tools():
    for name in ("extract-gpu-zap.py", "extract-dsp.py", "extract-venus.py",
                 "extract-qca6390-vendor.sh", "build-hexagonfs.sh"):
        if not (TOOLS / name).is_file():
            fail(f"missing {TOOLS / name}; run git submodule update --init --recursive")


def normalise_persist(src: Path, dst: Path):
    """Make a persist tar with persist/sensors/registry/... members."""
    with tarfile.open(src) as tf:
        names = tf.getnames()
        has_full = any(n.lstrip("./") == "persist/sensors/registry" or
                       n.lstrip("./").startswith("persist/sensors/registry/")
                       for n in names)
        if has_full:
            shutil.copyfile(src, dst)
            return

        # Accept either a tar of /registry (./registry/registry/*, ./registry/sns_reg_version)
        # or an extracted persist directory whose sessions/registry layout is flattened.
        sources = []
        for member in tf.getmembers():
            if not member.isfile():
                continue
            name = member.name.lstrip("./")
            for marker in ("registry/", "sensors/registry/"):
                if name.startswith(marker):
                    rel = name[len(marker):]
                    if rel:
                        sources.append((member, "persist/sensors/registry/" + rel))
                    break
        if not sources:
            fail(f"{src} has no registry files (expected persist/sensors/registry/... "
                 "or registry/...)")

        # Preserve file metadata (notably sns_reg_version mtimes used by the DSP).
        with tarfile.open(dst, "w") as out:
            for member, target in sorted(sources, key=lambda x: x[1]):
                data = tf.extractfile(member).read()
                info = tarfile.TarInfo(target)
                info.size = len(data)
                info.mode = member.mode & 0o777
                info.mtime = member.mtime
                info.uid = member.uid
                info.gid = member.gid
                out.addfile(info, io.BytesIO(data))


def copy_file(src: Path, dst: Path):
    if not src.is_file():
        fail(f"missing extracted file: {src}")
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)


def write_hexagonfs_tar(tree: Path, dest: Path):
    dest.parent.mkdir(parents=True, exist_ok=True)
    tree.chmod(0o755)
    # config.stock is extraction context, not served by hexagonrpcd and not
    # needed by the package build.  Keep the archive deterministic (sorted
    # entries, fixed metadata for directories and gzip header) while retaining
    # source file mtimes, which the DSP registry requires.
    roots = [Path(rel) for rel in ("dsp", "socinfo", "sensors/sns_reg.conf",
                                   "sensors/sns_reg_version", "sensors/registry")]
    entries = []
    for rel in roots:
        src = tree / rel
        if not src.exists():
            fail(f"missing HexagonFS input: {src}")
        if src.is_dir():
            entries.append((Path(rel), src))
            for dirpath, dirnames, filenames in os.walk(src):
                dirnames.sort()
                for d in dirnames:
                    entries.append((Path(rel) / (Path(dirpath) / d).relative_to(src), Path(dirpath) / d))
                for name in sorted(filenames):
                    p = Path(dirpath) / name
                    entries.append((Path(rel) / p.relative_to(src), p))
        else:
            entries.append((Path(rel), src))
    entries.sort(key=lambda item: item[0].as_posix())

    def info_for(name: Path, path: Path) -> tarfile.TarInfo:
        st = path.lstat()
        is_dir = stat.S_ISDIR(st.st_mode)
        link = os.readlink(path) if stat.S_ISLNK(st.st_mode) else ""
        info = tarfile.TarInfo("hexagonfs/" + name.as_posix() + ("/" if is_dir else ""))
        info.mode = stat.S_IMODE(st.st_mode)
        info.uid = info.gid = 0
        info.uname = info.gname = ""
        info.mtime = 0 if is_dir or name.parts[0] == "socinfo" else int(st.st_mtime)
        if is_dir:
            info.type = tarfile.DIRTYPE
            info.size = 0
        elif stat.S_ISLNK(st.st_mode):
            info.type = tarfile.SYMTYPE
            info.linkname = link
            info.size = 0
        elif stat.S_ISREG(st.st_mode):
            info.type = tarfile.REGTYPE
            info.size = st.st_size
        else:
            fail(f"unsupported HexagonFS entry: {path}")
        return info

    with open(dest, "wb") as raw:
        with gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as gz:
            with tarfile.open(fileobj=gz, mode="w") as tf:
                # Include the tree root and intermediate directories.
                root = tarfile.TarInfo("hexagonfs/")
                root.mode = 0o755
                root.uid = root.gid = 0
                root.mtime = 0
                root.type = tarfile.DIRTYPE
                root.size = 0
                tf.addfile(root)
                for name, path in entries:
                    if path.is_dir():
                        tf.addfile(info_for(name, path))
                    else:
                        with open(path, "rb") as f:
                            tf.addfile(info_for(name, path), f)
    print(f"wrote {dest}")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--aports", required=True, help="Nura pmaports checkout")
    ap.add_argument("--bl", required=True, help="SM-T970 stock BL_*.tar.md5")
    vendor_group = ap.add_mutually_exclusive_group(required=True)
    vendor_group.add_argument("--ap", help="SM-T970 stock AP_*.tar.md5 (for vendor.img)")
    vendor_group.add_argument("--vendor", help="already extracted stock vendor.img")
    ap.add_argument("--persist-registry", required=True,
                    help="tar with this tablet's /mnt/vendor/persist sensor registry")
    ap.add_argument("--keep", help="keep working tree at this directory")
    args = ap.parse_args()

    require_tools()
    aports = Path(args.aports).resolve()
    bl = Path(args.bl).resolve()
    persist = Path(args.persist_registry).resolve()
    if not bl.is_file():
        fail(f"missing BL archive: {bl}")
    if not persist.is_file():
        fail(f"missing persist registry tar: {persist}")

    pkgs = aports / "device" / "testing"
    names = ("firmware-samsung-gts7xlwifi-gpu",
             "firmware-samsung-gts7xlwifi-adsp",
             "firmware-samsung-gts7xlwifi-slpi",
             "firmware-samsung-gts7xlwifi-venus",
             "hexagonfs-samsung-gts7xlwifi")
    for name in names:
        if not (pkgs / name / "APKBUILD").is_file():
            fail(f"missing package {pkgs / name} (is --aports the gts7xlwifi branch?)")

    work = Path(tempfile.mkdtemp(prefix="t970-local-inputs-")) if not args.keep else Path(args.keep)
    if args.keep:
        work.mkdir(parents=True, exist_ok=True)
    print(f"working directory: {work}")

    try:
        extract = work / "extract"
        extract.mkdir()
        vendor = Path(args.vendor).resolve() if args.vendor else None
        if vendor:
            if not vendor.is_file():
                fail(f"missing vendor.img: {vendor}")
        else:
            if not Path(args.ap).is_file():
                fail(f"missing AP archive: {args.ap}")
            # The 5G extractor also extracts QCA6390 files; only vendor.img is needed here.
            vendor_work = extract / "vendor"
            vendor_work.mkdir()
            run(["bash", str(TOOLS / "extract-qca6390-vendor.sh"),
                 str(Path(args.ap).resolve()), str(extract / "qca"), str(vendor_work)])
            vendor = vendor_work / "vendor.img"
            if not vendor.is_file():
                fail(f"vendor.img was not extracted under {vendor_work}")

        # Firmware for the SM-T970's own DSP/GPU/VPU blocks.
        run([sys.executable, str(TOOLS / "extract-gpu-zap.py"), str(bl), str(extract / "gpu")])
        copy_file(extract / "gpu" / "a650_zap.mbn",
                  pkgs / "firmware-samsung-gts7xlwifi-gpu" / "a650_zap.mbn")

        run([sys.executable, str(TOOLS / "extract-dsp.py"), "adsp", str(bl), str(extract / "adsp")])
        for f in ("adsp.mbn", "adspr.jsn", "adspua.jsn"):
            copy_file(extract / "adsp" / f, pkgs / "firmware-samsung-gts7xlwifi-adsp" / f)

        run([sys.executable, str(TOOLS / "extract-dsp.py"), "slpi", str(bl), str(extract / "slpi")])
        for f in ("slpi.mbn", "slpir.jsn", "slpius.jsn"):
            copy_file(extract / "slpi" / f, pkgs / "firmware-samsung-gts7xlwifi-slpi" / f)

        run([sys.executable, str(TOOLS / "extract-venus.py"), str(bl), str(extract / "venus")])
        copy_file(extract / "venus" / "venus.mbn",
                  pkgs / "firmware-samsung-gts7xlwifi-venus" / "venus.mbn")

        persist_norm = extract / "persist-normalised.tar"
        normalise_persist(persist, persist_norm)
        tree = extract / "hexagonfs"
        run(["bash", str(TOOLS / "build-hexagonfs.sh"),
             str(bl), str(vendor), str(persist_norm), str(tree)])
        if not (tree / "dsp/sdsp/fastrpc_shell_2").is_file():
            fail("HexagonFS extraction did not produce dsp/sdsp/fastrpc_shell_2")
        if not (tree / "sensors/sns_reg.conf").is_file():
            fail("HexagonFS extraction did not produce sensors/sns_reg.conf")
        if not (tree / "sensors/sns_reg_version").is_file():
            fail("HexagonFS extraction did not produce sensors/sns_reg_version")
        write_hexagonfs_tar(tree, pkgs / "hexagonfs-samsung-gts7xlwifi" / "hexagonfs.tar.gz")
        print("Local package inputs are ready. Run `pmbootstrap checksum` for the five packages.")
    finally:
        if not args.keep:
            shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    main()

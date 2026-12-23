#!/bin/sh
# Build a 4096-byte-sector GPT rootfs disk image for the SM-T970 from a
# pmbootstrap rootfs chroot, without loop devices or mounting.
#
# Layout (matches the SM-T970 USERDATA image contract):
#   LBA 0        protective MBR (inside 4096-byte sector)
#   LBA 1        GPT header (at byte offset 4096)
#   LBA 2048     p1 pmOS_boot, ext2, 480 MiB, block size 4096
#   LBA 124928   p2 pmOS_root, ext4, sized from used space, block size 4096
#
# Run as root inside the user namespace that owns the rootfs files, e.g.:
#   unshare --user --map-users=0:1000:1 --map-users=1:100000:65536 \
#     --map-groups=0:1000:1 --map-groups=1:100000:65536 \
#     sh scripts/build-t970-rootfs-image.sh --rootfs DIR --out IMG
set -eu

boot_uuid=170495c7-c514-49d9-898f-8ade45fd060a
root_uuid=94f79a6d-c7d1-4039-90b3-6151b698fd78
rootfs=
out=

usage() {
	echo "usage: $0 --rootfs DIR --out IMG [--boot-uuid UUID] [--root-uuid UUID]" >&2
	exit 1
}

while [ $# -gt 0 ]; do
	case "$1" in
		--rootfs) [ $# -ge 2 ] || usage; rootfs=$2; shift 2 ;;
		--out) [ $# -ge 2 ] || usage; out=$2; shift 2 ;;
		--boot-uuid) [ $# -ge 2 ] || usage; boot_uuid=$2; shift 2 ;;
		--root-uuid) [ $# -ge 2 ] || usage; root_uuid=$2; shift 2 ;;
		-h|--help) usage ;;
		*) echo "unknown argument: $1" >&2; usage ;;
	esac
done
[ -n "$rootfs" ] && [ -n "$out" ] || usage
[ -d "$rootfs" ] || { echo "missing rootfs: $rootfs" >&2; exit 1; }
[ -d "$rootfs/boot" ] || { echo "missing rootfs /boot: $rootfs/boot" >&2; exit 1; }

# The rootfs fstab must have the UUIDs baked into the boot image cmdline.
grep -q "^UUID=$root_uuid / ext4 " "$rootfs/etc/fstab" || {
	echo "rootfs /etc/fstab does not contain root UUID $root_uuid" >&2
	exit 1
}
grep -q "^UUID=$boot_uuid /boot ext2 " "$rootfs/etc/fstab" || {
	echo "rootfs /etc/fstab does not contain boot UUID $boot_uuid" >&2
	exit 1
}

outdir=$(dirname "$out")
mkdir -p "$outdir"
out=$(cd "$outdir" && pwd)/$(basename "$out")
work=$(mktemp -d "$outdir/.rootfs-image.XXXXXX")
trap 'rm -rf "$work"' EXIT INT TERM

# Size p2 with the 5G reference formula: 1.3x used space + 2048 MiB.
used=$(du -sx -B1 "$rootfs" | cut -f1)
root_mib=$((used / 1048576 * 13 / 10 + 2048))
boot_mib=480
total_mib=$((8 + boot_mib + root_mib + 8))
pp1=$((2048 + boot_mib * 256))

echo "rootfs used: $((used / 1048576)) MiB; root partition: ${root_mib} MiB; image: ${total_mib} MiB"

mkdir -p "$work/boot"
cp -a "$rootfs/boot/." "$work/boot/"

echo "==> mkfs p1 (ext2, ${boot_mib} MiB, $boot_uuid)"
/sbin/mke2fs -q -F -t ext2 -b 4096 -U "$boot_uuid" -L pmOS_boot \
	-d "$work/boot" "$work/p1" "${boot_mib}M"
echo "==> mkfs p2 (ext4, ${root_mib} MiB, $root_uuid)"
/sbin/mke2fs -q -F -t ext4 -b 4096 -i 8192 -U "$root_uuid" -L pmOS_root \
	-d "$rootfs" "$work/p2" "${root_mib}M"

echo "==> fsck"
/usr/bin/e2fsck -fn "$work/p1" > "$work/e2fsck-p1.log"
/usr/bin/e2fsck -fn "$work/p2" > "$work/e2fsck-p2.log"
cat "$work/e2fsck-p1.log" "$work/e2fsck-p2.log"

img_tmp="$work/image.img"
truncate -s $((total_mib * 1048576)) "$img_tmp"
/usr/bin/sfdisk --sector-size 4096 -q "$img_tmp" <<EOF
label: gpt
start=2048, size=$((boot_mib * 256)), name=primary
start=$pp1, size=$((root_mib * 256)), name=primary
EOF

echo "==> writing partitions"
dd if="$work/p1" of="$img_tmp" bs=4096 seek=2048 conv=notrunc,sparse status=none
dd if="$work/p2" of="$img_tmp" bs=4096 seek="$pp1" conv=notrunc,sparse status=none

# Verify the GPT is addressable at the 4096-byte-sector locations and the
# partition sizes match.
sfdisk --sector-size 4096 -d "$img_tmp" > "$work/sfdisk.log"
cat "$work/sfdisk.log"
python3 - "$img_tmp" "$boot_mib" "$root_mib" <<'PY'
import struct, sys
path, boot_mib, root_mib = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
with open(path, 'rb') as f:
    f.seek(4096)
    hdr = f.read(92)
    assert hdr[:8] == b'EFI PART', hdr[:8]
    header_size, crc, reserved, current_lba, backup_lba, first_usable, last_usable = struct.unpack_from('<IIIQQQQ', hdr, 12)
    entries_lba, num_entries, entry_size, entries_crc = struct.unpack_from('<QIII', hdr, 72)
    assert first_usable < 2048
    assert num_entries == 128 and entry_size == 128
    f.seek(entries_lba * 4096)
    entries = f.read(2 * 128)
    p1_first, p1_last = struct.unpack_from('<QQ', entries, 32)
    p2_first, p2_last = struct.unpack_from('<QQ', entries, 128 + 32)
    assert p1_first == 2048 and p1_last == 2048 + boot_mib * 256 - 1, (p1_first, p1_last)
    assert p2_first == 2048 + boot_mib * 256 and p2_last == p2_first + root_mib * 256 - 1, (p2_first, p2_last)
print('GPT OK: header at byte 4096, p1 LBA 2048..%d, p2 LBA %d..%d' % (p1_last, p2_first, p2_last))
PY

mv "$img_tmp" "$out"
chmod 600 "$out"
sha256sum "$out" > "$out.sha256"
cp "$work/sfdisk.log" "$out.sfdisk.txt"
echo "==> image: $out"
ls -lh "$out"
echo "==> sha256: $(cat "$out.sha256")"

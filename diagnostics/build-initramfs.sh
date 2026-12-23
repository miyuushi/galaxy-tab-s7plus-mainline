#!/bin/sh
set -eu

if [ "$#" -ne 2 ]; then
	echo "Usage: sh $0 LINUX_SOURCE OUTPUT.cpio.gz" >&2
	exit 2
fi

src=$(CDPATH= cd "$1" && pwd)
script_dir=$(CDPATH= cd "$(dirname "$0")" && pwd)
out_dir=$(CDPATH= cd "$(dirname "$2")" && pwd)
archive="$out_dir/$(basename "$2")"
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT

"${HOSTCC:-cc}" -O2 "$src/scripts/gen_init_cpio.c" -o "$tmp/gen_init_cpio"
"${CLANG:-clang}" --target=aarch64-linux-gnu -fuse-ld=lld -nostdlib -static \
	-Wl,-e,_start "$script_dir/init.S" -o "$tmp/init"

(
	cd "$tmp"
	cat > entries <<'EOF'
dir /dev 0755 0 0
nod /dev/console 0600 0 0 c 5 1
nod /dev/kmsg 0600 0 0 c 1 11
file /init init 0755 0 0
EOF
	./gen_init_cpio -t 0 entries > initramfs.cpio
	gzip -n -c initramfs.cpio > initramfs.cpio.gz
)
mv -- "$tmp/initramfs.cpio.gz" "$archive"

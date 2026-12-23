#!/bin/sh
# Run pmbootstrap in an unprivileged user namespace with populated chroot mounts.
set -eu
cfg="$1"; shift
work=$(sed -n 's/^[[:space:]]*work[[:space:]]*=[[:space:]]*//p' "$cfg" | tail -n 1)
[ -n "$work" ] || { echo "pmb-userns: no work = line in $cfg" >&2; exit 1; }
channel=edge

mount_setup_chroot() {
	ch="$work/$1"
	arch="$2"
	mkdir -p "$ch/dev" "$ch/proc" "$ch/sys"
	if ! mountpoint -q "$ch/dev"; then
		mount -t tmpfs -o size=32M,mode=755 tmpfs "$ch/dev"
		mkdir -p "$ch/dev/pts" "$ch/dev/shm"
		for n in null zero full random urandom tty ptmx; do
			: > "$ch/dev/$n"
			chmod 666 "$ch/dev/$n"
			mount --bind "/dev/$n" "$ch/dev/$n"
		done
		mount -t devpts -o ptmxmode=0666 devpts "$ch/dev/pts"
		mount -t tmpfs -o size=64M,nodev,nosuid,noexec tmpfs "$ch/dev/shm"
		ln -sf /proc/self/fd/0 "$ch/dev/stdin"
		ln -sf /proc/self/fd/1 "$ch/dev/stdout"
		ln -sf /proc/self/fd/2 "$ch/dev/stderr"
		ln -sf /proc/self/fd "$ch/dev/fd"
	fi
	if ! mountpoint -q "$ch/proc"; then
		mount -t proc proc "$ch/proc"
	fi
	if ! mountpoint -q "$ch/sys"; then
		mount -t tmpfs -o size=1M,mode=755 tmpfs "$ch/sys"
		mkdir -p "$ch/sys/devices/system/cpu"
		cp /sys/devices/system/cpu/online "$ch/sys/devices/system/cpu/online" 2>/dev/null || true
		cp /sys/devices/system/cpu/possible "$ch/sys/devices/system/cpu/possible" 2>/dev/null || true
	fi
	# Mirror pmb.config.chroot_mount_bind so subsequent invocations keep mounts.
	bind_dir() {
		src="$1"; dst="$2"
		mkdir -p "$src" "$dst"
		if ! mountpoint -q "$dst"; then
			mount --bind "$src" "$dst"
		fi
	}
	bind_dir "$work/cache_apk_$arch" "$ch/var/cache/apk"
	bind_dir "$work/cache_appstream/$arch/$channel" "$ch/mnt/appstream-data"
	bind_dir "$work/cache_ccache_$arch" "$ch/mnt/pmbootstrap/ccache"
	bind_dir "$work/cache_distfiles" "$ch/var/cache/distfiles"
	bind_dir "$work/cache_git" "$ch/mnt/pmbootstrap/git"
	bind_dir "$work/cache_go" "$ch/mnt/pmbootstrap/go"
	bind_dir "$work/cache_rust" "$ch/mnt/pmbootstrap/rust"
	bind_dir "$work/config_abuild" "$ch/mnt/pmbootstrap/abuild-config"
	bind_dir "$work/config_apk_keys" "$ch/etc/apk/keys"
	bind_dir "$work/cache_sccache" "$ch/mnt/pmbootstrap/sccache"
	bind_dir "$work/images_netboot" "$ch/mnt/pmbootstrap/netboot"
	bind_dir "$work/packages" "$ch/mnt/pmbootstrap/packages"
}
mount_setup_chroot chroot_native x86_64
mount_setup_chroot chroot_buildroot_aarch64 aarch64
mount_setup_chroot chroot_rootfs_samsung-gts7xlwifi aarch64
exec pmbootstrap --as-root -c "$cfg" "$@"

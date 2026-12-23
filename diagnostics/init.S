/* SPDX-License-Identifier: GPL-2.0-only */

/* Freestanding AArch64 PID 1; never touches block devices or the network. */
.text
.global _start
_start:
	/* stdout is the console opened by the kernel for PID 1. */
	mov	x0, #1
	adr	x1, console_msg
	mov	x2, #(console_end - console_msg)
	mov	x8, #64			/* write */
	svc	#0

	/* Record independently in the kernel log, if /dev/kmsg is available. */
	mov	x0, #-100		/* AT_FDCWD */
	adr	x1, kmsg_path
	mov	x2, #1			/* O_WRONLY */
	mov	x3, #0
	mov	x8, #56			/* openat */
	svc	#0
	tbnz	x0, #63, wait
	mov	x19, x0
	adr	x1, kmsg_msg
	mov	x2, #(kmsg_end - kmsg_msg)
	mov	x8, #64			/* write */
	svc	#0
	mov	x0, x19
	mov	x8, #57			/* close */
	svc	#0

wait:
	adr	x0, delay
	mov	x1, #0
	mov	x8, #101		/* nanosleep */
	svc	#0
	b	wait

.section .rodata
console_msg:
	.ascii	"GTS7XLWIFI_INITRAMFS_OK\n"
console_end:
kmsg_msg:
	.ascii	"<6>GTS7XLWIFI_INITRAMFS_KMSG_OK\n"
kmsg_end:
kmsg_path:
	.asciz	"/dev/kmsg"
	.balign	8
delay:
	.quad	3600, 0

# SM-T970 stock BOOT and DTBO: T970XXS7DXH1

Source: `AP_T970XXS7DXH1_T970XXS7DXH1_MQB83892175_REV00_user_low_ship_MULTI_CERT_meta_OS13.tar.md5.zip`
(6,550,783,125 bytes), supplied locally. Only `boot.img.lz4` and
`dtbo.img.lz4` were extracted. Both passed `lz4 -t`; the hash values below
identify the local decompressed images, not a publisher verification.

| Image | Bytes | SHA-256 |
| --- | ---: | --- |
| `boot.img` | 71,303,168 | `d70010814d2ce454e9240d7caafda04c37a723617a488d3134bfa7bcecbfe8f9` |
| `dtbo.img` | 10,485,760 | `f0d83129d6336225aea9e021e20aac872f83129e5d50828bc04085dd32dc5627` |

`unpack_bootimg` reported boot header v2 and 4096-byte pages. The load
addresses are kernel `0x8000`, ramdisk `0x02000000`, tags `0x01e00000`,
and DTB `0x01f00000`. There is no embedded recovery DTBO. The boot header's
OS field says 11.0.0; it is not the installed One UI version, which
Samsung identifies as Android 13 for this build.

## What the reported indices select

The BOOT payload splits at offsets `0x0`, `0x81088`, `0x10210c`, and
`0x181c46` using each FDT header's `totalsize`. Index **0** is the
Kona v2.1 base, with `qcom,msm-id = <0x164 0x20001>` and
`qcom,board-id = <0 0>`. The next two are Kona v2 and v1; the fourth
is a metadata FDT, not another board base.

`mkdtboimg dump` reports six DT table entries. Entry 0 is version
metadata. Entries 1–5 have FDT board IDs **`<8 4>`, `<8 2>`, `<8 6>`,
`<8 3>`, `<8 5>`** respectively, with zero DT table `id` and `rev`
fields. Thus the tablet's reported DTBO index **3** is **r06 (`<8 6>`)**,
not the r04 entry that index 3 denotes in the LineageOS package.

Host `fdtoverlay` applied stock entry 3 to stock BOOT FDT 0. The merged
root still has `qcom,board-id = <0 0>` and `/memory/reg` is all zeroes.
This confirms the offline pair, not the contents after Samsung's runtime
fixups or that ABL will select a replacement mainline DTB.

## Reserved memory comparison

Comparing fixed intervals and `no-map` flags in the stock 0+3 merge with
the [LineageOS base0+r06 merge](LINEAGE-BOOT.md) gives 27 common records.
Compare by address, not by unit name: stock relocates some regions with
overlay `reg` updates without renaming the original nodes.

| Difference | Interval (end exclusive) | `no-map` |
| --- | --- | --- |
| Stock HDM | `[0x9fb00000, 0x9fb01000)` | Yes |
| Stock RKP | `[0xb0200000, 0xb0400000)` | No |
| Lineage-only explicit UEFI log reservation | `[0x80880000, 0x80894000)` | Yes |

Both reserve `[0x80b00000, 0x88400000)` and use the same 1 MiB ramoops
region at `0x9fa00000`, with four `0x40000` sizes. The existing mainline
carveout patch was validated against LineageOS and does not yet include
the two stock-only reservations. Review those before packaging a test
image. Dynamic reservations and the firmware-populated RAM ranges remain
unverified. Nothing was flashed.

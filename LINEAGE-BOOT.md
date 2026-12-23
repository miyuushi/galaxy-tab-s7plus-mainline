# SM-T970 LineageOS boot artifact inspection

Source: [official `gts7xlwifi` builds](https://download.lineageos.org/devices/gts7xlwifi/builds),
LineageOS 24.0 nightly **2026-12-17**. The official metadata SHA-256 values
matched the two files inspected. No device was connected or flashed.

| Asset | Bytes | SHA-256 |
| --- | ---: | --- |
| [`boot.img`](https://mirrorbits.lineageos.org/full/gts7xlwifi/20261217/boot.img) | 71,303,168 | `8fcdb5f138b0955d9f26e6a8702ae2d5616bcfe8b3849cd2ae50eb0a87e2477d` |
| [`dtbo.img`](https://mirrorbits.lineageos.org/full/gts7xlwifi/20261217/dtbo.img) | 10,485,760 | `25bfea391a092c78550b8fb3484e46d9275c7e6499751fc1a2ea254998bb78e4` |

## What the images contain

`unpack_bootimg --boot_img boot.img --out unpacked` reported Android boot
header v2, 4096-byte pages, a 57,903,128-byte kernel, a 1,728,009-byte
ramdisk and a 1,415,367-byte DTB payload. Load addresses are `0x00008000`
(kernel), `0x01000000` (ramdisk), `0x00000100` (tags), and `0x01f00000`
(DTB). There is no embedded recovery DTBO. These are observations, not a
recipe for rebuilding an image accepted by the bootloader.

The BOOT DTB payload is three contiguous FDTs, split by their big-endian
header `totalsize` (offset 4 within each FDT).

| Offset | Size | Kona SoC | `qcom,msm-id` (hex cells) |
| ---: | ---: | --- | --- |
| `0x0` | `0x73be8` | v2.1 | `164 20001` |
| `0x73be8` | `0x73be4` | v2 | `164 20000` |
| `0xe77cc` | `0x720fb` | v1 | `164 10000` |

All three bases advertise `qcom,kona` and `qcom,board-id = <0 0>`.
`mkdtboimg dump dtbo.img -b overlays` reported a separate Android DT table
v0 with six entries. Entry 0 only has `dtbo-version = <1>`; entries 1–5
advertise `qcom,board-id = <8 2>` through `<8 6>` in their FDT payloads.
The table's `id`, `rev`, and `custom` fields are zero for all six entries.

All 15 base/revision combinations applied successfully with host `fdtoverlay`.
The applied fragments add tablet nodes, but the merged root's board ID stays
`<0 0>`: the overlay's root selector is metadata, not a root node update.
A running system reporting `<0 0>` therefore does not identify a revision.
These artifacts show how LineageOS lays out the trees and where the selector
values live, **not** which base and revision Samsung ABL chooses on a
particular unit.

## Mainline implications

- **Don't pair the current mainline DTB with LineageOS DTBO.** The revision
  overlays depend on downstream labels and node layouts. Even rebuilt
  with `DTC_FLAGS=-@`, the current DTB lacked 145 of r06's 160 fixup
  labels and host `fdtoverlay` returned `FDT_ERR_NOTFOUND`. A mainline
  boot packaging plan must account for both the embedded DTB and separate
  DTBO selection.
- **Reconcile the reserved-memory map before preparing a boot image.** All
  15 merged Lineage trees reserve the `no-map` region from `0x80b00000`
  through (exclusive) `0x88400000`. The current mainline DTB instead has a
  `0x05300000`-byte reservation at that start (end `0x85e00000`) and
  separate SoC reservations inside the difference. Expanding one node
  blindly would create overlaps. The follow-up
  [reserved-memory audit](BOOT-PLAN.md#reserved-memory-and-pstore) covers
  fixed regions and documents deferred ranges that still need runtime evidence.
- **ramoops now has a board-image reference.** All 15 merged trees have
  1 MiB at `0x9fa00000`, with record, console, ftrace, and pmsg sizes each
  `0x40000`. This is a candidate for the mainline memory review; runtime
  warm-reset retention and recovery readout remain untested.
- **UFS wiring confirmed.** Across all 15 merged DTBs, the controller uses
  PM8150 L17/L6/S4 and the PHY uses L5/L9. Downstream VCC is
  2,504,000–2,950,000 µV, consistent with the patch's in-range PMIC steps.
  TLMM's `gpio-reserved-ranges` was absent from those trees; that still
  doesn't establish what the firmware permits at runtime.

"""Check the first-boot DTB against the 15 merged Lineage Wi-Fi references."""

import argparse
import itertools
from pathlib import Path
import struct
import libfdt


def fixed_regions(dtb):
    tree = libfdt.Fdt(Path(dtb).read_bytes())
    parent = tree.path_offset("/reserved-memory")
    notfound = (libfdt.NOTFOUND,)
    node = tree.first_subnode(parent, quiet=notfound)
    regions = {}
    while node >= 0:
        name = tree.get_name(node)
        reg = tree.getprop(node, "reg", quiet=notfound)
        if not isinstance(reg, int):
            high, low, size_h, size_l = struct.unpack(">4I", reg)
            start = (high << 32) | low
            end = start + ((size_h << 32) | size_l)
            assert end > start, (dtb, name)
            nomap = not isinstance(tree.getprop(node, "no-map", quiet=notfound), int)
            regions[name] = (start, end, nomap)
        node = tree.next_subnode(node, quiet=notfound)
    return tree, regions


p = argparse.ArgumentParser()
p.add_argument("candidate")
p.add_argument("references", nargs="+")
a = p.parse_args()
assert len(a.references) == 15
_, reference = fixed_regions(a.references[0])
for f in a.references[1:]:
    assert fixed_regions(f)[1] == reference, f

tree, candidate = fixed_regions(a.candidate)
root = tree.path_offset("/")
assert bytes(tree.getprop(root, "compatible")) == b"samsung,gts7xlwifi\0qcom,sm8250\0"
for key in ("qcom,board-id", "qcom,msm-id"):
    assert tree.getprop(root, key, quiet=(libfdt.NOTFOUND,)) == -libfdt.NOTFOUND, key
for name, (start, _, _) in candidate.items():
    assert name.rpartition("@")[2] == f"{start:x}", (name, hex(start))
omit = {"sec_debug_rdx_bootdev@0"}
for name, (start, end, nomap) in reference.items():
    if name not in omit:
        assert any(cs <= start and end <= ce and (cm or not nomap)
                   for cs, ce, cm in candidate.values()), (name, hex(start), hex(end))
for (ln, (ls, le, _)), (rn, (rs, re, _)) in itertools.combinations(candidate.items(), 2):
    assert le <= rs or re <= ls, (ln, rn)

for node, expected in {
    "/soc@0/gpu@3d00000/zap-shader": 0x9031a000,
    "/soc@0/remoteproc@5c00000": 0x89200000,
    "/soc@0/remoteproc@8300000": 0x8e300000,
    "/soc@0/video-codec@aa00000": 0x8d900000,
    "/soc@0/remoteproc@17300000": 0x8a700000,
}.items():
    consumer = tree.path_offset(node)
    status_node = tree.parent_offset(consumer) if node.endswith("/zap-shader") else consumer
    assert tree.getprop(status_node, "status").as_str() == "disabled", node
    handle, = struct.unpack(">I", tree.getprop(consumer, "memory-region"))
    region = tree.get_name(tree.node_offset_by_phandle(handle))
    assert candidate[region][0] == expected, (node, region)

ramoops = tree.path_offset("/reserved-memory/ramoops@9fa00000")
for key in ("record-size", "console-size", "ftrace-size", "pmsg-size"):
    assert tree.getprop(ramoops, key).as_uint32() == 0x40000, key
print(f"15 references agree; {len(candidate)} non-overlapping static candidate regions; "
      "firmware phandles, disabled consumers, and ramoops layout verified")

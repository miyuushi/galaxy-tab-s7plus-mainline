#!/usr/bin/env python3
"""Verify the LADSPA limiter against 5G-profile controls, without audio hardware."""

import ctypes as c
import math
import sys


class Descriptor(c.Structure):
    _fields_ = [
        ("id", c.c_ulong), ("label", c.c_char_p), ("properties", c.c_int),
        ("name", c.c_char_p), ("maker", c.c_char_p), ("copyright", c.c_char_p),
        ("port_count", c.c_ulong), ("port_descriptors", c.c_void_p),
        ("port_names", c.POINTER(c.c_char_p)), ("port_hints", c.c_void_p),
        ("implementation", c.c_void_p),
        ("instantiate", c.CFUNCTYPE(c.c_void_p, c.c_void_p, c.c_ulong)),
        ("connect", c.CFUNCTYPE(None, c.c_void_p, c.c_ulong, c.POINTER(c.c_float))),
        ("activate", c.CFUNCTYPE(None, c.c_void_p)),
        ("run", c.CFUNCTYPE(None, c.c_void_p, c.c_ulong)),
        ("run_adding", c.c_void_p), ("set_run_adding_gain", c.c_void_p),
        ("deactivate", c.c_void_p), ("cleanup", c.CFUNCTYPE(None, c.c_void_p)),
    ]


def process(descriptor, limit):
    rate, frames = 48000, 8192
    desc = descriptor.contents
    instance = desc.instantiate(descriptor, rate)
    if not instance:
        raise RuntimeError("limiter could not instantiate")
    try:
        buffer = c.c_float * frames
        left = buffer(*(0.9 * math.sin(2 * math.pi * 1000 * i / rate)
                        for i in range(frames)))
        right = buffer(*(-x for x in left))
        outputs = (buffer(), buffer())
        ports = ((c.c_float * 1)(0), (c.c_float * 1)(limit),
                 (c.c_float * 1)(0.1), (c.c_float * 1)(),
                 left, right, *outputs, (c.c_float * 1)())
        for i, port in enumerate(ports):
            desc.connect(instance, i, port)
        if desc.activate:
            desc.activate(instance)
        desc.run(instance, frames)
        return tuple(max(abs(x) for x in channel) for channel in outputs)
    finally:
        desc.cleanup(instance)


def main(path):
    plugin = c.CDLL(path)
    lookup = plugin.ladspa_descriptor
    lookup.argtypes = [c.c_ulong]
    lookup.restype = c.POINTER(Descriptor)
    descriptor = lookup(0)
    assert descriptor
    desc = descriptor.contents
    assert (desc.id, desc.label, desc.port_count) == (1913, b"fastLookaheadLimiter", 9)
    limited = process(descriptor, -6.5)
    control = process(descriptor, 0)
    ceiling = 10 ** (-6.5 / 20)
    assert all(ceiling * 0.9 <= level <= ceiling + 1e-5 for level in limited), limited
    assert all(level > ceiling + 0.2 for level in control), control
    print(f"PASS: LADSPA 1913; -6.5 dBFS stereo peaks {limited}, 0 dBFS control {control}")


if __name__ == "__main__":
    main(sys.argv[1])

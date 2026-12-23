#!/usr/bin/env python3
"""Verify the default and active stereo links in a live PipeWire JSON snapshot."""

import argparse
import json


FILTER_IN = "effect_input.gts7xl_speakers"
FILTER_OUT = "effect_output.gts7xl_speakers"
SPEAKER = "alsa_output.platform-sound.HiFi__Speaker__sink"
CHANNELS = {"FL", "FR"}


def verify(objects, playback):
    def props(obj):
        return obj.get("info", {}).get("props", {})

    nodes = {
        obj["id"]: props(obj).get("node.name")
        for obj in objects if obj["type"] == "PipeWire:Interface:Node"
    }
    ports = {
        obj["id"]: props(obj).get("audio.channel")
        for obj in objects if obj["type"] == "PipeWire:Interface:Port"
    }
    defaults = [
        json.loads(value) if isinstance(value, str) else value
        for obj in objects if obj["type"] == "PipeWire:Interface:Metadata"
        and obj.get("props", {}).get("metadata.name") == "default"
        for entry in obj.get("metadata", [])
        if entry.get("subject") == 0 and entry.get("key") == "default.audio.sink"
        for value in (entry["value"],)
    ]
    assert defaults == [{"name": FILTER_IN}], f"wrong default sink: {defaults!r}"

    def stereo_links(source, dest):
        return {
            (ports.get(info["output-port-id"]), ports.get(info["input-port-id"]))
            for obj in objects if obj["type"] == "PipeWire:Interface:Link"
            for info in (obj["info"],) if info["state"] == "active"
            and nodes.get(info["output-node-id"]) == source
            and nodes.get(info["input-node-id"]) == dest
        }

    expected = {(channel, channel) for channel in CHANNELS}
    for source, dest in ((playback, FILTER_IN), (FILTER_OUT, SPEAKER)):
        actual = stereo_links(source, dest)
        assert actual == expected, f"{source} -> {dest}: {actual!r}"
    assert not stereo_links(playback, SPEAKER), "playback bypasses the filter"
    print("PASS: tuned sink is default; active FL/FR links through filter to speakers")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=argparse.FileType())
    parser.add_argument("--playback", required=True, help="node.name of the test stream")
    args = parser.parse_args()
    verify(json.load(args.snapshot), args.playback)

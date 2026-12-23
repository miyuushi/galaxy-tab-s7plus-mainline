#!/bin/sh
# Run on the SM-T970 rootfs as the desktop user. Plays a raw 440 Hz stereo tone
# into the default PipeWire sink and records the physical speaker monitor.
# usage: test-speaker-route-live.sh AMPLITUDE LABEL
set -eu
amp=${1:-0.05}
label=${2:-low}
T=/tmp/gts7xl-audio-r8-test
mkdir -p "$T"
chmod 700 "$T"

for unit in pipewire wireplumber pipewire-pulse.socket; do
	[ "$(systemctl --user is-active "$unit")" = active ] || {
		echo "inactive user unit: $unit" >&2
		exit 1
	}
done

pw-dump > "$T/dump-before.json"
python3 - "$T/dump-before.json" <<'PY'
import json, sys
d = json.load(open(sys.argv[1]))
default = None
for o in d:
    if o.get("type") == "PipeWire:Interface:Metadata" and \
       o.get("props", {}).get("metadata.name") == "default":
        for entry in o.get("metadata", []):
            if entry.get("subject") == 0 and entry.get("key") == "default.audio.sink":
                v = entry["value"]
                default = json.loads(v) if isinstance(v, str) else v
assert default == {"name": "effect_input.gts7xl_speakers"}, f"wrong default sink: {default!r}"
print("default sink:", default["name"])
PY

spk=$(python3 - "$T/dump-before.json" <<'PY'
import json, sys
d = json.load(open(sys.argv[1]))
for o in d:
    if o.get("type") == "PipeWire:Interface:Node":
        p = o.get("info", {}).get("props", {})
        if p.get("node.name") == "alsa_output.platform-sound.HiFi__Speaker__sink":
            print(p["object.serial"])
            break
else:
    raise SystemExit("speaker node not found")
PY
)
echo "speaker_serial=$spk amp=$amp label=$label"

python3 - "$T/tone-$label.raw" "$amp" <<'PY'
import math, struct, sys
with open(sys.argv[1], "wb") as f:
    for i in range(48000 * 2):
        v = int(float(sys.argv[2]) * 32767 * math.sin(2 * math.pi * 440 * i / 48000))
        f.write(struct.pack("<hh", v, v))
PY

rm -f "$T/captured-$label.raw"
(timeout 4 pw-record --target "$spk" --raw --format s16 --rate 48000 --channels 2 \
	"$T/captured-$label.raw" >"$T/record-$label.log" 2>&1) &
rec=$!
sleep 0.7
(timeout 4 pw-play --raw --format s16 --rate 48000 --channels 2 \
	"$T/tone-$label.raw" >"$T/play-$label.log" 2>&1) &
play=$!
sleep 1.1
pw-dump > "$T/dump-playing-$label.json"
wait "$play"
play_rc=$?
echo "play_rc=$play_rc"
wait "$rec" || echo "record_ended=$?"
ls -l "$T/captured-$label.raw"
cat "$T/play-$label.log" "$T/record-$label.log"

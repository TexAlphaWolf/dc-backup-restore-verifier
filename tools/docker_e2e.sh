#!/usr/bin/env bash
# End to end for the bverify image: version, then a full backup -> verify -> corrupt -> detect cycle in-container.
set -euo pipefail
IMG="${1:-bverify}"

test "$(docker run --rm "$IMG" --version)" = "bverify 1.0.0"

script='set -e
mkdir -p /tmp/s/sub
printf alpha > /tmp/s/a.txt
printf beta > /tmp/s/sub/b.txt
bverify backup /tmp/s --store /tmp/st --id t
bverify verify t --store /tmp/st
bverify check --store /tmp/st
f=$(ls /tmp/st/blobs/*/* | head -1)
printf bad > "$f"
if bverify check --store /tmp/st; then echo "corruption NOT caught"; exit 1; fi
echo inner-ok'

out="$(docker run --rm --tmpfs /tmp --read-only --cap-drop ALL --security-opt no-new-privileges --network none --entrypoint sh "$IMG" -c "$script")"
echo "$out" | grep -q inner-ok || { echo "e2e failed: $out"; exit 1; }

echo "docker e2e ok"

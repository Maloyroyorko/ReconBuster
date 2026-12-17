#!/usr/bin/env bash
# Rebuild the minimal development fixture and assert its observed package inventory.
# Image/package retrieval is necessary for build only. Test commands have no network.
set -euo pipefail
cd "$(dirname "$0")/.."
image=reconbuster-kali-fixture:m03
docker --version
bash --version
sort --version
python3 --version
expected=$(python3 -c 'import json; print(json.load(open("environment/tool-manifest.json"))["package_inventory_sha256"])')
docker build --no-cache --platform linux/amd64 -f environment/Dockerfile -t "$image" environment
run=(docker run --rm --network none --read-only --tmpfs /tmp:rw,noexec,nosuid,nodev,size=32m,mode=1777 --cap-drop ALL --security-opt no-new-privileges)
"${run[@]}" "$image" cat /etc/os-release
"${run[@]}" "$image" dpkg-query -W python3 dpkg libsqlite3-0
observed=$("${run[@]}" "$image" dpkg-query -W -f='${binary:Package}=${Version}\n' | LC_ALL=C sort | sha256sum | cut -d ' ' -f 1)
printf 'PACKAGE_INVENTORY_SHA256=%s\n' "$observed"
if [[ "$observed" != "$expected" ]]; then
    echo "Package inventory drift; fixture is not verified." >&2
    exit 1
fi
"${run[@]}" -v "$PWD:/workspace:ro" "$image" python3 -I -B scripts/check_environment.py --require-kali
"${run[@]}" -v "$PWD:/workspace:ro" "$image" python3 -I -B -m unittest discover -s tests -p 'test_*.py' -v

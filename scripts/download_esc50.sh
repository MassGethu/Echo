#!/usr/bin/env bash
# ESC-50 by Karol J. Piczak, CC BY-NC 3.0.
set -euo pipefail

root="${1:-data/raw/proxy_audio}"
source_url=https://codeload.github.com/karolpiczak/ESC-50/zip/refs/heads/master
mkdir -p "$root"
archive="$root/esc50.zip"
destination="$root/ESC-50-master"
if [[ -f "$destination/meta/esc50.csv" && -d "$destination/audio" ]]; then
    printf 'ESC-50 already extracted at %s\n' "$destination"
    exit 0
fi

staging=$(mktemp -d "$root/.esc50.XXXXXX")
trap 'rm -rf "$staging"' EXIT
if [[ ! -f "$archive" ]]; then
    curl -fLsS --retry 2 -o "$staging/esc50.zip" "$source_url"
    archive="$staging/esc50.zip"
fi
unzip -q "$archive" 'ESC-50-master/audio/*.wav' 'ESC-50-master/meta/esc50.csv' 'ESC-50-master/LICENSE' -d "$staging"
mv "$staging/ESC-50-master" "$destination"
printf 'Extracted ESC-50 to %s\n' "$destination"

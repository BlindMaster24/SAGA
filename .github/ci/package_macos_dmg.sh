#!/usr/bin/env bash
set -euo pipefail

app="$1"
output="$2"
script_dir="$(cd "$(dirname "$0")" && pwd)"
work="$(mktemp -d "$(dirname "$output")/saga-dmg.XXXXXX")"
mounted=false

cleanup() {
  if "$mounted" && ! hdiutil detach "$work/mount"; then
    return 1
  fi
  rm -rf "$work"
}
trap cleanup EXIT

mkdir "$work/staging" "$work/mount"
ditto "$app" "$work/staging/SAGA.app"
ln -s /Applications "$work/staging/Applications"

hdiutil create -ov -format UDZO -fs HFS+ -volname SAGA \
  -srcfolder "$work/staging" "$work/SAGA.dmg"
hdiutil verify "$work/SAGA.dmg"
hdiutil attach "$work/SAGA.dmg" -readonly -nobrowse -noautoopen \
  -mountpoint "$work/mount"
mounted=true

test "$(readlink "$work/mount/Applications")" = /Applications
cmp "$app/Contents/Info.plist" "$work/mount/SAGA.app/Contents/Info.plist"
resources="Contents/Resources"
cmp "$app/$resources/BuildManifest.json" \
  "$work/mount/SAGA.app/$resources/BuildManifest.json"

mkdir "$work/installed"
ditto "$work/mount/SAGA.app" "$work/installed/SAGA.app"
hdiutil detach "$work/mount"
mounted=false
codesign --verify --deep --strict "$work/installed/SAGA.app"

if [[ ${3:-} == --smoke ]]; then
  python3 "$script_dir/smoke.py" --platform macos-arm64 \
    --directory "$work/installed" --qpa-platform cocoa --require-startup
fi

shasum -a 256 < "$work/SAGA.dmg" | cut -d ' ' -f 1 > "$work/sha256"
mv "$work/SAGA.dmg" "$output"
mv "$work/sha256" "$output.sha256"

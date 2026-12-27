#!/usr/bin/env bash
set -euo pipefail

app="$1"
output="$2"
work="$(mktemp -d "$(dirname "$output")/saga-dsym.XXXXXX")"
trap 'rm -rf "$work"' EXIT

executable=$(/usr/libexec/PlistBuddy -c 'Print :CFBundleExecutable' "$app/Contents/Info.plist")
main="$app/Contents/MacOS/$executable"
test -f "$main"

dsym="$work/SAGA.app.dSYM"
xcrun dsymutil "$main" -o "$dsym"
dwarf="$dsym/Contents/Resources/DWARF/$executable"
test -s "$dwarf"
test -f "$dsym/Contents/Info.plist"

binary_uuids="$(xcrun dwarfdump --uuid "$main" | awk '{print $2 " " $3}' | sort)"
dsym_uuids="$(xcrun dwarfdump --uuid "$dwarf" | awk '{print $2 " " $3}' | sort)"
test -n "$binary_uuids"
test "$binary_uuids" = "$dsym_uuids"
xcrun dwarfdump --verify "$dsym" >/dev/null

ditto -c -k --sequesterRsrc --keepParent "$dsym" "$work/dsym.zip"
shasum -a 256 < "$work/dsym.zip" | cut -d ' ' -f 1 > "$work/sha256"
mv "$work/dsym.zip" "$output"
mv "$work/sha256" "$output.sha256"

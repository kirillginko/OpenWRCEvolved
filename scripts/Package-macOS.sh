#!/bin/bash
# Builds WrcRecomp.app and its release ZIP on macOS. Runs under the system bash 3.2.
set -euo pipefail

if (($# != 2)); then
    echo 'Usage: Package-macOS.sh BACKEND_ZIP OUTPUT_DIR' >&2
    exit 2
fi

root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)
version=$(sed -nE 's/^ *internal const string Version = "([0-9]+\.[0-9]+\.[0-9]+)";\r?$/\1/p' "$root/scripts/WrcRecomp.cs")
[[ -n "$version" ]] || { echo 'Cannot read the release version.' >&2; exit 3; }
backend=$(cd -- "$(dirname -- "$1")" && pwd -P)/$(basename -- "$1")
[[ -f "$backend" ]] || { echo "Missing backend archive $1." >&2; exit 2; }
printf '%s  %s\n' 4548f2b3354bb7cd10a42e93b1769ac4d21f69a1f22037f41a8b12a3c146dc4e "$backend" | shasum -a 256 --check

mkdir -p -- "$2"
out=$(cd -- "$2" && pwd -P)
stage=$(mktemp -d -- "$out/.package.XXXXXXXX")
trap 'if [[ $stage == "$out"/.package.* && -d $stage && ! -L $stage ]]; then rm -rf -- "$stage"; fi' EXIT

base="WrcRecomp-v$version-macOS"
root_dir="$stage/$base"
app="$root_dir/WrcRecomp.app"
contents="$app/Contents"
support="$contents/Resources/support"
mkdir -p -- "$contents/MacOS" "$support/patches"
install -m 755 "$root/scripts/MacRun" "$contents/MacOS/WrcRecomp"
install -m 755 "$root/scripts/WrcRecomp.command" "$support/WrcRecomp.command"
install -m 644 "$backend" "$support/backend.zip"
install -m 644 "$root/LICENSE" "$support/LICENSE"
install -m 644 "$root/scripts/Inspect-Disc.py" "$root/scripts/Warm-Stage.py" "$root/scripts/Pnach-Runtime.py" "$support/"
install -m 644 "$root/patches/"*.patch "$root/patches/LICENSE" "$support/patches/"
printf '%s\n' "$version" >"$support/version.txt"
install -m 644 "$root/recomplauncher.json" "$root_dir/recomplauncher.json"

# Icon set from the store art.
iconset="$stage/wrc-recomp.iconset"
mkdir -p -- "$iconset"
for size in 16 32 128 256 512; do
    sips -z "$size" "$size" "$root/store-art/icon.png" --out "$iconset/icon_${size}x${size}.png" >/dev/null
    double=$((size * 2))
    sips -z "$double" "$double" "$root/store-art/icon.png" --out "$iconset/icon_${size}x${size}@2x.png" >/dev/null
done
iconutil -c icns -o "$contents/Resources/wrc-recomp.icns" "$iconset"

# The settings window, next to the app it starts: a SwiftUI app (radio buttons for every option), for Apple silicon and Intel, macOS 13 and up.
launcher="$root_dir/WRC Launcher.app"
mkdir -p -- "$launcher/Contents/MacOS" "$launcher/Contents/Resources"
launcher_build=$(mktemp -d)
for arch in arm64 x86_64; do
    xcrun swiftc -O -parse-as-library -target "$arch-apple-macos13.0" -o "$launcher_build/$arch" "$root/scripts/WrcLauncher.swift"
done
lipo -create -output "$launcher/Contents/MacOS/WRC Launcher" "$launcher_build/arm64" "$launcher_build/x86_64"
rm -rf -- "$launcher_build"
cp "$contents/Resources/wrc-recomp.icns" "$launcher/Contents/Resources/wrc-launcher.icns"
cat >"$launcher/Contents/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>CFBundleDevelopmentRegion</key><string>en</string>
    <key>CFBundleDisplayName</key><string>WRC Launcher</string>
    <key>CFBundleExecutable</key><string>WRC Launcher</string>
    <key>CFBundleIconFile</key><string>wrc-launcher</string>
    <key>CFBundleIdentifier</key><string>io.github.pipeknight.wrc-launcher.app</string>
    <key>CFBundleName</key><string>WRC Launcher</string>
    <key>CFBundlePackageType</key><string>APPL</string>
    <key>CFBundleShortVersionString</key><string>$version</string>
    <key>LSMinimumSystemVersion</key><string>13.0</string>
    <key>NSHighResolutionCapable</key><true/>
</dict>
</plist>
PLIST
codesign --force --sign - "$launcher" >/dev/null 2>&1 || true

cat >"$contents/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>CFBundleDevelopmentRegion</key><string>en</string>
    <key>CFBundleDisplayName</key><string>WRC: Rally Evolved Recomp</string>
    <key>CFBundleExecutable</key><string>WrcRecomp</string>
    <key>CFBundleIconFile</key><string>wrc-recomp</string>
    <key>CFBundleIdentifier</key><string>io.github.pipeknight.wrc-rally-evolved</string>
    <key>CFBundleInfoDictionaryVersion</key><string>6.0</string>
    <key>CFBundleName</key><string>WrcRecomp</string>
    <key>CFBundlePackageType</key><string>APPL</string>
    <key>CFBundleShortVersionString</key><string>$version</string>
    <key>CFBundleVersion</key><string>$version</string>
    <key>LSApplicationCategoryType</key><string>public.app-category.racing-games</string>
    <key>LSMinimumSystemVersion</key><string>13.0</string>
    <key>NSHighResolutionCapable</key><true/>
</dict>
</plist>
PLIST
plutil -lint "$contents/Info.plist" >/dev/null

zip="$base.zip"
(cd -- "$stage" && ditto -c -k --sequesterRsrc --keepParent "$base" "$zip")
mkdir -- "$stage/unpacked"
ditto -x -k "$stage/$zip" "$stage/unpacked"
diff -qr "$root_dir" "$stage/unpacked/$base"
[[ $("$stage/unpacked/$base/WrcRecomp.app/Contents/MacOS/WrcRecomp" --version) == "WRC: Rally Evolved Recomp $version" ]]
(cd -- "$stage" && shasum -a 256 -- "$zip" >SHA256SUMS)
mv -- "$stage/$zip" "$stage/SHA256SUMS" "$out/"

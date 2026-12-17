#!/bin/bash
# Checks that the patched runtime and window code still compile on macOS without a disc.
# Needs the Xcode Command Line Tools and Homebrew's bash, cmake, ninja and sdl2.
set -euo pipefail

if (($# != 2)); then
    echo 'Usage: Check-macOS-Build.sh BACKEND_ZIP WORK_DIR' >&2
    exit 2
fi

root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)
revision=157e1781de61c1b338986a8f6350024838c048f1
brew_prefix=$(brew --prefix)
export PATH="$brew_prefix/bin:$PATH" CXX=$(xcrun --find clang++)

mkdir -p -- "$2"
work=$(cd -- "$2" && pwd -P)
rm -rf -- "$work/ps2-native-recomp-$revision"
unzip -q "$1" -d "$work"
tree="$work/ps2-native-recomp-$revision"
# Same order as MacRun.
while IFS= read -r patch; do
    git -C "$tree" apply --no-index "$root/patches/$patch"
done < <(cd -- "$root/patches" && LC_ALL=C ls -1 -- *.patch | LC_ALL=C sort)

bash "$tree/scripts/setup.sh" --native-only
# ps2padtest links the window, input and wheel code. It needs a game folder to exist, so give it an empty one.
mkdir -p -- "$tree/build/empty-game"
printf '// No game code.\n' >"$tree/build/empty-game/empty.cpp"
cmake -S "$tree" -B "$tree/build/check" -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER="$CXX" \
    -DCMAKE_PREFIX_PATH="$brew_prefix" -DPS2_GENERATED="$tree/build/empty-game"
ninja -C "$tree/build/check" ps2runtime ps2padtest
echo 'The patched runtime and window code build on macOS.'

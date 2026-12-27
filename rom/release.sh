#!/bin/sh
# release.sh VERSION [--slim]: build images for other people and pack them for a release, in local/release/VERSION.
# Uploading them is a separate step, by hand. The storage app comes from docs/building.md.
set -e
R=$(cd "$(dirname "$0")/.." && pwd -P); cd "$R"
V=$1; WHAT=full; [ "$2" = --slim ] && WHAT=slim
[ -n "$V" ] || { sed -n 2,3p "$0" >&2; exit 2; }
[ -z "$(git status --porcelain)" ] || { echo "commit your changes first: a release has to match a commit" >&2; exit 1; }
git -C local/kernel diff --quiet "$(cat kernel/COMMIT)" HEAD -- . ':!*.md' ':!.github' ':!tools/iball-7271hd70' || { echo "local/kernel has other code than kernel/COMMIT" >&2; exit 1; }
python3 kernel/tools/tested.py --check || exit 1
[ -f local/storage.apk ] || { echo "local/storage.apk is missing, see docs/building.md" >&2; exit 1; }
[ -f local/private.json ] || { echo "run python3 rom/privacy.py learn first, with the tablet connected: a release is searched for its numbers and yours" >&2; exit 1; }
sh rom/build.sh --kernel --release $2
I=local/images/$WHAT-release; O=local/release/$V; Z=$R/$O/iball-7271hd70-$WHAT-$V.zip; mkdir -p "$O"; rm -f "$Z"
[ ! -e local/port81/build/ramdisk/adb_keys ] && [ ! -e local/port81/build/rescue/adb_keys ]
git rev-parse HEAD > "$I/COMMIT"
(cd "$I" && zip -q "$Z" boot.img system.img rescue.img files.txt COMMIT)
cp local/storage.apk "$O/"
python3 rom/privacy.py "$Z" "$O/storage.apk" || { rm -f "$Z"; exit 1; }
(cd "$O" && shasum -a 256 *.zip *.apk > SHA256SUMS && cat SHA256SUMS)

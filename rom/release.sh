#!/bin/sh
# release.sh VERSION: build both systems for other people and pack them for a release, in local/release/VERSION;
# the kernel for its own repository's release is in kernel/ there. Uploading is a separate step, see docs/releasing.md.
set -e
R=$(cd "$(dirname "$0")/.." && pwd -P); cd "$R"
V=$1; case $V in v[0-9]*) ;; *) sed -n 2,3p "$0" >&2; exit 2 ;; esac
[ -z "$(git status --porcelain)" ] || { echo "commit your changes first: a release has to match a commit" >&2; exit 1; }
git -C local/kernel diff --quiet "$(cat kernel/COMMIT)" HEAD -- . ':!*.md' ':!.github' ':!tools/iball-7271hd70' || { echo "local/kernel has other code than kernel/COMMIT" >&2; exit 1; }
python3 tests/tested.py --check || exit 1
[ -f local/storage.apk ] || { echo "local/storage.apk is missing, see docs/building.md" >&2; exit 1; }
[ -f local/private.json ] || { echo "run python3 tests/privacy.py learn first, with the tablet connected: a release is searched for its numbers and yours" >&2; exit 1; }
O=local/release/$V; mkdir -p "$O/kernel"; KERNEL=--kernel
for WHAT in full slim; do
  [ $WHAT = full ] && SLIM= || SLIM=--slim
  sh rom/build.sh $KERNEL --release $SLIM
  KERNEL=  # the same one in both
  I=local/images/$WHAT-release; Z=$R/$O/iball-7271hd70-$WHAT-$V.zip; rm -f "$Z"
  [ ! -e local/port81/build/ramdisk/adb_keys ] && [ ! -e local/port81/build/rescue/adb_keys ]
  git rev-parse HEAD > "$I/COMMIT"
  (cd "$I" && zip -q "$Z" boot.img system.img rescue.img files.txt COMMIT)
done
cp local/storage.apk "$O/"
cp local/mtk-work/zImage "$O/kernel/zImage"; cp local/mtk-work/.config "$O/kernel/config"
(cd "$O/kernel" && shasum -a 256 zImage config > SHA256SUMS)
(cd "$O" && shasum -a 256 *.zip *.apk > SHA256SUMS && cat SHA256SUMS)
exec python3 tests/run.py release "$V"

#!/bin/sh
# Copy every kernel file that differs from the base commit into the build VM and build.
R=$(cd "$(dirname "$0")/../.." && pwd -P); V=${VOLUME:-ksrc}
docker --context colima-rom run --rm -i -v "$V:/k" kb sh -c 'cat > /k/kb.sh' < "$R/kernel/build/kb.sh"
cd "${KERNEL:-$R/local/kernel}" || exit 1
# netfilter: names that differ only in case, which a Mac checkout mixes up
{ git diff --name-only --diff-filter=d 0098cf45 | grep -v netfilter; ls drivers/input/touchscreen/mediatek/gslx680/*; } | sort -u > /tmp/kernel-files
COPYFILE_DISABLE=1 tar cf - --no-xattrs -T /tmp/kernel-files | docker --context colima-rom run --rm -i -v "$V:/k" kb sh -c '
cd /k && tar xf - && rm -f out/arch/arm/boot/zImage && sh kb.sh; grep -nE "warning:" build.log | grep -E "gslx|mt8193_bridge|kd070" | head -20'

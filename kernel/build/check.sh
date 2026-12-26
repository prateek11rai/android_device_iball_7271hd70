#!/bin/sh
# Build, fetch vmlinux and zImage, then compare the drivers with stock.
R=$(cd "$(dirname "$0")/../.." && pwd -P); D=$R/local; K=$D/kernel-info; V=${VOLUME:-ksrc}
$R/kernel/build/sync-build.sh 2>&1 | grep -v mali_utgard
docker --context colima-rom run --rm -v "$V:/k" kb test -f /k/out/arch/arm/boot/zImage || { echo 'BUILD FAILED'; exit 1; }
docker --context colima-rom run --rm -v "$V:/k" kb sh -c 'cd /k/out && arm-none-eabi-strip -g -o /tmp/vmlinux vmlinux && cp arch/arm/boot/zImage .config /tmp/ && cd /tmp && tar czf - vmlinux zImage .config' | tar xzf - -C $D/mtk-work && mv $D/mtk-work/vmlinux $K/new-vmlinux
cd $R && PATH=$PATH:/opt/homebrew/opt/llvm/bin PYTHONDONTWRITEBYTECODE=1 python3 kernel/tools/compare_drivers.py $K/kk.elf $K/new-vmlinux

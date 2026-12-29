#!/bin/sh
# Build, fetch vmlinux and zImage, then compare the drivers with the stock kernel's, with the kernel repository's own tool.
R=$(cd "$(dirname "$0")/../.." && pwd -P); D=$R/local; K=$D/kernel-info; V=${VOLUME:-ksrc}; T=${KERNEL:-$R/local/kernel}/tools/iball-7271hd70
[ -f "$T/compare/stock.json" ] || { echo "FAIL  no $T: the kernel is older than kernel/COMMIT, fetch and check out that commit"; exit 1; }
rm -f $D/mtk-work/zImage  # a failed build must not go on with the old kernel
$R/kernel/build/sync-build.sh 2>&1 | grep -v mali_utgard
docker --context colima-rom run --rm -v "$V:/k" kb test -f /k/out/arch/arm/boot/zImage || { echo 'BUILD FAILED'; exit 1; }
docker --context colima-rom run --rm -v "$V:/k" kb sh -c 'cd /k/out && arm-none-eabi-strip -g -o /tmp/vmlinux vmlinux && cp arch/arm/boot/zImage .config /tmp/ && cd /tmp && tar czf - vmlinux zImage .config' | tar xzf - -C $D/mtk-work && mv $D/mtk-work/vmlinux $K/new-vmlinux
PATH=$PATH:/opt/homebrew/opt/llvm/bin PYTHONDONTWRITEBYTECODE=1 python3 "$T/compare/compare_drivers.py" "$T/compare/stock.json" $K/new-vmlinux

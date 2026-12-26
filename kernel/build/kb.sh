# runs in the build container: configure and build the kernel in the volume /k
export ARCH=arm CROSS_COMPILE=arm-none-eabi- KBUILD_BUILD_USER=rom KBUILD_BUILD_HOST=vm
mkdir -p /k/out; cd /k; arm-none-eabi-gcc --version | head -1
make O=/k/out iball_7271hd70_defconfig > /k/conf.log 2>&1 || { tail -20 /k/conf.log; exit 1; }
start=$(date +%s); make O=/k/out -j6 -k zImage > /k/build.log 2>&1; echo "make exit $? after $(( $(date +%s)-start ))s"
grep -nE "error:|\*\*\*|undefined reference|No such file" /k/build.log | head -40; ls -la /k/out/arch/arm/boot/zImage; grep -c "  CC  " /k/build.log

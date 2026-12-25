FROM ubuntu:16.04
RUN apt-get update -q && apt-get install -y -q --no-install-recommends make gcc libc6-dev bc perl python gcc-arm-none-eabi cpio xz-utils lzop kmod ca-certificates && arm-none-eabi-gcc --version | head -1

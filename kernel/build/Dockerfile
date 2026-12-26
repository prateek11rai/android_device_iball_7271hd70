# the 32-bit busybox for the start-up files, kept as a file; the pinned digest is Docker's official image
FROM --platform=linux/arm/v7 busybox:1.36-musl@sha256:3c6ae8008e2c2eedd141725c30b20d9c36b026eb796688f88205845ef17aa213 AS busybox
FROM ubuntu:16.04
RUN apt-get update -q && apt-get install -y -q --no-install-recommends make gcc libc6-dev bc perl python gcc-arm-none-eabi cpio xz-utils lzop kmod ca-certificates && arm-none-eabi-gcc --version | head -1
COPY --from=busybox /bin/busybox /busybox-armv7

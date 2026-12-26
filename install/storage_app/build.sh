#!/bin/sh
# build.sh KEY_DIR OUT.apk: compile and sign the storage app. KEY_DIR holds platform.pk8 and platform.x509.pem,
# the public test keys from Android's source (platform/build, target/product/security).
set -e
R=$(cd "$(dirname "$0")/../.." && pwd -P); T=$(mktemp -d "${TMPDIR:-/tmp}/storage-app.XXXXXX")
"${CLANG:-/opt/homebrew/opt/llvm/bin/clang}" --target=armv7a-linux-androideabi17 -marm -Os -fPIC -fvisibility=hidden \
  -ffreestanding -fno-builtin -Wall -Wextra -Werror -c "$R/install/storage_app/server.c" -o "$T/server.o"
docker --context colima-rom run --rm -i kb sh -c 'cat > /tmp/s.o; arm-none-eabi-ld -shared -soname libserver.so --hash-style=sysv \
  -z max-page-size=4096 -z noexecstack -o /tmp/s.so /tmp/s.o && cat /tmp/s.so' < "$T/server.o" > "$T/libserver.so"
python3 "$R/install/storage_app/build.py" "$T/libserver.so" "$1/platform.pk8" "$1/platform.x509.pem" "$2"

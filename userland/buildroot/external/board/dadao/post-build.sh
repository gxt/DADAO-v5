#!/bin/sh
# DADAO rootfs post-build (m23-userland-002, ADR-0071 D4).
#
# Buildroot's musl external-toolchain logic copies libc.so to the target but
# does not create the dynamic-loader name: for musl the interpreter recorded
# in PT_INTERP is /lib/ld-musl-dadao.so.1 (contract-dynlink.md).  Create the
# symlink here, after all packages, and fail loudly if libc.so is missing.
set -eu

TARGET_DIR="${1:?usage: post-build.sh TARGET_DIR}"

if [ ! -f "$TARGET_DIR/lib/libc.so" ]; then
    echo "post-build: $TARGET_DIR/lib/libc.so is missing (external toolchain not installed)" >&2
    exit 1
fi

ln -sfn libc.so "$TARGET_DIR/lib/ld-musl-dadao.so.1"

# /init (m23-userland-003): shipped by the board overlay; the boot initramfs
# mounts /proc, /sys, /dev and the tmpfs overlays on the read-only erofs root
# and /init verifies them before exec'ing the shell.  A missing or
# non-executable /init would be discovered only at boot (kernel panic), so the
# build fails here instead.
for path in init tmp var; do
    if [ ! -e "$TARGET_DIR/$path" ]; then
        echo "post-build: $TARGET_DIR/$path is missing (rootfs overlay not applied)" >&2
        exit 1
    fi
done
if [ ! -x "$TARGET_DIR/init" ]; then
    echo "post-build: $TARGET_DIR/init is not executable" >&2
    exit 1
fi

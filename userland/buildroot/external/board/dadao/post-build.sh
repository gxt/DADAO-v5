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

# /init is owned by m23-userland-003 (erofs + tmpfs overlay); this task only
# provides the busybox-init /etc pieces and leaves /init to that task.

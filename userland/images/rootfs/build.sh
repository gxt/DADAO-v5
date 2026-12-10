#!/bin/bash
# One command: Buildroot target -> rootfs.erofs + sd.img + manifest.json.
#
#   userland/images/rootfs/build.sh --busybox-src .work/private/<task>/source/busybox
#
# Optional:
#   --build-dir DIR     runtime build root (default .work/build/rootfs)
#   --jobs N            parallel jobs (default 32)
#   --skip-target       reuse <build-dir>/output/target (image only)
#   --check-repro       build a second clean tree and compare erofs + manifest
#   --kernel            also build the boot vmlinux (embedded boot initramfs)
#   --kernel-dir DIR    private kernel build dir (default <build-dir>/linux)
#
# Everything under --build-dir is runtime output; the committed sources are the
# recipes (userland/buildroot/external), the boot initramfs and image builders.
set -euo pipefail

ROOT=$(git rev-parse --show-toplevel)
cd "$ROOT"

BUILD=.work/build/rootfs
JOBS=${JOBS:-32}
BUSYBOX_SRC=${BUSYBOX_SRC:-.work/source/busybox}
BUILDROOT_SRC=""
DL_DIR=""
SKIP_TARGET=0
CHECK_REPRO=0
BUILD_KERNEL=0
KERNEL_DIR=""

usage() {
    sed -n '2,18p' "$0" | sed 's/^# \{0,1\}//'
}

while [ "$#" -gt 0 ]; do
    case "$1" in
        --build-dir) BUILD=$2; shift 2 ;;
        --jobs) JOBS=$2; shift 2 ;;
        --busybox-src) BUSYBOX_SRC=$2; shift 2 ;;
        --buildroot-src) BUILDROOT_SRC=$2; shift 2 ;;
        --dl-dir) DL_DIR=$2; shift 2 ;;
        --skip-target) SKIP_TARGET=1; shift ;;
        --check-repro) CHECK_REPRO=1; shift ;;
        --kernel) BUILD_KERNEL=1; shift ;;
        --kernel-dir) KERNEL_DIR=$2; shift 2 ;;
        -h|--help) usage; exit 0 ;;
        *) echo "build.sh: unknown argument: $1" >&2; usage >&2; exit 2 ;;
    esac
done

mkdir -p "$BUILD"

build_tree() { # build_tree <dir>
    local dir=$1
    if [ "$SKIP_TARGET" -eq 0 ]; then
        local extra=()
        [ -n "$BUILDROOT_SRC" ] && extra+=(--buildroot-src "$BUILDROOT_SRC")
        [ -n "$DL_DIR" ] && extra+=(--dl-dir "$DL_DIR")
        python3 userland/images/rootfs/build_rootfs.py \
            --build-dir "$dir" --busybox-src "$BUSYBOX_SRC" \
            --jobs "$JOBS" "${extra[@]}"
    fi
    python3 userland/images/rootfs/make_boot_initramfs.py \
        --out "$dir/boot-initramfs"
    python3 userland/images/rootfs/make_image.py \
        --target "$dir/output/target" \
        --mkfs-erofs "$dir/output/host/bin/mkfs.erofs" \
        --out "$dir/image"
}

echo "== rootfs image build ($BUILD) =="
build_tree "$BUILD"

if [ "$BUILD_KERNEL" -eq 1 ]; then
    KERNEL_DIR=${KERNEL_DIR:-$BUILD/linux}
    python3 userland/images/rootfs/build_boot_kernel.py \
        --build-dir "$KERNEL_DIR" \
        --cpio "$BUILD/boot-initramfs/initramfs.cpio" \
        --jobs "$JOBS"
fi

if [ "$CHECK_REPRO" -eq 1 ]; then
    REPRO="$BUILD-repro"
    echo "== reproducibility: second clean build ($REPRO) =="
    rm -rf "$REPRO"
    build_tree "$REPRO"
    if ! cmp "$BUILD/image/rootfs.erofs" "$REPRO/image/rootfs.erofs"; then
        echo "build.sh: FAIL: rootfs.erofs differs between clean builds" >&2
        exit 1
    fi
    if ! cmp "$BUILD/image/manifest.json" "$REPRO/image/manifest.json"; then
        echo "build.sh: FAIL: manifest.json differs between clean builds" >&2
        exit 1
    fi
    if ! cmp "$BUILD/boot-initramfs/initramfs.cpio" "$REPRO/boot-initramfs/initramfs.cpio"; then
        echo "build.sh: FAIL: boot initramfs differs between clean builds" >&2
        exit 1
    fi
    echo "build.sh: reproducibility OK (rootfs.erofs, manifest.json, boot initramfs)"
fi

echo "== products =="
echo "rootfs.erofs: $BUILD/image/rootfs.erofs"
echo "sd.img:       $BUILD/image/sd.img"
echo "manifest:     $BUILD/image/manifest.json"
echo "boot cpio:    $BUILD/boot-initramfs/initramfs.cpio"
if [ "$BUILD_KERNEL" -eq 1 ]; then
    echo "vmlinux:      ${KERNEL_DIR:-$BUILD/linux}/vmlinux"
fi
exit 0

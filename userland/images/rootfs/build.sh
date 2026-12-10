#!/bin/bash
# One command: Buildroot target -> rootfs.erofs + sd.img + manifest.json.
#
#   userland/images/rootfs/build.sh --busybox-src .work/private/<task>/source/busybox
#
# Optional:
#   --build-dir DIR     runtime build root (default .work/build/rootfs)
#   --out DIR           final product dir (default `paths.py images_dir` = .dadao/images)
#   --jobs N            parallel jobs (default 32)
#   --skip-target       reuse <build-dir>/output/target (image only)
#   --check-repro       build a second clean tree and compare erofs + manifest
#   --kernel            also build the boot vmlinux (embedded boot initramfs)
#   --kernel-dir DIR    private kernel build dir (default <build-dir>/linux)
#
# Everything under --build-dir is a runtime intermediate; only the five final
# products (rootfs.erofs, sd.img, manifest.json, initramfs.cpio, vmlinux) go to
# --out.  The committed sources are the recipes (userland/buildroot/external),
# the boot initramfs and image builders.
set -euo pipefail

ROOT=$(git rev-parse --show-toplevel)
cd "$ROOT"

BUILD=.work/build/rootfs
JOBS=${JOBS:-32}
BUSYBOX_SRC=${BUSYBOX_SRC:-.work/source/busybox}
IMAGES=$(python3 tools/infra/paths.py images_dir)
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
        --out) IMAGES=$2; shift 2 ;;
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

mkdir -p "$BUILD" "$IMAGES"

build_tree() { # build_tree <build-dir> <product-out>
    local dir=$1 out=$2
    if [ "$SKIP_TARGET" -eq 0 ]; then
        local extra=()
        [ -n "$BUILDROOT_SRC" ] && extra+=(--buildroot-src "$BUILDROOT_SRC")
        [ -n "$DL_DIR" ] && extra+=(--dl-dir "$DL_DIR")
        python3 userland/images/rootfs/build_rootfs.py \
            --build-dir "$dir" --busybox-src "$BUSYBOX_SRC" \
            --jobs "$JOBS" "${extra[@]}"
    fi
    # initramfs.cpio is a final product; its own manifest stays an intermediate.
    python3 userland/images/rootfs/make_boot_initramfs.py \
        --out "$out" --manifest "$dir/boot-initramfs/manifest.json"
    python3 userland/images/rootfs/make_image.py \
        --target "$dir/output/target" \
        --mkfs-erofs "$dir/output/host/bin/mkfs.erofs" \
        --out "$out" --log-dir "$dir/image-logs"
}

echo "== rootfs image build ($BUILD -> $IMAGES) =="
build_tree "$BUILD" "$IMAGES"

if [ "$BUILD_KERNEL" -eq 1 ]; then
    KERNEL_DIR=${KERNEL_DIR:-$BUILD/linux}
    python3 userland/images/rootfs/build_boot_kernel.py \
        --build-dir "$KERNEL_DIR" \
        --cpio "$IMAGES/initramfs.cpio" \
        --jobs "$JOBS" --out "$IMAGES"
fi

if [ "$CHECK_REPRO" -eq 1 ]; then
    REPRO="$BUILD-repro"
    echo "== reproducibility: second clean build ($REPRO) =="
    rm -rf "$REPRO"
    build_tree "$REPRO" "$REPRO/image"
    if ! cmp "$IMAGES/rootfs.erofs" "$REPRO/image/rootfs.erofs"; then
        echo "build.sh: FAIL: rootfs.erofs differs between clean builds" >&2
        exit 1
    fi
    if ! cmp "$IMAGES/manifest.json" "$REPRO/image/manifest.json"; then
        echo "build.sh: FAIL: manifest.json differs between clean builds" >&2
        exit 1
    fi
    if ! cmp "$IMAGES/initramfs.cpio" "$REPRO/image/initramfs.cpio"; then
        echo "build.sh: FAIL: boot initramfs differs between clean builds" >&2
        exit 1
    fi
    echo "build.sh: reproducibility OK (rootfs.erofs, manifest.json, boot initramfs)"
fi

echo "== products =="
echo "rootfs.erofs: $IMAGES/rootfs.erofs"
echo "sd.img:       $IMAGES/sd.img"
echo "manifest:     $IMAGES/manifest.json"
echo "boot cpio:    $IMAGES/initramfs.cpio"
if [ "$BUILD_KERNEL" -eq 1 ]; then
    echo "vmlinux:      $IMAGES/vmlinux"
fi
exit 0

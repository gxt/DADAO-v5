#!/usr/bin/env python3
"""Build the DADAO rootfs *boot* initramfs (`/init` = mount erofs, switch_root).

Why this exists (m23-userland-003): the DADAO kernel has no `root=` command
line -- the boot ABI carries no command line at all.  A rootfs that lives on a
block device therefore needs a tiny initramfs whose `/init` mounts the read-only
EROFS image from `/dev/dadao-blk0`, mounts proc/sys/dev and the /tmp, /var tmpfs
overlays on that image, and hands PID 1 to the image's own `/init`
(`userland/buildroot/external/board/dadao/rootfs-overlay/init`, which checks the
mounts and execs the shell).

The mounts happen here, before switch_root, because the kernel faults when PID 1
execs in the switched root after spawning a child (see the rootfs /init header
and README); the rootfs /init still owns the visible contract by asserting the
mount table.

The archive reuses the minifs image's building blocks (same `newc` writer, same
static busybox product, same `dev/console` node) so there is exactly one cpio
implementation in the tree.  It is a *separate* image: the minifs `/init`
(minimal shell console for kernel/ISA bring-up) must not grow an EROFS mount.

Determinism: `SOURCE_DATE_EPOCH=0`, mtime/uid/gid 0, lexicographic entry order,
4-byte alignment -- two runs in the same toolchain produce identical bytes.

Usage:
  python3 userland/images/rootfs/make_boot_initramfs.py --out DIR

Products under DIR: `initramfs.cpio` (the image) and `manifest.json`
(cpio sha256 + per-entry record; no timestamps, no host paths).

Exit status: 0 = built and self-checked; 1 = a check failed; 2 = setup error
(missing static busybox / applet drift -- never a silent downgrade).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[3]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from kernel.tools.linux import paths as linux_paths  # noqa: E402
from userland.images.minifs import make_initramfs as minifs  # noqa: E402

#: The boot initramfs only needs enough applets to mount the rootfs and hand
#: over.  The shell itself supplies the `[` test builtin.
APPLETS = ("mount", "sh", "sleep", "switch_root")

#: Hard cap, same 4 MiB contract as minifs: the static busybox (~2 MB)
#: dominates and a boot initramfs has no reason to grow.
BOOT_INITRAMFS_MAX_BYTES = 4 * 1024 * 1024

#: `/init` payload.  Every step that can fail prints the failing step and exits
#: non-zero, so a half-mounted rootfs cannot be mistaken for a booted system.
#:
#: The pseudo filesystems and the tmpfs overlays are mounted on the *new root*
#: here, before switch_root.  They are not mounted by the rootfs /init after the
#: switch because this kernel faults (PTWFAULT, ip=0) when PID 1 execs a new
#: image after a mount on the already-switched root (isolated by
#: m23-userland-003: mount then exec in the switched root fails, the same
#: sequence before switch_root works, and a child process exec'ing after the
#: mount also works).  The rootfs /init still checks every mount by type and
#: fails loudly if one is missing, so the contract stays with the image.
INIT_SCRIPT = (
    b"#!/bin/sh\n"
    b"# DADAO boot initramfs /init (m23-userland-003): mount the read-only\n"
    b"# EROFS rootfs from the cfx_blk block device, mount the pseudo filesystems\n"
    b"# and tmpfs overlays on it, then hand over to the rootfs /init.\n"
    b"export PATH=/bin\n"
    b"\n"
    b"fail() {\n"
    b"    echo \"DADAO boot initramfs: $*\" >&2\n"
    b"    exit 1\n"
    b"}\n"
    b"\n"
    b"mount -t proc proc /proc || fail \"mount /proc failed (rc=$?)\"\n"
    b"mount -t sysfs sysfs /sys || fail \"mount /sys failed (rc=$?)\"\n"
    b"# The kernel normally auto-mounts devtmpfs (CONFIG_DEVTMPFS_MOUNT); mount\n"
    b"# it here when the boot ABI did not leave device nodes behind.\n"
    b"[ -b /dev/null ] || mount -t devtmpfs devtmpfs /dev 2>/dev/null\n"
    b"\n"
    b"# The cfx_blk probe is synchronous, so the node is expected immediately;\n"
    b"# the bounded wait only covers a slower async probe and never hides a\n"
    b"# missing driver (10 s then a named failure).\n"
    b"i=0\n"
    b"while [ ! -b /dev/dadao-blk0 ]; do\n"
    b"    [ \"$i\" -ge 10 ] && fail \"/dev/dadao-blk0 not found (CONFIG_DADAO_BLK / cfx_blk backend?)\"\n"
    b"    sleep 1\n"
    b"    i=$((i + 1))\n"
    b"done\n"
    b"\n"
    b"# SD image layout (userland/images/rootfs/README.md): the EROFS filesystem\n"
    b"# starts at offset 0, so the whole block device is the filesystem.  A future\n"
    b"# reserved/partition area would be mounted through `losetup -o <offset>`\n"
    b"# here (CONFIG_BLK_DEV_LOOP=y).\n"
    b"mount -t erofs -o ro /dev/dadao-blk0 /newroot || fail \"mount erofs /dev/dadao-blk0 failed (rc=$?)\"\n"
    b"[ -x /newroot/init ] || fail \"rootfs /init missing on the erofs image\"\n"
    b"for d in proc sys dev tmp var; do\n"
    b"    [ -d \"/newroot/$d\" ] || fail \"rootfs mount point /$d missing on the erofs image\"\n"
    b"done\n"
    b"\n"
    b"mount -t proc proc /newroot/proc || fail \"mount rootfs /proc failed (rc=$?)\"\n"
    b"mount -t sysfs sysfs /newroot/sys || fail \"mount rootfs /sys failed (rc=$?)\"\n"
    b"mount -t devtmpfs devtmpfs /newroot/dev || fail \"mount rootfs /dev failed (rc=$?)\"\n"
    b"mount -t tmpfs -o mode=1777,nosuid,nodev tmpfs /newroot/tmp || fail \"mount /tmp tmpfs overlay failed (rc=$?)\"\n"
    b"mount -t tmpfs -o mode=0755,nosuid,nodev tmpfs /newroot/var || fail \"mount /var tmpfs overlay failed (rc=$?)\"\n"
    b"\n"
    b"echo \"DADAO boot initramfs: erofs read-only root + tmpfs /tmp,/var; switching root\"\n"
    b"exec switch_root /newroot /init\n"
)


class SetupError(RuntimeError):
    """A prerequisite is missing (exit 2)."""


class CheckError(RuntimeError):
    """A built artefact violates a required property (exit 1)."""


def _busybox_dir() -> Path:
    """`work_root/build/busybox` -- the static busybox product build root."""
    return linux_paths.linux_build_dir().parent / "busybox"


def busybox_product() -> Path:
    product = _busybox_dir() / "busybox"
    if not product.is_file():
        raise SetupError(f"{product} not found -- run 'make build-busybox' first")
    return product


def busybox_applets() -> set[str]:
    listing = _busybox_dir() / "applets.txt"
    if not listing.is_file():
        raise SetupError(f"{listing} not found -- run 'make build-busybox' first")
    names = {line.strip() for line in listing.read_text(encoding="utf-8").splitlines()
             if line.strip()}
    missing = [applet for applet in APPLETS if applet not in names]
    if missing:
        raise CheckError(
            f"built busybox is missing boot-initramfs applet(s) {missing}; "
            f"enable them in userland/busybox/config.min and rebuild")
    return names


def image_entries(busybox_bytes: bytes) -> list[minifs.Entry]:
    """The archive contents in lexicographic order (the minifs entry kinds)."""
    console_name, console_major, console_minor = minifs.CONSOLE_DEVICE
    items: list[minifs.Entry] = [
        minifs.Entry(".", minifs.MODE_DIR, "dir", b""),
        minifs.Entry("bin", minifs.MODE_DIR, "dir", b""),
        minifs.Entry("bin/busybox", minifs.MODE_FILE, "file", busybox_bytes),
        minifs.Entry("dev", minifs.MODE_DIR, "dir", b""),
        minifs.Entry(console_name, minifs.MODE_CHARDEV, "chardev", b"",
                     console_major, console_minor),
        minifs.Entry("init", minifs.MODE_FILE, "file", INIT_SCRIPT),
        minifs.Entry("newroot", minifs.MODE_DIR, "dir", b""),
        minifs.Entry("proc", minifs.MODE_DIR, "dir", b""),
        minifs.Entry("sys", minifs.MODE_DIR, "dir", b""),
    ]
    items.extend(minifs.Entry(f"bin/{applet}", minifs.MODE_SYMLINK, "symlink",
                              minifs.BUSYBOX_LINK.encode())
                 for applet in APPLETS)
    return sorted(items, key=lambda entry: entry.name)


def build_cpio(busybox_bytes: bytes) -> bytes:
    entries = image_entries(busybox_bytes)
    encoded = [
        minifs._newc_entry(entry.name, index + 1, entry.mode, entry.data,
                           nlink=(minifs._dir_nlink(entries, entry.name)
                                  if entry.kind == "dir" else 1),
                           mtime=0, rdevmajor=entry.rdevmajor,
                           rdevminor=entry.rdevminor)
        for index, entry in enumerate(entries)
    ]
    encoded.append(minifs._newc_entry(minifs.CPIO_TRAILER, 0, 0, b"", nlink=1,
                                      mtime=0))
    return b"".join(encoded)


def verify_archive(data: bytes, busybox_bytes: bytes) -> list[dict]:
    """Re-parse the produced bytes and assert the boot-initramfs contract."""
    entries = minifs.parse_newc(data)
    names = [entry["name"] for entry in entries]
    if names[-1] != minifs.CPIO_TRAILER:
        raise CheckError(f"last entry is not {minifs.CPIO_TRAILER!r}: {names[-1]!r}")
    if names[0] != ".":
        raise CheckError(f"first entry is not '.': {names[0]!r}")
    body = names[1:-1]
    if body != sorted(body):
        raise CheckError(f"entries are not lexicographically ordered: {body}")
    for entry in entries:
        if (entry["mtime"], entry["uid"], entry["gid"]) != (0, 0, 0):
            raise CheckError(
                f"entry {entry['name']!r} is not deterministic: "
                f"mtime={entry['mtime']} uid={entry['uid']} gid={entry['gid']}")

    expected = {
        ".": minifs.MODE_DIR, "bin": minifs.MODE_DIR,
        "bin/busybox": minifs.MODE_FILE,
        "dev": minifs.MODE_DIR,
        minifs.CONSOLE_DEVICE[0]: minifs.MODE_CHARDEV,
        "init": minifs.MODE_FILE, "newroot": minifs.MODE_DIR,
        "proc": minifs.MODE_DIR, "sys": minifs.MODE_DIR,
    }
    expected.update({f"bin/{applet}": minifs.MODE_SYMLINK for applet in APPLETS})
    present = {entry["name"]: entry for entry in entries[:-1]}
    missing = sorted(set(expected) - set(present))
    if missing:
        raise CheckError(f"image is missing entr(y/ies) {missing}")
    extra = sorted(set(present) - set(expected))
    if extra:
        raise CheckError(f"image has unplanned entr(y/ies) {extra}")
    for name, mode in expected.items():
        if present[name]["mode"] != mode:
            raise CheckError(f"entry {name!r} mode is {present[name]['mode']:o}, "
                             f"expected {mode:o}")
    console = present[minifs.CONSOLE_DEVICE[0]]
    if (console["rdevmajor"], console["rdevminor"]) != minifs.CONSOLE_DEVICE[1:]:
        raise CheckError(f"{minifs.CONSOLE_DEVICE[0]!r} has device "
                         f"{console['rdevmajor']}:{console['rdevminor']}, expected "
                         f"{minifs.CONSOLE_DEVICE[1]}:{minifs.CONSOLE_DEVICE[2]}")
    for applet in APPLETS:
        target = present[f"bin/{applet}"]["body"]
        if target != minifs.BUSYBOX_LINK.encode():
            raise CheckError(f"applet link bin/{applet} points at {target!r}")
    if present["init"]["body"] != INIT_SCRIPT:
        raise CheckError("/init differs from INIT_SCRIPT")
    if not INIT_SCRIPT.startswith(b"#!"):
        raise CheckError("/init is not a `#!` script")
    if present["bin/busybox"]["body"] != busybox_bytes:
        raise CheckError("/bin/busybox payload differs from the build product")
    return entries


def main() -> int:
    parser = argparse.ArgumentParser(description="build the rootfs boot initramfs")
    parser.add_argument("--out", required=True, metavar="DIR",
                        help="output directory for initramfs.cpio + manifest.json")
    parser.add_argument("--manifest", default=None, metavar="PATH",
                        help="manifest path (default <out>/manifest.json); pass a "
                             "path outside <out> when <out> also holds the "
                             "image manifest.json")
    args = parser.parse_args()

    try:
        busybox_applets()
        busybox_bytes = busybox_product().read_bytes()
        cpio = build_cpio(busybox_bytes)
        if len(cpio) > BOOT_INITRAMFS_MAX_BYTES:
            raise CheckError(f"boot initramfs {len(cpio)} B exceeds "
                             f"{BOOT_INITRAMFS_MAX_BYTES} B")
        entries = verify_archive(cpio, busybox_bytes)

        out = Path(args.out).resolve()
        out.mkdir(parents=True, exist_ok=True)
        cpio_path = out / "initramfs.cpio"
        cpio_path.write_bytes(cpio)
        if cpio_path.read_bytes() != cpio:
            raise CheckError(f"{cpio_path} does not round-trip")
        manifest = {
            "format": 1,
            "timestamps": "excluded",
            "kind": "rootfs-boot-initramfs",
            "cpio": {"size": len(cpio),
                     "sha256": hashlib.sha256(cpio).hexdigest()},
            "applets": sorted(APPLETS),
            "entries": [
                {"name": entry["name"], "mode": f"{entry['mode']:07o}",
                 "nlink": entry["nlink"],
                 "size": len(entry["body"]) if entry["mode"] == minifs.MODE_FILE else 0}
                for entry in entries[:-1]
            ],
        }
        manifest_path = Path(args.manifest) if args.manifest else out / "manifest.json"
        manifest_path.parent.mkdir(parents=True, exist_ok=True)
        manifest_path.write_text(
            json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(f"boot-initramfs: {cpio_path} ({len(cpio)} B, "
              f"{len(entries) - 1} entries)")
        return 0
    except SetupError as exc:
        print(f"make-boot-initramfs: SETUP ERROR: {exc}", file=sys.stderr)
        return 2
    except CheckError as exc:
        print(f"make-boot-initramfs: FAIL: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())

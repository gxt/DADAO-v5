#!/usr/bin/env python3
"""Turn a Buildroot ``output/target`` tree into the DADAO rootfs block image.

Products (all deterministic; the manifest is the record, never a host path):

  rootfs.erofs   the read-only EROFS filesystem (mkfs.erofs, all timestamps 0)
  sd.img         the raw SD image Vast boots: EROFS at offset 0, zero tail
                 padded to a 1 MiB multiple (the reserved growth area)
  manifest.json  image layout (offset / sizes / SHA-256 / mkfs.erofs version)
                 plus the per-file SHA-256 of every target path

Layout (also in userland/images/rootfs/README.md):

  [0, erofs_bytes)                  EROFS filesystem (offset 0: no partition
                                    table, no reserved boot area)
  [erofs_bytes, sd_total_bytes)     zero padding; reserved for a future
                                    overlay/data area.  A later boot/partition
                                    region moves the EROFS start and makes the
                                    boot initramfs use `losetup -o <offset>`.

The tool is Buildroot's host package (``BR2_PACKAGE_HOST_EROFS_UTILS``), so the
image never silently depends on a host ``mkfs.erofs``; the resolved version is
recorded in the manifest.

Usage:
  python3 userland/images/rootfs/make_image.py \
      --target .work/build/rootfs/output/target \
      --mkfs-erofs .work/build/rootfs/output/host/bin/mkfs.erofs
  # --out defaults to <images_dir> (.dadao/images)

Exit status: 0 = built and self-checked; 1 = a check failed; 2 = setup error.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_REPO = _HERE.parents[2]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))
sys.path.insert(0, str(_HERE))

from build_rootfs import build_manifest  # noqa: E402
from tools.infra import paths as install_paths  # noqa: E402

#: EROFS start inside sd.img.  0 = the whole block device is the filesystem
#: (no partition table, no FAT, no reserved area).  Kept as a named constant so
#: the layout is asserted against the manifest and the README, and so a future
#: boot area changes exactly one place.
EROFS_OFFSET = 0

#: sd.img growth granularity (tail zeros).  1 MiB keeps the image size stable
#: and leaves room for future data without rewriting the EROFS segment.
SD_ALIGN_BYTES = 1 << 20

#: cfx_blk reports 512-byte sectors; sd.img length must be a whole number.
SD_SECTOR_BYTES = 512

#: Fixed filesystem UUID: a random one would make every build differ.
EROFS_UUID = "dad0dad0-0000-4000-8000-000000000000"

#: EROFS block size.  The kernel accepts 512..PAGE_SIZE (64 KiB here); 4 KiB is
#: the mkfs default and the smallest unit the image needs.
EROFS_BLOCK_BYTES = 4096

#: Paths the image must contain (m23-userland-003 acceptance): the shell, the
#: dynamic loader named by PT_INTERP, and the rootfs /init.
REQUIRED_PATHS = ("bin/busybox", "lib/ld-musl-dadao.so.1", "init")

#: Buildroot's output/target sentinel; never part of a generated filesystem.
BUILDROOT_TARGET_MARKER = "THIS_IS_NOT_YOUR_ROOT_FILESYSTEM"


class SetupError(RuntimeError):
    """A prerequisite is missing (exit 2)."""


class CheckError(RuntimeError):
    """A built artefact violates a required property (exit 1)."""


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _run(cmd: list[str], *, log: Path) -> subprocess.CompletedProcess:
    proc = subprocess.run([str(part) for part in cmd], text=True,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    log.parent.mkdir(parents=True, exist_ok=True)
    log.write_text(proc.stdout, encoding="utf-8", errors="replace")
    if proc.returncode != 0:
        tail = "\n".join(proc.stdout.splitlines()[-20:])
        raise CheckError(f"command failed (rc={proc.returncode}): "
                         f"{' '.join(str(p) for p in cmd)}\n{tail}")
    return proc


def mkfs_version(mkfs_erofs: Path) -> str:
    proc = subprocess.run([str(mkfs_erofs), "--version"], text=True,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if proc.returncode != 0:
        raise SetupError(f"{mkfs_erofs} --version failed (rc={proc.returncode})")
    lines = [line.strip() for line in proc.stdout.splitlines() if line.strip()]
    if not lines:
        raise SetupError(f"{mkfs_erofs} --version printed nothing")
    # e.g. "mkfs.erofs (erofs-utils) 1.8.5"
    match = re.search(r"(\d+(?:\.\d+)+)", lines[0])
    if not match:
        raise SetupError(f"cannot parse mkfs.erofs version: {lines[0]!r}")
    return match.group(1)


def erofs_command(mkfs_erofs: Path, image: Path, target: Path) -> list[str]:
    return [
        str(mkfs_erofs),
        "--all-root",                 # uid/gid 0 for every entry
        "-T", "0",                    # every timestamp 0 (no build time)
        "-U", EROFS_UUID,             # fixed UUID (no randomness)
        "-b", str(EROFS_BLOCK_BYTES),
        # Buildroot marks output/target with this file until a filesystem image
        # is generated; it is build scaffolding, not rootfs content.
        f"--exclude-path={BUILDROOT_TARGET_MARKER}",
        str(image), str(target),
    ]


def check_target(target: Path) -> None:
    if not target.is_dir():
        raise SetupError(f"target tree not found: {target} "
                         f"(run userland/images/rootfs/build_rootfs.py first)")
    missing = [name for name in REQUIRED_PATHS if not (target / name).exists()]
    if missing:
        raise CheckError(f"target tree is missing required path(s): {missing}")


def build_image(target: Path, out: Path, mkfs_erofs: Path,
                log_dir: Path | None = None) -> dict:
    if not mkfs_erofs.is_file() or not os.access(mkfs_erofs, os.X_OK):
        raise SetupError(f"{mkfs_erofs} is not executable (Buildroot host package "
                         f"BR2_PACKAGE_HOST_EROFS_UTILS not built?)")
    check_target(target)
    out.mkdir(parents=True, exist_ok=True)
    logs = log_dir if log_dir is not None else out
    erofs = out / "rootfs.erofs"
    sd = out / "sd.img"
    for stale in (erofs, sd):
        if stale.exists():
            stale.unlink()

    cmd = erofs_command(mkfs_erofs, erofs, target)
    _run(cmd, log=logs / "mkfs-erofs.log")
    if not erofs.is_file():
        raise CheckError(f"mkfs.erofs did not produce {erofs}")
    erofs_bytes = erofs.stat().st_size
    if erofs_bytes <= 0:
        raise CheckError("rootfs.erofs is empty")

    # Integrity check with the same Buildroot host package (fsck.erofs reads
    # the on-disk structures; mkfs exit 0 alone would not do).
    fsck = mkfs_erofs.with_name("fsck.erofs")
    if fsck.is_file() and os.access(fsck, os.X_OK):
        _run([str(fsck), str(erofs)], log=logs / "fsck-erofs.log")
    else:
        raise SetupError(f"{fsck} is missing; Buildroot's host-erofs-utils "
                         f"must install fsck.erofs next to mkfs.erofs")

    # sd.img = EROFS at offset 0 + zero tail to the next SD_ALIGN_BYTES
    # multiple.  The tail is written explicitly (not a sparse hole) so the
    # bytes and the SHA-256 are the same on every filesystem.
    total = max(SD_ALIGN_BYTES, -(-erofs_bytes // SD_ALIGN_BYTES) * SD_ALIGN_BYTES)
    if total % SD_SECTOR_BYTES:
        raise CheckError(f"sd.img size {total} is not a multiple of "
                         f"{SD_SECTOR_BYTES}-byte sectors")
    payload = erofs.read_bytes()
    if EROFS_OFFSET:
        raise SetupError("EROFS_OFFSET != 0 needs the boot initramfs losetup path")
    with sd.open("wb") as stream:
        stream.write(b"\0" * EROFS_OFFSET)
        stream.write(payload)
        stream.write(b"\0" * (total - EROFS_OFFSET - len(payload)))
    sd_bytes = sd.stat().st_size
    if sd_bytes != total:
        raise CheckError(f"sd.img is {sd_bytes} B, expected {total} B")

    # Re-read both products and prove the embedded segment is the EROFS bytes.
    recorded = sd.read_bytes()
    if recorded[:EROFS_OFFSET] != b"\0" * EROFS_OFFSET:
        raise CheckError("sd.img reserved area is not zero")
    if recorded[EROFS_OFFSET:EROFS_OFFSET + erofs_bytes] != payload:
        raise CheckError("sd.img EROFS segment differs from rootfs.erofs")
    if recorded[EROFS_OFFSET + erofs_bytes:] != b"\0" * (total - EROFS_OFFSET - erofs_bytes):
        raise CheckError("sd.img tail is not zero padding")

    entries = [entry for entry in build_manifest(target)["entries"]
               if entry["path"] != BUILDROOT_TARGET_MARKER]
    return {
        "format": 2,
        "kind": "rootfs-erofs-image",
        "timestamps": "excluded",
        "image": {
            "erofs_offset": EROFS_OFFSET,
            "erofs_bytes": erofs_bytes,
            "erofs_block_size": EROFS_BLOCK_BYTES,
            "erofs_uuid": EROFS_UUID,
            "erofs_sha256": hashlib.sha256(payload).hexdigest(),
            "sd_total_bytes": sd_bytes,
            "sd_sector_bytes": SD_SECTOR_BYTES,
            "sd_total_sectors": sd_bytes // SD_SECTOR_BYTES,
            "sd_tail_bytes": total - EROFS_OFFSET - erofs_bytes,
            "sd_sha256": hashlib.sha256(recorded).hexdigest(),
            "mkfs_erofs": {
                "origin": "buildroot-2025.02 host-erofs-utils",
                "version": mkfs_version(mkfs_erofs),
                "flags": cmd[1:-2],
            },
            "excluded": [BUILDROOT_TARGET_MARKER],
        },
        "entries": entries,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="build rootfs.erofs, sd.img and manifest.json")
    parser.add_argument("--target", required=True,
                        help="Buildroot output/target directory")
    parser.add_argument("--out", default=None,
                        help="output directory (default: images_dir from "
                             "manifests/install-dirs.lock.toml via paths.py)")
    parser.add_argument("--log-dir", default=None,
                        help="mkfs/fsck log directory (default: <out>)")
    parser.add_argument("--mkfs-erofs", default=None,
                        help="mkfs.erofs path (default: <target>/../host/bin/mkfs.erofs)")
    parser.add_argument("--manifest", default=None,
                        help="manifest path (default <out>/manifest.json)")
    args = parser.parse_args()

    target = Path(args.target).resolve()
    out = Path(args.out).resolve() if args.out else install_paths.images_dir()
    log_dir = Path(args.log_dir).resolve() if args.log_dir else None
    mkfs = (Path(args.mkfs_erofs).resolve() if args.mkfs_erofs
            else target.parent / "host" / "bin" / "mkfs.erofs")
    manifest_path = Path(args.manifest) if args.manifest else out / "manifest.json"

    try:
        manifest = build_image(target, out, mkfs, log_dir)
        manifest_path.parent.mkdir(parents=True, exist_ok=True)
        manifest_path.write_text(
            json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        image = manifest["image"]
        print(f"rootfs.erofs: {out / 'rootfs.erofs'} "
              f"({image['erofs_bytes']} B, mkfs.erofs {image['mkfs_erofs']['version']})")
        print(f"sd.img:      {out / 'sd.img'} ({image['sd_total_bytes']} B, "
              f"{image['sd_total_sectors']} sectors, tail {image['sd_tail_bytes']} B)")
        print(f"manifest:    {manifest_path} ({len(manifest['entries'])} entries)")
        return 0
    except SetupError as exc:
        print(f"make-image: SETUP ERROR: {exc}", file=sys.stderr)
        return 2
    except CheckError as exc:
        print(f"make-image: FAIL: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())

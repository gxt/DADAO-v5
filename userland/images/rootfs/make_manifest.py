#!/usr/bin/env python3
"""Write (or compare) the per-file manifest of a Buildroot ``target`` tree.

The manifest is the rootfs's content record: one entry per path with its type,
mode and content SHA-256 (symlinks record their target).  Timestamps are
deliberately excluded -- the image recipes pin ``SOURCE_DATE_EPOCH=0`` and the
manifest must not turn a rebuild into a diff.

Usage:
    python3 make_manifest.py OUTPUT_TARGET [MANIFEST.json]
    python3 make_manifest.py --diff OLD.json NEW.json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from build_rootfs import build_manifest, manifest_diff, write_manifest  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("target", nargs="?", help="Buildroot output/target directory")
    parser.add_argument("manifest", nargs="?", help="manifest output path")
    parser.add_argument("--diff", nargs=2, metavar=("OLD", "NEW"),
                        help="compare two manifests")
    args = parser.parse_args()

    if args.diff:
        old = json.loads(Path(args.diff[0]).read_text(encoding="utf-8"))
        new = json.loads(Path(args.diff[1]).read_text(encoding="utf-8"))
        diff = manifest_diff(old, new)
        if diff:
            print("manifest diff: " + ", ".join(diff[:50]), file=sys.stderr)
            return 1
        print("manifest diff: none")
        return 0

    if not args.target:
        parser.error("target is required unless --diff is used")
    target = Path(args.target)
    if not target.is_dir():
        print(f"make-manifest: not a directory: {target}", file=sys.stderr)
        return 2
    out = Path(args.manifest) if args.manifest else target.parent / "manifest.json"
    manifest = write_manifest(target, out)
    print(f"manifest: {out} ({len(manifest['entries'])} entries)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Check check_syscall_abi.py's Linux-source-header fallback paths.

Case 1: no live Linux source tree, committed syscall.h patch present -- the
kernel routing width check must read the patch, report its origin, and exit
normally (no rc=2, no traceback).
Case 2: no live Linux source tree and no syscall.h patch -- the script must
print a clear error to stderr and exit 2 without an uncaught traceback.

Each case builds a throw-away repository root by copying the script and
contract and providing the committed patch trees, with no .work/source/linux.

Usage:
  check_syscall_abi_missing.py [--work-dir DIR] [--script PATH]
Exit code: 0 iff both cases behave as expected.
"""

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

_HERE = Path(__file__).resolve()
_REPO = _HERE.parents[4]
SCRIPT = _REPO / "sim" / "tools" / "qemu" / "check_syscall_abi.py"
CONTRACT = _REPO / "sdd" / "contracts" / "contract-syscall.md"
LINK_DIRS = (
    ("sim", "qemu"),
    ("sim", "gem5"),
    ("toolchain", "musl"),
)
KERNEL_PATCH = Path("arch/dadao/include/asm/syscall.h.patch")


def make_root(work: Path, script: Path, with_syscall_patch: bool) -> None:
    (work / "sim" / "tools" / "qemu").mkdir(parents=True)
    (work / "sdd" / "contracts").mkdir(parents=True)
    shutil.copyfile(script, work / "sim" / "tools" / "qemu" / SCRIPT.name)
    shutil.copyfile(CONTRACT, work / "sdd" / "contracts" / CONTRACT.name)
    for parts in LINK_DIRS:
        parent = work.joinpath(*parts[:-1])
        parent.mkdir(parents=True, exist_ok=True)
        (parent / parts[-1]).symlink_to(_REPO.joinpath(*parts))
    linux_patches = work / "kernel" / "linux" / "patches"
    if with_syscall_patch:
        (work / "kernel").mkdir(parents=True, exist_ok=True)
        (work / "kernel" / "linux").symlink_to(_REPO / "kernel" / "linux")
    else:
        shutil.copytree(_REPO / "kernel" / "linux" / "patches", linux_patches)
        (linux_patches / KERNEL_PATCH).unlink()


def run_case(work: Path):
    r = subprocess.run(
        [sys.executable, str(work / "sim" / "tools" / "qemu" / SCRIPT.name)],
        cwd=work, capture_output=True, text=True, timeout=60)
    return r.returncode, r.stdout, r.stderr


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work-dir", default=str(
        _REPO / ".work" / "test-artifacts" / "syscall-abi-missing"))
    ap.add_argument("--script", default=str(SCRIPT),
                    help="check_syscall_abi.py to exercise (default: repo copy)")
    args = ap.parse_args()

    script = Path(args.script).resolve()
    work = Path(args.work_dir).resolve()
    if work.exists():
        shutil.rmtree(work)

    root_patch = work / "patch-fallback"
    make_root(root_patch, script, with_syscall_patch=True)
    rc1, out1, err1 = run_case(root_patch)
    has_patch_origin = "# kernel width header: patch" in out1
    has_width_pass = ("[PASS] kernel routing: the entry's width constant is 6"
                      in out1)
    tb1 = "Traceback (most recent call last)" in (out1 + err1)
    no_missing_error = "Linux source header not found" not in (out1 + err1)
    ok1 = (rc1 == 0 and has_patch_origin and has_width_pass
           and no_missing_error and not tb1)
    print("case1 rc=%d patch_origin=%s width_pass=%s missing_error=%s "
          "traceback=%s" % (rc1, has_patch_origin, has_width_pass,
                            not no_missing_error, tb1))
    for line in (out1 + err1).splitlines():
        if ("ERROR" in line or "Traceback" in line
                or "kernel width header" in line
                or "width constant" in line):
            print("  " + line)
    print("[%s] syscall_abi_patch_fallback: rc=%d patch_origin=%s "
          "width_pass=%s traceback=%s" % (
              "PASS" if ok1 else "FAIL", rc1, has_patch_origin,
              has_width_pass, tb1))

    root_missing = work / "both-missing"
    make_root(root_missing, script, with_syscall_patch=False)
    rc2, out2, err2 = run_case(root_missing)
    combined2 = out2 + err2
    clear_error = "Linux source header not found" in err2
    tb2 = "Traceback (most recent call last)" in combined2
    ok2 = rc2 == 2 and clear_error and not tb2
    print("case2 rc=%d clear_error=%s traceback=%s" % (rc2, clear_error, tb2))
    for line in combined2.splitlines():
        if ("ERROR" in line or "Traceback" in line
                or "FileNotFoundError" in line):
            print("  " + line)
    print("[%s] syscall_abi_missing: rc=%d clear_error=%s traceback=%s" % (
        "PASS" if ok2 else "FAIL", rc2, clear_error, tb2))

    return 0 if (ok1 and ok2) else 1


if __name__ == "__main__":
    sys.exit(main())

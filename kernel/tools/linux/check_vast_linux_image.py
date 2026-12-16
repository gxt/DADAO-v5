#!/usr/bin/env python3
"""check_vast_linux_image.py — run the Vast Linux image on QEMU and gem5.

Uses the same vmlinux + external minifs initramfs on both engines (Kaiwu-Vast
K0 BootROM, semihosting console) and feeds one fixed shell script.  Checks the
post-`Run /init as init process` console region is byte-identical between QEMU
and gem5 (the pre-init kernel log may differ in free-memory bookkeeping), the
guest exit code equals the script's `exit N`, and the /init marker, prompt and
script output are present.  The expected /init marker / prompt / exec line are
derived from `userland/images/minifs/make_initramfs.py`.

Usage:
  python3 kernel/tools/linux/check_vast_linux_image.py \
      --vmlinux PATH --initramfs PATH --work-dir DIR \
      [--command 'echo DADAO-VAST-LINUX-OK; exit 7'] \
      [--expect-exit 7] [--expect-contains TOKEN ...] [--skip-gem5]

Exit status: 0 = both engines pass; 1 = a check fails; 2 = setup missing.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[3]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from userland.images.minifs import make_initramfs as initramfs  # noqa: E402

DEFAULT_BOOTROM = _REPO_ROOT / ".dadao/tests/bootrom/step5/bootrom_vast_linux.bin"
DEFAULT_GEM5 = _REPO_ROOT / ".work/source/gem5/build/DADAO/gem5.opt"
DEFAULT_GEM5_CONFIG = _REPO_ROOT / ".work/source/gem5/configs/dadao/fs.py"
DEFAULT_COMMAND = "echo DADAO-VAST-LINUX-OK; exit 7"
INIT_BOUNDARY = b"Run /init as init process"
DEFAULT_MAX_TICKS = 260_000_000_000
SETUP_PATCH = _REPO_ROOT / "kernel/linux/patches/arch/dadao/kernel/setup.c.patch"


class CheckError(Exception):
    """A setup/product problem (exit 2)."""


def _qemu_bin() -> Path:
    from kernel.tools.linux import paths as linux_paths
    return linux_paths.toolchain_bin() / "qemu-system-dadao"


EXIT_RE = re.compile(r"(?:^|[;\n])\s*exit(?:\s+(\d+))?\s*$")


def _script_text(command: str) -> str:
    text = command if command.endswith("\n") else command + "\n"
    if not EXIT_RE.search(text.rstrip("\n")):
        text += "exit\n"
    return text


def _expected_exit(command: str, explicit: int | None) -> int:
    if explicit is not None:
        return explicit
    matches = [m for m in EXIT_RE.finditer(command) if m.group(1) is not None]
    return int(matches[-1].group(1)) if matches else 0


def run_qemu(args, vmlinux: Path, cpio: Path, script: str) -> dict:
    qemu = _qemu_bin()
    if not os.access(qemu, os.X_OK):
        raise CheckError(f"missing qemu-system-dadao: {qemu}")
    work = Path(args.work_dir) / "qemu"
    work.mkdir(parents=True, exist_ok=True)
    out_path = work / "console.out"
    err_path = work / "console.err"
    cmd = [
        str(qemu),
        "-machine", f"kaiwu-vast,bootrom-image={args.bootrom}",
        "-display", "none", "-serial", "none",
        "-chardev", "stdio,id=semi",
        "-semihosting-config", "enable=on,target=native,chardev=semi",
        "-kernel", str(vmlinux), "-initrd", str(cpio),
    ]
    with out_path.open("wb") as fout, err_path.open("wb") as ferr:
        try:
            proc = subprocess.run(cmd, input=script.encode(), cwd=str(_REPO_ROOT),
                                  stdout=fout, stderr=ferr,
                                  timeout=args.qemu_timeout)
            rc = proc.returncode
        except subprocess.TimeoutExpired:
            rc = 124
    return {"engine": "qemu", "rc": rc, "console": out_path.read_bytes(),
            "stderr": err_path.read_bytes(), "log_dir": str(work),
            "wall_timeout": args.qemu_timeout}


def run_gem5(args, vmlinux: Path, cpio: Path, script: str) -> dict:
    gem5 = Path(args.gem5)
    config = Path(args.gem5_config)
    if not os.access(gem5, os.X_OK):
        raise CheckError(f"missing gem5 binary: {gem5}")
    if not config.is_file():
        raise CheckError(f"missing gem5 config: {config}")
    work = Path(args.work_dir) / "gem5"
    work.mkdir(parents=True, exist_ok=True)
    outdir = work / "outdir"
    outdir.mkdir(parents=True, exist_ok=True)
    console = work / "console.out"
    if console.exists():
        console.unlink()
    log = work / "gem5.log"
    cmd = [
        str(gem5), f"--outdir={outdir}", "-d", str(outdir), str(config),
        "--profile", "vast", "--cpu-type", "atomic",
        "--bootrom", str(args.bootrom), "--kernel", str(vmlinux),
        "--initrd", str(cpio), "--semihost", "on",
        "--console-out", str(console),
        "--max-ticks", str(args.max_ticks),
    ]
    with log.open("wb") as flog:
        try:
            proc = subprocess.run(cmd, input=script.encode(), cwd=str(_REPO_ROOT),
                                  stdout=flog, stderr=flog,
                                  timeout=args.gem5_timeout)
            rc = proc.returncode
        except subprocess.TimeoutExpired:
            rc = 124
    output = console.read_bytes() if console.is_file() else b""
    return {"engine": "gem5", "rc": rc, "console": output,
            "stderr": log.read_bytes(), "log_dir": str(work),
            "wall_timeout": args.gem5_timeout}


def post_init(console: bytes) -> bytes | None:
    if INIT_BOUNDARY not in console:
        return None
    return console.split(INIT_BOUNDARY, 1)[1]


def init_contract() -> dict[str, bytes]:
    script = initramfs.INIT_SCRIPT
    marker = re.search(rb'^echo "([^"]+)"$', script, re.MULTILINE)
    prompt = re.search(rb"^PS1='([^']*)'$", script, re.MULTILINE)
    exec_line = re.search(rb"^(exec \S+)$", script, re.MULTILINE)
    return {
        "script": script,
        "marker": marker.group(1) if marker else b"",
        "prompt": prompt.group(1) if prompt else b"",
        "exec": exec_line.group(1) if exec_line else b"",
    }


def expected_initramfs_format_code() -> int:
    text = SETUP_PATCH.read_text(encoding="utf-8")
    match = re.search(r"^\+#define\s+FAIL_INITRAMFS_FORMAT\s+(0x[0-9a-fA-F]+)",
                      text, re.M)
    if not match:
        raise CheckError("FAIL_INITRAMFS_FORMAT not found in setup.c patch")
    return int(match.group(1), 16)


def run_negative_truncated(args, vmlinux: Path, cpio: Path) -> tuple[list, dict]:
    """QEMU with a truncated external initramfs: kernel must reject it."""
    qemu = _qemu_bin()
    if not os.access(qemu, os.X_OK):
        raise CheckError(f"missing qemu-system-dadao: {qemu}")
    work = Path(args.work_dir) / "qemu-truncated"
    work.mkdir(parents=True, exist_ok=True)
    data = cpio.read_bytes()
    truncated = data[:max(1, len(data) - 24)]
    trunc_path = work / "truncated.cpio"
    trunc_path.write_bytes(truncated)
    out_path = work / "console.out"
    err_path = work / "console.err"
    cmd = [
        str(qemu),
        "-machine", f"kaiwu-vast,bootrom-image={args.bootrom}",
        "-display", "none", "-serial", "none",
        "-chardev", "stdio,id=semi",
        "-semihosting-config", "enable=on,target=native,chardev=semi",
        "-kernel", str(vmlinux), "-initrd", str(trunc_path),
    ]
    with out_path.open("wb") as fout, err_path.open("wb") as ferr:
        try:
            proc = subprocess.run(cmd, input=b"", cwd=str(_REPO_ROOT),
                                  stdout=fout, stderr=ferr,
                                  timeout=args.qemu_timeout)
            rc = proc.returncode
        except subprocess.TimeoutExpired:
            rc = 124
    console = out_path.read_bytes() + err_path.read_bytes()
    want = expected_initramfs_format_code()
    checks = [
        (rc == want, "qemu truncated initramfs: failure code", want, rc),
        (b"bootinfo invalid: initramfs" in console,
         "qemu truncated initramfs: kernel names the invalid initramfs", True,
         b"bootinfo invalid: initramfs" in console),
        (b"Run /init as init process" not in console,
         "qemu truncated initramfs: /init never runs", True,
         b"Run /init as init process" not in console),
    ]
    record = {
        "engine": "qemu-truncated", "rc": rc, "expected_rc": want,
        "console_hex": console.hex(), "truncated_size": len(truncated),
        "original_size": len(data),
    }
    (work / "record.json").write_text(json.dumps(record, indent=2) + "\n")
    return checks, record


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--vmlinux", required=True)
    ap.add_argument("--initramfs", required=True)
    ap.add_argument("--bootrom", default=str(DEFAULT_BOOTROM))
    ap.add_argument("--gem5", default=str(DEFAULT_GEM5))
    ap.add_argument("--gem5-config", default=str(DEFAULT_GEM5_CONFIG))
    ap.add_argument("--work-dir", required=True)
    ap.add_argument("--command", default=DEFAULT_COMMAND)
    ap.add_argument("--expect-exit", type=int, default=None)
    ap.add_argument("--expect-contains", action="append", default=[])
    ap.add_argument("--skip-gem5", action="store_true")
    ap.add_argument("--qemu-timeout", type=int, default=180)
    ap.add_argument("--gem5-timeout", type=int, default=900)
    ap.add_argument("--max-ticks", type=int, default=DEFAULT_MAX_TICKS)
    ap.add_argument("--skip-negative", action="store_true")
    args = ap.parse_args()

    vmlinux = Path(args.vmlinux)
    cpio = Path(args.initramfs)
    bootrom = Path(args.bootrom)
    for path, what in ((vmlinux, "vmlinux"), (cpio, "initramfs"),
                       (bootrom, "Linux BootROM")):
        if not path.is_file():
            print(f"check_vast_linux_image: missing {what}: {path}",
                  file=sys.stderr)
            return 2
    work = Path(args.work_dir)
    work.mkdir(parents=True, exist_ok=True)
    script = _script_text(args.command)
    want_rc = _expected_exit(args.command, args.expect_exit)
    contract = init_contract()
    if not contract["marker"] or not contract["prompt"] or not contract["exec"]:
        print("check_vast_linux_image: cannot derive /init contract", file=sys.stderr)
        return 2
    tokens: list[bytes] = []
    for token in ([b"DADAO initramfs: /init -> busybox sh",
                   contract["marker"], contract["prompt"]]
                  + [t.encode() for t in args.expect_contains]
                  + [line.encode() for line in script.splitlines()
                     if line.strip().startswith("echo ")]):
        if token not in tokens:
            tokens.append(token)
    checks: list[tuple[bool, str, object, object]] = []

    results = []
    engines = ["qemu"] + ([] if args.skip_gem5 else ["gem5"])
    try:
        for engine in engines:
            res = run_qemu(args, vmlinux, cpio, script) if engine == "qemu" \
                else run_gem5(args, vmlinux, cpio, script)
            results.append(res)
            console = res["console"]
            region = post_init(console)
            checks.append((res["rc"] == want_rc,
                           f"{engine}: guest exit code", want_rc, res["rc"]))
            checks.append((region is not None,
                           f"{engine}: /init boundary present", True,
                           region is not None))
            for token in tokens:
                checks.append((token in console,
                               f"{engine}: console contains {token.decode(errors='replace')!r}",
                               True, token in console))
            res["post_init"] = region or b""
            (Path(res["log_dir"]) / "record.json").write_text(json.dumps({
                "engine": engine, "rc": res["rc"],
                "console_sha256": hashlib.sha256(console).hexdigest(),
                "console_size": len(console),
                "post_init_hex": res["post_init"].hex(),
            }, indent=2) + "\n")
        if not args.skip_gem5 and len(results) == 2:
            q, g = results[0], results[1]
            checks.append((q["post_init"] != b"",
                           "qemu post-init region non-empty", True,
                           len(q["post_init"])))
            checks.append((q["post_init"] == g["post_init"],
                           "qemu == gem5 post-/init console bytes", True,
                           (q["post_init"] == g["post_init"])))
        negative_record = None
        if not args.skip_negative:
            neg_checks, negative_record = run_negative_truncated(args, vmlinux, cpio)
            checks.extend(neg_checks)
    except CheckError as exc:
        print(f"check_vast_linux_image: SETUP ERROR: {exc}", file=sys.stderr)
        return 2

    failed = 0
    for ok, name, want, got in checks:
        print(f"  [{'PASS' if ok else 'FAIL'}] {name} | expected={want!r} "
              f"actual={got!r}")
        if not ok:
            failed += 1
    summary = {
        "command": args.command,
        "expect_exit": want_rc,
        "script_hex": script.encode().hex(),
        "engines": [{
            "engine": r["engine"], "rc": r["rc"],
            "post_init_hex": r["post_init"].hex(),
        } for r in results],
        "negative": negative_record,
        "checks": [{"name": n, "ok": ok} for ok, n, _w, _g in checks],
    }
    (work / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(f"check_vast_linux_image: {len(checks) - failed}/{len(checks)} "
          f"checks passed, {failed} failed")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())

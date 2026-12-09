#!/usr/bin/env python3
"""gem5 FS probe for m23-gem5-002: cfx_blk (cfxha 33) block device.

Criterion source (expectations derived from the documents, never from the gem5
implementation):

  * spec/DADAO-12-SEE-主管系统运行环境.md §4.12 (cfx_blk): cg8 INFO geometry,
    cg15 command/DMA/status (BUSY/DONE/ERROR, err_code two one-hot segments),
    cg16 completion interrupt (mask/pending/ack), INFO/READ/WRITE/FLUSH,
    BUSY ignores cg15 writes, and the START-time request-error judgement order.
  * spec/Kaiwu-测试机运行环境.md §3/§4.4 + DADAO-12 §5.4 Tiny exception:
    cfx33 register access => CFXREG; trap/escape to an allocated-but-
    unimplemented cfx => ILLI; reserved 34 => ILLI.

The nine guest bodies are **the same** as the QEMU reference probe
(`tools/testcases/arch/min_rom_probe_m23qemu001.py`): this driver reuses its
case builders unchanged and only swaps the launch path from QEMU to the gem5 FS
config (`configs/dadao/fs.py`, `--profile vast|tiny`, `--sd-image`).  Running the
identical guest image on both engines is the cross-platform parity evidence.

Usage:
  check_cfx_blk_m23gem5002.py [--gem5 PATH] [--gem5-config PATH]
      [--work-dir DIR] [--timeout N] [--only NAME] [--list]

Exit code: 0 iff every requested case passed.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import tempfile
from pathlib import Path

_HERE = Path(__file__).resolve()
_REPO = _HERE.parents[2]

for _sub in (("tools", "testcases", "lib"), ("tools", "testcases", "arch"),
             ("tools", "infra"), ("tests", "shared"), ("tests", "arch")):
    _p = str(_REPO / Path(*_sub))
    if _p not in sys.path:
        sys.path.insert(0, _p)

# The shared prelude is Vast-only; pin the profile before importing it.
os.environ["DADAO_TEST_PROFILE"] = "vast"
import min_rom_probe_m23qemu001 as probe  # noqa: E402

GEM5_DEFAULT = _REPO / ".work/source/gem5/build/DADAO/gem5.opt"
CONFIG_DEFAULT = _REPO / ".work/source/gem5/configs/dadao/fs.py"
TIMEOUT = 300


def run_case(item, gem5, config, root, timeout):
    name, _desc, machine, need_blob, need_drive, fn = item
    rom = fn()
    wd = root / name
    wd.mkdir(parents=True, exist_ok=True)
    romp = wd / "rom.bin"
    romp.write_bytes(rom)
    outdir = wd / "gem5-out"
    outdir.mkdir(exist_ok=True)

    cmd = [str(gem5), "--outdir", str(outdir), str(config),
           "--profile", machine, "--bootrom", str(romp), "--semihost", "on"]
    if need_blob:
        kp = wd / "kernel.bin"
        kp.write_bytes(probe.build_kernel_blob())
        cmd += ["--kernel", str(kp)]
    if need_drive:
        img = wd / "disk.img"
        img.write_bytes(probe.build_image())
        cmd += ["--sd-image", str(img)]
    if machine == "tiny":
        kp = wd / "tiny_kernel.bin"
        kp.write_bytes(b"\x00" * 16)
        cmd += ["--kernel", str(kp)]

    try:
        res = subprocess.run(cmd, cwd=str(_REPO), timeout=timeout,
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                             text=True)
        rc = res.returncode & 0xFF
        log = (res.stdout or "") + (res.stderr or "")
    except subprocess.TimeoutExpired:
        return False, "TIMEOUT", None

    if name == "write_then_read" and rc == 0:
        img = (wd / "disk.img").read_bytes()
        if img[9 * probe.SECTOR:10 * probe.SECTOR] != probe.pattern_write():
            return False, "host image sector 9 mismatch", rc
        if img[0:probe.SECTOR] != probe.pattern_sector(0):
            return False, "host image sector 0 changed", rc
    if rc != 0:
        return False, "exit=0x%02x log=%s" % (rc, log[-400:].replace("\n", " ")), rc
    return True, "ok", rc


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--gem5", default=str(GEM5_DEFAULT))
    ap.add_argument("--gem5-config", default=str(CONFIG_DEFAULT))
    ap.add_argument("--work-dir", default=None)
    ap.add_argument("--timeout", type=int, default=TIMEOUT)
    ap.add_argument("--only", default=None)
    ap.add_argument("--list", action="store_true")
    args = ap.parse_args()

    if args.list:
        for name, desc, machine, _, _, _ in probe.CASES:
            print("%-22s [%s] %s" % (name, machine, desc))
        return 0

    gem5 = Path(args.gem5)
    config = Path(args.gem5_config)
    for path, what in ((gem5, "gem5.opt"), (config, "fs.py")):
        if not Path(path).is_file():
            print("[FAIL] missing %s: %s" % (what, path))
            return 2

    selected = [c for c in probe.CASES
                if args.only is None or c[0] == args.only]
    if not selected:
        print("[FAIL] no case named %r" % args.only)
        return 1

    work_root = Path(args.work_dir) if args.work_dir else \
        Path(tempfile.mkdtemp(prefix="m23-gem5-002-"))

    bad = 0
    for item in selected:
        ok, msg, rc = run_case(item, gem5, config, work_root, args.timeout)
        print("%s %s: %s" % ("[PASS]" if ok else "[FAIL]", item[0], msg))
        if not ok:
            bad += 1
    print("m23-gem5-002 gem5 probe: %d/%d passed"
          % (len(selected) - bad, len(selected)))
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())

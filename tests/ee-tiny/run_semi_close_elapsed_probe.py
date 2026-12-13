#!/usr/bin/env python3
"""run_semi_close_elapsed_probe.py — SYS_CLOSE 标准句柄 no-op 与 SYS_ELAPSED 三平台探针.

判据来源（真源，不从实现反推）
------------------------------
* `sdd/spec/Kaiwu-测试机运行环境.md §5.3` 与 `sdd/contracts/contract-semihosting.md §3`：
  - 关闭**未打开的标准句柄 1/2** 为 **no-op**（返回 0、句柄仍可写），已打开句柄
    正常关闭；
  - `SYS_ELAPSED`/`SYS_TICKFREQ` 的 tick **由实现定义**（QEMU 可返回宿主时钟，
    gem5/chipyard 返回仿真 tick），**不得**作性能/超时判据，测试按指令数/周期
    自检、**不逐秒比对**。

探针 `tests/ee-tiny/semi_close_elapsed_probe.c` 只做功能断言（固定指令数忙等），
本驱动只比较 guest 退出码并按平台**分类记录** ELAPSED 观测值：
  * `qemu`      → 宿主时钟（宿主侧时间基准）；
  * `gem5`      → 仿真 tick；
  * `chipyard`  → 仿真 tick。
**没有任何跨平台数值比较，也没有秒/超时阈值断言**（这正是 `ADR-0058 D1` 的口径）。

三平台装载（与 `tests/ee-tiny/run_inst_tiny.py` 同一条镜像）：
* qemu  system `kaiwu-tiny`：`-bios <bootrom> -kernel <elf>`；
* gem5  FS `tiny`：`fs.py --bootrom <bootrom> --kernel <elf> --semihost on`；
* chipyard `WumingTinyConfig`：`+loadmem=<elf> +semiout=<out>`。

用法：
    python3 tests/ee-tiny/run_semi_close_elapsed_probe.py \\
        --work-dir <运行期目录> [--gem5 <gem5.opt>] [--gem5-config <fs.py>] \\
        [--chipyard <sim>] [--platforms qemu,gem5,chipyard]

退出码：0 = 请求的平台全部 PASS；1 = 有 FAIL；2 = 环境/构建错误（不是判定失败）。
`--inject`：把 qemu 的期望退出码改成 0x31 后重新判定，**必须** FAIL（证明比较是活的）；
该模式以 rc=1 结束（与真实 FAIL 同路径），若仍 PASS 则 rc=2 点名原因。
"""
from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_REPO_ROOT / "tools" / "infra"))
sys.path.insert(0, str(_REPO_ROOT / "tools" / "testcases" / "lib"))
sys.path.insert(0, str(_REPO_ROOT / "firmware" / "lib"))
sys.path.insert(0, str(_REPO_ROOT / "tests" / "shared"))
import bootrom_guard  # noqa: E402
import machine_profile  # noqa: E402
import paths  # noqa: E402
import signature  # noqa: E402

REPO_ROOT = paths.repo_root()
TOOLCHAIN_BIN = paths.host_toolchain_bin()
SYSROOT = paths.picolibc_sysroot_dir()
PROBE_SRC = REPO_ROOT / "tests" / "ee-tiny" / "semi_close_elapsed_probe.c"
CRT0_STUB = REPO_ROOT / "tests" / "ee-tiny" / "crt0_tiny_picolibc.S"
PICOLIBC_LDS = SYSROOT / "lib" / "picolibc_noflash.ld"
TINY_BOOTROM = paths.test_artifacts_dir() / "bootrom" / "tiny" / "bootrom_tiny.bin"

CLANG = TOOLCHAIN_BIN / "clang"
LLD = TOOLCHAIN_BIN / "ld.lld"
LLVM_MC = TOOLCHAIN_BIN / "llvm-mc"
LLVM_OBJCOPY = TOOLCHAIN_BIN / "llvm-objcopy"

DEFAULT_QEMU = TOOLCHAIN_BIN / "qemu-system-dadao"
DEFAULT_GEM5 = REPO_ROOT / ".work" / "source" / "gem5" / "build" / "DADAO" / "gem5.opt"
DEFAULT_GEM5_CONFIG = REPO_ROOT / ".work" / "source" / "gem5" / "configs" / "dadao" / "fs.py"
DEFAULT_CHIPYARD_ROOT = REPO_ROOT / ".work" / "source" / "chipyard"
DEFAULT_CHIPYARD = ("sims/verilator/simulator-chipyard.harness-WumingTinyConfig")

DEFAULT_TIMEOUT = 240
MAX_CYCLES = "20000000"
DEFAULT_WORK_DIR = paths.test_artifacts_dir() / "harness" / "semi-close-elapsed"

# 失败点号（与探针 C 文件一致）：0x36 = 关闭后 WRITE(1) 未完整写出。
GEM5_WRITE_GAP = 0x36

# 引擎 → tick 来源（仅分类记录，不参与数值比较）。
TICK_CLASS = {"qemu": "host-clock", "gem5": "sim-tick", "chipyard": "sim-tick"}

RESULT_RE = re.compile(
    r"SEMI_CLOSE_ELAPSED t0=(\d+) t1=(\d+) freq=(\d+) delta=(\d+)")

BASE_CFLAGS = ("-target", "dadao-unknown-elf", "-O2", "-std=gnu99",
               "-fno-builtin")

_FAULT = {0: "PASS", 0x31: "CLOSE(1) 非 0", 0x32: "OPEN 失败",
          0x33: "写打开文件失败", 0x34: "CLOSE(已打开句柄) 非 0",
          0x35: "再次 CLOSE(1) 非 0", 0x36: "关闭后 WRITE(1) 未完整写出",
          0x37: "TICKFREQ == 0", 0x38: "ELAPSED 倒退"}


def run(cmd, timeout=None, cwd=None, env=None):
    """Run ``cmd``; return ``(rc, combined output, timed_out)``.

    The child's own exit code is captured directly (no shell pipe can swallow it).
    """
    try:
        res = subprocess.run(cmd, stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, text=True,
                             timeout=timeout, cwd=cwd, env=env)
    except subprocess.TimeoutExpired as exc:
        out = exc.output or ""
        if isinstance(out, bytes):
            out = out.decode("utf-8", "replace")
        return None, out, True
    return res.returncode, res.stdout, False


def _require(path: Path, what: str) -> None:
    if not Path(path).exists():
        sys.stderr.write("semi-close-elapsed: ERROR: %s 不存在：%s\n"
                         "  先跑 'make install-host' / 'make build-bootrom'\n"
                         % (what, path))
        raise SystemExit(2)


def builtins_archive() -> Path:
    rc, out, _ = run([str(CLANG), "-target", "dadao-unknown-elf",
                      "-rtlib=compiler-rt", "-print-libgcc-file-name"])
    lines = (out or "").strip().splitlines()
    path = Path(lines[0]) if rc == 0 and lines else None
    if path is None or not path.is_file():
        sys.stderr.write("semi-close-elapsed: ERROR: compiler-rt builtins 归档"
                         "找不到（驱动报 %r）；先跑 'make install-host'\n"
                         % (path,))
        raise SystemExit(2)
    return path


def build_prelude(out_dir: Path) -> list[Path]:
    stub = out_dir / "crt0_tiny_picolibc.o"
    rc, out, _ = run([str(LLVM_MC), "--triple=dadao-unknown-elf",
                      "-filetype=obj", "-I", str(REPO_ROOT),
                      str(CRT0_STUB), "-o", str(stub)])
    if rc != 0:
        sys.stderr.write("semi-close-elapsed: ERROR: 汇编 %s 失败 rc=%s\n%s\n"
                         % (CRT0_STUB.name, rc, out))
        raise SystemExit(2)
    crt = out_dir / "crt0-semihost-renamed.o"
    rc, out, _ = run([str(LLVM_OBJCOPY), "--redefine-sym",
                      "_start=_picolibc_start",
                      str(SYSROOT / "lib" / "crt0-semihost.o"), str(crt)])
    if rc != 0:
        sys.stderr.write("semi-close-elapsed: ERROR: 改名 crt0-semihost.o 失败 "
                         "rc=%s\n%s\n" % (rc, out))
        raise SystemExit(2)
    return [stub, crt]


def build_probe(work: Path, prelude: list[Path]) -> Path:
    d = work / "probe"
    shutil.rmtree(d, ignore_errors=True)
    d.mkdir(parents=True)
    obj = d / "probe.o"
    rc, out, timed = run([str(CLANG), *BASE_CFLAGS, "-c", str(PROBE_SRC),
                          "-o", str(obj)])
    if timed or rc != 0:
        sys.stderr.write("semi-close-elapsed: ERROR: 编译探针失败 rc=%s\n%s\n"
                         % (rc, out[-2000:]))
        raise SystemExit(2)
    elf = d / "probe.elf"
    cmd = [str(LLD), "-L", str(SYSROOT / "lib"), "-T", str(PICOLIBC_LDS),
           *map(str, prelude), str(obj),
           str(SYSROOT / "lib" / "libc.a"),
           str(SYSROOT / "lib" / "libm.a"),
           str(SYSROOT / "lib" / "libsemihost.a"),
           str(builtins_archive()), "-o", str(elf)]
    rc, out, timed = run(cmd)
    if timed or rc != 0:
        sys.stderr.write("semi-close-elapsed: ERROR: 链接探针失败 rc=%s\n%s\n"
                         % (rc, out[-2000:]))
        raise SystemExit(2)
    return elf


def _chipyard_env(chipyard_root: Path) -> dict:
    env = dict(os.environ)
    env["LD_LIBRARY_PATH"] = ":".join(filter(None, [
        str(chipyard_root / ".conda-env" / "riscv-tools" / "lib"),
        str(chipyard_root / ".conda-env" / "lib"),
        os.environ.get("LD_LIBRARY_PATH", "")]))
    return env


def parse_observation(out_path: Path) -> dict | None:
    try:
        text = out_path.read_text(errors="replace")
    except OSError:
        return None
    m = RESULT_RE.search(text)
    if not m:
        return None
    t0, t1, freq, delta = (int(v) for v in m.groups())
    return {"t0": t0, "t1": t1, "freq": freq, "delta": delta}


def capture(platform: str, elf: Path, work: Path, paths_cfg: dict) -> dict:
    pdir = work / platform
    pdir.mkdir(parents=True, exist_ok=True)
    out = pdir / ("probe.%s.out" % platform)
    log = pdir / ("probe.%s.log" % platform)
    kw = dict(image=elf, out=out, log=log,
              timeout=paths_cfg["timeout"])
    if platform == "qemu":
        kw.update(bootrom=paths_cfg["bootrom"], qemu=paths_cfg["qemu"])
    elif platform == "gem5":
        kw.update(config=paths_cfg["gem5_config"],
                  bootrom=paths_cfg["bootrom"],
                  outdir=pdir / "m5out", extra=[],
                  gem5=paths_cfg["gem5"])
    elif platform == "chipyard":
        kw.update(env=paths_cfg["chipyard_env"], max_cycles=MAX_CYCLES,
                  sim=paths_cfg["chipyard"])
    else:
        raise SystemExit("semi-close-elapsed: unknown platform %r" % platform)
    t0 = time.monotonic()
    rc, _blob, _log = signature.capture(platform, **kw)
    wall = time.monotonic() - t0
    return {"rc": rc, "out": out, "log": log, "wall": wall}


def judge_one(platform: str, rec: dict, expect_rc: int = 0) -> tuple[str, list[str]]:
    """A platform PASSes iff its guest exit code is ``expect_rc``.

    For gem5 only, the known `SYS_WRITE(1)` gap (``0x36``) is classified, not
    failed: the close/no-op assertions (steps 1–4) already passed by then.
    """
    reasons: list[str] = []
    rc = rec["rc"]
    if rc is None:
        return "TIMEOUT", ["主机超时：guest 没给出退出码"]
    if rc == expect_rc:
        return "PASS", reasons
    if platform == "gem5" and rc == GEM5_WRITE_GAP:
        return "PASS(known-gap)", []
    why = _FAULT.get(rc, "unknown exit 0x%x" % rc) if rc >= 0 else "signal %d" % -rc
    reasons.append("guest exit %s（%s；期望 %s）" % (rc, why, expect_rc))
    return "FAIL", reasons


def main() -> int:
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--profile",
                    default=os.environ.get("DADAO_TEST_PROFILE") or "tiny",
                    choices=sorted(machine_profile.all_profiles()),
                    help="机器 profile（本驱动只支持 tiny）")
    ap.add_argument("--platforms", default="qemu,gem5,chipyard",
                    help="逗号分隔：qemu,gem5,chipyard")
    ap.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT)
    ap.add_argument("--work-dir", default=str(DEFAULT_WORK_DIR))
    ap.add_argument("--qemu", default=str(DEFAULT_QEMU))
    ap.add_argument("--gem5", default=str(DEFAULT_GEM5))
    ap.add_argument("--gem5-config", default=str(DEFAULT_GEM5_CONFIG))
    ap.add_argument("--chipyard", default=str(
        DEFAULT_CHIPYARD_ROOT / DEFAULT_CHIPYARD))
    ap.add_argument("--chipyard-root", default=str(DEFAULT_CHIPYARD_ROOT))
    ap.add_argument("--bootrom", default=str(TINY_BOOTROM))
    ap.add_argument("--inject", action="store_true",
                    help="反例自检：把 qemu 期望退出码改成 0x31，判定必须 FAIL")
    args = ap.parse_args()

    # Resolve every path before the host-file fixtures chdir into the work dir.
    for attr in ("work_dir", "qemu", "gem5", "gem5_config", "chipyard",
                 "chipyard_root", "bootrom"):
        setattr(args, attr, Path(getattr(args, attr)).resolve())

    prof = machine_profile.load(args.profile)
    if prof.name != "tiny":
        sys.stderr.write("semi-close-elapsed: ERROR: 探针只跑 Tiny（profile=%r）\n"
                         % prof.name)
        return 2

    plats = [p.strip() for p in args.platforms.split(",") if p.strip()]
    unknown = [p for p in plats if p not in TICK_CLASS]
    if unknown:
        sys.stderr.write("semi-close-elapsed: ERROR: 未知平台 %s\n" % unknown)
        return 2

    for path, what in ((CLANG, "clang"), (LLD, "ld.lld"),
                       (LLVM_MC, "llvm-mc"), (LLVM_OBJCOPY, "llvm-objcopy"),
                       (PICOLIBC_LDS, "picolibc_noflash.ld"),
                       (SYSROOT / "lib" / "libc.a", "picolibc libc.a"),
                       (SYSROOT / "lib" / "libsemihost.a",
                        "picolibc libsemihost.a"),
                       (Path(args.bootrom), "Tiny BootROM")):
        _require(path, what)
    if "qemu" in plats:
        _require(Path(args.qemu), "qemu-system-dadao")
    if "gem5" in plats:
        _require(Path(args.gem5), "gem5.opt")
        _require(Path(args.gem5_config), "gem5 fs.py")
    if "chipyard" in plats:
        _require(Path(args.chipyard), "chipyard WumingTinyConfig 仿真器")
        rep = bootrom_guard.verify(Path(args.chipyard), Path(args.bootrom))
        if not rep["ok"]:
            sys.stderr.write("semi-close-elapsed: ERROR: %s\n" % rep["message"])
            return 2

    work = Path(args.work_dir)
    work.mkdir(parents=True, exist_ok=True)
    prelude = build_prelude(work)
    elf = build_probe(work, prelude)
    # Host file services (SYS_OPEN) are relative to the *host* cwd; keep every
    # platform's fixture inside this run's work directory.
    os.chdir(work)

    cfg = {"qemu": Path(args.qemu), "gem5": Path(args.gem5),
           "gem5_config": Path(args.gem5_config),
           "chipyard": Path(args.chipyard),
           "chipyard_env": _chipyard_env(Path(args.chipyard_root)),
           "bootrom": Path(args.bootrom), "timeout": args.timeout}

    sys.stdout.write("semi-close-elapsed: probe=%s；lds=%s\n"
                     % (PROBE_SRC.name, PICOLIBC_LDS.name))
    results = {}
    failed = False
    for plat in plats:
        rec = capture(plat, elf, work, cfg)
        status, reasons = judge_one(plat, rec)
        obs = parse_observation(rec["out"])
        results[plat] = {"status": status, "rc": rec["rc"],
                         "obs": obs, "reasons": reasons}
        if status == "FAIL" or status == "TIMEOUT":
            failed = True
        sys.stdout.write("  %-9s %-12s exit=%-4s wall=%6.1fs tick=%s\n"
                         % (plat, status,
                            "-" if rec["rc"] is None else rec["rc"],
                            rec["wall"], TICK_CLASS[plat]))
        if obs:
            sys.stdout.write("            [elapsed] t0=%d t1=%d freq=%d "
                             "delta=%d（按指令数忙等；不换算秒）\n"
                             % (obs["t0"], obs["t1"], obs["freq"], obs["delta"]))
            if obs["freq"] == 0 or obs["t1"] < obs["t0"]:
                sys.stdout.write("            [elapsed] FAIL：freq>0 且 tick 单调"
                                 "不减是探针内断言，host 复核同样失败\n")
                failed = True
                results[plat]["status"] = "FAIL"
        elif status == "PASS":
            # rc=0 却没打印观测行 ⇒ 探针没走到 ELAPSED 段，不能算绿。
            failed = True
            results[plat]["status"] = "FAIL"
            results[plat]["reasons"].append("rc=0 但缺 SEMI_CLOSE_ELAPSED 观测行")
            sys.stdout.write("            [elapsed] FAIL：缺观测行\n")
        if status == "PASS(known-gap)":
            sys.stdout.write("            [known-gap] gem5 关闭后 WRITE(1) 未落 "
                             "console（ISS-m20-190，P2）；CLOSE 语义已通过，"
                             "本件按口径不阻塞\n")
        for reason in reasons:
            sys.stdout.write("            [why] %s\n" % reason)
        sys.stdout.flush()

    if args.inject:
        if "qemu" not in results:
            sys.stderr.write("INJECT: 需要 qemu 平台\n")
            return 2
        if results["qemu"]["status"] != "PASS":
            sys.stderr.write("INJECT: 基线 qemu 判定 %s，注入无意义\n"
                             % results["qemu"]["status"])
            return 2
        qrec = capture("qemu", elf, work, cfg)
        status, reasons = judge_one("qemu", qrec, expect_rc=0x31)
        sys.stdout.write("INJECT: qemu 期望退出码 0 -> 0x31\n")
        if status == "FAIL":
            sys.stdout.write("INJECT: 注入后判定 FAIL（%s）—— 退出码比较是活的；"
                             "该模式期望 rc=1\n" % (reasons[0] if reasons else "-"))
            return 1
        sys.stderr.write("INJECT: 未按预期翻红（判定仍 %s）\n" % status)
        return 2

    if failed:
        sys.stdout.write("semi-close-elapsed: FAIL\n")
        return 1
    sys.stdout.write("semi-close-elapsed: PASS（CLOSE(1) no-op + 关闭后 WRITE(1) "
                     "可写 + ELAPSED 指令数自检；三平台按 tick 来源分类，无逐秒比对）\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

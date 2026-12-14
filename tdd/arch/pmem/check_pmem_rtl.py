#!/usr/bin/env python3
"""`tdd/arch/pmem/check_pmem_rtl.py` — cfx32 DMA 完成中断 + 同界多源的 RTL 承载
（`run_arch.py` 的 chipyard 后端按 `check_<cfx_dir>_rtl.py`
发现）。

载体：`tdd/arch/pmem/pmem_dma.S` + `pmem_dma.lds`（`WumingVastConfig`，
`+loadmem` 到 H 态 hmon 入口 `0x0fff_0000_2000`）。与 QEMU/gem5 驱动共用**同一份** case 源与
`pmem_oracle.py` 的 oracle；本驱动把原始签名流过 oracle 后，向
`--signature-out` 写归一化签名（每槽 1 = 通过本平台 oracle）。

RTL 的 PA 测试窗经 step5 BootROM 的首张页表访问（PTE0：VA = PA，HSJU=0xC）；
DMA 直接以 PA 读写同一窗，与 QEMU/gem5 的语义一致。

用法：
  check_pmem_rtl.py --only arch-pmem-001 --sim PATH --mode hmon \\
      [--work-dir DIR] [--signature-out PATH] [--timeout N] \\
      [--selfcheck] [--list]

退出码：0 通过；1 判据失败；2 用法/缺件/配置错误。
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

_HERE = Path(__file__).resolve()
_ARCH = _HERE.parents[1]
_REPO = _HERE.parents[3]

for _sub in (("tdd", "shared"), ("tdd", "arch"), ("tools", "infra")):
    _p = str(_REPO / Path(*_sub))
    if _p not in sys.path:
        sys.path.insert(0, _p)
if str(_HERE.parent) not in sys.path:
    sys.path.insert(0, str(_HERE.parent))

import paths as _paths                     # noqa: E402
import chipyard_libs                       # noqa: E402
import pmem_oracle as oracle               # noqa: E402
import pmem_xcut_oracle as oracle_xcut     # noqa: E402


def _load_check_pmem():
    """`pmem.S` 的寄存器面 oracle（与 `check_pmem.py` 同一份判据实现）。"""
    import importlib.util
    path = _HERE.with_name("check_pmem.py")
    spec = importlib.util.spec_from_file_location("_pmem_regs_oracle", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

CASES = {"arch-pmem-001": ("hmon",), "arch-pmem-002": ("smon", "umon"),
         "arch-pmem-003": ("umon",), "arch-pmem-004": ("hmon",)}
SOURCES = {"arch-pmem-003": _HERE.with_name("pmem_xcut.S"),
           "arch-pmem-004": _HERE.with_name("pmem.S")}
ORACLES = {"arch-pmem-003": oracle_xcut,
           "arch-pmem-004": _load_check_pmem()}
MODE_CODE = {"hmon": 3, "smon": 2, "umon": 0}
SLOTS = {"arch-pmem-001": 48, "arch-pmem-002": 10, "arch-pmem-003": 26,
         "arch-pmem-004": 69}
SRC = _HERE.with_name("pmem_dma.S")
LDS = _HERE.with_name("pmem_dma.lds")
LDS_BY_CASE = {"arch-pmem-004": _HERE.with_name("pmem.lds")}
MAX_CYCLES = 20000000
TIMEOUT = 600


class SetupError(RuntimeError):
    pass


def _keep_tmp() -> bool:
    return os.environ.get("KEEP_TMP") == "1"


def _drop_work(work: Path) -> None:
    """清理本脚本 mkdtemp 自建的临时目录；`KEEP_TMP=1` ⇒ 保留并打印路径。

    `--work-dir` 传入的目录由调用方管理，不走这里（见 main）。
    """
    if _keep_tmp():
        print("KEEP_TMP=1: 保留临时目录 %s" % work)
        return
    shutil.rmtree(work, ignore_errors=True)


def _toolchain():
    bin_dir = _paths.host_toolchain_bin()
    tools = {name: bin_dir / name
             for name in ("llvm-mc", "ld.lld", "llvm-nm")}
    for name, path in tools.items():
        if not path.is_file():
            raise SetupError("缺 %s: %s（make install-host）" % (name, path))
    return tools


def _run(cmd, timeout, cwd=None, env=None):
    try:
        proc = subprocess.run(cmd, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, timeout=timeout,
                              stdin=subprocess.DEVNULL, cwd=cwd, env=env)
        return proc.returncode, proc.stdout
    except subprocess.TimeoutExpired as exc:
        return -2, exc.stdout or b""


def _src(case_id):
    return SOURCES.get(case_id, SRC)


def _oracle(case_id):
    return ORACLES.get(case_id, oracle)


def build(case_id, mode, tools, work):
    code = MODE_CODE[mode]
    src = _src(case_id)
    oracle_ = _oracle(case_id)
    obj = work / ("pmem_dma_%s_%s.o" % (case_id, mode))
    defs = ["-defsym", "TMODE=%d" % code]
    if src.name != "pmem.S":
        # RTL 的固定 BootROM 不建页表；这两份载体自带首张页表段。
        defs += ["-defsym", "RTL_PTW_TABLE=1"]
    rc, out = _run([str(tools["llvm-mc"]), "--triple=dadao-unknown-elf",
                    "-filetype=obj", "-I", str(_REPO)] + defs
                   + [str(src), "-o", str(obj)], 60)
    if rc != 0:
        raise SetupError("llvm-mc %s 失败 rc=%d: %s"
                         % (mode, rc, out.decode("utf-8", "replace")[-800:]))
    elf = work / ("pmem_dma_%s_%s.elf" % (case_id, mode))
    lds = LDS_BY_CASE.get(case_id, LDS)
    rc, out = _run([str(tools["ld.lld"]), "-T", str(lds), str(obj),
                    "-o", str(elf)], 60)
    if rc != 0:
        raise SetupError("ld.lld %s 失败 rc=%d: %s"
                         % (mode, rc, out.decode("utf-8", "replace")[-800:]))
    syms = oracle_.elf_symbols(str(tools["llvm-nm"]), str(elf))
    exp = oracle_.expected(str(_REPO), code, syms)
    return elf, exp


def run_case(case_id, mode, args, tools, work):
    elf, exp = build(case_id, mode, tools, work)
    oracle_ = _oracle(case_id)
    console = work / ("%s_%s.out" % (case_id, mode))
    if console.exists():
        console.unlink()
    cmd = [str(Path(args.sim).resolve()), "+permissive", "+verbose",
           "+wuming_loadmem=" + str(elf), "+semiout=" + str(console),
           "+max-cycles=%d" % MAX_CYCLES, "+permissive-off", "none"]
    rc, out = _run(cmd, args.timeout, cwd=str(work),
                   env=chipyard_libs.env(_REPO))
    problems = []
    if rc == -2:
        problems.append("RTL 超时（%ds）" % args.timeout)
    elif rc != 0:
        problems.append("RTL 退出码 %d" % rc)
    blob = console.read_bytes() if console.is_file() else b""
    got = None
    try:
        got = oracle_.unpack(blob)
    except oracle_.OracleError as exc:
        problems.append("签名流: %s" % exc)
    if got is not None:
        problems += oracle_.check(got, exp)
    result = {
        "case": case_id, "mode": mode, "platform": "chipyard",
        "sim": str(args.sim), "elf": str(elf),
        "signature_slots": got, "problems": problems,
        "verdict": "PASS" if not problems else "FAIL", "command": cmd,
    }
    (work / ("run_%s_%s.json" % (case_id, mode))).write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    if problems:
        for p in problems:
            print("  [FAIL] %s/%s: %s" % (case_id, mode, p))
        return 1
    if args.signature_out:
        out_path = Path(args.signature_out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(b"".join((1).to_bytes(8, "big") for _ in exp))
    print("  PASS %s/%s（%d 槽）" % (case_id, mode, len(exp)))
    return 0


def _registered_slots(case_id):
    """`expected.yaml` 登记的归一化槽数（登记文件是唯一真源，不写死）。"""
    try:
        import yaml
        data = yaml.safe_load((_HERE.with_name("expected.yaml")).read_text(
            encoding="utf-8"))
    except Exception:
        return None
    for case in data.get("cases", []):
        if case.get("id") == case_id:
            return sum(len(c.get("signature") or []) for c in case["checks"])
    return None


def selfcheck():
    problems = []
    print("=" * 72)
    print("check_pmem_rtl --selfcheck（不启动仿真器）")
    print("=" * 72)
    sources = sorted(set(SOURCES.values()) | {SRC})
    ldss = sorted(set(LDS_BY_CASE.values()) | {LDS})
    for path in sources + ldss:
        what = "case 源" if path in sources else "RTL 链接布局"
        if path.is_file():
            print("  PASS  %s: %s" % (what, path.relative_to(_REPO)))
        else:
            problems.append("缺 %s: %s" % (what, path))
    try:
        tools = _toolchain()
    except SetupError as exc:
        print("  FAIL  工具链: %s" % exc)
        return 1
    work = Path(tempfile.mkdtemp(prefix="pmem-dma-rtl-selfcheck-"))
    try:
        for case_id, modes in CASES.items():
            for mode in modes:
                _, exp = build(case_id, mode, tools, work)
                want = _registered_slots(case_id)
                if want is None:
                    problems.append("%s: expected.yaml 未登记签名" % case_id)
                elif len(exp) != want or len(exp) != SLOTS[case_id]:
                    problems.append("%s/%s: 现场派生 %d 槽 ≠ expected.yaml %d / "
                                    "SLOTS %d"
                                    % (case_id, mode, len(exp), want,
                                       SLOTS[case_id]))
                else:
                    print("  PASS  %s/%s 期望 %d 槽（现场派生 == expected.yaml）"
                          % (case_id, mode, len(exp)))
    except SetupError as exc:
        problems.append(str(exc))
    finally:
        _drop_work(work)
    for p in problems:
        print("  [FAIL] %s" % p)
    print("selfcheck: %s" % ("PASS" if not problems else "FAIL"))
    return 0 if not problems else 1


def main():
    chipyard_libs.guard_process_group()
    ap = argparse.ArgumentParser()
    ap.add_argument("--only")
    ap.add_argument("--sim")
    ap.add_argument("--mode", default=None)
    ap.add_argument("--work-dir")
    ap.add_argument("--signature-out")
    ap.add_argument("--timeout", type=int, default=TIMEOUT)
    ap.add_argument("--selfcheck", action="store_true")
    ap.add_argument("--list", action="store_true")
    args = ap.parse_args()
    if args.list:
        for case_id, modes in CASES.items():
            print("%s %s" % (case_id, ",".join(modes)))
        return 0
    if args.selfcheck:
        return selfcheck()
    if not args.only or not args.sim:
        ap.error("--only 和 --sim 必填")
    if args.only not in CASES:
        ap.error("未知 case %r（允许 %s）" % (args.only, sorted(CASES)))
    modes = CASES[args.only]
    mode = args.mode or modes[0]
    if mode not in modes:
        ap.error("%s 不允许 --mode %s（允许 %s）"
                 % (args.only, mode, list(modes)))
    try:
        tools = _toolchain()
    except SetupError as exc:
        print("check_pmem_rtl: SETUP: %s" % exc, file=sys.stderr)
        return 2
    if args.work_dir:
        # 调用方管理的目录：不清理（只清本脚本 mkdtemp 自建的目录）。
        work = Path(args.work_dir).resolve()
        work.mkdir(parents=True, exist_ok=True)
        return run_case(args.only, mode, args, tools, work)
    # 仿真器以 work 为 cwd 启动 ⇒ 相对路径会解析到别处：统一成绝对路径。
    work = Path(tempfile.mkdtemp(prefix="pmem-dma-rtl-run-")).resolve()
    try:
        return run_case(args.only, mode, args, tools, work)
    finally:
        _drop_work(work)


if __name__ == "__main__":
    sys.exit(main())

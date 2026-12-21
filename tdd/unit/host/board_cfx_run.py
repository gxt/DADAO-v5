#!/usr/bin/env python3
"""board_cfx_run -- run one Gewu cfx case on the real Kaiwu-Vast FPGA board.

The reusable board entry requested by (first users: cfx63 power,
cfx3 hmon, cfx62 time, cfx15 hart, cfx4 ptw). Cases are dispatched
through a **per-cfx registry** (`REGISTRY`): each cfx registers its case ->
kind map, payload source/generator and link script; the load/release/readback/
reflash flow is shared.  Payloads come from the same oracle as the QEMU/gem5/
RTL legs (`tdd/arch/power/gen_power_rtl.py --board`,
`tdd/arch/hmon/hmon_rtl.S` + `hmon_oracle.py`,
`tdd/arch/time/time_rtl.S` + `time_oracle.py`,
`tdd/arch/hart/cfx15.S` + `check_cfx15.py`,
`tdd/ee-vast/ptw_vast.S` + `check_ptw_vast.py`) and are loaded through the
existing Vast TSI runner (`board_vast_smoke.run_case`: TSI write to hmon
`+0x2000`, power-stub VERSION/MAILBOX release, `EXIT_BLOCK`/`SIGNATURE`
readback).

Payload contract (`sdd/spec/Kaiwu`):

* entry `hmon base + 0x2000`, flat image (`llvm-objcopy -O binary`);
* result commit = `EXIT_BLOCK` at `hmon + 0x0030` (reason `0x20026`, code 0 on
  success / 126 on abort) -- no semihosting, the Vast FPGA path has none;
* signature = big-endian 8-byte slots at `hmon + 0x1000`;
* halt cases write a marker word at `hmon + 0x0BF8` **before** the halt
  register write; the host's HALTED verdict requires reading that marker back
  (link alive + marker proves the payload reached the stop write, reviewer F2);
* the raw host `EXITBLOCK ...` line is returned in the record and saved per
  case under `board_raw/<case>.txt` (reviewer F3);
* ``time`` cases additionally read back the **raw readings** the payload
  stores at `SIGNATURE + 0x400` (`t0`, `t1`, `t2`, `cfx_hart cycle`) and
  re-judge monotonic / strictly-increasing / delta-bounded / same-base with
  the shared `time_oracle.check_time_value`; the signature itself holds only
  relation predicates + the contract constants (never an absolute time value),
  so a board signature is comparable with the simulator byte for byte.
* ``hart`` cases read back the **raw capture slots** at `SIGNATURE` and judge
  them with `check_cfx15.expected` / `check` (the same oracle as the RTL leg;
  expected values need the built ELF's symbols).  Slots like `cycle`/`insn`
  are dynamic, so the *raw* stream is judged by predicates and the
  **normalized** stream (one 1 per slot that passed the oracle) is what is
  compared byte for byte with the simulator.

Case kinds:

* ``signature``: compare every slot with the cfx oracle (a flipped bit is a
  reachable FAIL);
* ``halt``: the core must stop without committing a result.  These run
  **last** and recover by re-programming (``--max-reburn`` <= 3, Process-07
  §5d).

Board directory (Process-07 §5d): ``~/fpga/<task>-<attempt>-<date>/``
with only the bitstream, `program.tcl`, `dadao_tsi_host`, the per-case flat
payloads and a README carrying every md5.  Existing attempt directories are
never overwritten.

``--selftest`` drives the verdict logic on a scripted fake board (power, hmon,
time and hart cases, flipped slots, abort code 126, halted core with/without
marker, time relation re-check both ways, hart raw-slot oracle both ways)
without ssh or hardware.

Exit status: 0 iff every case PASS/HALTED as declared; 1 any FAIL/DESYNC/
TIMEOUT; 2 setup error.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(REPO / "sdd" / "flow"))
# `check_cfx15_lrsc.py` imports `check_cfx15`; keep the hart oracle dir on the
# path so the registry can load either oracle by file.
sys.path.insert(0, str(REPO / "tdd" / "arch" / "hart"))
sys.path.insert(0, str(REPO / "tdd" / "arch"))
from board_common import (  # noqa: E402
    Board, DesyncError, RemoteTimeout, SetupError, md5,
)

POWER_GEN = REPO / "tdd/arch/power/gen_power_rtl.py"
POWER_LDS = REPO / "tdd/arch/power/power_rtl.lds"
HMON_SRC = REPO / "tdd/arch/hmon/hmon_rtl.S"
HMON_LDS = REPO / "tdd/arch/hmon/hmon_rtl.lds"
HMON_ORACLE = REPO / "tdd/arch/hmon/hmon_oracle.py"
TIME_SRC = REPO / "tdd/arch/time/time_rtl.S"
TIME_LDS = REPO / "tdd/arch/time/time_rtl.lds"
TIME_ORACLE = REPO / "tdd/arch/time/time_oracle.py"
HART_SRC = REPO / "tdd/arch/hart/cfx15.S"          # 001（H 模式，hypv 交付）
HART_LRSC_SRC = REPO / "tdd/arch/hart/cfx15_lrsc.S"  # 004（U 模式，lr→异步→sc）
HART_LDS = REPO / "tdd/arch/hart/cfx15.lds"
HART_ORACLE = REPO / "tdd/arch/hart/check_cfx15.py"
HART_LRSC_ORACLE = REPO / "tdd/arch/hart/check_cfx15_lrsc.py"
DDR_SRC = REPO / "tdd/ee-vast/ddr_vast.S" # board DDR3
DDR_LDS = REPO / "tdd/ee-vast/ddr_vast.lds"
DDR_ORACLE = REPO / "tdd/ee-vast/check_ddr_vast.py"
PTW_SRC = REPO / "tdd/ee-vast/ptw_vast.S" # cfx4
PTW_LDS = REPO / "tdd/ee-vast/ptw_vast.lds"
PTW_ORACLE = REPO / "tdd/ee-vast/check_ptw_vast.py"
PMEM_SRC = REPO / "tdd/arch/pmem/pmem.S"  # cfx32 register face + DMA + cg16
PMEM_LDS = REPO / "tdd/arch/pmem/pmem.lds"
PMEM_ORACLE = REPO / "tdd/ee-vast/check_pmem_vast.py"
SMON_SRC = REPO / "tdd/arch/smon/smon_rtl.S"       # cfx2 (hmon -> smon)
SMON_LDS = REPO / "tdd/arch/smon/smon_rtl.lds"
SMON_ORACLE = REPO / "tdd/arch/smon/smon_oracle.py"
UMON_SRC = REPO / "tdd/arch/umon/umon_rtl.S"
UMON_LDS = REPO / "tdd/arch/umon/umon_rtl.lds"
UMON_ORACLE = REPO / "tdd/arch/umon/umon_oracle.py"
DEFAULT_HOST = REPO / ".work/build/host/dadao_tsi_host"
DEFAULT_VIVADO_LAB = "/tools/Xilinx/2025.1.1/Vivado_Lab/bin/vivado_lab"
DEFAULT_BIT = (REPO / ".work/evidence/fpga/vivado/50b1/out"
               / "top_genesys2_vast_50mhz.bit")
TASK = "board-cfx"
EXIT_BLOCK_OFF = 0x30
SIGNATURE_OFF = 0x1000
TIME_RAW_OFF = SIGNATURE_OFF + 0x400     # t0/t1/t2/cycle，槽流之后
TIME_RAW_BYTES = 32
ADP_STOPPED_APPLICATION_EXIT = 0x20026
ABORT_CODE = 126

# 板级用例注册表（reviewer F4）：每个 cfx 只登记「case → 类型、生成器/源码、
# 链接脚本、汇编期符号（defsyms）与期望签名来源」，装载/放核/回传/重烧的流程
# 共用一份。
REGISTRY = {
    "power": {
        "cases": {
            "arch-power-001": "signature",
            "arch-power-002": "signature",
            "poweroff": "halt",
            "hard-reset": "halt",
            "soft-reset": "halt",
        },
        "generator": POWER_GEN,
        "lds": POWER_LDS,
    },
    "hmon": {
        "cases": {
            "arch-hmon-001": "signature",
            "arch-hmon-002": "signature",
        },
        "source": HMON_SRC,
        "lds": HMON_LDS,
        "oracle": HMON_ORACLE,
        "defsyms": "hmon",
    },
    "time": {
        "cases": {
            "arch-time-001": "signature",
            "arch-time-002": "signature",
        },
        "source": TIME_SRC,
        "lds": TIME_LDS,
        "oracle": TIME_ORACLE,
        "defsyms": "time",
        # 只有 arch-time-001 的槽体落原始读数（`time_rtl.S` 的 RAWDUMP）；
        # 002 是拒绝面，没有时间读数。
        "raw_cases": ("arch-time-001",),
    },
    "hart": {
        "cases": {
            "arch-hart-001": "signature",
            "arch-hart-004": "signature",
        },
        "source": HART_SRC,
        "case_sources": {"arch-hart-004": HART_LRSC_SRC},
        "lds": HART_LDS,
        "oracle": HART_ORACLE,
        "case_oracles": {"arch-hart-004": HART_LRSC_ORACLE},
        # 板级交付是 cfx_power/hypv（`sdd/spec/Kaiwu`）；001 就地跑 H，004 汇编期
        # 切到 user（`TMODE=0`）。004 的 `lr`→异步→`sc` 是否在板上可达由本
        # 任务实测，不可达则记「待裁定」，不改槽体。
        "case_modes": {"arch-hart-001": 3, "arch-hart-004": 0},
        # raw 槽先过本 cfx 的 oracle（同一份 `expected/check`），再把归一化
        # 签名（每槽 1）与仿真逐字节比较；`cycle`/`insn` 不能跨平台比原值。
        "judge": "hart",
        "defsyms": "hart",
    },
    # 不是某一个 cfx 的语义用例，而是板级 DDR3/MIG 自检——
    # PA 三段 pattern 读写、`cfx_pmem` DMA 双向（PA=DDR）、DMA 目标越过
    # 1 GiB 的 `PA_FAULT` 拒绝、CPU 直写 1 GiB 的 `CFXMEM` 拒绝。
    "ddr": {
        "cases": {
            "arch-ddr-001": "signature",
        },
        "source": DDR_SRC,
        "lds": DDR_LDS,
        "oracle": DDR_ORACLE,
        "defsyms": "none",
    },
    # cfx4 的板级探针（DDR 之后的第一个 cfx）。页表由
    # `cfx_pmem` DMA 播到 PA 0x1_0000 / 0x2_0000，PTBR/`ptw_enable`/TLB/
    # `PTWFAULT`/A-D 的槽与 chipyard 仿真逐字节相同（`TBOARD` 只在收尾分叉）。
    "ptw": {
        "cases": {
            "arch-ptw-vast-001": "signature",
        },
        "source": PTW_SRC,
        "lds": PTW_LDS,
        "oracle": PTW_ORACLE,
        "defsyms": "ptw",
    },
    # cfx32 pmem：与 RTL 同一份 `pmem.S`（`TBOARD=1` 只换收尾）。覆盖寄存器面、
    # 8 KiB SRAM 与 CFXMEM、DMA 双向/部分拍、四类 setup 错误、BUSY 写忽略、
    # DONE/ERROR W1C、cg16 pending/ack。`judge="pmem"`：期望流取
    # `check_pmem.expected()`，cause_ip 槽需要本 ELF 的符号。
    "pmem": {
        "cases": {
            "arch-pmem-vast-001": "signature",
        },
        "source": PMEM_SRC,
        "lds": PMEM_LDS,
        "oracle": PMEM_ORACLE,
        "defsyms": "pmem",
        "judge": "pmem",
    },
    # cfx2 smon 的板级探针：power -> hmon -> smon（trap cfx_smon），S 态里做
    # 入口/栈/SRAM/模式行/共享面/cg15 rc2/向量，并自建首张页表后开 PTW；
    # 槽序与 QEMU/RTL 逐字节相同（`smon_oracle.py`）。TBOARD 只切换收尾。
    "smon": {
        "cases": {
            "arch-smon-001": "signature",
            "arch-smon-002": "signature",
        },
        "source": SMON_SRC,
        "lds": SMON_LDS,
        "oracle": SMON_ORACLE,
        "defsyms": "smon",
    },
    # cfx0 umon：hmon -> smon -> umon 全链。smon 建页表/开 PTW，U 态载体在
    # umon 保留区 VA（0x03ff_0000_0000 + 0x2000），签名先落 umon 保留区
    # +0x1000 再由 S 态收尾拷回 hmon 窗口（host 读回）。
    "umon": {
        "cases": {
            "arch-umon-vast-001": "signature",
        },
        "source": UMON_SRC,
        "lds": UMON_LDS,
        "oracle": UMON_ORACLE,
        "defsyms": "umon",
    },
    # cfx5 cache：板上走同一份 `cache_rtl.S` 的 hmon 槽体（`TBOARD=1` 时页表
    # 经 `cfx_pmem` DMA 重建、收尾写 EXIT_BLOCK 后自锁）；期望来自
    # `cache_oracle.py`。`arch-cache-004` 是 `cache-model=off` 机器维度，板级/RTL
    # 无该开关（`rtl-coverage.yaml` 记 gap），不在本注册表。
    "cache": {
        "cases": {
            "arch-cache-001": "signature",
            "arch-cache-002": "signature",
            "arch-cache-003": "signature",
        },
        "source": REPO / "tdd/arch/cache/cache_rtl.S",
        "lds": REPO / "tdd/arch/cache/cache_rtl.lds",
        "oracle": REPO / "tdd/arch/cache/cache_oracle.py",
        "oracle_inc": "rtl",
        "defsyms": "cache",
    },
}
CASE_INDEX = {case: (cfx, kind)
              for cfx, entry in REGISTRY.items()
              for case, kind in entry["cases"].items()}
ALL_CASES = (tuple(c for c in CASE_INDEX if CASE_INDEX[c][1] == "signature")
             + tuple(c for c in CASE_INDEX if CASE_INDEX[c][1] == "halt"))


# ---------------------------------------------------------------------------
# Build (same oracle as the simulation legs)
# ---------------------------------------------------------------------------
def _load_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise SetupError("cannot load %s" % path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _power_gen():
    return _load_module(POWER_GEN, "_board_cfx_power_gen")


def _time_oracle():
    return _load_module(TIME_ORACLE, "_board_cfx_time_oracle")


def _registry_entry(case_id: str):
    cfx, kind = CASE_INDEX[case_id]
    return REGISTRY[cfx], cfx, kind


def _run(cmd, timeout=120):
    import subprocess
    try:
        proc = subprocess.run(cmd, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, timeout=timeout,
                              stdin=subprocess.DEVNULL)
        return proc.returncode, proc.stdout.decode("utf-8", "replace")
    except subprocess.TimeoutExpired as exc:
        return -2, (exc.stdout or b"").decode("utf-8", "replace")


def expected_signature(case_id: str, elf: Path | None = None) -> bytes:
    """Big-endian 8-byte slots, derived from the case's oracle (no fixtures).

    Dispatch is registry-driven: a case with an ``oracle`` module uses its
    ``expected(case, REPO)``; the generator-based cfx (power) asks its own
    carrier (reviewer F1: no per-cfx name branch here).  A ``judge=hart``
    case has dynamic slots (`cycle`/`insn`) and no fixed byte stream: it
    returns the **normalized** stream (one 1 per oracle slot) after the raw
    slots are judged, so it stays comparable with the simulator leg.
    """
    entry, _cfx, _kind = _registry_entry(case_id)
    if entry.get("judge") == "hart":
        return b"".join((1).to_bytes(8, "big")
                        for _ in _hart_expected(entry, case_id, elf))
    if entry.get("judge") == "pmem":
        oracle = _load_module(entry["oracle"], "_board_cfx_pmem_oracle")
        values = oracle.expected(case_id, REPO, elf)
        return b"".join(v.to_bytes(8, "big") for v in values)
    if "oracle" in entry:
        values = _load_module(entry["oracle"], "_board_cfx_oracle").expected(
            case_id, REPO)
    else:
        values = _power_gen().load_carrier().expected_values(case_id)
    return b"".join(v.to_bytes(8, "big") for v in values)


def _hart_elf(case_id: str, elf: Path | None) -> Path:
    if elf is None:
        raise SetupError(
            "hart case %r: expected signature needs the built ELF "
            "(symbols give the exact cause_ip / jump target)" % case_id)
    if not Path(elf).is_file():
        raise SetupError("hart case %r: missing ELF %s" % (case_id, elf))
    return Path(elf)


def _hart_expected(entry, case_id: str, elf: Path | None):
    """`[(slot name, expected)]` from the same oracle the RTL leg uses."""
    oracle_path = entry.get("case_oracles", {}).get(case_id,
                                                    entry.get("oracle"))
    oracle = _load_module(oracle_path, "_board_cfx_hart_oracle")
    import paths
    nm = paths.host_toolchain_bin() / "llvm-nm"
    if not nm.is_file():
        raise SetupError("missing %s (make install-host)" % nm)
    syms = oracle.elf_symbols(str(nm), str(_hart_elf(case_id, elf)))
    mode = entry.get("case_modes", {}).get(case_id, 3)
    expected = oracle.expected(str(REPO), mode, syms)
    # The board boot chain delivers like the RTL one (fixed Vast BootROM,
    # cfx_power/hypv; `sdd/spec/Kaiwu §6.2`), so the registered chipyard
    # delivery divergence (DIV-17: `prev_cfx_code`/`escape_cfx_code` = 63)
    # applies to the board too.  Slot values stay strict: an actual 3 is a
    # mismatch, only the declared 63 passes.
    try:
        from common import signature as arch_sig
        div = arch_sig.load_divergence_slots(
            REPO / "tdd/arch/expected-divergences.yaml", case_id, "chipyard")
    except (ImportError, ValueError) as exc:
        raise SetupError("hart case %r: divergence registry: %s"
                         % (case_id, exc))
    if div:
        expected = [(name, div[i][1] if i in div else exp)
                    for i, (name, exp) in enumerate(expected)]
    return expected


def _hmon_defsyms(oracle, case_id, board):
    hcase = 1 if case_id == "arch-hmon-001" else 2
    facts = oracle.facts(REPO)
    out = (oracle.defsym("HCASE", hcase)
           + oracle.defsym("HFOOT", 1 if board else 0))
    out += oracle.defsym("HMON_SRAM_BASE", facts["sram_base"])
    out += oracle.defsym("HMON_SRAM_SIZE", facts["sram_size"])
    out += oracle.defsym("HMON_MASK_INIT", facts["mask_init"])
    out += oracle.defsym("HMON_SCRATCH_A", oracle.SCRATCH_A)
    out += oracle.defsym("HMON_SCRATCH_B", oracle.SCRATCH_B)
    out += oracle.defsym("HMON_VEC_WRITE", oracle.VEC_WRITE)
    for i, value in enumerate(oracle.MASK_PATTERNS):
        out += oracle.defsym("HMON_PAT%d" % i, value)
    return out


def _time_defsyms(oracle, case_id, board):
    """`time_rtl.S` 的汇编期开关：case、运行模式、收尾形态。

    板级只有 hypv（交付状态 `sdd/spec/Kaiwu`）；`TBOARD=1` 换成写 EXIT_BLOCK
    后自锁，槽体与仿真同一份（`TCASE`/`TMODE` 是**汇编期** `--defsym`）。
    """
    tcase = 1 if case_id == "arch-time-001" else 2
    out = oracle.defsym("TCASE", tcase) + oracle.defsym("TMODE", 3)
    out += oracle.defsym("TBOARD", 1 if board else 0)
    return out


def _defsym(name, value):
    """`llvm-mc --defsym` pair (values here are small non-negative ints)."""
    return ["--defsym", "%s=%#x" % (name, value)]


def _hart_defsyms(oracle, case_id, board):
    """`cfx15.S` / `cfx15_lrsc.S` 的汇编期开关：运行模式 + 收尾形态。

    板级交付是 hypv（`sdd/spec/Kaiwu`）；`TMODE` 选 001 的 H 或 004 的 U
    （由注册表 `case_modes` 给出）。`TBOARD=1` 换写 `EXIT_BLOCK` 后自锁。
    """
    mode = REGISTRY["hart"]["case_modes"].get(case_id)
    if mode is None:
        raise SetupError("hart case %r: no TMODE in registry" % case_id)
    return (_defsym("TMODE", mode)
            + _defsym("TBOARD", 1 if board else 0))


def _pmem_defsyms(oracle, case_id, board):  # noqa: ARG001 - registry interface
    """`pmem.S`：板上写 `EXIT_BLOCK` + 自锁（`TBOARD=1`），仿真走 semihosting。"""
    return _defsym("TBOARD", 1 if board else 0)


def _ptw_defsyms(oracle, case_id, board):  # noqa: ARG001 - registry interface
    """`ptw_vast.S`: board ends with EXIT_BLOCK+spin, sim dumps + SYS_EXIT."""
    if case_id != "arch-ptw-vast-001":
        raise SetupError("ptw case %r: no defsyms provider" % case_id)
    return _defsym("TBOARD", 1 if board else 0)


def _smon_defsyms(oracle, case_id, board):
    """`smon_rtl.S`: geometry/mode/PTE constants from `smon_oracle.defsyms`;
    TBOARD=1 (board) ends with EXIT_BLOCK+spin, TBOARD=0 dumps + SYS_EXIT."""
    return oracle.defsyms(case_id, REPO, tboard=1 if board else 0)

def _umon_defsyms(oracle, case_id, board):
    if case_id != "arch-umon-vast-001":
        raise SetupError("umon case %r: no defsyms provider" % case_id)
    return _defsym("TBOARD", 1 if board else 0)

def _cache_defsyms(oracle, case_id, board):
    """`cache_rtl.S`: case/mode switch + board footer (EXIT_BLOCK + spin)."""
    ccase = {"arch-cache-001": 1, "arch-cache-002": 2,
             "arch-cache-003": 3}.get(case_id)
    if ccase is None:
        raise SetupError("cache case %r: no defsyms provider" % case_id)
    return (_defsym("CCASE", ccase) + _defsym("TMODE", 3)
            + _defsym("TBOARD", 1 if board else 0))


def _defsyms(entry, oracle, case_id, board):
    kind = entry.get("defsyms")
    if kind == "none":
        # 纯绝对地址载荷（板级 DDR 自检），没有汇编期开关。
        return []
    if kind == "hmon":
        return _hmon_defsyms(oracle, case_id, board)
    if kind == "time":
        return _time_defsyms(oracle, case_id, board)
    if kind == "hart":
        return _hart_defsyms(oracle, case_id, board)
    if kind == "ptw":
        return _ptw_defsyms(oracle, case_id, board)
    if kind == "pmem":
        return _pmem_defsyms(oracle, case_id, board)
    if kind == "smon":
        return _smon_defsyms(oracle, case_id, board)
    if kind == "umon":
        return _umon_defsyms(oracle, case_id, board)
    if kind == "cache":
        return _cache_defsyms(oracle, case_id, board)
    raise SetupError("case %r: registry entry has no defsyms provider (%r)"
                     % (case_id, kind))


def build(case_id: str, work: Path, semihost: bool = False) -> Path:
    """Assemble/link/objcopy one payload; returns the flat image."""
    if case_id not in CASE_INDEX:
        raise SetupError("unknown case %r (allowed %s)"
                         % (case_id, list(ALL_CASES)))
    entry, cfx, kind = _registry_entry(case_id)
    work.mkdir(parents=True, exist_ok=True)
    import paths
    bin_dir = paths.host_toolchain_bin()
    llvm_mc = bin_dir / "llvm-mc"
    ld_lld = bin_dir / "ld.lld"
    objcopy = bin_dir / "llvm-objcopy"
    lds = entry["lds"]
    for path in (llvm_mc, ld_lld, objcopy, lds):
        if not path.is_file():
            raise SetupError("missing %s (make install-host)" % path)
    stem = "build_%s%s" % (case_id, ".sim" if semihost else "")
    if "generator" in entry:
        gen = _load_module(entry["generator"], "_board_cfx_gen")
        if kind == "halt":
            text = gen.render_board_action(case_id, semihost)
        else:
            text = gen.render_board(case_id, semihost)
        asm = work / (stem + ".S")
        asm.write_text(text, encoding="utf-8")
        mc_cmd = [str(llvm_mc), "--triple=dadao-unknown-elf",
                  "-filetype=obj", "-I", str(REPO), str(asm)]
    else:
        oracle = _load_module(entry["oracle"], "_board_cfx_oracle")
        asm = entry.get("case_sources", {}).get(case_id, entry["source"])
        if not asm.is_file():
            raise SetupError("missing %s" % asm)
        include_args = []
        if entry.get("oracle_inc") == "rtl":
            with (work / "cache_rtl_tables.inc").open(
                    "w", encoding="utf-8") as stream:
                oracle.emit_rtl_inc(REPO, stream)
            include_args = ["-I", str(work)]
        mc_cmd = ([str(llvm_mc), "--triple=dadao-unknown-elf", "-filetype=obj",
                   "-I", str(REPO)] + include_args
                  + _defsyms(entry, oracle, case_id,
                             board=not semihost)
                  + [str(asm)])
    obj = work / (stem + ".o")
    mc_cmd += ["-o", str(obj)]
    rc, out = _run(mc_cmd)
    if rc != 0:
        raise SetupError("llvm-mc failed rc=%d: %s" % (rc, out[-600:]))
    elf = work / (stem + ".elf")
    rc, out = _run([str(ld_lld), "-T", str(lds), str(obj), "-o", str(elf)])
    if rc != 0:
        raise SetupError("ld.lld failed rc=%d: %s" % (rc, out[-600:]))
    flat = work / (stem + ".bin")
    rc, out = _run([str(objcopy), "-O", "binary", str(elf), str(flat)])
    if rc != 0:
        raise SetupError("llvm-objcopy failed rc=%d: %s" % (rc, out[-600:]))
    return flat


def hart_judge(entry, case_id: str, elf: Path | None, raw: bytes):
    """Judge raw `SIGNATURE` slots with the cfx_hart oracle.

    Returns `(problems, normalized, expected_slots)`; `normalized` is empty on
    a parse error.  This is the **board/RTL same-oracle** verdict: dynamic
    slots (`cycle`/`insn`) are predicates, not fixed bytes.
    """
    oracle_path = entry.get("case_oracles", {}).get(case_id,
                                                    entry.get("oracle"))
    oracle = _load_module(oracle_path, "_board_cfx_hart_oracle")
    expected = _hart_expected(entry, case_id, elf)
    try:
        got = oracle.unpack(raw)
    except oracle.OracleError as exc:
        return ["签名流: %s" % exc], b"", expected
    problems = oracle.check(got, expected)
    normalized = b"".join((1).to_bytes(8, "big") for _ in expected)
    return problems, normalized, expected


def hart_trace(expected, raw: bytes) -> str:
    """Compact raw capture trace for the board record (names from the oracle)."""
    got = [int.from_bytes(raw[i:i + 8], "big")
           for i in range(0, min(len(raw), len(expected) * 8), 8)]
    wanted = ("async prev_run_mode", "async prev_cfx_code",
              "async cause ip", "async src_frame",
              "async src_pending after entry", "async switch read",
              "ack (cg16 rc18 W1C): pending", "escape_num = 1",
              "jump target: cause ip", "async rc14=0 from supv: pending kept",
              # `arch-hart-004` (lr -> async entry -> sc) slot names.
              "entry prev_run_mode", "entry prev_cfx_code", "entry cause_ip",
              "entry src_frame", "entry src_pending",
              "escape intent run_mode", "escape intent ip",
              "ack: cg16 rc17", "sc fails after async entry",
              "sc failure does not write", "excp_async_num = 1 after return")
    parts = []
    for needle in wanted:
        for idx, (name, _exp) in enumerate(expected):
            if needle in name and idx < len(got):
                parts.append("%s=%#x" % (needle.split(":")[-1].strip(), got[idx]))
                break
    return "hart entry: " + " ".join(parts) if parts else ""


# ---------------------------------------------------------------------------
# Verdicts
# ---------------------------------------------------------------------------
def sim_preflight(sim: Path, work: Path, cases=None) -> int:
    """Run the board slot bodies in the chipyard Vast simulator first.

    The board build and the sim build share every probe slot byte; only the
    footer differs (sim: `SIG_DUMP`+`SYS_EXIT`, board: `EXIT_BLOCK`+spin).
    This catches a broken slot body/assembly before touching hardware.
    """
    sys.path.insert(0, str(REPO / "tdd" / "tools" / "lib"))
    sys.path.insert(0, str(REPO / "hdl" / "tools" / "lib"))
    import chipyard_engine
    selected = [c for c in (cases or ALL_CASES)
                if CASE_INDEX[c][1] == "signature"]
    if not selected:
        print("  FAIL  sim-preflight: no signature case selected")
        return 1
    problems = []
    for case_id in selected:
        flat = build(case_id, work / case_id, semihost=True)
        elf = flat.with_suffix(".elf")
        result = chipyard_engine.run(str(elf), str(work / case_id / "sim"),
                                     sim=str(sim), timeout=300)
        entry, _cfx, _kind = _registry_entry(case_id)
        want = expected_signature(case_id, elf)
        got = result.get("semiout") or b""
        judge_problems = []
        if entry.get("judge") == "hart":
            judge_problems, normalized, _expected = hart_judge(
                entry, case_id, elf, got)
            got = normalized
        if result.get("guest_exit") != 0 or got != want or judge_problems:
            problems.append("%s: exit=%r bytes=%d want=%d%s"
                            % (case_id, result.get("guest_exit"),
                               len(got), len(want),
                               ("; " + "; ".join(judge_problems))
                               if judge_problems else ""))
        else:
            print("  PASS  sim-preflight %-22s rc=0 slots=%d"
                  % (case_id, len(got) // 8))
    if problems:
        for p in problems:
            print("  FAIL  sim-preflight %s" % p)
        return 1
    return 0


def _be64(data: bytes) -> int:
    return int.from_bytes(data, "big")


def _exit_block(stdout: bytes) -> tuple[int, int] | None:
    for line in stdout.decode("utf-8", "replace").splitlines():
        if line.startswith("EXITBLOCK "):
            block = bytes.fromhex(line.split()[1])
            return _be64(block[:8]), _be64(block[8:16])
    return None


def _halt_marker(board, cfg):
    """Read the pre-halt marker written by the action payload (reviewer F2)."""
    gen = _power_gen()
    try:
        raw = board.read_sram(cfg["host_remote"], cfg["tty"], cfg["baud"],
                              gen.BOARD_HALT_OFF, 8, cfg["uart_timeout_ms"],
                              cfg["proc_timeout_s"], profile="vast")
    except (DesyncError, RemoteTimeout) as exc:
        return None, "marker read failed: %s" % exc
    value = _be64(raw) if len(raw) == 8 else None
    return value, ""


def time_raw_problems(raw: bytes, oracle) -> tuple:
    """Re-judge the board's raw `cfx_time` readings with the shared oracle.

    The payload stores `t0`, `t1`, `t2` (the two gapped readings plus the one
    taken right before the cycle read) and `cfx_hart cg8 rc4 cycle` at
    `SIGNATURE + 0x400`.  `time_oracle.check_time_value` is the **same**
    function the RTL leg uses, so the board verdict is a relation judgement
    (monotonic / strictly increasing / delta bounded / epoch / same base) and
    never an absolute time value.

    Returns `(readings, problems)`; an empty problem list means the relations
    hold.
    """
    if len(raw) != TIME_RAW_BYTES:
        return {}, ["time raw readback %d B != %d B"
                    % (len(raw), TIME_RAW_BYTES)]
    t0, t1, t2, cycle = (int.from_bytes(raw[i:i + 8], "big")
                         for i in range(0, TIME_RAW_BYTES, 8))
    readings = {"t0": t0, "t1": t1, "t2": t2, "cycle": cycle}
    return readings, oracle.check_time_value(t0, t1, cycle, t2)


def read_time_raw(board, cfg) -> bytes:
    return board.read_sram(cfg["host_remote"], cfg["tty"], cfg["baud"],
                           TIME_RAW_OFF, TIME_RAW_BYTES,
                           cfg["uart_timeout_ms"], cfg["proc_timeout_s"],
                           profile="vast")


def judge_hart_on_board(board, cfg, rec, entry, case_id, elf) -> dict:
    """Read back and judge the raw cfx_hart capture slots on the board.

    The payload wrote them straight into `SIGNATURE`; the board verdict is the
    same `check_cfx15.expected/check` the RTL leg runs (dynamic `cycle`/`insn`
    slots are predicates).  On success `rec["sig"]` becomes the **normalized**
    stream (one 1 per slot) so it is byte-comparable with the simulator.
    """
    oracle = _load_module(entry.get("case_oracles", {}).get(
        case_id, entry.get("oracle")), "_board_cfx_hart_oracle")
    exp = _hart_expected(entry, case_id, elf)
    nbytes = len(exp) * 8
    try:
        raw = board.read_sram(cfg["host_remote"], cfg["tty"], cfg["baud"],
                              SIGNATURE_OFF, nbytes, cfg["uart_timeout_ms"],
                              cfg["proc_timeout_s"], profile="vast")
    except (DesyncError, RemoteTimeout) as exc:
        rec["status"] = "FAIL"
        rec["error"] = "hart raw readback failed: %s" % exc
        return rec
    rec["raw_sig"] = raw
    rec["hart_trace"] = hart_trace(exp, raw)
    try:
        got = oracle.unpack(raw)
    except oracle.OracleError as exc:
        rec["status"] = "FAIL"
        rec["error"] = "hart raw signature: %s" % exc
        return rec
    problems = oracle.check(got, exp)
    if problems:
        rec["status"] = "FAIL"
        rec["error"] = "; ".join(filter(None, [rec.get("error")] + problems))
        rec["raw_slots"] = got
        return rec
    rec["raw_slots"] = got
    rec["sig"] = b"".join((1).to_bytes(8, "big") for _ in exp)
    return rec


def run_halt_case(board, cfg, *, image: str, tag: str) -> dict:
    """PASS = core stopped without committing EXIT_BLOCK; code 126 = FAIL.

    The payload writes a marker word just before the halt-triggering register
    write; the host reads it back after the deadline. A HALTED verdict
    therefore requires `marker == BOARD_HALT_MARK` (the payload really executed
    up to the write), not merely "no EXIT_BLOCK" (reviewer F2).
    """
    desync_events: list[str] = []
    program_log = None
    settle_ms = None
    for attempt in range(1, cfg["max_reburn"] + 1):
        try:
            if not getattr(board, "programmed", False):
                program_log = board.reburn(
                    cfg["vivado_lab"], cfg["program_tcl"], cfg["bit_name"],
                    "%s-%d" % (tag, attempt))
                settle_ms = board.settle(
                    cfg["host_remote"], cfg["tty"], cfg["baud"],
                    cfg["uart_timeout_ms"], cfg["settle_timeout_ms"],
                    cfg["settle_interval_ms"], profile="vast")
                board.probe_version(cfg["host_remote"], cfg["tty"],
                                    cfg["baud"], cfg["uart_timeout_ms"],
                                    expect_zero=True, profile="vast")
                setattr(board, "programmed", True)
            try:
                load = board.load(
                    cfg["host_remote"], cfg["tty"], cfg["baud"], image,
                    cfg["load_timeout_ms"],
                    max(cfg["proc_timeout_s"], cfg["case_timeout_s"] + 30),
                    profile="vast", wait_exit_off=EXIT_BLOCK_OFF,
                    wait_exit_ms=cfg["case_timeout_s"] * 1000)
            except RemoteTimeout:
                # The remote `timeout` fired before the host's own wait-exit
                # deadline (proc timeout >= case timeout + 30 avoids the race,
                # but an ssh stall can still land here): the guest never
                # committed a block -> the action halted the core.
                load = None
            setattr(board, "programmed", False)   # the next case re-programs
            if load is None or load.returncode == 3:
                # Deadline reached without a committed block: read the marker
                # the payload wrote just before the halt write.
                base = {"attempts": attempt, "program_log": program_log,
                        "settle_ms": settle_ms, "desync_events": desync_events,
                        "raw_exitblock": ""}
                try:
                    board.probe_version(cfg["host_remote"], cfg["tty"],
                                        cfg["baud"], cfg["uart_timeout_ms"],
                                        expect_zero=False, profile="vast")
                    link = "alive"
                except DesyncError:
                    link = "dead"
                marker, err = _halt_marker(board, cfg)
                rec = dict(base, link=link, halt_marker=marker)
                if err:
                    return dict(rec, status="FAIL", error=err)
                want = _power_gen().BOARD_HALT_MARK
                if marker != want:
                    return dict(rec, status="FAIL",
                                error="halt marker %r != %#x: the payload did "
                                      "not execute up to the halt write"
                                      % (marker, want))
                return dict(rec, status="HALTED", error="")
            if load.returncode != 0:
                err = (load.stderr or b"").decode("utf-8", "replace")
                if any(m in err for m in ("timed out", "tty closed",
                                          "DESYNC", "uart: send",
                                          "uart: receive")):
                    raise DesyncError(err.strip().splitlines()[-1]
                                      if err.strip() else "uart error")
                raise SetupError("%s: --load failed rc=%d: %s"
                                 % (image, load.returncode, err[-400:]))
            block = _exit_block(load.stdout or b"")
            raw = next((ln for ln in (load.stdout or b"").decode(
                "utf-8", "replace").splitlines()
                if ln.startswith("EXITBLOCK ")), "")
            if block is None:
                raise SetupError("%s: no EXITBLOCK line from the host" % image)
            reason, code = block
            if reason == ADP_STOPPED_APPLICATION_EXIT and code == ABORT_CODE:
                return {"status": "FAIL", "attempts": attempt,
                        "program_log": program_log, "settle_ms": settle_ms,
                        "desync_events": desync_events, "link": "alive",
                        "raw_exitblock": raw,
                        "error": "abort path committed code %d: the power "
                                 "action was not taken" % ABORT_CODE}
            return {"status": "FAIL", "attempts": attempt,
                    "program_log": program_log, "settle_ms": settle_ms,
                    "desync_events": desync_events, "link": "alive",
                    "raw_exitblock": raw,
                    "error": "unexpected EXIT_BLOCK reason=0x%x code=%d"
                             % (reason, code)}
        except DesyncError as exc:
            setattr(board, "programmed", False)
            desync_events.append("attempt %d: %s" % (attempt, exc))
            if attempt < cfg["max_reburn"]:
                continue
            return {"status": "DESYNC", "attempts": attempt,
                    "program_log": program_log, "settle_ms": settle_ms,
                    "desync_events": desync_events, "raw_exitblock": "",
                    "error": str(exc)}
    raise SetupError("%s: no result after %d attempts"
                     % (image, cfg["max_reburn"]))


# ---------------------------------------------------------------------------
# Staging (Process-07 §5d: minimal payload, one attempt directory)
# ---------------------------------------------------------------------------
def _next_attempt(remote: str, date: str) -> int:
    import re
    import subprocess
    res = subprocess.run(
        ["ssh", remote, 'ls -1 "$HOME"/fpga 2>/dev/null | grep -E '
         "'^%s-[0-9]+-%s$'" % (TASK, date)],
        stdin=subprocess.DEVNULL, capture_output=True, timeout=60)
    pattern = re.compile(r"^%s-(\d+)-%s$" % (re.escape(TASK),
                                             re.escape(date)))
    used = [int(m.group(1)) for m in
            (pattern.match(line) for line in res.stdout.decode().split())
            if m]
    return max(used, default=0) + 1


def stage_payload(board_dir: Board, files: dict, readme: str) -> None:
    for src, name in files.items():
        board_dir.stage(Path(src), name)
    import os
    tmp = Path("/tmp/opencode/%s/README-%d" % (TASK, os.getpid()))
    tmp.parent.mkdir(parents=True, exist_ok=True)
    tmp.write_text(readme, encoding="utf-8")
    board_dir.stage(tmp, "README")


def make_readme(files: dict, cases=None) -> str:
    lines = ["task=%s" % TASK]
    for src, name in files.items():
        lines.append("payload=%s md5=%s" % (name, md5(Path(src).read_bytes())))
    cfx = sorted({CASE_INDEX[c][0] for c in (cases or ALL_CASES)})
    lines.append("purpose=cfx board probe (%s): hmon +0x2000 load -> "
                 "VERSION/MAILBOX release -> EXIT_BLOCK/SIGNATURE; halt cases "
                 "write a marker before the stop write" % ",".join(cfx))
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# Selftest (no board, no ssh)
# ---------------------------------------------------------------------------
class _FakeBoard:
    def __init__(self, script):
        self.script = list(script)
        self.programmed = False
        self.calls = []

    def reburn(self, vivado_lab, tcl, bit, tag):
        self.calls.append(("reburn", tag))
        return "program-%s.log" % tag

    def settle(self, *a, **k):
        self.calls.append(("settle", k.get("profile")))
        return 11.0

    def probe_version(self, *a, **k):
        self.calls.append(("probe", k.get("expect_zero")))
        return b"\x00" * 8

    def load(self, *a, **k):
        item = self.script.pop(0) if self.script else b"ZERO" * 16
        if isinstance(item, Exception):
            raise item
        import types
        if item == b"TIMEOUT":
            return types.SimpleNamespace(returncode=3, stdout=b"", stderr=b"")
        return types.SimpleNamespace(
            returncode=0, stdout=b"EXITBLOCK " + item.hex().encode() + b"\n",
            stderr=b"")

    def read_sram(self, *a, **k):
        item = self.script.pop(0) if self.script else b"\x00" * 8
        if isinstance(item, Exception):
            raise item
        return item


def _cfg(**over):
    cfg = {"vivado_lab": "vivado_lab", "program_tcl": "program.tcl",
           "bit_name": "bit", "host_remote": "./host", "tty": "/dev/null",
           "baud": 115200, "uart_timeout_ms": 10, "load_timeout_ms": 10,
           "proc_timeout_s": 10, "max_reburn": 3, "case_timeout_s": 1,
           "settle_timeout_ms": 1000, "settle_interval_ms": 10}
    cfg.update(over)
    return cfg


def selftest() -> int:
    import board_vast_smoke as S
    ok = True

    def expect(name, cond, actual=None):
        nonlocal ok
        if cond:
            print("  [PASS] %s" % name)
        else:
            ok = False
            print("  [FAIL] %s: actual=%r" % (name, actual))

    block = (ADP_STOPPED_APPLICATION_EXIT.to_bytes(8, "big")
             + (0).to_bytes(8, "big"))
    for cfx, case_id, flip_slot in (("power", "arch-power-001", 11),
                                    ("hmon", "arch-hmon-001", 15),
                                    ("hmon", "arch-hmon-002", 1),
                                    ("time", "arch-time-001", 3),
                                    ("time", "arch-time-002", 1),
                                    ("smon", "arch-smon-001", 15),
                                    ("smon", "arch-smon-002", 2),
                                    ("ptw", "arch-ptw-vast-001", 13),
                                    ("umon", "arch-umon-vast-001", 5),
                                    ("cache", "arch-cache-001", 10),
                                    ("cache", "arch-cache-002", 3),
                                    ("cache", "arch-cache-003", 1)):
        want = expected_signature(case_id)
        fb = _FakeBoard([block, want])
        rec = S.run_case(fb, _cfg(), image="a.bin", expect_exit=0,
                         expect_sig=want, tag="sig-pass-%s" % case_id)
        expect("%s signature PASS (%d B)" % (case_id, len(want)),
               rec["status"] == "PASS", rec["status"])
        expect("%s raw EXITBLOCK captured" % case_id,
               (rec.get("raw_exitblock") or "").startswith("EXITBLOCK "),
               rec.get("raw_exitblock"))

        bad = bytearray(want)
        bad[flip_slot * 8 + 7] ^= 0x1
        fb = _FakeBoard([block, bytes(bad)])
        rec = S.run_case(fb, _cfg(), image="a.bin", expect_exit=0,
                         expect_sig=want, tag="sig-fail-%s" % case_id)
        expect("%s flipped slot %d FAIL" % (case_id, flip_slot),
               rec["status"] == "FAIL", rec["status"])
        expect("%s FAIL names byte %d" % (case_id, flip_slot * 8 + 7),
               ("sig[%d]" % (flip_slot * 8 + 7)) in rec["error"],
               rec["error"])

    marker = _power_gen().BOARD_HALT_MARK.to_bytes(8, "big")
    fb = _FakeBoard([b"TIMEOUT", marker])
    rec = run_halt_case(fb, _cfg(), image="a.bin", tag="halt-pass")
    expect("halted core + marker HALTED", rec["status"] == "HALTED",
           rec["status"])
    expect("halt marker captured", rec.get("halt_marker") ==
           _power_gen().BOARD_HALT_MARK, rec.get("halt_marker"))

    fb = _FakeBoard([b"TIMEOUT", b"\x00" * 8])
    rec = run_halt_case(fb, _cfg(), image="a.bin", tag="halt-nomark")
    expect("halt without marker FAIL", rec["status"] == "FAIL", rec["status"])

    abort = (ADP_STOPPED_APPLICATION_EXIT.to_bytes(8, "big")
             + ABORT_CODE.to_bytes(8, "big"))
    fb = _FakeBoard([abort])
    rec = run_halt_case(fb, _cfg(), image="a.bin", tag="halt-abort")
    expect("abort code 126 FAIL", rec["status"] == "FAIL", rec["status"])

    # 注册表：各 cfx 的用例都能在 --list 的同一张表里解析。
    expect("registry covers power+hmon+time+hart+ddr+ptw+pmem+smon+umon+cache",
           {CASE_INDEX[c][0] for c in ALL_CASES}
           == {"power", "hmon", "time", "hart", "ddr", "ptw", "pmem", "smon",
               "umon", "cache"},
           sorted({CASE_INDEX[c][0] for c in ALL_CASES}))

    # cfx15 hart：raw 槽必须与 RTL 腿一样过同一 oracle（动态槽是谓词），
    # 归一化签名才能与仿真逐字节比。两向：合法 raw ⇒ PASS；改坏固定槽 ⇒ FAIL。
    import shutil
    import tempfile
    tmp_base = Path("/tmp/opencode") / TASK
    tmp_base.mkdir(parents=True, exist_ok=True)
    hart_work = Path(tempfile.mkdtemp(prefix="board-cfx-hart-", dir=tmp_base))
    try:
        def _raw_from(expected):
            vals = []
            for _name, exp in expected:
                if isinstance(exp, tuple):
                    kind = exp[0]
                    if kind == ">":
                        v = exp[1] + 1
                    elif kind == ">slot":
                        v = vals[exp[1]] + 1
                    elif kind == "range":
                        v = exp[1]
                    elif kind == "slot":
                        v = vals[exp[1]]
                    else:
                        v = 0
                else:
                    v = exp
                vals.append(v & ((1 << 64) - 1))
            return b"".join(v.to_bytes(8, "big") for v in vals)

        for case_id in ("arch-hart-001", "arch-hart-004"):
            entry, _cfx, _kind = _registry_entry(case_id)
            flat = build(case_id, hart_work / case_id, semihost=False)
            elf = flat.with_suffix(".elf")
            expected = _hart_expected(entry, case_id, elf)
            raw = _raw_from(expected)
            want = expected_signature(case_id, elf)
            fb = _FakeBoard([block, raw])
            rec = S.run_case(fb, _cfg(), image="a.bin", expect_exit=0,
                             expect_sig=None, tag="hart-pass-%s" % case_id)
            rec = judge_hart_on_board(fb, _cfg(), rec, entry, case_id, elf)
            expect("%s raw oracle PASS (%d slots, %d B norm)"
                   % (case_id, len(expected), len(want)),
                   rec["status"] == "PASS" and rec.get("sig") == want,
                   (rec["status"], rec.get("error")))
            # 固定槽（非谓词）改一位 ⇒ oracle 必红。
            fixed = next(i for i, (_n, e) in enumerate(expected)
                         if not isinstance(e, tuple))
            bad = bytearray(raw)
            bad[fixed * 8 + 7] ^= 0x1
            fb = _FakeBoard([block, bytes(bad)])
            rec = S.run_case(fb, _cfg(), image="a.bin", expect_exit=0,
                             expect_sig=None, tag="hart-fail-%s" % case_id)
            rec = judge_hart_on_board(fb, _cfg(), rec, entry, case_id, elf)
            expect("%s flipped fixed slot %d FAIL" % (case_id, fixed),
                   rec["status"] == "FAIL", rec["status"])
    finally:
        shutil.rmtree(hart_work, ignore_errors=True)

    # cfx5 cache：板/仿真镜像均用 `cache_rtl.lds`，仅 `TBOARD` 不同（板=1），期望来自
    # `cache_oracle.expected()`。
    cache_work = Path(tempfile.mkdtemp(prefix="board-cfx-cache-", dir=tmp_base))
    try:
        for case_id, slots in (("arch-cache-001", 21), ("arch-cache-002", 12),
                               ("arch-cache-003", 16)):
            flat = build(case_id, cache_work / case_id, semihost=False)
            want = expected_signature(case_id)
            expect("cache %s board image + expected (%d slots)" %
                   (case_id, slots),
                   flat.is_file() and 0 < flat.stat().st_size <= 0xA000
                   and len(want) == slots * 8,
                   (flat.stat().st_size if flat.is_file() else None,
                    len(want)))
    finally:
        shutil.rmtree(cache_work, ignore_errors=True)

    # cfx32 pmem：期望流由 `check_pmem.expected()` 派生（cause_ip 槽取本 ELF
    # 符号），board 读回必须逐字节相等；改坏槽 0 ⇒ 必红。
    pmem_work = Path(tempfile.mkdtemp(prefix="board-cfx-pmem-", dir=tmp_base))
    try:
        case_id = "arch-pmem-vast-001"
        entry, _cfx, _kind = _registry_entry(case_id)
        flat = build(case_id, pmem_work, semihost=False)
        elf = flat.with_suffix(".elf")
        want = expected_signature(case_id, elf)
        expect("pmem expected stream (%d slots)" % (len(want) // 8),
               len(want) == 69 * 8, len(want))
        fb = _FakeBoard([block, want])
        rec = S.run_case(fb, _cfg(), image="a.bin", expect_exit=0,
                         expect_sig=want, tag="pmem-pass")
        expect("pmem signature PASS", rec["status"] == "PASS", rec["status"])
        bad = bytearray(want)
        bad[7] ^= 0x1
        fb = _FakeBoard([block, bytes(bad)])
        rec = S.run_case(fb, _cfg(), image="a.bin", expect_exit=0,
                         expect_sig=want, tag="pmem-fail")
        expect("pmem flipped slot 0 FAIL", rec["status"] == "FAIL",
               rec["status"])
        pmem_board = _defsyms(REGISTRY["pmem"], None, case_id, board=True)
        pmem_sim = _defsyms(REGISTRY["pmem"], None, case_id, board=False)
        expect("pmem defsyms TBOARD board/sim differ",
               "TBOARD=0x1" in pmem_board and "TBOARD=0x0" in pmem_sim,
               (pmem_board, pmem_sim))
    finally:
        shutil.rmtree(pmem_work, ignore_errors=True)

    # cfx62 time：板上关系判据的独立复核（两个方向）+ 汇编期开关接线。
    t_oracle = _time_oracle()

    def _raw(*values):
        return b"".join(v.to_bytes(8, "big") for v in values)

    readings, problems = time_raw_problems(
        _raw(0x1000, 0x1100, 0x1105, 0x1108), t_oracle)
    expect("time raw relations PASS",
           not problems and readings.get("t1") == 0x1100, (readings, problems))
    readings, problems = time_raw_problems(
        _raw(0x1000, 0x1000, 0x1005, 0x1008), t_oracle)
    expect("time raw non-increasing FAIL",
           bool(problems) and readings.get("t1") == readings.get("t0"),
           (readings, problems))
    readings, problems = time_raw_problems(
        _raw(0x1000, 0x1100, 0x1105, 0x1004), t_oracle)
    expect("time raw cycle-before-value FAIL", bool(problems),
           (readings, problems))
    readings, problems = time_raw_problems(_raw(0x1000, 0x1100), t_oracle)
    expect("time raw short read FAIL", bool(problems), (readings, problems))

    board_defs = _defsyms(REGISTRY["time"], t_oracle, "arch-time-001",
                          board=True)
    sim_defs = _defsyms(REGISTRY["time"], t_oracle, "arch-time-001",
                        board=False)
    expect("time defsyms TBOARD board/sim differ",
           "TBOARD=0x1" in board_defs and "TBOARD=0x0" in sim_defs
           and "TCASE=0x1" in board_defs and "TMODE=0x3" in board_defs,
           (board_defs, sim_defs))
    hart_board = _hart_defsyms(t_oracle, "arch-hart-001", board=True)
    hart_sim = _hart_defsyms(t_oracle, "arch-hart-001", board=False)
    hart_u = _hart_defsyms(t_oracle, "arch-hart-004", board=True)
    expect("hart defsyms TMODE/TBOARD (001=H board, 004=U board)",
           "TMODE=0x3" in hart_board and "TBOARD=0x1" in hart_board
           and "TBOARD=0x0" in hart_sim and "TMODE=0x0" in hart_u,
           (hart_board, hart_sim, hart_u))
    ptw_board = _defsyms(REGISTRY["ptw"], None, "arch-ptw-vast-001",
                         board=True)
    ptw_sim = _defsyms(REGISTRY["ptw"], None, "arch-ptw-vast-001",
                       board=False)
    expect("ptw defsyms TBOARD board/sim differ",
           "TBOARD=0x1" in ptw_board and "TBOARD=0x0" in ptw_sim,
           (ptw_board, ptw_sim))
    smon_oracle = _load_module(SMON_ORACLE, "_board_cfx_smon_oracle")
    smon_board = _defsyms(REGISTRY["smon"], smon_oracle, "arch-smon-001",
                          board=True)
    smon_sim = _defsyms(REGISTRY["smon"], smon_oracle, "arch-smon-001",
                        board=False)
    expect("smon defsyms TBOARD board/sim differ",
           "TBOARD=0x1" in smon_board and "TBOARD=0x0" in smon_sim
           and "SMON_CASE=0x1" in smon_board,
           (smon_board[:6], smon_sim[:6]))
    umon_board = _defsyms(REGISTRY["umon"], None, "arch-umon-vast-001",
                          board=True)
    umon_sim = _defsyms(REGISTRY["umon"], None, "arch-umon-vast-001",
                        board=False)
    expect("umon defsyms TBOARD board/sim differ",
           "TBOARD=0x1" in umon_board and "TBOARD=0x0" in umon_sim,
           (umon_board, umon_sim))
    cache_oracle = _load_module(REGISTRY["cache"]["oracle"],
                                "_board_cfx_cache_oracle")
    cache_board = _defsyms(REGISTRY["cache"], cache_oracle, "arch-cache-001",
                           board=True)
    cache_sim = _defsyms(REGISTRY["cache"], cache_oracle, "arch-cache-001",
                         board=False)
    expect("cache defsyms CCASE/TMODE/TBOARD (001 board/sim)",
           "CCASE=0x1" in cache_board and "TMODE=0x3" in cache_board
           and "TBOARD=0x1" in cache_board and "TBOARD=0x0" in cache_sim,
           (cache_board, cache_sim))
    expect("cache defsyms case map (002=2, 003=3)",
           "CCASE=0x2" in _cache_defsyms(cache_oracle, "arch-cache-002", True)
           and "CCASE=0x3" in _cache_defsyms(cache_oracle, "arch-cache-003",
                                             True),
           (_cache_defsyms(cache_oracle, "arch-cache-002", True),
            _cache_defsyms(cache_oracle, "arch-cache-003", True)))
    expect("halt cases come last",
           list(ALL_CASES) == ([c for c in ALL_CASES
                                if CASE_INDEX[c][1] == "signature"]
                               + [c for c in ALL_CASES
                                  if CASE_INDEX[c][1] == "halt"]),
           ALL_CASES)

    print("board_cfx_run: selftest %s" % ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


# ---------------------------------------------------------------------------
def main(argv=None) -> int:
    global TASK
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--case", default=",".join(ALL_CASES),
                    help="comma list of %s" % ",".join(ALL_CASES))
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--build-only", default=None,
                    help="build the payloads into this directory and stop")
    ap.add_argument("--sim-preflight", default=None, metavar="SIM",
                    help="build the semihosting variant and validate the slot "
                         "bodies in this chipyard simulator before hardware")
    ap.add_argument("--remote", default="fire")
    ap.add_argument("--board-dir", default=None,
                    help="~/fpga/<task>-<attempt>-<date> (required to run)")
    ap.add_argument("--attempt", type=int, default=None)
    ap.add_argument("--date", default=None)
    ap.add_argument("--tty", default="/dev/ttyUSB0")
    ap.add_argument("--baud", type=int, default=115200)
    ap.add_argument("--uart-timeout-ms", type=int, default=10000)
    ap.add_argument("--load-timeout-ms", type=int, default=60000)
    ap.add_argument("--proc-timeout-s", type=int, default=120)
    ap.add_argument("--case-timeout-s", type=int, default=120)
    ap.add_argument("--bit", default=str(DEFAULT_BIT))
    ap.add_argument("--bit-name", default="top_genesys2_vast_50mhz.bit")
    ap.add_argument("--program-tcl",
                    default=str(REPO / "hdl/board-genesys2/program.tcl"))
    ap.add_argument("--vivado-lab", default=DEFAULT_VIVADO_LAB)
    ap.add_argument("--host", default=str(DEFAULT_HOST))
    ap.add_argument("--max-reburn", type=int, default=3)
    ap.add_argument("--settle-timeout-ms", type=int, default=120000)
    ap.add_argument("--settle-interval-ms", type=int, default=20)
    ap.add_argument("--work-dir", default=None)
    ap.add_argument("--json-out", default=None)
    ap.add_argument("--task", default=TASK,
                    help="task id used for the board directory name and the "
                         "staged README (default %s)" % TASK)
    args = ap.parse_args(argv)
    TASK = args.task

    if args.list:
        for name in ALL_CASES:
            cfx, kind = CASE_INDEX[name]
            print("%-16s %-6s %s" % (name, cfx, kind))
        return 0
    if args.selftest:
        return selftest()

    cases = [c.strip() for c in args.case.split(",") if c.strip()]
    unknown = [c for c in cases if c not in ALL_CASES]
    if unknown:
        print("board_cfx_run: unknown case(s) %s" % unknown, file=sys.stderr)
        return 2
    if cases != ([c for c in cases if CASE_INDEX[c][1] == "signature"]
                 + [c for c in cases if CASE_INDEX[c][1] == "halt"]):
        print("board_cfx_run: halt cases must come last (got %s)"
              % cases, file=sys.stderr)
        return 2
    import paths
    work = Path(args.work_dir or args.build_only) if (
        args.work_dir or args.build_only) else Path(
        paths.test_artifacts_dir()) / "arch" / "cfx_board"
    work = work.resolve()
    work.mkdir(parents=True, exist_ok=True)
    if args.sim_preflight:
        sim = Path(args.sim_preflight)
        if not sim.is_file():
            print("board_cfx_run: SETUP ERROR: missing simulator %s" % sim,
                  file=sys.stderr)
            return 2
        try:
            return sim_preflight(sim, work / "sim-preflight", cases)
        except SetupError as exc:
            print("board_cfx_run: SETUP ERROR: %s" % exc, file=sys.stderr)
            return 2
    try:
        built = {}
        for case_id in cases:
            built[case_id] = build(case_id, work / case_id)
        if args.build_only:
            for case_id, path in built.items():
                print("BUILT %-16s %s" % (case_id, path))
            return 0
        import datetime
        date = args.date or datetime.date.today().isoformat()
        board_dir = args.board_dir
        if not board_dir:
            attempt = args.attempt or _next_attempt(args.remote, date)
            board_dir = "~/fpga/%s-%d-%s" % (TASK, attempt, date)
        host_bin = Path(args.host)
        bit = Path(args.bit)
        tcl = Path(args.program_tcl)
        for path, what in ((host_bin, "host tool"), (bit, "bitstream"),
                           (tcl, "program.tcl")):
            if not path.is_file():
                raise SetupError("missing %s: %s" % (what, path))
        import board_vast_smoke as S
        for case_id, path in built.items():
            S.check_image_size(path)
    except SetupError as exc:
        print("board_cfx_run: SETUP ERROR: %s" % exc, file=sys.stderr)
        return 2

    board = Board(args.remote, board_dir)
    board.make_dir()
    files = {str(bit): args.bit_name, str(host_bin): host_bin.name,
             str(tcl): tcl.name}
    for case_id, path in built.items():
        files[str(path)] = "%s.bin" % case_id
    stage_payload(board, files, make_readme(files, cases))

    cfg = {"vivado_lab": args.vivado_lab, "program_tcl": tcl.name,
           "bit_name": args.bit_name,
           "host_remote": "./%s" % host_bin.name, "tty": args.tty,
           "baud": args.baud, "uart_timeout_ms": args.uart_timeout_ms,
           "load_timeout_ms": args.load_timeout_ms,
           "proc_timeout_s": args.proc_timeout_s,
           "case_timeout_s": args.case_timeout_s,
           "max_reburn": args.max_reburn,
           "settle_timeout_ms": args.settle_timeout_ms,
           "settle_interval_ms": args.settle_interval_ms}
    records = []
    failed = False
    raw_dir = work / "board_raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    for case_id in cases:
        image = "%s.bin" % case_id
        entry = REGISTRY[CASE_INDEX[case_id][0]]
        elf = built[case_id].with_suffix(".elf")
        try:
            if CASE_INDEX[case_id][1] == "signature":
                if entry.get("judge") == "hart":
                    # raw slots are judged after the run; do not compare them
                    # with the normalized expected stream inside run_case.
                    rec = S.run_case(board, cfg, image=image, expect_exit=0,
                                     expect_sig=None, tag=case_id)
                    if rec["status"] == "PASS":
                        rec = judge_hart_on_board(board, cfg, rec, entry,
                                                  case_id, elf)
                else:
                    rec = S.run_case(board, cfg, image=image, expect_exit=0,
                                     expect_sig=expected_signature(case_id,
                                                                   elf),
                                     tag=case_id)
            else:
                rec = run_halt_case(board, cfg, image=image, tag=case_id)
        except SetupError as exc:
            print("board_cfx_run: SETUP ERROR: %s" % exc, file=sys.stderr)
            return 2
        rec["case"] = case_id
        raw_cases = REGISTRY[CASE_INDEX[case_id][0]].get("raw_cases", ())
        if case_id in raw_cases and rec["status"] == "PASS":
            # 板上关系判据的独立复核：读回原始读数，不采信探针的谓词槽
            # （判据函数 = `time_oracle.check_time_value`，与 RTL 腿共用）。
            try:
                raw = read_time_raw(board, cfg)
            except (DesyncError, RemoteTimeout) as exc:
                rec["status"] = "FAIL"
                rec["error"] = "time raw readback failed: %s" % exc
            else:
                readings, problems = time_raw_problems(raw, _time_oracle())
                rec["time_raw"] = readings
                if problems:
                    rec["status"] = "FAIL"
                    rec["error"] = "; ".join(
                        filter(None, [rec.get("error")] + problems))
        records.append(rec)
        raw_line = rec.get("raw_exitblock") or ""
        time_line = ""
        readings = rec.get("time_raw") or {}
        if readings.get("t0") is not None:
            time_line = ("time t0=%#x t1=%#x t2=%#x cycle=%#x delta=%#x"
                         % (readings["t0"], readings["t1"], readings["t2"],
                            readings["cycle"],
                            (readings["t1"] - readings["t0"])
                            & ((1 << 64) - 1)))
        (raw_dir / ("%s.txt" % case_id)).write_text(
            "status=%s attempts=%d link=%s marker=%r\n%s\n%s\n%s\n"
            % (rec["status"], rec["attempts"], rec.get("link", ""),
               rec.get("halt_marker"), time_line,
               rec.get("hart_trace", ""),
               raw_line or "(no EXITBLOCK line)"),
            encoding="utf-8")
        print("[%s] %-16s attempts=%d%s%s"
              % (rec["status"], case_id, rec["attempts"],
                 (" link=%s" % rec["link"]) if rec.get("link") else "",
                 (" marker=%#x" % rec["halt_marker"])
                 if rec.get("halt_marker") is not None else
                 (" | " + rec["error"]) if rec.get("error") else ""))
        if time_line:
            print("        %s  (saved to board_raw/%s.txt)"
                  % (time_line, case_id))
        if rec.get("hart_trace"):
            print("        %s  (saved to board_raw/%s.txt)"
                  % (rec["hart_trace"], case_id))
        if raw_line:
            print("        %s  (saved to board_raw/%s.txt)" % (raw_line,
                                                              case_id))
        if rec["status"] not in ("PASS", "HALTED"):
            failed = True
    if args.json_out:
        out = []
        for rec in records:
            item = dict(rec)
            if isinstance(item.get("sig"), (bytes, bytearray)):
                item["sig"] = item["sig"].hex()
            if isinstance(item.get("raw_sig"), (bytes, bytearray)):
                item["raw_sig"] = item["raw_sig"].hex()
            out.append(item)
        Path(args.json_out).write_text(json.dumps(out, indent=2) + "\n")
    print("board_cfx_run: %d case(s), %s"
          % (len(records), "FAIL" if failed else "PASS"))
    return 1 if failed else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SetupError as exc:
        print("board_cfx_run: SETUP ERROR: %s" % exc, file=sys.stderr)
        sys.exit(2)

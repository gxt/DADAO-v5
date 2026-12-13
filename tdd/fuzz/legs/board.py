#!/usr/bin/env python3
"""board 腿：随机镜像 → Genesys2（WuqingTinyFPGAConfig）观测面。

板上没有逐指令 trace，可观测面只有三样（`sdd/contracts/contract-semihosting.md`
§5 与 `sdd/spec/Kaiwu` §6.2.1 的判完成口径）：

* ``EXIT_BLOCK``：``+0x30`` 原因码 / ``+0x38`` 退出码；
* 结果缓冲（= 清单 ``layout.result_base``）：收尾 ``SYS_WRITE`` 写出的
  ``8 × len(RESULT_REGS)`` 字节（板上再从 SRAM 读回一份，与控制台流互证）；
* 宿主进程退出码：``SYS_EXIT`` 的退出码原样传播（`hdl/host/dadao_tsi_host.cc`）。

两方对照：**QEMU** 跑同一份 sim ELF，其 semihosting 字节流 = 期望签名、进程码
= 期望退出码；**IDL** 跑同一 ELF 给出退出码/停机判据。板上结果三方同判，
任一方不同即 FAIL。

装载/读回走 `tdd/unit/host/board_common.py`（与 `board_inst_run.py` 同一条
多 release 协议、同一个 ``.dadao/board.lock``）；本文件只管「装配哪种镜像、
拿什么期望值、怎么判」。批量期间整批持板锁，编程前用 ``ps`` 排除其它会话
遗留的 ``vivado_lab``/``dadao_tsi_host`` 进程；传输失步按 `run_loaded_case`
的 ``--max-reburn``（默认 3）重烧，不把传输错误算成用例失败。

trap-mode 不在本腿范围：随机主体的 trap/异常语义在 hmon 路径上另有寄存器现场
要求，先由主线随机流（无访存/无控制流/无异常）建立基线。
"""
from __future__ import annotations

import hashlib
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FUZZ = HERE.parent
ROOT = FUZZ.parents[1]

sys.dont_write_bytecode = True
os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")
for _extra in ("tools/infra", "hdl/tools/chipyard", "tdd/tools/lib",
               "idl/tools", "tdd/shared", "tdd/unit/host"):
    sys.path.insert(0, str(ROOT / _extra))
sys.path.insert(0, str(FUZZ))

import idl_exec_trace  # noqa: E402
import legs.idl as idl_leg  # noqa: E402
import legs.qemu as qemu_leg  # noqa: E402
import layout  # noqa: E402

from board_common import (  # noqa: E402
    Board, SetupError, board_lock, run_loaded_case,
)

DEFAULT_HOST = ROOT / ".work" / "build" / "host" / "dadao_tsi_host"
DEFAULT_PROGRAM_TCL = ROOT / "hdl" / "board-genesys2" / "program.tcl"
DEFAULT_VIVADO_LAB = "/tools/Xilinx/2025.1.1/Vivado_Lab/bin/vivado_lab"
DEFAULT_REMOTE = "fire"
DEFAULT_TTY = "/dev/ttyUSB0"
DEFAULT_BAUD = 115200
DEFAULT_TIMEOUT = 300


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _offsets(lay: layout.Layout) -> tuple[int, int]:
    """(结果缓冲偏移, 退出块偏移) —— 板级 ``--read`` 用的是 SRAM 内偏移。"""
    sig = lay.result_base - lay.ram_base
    exit_block = lay.exit_block - lay.ram_base
    if sig < 0 or exit_block < 0:
        raise SetupError("结果缓冲/退出块不在 RAM 窗口内，拒绝上板")
    return sig, exit_block


def config(*, toolchain, bootrom, qemu, remote: str, directory: str,
           bit: str, tty: str = DEFAULT_TTY, baud: int = DEFAULT_BAUD,
           host=None, program_tcl=None, vivado_lab=None,
           max_reburn: int = 3, lock_timeout=None,
           uart_timeout_ms: int = 10000, load_timeout_ms: int = 60000,
           proc_timeout_s: int = 180, settle_timeout_ms: int = 120000,
           settle_interval_ms: int = 20,
           inject_sig_flip: int | None = None) -> dict:
    """板级配置：`run_loaded_case` 的 cfg 键 + 本腿自己的路径。"""
    host = Path(host) if host else DEFAULT_HOST
    program_tcl = Path(program_tcl) if program_tcl else DEFAULT_PROGRAM_TCL
    bit = Path(bit)
    return {
        "remote": remote,
        "dir": str(directory).rstrip("/"),
        "toolchain": str(toolchain),
        "bootrom": str(bootrom),
        "qemu": str(qemu),
        "host": str(host),
        "host_remote": f"./{host.name}",
        "bit": str(bit),
        "bit_name": bit.name,
        # `reburn` 在板上目录里执行，`-source` 只认文件名；staging 用本地路径。
        "program_tcl": program_tcl.name,
        "program_tcl_local": str(program_tcl),
        "vivado_lab": str(vivado_lab or DEFAULT_VIVADO_LAB),
        "tty": tty,
        "baud": int(baud),
        "max_reburn": int(max_reburn),
        "lock_timeout": lock_timeout,
        "uart_timeout_ms": int(uart_timeout_ms),
        "load_timeout_ms": int(load_timeout_ms),
        "proc_timeout_s": int(proc_timeout_s),
        "settle_timeout_ms": int(settle_timeout_ms),
        "settle_interval_ms": int(settle_interval_ms),
        "inject_sig_flip": inject_sig_flip,
        "inject_used": [False],
    }


# ---------------------------------------------------------------------------
# 板锁内的现场检查
# ---------------------------------------------------------------------------
PS_CMD = ("ps -eo pid=,args= | grep -E '[v]ivado_lab|[d]adao_tsi_host' "
          "| grep -v 'bash -c' || true")


def ps_check(board) -> None:
    """编程前排除其它会话遗留的板访问进程（板锁只约束守约者）。"""
    res = board.run(PS_CMD)
    lines = [line.strip() for line in
             res.stdout.decode("utf-8", "replace").splitlines() if line.strip()]
    if lines:
        raise SetupError("board 忙：板锁外的 vivado_lab/dadao_tsi_host 进程："
                         + " | ".join(lines[:5]))


# ---------------------------------------------------------------------------
# 一个例子的判据（纯函数，供自检注入）
# ---------------------------------------------------------------------------
def _idl_result_sig(records) -> bytes | None:
    """IDL trace 的结果槽终值（每个结果寄存器取最后一次写回）。"""
    values: dict[int, int] = {}
    for rec in records:
        for name, value in zip(rec.get("dst") or [], rec.get("val") or []):
            if not name.startswith("rd"):
                continue
            reg = int(name[2:])
            if reg in layout.RESULT_REGS:
                values[reg] = int(value, 16)
    if len(values) != len(layout.RESULT_REGS):
        return None
    return b"".join(values[reg].to_bytes(8, "big")
                    for reg in layout.RESULT_REGS)


def verdict(*, index: int, exit_code: int, want: bytes, qemu_rc: int,
            idl_rc, idl_halted: bool, idl_sig: bytes | None, run,
            sig_off: int,
            exit_block_off: int) -> tuple[list[str], dict, dict | None]:
    """QEMU/IDL/board 三方判据；返回 (reasons, 信息, 首个差异)。"""
    reasons: list[str] = []
    info: dict = {}
    diff = None
    sig_len = 8 * len(layout.RESULT_REGS)

    if qemu_rc != exit_code:
        reasons.append(f"QEMU 退出码 {qemu_rc!r} != 清单 {exit_code}")
    if len(want) != sig_len:
        reasons.append(f"QEMU 签名 {len(want)} B != {sig_len} B"
                       f"（{len(layout.RESULT_REGS)} 个结果槽）")
    if idl_rc != exit_code:
        reasons.append(f"IDL 退出码 {idl_rc!r} != 清单 {exit_code}")
    if not idl_halted:
        reasons.append("IDL 未在收尾 semihosting 停机")
    if idl_sig is None:
        reasons.append("IDL trace 缺结果槽终值（结果寄存器未被写回）")
    elif idl_sig != want:
        first = next((pos for pos, (left, right)
                      in enumerate(zip(idl_sig, want)) if left != right), 0)
        reasons.append(f"IDL 签名 byte {first}: idl=0x{idl_sig[first]:02x} "
                       f"oracle=0x{want[first]:02x}")

    if run.status != "DONE":
        reasons.append(f"board {run.status}: {run.error or '无结果'}")
        return reasons, info, diff

    info["exit"] = run.exit
    if run.exit != exit_code:
        reasons.append(f"board 退出码 {run.exit!r} != 清单 {exit_code}")
    if run.sig != want:
        first = next((pos for pos, (left, right)
                      in enumerate(zip(run.sig, want)) if left != right),
                     min(len(run.sig), len(want)))
        got = run.sig[first] if first < len(run.sig) else None
        exp = want[first] if first < len(want) else None
        reasons.append(f"签名 byte {first}: board="
                       f"{'%02x' % got if got is not None else 'missing'} "
                       f"oracle={'%02x' % exp if exp is not None else 'missing'}")
        diff = {"seq": first + 1, "field": "signature",
                "left": None if exp is None else f"0x{exp:02x}",
                "right": None if got is None else f"0x{got:02x}"}
    if run.console != want:
        reasons.append(f"board 控制台 {len(run.console)} B != oracle "
                       f"{len(want)} B")
    block = run.reads.get(exit_block_off, b"")
    if len(block) != 16:
        reasons.append(f"EXIT_BLOCK 读回 {len(block)} B != 16 B")
    else:
        info["exit_reason"] = int.from_bytes(block[:8], "big")
        info["exit_code_word"] = int.from_bytes(block[8:], "big")
        if info["exit_reason"] != layout.ADP_STOPPED_APP_EXIT:
            reasons.append(f"EXIT_BLOCK reason 0x{info['exit_reason']:x} != "
                           f"0x{layout.ADP_STOPPED_APP_EXIT:x}")
        if info["exit_code_word"] != exit_code:
            reasons.append(f"EXIT_BLOCK code 0x{info['exit_code_word']:x} != "
                           f"清单 0x{exit_code:x}")
    info["sig_off"] = sig_off
    return reasons, info, diff


# ---------------------------------------------------------------------------
# 一个例子
# ---------------------------------------------------------------------------
def run_case(*, board, cfg: dict, lay: layout.Layout, index: int, words,
             exit_code: int, entry: int, workdir, repeat: int = 1,
             **_ignored) -> dict:
    """跑一个例子：QEMU/IDL 期望值 → 板上装载/读回 → 三方判据。"""
    stem = f"ex{index:03d}"
    out = Path(workdir) / stem
    out.mkdir(parents=True, exist_ok=True)
    reasons: list[str] = []
    runs: list[dict] = []
    idl_info = None
    qemu_info = None
    first_diff = None
    sig_off, exit_block_off = _offsets(lay)
    sig_len = 8 * len(layout.RESULT_REGS)

    try:
        sim_elf = idl_leg.assemble(words, out, stem, cfg["toolchain"])
        sim_entry = idl_leg.elf_entry(sim_elf)
        if sim_entry != entry:
            raise SetupError(f"sim ELF 入口 0x{sim_entry:016x} != "
                             f"清单 0x{entry:016x}")
        image = layout.emit(words, out, f"{stem}.board", cfg["toolchain"], lay)
    except Exception as exc:
        return _result(index, stem, [f"装配: {type(exc).__name__}: {exc}"],
                       runs, idl_info, qemu_info, None, None, None)

    # -- QEMU：签名 + 退出码 -------------------------------------------------
    try:
        obs = qemu_leg.observe(sim_elf, cfg["bootrom"], cfg["qemu"],
                               out / f"{stem}.qemu.log",
                               out / f"{stem}.semi.out",
                               timeout=cfg.get("qemu_timeout", DEFAULT_TIMEOUT))
        want = obs["guest_out"]
        qemu_rc = obs["qemu_rc"]
    except Exception as exc:
        return _result(index, stem, [f"QEMU oracle: {type(exc).__name__}: {exc}"],
                       runs, idl_info, qemu_info, None, None, None)
    if cfg["inject_sig_flip"] is not None and cfg["inject_used"][0] is False:
        flip = int(cfg["inject_sig_flip"])
        if flip >= len(want):
            return _result(index, stem,
                           [f"--inject-sig-flip {flip} 超出 {len(want)} B"],
                           runs, idl_info, qemu_info, None, None, None)
        mutated = bytearray(want)
        mutated[flip] ^= 0xFF
        want = bytes(mutated)
        cfg["inject_used"][0] = True
    (out / f"{stem}.oracle.sig").write_bytes(want)
    qemu_info = {"rc": qemu_rc, "signature_bytes": len(want),
                 "signature_sha256": _sha256(want)}

    # -- IDL：退出码 / 停机 --------------------------------------------------
    idl_sig = None
    try:
        idl_trace = idl_exec_trace.build_trace(sim_elf, cfg["bootrom"], None)
        idl_sig = _idl_result_sig(idl_trace["records"])
        idl_info = {"exit_code": idl_trace["exit_code"],
                    "halted": idl_trace["halted"],
                    "steps": idl_trace["steps"],
                    "signature_sha256": (_sha256(idl_sig) if idl_sig is not None
                                         else None)}
    except Exception as exc:
        reasons.append(f"IDL: {type(exc).__name__}: {exc}")
        idl_info = None

    payload = Path(image["payload"])
    board.stage(payload, payload.name, check_window=True)

    def persist(load):
        (out / f"{stem}.console").write_bytes(load.stdout)
        (out / f"{stem}.stderr.log").write_bytes(load.stderr)

    for run_no in range(max(1, repeat)):
        try:
            run = run_loaded_case(
                board, cfg, image=Path(image["payload"]).name, tag=stem,
                sig_read=(sig_off, sig_len),
                extra_reads=[(exit_block_off, 16)], on_load=persist)
        except Exception as exc:
            reasons.append(f"run{run_no}: board: {type(exc).__name__}: {exc}")
            break
        (out / f"{stem}.board.sig").write_bytes(run.sig)
        block = run.reads.get(exit_block_off, b"")
        (out / f"{stem}.exit_block.bin").write_bytes(block)
        case_reasons, info, diff = verdict(
            index=index, exit_code=exit_code, want=want, qemu_rc=qemu_rc,
            idl_rc=(idl_info or {}).get("exit_code"),
            idl_halted=bool((idl_info or {}).get("halted")),
            idl_sig=idl_sig, run=run, sig_off=sig_off,
            exit_block_off=exit_block_off)
        if idl_info is None:
            case_reasons = [reason for reason in case_reasons
                            if not reason.startswith(("IDL ", "IDL trace"))]
        reasons.extend(f"run{run_no}: {reason}" for reason in case_reasons)
        if first_diff is None:
            first_diff = diff
        runs.append({
            "run": run_no, "status": run.status, "attempts": run.attempts,
            "exit": run.exit,
            "sig_bytes": len(run.sig), "sig_sha256": _sha256(run.sig),
            "console_bytes": len(run.console),
            "console_sha256": _sha256(run.console),
            "exit_block": block.hex(),
            "program_log": run.program_log,
            "desync_events": run.desync_events,
            "settle_ms": run.settle_ms, **info,
        })
        if run.status != "DONE":
            break

    if len(runs) > 1 and len({r["sig_sha256"] for r in runs}) != 1:
        reasons.append("同一镜像多次上板签名不一致（确定性失败）")

    return _result(index, stem, reasons, runs, idl_info, qemu_info,
                   first_diff, want, runs[0] if runs else None)


def _result(index, stem, reasons, runs, idl_info, qemu_info, diff, want,
            first) -> dict:
    sig_len = 8 * len(layout.RESULT_REGS)
    if not reasons:
        detail = f"IDL↔QEMU↔board 三方一致（签名 {sig_len} B）"
    else:
        detail = "; ".join(reasons)
    signature = None
    if first is not None:
        signature = {"bytes": first["sig_bytes"],
                     "sha256": first["sig_sha256"]}
    return {
        "index": index, "stem": stem, "ok": not reasons,
        "records": 0, "exit_code": (first or {}).get("exit"),
        "sha256": (first or {}).get("sig_sha256"),
        "runs": runs, "diff": diff, "known_diffs": [],
        "idl": idl_info, "qemu": qemu_info, "signature": signature,
        "board": first or {}, "detail": detail,
    }


# ---------------------------------------------------------------------------
# 批量：整批持板锁（单板单写者）
# ---------------------------------------------------------------------------
def run_batch(payloads: list[dict], cfg: dict) -> list[dict]:
    """串行跑完整批：一次编程 + 每例 rearm；整批持共享板锁。"""
    lay = layout.load(target=layout.TARGET_BOARD)
    for key in ("bit", "program_tcl_local", "host"):
        if not Path(cfg[key]).is_file():
            raise SetupError(f"board 输入不存在: {key}={cfg[key]}")
    board = Board(cfg["remote"], cfg["dir"], lock_timeout=cfg["lock_timeout"])
    work = Path(payloads[0]["workdir"]) if payloads else ROOT
    board.make_dir()
    board.stage(Path(cfg["host"]), Path(cfg["host"]).name)
    board.stage(Path(cfg["bit"]), cfg["bit_name"])
    board.stage(Path(cfg["program_tcl_local"]), cfg["program_tcl"])
    zero = work / "zero8.bin"
    zero.write_bytes(b"\x00" * 8)
    board.stage(zero, "zero8.bin")

    results: list[dict] = []
    with board_lock(board):
        ps_check(board)
        inode = os.stat(board.lock_path).st_ino
        print(f"board: lock {board.lock_path} inode={inode}；"
              f"ps 检查无其它 vivado_lab/dadao_tsi_host 进程", flush=True)
        for payload in payloads:
            results.append(run_case(board=board, cfg=cfg, lay=lay, **payload))
    results.sort(key=lambda item: item["index"])
    return results


def selftest() -> int:
    """无板自检：纯判据的正/负分支（DONE/签名差异/EXIT_BLOCK/传输失败）。"""
    from types import SimpleNamespace

    lay = layout.load(target=layout.TARGET_BOARD)
    sig_off, eb_off = _offsets(lay)
    want = bytes(range(24))
    block = (layout.ADP_STOPPED_APP_EXIT.to_bytes(8, "big")
             + (7).to_bytes(8, "big"))
    cases = []

    def run(status="DONE", sig=want, console=want, exit_=7, reads=None,
            error=""):
        return SimpleNamespace(status=status, exit=exit_, sig=sig,
                               console=console,
                               reads={eb_off: block} if reads is None else reads,
                               error=error)

    def check(name, expect_ok, **kwargs):
        reasons, _info, _diff = verdict(index=0, exit_code=7, want=want,
                                        qemu_rc=7, idl_rc=7, idl_halted=True,
                                        idl_sig=want, sig_off=sig_off,
                                        exit_block_off=eb_off, **kwargs)
        ok = not reasons
        cases.append((name, ok == expect_ok, reasons))
        return ok

    check("all-match", True, run=run())
    flipped = bytearray(want)
    flipped[3] ^= 0xFF
    check("sig-byte-flip", False, run=run(sig=bytes(flipped)))
    check("sig-short", False, run=run(sig=want[:20]))
    check("console-differs", False, run=run(console=want[:8]))
    check("exit-code-differs", False, run=run(exit_=9))
    bad_block = (layout.ADP_STOPPED_APP_EXIT.to_bytes(8, "big")
                 + (8).to_bytes(8, "big"))
    check("exit-block-code", False, run=run(reads={eb_off: bad_block}))
    check("exit-block-missing", False, run=run(reads={}))
    check("desync", False, run=run(status="DESYNC", error="uart timeout"))
    reasons, _info, _diff = verdict(index=0, exit_code=7, want=want,
                                    qemu_rc=8, idl_rc=7, idl_halted=True,
                                    idl_sig=want, run=run(), sig_off=sig_off,
                                    exit_block_off=eb_off)
    cases.append(("qemu-exit-differs", bool(reasons), reasons))

    failed = [name for name, ok, _ in cases if not ok]
    for name, ok, reasons in cases:
        print(f"[{'PASS' if ok else 'FAIL'}] {name}"
              + ("" if ok else f": {reasons}"))
    print(f"board selftest: {len(cases) - len(failed)}/{len(cases)}")
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(selftest())

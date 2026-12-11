#!/usr/bin/env python3
"""QEMU 腿：随机镜像 → QEMU 逐指令 trace，并与 IDL 参考执行器两方差分
（`m21-testcases-011`）。

口径（真源 `idl/docs/trace-format.md` §2–§5）：

* **观测面**直接复用 `idl/tools/idl_qemu_trace.py`（`-accel tcg,one-insn-per-tb=on
  -d cpu`）：dump 解析、入口定位、连续重复记录折叠、异常帧归并都在那里，本文件
  只做「跑、落盘、取入口态/退出码/semihosting 字节流」的适配；
* **两方对齐**：IDL 执行器 `idl_exec_trace.build_trace` 必须用 **QEMU 观测的入口态**
  起跑（`--init` 口径，§2.2/§5）。BootROM 是固件，两方入口寄存器组只能由入口态
  对齐；不 seed 入口态会让入口残留值（如 `rd25`）被误判成 DUT 差异；
* **比较**：按 `seq` 对齐逐字段比（`legs.idl.compare_traces`）。**已登记 known-diff**
  显式进报表（不静默），未登记差异一律 FAIL；
* **退出码**：QEMU rc == 清单 `exit_code`；IDL 退出码同样对清单比；
* **签名**：QEMU semihosting 输出（`SYS_WRITE` 的结果缓冲）按 `8 × RESULT_REGS` 判长度，
  内容哈希进报表；IDL 执行器**没有块写通道**（`idl/tools/idl_exec.py` SYS_WRITE 注释），
  故两侧字节流不可比——由 known-diff 只豁免该服务的 `rd8` 返回值，不豁免其它字段。

本模块不引入 ISA 常量：槽位/服务号/结果槽数都从 `tests/fuzz/layout.py` 派生。
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FUZZ = HERE.parent
ROOT = FUZZ.parents[1]

sys.dont_write_bytecode = True
os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")
for _extra in ("tools/infra", "tools/chipyard", "tools/testcases/lib", "idl/tools"):
    sys.path.insert(0, str(ROOT / _extra))
sys.path.insert(0, str(FUZZ))

import idl_exec_trace  # noqa: E402
import idl_qemu_trace as qt  # noqa: E402
import legs.idl as idl_leg  # noqa: E402
import layout  # noqa: E402
import rules  # noqa: E402

DEFAULT_TIMEOUT = 300
SYS_WRITE = 0x05

# 只读复用 IDL 腿的 trace 口径（同一格式、同一比较器，不造第二份）。
TraceFormatError = idl_leg.TraceFormatError
read_trace = idl_leg.read_trace
check_trace = idl_leg.check_trace
compare_traces = idl_leg.compare_traces
format_diff = idl_leg.format_diff
trace_sha256 = idl_leg.trace_sha256

# ---------------------------------------------------------------------------
# 已登记 known-diff（显式、窄口径；未命中条目即 FAIL）
# ---------------------------------------------------------------------------
KNOWN_DIFFS = (
    {
        "name": "semihost-syswrite-rd8",
        "id": "trap_ciii_cfx",
        "service": SYS_WRITE,
        "fields": ("dst", "val"),
        "registers": ("rd8",),
        "reason": (
            "IDL 执行器没有块写通道 ⇒ SYS_WRITE 返回「全部未写」= 请求长度"
            "（contract-semihosting §3 的『返回未写字节数』允许该值；guest 走 "
            "SYS_WRITEC 回退），QEMU 真写缓冲区并对未写字节返回 0 ⇒ 只有 "
            "`rd8` 的写回集合/值不同；两侧 guest 都不读该返回值。"),
        "ref": "contract-semihosting §3；idl/tools/idl_exec.py SYS_WRITE 分支注释",
    },
)

_DECODER = None


def _decoder():
    global _DECODER
    if _DECODER is None:
        _DECODER = qt.Decoder()
    return _DECODER


def semihost_service(record) -> int | None:
    """记录对应指令若是 semihosting 调用，返回服务号（`immu18[7:0]`），否则 None。

    与 `idl_qemu_trace.semihost_service` 同一判据（`cfxha == 3` 且
    `immu18[17:8] == 0x3FF`），但服务号取**指令字**而不是运行期 `rd16`，
    以便在比对阶段不依赖某一方的寄存器内容。
    """
    word = record.get("insn")
    if not word:
        return None
    hit = _decoder().decode(int(word, 16))
    if hit is None:
        return None
    entry, fields = hit
    if entry.get("mnemonic") != "trap" or fields.get("cfxha", 0) != layout.HMON_CFXHA:
        return None
    immu18 = fields.get("immu18", 0)
    if (immu18 >> 8) & 0x3FF != (layout.SEMIHOST_TAG >> 8):
        return None
    return immu18 & 0xFF


def classify_known_diff(diff: dict, baseline_records) -> dict | None:
    """`diff` 命中已登记 known-diff 时返回条目副本，否则 None。"""
    if diff.get("field") not in ("dst", "val"):
        return None
    pos = diff.get("seq", 0) - 1
    if not 0 <= pos < len(baseline_records):
        return None
    record = baseline_records[pos]
    if record.get("seq") != diff.get("seq"):
        return None
    left = set(diff.get("left") or [])
    right = set(diff.get("right") or [])
    if diff["field"] == "dst":
        touched = left | right
    else:                       # val：寄存器名取基线记录（两侧 dst 已相等）
        touched = set(record.get("dst") or [])
    for entry in KNOWN_DIFFS:
        if record.get("id") != entry["id"]:
            continue
        if diff["field"] not in entry["fields"]:
            continue
        if touched != set(entry["registers"]):
            continue
        if semihost_service(record) != entry["service"]:
            continue
        return dict(entry, seq=diff["seq"], field=diff["field"],
                    left=diff.get("left"), right=diff.get("right"))
    return None


# ---------------------------------------------------------------------------
# QEMU 观测（dump + 入口态 + semihosting 字节流都落调用方路径）
# ---------------------------------------------------------------------------
# ---------------------------------------------------------------------------
# E2：取指异常记录折叠（trap-mode 用；正常模式不改变既有观测面）
# ---------------------------------------------------------------------------
def fold_fetch_faults(records):
    """折掉取指异常地址上的 QEMU 记录；返回 ``(kept, dropped)``。

    `idl/docs/trace-format.md §3` E2：**取指异常不产生独立指令记录**，异常归并
    到前一条指令（QEMU `-d cpu` 的区间边界与执行器等长）。实测本机 QEMU
    （`-accel tcg,one-insn-per-tb=on -d cpu`）会在 IALIGN 的非法 IP（`pc % 4 != 0`）
    上先打一条状态记录（`insn` 不可解析、`id=None`），随后才进 handler——这条
    记录在格式里不该存在。按「`pc` 非 4 B 对齐」精确折叠，折叠数进报表
    （`fetch_folded`），不做无界放宽。
    """
    kept = []
    dropped = 0
    for rec in records:
        pc = int(rec["pc"], 16) if isinstance(rec["pc"], str) else int(rec["pc"])
        if pc % 4:
            dropped += 1
            continue
        kept.append(rec)
    return kept, dropped


def observe(elf, bootrom, qemu, log_path, guest_out, timeout=DEFAULT_TIMEOUT,
            fold_fetch=False) -> dict:
    """跑一次 QEMU，返回入口起的记录/入口态/退出码/guest 字节流。

    与 `idl_qemu_trace.observe` 同口径；差别只在 `-D` dump 与 semihosting 输出
    都落在调用方给出的运行期路径（`observe(keep_log=…)` 会把 guest 临时文件
    留在系统临时目录，现场不可追踪）。`fold_fetch=True` 启用 E2 取指异常折叠。
    """
    entry = qt.elf_entry(elf)
    run = qt.run_qemu(elf, bootrom, qemu=str(qemu or qt.DEFAULT_QEMU),
                      log_path=str(log_path), guest_out=str(guest_out),
                      timeout=timeout)
    records = qt.parse_dump(run["log"])
    index = qt.entry_index(records, entry)
    collapsed, dropped = qt.collapse(records[index:])
    if not collapsed:
        raise TraceFormatError(f"QEMU 在入口 {entry:#x} 后没有记录")
    folded = 0
    if fold_fetch:
        collapsed, folded = fold_fetch_faults(collapsed)
        if not collapsed:
            raise TraceFormatError("E2 折叠后没有记录")
    return {"records": collapsed, "entry": qt.entry_state(collapsed[0]),
            "qemu_rc": run["rc"], "guest_out": Path(guest_out).read_bytes(),
            "duplicates": dropped, "fetch_folded": folded,
            "raw_from_entry": len(records) - index}


def derive(elf, bootrom, obs) -> dict:
    """把 QEMU 观测面投影成逐指令 trace（复用 `idl_qemu_trace.derive_trace`）。

    `HMON_BASE` 取自 `tools/testcases/lib/machine_profile.py`（经
    `idl_qemu_trace` 的同一 helper），不在这里复制机器几何常量。
    """
    profile = qt._machine_profile()
    image = qt.ImageMap(elf, bootrom, profile.HMON_BASE)
    return qt.derive_trace(obs["records"], image, _decoder())


def _assemble(words, outdir, stem, toolchain, expected_entry) -> Path:
    elf = idl_leg.assemble(words, outdir, stem, toolchain)
    entry = idl_leg.elf_entry(elf)
    if expected_entry is not None and entry != expected_entry:
        raise TraceFormatError(
            f"ELF 入口 0x{entry:016x} != 清单 layout.entry 0x{expected_entry:016x}")
    return elf


def run_words(words, outdir, stem, bootrom, toolchain, expected_entry=None,
              max_records=None, init_state=None, qemu=None,
              timeout=DEFAULT_TIMEOUT, fold_fetch=False) -> dict:
    """装配 + 跑一次 QEMU，返回 trace 记录与入口态（供批量与收缩判据共用）。

    `init_state` 仅为与 IDL 腿同签名而接受，QEMU 腿自行观测入口态。
    `fold_fetch=True` 启用 E2 取指异常折叠（trap-mode）。
    """
    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    elf = _assemble(words, outdir, stem, toolchain, expected_entry)
    obs = observe(elf, bootrom, qemu, outdir / f"{stem}.qemu.log",
                  outdir / f"{stem}.semi.out", timeout=timeout,
                  fold_fetch=fold_fetch)
    trace = derive(elf, bootrom, obs)
    records = trace["records"]
    if max_records is not None:
        records = records[:max_records]
    return {"records": records, "entry": obs["entry"], "elf": str(elf),
            "exit_code": obs["qemu_rc"], "guest_out": obs["guest_out"],
            "duplicates": obs["duplicates"], "unresolved": trace["unresolved"],
            "fetch_folded": obs["fetch_folded"], "rd8_skips": trace["rd8_skips"]}


# ---------------------------------------------------------------------------
# 一个例子：QEMU（DUT）+ IDL（参考）两方差分
# ---------------------------------------------------------------------------
def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _json_sha(payload) -> str:
    return _sha256(json.dumps(payload, sort_keys=True).encode())


def run_case(*, index: int, words, exit_code: int, entry: int, workdir,
             bootrom, toolchain, repeat: int = 1, max_records=None,
             reference=None, shrink: bool = False, qemu=None,
             timeout: int = DEFAULT_TIMEOUT) -> dict:
    """跑一个例子：QEMU 观测 → IDL 参考（种子入口态）→ 逐字段差分。

    `reference`：回归基线 trace 路径（上一轮 QEMU 腿的 `trace.r0.jsonl`）。
    `shrink`：出现**未登记**差异时调用 `swym 0` 收缩（`shrink.py`，两方判据）。
    """
    stem = f"ex{index:03d}"
    out = Path(workdir) / stem
    out.mkdir(parents=True, exist_ok=True)
    reasons: list[str] = []
    runs: list[dict] = []
    known: list[dict] = []
    first_diff = None
    first_qemu = None
    idl_info = None
    ref_diff = None
    signature_size = 8 * len(layout.RESULT_REGS)

    try:
        elf = _assemble(words, out, stem, toolchain, entry)
    except Exception as exc:                       # 装配失败：保留现场，判 FAIL
        return _result(index, stem, reasons + [f"装配: {type(exc).__name__}: {exc}"],
                       records=0, exit_code=None, sha256=None, runs=[], diff=None,
                       known=[], idl=None, signature=None)

    for run_no in range(repeat):
        try:
            obs = observe(elf, bootrom, qemu, out / f"{stem}.qemu.r{run_no}.log",
                          out / f"{stem}.semi.r{run_no}.out", timeout=timeout)
            trace = derive(elf, bootrom, obs)
            records = trace["records"]
            if max_records is not None:
                records = records[:max_records]
        except (Exception, SystemExit) as exc:     # 保留现场，判 FAIL
            reasons.append(f"run{run_no}: QEMU: {type(exc).__name__}: {exc}")
            break

        trace_path = out / f"trace.r{run_no}.jsonl"
        parts = idl_exec_trace.write_trace(records, trace_path).close()
        problems = check_trace(records)
        if problems:
            reasons.append(f"run{run_no}: QEMU trace 格式: " + "; ".join(problems[:3]))
        if trace["unresolved"]:
            reasons.append(f"run{run_no}: {trace['unresolved']} 条指令字未解码")
        if obs["qemu_rc"] != exit_code:
            reasons.append(f"run{run_no}: QEMU 退出码 {obs['qemu_rc']!r} != 清单 {exit_code}")
        if obs["qemu_rc"] == exit_code and len(obs["guest_out"]) != signature_size:
            reasons.append(
                f"run{run_no}: 签名 {len(obs['guest_out'])} B != {signature_size} B"
                f"（{len(layout.RESULT_REGS)} 个结果槽）")
        runs.append({
            "run": run_no, "records": len(records),
            "exit_code": obs["qemu_rc"],
            "sha256": trace_sha256(parts),
            "entry_sha256": _json_sha(obs["entry"]),
            "duplicates": obs["duplicates"], "rd8_skips": trace["rd8_skips"],
            "signature_bytes": len(obs["guest_out"]),
            "signature_sha256": _sha256(obs["guest_out"]),
            "parts": [str(p) for p in parts],
        })
        if first_qemu is None:
            first_qemu = records
            # IDL 参考只用 run0 的入口态跑一次（后续 run 只验 QEMU 确定性）。
            try:
                idl_trace = idl_exec_trace.build_trace(
                    elf, bootrom, obs["entry"], max_records=max_records)
            except (Exception, SystemExit) as exc:
                reasons.append(f"run{run_no}: IDL: {type(exc).__name__}: {exc}")
            else:
                idl_path = out / "trace.idl.jsonl"
                idl_parts = idl_exec_trace.write_trace(
                    idl_trace["records"], idl_path).close()
                idl_problems = check_trace(idl_trace["records"])
                if idl_problems:
                    reasons.append("run0: IDL trace 格式: "
                                   + "; ".join(idl_problems[:3]))
                if idl_trace["exit_code"] != exit_code:
                    reasons.append("run0: IDL 退出码 %r != 清单 %d"
                                   % (idl_trace["exit_code"], exit_code))
                idl_info = {
                    "records": len(idl_trace["records"]),
                    "exit_code": idl_trace["exit_code"],
                    "sha256": trace_sha256(idl_parts),
                    "steps": idl_trace["steps"],
                    "fetch_faults": idl_trace["fetch_faults"],
                    "rd8_skips": idl_trace["rd8_skips"],
                    "halted": idl_trace["halted"],
                    "parts": [str(p) for p in idl_parts],
                }
                diffs = compare_traces(idl_trace["records"], records,
                                       max_diffs=1000)
                for diff in diffs:
                    hit = classify_known_diff(diff, idl_trace["records"])
                    if hit is not None:
                        known.append(hit)
                    elif first_diff is None:
                        first_diff = diff
                if any(classify_known_diff(d, idl_trace["records"]) is None
                       for d in diffs):
                    reasons.append("差分: " + "; ".join(
                        format_diff(d) for d in diffs[:3]
                        if classify_known_diff(d, idl_trace["records"]) is None)
                        + f"（共 {len(diffs)} 处，已登记 {len(known)} 处）")

    if len(runs) == repeat and len({r["sha256"] for r in runs}) != 1:
        reasons.append("同一镜像多次 QEMU trace 不逐字节一致（确定性失败）")
    if len(runs) == repeat and len({r["entry_sha256"] for r in runs}) != 1:
        reasons.append("同一镜像多次 QEMU 入口态不一致（确定性失败）")

    if reference is not None and first_qemu is not None:
        try:
            baseline = read_trace(reference)
            ref_diffs = compare_traces(baseline, first_qemu, max_diffs=1000)
            if ref_diffs:
                ref_diff = ref_diffs[0]
                reasons.append("基线差分: " + format_diff(ref_diff)
                               + f"（共 {len(ref_diffs)} 处）")
        except Exception as exc:
            reasons.append(f"基线读入失败: {type(exc).__name__}: {exc}")

    shrink_result = None
    if shrink and first_diff is not None:
        try:
            shrink_result = _shrink(words, out / "shrink", bootrom, toolchain,
                                    entry, qemu, timeout)
            reasons.append("shrink: " + shrink_result["report"])
        except Exception as exc:
            reasons.append(f"shrink: {type(exc).__name__}: {exc}")

    signature = None
    if runs:
        signature = {"bytes": runs[0]["signature_bytes"],
                     "sha256": runs[0]["signature_sha256"]}
    return _result(index, stem, reasons,
                   records=runs[0]["records"] if runs else 0,
                   exit_code=runs[0]["exit_code"] if runs else None,
                   sha256=runs[0]["sha256"] if runs else None,
                   runs=runs, diff=first_diff, known=known, idl=idl_info,
                   signature=signature, ref_diff=ref_diff,
                   shrink=shrink_result)


def _result(index, stem, reasons, *, records, exit_code, sha256, runs, diff,
            known, idl, signature, ref_diff=None, shrink=None) -> dict:
    if not reasons:
        detail = "IDL↔QEMU 逐字段一致"
        if known:
            detail += f"（{len(known)} 处已登记 known-diff: " \
                      f"{known[0]['name']}）"
    else:
        detail = "; ".join(reasons)
    return {
        "index": index, "stem": stem, "ok": not reasons,
        "records": records, "exit_code": exit_code, "sha256": sha256,
        "runs": runs, "diff": diff, "known_diffs": known,
        "idl": idl, "signature": signature, "ref_diff": ref_diff,
        "shrink": shrink, "detail": detail,
    }


def _shrink(words, workdir, bootrom, toolchain, entry, qemu, timeout) -> dict:
    """把主体槽缩到「仍与 IDL 参考发散（未登记差异）」的 1-minimal 集合。"""
    from shrink import shrink

    cat = rules.load()
    lay = layout.load(catalog=cat)
    pro, body_slots = lay.prologue_slots, lay.body_slots
    head, body, tail = (list(words[:pro]), list(words[pro:pro + body_slots]),
                        list(words[pro + body_slots:]))
    if len(body) != body_slots:
        raise TraceFormatError("字流长度不足以切出主体槽")
    counter = [0]

    def diverges(candidate) -> bool:
        counter[0] += 1
        stem = f"cand{counter[0]:04d}"
        cand_words = head + list(candidate) + tail
        observed = run_words(cand_words, Path(workdir), stem, bootrom, toolchain,
                             expected_entry=entry, qemu=qemu, timeout=timeout)
        reference = idl_exec_trace.build_trace(observed["elf"], bootrom,
                                               observed["entry"])
        diffs = compare_traces(reference["records"], observed["records"],
                               max_diffs=1000)
        return any(classify_known_diff(d, reference["records"]) is None
                   for d in diffs)

    result = shrink(body, diverges, layout.nop_word(cat))
    return {
        "original": result.original, "final": result.final,
        "kept": list(result.kept), "removed": len(result.removed),
        "calls": result.calls, "one_minimal": result.one_minimal,
        "report": result.report(),
    }

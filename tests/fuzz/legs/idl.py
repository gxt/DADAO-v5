#!/usr/bin/env python3
"""IDL 腿：随机镜像 → 逐指令 trace（`m21-testcases-010`）。

语义 golden 是 `idl/tools/idl_exec.py` 派生的执行器；本文件**只做适配**，
不重写执行器/译码器/寄存器口径：

* 镜像：`manifest.lay` 的固定槽位字流经 `inst_sweep.assemble`（既有装配链）
  变成 ELF，并核对 ELF 入口 == 清单 `layout.entry`（fail-closed）；
* trace：直接调用 `idl_exec_trace.build_trace`（与 `idl_check_trace.py` 同一入口），
  用 `idl_trace_common.TraceWriter` 落 JSONL；
* 形状校验：按 `idl/docs/trace-format.md §1` 校验字段集合/顺序、`seq` 连续、
  `pc`/`insn`/`val` 宽度、`dst` 排序、`rb0`/`rd0` 不列、`exc` 结构；
* 差分：`compare_traces` 按 `seq` 对齐，定位到第一条差异的 `seq` + 字段。

本模块不引入任何 ISA 常量：地址/槽数从 `layout.py`（契约 + runtime.yaml）
派生，期望退出码从清单来。生成物只落调用方给的运行期目录。
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FUZZ = HERE.parent
ROOT = FUZZ.parents[1]

sys.dont_write_bytecode = True       # idl/ 由 check-manifests-guard 做目录断言
os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")
for _extra in ("tools/infra", "tools/chipyard", "idl/tools"):
    sys.path.insert(0, str(ROOT / _extra))
sys.path.insert(0, str(FUZZ))

import inst_sweep  # noqa: E402
import idl_exec_trace  # noqa: E402
import idl_trace_common as tc  # noqa: E402
import rules  # noqa: E402
import layout  # noqa: E402

FIELDS = ("seq", "pc", "insn", "id", "mn", "dst", "val", "exc")
BANKS = tc.BANKS
_BANK_ORDER = {bank: i for i, bank in enumerate(BANKS)}
_HEX64 = re.compile(r"^0x[0-9a-f]{16}$")
_HEX32 = re.compile(r"^0x[0-9a-f]{8}$")
_REG = re.compile(r"^(rd|rb|rf|ra)([0-9]{1,2})$")


class TraceFormatError(ValueError):
    """trace 不符合 `idl/docs/trace-format.md`。"""


# ---------------------------------------------------------------------------
# 形状校验（格式真源 = idl/docs/trace-format.md §1）
# ---------------------------------------------------------------------------
def check_trace(records) -> list[str]:
    """逐条校验 trace 记录；返回问题列表（空 = 合规）。"""
    problems: list[str] = []

    def bad(pos, msg):
        problems.append(f"record[{pos}] seq={records[pos].get('seq')!r}: {msg}")

    for pos, rec in enumerate(records):
        if not isinstance(rec, dict):
            bad(pos, "不是 JSON 对象")
            continue
        if list(rec.keys()) != list(FIELDS):
            bad(pos, f"字段顺序/集合 {list(rec.keys())} != {list(FIELDS)}")
            continue
        if rec["seq"] != pos + 1:
            bad(pos, f"seq={rec['seq']!r} 不连续（应为 {pos + 1}）")
        if not isinstance(rec["pc"], str) or not _HEX64.match(rec["pc"]):
            bad(pos, f"pc={rec['pc']!r} 不是 0x+16 位十六进制")
        # UNDI（保留编码）没有 operation id：只允许「有指令字 + 该记录是 UNDI
        # 异常」时 id/mn 为 null（`spec/DADAO-12 §3.6`：UNDI = 1<<9）。
        exc_value = rec["exc"]
        undi_exc = False
        if isinstance(exc_value, dict) and isinstance(exc_value.get("cause"), str):
            try:
                bits = int(exc_value["cause"], 16) & 0xFFFF
            except ValueError:
                bits = 0
            undi_exc = bool(bits & (1 << 9))
        if rec["insn"] is None:
            bad(pos, "insn 为 null（正常 trace 不出现）")
        elif not isinstance(rec["insn"], str) or not _HEX32.match(rec["insn"]):
            bad(pos, f"insn={rec['insn']!r} 不是 0x+8 位十六进制")
        if not isinstance(rec["id"], str) or not rec["id"]:
            if not undi_exc:
                bad(pos, f"id={rec['id']!r} 不是字符串")
        if not isinstance(rec["mn"], str) or not rec["mn"]:
            if not undi_exc:
                bad(pos, f"mn={rec['mn']!r} 不是字符串")
        dst, val = rec["dst"], rec["val"]
        if not isinstance(dst, list) or not isinstance(val, list):
            bad(pos, "dst/val 不是列表")
            continue
        if len(dst) != len(val):
            bad(pos, f"dst/val 长度 {len(dst)} != {len(val)}")
            continue
        last_key = None
        for name, value in zip(dst, val):
            match = _REG.match(name) if isinstance(name, str) else None
            if match is None:
                bad(pos, f"dst 名 {name!r} 不是 <bank><0..63>")
                continue
            bank, index = match.group(1), int(match.group(2))
            if index > 63:
                bad(pos, f"dst 名 {name!r} 下标超过 63")
            if (bank, index) in (("rb", 0), ("rd", 0)):
                bad(pos, f"dst 列出 {name}（rb0/rd0 禁止列出）")
            key = (_BANK_ORDER[bank], index)
            if last_key is not None and key <= last_key:
                bad(pos, f"dst 顺序 {name!r} 不在 rd→rb→rf→ra、组内升序")
            last_key = key
            if not isinstance(value, str) or not _HEX64.match(value):
                bad(pos, f"val={value!r}（{name}）不是 0x+16 位十六进制")
        exc = rec["exc"]
        if exc is not None:
            if not isinstance(exc, dict) or set(exc) != {"cfx", "cause", "ip", "info"}:
                bad(pos, f"exc 结构非法：{exc!r}")
            else:
                if not isinstance(exc["cfx"], int) or not 0 <= exc["cfx"] <= 63:
                    bad(pos, f"exc.cfx={exc['cfx']!r} 不是 0..63 的整数")
                for key in ("cause", "ip", "info"):
                    if not isinstance(exc[key], str) or not _HEX64.match(exc[key]):
                        bad(pos, f"exc.{key}={exc[key]!r} 不是 0x+16 位十六进制")
    return problems


# ---------------------------------------------------------------------------
# trace 文件读写（`TraceWriter` 超 1 MiB 时滚动成 part-NNN）
# ---------------------------------------------------------------------------
def expand_parts(path) -> list[Path]:
    """把「trace 主路径或目录」展开为按序的分块文件列表。"""
    path = Path(path)
    if path.is_dir():
        for name in ("trace.r0.jsonl", "trace.jsonl"):
            if (path / name).is_file():
                path = path / name
                break
        else:
            raise FileNotFoundError(f"{path} 下没有 trace.r0.jsonl / trace.jsonl")
    if not path.is_file():
        raise FileNotFoundError(f"trace 不存在: {path}")
    if ".part-" in path.name:
        return [path]
    parts = [path]
    parts += sorted(path.parent.glob(f"{path.stem}.part-*.jsonl"))
    return parts


def read_trace(path) -> list[dict]:
    records = []
    for part in expand_parts(path):
        for lineno, line in enumerate(part.read_text(encoding="utf-8").splitlines(), 1):
            if not line.strip():
                raise TraceFormatError(f"{part}:{lineno}: 空行")
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise TraceFormatError(f"{part}:{lineno}: JSON 解析失败：{exc}") from exc
    return records


def trace_sha256(parts) -> str:
    digest = hashlib.sha256()
    for part in parts:
        digest.update(Path(part).read_bytes())
    return digest.hexdigest()


# ---------------------------------------------------------------------------
# 按 `seq` 对齐的逐指令差分
# ---------------------------------------------------------------------------
def compare_traces(left, right, max_diffs: int = 8) -> list[dict]:
    """按 `seq` 对齐比较两份 trace；返回差异（空 = 全等）。

    每条记录只报**第一个**不同字段；记录缺失报 ``field="record"``。
    `left` = 期望/基线，`right` = 实测。
    """
    diffs: list[dict] = []
    total = max(len(left), len(right))
    for pos in range(total):
        lrec = left[pos] if pos < len(left) else None
        rrec = right[pos] if pos < len(right) else None
        if lrec is None or rrec is None:
            seq = (lrec or rrec or {}).get("seq", pos + 1)
            diffs.append({"seq": seq, "field": "record",
                          "left": "present" if lrec is not None else "missing",
                          "right": "present" if rrec is not None else "missing"})
            break
        seq = lrec.get("seq", rrec.get("seq", pos + 1))
        for field in FIELDS:
            if lrec.get(field) != rrec.get(field):
                diffs.append({"seq": seq, "field": field,
                              "left": lrec.get(field), "right": rrec.get(field)})
                break
        if len(diffs) >= max_diffs:
            break
    return diffs


def format_diff(diff: dict) -> str:
    return (f"seq={diff['seq']} field={diff['field']} "
            f"baseline={diff['left']!r} actual={diff['right']!r}")


# ---------------------------------------------------------------------------
# 镜像装配 + 执行（复用既有链）
# ---------------------------------------------------------------------------
def elf_entry(path) -> int:
    """ELF64 大端入口地址（与 `idl_exec.Elf` 同口径，不引入第二份解析器）。"""
    data = Path(path).read_bytes()
    if len(data) < 64 or data[:4] != b"\x7fELF":
        raise TraceFormatError(f"不是 ELF: {path}")
    if data[4] != 2 or data[5] != 2:
        raise TraceFormatError(f"只支持 ELF64 大端: {path}")
    return int.from_bytes(data[24:32], "big")


def assemble(words, outdir, stem, toolchain) -> Path:
    """镜像字流 → ELF；返回 ELF 路径（装配由 `inst_sweep.assemble` 负责）。"""
    elf, _raw = inst_sweep.assemble([int(w) for w in words], Path(outdir),
                                    stem, Path(toolchain))
    return Path(elf)


def run_words(words, outdir, stem, bootrom, toolchain,
              expected_entry=None, max_records=None, init_state=None) -> dict:
    """装配并跑一次 IDL，返回 `build_trace` 结果（不落 trace 文件）。

    供批量批跑与收缩判据（`shrink(still_fails=…)`）共用：任何一次候选重跑
    都走同一入口，不另造执行路径。`init_state` 用于把本腿种子到对端观测的
    入口态（`idl/docs/trace-format.md §2.2/§5`）；缺省 = 从 BootROM 复位起跑。
    """
    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    elf = assemble(words, outdir, stem, toolchain)
    entry = elf_entry(elf)
    if expected_entry is not None and entry != expected_entry:
        raise TraceFormatError(
            f"ELF 入口 0x{entry:016x} != 清单 layout.entry 0x{expected_entry:016x}")
    return idl_exec_trace.build_trace(elf, bootrom, init_state,
                                      max_records=max_records)


def run_case(*, index: int, words, exit_code: int, entry: int, workdir,
             bootrom, toolchain, repeat: int = 1, max_records=None,
             reference=None, shrink: bool = False,
             second_leg=None) -> dict:
    """跑一个例子：装配 → `repeat` 次 trace → 形状/退出码/确定性/差分校验。

    `reference`：期望 trace 路径或记录列表（`None` = 不做差分）。
    `shrink` / `second_leg`：失败时调用 `shrink.shrink` 的接点；第二方腿由
    调用方传入 ``(words) -> records`` 函数（本件只有 IDL 腿，默认不可用）。
    """
    stem = f"ex{index:03d}"
    out = Path(workdir) / stem
    out.mkdir(parents=True, exist_ok=True)
    reasons: list[str] = []
    runs: list[dict] = []
    first_records = None

    for run_no in range(repeat):
        try:
            trace = run_words(words, out, stem, bootrom, toolchain,
                              expected_entry=entry,
                              max_records=max_records)
        except Exception as exc:                       # 保留现场，判 FAIL
            reasons.append(f"run{run_no}: {type(exc).__name__}: {exc}")
            break
        trace_path = out / f"trace.r{run_no}.jsonl"
        parts = idl_exec_trace.write_trace(trace["records"], trace_path).close()
        problems = check_trace(trace["records"])
        if problems:
            reasons.append(f"run{run_no}: trace 格式: " + "; ".join(problems[:3]))
        if not trace["halted"]:
            reasons.append(f"run{run_no}: 执行器未在收尾 semihosting 停机")
        if trace["exit_code"] != exit_code:
            reasons.append(f"run{run_no}: 退出码 {trace['exit_code']!r} != 清单 {exit_code}")
        runs.append({
            "run": run_no,
            "records": len(trace["records"]),
            "steps": trace["steps"],
            "fetch_faults": trace["fetch_faults"],
            "rd8_skips": trace["rd8_skips"],
            "exit_code": trace["exit_code"],
            "sha256": trace_sha256(parts),
            "parts": [str(p) for p in parts],
        })
        if first_records is None:
            first_records = trace["records"]

    if len(runs) == repeat and len({r["sha256"] for r in runs}) != 1:
        reasons.append("同一镜像多次 trace 不逐字节一致（确定性失败）")

    diff = None
    if reference is not None and first_records is not None:
        try:
            baseline = read_trace(reference) if not isinstance(reference, list) else reference
            diffs = compare_traces(baseline, first_records)
            if diffs:
                diff = diffs[0]
                reasons.append("差分: " + format_diff(diff) +
                               f"（共 {len(diffs)} 处）")
        except Exception as exc:
            reasons.append(f"差分读入失败: {type(exc).__name__}: {exc}")

    shrink_result = None
    if shrink and diff is not None and first_records is not None:
        if second_leg is None:
            reasons.append("shrink: 缺少第二方腿（本件只有 IDL 腿，无法定义发散判据）")
        else:
            try:
                shrink_result = _shrink(words, out / "shrink", bootrom, toolchain,
                                        entry, second_leg)
                reasons.append("shrink: " + shrink_result["report"])
            except Exception as exc:                   # 判据初始不成立等
                reasons.append(f"shrink: {type(exc).__name__}: {exc}")

    return {
        "index": index,
        "stem": stem,
        "ok": not reasons,
        "records": runs[0]["records"] if runs else 0,
        "exit_code": runs[0]["exit_code"] if runs else None,
        "sha256": runs[0]["sha256"] if runs else None,
        "runs": runs,
        "diff": diff,
        "shrink": shrink_result,
        "detail": "; ".join(reasons) if reasons else "trace/退出码/确定性/差分全等",
    }


def _shrink(words, workdir, bootrom, toolchain, entry, second_leg) -> dict:
    """把主体槽收缩到仍与 `second_leg` 发散的 1-minimal 集合（接点实现）。

    `second_leg(words) -> records`：第二方腿的同一镜像重跑入口（如
    `m21-testcases-011` 的 QEMU 腿）。本件不触发该路径。
    """
    from shrink import shrink

    cat = rules.load()
    lay = layout.load(catalog=cat)
    pro, body_slots = lay.prologue_slots, lay.body_slots
    head, body, tail = (list(words[:pro]), list(words[pro:pro + body_slots]),
                        list(words[pro + body_slots:]))
    if len(body) != body_slots:
        raise TraceFormatError("字流长度不足以切出主体槽")
    counter = [0]

    def still_fails(candidate) -> bool:
        counter[0] += 1
        cand_words = head + list(candidate) + tail
        mine = run_words(cand_words, Path(workdir),
                         f"cand{counter[0]:04d}", bootrom, toolchain,
                         expected_entry=entry)["records"]
        other = second_leg(cand_words)
        return bool(compare_traces(mine, other))

    result = shrink(body, still_fails, layout.nop_word(cat))
    return {
        "original": result.original, "final": result.final,
        "kept": list(result.kept), "removed": len(result.removed),
        "calls": result.calls, "one_minimal": result.one_minimal,
        "report": result.report(),
    }

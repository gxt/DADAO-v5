#!/usr/bin/env python3
"""RTL 腿：随机镜像 → chipyard Verilator 逐指令 trace，并与 IDL 参考执行器
两方差分（`m21-testcases-015`）。

口径（真源 `idl/docs/trace-format.md` §1–§5）：

* **观测面直接复用** `m21-chipyard-025` 的 RTL producer（`WumingTinyTraceConfig`
  的 `+trace-field=1` 输出 `WumingCore: trace-wr/trace-retire`）：字段投影、
  同值不列、`rb0`/`rd0` 排除、RA 全视图按值差、终止 semihosting exit 丢弃都在
  RTL 补丁里；本文件只做「装配、跑、落盘、按 `contracts/opcodes.yaml` 离线译
  `id`/`mn`、窗口过滤、两方差分」的适配，**不重写 trace 生成**；
* **镜像与装载**复用 `inst_sweep.assemble`（与 IDL/QEMU 腿同一装配链）与
  harness 的 `+loadmem=`（`m12-chipyard-003` 的 TileLink 装载器，按 SoC 窗口表
  校验段与入口）；同一仿真器二进制跑完全部例子（不逐例重建），每例一个独立
  工作目录与子进程；
* **比较窗口**：与 `m21-chipyard-025/031` 同一「应用窗口」口径——只比
  `[entry, entry+image_window)` 内的记录（BootROM/hmon handler 记录不属于功能
  证据）；窗口内按顺序逐条比 `pc/insn/id/mn/dst/val/exc`（`seq` 是窗口内
  1-based 序号，两侧同规则重编号）；
* **IDL 参考**：`idl_exec_trace.build_trace` 用 RTL 探针在**同一仿真器**上观测的
  入口态起跑（`--init` 口径，§2.2/§5）：BootROM 的 power stub 在跳转到应用入口前
  会改寄存器（清零 + 残留），两侧只对齐入口态才能逐指令比；探针以两个不同的
  store 基址各跑一次、合并 254 个可转储槽（`rd0`/`rb0` 恒零，不转储）。退出码与
  RTL 进程退出码都对比清单；
* **签名**：`+semiout` 的 `8 × len(RESULT_REGS)` 字节（SYS_WRITE 块写通道）；
* **已登记 known-diff**：只登记**semihosting 调用指令**的 `exc` 字段——Tiny 的
  `semiHostDirect = false`，RTL 把 `trap cfx_hmon, 0x3FFxx` 作为 **CFXTRAP 异常**
  交给 hmon 固件（固件再调宿主 responder），IDL/QEMU 则由模型直接应答、该记录
  `exc = null`。登记条目要求 RTL 侧 `exc` 精确等于 `{cfx:3, cause:1, ip:pc,
  info:insn}` 且服务号 = SYS_WRITE（fuzz 收尾唯一服务），其余任何差异一律 FAIL
  并定位到 `seq` + 字段。`rd8` 返回值的差异条目复用 QEMU/gem5 腿的窄口径。

本模块不引入 ISA/机器常量：窗口、结果槽、服务号全部从 `layout.py` 派生，期望
退出码从清单来。
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FUZZ = HERE.parent
ROOT = FUZZ.parents[1]

sys.dont_write_bytecode = True
os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")
for _extra in ("tools/infra", "tools/chipyard", "tools/testcases/lib",
               "idl/tools", "tests/shared"):
    sys.path.insert(0, str(ROOT / _extra))
sys.path.insert(0, str(FUZZ))

import chipyard_libs  # noqa: E402
import idl_exec_trace  # noqa: E402
import idl_qemu_trace as qt  # noqa: E402
import idl_trace_common as tc  # noqa: E402
import inst_sweep  # noqa: E402
import legs.idl as idl_leg  # noqa: E402
import legs.qemu as qemu_leg  # noqa: E402
import layout  # noqa: E402
import rules  # noqa: E402

DEFAULT_SIM = (".work/source/chipyard/sims/verilator/"
               "simulator-chipyard.harness-WumingTinyTraceConfig")
DEFAULT_TIMEOUT = 300
# 安全上限：随机镜像 ~326 条指令；触发上限即挂死，不会被当成 guest 退出。
MAX_CYCLES = 2_000_000
SYS_WRITE = layout.SYS_WRITE
CFXTRAP_CAUSE = 1 << 0

# 只读复用 IDL 腿的 trace 口径（同一格式、同一比较器，不造第二份）。
TraceFormatError = idl_leg.TraceFormatError
read_trace = idl_leg.read_trace
check_trace = idl_leg.check_trace
compare_traces = idl_leg.compare_traces
trace_sha256 = idl_leg.trace_sha256

BANK_RANK = {"rd": 0, "rb": 1, "rf": 2, "ra": 3}
WUMING_WR = re.compile(
    r"WumingCore: trace-wr pc=0x([0-9a-fA-F]+) insn=0x([0-9a-fA-F]+) "
    r"bank=(\w+) idx=\s*(\d+) old=0x([0-9a-fA-F]+) val=0x([0-9a-fA-F]+)")
WUMING_RET = re.compile(
    r"WumingCore: trace-retire pc=0x([0-9a-fA-F]+) insn=0x([0-9a-fA-F]+) "
    r"exc=(\d)(?: cfx=\s*(\d+) cause=0x([0-9a-fA-F]+) "
    r"excip=0x([0-9a-fA-F]+) info=0x([0-9a-fA-F]+))? cycle=\s*(\d+)")

_DECODER = None


def _decoder():
    global _DECODER
    if _DECODER is None:
        _DECODER = qt.Decoder()
    return _DECODER


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


# ---------------------------------------------------------------------------
# 已登记 known-diff（显式、窄口径；未命中条目即 FAIL）
# ---------------------------------------------------------------------------
RTL_KNOWN_DIFFS = (
    {
        "name": "semihost-syswrite-cfxtrap",
        "id": "trap_ciii_cfx",
        "service": SYS_WRITE,
        "fields": ("exc",),
        "cause": CFXTRAP_CAUSE,
        "reason": (
            "Tiny 的 `semiHostDirect = false`：RTL 把 `trap cfx_hmon, 0x3FFxx` 作为 "
            "CFXTRAP 异常交给 hmon 固件（固件再调宿主 responder），IDL/QEMU 由模型"
            "直接应答 ⇒ 同一条调用指令 RTL 带 `{cfx:3, cause:1, ip:pc, info:insn}`、"
            "IDL 为 null；应用窗口内只有该记录受影响。"),
        "ref": "contract-semihosting；WumingParams.semiHostDirect；idl/docs/trace-format.md §4",
    },
)


def semihost_service(record) -> int | None:
    """记录对应指令若是 semihosting 调用，返回服务号（`immu18[7:0]`），否则 None。"""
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
    hit = qemu_leg.classify_known_diff(diff, baseline_records)
    if hit is not None:
        return hit
    if diff.get("field") != "exc":
        return None
    pos = diff.get("seq", 0) - 1
    if not 0 <= pos < len(baseline_records):
        return None
    record = baseline_records[pos]
    if record.get("seq") != diff.get("seq") or record.get("id") != "trap_ciii_cfx":
        return None
    service = semihost_service(record)
    if service != SYS_WRITE:
        return None
    actual = diff.get("right")
    expect = {"cfx": layout.HMON_CFXHA,
              "cause": tc.hex64(CFXTRAP_CAUSE),
              "ip": record.get("pc"),
              "info": tc.hex64(int(record["insn"], 16))}
    if actual != expect or diff.get("left") is not None:
        return None
    return dict(RTL_KNOWN_DIFFS[0], seq=diff["seq"], field="exc",
                left=diff.get("left"), right=actual)


# ---------------------------------------------------------------------------
# trace 日志 → `idl/docs/trace-format.md` 记录（025 producer 的解释器）
# ---------------------------------------------------------------------------
def _ordered(writes) -> tuple[list[str], list[str]]:
    """`dst`/`val` 按契约顺序：rd, rb, rf, ra；组内下标升序。"""
    dst, val = [], []
    for bank, idx, value in sorted(writes, key=lambda w: (BANK_RANK[w[0]], w[1])):
        name = "%s%d" % (bank, idx)
        if name in dst:
            raise TraceFormatError(f"同一条记录两次写 {name}（{writes}）")
        dst.append(name)
        val.append(tc.hex64(value))
    return dst, val


def _arch_writes(exc, op_id, dst, val):
    """故障的多元素访存指令的写回集合不是架构量（与 025 的投影同口径）。

    `ldm.*`/`stm.*` 可能在故障前已提交部分元素（`spec/DADAO-12 §3.6` 允许），
    逐元素值是实现数据；RTL 侧把这些记录的 `dst`/`val` 投影为空，`pc/insn/exc`
    仍严格比（本批 ldm/stm 故障记录 0 条、未触发；该不对称只可能假红、不假绿）。
    """
    if exc is not None and op_id is not None and op_id.startswith(("ldm.", "stm.")):
        return [], []
    return dst, val


def parse_log(log_path) -> list[dict]:
    """RTL 仿真日志 → 全量逐指令记录（未过滤窗口；`seq` 从 1 起）。

    025 producer 是顺序单写回点：一条指令的 `trace-wr` 行排在其 `trace-retire`
    行之前；挂起的写若与退 retiring 指令的 `pc`/`insn` 不符即硬失败（不静默
    错配）。`id`/`mn` 由 `contracts/opcodes.yaml` 离线译码（T2）。
    """
    pending = []
    records = []
    decoder = _decoder()
    for line in Path(log_path).read_text(encoding="utf-8",
                                         errors="replace").splitlines():
        match = WUMING_WR.search(line)
        if match:
            pc, insn, bank, idx, _old, val = match.groups()
            pending.append((int(pc, 16), int(insn, 16), bank, int(idx),
                            int(val, 16)))
            continue
        match = WUMING_RET.search(line)
        if not match:
            continue
        pc, insn = int(match.group(1), 16), int(match.group(2), 16)
        exc = None
        if match.group(3) == "1":
            exc = tc.exc_object(int(match.group(4)), int(match.group(5), 16),
                                int(match.group(6), 16), int(match.group(7), 16))
        stale = [w for w in pending if (w[0], w[1]) != (pc, insn)]
        if stale:
            raise TraceFormatError(
                f"{len(stale)} 条挂起写不属于正在 retire 的 0x{pc:x}/0x{insn:08x}"
                f"（首条 {stale[0][:2]}）")
        hit = decoder.decode(insn)
        op_id, mn = (hit[0]["id"], hit[0]["mnemonic"]) if hit else (None, None)
        dst, val = _ordered([(w[2], w[3], w[4]) for w in pending])
        dst, val = _arch_writes(exc, op_id, dst, val)
        pending = []
        records.append(tc.make_record(len(records) + 1, pc, insn, op_id, mn,
                                      dst, val, exc))
    if pending:
        raise TraceFormatError(f"{len(pending)} 条写没有对应的 retire")
    if not records:
        raise TraceFormatError(
            "日志里没有 `trace-retire`（仿真器不是 WumingTinyTraceConfig 或"
            "缺 `+trace-field=1`）")
    return records


def window_records(records, lo: int, hi: int) -> list[dict]:
    """把应用窗口 `[lo, hi)` 内的记录按序筛出，并重编号 `seq = 1..N`。"""
    kept = []
    for rec in records:
        pc = int(rec["pc"], 16)
        if lo <= pc < hi:
            kept.append(dict(rec, seq=len(kept) + 1))
    return kept


# ---------------------------------------------------------------------------
# 装配 / 运行（复用 `inst_sweep` 与 harness `+loadmem=`）
# ---------------------------------------------------------------------------
_LAYOUT = None


def _layout() -> layout.Layout:
    global _LAYOUT
    if _LAYOUT is None:
        _LAYOUT = layout.load()
    return _LAYOUT


def assemble(words, outdir, stem, toolchain, expected_entry) -> Path:
    """字流 → ELF（`inst_sweep.assemble`）；入口核对清单 `layout.entry`。"""
    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    elf, _raw = inst_sweep.assemble([int(w) for w in words], outdir, stem,
                                    Path(toolchain))
    if expected_entry is None:
        raise TraceFormatError("RTL 腿需要清单 layout.entry（fail-closed）")
    entry = idl_leg.elf_entry(elf)
    if entry != expected_entry:
        raise TraceFormatError(
            f"ELF 入口 0x{entry:016x} != 清单 layout.entry 0x{expected_entry:016x}")
    return Path(elf)


def observe(elf, outdir, stem, sim, run_no=0, timeout=DEFAULT_TIMEOUT,
            max_cycles=MAX_CYCLES) -> dict:
    """跑一次 RTL 仿真，返回 rc/日志/全量记录/签名字节。"""
    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    log = outdir / f"{stem}.rtl.r{run_no}.log"
    console = outdir / f"{stem}.semi.r{run_no}.out"
    cmd = [str(sim), "+permissive",
           "+loadmem=" + str(Path(elf).resolve()),
           "+semiout=" + str(console.resolve()),
           "+max-cycles=%d" % max_cycles,
           "+trace-field=1",
           # chipyard 的 `PRINTF_COND_` 由 `+verbose` 打开；025 producer 的
           # trace 行同样受它门控（与 m21-chipyard-031 的跑法一致）。
           "+verbose",
           "+permissive-off", "none"]
    with log.open("wb") as stream:
        proc = subprocess.run(cmd, stdout=stream, stderr=subprocess.STDOUT,
                              stdin=subprocess.DEVNULL, cwd=str(outdir),
                              timeout=timeout, env=chipyard_libs.env(ROOT))
    return {"rc": proc.returncode, "log": log, "cmd": cmd,
            "records": parse_log(log),
            "guest_out": console.read_bytes() if console.is_file() else b""}


# ---------------------------------------------------------------------------
# 入口态：寄存器转储探针（同一 RTL 仿真器观测，两次扫描合并）
# ---------------------------------------------------------------------------
def _run_probe(workdir, base_reg, cat, sim, toolchain, timeout) -> dict:
    """以 `rb{base_reg}` 作 store 基址转储全部可转储槽（该槽本次缺）。"""
    from legs.gem5 import _probe_words    # 与 gem5 腿同一探针编码（不复制）

    lay = _layout()
    stem = f"probe-b{base_reg}"
    out = Path(workdir) / "entry-probe"
    out.mkdir(parents=True, exist_ok=True)
    words, slots = _probe_words(cat, base_reg, lay.dump_base, lay.result_base)
    elf = assemble(words, out, stem, toolchain, lay.entry)
    obs = observe(elf, out, stem, sim, 0, timeout)
    expect = 8 * len(slots)
    if obs["rc"] != 0:
        raise RuntimeError(f"入口态探针 base=rb{base_reg} rc={obs['rc']}")
    blob = obs["guest_out"]
    if len(blob) != expect:
        raise RuntimeError(f"入口态探针 base=rb{base_reg} 输出 {len(blob)} B "
                           f"!= {expect} B（{len(slots)} 个槽）")
    values = {}
    for pos, (bank, reg) in enumerate(slots):
        values[(bank, reg)] = int.from_bytes(blob[8 * pos:8 * pos + 8], "big")
    return values


def build_entry_state(workdir, toolchain, sim, timeout=DEFAULT_TIMEOUT) -> dict:
    """在同一 RTL 仿真器上观测应用入口态，写 `entry-rtl.json` 并返回状态。

    两次扫描（基址 `rb63` / `rb62`）：每次缺一个作基址的寄存器，合并后覆盖 254 个
    可转储槽（`rd0`/`rb0` 恒零，不转储）；公共槽两侧必须逐槽相等。
    BootROM 的 power stub 在跳转前清零并残留部分寄存器（与 QEMU 腿同一个
    「对端观测的入口态」口径），IDL 参考以它为初态起跑。

    `cfx_regs` 取 `spec/DADAO-12` 的 Tiny 复位口径（Tiny 的 trace 面只观测
    `pc/insn/dst/val/exc`，不含 cfx 计数；fuzz 主体只含寄存器运算，不读 cfx）。
    """
    cat = rules.load()
    sim = Path(sim).resolve()
    first = _run_probe(workdir, 63, cat, sim, toolchain, timeout)
    second = _run_probe(workdir, 62, cat, sim, toolchain, timeout)
    shared = sorted(set(first) & set(second))
    if not shared:
        raise RuntimeError("入口态两次扫描没有公共槽")
    mismatched = [slot for slot in shared if first[slot] != second[slot]]
    if mismatched:
        raise RuntimeError(f"入口态两次扫描在 {len(mismatched)} 个槽上不一致："
                           f"{mismatched[:3]}")
    values = dict(first)
    values.update(second)                 # 第二次补齐第一次缺的基址槽
    banks = {bank: [0] * 64 for bank in ("rd", "rb", "rf", "ra")}
    for (bank, reg), value in values.items():
        banks[bank][reg] = value
    lay = _layout()
    state = {
        "ip": lay.entry,
        "rd": banks["rd"], "rb": banks["rb"],
        "rf": banks["rf"], "ra": banks["ra"],
        "cfx_regs": {
            "3": {"id": layout.HMON_CFXHA, "ver": 0, "trap_num": 0,
                  "sync_num": 0, "async_num": 0, "escape_num": 0,
                  "scratch_num": 2, "async_mask": 0},
            "63": {"id": 63, "ver": 0, "trap_num": 0, "sync_num": 0,
                   "async_num": 0, "escape_num": 0,
                   "scratch_num": 2, "async_mask": 0},
        },
        "slots": len(values),
        "probe_banks": {"rb63": "first", "rb62": "second"},
    }
    out = Path(workdir) / "entry-rtl.json"
    out.write_text(json.dumps(state, indent=1, sort_keys=True) + "\n",
                   encoding="utf-8")
    return state


def load_entry_state(path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# 一个例子：RTL（DUT）+ IDL（参考）两方差分
# ---------------------------------------------------------------------------
def compare_all(left, right, max_diffs: int = 1000) -> list[dict]:
    """按记录序号对齐，返回**每个字段**的差异（`seq` 用基线记录的序号）。

    与 `legs.idl.compare_traces` 的区别只有「同一条记录逐字段全报」：RTL 的
    semihosting 调用记录同时差 `exc`（登记 known-diff）与可能差 `dst/val`
    （`rd8` 返回口径），只报首字段会把 `exc` 的登记变成不可达路径。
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
        for field in idl_leg.FIELDS:
            if lrec.get(field) != rrec.get(field):
                diffs.append({"seq": lrec.get("seq", pos + 1), "field": field,
                              "left": lrec.get(field), "right": rrec.get(field)})
                if len(diffs) >= max_diffs:
                    return diffs
    return diffs


def format_diff(diff: dict) -> str:
    return (f"seq={diff['seq']} field={diff['field']} "
            f"baseline={diff['left']!r} actual={diff['right']!r}")


def run_case(*, index: int, words, exit_code: int, entry: int, workdir,
             bootrom, toolchain, repeat: int = 1, max_records=None,
             reference=None, shrink: bool = False, rtl_sim=None,
             timeout: int = DEFAULT_TIMEOUT, ids=None,
             entry_state=None) -> dict:
    """跑一个例子：RTL 观测 → IDL 参考（RTL 观测的入口态）→ 逐字段差分。"""
    stem = f"ex{index:03d}"
    out = Path(workdir) / stem
    reasons: list[str] = []
    runs: list[dict] = []
    known: list[dict] = []
    first_diff = None
    first_records = None
    idl_info = None
    ref_diff = None
    signature_size = 8 * len(layout.RESULT_REGS)
    sim = Path(rtl_sim) if rtl_sim else ROOT / DEFAULT_SIM
    sim = Path(sim).resolve()
    lay = _layout()

    if shrink:
        return _result(index, stem, ["shrink: RTL 腿未接收缩判据"], records=0,
                       exit_code=None, sha256=None, runs=[], diff=None,
                       known=[], idl=None, signature=None)
    if not entry_state:
        return _result(index, stem, ["缺少 RTL 入口态（entry-rtl.json）"],
                       records=0, exit_code=None, sha256=None, runs=[],
                       diff=None, known=[], idl=None, signature=None)
    state = load_entry_state(entry_state)
    if not sim.is_file():
        return _result(index, stem, [f"RTL 仿真器不存在: {sim}"], records=0,
                       exit_code=None, sha256=None, runs=[], diff=None,
                       known=[], idl=None, signature=None)

    out.mkdir(parents=True, exist_ok=True)
    try:
        elf = assemble(words, out, stem, toolchain, entry)
    except Exception as exc:                       # 装配失败：保留现场，判 FAIL
        return _result(index, stem, [f"装配: {type(exc).__name__}: {exc}"],
                       records=0, exit_code=None, sha256=None, runs=[],
                       diff=None, known=[], idl=None, signature=None)

    lo, hi = entry, entry + lay.image_window
    for run_no in range(repeat):
        try:
            obs = observe(elf, out, stem, sim, run_no, timeout)
            records = window_records(obs["records"], lo, hi)
            if max_records is not None:
                records = records[:max_records]
        except (Exception, SystemExit) as exc:      # 保留现场，判 FAIL
            reasons.append(f"run{run_no}: RTL: {type(exc).__name__}: {exc}")
            break

        trace_path = out / f"trace.r{run_no}.jsonl"
        parts = idl_exec_trace.write_trace(records, trace_path).close()
        problems = check_trace(records)
        if problems:
            reasons.append(f"run{run_no}: RTL trace 格式: "
                           + "; ".join(problems[:3]))
        if obs["rc"] != exit_code:
            reasons.append(f"run{run_no}: RTL 退出码 {obs['rc']!r} != 清单 "
                           f"{exit_code}")
        if obs["rc"] == exit_code and len(obs["guest_out"]) != signature_size:
            reasons.append(
                f"run{run_no}: 签名 {len(obs['guest_out'])} B != {signature_size} B"
                f"（{len(layout.RESULT_REGS)} 个结果槽）")
        runs.append({
            "run": run_no, "records": len(records),
            "exit_code": obs["rc"],
            "sha256": trace_sha256(parts),
            "signature_bytes": len(obs["guest_out"]),
            "signature_sha256": _sha256(obs["guest_out"]),
            "parts": [str(p) for p in parts],
        })
        if first_records is None:
            first_records = records
            # IDL 参考只用 run0 跑一次（后续 run 只验 RTL 确定性）。
            try:
                idl_trace = idl_exec_trace.build_trace(elf, bootrom, state,
                                                       max_records=None)
            except (Exception, SystemExit) as exc:
                reasons.append(f"run{run_no}: IDL: {type(exc).__name__}: {exc}")
            else:
                idl_records = window_records(idl_trace["records"], lo, hi)
                if max_records is not None:
                    idl_records = idl_records[:max_records]
                idl_path = out / "trace.idl.jsonl"
                idl_parts = idl_exec_trace.write_trace(
                    idl_records, idl_path).close()
                idl_problems = check_trace(idl_records)
                if idl_problems:
                    reasons.append("run0: IDL trace 格式: "
                                   + "; ".join(idl_problems[:3]))
                if not idl_trace["halted"]:
                    reasons.append("run0: IDL 未在收尾 semihosting 停机")
                if idl_trace["exit_code"] != exit_code:
                    reasons.append("run0: IDL 退出码 %r != 清单 %d"
                                   % (idl_trace["exit_code"], exit_code))
                idl_info = {
                    "records": len(idl_records),
                    "exit_code": idl_trace["exit_code"],
                    "sha256": trace_sha256(idl_parts),
                    "steps": idl_trace["steps"],
                    "fetch_faults": idl_trace["fetch_faults"],
                    "rd8_skips": idl_trace["rd8_skips"],
                    "halted": idl_trace["halted"],
                    "parts": [str(p) for p in idl_parts],
                }
                unregistered = []
                for diff in compare_all(idl_records, records):
                    hit = classify_known_diff(diff, idl_records)
                    if hit is not None:
                        known.append(hit)
                    else:
                        unregistered.append(diff)
                        if first_diff is None:
                            first_diff = diff
                if unregistered:
                    reasons.append("差分: " + "; ".join(
                        format_diff(d) for d in unregistered[:3])
                        + f"（共 {len(unregistered)} 处，已登记 {len(known)} 处）")

    if len(runs) == repeat and len({r["sha256"] for r in runs}) != 1:
        reasons.append("同一镜像多次 RTL trace 不逐字节一致（确定性失败）")
    if len(runs) == repeat and len({r["signature_sha256"] for r in runs}) != 1:
        reasons.append("同一镜像多次 RTL 签名不一致（确定性失败）")

    if reference is not None and first_records is not None:
        try:
            baseline = read_trace(reference)
            ref_diffs = compare_all(baseline, first_records, max_diffs=1000)
            if ref_diffs:
                ref_diff = ref_diffs[0]
                reasons.append("基线差分: " + format_diff(ref_diff)
                               + f"（共 {len(ref_diffs)} 处）")
        except Exception as exc:
            reasons.append(f"基线读入失败: {type(exc).__name__}: {exc}")

    signature = None
    if runs:
        signature = {"bytes": runs[0]["signature_bytes"],
                     "sha256": runs[0]["signature_sha256"]}
    return _result(index, stem, reasons,
                   records=runs[0]["records"] if runs else 0,
                   exit_code=runs[0]["exit_code"] if runs else None,
                   sha256=runs[0]["sha256"] if runs else None,
                   runs=runs, diff=first_diff, known=known, idl=idl_info,
                   signature=signature, ref_diff=ref_diff)


def _result(index, stem, reasons, *, records, exit_code, sha256, runs, diff,
            known, idl, signature, ref_diff=None) -> dict:
    if not reasons:
        detail = "IDL↔RTL 逐字段一致"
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
        "detail": detail,
    }

#!/usr/bin/env python3
"""gem5 SE 腿：随机镜像 → gem5 SE 逐指令 trace，并与 IDL 参考执行器两方差分
（`m21-testcases-014`）。

口径（真源 `idl/docs/trace-format.md` §2–§5）：

* **观测面直接复用** `m21-gem5-003` 的 producer（`configs/dadao/se.py
  --trace-field`）：`pc/insn/id/mn/dst/val/exc` 的投影、Minor 退休序缓冲、终止
  semihosting 记录丢弃都在组件补丁里，本文件只做「装配、跑、落盘、取签名/退出码/
  入口态」的适配，**不重写 trace 生成**；
* **镜像**：与 IDL 腿同一字流。gem5 SE 只映射 ELF 段与栈，而随机镜像的数据区、
  结果缓冲与退出块都在 ELF 段之外（QEMU 侧靠平坦 RAM）⇒ 用同一 `.o` 重新链接一份
  覆盖 RAM 窗口 `[ram_base, guard_base)` 的单个 PT_LOAD（`.text` 地址不变），
  两侧都跑这份 ELF；
* **入口态**：SE 不跑 BootROM，入口寄存器组由 gem5 设置。按 `trace-format.md
  §2.2/§5` 的「种子到对端观测的入口态」，一个寄存器转储探针在**同一 gem5** 上
  观测入口态：探针以某个寄存器作 store 基址（该寄存器入口值被覆盖），用两个不同
  基址各跑一次，合并后覆盖 254 个可转储槽（`rd0`/`rb0` 恒零，不转储）并互相核对
  公共 252 槽；观测值写 `entry.json` 供 IDL 起跑。`mode/cfx` 取 Tiny 复位口径
  （`spec/DADAO-12`：hypv / cfx63 复位），`cfx_regs` 的计数与 scratch 取 cg7 复位值
  （0/2）；body 不含 cfx 寄存器指令，由 `run_case` fail-closed 断言（清单 ids 出现
  `cfx2*` 即判 FAIL）；
* **退出码**：gem5 rc == 清单 `exit_code`；**签名**：`console_out` 的
  `8 × len(RESULT_REGS)` 字节（SYS_WRITE 块写通道，`contract-semihosting §3`）；
* **比较**：按 `seq` 逐字段（`legs.idl.compare_traces`）。**已登记 known-diff**
  只有 semihosting `SYS_WRITE` 的 `rd8`（IDL 无块写通道 ⇒ 返回请求长度，gem5 真写
  ⇒ 返回 0），与 QEMU 腿同一窄口径条目（直接复用 `legs.qemu` 的登记与判定）；
  未登记差异一律 FAIL 并定位到 `seq` + 字段；
* **CPU**：SE 的 semihosting 只在 timed 配置下挂接（`se.py`），而 Minor 的 LSQ 在
  SE 下不等 store 落盘（producer 的 wait 只覆盖 FS workload）⇒ `SYS_WRITE`/
  `SYS_EXIT` 会读到旧参数块；本腿用 `--cpu-type timing`（store 单条完成，参数块
  对 trap 可见）。

本模块不引入 ISA/机器常量：RAM 窗口、结果槽、退出块、服务号全部从 `layout.py`
（契约 + runtime.yaml）派生，期望退出码从清单来。
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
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
import inst_sweep  # noqa: E402
import legs.idl as idl_leg  # noqa: E402
import legs.qemu as qemu_leg  # noqa: E402
import layout  # noqa: E402
import rules  # noqa: E402

DEFAULT_GEM5 = ".work/source/gem5/build/DADAO/gem5.opt"
DEFAULT_CONFIG = ".work/source/gem5/configs/dadao/se.py"
DEFAULT_CYCLE_TABLE = ROOT / "contracts" / "wuming-cycles.yaml"
DEFAULT_TIMEOUT = 300
# SE 的 semihosting 只在 timed 配置下挂接；Minor 在 SE 下不能让 trap 看到本指令
# 之前 store 的参数块（见模块注释）⇒ 用 timing（store 单条完成）。
CPU_TYPE = "timing"
# 安全上限：命中它 se.py 以 rc=125 收尾，不会被当成 guest 退出。
MAX_INSTS = 2_000_000

# 只读复用 IDL 腿的 trace 口径（同一格式、同一比较器，不造第二份）。
TraceFormatError = idl_leg.TraceFormatError
read_trace = idl_leg.read_trace
check_trace = idl_leg.check_trace
compare_traces = idl_leg.compare_traces
format_diff = idl_leg.format_diff
trace_sha256 = idl_leg.trace_sha256

# 已登记 known-diff 与 QEMU 腿**同一份**（同规格、窄口径；未命中即 FAIL）。
# 条目 reason 文本按 QEMU 写明，但发散类同：DUT 真写缓冲区、IDL 无块写通道而返回
# 请求长度 ⇒ 只有 `rd8` 的写回集合/值不同；两侧 guest 都不读该返回值。
KNOWN_DIFFS = qemu_leg.KNOWN_DIFFS
classify_known_diff = qemu_leg.classify_known_diff

# 单 PT_LOAD 覆盖 RAM 窗口：QEMU 的平坦 RAM 等价物。`.text` 仍固定在 ENTRY。
_GEM5_LDS = """ENTRY(_start)
PHDRS {{ image PT_LOAD FLAGS(7); }}
SECTIONS
{{
  . = 0x{ram_base:x};
  .ram_lo : {{ BYTE(0) }} : image
  . = 0x{entry:x};
  .text : {{ *(.text .text.*) }} : image
  . = 0x{ram_hi:x};
  .ram_hi : {{ BYTE(0) }} : image
  /DISCARD/ : {{ *(.note.GNU-stack) *(.comment) }}
}}
"""

_LAYOUT = None


def _layout() -> layout.Layout:
    global _LAYOUT
    if _LAYOUT is None:
        _LAYOUT = layout.load()
    return _LAYOUT


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


# ---------------------------------------------------------------------------
# 镜像：同一字流 → 覆盖 RAM 窗口的 ELF（装配复用 `inst_sweep`，只换链接布局）
# ---------------------------------------------------------------------------
def assemble(words, outdir, stem, toolchain, expected_entry) -> Path:
    """字流 → gem5 SE 可跑的 ELF；返回路径（入口核对清单 layout.entry）。

    ELF 固定部署为 `<outdir>/run.elf`，gem5 以 `./run.elf`（相对 cwd）作为
    `--binary` 起跑：SE 入口的 SP 由 `argv[0]`/AT_EXECFN 的字符串长度决定，
    统一字符串让同一 workdir 下每一例的入口态一致（否则每个文件名都会让 SP 漂移
    几十字节，探针观测值不可复用）。
    """
    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    base_elf, _raw = inst_sweep.assemble([int(w) for w in words], outdir,
                                         stem, Path(toolchain))
    if expected_entry is None:
        raise TraceFormatError("gem5 腿需要清单 layout.entry（fail-closed）")
    lay = _layout()
    lds = outdir / f"{stem}.gem5.lds"
    lds.write_text(_GEM5_LDS.format(ram_base=lay.ram_base, entry=lay.entry,
                                    ram_hi=lay.guard_base))
    obj = outdir / f"{stem}.o"
    elf = outdir / "run.elf"
    subprocess.run([str(Path(toolchain) / "ld.lld"), "-T", str(lds), str(obj),
                    "-o", str(elf)], check=True)
    entry = idl_leg.elf_entry(elf)
    if entry != expected_entry:
        raise TraceFormatError(
            f"ELF 入口 0x{entry:016x} != 清单 layout.entry 0x{expected_entry:016x}")
    if entry != idl_leg.elf_entry(base_elf):
        raise TraceFormatError("gem5 ELF 入口与标准装配入口不一致")
    return elf


# ---------------------------------------------------------------------------
# 运行：gem5 SE（timing）+ producer（字段 trace / 签名 / 退出码）
# ---------------------------------------------------------------------------
def _run_gem5(elf, outdir, stem, gem5, config, cycle_table, run_no,
              timeout, trace_name=None) -> dict:
    """跑一次 gem5 SE；返回 rc/日志路径/字段 trace 路径/签名路径。"""
    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    if Path(elf).resolve() != (outdir / "run.elf").resolve():
        raise TraceFormatError(f"gem5 镜像未部署为 {outdir / 'run.elf'}")
    m5dir = outdir / f"{stem}.m5out.r{run_no}"
    trace_path = outdir / (trace_name or f"trace.gem5.r{run_no}.jsonl")
    console = outdir / f"{stem}.semi.r{run_no}.out"
    log = outdir / f"{stem}.gem5.r{run_no}.log"
    lay = _layout()
    cmd = [str(gem5), f"--outdir={m5dir}", str(config),
           "--cpu-type", CPU_TYPE,
           "--cycle-table", str(cycle_table),
           "--binary", "./run.elf",
           "--mem-base", hex(lay.ram_base),
           "--mem-size", "256MiB",
           "--max-insts", str(MAX_INSTS),
           "--trace-field", str(trace_path),
           "--console-out", str(console),
           "--semihost", "on",
           "--guest-stdin", "/dev/null"]
    with log.open("wb") as stream:
        proc = subprocess.run(cmd, stdout=stream, stderr=subprocess.STDOUT,
                              stdin=subprocess.DEVNULL, cwd=str(outdir),
                              timeout=timeout)
    # gem5 timing 的 stats.txt 每跑约 48 MB（64 线程上下文的逐桶统计），与功能
    # 判据无关；只保留 config.ini/config.json 与退出原因日志，避免批跑把磁盘吃满。
    stats = m5dir / "stats.txt"
    if stats.is_file():
        stats.unlink()
    return {"rc": proc.returncode, "log": log, "trace": trace_path,
            "console": console, "cmd": cmd}


def _log_excerpt(log: Path, lines: int = 3) -> str:
    try:
        text = log.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return ""
    hits = [line for line in text
            if ("GEM5_EXIT_CAUSE" in line or "warn: DADAO" in line
                or "panic" in line.lower())]
    return " | ".join(hits[-lines:])


def observe(elf, outdir, stem, gem5, config, cycle_table, run_no=0,
            timeout=DEFAULT_TIMEOUT, trace_name=None) -> dict:
    """跑一次 gem5 SE，返回记录/退出码/签名（trace 形状校验由调用方做）。"""
    run = _run_gem5(elf, outdir, stem, gem5, config, cycle_table, run_no,
                    timeout, trace_name)
    result = {"rc": run["rc"], "log": run["log"], "cmd": run["cmd"]}
    if not run["trace"].is_file():
        raise TraceFormatError(f"gem5 未产出字段 trace（rc={run['rc']}）："
                               f"{_log_excerpt(run['log'])}")
    result["records"] = read_trace(run["trace"])
    result["parts"] = [run["trace"]]
    result["guest_out"] = (run["console"].read_bytes()
                           if run["console"].is_file() else b"")
    return result


# ---------------------------------------------------------------------------
# 入口态：寄存器转储探针（同一 gem5 观测，两次扫描合并）
# ---------------------------------------------------------------------------
def _store_reg(catalog, bank: str, reg: int, base_reg: int, offset: int) -> int:
    """`bank:reg` → 内存（含 rf0/ra0：它们不是零寄存器，`layout.store` 只收非零）。

    编码表与 `layout.store` 同源（`contracts/opcodes.yaml`），不另建映射。
    """
    op = {"rd": "st.o_rrii_rd", "rb": "st.o_rrii_rb",
          "rf": "st.o_rrii_rf", "ra": "st.o_rrii_ra"}[bank]
    field = {"rd": "rdha", "rb": "rbha", "rf": "rfha", "ra": "raha"}[bank]
    return catalog.encode(op, {field: reg, "rbhb": base_reg, "imms12": offset})


def _probe_words(catalog, base_reg: int, dump_base: int,
                 result_base: int) -> tuple[list[int], list[tuple[str, int]]]:
    """生成寄存器转储探针；返回 (字流, 槽序 [(bank, reg), …])。

    `base_reg` 作 store 基址（入口值被覆盖 ⇒ 该次扫描缺这一个槽）；
    其余 `rd1–63`/`rb1–63`/`rf0–63`/`ra0–63` 逐个存进 `dump_base` 起的连续 8 B 槽。
    """
    words = layout.imm64(catalog, "rb", base_reg, dump_base)
    slots: list[tuple[str, int]] = []
    for bank in ("rd", "rb", "rf", "ra"):
        for reg in range(64):
            if bank in ("rd", "rb") and reg == 0:   # rd0 = 0；rb0 = IP
                continue
            if bank == "rb" and reg == base_reg:
                continue
            slots.append((bank, reg))
            words.append(_store_reg(catalog, bank, reg, base_reg,
                                    8 * (len(slots) - 1)))
    nbytes = 8 * len(slots)
    arg = result_base
    words += layout.imm64(catalog, "rb", 16, arg)
    for value, offset in ((1, 0), (dump_base, 8), (nbytes, 16)):
        words += layout.imm64(catalog, "rd", 4, value)
        words.append(layout.store(catalog, "rd", 4, 16, offset))
    words += layout.imm64(catalog, "rd", 16, layout.SYS_WRITE)
    words.append(catalog.encode(
        "trap_ciii_cfx", {"cfxha": layout.HMON_CFXHA,
                          "immu18": layout.SEMIHOST_TAG + layout.SYS_WRITE}))
    lay = _layout()
    words += layout.imm64(catalog, "rb", 16, lay.exit_block)
    for value, offset in ((layout.ADP_STOPPED_APP_EXIT, 0), (0, 8)):
        words += layout.imm64(catalog, "rd", 4, value)
        words.append(layout.store(catalog, "rd", 4, 16, offset))
    words += layout.imm64(catalog, "rd", 16, layout.SYS_EXIT)
    words.append(catalog.encode(
        "trap_ciii_cfx", {"cfxha": layout.HMON_CFXHA,
                          "immu18": layout.SEMIHOST_TAG + layout.SYS_EXIT}))
    words.append(layout.nop_word(catalog))
    return words, slots


def _run_probe(workdir, base_reg, cat, gem5, config, cycle_table, toolchain,
               timeout) -> dict:
    lay = _layout()
    stem = f"probe-b{base_reg}"
    out = Path(workdir) / "entry-probe"
    out.mkdir(parents=True, exist_ok=True)
    words, slots = _probe_words(cat, base_reg, lay.dump_base, lay.result_base)
    elf = assemble(words, out, stem, toolchain, lay.entry)
    run = _run_gem5(elf, out, stem, gem5, config, cycle_table, 0, timeout,
                    trace_name=f"{stem}.trace.jsonl")
    expect = 8 * len(slots)
    if run["rc"] != 0:
        raise RuntimeError(f"入口态探针 base=rb{base_reg} rc={run['rc']}："
                           f"{_log_excerpt(run['log'])}")
    blob = run["console"].read_bytes() if run["console"].is_file() else b""
    if len(blob) != expect:
        raise RuntimeError(f"入口态探针 base=rb{base_reg} 输出 {len(blob)} B "
                           f"!= {expect} B（{len(slots)} 个槽）")
    values = {}
    for pos, (bank, reg) in enumerate(slots):
        values[(bank, reg)] = int.from_bytes(blob[8 * pos:8 * pos + 8], "big")
    return values


def build_entry_state(workdir, bootrom, toolchain, gem5, config, cycle_table,
                      timeout=DEFAULT_TIMEOUT) -> dict:
    """在同一 gem5 上观测 SE 入口态，写 `entry.json` 并返回状态字典。

    两次扫描（基址 `rb63` / `rb62`）：每次缺一个作基址的寄存器，合并后覆盖 254 个
    可转储槽（`rd0`/`rb0` 恒零，不转储）；公共槽两侧必须逐槽相等（同机同配置的独立两次观测）。
    """
    cat = rules.load()
    first = _run_probe(workdir, 63, cat, gem5, config, cycle_table, toolchain,
                       timeout)
    second = _run_probe(workdir, 62, cat, gem5, config, cycle_table, toolchain,
                        timeout)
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
        # Tiny 复位口径（spec/DADAO-12 cg7）：计数 0、scratch 2。id/ver 是 HW
        # 只读声明、不参与 trace 比较；body 出现 cfx 寄存器指令时 run_case 直接 FAIL。
        "cfx_regs": {
            "3": {"id": layout.HMON_CFXHA, "ver": 0, "trap_num": 0,
                  "sync_num": 0, "async_num": 0, "escape_num": 0,
                  "scratch_num": 2, "async_mask": 0},
            "63": {"id": 63, "ver": 0, "trap_num": 0, "sync_num": 0,
                   "async_num": 0, "escape_num": 0, "scratch_num": 2,
                   "async_mask": 0},
        },
        "slots": len(values),
        "probe_banks": {"rb63": "first", "rb62": "second"},
    }
    out = Path(workdir) / "entry.json"
    out.write_text(json.dumps(state, indent=1, sort_keys=True) + "\n",
                   encoding="utf-8")
    return state


def load_entry_state(path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# 一个例子：gem5（DUT）+ IDL（参考，种子到 gem5 观测的入口态）两方差分
# ---------------------------------------------------------------------------
def _cfx_ops(ids) -> list[str]:
    return [op for op in ids if isinstance(op, str) and op.startswith("cfx2")]


def run_case(*, index: int, words, exit_code: int, entry: int, workdir,
             bootrom, toolchain, repeat: int = 1, max_records=None,
             reference=None, shrink: bool = False, gem5=None,
             gem5_config=None, cycle_table=None,
             entry_state=None, timeout: int = DEFAULT_TIMEOUT,
             ids=None) -> dict:
    """跑一个例子：gem5 观测 → IDL 参考（gem5 入口态）→ 逐字段差分。"""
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
    bootrom = Path(bootrom)
    toolchain = Path(toolchain)
    gem5 = Path(gem5) if gem5 else ROOT / DEFAULT_GEM5
    gem5_config = Path(gem5_config) if gem5_config else ROOT / DEFAULT_CONFIG
    cycle_table = Path(cycle_table) if cycle_table else DEFAULT_CYCLE_TABLE

    if shrink:
        return _result(index, stem, ["shrink: gem5 腿未接收缩判据"], records=0,
                       exit_code=None, sha256=None, runs=[], diff=None,
                       known=[], idl=None, signature=None)
    if ids is not None:
        cfx = _cfx_ops(ids)
        if cfx:
            return _result(index, stem,
                           [f"清单含 cfx 寄存器指令 {cfx[:3]}（SE 的 cfx 寄存器面"
                            f"未建模，不能做逐字段差分）"],
                           records=0, exit_code=None, sha256=None, runs=[],
                           diff=None, known=[], idl=None, signature=None)
    if not entry_state:
        return _result(index, stem, ["缺少 gem5 入口态（entry.json）"],
                       records=0, exit_code=None, sha256=None, runs=[],
                       diff=None, known=[], idl=None, signature=None)
    state = load_entry_state(entry_state)

    out.mkdir(parents=True, exist_ok=True)
    try:
        elf = assemble(words, out, stem, toolchain, entry)
    except Exception as exc:                       # 装配失败：保留现场，判 FAIL
        return _result(index, stem, [f"装配: {type(exc).__name__}: {exc}"],
                       records=0, exit_code=None, sha256=None, runs=[],
                       diff=None, known=[], idl=None, signature=None)

    for run_no in range(repeat):
        try:
            obs = observe(elf, out, stem, gem5, gem5_config, cycle_table,
                          run_no, timeout)
            records = obs["records"]
            if max_records is not None:
                records = records[:max_records]
        except (Exception, SystemExit) as exc:     # 保留现场，判 FAIL
            reasons.append(f"run{run_no}: gem5: {type(exc).__name__}: {exc}")
            break

        trace_path = out / f"trace.r{run_no}.jsonl"
        parts = idl_exec_trace.write_trace(records, trace_path).close()
        problems = check_trace(records)
        if problems:
            reasons.append(f"run{run_no}: gem5 trace 格式: "
                           + "; ".join(problems[:3]))
        if obs["rc"] != exit_code:
            reasons.append(f"run{run_no}: gem5 退出码 {obs['rc']!r} != 清单 "
                           f"{exit_code}（{_log_excerpt(obs['log'], 1)}）")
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
            # IDL 参考只用 run0 的 gem5 入口态跑一次（后续 run 只验 gem5 确定性）。
            try:
                idl_trace = idl_exec_trace.build_trace(
                    elf, bootrom, state, max_records=max_records)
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
                unregistered = [d for d in diffs
                                if classify_known_diff(d, idl_trace["records"])
                                is None]
                for diff in diffs:
                    hit = classify_known_diff(diff, idl_trace["records"])
                    if hit is not None:
                        known.append(hit)
                    elif first_diff is None:
                        first_diff = diff
                if unregistered:
                    reasons.append("差分: " + "; ".join(
                        format_diff(d) for d in unregistered[:3])
                        + f"（共 {len(diffs)} 处，已登记 {len(known)} 处）")

    if len(runs) == repeat and len({r["sha256"] for r in runs}) != 1:
        reasons.append("同一镜像多次 gem5 trace 不逐字节一致（确定性失败）")
    if len(runs) == repeat and len({r["signature_sha256"] for r in runs}) != 1:
        reasons.append("同一镜像多次 gem5 签名不一致（确定性失败）")

    if reference is not None and first_records is not None:
        try:
            baseline = read_trace(reference)
            ref_diffs = compare_traces(baseline, first_records, max_diffs=1000)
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
        detail = "IDL↔gem5 逐字段一致"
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

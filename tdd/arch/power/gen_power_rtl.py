#!/usr/bin/env python3
"""`tdd/arch/power/gen_power_rtl.py` — 由 cfx_power 探针表生成 RTL（chipyard
`WumingVastConfig`）的 `.S` 探针。

**单一真源**：探针表、寄存器编码、期望值都在 `power_vast.py`（QEMU/gem5 同一
份，含 `hdl/tools/chipyard/excp/prevcfx.S` 的检查点思路）；本生成器只把同一张表落成
RTL 可装配的汇编文本，**不新增第二条判据**。

RTL 与 QEMU/gem5 的差异只有「故障观察通道」与「运行模式」：

  * 故障：QEMU/gem5 用载体自装的 `cfx_hmon.hypv` 处理程序；RTL 用测试链固件的
    hmon（cause 在 hmon 数据页 `+0x00`、回落点 `+0x18`；常量 = `machine-tiny.inc`
    的 `HMON_DATA_BASE`/`HMON_FRAME_*`，与 `tdd/arch/umon/cfx02_regs.S` /
    `hdl/tools/chipyard/excp/prevcfx.S` 同一约定）；
  * 运行模式：RTL 的 BootROM 把测试体交付为 cfx_power（cfx63）/hypv；
    非 hmon 模式由生成文本在 pre 槽之后经 `cfx_hmon` 的模式行降模式（与
    `power_vast.py` 同一协议：smon 放行 `cfx_power cg3 rc12` deleg，收尾回
    hypv 后还原），mid 槽在目标模式执行、post 槽回 hypv 执行。

用法：
  gen_power_rtl.py --only arch-power-001 --out PATH
  gen_power_rtl.py --only arch-power-001            # 打到 stdout
  gen_power_rtl.py --only write0 # 写侧：写 0 接受
  gen_power_rtl.py --only poweroff|hard-reset|soft-reset  # 写侧：写位 ⇒ 结束仿真
"""
from __future__ import annotations

import argparse
import importlib.util
import sys
from pathlib import Path

_HERE = Path(__file__).resolve()
_ARCH = _HERE.parents[1]
_REPO = _HERE.parents[3]

for _sub in (("tdd", "tools", "arch"), ("tdd", "tools", "lib"),
             ("tdd", "shared")):
    _p = str(_REPO / Path(*_sub))
    if _p not in sys.path:
        sys.path.insert(0, _p)

CARRIER = _HERE.with_name("power_vast.py")

# `cfx_power cg8 rc1`（`DADAO-12`，WO）的 bit0/1/2 写侧探针
# ：(名字, 写入值, RTL `io.power.action` 编码)。
# 动作编码是本实现**文档化的内部约定**（`GewuFile` 的 `power` 端口注释：
# 0 = POWEROFF、1 = HARD_RESET、2 = SOFT_RESET，bit0 优先，与 QEMU/gem5 同序），
# 只用于核对 `+verbose` 的 `WumingCore: power ... action=` 行，不是 spec 派生值。
# bit1/2 在本测试机无法真正重启 ⇒ 按 gem5 同口径「结束仿真 + harness 重启」。
POWER_ACTIONS = (
    ("poweroff", 0x1, 0),
    ("hard-reset", 0x2, 1),
    ("soft-reset", 0x4, 2),
)


def _rtl_vast_layout() -> list:
    """RTL（`WumingVastConfig`）的测试体固定地址覆盖。

    `inst_test.inc` 从共享的 `machine-tiny.inc` 取 `TEST_BUF`/`TEST_EXITB`
    （`RAM_BASE = 0xffffff_0000_0000`，Tiny 的 RAM 别名）；但 RTL 把测试体交付
    在核内 SRAM（`0x0fff_0000_2000`，`addr[47:42] ≠ 0` 不经翻译），Vast 的
    签名区/退出块因此必须落在 `HMON_BASE + 0x1000` / `+0x30`——与
    `cache_rtl.S` / `cfx5_regs.S` 同一份布局。不覆盖的话，
    每次 `__REC` 都写到 `0xffffff_xxx`（cfx 内部空间）⇒ CFXMEM，固件 hmon
    把 IP 弹回同一故障点 ⇒ 死循环到 host 超时（RTL 实测：140k cycle / 60 s
    仍在 exception 循环，`sim.log` 无签名）。
    """
    return [
        "\t@@ Vast RTL 固定地址（覆盖 inst_test.inc 的 Tiny 地址）：签名区在",
        "\t@@ 核内 SRAM `HMON_BASE + 0x1000`、SYS_EXIT 参数块在 `+0x30`。",
        "\t.set\tTEST_BUF,   HMON_BASE + 0x1000",
        "\t.set\tTEST_EXITB, HMON_BASE + 0x0030",
        "",
    ]


def load_carrier():
    spec = importlib.util.spec_from_file_location("_arch_power_vast_gen",
                                                  CARRIER)
    if spec is None or spec.loader is None:
        raise SystemExit("gen_power_rtl: 无法加载 %s" % CARRIER)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _mode_enter(mode: str) -> list:
    """`hmon` 之外的运行模式切换（与 QEMU 载体同一协议）。

    从 hypv（源 cfx = cfx_power）经 `trap cfx_hmon` 降模式；目标模式行的向量指回
    `pwr_hypv_ret`（切回 hypv），hypv 行的向量指 `pwr_mode_entry`。smon 的
    `cg` 访问需要 `cfx_power cg3 rc12`（`cg_reg_deleg`）放行（`DADAO-12`），
    原值存 hmon 数据页 `+0x40`，回到 hypv 后还原并回读校验。
    返回 `(入口块, 收尾块)`；失败路径跳 `pwr_perm_fail`（退出码 0xE3）。
    """
    row = 2 if mode == "smon" else 0
    value = 2 if mode == "smon" else 0
    head = []
    if mode == "smon":
        head += [
            "\t@@ smon：打开 cfx_power cg3 rc12（cg_reg_deleg），保存原值",
            "\tset.rb rb5, HMON_DATA_BASE + 0x40",
            "\tcfx2rd\tcfx_power, cg3, rc12, rd5",
            "\tst.o rd5, [rb5, 0]",
            "\tset.rd rd6, 0x8",
            "\tcfx2rc\tcfx_power, cg3, rc12, rd6",
            "\tcfx2rd\tcfx_power, cg3, rc12, rd5",
            "\tset.rd rd6, 0x8",
            "\tcmp.uo\trd7, rd5, rd6",
            "\tbr.nz {rd7}?, [rb0, pwr_perm_fail]",
            "",
        ]
    head += [
        "\t@@ cfx_hmon.%s 行：收尾回到 hypv 的 pwr_hypv_ret" % mode,
        "\tset.rb rb2, pwr_hypv_ret",
        "\trb2rd rd6, rb2, 1",
        "\tcfx2rc\tcfx_hmon, cg%d, rc15, rd6" % row,
        "\tset.rd rd6, 3",
        "\tcfx2rc\tcfx_hmon, cg%d, rc14, rd6" % row,
        "",
        "\t@@ cfx_hmon.hypv 行：进入目标模式",
        "\tset.rb rb2, pwr_mode_entry",
        "\trb2rd rd6, rb2, 1",
        "\tcfx2rc\tcfx_hmon, cg3, rc15, rd6",
        "\tset.rd rd6, %d" % value,
        "\tcfx2rc\tcfx_hmon, cg3, rc14, rd6",
        "\ttrap cfx_hmon, 0",
        "\tswym 0",
        "pwr_mode_entry:",
        "",
    ]
    tail = [
        "\t@@ 回到 hypv：恢复平台 hmon 向量与 switch_run_mode，再还原 deleg",
        "\ttrap cfx_hmon, 0",
        "\tswym 0",
        "pwr_hypv_ret:",
        "\tset.rb rb2, HMON_BASE",
        "\trb2rd rd6, rb2, 1",
        "\tcfx2rc\tcfx_hmon, cg3, rc15, rd6",
        "\tset.rd rd6, 3",
        "\tcfx2rc\tcfx_hmon, cg3, rc14, rd6",
    ]
    if mode == "smon":
        tail += [
            "\tset.rb rb5, HMON_DATA_BASE + 0x40",
            "\tld.o rd6, [rb5, 0]",
            "\tcfx2rc\tcfx_power, cg3, rc12, rd6",
            "\tcfx2rd\tcfx_power, cg3, rc12, rd5",
            "\tcmp.uo\trd7, rd5, rd6",
            "\tbr.nz {rd7}?, [rb0, pwr_perm_fail]",
        ]
    tail.append("")
    return head, tail


def render(case_id: str, mode: str = "hmon") -> str:
    carrier = load_carrier()
    if mode not in carrier.MODES:
        raise SystemExit("gen_power_rtl: 未知模式 %r（允许 %s）"
                         % (mode, list(carrier.MODES)))
    table = carrier.slot_table(case_id)
    values = carrier.expected_values(case_id)
    lines = [
        "@@ 自动生成（tdd/arch/power/gen_power_rtl.py）"
        "——禁止手改。",
        "@@ 源：tdd/arch/power/power_vast.py 的探针表（与 QEMU/gem5 同一份）。",
        "@@ case %s mode %s：%d 个槽，期望 %s" % (
            case_id, mode, len(values),
            ", ".join("%s=%#x" % (label, value)
                      for label, value in zip(carrier.slot_labels(case_id),
                                              values))),
        "",
        "\t.include \"tdd/inst/macros/inst_test.inc\"",
        "",
    ] + _rtl_vast_layout() + [
        "\t__TEST_BEGIN",
        "\tset.rb rb20, HMON_DATA_BASE\t@@ 测试链固件 hmon 的异常帧槽",
        "\tset.rb rb21, abort",
        "\tst.o rb21, [rb20, HMON_FRAME_RETURN]\t@@ 任何未预期异常 ⇒ abort（fail-closed）",
        "",
    ]

    def emit_phase(phase: str) -> None:
        for idx, (ph, label, spec) in enumerate(table):
            if ph != phase:
                continue
            lines.append("\t@@ 槽 %d：%s（期望 %#x）"
                         % (idx, label, values[idx]))
            lines.extend(carrier.slot_asm(spec, idx))
            lines.append("")

    emit_phase("pre")
    if mode != "hmon":
        head, tail = _mode_enter(mode)
        lines.extend(head)
    emit_phase("mid")
    if mode != "hmon":
        lines.extend(tail)
    emit_phase("post")
    lines += [
        "\t__TEST_END",
        "pwr_perm_fail:",
        "\t__EXIT\t0xE3",
        "abort:",
        "\t__EXIT\t126",
        "\t__TEST_SECTIONS",
        "",
    ]
    return "\n".join(lines)


def render_diagnose() -> str:
    """未纳入判据的差分探针（写 0 / 读 cg7 rc0 / 读 cg7 rc63）：每探针两槽（cause, 值）。

    只作 `--diagnose` 的逐方报告（QEMU/gem5 与 RTL 的现状对照），不进
    `expected.yaml`（规范与实现不一致时，不拿实现现状当期望）。
    """
    carrier = load_carrier()
    codes = carrier.cfx_codes()
    name = {codes["power"]: "cfx_power", codes["hmon"]: "cfx_hmon"}
    lines = [
        "@@ 自动生成（tdd/arch/power/gen_power_rtl.py --diagnose；"
        "——禁止手改。",
        "@@ 诊断用，不参与签名判据：每探针两槽（cause, 读回值）。",
        "",
        "\t.include \"tdd/inst/macros/inst_test.inc\"",
        "",
    ] + _rtl_vast_layout() + [
        "\t__TEST_BEGIN",
        "\tset.rb rb20, HMON_DATA_BASE",
        "\tset.rb rb21, abort",
        "\tst.o rb21, [rb20, HMON_FRAME_RETURN]",
        "",
    ]
    for idx, (kind_label, kind, cg, rc) in enumerate(carrier.DIAG_PROBES):
        target = "%s, cg%d, rc%d" % (name[codes["power"]], cg, rc)
        lab = "d%d" % idx
        lines += [
            "\t@@ %s" % kind_label,
            "\tst.o rd0, [rb20, HMON_FRAME_CAUSE_ID]\t@@ 清固件 cause 槽（不靠残留）",
            "\tset.rb rb21, %s" % lab,
            "\tst.o rb21, [rb20, HMON_FRAME_RETURN]\t@@ 返回点 = 本探针之后",
            "\tset.rd rd5, 0",
        ]
        if kind == "wr":
            lines += ["\tset.rd\trd6, 0",
                      "\tcfx2rc\t%s, rd6" % target]
        else:
            lines += ["\tcfx2rd\t%s, rd5" % target]
        lines += ["%s:" % lab,
                  "\tld.o rd6, [rb20, HMON_FRAME_CAUSE_ID]",
                  "\t__REC rd6",
                  "\t__REC rd5",
                  ""]
    lines += ["\t__TEST_END", "abort:", "\t__EXIT\t126",
              "\t__TEST_SECTIONS", ""]
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# 写侧探针：`cfx_power cg8 rc1`（WO，`DADAO-12`）
#
# 与 QEMU/gem5 的同一场景（`power_vast.py` 的 `wr_ok` 槽 = 写 0 被接受；
# `poweroff.S` 式的「写位 ⇒ 结束仿真」）：bit0/1/2 在测试机上的约定是
# **结束仿真**，复位 = 结束 + harness 重启（gem5 `DADAO_POWER_*` 同口径）。
# 失败路径：写被拒/未结束仿真 ⇒ `abort`（`__EXIT 126`），不是静默通过。
# ---------------------------------------------------------------------------
def _probe_head(reason: str) -> list:
    return [
        "@@ 自动生成（tdd/arch/power/gen_power_rtl.py）"
        "——禁止手改。",
        "@@ %s" % reason,
        "",
        "\t.include \"tdd/inst/macros/inst_test.inc\"",
        "",
    ] + _rtl_vast_layout() + [
        "\t__TEST_BEGIN",
        "\tset.rb rb20, HMON_DATA_BASE",
        "\tset.rb rb21, abort",
        "\tst.o rb21, [rb20, HMON_FRAME_RETURN]\t@@ 任何意外异常 ⇒ abort（fail-closed）",
        "\tst.o rd0, [rb20, HMON_FRAME_CAUSE_ID]\t@@ 清固件 cause 槽（不靠残留）",
    ]


def render_write0() -> str:
    """写 0 被接受 + 读同一寄存器 ⇒ `CFXREG`（两槽）。

    槽 0 = 写 0 之后固件 hmon 的 cause 槽（0 = 被接受，没有 `CFXREG`）；
    槽 1 = `cfx2rd` 触发 `CFXREG` 后 cause 槽的值。与 `power_vast.py` 的
    `power_ctrl_write0_ok` 槽（QEMU/gem5）同场景。
    """
    carrier = load_carrier()
    codes = carrier.cfx_codes()
    target = "cfx_power, cg%d, rc%d" % (8, 1)
    if codes["power"] != 63:
        raise SystemExit("gen_power_rtl: cfx_power 不是 63（%r）"
                         % codes["power"])
    lines = _probe_head("写 0 被接受（WO）+ 读同一寄存器 ⇒ CFXREG。")
    lines += [
        "\tset.rd\trd6, 0",
        "\tcfx2rc\t%s, rd6\t@@ 写 0：WO 写必须被接受" % target,
        "\tld.o rd5, [rb20, HMON_FRAME_CAUSE_ID]",
        "\t__REC\trd5\t@@ 槽 0 = 0（接受）",
        "\tst.o rd0, [rb20, HMON_FRAME_CAUSE_ID]\t@@ 清 cause 槽",
        "\tset.rb rb21, read_done",
        "\tst.o rb21, [rb20, HMON_FRAME_RETURN]\t@@ 读故障的返回点",
        "\tcfx2rd\t%s, rd6\t@@ WO 读 ⇒ CFXREG" % target,
        "read_done:",
        "\tld.o rd5, [rb20, HMON_FRAME_CAUSE_ID]",
        "\t__REC\trd5\t@@ 槽 1 = CFXREG",
        "\t__TEST_END",
        "abort:",
        "\t__EXIT\t126",
        "\t__TEST_SECTIONS",
        "",
    ]
    return "\n".join(lines)


def render_power_action(name: str) -> str:
    """写 `bit0/1/2` ⇒ 仿真结束（零槽；写被接受由 `+verbose` 现场断言）。

    仿真结束由 harness 的 success 线（`io.halted`）驱动 `$finish`，所以本探针
    **不写** `__TEST_END` 之后的收尾：写被接受且动作生效 ⇒ 进程在 `+verbose`
    的 `WumingCore: power action=<n>` 之后结束（rc=0，无 SYS_EXIT）。写未被接受
    （`CFXREG`）或动作未生效时，执行流落到 `abort`（`__EXIT 126`）。
    """
    entry = next((e for e in POWER_ACTIONS if e[0] == name), None)
    if entry is None:
        raise SystemExit("gen_power_rtl: 未知动作 %r（允许 %s）"
                         % (name, [e[0] for e in POWER_ACTIONS]))
    _, value, _ = entry
    lines = _probe_head("写 bit%s ⇒ %s：结束仿真（复位 = 结束 + harness 重启）。"
                        % (("0" if value & 1 else
                            "1" if value & 2 else "2"), name))
    lines += [
        # 不写签名槽：仿真在 power 事件处结束，`__TEST_SECTIONS` 的 dump 不会执行；
        # 「body 已执行 + 写被接受」由 `+verbose` 的 cfx2 行现场断言。
        "\tset.rd\trd6, %#x" % value,
        "\tcfx2rc\tcfx_power, cg8, rc1, rd6\t@@ %s" % name,
        "\tjump\t[rb0, abort]\t@@ 未结束仿真 ⇒ fail-closed（126）",
        "abort:",
        "\t__EXIT\t126",
        "\t__TEST_END",
        "\t__TEST_SECTIONS",
        "",
    ]
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# 板级载荷：同一张探针表 → hmon `+0x2000` 的 ELF
#
# 板级没有仿真器的 semihosting 宿主：结果提交走 `sdd/spec/Kaiwu` 的
# `EXIT_BLOCK`（hmon `+0x30`：+0 reason `0x20026`、+8 code），签名区仍是
# hmon `+0x1000`；槽体与 RTL 探针**逐字节相同**（同一 `slot_asm`），只有收尾
# 不同。故障槽沿用固件 hmon 的保存-跳转（数据页 `+0x00` cause、`+0x18`
# 返回点），与 QEMU/gem5/RTL 同一机制，不需要自带异常向量。
#
# `semihost=True` 只用于**上板前**在 chipyard 仿真里预演同一份槽体：
# 收尾改成 `SIG_DUMP` + `SYS_EXIT(0)`，让仿真器退出并吐出签名流；板级构建
# 不带这个开关，收尾直接写 `EXIT_BLOCK` 后自锁。
# ---------------------------------------------------------------------------
BOARD_EXIT_REASON = 0x20026
BOARD_ABORT_CODE = 126
# 停核用例先写「已执行到停核写」标记，供宿主在超时后独立读回（reviewer F2：
# 没有 EXIT_BLOCK 也可能只是载荷没跑；标记 + 无提交才证明核执行到停核写后停住）。
BOARD_HALT_MARK = 0x48414C544D41524B   # "HALTMARK"
BOARD_HALT_OFF = 0x0BF8                # hmon SRAM 代码窗口尾部（数据页 0xC00 之前）


def _board_head(case_note: str) -> list:
    return [
        "@@ 自动生成（tdd/arch/power/gen_power_rtl.py --board；"
        "——禁止手改。",
        "@@ %s" % case_note,
        "",
        "\t.include \"tdd/inst/macros/inst_test.inc\"",
        "",
    ] + _rtl_vast_layout()


def _board_footer(semihost: bool, nslots: int) -> list:
    """success/abort 收尾：板级写 EXIT_BLOCK 后自锁；预演走 SIG_DUMP + SYS_EXIT。"""
    if semihost:
        return [
            "\t@@ 预演收尾（仅 --board-semihost）：宿主 semihosting。",
            "\tSIG_DUMP\tTEST_BUF, %d" % nslots,
            "\t__EXIT\t0",
            "abort:",
            "\t__EXIT\t%d" % BOARD_ABORT_CODE,
            "",
        ]
    return [
        "\t@@ 成功提交：EXIT_BLOCK reason = 0x%x、code = 0，然后自锁。" %
        BOARD_EXIT_REASON,
        "board_pass:",
        "\tset.rb rb16, HMON_BASE + 0x0030",
        "\tset.rd rd5, 0x%016x" % BOARD_EXIT_REASON,
        "\tst.o rd5, [rb16, 0]",
        "\tst.o rd0, [rb16, 8]",
        "\tjump [rb0, board_halt]",
        "abort:",
        "\t@@ 失败（意外异常/写被拒/动作未生效）：code = %d，然后自锁。" %
        BOARD_ABORT_CODE,
        "\tset.rb rb16, HMON_BASE + 0x0030",
        "\tset.rd rd5, 0x%016x" % BOARD_EXIT_REASON,
        "\tst.o rd5, [rb16, 0]",
        "\tset.rd rd5, %d" % BOARD_ABORT_CODE,
        "\tst.o rd5, [rb16, 8]",
        "board_halt:",
        "\tjump [rb0, board_halt]",
        "",
    ]


def render_board(case_id: str, semihost: bool = False) -> str:
    """板级签名用例（arch-power-001/002）的 `.S`（与 RTL 探针同槽表）。"""
    carrier = load_carrier()
    table = carrier.slot_table(case_id)
    values = carrier.expected_values(case_id)
    lines = _board_head(
        "case %s：%d 个槽，期望 %s" % (
            case_id, len(values),
            ", ".join("%s=%#x" % (label, value)
                      for label, value in zip(carrier.slot_labels(case_id),
                                              values)))) + [
        "\t__TEST_BEGIN",
        "\tSIG_BEGIN\tTEST_BUF, %d" % len(table),
        "\tset.rb rb20, HMON_DATA_BASE\t@@ 固件 hmon 数据页",
        "\tset.rb rb21, abort",
        "\tst.o rb21, [rb20, HMON_FRAME_RETURN]\t@@ 意外异常 ⇒ abort",
        "",
    ]
    for idx, (_, label, spec) in enumerate(table):
        lines.append("\t@@ 槽 %d：%s（期望 %#x）"
                     % (idx, label, values[idx]))
        lines.extend(carrier.slot_asm(spec, idx))
        lines.append("")
    lines += _board_footer(semihost, len(table))
    return "\n".join(lines)


def render_board_action(name: str, semihost: bool = False) -> str:
    """板级 action 用例：写 bit0/1/2 ⇒ 核停（无 EXIT_BLOCK 即 PASS）。

    写被拒或动作未生效 ⇒ `abort` 提交 code 126（板上可观测的 FAIL）。
    """
    entry = next((e for e in POWER_ACTIONS if e[0] == name), None)
    if entry is None:
        raise SystemExit("gen_power_rtl: 未知动作 %r（允许 %s）"
                         % (name, [e[0] for e in POWER_ACTIONS]))
    _, value, _ = entry
    lines = _board_head(
        "board action %s：写 bit%s ⇒ 核停（不产生 EXIT_BLOCK）。"
        % (name, "0" if value & 1 else "1" if value & 2 else "2")) + [
        "\t.text",
        "\t.globl _start",
        "_start:",
        "\tset.rb rb20, HMON_DATA_BASE",
        "\tset.rb rb21, abort",
        "\tst.o rb21, [rb20, HMON_FRAME_RETURN]",
        "\tset.rb rb16, HMON_BASE + %#x\t@@ 停核写之前落标记（宿主超时后回读）"
        % BOARD_HALT_OFF,
        "\tset.rd rd5, 0x%016x" % BOARD_HALT_MARK,
        "\tst.o rd5, [rb16, 0]",
        "\tset.rd rd6, %#x" % value,
        "\tcfx2rc cfx_power, cg8, rc1, rd6\t@@ %s" % name,
        "\tjump [rb0, abort]\t@@ 未停核 ⇒ fail-closed",
    ]
    # 动作成功时核已停，abort 不会执行；预演需要宿主退出，故 semihost 分支把
    # 「未停核」也表达成 SYS_EXIT（仿真里动作生效时 harness 直接结束）。
    lines += _board_footer(semihost, 0)
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--only", default=None,
                    help="arch-power-001/002 或 write0 / poweroff / hard-reset "
                         "/ soft-reset")
    ap.add_argument("--diagnose", action="store_true",
                    help="渲染未纳入判据的差分探针（写 0/cg7 rc0/cg7 rc63）")
    ap.add_argument("--board", action="store_true",
                    help="渲染板级载荷（hmon +0x2000；EXIT_BLOCK 收尾）")
    ap.add_argument("--board-semihost", action="store_true",
                    help="板级槽体 + 仿真收尾（上板前在 chipyard 预演）")
    ap.add_argument("--out", default=None, help="输出 .S（缺省 stdout）")
    args = ap.parse_args(argv)
    carrier = load_carrier()
    if args.diagnose:
        text = render_diagnose()
        if args.out:
            Path(args.out).write_text(text, encoding="utf-8")
        else:
            sys.stdout.write(text)
        return 0
    if not args.only:
        print("gen_power_rtl: --only 或 --diagnose 必填", file=sys.stderr)
        return 2
    if args.board or args.board_semihost:
        semihost = args.board_semihost
        if args.only == "write0":
            print("gen_power_rtl: 板级不单独渲染 write0（arch-power-001 内含）",
                  file=sys.stderr)
            return 2
        if args.only in [e[0] for e in POWER_ACTIONS]:
            text = render_board_action(args.only, semihost)
        elif args.only in carrier.CASES:
            text = render_board(args.only, semihost)
        else:
            print("gen_power_rtl: 未知板级 case %r（允许 %s + %s）"
                  % (args.only, list(carrier.CASES),
                     "/".join(e[0] for e in POWER_ACTIONS)), file=sys.stderr)
            return 2
    elif args.only == "write0":
        text = render_write0()
    elif args.only in [e[0] for e in POWER_ACTIONS]:
        text = render_power_action(args.only)
    elif args.only in carrier.CASES:
        text = render(args.only)
    else:
        print("gen_power_rtl: 未知 case %r（允许 %s + write0/%s）"
              % (args.only, list(carrier.CASES),
                 "/".join(e[0] for e in POWER_ACTIONS)), file=sys.stderr)
        return 2
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())

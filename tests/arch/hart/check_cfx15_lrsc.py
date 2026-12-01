#!/usr/bin/env python3
"""`check_cfx15_lrsc.py` — `tests/arch/hart/cfx15_lrsc.S` 的独立判据
（`m20-testcases-026`，S3：`lr` 后异步中断进入 ⇒ `sc` 必败不写内存）。

期望值**现场**从真源派生，不从平台输出反推：

  * **中断进入是保留标记的清除事件**：`spec/SimRISC-12 §1`「保留机制」列出的
    清除事件包含「异常或中断进入」，且「如果 hart 在 lr 和 sc 之间执行了异常
    处理程序，sc 必定失败」。本文件断言两者在 spec 中原文存在，并从
    「则不执行写入操作，并把 rdHB 寄存器设置成 N」现场取得失败结果 N。
  * **lr 加载**：同节「lr 指令是从内存地址 rbHD 中加载内容到 rdHC 寄存器」。
  * **异步进入/返回精确点**：`spec/DADAO-12 §5.4（四）（七）`——异步在指令边界
    识别、被中断指令**已提交**、`async_cause_ip` = **提交后的 `rb0`**、返回点
    相同且**不重放**；`excp_async_num` 每次进入 +1、`escape_num` 每次 escape +1。
  * 源身份/mask/pending/ack、`cg15` 槽位、模式编码等复用
    `check_cfx15_xcut.facts()`（其内部又复用 `check_cfx15.facts()`）。

签名流 = 每个观测点 8 字节大端；槽序见 `expected()`（与探针 `REC` 一一对应）。
长度不符、任一槽不等 ⇒ 非零退出。

用法：
  check_cfx15_lrsc.py --stream FILE --elf FILE --mode {0} --nm llvm-nm --root ROOT
  check_cfx15_lrsc.py --expected --mode 0 ...
  check_cfx15_lrsc.py --self-test --mode 0 ...
"""

import argparse
import pathlib
import re
import sys

import check_cfx15 as core
import check_cfx15_xcut as xcut

ALL1 = 0xFFFFFFFFFFFFFFFF

# 探针输入（不是判据值）：目标单元初值（= lr 读回值）与 sc 源**不同** ——
# 这样「sc 失败不写」才有判别力：若 sc 错误地成功，内存会变成 SRC_DATA。
INIT_DATA = 0x0123456789ABCDEF
SRC_DATA = 0xDEADBEEFCAFEF00D

# 真源解析/编码/符号表/槽比对复用既有实现（同一份真源解析）。
elf_symbols = core.elf_symbols
encode = core.encode
parse_opcode = core.parse_opcode
unpack = core.unpack
check = core.check
read = core.read

SIM = "spec/SimRISC-12-其它指令.md"


class OracleError(core.OracleError):
    """本 case 的期望派生错误（并入 check_cfx15 的异常族）。"""


def facts(root):
    """`check_cfx15_xcut.facts()` + `spec/SimRISC-12 §1` / `DADAO-12 §5.4` 条款。"""
    f = xcut.facts(root)
    sim = read(root, SIM)

    # §1「保留机制」：清除事件包含「异常或中断进入」。
    if not re.search(r"以下事件清除 hart 上的保留标记.*?异常或中断进入", sim,
                     re.S):
        raise OracleError("SimRISC-12 §1: 'interrupt entry clears reservation' "
                          "missing")
    # §1：lr 与 sc 之间执行过异常处理程序 ⇒ sc 必定失败。
    if not re.search(r"如果 hart 在 lr 和 sc 之间执行了异常处理程序，sc 必定失败",
                     sim):
        raise OracleError("SimRISC-12 §1: 'sc必败 after handler' missing")
    # §1：sc 失败不写内存，并把 rdHB 设置为 N（现场取 N，不写死）。
    m = re.search(r"则不执行写入操作，并把 rdHB 寄存器设置成 (\d+)", sim)
    if not m:
        raise OracleError("SimRISC-12 §1: 'sc failure does not write' missing")
    sc_fail = int(m.group(1))
    # §1：lr 从内存加载到 rdHC（用于断言 lr 已提交/读回初值）。
    if not re.search(r"lr 指令是从内存地址 rbHD 中加载内容到 rdHC 寄存器", sim):
        raise OracleError("SimRISC-12 §1: 'lr loads from memory' missing")

    spec = read(root, core.SPEC)
    # §5.4（三）：excp_async_num 每次进入 +1（与源个数无关）。
    if not re.search(r"`excp_async_num`\s*\*\*每次进入 \+1\*\*|"
                     r"`excp_async_num` 每次进入 \+1", spec):
        raise OracleError("DADAO-12 §5.4(三): excp_async_num +1/entry missing")
    # §5.4（七）：escape_num 每次 escape +1。
    if not re.search(r"`escape_num`（`cg7 rc5`）每次 `escape` 执行 \+1", spec):
        raise OracleError("DADAO-12 §5.4(七): escape_num +1/escape missing")
    # §5.4（一）：TIMER 当前只有 bit0（cmp 到期）。
    if not re.search(r"`TIMER` 当前只有 bit0（cmp 到期）", spec):
        raise OracleError("DADAO-12 §5.4(一): TIMER single sub-event missing")

    if INIT_DATA == SRC_DATA:
        raise OracleError("probe inputs: sc source must differ from the initial "
                          "data unit, otherwise 'failure does not write' is "
                          "not observable")
    f["sc_fail"] = sc_fail
    f["timer_subevent"] = 1          # bit0（由上面 §5.4（一）原文确认）
    f["init"] = INIT_DATA
    f["src"] = SRC_DATA
    return f


def expected(root, mode, syms):
    f = facts(root)
    M = f["modes"]
    C = f["cfx"]
    timer_bit = 1 << f["timer"]
    sc_fail = f["sc_fail"]
    init = f["init"]

    if mode != M["user"]:
        raise OracleError("cfx15_lrsc: only the user instance is defined "
                          "(modes [umon]); got %d" % mode)

    def sym(name):
        if name not in syms:
            raise OracleError("ELF symbol %s not found" % name)
        return syms[name]

    # 当前运行模式掩码 = 全 1 只清 TIMER 源位（源身份 = 源 cfxha；§5.4（一））
    mask_allow = ALL1 & ~(1 << f["timer"])
    umon = C["umon"]

    return [
        # ---- user 预置：pending 已置位但被掩码挡住（未进入）----
        ("initial umon cg15 rc2 = all ones (TIMER blocked)", ALL1),
        ("timer pending latched while masked = sub-event bit0",
         f["timer_subevent"]),
        ("cg15 rc5 aggregate = TIMER source bit", timer_bit),
        ("excp_async_num = 0 (masked, no entry)", 0),
        # ---- lr 置保留标记（读回初值）----
        ("lr.o loaded the data unit", init),
        ("excp_async_num = 0 after lr (reservation alive)", 0),
        # ---- 异步进入（user → cfx_hart/supv）：入口记录 ----
        ("entry prev_run_mode = user", M["user"]),
        ("entry prev_cfx_code = cfx_umon", umon),
        ("entry prev_intr_mask = current-mode mask (cg15 rc2)", mask_allow),
        ("entry cause_ip = post-commit rb0 = sc address (cg15 rc3)",
         sym("entry_point")),
        ("entry src_frame = TIMER source bit", timer_bit),
        ("entry src_pending (not cleared by entry)", timer_bit),
        ("entry cg16 rc17 before ack = sub-event bit0", f["timer_subevent"]),
        ("entry excp_async_num = 1", 1),
        # ---- 出口意图由硬件捕获（handler 不写 rc0–rc3）----
        ("escape intent run_mode = user", M["user"]),
        ("escape intent cfx_code = cfx_umon", umon),
        ("escape intent mask = captured monitor mask (cg5 rc2)", mask_allow),
        ("escape intent ip = interrupted sc boundary (cg5 rc3)",
         sym("entry_point")),
        # ---- ack 才清 ----
        ("ack: cg15 rc5 = 0", 0),
        ("ack: cg16 rc17 = 0", 0),
        # ---- 返回现场：sc 必败且不写 ----
        ("sc fails after async entry: rdHB = spec fail value", sc_fail),
        ("sc failure does not write: data unit unchanged (not SRC)", init),
        ("excp_async_num = 1 after return", 1),
        ("escape_num = 1 after the async escape", 1),
        ("umon cg15 rc2 restored whole-word = allow mask", mask_allow),
    ]


def self_test(root, mode, syms):
    return core.self_test_slots(expected(root, mode, syms))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--mode", type=lambda x: int(x, 0), required=True)
    ap.add_argument("--elf")
    ap.add_argument("--nm")
    ap.add_argument("--stream")
    ap.add_argument("--expected", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    try:
        if args.elf and args.nm:
            syms = core.elf_symbols(args.nm, args.elf)
        else:
            syms = {n: 0x1000 + 8 * i for i, n in enumerate(
                ("entry_point", "async_entry", "smon_fault"))}
        exp = expected(args.root, args.mode, syms)
        if args.expected:
            for i, (name, v) in enumerate(exp):
                print("%02d %-56s %r" % (i, name, v))
            return 0
        if args.self_test:
            return self_test(args.root, args.mode, syms)
        if not args.stream:
            raise OracleError("--stream is required unless --expected/"
                              "--self-test")
        recs = core.unpack(pathlib.Path(args.stream).read_bytes())
        fails = core.check(recs, exp)
        for fmsg in fails:
            print("  [FAIL] %s" % fmsg)
        print("summary: %d slot(s), %d failure(s)" % (len(exp), len(fails)))
        return 0 if not fails else 1
    except core.OracleError as exc:
        print("check_cfx15_lrsc: %s" % exc, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())

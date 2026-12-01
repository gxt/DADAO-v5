#!/usr/bin/env python3
"""`check_cfx15_xcut.py` — `tests/arch/hart/cfx15_xcut.S` 的独立判据
（`m20-testcases-025`，S2 异步跨切面）。

期望值**现场**从真源派生，不从平台输出反推；真源解析复用 `check_cfx15.facts()`
（`spec/DADAO-12` §1/§3.6/§4.7/§5.1/§5.4、`contract-see §3/§6.1`、
`contracts/opcodes.yaml`），本文件只补本 case 依赖的跨切面条目与槽序：

  * **进入-ack-返回跨模式**（§5.4（五）（七））：事件在 user 产生，异步进入
    `cfx_hart` 的 supv 单向量；`cg15 rc0`–`rc5` 记录被中断现场，`cg5 rc0`–`rc3`
    是**硬件捕获**的出口意图；handler 只 ack，不写 `rc0`–`rc3`，`escape cfx_hart`
    返回 user 被中断现场（目标模式不升权）。
  * **精确点 / 不重放**（§5.4（四）（七））：异步在指令边界识别、被中断指令已提交；
    `cg15 rc3` = 提交后的 `rb0`（跳转即目标），返回点相同；目标首条指令只执行
    一次（重放 ⇒ 计数 2）。
  * **双掩码**（§5.4（一）（三））：源 `cg16 rc16` mask（1 = 屏蔽）与当前运行模式
    monitor（umon）`cg15 rc2` 位 15（0 = 允许）**分别**能单独阻断进入。
  * **pending 归源、ack 才清**（§5.4（二））：进入不清 `cg16 rc17` / `cg15 rc5`；
    只有源 `cg16 rc18` 的 W1C 才清。

签名流 = 每个观测点 8 字节大端；槽序见 `expected()`（与探针 `REC` 一一对应）。
长度不符、任一槽不等 ⇒ 非零退出。

用法：
  check_cfx15_xcut.py --stream FILE --elf FILE --mode {0} --nm llvm-nm --root ROOT
  check_cfx15_xcut.py --expected --mode 0 ...
  check_cfx15_xcut.py --self-test --mode 0 ...
"""

import argparse
import pathlib
import re
import sys

import check_cfx15 as base

ALL1 = 0xFFFFFFFFFFFFFFFF

# 探针输入（不是判据值）：`cg16 rc16` 源掩码的两位取值；monitor 掩码的
# 期望由源身份（facts 的 timer cfxha）现场派生（`mask_allow()`）。
MASK_ALL = 0xFFFFFFFFFFFFFFFF
SRC_ALLOW = 0

# 探针输入：jump 精确点搜索的接受条件（目标首条指令只执行一次）。
JUMP_ARRIVALS = 1


# 真源解析/编码/符号表/槽比对复用 `check_cfx15`（同一份实现）。
elf_symbols = base.elf_symbols
encode = base.encode
parse_opcode = base.parse_opcode
unpack = base.unpack
check = base.check


class OracleError(base.OracleError):
    """本 case 的期望派生错误（并入 check_cfx15 的异常族）。"""


def facts(root):
    """`check_cfx15.facts()` + 本 case 依赖的 §5.4 条款存在性检查。"""
    f = base.facts(root)
    spec = base.read(root, base.SPEC)

    # §5.4（二）：源 pending 事件置位、异步进入不清、只有源 cg16 rc18 W1C 才清。
    if not re.search(r"异步进入\s*\*\*不清\*\*|异步进入不清", spec):
        raise OracleError("spec §5.4(二): 'entry does not clear pending' missing")
    if not re.search(r"只有该源 `cg16 rc18` 的 W1C 才清|只有源 `cg16 rc18` 的 W1C 才清",
                     spec):
        raise OracleError("spec §5.4(二): ack-only clearing sentence missing")
    # §5.4（一）：源侧 rc16 mask 位 = 子事件，1 = 屏蔽、0 = 允许。
    if not re.search(r"`rc16` 位 = 该源子事件（`1=屏蔽`、`0=允许`", spec):
        raise OracleError("spec §5.4(一): source mask polarity missing")
    # §5.4（一）：运行模式掩码按**当前运行模式**取该模式 monitor 的 cg15 rc2。
    if not re.search(r"按\*\*当前运行模式\*\*取该模式 monitor 的掩码|"
                     r"按\*\*当前运行模式\*\*取对应 monitor 的该寄存器求值", spec):
        raise OracleError("spec §5.4(一): current-mode monitor mask rule missing")
    # §5.4（四）：指令边界、被中断指令已提交、返回点 = 提交后的 rb0。
    if not re.search(r"被中断指令\*\*已提交\*\*", spec):
        raise OracleError("spec §5.4(四): 'interrupted instruction committed' missing")
    if not re.search(r"`async_cause_ip` = \*\*提交后的 `rb0`\*\*", spec):
        raise OracleError("spec §5.4(四): cause_ip = post-commit rb0 missing")
    # §5.4（七）：返回点不重放、出口意图由硬件在进入时抄入。
    if not re.search(r"`rc3` = 已提交指令之后的 `rb0`，\*\*不重放\*\*", spec):
        raise OracleError("spec §5.4(七): 'return point, no replay' missing")
    if not re.search(r"cfx_hart_excp_escape_ip\s*<=\s*rb0", spec):
        raise OracleError("spec §5.4(五): hardware escape intent copy missing")
    return f


def expected(root, mode, syms):
    f = facts(root)
    M = f["modes"]
    C = f["cfx"]
    ha = f["hart"]
    timer_bit = 1 << f["timer"]

    if mode != M["user"]:
        raise OracleError("cfx15_xcut: only the user instance is defined "
                          "(modes [umon]); got %d" % mode)

    def sym(name):
        if name not in syms:
            raise OracleError("ELF symbol %s not found" % name)
        return syms[name]

    # monitor 掩码 = 全 1 只清源位（源身份 = 源 cfxha；§5.4（一））
    mask_allow = ALL1 & ~(1 << f["timer"])
    umon = C["umon"]

    return [
        # ---- 初始 ----
        ("umon cg15 rc2 = allow TIMER only", mask_allow),
        ("cfx_hart cg16 rc16 source mask = allow", SRC_ALLOW),
        # ---- A) 源 mask 阻断（monitor 放行）----
        ("source-masked: cg16 rc17 pending = TIMER subevent", 1),
        ("source-masked: cg15 rc5 = TIMER bit", timer_bit),
        ("source-masked: cg15 rc4 capture buffer untouched", 0),
        ("source-masked: excp_async_num = 0", 0),
        # ---- B) monitor mask 阻断（源放行）----
        ("monitor-masked: cg16 rc17 pending kept", 1),
        ("monitor-masked: cg15 rc5 kept", timer_bit),
        ("monitor-masked: cg15 rc4 kept 0", 0),
        ("monitor-masked: excp_async_num kept 0", 0),
        # ---- C) 进入（user → cfx_hart/supv）----
        ("entry prev_run_mode = user", M["user"]),
        ("entry prev_cfx_code = cfx_umon", umon),
        ("entry prev_intr_mask = current-mode mask (cg15 rc2)", mask_allow),
        ("entry cause_ip = delivery boundary (cg15 rc3)", sym("wait_begin")),
        ("entry src_frame = TIMER bit", timer_bit),
        ("entry src_pending after entry (not cleared)", timer_bit),
        ("entry cg16 rc17 after entry (not cleared)", 1),
        ("entry excp_async_num = 1", 1),
        # ---- 出口意图由硬件捕获（handler 不写 rc0–rc3）----
        ("escape intent run_mode = user", M["user"]),
        ("escape intent cfx_code = cfx_umon", umon),
        ("escape intent mask = captured monitor mask (cg5 rc2)", mask_allow),
        ("escape intent ip = interrupted rb0 (cg5 rc3)", sym("wait_begin")),
        # ---- ack 才清 ----
        ("ack: cg15 rc5 = 0", 0),
        ("ack: cg16 rc17 = 0", 0),
        # ---- 返回现场 ----
        ("after escape: umon mask restored whole-word", mask_allow),
        ("after escape: excp_async_num = 1", 1),
        # ---- 精确点/不重放 ----
        ("jump hit: cause_ip = jump target", sym("jump_target")),
        ("jump hit: prev_run_mode = user", M["user"]),
        ("jump hit: src_frame = TIMER bit", timer_bit),
        ("jump hit: src_pending before ack", timer_bit),
        ("jump target executed exactly once (no replay)", JUMP_ARRIVALS),
        ("jump return: umon mask restored whole-word", mask_allow),
    ]


def self_test(root, mode, syms):
    return base.self_test_slots(expected(root, mode, syms))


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
            syms = base.elf_symbols(args.nm, args.elf)
        else:
            syms = {n: 0x1000 + 8 * i for i, n in enumerate(
                ("wait_begin", "jump_target", "async_entry"))}
        exp = expected(args.root, args.mode, syms)
        if args.expected:
            for i, (name, v) in enumerate(exp):
                print("%02d %-52s %r" % (i, name, v))
            return 0
        if args.self_test:
            return self_test(args.root, args.mode, syms)
        if not args.stream:
            raise OracleError("--stream is required unless --expected/"
                              "--self-test")
        recs = base.unpack(pathlib.Path(args.stream).read_bytes())
        fails = base.check(recs, exp)
        for fmsg in fails:
            print("  [FAIL] %s" % fmsg)
        print("summary: %d slot(s), %d failure(s)" % (len(exp), len(fails)))
        return 0 if not fails else 1
    except OracleError as exc:
        print("check_cfx15_xcut: %s" % exc, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())

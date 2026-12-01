#!/usr/bin/env python3
"""`pmem_xcut_oracle.py` — `tests/arch/pmem/pmem_xcut.S` 的独立判据
（`m20-testcases-025`，S2 异步跨切面）。

期望值**现场**从真源派生，不从平台输出反推；真源解析复用 `pmem_oracle`
（其 `facts()` 再复用 `check_pmem` 的 spec/contract 解析），本文件只补本 case
依赖的跨切面条目与槽序：

  * **同界多源**（§5.4（三）（五））：同一指令边界上 `TIMER`(15) 与
    `PMEM_DMA`(32) 合并进入**同一次捕获**，`src_frame` = 位并集，
    `excp_async_num` 每次进入 +1（与源个数无关）。
  * **双掩码**（§5.4（一）（三））：源 `cg16 rc16` mask（1 = 屏蔽）与当前运行
    模式 monitor（umon）`cg15 rc2` 的 bit15/bit32（0 = 允许）分别参与求值。
  * **pending 跨模式、ack 才清**（§5.4（二）（七））：事件在 hypv 置位，模式
    切换不迁移/不清；异步进入不清 pending，只有源 `cg16 rc18` W1C 才清。
  * **进入-ack-返回跨模式**（§5.4（四）（七））：handler 在 cfx_hart/supv ack
    后用**硬件捕获**的出口意图返回 user；返回点 = 提交后的 `rb0`（不重放）。

签名流 = 每个观测点 8 字节大端；槽序见 `expected()`（与探针 `REC` 一一对应）。
长度不符、任一槽不等 ⇒ 非零退出。

用法：
  pmem_xcut_oracle.py --stream FILE --elf FILE --mode 0 --nm llvm-nm --root ROOT
  pmem_xcut_oracle.py --expected --mode 0 ...
  pmem_xcut_oracle.py --self-test --mode 0 ...
"""

import argparse
import pathlib
import re
import sys

import pmem_oracle as base

ALL1 = 0xFFFFFFFFFFFFFFFF

# 探针输入（不是判据值）：`cg16 rc16` 源掩码的两位取值；monitor 掩码的
# 期望由两个源身份（facts 的 timer/mask 位）现场派生（`mask_allow`）。
MASK_ALL = ALL1

elf_symbols = base.elf_symbols
encode = base.encode
parse_opcode = base.parse_opcode
unpack = base.unpack
check = base.check


class OracleError(base.OracleError):
    """本 case 的期望派生错误（并入 pmem_oracle/check_pmem 的异常族）。"""


def facts(root):
    """`pmem_oracle.facts()` + 本 case 依赖的 §5.4 条款存在性检查。"""
    f = base.facts(root)
    spec = f["spec"]

    if not re.search(r"异步进入\s*\*\*不清\*\*|异步进入不清", spec):
        raise OracleError("spec §5.4(二): 'entry does not clear pending' missing")
    if not re.search(r"只有该源 `cg16 rc18` 的 W1C 才清|只有源 `cg16 rc18` 的 W1C 才清",
                     spec):
        raise OracleError("spec §5.4(二): ack-only clearing sentence missing")
    if not re.search(r"`rc16` 位 = 该源子事件（`1=屏蔽`、`0=允许`", spec):
        raise OracleError("spec §5.4(一): source mask polarity missing")
    if not re.search(r"按\*\*当前运行模式\*\*取该模式 monitor 的掩码|"
                     r"按\*\*当前运行模式\*\*取对应 monitor 的该寄存器求值", spec):
        raise OracleError("spec §5.4(一): current-mode monitor mask rule missing")
    # §5.4（三）：同一界所有放行源一次性合并进入同一次捕获、位图并集。
    if not re.search(r"所有满足条件的源\*\*一次性\*\*合并进入\*\*同一次捕获\*\*", spec):
        raise OracleError("spec §5.4(三): merged single capture missing")
    if "位图并集" not in spec:
        raise OracleError("spec §5.4(三): bitmap union wording missing")
    # §5.4（四）（七）：精确点/不重放。
    if not re.search(r"被中断指令\*\*已提交\*\*", spec):
        raise OracleError("spec §5.4(四): 'interrupted instruction committed' missing")
    if not re.search(r"`async_cause_ip` = \*\*提交后的 `rb0`\*\*", spec):
        raise OracleError("spec §5.4(四): cause_ip = post-commit rb0 missing")
    if not re.search(r"`rc3` = 已提交指令之后的 `rb0`，\*\*不重放\*\*", spec):
        raise OracleError("spec §5.4(七): 'return point, no replay' missing")
    if not re.search(r"cfx_hart_excp_escape_ip\s*<=\s*rb0", spec):
        raise OracleError("spec §5.4(五): hardware escape intent copy missing")
    return f


def expected(root, mode, syms):
    f = facts(root)
    M = f["modes"]
    C = f["cfx"]
    timer_bit = 1 << f["timer_bit"]
    pmem_bit = 1 << f["mask_bit"]
    union = timer_bit | pmem_bit
    umon = C["umon"]

    if mode != M["user"]:
        raise OracleError("pmem_xcut: only the user instance is defined "
                          "(modes [umon]); got %d" % mode)

    def sym(name):
        if name not in syms:
            raise OracleError("ELF symbol %s not found" % name)
        return syms[name]

    # monitor 掩码 = 全 1 只清两个源位（源身份 = 源 cfxha；§5.4（一））
    mask_allow = ALL1 & ~union

    return [
        # ---- hypv：两源都置 pending，但 hmon 全屏蔽 + rc14 上限 ⇒ 不进入 ----
        ("hypv pending = TIMER | PMEM", union),
        ("hypv capture buffer untouched", 0),
        ("hypv excp_async_num = 0", 0),
        # ---- 切到 user：pending 不迁移、不清 ----
        ("user monitor mask = all masked (setup)", MASK_ALL),
        ("user pending = TIMER | PMEM (not migrated)", union),
        ("user capture buffer untouched", 0),
        ("user excp_async_num = 0", 0),
        # ---- 双掩码阻断：两源 rc16 mask = 1，monitor 放行 ----
        ("source-masked: TIMER cg16 rc17 = 1", 1),
        ("source-masked: DMA cg16 rc17 = 1", 1),
        ("source-masked: cg15 rc5 = union", union),
        ("source-masked: cg15 rc4 untouched", 0),
        ("source-masked: excp_async_num = 0", 0),
        # ---- 同界多源一次进入（user → cfx_hart/supv）----
        ("entry prev_run_mode = user", M["user"]),
        ("entry prev_cfx_code = cfx_umon", umon),
        ("entry prev_intr_mask = current-mode mask (cg15 rc2)", mask_allow),
        ("entry cause_ip = delivery boundary (cg15 rc3)", sym("multi_wait")),
        ("entry src_frame = TIMER | PMEM union", union),
        ("entry src_pending = union (not cleared)", union),
        ("entry TIMER cg16 rc17 still set", 1),
        ("entry DMA cg16 rc17 still set", 1),
        ("entry excp_async_num = 1 (per entry, not per source)", 1),
        # ---- ack 才清 ----
        ("ack: cg15 rc5 = 0", 0),
        ("ack: TIMER cg16 rc17 = 0", 0),
        ("ack: DMA cg16 rc17 = 0", 0),
        # ---- 返回 user 被中断现场 ----
        ("after escape: umon mask restored whole-word", mask_allow),
        ("after escape: excp_async_num = 1", 1),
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
                ("multi_wait", "async_entry"))}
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
        print("pmem_xcut_oracle: %s" % exc, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())

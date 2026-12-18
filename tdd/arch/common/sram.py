#!/usr/bin/env python3
"""`tdd/arch/common/sram.py` — Vast 64 KiB mode SRAM 测试布局。

几何唯一来源：`sdd/spec/Kaiwu-测试机运行环境.md`（冻结）：
umon `0x03ff_0000_0000` / smon `0x0bff_0000_0000` / hmon `0x0fff_0000_0000`，
各 64 KiB；测试入口 = `base + 0x2000`。内部偏移（同节表）：

    0x0000 VERSION / 0x0100 MAILBOX / 0x0030 EXIT_BLOCK
    0x0800 DUMP（2 KiB）
    0x1000 SIGNATURE（2 KiB）
    0x1800 Vast FPGA semihost 内部邮箱（40 B，仅 hmon SRAM）
    0x1900 权限准备原值保存区（0x300 B）
    0x2000 ENTRY / 代码窗口（40 KiB）
    0xC000 STACK（16 KiB；`SP = base + 0x10000`）

邮箱口径见 `sdd/spec/Kaiwu-测试机运行环境.md`「核内地址空间划分」的
`Kaiwu-Vast` 64 KiB mode SRAM 布局表。权限保存区是测试侧布局，不属 spec 表；
`hmon`/`smon` 取 `base + 0x1900`（避开邮箱与 SIGNATURE/ENTRY/STACK，且止于
Tiny hmon SRAM 8 KiB 的 `+0x2000` 之前），`umon` 取 `U_SIG_BUF + 0x900`。
保存区实际占用（`env/cfx_perm.inc`）：打开项 9×40 B @+0x000、向量槽 8 B
@+0x170、收窄项 8×32 B @+0x200。

系统态（S/H）栈 16 KiB 就在本 SRAM 内、无 guard、不设 MemRAS。用户态（U）
测试体运行在 PA RAM（经页表映射）：栈 16 MiB，紧贴 stack 之上 64 KiB 为 MemRAS
（`U_STACK_TOP` 起），本模块给出 carrier 侧的固定落点。
"""
from __future__ import annotations

SIZE = 0x1_0000
ENTRY_OFF = 0x2000
SIGNATURE_OFF = 0x1000
SIGNATURE_SIZE = 0x800
DUMP_OFF = 0x0800
DUMP_SIZE = 0x800
EXIT_BLOCK_OFF = 0x30
STACK_OFF = 0xC000
STACK_SIZE = 0x4000
STACK_TOP_OFF = 0x1_0000

# 仅 hmon SRAM 的 Vast FPGA semihost 内部邮箱（5 × 64 位字）。
HMON_SEMIHOST_MAILBOX_OFF = 0x1800
HMON_SEMIHOST_MAILBOX_SIZE = 0x28

# 权限准备原值保存区：相对 `ENV_SIG_BUF` 的偏移（H/S 的 ENV_SIG_BUF = base+0x1000
# ⇒ base+0x1900；U 的 U_SIG_BUF+0x900），总容量上界 0x300 B。
PERM_SAVE_REL = 0x900
PERM_SAVE_OFF = SIGNATURE_OFF + PERM_SAVE_REL
PERM_SAVE_SIZE = 0x300
PERM_SAVE_OPEN_SIZE = 9 * 40
PERM_SAVE_VEC_SLOT_OFF = 0x170
PERM_SAVE_VEC_SLOT_SIZE = 8
PERM_SAVE_NARROW_OFF = 0x200
PERM_SAVE_NARROW_SIZE = 8 * 32

BASE = {
    "umon": 0x03FF_0000_0000,
    "smon": 0x0BFF_0000_0000,
    "hmon": 0x0FFF_0000_0000,
}

# 用户态（U）测试体/栈：PA RAM 前 512 MiB（首张页表 VA=PA 恒等超页内），
# 与 mode SRAM 无关；MemRAS 紧贴 16 MiB 栈之上。
U_BODY = 0x0800_0000        # U 代码页（env 把 body 拷到这里）
U_BODY_TAIL = 0x0800_1000   # 拷贝的 .envtail
U_SIG_BUF = 0x0800_2000     # body 可写的签名缓冲（env 在 hypv 输出）
U_STACK_TOP = 0x0C00_0000   # 16 MiB 栈顶（向下增长）
U_MRAS_BASE = U_STACK_TOP   # MemRAS 64 KiB，紧贴栈之上
U_MRAS_SIZE = 0x1_0000
U_STACK_SIZE = 0x100_0000


def base(mode: str) -> int:
    try:
        return BASE[mode]
    except KeyError:
        raise ValueError("未知运行模式 %r（允许 %s）"
                         % (mode, sorted(BASE)))


def entry(mode: str) -> int:
    return base(mode) + ENTRY_OFF


def signature(mode: str) -> int:
    return base(mode) + SIGNATURE_OFF


def dump(mode: str) -> int:
    return base(mode) + DUMP_OFF


def exit_block(mode: str) -> int:
    return base(mode) + EXIT_BLOCK_OFF


def stack_top(mode: str) -> int:
    """系统态栈顶 = base+0x10000；用户态用 `U_STACK_TOP`（PA RAM）。"""
    return base(mode) + STACK_TOP_OFF


def perm_save(mode: str) -> int:
    """权限准备原值保存区首址：H/S = base+0x1900；U = `U_SIG_BUF`+0x900。"""
    if mode == "umon":
        return U_SIG_BUF + PERM_SAVE_REL
    return base(mode) + PERM_SAVE_OFF


def perm_save_problems() -> list:
    """权限保存区布局自检：与邮箱/SIGNATURE/DUMP/ENTRY/栈/U 页各段无重叠且在容量内。"""
    problems = []
    for mode in ("hmon", "smon"):
        b = base(mode)
        lo = perm_save(mode)
        hi = lo + PERM_SAVE_SIZE
        regions = [
            ("DUMP", b + DUMP_OFF, b + DUMP_OFF + DUMP_SIZE),
            ("SIGNATURE", b + SIGNATURE_OFF,
             b + SIGNATURE_OFF + SIGNATURE_SIZE),
            ("ENTRY", b + ENTRY_OFF, b + STACK_OFF),
            ("STACK", b + STACK_OFF, b + STACK_TOP_OFF),
        ]
        if mode == "hmon":
            mb = b + HMON_SEMIHOST_MAILBOX_OFF
            regions.append(("Vast hmon semihost mailbox", mb,
                            mb + HMON_SEMIHOST_MAILBOX_SIZE))
        if hi > b + SIZE:
            problems.append("%s 保存区 [%#x,%#x) 越过 mode SRAM 容量 %#x"
                            % (mode, lo, hi, SIZE))
        for name, rlo, rhi in regions:
            if lo < rhi and rlo < hi:
                problems.append("%s 保存区 [%#x,%#x) 与 %s [%#x,%#x) 重叠"
                                % (mode, lo, hi, name, rlo, rhi))

    lo = perm_save("umon")
    hi = lo + PERM_SAVE_SIZE
    regions = [
        ("U 代码/签名区", U_BODY, U_SIG_BUF + SIGNATURE_SIZE),
        ("U 栈", U_STACK_TOP - U_STACK_SIZE, U_STACK_TOP),
        ("U MemRAS", U_MRAS_BASE, U_MRAS_BASE + U_MRAS_SIZE),
    ]
    for name, rlo, rhi in regions:
        if lo < rhi and rlo < hi:
            problems.append("umon 保存区 [%#x,%#x) 与 %s [%#x,%#x) 重叠"
                            % (lo, hi, name, rlo, rhi))

    if not (PERM_SAVE_OPEN_SIZE <= PERM_SAVE_VEC_SLOT_OFF
            and PERM_SAVE_VEC_SLOT_OFF + PERM_SAVE_VEC_SLOT_SIZE
            <= PERM_SAVE_NARROW_OFF
            and PERM_SAVE_NARROW_OFF + PERM_SAVE_NARROW_SIZE
            <= PERM_SAVE_SIZE):
        problems.append("保存区内部子段越界（open=%#x vec=%#x..%#x narrow=%#x..%#x size=%#x）"
                        % (PERM_SAVE_OPEN_SIZE, PERM_SAVE_VEC_SLOT_OFF,
                           PERM_SAVE_VEC_SLOT_OFF + PERM_SAVE_VEC_SLOT_SIZE,
                           PERM_SAVE_NARROW_OFF,
                           PERM_SAVE_NARROW_OFF + PERM_SAVE_NARROW_SIZE,
                           PERM_SAVE_SIZE))
    return problems

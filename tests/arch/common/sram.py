#!/usr/bin/env python3
"""`tests/arch/common/sram.py` — Vast 64 KiB mode SRAM 测试布局（m20-testcases-029）。

几何唯一来源：`spec/Kaiwu-测试机运行环境.md` §1.1（`m20-spec-003` 冻结）：
umon `0x03ff_0000_0000` / smon `0x0bff_0000_0000` / hmon `0x0fff_0000_0000`，
各 64 KiB；测试入口 = `base + 0x2000`。内部偏移（同节表）：

    0x0000 VERSION / 0x0020 MAILBOX / 0x0030 EXIT_BLOCK
    0x0800 DUMP（2 KiB）
    0x1000 SIGNATURE（2 KiB）
    0x2000 ENTRY / 代码窗口（40 KiB）
    0xC000 STACK（16 KiB；`SP = base + 0x10000`）

系统态（S/H）栈 16 KiB 就在本 SRAM 内、无 guard、不设 MemRAS。用户态（U）
测试体运行在 PA RAM（经页表映射）：栈 16 MiB，紧贴 stack 之上 64 KiB 为 MemRAS
（`U_STACK_TOP` 起），本模块给出 carrier 侧的固定落点。
"""
from __future__ import annotations

SIZE = 0x1_0000
ENTRY_OFF = 0x2000
SIGNATURE_OFF = 0x1000
DUMP_OFF = 0x0800
EXIT_BLOCK_OFF = 0x30
STACK_TOP_OFF = 0x1_0000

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

#!/usr/bin/env python3
"""随机流镜像的**固定槽位布局**。

一条随机程序 = 一张固定布局镜像（调研 §5.1）：

    ENTRY + 4*i        第 i 个槽（prologue 在前，主体随后；每槽 4 B）
    EPILOGUE_BASE      prologue + 主体之后：写结果缓冲 + SYS_WRITE 输出 + SYS_EXIT
    DATA_BASE..END     数据区（镜像窗口之外、guard 之下的空闲 RAM）

槽位地址全部是**绝对常量**：prologue 与主体的每条指令都是一条 4 B 原始字
（`.dd.t32`），因此第 i 槽恒为 ``ENTRY + 4*i``；收缩时把某槽换成 `swym 0`
不移动任何后续槽，也不需要重链接（调研 §5.2）。

派生口径（单一真源，本文件不抄常量）：

* 机器几何（RAM base/size）← ``sdd/data/machine.yaml`` 的 ``tiny`` profile；
* 运行期布局（entry / image_window / sp / stack_size / guard_size /
  exit_block / dump_base / dump_size / signature_base）←
  ``tdd/ee-tiny/runtime.yaml``。

**数据区上界**（调研 §2.7「代码与数据都必须落在 RAM 窗口内」）::

    DATA_BASE = ENTRY + image_window                 # 镜像窗口末尾
    DATA_END  = sp - stack_size - guard_size         # 栈 + guard 洞之下
    DATA_SIZE = DATA_END - DATA_BASE

即：数据区既不能压到已装载镜像，也不能压到 24 KiB 栈与 4 KiB guard 洞；
Tiny 上恰好是 16 KiB（``0x34000..0x38000``），全在 256 KiB RAM 内。
``load()`` 对上述每一步做 fail-closed 校验（越界/重叠/未对齐直接抛
``LayoutError``），不做静默截断。

结果缓冲与退出块**复用既有布局**：结果缓冲 = ``signature_base``（容量
``dump_size``，8 B 大端槽，与 ``tdd/shared/asm/signature.inc`` 同口径），
退出块 = ``exit_block``（16 B，``{ADP_STOPPED_APP_EXIT, code}``）。

``target`` 选定镜像的**落地形态**（地址口径完全相同，只有链接/导出不同）：

* ``sim``：`tdd/fuzz/legs/*` 各自复用 `inst_sweep.assemble`（仿真 ELF）；
* ``board``：本文件的链接脚本 + `llvm-objcopy` flat payload；板级 TSI 装载器
  把 flat 镜像放在 ``SRAM + BOARD_LOAD_OFFSET``（`tdd/unit/host/board_common.py`
  的 `Board.load`），故 ``entry - ram_base`` 必须等于该偏移，且镜像字节数
  不得超过 ``image_window``（两者在 ``check()``/``linker_script()`` 里 fail-closed）。

对外提供：``load()`` → ``Layout``；``make_prologue`` / ``make_epilogue`` /
``program_words`` 产镜像字流；``nop_word`` 产收缩用的 `swym 0`；
``linker_script`` / ``emit`` 产 board 链接脚本、ELF 与 payload。
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))

import rules  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
MACHINE_PATH = ROOT / "sdd" / "data" / "machine.yaml"
RUNTIME_PATH = ROOT / "tdd" / "ee-tiny" / "runtime.yaml"

PROFILE = "tiny"

TARGET_SIM = "sim"
TARGET_BOARD = "board"
TARGETS = (TARGET_SIM, TARGET_BOARD)
# 板级 TSI 装载器的 flat 镜像偏移（`tdd/unit/host/board_common.py` 的
# `Board.load` / `run_loaded_case` 固定 `--load=...@0x2000`）。
BOARD_LOAD_OFFSET = 0x2000
# 板级多放核 magic（`tdd/shared/asm/power_rearm.inc` 的 `POWER_REARM_MAGIC`）：
# 板上 `SYS_EXIT` 只把 trap 返回到 +4，guest 必须自己跳回复位向量等下一例
# （仿真由模型停机，不需要这段）。
POWER_REARM_MAGIC = 0x524541524D

# 槽位规模（本任务固定；主体 256 槽 = 1 KiB，给收缩留出足够的块粒度）。
PROLOGUE_SLOTS = 32
# 板上没有「种入口寄存器态」的通道 ⇒ board 的 prologue 逐槽置值 rd/rb（63×2），
# 并用两次块拷贝清 rf（rf0 = 舍入模式 0），主体因此不依赖上电残留/re-arm 清零点。
BOARD_PROLOGUE_SLOTS = 160
BODY_SLOTS = 256
# epilogue 紧跟最后一个槽（固定地址之后不再有槽，48 字余量）。
EPILOGUE_SLOTS = 48
# 结果缓冲输出：3 个寄存器槽 + 尾部 SYS_WRITE 参数块（3 × 8 B）。
RESULT_ARG_SLOTS = 3

# 结果缓冲里输出哪些寄存器（写进 8 B 槽；同值不列的口径由消费者决定）。
RESULT_REGS = (1, 2, 5)

# 数据区预填的两个 8 B 模式（prologue 写入，主体/数据消费者可读）。
DATA_PATTERN = (0x0123_4567_89AB_CDEF, 0xFEDC_BA98_7654_3210)

# SYS_EXIT 参数块第一字（`contract-semihosting` / `sdd/spec/Kaiwu`）。
ADP_STOPPED_APP_EXIT = 0x20026
SYS_WRITE = 0x05
SYS_EXIT = 0x18
SEMIHOST_TAG = 0x3FF00
HMON_CFXHA = 3


class LayoutError(RuntimeError):
    """布局自检失败（越界/重叠/未对齐）。"""


@dataclass(frozen=True)
class Layout:
    ram_base: int
    ram_size: int
    entry: int
    image_window: int
    sp: int
    stack_size: int
    guard_size: int
    prologue_slots: int
    body_slots: int
    exit_block: int
    result_base: int
    result_size: int
    dump_base: int
    dump_size: int
    reset_pc: int = 0
    target: str = TARGET_SIM

    # -- 派生地址 -----------------------------------------------------------
    @property
    def ram_end(self) -> int:
        return self.ram_base + self.ram_size

    @property
    def image_end(self) -> int:
        return self.entry + self.image_window

    @property
    def guard_base(self) -> int:
        return self.sp - self.stack_size - self.guard_size

    @property
    def data_base(self) -> int:
        return self.image_end

    @property
    def data_end(self) -> int:
        return self.guard_base

    @property
    def data_size(self) -> int:
        return self.data_end - self.data_base

    @property
    def body_slot_base(self) -> int:
        """主体槽 0 的**全局槽号**（prologue 占 0..prologue_slots-1）。"""
        return self.prologue_slots

    @property
    def body_base(self) -> int:
        return self.entry + 4 * self.prologue_slots

    @property
    def epilogue_base(self) -> int:
        return self.entry + 4 * (self.prologue_slots + self.body_slots)

    @property
    def slot_count(self) -> int:
        return self.prologue_slots + self.body_slots

    @property
    def result_slots(self) -> int:
        return self.result_size // 8

    def slot_addr(self, index: int) -> int:
        """全局槽号 → 绝对地址（`ENTRY + 4*i`）。"""
        if not 0 <= index < self.slot_count:
            raise LayoutError(f"slot {index} outside 0..{self.slot_count - 1}")
        return self.entry + 4 * index

    def body_slot_addr(self, index: int) -> int:
        """主体槽号（0 起）→ 绝对地址。"""
        if not 0 <= index < self.body_slots:
            raise LayoutError(f"body slot {index} outside 0..{self.body_slots - 1}")
        return self.slot_addr(self.body_slot_base + index)

    def body_slot_number(self, index: int) -> int:
        """主体槽号 → 全局槽号（收缩报告用）。"""
        return self.body_slot_base + index

    @property
    def image_span(self) -> int:
        """槽位 + epilogue 的静态字节数（不含尾部未用窗口）。"""
        return 4 * (self.slot_count + EPILOGUE_SLOTS)

    # -- 自检 ---------------------------------------------------------------
    def check(self) -> None:
        def need(cond: bool, msg: str) -> None:
            if not cond:
                raise LayoutError(msg)

        need(self.target in TARGETS,
             f"未知 target {self.target!r}（可选 {TARGETS}）")
        if self.target == TARGET_BOARD:
            need(self.entry - self.ram_base == BOARD_LOAD_OFFSET,
                 f"board 镜像入口相对 SRAM 的偏移 0x{self.entry - self.ram_base:x} "
                 f"!= 装载偏移 0x{BOARD_LOAD_OFFSET:x}")
            need(self.reset_pc != 0, "board 布局缺少复位向量（machine.yaml reset_pc）")
        need(self.entry % 4 == 0, f"entry 0x{self.entry:x} 不是 4 B 对齐")
        need(self.ram_base % 8 == 0 and self.ram_size > 0, "RAM 几何非法")
        need(self.image_window > 0 and self.image_window % 4 == 0,
             f"image_window 0x{self.image_window:x} 非法")
        need(0 < self.prologue_slots < self.slot_count, "prologue 槽数非法")
        need(0 < self.body_slots, "body 槽数非法")
        need(4 * (self.prologue_slots + self.body_slots) <= self.image_window,
             "槽位字节数超过 image_window")

        # 镜像（槽位 + epilogue）必须整体落在 image_window 内。
        need(self.entry >= self.ram_base, "entry 在 RAM 之外")
        need(self.entry < self.image_end <= self.ram_end, "镜像窗口越过 RAM")
        need(self.body_base < self.epilogue_base, "body 与 epilogue 顺序非法")
        need(self.epilogue_base + 4 * EPILOGUE_SLOTS <= self.image_end,
             f"epilogue 越过 image_window（{self.epilogue_base:#x}）")

        # 数据区：紧接镜像窗口、止于 guard 洞（栈之下），且 8 B 对齐。
        need(self.data_base % 8 == 0, "data_base 未 8 B 对齐")
        need(self.data_end % 8 == 0, "data_end 未 8 B 对齐")
        need(self.data_size > 0, f"数据区为空（{self.data_base:#x}..{self.data_end:#x}）")
        need(self.data_end <= self.ram_end, "数据区越过 RAM 上界")
        need(self.data_end <= self.sp, "数据区压到栈指针之上")

        # 结果缓冲 / 退出块复用既有布局，且不得与镜像、数据区、dump 区重叠。
        need(self.result_base % 8 == 0, "result_base 未 8 B 对齐")
        need(self.result_size > 0 and self.result_size % 8 == 0,
             f"result_size 0x{self.result_size:x} 非法")
        need(self.result_slots >= len(RESULT_REGS) + RESULT_ARG_SLOTS,
             "结果缓冲槽数不足（结果槽 + SYS_WRITE 参数块）")
        need(self.ram_base <= self.result_base
             and self.result_base + self.result_size <= self.ram_end,
             "结果缓冲越过 RAM")
        need(self.exit_block % 8 == 0, "exit_block 未 8 B 对齐")
        need(self.ram_base <= self.exit_block
             and self.exit_block + 16 <= self.ram_end, "退出块越过 RAM")

        def disjoint(lo: int, hi: int, name: str) -> None:
            regions = [
                ("镜像窗口", self.entry, self.image_end),
                ("数据区", self.data_base, self.data_end),
                ("dump 区", self.dump_base, self.dump_base + self.dump_size),
                ("退出块", self.exit_block, self.exit_block + 16),
            ]
            for other, olo, ohi in regions:
                need(hi <= olo or ohi <= lo,
                     f"{name} [{lo:#x},{hi:#x}) 与{other} [{olo:#x},{ohi:#x}) 重叠")

        disjoint(self.result_base, self.result_base + self.result_size, "结果缓冲")
        need(self.dump_size > 0 and self.dump_base % 8 == 0, "dump 区非法")
        need(self.dump_base + self.dump_size <= self.ram_end, "dump 区越过 RAM")


def _load_machine(path: Path, profile: str) -> tuple[int, int, int]:
    """(ram_base, ram_size, reset_pc)：几何与复位向量同源自 machine.yaml。"""
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    prof = raw["profiles"][profile]
    ram = prof["ram"]
    return int(ram["base"]), int(ram["size"]), int(prof["bootrom"]["reset_pc"])


def _load_runtime(path: Path) -> dict[str, int]:
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    keys = ("entry", "image_window", "sp", "stack_size", "guard_size",
            "exit_block", "dump_base", "dump_size", "signature_base")
    out = {}
    for key in keys:
        if key not in raw:
            raise LayoutError(f"{path.name}: 缺少字段 {key}")
        out[key] = int(raw[key])
    return out


def load(profile: str = PROFILE,
         prologue_slots: int | None = None,
         body_slots: int = BODY_SLOTS,
         catalog: rules.Catalog | None = None,
         target: str = TARGET_SIM) -> Layout:
    """从契约 + runtime.yaml 派生布局，并做 fail-closed 自检。"""
    if target not in TARGETS:
        raise LayoutError(f"未知 target {target!r}（可选 {TARGETS}）")
    if prologue_slots is None:
        prologue_slots = (BOARD_PROLOGUE_SLOTS if target == TARGET_BOARD
                          else PROLOGUE_SLOTS)
    ram_base, ram_size, reset_pc = _load_machine(MACHINE_PATH, profile)
    rt = _load_runtime(RUNTIME_PATH)
    lay = Layout(
        ram_base=ram_base, ram_size=ram_size, reset_pc=reset_pc,
        entry=rt["entry"], image_window=rt["image_window"],
        sp=rt["sp"], stack_size=rt["stack_size"], guard_size=rt["guard_size"],
        prologue_slots=prologue_slots, body_slots=body_slots,
        exit_block=rt["exit_block"],
        result_base=rt["signature_base"], result_size=rt["dump_size"],
        dump_base=rt["dump_base"], dump_size=rt["dump_size"],
        target=target,
    )
    lay.check()
    cat = catalog if catalog is not None else rules.load()
    # prologue 是单字指令序列，长度必须恰为声明的槽数（含尾部 nop 填充）。
    if len(_prologue_words(cat, lay)) != prologue_slots:
        raise LayoutError("prologue 字数不等于 prologue_slots")
    if len(_epilogue_words(cat, lay, 1)) > EPILOGUE_SLOTS:
        raise LayoutError("epilogue 超过 EPILOGUE_SLOTS")
    return lay


# ---------------------------------------------------------------------------
# 指令字构造（一律经 `rules.Catalog.encode`，不另建编码表）
# ---------------------------------------------------------------------------
def nop_word(catalog: rules.Catalog) -> int:
    """`swym 0`：除 IP 自增外无架构副作用（`sdd/spec/SimRISC-12 §2`）。"""
    return catalog.encode("swym_oiii_imm", {"immu18": 0})


def _imm64(catalog: rules.Catalog, bank: str, reg: int, value: int) -> list[int]:
    """把 64 位常量装进 rd/rb（`set.zw` + 逐 wyde `or.w`，与 `set.rd/set.rb` 同形）。"""
    if bank not in ("rd", "rb"):
        raise LayoutError(f"不支持的 bank {bank}")
    if reg == 0:
        raise LayoutError("rd0/rb0 是零寄存器，不能作装载目的")
    if not 0 <= value < (1 << 64):
        raise LayoutError(f"0x{value:x} 超出 64 位")
    suffix = "rd" if bank == "rd" else "rb"
    reg_field = "rdha" if bank == "rd" else "rbha"
    setzw = f"set.zw_rwii_{suffix}"
    orw = f"or.w_rwii_{suffix}"
    out = [catalog.encode(setzw,
                          {reg_field: reg, "wpN": 0, "immu16": value & 0xFFFF})]
    for wyde in (1, 2, 3):
        part = (value >> (16 * wyde)) & 0xFFFF
        if part:
            out.append(catalog.encode(
                orw, {reg_field: reg, "wpN": wyde, "immu16": part}))
    return out


def _store(catalog: rules.Catalog, bank: str, reg: int, base_rb: int,
           offset: int) -> int:
    """`reg`（`bank` 组）→ 内存 `[rb{base_rb} + offset]`（8 B 大端）。"""
    if reg == 0:
        raise LayoutError("rd0/rb0 是零寄存器，不能作存储源")
    if base_rb == 0:
        raise LayoutError("rb0 是零寄存器，不能作基址")
    op = {"rd": "st.o_rrii_rd", "rb": "st.o_rrii_rb",
          "ra": "st.o_rrii_ra", "rf": "st.o_rrii_rf"}[bank]
    field = {"rd": "rdha", "rb": "rbha", "ra": "raha", "rf": "rfha"}[bank]
    return catalog.encode(op, {field: reg, "rbhb": base_rb, "imms12": offset})


# 公开别名（trap-mode 生成复用同一编码路径；不另建编码表）。
imm64 = _imm64
store = _store


def _load64(catalog: rules.Catalog, dst: int, base_rb: int,
            offset: int) -> int:
    """`[rb{base_rb} + offset]` → `rd{dst}`（8 B 大端）。"""
    if dst == 0 or base_rb == 0:
        raise LayoutError("rd0/rb0 是零寄存器，不能作装载目的/基址")
    return catalog.encode("ld.o_rrii_rd",
                          {"rdha": dst, "rbhb": base_rb, "imms12": offset})


def _board_reg_init(catalog: rules.Catalog) -> list[int]:
    """board：rd1–63 = 下标、rb1–63 = 下标、rf1–62 = 下标、rf0/rf63 = 0（两次 rd2rf 块拷贝，rd0 读 0）。"""
    words: list[int] = []
    for reg in range(1, 64):
        words.append(catalog.encode("set.zw_rwii_rd",
                                    {"rdha": reg, "wpN": 0, "immu16": reg}))
    for reg in range(1, 64):
        words.append(catalog.encode("set.zw_rwii_rb",
                                    {"rbha": reg, "wpN": 0, "immu16": reg}))
    words.append(catalog.encode("rd2rf_orri_rf",
                                {"rfhb": 0, "rdhc": 0, "immu6": 63}))
    words.append(catalog.encode("rd2rf_orri_rf",
                                {"rfhb": 63, "rdhc": 0, "immu6": 1}))
    return words


def _prologue_words(catalog: rules.Catalog, lay: Layout) -> list[int]:
    """置寄存器 / 预填数据区；末尾用 `swym 0` 填满声明的槽数。"""
    words: list[int] = []
    if lay.target == TARGET_BOARD:
        words += _board_reg_init(catalog)
    # rb2 = 数据区中心（供主体访存；prologue 之后不再改）
    words += _imm64(catalog, "rb", 2, lay.data_base + lay.data_size // 2)
    # rb3 = 结果缓冲基址
    words += _imm64(catalog, "rb", 3, lay.result_base)
    # 预填数据区：两个 8 B 模式（证明数据区可写、可读）；rb2 已指向中心，
    # rrii 的 12 位有符号偏移只用 0/8。
    words += _imm64(catalog, "rd", 5, DATA_PATTERN[0])
    words.append(_store(catalog, "rd", 5, 2, 0))
    words += _imm64(catalog, "rd", 6, DATA_PATTERN[1])
    words.append(_store(catalog, "rd", 6, 2, 8))
    # 少量已知初值（结果缓冲里可读）
    for reg, value in ((1, 1), (2, 2), (4, 4)):
        words += _imm64(catalog, "rd", reg, value)
    # 读回刚写的数据区（证明 load 通路），结果留在 rd7
    words.append(_load64(catalog, 7, 2, 0))
    # 填满 prologue 槽
    while len(words) < lay.prologue_slots:
        words.append(nop_word(catalog))
    return words


def _epilogue_words(catalog: rules.Catalog, lay: Layout, exit_code: int) -> list[int]:
    """写结果缓冲 → 写退出块 → `SYS_EXIT`（退出码 = 例号哈希）。"""
    if not 1 <= exit_code <= 0xFF:
        raise LayoutError(f"退出码 {exit_code} 超出 1..255")
    words: list[int] = []
    # 结果缓冲：结果基址 + 关心寄存器（8 B 大端槽，与 signature.inc 同口径）
    words += _imm64(catalog, "rb", 17, lay.result_base)
    for slot, reg in enumerate(RESULT_REGS):
        words.append(_store(catalog, "rd", reg, 17, 8 * slot))
    # 结果缓冲整段输出（SYS_WRITE handle 1）：参数块放在结果区尾部，
    # 与 `signature.inc` 的 SIG_DUMP 同形（3 × 8 B），但不使用 0x7F8 的
    # 「≤127 槽」假设——这里按容量末尾对齐放置，保证不越出结果区。
    arg = lay.result_base + lay.result_size - 8 * RESULT_ARG_SLOTS
    words += _imm64(catalog, "rb", 16, arg)
    words += _imm64(catalog, "rd", 4, 1)
    words.append(_store(catalog, "rd", 4, 16, 0))
    words += _imm64(catalog, "rd", 4, lay.result_base)
    words.append(_store(catalog, "rd", 4, 16, 8))
    words += _imm64(catalog, "rd", 4, 8 * len(RESULT_REGS))
    words.append(_store(catalog, "rd", 4, 16, 16))
    words += _imm64(catalog, "rd", 16, SYS_WRITE)
    words.append(catalog.encode("trap_ciii_cfx",
                                {"cfxha": HMON_CFXHA,
                                 "immu18": SEMIHOST_TAG + SYS_WRITE}))
    # 退出块 {ADP_STOPPED_APP_EXIT, code}
    words += _imm64(catalog, "rb", 16, lay.exit_block)
    words += _imm64(catalog, "rd", 4, ADP_STOPPED_APP_EXIT)
    words.append(_store(catalog, "rd", 4, 16, 0))
    words += _imm64(catalog, "rd", 4, exit_code)
    words.append(_store(catalog, "rd", 4, 16, 8))
    # SYS_EXIT：服务号 → rd16，trap cfx_hmon
    words += _imm64(catalog, "rd", 16, SYS_EXIT)
    words.append(catalog.encode("trap_ciii_cfx",
                                {"cfxha": HMON_CFXHA,
                                 "immu18": SEMIHOST_TAG + SYS_EXIT}))
    # trap 的返回槽（`__EXIT` 同形；SYS_EXIT 正常不返回，这里放 `swym 0` 兜底）
    words.append(nop_word(catalog))
    if lay.target == TARGET_BOARD:
        # 板上 hmon 把 SYS_EXIT 返回到 trap+4（仿真/模拟器停机），guest 必须
        # 自己回放核轮询：`tdd/shared/asm/power_rearm.inc` 的 magic + 复位向量。
        words += _imm64(catalog, "rb", 3, POWER_REARM_MAGIC)
        words += _imm64(catalog, "rb", 2, lay.reset_pc)
        words.append(catalog.encode("jump_rrii_rb",
                                    {"rbha": 2, "rdhb": 0, "imms12": 0}))
    return words


def make_prologue(catalog: rules.Catalog, lay: Layout) -> list[int]:
    words = _prologue_words(catalog, lay)
    if len(words) != lay.prologue_slots:
        raise LayoutError(f"prologue {len(words)} 字 != {lay.prologue_slots} 槽")
    return words


def make_epilogue(catalog: rules.Catalog, lay: Layout, exit_code: int) -> list[int]:
    words = _epilogue_words(catalog, lay, exit_code)
    if len(words) > EPILOGUE_SLOTS:
        raise LayoutError(f"epilogue {len(words)} 字 > {EPILOGUE_SLOTS}")
    return words


def program_words(catalog: rules.Catalog, lay: Layout, body: list[int],
                  exit_code: int) -> list[int]:
    """prologue + 主体 + epilogue 的完整字流（逐槽可寻址）。"""
    if len(body) != lay.body_slots:
        raise LayoutError(f"主体 {len(body)} 槽 != {lay.body_slots}")
    return make_prologue(catalog, lay) + list(body) + make_epilogue(
        catalog, lay, exit_code)


# ---------------------------------------------------------------------------
# 镜像落地（board 链接脚本 / ELF / flat payload）
# ---------------------------------------------------------------------------
def linker_script(lay: Layout) -> str:
    """按 `lay.target` 产链接脚本；地址一律取 `lay.entry`，不写第二份常量。"""
    if lay.target not in TARGETS:
        raise LayoutError(f"未知 target {lay.target!r}（可选 {TARGETS}）")
    lines = [
        "ENTRY(_start)",
        "PHDRS { image PT_LOAD FLAGS(7); }",
        "SECTIONS {",
        f"  . = 0x{lay.entry:x};",
        "  .text : { *(.text .text.*) } : image",
    ]
    if lay.target == TARGET_BOARD:
        # 板上装载器把 flat 镜像放在 SRAM+BOARD_LOAD_OFFSET 且只看窗口；
        # 这两条把「入口/窗口」从 Python 侧自检下沉到链接期，错位即链接失败。
        lines += [
            f'  ASSERT(_start == 0x{lay.entry:x}, '
            f'"fuzz-board: _start != fixed entry")',
            f'  ASSERT(SIZEOF(.text) <= 0x{lay.image_window:x}, '
            f'"fuzz-board: image exceeds image_window")',
        ]
    lines += [
        "  /DISCARD/ : { *(.note.GNU-stack) *(.comment) }",
        "}",
        "",
    ]
    return "\n".join(lines)


def _elf_entry(path: Path) -> int:
    """ELF64 大端入口（`idl/docs` 之外的独立小解析：layout 不能 import legs）。"""
    data = Path(path).read_bytes()
    if len(data) < 64 or data[:4] != b"\x7fELF" or data[4] != 2 or data[5] != 2:
        raise LayoutError(f"不是 ELF64 大端: {path}")
    return int.from_bytes(data[24:32], "big")


def _tool(cmd: list, step: str) -> None:
    res = subprocess.run([str(part) for part in cmd],
                         capture_output=True, text=True)
    if res.returncode != 0:
        raise LayoutError(f"{step} 失败（rc={res.returncode}）: "
                          f"{res.stderr[-400:]}")


def emit(words, outdir, stem: str, toolchain, lay: Layout | None = None) -> dict:
    """镜像字流 → ELF；`target=board` 再经 `llvm-objcopy` 产 flat payload。

    地址/窗口在装配后**回读校验**：ELF 入口必须等于 `lay.entry`，payload
    字节数不得超过 `image_window`（fail-closed，不做截断）。
    """
    lay = lay if lay is not None else load()
    words = [int(word) for word in words]
    if not words:
        raise LayoutError("空镜像")
    if 4 * len(words) > lay.image_window:
        raise LayoutError(f"镜像 {4 * len(words)} B 超过 image_window "
                          f"{lay.image_window:#x}")
    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    src = outdir / f"{stem}.S"
    lds = outdir / f"{stem}.lds"
    obj = outdir / f"{stem}.o"
    elf = outdir / f"{stem}.elf"
    lds.write_text(linker_script(lay), encoding="utf-8")
    src.write_text("\n".join(
        [".text", ".globl _start", "_start:"]
        + [".dd.t32 0x%08x" % word for word in words]) + "\n", encoding="utf-8")
    toolchain = Path(toolchain)
    _tool([toolchain / "llvm-mc", "--triple=dadao-unknown-elf", "-filetype=obj",
           src, "-o", obj], "llvm-mc")
    _tool([toolchain / "ld.lld", "-T", lds, obj, "-o", elf], "ld.lld")
    entry = _elf_entry(elf)
    if entry != lay.entry:
        raise LayoutError(f"ELF 入口 0x{entry:016x} != layout.entry "
                          f"0x{lay.entry:016x}")
    payload = None
    if lay.target == TARGET_BOARD:
        payload = outdir / f"{stem}.bin"
        _tool([toolchain / "llvm-objcopy", "-O", "binary", elf, payload],
              "llvm-objcopy")
        size = payload.stat().st_size
        if size > lay.image_window:
            raise LayoutError(f"payload {size} B 超过 image_window "
                              f"{lay.image_window:#x}")
    return {"elf": str(elf), "payload": str(payload) if payload else None,
            "entry": entry, "bytes": 4 * len(words)}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--json", action="store_true", help="打印布局 JSON")
    ap.add_argument("--target", choices=TARGETS, default=TARGET_SIM)
    args = ap.parse_args(argv)
    lay = load(target=args.target)
    info = {
        "profile": PROFILE,
        "target": lay.target,
        "image_span": hex(lay.image_span),
        "ram": {"base": hex(lay.ram_base), "size": hex(lay.ram_size)},
        "entry": hex(lay.entry),
        "image_window": hex(lay.image_window),
        "slots": {"prologue": lay.prologue_slots, "body": lay.body_slots,
                  "body_base": hex(lay.body_base),
                  "epilogue_base": hex(lay.epilogue_base),
                  "first": hex(lay.slot_addr(0)),
                  "last": hex(lay.slot_addr(lay.slot_count - 1))},
        "data": {"base": hex(lay.data_base), "end": hex(lay.data_end),
                 "size": hex(lay.data_size)},
        "result": {"base": hex(lay.result_base), "size": hex(lay.result_size),
                   "slots": lay.result_slots},
        "exit_block": hex(lay.exit_block),
        "guard_base": hex(lay.guard_base),
    }
    if args.json:
        print(json.dumps(info, indent=1, sort_keys=True))
    else:
        for key, value in info.items():
            print(f"{key}: {value}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

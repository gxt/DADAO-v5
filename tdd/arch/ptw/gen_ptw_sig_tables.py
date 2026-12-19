#!/usr/bin/env python3
"""gen_ptw_sig_tables.py — `ptw_sig.S` 的几何与期望值。

**单一真源**：本文件同时给出

  * 汇编包含文件（`--emit inc`）里的符号（地址/PTE/数据 magic/命令编码）；
  * 宿主判据（`check_ptw_rtl.py`）使用的**签名槽期望**；
  * `--selfcheck`：与 `tdd/arch/ptw/expected.yaml`（的
    QEMU/gem5 期望，单一真源）逐槽比对，缺项/漂移即 FAIL。

判据来源（不写魔数）：

  * cause 大类位号与子原因位号：`sdd/contracts/contract-see.md`，
    并与 `sdd/spec/DADAO-12` 逐位互校（复用 `check_ptw_regs.bit_table`）；
  * TLB 命令编码（op/scope/ASID_ANY）：`sdd/contracts/contract-tlb.md` TLB-19；
  * 页表几何/PTE 位域：`sdd/spec/DADAO-12`；
  * `arch-ptw-002/006/007` 的签名槽期望：`tdd/arch/ptw/expected.yaml`
    （本文件的 `expected_slots()` 由几何独立算出，`--selfcheck` 双向核对）。

几何取 QEMU/gem5 载体（`ptw_carrier_tlb.py`）的同一组数据地址与 PTE 值，
因此三方的逐槽签名可以**逐字节**比较：RTL 不需要另一套期望。

用法：
  gen_ptw_sig_tables.py --emit inc # 汇编包含文件（stdout）
  gen_ptw_sig_tables.py --expected [--case N] # 打印期望槽
  gen_ptw_sig_tables.py --selfcheck # 与 expected.yaml 双向核对
"""
from __future__ import annotations

import argparse
import importlib.util
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
_REPO = HERE.parents[2]

if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import ptw_geometry  # noqa: E402 (页表几何：从 spec 派生)

# 页表几何（超页/小页存在位与尺寸）与缺失类细节位名取自 spec；本文件不写
# `0xFE`/`VA[28:26]` 魔数。
GEO = ptw_geometry.parse(_REPO)


def load_checker():
    spec = importlib.util.spec_from_file_location(
        "_ptw_regs_checker_for_sig", str(HERE / "check_ptw_regs.py"))
    if spec is None or spec.loader is None:
        raise SystemExit("gen_ptw_sig_tables: 无法加载 check_ptw_regs.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


# ---------------------------------------------------------------------------
# 几何（与 `ptw_carrier_tlb.py` 的 QEMU 场景同一组值）
# ---------------------------------------------------------------------------
PT_L1 = 0x3FF0_0000          # L1 表（64 KiB 对齐，PA）
PT_L2 = 0x3FF2_0000          # L2 表（64 KiB 对齐，PA）
DATA_BASE = 0x2000_0000      # DA；DB/DC 按 QEMU 的 16/32 MiB 偏移
DA, DB, DC = DATA_BASE, 0x2100_0000, 0x2200_0000
DD = 0x2300_0000             # G 条目的第二个目标（case 005）
VA0, VA1 = 0x0, 0x1_0000
VA_BASE = 0x200_0000_0000    # VA = PA + 2 TiB（VA[47:42] = 0）

# 013 的两个地址（各承载的同一组值）：
#   cfx_pmem SRAM 窗口 = cfx32 内部偏移 0x3ff_0000_0000 + 0x1000（`DADAO-12`）
#   保留 cfx 的普通 ld：cfxha 6..14 / 16..31 / 35..61（`DADAO-12`）
PMEM_SRAM = (32 << 42) | 0x3FF_0000_1000
RESERVED_CFX = (6 << 42) | 0x40

# 三种运行模式共用的 HSJU（H|S|U；J 不测）
HSJU_ALL = 0xD

# ---------------------------------------------------------------------------
# 015：内存窗口页内的 ILLI
#
# 场景（判据全部现场派生，不从 RTL 观测反推）：
#
#   * 触发指令的 IP 落在**内存窗口页**：`VA[47:42] = 0`、`ptw_enable = 1`
#     （`sdd/spec/DADAO-12`）。stub 由镜像装到 PA RAM 的 `STUB_PA`，经
#     `L1[0x1001]` 的 512 MiB 超页映射成 `STUB_VA` 后**取指**执行 ⇒ 取指本身
#     也走 PTW；
#   * 触发方式 = `trap` 到 reserved `cfxha`：`sdd/spec/DADAO-12` 的
#     「`trap`/`cfx2rd`/`cfx2rc`，`cfxha` 为 reserved ⇒ `ILLI`」；`cfxha` 取
#     reserved 集合里最小的那个（spec 的区间与 `sdd/data/opcodes.yaml` 的
#     `legality` 两份来源互校，见 `reserved_cfxha()`）；
#   * 期望 `cause_id = ILLI`、`cause_info` = **触发指令的 32 位编码**
#     （`contract-see` 的 `1 << 8` 行 = `sdd/spec/DADAO-12`；编码由
#     `sdd/data/opcodes.yaml` 的 `trap_ciii_cfx` 现场拼出），既非 0、也非任何
#     访存地址；`cause_ip` = 窗口内的指令地址（「cause_ip 指向触发
#     指令」）；
#   * **对比面**（同一站点、同一窗口页）：reserved cfx 的普通 `ld` 是 `CFXMEM`、
#     `cause_info` = 访存地址（`sdd/spec/DADAO-12`「reserved cfx 的普通
#     `ld/st` 归 `CFXMEM`」+）⇒ 两个 info 语义在同一次运行里
#     被区分开（这正是「非访存地址」的可达 FAIL 路径）。
#
# `STUB_PA` 在 `L1[0x1001]` 的超页内（DA/DB/DC/DD 四个数据页都在同一超页的
# 0 号片段），且 64 KiB 页对齐 ⇒ 自成一个页面、不与数据页/页表/签名区重叠。
STUB_PA = 0x2E00_0000
STUB_VA = VA_BASE + STUB_PA


# RTL 上运行期**观测不到**的槽：{case: {slot: 观测值}}（登记在
# `tdd/arch/expected-divergences.yaml`，`--selfcheck` 双向核对）。
# 当前无登记差异：ADWBFAIL 不做用例（用户 2026-11-25 裁定），`DIV-14` 已删除。
RTL_DIVERGED_SLOTS = {}

MARK1 = 0x1122_3344_5566_7788
MARK2 = 0x99AA_BBCC_DDEE_FF00
MARK3 = 0x0F1E_2D3C_4B5A_6978
MARK4 = 0xA1B2_C3D4_E5F6_0718

PTE_P, PTE_SP, PTE_D, PTE_A = 1, 2, 4, 8
PTE_G, PTE_X, PTE_W, PTE_R = 0x10, 0x20, 0x40, 0x80
PPN_MASK = 0x00FF_FFFF_FFFF_0000
SPPN_MASK = 0x00FF_FFFF_E000_0000

# `cfx_ptw_tlb_control`（`contract-tlb` TLB-19）：op[1:0]、scope[3:2]、bit4 = ASID_ANY
OP_NONE, OP_CLEAN, OP_INVALID, OP_FLUSH = 0, 1, 2, 3
SCOPE_ALL, SCOPE_VA, SCOPE_RANGE, SCOPE_RESERVED = 0, 1, 2, 3


def pte_leaf(pa, hsju=HSJU_ALL, r=True, w=True, x=True, g=False, a=False,
             d=False, frags=0xFF):
    """64 KiB 叶 PTE（`sdd/spec/DADAO-12`）。

    `HSJU_ALL` = H|S|U：与 QEMU 载体同一组值（同一页在 H/S/U 下都允许，
    所以三方逐槽比较与运行模式无关；J 不测，用户 2026-11-22 裁定）。
    """
    v = ((hsju & 0xF) << 60) | (pa & PPN_MASK) | ((frags & 0xFF) << 8)
    if r:
        v |= PTE_R
    if w:
        v |= PTE_W
    if x:
        v |= PTE_X
    if g:
        v |= PTE_G
    if a:
        v |= PTE_A
    if d:
        v |= PTE_D
    return v | PTE_P


def pte_table(pa):
    """L1 表项：指向下一级表（SP = 0、P = 1）。"""
    return (pa & PPN_MASK) | PTE_P


def pte_super(pa, hsju=HSJU_ALL, frags=0xFF):
    """512 MiB 超页（`sdd/spec/DADAO-12`）。"""
    return (((hsju & 0xF) << 60) | (pa & SPPN_MASK) | ((frags & 0xFF) << 8)
            | PTE_R | PTE_W | PTE_X | PTE_SP | PTE_P)

# ---------------------------------------------------------------------------
# 超页 / 小页缺失（`cg8 rc4` bit1–3/5–7）
#
# 与 QEMU 载体（`ptw_carrier_tlb.py`）同一组值、同一几何来源（`ptw_geometry`）：
#   * `SS_L1` = 1 / `SS_FRAG` = 1：超页用例换 L1[1]（VA 512 MiB–1 GiB），片段取
#     1 号（VA[28:26] = 1 ⇒ SPF bit 9），避开 L1[0]（普通页窗口）与 L1[0x1001]
#     （数据/页表所在超页）；
#   * `PF_FRAG` = 1：普通页内 1 号片段（VA[15:13] = 1 ⇒ GPF bit 9）。
# ---------------------------------------------------------------------------
SS_L1, SS_FRAG = 1, 1
SS_VA = GEO.superpage_va(SS_L1, SS_FRAG)
PF_FRAG = 1
PF_VA = GEO.page_frag_va(0, PF_FRAG)
# 024/025：同一 64 KiB 页，存在片段 1、缺失片段 2（非最低位，验 VA[15:13] 选位）
PF_WARM_FRAG, PF_MISS_FRAG = 1, 2
PF_WARM_VA = GEO.page_frag_va(0, PF_WARM_FRAG)
PF_MISS_VA = GEO.page_frag_va(0, PF_MISS_FRAG)
PF_WARM2_OFF = 0x100

# 026/027：页表 PTE 物理地址落在 Vast 的 PA RAM / BootROM 窗口之外
# （`sdd/data/machine.yaml` 的 vast 窗口）；VA 取页内索引使 `cause_info`
# 的 PTE PA 与访问 VA 不同。
OOB_PTBR = 0x4000_0000
OOB_L1_VA = 0x6000_0000
OOB_L1_INDEX = (OOB_L1_VA >> GEO.l1_field[1]) & (
    (1 << (GEO.l1_field[0] - GEO.l1_field[1] + 1)) - 1)
OOB_L1_PTE_PA = OOB_PTBR + OOB_L1_INDEX * 8
OOB_L2_BASE = 0x5000_0000
OOB_L2_VA = 0x2_0000
L2_INDEX_BITS = (GEO.va_bits - GEO.page_shift
                 - (GEO.l1_field[0] - GEO.l1_field[1] + 1))
OOB_L2_INDEX = (OOB_L2_VA >> GEO.page_shift) & ((1 << L2_INDEX_BITS) - 1)
OOB_L2_PTE_PA = OOB_L2_BASE + OOB_L2_INDEX * 8
PTE_OOB_L2_TABLE = pte_table(OOB_L2_BASE)

# 超页 PTE：P=0、SP=1（超页缺失）；P=1、SP=1 且 SS_VA 的 SPF 位为 0（小页缺失）
PTE_SUPER_MISS = pte_super(0) & ~PTE_P
PTE_SUPER_FRAG_MISS = pte_super(0, frags=GEO.frags("SPF", SS_VA))
# 普通页叶 PTE：GPF 中 PF_VA 的片段位为 0（小页缺失）
PTE_DA_GPF_MISS = pte_leaf(DA, frags=GEO.frags("GPF", PF_VA))
# 普通页 warm→missing：GPF 仅缺失 PF_MISS_VA 的片段（PF_WARM_VA 存在）
PTE_DA_GPF_WARM_MISS = pte_leaf(DA, frags=GEO.frags("GPF", PF_MISS_VA))


# 初始 L1：VA 0 → L2；VA 2 TiB → PA 0（超页，供探针自己的表页之外使用）；
# VA 2 TiB + 1.5 GiB → PA 1.5 GiB（超页，覆盖 PT_L1/PT_L2/DA/DB/DC）。
L1_INIT = {
    0x0000: pte_table(PT_L2),
    0x1000: pte_super(0),
    0x1001: pte_super(DATA_BASE),
}

PTE_DA_A0D0 = pte_leaf(DA, a=False, d=False)
PTE_DA_A1D1 = pte_leaf(DA, a=True, d=True)
PTE_DB_A0D0 = pte_leaf(DB, a=False, d=False)
PTE_DC_A0D0 = pte_leaf(DC, a=False, d=False)

PT_L1B = 0x3FF4_0000         # 第二张 L1（case 008：换 PTBR 不隐含失效）
PT_L2B = 0x3FF6_0000         # L1B 的 L2（L1B[0] → L2B[0] = DB 叶 PTE）
L1B_INIT = {0x0000: pte_table(PT_L2B)}
L2B_INIT = {0x0000: PTE_DB_A0D0}

# 022/023 的帧记录页：VA 0x2_0000（L2[2]）→ PA 0x2700_0000，
# 与 QEMU/gem5 载体同址；记录区在页内偏移 0x000–0x3FF。
FRAME_PA = 0x2700_0000
FRAME_REC_VA = 0x2_0000

# 每个 case 的初始 L2 表项（索引 = VA[28:16]）
L2_INIT = {
    1: {0: PTE_DA_A0D0},                              # 001 fill + hit
    2: {0: PTE_DA_A0D0},
    3: {0: PTE_DA_A0D0, 1: PTE_DB_A0D0},
    4: {0: PTE_DA_A0D0, 1: PTE_DB_A0D0},
    5: {0: PTE_DA_A0D0, 1: pte_leaf(DB, g=True)},
    6: {0: PTE_DA_A0D0, 1: PTE_DB_A0D0},
    7: {0: PTE_DA_A0D0},
    8: {0: PTE_DA_A0D0, 1: PTE_DB_A0D0},
    9: {0: PTE_DA_A0D0},
    10: {},                                           # 未映射（P=0）
    11: {0: PTE_DA_A0D0},
    12: {0: PTE_DA_A0D0},
    13: {},                                           # cfx 空间旁路：空表 + 保留 cfx
    # 015：stub 走 L1[0x1001] 的超页，L2 不参与
    15: {},
    # 016/017/019/020：超页用例不动 L2；018/021 需要 L2[0] 的 GPF 缺页
    16: {0: PTE_DA_A0D0},
    17: {0: PTE_DA_A0D0},
    18: {0: PTE_DA_GPF_MISS},
    19: {0: PTE_DA_A0D0},
    20: {0: PTE_DA_A0D0},
    21: {0: PTE_DA_GPF_MISS},
    # 022/023：页 0 映射（VA0 = DA）；页 1 保持未映射
    # （外层 PTWFAULT 用 VA1）；页 2 映射帧记录页 FRAME_REC → FRAME_PA。
    22: {0: PTE_DA_A0D0, 2: pte_leaf(FRAME_PA)},
    23: {0: PTE_DA_A0D0, 2: pte_leaf(FRAME_PA)},
    # 024/025：普通页 GPF 仅缺失片段（warm→missing）
    24: {0: PTE_DA_GPF_WARM_MISS},
    25: {0: PTE_DA_GPF_WARM_MISS},
    # 026/027：越窗 PTE PA（L1 用 OOB_PTBR，L2 由 L1 表项指向 OOB_L2_BASE）
    26: {},
    27: {},
}

CASES = tuple(sorted(L2_INIT))


# ---------------------------------------------------------------------------
# 期望槽（几何独立算出；`--selfcheck` 与 expected.yaml 双向核对）
# ---------------------------------------------------------------------------
def _cause_value(name):
    return 1 << load_checker().bit_table(_REPO)["class"][name]


def _opcode(ident: str) -> dict:
    """`sdd/data/opcodes.yaml` 的一条操作码（`value`/`fields`）。"""
    import yaml

    path = _REPO / "sdd" / "data" / "opcodes.yaml"
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:        # noqa: BLE001
        raise SystemExit("gen_ptw_sig_tables: 读 %s 失败: %s" % (path, exc))
    for entry in data or []:
        if isinstance(entry, dict) and entry.get("id") == ident:
            return entry
    raise SystemExit("gen_ptw_sig_tables: opcodes.yaml 缺 %s" % ident)


def opcode_word(ident: str, **fields) -> int:
    """按 `sdd/data/opcodes.yaml` 的字段位域拼一条 32 位指令字。

    与 `tdd/arch/{cache,hart,pmem}` 的同名小工具同形；本 scope 只需一条操作码，
    故随生成器内联（不跨 scope 引一个驱动模块）。字段名取 YAML 的 `name`
    （`cfxha`/`immu18` …），位域取 `bits: [hi:lo]`；值装不下即失败。
    """
    op = _opcode(ident)
    word = int(str(op["value"]), 16)
    for field in op.get("fields") or []:
        name = field.get("name")
        if name not in fields:
            raise SystemExit("gen_ptw_sig_tables: %s 的字段 %r 未给值"
                             % (ident, name))
        m = re.fullmatch(r"\[(\d+):(\d+)\]", str(field.get("bits", "")).strip())
        if not m:
            raise SystemExit("gen_ptw_sig_tables: %s.%s 位域 %r 不支持"
                             % (ident, name, field.get("bits")))
        hi, lo = int(m.group(1)), int(m.group(2))
        value = int(fields[name])
        if value < 0 or value >= (1 << (hi - lo + 1)):
            raise SystemExit("gen_ptw_sig_tables: %s.%s = %#x 装不下 %s"
                             % (ident, name, value, field.get("bits")))
        word |= value << lo
    return word


def _spec_reserved_ranges() -> set:
    """`sdd/spec/DADAO-12` 的 reserved cfxha 集合（三处出现必须同集合）。

    形如 `reserved 核芯功能扩展（6-14、16-31、34-60）` 与
    `reserved（`6–14`、…）`（连字符有 ASCII `-` 与 en dash `–` 两种写法）。
    """
    text = (_REPO / ptw_geometry.SPEC).read_text(encoding="utf-8")
    found = []
    for m in re.finditer(r"reserved[^（\n]{0,16}（([^）\n]*)）", text):
        pairs = re.findall(r"(\d+)\s*[-\u2013]\s*(\d+)", m.group(1))
        if not pairs:
            continue                     # `reserved（访问 ⇒ CFXREG）` 之类
        values = set()
        for lo, hi in pairs:
            if int(lo) > int(hi):
                raise SystemExit("gen_ptw_sig_tables: spec 的 reserved 区间"
                                 " %s-%s 反了" % (lo, hi))
            values.update(range(int(lo), int(hi) + 1))
        found.append(values)
    if not found:
        raise SystemExit("gen_ptw_sig_tables: spec 里找不到 reserved cfxha 区间")
    if any(v != found[0] for v in found):
        raise SystemExit("gen_ptw_sig_tables: spec 的 reserved cfxha 集合不一致: %r"
                         % (found,))
    return found[0]


def _legal_cfxha(op: dict) -> set:
    """`op` 的 `legality` 里 `cfxha` 项 ⇒ 合法 cfxha 集合（0..63）。

    支持本册用到的形态：`<=`/`==`/`>=` 单比较，以及 `cfxha >= lo && cfxha <= hi`
    区间（`||` 连接，可带外层括号）；遇到别的形态即失败（不猜）。
    """
    preds = []
    for rule in op.get("legality") or []:
        for leg in str(rule).split("||"):
            leg = leg.strip().strip("()").strip()
            if not leg.startswith("cfxha"):
                continue
            m = re.fullmatch(r"cfxha\s*(<=|==|>=)\s*(\d+)", leg)
            if m:
                opnd, value = m.group(1), int(m.group(2))
                preds.append({"<=": lambda v, n=value: v <= n,
                              ">=": lambda v, n=value: v >= n,
                              "==": lambda v, n=value: v == n}[opnd])
                continue
            rng = re.fullmatch(r"cfxha\s*>=\s*(\d+)\s*&&\s*cfxha\s*<=\s*(\d+)", leg)
            if rng:
                lo, hi = int(rng.group(1)), int(rng.group(2))
                preds.append(lambda v, a=lo, b=hi: a <= v <= b)
                continue
            raise SystemExit("gen_ptw_sig_tables: legality %r 不支持" % leg)
    if not preds:
        raise SystemExit("gen_ptw_sig_tables: legality 里没有 cfxha 项")
    return {v for v in range(64) if any(p(v) for p in preds)}


def reserved_cfxha() -> int:
    """reserved `cfxha` 的最小值；spec 与 `sdd/data/opcodes.yaml` 双向互校。

    `sdd/spec/DADAO-12`：reserved = `6–14`、`16–31`、`34–60`；
    `sdd/data/opcodes.yaml` 的 `trap_ciii_cfx.legality`：合法 = `cfxha <= 5 ||
cfxha == 15 || cfxha == 32 || cfxha >= 61`。两份来源在 0..63 上必须给出同一个
    保留集合，否则现场失败。
    """
    legal = _legal_cfxha(_opcode("trap_ciii_cfx"))
    from_contract = set(range(64)) - legal
    from_spec = _spec_reserved_ranges()
    if from_contract != from_spec:
        raise SystemExit("gen_ptw_sig_tables: reserved cfxha 两份来源不符："
                         "opcodes.yaml %r vs spec %r"
                         % (sorted(from_contract), sorted(from_spec)))
    return min(from_spec)


ILLI_TRAP_HA = reserved_cfxha()
# `trap cfx<reserved>, 0`：`immu18 = 0`（不是 semihosting 窗口）
ILLI_TRAP_WORD = opcode_word("trap_ciii_cfx", cfxha=ILLI_TRAP_HA, immu18=0)


def expected_slots(case: int) -> list:
    if case == 13:
        # [旁路窗口写后回读, 保留 cfx 的 cause_id（CFXMEM）, cause_info（= 访问地址）]
        return [MARK1, _cause_value("CFXMEM"), RESERVED_CFX]
    if case == 2:
        # [填充读到的值, 命中读到的值, 被改写后的叶 PTE]
        return [MARK1, MARK1, pte_leaf(DB)]
    if case == 6:
        # [clean 前 PTE(A/D=0), clean 回写后 PTE(A/D=1), invalid 后 PTE(A/D=0)]
        return [PTE_DA_A0D0, PTE_DA_A1D1, PTE_DB_A0D0]
    if case == 7:
        # [flush 回写后的 PTE, 删除后重走页表读到的值]（页表在内存里；
        # ADWBFAIL 不做用例，用户 2026-11-25 裁定）
        return [PTE_DA_A1D1, MARK2]
    return []


def signature_cases() -> dict:
    return {c: expected_slots(c) for c in (2, 6, 7, 13)}


def rtl_slots(case: int) -> list:
    """RTL 承载应产出的槽：规范期望，登记的差异槽换成 RTL 观测值。"""
    slots = list(expected_slots(case))
    for idx, value in (RTL_DIVERGED_SLOTS.get(case) or {}).items():
        slots[idx] = value
    return slots


# ---------------------------------------------------------------------------
# 汇编包含文件
# ---------------------------------------------------------------------------
def _equ(name, value):
    return ".equ %-20s, 0x%016x" % (name, value)


def emit_inc() -> str:
    table = load_checker().bit_table(_REPO)
    cls = table["class"]
    out = [
        "@@ ptw_sig_tables.inc — generated by tdd/arch/ptw/gen_ptw_sig_tables.py",
        "@@ Do not edit: geometry, PTEs and cause encodings come from there.",
        "",
        _equ("PT_L1", PT_L1),
        _equ("PT_L2", PT_L2),
        _equ("PT_L1B", PT_L1B),
        _equ("PT_L2B", PT_L2B),
        _equ("VA_BASE", VA_BASE),
        _equ("VA0", VA0),
        _equ("VA1", VA1),
        _equ("VA_DA", VA_BASE + DA),
        _equ("VA_DB", VA_BASE + DB),
        _equ("VA_DC", VA_BASE + DC),
        _equ("PA_DA", DA),
        _equ("PA_DB", DB),
        _equ("PA_DC", DC),
        _equ("VA_DD", VA_BASE + DD),
        _equ("PA_DD", DD),
        _equ("MARK1", MARK1),
        _equ("MARK2", MARK2),
        _equ("MARK3", MARK3),
        _equ("MARK4", MARK4),
        _equ("PMEM_SRAM", PMEM_SRAM),
        _equ("RESERVED_CFX", RESERVED_CFX),
        _equ("FRAME_REC", FRAME_REC_VA),
        _equ("FRAME_PA", FRAME_PA),
        _equ("PTE_DA_A0D0", PTE_DA_A0D0),
        _equ("PTE_DA_A1D1", PTE_DA_A1D1),
        _equ("PTE_DB_A1D1", pte_leaf(DB, a=True, d=True)),
        _equ("PTE_DB_A0D0", PTE_DB_A0D0),
        _equ("PTE_DB_G", pte_leaf(DB, g=True)),
        _equ("PTE_DB_A1D0", pte_leaf(DB, a=True, d=False)),
        _equ("PTE_DB_G_NEW", pte_leaf(DD, g=True)),
        _equ("PTE_DC_A0D0", PTE_DC_A0D0),
        _equ("PTE_DD", pte_leaf(DD)),
        _equ("PTE_W0", pte_leaf(DA, w=False)),
        _equ("PTE_R0", pte_leaf(DA, r=False)),
        _equ("PTE_X0", pte_leaf(DA, x=False)),
        _equ("PTE_H0", pte_leaf(DA, hsju=0x0)),
        _equ("CTL_INVALID_ALL", (OP_INVALID & 3) | ((SCOPE_ALL & 3) << 2) | 0x10),
        _equ("CTL_INVALID_ALL_NOANY",
             (OP_INVALID & 3) | ((SCOPE_ALL & 3) << 2)),
        _equ("CTL_CLEAN_VA",
             (OP_CLEAN & 3) | ((SCOPE_VA & 3) << 2) | 0x10),
        _equ("CTL_INVALID_VA",
             (OP_INVALID & 3) | ((SCOPE_VA & 3) << 2) | 0x10),
        _equ("CTL_FLUSH_VA",
             (OP_FLUSH & 3) | ((SCOPE_VA & 3) << 2) | 0x10),
        _equ("CTL_INVALID_RANGE",
             (OP_INVALID & 3) | ((SCOPE_RANGE & 3) << 2) | 0x10),
        _equ("CTL_INVALID_RESERVED",
             (OP_INVALID & 3) | ((SCOPE_RESERVED & 3) << 2)),
        _equ("CTL_INVALID_RANGE_NOANY",
             (OP_INVALID & 3) | ((SCOPE_RANGE & 3) << 2)),
        "",
        "@@ cause_id 期望（`contract-see` 大类）与 `cfx_ptw cg8 rc4` 细节位",
        "@@ （= `DADAO-12`，0.8.1 扁平细节：cause 恒 PTWFAULT）",
    ]
    for name in ("CFXTRAP", "CFXMEM", "CFXPERM", "CFXREG", "PTWFAULT", "ILLI", "MALIGN"):
        out.append(_equ("CAUSE_" + name, 1 << cls[name]))
    # PTW 细节位：只进 `cfx_ptw cg8 rc4`（不是 `excp_cause_id`）。旧名
    # `CAUSE_DGPTRAP`/`CAUSE_IGPTRAP`/`CAUSE_NONPTW` 随 0.8.1 删除 —— 不再发射。
    for name in ("MISSIGP", "MISSISP", "MISSIGPF", "MISSISPF",
                 "MISSDGP", "MISSDSP", "MISSDGPF", "MISSDSPF",
                 "NWPERM", "NRPERM", "NXPERM", "NHPERM", "PTWACCERR"):
        out.append(_equ("PTW_" + name, 1 << table["sub"][name]))
    out += [
        "",
        _equ("VA_SS", SS_VA),
        _equ("SS_L1", SS_L1),
        _equ("VA_PF", PF_VA),
        _equ("PTE_SUPER_MISS", PTE_SUPER_MISS),
        _equ("PTE_SUPER_FRAG_MISS", PTE_SUPER_FRAG_MISS),
        _equ("PTE_DA_GPF_MISS", PTE_DA_GPF_MISS),
        _equ("VA_PW", PF_WARM_VA),
        _equ("VA_PW2", PF_WARM_VA + PF_WARM2_OFF),
        _equ("VA_PM", PF_MISS_VA),
        _equ("VA_DA_PW", VA_BASE + DA + PF_WARM_VA),
        _equ("PTE_DA_GPF_WARM_MISS", PTE_DA_GPF_WARM_MISS),
        _equ("OOB_PTBR", OOB_PTBR),
        _equ("OOB_L1_VA", OOB_L1_VA),
        _equ("OOB_L1_PTE_PA", OOB_L1_PTE_PA),
        _equ("OOB_L2_VA", OOB_L2_VA),
        _equ("OOB_L2_PTE_PA", OOB_L2_PTE_PA),
        _equ("PTE_OOB_L2_TABLE", PTE_OOB_L2_TABLE),
    ]
    out += [
        "",
        "@@ 015：stub 页（镜像装到 PA RAM、超页映射）的 VA；",
        "@@ `ILLI_TRAP_WORD` = `trap cfx%d, 0` 的 32 位编码（`sdd/data/opcodes.yaml`）"
        % ILLI_TRAP_HA,
        _equ("STUB_VA", STUB_VA),
        _equ("ILLI_TRAP_HA", ILLI_TRAP_HA),
        _equ("ILLI_TRAP_WORD", ILLI_TRAP_WORD),
    ]
    out += [
        "",
        '.section .ptl1, "aw"',
    ]
    for idx in sorted(L1_INIT):
        out.append(".org 0x%x" % (idx * 8))
        out.append(".dd.o64 0x%016x        @@ L1[%#x]" % (L1_INIT[idx], idx))
    out.append("")
    out.append('.section .ptl1b, "aw"')
    for idx in sorted(L1B_INIT):
        out.append(".org 0x%x" % (idx * 8))
        out.append(".dd.o64 0x%016x        @@ L1B[%#x]" % (L1B_INIT[idx], idx))
    out.append("")
    out.append('.section .ptl2b, "aw"')
    for idx in sorted(L2B_INIT):
        out.append(".org 0x%x" % (idx * 8))
        out.append(".dd.o64 0x%016x        @@ L2B[%d]" % (L2B_INIT[idx], idx))
    out.append("")
    out.append('.section .ptl2, "aw"')
    for case in CASES:
        out.append(".if PTW_CASE == %d" % case)
        for idx in sorted(L2_INIT[case]):
            out.append(".org 0x%x" % (idx * 8))
            out.append(".dd.o64 0x%016x        @@ L2[%d]" % (L2_INIT[case][idx],
                                                            idx))
        if not L2_INIT[case]:
            out.append(".org 0x0")
            out.append(".dd.o64 0")
        out.append(".endif")
        # `.org` 是绝对的；不同 case 的段只保留一个（.if 选择），故可重复。
    # 首行 L2[0..7] 显式定义到 0x40：RTL 的 PA RAM 上电不保证为 0，未写到的 L2 槽
    # 会读到随机 PTE（case 010 的 L2[1] 曾读成 H=1/R=0 ⇒
    # NRPERM）。`.org` 只能前进，故在 case 表项之后补零到 0x40。
    out.append(".org 0x38")
    out.append(".dd.o64 0")
    out.append("")
    return "\n".join(out) + "\n"


# ---------------------------------------------------------------------------
# 自检
# ---------------------------------------------------------------------------
def selfcheck() -> int:
    import yaml

    problems = []
    path = HERE / "expected.yaml"
    try:
        doc = yaml.safe_load(path.read_text(encoding="utf-8"))
    except Exception as exc:                      # noqa: BLE001
        print("gen_ptw_sig_tables: cannot read %s: %s" % (path, exc))
        return 1
    declared = {}
    for entry in doc.get("cases") or []:
        sig = []
        for chk in entry.get("checks") or []:
            sig += [int(v) for v in (chk.get("signature") or [])]
        if sig:
            declared[entry.get("id")] = sig
    live = {}
    for case in (2, 6, 7, 13):
        cid = "arch-ptw-%03d" % case
        live[cid] = expected_slots(case)
        if live[cid] != declared.get(cid):
            problems.append("%s: 几何期望 %r ≠ expected.yaml %r"
                            % (cid, live[cid], declared.get(cid)))
    # RTL 差异必须登记在 expected-divergences.yaml（逐槽、含 close_when）。
    div_path = HERE.parent / "expected-divergences.yaml"
    try:
        div_doc = yaml.safe_load(div_path.read_text(encoding="utf-8"))
    except Exception as exc:                      # noqa: BLE001
        problems.append("cannot read %s: %s" % (div_path, exc))
        div_doc = {}
    registered = {}
    for entry in (div_doc or {}).get("divergences") or []:
        if not isinstance(entry, dict) or "chipyard" not in (
                entry.get("scope") or []):
            continue
        if (entry.get("kind") == "temporary" or entry.get("slots")) \
                and not entry.get("close_when"):
            problems.append("差异 %s 缺 close_when" % entry.get("id"))
        for slot in entry.get("slots") or []:
            if not isinstance(slot, dict):
                continue
            cid = slot.get("case")
            if not str(cid).startswith("arch-ptw-"):
                continue      # 本生成器只管 cfx4 的 case（别的 scope 有各自的清单）
            registered.setdefault(cid, {})[int(slot["slot"])] = int(
                slot["chipyard"])
    for case, slots in RTL_DIVERGED_SLOTS.items():
        cid = "arch-ptw-%03d" % case
        if registered.get(cid) != slots:
            problems.append("%s: RTL 差异 %r 与 expected-divergences.yaml %r 不符"
                            % (cid, slots, registered.get(cid)))
    if registered and not RTL_DIVERGED_SLOTS:
        problems.append("expected-divergences.yaml 仍登记 RTL 逐槽例外 %r，"
                        "但本生成器无对应差异（ADWBFAIL 不做用例）" % (registered,))
    extra = sorted(set(declared) - set(live))
    if extra:
        problems.append("expected.yaml 还有已接线签名未在本生成器登记: %r" % extra)

    # --- 几何与覆盖----------------------------------
    # ① 本文件的 PTE 位域常量必须是 spec 派生的那组值；
    for what, derived, used in (("页表 PPN 掩码", GEO.ppn_mask(), PPN_MASK),
                                ("超页 PPN 掩码", GEO.super_ppn_mask(),
                                 SPPN_MASK),
                                ("GPF 全存在值", GEO.frags("GPF"), 0xFF),
                                ("SPF 全存在值", GEO.frags("SPF"), 0xFF)):
        if derived != used:
            problems.append("%s：spec 派生 %#x，本文件用 %#x"
                            % (what, derived, used))
    # ② 六个新 case 的细节位名必须派生名，且位表里；
    sub = load_checker().bit_table(_REPO)["sub"]
    for kind in ("super_miss", "super_frag", "page_frag"):
        for access in ("fetch", "data"):
            name = GEO.missing_symbol(kind, access)
            if name not in sub:
                problems.append("%s/%s 的细节位名 %s 不在 contract-see"
                                % (kind, access, name))
    # ②b 024/025 的 warm/missing 片段几何（非最低位、位选与 PTE 互校）；
    if PF_MISS_FRAG == 0 or PF_MISS_FRAG >= GEO.frag_count \
            or PF_WARM_FRAG == PF_MISS_FRAG \
            or GEO.frag_index("GPF", PF_WARM_VA) != PF_WARM_FRAG \
            or GEO.frag_index("GPF", PF_MISS_VA) != PF_MISS_FRAG:
        problems.append("024/025 的 warm/missing 片段几何不成立: %r/%r / %r/%r"
                        % (PF_WARM_FRAG, PF_WARM_VA,
                           PF_MISS_FRAG, PF_MISS_VA))
    miss_bit = GEO.frag_bit("GPF", PF_MISS_VA) - GEO.field["GPF"][1]
    warm_bit = GEO.frag_bit("GPF", PF_WARM_VA) - GEO.field["GPF"][1]
    gpf_warm_miss = (PTE_DA_GPF_WARM_MISS >> GEO.field["GPF"][1]) & 0xFF
    if miss_bit == 0 or ((gpf_warm_miss >> miss_bit) & 1) \
            or not ((gpf_warm_miss >> warm_bit) & 1):
        problems.append("PTE_DA_GPF_WARM_MISS 的 GPF 位不符合派生: %#x"
                        % gpf_warm_miss)
    # ②c 026/027 的 PTE PA 必须落在 Vast PA RAM / BootROM 窗口之外，且与 VA 不同。
    machine = yaml.safe_load((_REPO / "sdd" / "data" / "machine.yaml").read_text(
        encoding="utf-8"))
    vast = machine["profiles"]["vast"]
    windows = [(int(vast["ram"]["base"]), int(vast["ram"]["size"])),
               (int(vast["bootrom"]["base"]), int(vast["bootrom"]["size"]))]
    for name, pa, va in (("OOB_L1_PTE_PA", OOB_L1_PTE_PA, OOB_L1_VA),
                         ("OOB_L2_PTE_PA", OOB_L2_PTE_PA, OOB_L2_VA)):
        if any(base <= pa < base + size for base, size in windows):
            problems.append("%s %#x 落在 Vast PA RAM/BootROM 窗口内" % (name, pa))
        if pa == va or pa == 0:
            problems.append("%s %#x 与 VA %#x 不能区分" % (name, pa, va))
    if OOB_L1_INDEX != 3 or OOB_L2_INDEX != 2:
        problems.append("026/027 的页内索引不符合场景: L1=%d L2=%d"
                        % (OOB_L1_INDEX, OOB_L2_INDEX))
    # ③ `ptw_sig.S` 的 `PTW_CASE` 分派块 == 本文件给出页表的 case 集
    #    （一边加块、另一边忘补表 ⇒ 红；RTL 构建不会静默跑空表）。
    asm_cases = sorted(int(n) for n in re.findall(
        r"PTW_CASE\s*==\s*(\d+)", (HERE / "ptw_sig.S").read_text(
            encoding="utf-8")))
    if asm_cases != list(CASES):
        problems.append("ptw_sig.S 的 PTW_CASE 块 %r ≠ 生成器页表 case %r"
                        % (asm_cases, list(CASES)))

    # --- 015：stub 页与 ILLI 触发---------------------
    # ④ stub 页必须是 64 KiB 页对齐、落在 `L1[0x1001]` 的 512 MiB 超页里、且
    #    不与数据页/页表/签名区重叠；VA 的 L1 索引必须正好是 `0x1001`。
    page_size = 1 << GEO.page_shift
    super_size = 1 << GEO.superpage_shift
    if STUB_PA % page_size:
        problems.append("STUB_PA %#x 不是 %d KiB 页对齐" % (STUB_PA, page_size >> 10))
    if not DATA_BASE <= STUB_PA < DATA_BASE + super_size:
        problems.append("STUB_PA %#x 不在 L1[0x1001] 的 %d MiB 超页 [%#x, %#x) 内"
                        % (STUB_PA, super_size >> 20, DATA_BASE,
                           DATA_BASE + super_size))
    hi, lo = GEO.l1_field
    stub_l1 = (STUB_VA >> lo) & ((1 << (hi - lo + 1)) - 1)
    if stub_l1 != 0x1001 or 0x1001 not in L1_INIT:
        problems.append("STUB_VA %#x 的 L1 索引 %#x ≠ 0x1001（或该表项未预置）"
                        % (STUB_VA, stub_l1))
    for name, pa in (("DA", DA), ("DB", DB), ("DC", DC), ("DD", DD),
                     ("PT_L1", PT_L1), ("PT_L2", PT_L2), ("PT_L1B", PT_L1B),
                     ("PT_L2B", PT_L2B)):
        if pa // page_size == STUB_PA // page_size:
            problems.append("STUB_PA 与 %s 落在同一 %d KiB 页" % (name,
                                                                  page_size >> 10))
    # ⑤ ILLI 触发：reserved cfxha 的两份来源一致（`reserved_cfxha()` 内已互校），
    #    编码是 32 位且非 0、落在 `contract-see` 的 `ILLI` 位；`ptw_sig.S`
    #    里的字面量必须是同一个 cfxha（一遍现场派生、一遍汇编字面量 ⇒ 互校）。
    if not 0 < ILLI_TRAP_WORD < (1 << 32):
        problems.append("ILLI_TRAP_WORD %#x 不是非 0 的 32 位字" % ILLI_TRAP_WORD)
    if "ILLI" not in load_checker().bit_table(_REPO)["class"]:
        problems.append("contract-see 的大类位表里没有 ILLI")
    asm_text = (HERE / "ptw_sig.S").read_text(encoding="utf-8")
    stub_start = asm_text.find('.section .ptstub')
    stub_end = asm_text.find('\t.text', stub_start + 1) if stub_start >= 0 else -1
    if stub_start < 0 or stub_end < 0:
        problems.append("ptw_sig.S 缺 `.section .ptstub` … `.text` 段")
        stub_text = ""
    else:
        stub_text = asm_text[stub_start:stub_end]
    stub_traps = {int(n) for n in re.findall(r"trap\s+cfx(\d+)\s*,\s*0", stub_text)}
    if stub_traps != {ILLI_TRAP_HA}:
        problems.append("ptw_sig.S 的 `.ptstub` 里 `trap cfx<N>, 0` 字面量 %r ≠ "
                        "派生 reserved cfxha %d"
                        % (sorted(stub_traps), ILLI_TRAP_HA))
    if RESERVED_CFX >> 42 != ILLI_TRAP_HA:
        problems.append("013 的 RESERVED_CFX cfxha %d 与派生值 %d 不一致"
                        % (RESERVED_CFX >> 42, ILLI_TRAP_HA))
    # ⑥ `.lds` 必须把 stub 段放在 `STUB_PA`（链接布局与生成器互校）。
    lds_text = (HERE / "ptw_sig.lds").read_text(encoding="utf-8")
    m = re.search(r"ASSERT\(ADDR\(\.ptstub\)\s*==\s*(0x[0-9a-fA-F]+)",
                  lds_text)
    if not m:
        problems.append("ptw_sig.lds 缺 `ASSERT(ADDR(.ptstub) == …)`")
    elif int(m.group(1), 16) != STUB_PA:
        problems.append("ptw_sig.lds 的 .ptstub 地址 %s ≠ STUB_PA %#x"
                        % (m.group(1), STUB_PA))
    # ⑥b 024/025 的 warm/missing 片段段地址与派生几何互校。
    for sec, want in ((".ptda", DA + PF_WARM_VA),
                      (".ptda_m", DA + PF_MISS_VA)):
        m = re.search(r"ASSERT\(ADDR\(%s\)\s*==\s*(0x[0-9a-fA-F]+)"
                      % re.escape(sec), lds_text)
        if not m:
            problems.append("ptw_sig.lds 缺 `ASSERT(ADDR(%s) == …)`" % sec)
        elif int(m.group(1), 16) != want:
            problems.append("ptw_sig.lds 的 %s 地址 %s ≠ 派生 %#x"
                            % (sec, m.group(1), want))
    if PF_WARM2_OFF >= 1 << GEO.frag_shift:
        problems.append("PF_WARM2_OFF %#x 越过小页尺寸" % PF_WARM2_OFF)
    orgs = [int(v, 16) for v in re.findall(
        r"^\s*\.org\s+(0x[0-9a-fA-F]+)", asm_text, re.MULTILINE)]
    if orgs != [PF_WARM2_OFF]:
        problems.append("ptw_sig.S 的 `.org` 偏移 %r ≠ PF_WARM2_OFF %#x"
                        % (orgs, PF_WARM2_OFF))
    if problems:
        for p in problems:
            print("  [FAIL] %s" % p)
        print("gen_ptw_sig_tables: selfcheck FAIL（%d 项）" % len(problems))
        return 1
    print("gen_ptw_sig_tables: selfcheck PASS（%d 条签名 case，%d 槽；"
          "与 expected.yaml 逐槽相同）"
          % (len(live), sum(len(v) for v in live.values())))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--emit", choices=["inc"], default=None)
    ap.add_argument("--expected", action="store_true")
    ap.add_argument("--case", type=int, default=None, help="只打印该 case 的期望槽")
    ap.add_argument("--selfcheck", action="store_true")
    args = ap.parse_args()

    if args.selfcheck:
        return selfcheck()
    if args.expected:
        cases = ([args.case] if args.case is not None
                 else [2, 6, 7, 13])
        for case in cases:
            print("case %d: %s" % (case, ", ".join("%#x" % v
                                                  for v in expected_slots(case))))
        return 0
    if args.emit == "inc":
        sys.stdout.write(emit_inc())
        return 0
    ap.error("--emit inc / --expected / --selfcheck 必填其一")


if __name__ == "__main__":
    sys.exit(main())

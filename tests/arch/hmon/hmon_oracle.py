#!/usr/bin/env python3
"""`tests/arch/hmon/hmon_oracle.py` — `cfx_hmon`（cfxha 3）arch 用例的**唯一**
期望值来源。

两条 case 共用本文件，QEMU 与 RTL（chipyard）两个承载共用同一份槽序与期望：

  * `arch-hmon-001`（只 hmon/hypv，27 槽）：寄存器面 + 向量 + 保存-跳转
    + 四类同步 mask（只测正向面）。
      - `cg7 rc0` cfx_id、`cg6` 自持 SRAM 的 4 字段（块 0）与空块（块 1/15）；
      - `cg3 rc15` hypv 向量初值 = hmon SRAM 起始、写入忽略低 2 位、可还原；
      - `cg3 rc14` switch_run_mode = 3、`cg3 rc12` deleg 初值全 1；
      - `cg15 rc2` async_intr_mask 初值全 1；
      - `cg7 rc63/rc62` 两个暂存寄存器（N ≥ 2 ⇒ 窗口至少覆盖 rc62/63）；
      - **保存-跳转**：一次受控 `CFXREG` 进入 hmon 向量，读回 `cg4 rc4`（原因）、
        `cg4 rc0`（异常前运行模式）、`cg4 rc3`（原因 IP，归一化到故障指令）、
        `cg7 rc3`（sync 次数 +1）与 `cg7 rc5`（escape 次数 +1）；
      - **四类同步 mask**：`cg3 rc0..rc3` 写哨兵读回，之后写回规范初值并复核。
  * `arch-hmon-002`（只 hmon/hypv，12 槽）：拒绝面 —— `cg3 rc4/rc13/rc16`、
    `cg4 rc6`、`cg5 rc4`、`cg7 rc7`、`cg15 rc3`、`cg8 rc1` 保留 rc 的读、
    `cg4 rc0`（HW/RO）写、`cg6 rc0`（RO）写均 ⇒ `CFXREG`（cause_id = 1<<2）；
    被拒的写不改变 cfx_id。

## 判据来源（现场派生，不从实现反推）

  * `cfx_hmon` 的 cfxha（3）：`sdd/spec/DADAO-12` 的 cfxha 表；
  * hmon SRAM 起始/容量（`0x0fff_0000_0000` / 64 KiB）与 `cg6` 布局：
    `sdd/spec/Kaiwu`「核内地址空间划分（测试机约定）」；
  * `cg6` desc/attr 位号、`cg7` 计数/暂存窗口（N ∈ 2..16）、`cg4`/`cg5`
    入口记录/出口意图、`cg3 rc14/rc15` 语义：`sdd/spec/DADAO-12` §3.4–§3.8；
  * `cfx_hmon` 专有面（`cg15 rc2` 全 1、`cg15 rc3` 保留、`cg8 rc1` 保留）与
    hmon 自身同步 mask 初值 `0x7FFF_FFFF_FFFF_FFF7`：`sdd/spec/DADAO-12` §4.4/§3.4；
  * `CFXTRAP = 1<<0`、`CFXREG = 1<<2`：`sdd/contracts/contract-see.md`；
  * `trap`/`cfx2rd` 的指令编码：`sdd/data/opcodes.yaml`（用于 `cause_info`）；
  * 运行模式编码（user/jail/supv/hypv = 0/1/2/3）：`sdd/spec/Kaiwu`。

## 与实现无关的槽

`cg7 rc1`（version）是 HW 值、`cg7 rc6`（暂存个数 N）是 HW 值（2..16），
规范不冻结 ⇒ 不写进逐槽判据（只看 N≥2 推出的 rc62/63 可读写）。
保存-跳转槽不读 `cg4 rc1`（异常前 cfx）：QEMU 承载以 cfx_hmon 交付、RTL 承载
以 cfx_power 交付（`sdd/spec/Kaiwu` 启动链），该值随交付方式而变，不属本 cfx 语义。
"""

from __future__ import annotations

import pathlib
import re

SPEC = "sdd/spec/DADAO-12-SEE-主管系统运行环境.md"
KAIWU = "sdd/spec/Kaiwu-测试机运行环境.md"
CONTRACT = "sdd/contracts/contract-see.md"
OPCODES = "sdd/data/opcodes.yaml"

CASES = ("arch-hmon-001", "arch-hmon-002")
MODES = ("hmon",)
CASE_MODES = {"arch-hmon-001": ("hmon",), "arch-hmon-002": ("hmon",)}

# 探针常量（body/驱动共用；期望值由它们与契约现场派生）。
SCRATCH_A = 0xA5C3_5A3C_C3A5_3C5A
SCRATCH_B = 0x5A3C_C3A5_3C5A_A5C3
VEC_WRITE = 0x0FFF_0000_2003       # 低 2 位非 0 ⇒ 读回应被清掉
MASK_PATTERNS = (
    0x0F1E_2D3C_4B5A_6900,
    0x1E2D_3C4B_5A69_7800,
    0x2D3C_4B5A_6978_8700,
    0x3C4B_5A69_7887_9600,
)
# 受控 `CFXREG` 保存-跳转的触发指令：读 `cg3 rc4`（保留 rc）。
SAVEJUMP_CG, SAVEJUMP_RC = 3, 4

# 槽序（探针 `SIGUPD` 顺序 == 这里的顺序）。
SLOTS = {
    "arch-hmon-001": (
        "cfx_id",                 # cg7 rc0
        "space0_desc",            # cg6 rc0
        "space0_start",           # cg6 rc1
        "space0_size",            # cg6 rc2
        "space0_attr",            # cg6 rc3
        "space1_desc",            # cg6 rc4
        "space15_desc",           # cg6 rc60
        "hypv_excp_vector_in_sram",  # cg3 rc15 落在 hmon SRAM 窗口内
        "hypv_switch_run_mode",   # cg3 rc14
        "cg_reg_deleg",           # cg3 rc12
        "async_intr_mask",        # cg15 rc2
        "scratch63_rw",           # cg7 rc63
        "scratch62_rw",           # cg7 rc62
        "vector_align_rw",        # cg3 rc15 写入忽略低 2 位
        "vector_restored",        # 还原到 SRAM 起始
        "savejump_cause_id",      # cg4 rc4
        "savejump_prev_mode",     # cg4 rc0
        "savejump_cause_ip_off",  # cg4 rc3 − 故障指令地址
        "savejump_cause_info",    # cg4 rc5 = 触发指令字
        "sync_num_delta",         # cg7 rc3 增量
        "escape_num_delta",       # cg7 rc5 增量
        "cfxtrap_mask_init",      # cg3 rc0 初值（hmon 自身 0x7FFF..F7）
        "cfxtrap_mask_rw",        # cg3 rc0
        "cfxmem_mask_rw",         # cg3 rc1
        "cfxreg_mask_rw",         # cg3 rc2
        "cfxexe_mask_rw",         # cg3 rc3
        "masks_restored",         # 写回初值后的 cg3 rc2
    ),
    "arch-hmon-002": (
        "cfx_id",
        "cg3_rc4_reserved",
        "cg3_rc13_reserved",
        "cg3_rc16_reserved",
        "cg4_rc6_reserved",
        "cg4_rc0_write",
        "cg5_rc4_reserved",
        "cg6_rc0_write",
        "cg7_rc7_reserved",
        "cg15_rc3_reserved",
        "cg8_rc1_reserved",
        "cfx_id_after",
    ),
}


class OracleError(Exception):
    pass


def _read(root, rel):
    path = pathlib.Path(root) / rel
    if not path.is_file():
        raise OracleError("missing %s" % rel)
    return path.read_text(encoding="utf-8")


def _section(text, start_pat, end_pat):
    start = text.find(start_pat)
    if start < 0:
        raise OracleError("spec section %r not found" % start_pat)
    end = text.find(end_pat, start + len(start_pat))
    if end < 0:
        raise OracleError("spec section end %r not found" % end_pat)
    return text[start:end]


def _opcode_value(root, entry_id):
    import yaml

    try:
        data = yaml.safe_load(_read(root, OPCODES))
    except yaml.YAMLError as exc:
        raise OracleError("%s 解析失败: %s" % (OPCODES, exc))
    entry = next((e for e in data if isinstance(e, dict)
                  and e.get("id") == entry_id), None)
    if entry is None:
        raise OracleError("%s 缺 %s" % (OPCODES, entry_id))
    try:
        return int(str(entry.get("value")), 16)
    except (TypeError, ValueError):
        raise OracleError("%s 的 value 不可解析: %r"
                          % (entry_id, entry.get("value")))


def facts(root=".") -> dict:
    """从 sdd/spec/contract 现场解析 `cfx_hmon` 的整份寄存器面与语义常量。"""
    spec = _read(root, SPEC)
    kaiwu = _read(root, KAIWU)
    contract = _read(root, CONTRACT)

    m = re.search(r"^\|\s*(\d+)\s*\|\s*hmon\s*\|", spec, re.M)
    if not m:
        raise OracleError("spec: `hmon` cfxha row not found")
    hmon_ha = int(m.group(1))
    if hmon_ha != 3:
        raise OracleError("spec: cfx_hmon 应为 3，实为 %d" % hmon_ha)

    vast = re.split(r"^\*\*`Kaiwu-Vast`\*\*\s*$", kaiwu, maxsplit=1,
                    flags=re.M)
    if len(vast) != 2:
        raise OracleError("sdd/spec/Kaiwu: Kaiwu-Vast 段未找到")
    m = re.search(r"^\|\s*\*\*hmon SRAM\*\*\s*\|\s*`(0x[0-9a-fA-F_]+)`\s*\|"
                  r"\s*(\d+)\s*KiB\s*\|", vast[1], re.M)
    if not m:
        raise OracleError("sdd/spec/Kaiwu: Vast hmon SRAM row not found")
    sram_base = int(m.group(1).replace("_", ""), 16)
    sram_size = int(m.group(2)) * 1024
    start = sram_base - (hmon_ha << 42)
    if not 0 <= start < (1 << 42):
        raise OracleError("cfx_hmon cg6 start 越界: %#x" % start)
    if start + sram_size > (1 << 42):
        raise OracleError("cfx_hmon cg6 start+size > 2^42")

    # §3.7：cg6 的 desc/attr 位号（现场解析，不写死）。
    sec = _section(spec, "### 3.7 cg6", "### 3.8 cg7")
    bits = {}
    for m in re.finditer(r"bit(\d) = ([A-Za-z]+)", sec):
        bits.setdefault(m.group(2), int(m.group(1)))
    need = {"exists", "SRAM", "ROM", "MMIO", "DRAM", "OTHER", "R", "W", "X"}
    if not need <= set(bits):
        raise OracleError("spec §3.7 位表缺项: %r" % sorted(need - set(bits)))
    if "cg6 **全部只读**" not in sec:
        raise OracleError("spec §3.7 缺「cg6 全部只读」句")
    desc = (1 << bits["exists"]) | (1 << bits["SRAM"])
    attr = (1 << bits["R"]) | (1 << bits["W"]) | (1 << bits["X"])

    # §4.4：hmon 专有面（cg15 rc2 全 1、cg15 rc3 / cg8 rc1 保留）。
    mon = _section(spec, "### 4.4 cfx_hmon", "### 4.5 cfx_ptw")
    if "`cg8 rc1` 保留" not in mon:
        raise OracleError("spec §4.4: cg8 rc1 保留句缺")
    if not re.search(r"^\|\s*15\s*\|\s*3\s*\|\s*reserved\s*\|", mon, re.M):
        raise OracleError("spec §4.4: cg15 rc3 保留行缺")
    if "async_intr_mask" not in mon or "全1" not in mon:
        raise OracleError("spec §4.4: async_intr_mask 全 1 句缺")

    # §3.4：switch_run_mode 初值 3（hypv）、deleg 初值全 1、向量写忽略低 2 位，
    # 以及 hmon 自身的四类同步 mask 初值（`sdd/spec/DADAO-12` §3.4 表）。
    cg3 = _section(spec, "### 3.4 cg3", "### 3.5 cg4")
    m = re.search(r"hmon 自身\s*`(0x[0-9A-Fa-f_]+)`", cg3)
    if not m:
        raise OracleError("spec §3.4: hmon 自身 mask 初值未找到")
    mask_init = int(m.group(1).replace("_", ""), 16)
    if mask_init & (1 << hmon_ha):
        raise OracleError("hmon 自身 mask 初值未清自身位: %#x" % mask_init)
    m = re.search(r"^\|\s*3\s*\|\s*14\s*\|[^|]*\|[^|]*\|\s*(\d+)\s*\(hypv\)",
                  cg3, re.M)
    if not m:
        raise OracleError("spec §3.4: switch_run_mode 初值未找到")
    switch_init = int(m.group(1))
    m = re.search(r"^\|\s*3\s*\|\s*12\s*\|[^|]*\|[^|]*\|\s*全1\s*\|", cg3, re.M)
    if not m:
        raise OracleError("spec §3.4: cg_reg_deleg 初值「全1」未找到")
    if "写入忽略低 2 位" not in cg3:
        raise OracleError("spec §3.4: 向量「写入忽略低 2 位」句缺")

    # §3.8：暂存寄存器 N ∈ 2..16 ⇒ rc62/rc63 必在窗口内。
    cg7 = _section(spec, "### 3.8 cg7", "## 4. 专有寄存器设计规范")
    if not re.search(r"范围\s*\*\*2\.\.16\*\*", cg7):
        raise OracleError("spec §3.8: 暂存 N 范围 2..16 未找到")

    # §3.5/§3.6：入口记录 cg4 rc0..rc5、出口意图 cg5 rc0..rc3，rc6+/rc4+ 保留。
    cg4 = _section(spec, "### 3.5 cg4", "### 3.6 cg5")
    cg5 = _section(spec, "### 3.6 cg5", "### 3.7 cg6")
    if "rc6` 及以上全部保留" not in cg4:
        raise OracleError("spec §3.5: rc6 保留句缺")
    if "rc4` 及以上全部保留" not in cg5:
        raise OracleError("spec §3.6: rc4 保留句缺")

    # contract-see：cause one-hot。
    causes = {}
    for bit, name in re.findall(r"^\|\s*`1 << (\d+)`\s*\|\s*`([A-Z_]+)`\s*\|",
                                contract, re.M):
        causes.setdefault(name, 1 << int(bit))
    for name in ("CFXTRAP", "CFXREG"):
        if name not in causes:
            raise OracleError("contract-see 缺原因 %s" % name)

    # 运行模式编码（`sdd/spec/Kaiwu`）。
    m = re.search(r"`bit5:4` 为运行模式——`user`=`(\d+)`、`jail`=`(\d+)`、"
                  r"`supv`=`(\d+)`、`hypv`=`(\d+)`", kaiwu)
    if not m:
        raise OracleError("sdd/spec/Kaiwu: 模式编码句未找到")
    modes = dict(zip(("user", "jail", "supv", "hypv"),
                     (int(g, 2) for g in m.groups())))

    cfx2rd = _opcode_value(root, "cfx2rd_crrr_cfx")
    return {
        "hmon": hmon_ha, "sram_base": sram_base, "sram_size": sram_size,
        "space_start": start, "space_desc": desc, "space_attr": attr,
        "mask_init": mask_init, "switch_init": switch_init,
        "causes": causes, "modes": modes, "cfx2rd_op": cfx2rd,
    }


def slot_labels(case_id):
    if case_id not in SLOTS:
        raise OracleError("unknown case %r" % (case_id,))
    return SLOTS[case_id]


def mode_code(f: dict, mode: str) -> int:
    name = {"hmon": "hypv", "smon": "supv", "umon": "user"}[mode]
    return f["modes"][name]


def masked_vector_read() -> int:
    """`cg3 rc15` 写入 `VEC_WRITE` 后的读回值（低 2 位被硬件清零）。"""
    return VEC_WRITE & ~0x3


def defsym(name, value):
    """`llvm-mc --defsym` 参数：64 位值高位为 1 时用有符号十进制。"""
    value &= (1 << 64) - 1
    if value >= (1 << 63):
        return ["--defsym", "%s=%d" % (name, value - (1 << 64))]
    return ["--defsym", "%s=%#x" % (name, value)]


def expected(case_id, root="."):
    """静态期望（槽里只有契约常量与探针算出的静态谓词）。"""
    f = facts(root)
    if case_id == "arch-hmon-001":
        return [
            f["hmon"],
            f["space_desc"],
            f["space_start"],
            f["sram_size"],
            f["space_attr"],
            0,                        # space1_desc（空块）
            0,                        # space15_desc（空块）
            1,                        # hypv_excp_vector 落在 hmon SRAM 窗口内
            f["switch_init"],
            (1 << 64) - 1,            # cg_reg_deleg 初值全 1
            (1 << 64) - 1,            # async_intr_mask 初值全 1
            SCRATCH_A,
            SCRATCH_B,
            masked_vector_read(),
            0,                        # 向量还原后 == 保存的原值
            f["causes"]["CFXREG"],
            f["modes"]["hypv"],
            0,                        # cause_ip − 故障指令地址
            savejump_cause_info(f),   # cg4 rc5 = 触发指令字
            1,                        # sync 次数 +1
            1,                        # escape 次数 +1
            f["mask_init"],           # cg3 rc0 初值
            MASK_PATTERNS[0],
            MASK_PATTERNS[1],
            MASK_PATTERNS[2],
            MASK_PATTERNS[3],
            f["mask_init"],           # 写回初值后的 cg3 rc2
        ]
    if case_id == "arch-hmon-002":
        reg = f["causes"]["CFXREG"]
        return [f["hmon"], reg, reg, reg, reg, reg, reg, reg, reg, reg, reg,
                f["hmon"]]
    raise OracleError("unknown case %r" % (case_id,))


def savejump_cause_info(f: dict) -> int:
    """受控 `CFXREG` 的 `cg4 rc5` 期望：触发指令（`cfx2rd hmon, cg3, rc4, rd6`）。

    指令字 = opc[31:24] | cfxha[23:18] | cg[17:12] | rc[11:6] | rd[5:0]
    （`sdd/data/opcodes.yaml` 的 `cfx2rd_crrr_cfx` 字段位）。
    """
    return (f["cfx2rd_op"] | (f["hmon"] << 18) | (SAVEJUMP_CG << 12)
            | (SAVEJUMP_RC << 6) | 6)


def check_savejump_frame(f: dict, cause_id: int, prev_mode: int,
                         ip_off: int, info: int) -> list:
    """保存-跳转帧的独立复核（RTL 从 `+verbose` 原始读数再判一次）。"""
    problems = []
    if cause_id != f["causes"]["CFXREG"]:
        problems.append("保存-跳转原因 %#x ≠ CFXREG(%#x)"
                        % (cause_id, f["causes"]["CFXREG"]))
    if prev_mode != f["modes"]["hypv"]:
        problems.append("保存-跳转异常前模式 %d ≠ hypv(%d)"
                        % (prev_mode, f["modes"]["hypv"]))
    if ip_off != 0:
        problems.append("cause_ip 未指向故障指令（差 %+d B）" % ip_off)
    if info != savejump_cause_info(f):
        problems.append("cause_info %#x ≠ cfx2rd 指令字 %#x"
                        % (info, savejump_cause_info(f)))
    return problems

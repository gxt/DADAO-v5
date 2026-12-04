#!/usr/bin/env python3
"""gen_probe.py — 从 M20 cfx 覆盖矩阵生成三方一致性探针（`m20-integ-002`）。

输入（只读，期望值不来自引擎实现）：
  * `tests/data/cfx/cfx-register-matrix.tsv`（`m20-integ-001` 的 753 行矩阵）
  * `.tao/contracts/contract-see.md` （`CFXREG`/`CFXPERM`/`ILLI` 编码）

输出（写到 `--out-dir`，不进仓库）：
  * `plan.json`：每行/采样点的期望、槽位与「组 → 子批 → 槽区间」；
  * `probe_<子批>.S`：DADAO 汇编探针（同一份源码经 `--defsym` 适配 Tiny/Vast）；
  * 分区覆盖自检（每个非 reserved cfx 的 64×64 格恰好一行）。

采样口径：矩阵一行覆盖一个 cg/rc 集合；探针对该行的每个 cg 端点 × rc 端点
各采一点（区间行取首尾，数组行取首尾元素），行级判定 = 该行所有采样点一致。
矩阵本身仍是唯一期望源（`access`/`reset`/`arch` 与平台列原样使用）。

槽位与分组（`ISS-m20-052` / 用户 2026-12-01 裁定）：
  * 每个 cfxha 一组（`reserved` 代表单列 `unimpl-cfx`），不合并 cfxha；
  * 真实寄存器按 action 派生槽位（read→2、write→2、readback→2），
    `class=reserved`（未实现）的行**不占任何槽**，改由探针逐行判 `CFXREG`；
  * 组内按行序切子批，每子批 ≤ `SUBGROUP_SLOT_LIMIT`（240）槽，签名因此
    落在 spec 的 `SIGNATURE`（2 KiB）之内。

用法：
  python3 tools/testcases/integ/cfx3/gen_probe.py --out-dir DIR [--matrix PATH]
  python3 tools/testcases/integ/cfx3/gen_probe.py --check | --self-check | --list
退出码：0 成功；1 矩阵不自洽/生成失败；2 用法错误。
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve()
REPO = HERE.parents[4]
DEFAULT_MATRIX = REPO / "tests/data/cfx/cfx-register-matrix.tsv"
CONTRACT_SEE = REPO / ".tao/contracts/contract-see.md"

# cfxha -> (汇编名, 机器分组, 是否架构定义)
CFX_NAME = {
    0: "cfx_umon", 1: "cfx_jmon", 2: "cfx_smon", 3: "cfx_hmon",
    4: "cfx_ptw", 5: "cfx_cache", 15: "cfx_hart", 32: "cfx_pmem",
    61: "cfx_uart", 62: "cfx_time", 63: "cfx_power",
}
# 生成镜像分组：每个 cfxha 一组（用户 2026-12-01：cfx 本来就该分组测，不把
# 多个 cfxha 合成一组）。另有两个非 cfx 组（见 EXTRA_GROUPS）。
GROUPS = {
    "cfx0": (0,), "cfx1": (1,), "cfx2": (2,), "cfx3": (3,), "cfx4": (4,),
    "cfx5": (5,), "cfx15": (15,), "cfx32": (32,), "cfx61": (61,),
    "cfx62": (62,), "cfx63": (63,),
}
# 非 cfx 组：`unimpl-cfx` = reserved cfxha 代表（期望 `ILLI`，占槽）；
# `reserved` = 定义 cfx 内的未实现槽（期望 `CFXREG`，**不占槽**，探针内
# 逐行判 cause 并在 console 报 `RESERVED OK n=<行数>`）。
EXTRA_GROUPS = ("unimpl-cfx", "reserved")
# 每子批槽数上限：`SIGNATURE` = 2 KiB = 256 槽（spec/Kaiwu 的 64 KiB
# mode SRAM 布局），留 16 槽余量。
SUBGROUP_SLOT_LIMIT = 240
# reserved 组不占槽，按行数切子批（单行检查约 130 B 机器码，48 行 ≈ 6.5 KiB，
# 远低于 RTL 的 40 KiB 代码窗口）。
RESERVED_ROWS_PER_SUBGROUP = 48
# reserved cfxha 的代表采样（DADAO-12：6-14、16-31、33-34、35-60）。
RESERVED_CFX_SAMPLES = (6, 16, 33, 35, 60)
# 旧 CLI 名（`m20-integ-002` 的合并分组）只作 `--groups` 别名，plan 里不再出现。
LEGACY_GROUPS = {
    "g0": ("cfx0", "cfx1"), "g1": ("cfx2", "cfx3"), "g2": ("cfx4",),
    "g3": ("cfx5",), "g4": ("cfx15",), "g5": ("cfx32", "cfx61"),
    "g6": ("cfx62", "cfx63"), "g7": ("unimpl-cfx",),
}
# 复位值断言排除的动态/硬件类（值随运行变化，或由平台固件移交时写入）。
DYNAMIC_CLASSES = {
    "counter", "sync-cause", "ptw-fault", "time", "hart-counter", "dma",
    # 异步入口记录由硬件在进入时整体覆盖，复位值在开机后不可观测。
    "async-entry",
}
# Vast 平台固件（step5 hmon）与 RTL/Tiny 固件（save-and-jump hmon）在移交前
# 写过的寄存器：复位值在探针可见时已被改写，按「平台固件持有」不判复位。
HANDOFF_ROWS = {
    # cfx_hmon: power 写向量/模式；入口记录/出口意图/计数字段被移交过程写。
    ("hmon", 3, 14), ("hmon", 3, 15),
    ("hmon", 4, 0), ("hmon", 4, 1), ("hmon", 4, 2),
    ("hmon", 4, 3), ("hmon", 4, 4), ("hmon", 4, 5),
    ("hmon", 5, 0), ("hmon", 5, 1), ("hmon", 5, 2), ("hmon", 5, 3),
    ("hmon", 7, 2), ("hmon", 7, 3), ("hmon", 7, 4), ("hmon", 7, 5),
    # Vast step5 hmon 写 cfx_smon 的 supv 放行面。
    ("smon", 2, 0), ("smon", 2, 1), ("smon", 2, 2), ("smon", 2, 3),
    ("smon", 3, 12), ("smon", 3, 14), ("smon", 3, 15),
    # Vast step5 hmon 的 DMA / PTW 初始化。
    ("pmem", 15, 0), ("pmem", 15, 1), ("pmem", 15, 2), ("pmem", 15, 3),
    ("ptw", 9, 0), ("ptw", 8, 8),
}
# Kaiwu-Tiny 的平台约定复位/保存值（`spec/Kaiwu`/），覆盖矩阵里
# DADAO-12 的通用复位：switch_run_mode 写入被忽略、保存值恒 3；excp_vector
# 的初值 = cfx 内部 SRAM 起始（hmon）/ 平台 BootROM 起始（power）。
# key = (cfx, cg, rc)；只用于 Tiny 平台，Vast 仍按矩阵通用值。
def reset_expectation(row: dict, machine: str, point: dict):
    """复位期望只取矩阵（DADAO-12）；Tiny 的 hypv 行约定由 HANDOFF_ROWS
    排除（移交值/探针写入不可观测），不把实现读回反推成期望。"""
    return row["reset"]


# RW/HW-RW 中允许断言「写回读回 == 写前值」的类（其余类只断言访问属性）。
PLAIN_CLASSES = {
    "sync-mask", "scratch", "mode-config", "exit-intent",
    "ptw-tlb", "pmem-region", "cache-config", "ptw-config", "async-config",
    "cache-maint",
}
ACCESS_READBACK = {"RW", "HW/RW"}

MATRIX_COLS = [
    "cfxha", "cfx", "cg", "rc", "regname", "access", "class", "reset",
    "arch", "tiny", "vast", "qemu_user", "basis", "source", "anchor",
]

# 槽位按 action 派生：只记真正做的访问（用户 2026-12-01）。
SLOT_FIELD_NAMES = {
    "read": ("read_status", "read_value"),
    "write": ("write_status", "write_value"),
    "readback": ("readback_status", "readback_value"),
}


class PlanError(RuntimeError):
    pass


def read_contract_causes(path: Path) -> dict[str, int]:
    out = {}
    text = path.read_text(encoding="utf-8")
    for line in text.splitlines():
        m = re.match(r"^\|\s*`1 << (\d+)`\s*\|\s*`([A-Z0-9_]+)`\s*\|", line)
        if m:
            out[m.group(2)] = 1 << int(m.group(1))
    for need in ("CFXREG", "CFXPERM", "ILLI"):
        if need not in out:
            raise PlanError("contract-see §6.1 缺 cause %s" % need)
    return out


def load_rows(path: Path) -> list[dict]:
    try:
        raw = [ln for ln in path.read_text(encoding="utf-8").splitlines()
               if ln and not ln.startswith("#")]
    except OSError as exc:
        raise PlanError("无法读取矩阵 %s: %s" % (path, exc))
    reader = csv.DictReader(raw, delimiter="\t")
    if reader.fieldnames != MATRIX_COLS:
        raise PlanError("矩阵列不匹配：%r" % (reader.fieldnames,))
    rows = []
    for i, row in enumerate(reader, 1):
        rows.append({k: row[k] for k in MATRIX_COLS})
    if not rows:
        raise PlanError("矩阵为空")
    return rows


def term_terms(text: str) -> list[tuple[int, int, int]]:
    """`1,4-63,48-63/4` -> [(1,1,1),(4,63,1),(48,63,4)]。"""
    out = []
    for part in text.split(","):
        m = re.match(r"^(\d+)(?:-(\d+))?(?:/(\d+))?$", part.strip())
        if not m:
            raise PlanError("非法 cg/rc 项 %r" % part)
        a = int(m.group(1))
        b = int(m.group(2)) if m.group(2) else a
        step = int(m.group(3)) if m.group(3) else 1
        if b < a or step <= 0:
            raise PlanError("非法 cg/rc 区间 %r" % part)
        out.append((a, b, step))
    return out


def endpoints(terms: list[tuple[int, int, int]]) -> list[int]:
    out = []
    for a, b, step in terms:
        if a == b:
            out.append(a)
            continue
        last = a + ((b - a) // step) * step
        out.extend((a, last))
    return sorted(set(out))


def expand_point(row: dict) -> list[tuple[int, int]]:
    """行 -> 采样点：cg 端点 × rc 端点。"""
    cgs = endpoints(term_terms(row["cg"]))
    rcs = endpoints(term_terms(row["rc"]))
    return [(cg, rc) for cg in cgs for rc in rcs]


def row_cells(row: dict):
    """该行覆盖的 (cg,rc) 格数（数组行按枚举顺序计）。"""
    count = 0
    for cg in term_terms(row["cg"]):
        ncg = 1 if cg[0] == cg[1] else ((cg[1] - cg[0]) // cg[2]) + 1
        for rc in term_terms(row["rc"]):
            nrc = 1 if rc[0] == rc[1] else ((rc[1] - rc[0]) // rc[2]) + 1
            count += ncg * nrc
    return count


def action_for(row: dict) -> dict:
    arch = row["arch"]
    access = row["access"]
    cls = row["class"]
    if arch == "reserved":
        return {"read": True, "write": "zero", "readback": False}
    if access in ("RW", "HW/RW"):
        return {"read": True, "write": "same", "readback": True}
    if access == "RO":
        return {"read": True, "write": "zero", "readback": False}
    if access == "HW/RO":
        if cls == "async-entry":
            return {"read": True, "write": "same", "readback": True}
        return {"read": True, "write": "zero", "readback": False}
    if access == "HW":
        return {"read": True, "write": "same", "readback": False}
    if access == "WO":
        return {"read": True, "write": "zero", "readback": False}
    raise PlanError("未知 access %r（%s cg%s rc%s）"
                    % (access, row["cfx"], row["cg"], row["rc"]))


def parse_reset(text: str):
    t = text.strip()
    if t in ("", "—", "HW", "未定义", "=exist", "SRAM_start|platform"):
        return None
    if t == "全1":
        return 0xFFFFFFFFFFFFFFFF
    if re.match(r"^0x[0-9A-Fa-f_]+$", t):
        return int(t.replace("_", ""), 16)
    if t.isdigit():
        return int(t)
    raise PlanError("无法解析 reset %r" % text)


def validate_partition(rows: list[dict], causes: dict) -> dict:
    """每个非 reserved cfx 的 64×64 格恰好一行覆盖。"""
    by_cfx: dict[int, int] = {}
    ids = set()
    for row in rows:
        ha = int(row["cfxha"])
        # 一行的 arch 只描述该行的寄存器语义；reserved 行同样是该 cfx 的
        # 64×64 分区的一部分（访问 ⇒ CFXREG），必须计入覆盖。
        by_cfx[ha] = by_cfx.get(ha, 0) + row_cells(row)
        key = (ha, row["cg"], row["rc"], row["regname"])
        if key in ids:
            raise PlanError("重复行：%r" % (key,))
        ids.add(key)
    expected = set(CFX_NAME)
    if set(by_cfx) != expected:
        raise PlanError("implemented cfxha 集合 %r ≠ %r"
                        % (sorted(by_cfx), sorted(expected)))
    for ha, n in by_cfx.items():
        if n != 64 * 64:
            raise PlanError("cfxha %d 覆盖 %d 格 ≠ 4096" % (ha, n))
    return by_cfx


def slot_fields(entry: dict) -> list[str]:
    """该行每采样点记哪些槽（按 action 派生；reserved 行不占槽）。"""
    if entry["class"] == "reserved":
        return []
    act = entry["action"]
    out = list(SLOT_FIELD_NAMES["read"])
    if act["write"] != "none":
        out += SLOT_FIELD_NAMES["write"]
    if act["readback"]:
        out += SLOT_FIELD_NAMES["readback"]
    return out


def group_of(entry: dict) -> str:
    """行 → 父组名：reserved 槽 → `reserved`；reserved cfxha 代表 → `unimpl-cfx`。"""
    if entry["class"] == "reserved":
        return "reserved"
    if entry["class"] == "reserved-cfxha":
        return "unimpl-cfx"
    for name, hs in GROUPS.items():
        if entry["cfxha"] in hs:
            return name
    raise PlanError("cfxha %d 不属于任何镜像分组" % entry["cfxha"])


def split_subgroups(entries: list[dict]) -> list[list[dict]]:
    """组内切子批：占槽组按槽数贪心（≤ 上限），reserved 组按行数切。

    占槽组按行原子切（单行 ≤ 6 点，最多 36 槽 < 240），故每行仍有子批内
    `slot_base`；切分只依赖行序与点数，同一矩阵两次生成逐字节相同。
    """
    slotless = [e["slots_per_point"] == 0 for e in entries]
    if all(slotless):
        cap = RESERVED_ROWS_PER_SUBGROUP
        return [entries[i:i + cap] for i in range(0, len(entries), cap)]
    if any(slotless):
        raise PlanError("组内混有占槽行与不占槽行")
    batches: list[list[dict]] = []
    cur: list[dict] = []
    cur_slots = 0
    for entry in entries:
        n = len(entry["points"]) * entry["slots_per_point"]
        if n > SUBGROUP_SLOT_LIMIT:
            raise PlanError("行 %s 单行 %d 槽超过子批上限 %d"
                            % (entry["row"], n, SUBGROUP_SLOT_LIMIT))
        if cur and cur_slots + n > SUBGROUP_SLOT_LIMIT:
            batches.append(cur)
            cur, cur_slots = [], 0
        cur.append(entry)
        cur_slots += n
    if cur:
        batches.append(cur)
    return batches


def subgroup_name(group: str, idx: int) -> str:
    if idx >= 26:
        raise PlanError("组 %s 子批数 %d 超过 a–z 命名上限" % (group, idx + 1))
    return "%s%s" % (group, chr(ord("a") + idx))


def resolve_groups(spec: list[str], plan: dict) -> list[str]:
    """`--groups` 接受父组名（`cfx15`）、子批名（`cfx15a`）或旧合并名（`g4`）。"""
    out: list[str] = []
    for item in spec:
        names = (item,) + tuple(LEGACY_GROUPS.get(item, ()))
        for name in names:
            if name in plan["groups"]:
                parent = name
            elif name in plan["subgroups"]:
                parent = plan["subgroups"][name]["parent_group"]
            else:
                raise PlanError("未知分组 %r（可选 %s / 旧名 %s）"
                                % (item, sorted(plan["groups"]),
                                   sorted(LEGACY_GROUPS)))
            if parent not in out:
                out.append(parent)
    return out


def build_plan(rows: list[dict], causes: dict, matrix_path: Path) -> dict:
    plan_rows = []
    synthetic = []
    for idx, row in enumerate(rows, 1):
        rid = "R%04d" % idx
        points = expand_point(row)
        act = action_for(row)
        entry = {
            "row": rid,
            "cfxha": int(row["cfxha"]),
            "cfx": row["cfx"],
            "asm_cfx": CFX_NAME[int(row["cfxha"])],
            "cg": row["cg"],
            "rc": row["rc"],
            "regname": row["regname"],
            "access": row["access"],
            "class": row["class"],
            "arch": row["arch"],
            "reset": parse_reset(row["reset"]),
            "tiny": row["tiny"],
            "vast": row["vast"],
            "qemu_user": row["qemu_user"],
            "action": act,
            "readback_value": bool(act["readback"]
                                   and row["class"] in PLAIN_CLASSES),
            "points": [{"pid": "%s.P%d" % (rid, k), "cg": cg, "rc": rc}
                       for k, (cg, rc) in enumerate(points)],
        }
        plan_rows.append(entry)
    for ha in RESERVED_CFX_SAMPLES:
        rid = "X%02d" % ha
        synthetic.append({
            "row": rid,
            "cfxha": ha,
            "cfx": "reserved",
            "asm_cfx": "cfx%d" % ha,
            "cg": "0",
            "rc": "0",
            "regname": "reserved",
            "access": "CFXREG",
            "class": "reserved-cfxha",
            "arch": "reserved",
            "reset": None,
            "tiny": "reserved",
            "vast": "reserved",
            "qemu_user": "reserved",
            "action": {"read": True, "write": "zero", "readback": False},
            "readback_value": False,
            "points": [{"pid": "%s.P0" % rid, "cg": 0, "rc": 0}],
        })
    # 槽位按 action 派生（reserved 行 0 槽），再分配父组与签名子批。
    for entry in plan_rows + synthetic:
        entry["slot_fields"] = slot_fields(entry)
        entry["slots_per_point"] = len(entry["slot_fields"])
        entry["parent_group"] = group_of(entry)
        if entry["slots_per_point"] == 0:
            if entry["class"] != "reserved":
                raise PlanError("行 %s 无槽但不是 reserved" % entry["row"])
            pt = entry["points"][0]
            entry["reserved_check"] = {"cg": pt["cg"], "rc": pt["rc"]}
    entries_all = plan_rows + synthetic
    groups = {}
    subgroups = {}
    for name in list(GROUPS) + list(EXTRA_GROUPS):
        entries = [e for e in entries_all if e["parent_group"] == name]
        if not entries:
            raise PlanError("分组 %s 无行" % name)
        batches = split_subgroups(entries)
        slot_base = 0
        names = []
        for idx, batch in enumerate(batches):
            sg = subgroup_name(name, idx)
            bslot = 0
            for entry in batch:
                entry["group"] = sg
                entry["slot_base"] = bslot
                entry["slot_base_parent"] = slot_base + bslot
                bslot += len(entry["points"]) * entry["slots_per_point"]
            subgroups[sg] = {
                "parent_group": name,
                "rows": [e["row"] for e in batch],
                "points": sum(len(e["points"]) for e in batch),
                "slots": bslot,
                "slot_base": slot_base,
                "kind": "slots" if bslot else "reserved",
            }
            names.append(sg)
            slot_base += bslot
        groups[name] = {
            "cfxhas": sorted({e["cfxha"] for e in entries}),
            "rows": [e["row"] for e in entries],
            "points": sum(len(e["points"]) for e in entries),
            "slots": slot_base,
            "subgroups": names,
            "max_subgroup_slots": max(subgroups[s]["slots"] for s in names),
            "kind": "slots" if slot_base else "reserved",
        }
    return {
        "matrix": "tests/data/cfx/cfx-register-matrix.tsv",
        "matrix_md5": md5(matrix_path),
        "cause": {"CFXREG": causes["CFXREG"],
                  "CFXPERM": causes["CFXPERM"],
                  "ILLI": causes["ILLI"]},
        "subgroup_slot_limit": SUBGROUP_SLOT_LIMIT,
        "reserved_rows_per_subgroup": RESERVED_ROWS_PER_SUBGROUP,
        "groups": groups,
        "subgroups": subgroups,
        "rows": plan_rows + synthetic,
        "total_slots": sum(g["slots"] for g in groups.values()),
        "reserved_rows": sum(1 for e in entries_all
                             if e["class"] == "reserved"),
    }


def md5(path: Path) -> str:
    import hashlib
    return hashlib.md5(path.read_bytes()).hexdigest()


ASM_HEAD = """@@ 由 tools/testcases/integ/cfx3/gen_probe.py 生成，勿手改。
@@ 矩阵：tests/data/cfx/cfx-register-matrix.tsv（{matrix_md5}）
@@ 组 {parent} 子批 {group}；槽 {slot_base}..{slot_end}；{nrows} 行 / {npoints} 采样点 / {slots} 槽。
	.equ	SIG_SLOT, 8
	.equ	SIG_UNWRITTEN, 0xdeadbeef

	.macro	PREAD ha, cgv, rcv
	set.rb	rb5, LAND
	set.rb	rb6, 1f
	st.o	rb6, [rb5, 0]
	cfx2rd	\\ha, cg\\cgv, rc\\rcv, rd5
	jump	[rb0, 2f]
1:	jump	[rb0, 3f]
2:	st.o	rd0, [rb30, 0]
	st.o	rd5, [rb30, 8]
	add.si	rb30, 16
3:
	.endm

	.macro	PWRITE ha, cgv, rcv, val
	set.rb	rb5, LAND
	set.rb	rb6, 1f
	st.o	rb6, [rb5, 0]
	cfx2rc	\\ha, cg\\cgv, rc\\rcv, \\val
	jump	[rb0, 2f]
1:	jump	[rb0, 3f]
2:	st.o	rd0, [rb30, 0]
	st.o	\\val, [rb30, 8]
	add.si	rb30, 16
3:
	.endm

	.text
	.globl	_start
_start:
{prefill}
	@@ 归一化交付：power/hmon 两种入口都先经本块进入 cfx_hmon/hypv。
	set.rd	rd8, boot_entry
	cfx2rc	cfx_hmon, cg3, rc15, rd8
	set.rd	rd8, 3
	cfx2rc	cfx_hmon, cg3, rc14, rd8
	trap	cfx_hmon, 0

body:
"""

ASM_PREFILL = """	@@ 签名区预填未写哨兵。
	set.rb	rb30, SIG_BUF
	set.rd	rd20, SIG_UNWRITTEN
	set.rd	rd21, SIG_SLOTS
0:	st.o	rd20, [rb30, 0]
	add.si	rb30, 8
	add.si	rd21, -1
	br.nz	{rd21}?, [rb0, 0b]
	set.rb	rb30, SIG_BUF
"""

ASM_DUMP = """	@@ 签名流整段输出（SYS_WRITE，失败逐字节回退）。
	set.rb	rb16, EXITB
	set.rd	rd20, 1
	st.o	rd20, [rb16, 0]
	set.rd	rd20, SIG_BUF
	st.o	rd20, [rb16, 8]
	set.rd	rd20, SIG_SLOT * SIG_SLOTS
	st.o	rd20, [rb16, 16]
	set.zw	rd16, wp0, 5
	trap	cfx_hmon, 0x3FF05
	br.z	{rd8}?, [rb0, __dump_done]
	set.rb	rb16, SIG_BUF
	set.zw	rd16, wp0, 3
	set.rd	rd17, SIG_SLOT * SIG_SLOTS
__dump_loop:
	trap	cfx_hmon, 0x3FF03
	add.si	rb16, 1
	add.si	rd17, -1
	br.nz	{rd17}?, [rb0, __dump_loop]
__dump_done:
"""

ASM_TAIL_REST = """
@@ 运行期入口：任何同步异常落在 cfx_hmon cg4，记录后回落到本点的 landing。
fault_entry:
	set.rb	rb5, LAND
	ld.o	rd6, [rb5, 0]
	cfx2rd	cfx_hmon, cg4, rc4, rd7
	st.o	rd7, [rb30, 0]
	st.o	rd0, [rb30, 8]
	add.si	rb30, 16
	set.rd	rd8, 3
	cfx2rc	cfx_hmon, cg5, rc0, rd8
	cfx2rc	cfx_hmon, cg5, rc1, rd8
	cfx2rc	cfx_hmon, cg5, rc2, rd6
	escape	cfx_hmon

@@ 交付归一化入口：装好 fault_entry，再以 cfx_hmon/hypv 返回 body。
boot_entry:
	set.rd	rd8, fault_entry
	cfx2rc	cfx_hmon, cg3, rc15, rd8
	set.rd	rd8, 3
	cfx2rc	cfx_hmon, cg5, rc0, rd8
	cfx2rc	cfx_hmon, cg5, rc1, rd8
	set.rd	rd8, body
	cfx2rc	cfx_hmon, cg5, rc2, rd8
	escape	cfx_hmon
"""

ASM_EXIT = """	@@ SYS_EXIT(0)（参数块 {ADP_Stopped_ApplicationExit, 0}）。
	set.rb	rb16, EXITB
	set.rd	rd20, 0x20026
	st.o	rd20, [rb16, 0]
	st.o	rd0, [rb16, 8]
	set.zw	rd16, wp0, 0x18
	trap	cfx_hmon, 0x3FF18
	swym	0
"""

# reserved 组：不占签名槽，逐行读/写各一次，cause ≠ CFXREG ⇒ 打印定位行并
# 以专用退出码 `0xE1 | 行号低位` 结束；全部符合 ⇒ 打印 `RESERVED OK n=<k>`。
ASM_RESERVED_HEAD = """
	@@ reserved 行：读/写各一次，期望 CFXREG（不写签名槽）。消息先在 MSGBUF
	@@ 里物化再用 semihosting 输出（QEMU Vast 的 SYS_WRITE(handle 1) 不可用，
	@@ 故统一走逐字节回落；也不从镜像地址读串，避免引擎间地址空间差异）。
	set.rd	rd9, CFXREG
	set.rb	rb15, MSGBUF

	.macro	PUTBUF ln
	set.rb	rb16, EXITB
	set.rd	rd20, 1
	st.o	rd20, [rb16, 0]
	set.rd	rd20, MSGBUF
	st.o	rd20, [rb16, 8]
	set.rd	rd20, \\ln
	st.o	rd20, [rb16, 16]
	set.zw	rd16, wp0, 5
	trap	cfx_hmon, 0x3FF05
	br.z	{rd8}?, [rb0, 8f]
	set.rb	rb16, MSGBUF
	set.rd	rd17, \\ln
7:	set.zw	rd16, wp0, 3
	trap	cfx_hmon, 0x3FF03
	add.si	rb16, 1
	add.si	rd17, -1
	br.nz	{rd17}?, [rb0, 7b]
8:
	.endm
"""

ASM_RESERVED_TAIL = """
@@ reserved 失败例程：rd7=实测 cause、rd12=退出码；行号串已在冷路径写进
@@ MSGBUF，cause 串按 rd7 选一组半字写到 MSGBUF+@@CAUSE_OFF@@。
res_fail:
@@OTHER_STORES@@
	set.rd	rd9, 0
	br.eq	{rd7, rd9}, [rb0, res_cause_ok]
	set.rd	rd9, CFXREG
	br.eq	{rd7, rd9}, [rb0, res_cause_cfxreg]
	set.rd	rd9, CFXPERM
	br.eq	{rd7, rd9}, [rb0, res_cause_cfxperm]
	set.rd	rd9, ILLI
	br.eq	{rd7, rd9}, [rb0, res_cause_illi]
	jump	[rb0, res_fail_print]
res_cause_ok:
@@OK_STORES@@
	jump	[rb0, res_fail_print]
res_cause_cfxreg:
@@CFXREG_STORES@@
	jump	[rb0, res_fail_print]
res_cause_cfxperm:
@@CFXPERM_STORES@@
	jump	[rb0, res_fail_print]
res_cause_illi:
@@ILLI_STORES@@
res_fail_print:
	PUTBUF	@@FAIL_LEN@@
	set.rb	rb16, EXITB
	set.rd	rd20, 0x20026
	st.o	rd20, [rb16, 0]
	st.o	rd12, [rb16, 8]
	set.zw	rd16, wp0, 0x18
	trap	cfx_hmon, 0x3FF18
	swym	0

@@ 运行期入口：任何同步异常落在 cfx_hmon cg4，记录后回落到本点的 landing。
fault_entry:
	set.rb	rb5, LAND
	ld.o	rd6, [rb5, 0]
	cfx2rd	cfx_hmon, cg4, rc4, rd7
	st.o	rd7, [rb30, 0]
	st.o	rd0, [rb30, 8]
	add.si	rb30, 16
	set.rd	rd8, 3
	cfx2rc	cfx_hmon, cg5, rc0, rd8
	cfx2rc	cfx_hmon, cg5, rc1, rd8
	cfx2rc	cfx_hmon, cg5, rc2, rd6
	escape	cfx_hmon

@@ 交付归一化入口：装好 fault_entry，再以 cfx_hmon/hypv 返回 body。
boot_entry:
	set.rd	rd8, fault_entry
	cfx2rc	cfx_hmon, cg3, rc15, rd8
	set.rd	rd8, 3
	cfx2rc	cfx_hmon, cg5, rc0, rd8
	cfx2rc	cfx_hmon, cg5, rc1, rd8
	set.rd	rd8, body
	cfx2rc	cfx_hmon, cg5, rc2, rd8
	escape	cfx_hmon
"""

# reserved 消息（MSGBUF 内物化，39 B）：
#   "RESERVED FAIL row=" (0..17) + 行号5字符+空格 (18..23) + "cause=" (24..29)
#   + cause 8 字符 (30..37) + "\n" (38)
RES_PREFIX = "RESERVED FAIL row="
RES_MSG_ID_OFF = len(RES_PREFIX)
RES_CAUSE_LABEL_OFF = RES_MSG_ID_OFF + 6
RES_CAUSES = {
    "ok": "ok      ",
    "CFXREG": "CFXREG  ",
    "CFXPERM": "CFXPERM ",
    "ILLI": "ILLI    ",
    "other": "other   ",
}
RES_FAIL_LEN = RES_CAUSE_LABEL_OFF + len("cause=") + 8 + 1


def _stores(text: str, off: int) -> list[str]:
    """把 ASCII 文本按 2 字节半字槽位写进 MSGBUF（st.w，字节偏移）。"""
    raw = text.encode("ascii")
    if len(raw) % 2:
        raise PlanError("reserved 消息片段须为偶数长度：%r" % text)
    out = []
    for i in range(0, len(raw), 2):
        word = int.from_bytes(raw[i:i + 2], "big")
        out.append("\tset.rd\trd20, %#06x" % word)
        out.append("\tst.w\trd20, [rb15, %d]" % (off + i))
    return out


def emit_group(plan: dict, group: str, out_dir: Path) -> Path:
    """生成一个占槽子批的探针源（`group` 是子批名，如 `cfx15a`）。

    行按 plan 的行序输出（= 矩阵行序），与 `slot_base` 的分配顺序一致；
    宿主把同组的子批签名流按 `slot_base` 顺序拼接即可还原整组槽序。
    """
    sub = plan["subgroups"][group]
    parent = sub["parent_group"]
    entries = [r for r in plan["rows"] if r["group"] == group]
    lines = [ASM_HEAD.format(
        matrix_md5=plan["matrix_md5"], parent=parent, group=group,
        slot_base=sub["slot_base"],
        slot_end=sub["slot_base"] + sub["slots"] - 1,
        nrows=len(entries),
        npoints=sum(len(r["points"]) for r in entries),
        slots=sub["slots"], prefill=ASM_PREFILL)]
    for row in entries:
        for pt in row["points"]:
            lines.append("\t@@ %s %s cg%s rc%s %s"
                         % (row["row"], row["cfx"], pt["cg"], pt["rc"],
                            row["regname"]))
            lines.append("\tPREAD\t%s, %d, %d"
                         % (row["asm_cfx"], pt["cg"], pt["rc"]))
            val = "rd5" if row["action"]["write"] == "same" else "rd0"
            lines.append("\tPWRITE\t%s, %d, %d, %s"
                         % (row["asm_cfx"], pt["cg"], pt["rc"], val))
            if row["action"]["readback"]:
                lines.append("\tPREAD\t%s, %d, %d"
                             % (row["asm_cfx"], pt["cg"], pt["rc"]))
    lines.append(ASM_DUMP)
    lines.append(ASM_EXIT + ASM_TAIL_REST)
    path = out_dir / ("probe_%s.S" % group)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def emit_reserved_group(plan: dict, group: str, out_dir: Path) -> Path:
    """生成一个 reserved 子批的探针源（不占签名槽，逐行判 `CFXREG`）。"""
    sub = plan["subgroups"][group]
    parent = sub["parent_group"]
    entries = [r for r in plan["rows"] if r["group"] == group]
    ok_msg = "RESERVED OK n=%d \n" % len(entries)
    lines = [ASM_HEAD.format(
        matrix_md5=plan["matrix_md5"], parent=parent, group=group,
        slot_base=0, slot_end=0, nrows=len(entries), npoints=len(entries),
        slots=0, prefill="") + ASM_RESERVED_HEAD]
    # 固定部分：前缀、"cause="、换行（每个子批写一次）。
    lines += _stores(RES_PREFIX, 0)
    lines += _stores("cause=", RES_CAUSE_LABEL_OFF)
    lines += _stores("\n\0", RES_CAUSE_LABEL_OFF + len("cause=") + 8 - 1 + 1)
    for row in entries:
        ck = row["reserved_check"]
        lines.append("\t@@ %s %s cg%s rc%s reserved（读/写各一次，期望 CFXREG）"
                     % (row["row"], row["cfx"], ck["cg"], ck["rc"]))
        lines.append("\tset.rb\trb30, SCRATCH")
        lines.append("\tPREAD\t%s, %d, %d"
                     % (row["asm_cfx"], ck["cg"], ck["rc"]))
        lines.append("\tld.o\trd7, [rb30, -16]")
        lines.append("\tbr.ne\t{rd7, rd9}, [rb0, resf_%s]" % row["row"])
        lines.append("\tPWRITE\t%s, %d, %d, rd0"
                     % (row["asm_cfx"], ck["cg"], ck["rc"]))
        lines.append("\tld.o\trd7, [rb30, -16]")
        lines.append("\tbr.ne\t{rd7, rd9}, [rb0, resf_%s]" % row["row"])
    # 全部符合：打印本子批行数。
    lines += _stores(ok_msg, 0)
    lines.append("\tPUTBUF\t%d" % len(ok_msg))
    lines.append(ASM_EXIT)
    # 失败例程（cause 选择）与交付归一化入口。
    cause_stores = {}
    for name, text in RES_CAUSES.items():
        cause_stores[name] = "\n".join(
            _stores(text, RES_CAUSE_LABEL_OFF + len("cause=")))
    tail = ASM_RESERVED_TAIL
    for name, text in (("OTHER", "other"), ("OK", "ok"), ("CFXREG", "CFXREG"),
                       ("CFXPERM", "CFXPERM"), ("ILLI", "ILLI")):
        tail = tail.replace("@@%s_STORES@@" % name, cause_stores[text])
    tail = tail.replace("@@CAUSE_OFF@@",
                        str(RES_CAUSE_LABEL_OFF + len("cause=")))
    tail = tail.replace("@@FAIL_LEN@@", str(RES_FAIL_LEN))
    lines.append(tail)
    # 冷路径：行号串 + 专用退出码。
    lines.append("\t@@ reserved 失败定位（冷路径）：行号串 + 专用退出码 0xE1|行号低位")
    for seq, row in enumerate(entries):
        lines.append("resf_%s:" % row["row"])
        lines += _stores((row["row"] + "      ")[:5] + " ", RES_MSG_ID_OFF)
        lines.append("\tset.rd\trd12, %#x" % (0xE1 | (seq & 0x1F)))
        lines.append("\tjump\t[rb0, res_fail]")
    path = out_dir / ("probe_%s.S" % group)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


LDS = {
    # QEMU/gem5 的 Vast 内核 flat bin 装入 PA 0x10_0000（machine_profile.entry）。
    "vast-qemu": """ENTRY(_start)
PHDRS { image PT_LOAD FLAGS(7); }
SECTIONS {
  . = 0x100000;
  .text : { *(.text*) } : image
  /DISCARD/ : { *(.note.GNU-stack) *(.comment) }
}
""",
    # chipyard RTL 的 +loadmem 按运行模式窗口装载：H 态入口 = hmon SRAM
    # base+0x2000（spec/Kaiwu；代码窗口 40 KiB 到 base+0xC000）。
    "vast-rtl": """ENTRY(_start)
PHDRS { image PT_LOAD FLAGS(7); }
SECTIONS {
  . = 0x0fff00002000;
  .text : { *(.text*) } : image
  ASSERT(SIZEOF(.text) <= 0xA000, "vast-rtl: 代码越过 40 KiB 窗口")
  /DISCARD/ : { *(.note.GNU-stack) *(.comment) }
}
""",
    "tiny": """ENTRY(_start)
PHDRS { image PT_LOAD FLAGS(7); }
SECTIONS {
  . = 0xffffff002000;
  .text : { *(.text*) } : image
  /DISCARD/ : { *(.note.GNU-stack) *(.comment) }
}
""",
}


def check_plan(matrix: Path, causes: dict, rows: list[dict], plan: dict) -> int:
    """`--check`：打印每组/子批槽数与现场统计，校验 ≤240 槽且可重复。"""
    limit = plan["subgroup_slot_limit"]
    problems = []
    for name, g in plan["groups"].items():
        parts = []
        for sg in g["subgroups"]:
            sub = plan["subgroups"][sg]
            if sub["slots"]:
                parts.append("%s %d-%d(%d)"
                             % (sg, sub["slot_base"],
                                sub["slot_base"] + sub["slots"] - 1,
                                sub["slots"]))
            else:
                parts.append("%s（不占槽）" % sg)
            if sub["slots"] > limit:
                problems.append("%s 子批 %s %d 槽 > %d"
                                % (name, sg, sub["slots"], limit))
            if g["kind"] == "slots" and sub["slots"] <= 0:
                problems.append("%s 子批 %s 空" % (name, sg))
            if g["kind"] == "reserved" and sub["slots"] != 0:
                problems.append("%s（reserved）子批 %s 占了 %d 槽"
                                % (name, sg, sub["slots"]))
        print("%-11s cfxha=%-14s rows=%3d points=%3d slots=%5d sub=%d  %s"
              % (name, ",".join(str(h) for h in g["cfxhas"]),
                 len(g["rows"]), g["points"], g["slots"],
                 len(g["subgroups"]), " ".join(parts)))
    # 覆盖自检：每行恰好进一个子批，行/槽数与父组一致，reserved 行零槽。
    seen = {}
    for entry in plan["rows"]:
        seen.setdefault(entry["row"], []).append(entry["group"])
        if entry["class"] == "reserved" and entry["slots_per_point"] != 0:
            problems.append("reserved 行 %s 占了槽" % entry["row"])
    for rid, gs in seen.items():
        if len(gs) != 1:
            problems.append("行 %s 进了 %d 个子批" % (rid, len(gs)))
    for name, g in plan["groups"].items():
        sg_slots = sum(plan["subgroups"][s]["slots"] for s in g["subgroups"])
        sg_rows = sum(len(plan["subgroups"][s]["rows"]) for s in g["subgroups"])
        if sg_slots != g["slots"] or sg_rows != len(g["rows"]):
            problems.append("%s 子批合计 %d 槽/%d 行 ≠ 组 %d 槽/%d 行"
                            % (name, sg_slots, sg_rows, g["slots"],
                               len(g["rows"])))
    # 确定性：同一矩阵重新生成，子批划分与槽序逐字节相同。
    plan2 = build_plan(load_rows(matrix), causes, matrix)
    canon = lambda p: json.dumps(  # noqa: E731
        {sg: [v["slot_base"], v["slots"], v["rows"]]
         for sg, v in sorted(p["subgroups"].items())}, sort_keys=True)
    deterministic = canon(plan) == canon(plan2)
    if not deterministic:
        problems.append("两次生成的子批划分/槽序不一致")
    slotted = [s["slots"] for s in plan["subgroups"].values() if s["slots"]]
    max_slots = max(slotted) if slotted else 0
    print("gen_probe: check groups=%d subgroups=%d rows=%d total_slots=%d "
          "reserved_rows=%d"
          % (len(plan["groups"]), len(plan["subgroups"]), len(plan["rows"]),
             plan["total_slots"], plan["reserved_rows"]))
    print("gen_probe: max_subgroup_slots=%d limit=%d deterministic=%s"
          % (max_slots, limit, "yes" if deterministic else "no"))
    if problems:
        for p in problems:
            print("gen_probe: FAIL: %s" % p, file=sys.stderr)
        return 1
    print("gen_probe: PASS rows=%d subgroups=%d max_slots=%d<=%d "
          "reserved_slots=0"
          % (len(plan["rows"]), len(plan["subgroups"]), max_slots, limit))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out-dir", required=False)
    ap.add_argument("--matrix", default=str(DEFAULT_MATRIX))
    ap.add_argument("--check", action="store_true",
                    help="校验分组/子批（≤240 槽）并打印现场统计")
    ap.add_argument("--self-check", action="store_true")
    ap.add_argument("--list", action="store_true")
    args = ap.parse_args(argv)
    matrix = Path(args.matrix)
    try:
        rows = load_rows(matrix)
        causes = read_contract_causes(CONTRACT_SEE)
        counts = validate_partition(rows, causes)
        plan = build_plan(rows, causes, matrix)
    except PlanError as exc:
        print("gen_probe: FAIL: %s" % exc, file=sys.stderr)
        return 1
    if args.check:
        return check_plan(matrix, causes, rows, plan)
    if args.self_check:
        print("gen_probe: PASS rows=%d cfx=%d slots=%d reserved=%d"
              % (len(rows), len(counts), plan["total_slots"],
                 plan["reserved_rows"]))
        return 0
    if args.list:
        for name, g in plan["groups"].items():
            print("%s cfxha=%s rows=%d points=%d slots=%d subgroups=%s"
                  % (name, g["cfxhas"], len(g["rows"]), g["points"],
                     g["slots"], ",".join(g["subgroups"])))
        return 0
    if not args.out_dir:
        ap.error("--out-dir 必填（或 --check/--self-check/--list）")
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "plan.json").write_text(
        json.dumps(plan, ensure_ascii=False, indent=1), encoding="utf-8")
    for machine, text in LDS.items():
        (out / ("%s.lds" % machine)).write_text(text, encoding="utf-8")
    for group, sub in plan["subgroups"].items():
        if sub["kind"] == "reserved":
            emit_reserved_group(plan, group, out)
        else:
            emit_group(plan, group, out)
    print("gen_probe: PASS rows=%d slots=%d subgroups=%d reserved=%d"
          % (len(plan["rows"]), plan["total_slots"], len(plan["subgroups"]),
             plan["reserved_rows"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""gen_probe.py — 从 M20 cfx 覆盖矩阵生成三方一致性探针（`m20-integ-002`）。

输入（只读，期望值不来自引擎实现）：
  * `tests/data/cfx/cfx-register-matrix.tsv`（`m20-integ-001` 的 753 行矩阵）
  * `.tao/contracts/contract-see.md` §6.1（`CFXREG`/`CFXPERM`/`ILLI` 编码）

输出（写到 `--out-dir`，不进仓库）：
  * `plan.json`：每行/每个采样点的期望与签名槽位；
  * `probe_g<N>.S`：DADAO 汇编探针（同一份源码经 `--defsym` 适配 Tiny/Vast）；
  * 分区覆盖自检（每个非 reserved cfx 的 64×64 格恰好一行）。

采样口径：矩阵一行覆盖一个 cg/rc 集合；探针对该行的每个 cg 端点 × rc 端点
各采一点（区间行取首尾，数组行取首尾元素），行级判定 = 该行所有采样点一致。
矩阵本身仍是唯一期望源（`access`/`reset`/`arch` 与平台列原样使用）。

用法：
  python3 tools/integ/cfx3/gen_probe.py --out-dir DIR [--matrix PATH]
      [--self-check] [--list]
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
REPO = HERE.parents[3]
DEFAULT_MATRIX = REPO / "tests/data/cfx/cfx-register-matrix.tsv"
CONTRACT_SEE = REPO / ".tao/contracts/contract-see.md"

# cfxha -> (汇编名, 机器分组, 是否架构定义)
CFX_NAME = {
    0: "cfx_umon", 1: "cfx_jmon", 2: "cfx_smon", 3: "cfx_hmon",
    4: "cfx_ptw", 5: "cfx_cache", 15: "cfx_hart", 32: "cfx_pmem",
    61: "cfx_uart", 62: "cfx_time", 63: "cfx_power",
}
# 生成镜像分组（控制单镜像 ≤ 64 KiB 代码窗口；同时缩短 RTL 单次仿真）。
GROUPS = {
    "g0": (0, 1),
    "g1": (2, 3),
    "g2": (4,),
    "g3": (5,),
    "g4": (15,),
    "g5": (32, 61),
    "g6": (62, 63),
    "g7": (6, 16, 33, 35, 60),
}
# reserved cfxha 的代表采样（DADAO-12 §1：6-14、16-31、33-34、35-60）。
RESERVED_CFX_SAMPLES = (6, 16, 33, 35, 60)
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
# Kaiwu-Tiny 的平台约定复位/保存值（`spec/Kaiwu §2`/§4.4），覆盖矩阵里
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
    # 分配镜像分组与签名槽位：每点 6 槽（read st/val、write st/val、rb st/val）。
    groups = {name: {"cfxhas": list(hs), "rows": [], "slots": 0}
              for name, hs in GROUPS.items()}
    gslot = {name: 0 for name in GROUPS}
    for entry in plan_rows + synthetic:
        target = "g7" if entry["arch"] == "reserved" and entry["cfx"] == "reserved" else None
        if target is None:
            for name, hs in GROUPS.items():
                if entry["cfxha"] in hs:
                    target = name
                    break
        if target is None:
            raise PlanError("cfxha %d 不属于任何镜像分组" % entry["cfxha"])
        entry["group"] = target
        entry["slot_base"] = gslot[target]
        groups[target]["rows"].append(entry["row"])
        n = len(entry["points"]) * 6
        groups[target]["slots"] += n
        gslot[target] += n
    return {
        "matrix": "tests/data/cfx/cfx-register-matrix.tsv",
        "matrix_md5": md5(matrix_path),
        "cause": {"CFXREG": causes["CFXREG"],
                  "CFXPERM": causes["CFXPERM"],
                  "ILLI": causes["ILLI"]},
        "groups": groups,
        "rows": plan_rows + synthetic,
        "total_slots": sum(g["slots"] for g in groups.values()),
    }


def md5(path: Path) -> str:
    import hashlib
    return hashlib.md5(path.read_bytes()).hexdigest()


ASM_HEAD = """@@ 由 tools/integ/cfx3/gen_probe.py 生成，勿手改。
@@ 矩阵：tests/data/cfx/cfx-register-matrix.tsv（{matrix_md5}）
@@ 分组 {group}；{nrows} 行 / {npoints} 采样点 / {slots} 槽。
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
	@@ 签名区预填未写哨兵。
	set.rb	rb30, SIG_BUF
	set.rd	rd20, SIG_UNWRITTEN
	set.rd	rd21, SIG_SLOTS
0:	st.o	rd20, [rb30, 0]
	add.si	rb30, 8
	add.si	rd21, -1
	br.nz	{{rd21}}?, [rb0, 0b]
	set.rb	rb30, SIG_BUF

	@@ 归一化交付：power/hmon 两种入口都先经本块进入 cfx_hmon/hypv。
	set.rd	rd8, boot_entry
	cfx2rc	cfx_hmon, cg3, rc15, rd8
	set.rd	rd8, 3
	cfx2rc	cfx_hmon, cg3, rc14, rd8
	trap	cfx_hmon, 0

body:
"""

ASM_TAIL = """
	@@ 签名流整段输出（SYS_WRITE，失败逐字节回退）。
	set.rb	rb16, EXITB
	set.rd	rd20, 1
	st.o	rd20, [rb16, 0]
	set.rd	rd20, SIG_BUF
	st.o	rd20, [rb16, 8]
	set.rd	rd20, SIG_SLOT * SIG_SLOTS
	st.o	rd20, [rb16, 16]
	set.zw	rd16, wp0, 5
	trap	cfx0, 0x3FF05
	br.z	{rd8}?, [rb0, __dump_done]
	set.rb	rb16, SIG_BUF
	set.zw	rd16, wp0, 3
	set.rd	rd17, SIG_SLOT * SIG_SLOTS
__dump_loop:
	trap	cfx0, 0x3FF03
	add.si	rb16, 1
	add.si	rd17, -1
	br.nz	{rd17}?, [rb0, __dump_loop]
__dump_done:
	@@ SYS_EXIT(0)（参数块 {ADP_Stopped_ApplicationExit, 0}）。
	set.rb	rb16, EXITB
	set.rd	rd20, 0x20026
	st.o	rd20, [rb16, 0]
	st.o	rd0, [rb16, 8]
	set.zw	rd16, wp0, 0x18
	trap	cfx0, 0x3FF18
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


def emit_group(plan: dict, group: str, out_dir: Path) -> Path:
    entries = [r for r in plan["rows"] if r["group"] == group]
    lines = [ASM_HEAD.format(
        matrix_md5=plan["matrix_md5"], group=group,
        nrows=len(entries),
        npoints=sum(len(r["points"]) for r in entries),
        slots=plan["groups"][group]["slots"])]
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
            # 固定每点 6 槽：无回读语义的行也执行第三次读，槽位由 host 判「不适用」。
            lines.append("\tPREAD\t%s, %d, %d"
                         % (row["asm_cfx"], pt["cg"], pt["rc"]))
    lines.append(ASM_TAIL)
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
    # base+0x2000（spec/Kaiwu §1.1；代码窗口 40 KiB 到 base+0xC000）。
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


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out-dir", required=False)
    ap.add_argument("--matrix", default=str(DEFAULT_MATRIX))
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
    if args.self_check:
        print("gen_probe: PASS rows=%d cfx=%d slots=%d"
              % (len(rows), len(counts), plan["total_slots"]))
        return 0
    if args.list:
        for name, g in plan["groups"].items():
            print("%s cfxha=%s rows=%d slots=%d"
                  % (name, g["cfxhas"], len(g["rows"]), g["slots"]))
        return 0
    if not args.out_dir:
        ap.error("--out-dir 必填（或 --self-check/--list）")
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "plan.json").write_text(
        json.dumps(plan, ensure_ascii=False, indent=1), encoding="utf-8")
    for machine, text in LDS.items():
        (out / ("%s.lds" % machine)).write_text(text, encoding="utf-8")
    for group in GROUPS:
        emit_group(plan, group, out)
    print("gen_probe: PASS rows=%d slots=%d"
          % (len(plan["rows"]), plan["total_slots"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

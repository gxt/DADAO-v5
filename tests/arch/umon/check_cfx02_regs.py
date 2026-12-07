#!/usr/bin/env python3
"""`tests/arch/umon/check_cfx02_regs.py` — cfx0/cfx2 寄存器面 + 两轴权限
RTL 探针判据（`m16-chipyard-019`，布局按 `ADR-0065`/`ADR-0066` 重派生）。

判据**不保存**寄存器复位值/位域/cfx 编号：每次运行现场从

  * `spec/DADAO-12-SEE-主管系统运行环境.md`（§3.4–§3.8：cg4 同步现场
    rc0–rc5、cg5 出口意图 rc0–rc3、cg6 十六块空间描述、cg7 配置/计数与
    scratch 窗口、`cg0`–`cg3 rc14/rc15` 模式行；cfx0 无 42 位内部空间）；
  * `spec/Kaiwu-测试机运行环境.md`（smon 64 KiB SRAM 的 cfxha/基址/大小）；
  * `.tao/contracts/contract-see.md`（四类同步 mask 初值、monitor
    `cg15 rc2` 异步来源掩码初值全 1、`cg3 rc12` `cg_reg_deleg` 复位与
    bit3、`CFXREG` 位号）解析；

再构造期望记录。探针只把实测值 `__REC` 进结果缓冲，因此判据与 RTL 不共享
任何期望常量（`AGENTS.md`「Independent oracle」）。

记录顺序 = `tests/arch/umon/cfx02_regs.S` 的 `__REC` 顺序：
  cfx0 A 模式行（cg14/cg15）/ B 四 mask 独立 / C cg3 rc12
        D cg4 现场 + cg5 出口意图 + cg7 配置/scratch + cg15 rc2
        E cg6 十六块空间（全 exists=0）
        G 八个 CFXREG（保留 rc / 写 HW-RO / 写 cg6 RO）
  cfx2 F cg3·cg0·cg7·cg15·cg6 空间 / G' 四个 CFXREG

`scratch_regs_num`（cg7 rc6）是规范允许 2..16 的实现自选值，探针只读回它；
判据做 `range` 校验。scratch 读写窗口取规范的最顶两端 rc63/rc62（N=2 即覆盖）。

用法：
  check_cfx02_regs.py --stream FILE [--root DIR]
  check_cfx02_regs.py --self-test [--root DIR]
  check_cfx02_regs.py --expected [--root DIR]
退出码：0 通过；1 判据失败；2 用法/合约解析错误。
"""
from __future__ import annotations

import argparse
import pathlib
import re
import struct
import sys

PATTERN64 = 0x123456789ABCDEF0
VECTOR_WRITE = 0x123456789ABCDEFF
VECTOR_READ = 0x000056789ABCDEFC  # VA 48; [63:48] do not exist and read 0
                                 # (m19-chipyard-050: narrow RW fields truncate)
SCRATCH1 = 0x0F1E2D3C4B5A6978
ONES64 = 0xFFFFFFFFFFFFFFFF


def _read(path: pathlib.Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except OSError as exc:
        raise SystemExit("check_cfx02_regs: cannot read %s: %s" % (path, exc))


def _need(pattern: str, text: str, what: str, flags=0):
    m = re.search(pattern, text, flags)
    if not m:
        raise SystemExit("check_cfx02_regs: %s not found" % what)
    return m


def parse(root: pathlib.Path) -> dict:
    see_spec = _read(root / "spec" / "DADAO-12-SEE-主管系统运行环境.md")
    kaiwu = _read(root / "spec" / "Kaiwu-测试机运行环境.md")
    see = _read(root / ".tao" / "contracts" / "contract-see.md")

    # cfx0 umon: no 42-bit internal space (`DADAO-12` §2.1).
    _need(r"`cfx0`（umon）没有 42 位内部空间", see_spec,
          "DADAO-12 cfx0 no-space sentence")
    umon_id = 0

    # cfx2 smon row in the machine spec carries number, base and size.
    m = _need(r"\|\s*\*\*smon SRAM\*\*\s*\|\s*`0x([0-9a-fA-F_]+)`\s*\|\s*"
              r"(\d+)\s*KiB\s*\|\s*(\d+)\s*/\s*`smon`", kaiwu,
              "Kaiwu smon SRAM row")
    smon_base = int(m.group(1).replace("_", ""), 16)
    smon_size = int(m.group(2)) << 10
    smon_id = int(m.group(3))
    if smon_id != 2:
        raise SystemExit("check_cfx02_regs: smon is cfx%s, expected 2" % smon_id)

    # Four sync masks (ordinary cfx) and the all-ones async mask (`contract-see`).
    m = _need(r"四类同步 mask 初值：power 与普通 cfx `0x([0-9a-fA-F_]+)`",
              see, "contract-see mask reset")
    mask_reset = int(m.group(1).replace("_", ""), 16)
    _need(r"`cfx0`–`cfx3` 的 `cg15 rc2`（异步来源掩码）初值全 1", see,
          "contract-see all-ones cg15 rc2 async mask")
    _need(r"`cg0`–`cg3 rc4` 不定义（保留）", see,
          "contract-see rc4 reserved")

    # cg_reg_deleg: reset all ones, bit3 hardware-fixed 1.
    _need(r"`cfx_⟨cfxname⟩_hypv_cg_reg_deleg`（`cg3 rc12`，复位全 1、RW）", see,
          "contract-see cg_reg_deleg reset")
    _need(r"`bit3` 硬件固定 1", see, "contract-see cg_reg_deleg bit3")

    # cg5 rc2 resets all ones (fail-safe) (`DADAO-12` §3.6).
    _need(r"复位全 1（fail-safe，默认屏蔽所有异步源）", see_spec,
          "DADAO-12 cg5 rc2 all-ones reset")

    # excp_vector write drops the low two bits (`DADAO-12` §3.4).
    _need(r"写入忽略低 2 位", see_spec, "DADAO-12 vector low-bit drop")

    # cg6 desc/attr bits (`DADAO-12` §3.7).
    _need(r"`bit0 = exists`.*?`bit1 = SRAM`", see_spec,
          "DADAO-12 desc bits", re.S)
    desc = (1 << 0) | (1 << 1)
    _need(r"`bit0 = R`、`bit1 = W`、`bit2 = X`", see_spec,
          "DADAO-12 attr bits")
    attr = (1 << 0) | (1 << 1) | (1 << 2)

    # cg7: 16 space blocks, scratch count range 2..16 and top-down window.
    m = _need(r"空间块编号 `i = 0\.\.(\d+)`", see_spec,
              "DADAO-12 cg6 block count")
    blocks = int(m.group(1)) + 1
    m = _need(r"范围 \*\*(\d+)\.\.(\d+)\*\*", see_spec,
              "DADAO-12 scratch range 2..16")
    scratch_range = (int(m.group(1)), int(m.group(2)))
    m = _need(r"N=2\s*⇒\s*`rc(\d+)`/`rc(\d+)`", see_spec,
              "DADAO-12 scratch window top rc")
    scratch_hi = int(m.group(1))
    scratch_lo = int(m.group(2))

    # Initial-value cell of the register table row (cg, rc) (`DADAO-12` §3).
    def row_reset(cg: int, rc: int) -> int:
        m = _need(r"^\|\s*%d\s*\|\s*%d\s*\|[^|\n]*\|[^|\n]*\|"
                  r"\s*([^|\n]*?)\s*\|" % (cg, rc), see_spec,
                  "DADAO-12 cg%d rc%d initial value" % (cg, rc),
                  re.M)
        cell = m.group(1)
        if "全 1" in cell or "全1" in cell:
            return ONES64
        h = re.search(r"0x([0-9a-fA-F_]+)", cell)
        if h:
            return int(h.group(1).replace("_", ""), 16)
        d = re.match(r"(\d+)", cell)
        if d:
            return int(d.group(1))
        raise SystemExit("check_cfx02_regs: cg%d rc%d initial value "
                         "is not numeric: %r" % (cg, rc, cell))

    # switch_run_mode / excp_vector now live at rc14 / rc15 (§3.1–§3.4).
    switch = {cg: row_reset(cg, 14) for cg in (0, 1, 2, 3)}
    vector_reset = row_reset(2, 15)

    # Cause bits (`contract-see`).
    m = _need(r"\|\s*`1 << (\d+)`\s*\|\s*`CFXREG`", see, "contract-see CFXREG bit")
    cfxreg_bit = int(m.group(1))

    return {
        "umon": umon_id,
        "smon": smon_id,
        "smon_base": smon_base,
        "smon_size": smon_size,
        "mask_reset": mask_reset,
        "ones": ONES64,
        "switch": switch,
        "vector_reset": vector_reset,
        "desc": desc,
        "attr": attr,
        "blocks": blocks,
        "scratch_range": scratch_range,
        "scratch_hi": scratch_hi,
        "scratch_lo": scratch_lo,
        "reset4": {rc: row_reset(4, rc) for rc in range(6)},
        "reset5": {rc: row_reset(5, rc) for rc in range(4)},
        "reset7": {rc: row_reset(7, rc) for rc in range(2, 7)},
        "cfxreg": 1 << cfxreg_bit,
    }


def expected_records(root: pathlib.Path) -> list:
    c = parse(root)
    mask = c["mask_reset"]
    ones = c["ones"]
    umon = c["umon"]
    smon = c["smon"]
    smon_start = c["smon_base"] - (smon << 42)
    cfxreg = c["cfxreg"]
    sw = c["switch"]
    r4 = c["reset4"]
    r5 = c["reset5"]
    r7 = c["reset7"]
    rng = c["scratch_range"]
    shi = c["scratch_hi"]
    slo = c["scratch_lo"]

    recs = [
        # ---- cfx0 A: mode row (rc14 switch / rc15 vector) ----
        ("umon cg2 rc0 cfxtrap reset", mask, "exact"),
        ("umon cg1 rc14 switch reset", sw[1], "exact"),
        ("umon cg2 rc15 vector reset", c["vector_reset"], "exact"),
        ("umon cg2 rc15 vector write drops low 2", VECTOR_READ, "exact"),
        # ---- cfx0 B: four sync masks independent ----
        ("umon cg0 rc2 mask write", PATTERN64, "exact"),
        ("umon cg3 rc0 mask reset", mask, "exact"),
        ("umon cg3 rc2 mask reset (independent rc)", mask, "exact"),
        # ---- cfx0 C: cg3 rc12 delegation ----
        ("umon cg3 rc12 deleg reset", ones, "exact"),
        ("umon cg3 rc12 bit3 fixed 1", 0x8, "exact"),
        # ---- cfx0 D: sync frame / exit intent / config / scratch ----
        ("umon cg4 rc0 prev_run_mode reset", r4[0], "exact"),
        ("umon cg4 rc1 prev_cfx_code reset", r4[1], "exact"),
        ("umon cg4 rc2 prev_intr_mask reset", r4[2], "exact"),
        ("umon cg4 rc3 excp_cause_ip reset", r4[3], "exact"),
        ("umon cg4 rc4 excp_cause_id reset", r4[4], "exact"),
        ("umon cg4 rc5 excp_cause_info reset", r4[5], "exact"),
        ("umon cg5 rc0 escape_run_mode reset", r5[0], "exact"),
        ("umon cg5 rc1 escape_cfx_code reset", r5[1], "exact"),
        ("umon cg5 rc2 escape_intr_mask reset (all 1)", r5[2], "exact"),
        ("umon cg5 rc3 escape_ip reset", r5[3], "exact"),
        ("umon cg7 rc0 cfx_id", umon, "exact"),
        ("umon cg7 rc2 trap_num reset", r7[2], "exact"),
        ("umon cg7 rc3 excp_sync_num reset", r7[3], "exact"),
        ("umon cg7 rc4 excp_async_num reset", r7[4], "exact"),
        ("umon cg7 rc5 escape_num reset", r7[5], "exact"),
        ("umon cg7 rc6 scratch_regs_num", rng, "range"),
        ("umon cg7 rc%d scratch write/read" % shi, PATTERN64, "exact"),
        ("umon cg7 rc%d scratch write/read" % slo, SCRATCH1, "exact"),
        ("umon cg15 rc2 async mask reset", ones, "exact"),
        ("umon cg15 rc2 async mask write/read", PATTERN64, "exact"),
    ]
    # ---- cfx0 E: cg6 sixteen space blocks, all exists=0 ----
    for i in range(c["blocks"]):
        for j, field in enumerate(("desc", "start", "size", "attr")):
            recs.append(("umon cg6 rc%d block %d %s (no space)"
                         % (4 * i + j, i, field), 0, "exact"))
    # ---- cfx0 G: CFXREG on reserved / HW-RO / cg6 RO ----
    recs += [
        ("CFXREG umon cg0 rc9 reserved", cfxreg, "exact"),
        ("CFXREG umon cg4 rc7 reserved", cfxreg, "exact"),
        ("CFXREG umon write cg4 rc0 (HW-RO)", cfxreg, "exact"),
        ("CFXREG umon cg0 rc4 reserved", cfxreg, "exact"),
        ("CFXREG umon cg5 rc4 reserved", cfxreg, "exact"),
        ("CFXREG umon write cg6 rc0 (RO)", cfxreg, "exact"),
        ("CFXREG umon cg7 rc7 reserved", cfxreg, "exact"),
        ("CFXREG umon cg8 rc1 reserved", cfxreg, "exact"),
        ("CFXREG umon cg3 rc13 reserved", cfxreg, "exact"),
    ]
    # ---- cfx2 F: monitor/config rows and cg6 space ----
    recs += [
        ("smon cg3 rc0 cfxtrap reset", mask, "exact"),
        ("smon cg3 rc14 switch reset", sw[3], "exact"),
        ("smon cg3 rc15 vector reset = SRAM start", c["smon_base"], "exact"),
        ("smon cg0 rc14 switch reset", sw[0], "exact"),
        ("smon cg3 rc12 deleg reset", ones, "exact"),
        ("smon cg7 rc0 cfx_id", smon, "exact"),
        ("smon cg7 rc6 scratch_regs_num", rng, "range"),
        ("smon cg7 rc%d scratch write/read" % shi, PATTERN64, "exact"),
        ("smon cg15 rc2 async mask reset", ones, "exact"),
    ]
    for i in range(c["blocks"]):
        if i == 0:
            block = [c["desc"], smon_start, c["smon_size"], c["attr"]]
        else:
            block = [0, 0, 0, 0]
        for j, field in enumerate(("desc", "start", "size", "attr")):
            recs.append(("smon cg6 rc%d block %d %s"
                         % (4 * i + j, i, field), block[j], "exact"))
    # ---- cfx2 G': CFXREG ----
    recs += [
        ("CFXREG smon cg5 rc6 reserved", cfxreg, "exact"),
        ("CFXREG smon cg8 rc2 reserved", cfxreg, "exact"),
        ("CFXREG smon cg3 rc4 reserved", cfxreg, "exact"),
        ("CFXREG smon write cg6 rc0 (RO)", cfxreg, "exact"),
    ]
    return recs


def unpack(data: bytes):
    if len(data) % 8:
        return None
    return [struct.unpack(">Q", data[i:i + 8])[0]
            for i in range(0, len(data), 8)]


def check(recs, expected: list) -> list:
    if recs is None:
        return ["stream is not a whole number of 8-byte records"]
    fails = []
    if len(recs) != len(expected):
        fails.append("records: got %d, expected %d" % (len(recs), len(expected)))
    for i, ((name, want, kind), got) in enumerate(zip(expected, recs)):
        if kind == "range":
            lo, hi = want
            if not (lo <= got <= hi):
                fails.append("record %d (%s): 0x%016x outside %d..%d"
                             % (i, name, got, lo, hi))
        elif got != want:
            fails.append("record %d (%s): 0x%016x != 0x%016x" % (i, name, got, want))
    return fails


def self_test(root: pathlib.Path) -> int:
    exp = expected_records(root)
    base = [v[0] if k == "range" else v for _, v, k in exp]
    fails = check(base, exp)
    print("  [%s] control stream accepted" % ("PASS" if not fails else "FAIL"))
    if fails:
        for f in fails:
            print("      %s" % f)
        return 1
    bad = 0
    for i, (name, want, kind) in enumerate(exp):
        mutated = list(base)
        # A range record must be mutated out of range, every other record by
        # one bit: both must be rejected or the assertion has no FAIL path.
        mutated[i] = want[0] - 1 if kind == "range" else mutated[i] ^ 1
        if not check(mutated, exp):
            print("  [FAIL] record %d mutation not rejected (%s)" % (i, name))
            bad += 1
    print("  [%s] every record mutation rejected (%d records)"
          % ("PASS" if not bad else "FAIL", len(exp)))
    for label, recs in (("short stream", base[:-1]), ("long stream", base + [0]),
                        ("non-record-aligned", None)):
        rejected = bool(check(recs, exp))
        if not rejected:
            print("  [FAIL] %s not rejected" % label)
            bad += 1
        else:
            print("  [PASS] %s rejected" % label)
    print("check_cfx02_regs: self-test %s (%d records)"
          % ("PASS" if not bad else "FAIL", len(exp)))
    return 0 if not bad else 1


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--stream", default=None, help="探针结果缓冲（8 B/记录）")
    ap.add_argument("--root", default=None, help="仓库根（缺省 = 本文件上三级）")
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--expected", action="store_true")
    args = ap.parse_args()

    root = pathlib.Path(args.root).resolve() if args.root else \
        pathlib.Path(__file__).resolve().parents[3]
    try:
        exp = expected_records(root)
    except SystemExit as exc:
        print(str(exc), file=sys.stderr)
        return 2

    if args.self_test:
        return self_test(root)
    if args.expected:
        for i, (name, value, kind) in enumerate(exp):
            shown = "%d..%d" % value if kind == "range" else "0x%016x" % value
            print("%3d %-58s %s" % (i, name, shown))
        return 0
    if not args.stream:
        ap.error("--stream is required unless --self-test/--expected")

    data = pathlib.Path(args.stream).read_bytes()
    recs = unpack(data)
    fails = check(recs, exp)
    if fails:
        print("check_cfx02_regs: FAIL")
        for f in fails:
            print("  [FAIL] %s" % f)
        return 1
    print("check_cfx02_regs: PASS (%d records, %d bytes)"
          % (len(exp), len(data)))
    return 0


if __name__ == "__main__":
    sys.exit(main())

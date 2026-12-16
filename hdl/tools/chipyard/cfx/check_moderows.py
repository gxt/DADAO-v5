#!/usr/bin/env python3
"""check_moderows — `hdl/tools/chipyard/cfx/moderows.S` 的宿主判据


探针在 `WumingVastConfig` 与 `WumingTinyConfig` 上按 `DADAO-12 `–
读/写共有 mode 面（`cg0`–`cg2` 的 `rc0`–`rc3`/`rc14`/`rc15`）、`cg3 rc12`
以及 `cfx_hmon cg15 rc2`，每次访问记「cause + 值」共 81 个 8 字节观测点，
经 `SYS_WRITE` 输出。本脚本：

  1. 用仓库安装根的 `llvm-mc`/`ld.lld` 汇编+链接探针（机器由 `--machine` 选）；
  2. 用给定 Verilator 仿真器运行（`+loadmem` + `+semiout`）；
  3. 逐槽比对期望；期望值**现场从矩阵派生**：
        * 读值 ← `tdd/data/cfx/cfx-register-matrix.tsv` 的 reset 列
          （`gen_probe.parse_reset`，与三方探针同一解析）；
        * 访问属性 ← 矩阵 access 列（必须是 RW，否则判据无意义，fail-closed）；
        * 平台列 ← 矩阵 `vast`/`tiny` 列（必须 `implemented`）；
        * cause ← 0（成功；`CFXREG` 由探针现场编码，不从本文件猜）。
     只有探针写入的哨兵值（`SENT_A`/`SENT_B`/`1`/`VEC_W`）与写后语义
     （`cg2 rc15` 丢低 2 位、`cg3 rc12` bit3 恒 1）写在本文件。

用法：
  check_moderows.py --sim PATH --machine vast|tiny [--work-dir DIR]
                    [--timeout N] [--tool-dir DIR] [--self-test]
退出码：0 = 全部通过；1 = 任一槽/流程失败；2 = 用法/缺件。
"""
from __future__ import annotations

import argparse
import struct
import subprocess
import sys
from pathlib import Path

_HERE = Path(__file__).resolve()
_REPO = _HERE.parents[4]
sys.path.insert(0, str(_REPO / "tdd" / "tools" / "integ" / "cfx3"))
import gen_probe  # noqa: E402

DEFAULT_TOOL = _REPO / ".dadao" / "cross-toolchain" / "bin"
MATRIX = _REPO / "tdd" / "data" / "cfx" / "cfx-register-matrix.tsv"
SLOT = 8
SENT_A = 0x0123456789ABCDEF
SENT_B = 0xFEDCBA9876543210
VEC_W = 0x0123456789ABCFFF
# monitor 恒为 cfx_hmon；partner 按机器选（Vast = cfx_ptw，Tiny = cfx_power）。
PARTNER = {"vast": ("ptw", 4), "tiny": ("power", 63)}
MONITOR = ("hmon", 3)
# 每 cfx 的 12 个只读观测行（cg, rc）。
READ_ROWS = ((0, 0), (0, 1), (0, 2), (0, 3), (1, 0), (2, 0),
             (0, 14), (1, 14), (2, 14), (0, 15), (1, 15), (2, 15))
# 写后读回语义（`DADAO-12 `）：vector 丢低 2 位、deleg bit3 恒 1。
def after_write(cg: int, rc: int, value: int) -> int:
    if (cg, rc) == (2, 15):
        return value & ~0b11
    if (cg, rc) == (3, 12):
        return value | 0b1000
    return value


def row_at(rows: list[dict], ha: int, cg: int, rc: int) -> dict:
    """矩阵行定位：`(ha,cg,rc)` 落在该行的 cg/rc 区间内。"""
    hits = []
    for row in rows:
        if int(row["cfxha"]) != ha:
            continue
        cgs = gen_probe.term_terms(row["cg"])
        rcs = gen_probe.term_terms(row["rc"])
        if any(a <= cg <= b and (cg - a) % s == 0 for a, b, s in cgs) and \
           any(a <= rc <= b and (rc - a) % s == 0 for a, b, s in rcs):
            hits.append(row)
    if len(hits) != 1:
        raise SystemExit("check_moderows: cfx%d cg%d rc%d 命中 %d 行（矩阵分区"
                         "被破坏）" % (ha, cg, rc, len(hits)))
    return hits[0]


def reset_of(rows, machine: str, ha: int, cg: int, rc: int) -> int:
    """断言该行 RW + 本机 implemented，返回矩阵 reset（数值）。"""
    row = row_at(rows, ha, cg, rc)
    if row["access"] != "RW":
        raise SystemExit("check_moderows: cfx%d cg%d rc%d access=%r（判据要求 "
                         "RW）" % (ha, cg, rc, row["access"]))
    if row[machine] != "implemented":
        raise SystemExit("check_moderows: %s 的 cfx%d cg%d rc%d 矩阵为 %r（判据"
                         "要求 implemented）" % (machine, ha, cg, rc,
                                                 row[machine]))
    value = gen_probe.parse_reset(row["reset"])
    if value is None:
        raise SystemExit("check_moderows: cfx%d cg%d rc%d reset=%r 非数值"
                         % (ha, cg, rc, row["reset"]))
    return value


def plan(machine: str) -> list[tuple[str, list[int]]]:
    """按探针发射顺序给出「槽名, 期望槽值」；`expected` 与 `names` 同源。"""
    rows = gen_probe.load_rows(MATRIX)
    monitor_name, monitor_ha = MONITOR
    partner_name, partner_ha = PARTNER[machine]
    out: list[tuple[str, list[int]]] = []
    for cfx, ha in ((monitor_name, monitor_ha), (partner_name, partner_ha)):
        written: dict[tuple[int, int], int] = {}

        def read(cg: int, rc: int) -> None:
            tag = "%s_cg%d_rc%d_read" % (cfx, cg, rc)
            want = written.get((cg, rc), reset_of(rows, machine, ha, cg, rc))
            out.append((tag + ".cause", [0]))
            out.append((tag, [want]))

        def write(cg: int, rc: int, value: int) -> None:
            tag = "%s_cg%d_rc%d_write" % (cfx, cg, rc)
            out.append((tag + ".cause", [0]))
            written[(cg, rc)] = after_write(cg, rc, value)

        for cg, rc in READ_ROWS:
            read(cg, rc)
        write(0, 14, 1)
        read(0, 14)
        write(2, 15, VEC_W)
        read(2, 15)
        read(3, 12)
        write(3, 12, 0)
        read(3, 12)
        write(0, 0, SENT_A)
        read(0, 0)
    # cfx_hmon cg15 rc2：复位全 1、RW（同一 cfx 的 mask 行）。
    read_async = "%s_cg15_rc2" % monitor_name
    out.append((read_async + "_read.cause", [0]))
    out.append((read_async + "_read", [reset_of(rows, machine, monitor_ha, 15, 2)]))
    out.append((read_async + "_write.cause", [0]))
    out.append((read_async + "_readback.cause", [0]))
    out.append((read_async + "_readback", [SENT_B]))
    return out


def build(elf: Path, tool: Path, machine: str) -> None:
    src = _HERE.parent / "moderows.S"
    lds = _HERE.parent / ("moderows-%s.lds" % machine)
    obj = elf.with_suffix(".o")
    cmd = [str(tool / "llvm-mc"), "--triple=dadao-unknown-elf",
           "-filetype=obj", "-I", str(_REPO)]
    if machine == "tiny":
        cmd.append("--defsym=MACHINE_TINY=1")
    subprocess.run(cmd + [str(src), "-o", str(obj)], check=True, cwd=str(_REPO))
    subprocess.run([str(tool / "ld.lld"), "-z", "max-page-size=0x1000",
                    "-T", str(lds), str(obj), "-o", str(elf)],
                   check=True, cwd=str(_REPO))


def run_sim(sim: Path, elf: Path, work: Path, timeout: int) -> bytes:
    out = work / "semiout.bin"
    if out.exists():
        out.unlink()
    cmd = [str(sim), "+permissive", "+verbose",
           ("+wuming_loadmem="
            if ("WumingVast" in sim.name or "WuqingVast" in sim.name)
            else "+loadmem=") + str(elf),
           "+semiout=" + str(out), "+max-cycles=20000000",
           "+permissive-off", "none"]
    proc = None
    try:
        proc = subprocess.run(cmd, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, timeout=timeout,
                              stdin=subprocess.DEVNULL, cwd=str(work))
        out_bytes = proc.stdout
    except subprocess.TimeoutExpired as exc:
        out_bytes = exc.output or b""
        print("check_moderows: FAIL (simulator timeout after %ss; see %s)"
              % (timeout, work / "sim.log"))
        raise SystemExit(1)
    finally:
        (work / "sim.log").write_bytes(out_bytes)
    if not out.exists():
        raise SystemExit("check_moderows: simulator produced no +semiout stream "
                         "(rc=%d); see %s" % (proc.returncode, work / "sim.log"))
    return out.read_bytes()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sim")
    ap.add_argument("--machine", choices=("vast", "tiny"), required=True)
    ap.add_argument("--work-dir", default=None)
    ap.add_argument("--timeout", type=int, default=300)
    ap.add_argument("--tool-dir", default=str(DEFAULT_TOOL))
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()

    steps = plan(args.machine)
    want = [v for _, vals in steps for v in vals]
    names = [n for n, _ in steps]
    if args.self_test:
        print("check_moderows: %s expected slots = %d" % (args.machine, len(want)))
        for n, w in zip(names, want):
            print("  %-44s %#x" % (n, w))
        return 0
    if not args.sim:
        print("check_moderows: --sim is required", file=sys.stderr)
        return 2
    sim = Path(args.sim).resolve()
    tool = Path(args.tool_dir)
    for p in (sim, tool / "llvm-mc", tool / "ld.lld"):
        if not p.exists():
            print("check_moderows: missing %s" % p, file=sys.stderr)
            return 2
    work = Path(args.work_dir or
                (_REPO / ".work" / "cfx-moderows" / args.machine)).resolve()
    work.mkdir(parents=True, exist_ok=True)
    elf = work / "moderows.elf"
    build(elf, tool, args.machine)

    raw = run_sim(sim, elf, work, args.timeout)
    got = list(struct.unpack(">" + "Q" * len(want), raw[: len(want) * SLOT])) \
        if len(raw) >= len(want) * SLOT else []
    failed = 0
    if len(raw) != len(want) * SLOT:
        print("  [FAIL] stream length expected=%d actual=%d"
              % (len(want) * SLOT, len(raw)))
        failed += 1
    for i, name in enumerate(names):
        w = want[i]
        g = got[i] if i < len(got) else None
        ok = g == w
        print("  [%s] %-46s expected=%#x actual=%s"
              % ("PASS" if ok else "FAIL", name, w,
                 ("%#x" % g) if g is not None else "missing"))
        if not ok:
            failed += 1
    if failed:
        print("check_moderows: FAIL (%s, %d)" % (args.machine, failed))
        return 1
    print("check_moderows: PASS (%s, %d slots)" % (args.machine, len(want)))
    return 0


if __name__ == "__main__":
    sys.exit(main())

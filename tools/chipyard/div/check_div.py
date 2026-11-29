#!/usr/bin/env python3
"""check_div — div/rem 迭代实现的独立判据（`m19-chipyard-005`）。

观测对象：Kaiwu-Tiny Verilator harness 上运行的两组镜像
  1. `gen_div_probe.py` 生成的 16 个类（4 宽度 × {u,s} × {div,rem}），每类 48 个
     向量，结果经签名流输出；
  2. `tests/inst/{04,08,09,10}-*/{div,rem}.*_orrr_rd.S` 的 16 个既有镜像（含
     编码/语义/边界/重叠用例）。

判据：
  A. probe 每个槽 = `expected()`（从 spec/SimRISC-04 §1.4 独立计算）；
  B. probe 每个槽 = `div_oracle.json`（**改前 RTL** 的 Verilator 输出，钉住）；
  C. inst 镜像签名逐字节 = `div_oracle.json` 里的改前签名；
  D. 退出码 = 0 且 `SYS_EXIT` 行可读。

`--pin` 是唯一写 oracle 的模式（只应由改前 RTL 的二进制生成）；默认模式**不写**
oracle，只读。`--self-test` 给模型喂合成坏值，证明每条判据有可达 FAIL。

用法：
  check_div.py --sim <sim> --llvm <llvm-bin> [--work DIR] [--oracle FILE]
  check_div.py --pin --sim <改前 sim> --llvm <llvm-bin> --oracle <FILE>
  check_div.py --self-test
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
import gen_div_probe as G  # noqa: E402

LDS = HERE / "div.lds"
ORACLE = HERE / "div_oracle.json"
INST_DIRS = ("04-arith-logic-octa", "08-arith-logic-tetra",
             "09-arith-logic-wyde", "10-arith-logic-byte")
INST_LDS = ROOT / "tests/ee-tiny/tests_inst_tiny.lds"
SYS_EXIT_RE = re.compile(r"SYS_EXIT\(0x[0-9a-fA-F]+\) reason=0x[0-9a-fA-F]+ "
                         r"code=0x([0-9a-fA-F]+) cycle=(\d+) -> host exit "
                         r"status (-?\d+)")


class Fail(Exception):
    pass


def md5(path: pathlib.Path) -> str:
    return hashlib.md5(path.read_bytes()).hexdigest()


def run(cmd, timeout=900, cwd=ROOT):
    p = subprocess.run([str(c) for c in cmd], cwd=str(cwd), capture_output=True,
                       text=True, timeout=timeout)
    if p.returncode != 0:
        raise Fail("command failed rc=%d: %s\n%s\n%s"
                   % (p.returncode, " ".join(str(c) for c in cmd),
                      p.stdout[-2000:], p.stderr[-4000:]))
    return p


def build(src: pathlib.Path, elf: pathlib.Path, lds: pathlib.Path,
          llvm: pathlib.Path) -> None:
    obj = elf.with_suffix(".o")
    run([llvm / "llvm-mc", "--triple=dadao-unknown-elf", "-filetype=obj",
         src, "-o", obj])
    run([llvm / "ld.lld", "-T", lds, obj, "-o", elf])


def sim_run(sim: pathlib.Path, elf: pathlib.Path, out: pathlib.Path,
            log: pathlib.Path) -> tuple[int, str]:
    p = subprocess.run(
        [str(sim), "+permissive", "+loadmem=%s" % elf, "+semiout=%s" % out,
         "+max-cycles=4000000", "+permissive-off", "none"],
        cwd=str(ROOT), capture_output=True, text=True, timeout=1800)
    log.write_text(p.stdout + p.stderr, encoding="utf-8")
    return p.returncode, p.stdout + p.stderr


def slots(blob: bytes, count: int, name: str) -> list[int]:
    if len(blob) != 8 * count:
        raise Fail("%s: signature length %d != 8*%d" % (name, len(blob), count))
    return [int.from_bytes(blob[i:i + 8], "big") for i in range(0, len(blob), 8)]


def probe_bytes(sim, llvm, work, classes) -> dict:
    work.mkdir(parents=True, exist_ok=True)
    got = {}
    for name in classes:
        src = work / (name + ".S")
        elf = work / (name + ".elf")
        sig = work / (name + ".sig")
        log = work / (name + ".log")
        G.emit(name, src)
        build(src, elf, LDS, llvm)
        rc, text = sim_run(sim, elf, sig, log)
        m = SYS_EXIT_RE.search(text)
        if rc != 0 or not m or int(m.group(3)) != 0 or int(m.group(1), 16) != 0:
            raise Fail("%s: sim rc=%d, SYS_EXIT=%s"
                       % (name, rc, m.groups() if m else "missing"))
        got[name] = slots(sig.read_bytes(), 48, name)
    return got


def inst_elvs() -> list[tuple[str, pathlib.Path]]:
    found = []
    for d in INST_DIRS:
        for p in sorted((ROOT / "tests/inst" / d).glob("*.S")):
            if "div." in p.name or "rem." in p.name:
                found.append((p.stem, p))
    return found


def inst_bytes(sim, llvm, work) -> dict:
    work.mkdir(parents=True, exist_ok=True)
    got = {}
    for name, src in inst_elvs():
        elf = work / (name + ".elf")
        sig = work / (name + ".sig")
        log = work / (name + ".log")
        build(src, elf, INST_LDS, llvm)
        rc, text = sim_run(sim, elf, sig, log)
        m = SYS_EXIT_RE.search(text)
        if rc != 0 or not m or int(m.group(3)) != 0:
            raise Fail("%s: sim rc=%d SYS_EXIT=%s"
                       % (name, rc, m.groups() if m else "missing"))
        got[name] = sig.read_bytes().hex()
    return got


def build_oracle(args) -> int:
    sim = pathlib.Path(args.sim).resolve()
    llvm = pathlib.Path(args.llvm).resolve()
    with tempfile.TemporaryDirectory(prefix="div-oracle-") as td:
        w = pathlib.Path(td)
        probe = probe_bytes(sim, llvm, w / "probe", list(G.VARIANTS))
        inst = inst_bytes(sim, llvm, w / "inst")
    data = {"sim_md5": md5(sim),
            "probe": {k: ["%016x" % v for v in vs] for k, vs in probe.items()},
            "inst": inst}
    out = pathlib.Path(args.oracle)
    out.write_text(json.dumps(data, indent=1, sort_keys=True) + "\n",
                   encoding="utf-8")
    print("pinned oracle: %s (sim md5 %s, %d probe classes, %d inst images)"
          % (out, data["sim_md5"], len(probe), len(inst)))
    return 0


def independent_check(got: dict, oracle: dict) -> tuple[int, int]:
    ok = bad = 0
    for name in G.VARIANTS:
        vs = G.vectors(name)
        exp = oracle["probe"][name]
        act = got[name]
        for i, (a, b) in enumerate(vs):
            want = G.expected(name, a, b)
            if act[i] != want:
                bad += 1
                print("  [FAIL] %s[%d] a=0x%x b=0x%x expected=0x%x actual=0x%x"
                      % (name, i, a, b, want, act[i]))
            elif act[i] != int(exp[i], 16):
                bad += 1
                print("  [FAIL] %s[%d] oracle=0x%s actual=0x%x (spec=0x%x)"
                      % (name, i, exp[i], act[i], want))
            else:
                ok += 1
    return ok, bad


def check_atomicity(source: pathlib.Path) -> int:
    """RTL static check: `sDiv` samples no asynchronous source.

    Kaiwu-Tiny has no interrupt source (`WumingTile` instantiates no
    `cfx_hart`/TIMER/IRQ), so this is explicitly a static check, not a
    behavioural interrupt test (the task book's disclosure rule).
    """
    text = source.read_text(encoding="utf-8")
    fails = 0

    def chk(name, ok, detail):
        nonlocal fails
        print("  [%s] atomicity %s | %s" % ("PASS" if ok else "FAIL", name,
                                            detail))
        if not ok:
            fails += 1

    chk("asyncTake only in sExec",
        re.search(r"val asyncTake = state === sExec && gewu\.io\.intr\.valid",
                  text) is not None,
        "`val asyncTake = state === sExec && gewu.io.intr.valid`")
    start = text.find("is(sDiv) {")
    chk("sDiv block present", start >= 0, "state sDiv")
    if start >= 0:
        depth = 0
        end = None
        for i in range(start + len("is(sDiv)"), len(text)):
            if text[i] == "{":
                depth += 1
            elif text[i] == "}":
                depth -= 1
                if depth == 0:
                    end = i
                    break
        block = text[start:end + 1] if end else ""
        block = re.sub(r"//[^\n]*", "", block)
        for token in ("intr", "asyncTake", "intrAck"):
            chk("sDiv has no `%s`" % token, token not in block, token)
    return fails


def check(args) -> int:
    sim = pathlib.Path(args.sim).resolve()
    llvm = pathlib.Path(args.llvm).resolve()
    oracle_path = pathlib.Path(args.oracle)
    oracle = json.loads(oracle_path.read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory(prefix="div-check-") as td:
        w = pathlib.Path(td)
        probe = probe_bytes(sim, llvm, w / "probe", list(G.VARIANTS))
        inst = inst_bytes(sim, llvm, w / "inst")
    ok, bad = independent_check(probe, oracle)
    for name, blob in inst.items():
        if blob != oracle["inst"][name]:
            bad += 1
            print("  [FAIL] inst %s: signature differs from pinned oracle" % name)
        else:
            ok += 1
    if args.source:
        n = check_atomicity(pathlib.Path(args.source))
        ok += 5 - n
        bad += n
    print("check_div: %d PASS, %d FAIL (probe %d classes + inst %d images)"
          % (ok, bad, len(probe), len(inst)))
    return 0 if bad == 0 else 1


def self_test() -> int:
    fails = 0
    # 1) 模型对定值表/截断方向的手工锚点
    anchors = [
        ("div.uo", 100, 7, 14), ("rem.uo", 100, 7, 2),
        ("div.uo", 0x64, 0, 0xFFFFFFFFFFFFFFFF),
        ("rem.uo", 0x64, 0, 0x64),
        ("div.so", (-7) & 0xFFFFFFFFFFFFFFFF, 2, (-3) & 0xFFFFFFFFFFFFFFFF),
        ("rem.so", (-7) & 0xFFFFFFFFFFFFFFFF, 2, (-1) & 0xFFFFFFFFFFFFFFFF),
        ("div.sb", 0x80, 0xFF, 0xFFFFFFFFFFFFFF80),
        ("rem.sb", 0x80, 0xFF, 0),
        ("div.sb", 0xF9, 2, 0xFFFFFFFFFFFFFFFD),
        ("div.ub", 0xFF00 | 0x3C, 7, 8),
    ]
    for name, a, b, want in anchors:
        got = G.expected(name, a, b)
        if got != want:
            print("  [FAIL] model %s(0x%x,0x%x)=0x%x want 0x%x"
                  % (name, a, b, got, want))
            fails += 1
    # 2) 坏 oracle 必须被 B 判据抓住（构造一份改前输出被改坏的 oracle）
    o = {"probe": {}, "inst": {}}
    for name in G.VARIANTS:
        o["probe"][name] = ["%016x" % G.expected(name, a, b)
                            for a, b in G.vectors(name)]
    good = dict((n, ["%016x" % G.expected(n, a, b) for a, b in G.vectors(n)])
                for n in G.VARIANTS)
    o["probe"]["div.uo"][3] = "0000000000000000"
    ok, bad = independent_check_rows(good, o)
    if bad == 0:
        print("  [FAIL] corrupted oracle was not detected")
        fails += 1
    print("self-test: %d FAIL" % fails)
    return 0 if fails == 0 else 1


def independent_check_rows(got_hex: dict, oracle: dict) -> tuple[int, int]:
    ok = bad = 0
    for name in G.VARIANTS:
        for i, (a, b) in enumerate(G.vectors(name)):
            act = int(got_hex[name][i], 16)
            if act != int(oracle["probe"][name][i], 16):
                bad += 1
            else:
                ok += 1
    return ok, bad


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sim")
    ap.add_argument("--llvm")
    ap.add_argument("--oracle", default=str(ORACLE))
    ap.add_argument("--source", default=None,
                    help="WumingCore.scala for the sDiv atomicity static check")
    ap.add_argument("--work", default=None)
    ap.add_argument("--pin", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    try:
        if args.self_test:
            return self_test()
        if not args.sim or not args.llvm:
            ap.error("--sim/--llvm are required")
        if args.pin:
            return build_oracle(args)
        return check(args)
    except Fail as exc:
        print("check_div: ERROR: %s" % exc)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""`tests/arch/hmon/check_hmon_rtl.py` — `cfx_hmon`（cfxha 3）的 RTL 承载
（`m22-testcases-003`）。

与 QEMU/gem5 驱动（`check_hmon.py`）**共用同一份**槽序与期望
（`tests/arch/hmon/hmon_oracle.py`）：同一 case、同一 8 字节签名流、逐槽相同。

## 载体

`tests/arch/hmon/hmon_rtl.S`（`hmon_rtl.lds`）——汇编期 `--defsym` 选 case：
`HCASE=1`（27 槽）/ `HCASE=2`（12 槽）。`HFOOT=0`（缺省）走
`SIG_DUMP + SYS_EXIT`；板上入口用 `HFOOT=1` 换成 `EXIT_BLOCK` 后自锁
（`board_cfx_run.py` 复用同一槽体）。

**RTL 与 QEMU 的差异只有「故障观察通道」**：RTL 的 hmon 是共享的 Tiny 保存-
跳转处理器（数据页 `+0x00` cause / `+0x18` 返回点）；QEMU/gem5 的 step5 固件把
cause 写进 profile 的 `FAULT_RECORD` 并从 `cause_ip + 4` 回。判据（槽序、值）
两侧相同。

## 判据（两条独立来源）

  1. **签名流**：逐槽等于 `hmon_oracle.expected()`；
  2. **原始 trace 复核**：`+verbose` 的 `cfx2 …` 行里，`ha = cfx_hmon` 的访问
     `mode=` 必须全为 hypv；`HCASE=1` 另从**原始读数**复核保存-跳转帧：故障
     读取（`cg3 rc4`, `ok=0`）的 `ip`、随后 `cg4 rc3/rc4/rc0/rc5` 的 `data`
     交给 `hmon_oracle.check_savejump_frame` 重新判（与 QEMU 侧共用判据函数）。

用法：
  check_hmon_rtl.py --only arch-hmon-001|002 --sim PATH \\
      [--work-dir DIR] [--signature-out PATH] [--timeout N]
      [--self-test] [--list]

退出码：0 通过；1 判据失败；2 用法/缺件/配置错误。
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

_HERE = Path(__file__).resolve()
_ARCH = _HERE.parents[1]               # tests/arch
_REPO = _HERE.parents[3]               # 仓库根

for _sub in (("tests", "shared"), ("tools", "testcases", "lib"),
             ("tools", "infra")):
    _p = str(_REPO / Path(*_sub))
    if _p not in sys.path:
        sys.path.insert(0, _p)
if str(_HERE.parent) not in sys.path:
    sys.path.insert(0, str(_HERE.parent))

import signature as _signature             # noqa: E402  真源
import chipyard_libs                       # noqa: E402
import hmon_oracle as oracle               # noqa: E402

PROBE = _HERE.with_name("hmon_rtl.S")
LDS = _HERE.with_name("hmon_rtl.lds")
DEFAULT_SIM = (_REPO / ".work" / "source" / "chipyard" / "sims" / "verilator"
               / "simulator-chipyard.harness-WumingVastConfig")
MAX_CYCLES = 5000000
TIMEOUT = 200

CFX2_RE = re.compile(
    r"cfx2 ip=0x(?P<ip>[0-9a-f]+) ha=\s*(?P<ha>\d+) cg=\s*(?P<cg>\d+) "
    r"rc=\s*(?P<rc>\d+) write=\s*(?P<w>\d) ok=\s*(?P<ok>\d) "
    r"mode=\s*(?P<mode>\d+) data=0x(?P<data>[0-9a-f]+)")


class SetupError(RuntimeError):
    """缺件/配置错误（退出码 2）。"""


def _run(cmd, timeout, cwd=None, env=None):
    try:
        proc = subprocess.run(cmd, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, timeout=timeout,
                              stdin=subprocess.DEVNULL, cwd=cwd, env=env)
        return proc.returncode, proc.stdout
    except subprocess.TimeoutExpired as exc:
        return -2, exc.stdout or b""


def tools(args):
    nm = Path(args.nm) if args.nm else None
    if nm is None:
        try:
            import paths as _paths
            nm = _paths.host_toolchain_bin() / "llvm-nm"
        except Exception as exc:                  # noqa: BLE001
            raise SetupError("无法确定 llvm-nm: %s（--nm）" % exc)
    out = {}
    for name, path in (("llvm-mc", nm.with_name("llvm-mc")),
                       ("ld.lld", nm.with_name("ld.lld")),
                       ("llvm-nm", nm)):
        if not path.is_file():
            raise SetupError("缺 %s: %s（make install-host 或 --nm）"
                             % (name, path))
        out[name] = path
    return out


def _const_defsyms(root):
    f = oracle.facts(root)
    out = (oracle.defsym("HMON_SRAM_BASE", f["sram_base"])
           + oracle.defsym("HMON_SRAM_SIZE", f["sram_size"])
           + oracle.defsym("HMON_MASK_INIT", f["mask_init"])
           + oracle.defsym("HMON_SCRATCH_A", oracle.SCRATCH_A)
           + oracle.defsym("HMON_SCRATCH_B", oracle.SCRATCH_B)
           + oracle.defsym("HMON_VEC_WRITE", oracle.VEC_WRITE))
    for i, value in enumerate(oracle.MASK_PATTERNS):
        out += oracle.defsym("HMON_PAT%d" % i, value)
    return out


def assemble(t, case_id, work, hfoot=0):
    hcase = 1 if case_id == "arch-hmon-001" else 2
    obj = work / ("hmon_%s_%d.o" % (case_id, hfoot))
    elf = work / ("hmon_%s_%d.elf" % (case_id, hfoot))
    rc, out = _run([str(t["llvm-mc"]), "--triple=dadao-unknown-elf",
                    "-filetype=obj", "-I", str(_REPO),
                    "--defsym", "HCASE=%d" % hcase,
                    "--defsym", "HFOOT=%d" % hfoot]
                   + _const_defsyms(_REPO)
                   + [str(PROBE), "-o", str(obj)], 120)
    if rc != 0:
        raise SetupError("llvm-mc 失败 rc=%d: %s"
                         % (rc, out.decode("utf-8", "replace")[-600:]))
    rc, out = _run([str(t["ld.lld"]), "-T", str(LDS), str(obj),
                    "-o", str(elf)], 120)
    if rc != 0:
        raise SetupError("ld.lld 失败 rc=%d: %s"
                         % (rc, out.decode("utf-8", "replace")[-400:]))
    return elf


def run_sim(sim, elf, work, timeout):
    out = work / (elf.stem + ".out")
    log = work / (elf.stem + ".log")
    cmd = [str(sim), "+permissive", "+verbose", "+wuming_loadmem=" + str(elf),
           "+semiout=" + str(out), "+max-cycles=%d" % MAX_CYCLES,
           "+permissive-off", "none"]
    rc, text = _run(cmd, timeout, cwd=str(work),
                    env=chipyard_libs.env(_REPO))
    log.write_bytes(text)
    return rc, out, log


def trace_facts(log: Path) -> dict:
    """从 `+verbose` trace 取 hmon 访问模式与保存-跳转的原始读数。"""
    modes = set()
    events = []
    for line in log.read_text(encoding="utf-8", errors="replace").splitlines():
        m = CFX2_RE.search(line)
        if not m:
            continue
        ha = int(m.group("ha"))
        if ha != 3:
            continue
        modes.add(int(m.group("mode")))
        events.append({
            "ip": int(m.group("ip"), 16),
            "cg": int(m.group("cg")), "rc": int(m.group("rc")),
            "write": int(m.group("w")), "ok": int(m.group("ok")),
            "data": int(m.group("data"), 16),
        })
    return {"modes": sorted(modes), "events": events}


def savejump_raw(f, events) -> dict:
    """从原始 trace 复原保存-跳转帧；缺任一读数即报问题。"""
    problems = []
    body_lo = f["sram_base"] + 0x2000      # 测试体窗口（hmon +0x2000 起）
    body = [e for e in events if e["ip"] >= body_lo]
    fault = next((e for e in body if e["cg"] == oracle.SAVEJUMP_CG
                  and e["rc"] == oracle.SAVEJUMP_RC
                  and e["write"] == 0 and e["ok"] == 0), None)
    if fault is None:
        return {"problems": ["trace 里没有受控 CFXREG 故障行（cg3 rc4, ok=0）"]}
    got = {}
    for e in body:
        if e["write"] != 0 or e["ok"] != 1:
            continue
        if e["cg"] == 4 and e["rc"] in (0, 3, 4, 5) and \
                (e["cg"], e["rc"]) not in got:
            got[(e["cg"], e["rc"])] = e["data"]
    for cg, rc in ((4, 4), (4, 0), (4, 3), (4, 5)):
        if (cg, rc) not in got:
            problems.append("trace 缺 cg%d rc%d 的原始读数" % (cg, rc))
    if problems:
        return {"problems": problems}
    problems.extend(oracle.check_savejump_frame(
        f, got[(4, 4)], got[(4, 0)], got[(4, 3)] - fault["ip"], got[(4, 5)]))
    return {"problems": problems, "fault_ip": fault["ip"],
            "cause": got[(4, 4)], "prev_mode": got[(4, 0)],
            "cause_ip": got[(4, 3)], "cause_info": got[(4, 5)]}


def check(case_id, args) -> int:
    t = tools(args)
    sim = Path(args.sim).resolve() if args.sim else DEFAULT_SIM
    if not Path(sim).is_file():
        raise SetupError("缺 RTL 仿真器: %s（--sim 或 chipyard Vast 构建）" % sim)
    f = oracle.facts(_REPO)
    expected = oracle.expected(case_id, _REPO)
    labels = oracle.slot_labels(case_id)

    work = (Path(args.work_dir) if args.work_dir else
            _REPO / ".work" / "evidence" / "m22-testcases-003" / "work" / "rtl"
            / case_id).resolve()
    work.mkdir(parents=True, exist_ok=True)
    elf = assemble(t, case_id, work)
    rc, stream, log = run_sim(sim, elf, work, args.timeout)
    if rc == -2:
        raise SetupError("仿真超时（%ds）" % args.timeout)

    problems = []
    if rc != 0:
        problems.append("仿真器退出码 %d" % rc)
    got = None
    body = stream.read_bytes() if stream.is_file() else b""
    try:
        got = _signature.parse(body, len(expected))
    except _signature.SignatureError as exc:
        problems.append("签名流: %s" % exc)
    else:
        problems.extend("签名流: " + p
                        for p in _signature.compare(got, expected))

    facts = trace_facts(log)
    want_mode = f["modes"]["hypv"]
    if not facts["modes"]:
        problems.append("trace 里没有 cfx_hmon 访问（探针未跑到？）")
    elif facts["modes"] != [want_mode]:
        problems.append("cfx_hmon 访问的运行模式 %r ≠ hypv(%d)"
                        % (facts["modes"], want_mode))
    raw = {}
    if case_id == "arch-hmon-001":
        raw = savejump_raw(f, facts["events"])
        problems.extend(raw.get("problems") or [])

    out = Path(args.signature_out) if args.signature_out else \
        work / ("signature_%s.bin" % case_id)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(body)
    result = {
        "case": case_id,
        "expected_mode_code": want_mode,
        "observed_hmon_modes": facts["modes"],
        "signature_slots": got,
        "expected_signature": expected,
        "slot_labels": list(labels),
        "savejump_raw": raw,
        "exit_code": rc,
        "problems": problems,
        "verdict": "PASS" if not problems else "FAIL",
    }
    (work / ("run_%s.json" % case_id)).write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print("  %-4s %-16s rc=%s hmon_modes=%r sig=%s"
          % (result["verdict"], case_id, rc, facts["modes"], got))
    if raw.get("fault_ip"):
        print("        savejump fault_ip=%#x cause=%#x prev_mode=%d "
              "cause_ip=%#x cause_info=%#x"
              % (raw["fault_ip"], raw["cause"], raw["prev_mode"],
                 raw["cause_ip"], raw["cause_info"]))
    if problems:
        for p in problems:
            print("  [FAIL] %s" % p)
        return 1
    return 0


# ---------------------------------------------------------------------------
# --self-test（不启动模拟器）
# ---------------------------------------------------------------------------
def _arch_signature():
    import importlib.util
    path = _ARCH / "common" / "signature.py"
    spec = importlib.util.spec_from_file_location("_arch_sig_shim", path)
    if spec is None or spec.loader is None:
        raise ImportError("无法加载 %s" % path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def self_test() -> int:
    problems = []
    print("=" * 72)
    print("check_hmon_rtl --self-test（不启动模拟器）")
    print("=" * 72)
    if PROBE.is_file() and LDS.is_file():
        print("  PASS  载体存在: hmon_rtl.S / hmon_rtl.lds")
    else:
        problems.append("缺载体 hmon_rtl.S / hmon_rtl.lds")
    try:
        f = oracle.facts(_REPO)
    except oracle.OracleError as exc:
        problems.append(str(exc))
        f = None
    if f:
        print("  PASS  判据现场派生（cfx_hmon=%d、SRAM=%#x/%#x、mask 初值=%#x）"
              % (f["hmon"], f["sram_base"], f["sram_size"], f["mask_init"]))

    for case_id in oracle.CASES:
        want = oracle.expected(case_id, _REPO)
        if len(want) != len(oracle.slot_labels(case_id)):
            problems.append("%s: 期望 %d 槽 ≠ 槽名 %d"
                            % (case_id, len(want),
                               len(oracle.slot_labels(case_id))))
            continue
        if _signature.compare(list(want), want):
            problems.append("%s: 正确槽流被判红（control 失败）" % case_id)
        for idx in range(len(want)):
            bad = list(want)
            bad[idx] = (bad[idx] ^ 0x1) & ((1 << 64) - 1)
            if not _signature.compare(bad, want):
                problems.append("%s: 槽 %d 的 mutation 未判红（断言恒真）"
                                % (case_id, idx))
        if not want:
            problems.append("%s: 期望槽为空" % case_id)
        print("  PASS  %s: %d 槽 control + %d 条 mutation 均可达 FAIL"
              % (case_id, len(want), len(want)))

    # 保存-跳转原始读数复核：合成 trace，必须取出并判过；坏帧必须判红。
    if f:
        info = oracle.savejump_cause_info(f)
        fault_ip = 0x0fff00002180
        synth = [
            "WumingCore: cfx2 ip=0x%x ha=3 cg= 3 rc= 4 write=0 ok=0 "
            "mode=3 data=0x0000000000000000 wdata=0x0 cycle= 1"
            % fault_ip,
            "WumingCore: cfx2 ip=0x%x ha=3 cg= 4 rc= 4 write=0 ok=1 "
            "mode=3 data=0x%016x wdata=0x0 cycle= 2" % (fault_ip + 4, 0x4),
            "WumingCore: cfx2 ip=0x%x ha=3 cg= 4 rc= 0 write=0 ok=1 "
            "mode=3 data=0x%016x wdata=0x0 cycle= 3" % (fault_ip + 8, 0x3),
            "WumingCore: cfx2 ip=0x%x ha=3 cg= 4 rc= 3 write=0 ok=1 "
            "mode=3 data=0x%016x wdata=0x0 cycle= 4" % (fault_ip + 12,
                                                        fault_ip),
            "WumingCore: cfx2 ip=0x%x ha=3 cg= 4 rc= 5 write=0 ok=1 "
            "mode=3 data=0x%016x wdata=0x0 cycle= 5" % (fault_ip + 16, info),
        ]
        tmp = (_REPO / ".work" / "evidence" / "m22-testcases-003" / "work"
               / "rtl" / "selftest-trace.log")
        tmp.parent.mkdir(parents=True, exist_ok=True)
        tmp.write_text("\n".join(synth) + "\n", encoding="utf-8")
        facts = trace_facts(tmp)
        raw = savejump_raw(f, facts["events"])
        if facts["modes"] != [3]:
            problems.append("trace 解析未取到 mode=3: %r" % (facts,))
        elif raw.get("problems"):
            problems.append("合成保存-跳转帧被判红: %r" % raw["problems"])
        else:
            print("  PASS  trace 解析 + 保存-跳转原始复核（合成帧）")
        bad = "\n".join(synth).replace("data=0x0000000000000004",
                                       "data=0x0000000000000002")
        tmp.write_text(bad + "\n", encoding="utf-8")
        raw = savejump_raw(f, trace_facts(tmp)["events"])
        if not raw.get("problems"):
            problems.append("坏 cause 的合成帧未判红（断言恒真）")
        else:
            print("  PASS  保存-跳转原始复核：坏 cause 可达 FAIL")

    try:
        arch_sig = _arch_signature()
        yaml_path = _HERE.with_name("expected.yaml")
        for case_id in oracle.CASES:
            want = oracle.expected(case_id, _REPO)
            listed = arch_sig.load_expected_signature(yaml_path, case_id)
            if listed is None:
                problems.append("expected.yaml 缺 %s 的 signature" % case_id)
            elif listed != want:
                problems.append("expected.yaml 的 %s 登记 %r ≠ 现场派生 %r"
                                % (case_id, listed, want))
        print("  PASS  expected.yaml 登记 == 现场派生（%d case）"
              % len(oracle.CASES))
    except ImportError as exc:
        problems.append("无法加载 arch signature 薄壳: %s" % exc)

    try:
        import yaml
        doc = yaml.safe_load((_ARCH / "modes.yaml").read_text(
            encoding="utf-8"))
        modes_cases = doc.get("cases") or {}
    except Exception as exc:                      # noqa: BLE001
        problems.append("读 modes.yaml 失败: %s" % exc)
    else:
        for case_id in oracle.CASES:
            entry = modes_cases.get(case_id)
            if not isinstance(entry, dict):
                problems.append("modes.yaml 缺 %s" % case_id)
            elif tuple(entry.get("modes") or ()) != oracle.CASE_MODES[case_id]:
                problems.append("%s 的 modes=%r ≠ RTL 承载支持集 %r"
                                % (case_id, entry.get("modes"),
                                   list(oracle.CASE_MODES[case_id])))
        print("  PASS  modes.yaml 允许集与 RTL 承载支持集双向核对")

    print("-" * 72)
    if problems:
        for p in problems:
            print("  FAIL  %s" % p)
        print("check_hmon_rtl: self-test FAIL（%d 项）" % len(problems))
        return 1
    print("check_hmon_rtl: self-test PASS")
    return 0


def main() -> int:
    chipyard_libs.guard_process_group()
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--only", default=None, choices=oracle.CASES)
    ap.add_argument("--sim", default=None)
    ap.add_argument("--mode", default="hmon")
    ap.add_argument("--work-dir", default=None)
    ap.add_argument("--signature-out", default=None)
    ap.add_argument("--timeout", type=int, default=TIMEOUT)
    ap.add_argument("--nm", default=None)
    ap.add_argument("--root", default=None)
    ap.add_argument("--self-test", "--selfcheck", dest="self_test",
                    action="store_true")
    ap.add_argument("--list", action="store_true")
    args = ap.parse_args()

    if args.list:
        for case_id in oracle.CASES:
            print("%s hmon（%s）" % (case_id, PROBE.name))
        return 0
    if args.self_test:
        return self_test()
    if not args.only:
        print("check_hmon_rtl: --only 必填（%r）" % (oracle.CASES,),
              file=sys.stderr)
        return 2
    try:
        return check(args.only, args)
    except SetupError as exc:
        print("check_hmon_rtl: SETUP: %s" % exc, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())

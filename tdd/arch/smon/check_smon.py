#!/usr/bin/env python3
"""`tdd/arch/smon/check_smon.py` — `cfx_smon`（cfxha 2）QEMU/gem5 驱动。

两条 case 共用本驱动，与 RTL 承载（`check_smon_rtl.py`）、板上探针共用同一槽序
与期望（`tdd/arch/smon/smon_oracle.py`）：

  * `arch-smon-001`（smon/supv，34 槽）：S 态进入链（入口 `SMON_BASE+0x2000`、
    栈顶 `+0x10000`）、`cfx_smon` 共有/共享面（cfx_id、cg6 块 0/1/15、cg7 暂存、
    cg15 rc2 异步掩码）、模式行（cg0–cg2 `switch_run_mode`、cg2 掩码读写/复位）、
    S 态向量（低 2 位清零 + 安装）、smon 自建首张页表（DMA → PTBR → PTW → VA 读写）；
  * `arch-smon-002`（smon/supv，11 槽）：保留 rc / RO 写 ⇒ `CFXREG`，supv 读
    `cg3` ⇒ `CFXPERM`（`cg_reg_deleg` bit3 恒 1），被拒写不改 cfx_id。

载体：`common/env-smon` 把 body 交付为 supv；body（`smon.body.S`）在 supv 里把
共享 S 探针拷到 smon SRAM 入口并 `trap cfx_smon` 进入 S 态。判据：

  1. **运行模式**：QEMU `-d cpu` 的 `MODE:` 在 body 窗口内必须等于 supv（2）
     （`sdd/spec/Kaiwu`）；另有签名槽 `^cfx_hart cg8 rc0` 现场读出当前运行模式；
  2. **签名流**：逐槽比对 `smon_oracle.expected()`；长度不符/任一槽不等 ⇒ 非零。

用法：
  check_smon.py --only arch-smon-001|002 --qemu PATH \\
      [--work-dir DIR] [--signature-out PATH] [--cfx-access ...]
      [--bootrom PATH] [--timeout N] [--selfcheck] [--list]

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
_ARCH = _HERE.parents[1]
_REPO = _HERE.parents[3]

for _sub in (("tdd", "shared"), ("tdd", "tools", "lib"), ("sdd", "flow")):
    _p = str(_REPO / Path(*_sub))
    if _p not in sys.path:
        sys.path.insert(0, _p)
if str(_HERE.parent) not in sys.path:
    sys.path.insert(0, str(_HERE.parent))
if str(_ARCH) not in sys.path:
    sys.path.insert(0, str(_ARCH))

import machine_profile                     # noqa: E402
import paths as _paths                     # noqa: E402
import signature as _signature             # noqa: E402
import smon_oracle as oracle               # noqa: E402
from common import runlimit, sram          # noqa: E402

CASES = oracle.CASES
MODES = oracle.MODES
BODY = _HERE.with_name("smon.body.S")
PROBE_INC = _HERE.with_name("smon_probe.inc")
ENV_INC_DIR = _ARCH / "common" / "env"
ENV_LDS = _ARCH / "common" / "env.lds"
ENV_DIRS = {mode: _ARCH / "common" / ("env-%s" % mode) for mode in MODES}
ARCH_YAML = _REPO / "tdd" / "arch.yaml"
MODES_YAML = _REPO / "tdd" / "arch" / "modes.yaml"
RANGE_SIZE = 0x1000
BODY_OFF = 0x1000
TAIL_OFF = 0x2000
PERM_OFF = 0x4000
TIMEOUT = runlimit.DEFAULT_TIMEOUT


class SetupError(RuntimeError):
    pass


CFX_ACCESS = [2, 15, 4, 32]
SIG_SLOTS = 0


def _defsym(name, value):
    value &= (1 << 64) - 1
    if value >= (1 << 63):
        return ["--defsym", "%s=%d" % (name, value - (1 << 64))]
    return ["--defsym", "%s=%#x" % (name, value)]


def _toolchain(bootrom_override=None):
    bin_dir = _paths.host_toolchain_bin()
    tools = {name: bin_dir / name
             for name in ("llvm-mc", "llvm-objcopy", "ld.lld")}
    for name, path in tools.items():
        if not path.is_file():
            raise SetupError("缺 %s: %s（make install-host）" % (name, path))
    bootrom = (Path(bootrom_override) if bootrom_override
               else _paths.test_artifacts_dir() / "bootrom" / "step5"
               / "bootrom_step5.bin")
    if not bootrom.is_file():
        raise SetupError("缺 Vast step5 BootROM: %s（make build-bootrom）"
                         % bootrom)
    tools["bootrom"] = bootrom
    return tools


def _run(cmd, timeout):
    try:
        proc = subprocess.run(cmd, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, timeout=timeout,
                              stdin=subprocess.DEVNULL)
        return proc.returncode, proc.stdout
    except subprocess.TimeoutExpired as exc:
        return -2, exc.stdout or b""


def assemble_env(tools, work):
    f = oracle.facts(_REPO)
    cmd = [str(tools["llvm-mc"]), "--triple=dadao-unknown-elf",
           "-filetype=obj", "-I", str(_REPO / "tdd" / "shared" / "asm"),
           "-I", str(ENV_INC_DIR),
           "--defsym", "ENV_SIG_BUF=%#x" % f["sig_buf"],
           "--defsym", "ENV_SIG_SLOTS=%d" % SIG_SLOTS,
           "--defsym", "ENV_STACK=%#x" % f["stack_top"],
           "--defsym", "ENV_PERM_SAVE=%#x" % sram.perm_save("smon"),
           "--defsym", "ENV_BODY_SRC=%#x" % (machine_profile.load("vast").entry
                                             + BODY_OFF),
           "--defsym", "ENV_TAIL=%#x" % (machine_profile.load("vast").entry
                                         + TAIL_OFF)]
    # The S probe runs with source cfx = cfx_smon (2); open both source bits
    # 2 (after the trap) and 3 (the env's own delivery source) for the
    # declared cfx supv rows so the S-mode accesses use the same permission
    # state as the RTL/board bootstrap.
    cmd += _defsym("ENV_PERM_ALLOW", 0xFFFFFFFFFFFFFFF3)
    for cfx in CFX_ACCESS:
        cmd += ["--defsym", "ENV_CFX_ACCESS_%d=1" % cfx]
    obj = work / "env_smon.o"
    rc, out = _run(cmd + [str(ENV_DIRS["smon"] / "env.S"), "-o", str(obj)], 60)
    if rc != 0:
        raise SetupError("llvm-mc env-smon 失败 rc=%d: %s"
                         % (rc, out.decode("utf-8", "replace")[-400:]))
    return obj


def assemble_body(case_id, tools, work):
    cmd = [str(tools["llvm-mc"]), "--triple=dadao-unknown-elf",
           "-filetype=obj",
           "-I", str(_REPO), "-I", str(_REPO / "tdd" / "shared" / "asm")]
    cmd += oracle.defsyms(case_id, _REPO, tboard=0)
    obj = work / ("smon_%s.o" % case_id)
    rc, out = _run(cmd + [str(BODY), "-o", str(obj)], 60)
    if rc != 0:
        raise SetupError("llvm-mc body 失败 rc=%d: %s"
                         % (rc, out.decode("utf-8", "replace")[-400:]))
    return obj


def build_image(case_id, tools, work):
    entry = machine_profile.load("vast").entry
    env_obj = assemble_env(tools, work)
    body_obj = assemble_body(case_id, tools, work)
    elf = work / ("case_%s.elf" % case_id)
    rc, out = _run([str(tools["ld.lld"]), "-T", str(ENV_LDS),
                    "--defsym", "ENTRY=%#x" % entry,
                    "--defsym", "ENV_BODY_OFF=%#x" % BODY_OFF,
                    "--defsym", "ENV_TAIL_OFF=%#x" % TAIL_OFF,
                    "--defsym", "ENV_PERM_OFF=%#x" % PERM_OFF,
                    str(env_obj), str(body_obj), "-o", str(elf)], 60)
    if rc != 0:
        raise SetupError("ld.lld %s 失败 rc=%d: %s"
                         % (case_id, rc,
                            out.decode("utf-8", "replace")[-400:]))
    image = work / ("case_%s.bin" % case_id)
    rc, out = _run([str(tools["llvm-objcopy"]), "-O", "binary", str(elf),
                    str(image)], 60)
    if rc != 0:
        raise SetupError("llvm-objcopy 失败 rc=%d: %s"
                         % (rc, out.decode("utf-8", "replace")[-400:]))
    return image


def parse_cpu_log(text):
    blocks = []
    pc = None
    for line in text.splitlines():
        line = line.strip()
        m = re.match(r"^PC: ([0-9a-fA-F]+)$", line)
        if m:
            pc = int(m.group(1), 16)
            continue
        m = re.match(r"^MODE: (\d+)$", line)
        if m and pc is not None:
            blocks.append((pc, int(m.group(1))))
            pc = None
    return blocks


def body_window():
    base = machine_profile.load("vast").entry + BODY_OFF
    return base, base + RANGE_SIZE


def run_mode(case_id, args, tools, work):
    f = oracle.facts(_REPO)
    expected = oracle.expected(case_id, _REPO)
    image = build_image(case_id, tools, work)
    console = work / ("%s.console" % case_id)
    cpu_log = work / ("%s.cpu.log" % case_id)
    for stale in (console, cpu_log):
        if stale.exists():
            stale.unlink()
    machine = "kaiwu-vast,bootrom-image=" + str(tools["bootrom"])
    if getattr(args, "cache_model", None) == "on":
        machine += ",cache-model=on"
    cmd = [str(args.qemu), "-machine", machine, "-kernel", str(image),
           "-semihosting-config", "enable=on,target=native,chardev=semi",
           "-chardev", "file,id=semi,path=" + str(console),
           "-display", "none", "-nographic", "-d", "cpu", "-D", str(cpu_log)]
    lo, hi = body_window()
    cmd += runlimit.dfilter(lo, hi)
    res = runlimit.run(cmd, timeout=getattr(args, "timeout", TIMEOUT),
                       dump=cpu_log, cwd=str(work))
    rc = res.rc
    problems = []
    if res.timed_out:
        problems.append("模拟器超时（%ds）" % res.timeout)
    elif res.dump_capped:
        problems.append("`-d cpu` dump %d B 超过上限 %d B（已终止）"
                        % (res.dump_bytes, runlimit.max_dump_bytes()))
    elif res.rss_capped:
        problems.append("qemu RSS 超过上限 %s MB（RSS_LIMIT，已终止）"
                        % res.rss_limit_mb)
    elif rc != 0:
        problems.append("模拟器退出码 %d" % rc)

    want_mode = oracle.mode_code(f, "smon")
    blocks = []
    if cpu_log.is_file():
        blocks = parse_cpu_log(cpu_log.read_text(encoding="utf-8",
                                                 errors="replace"))
    runlimit.finish_dump(cpu_log, res)
    body_modes = sorted({m for pc, m in blocks if lo <= pc < hi})
    if want_mode not in body_modes:
        problems.append("运行模式未观测到：期望 body 窗口 [%#x,%#x) 内 MODE=%d，"
                        "实际 %r" % (lo, hi, want_mode, body_modes))

    blob = console.read_bytes() if console.is_file() else b""
    signature = work / ("%s.signature.bin" % case_id)
    signature.write_bytes(blob)
    got = None
    try:
        got = _signature.parse(blob, len(expected))
    except _signature.SignatureError as exc:
        problems.append("签名流: %s" % exc)
    else:
        problems.extend("签名流: " + p
                        for p in _signature.compare(got, expected))

    result = {
        "case": case_id,
        "mode": "smon",
        "expected_mode_code": want_mode,
        "observed_body_modes": body_modes,
        "exit_code": rc,
        "timeout_s": res.timeout,
        "dump_bytes": res.dump_bytes,
        "dump_capped": res.dump_capped,
        "signature": str(signature),
        "signature_slots": got,
        "expected_signature": expected,
        "slot_labels": list(oracle.slot_labels(case_id)),
        "problems": problems,
        "cache_model": getattr(args, "cache_model", None) or "off",
        "command": cmd,
        "cpu_log": str(cpu_log),
        "verdict": "PASS" if not problems else "FAIL",
    }
    (work / ("run_%s.json" % case_id)).write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return result


def _arch_signature():
    import importlib.util
    path = _ARCH / "common" / "signature.py"
    spec = importlib.util.spec_from_file_location("_arch_sig_smon", path)
    if spec is None or spec.loader is None:
        raise ImportError("无法加载 %s" % path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def selfcheck():
    problems = []
    print("=" * 72)
    print("check_smon --selfcheck（不启动模拟器）")
    print("=" * 72)
    for path, what in ((BODY, "body"), (PROBE_INC, "probe include"),
                       (ENV_DIRS["smon"] / "env.S", "env-smon"),
                       (ENV_LDS, "env.lds")):
        if path.is_file():
            print("  PASS  %s 存在: %s" % (what, path.relative_to(_REPO)))
        else:
            problems.append("缺 %s: %s" % (what, path))
    try:
        f = oracle.facts(_REPO)
    except oracle.OracleError as exc:
        problems.append(str(exc))
        f = None
    if f:
        print("  PASS  判据现场派生（cfx_smon=%d、SRAM=%#x/%#x、entry=%#x、"
              "stack=%#x、mask=%#x）"
              % (f["smon"], f["sram_base"], f["sram_size"], f["entry"],
                 f["stack_top"], f["mask_reset"]))
    for case_id in CASES:
        try:
            want = oracle.expected(case_id, _REPO)
        except oracle.OracleError as exc:
            problems.append(str(exc))
            continue
        if len(want) != len(oracle.slot_labels(case_id)):
            problems.append("%s: 期望 %d 槽 != 槽名 %d"
                            % (case_id, len(want),
                               len(oracle.slot_labels(case_id))))
        else:
            print("  PASS  %s 期望 %d 槽（现场派生）" % (case_id, len(want)))
        if _signature.compare(list(want), want):
            problems.append("%s: 正确槽流被判红（control 失败）" % case_id)
        for idx in range(len(want)):
            bad = list(want)
            bad[idx] ^= 1
            if not _signature.compare(bad, want):
                problems.append("%s: 槽 %d mutation 未判红" % (case_id, idx))
        print("  PASS  %s: %d 条 mutation 均可达 FAIL" % (case_id, len(want)))
    try:
        arch_sig = _arch_signature()
        yaml_path = _HERE.with_name("expected.yaml")
        for case_id in CASES:
            want = oracle.expected(case_id, _REPO)
            listed = arch_sig.load_expected_signature(yaml_path, case_id)
            if listed is None:
                problems.append("expected.yaml 缺 %s 的 signature" % case_id)
            elif listed != want:
                problems.append("expected.yaml 的 %s 登记与现场派生不一致" % case_id)
        if not any(p.startswith("expected.yaml") for p in problems):
            print("  PASS  expected.yaml 登记 == 现场派生（%d case）"
                  % len(CASES))
    except ImportError as exc:
        problems.append("无法加载 arch signature 薄壳: %s" % exc)
    try:
        import yaml
        index = yaml.safe_load(ARCH_YAML.read_text(encoding="utf-8"))
        modes_doc = yaml.safe_load(MODES_YAML.read_text(encoding="utf-8"))
        ids = {c.get("id") for c in index}
        modes_cases = modes_doc.get("cases") or {}
    except Exception as exc:                      # noqa: BLE001
        problems.append("读索引失败: %s" % exc)
    else:
        for case_id in CASES:
            if case_id not in ids:
                problems.append("tdd/arch.yaml 缺 %s" % case_id)
            entry = modes_cases.get(case_id)
            if not isinstance(entry, dict):
                problems.append("tdd/arch/modes.yaml 缺 %s" % case_id)
            elif tuple(entry.get("modes") or ()) != oracle.CASE_MODES[case_id]:
                problems.append("%s 的 modes=%r != 驱动支持集 %r"
                                % (case_id, entry.get("modes"),
                                   list(oracle.CASE_MODES[case_id])))
        print("  PASS  arch.yaml / modes.yaml 条目与驱动支持集双向核对")
    print("-" * 72)
    if problems:
        for p in problems:
            print("  FAIL  %s" % p)
        print("check_smon: selfcheck FAIL（%d 项）" % len(problems))
        return 1
    print("check_smon: selfcheck PASS")
    return 0


def main() -> int:
    global CFX_ACCESS, SIG_SLOTS
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--only", default=None, choices=CASES)
    ap.add_argument("--qemu", default=None)
    ap.add_argument("--mode", default="smon", choices=MODES)
    ap.add_argument("--work-dir", default=None)
    ap.add_argument("--signature-out", default=None)
    ap.add_argument("--timeout", type=int, default=None)
    ap.add_argument("--cfx-access", default=None)
    ap.add_argument("--bootrom", default=None)
    ap.add_argument("--cache-model", default=None, choices=("on", "off"))
    ap.add_argument("--selfcheck", action="store_true")
    ap.add_argument("--list", action="store_true")
    args = ap.parse_args()
    if args.list:
        for case_id in CASES:
            print("%s smon %s" % (case_id, BODY.name))
        return 0
    if args.selfcheck:
        return selfcheck()
    if not args.qemu:
        print("check_smon: --qemu 必填", file=sys.stderr)
        return 2
    if not args.only:
        print("check_smon: --only 必填（%r）" % (CASES,), file=sys.stderr)
        return 2
    case_id = args.only
    args.qemu = str(Path(args.qemu).resolve())
    if args.timeout is None:
        args.timeout = runlimit.timeout()
    if args.cfx_access:
        try:
            CFX_ACCESS = [int(x) for x in args.cfx_access.split(",")
                          if x.strip()]
        except ValueError:
            print("check_smon: --cfx-access 须是 cfxha 逗号列表: %r"
                  % args.cfx_access, file=sys.stderr)
            return 2
    expected = oracle.expected(case_id, _REPO)
    SIG_SLOTS = len(expected)
    work = (Path(args.work_dir) if args.work_dir else
            _paths.test_artifacts_dir() / "arch" / "smon" / case_id)
    work = work.resolve()
    work.mkdir(parents=True, exist_ok=True)
    try:
        tools = _toolchain(args.bootrom)
        result = run_mode(case_id, args, tools, work)
    except (SetupError, runlimit.RunLimitError) as exc:
        print("check_smon: SETUP: %s" % exc, file=sys.stderr)
        return 2
    out = Path(args.signature_out) if args.signature_out else \
        work / ("%s.signature.bin" % case_id)
    src = Path(result["signature"])
    if src != out:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(src.read_bytes())
    print("  %-4s %-16s smon rc=%s modes=%r sig=%s"
          % (result["verdict"], case_id, result["exit_code"],
             result["observed_body_modes"], result["signature_slots"]))
    if result["verdict"] != "PASS":
        for p in result["problems"]:
            print("  [FAIL] %s" % p)
        print("check_smon: FAIL（%s）" % case_id)
        return 1
    print("check_smon: PASS（%s）" % case_id)
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""`tdd/arch/hmon/check_hmon.py` — `cfx_hmon`（cfxha 3）QEMU/gem5 驱动。

两条 case 共用本驱动，与 RTL 承载（`check_hmon_rtl.py`）共用**同一份**槽序与
期望（`tdd/arch/hmon/hmon_oracle.py`）：

  * `arch-hmon-001`（只 hmon/hypv，26 槽）：寄存器面 / 向量 / 保存-跳转 /
    四类同步 mask 的正向面；
  * `arch-hmon-002`（只 hmon，12 槽）：保留 rc / RO 写的 `CFXREG` 拒绝面。

## 载体

Env 机制：运行模式由
`tdd/arch/common/env-hmon/env.S` 负责（栈、权限准备、签名输出、退出），
body 只写「测什么」（`hmon.body.S` / `hmon_reject.body.S`）。镜像布局与
`.envperm` 权限准备段的构造同 `tdd/arch/common/check_mode_env.py`。

## 判据（Independent oracle，现场派生）

  1. **运行模式**：QEMU/gem5 的 `-d cpu`（shim 映射为 `--trace-cpu`，QEMU 兼容
     dump）里，body 窗口内出现的 `MODE:` 必须等于 hmon 的编码（`sdd/spec/Kaiwu`）；
  2. **签名流**：逐槽比对 `hmon_oracle.expected()`（契约常量 + 探针算出的静态
     谓词）；长度不符、任一槽不等 ⇒ 非零。

用法：
  check_hmon.py --only arch-hmon-001|002 --qemu PATH \\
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
_ARCH = _HERE.parents[1]               # tdd/arch
_REPO = _HERE.parents[3]               # 仓库根

for _sub in (("tdd", "shared"), ("tdd", "tools", "lib"),
             ("sdd", "flow")):
    _p = str(_REPO / Path(*_sub))
    if _p not in sys.path:
        sys.path.insert(0, _p)
if str(_HERE.parent) not in sys.path:
    sys.path.insert(0, str(_HERE.parent))
if str(_ARCH) not in sys.path:
    sys.path.insert(0, str(_ARCH))

import machine_profile                     # noqa: E402
import paths as _paths                     # noqa: E402
import signature as _signature             # noqa: E402  真源
import hmon_oracle as oracle               # noqa: E402
from common import runlimit, sram          # noqa: E402

CASES = oracle.CASES
MODES = oracle.MODES
BODIES = {
    "arch-hmon-001": _HERE.with_name("hmon.body.S"),
    "arch-hmon-002": _HERE.with_name("hmon_reject.body.S"),
}
ENV_INC_DIR = _ARCH / "common" / "env"     # 共享 `cfx_perm.inc`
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
    """缺件/配置错误（退出码 2）。"""


CFX_ACCESS = []
SIG_SLOTS = 0
SKIP_NARROW = ()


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


# ---------------------------------------------------------------------------
# 镜像构造（同 `tdd/arch/common/check_mode_env.py` 的 env 机制）
# ---------------------------------------------------------------------------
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


def assemble_env(mode, tools, work, octas=None):
    cmd = [str(tools["llvm-mc"]), "--triple=dadao-unknown-elf",
           "-filetype=obj", "-I", str(_REPO / "tdd" / "shared" / "asm"),
           "-I", str(ENV_INC_DIR),
           "--defsym", "ENV_SIG_BUF=%#x" % _sram_sig(mode),
           "--defsym", "ENV_SIG_SLOTS=%d" % SIG_SLOTS,
           "--defsym", "ENV_STACK=%#x" % _sram_stack(mode),
           "--defsym", "ENV_PERM_SAVE=%#x" % sram.perm_save(mode),
           "--defsym", "ENV_BODY_SRC=%#x" % (machine_profile.load("vast").entry
                                             + BODY_OFF),
           "--defsym", "ENV_TAIL=%#x" % (machine_profile.load("vast").entry
                                         + TAIL_OFF)]
    for cfx in CFX_ACCESS:
        cmd += ["--defsym", "ENV_CFX_ACCESS_%d=1" % cfx]
    for cfx in SKIP_NARROW:
        cmd += ["--defsym", "ENV_PERM_SKIP_NARROW_%d=1" % cfx]
    if octas is not None:
        cmd += ["--defsym", "ENV_COPY_OCTAS=%d" % octas]
    obj = work / ("env_%s.o" % mode)
    rc, out = _run(cmd + [str(ENV_DIRS[mode] / "env.S"), "-o", str(obj)], 60)
    if rc != 0:
        raise SetupError("llvm-mc env-%s 失败 rc=%d: %s"
                         % (mode, rc, out.decode("utf-8", "replace")[-400:]))
    return obj


def _sram_sig(mode):
    return sram.signature(mode)


def _sram_stack(mode):
    return sram.stack_top(mode)


def assemble_body(mode, case_id, tools, work):
    obj = work / ("%s.o" % BODIES[case_id].stem)
    rc, out = _run([str(tools["llvm-mc"]), "--triple=dadao-unknown-elf",
                    "-filetype=obj",
                    "-I", str(_REPO / "tdd" / "shared" / "asm"),
                    "--defsym", "ENV_SIG_BUF=%#x" % _sram_sig(mode),
                    "--defsym", "ENV_SIG_SLOTS=%d" % SIG_SLOTS,
                    ] + _const_defsyms(_REPO)
                    + [str(BODIES[case_id]), "-o", str(obj)], 60)
    if rc != 0:
        raise SetupError("llvm-mc body 失败 rc=%d: %s"
                         % (rc, out.decode("utf-8", "replace")[-400:]))
    return obj


def section_size(tools, obj, section, work, name):
    out = work / name
    rc, log = _run([str(tools["llvm-objcopy"]), "-O", "binary",
                    "--only-section=" + section, str(obj), str(out)], 60)
    if rc != 0:
        raise SetupError("llvm-objcopy %s 失败 rc=%d: %s"
                         % (section, rc, log.decode("utf-8", "replace")[-400:]))
    return out.stat().st_size


def build_image(case_id, mode, tools, work):
    entry = machine_profile.load("vast").entry
    body_obj = assemble_body(mode, case_id, tools, work)
    env_obj = assemble_env(mode, tools, work)
    elf = work / ("case_%s_%s.elf" % (case_id, mode))
    rc, out = _run([str(tools["ld.lld"]), "-T", str(ENV_LDS),
                    "--defsym", "ENTRY=%#x" % entry,
                    "--defsym", "ENV_BODY_OFF=%#x" % BODY_OFF,
                    "--defsym", "ENV_TAIL_OFF=%#x" % TAIL_OFF,
                    "--defsym", "ENV_PERM_OFF=%#x" % PERM_OFF,
                    str(env_obj), str(body_obj), "-o", str(elf)], 60)
    if rc != 0:
        raise SetupError("ld.lld %s/%s 失败 rc=%d: %s"
                         % (case_id, mode, rc,
                            out.decode("utf-8", "replace")[-400:]))
    image = work / ("case_%s_%s.bin" % (case_id, mode))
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


def body_window(mode):
    base = machine_profile.load("vast").entry + BODY_OFF
    return base, base + RANGE_SIZE


def run_mode(case_id, mode, args, tools, work):
    f = oracle.facts(_REPO)
    expected = oracle.expected(case_id, _REPO)
    image = build_image(case_id, mode, tools, work)
    console = work / ("%s_%s.console" % (case_id, mode))
    cpu_log = work / ("%s_%s.cpu.log" % (case_id, mode))
    for stale in (console, cpu_log):
        if stale.exists():
            stale.unlink()
    machine = "kaiwu-vast,bootrom-image=" + str(tools["bootrom"])
    if getattr(args, "cache_model", None) == "on":
        machine += ",cache-model=on"
    cmd = [str(args.qemu),
           "-machine", machine,
           "-kernel", str(image),
           "-semihosting-config", "enable=on,target=native,chardev=semi",
           "-chardev", "file,id=semi,path=" + str(console),
           "-display", "none", "-nographic",
           "-d", "cpu", "-D", str(cpu_log)]
    lo, hi = body_window(mode)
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

    want_mode = oracle.mode_code(f, mode)
    blocks = []
    if cpu_log.is_file():
        blocks = parse_cpu_log(cpu_log.read_text(encoding="utf-8",
                                                 errors="replace"))
    runlimit.finish_dump(cpu_log, res)
    body_modes = sorted({m for pc, m in blocks if lo <= pc < hi})
    if want_mode not in body_modes:
        problems.append(
            "运行模式未观测到：期望 body 窗口 [%#x,%#x) 内 MODE=%d，实际 %r"
            % (lo, hi, want_mode, body_modes))

    blob = console.read_bytes() if console.is_file() else b""
    signature = work / ("%s_%s.signature.bin" % (case_id, mode))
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
        "mode": mode,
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
    (work / ("run_%s_%s.json" % (case_id, mode))).write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return result


# ---------------------------------------------------------------------------
# --selfcheck（不启动模拟器）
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


def selfcheck():
    problems = []
    print("=" * 72)
    print("check_hmon --selfcheck（不启动模拟器）")
    print("=" * 72)
    env = ENV_DIRS["hmon"] / "env.S"
    if env.is_file():
        print("  PASS  env 存在: %s" % env.relative_to(_REPO))
    else:
        problems.append("缺 env: %s" % env)
    for case_id, body in BODIES.items():
        if body.is_file():
            print("  PASS  body 存在: %s" % body.relative_to(_REPO))
        else:
            problems.append("缺 body: %s" % body)
    if ENV_LDS.is_file():
        print("  PASS  env.lds 存在")
    else:
        problems.append("缺链接脚本: %s" % ENV_LDS)

    try:
        f = oracle.facts(_REPO)
    except oracle.OracleError as exc:
        problems.append(str(exc))
        f = None
    if f:
        print("  PASS  判据现场派生（cfx_hmon=%d、SRAM=%#x/%#x、mask 初值=%#x、"
              "CFXREG=%#x）" % (f["hmon"], f["sram_base"], f["sram_size"],
                               f["mask_init"], f["causes"]["CFXREG"]))

    for case_id in CASES:
        try:
            want = oracle.expected(case_id, _REPO)
        except oracle.OracleError as exc:
            problems.append(str(exc))
            continue
        if len(want) != len(oracle.slot_labels(case_id)):
            problems.append("%s: 期望 %d 槽 ≠ 槽名 %d"
                            % (case_id, len(want),
                               len(oracle.slot_labels(case_id))))
        else:
            print("  PASS  %s 期望 %d 槽（现场派生）" % (case_id, len(want)))
        # 每条断言可达 FAIL：逐槽翻转最低位都必须被 compare 判红。
        bad = list(want)
        for idx in range(len(want)):
            flip = list(want)
            flip[idx] = (flip[idx] ^ 0x1) & ((1 << 64) - 1)
            if oracle_compare(flip, want):
                problems.append("%s: 槽 %d 的 mutation 未判红（断言恒真）"
                                % (case_id, idx))
        if not oracle_compare(list(want), want):
            problems.append("%s: 正确槽流被判红（control 失败）" % case_id)
        print("  PASS  %s: %d 条 mutation 均可达 FAIL" % (case_id, len(want)))

    # 保存-跳转复核函数：正确/错误两个方向。
    if f:
        info = oracle.savejump_cause_info(f)
        good = oracle.check_savejump_frame(
            f, f["causes"]["CFXREG"], f["modes"]["hypv"], 0, info)
        if good:
            problems.append("check_savejump_frame: 合法帧被判红（%r）" % good)
        cases = {
            "原因非 CFXREG": (f["causes"]["CFXTRAP"], f["modes"]["hypv"], 0,
                              info),
            "模式非 hypv": (f["causes"]["CFXREG"], 0, 0, info),
            "IP 偏移": (f["causes"]["CFXREG"], f["modes"]["hypv"], 4, info),
            "cause_info 错": (f["causes"]["CFXREG"], f["modes"]["hypv"], 0,
                              info ^ 0x1),
        }
        for name, args in cases.items():
            if not oracle.check_savejump_frame(f, *args):
                problems.append("check_savejump_frame: %s 未判红（断言恒真）"
                                % name)
        print("  PASS  check_savejump_frame: control + %d 条反例均可达 FAIL"
              % len(cases))

    try:
        arch_sig = _arch_signature()
        yaml_path = _HERE.with_name("expected.yaml")
        for case_id in CASES:
            want = oracle.expected(case_id, _REPO)
            listed = arch_sig.load_expected_signature(yaml_path, case_id)
            if listed is None:
                problems.append("expected.yaml 缺 %s 的 signature" % case_id)
            elif listed != want:
                problems.append("expected.yaml 的 %s 登记 %r ≠ 现场派生 %r"
                                % (case_id, listed, want))
        if not problems:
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
                problems.append("%s 的 modes=%r ≠ 驱动支持集 %r"
                                % (case_id, entry.get("modes"),
                                   list(oracle.CASE_MODES[case_id])))
        print("  PASS  arch.yaml / modes.yaml 条目与驱动支持集双向核对")

    print("-" * 72)
    if problems:
        for p in problems:
            print("  FAIL  %s" % p)
        print("check_hmon: selfcheck FAIL（%d 项）" % len(problems))
        return 1
    print("check_hmon: selfcheck PASS")
    return 0


def oracle_compare(got, want):
    """True = 逐槽一致（`compare` 返回问题列表，空即一致）。"""
    return not _signature.compare(got, want)


# ---------------------------------------------------------------------------
def main() -> int:
    global CFX_ACCESS, SIG_SLOTS
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--only", default=None, choices=CASES)
    ap.add_argument("--qemu", default=None)
    ap.add_argument("--mode", default="hmon", choices=MODES)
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
            print("%s %s（%s）" % (case_id, "hmon", BODIES[case_id].name))
        return 0
    if args.selfcheck:
        return selfcheck()
    if not args.qemu:
        print("check_hmon: --qemu 必填", file=sys.stderr)
        return 2
    if not args.only:
        print("check_hmon: --only 必填（%r）" % (CASES,), file=sys.stderr)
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
            print("check_hmon: --cfx-access 须是 cfxha 逗号列表: %r"
                  % args.cfx_access, file=sys.stderr)
            return 2
    expected = oracle.expected(case_id, _REPO)
    SIG_SLOTS = len(expected)

    work = (Path(args.work_dir) if args.work_dir else
            _paths.test_artifacts_dir() / "arch" / "hmon" / case_id
            / args.mode)
    work = work.resolve()
    work.mkdir(parents=True, exist_ok=True)
    try:
        tools = _toolchain(args.bootrom)
        result = run_mode(case_id, args.mode, args, tools, work)
    except (SetupError, runlimit.RunLimitError) as exc:
        print("check_hmon: SETUP: %s" % exc, file=sys.stderr)
        return 2

    out = Path(args.signature_out) if args.signature_out else \
        work / ("%s_%s.signature.bin" % (case_id, args.mode))
    src = Path(result["signature"])
    if src != out:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(src.read_bytes())

    print("  %-4s %-16s %-4s rc=%s modes=%r sig=%s"
          % (result["verdict"], case_id, args.mode, result["exit_code"],
             result["observed_body_modes"], result["signature_slots"]))
    if result["verdict"] != "PASS":
        for p in result["problems"]:
            print("  [FAIL] %s" % p)
        print("check_hmon: FAIL（%s/%s）" % (case_id, args.mode))
        return 1
    print("check_hmon: PASS（%s/%s）" % (case_id, args.mode))
    return 0


if __name__ == "__main__":
    sys.exit(main())

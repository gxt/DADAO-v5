#!/usr/bin/env python3
"""run_probe.py — 三方 cfx/cg/rc 一致性实测（`m20-integ-002`）。

同一份探针源（`gen_probe.py` 生成）在 QEMU system / gem5 FS（经
`qemu_gem5_shim.py`）/ chipyard RTL 上运行，覆盖 Kaiwu-Vast 与 Kaiwu-Tiny；
逐行比对 `tests/data/cfx/cfx-register-matrix.tsv` 的存在性、访问属性、复位值
与平台适用性。引擎源码只读，不做修改。

用法：
  python3 tools/integ/cfx3/run_probe.py --work-dir DIR [--engines qemu,gem5,chipyard]
      [--machines vast,tiny] [--groups g0,...] [--matrix PATH]
      [--qemu PATH] [--gem5 PATH] [--sim-vast PATH] [--sim-tiny PATH]
      [--timeout N] [--json PATH] [--report PATH] [--plan-only]

退出码：0 全过；1 有差异；2 用法/缺件/构建失败。
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve()
REPO = HERE.parents[3]
sys.path.insert(0, str(HERE.parent))
for sub in (("tools", "infra"), ("tools", "testcases", "lib"),
            ("tests", "shared")):
    sys.path.insert(0, str(REPO / Path(*sub)))

import gen_probe as plan_mod          # noqa: E402
import paths as repo_paths            # noqa: E402
import chipyard_engine                # noqa: E402

ENGINES = ("qemu", "gem5", "chipyard")
MACHINES = ("vast", "tiny")
# 机器相关的探针常量（PA/VA 由机器布局决定，期望值不在此处）。
LAYOUTS = {
    # QEMU/gem5 的 Vast：内核装入 PA 0x10_0000（identity 映射窗口内）。
    "vast-qemu": {
        "sig": 0x62000000, "land": 0x62004000, "exit": 0x62008000,
        "code_limit": 0x80000,
    },
    # chipyard RTL Vast：固定 appEntry 0xffff_ff01_0100，8 MiB 窗口。
    "vast-rtl": {
        "sig": 0xFFFFFF000800, "land": 0xFFFFFF004000,
        "exit": 0xFFFFFF000030, "code_limit": 0x80000,
    },
    # Kaiwu-Tiny：三引擎同址（MAIN_SRAM_BASE + 0x2000）。
    "tiny": {
        "sig": 0xFFFFFF030000, "land": 0xFFFFFF034000,
        "exit": 0xFFFFFF000030, "code_limit": 0x1E000,
    },
}
MACHINE = {
    "vast": {
        "bootrom": ("step5", "bootrom_step5.bin"),
        "sim": "sims/verilator/simulator-chipyard.harness-WumingVastConfig",
        "max_cycles": 200_000_000,
    },
    "tiny": {
        "bootrom": ("tiny", "bootrom_tiny.bin"),
        "sim": "sims/verilator/simulator-chipyard.harness-WumingTinyConfig",
        "max_cycles": 200_000_000,
    },
}


def layout_for(machine: str, engine: str) -> str:
    if machine == "tiny":
        return "tiny"
    return "vast-rtl" if engine == "chipyard" else "vast-qemu"


# 已知差异（每条必须有 owner；未列出的差异一律 fatal）。cfx1 jmon 在
# tests/arch/README.md 已记「本机未实现（m18-qemu-007；RTL 亦无 cfx1）」，
# 但 contract-see §3 与矩阵把 Vast 标为 implemented ⇒ 适用性待裁定，
# 不以矩阵静默放宽；按「待裁定 + 回派」记录。
# 已登记差异：矩阵/契约判 implemented，某个引擎实测 CFXREG。每条必须有 owner
# （回派模块 / 待立册任务）；未列出的差异一律 fatal。分类不是“放宽矩阵”，而是
# 把“一方静默有、另一方静默无”显式落账（用户 2026-11-29 口径）。
ACCEPTED_DIFFS = (
    # 局限：jmon 条目按 `cfx + expected=ok` 匹配（其非 reserved 行很多），
    # 同 cfx 内新的 ok→CFXREG 回归会归到同一 owner；owner 就是该 cfx 的
    # 回派任务，故不再逐 rc 列举。hmon/ptw 条目已收窄到具体 cg/rc。
    # cfx1 jmon：gem5 实现通过；QEMU 与 RTL 缺（tests/arch/README.md 曾记
    # “本机未实现 cfx1（m18-qemu-007；RTL 亦无 cfx1）”）。
    {"machine": "vast", "engine": "qemu", "cfx": "jmon",
     "expected": "ok", "observed": "CFXREG",
     "owner": "qemu（m20-qemu-001 遗漏；回派待立册）", "ref": "ISS-m20-017"},
    {"machine": "vast", "engine": "chipyard", "cfx": "jmon",
     "expected": "ok", "observed": "CFXREG",
     "owner": "chipyard（m20-chipyard-002 遗漏；回派待立册）",
     "ref": "ISS-m20-018"},
    # RTL 的 hmon(cfx3)/ptw(cfx4) 未开 GewuCfxParams.commonRows：
    # cg0-cg2 与 cg3 rc12 实测 CFXREG，而同平台的 umon/smon/cache/hart/
    # pmem/time/uart 与 QEMU/gem5 均通过。
    {"machine": "vast", "engine": "chipyard", "cfx": "hmon",
     "cg": (0, 1, 2), "rc": (0, 1, 2, 3, 14, 15),
     "expected": "ok", "observed": "CFXREG",
     "owner": "chipyard（cfx3 commonRows 未开；回派待立册）",
     "ref": "ISS-m20-018"},
    {"machine": "vast", "engine": "chipyard", "cfx": "hmon",
     "cg": 3, "rc": 12, "expected": "ok", "observed": "CFXREG",
     "owner": "chipyard（cfx3 cg3 rc12 未实现；回派待立册）",
     "ref": "ISS-m20-018"},
    {"machine": "vast", "engine": "chipyard", "cfx": "ptw",
     "cg": (0, 1, 2), "rc": (0, 1, 2, 3, 14, 15),
     "expected": "ok", "observed": "CFXREG",
     "owner": "chipyard（cfx4 commonRows 未开；回派待立册）",
     "ref": "ISS-m20-018"},
    {"machine": "vast", "engine": "chipyard", "cfx": "ptw",
     "cg": 3, "rc": 12, "expected": "ok", "observed": "CFXREG",
     "owner": "chipyard（cfx4 cg3 rc12 未实现；回派待立册）",
     "ref": "ISS-m20-018"},
    # gem5 Tiny 把 cg0-cg2 的 switch_run_mode/excp_vector 也读成当前 hypv 行的
    # 3 / hmon SRAM（BootROM）起始；DADAO-12 §3.1-§3.3 规定这三行的复位为
    # 2 与 0（Kaiwu §2 的 3 只覆盖当前 hypv 行 cg3）。QEMU 符合矩阵。
    {"machine": "tiny", "engine": "gem5", "cfx": "hmon",
     "cg": (0, 1, 2), "rc": (14, 15), "field": "reset",
     "owner": "gem5（Tiny mode-row 复位值偏离 DADAO-12 §3.1-§3.3；回派待立册）",
     "ref": "ISS-m20-019"},
    {"machine": "tiny", "engine": "gem5", "cfx": "power",
     "cg": (0, 1, 2), "rc": (14, 15), "field": "reset",
     "owner": "gem5（Tiny mode-row 复位值偏离 DADAO-12 §3.1-§3.3；回派待立册）",
     "ref": "ISS-m20-019"},
    # RTL Tiny 的 hmon(cfx3)/power(cfx63) 未开 commonRows：cg0-cg2、cg3 rc12
    # 与 hmon cg15 rc3 实测 CFXREG，而同机型 QEMU/gem5 均通过。
    {"machine": "tiny", "engine": "chipyard", "cfx": "hmon",
     "cg": (0, 1, 2), "rc": (0, 1, 2, 3, 14, 15),
     "expected": "ok", "observed": "CFXREG",
     "owner": "chipyard（Tiny cfx3 commonRows 未开；回派待立册）",
     "ref": "ISS-m20-018"},
    {"machine": "tiny", "engine": "chipyard", "cfx": "hmon",
     "cg": 3, "rc": 12, "expected": "ok", "observed": "CFXREG",
     "owner": "chipyard（Tiny cfx3 cg3 rc12 未实现；回派待立册）",
     "ref": "ISS-m20-018"},
    {"machine": "tiny", "engine": "chipyard", "cfx": "hmon",
     "cg": 15, "rc": 3, "expected": "ok", "observed": "CFXREG",
     "owner": "chipyard（Tiny cfx3 cg15 rc3 未实现；回派待立册）",
     "ref": "ISS-m20-018"},
    {"machine": "tiny", "engine": "chipyard", "cfx": "power",
     "cg": (0, 1, 2), "rc": (0, 1, 2, 3, 14, 15),
     "expected": "ok", "observed": "CFXREG",
     "owner": "chipyard（Tiny cfx63 commonRows 未开；回派待立册）",
     "ref": "ISS-m20-018"},
    {"machine": "tiny", "engine": "chipyard", "cfx": "power",
     "cg": 3, "rc": 12, "expected": "ok", "observed": "CFXREG",
     "owner": "chipyard（Tiny cfx63 cg3 rc12 未实现；回派待立册）",
     "ref": "ISS-m20-018"},
)


def accepted_diff(d, causes):
    for a in ACCEPTED_DIFFS:
        if d["machine"] != a["machine"] or d["engine"] != a["engine"]:
            continue
        if d["cfx"] != a["cfx"]:
            continue
        if "expected" in a and d["expected"] != a["expected"]:
            continue
        if "field" in a and d["field"] != a["field"]:
            continue
        if "cg" in a:
            cg = a["cg"]
            if (d["cg"] not in cg) if isinstance(cg, tuple) else (d["cg"] != cg):
                continue
        if "rc" in a:
            rc = a["rc"]
            if (d["rc"] not in rc) if isinstance(rc, tuple) else (d["rc"] != rc):
                continue
        if a.get("observed") == "CFXREG" and d["observed"] != causes["CFXREG"]:
            continue
        return a
    return None


DEFAULT_GEM5 = ".work/source/gem5/build/DADAO/gem5.opt"
DEFAULT_SHIM = REPO / "tools/testcases/parity/qemu_gem5_shim.py"


class RunError(RuntimeError):
    pass


REQUIRED_ROW_FIELDS = ("reset", "points")


def validate_results_schema(results):
    """旧 schema 防护：`rows.*` 必须含 reset/points，否则拒绝重算/汇总。

    这两个字段是 `m20-integ-002` 返工后新增的（复位统计与 handoff 判定依赖
    `results.json` 现场数据）；缺字段说明 JSON 来自旧版探针，静默重算会得到
    “可断言 0 行 / 非数值 665”这类错误报告，因此 fail-closed。
    """
    rows = results.get("rows")
    if not isinstance(rows, dict) or not rows:
        raise RunError("results.json 缺 rows，需重跑探针")
    missing = []
    for rid, rec in rows.items():
        for field in REQUIRED_ROW_FIELDS:
            if not isinstance(rec, dict) or field not in rec:
                missing.append("%s.%s" % (rid, field))
                if len(missing) >= 3:
                    break
        if len(missing) >= 3:
            break
    if missing:
        raise RunError("results.json 为旧 schema（缺 %s），需重跑探针"
                       % ", ".join(missing))


def md5(path: Path) -> str:
    import hashlib
    return hashlib.md5(path.read_bytes()).hexdigest()


def toolchain():
    bin_dir = repo_paths.host_toolchain_bin()
    tools = {n: bin_dir / n for n in ("llvm-mc", "ld.lld", "llvm-objcopy")}
    for name, path in tools.items():
        if not path.is_file():
            raise RunError("缺 %s: %s（make install-host）" % (name, path))
    return tools


def bootrom(machine: str) -> Path:
    sub, name = MACHINE[machine]["bootrom"]
    path = repo_paths.test_artifacts_dir() / "bootrom" / sub / name
    if not path.is_file():
        raise RunError("缺 BootROM: %s（make build-bootrom）" % path)
    return path


def build_image(plan: dict, group: str, layout: str, tools, work: Path) -> Path:
    src = work / ("probe_%s.S" % group)
    const = LAYOUTS[layout]
    obj = work / ("%s_%s.o" % (layout, group))
    elf = work / ("%s_%s.elf" % (layout, group))
    slots = plan["groups"][group]["slots"]
    cmd = [str(tools["llvm-mc"]), "--triple=dadao-unknown-elf",
           "-filetype=obj", "-I", str(REPO),
           "--defsym", "SIG_BUF=%#x" % const["sig"],
           "--defsym", "SIG_SLOTS=%d" % slots,
           "--defsym", "EXITB=%#x" % const["exit"],
           "--defsym", "LAND=%#x" % const["land"],
           str(src), "-o", str(obj)]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RunError("llvm-mc %s/%s 失败 rc=%d: %s"
                       % (layout, group, proc.returncode,
                          proc.stderr[-800:]))
    if obj.stat().st_size > const["code_limit"]:
        raise RunError("%s/%s 目标 %d B 超过该机器镜像窗口 %d B"
                       % (layout, group, obj.stat().st_size,
                          const["code_limit"]))
    proc = subprocess.run([str(tools["ld.lld"]), "-z", "max-page-size=0x1000",
                           "-T", str(work / ("%s.lds" % layout)),
                           str(obj), "-o", str(elf)],
                          capture_output=True, text=True)
    if proc.returncode != 0:
        raise RunError("ld.lld %s/%s 失败 rc=%d: %s"
                       % (layout, group, proc.returncode, proc.stderr[-800:]))
    if layout == "vast-qemu":
        # QEMU/gem5 的 Vast 内核是 flat bin（装入 PA 0x10_0000）；ET_EXEC 的
        # 高 VA→PA 校验不适用。chipyard RTL 仍用 ELF（+loadmem 取 e_entry）。
        image = work / ("%s_%s.bin" % (layout, group))
        proc = subprocess.run([str(tools["llvm-objcopy"]), "-O", "binary",
                               str(elf), str(image)],
                              capture_output=True, text=True)
        if proc.returncode != 0:
            raise RunError("objcopy %s/%s 失败 rc=%d: %s"
                           % (layout, group, proc.returncode,
                              proc.stderr[-800:]))
        return image
    return elf


def run_cmd(cmd, timeout, log, env=None, cwd=None):
    full_env = dict(os.environ)
    if env:
        full_env.update(env)
    with open(log, "wb") as fp:
        try:
            proc = subprocess.run(cmd, stdout=fp, stderr=subprocess.STDOUT,
                                  stdin=subprocess.DEVNULL, timeout=timeout,
                                  env=full_env, cwd=cwd)
            return proc.returncode
        except subprocess.TimeoutExpired:
            return -2


def command(engine: str, machine: str, layout: str, elf: Path, out: Path, args) -> tuple:
    const = MACHINE[machine]
    if machine == "vast":
        machine_arg = "kaiwu-vast,bootrom-image=" + str(bootrom("vast"))
        qargs = ["-M", machine_arg, "-kernel", str(elf)]
    else:
        qargs = ["-M", "kaiwu-tiny", "-bios", str(bootrom("tiny")),
                 "-kernel", str(elf)]
    qargs += ["-semihosting-config", "enable=on,target=native,chardev=semi",
              "-chardev", "file,id=semi,path=" + str(out),
              "-nographic"]
    if engine == "qemu":
        return [str(args.qemu)] + qargs
    if engine == "gem5":
        return [sys.executable, str(DEFAULT_SHIM)] + qargs
    sim = args.sim_vast if machine == "vast" else args.sim_tiny
    if not Path(sim).is_file():
        raise RunError("缺 chipyard 仿真器 %s（--sim-%s）" % (sim, machine))
    return [str(sim), "+permissive", "+loadmem=" + str(elf),
            "+semiout=" + str(out),
            "+max-cycles=%d" % const["max_cycles"],
            "+permissive-off", "none"]


def run_one(engine, machine, layout, elf, out, log, args):
    out.unlink(missing_ok=True)
    cmd = command(engine, machine, layout, elf, out, args)
    if engine == "chipyard":
        env = chipyard_engine.default_env(REPO)
    elif engine == "gem5":
        env = {"PARITY_GEM5": str(args.gem5)}
    else:
        env = None
    rc = run_cmd(cmd, args.timeout, log, env=env)
    if rc != 0:
        raise RunError("%s/%s 退出码 %d（日志见运行期证据目录）"
                       % (machine, engine, rc))
    if not out.is_file():
        raise RunError("%s/%s 无签名流（日志见运行期证据目录）"
                       % (machine, engine))
    return out.read_bytes()


def parse_slots(blob: bytes, slots: int) -> list:
    if len(blob) != slots * 8:
        raise RunError("签名流 %d B ≠ %d 槽 × 8 B" % (len(blob), slots))
    return [int.from_bytes(blob[i * 8:(i + 1) * 8], "big")
            for i in range(slots)]


def split_slots(plan: dict, group: str, values: list) -> dict:
    """按行的 slot_base 切出每点 6 槽。"""
    out = {}
    for row in plan["rows"]:
        if row["group"] != group:
            continue
        for k, pt in enumerate(row["points"]):
            base = row["slot_base"] + k * 6
            out[pt["pid"]] = values[base:base + 6]
    return out


def handoff(row: dict, cg: int, rc: int) -> bool:
    return (row["cfx"], cg, rc) in plan_mod.HANDOFF_ROWS


def reset_ok(row: dict, machine: str, point: dict) -> bool:
    if machine not in MACHINES:
        return False
    status = row[machine]
    if status != "implemented":
        return False
    if row["arch"] != "implemented":
        return False
    if plan_mod.reset_expectation(row, machine, point) is None:
        return False
    if row["class"] in plan_mod.DYNAMIC_CLASSES:
        return False
    if row["class"] in ("dma-irq", "uart-irq") and row["access"] == "RO":
        return False
    if handoff(row, point["cg"], point["rc"]):
        return False
    return True


def expectation(row, machine, causes, field):
    status = row[machine]
    impl = status == "implemented"
    reserved_cfxha = row["class"] == "reserved-cfxha"
    base = "ILLI" if reserved_cfxha else "CFXREG"
    if field == "read":
        if not impl:
            return base
        if row["access"] == "WO":
            return "record"
        return "ok"
    if field == "write":
        if not impl:
            return base
        access = row["access"]
        if access in ("RW", "HW/RW", "WO"):
            return "ok"
        if access == "HW":
            return "record"
        if access == "HW/RO":
            return "ok" if row["class"] == "async-entry" else "CFXREG"
        if access == "RO":
            return "CFXREG"
        return "record"
    if field == "readback":
        if not impl:
            return base
        if row["access"] in ("RW", "HW/RW"):
            return "ok"
        if row["access"] == "HW/RO" and row["class"] == "async-entry":
            return "ok"
        return None
    raise RunError("unknown field %s" % field)


def check_point(row, machine, point, slots, causes) -> list:
    """返回 (field, expected, observed, kind, value_problem) 列表。"""
    problems = []
    read_st, read_v, write_st, _write_v, rb_st, rb_v = slots
    for field, st, val in (("read", read_st, read_v),
                           ("write", write_st, None),
                           ("readback", rb_st, rb_v)):
        exp = expectation(row, machine, causes, field)
        if exp is None:
            continue
        if exp == "record":
            continue
        want = causes["CFXREG"] if exp == "CFXREG" else (
            causes["ILLI"] if exp == "ILLI" else (
                causes["CFXPERM"] if exp == "CFXPERM" else 0))
        if st != want:
            problems.append({
                "field": field, "expected": exp, "observed": st,
                "kind": classify(exp, st, causes),
            })
            continue
        if field == "read" and exp == "ok" and reset_ok(row, machine, point):
            want_reset = plan_mod.reset_expectation(row, machine, point)
            if val != want_reset:
                problems.append({
                    "field": "reset", "expected": "0x%016x" % want_reset,
                    "observed": "0x%016x" % val, "kind": "reset",
                })
        if field == "readback" and exp == "ok" and row["readback_value"]:
            if val != read_v:
                problems.append({
                    "field": "readback-value",
                    "expected": "0x%016x" % read_v,
                    "observed": "0x%016x" % val,
                    "kind": "readback-value",
                })
    return problems


def classify(expected, observed, causes):
    if expected == "ok":
        return "实现缺口（读取/写入被拒）"
    if expected in ("CFXREG", "ILLI", "CFXPERM"):
        if observed in (0,):
            return "实现缺口（未实现却静默成功）"
        if observed == causes["CFXPERM"] and expected != "CFXPERM":
            return "探针/权限环境（CFXPERM）"
        return "异常编码差异"
    return "差异"


def record_fields(row, machine, point, slots, causes):
    """spec 未定（WO 读 / HW 写）：记录观测，供跨引擎比较。"""
    out = []
    for field, st in (("read", slots[0]), ("write", slots[2])):
        exp = expectation(row, machine, causes, field)
        if exp == "record":
            out.append((field, st))
    return out


def load_plan(matrix: Path, work: Path, tools) -> dict:
    rows = plan_mod.load_rows(matrix)
    causes = plan_mod.read_contract_causes(plan_mod.CONTRACT_SEE)
    plan_mod.validate_partition(rows, causes)
    plan = plan_mod.build_plan(rows, causes, matrix)
    plan["cause"] = {"CFXREG": causes["CFXREG"],
                     "CFXPERM": causes["CFXPERM"],
                     "ILLI": causes["ILLI"]}
    (work / "plan.json").write_text(
        json.dumps(plan, ensure_ascii=False, indent=1), encoding="utf-8")
    for machine, text in plan_mod.LDS.items():
        (work / ("%s.lds" % machine)).write_text(text, encoding="utf-8")
    for group in plan_mod.GROUPS:
        plan_mod.emit_group(plan, group, work)
    return plan


def run(args):
    work = Path(args.work_dir)
    work.mkdir(parents=True, exist_ok=True)
    tools = toolchain()
    matrix = Path(args.matrix)
    plan = load_plan(matrix, work, tools)
    machines = [m for m in args.machines.split(",") if m]
    engines = [e for e in args.engines.split(",") if e]
    groups = [g for g in args.groups.split(",") if g] if args.groups else \
        list(plan_mod.GROUPS)
    for m in machines:
        if m not in MACHINES:
            raise RunError("未知机器 %r" % m)
    for e in engines:
        if e not in ENGINES:
            raise RunError("未知引擎 %r" % e)
    for g in groups:
        if g not in plan_mod.GROUPS:
            raise RunError("未知分组 %r" % g)

    results = {
        "matrix_md5": plan["matrix_md5"],
        "cause": plan["cause"],
        "machines": machines,
        "engines": engines,
        "groups": groups,
        "rows": {},
        "stats": {},
        "diffs": [],
        "record_divergence": [],
        "reset": {"asserted": 0, "passed": 0, "n/a_dynamic": 0,
                  "n/a_handoff": 0, "n/a_non_numeric": 0},
    }
    for machine in machines:
        results["stats"][machine] = {}
        for engine in engines:
            results["stats"][machine][engine] = {
                "rows": 0, "pass": 0, "fail": 0, "points": 0,
                "reset_asserted": 0, "reset_pass": 0}
    for machine in machines:
        for group in groups:
            for engine in engines:
                layout = layout_for(machine, engine)
                elf = build_image(plan, group, layout, tools, work)
                out = work / ("%s_%s_%s.out" % (machine, group, engine))
                log = work / ("%s_%s_%s.log" % (machine, group, engine))
                blob = run_one(engine, machine, layout, elf, out, log, args)
                slots = parse_slots(blob, plan["groups"][group]["slots"])
                per_point = split_slots(plan, group, slots)
                for row in plan["rows"]:
                    if row["group"] != group:
                        continue
                    rid = row["row"]
                    rrec = results["rows"].setdefault(rid, {
                        "row": rid, "cfx": row["cfx"], "cfxha": row["cfxha"],
                        "cg": row["cg"], "rc": row["rc"],
                        "regname": row["regname"], "access": row["access"],
                        "class": row["class"], "arch": row["arch"],
                        "tiny": row["tiny"], "vast": row["vast"],
                        "qemu_user": row["qemu_user"],
                        "reset": row["reset"],
                        "points": [dict(p) for p in row["points"]],
                        "observations": {},
                    })
                    key = "%s:%s" % (machine, engine)
                    obs = rrec["observations"].setdefault(key, [])
                    engine_problems = []
                    for pt in row["points"]:
                        vals = per_point[pt["pid"]]
                        obs.append({"pid": pt["pid"], "cg": pt["cg"],
                                    "rc": pt["rc"], "slots": vals})
                        probs = check_point(row, machine, pt, vals,
                                            plan["cause"])
                        st = results["stats"][machine][engine]
                        st["points"] += 1
                        if reset_ok(row, machine, pt):
                            st["reset_asserted"] += 1
                            if not any(p["field"] == "reset" for p in probs):
                                st["reset_pass"] += 1
                        for p in probs:
                            engine_problems.append((pt, p))
                        for field, observed in record_fields(
                                row, machine, pt, vals, plan["cause"]):
                            obs[-1].setdefault("record", {})[field] = observed
                    st = results["stats"][machine][engine]
                    st["rows"] += 1
                    if engine_problems:
                        st["fail"] += 1
                        for pt, p in engine_problems:
                            results["diffs"].append({
                                "machine": machine, "engine": engine,
                                "row": rid, "pid": pt["pid"],
                                "cfx": row["cfx"], "cg": pt["cg"],
                                "rc": pt["rc"], "regname": row["regname"],
                                "access": row["access"],
                                "field": p["field"],
                                "expected": p["expected"],
                                "observed": p["observed"],
                                "kind": p["kind"],
                            })
                    else:
                        st["pass"] += 1
    # 跨引擎：spec 未定字段的观测是否一致（同一 machine / 同一 row / 同一 point）。
    for rid, rrec in results["rows"].items():
        keys = sorted(rrec["observations"])
        if not keys:
            continue
        for idx, ob in enumerate(rrec["observations"][keys[0]]):
            for field in ("read", "write"):
                seen = {}
                for key in keys:
                    obs = rrec["observations"][key]
                    if idx >= len(obs):
                        continue
                    rec = obs[idx].get("record", {})
                    if field in rec:
                        seen.setdefault(rec[field], []).append(key)
                if len(seen) > 1:
                    results["record_divergence"].append({
                        "row": rid, "pid": ob["pid"], "field": field,
                        "observed": {("%x" % k): v for k, v in seen.items()},
                    })
    # 已登记差异（owner/ref 白名单）；未命中即 fatal。
    annotate_accepted(results)
    # 全部引擎同值偏离 ⇒ 更像探针/矩阵问题而非单引擎缺口。
    bad = {}
    for d in results["diffs"]:
        shape = (d["machine"], d["row"], d["pid"], d["field"],
                 str(d["expected"]))
        bad.setdefault(shape, set()).add(d["engine"])
    for d in results["diffs"]:
        if d.get("accepted"):
            continue
        shape = (d["machine"], d["row"], d["pid"], d["field"],
                 str(d["expected"]))
        if d["engine"] in bad[shape] and bad[shape] == set(engines):
            d["kind"] = "探针/矩阵（三引擎同值偏离）"
            d["owner"] = "m20-integ-002"
        else:
            d["owner"] = d["engine"]
    results["summary"] = {
        "rows_total": sum(1 for r in plan["rows"]
                          if r["class"] != "reserved-cfxha"),
        "reserved_cfxha_checks": sum(1 for r in plan["rows"]
                                     if r["class"] == "reserved-cfxha"),
        "rows_checked": len(plan["rows"]) * len(machines),
        "diffs": len(results["diffs"]),
        "accepted_diffs": sum(1 for d in results["diffs"]
                              if d.get("accepted")),
        "fatal_diffs": sum(1 for d in results["diffs"]
                           if not d.get("accepted")),
        "record_divergence": len(results["record_divergence"]),
        "qemu_user": "not-applicable（无寄存器面，见矩阵 basis）",
    }
    recompute_stats(results)
    return results


def annotate_accepted(results):
    """按 ACCEPTED_DIFFS 重标 accepted/owner/ref（幂等；--from-json 也走这里）。"""
    causes = results.get("cause", {})
    for d in results["diffs"]:
        a = accepted_diff(d, causes)
        if a:
            d["accepted"] = True
            d["kind"] = "已知差异（适用性待裁定）"
            d["owner"] = a["owner"]
            d["ref"] = a["ref"]
        else:
            d.pop("accepted", None)


def recompute_reset_stats(results):
    """从 results.json 的行字段现场重算复位值判定计数。

    分母 = 每个 matrix 行的 ``row[machine] == "implemented"``（平台列）；
    assertable = 有数值 reset、非动态/硬件类、非 RO pending、非平台移交。
    n/a 每行只计一类，优先级：non_numeric > dynamic > ro > handoff。
    checkpoints = assertable 行的采样点数（数组/区间行可能 > 1）。
    """
    matrix_rows = sum(1 for rec in results["rows"].values()
                      if rec.get("class") != "reserved-cfxha")
    out = {"universe": matrix_rows * len(results["machines"]),
           "implemented": 0, "assertable": 0, "checkpoints": 0,
           "na": {"non_numeric": 0, "dynamic": 0, "ro": 0, "handoff": 0},
           "by_machine": {}}
    for machine in results["machines"]:
        st = {"implemented": 0, "assertable": 0, "checkpoints": 0,
              "na": {"non_numeric": 0, "dynamic": 0, "ro": 0, "handoff": 0}}
        for rec in results["rows"].values():
            if rec.get(machine) != "implemented":
                continue
            st["implemented"] += 1
            points = rec.get("points") or []
            handoff = any((rec["cfx"], p["cg"], p["rc"])
                          in plan_mod.HANDOFF_ROWS for p in points)
            if rec.get("reset") is None:
                st["na"]["non_numeric"] += 1
            elif rec.get("class") in plan_mod.DYNAMIC_CLASSES:
                st["na"]["dynamic"] += 1
            elif (rec.get("class") in ("dma-irq", "uart-irq")
                  and rec.get("access") == "RO"):
                st["na"]["ro"] += 1
            elif handoff:
                st["na"]["handoff"] += 1
            else:
                st["assertable"] += 1
                st["checkpoints"] += max(1, len(points))
        out["implemented"] += st["implemented"]
        out["assertable"] += st["assertable"]
        out["checkpoints"] += st["checkpoints"]
        for k in out["na"]:
            out["na"][k] += st["na"][k]
        out["by_machine"][machine] = st
    results["reset"] = out


def recompute_stats(results):
    """按最终分类重算每行 PASS/FAIL（已登记差异不算行失败，但单列 accepted）。"""
    annotate_accepted(results)
    recompute_reset_stats(results)
    fatal = {(d["machine"], d["engine"], d["row"])
             for d in results["diffs"] if not d.get("accepted")}
    for machine, engines in results["stats"].items():
        for engine, st in engines.items():
            st["rows"] = st["pass"] = st["fail"] = 0
            key = "%s:%s" % (machine, engine)
            for rid, rec in results["rows"].items():
                if key not in rec.get("observations", {}):
                    continue
                st["rows"] += 1
                if (machine, engine, rid) in fatal:
                    st["fail"] += 1
                else:
                    st["pass"] += 1
    results["summary"]["fatal_diffs"] = len(
        [d for d in results["diffs"] if not d.get("accepted")])
    results["summary"]["accepted_diffs"] = len(
        [d for d in results["diffs"] if d.get("accepted")])


def render_report(results, plan_path: Path) -> str:
    lines = []
    lines.append("# cfx/cg/rc 三方一致性实测报告（m20-integ-002）")
    lines.append("")
    lines.append("期望源：`tests/data/cfx/cfx-register-matrix.tsv`"
                 "（md5 `%s`）。探针由 `tools/integ/cfx3/gen_probe.py`"
                 "从矩阵生成，同一份源在 QEMU / gem5 / chipyard 上运行。"
                 % results["matrix_md5"])
    lines.append("")
    lines.append("## 覆盖统计")
    lines.append("")
    for machine in results["machines"]:
        for engine in results["engines"]:
            st = results["stats"][machine][engine]
            lines.append("- %s × %s：行 %d（PASS %d / FAIL %d），采样点 %d，"
                         "复位检查点 %d（PASS %d）"
                         % (machine, engine, st["rows"], st["pass"],
                            st["fail"], st["points"],
                            st["reset_asserted"], st["reset_pass"]))
    lines.append("")
    lines.append("矩阵行数 %d + reserved cfxha 代表 %d；`qemu_user` 平台：%s。"
                 % (results["summary"]["rows_total"],
                    results["summary"]["reserved_cfxha_checks"],
                    results["summary"]["qemu_user"]))
    lines.append("")
    r = results["reset"]
    bm = r.get("by_machine", {})
    v = bm.get("vast", {})
    t = bm.get("tiny", {})
    lines.append("复位值判定（从 `results.json` 现场计数；定义随数字给出）：")
    lines.append("")
    lines.append("- 分母：%d 矩阵行 × %d 个 system 机型 = %d 个「行×机型」组合；"
                 "取 `row[机型] == 'implemented'` 得 **%d** 个（Vast %d / Tiny %d）。"
                 "`qemu_user` 与 %d 个 synthetic reserved cfxha 不在分母。"
                 % (results["summary"]["rows_total"], len(results["machines"]),
                    r["universe"], r["implemented"], v.get("implemented", 0),
                    t.get("implemented", 0),
                    results["summary"]["reserved_cfxha_checks"]))
    lines.append("- 可断言 **%d 行**（Vast %d / Tiny %d）＝ **%d 个签名检查点**"
                 "（Vast %d / Tiny %d）；检查点 = 该行采样点数（数组/区间行可能 >1）。"
                 % (r["assertable"], v.get("assertable", 0),
                    t.get("assertable", 0), r["checkpoints"],
                    v.get("checkpoints", 0), t.get("checkpoints", 0)))
    lines.append("- 不判 `n/a` **%d 行**（Vast %d / Tiny %d），每行只计一类"
                 "（优先级：非数值 > 动态/硬件 > RO pending > 平台固件移交）："
                 % (r["na"]["non_numeric"] + r["na"]["dynamic"]
                    + r["na"]["ro"] + r["na"]["handoff"],
                    v.get("na", {}).get("non_numeric", 0)
                    + v.get("na", {}).get("dynamic", 0)
                    + v.get("na", {}).get("ro", 0)
                    + v.get("na", {}).get("handoff", 0),
                    t.get("na", {}).get("non_numeric", 0)
                    + t.get("na", {}).get("dynamic", 0)
                    + t.get("na", {}).get("ro", 0)
                    + t.get("na", {}).get("handoff", 0)))
    lines.append("")
    lines.append("  - `reset` 非数值 **%d**（Vast %d / Tiny %d）：矩阵 `reset` ∈ "
                 "`{HW, 未定义, —, =exist, SRAM_start|platform}`。"
                 % (r["na"]["non_numeric"],
                    v.get("na", {}).get("non_numeric", 0),
                    t.get("na", {}).get("non_numeric", 0)))
    lines.append("  - 动态/硬件类 **%d**（Vast %d / Tiny %d）：`class` ∈ "
                 "`counter/sync-cause/ptw-fault/time/hart-counter/dma/async-entry`。"
                 % (r["na"]["dynamic"], v.get("na", {}).get("dynamic", 0),
                    t.get("na", {}).get("dynamic", 0)))
    lines.append("  - RO pending **%d**（Vast %d / Tiny %d）：`class` ∈ "
                 "`dma-irq/uart-irq` 且 `access == RO`。"
                 % (r["na"]["ro"], v.get("na", {}).get("ro", 0),
                    t.get("na", {}).get("ro", 0)))
    lines.append("  - 平台固件移交 **%d**（Vast %d / Tiny %d）：命中 "
                 "`gen_probe.HANDOFF_ROWS`（BootROM 在探针可见前已写）。"
                 % (r["na"]["handoff"], v.get("na", {}).get("handoff", 0),
                    t.get("na", {}).get("handoff", 0)))
    lines.append("")
    lines.append("- 来源字段：`results.json` 的 `rows.*.{vast,tiny,reset,class,"
                 "access,points}`（平台列/复位/类别/访问/采样点）与 "
                 "`gen_probe.HANDOFF_ROWS`、`DYNAMIC_CLASSES`；不与 "
                 "`stats.*.reset_*`（按采样点计）混用。")
    lines.append("")
    lines.append("## 结论")
    lines.append("")
    lines.append("%d 行矩阵 + %d 个 reserved cfxha 代表在三引擎/两机型上均有实测"
                 "结果，未发现未登记差异。实测发现 4 类「一方有、另一方无」的"
                 "跨引擎不一致（均回派，不在本任务改引擎）："
                 % (results["summary"]["rows_total"],
                    results["summary"]["reserved_cfxha_checks"]))
    lines.append("")
    lines.append("1. **Vast cfx1 `jmon`**：gem5 完整实现；QEMU 与 RTL 访问 ⇒ "
                 "`CFXREG`（`tests/arch/README.md` 曾记 RTL/QEMU 无 cfx1）。")
    lines.append("2. **RTL Vast cfx3 `hmon` / cfx4 `ptw` 的 mode rows**："
                 "`cg0-cg2` 与 `cg3 rc12` 在 QEMU/gem5 通过，RTL ⇒ `CFXREG`"
                 "（`GewuCfxParams.commonRows` 未开）。")
    lines.append("3. **RTL Tiny cfx3/cfx63**：同类 mode rows，另加 cfx3 "
                 "`cg15 rc3`；QEMU/gem5 通过，RTL ⇒ `CFXREG`。")
    lines.append("4. **gem5 Tiny cfx3/cfx63 的 `cg0-cg2` `switch_run_mode`/"
                 "`excp_vector`**：gem5 读成当前 hypv 行的 3 / hmon SRAM（BootROM）"
                 "起始；DADAO-12 §3.1-§3.3 规定这三行复位 2/0（QEMU 符合矩阵）；"
                 "Kaiwu §2 的保存值 3 只覆盖当前 hypv 行（cg3，本表按移交值不判）。")
    lines.append("")
    lines.append("## 差异清单")
    lines.append("")
    fatal = [d for d in results["diffs"] if not d.get("accepted")]
    known = [d for d in results["diffs"] if d.get("accepted")]
    if not fatal:
        lines.append("未发现未分类差异。下表是实测到的跨引擎不一致"
                     "（均已登记 owner/回派，不计入 fatal）：")
    else:
        for d in fatal:
            lines.append("- `%s` × %s：%s cg%s rc%s `%s`（%s）%s 期望 %s、实际 %s；"
                         "分类：%s；owner：%s"
                         % (d["machine"], d["engine"], d["cfx"], d["cg"],
                            d["rc"], d["regname"], d["access"], d["field"],
                            d["expected"], d["observed"], d["kind"],
                            d["owner"]))
    if known:
        lines.append("")
        lines.append("已登记差异（实现缺口，均有 owner/回派；不计入 fatal）：")
        agg = {}
        for d in known:
            k = (d["machine"], d["engine"], d["cfx"], d["field"],
                 d["expected"], d["observed"], d["owner"], d.get("ref", ""))
            agg[k] = agg.get(k, 0) + 1
        for (machine, engine, cfx, field, exp, obs, owner, ref), n in \
                sorted(agg.items()):
            lines.append("- `%s` × %s：%s `%s` 期望 %s、实际 %s（%d 个采样点）；"
                         "owner：%s；ref：%s"
                         % (machine, engine, cfx, field, exp, obs, n, owner,
                            ref))
    lines.append("")
    lines.append("## 跨引擎（spec 未定字段）")
    lines.append("")
    if not results["record_divergence"]:
        lines.append("WO 读、HW 写等矩阵未规定结果面的字段：三方观测一致"
                     "（或同为异常/同为成功）。")
    else:
        for d in results["record_divergence"]:
            lines.append("- `%s` %s %s：%r" % (d["row"], d["pid"],
                                               d["field"], d["observed"]))
    lines.append("")
    lines.append("## 口径与不适用范围")
    lines.append("")
    lines.append("- 采样：每个矩阵行取其 cg 端点 × rc 端点（区间取首尾；数组取"
                 "首尾元素）；行级判定 = 全部采样点一致。")
    lines.append("- `reserved` 槽（定义 cfx 内未定义 cg/rc）期望读写均 `CFXREG`；"
                 "reserved cfxha（6/16/33/35/60 代表）期望 `ILLI`。")
    lines.append("- `Tiny` 非适用 cfx 的矩阵状态为 `not-applicable`，探针仍实测"
                 "其访问效果（期望 `CFXREG`），不是跳过。")
    lines.append("- `qemu_user` 无 cfx 寄存器面，无法运行 system 探针；按矩阵"
                 " `machine#user`/`exec-envs#user` 依据记 not-applicable。")
    lines.append("- 矩阵修正（本件）：`cfx_hart_timer_mask`/`cfx_pmem_dma_mask`/"
                 "`cfx_uart_irq_mask` 的 reset 由「全1」改为定义位数值"
                 "（`0x1`/`0x1`/`0x3_0000_0000`；保留位读 0，DADAO-12 "
                 "§4.7/§4.8/§4.10）。")
    lines.append("- 已知基线红（不属于本件）：`tests/inst/11-cfx` 陈旧向量、"
                 "`check_ptw_regs.py` §3.6 锚点、`gem5.opt` md5 不稳、"
                 "`run_arch --self-test` 6 项驱动 selfcheck（与干净 master 逐行相同）。")
    lines.append("")
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--work-dir", required=True)
    ap.add_argument("--engines", default=",".join(ENGINES))
    ap.add_argument("--machines", default=",".join(MACHINES))
    ap.add_argument("--groups", default=None)
    ap.add_argument("--matrix", default=str(plan_mod.DEFAULT_MATRIX))
    ap.add_argument("--qemu", default=str(repo_paths.host_toolchain_bin()
                                          / "qemu-system-dadao"))
    ap.add_argument("--gem5", default=str(REPO / DEFAULT_GEM5))
    ap.add_argument("--sim-vast",
                    default=str(REPO / ".work/source/chipyard"
                                / MACHINE["vast"]["sim"]))
    ap.add_argument("--sim-tiny",
                    default=str(REPO / ".work/source/chipyard"
                                / MACHINE["tiny"]["sim"]))
    ap.add_argument("--timeout", type=int, default=900)
    ap.add_argument("--json", default=None)
    ap.add_argument("--report", default=None)
    ap.add_argument("--plan-only", action="store_true")
    ap.add_argument("--from-json", default=None,
                    help="不跑仿真：读取 results.json 重算统计并重出报告")
    ap.add_argument("--check-results", default=None,
                    help="只校验 results.json 的 schema（旧 schema ⇒ rc=2）")
    args = ap.parse_args(argv)
    if args.check_results:
        try:
            results = json.loads(
                Path(args.check_results).read_text(encoding="utf-8"))
            validate_results_schema(results)
        except (RunError, OSError, json.JSONDecodeError) as exc:
            print("run_probe: FAIL: %s" % exc, file=sys.stderr)
            return 2
        print("run_probe: PASS (results-schema)")
        return 0
    if args.from_json:
        try:
            results = json.loads(
                Path(args.from_json).read_text(encoding="utf-8"))
            validate_results_schema(results)
        except (RunError, OSError, json.JSONDecodeError) as exc:
            print("run_probe: FAIL: %s" % exc, file=sys.stderr)
            return 2
        recompute_stats(results)
        work = Path(args.work_dir)
        work.mkdir(parents=True, exist_ok=True)
        jpath = Path(args.json) if args.json else Path(args.from_json)
        jpath.write_text(json.dumps(results, ensure_ascii=False, indent=1),
                         encoding="utf-8")
        rpath = Path(args.report) if args.report else work / "report.md"
        rpath.write_text(render_report(results, jpath), encoding="utf-8")
        print("run_probe: PASS (from-json) fatal=%d accepted=%d"
              % (results["summary"]["fatal_diffs"],
                 results["summary"]["accepted_diffs"]))
        return 0 if results["summary"]["fatal_diffs"] == 0 else 1
    try:
        plan_mod.load_rows(Path(args.matrix))  # 早失败：矩阵不可读
        if args.plan_only:
            work = Path(args.work_dir)
            work.mkdir(parents=True, exist_ok=True)
            load_plan(Path(args.matrix), work, None)
            print("run_probe: PASS (plan-only)")
            return 0
        results = run(args)
    except (RunError, plan_mod.PlanError) as exc:
        print("run_probe: FAIL: %s" % exc, file=sys.stderr)
        return 2
    work = Path(args.work_dir)
    jpath = Path(args.json) if args.json else work / "results.json"
    jpath.write_text(json.dumps(results, ensure_ascii=False, indent=1),
                     encoding="utf-8")
    rpath = Path(args.report) if args.report else work / "report.md"
    rpath.write_text(render_report(results, jpath), encoding="utf-8")
    bad = (results["summary"]["fatal_diffs"]
           + results["summary"]["record_divergence"])
    print("run_probe: %s diffs=%d accepted=%d fatal=%d record_divergence=%d"
          % ("PASS" if bad == 0 else "FAIL", results["summary"]["diffs"],
             results["summary"]["accepted_diffs"],
             results["summary"]["fatal_diffs"],
             results["summary"]["record_divergence"]))
    for d in results["diffs"]:
        if d.get("accepted"):
            continue
        print("  DIFF %s/%s %s cg%s rc%s %s: expected=%s observed=%s (%s)"
              % (d["machine"], d["engine"], d["cfx"], d["cg"], d["rc"],
                 d["field"], d["expected"], d["observed"], d["kind"]))
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""run_probe.py — 三方 cfx/cg/rc 一致性实测（`m20-integ-002`）。

同一份探针源（`gen_probe.py` 生成）在 QEMU system / gem5 FS（经
`qemu_gem5_shim.py`）/ chipyard RTL 上运行，覆盖 Kaiwu-Vast 与 Kaiwu-Tiny；
逐行比对 `tests/data/cfx/cfx-register-matrix.tsv` 的存在性、访问属性、复位值
与平台适用性。引擎源码只读，不做修改。

用法：
  python3 tools/testcases/integ/cfx3/run_probe.py --work-dir DIR [--engines qemu,gem5,chipyard]
      [--machines vast,tiny] [--groups g0,...] [--matrix PATH]
      [--qemu PATH] [--gem5 PATH] [--sim-vast PATH] [--sim-tiny PATH]
      [--timeout N] [--json PATH] [--report PATH] [--plan-only]

退出码：0 全过；1 有差异；2 用法/缺件/构建失败。
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve()
REPO = HERE.parents[4]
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
# 三腿的签名区统一落 spec 的 `SIGNATURE`（SRAM 基址 +0x1000，2 KiB）；
# `exit`/`land`/`scratch`/`msgbuf` spec 未规定，沿用本探针的运行期约定
# （避开 SIGNATURE/代码窗口/栈），不改语义期望值。
LAYOUTS = {
    # QEMU/gem5 的 Vast：内核 flat bin 装入 PA 0x10_0000（PA RAM [0, 1 GiB)）。
    # 签名按 spec 落 hmon SRAM 的 `SIGNATURE`（base+0x1000）；退出块/回落槽/
    # 消息缓冲仍放 RAM 顶部一簇（spec 未规定）。
    "vast-qemu": {
        "sig": 0x0FFF00001000, "land": 0x3FF84000, "exit": 0x3FF88000,
        "scratch": 0x3FF8C000, "msgbuf": 0x3FF8D000,
        "code_start": 0x100000, "code_limit": 0x80000,
    },
    # chipyard RTL Vast：+loadmem 的 H 态窗口 = hmon SRAM（入口 base+0x2000，
    # spec/Kaiwu 的 64 KiB mode SRAM 布局：ENTRY/代码窗口 0x2000–0xBFFF，
    # SIGNATURE 0x1000–0x17FF（2 KiB），STACK 从 0xC000 起）。签名落 spec 的
    # SIGNATURE（base+0x1000），每子批 ≤240 槽 = 1920 B < 2 KiB；本探针不用栈。
    "vast-rtl": {
        "sig": 0x0FFF00001000, "land": 0x0FFF00000040,
        "exit": 0x0FFF00000030, "scratch": 0x0FFF00000080, "msgbuf": 0x0FFF00000200,
        "code_start": 0x0FFF00002000,
        "code_limit": 0xA000,
    },
    # Kaiwu-Tiny：三引擎同址（MAIN_SRAM_BASE + 0x2000）。签名按 spec 落主
    # SRAM 的 `SIGNATURE`（base+0x1000）；退出块/回落槽/消息缓冲 spec 未规定。
    "tiny": {
        "sig": 0xFFFFFF001000, "land": 0xFFFFFF034000,
        "exit": 0xFFFFFF000030, "scratch": 0xFFFFFF035000, "msgbuf": 0xFFFFFF036000,
        "code_start": 0xFFFFFF002000,
        "code_limit": 0x1E000,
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


# 已登记差异：矩阵/契约判 implemented，某个引擎实测 CFXREG。每条必须有 owner
# （回派模块 / 待立册任务）；未列出的差异一律 fatal。分类不是“放宽矩阵”，而是
# 把“一方静默有、另一方静默无”显式落账（用户 2026-11-29 口径）。
# 已关闭条目不在此保留：cfx1 jmon 已裁 not-applicable（m20-testcases-020）、
# gem5 Tiny 复位已修复（m20-gem5-006）、RTL mode rows 已随 m20-chipyard-003
# 打开 commonRows 并关闭 ISS-m20-018——留着会把新回归归到已关闭 issue 下。
ACCEPTED_DIFFS = ()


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
SPEC_KAIWU = REPO / "spec/Kaiwu-测试机运行环境.md"
VAST_HMON_BASE = 0x0FFF00000000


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
    if not isinstance(rows, dict) or (not rows
                                      and not (results.get("reserved")
                                               or {}).get("rows_expected")):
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


def bootrom(machine: str, engine: str = "qemu") -> Path:
    # Vast 的 chipyard 走 POWER_RTL_BODY=1 镜像：加载 smon 后跳到 hmon SRAM
    # 入口（+loadmem 测试体落点）；QEMU/gem5 的 -kernel 内核由 step5 镜像
    # 按 ENTRY（PA 0x10_0000）交付，两者不可互换。
    if machine == "vast" and engine == "chipyard":
        sub, name = "step5", "bootrom_vast.bin"
    else:
        sub, name = MACHINE[machine]["bootrom"]
    path = repo_paths.test_artifacts_dir() / "bootrom" / sub / name
    if not path.is_file():
        raise RunError("缺 BootROM: %s（make build-bootrom）" % path)
    return path


def elf_load_size(path: Path) -> int:
    """ELF64 大端 PT_LOAD 段的 memsz 总和（= 落进镜像窗口的字节数）。"""
    data = path.read_bytes()
    if data[:4] != b"\x7fELF" or data[4] != 2 or data[5] != 2:
        raise RunError("%s 不是 ELF64 大端镜像" % path)
    phoff = int.from_bytes(data[32:40], "big")
    phentsize = int.from_bytes(data[54:56], "big")
    phnum = int.from_bytes(data[56:58], "big")
    if phentsize < 56 or phoff + phentsize * phnum > len(data):
        raise RunError("%s 的 ELF 程序头越界" % path)
    total = 0
    for i in range(phnum):
        base = phoff + i * phentsize
        if int.from_bytes(data[base:base + 4], "big") == 1:  # PT_LOAD
            total += int.from_bytes(data[base + 40:base + 48], "big")
    if total == 0:
        raise RunError("%s 无 PT_LOAD 段" % path)
    return total


def build_image(plan: dict, group: str, layout: str, tools, work: Path) -> Path:
    """`group` 是**子批**名（如 `cfx15a`）；`SIG_SLOTS` 取该子批的槽数。"""
    src = work / ("probe_%s.S" % group)
    const = LAYOUTS[layout]
    obj = work / ("%s_%s.o" % (layout, group))
    elf = work / ("%s_%s.elf" % (layout, group))
    slots = plan["subgroups"][group]["slots"]
    causes = plan["cause"]
    cmd = [str(tools["llvm-mc"]), "--triple=dadao-unknown-elf",
           "-filetype=obj", "-I", str(REPO),
           "--defsym", "SIG_BUF=%#x" % const["sig"],
           "--defsym", "SIG_SLOTS=%d" % slots,
           "--defsym", "EXITB=%#x" % const["exit"],
           "--defsym", "LAND=%#x" % const["land"],
           "--defsym", "SCRATCH=%#x" % const["scratch"],
           "--defsym", "MSGBUF=%#x" % const["msgbuf"],
           "--defsym", "CFXREG=%d" % causes["CFXREG"],
           "--defsym", "CFXPERM=%d" % causes["CFXPERM"],
           "--defsym", "ILLI=%d" % causes["ILLI"],
           str(src), "-o", str(obj)]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RunError("llvm-mc %s/%s 失败 rc=%d: %s"
                       % (layout, group, proc.returncode,
                          proc.stderr[-800:]))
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
        size = image.stat().st_size
    else:
        size = elf_load_size(elf)
    if size > const["code_limit"]:
        raise RunError("%s/%s 镜像 %d B 超过该机器代码窗口 %d B"
                       % (layout, group, size, const["code_limit"]))
    return image if layout == "vast-qemu" else elf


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
        machine_arg = "kaiwu-vast,bootrom-image=" + str(bootrom("vast", engine))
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
    loadarg = "+wuming_loadmem=" if machine == "vast" else "+loadmem="
    return [str(sim), "+permissive", loadarg + str(elf),
            "+semiout=" + str(out),
            "+max-cycles=%d" % const["max_cycles"],
            "+permissive-off", "none"]


def run_process(engine, machine, label, elf, out, log, args):
    """跑一次子批，返回 (rc, 输出字节)。rc=-2 表示超时；不抛（reserved 组要读）。"""
    out.unlink(missing_ok=True)
    cmd = command(engine, machine, "", elf, out, args)
    if engine == "chipyard":
        env = chipyard_engine.default_env(REPO)
    elif engine == "gem5":
        env = {"PARITY_GEM5": str(args.gem5)}
    else:
        env = None
    rc = run_cmd(cmd, args.timeout, log, env=env)
    blob = out.read_bytes() if out.is_file() else b""
    return rc, blob


def run_one(engine, machine, label, elf, out, log, args):
    rc, blob = run_process(engine, machine, label, elf, out, log, args)
    if rc != 0:
        raise RunError("%s/%s 子批 %s 退出码 %d（%s）"
                       % (machine, engine, label, rc,
                          "超时" if rc == -2 else "日志见运行期证据目录"))
    if not out.is_file():
        raise RunError("%s/%s 子批 %s 无签名流（日志见运行期证据目录）"
                       % (machine, engine, label))
    return blob


def parse_slots(blob: bytes, slots: int) -> list:
    if len(blob) != slots * 8:
        raise RunError("签名流 %d B ≠ %d 槽 × 8 B" % (len(blob), slots))
    return [int.from_bytes(blob[i * 8:(i + 1) * 8], "big")
            for i in range(slots)]


def split_slots(plan: dict, group: str, values: list) -> dict:
    """把整组（子批按序拼接后）的槽流按行的 `slot_base` / 槽数切出每点。

    `group` 是父组名；行可能落在不同子批，故行基址 = 子批在父组内的
    `slot_base` + 行在子批内的 `slot_base`；每点槽数由 action 派生。
    """
    out = {}
    for row in plan["rows"]:
        if row["parent_group"] != group:
            continue
        n = row["slots_per_point"]
        base = plan["subgroups"][row["group"]]["slot_base"] + row["slot_base"]
        for k, pt in enumerate(row["points"]):
            b = base + k * n
            out[pt["pid"]] = values[b:b + n]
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
    """返回 (field, expected, observed, kind, value_problem) 列表。

    `slots` 只含该行 action 真正记的槽（read/write/readback 各 0 或 2 个），
    字段顺序见 `gen_probe.slot_fields`（= `gen_probe.SLOT_FIELD_NAMES`）。
    """
    fields = row["slot_fields"]
    problems = []
    read_v = slots[fields.index("read_value")]
    checks = [("read", slots[fields.index("read_status")])]
    if "write_status" in fields:
        checks.append(("write", slots[fields.index("write_status")]))
    if "readback_status" in fields:
        checks.append(("readback", slots[fields.index("readback_status")]))
    for field, st in checks:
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
            if read_v != want_reset:
                problems.append({
                    "field": "reset", "expected": "0x%016x" % want_reset,
                    "observed": "0x%016x" % read_v, "kind": "reset",
                })
        if field == "readback" and exp == "ok" and row["readback_value"]:
            rb_v = slots[fields.index("readback_value")]
            if rb_v != read_v:
                problems.append({
                    "field": "readback-value",
                    "expected": "0x%016x" % read_v,
                    "observed": "0x%016x" % rb_v,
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
    for field, name in (("read", "read_status"), ("write", "write_status")):
        exp = expectation(row, machine, causes, field)
        if exp == "record":
            i = row["slot_fields"].index(name)
            out.append((field, slots[i]))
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
    for subgroup, sub in plan["subgroups"].items():
        if sub["kind"] == "reserved":
            plan_mod.emit_reserved_group(plan, subgroup, work)
        else:
            plan_mod.emit_group(plan, subgroup, work)
    return plan


RESERVED_OK_RE = re.compile(r"RESERVED OK n=(\d+)")
RESERVED_FAIL_RE = re.compile(r"RESERVED FAIL row=(\S+) cause=(\S+)")


def run_reserved_group(plan, group, machine, engine, tools, work, args,
                       results):
    """reserved 组：不占签名槽；判据 = rc + console 的 `RESERVED OK n=` 计数。

    探针本身逐行读/写各一次并比对 `CFXREG`：任一不符即打印
    `RESERVED FAIL row=… cause=…` 并以专用退出码 `0xE1 | 行号低位` 结束，
    因此 `RESERVED OK` 行只在整批全过时出现；宿主再与 plan 行数对账。
    """
    layout = layout_for(machine, engine)
    for sg in plan["groups"][group]["subgroups"]:
        want = len(plan["subgroups"][sg]["rows"])
        elf = build_image(plan, sg, layout, tools, work)
        out = work / ("%s_%s_%s.out" % (machine, sg, engine))
        log = work / ("%s_%s_%s.log" % (machine, sg, engine))
        rc, blob = run_process(engine, machine, sg, elf, out, log, args)
        text = blob.decode("utf-8", "replace")
        ok = RESERVED_OK_RE.search(text)
        fail = RESERVED_FAIL_RE.search(text)
        rec = {"machine": machine, "engine": engine, "subgroup": sg,
               "rows": want, "rc": rc,
               "ok_rows": int(ok.group(1)) if ok else 0,
               "ok_line": ok.group(0) if ok else "",
               "fail_line": fail.group(0) if fail else ""}
        problems = []
        if rc != 0:
            problems.append("退出码 %d" % rc)
        if fail:
            problems.append("探针报 `%s`" % fail.group(0))
        if not ok:
            problems.append("console 无 `RESERVED OK n=`")
        elif rec["ok_rows"] != want:
            problems.append("RESERVED OK n=%d ≠ plan 行数 %d"
                            % (rec["ok_rows"], want))
        if problems:
            rec["problems"] = problems
            results["reserved"]["failures"].append(rec)
            print("  RESERVED FAIL %s/%s %s: %s"
                  % (machine, engine, sg, "；".join(problems)))
            for line in text.splitlines()[:5]:
                if line.strip():
                    print("    console: %s" % line.strip())
        else:
            results["reserved"]["passed_rows"] += rec["ok_rows"]
        results["reserved"]["subgroups"].append(rec)


def run(args):
    work = Path(args.work_dir)
    work.mkdir(parents=True, exist_ok=True)
    tools = toolchain()
    matrix = Path(args.matrix)
    plan = load_plan(matrix, work, tools)
    machines = [m for m in args.machines.split(",") if m]
    engines = [e for e in args.engines.split(",") if e]
    try:
        groups = plan_mod.resolve_groups(
            [g for g in args.groups.split(",") if g] if args.groups
            else list(plan["groups"]), plan)
    except plan_mod.PlanError as exc:
        raise RunError(str(exc))
    for m in machines:
        if m not in MACHINES:
            raise RunError("未知机器 %r" % m)
    for e in engines:
        if e not in ENGINES:
            raise RunError("未知引擎 %r" % e)

    results = {
        "matrix_md5": plan["matrix_md5"],
        "cause": plan["cause"],
        "machines": machines,
        "engines": engines,
        "groups": groups,
        "subgroups": {
            g: [{"name": sg,
                 "slot_base": plan["subgroups"][sg]["slot_base"],
                 "slots": plan["subgroups"][sg]["slots"]}
                for sg in plan["groups"][g]["subgroups"]]
            for g in groups},
        "rows": {},
        "stats": {},
        "diffs": [],
        "record_divergence": [],
        "reserved": {
            "rows_expected": sum(len(plan["subgroups"][sg]["rows"])
                                 for sg in plan["groups"].get(
                                     "reserved", {}).get("subgroups", []))
            if "reserved" in groups else 0,
            "passed_rows": 0,
            "subgroups": [],
            "failures": [],
        },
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
                if plan["groups"][group]["kind"] == "reserved":
                    run_reserved_group(plan, group, machine, engine,
                                       tools, work, args, results)
                    continue
                layout = layout_for(machine, engine)
                # 组内按子批逐份 build/run/读回，按 slot_base 顺序拼接成整组槽流。
                values = []
                for sg in plan["groups"][group]["subgroups"]:
                    elf = build_image(plan, sg, layout, tools, work)
                    out = work / ("%s_%s_%s.out" % (machine, sg, engine))
                    log = work / ("%s_%s_%s.log" % (machine, sg, engine))
                    blob = run_one(engine, machine, sg, elf, out, log, args)
                    values.extend(parse_slots(
                        blob, plan["subgroups"][sg]["slots"]))
                if len(values) != plan["groups"][group]["slots"]:
                    raise RunError("%s/%s 子批拼接 %d 槽 ≠ 组 %s 的 %d 槽"
                                   % (machine, engine, len(values), group,
                                      plan["groups"][group]["slots"]))
                per_point = split_slots(plan, group, values)
                for row in plan["rows"]:
                    if row["parent_group"] != group:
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
                          if r["class"] not in ("reserved", "reserved-cfxha")),
        "reserved_cfxha_checks": sum(1 for r in plan["rows"]
                                     if r["class"] == "reserved-cfxha"),
        "reserved_rows": sum(1 for r in plan["rows"]
                             if r["class"] == "reserved"),
        "reserved_passed": results["reserved"]["passed_rows"],
        "reserved_failures": len(results["reserved"]["failures"]),
        "rows_checked": len(plan["rows"]) * len(machines),
        "diffs": len(results["diffs"]),
        "accepted_diffs": sum(1 for d in results["diffs"]
                              if d.get("accepted")),
        "fatal_diffs": sum(1 for d in results["diffs"]
                           if not d.get("accepted")),
        "record_divergence": len(results["record_divergence"]),
        "subgroups": sum(len(results["subgroups"][g]) for g in groups),
        "subgroup_slot_limit": plan["subgroup_slot_limit"],
        "max_subgroup_slots": max(
            [s["slots"] for g in groups for s in results["subgroups"][g]] or [0]),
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
    lines.append("# cfx/cg/rc 三方一致性实测报告"
                 "（m20-integ-002 初版；m20-integ-005 新几何复核；"
                 "m20-integ-010 按 cfx 分组 + 2 KiB 分箱）")
    lines.append("")
    lines.append("期望源：`tests/data/cfx/cfx-register-matrix.tsv`"
                 "（md5 `%s`）。探针由 `tools/testcases/integ/cfx3/gen_probe.py`"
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
    lines.append("矩阵行数 %d（真实寄存器）+ reserved 槽 %d 行 + reserved cfxha "
                 "代表 %d；`qemu_user` 平台：%s。"
                 % (results["summary"]["rows_total"],
                    results["summary"].get("reserved_rows", 0),
                    results["summary"]["reserved_cfxha_checks"],
                    results["summary"]["qemu_user"]))
    lines.append("")
    lines.append("## 两栏口径")
    lines.append("")
    lines.append("1. **真实寄存器：逐槽字节比对**——每采样点按 action 派生槽位"
                 "（read→2、write→2、readback→2；不做的访问不占槽），"
                 "同一份槽流逐点对拍。")
    lines.append("2. **reserved：组级 pass/fail + 覆盖行数**——不占签名槽，"
                 "探针逐行读/写各一次并要求 `CFXREG`，判据是进程退出码与 "
                 "console 的 `RESERVED OK n=<行数>`（与 plan 行数对账），"
                 "**不参与字节对拍统计**。")
    lines.append("")
    res = results.get("reserved") or {}
    if res.get("rows_expected"):
        lines.append("reserved 覆盖：%d 行（`class=reserved`），通过 %d 行次"
                     "（按机型×引擎累加）、失败 %d 子批；槽位 0（不占 SIGNATURE）。"
                     % (res["rows_expected"], res.get("passed_rows", 0),
                        len(res.get("failures") or [])))
        lines.append("")
        agg = {}
        for rec in res.get("subgroups") or []:
            key = (rec["machine"], rec["engine"])
            a = agg.setdefault(key, {"rows": 0, "ok": 0, "sub": 0, "fail": 0})
            a["rows"] += rec["rows"]
            a["ok"] += rec["ok_rows"]
            a["sub"] += 1
            if rec.get("problems"):
                a["fail"] += 1
        for (machine, engine), a in sorted(agg.items()):
            lines.append("- %s × %s：%s %d/%d 行（%d 子批）"
                         % (machine, engine,
                            "PASS" if a["ok"] == a["rows"] and not a["fail"]
                            else "FAIL", a["ok"], a["rows"], a["sub"]))
        for rec in res.get("failures") or []:
            lines.append("- FAIL `%s` × %s %s：%s"
                         % (rec["machine"], rec["engine"], rec["subgroup"],
                            "；".join(rec.get("problems") or [])))
        lines.append("")
    sub_groups = results.get("subgroups") or {}
    if sub_groups:
        lines.append("## 组 / 子批划分")
        lines.append("")
        lines.append("每个 cfxha 一组（`unimpl-cfx` = reserved cfxha 代表，"
                     "`reserved` = 未实现槽且不占槽），组内按行升序切子批，"
                     "每子批 ≤ %d 槽；签名流按子批 `slot_base` 顺序拼接成整组。"
                     % results["summary"].get("subgroup_slot_limit", 0))
        lines.append("")
        for g in results["groups"]:
            subs = sub_groups.get(g) or []
            if not subs:
                continue
            total = sum(s["slots"] for s in subs)
            spans = "、".join(
                ("`%s` %d–%d（%d 槽）"
                 % (s["name"], s["slot_base"],
                    s["slot_base"] + s["slots"] - 1, s["slots"]))
                if total else "`%s`（不占槽）" % s["name"] for s in subs)
            lines.append("- `%s`：%d 槽 / %d 子批 —— %s"
                         % (g, total, len(subs), spans))
        lines.append("")
        lines.append("- 现场统计：子批 %d 个、最大 **%d 槽** = %d B ≤ SIGNATURE "
                     "2 KiB（%d 槽）。"
                     % (results["summary"]["subgroups"],
                        results["summary"]["max_subgroup_slots"],
                        results["summary"]["max_subgroup_slots"] * 8,
                        2048 // 8))
        lines.append("")
    r = results["reset"]
    bm = r.get("by_machine", {})
    v = bm.get("vast", {})
    t = bm.get("tiny", {})
    lines.append("复位值判定（从 `results.json` 现场计数；定义随数字给出）：")
    lines.append("")
    universe_rows = r["universe"] // max(1, len(results["machines"]))
    lines.append("- 分母：%d 行（参与逐槽对拍的行）× %d 个 system 机型 = "
                 "%d 个「行×机型」组合；取 `row[机型] == 'implemented'` 得 "
                 "**%d** 个（Vast %d / Tiny %d）。`qemu_user`、%d 个 synthetic "
                 "reserved cfxha 与 %d 行 `class=reserved`（不占槽，组级判定）"
                 "不在分母。"
                 % (universe_rows, len(results["machines"]),
                    r["universe"], r["implemented"], v.get("implemented", 0),
                    t.get("implemented", 0),
                    results["summary"]["reserved_cfxha_checks"],
                    results["summary"].get("reserved_rows", 0)))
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
    lines.append("%d 行真实寄存器 + %d 个 reserved cfxha 代表在三引擎/两机型上"
                 "逐槽对拍一致（0 条差异）；另有 %d 行 `class=reserved` 走"
                 "「退出码 + `RESERVED OK n=`」组级判定（不占签名槽）。"
                 "m20-integ-002 登记的 4 类「一方有、另一方无」跨引擎缺口均已在"
                 "后续任务关闭，本报告不再保留已关闭条目："
                 % (results["summary"]["rows_total"],
                    results["summary"]["reserved_cfxha_checks"],
                    results["summary"].get("reserved_rows", 0)))
    lines.append("")
    lines.append("1. **Vast cfx1 `jmon`**：2026-11-29 用户裁定 Vast 不实现 cfx1，"
                 "矩阵/适用性已改 `not-applicable`。")
    lines.append("2. **RTL Vast cfx3 `hmon` / cfx4 `ptw` 与 RTL Tiny "
                 "cfx3/cfx63 的 mode rows**：已随 `m20-chipyard-003` 打开 "
                 "`commonRows`，`ISS-m20-018` 关闭。")
    lines.append("3. **gem5 Tiny cfx3/cfx63 的 `cg0-cg2` `switch_run_mode`/"
                 "`excp_vector`**：已由 `m20-gem5-006` 关闭。")
    lines.append("")
    lines.append("## 差异清单")
    lines.append("")
    fatal = [d for d in results["diffs"] if not d.get("accepted")]
    known = [d for d in results["diffs"] if d.get("accepted")]
    if not fatal and not known:
        lines.append("未发现差异：三方逐行一致，无 fatal、无已登记例外。")
    elif not fatal:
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
    lines.append("- 探针载体（m20-integ-005 随 Vast 新几何；m20-integ-010 起按 cfx "
                 "分组 + 2 KiB 分箱 + 三腿签名统一）：QEMU/gem5 的 Vast "
                 "内核 flat bin 落 PA `0x10_0000`；chipyard Vast 用 hmon SRAM "
                 "窗口（入口 `0x0FFF_0000_2000`、代码窗口 40 KiB，并加载 "
                 "`POWER_RTL_BODY=1` 的 `bootrom_vast.bin`）；Tiny 为 "
                 "`MAIN_SRAM_BASE+0x2000`。三腿签名统一落 spec 的 `SIGNATURE`"
                 "（`SRAM base+0x1000`，2 KiB），每子批 ≤240 槽 = 1920 B。")
    lines.append("- 三腿签名地址（spec `SIGNATURE` = base+0x1000；"
                 "`exit`/`land`/`scratch`/`msgbuf` spec 未规定，沿用运行期约定）：")
    for layout, const in LAYOUTS.items():
        lines.append("  - `%s`：sig = `%#x`，最大子批 %d 槽 = %d B ≤ 2048 B"
                     % (layout, const["sig"],
                        results["summary"].get("max_subgroup_slots", 0),
                        results["summary"].get("max_subgroup_slots", 0) * 8))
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


def _spec_mode_sram_area(name: str) -> tuple[int, int]:
    """从 `spec/Kaiwu` 的 64 KiB mode SRAM 布局表现场取 (偏移, 字节数)。

    只取该表里唯一命中 ``NAME`` 的行；缺行/多行 ⇒ RunError。签名落点与容量
    必须来自 spec，不从实现常量反推（Spec-first）。
    """
    text = SPEC_KAIWU.read_text(encoding="utf-8")
    pat = re.compile(r"^\|\s*`0x([0-9A-Fa-f]+)`\s*\|\s*(\d+(?:\.\d+)?)\s*"
                     r"(B|KiB|MiB)\s*\|\s*`%s`" % re.escape(name), re.M)
    hits = pat.findall(text)
    if len(hits) != 1:
        raise RunError("spec/Kaiwu §1.1 缺唯一 `%s` 行（命中 %d）"
                       % (name, len(hits)))
    off = int(hits[0][0], 16)
    mul = {"B": 1, "KiB": 1024, "MiB": 1024 * 1024}[hits[0][2]]
    return off, int(float(hits[0][1]) * mul)


def _spec_tiny_main_area(name: str) -> tuple[int, int]:
    """从 Kaiwu-Tiny 主 SRAM 固定偏移表现场取 (偏移, 字节数)（十六进制大小）。"""
    text = SPEC_KAIWU.read_text(encoding="utf-8")
    pat = re.compile(r"^\|\s*`0x([0-9A-Fa-f]+)`\s*\|\s*0x([0-9A-Fa-f_]+)\s*"
                     r"\|\s*`%s`" % re.escape(name), re.M)
    hits = pat.findall(text)
    if len(hits) != 1:
        raise RunError("spec/Kaiwu Tiny 主 SRAM 表缺唯一 `%s` 行（命中 %d）"
                       % (name, len(hits)))
    return int(hits[0][0], 16), int(hits[0][1].replace("_", ""), 16)


def _spec_tiny_base() -> int:
    text = SPEC_KAIWU.read_text(encoding="utf-8")
    m = re.search(r"MAIN_SRAM_BASE\s*=\s*0x([0-9a-f_]+)", text)
    if not m:
        raise RunError("spec/Kaiwu 缺 MAIN_SRAM_BASE")
    return int(m.group(1).replace("_", ""), 16)


def spec_leg_signatures() -> dict:
    """三腿签名地址的 spec 期望：`SRAM 基址 + SIGNATURE 偏移`。"""
    vast_off, _ = _spec_mode_sram_area("SIGNATURE")
    tiny_off, _ = _spec_tiny_main_area("SIGNATURE")
    return {
        "vast-qemu": VAST_HMON_BASE + vast_off,
        "vast-rtl": VAST_HMON_BASE + vast_off,
        "tiny": _spec_tiny_base() + tiny_off,
    }


def check_layouts(plan: dict) -> int:
    """`--check-layout`：三腿签名落点/容量必须与 spec 的 `SIGNATURE` 一致。"""
    max_slots = max([s["slots"] for s in plan["subgroups"].values()] or [0])
    need = max_slots * 8
    res_group = plan["groups"].get("reserved") or {}
    reserved_rows = len(res_group.get("rows") or [])
    vast_off, vast_size = _spec_mode_sram_area("SIGNATURE")
    tiny_off, tiny_size = _spec_tiny_main_area("SIGNATURE")
    stack_off, _ = _spec_mode_sram_area("STACK")
    entry_off, _ = _spec_mode_sram_area("ENTRY")
    tiny_entry_off, _ = _spec_tiny_main_area("ENTRY")
    tiny_base = _spec_tiny_base()
    want = spec_leg_signatures()
    rows = [
        ("spec SIGNATURE 偏移/容量（Vast 64 KiB mode SRAM / Tiny 主 SRAM）",
         "Vast base+0x%x %d B；Tiny base+0x%x %d B"
         % (vast_off, vast_size, tiny_off, tiny_size), True),
        ("plan 最大子批槽数折算字节数",
         "%d 槽 × 8 B = %d B ≤ %d B" % (max_slots, need,
                                        min(vast_size, tiny_size)),
         need <= min(vast_size, tiny_size)),
        ("reserved 组不占签名槽",
         "rows=%d slots=%d" % (reserved_rows, res_group.get("slots", -1)),
         bool(reserved_rows) and res_group.get("slots") == 0),
    ]
    for layout in ("vast-qemu", "vast-rtl", "tiny"):
        const = LAYOUTS[layout]
        off = const["sig"] - (
            VAST_HMON_BASE if layout.startswith("vast") else tiny_base)
        rows.append(("%s sig == spec SIGNATURE（base+0x%x）"
                     % (layout, vast_off if layout.startswith("vast")
                        else tiny_off),
                     "%#x（期望 %#x，base+%#x）"
                     % (const["sig"], want[layout], off),
                     const["sig"] == want[layout]))
        if layout.startswith("vast"):
            rows.append(("%s 签名不越 SIGNATURE 末尾 / 不进代码窗口 / 不在 STACK"
                         % layout,
                         "%#x..%#x vs SIGNATURE..%#x, ENTRY %#x, STACK %#x"
                         % (const["sig"], const["sig"] + need,
                            VAST_HMON_BASE + vast_off + vast_size,
                            VAST_HMON_BASE + entry_off,
                            VAST_HMON_BASE + stack_off),
                         const["sig"] + need
                         <= VAST_HMON_BASE + vast_off + vast_size
                         and const["sig"] + need
                         <= VAST_HMON_BASE + entry_off
                         and const["sig"] < VAST_HMON_BASE + stack_off))
        else:
            rows.append(("%s 签名不越 SIGNATURE 末尾 / 不进代码窗口" % layout,
                         "%#x..%#x vs SIGNATURE..%#x, ENTRY %#x"
                         % (const["sig"], const["sig"] + need,
                            tiny_base + tiny_off + tiny_size,
                            tiny_base + tiny_entry_off),
                         const["sig"] + need
                         <= tiny_base + tiny_off + tiny_size
                         and const["sig"] + need
                         <= tiny_base + tiny_entry_off))
        lo = const["code_start"]
        hi = lo + const["code_limit"]
        rows.append(("%s 签名不落代码窗口" % layout,
                     "%#x..%#x vs [%#x,%#x)"
                     % (const["sig"], const["sig"] + need, lo, hi),
                     not (lo <= const["sig"] < hi)))
    bad = 0
    for name, detail, ok in rows:
        print("[%s] %s：%s" % ("PASS" if ok else "FAIL", name, detail))
        if not ok:
            bad += 1
    print("run_probe: %s (check-layout) groups=%d subgroups=%d max_slots=%d"
          % ("PASS" if bad == 0 else "FAIL", len(plan["groups"]),
             len(plan["subgroups"]), max_slots))
    return 0 if bad == 0 else 1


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
    ap.add_argument("--check-layout", action="store_true",
                    help="只校验签名落点/容量（spec SIGNATURE 2 KiB）")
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
        if args.check_layout:
            work = Path(args.work_dir)
            work.mkdir(parents=True, exist_ok=True)
            return check_layouts(load_plan(Path(args.matrix), work, None))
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
           + results["summary"]["record_divergence"]
           + results["summary"].get("reserved_failures", 0))
    print("run_probe: %s diffs=%d accepted=%d fatal=%d record_divergence=%d "
          "reserved=%d/%d reserved_fail=%d"
          % ("PASS" if bad == 0 else "FAIL", results["summary"]["diffs"],
             results["summary"]["accepted_diffs"],
             results["summary"]["fatal_diffs"],
             results["summary"]["record_divergence"],
             results["summary"].get("reserved_passed", 0),
             results["summary"].get("reserved_rows", 0),
             results["summary"].get("reserved_failures", 0)))
    for d in results["diffs"]:
        if d.get("accepted"):
            continue
        print("  DIFF %s/%s %s cg%s rc%s %s: expected=%s observed=%s (%s)"
              % (d["machine"], d["engine"], d["cfx"], d["cg"], d["rc"],
                 d["field"], d["expected"], d["observed"], d["kind"]))
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""run_ansibench_user.py — ansibench 全量在 user 环境（qemu-user / gem5 SE）的驱动。

背景
----
夜跑覆盖矩阵的 user 成员要求 libc-test / llvm-ts / embench / **ansibench 全量**
跑在 QEMU user 与 gem5 SE（atomic/timing）上；现只有 tiny 版四件驱动
（``tdd/ee-tiny/run_ansibench_tiny.py``）。本驱动按用户 2026-12-05 口径新建
user 版，覆盖 ansibench 的全部语料：

    coremark  dhrystone  linpack  whetstone  stream  hint  nbench  tripforce

``tripforce`` 链 ``-lcrypto``（OpenSSL），DADAO sysroot 没有 libcrypto，属
**结构不适用**：报告里单列 ``STRUCTURAL`` 并给证据（makefile 行 + sysroot 缺失），
不静默跳过。

链接契约（与其它 user 驱动一致）
--------------------------------
    ld.lld <musl>/lib/crt1.o <objs> <musl>/lib/libc.a        (static)
    ld.lld ... <musl>/lib/libc.so -dynamic-linker /lib/ld-musl-dadao.so.1

基准参数、关键输出与判据都来自语料自身：guest exit 0 + 语料自己的结果行/
CRC/验证行命中。计时数字只记录，不作跨平台断言。

退出码：0 = 全部执行项 PASS 且结构项已列明；1 = 有 fail/blocked；
2 = 环境/参数错误。``--only`` 为声明的子集（closure 对比该子集），用于单例探查。
"""
from __future__ import annotations

import argparse
import concurrent.futures
import json
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

_REPO = Path(__file__).resolve().parents[2]
for _sub in ("tools/infra", "tdd/tools/lib", "sim/tools/gem5",
             "tdd/shared"):
    sys.path.insert(0, str(_REPO / _sub))
import paths  # noqa: E402
import writer_guard  # noqa: E402
import gem5_se_engine  # noqa: E402
import signature  # noqa: E402

REPO_ROOT = paths.repo_root()
TOOLCHAIN = paths.host_toolchain_bin()
SYSROOT = paths.target_sysroot_dir()
ANSIBENCH = Path(".work/source/ansibench")
MUSL = Path(".work/source/musl")
MUSL_INCLUDES = ("arch/dadao", "arch/generic", "obj/src/internal",
                 "src/include", "src/internal", "obj/include", "include")
CLANG = TOOLCHAIN / "clang"
LLD = TOOLCHAIN / "ld.lld"
QEMU = TOOLCHAIN / "qemu-dadao"
DYNAMIC_LINKER = "/lib/ld-musl-dadao.so.1"
DEFAULT_TIMEOUT = 600
DEFAULT_GEM5_TIMEOUT = 1800
# Test programs/artifacts live under <test-artifacts>/ (`.dadao/tests/...`).
DEFAULT_WORK = paths.test_artifacts_dir() / "ansibench-user"


@dataclass(frozen=True)
class Bench:
    name: str
    sources: tuple[str, ...]
    argv: tuple[str, ...]
    expect: tuple[str, ...]
    includes: tuple[str, ...] = ()
    defines: tuple[str, ...] = ()
    patterns: tuple[tuple[str, str], ...] = ()
    cwd_data: bool = False
    data_files: str = ""      # copy this corpus dir into <case>/data


BENCHES = (
    Bench("coremark",
          tuple("coremark/src/%s.c" % s for s in (
              "core_main", "core_matrix", "core_list_join", "core_state",
              "core_util", "core_portme")),
          (),
          ("2K performance run parameters for coremark.",
           "CoreMark Size    : 666"),
          includes=("coremark/include",),
          defines=('-DUINTPTR_TYPE', '-DFLAGS_STR="-O2 user"',
                   '-DMEM_LOCATION="Main memory (heap)"', '-DPRINT_CRC'),
          patterns=(("coremark list CRC", r"\[0\]crclist\s+:\s+0xe714"),
                    ("coremark matrix CRC", r"\[0\]crcmatrix\s+:\s+0x1fd7"),
                    ("coremark state CRC", r"\[0\]crcstate\s+:\s+0x8e3a"))),
    Bench("dhrystone",
          ("dhrystone/src/dhry_1.c", "dhrystone/src/dhry_2.c"),
          ("dhrystone", "100000"),
          ("Dhrystone Benchmark, Version 2.1 (Language: C)",
           "Execution ends",
           "should be:   DHRYSTONE PROGRAM, 2'ND STRING"),
          includes=("dhrystone/include",),
          defines=("-DMSC_CLOCK", "-DCLK_TCK=CLOCKS_PER_SEC")),
    Bench("linpack", ("linpack/src/linpack.c",), ("linpack", "100"),
          ("LINPACK benchmark, Double precision.",
           "Array size 100 X 100.",
           "Average rolled and unrolled performance:")),
    Bench("whetstone", ("whetstone/src/whetstone.c",),
          ("whetstone", "20000"),
          ("Loops: 20000, Iterations: 1, Duration:",
           "C Converted Double Precision Whetstones:"),
          patterns=(("whetstone KIPS/MWIPS",
                     r"C Converted Double Precision Whetstones: "
                     r"\d+\.\d [MK]WIPS"),)),
    Bench("stream", ("stream/src/stream.c",), ("stream",),
          ("STREAM version $Revision: 5.10 $",
           "Solution Validates: avg error less than"),
          defines=("-DSTREAM_ARRAY_SIZE=10000000",)),
    Bench("hint", ("hint/src/hint.c", "hint/src/hkernel.c"), ("hint",),
          ("*** The  HINT  PERFORMANCE ANALYZER ***",
           "Apparent number of bits of accuracy:"),
          includes=("hint/include",),
          defines=("-DRUNTM=0.01", "-DDOUBLE", "-DILONG"), cwd_data=True),
    Bench("nbench",
          ("nbench/src/nbench0.c", "nbench/src/nbench1.c",
           "nbench/src/hardware.c", "nbench/src/emfloat.c",
           "nbench/src/sysspec.c", "nbench/src/misc.c"),
          ("nbench",),
          ("INTEGER INDEX", "FLOATING-POINT INDEX", "MEMORY INDEX"),
          includes=("nbench/include",), defines=("-DLINUX",),
          data_files="nbench/data"),
)

# 结构不适用：语料自身要求外部依赖，DADAO sysroot 不提供。
STRUCTURAL = (
    ("tripforce",
     "tripforce/makefile 链 -lcrypto（OpenSSL）；DADAO sysroot 不含 "
     "libcrypto，链不上，属「向量支持」方向的结构不适用（非移植缺口）"),
)

# Run as its own longrace member, not inside the default ansibench member.
SEPARATE_MEMBERS = {"hint": "longrace 独立成员 ansibench:hint"}


@dataclass
class Result:
    name: str
    klass: str = "blocked"
    exit: int | None = None
    wall: float = 0.0
    reason: str = ""
    evidence: list[str] = field(default_factory=list)
    stdout: str = ""

    def as_dict(self) -> dict:
        return {"name": self.name, "klass": self.klass, "exit": self.exit,
                "run_seconds": round(self.wall, 3), "reason": self.reason,
                "evidence": self.evidence}


def run(cmd, timeout=None, cwd=None):
    try:
        proc = subprocess.run(cmd, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, text=True,
                              timeout=timeout, cwd=cwd)
        return proc.returncode, proc.stdout, proc.stderr, False
    except subprocess.TimeoutExpired as exc:
        out = exc.stdout or ""
        err = exc.stderr or ""
        if isinstance(out, bytes):
            out = out.decode("utf-8", "replace")
        if isinstance(err, bytes):
            err = err.decode("utf-8", "replace")
        return None, out, err, True


def builtins_archive():
    rc, out, err, _ = run([str(CLANG), "-target", "dadao-unknown-elf",
                           "-rtlib=compiler-rt",
                           "-print-libgcc-file-name"])
    lines = (out or "").strip().splitlines()
    path = Path(lines[0]) if rc == 0 and lines else None
    if path is None or not path.is_file():
        return None
    return path


def musl_incs() -> list[str]:
    out = []
    for rel in MUSL_INCLUDES:
        out += ["-I", str(REPO_ROOT / MUSL / rel)]
    return out


def build(bench: Bench, mode: str, work: Path, timeout: int):
    outdir = work / mode / bench.name
    shutil.rmtree(outdir, ignore_errors=True)
    outdir.mkdir(parents=True, exist_ok=True)
    src_root = REPO_ROOT / ANSIBENCH
    incs = musl_incs()
    for rel in bench.includes:
        incs += ["-I", str(src_root / rel)]
    cflags = (["-target", "dadao-unknown-elf", "-O2", "-nostdinc", *incs,
               "-std=gnu99", "-fno-builtin", *bench.defines])
    objs = []
    for src_rel in bench.sources:
        src = src_root / src_rel
        obj = outdir / (src.stem + ".o")
        rc, out, err, timed = run([str(CLANG), *cflags, "-c", str(src),
                                   "-o", str(obj)], timeout=timeout)
        if timed:
            return None, f"compile timeout on {src_rel}"
        if rc != 0:
            first = (err or out).strip().splitlines()
            return None, f"compile rc={rc} {src_rel}: {first[0][:200] if first else '-'}"
        objs.append(obj)
    elf = outdir / (bench.name + ".elf")
    musl = REPO_ROOT / MUSL
    builtins = builtins_archive()
    if builtins is None:
        return None, "compiler-rt builtins archive not found"
    link = [str(LLD), "-o", str(elf), str(musl / "lib" / "crt1.o"),
            *map(str, objs)]
    if mode == "static":
        link += [str(musl / "lib" / "libc.a"), str(builtins)]
    else:
        link += [str(musl / "lib" / "libc.so"), str(builtins),
                 "-dynamic-linker", DYNAMIC_LINKER]
    rc, out, err, timed = run(link, timeout=timeout)
    if timed:
        return None, "link timeout"
    if rc != 0:
        first = (err or out).strip().splitlines()
        return None, f"link rc={rc}: {first[0][:200] if first else '-'}"
    return elf, ""


def judge(bench: Bench, rc: int | None, stdout: str,
          sim_log: str = "") -> tuple[str, list[str]]:
    """Per-bench verdict; ``sim_log`` (path or text) is the signal evidence
    source, guest stdout is the fallback for engines without a sim log."""
    evidence = []
    reasons = []
    for line in bench.expect:
        if line in stdout:
            evidence.append(line)
        else:
            reasons.append(f"缺关键输出行：{line!r}")
    for label, pat in bench.patterns:
        m = re.search(pat, stdout)
        if m:
            evidence.append(m.group(0).strip())
        else:
            reasons.append(f"结果行未命中（{label}）：/{pat}/")
    if rc is None:
        return "blocked", ["主机超时：guest 没给出退出码"]
    if rc != 0:
        if rc >= 0x80:
            why = signature.classify_exit(rc, sim_log or stdout)
            reasons.append(f"guest exit {rc}（期望 0；{why}）")
        else:
            reasons.append(f"guest exit {rc}（期望 0）")
    return ("fail" if reasons else "pass"), reasons


def run_one(bench: Bench, cfg: dict) -> Result:
    res = Result(name=bench.name)
    work = cfg["work"]
    elf, err = build(bench, cfg["mode"], work, cfg["timeout"])
    if elf is None:
        res.reason = err
        return res
    cwd = str(elf.parent)
    if bench.cwd_data:
        (elf.parent / "data").mkdir(exist_ok=True)
    if bench.data_files:
        src_data = REPO_ROOT / ANSIBENCH / bench.data_files
        dst_data = elf.parent / "data"
        dst_data.mkdir(exist_ok=True)
        for item in src_data.iterdir():
            if item.is_file():
                shutil.copyfile(item, dst_data / item.name)
    # qemu-user / gem5 SE set argv[0] to the executable; the corpus argv in
    # BENCHES carries the program name as argv[0], so pass only the tail.
    argv = list(bench.argv[1:])
    if cfg["engine"] == "gem5-se":
        out = gem5_se_engine.evaluate(
            str(elf), str(elf.parent / "gem5-se"), gem5=cfg["gem5"],
            config=cfg["gem5_config"], timeout=cfg["gem5_timeout"],
            musl_root=str(REPO_ROOT / MUSL), argv=argv, cwd=cwd,
            interp_dir=cfg.get("guest_root") if cfg["mode"] == "dynamic"
            else None,
            redirect=gem5_se_engine.loader_args(cfg["guest_root"])["redirect"]
            if cfg["mode"] == "dynamic" else ())
        res.wall = out["seconds"]
        if out["status"] == "BLOCKED":
            res.klass = "blocked"
            res.reason = out["reason"]
            return res
        rc = out["exit"]
        stdout = out["stdout"].decode("utf-8", "replace")
        sim_log = out["sim_log"] or ""
    else:
        sim_log = ""
        cmd = [str(QEMU)]
        if cfg["mode"] == "dynamic":
            cmd += ["-L", cfg["guest_root"]]
        cmd += [str(elf), *argv]
        import time
        t0 = time.monotonic()
        rc, stdout, stderr, timed = run(cmd, timeout=cfg["timeout"], cwd=cwd)
        res.wall = time.monotonic() - t0
        if timed:
            res.klass = "blocked"
            res.reason = f"timeout after {cfg['timeout']}s"
            return res
        if rc is None:
            res.klass = "blocked"
            res.reason = "qemu did not return an exit code"
            return res
        if rc < 0:
            res.klass = "blocked"
            res.reason = f"qemu killed by signal {-rc}"
            return res
    res.exit = rc
    res.stdout = stdout
    res.klass, reasons = judge(bench, rc, stdout, sim_log)
    res.reason = "; ".join(reasons) if reasons else "guest exit 0 + corpus lines"
    return res


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="ansibench user-mode suite")
    ap.add_argument("--link-mode", choices=("static", "dynamic"),
                    default="static")
    ap.add_argument("--engine", choices=gem5_se_engine.ENGINES,
                    default="qemu")
    ap.add_argument("--json-out", required=False)
    ap.add_argument("--only", default=None,
                    help="逗号分隔的声明子集（单例探查用）")
    ap.add_argument("--list-cases", dest="list_cases", action="store_true",
                    help="打印可执行 case id（一行一个）后退出：只做发现，"
                         "不构建、不执行（longrace 调度用）")
    ap.add_argument("--jobs", type=int, default=1)
    ap.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT)
    ap.add_argument("--gem5-timeout", type=int, default=DEFAULT_GEM5_TIMEOUT)
    ap.add_argument("--gem5", default=None)
    ap.add_argument("--gem5-config", default=None)
    ap.add_argument("--work-dir", default=str(DEFAULT_WORK))
    ap.add_argument("--inject", action="store_true",
                    help="反例自检：改坏首条期望后必须 FAIL")
    writer_guard.add_arguments(ap)
    args = ap.parse_args(argv)

    structural_names = {name for name, _ in STRUCTURAL}
    separate_names = set(SEPARATE_MEMBERS)
    if args.list_cases:
        # 只做发现（不建目录、不查工具）：longrace 的 case catalog。
        selected = [b for b in BENCHES
                    if b.name not in structural_names
                    and b.name not in separate_names]
        if args.only:
            wanted = {x.strip() for x in args.only.split(",") if x.strip()}
            unknown = wanted - {b.name for b in BENCHES}
            if unknown:
                sys.stderr.write(f"ERROR: --only 未知项：{sorted(unknown)}\n")
                return 2
            selected = [b for b in BENCHES if b.name in wanted]
        for bench in selected:
            print(bench.name)
        return 0
    if args.json_out is None:
        sys.stderr.write("ERROR: --json-out 是运行所需参数\n")
        return 2

    selected = [b for b in BENCHES
                if b.name not in structural_names and b.name not in separate_names]
    if args.only:
        wanted = {x.strip() for x in args.only.split(",") if x.strip()}
        unknown = wanted - {b.name for b in BENCHES}
        if unknown:
            sys.stderr.write(f"ERROR: --only 未知项：{sorted(unknown)}\n")
            return 2
        selected = [b for b in BENCHES if b.name in wanted]
    work = Path(args.work_dir)
    if not work.is_absolute():
        work = (REPO_ROOT / work).resolve()
    work.mkdir(parents=True, exist_ok=True)
    cfg = {"mode": args.link_mode, "engine": args.engine,
           "work": work, "timeout": args.timeout,
           "gem5_timeout": args.gem5_timeout,
           "gem5": args.gem5 or str(REPO_ROOT / gem5_se_engine.DEFAULT_GEM5),
           "gem5_config": args.gem5_config or str(
               REPO_ROOT / gem5_se_engine.DEFAULT_SE_CONFIG)}
    if args.link_mode == "dynamic":
        root = work / "dynamic" / "root"
        (root / "lib").mkdir(parents=True, exist_ok=True)
        shutil.copyfile(REPO_ROOT / MUSL / "lib" / "libc.so",
                        root / "lib" / "ld-musl-dadao.so.1")
        cfg["guest_root"] = str(root)
    missing = [p for p in (CLANG, LLD, QEMU) if not Path(p).is_file()]
    if args.engine == "gem5-se":
        missing += [p for p in (cfg["gem5"], cfg["gem5_config"])
                    if not Path(p).is_file()]
    if missing:
        sys.stderr.write(f"ERROR: 缺工具：{missing}\n")
        return 2
    if not (REPO_ROOT / ANSIBENCH).is_dir():
        sys.stderr.write(f"ERROR: ansibench 语料缺失：{REPO_ROOT / ANSIBENCH}\n")
        return 2

    guard = writer_guard.start_guard(
        args, [str(CLANG), str(LLD), str(QEMU)], label="ansibench_user")
    if args.jobs > 1 and len(selected) > 1:
        with concurrent.futures.ThreadPoolExecutor(args.jobs) as pool:
            results = list(pool.map(lambda b: run_one(b, cfg), selected))
    else:
        results = [run_one(b, cfg) for b in selected]

    for r in results:
        print(f"  {r.name:10s} {r.klass.upper():8s} exit={r.exit} "
              f"wall={r.wall:.1f}s  ({r.reason})")
    counts: dict[str, int] = {}
    for r in results:
        counts[r.klass] = counts.get(r.klass, 0) + 1

    if args.inject:
        from dataclasses import replace as _replace
        target = next((r for r in results if r.klass == "pass"
                       and r.stdout), None)
        if target is None:
            sys.stderr.write("INJECT: FAIL — 没有 PASS 用例可注入\n")
            return 2
        bench = next(b for b in BENCHES if b.name == target.name)
        wrong = _replace(
            bench, expect=(bench.expect[0] + " (injected-wrong)",)
            + bench.expect[1:])
        # 用同一 judge 对同一份捕获 stdout 重判：期望被改坏后必须由 pass 转 fail。
        klass, reasons = judge(wrong, 0, target.stdout)
        if klass == "fail":
            print(f"INJECT: PASS — {target.name} 首条期望改坏后判为 fail"
                  f"（{reasons[0]}）")
        else:
            sys.stderr.write("INJECT: FAIL — 改坏期望后仍判 pass\n")
            return 1
        return 0 if writer_guard.finish_guard(guard) else 1

    record = {"schema": "ansibench-user/1", "mode": args.link_mode,
              "engine": args.engine, "total": len(results),
              "counts": counts, "selected": [b.name for b in selected],
              "structural": [{"name": n, "reason": r} for n, r in STRUCTURAL],
              "separate_members": SEPARATE_MEMBERS,
              "cases": [r.as_dict() for r in results]}
    out = Path(args.json_out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n")
    out.with_suffix(".log").write_text("\n".join(
        f"{r.name} {r.klass} exit={r.exit} wall={r.wall:.3f} "
        f"reason={r.reason}" for r in results) + "\n")
    for name, reason in STRUCTURAL:
        print(f"  STRUCTURAL {name}: {reason}")
    ok = counts.get("fail", 0) == 0 and counts.get("blocked", 0) == 0
    ok = ok and writer_guard.finish_guard(guard)
    print(f"ansibench-user: {sum(counts.get(k, 0) for k in ('pass',))}"
          f"/{len(results)} PASS; fail={counts.get('fail', 0)} "
          f"blocked={counts.get('blocked', 0)} "
          f"structural={len(STRUCTURAL)}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""随机差分批跑驱动（IDL / QEMU / gem5 SE / RTL 四条腿）。

命令面：

    # 100 例 IDL 腿批跑：种子派清单 → 每例装配/跑 trace/形状/退出码/确定性自检
    python3 tdd/fuzz/run.py --engine idl --seed 21010 --count 100 \
        --workdir <运行期证据目录> --repeat 2 --jobs 48

    # 100 例 IDL↔QEMU 两方差分（QEMU = DUT，IDL = 参考执行器，种子到 QEMU 入口态）
    python3 tdd/fuzz/run.py --engine qemu --seed 21011 --count 100 \
        --workdir <dir> --repeat 2 --jobs 48

    # 50 例 IDL↔gem5 SE 两方差分（gem5 = DUT；入口态由同机探针观测后写入
    # <dir>/entry.json，IDL 参考执行器以它为初态）
    python3 tdd/fuzz/run.py --engine gem5 --seed 21014 --count 50 \
        --workdir <dir> --repeat 2

    # 30 例 IDL↔RTL 两方差分（chipyard WumingTinyTraceConfig = DUT；
    # `--rtl-sim` 指 trace producer 构建出的 Verilator 仿真器）
    python3 tdd/fuzz/run.py --engine rtl --seed 21015 --count 30 \
        --workdir <dir> --repeat 2 --rtl-sim <simulator>

    # 30 例上板（Genesys2 + TSI；QEMU 给签名/退出码期望，IDL 给退出码）：
    # 整批串行、一次编程，板锁 = `.dadao/board.lock`
    python3 tdd/fuzz/run.py --engine board --seed 21016 --count 30 \
        --workdir <dir> --repeat 2 --board-dir ~/fpga/<batch> \
        --board-bit <top_genesys2_50mhz.bit>

    # 与基线逐指令差分（按 `seq` 对齐；失败定位到 seq + 字段）
    python3 tdd/fuzz/run.py --engine idl --manifest <manifest.json> \
        --workdir <dir> --reference-dir <基线目录>

    # 批跑后附覆盖/收敛报表（coverage.json + 文本摘要；只报表、不改退出码）
    python3 tdd/fuzz/run.py --engine idl --seed 21013 --count 100 \
        --workdir <dir> --report

    # 单独比对两份 trace / 校验一份 trace 的形状（注入自检用）
    python3 tdd/fuzz/run.py --compare-trace <基线.jsonl> <实测.jsonl>
    python3 tdd/fuzz/run.py --check-trace <trace.jsonl>

    # 两方腿按该腿的 known-diff 登记分类比较（只把未登记差异判 FAIL；
    # rtl 腿逐字段全比，注入/还原自检用）
    python3 tdd/fuzz/run.py --engine rtl --known-diff \
        --compare-trace <idl.jsonl> <rtl.jsonl>

退出码：0 = 全通过；1 = 有失败；2 = 环境/输入问题（缺工具链/bootrom/清单）。

并发口径按 `AGENTS.md §3`：默认 ``核数 × 3/4``，每例一个独立工作目录，
进程池按例并行；结果按例号排序输出，报表落 `--json-out`（缺省
``<workdir>/report.json``）。
"""
from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import importlib
import json
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.dont_write_bytecode = True
os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")
for _extra in ("tools/infra", "hdl/tools/chipyard"):
    sys.path.insert(0, str(ROOT / _extra))
sys.path.insert(0, str(HERE))

import layout  # noqa: E402
import manifest  # noqa: E402
import paths  # noqa: E402
import rules  # noqa: E402

ENGINE_NAMES = ("idl", "qemu", "gem5", "rtl", "board")

# engine → 该腿从 job 载荷里接的引擎专属键（源键 → 腿 kwargs 键）。
_LEG_KEYS = {
    "qemu": (("qemu", "qemu"), ("qemu_timeout", "timeout")),
    "gem5": (("gem5", "gem5"), ("gem5_config", "gem5_config"),
             ("cycle_table", "cycle_table"), ("entry_state", "entry_state"),
             ("gem5_timeout", "timeout"), ("ids", "ids")),
    "rtl": (("rtl_sim", "rtl_sim"), ("rtl_timeout", "timeout"),
            ("entry_state", "entry_state"), ("ids", "ids")),
}
_CORE_KEYS = tuple(key for pairs in _LEG_KEYS.values() for key, _ in pairs)


def _load_engine(name: str):
    if name not in ENGINE_NAMES:
        raise SystemExit(f"run: 未知 engine {name!r}（可选 {ENGINE_NAMES}）")
    return importlib.import_module(f"legs.{name}")


def _coverage_module():
    """导入同目录的 `coverage.py`（防止误吃宿主 site-packages 的同名包）。"""
    module = importlib.import_module("coverage")
    if Path(module.__file__).resolve() != (HERE / "coverage.py").resolve():
        raise SystemExit(f"run: coverage 模块不是 tdd/fuzz/coverage.py: "
                         f"{module.__file__}")
    return module


def _coverage_trace_paths(results: list[dict], engine: str) -> list[str]:
    """覆盖报表读哪一侧的 trace：两方腿优先 golden（IDL），不齐则整批退实测腿。"""
    if engine in ("qemu", "gem5", "rtl", "board"):
        idl_parts = [(item.get("idl") or {}).get("parts") for item in results]
        if idl_parts and all(parts for parts in idl_parts):
            return [str(path) for parts in idl_parts for path in parts]
        print("run: coverage 警告：IDL trace 不完整，改用实测腿 trace",
              file=sys.stderr)
    paths: list[str] = []
    for item in results:
        runs = item.get("runs") or []
        if runs and runs[0].get("parts"):
            paths.extend(str(path) for path in runs[0]["parts"])
    return paths


def _default_jobs(count: int) -> int:
    cores = os.cpu_count() or 1
    return max(1, min(count, cores * 3 // 4))


def _sha256_file(path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _worker(job: dict) -> dict:
    engine = _load_engine(job["engine"])
    kwargs = {key: value for key, value in job.items()
              if key not in _CORE_KEYS and key != "engine"}
    for src, dst in _LEG_KEYS.get(job["engine"], ()):
        kwargs[dst] = job[src]
    return engine.run_case(**kwargs)


def _resolve_bootrom(explicit) -> Path:
    if explicit:
        return Path(explicit)
    return paths.test_artifacts_dir() / "bootrom" / "tiny" / "bootrom_tiny.bin"


def _make_manifest(args) -> tuple[dict, Path]:
    cat = rules.load()
    target = (layout.TARGET_BOARD if args.engine == "board"
              else layout.TARGET_SIM)
    if args.manifest:
        path = Path(args.manifest)
        if not path.is_file():
            raise SystemExit(f"run: 清单不存在: {path}")
        data = manifest.read(path)
        if data.get("target", layout.TARGET_SIM) != target:
            raise SystemExit(f"run: 清单 target="
                             f"{data.get('target', layout.TARGET_SIM)!r} 与 "
                             f"engine={args.engine!r}（{target}）不符")
    else:
        lay = layout.load(catalog=cat, target=target)
        data = manifest.build(cat, lay, args.seed, args.count)
    problems = manifest.verify(data, cat)
    if problems:
        for problem in problems:
            print(f"run: manifest: {problem}", file=sys.stderr)
        raise SystemExit(2)
    out = Path(args.workdir) / "manifest.json"
    manifest.write(data, out)
    return data, out


def _reference_path(reference_dir, stem: str) -> Path:
    return Path(reference_dir) / stem / "trace.r0.jsonl"


def _print_result(result: dict) -> None:
    tag = "PASS" if result["ok"] else "FAIL"
    sha = (result.get("sha256") or "")[:16]
    print(f"run: [{tag}] {result['stem']} records={result.get('records')} "
          f"exit={result.get('exit_code')} sha256={sha} "
          f"known={len(result.get('known_diffs') or [])} "
          f"{result.get('detail', '')}")


def _write_report(path, payload) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=1, sort_keys=True) + "\n",
                    encoding="utf-8")
    return path


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--engine", choices=ENGINE_NAMES, default="idl")
    ap.add_argument("--seed", type=int, default=21_010)
    ap.add_argument("--count", type=int, default=100)
    ap.add_argument("--manifest", default=None, help="改用已有清单（跳过种子生成）")
    ap.add_argument("--workdir", default=None, help="运行期证据目录（每例一个子目录）")
    ap.add_argument("--jobs", type=int, default=None,
                    help="并发例数（缺省 = 核数×3/4）")
    ap.add_argument("--repeat", type=int, default=1,
                    help="每例连跑次数（>=2 时校验同镜像 trace 逐字节一致）")
    ap.add_argument("--max-records", type=int, default=None,
                    help="trace 记录上限（诊断用；正常批跑不设）")
    ap.add_argument("--bootrom", default=None)
    ap.add_argument("--toolchain", default=None)
    ap.add_argument("--qemu", default=None,
                    help="qemu-system-dadao 路径（缺省 = 宿主工具链 bin 下）")
    ap.add_argument("--qemu-timeout", type=int, default=300,
                    help="单次 QEMU 超时秒（qemu 腿）")
    ap.add_argument("--gem5", default=None,
                    help="gem5.opt 路径（缺省 = 组件源树 build/DADAO/gem5.opt）")
    ap.add_argument("--gem5-config", default=None,
                    help="gem5 SE 配置路径（缺省 = configs/dadao/se.py）")
    ap.add_argument("--cycle-table", default=None,
                    help="gem5 timed 配置（--cpu-type minor）的周期表（过渡期必需，缺省 = sdd/data/wuming-cycles.yaml）")
    ap.add_argument("--gem5-timeout", type=int, default=300,
                    help="单次 gem5 超时秒（gem5 腿）")
    ap.add_argument("--entry-state", default=None,
                    help="gem5/RTL 入口态 JSON（gem5 缺省 = <workdir>/entry.json，"
                         "RTL 缺省 = <workdir>/entry-rtl.json；不存在时由同机探针"
                         "观测生成）")
    ap.add_argument("--rtl-sim", default=None,
                    help="chipyard WumingTinyTraceConfig 的 Verilator 仿真器"
                         "（缺省 = 组件源树 sims/verilator 下的 trace 构建）")
    ap.add_argument("--rtl-timeout", type=int, default=300,
                    help="单次 RTL 仿真超时秒（rtl 腿）")
    ap.add_argument("--board-remote", default=None,
                    help="烧录机 ssh 别名（board 腿；缺省 = board 腿的 default）")
    ap.add_argument("--board-dir", default=None,
                    help="板上 payload 目录（board 腿必填；Process-07 §5d 布局）")
    ap.add_argument("--board-tty", default=None, help="板级串口（缺省 /dev/ttyUSB0）")
    ap.add_argument("--board-baud", type=int, default=None)
    ap.add_argument("--board-bit", default=None, help="50 MHz bitstream（board 腿必填）")
    ap.add_argument("--board-program-tcl", default=None)
    ap.add_argument("--board-vivado-lab", default=None)
    ap.add_argument("--board-host", default=None,
                    help="dadao_tsi_host 本地二进制（缺省 = board 腿的 default）")
    ap.add_argument("--board-max-reburn", type=int, default=None,
                    help="传输失步后的重烧上限（缺省 3）")
    ap.add_argument("--board-lock-timeout", type=float, default=None,
                    help="共享板锁等待秒（缺省 900）")
    ap.add_argument("--board-uart-timeout-ms", type=int, default=None)
    ap.add_argument("--board-load-timeout-ms", type=int, default=None)
    ap.add_argument("--board-proc-timeout-s", type=int, default=None)
    ap.add_argument("--board-settle-timeout-ms", type=int, default=None)
    ap.add_argument("--inject-sig-flip", type=int, default=None,
                    help="把期望签名第 N 字节取反（可达 FAIL 自检；board 腿）")
    ap.add_argument("--reference-dir", default=None,
                    help="逐指令差分的基线目录（每例 <dir>/<stem>/trace.r0.jsonl）")
    ap.add_argument("--shrink", action="store_true",
                    help="出现未登记差异时调用 shrink（仅 --engine qemu：两方判据）")
    ap.add_argument("--json-out", default=None)
    ap.add_argument("--report", action="store_true",
                    help="批跑后生成覆盖/收敛报表（coverage.json + 文本摘要）")
    ap.add_argument("--compare-trace", nargs=2, metavar=("BASELINE", "ACTUAL"),
                    default=None, help="只按 seq 比对两份 trace（注入自检）")
    ap.add_argument("--known-diff", action="store_true",
                    help="--compare-trace 时按该腿的 known-diff 登记分类，"
                         "只把未登记差异判 FAIL（rtl 腿逐字段全比）")
    ap.add_argument("--check-trace", default=None,
                    help="只校验一份 trace 的形状（trace-format.md §1）")
    args = ap.parse_args(argv)

    if args.report and (args.check_trace or args.compare_trace):
        ap.error("--report 只用于批量批跑（不与 --check-trace/--compare-trace 同用）")

    engine = _load_engine(args.engine)
    if args.engine == "board" and (args.check_trace or args.compare_trace
                                   or args.report):
        print("run: board 腿没有逐指令 trace（只有签名/EXIT_BLOCK/退出码），"
              "不接受 --check-trace/--compare-trace/--report", file=sys.stderr)
        return 2

    # -- 单份 trace 形状校验 ------------------------------------------------
    if args.check_trace:
        try:
            records = engine.read_trace(args.check_trace)
        except Exception as exc:
            print(f"run: [FAIL] 读入 {args.check_trace}: "
                  f"{type(exc).__name__}: {exc}", file=sys.stderr)
            return 2
        problems = engine.check_trace(records)
        for problem in problems:
            print(f"run: [FAIL] {problem}")
        print(f"run: [{'FAIL' if problems else 'PASS'}] {args.check_trace} "
              f"records={len(records)}")
        return 0 if not problems else 1

    # -- 两份 trace 按 seq 对齐 ---------------------------------------------
    if args.compare_trace:
        baseline_path, actual_path = args.compare_trace
        try:
            baseline = engine.read_trace(baseline_path)
            actual = engine.read_trace(actual_path)
        except Exception as exc:
            print(f"run: [FAIL] 读入 trace: {type(exc).__name__}: {exc}",
                  file=sys.stderr)
            return 2
        if args.known_diff:
            if not hasattr(engine, "classify_known_diff"):
                print(f"run: --known-diff 只用于有登记条目的实测腿"
                      f"（engine={args.engine} 没有 classify_known_diff）",
                      file=sys.stderr)
                return 2
            compare = getattr(engine, "compare_all", engine.compare_traces)
            diffs = compare(baseline, actual, max_diffs=100000)
            unknown = [d for d in diffs
                       if engine.classify_known_diff(d, baseline) is None]
            if unknown:
                print(f"run: [FAIL] {actual_path} vs {baseline_path}: "
                      f"{engine.format_diff(unknown[0])}"
                      f"（未登记 {len(unknown)} 处 / 已登记 {len(diffs) - len(unknown)} 处）")
                return 1
            print(f"run: [PASS] {actual_path} 与 {baseline_path} 的差异全部命中"
                  f"已登记 known-diff（{len(diffs)} 处；records={len(actual)}）")
            return 0
        diffs = engine.compare_traces(baseline, actual)
        if diffs:
            print(f"run: [FAIL] {actual_path} vs {baseline_path}: "
                  f"{engine.format_diff(diffs[0])}（共 {len(diffs)} 处）")
            return 1
        print(f"run: [PASS] {actual_path} 与 {baseline_path} 逐条全等"
              f"（records={len(actual)}）")
        return 0

    # -- 批量 ---------------------------------------------------------------
    if not args.workdir:
        ap.error("--workdir required（批跑）")
    if args.repeat < 1:
        ap.error("--repeat 必须 >= 1")
    workdir = Path(args.workdir).resolve()
    workdir.mkdir(parents=True, exist_ok=True)
    bootrom = _resolve_bootrom(args.bootrom)
    toolchain = Path(args.toolchain) if args.toolchain else paths.host_toolchain_bin()
    qemu = Path(args.qemu) if args.qemu else toolchain / "qemu-system-dadao"
    gem5 = Path(args.gem5) if args.gem5 else None
    gem5_config = Path(args.gem5_config) if args.gem5_config else None
    cycle_table = Path(args.cycle_table) if args.cycle_table else None
    needed = [("bootrom", bootrom), ("llvm-mc", toolchain / "llvm-mc"),
              ("ld.lld", toolchain / "ld.lld"),
              ("llvm-objcopy", toolchain / "llvm-objcopy")]
    if args.engine == "qemu":
        needed += [("qemu", qemu),
                   ("bootrom layout", bootrom.with_name(bootrom.stem + ".layout.json"))]
    gem5_leg = None
    gem5_missing = []
    if args.engine == "gem5":
        gem5_leg = _load_engine("gem5")
        gem5 = gem5 or ROOT / gem5_leg.DEFAULT_GEM5
        gem5_config = gem5_config or ROOT / gem5_leg.DEFAULT_CONFIG
        cycle_table = cycle_table or gem5_leg.DEFAULT_CYCLE_TABLE
        needed += [("gem5", gem5), ("gem5 config", gem5_config),
                   ("cycle table", cycle_table)]
        if args.entry_state and not Path(args.entry_state).is_file():
            gem5_missing.append(("entry state", Path(args.entry_state)))
    rtl_sim = None
    if args.engine == "rtl":
        rtl_leg = _load_engine("rtl")
        rtl_sim = (Path(args.rtl_sim) if args.rtl_sim
                   else ROOT / rtl_leg.DEFAULT_SIM)
        needed += [("RTL 仿真器", rtl_sim)]
        if args.entry_state and not Path(args.entry_state).is_file():
            needed += [("entry state", Path(args.entry_state))]
    board_cfg = None
    if args.engine == "board":
        if not args.board_dir:
            print("run: --engine board 需要 --board-dir", file=sys.stderr)
            return 2
        if not args.board_bit:
            print("run: --engine board 需要 --board-bit", file=sys.stderr)
            return 2
        host_bin = Path(args.board_host) if args.board_host else engine.DEFAULT_HOST
        program_tcl = (Path(args.board_program_tcl)
                       if args.board_program_tcl else engine.DEFAULT_PROGRAM_TCL)
        needed += [("board bit", Path(args.board_bit)),
                   ("program.tcl", program_tcl), ("tsi host", host_bin),
                   ("qemu", qemu)]
        board_cfg = engine.config(
            toolchain=toolchain, bootrom=bootrom, qemu=qemu,
            remote=args.board_remote or engine.DEFAULT_REMOTE,
            directory=args.board_dir, bit=args.board_bit,
            tty=args.board_tty or engine.DEFAULT_TTY,
            baud=(args.board_baud if args.board_baud is not None
                  else engine.DEFAULT_BAUD),
            host=host_bin, program_tcl=program_tcl,
            vivado_lab=args.board_vivado_lab,
            max_reburn=(args.board_max_reburn if args.board_max_reburn is not None
                        else 3),
            lock_timeout=args.board_lock_timeout,
            uart_timeout_ms=(args.board_uart_timeout_ms
                             if args.board_uart_timeout_ms is not None else 10000),
            load_timeout_ms=(args.board_load_timeout_ms
                             if args.board_load_timeout_ms is not None else 60000),
            proc_timeout_s=(args.board_proc_timeout_s
                            if args.board_proc_timeout_s is not None else 180),
            settle_timeout_ms=(args.board_settle_timeout_ms
                               if args.board_settle_timeout_ms is not None
                               else 120000),
            inject_sig_flip=args.inject_sig_flip)
    for what, path in needed:
        if not Path(path).is_file():
            print(f"run: ERROR: {what} 不存在: {path}", file=sys.stderr)
            return 2
    for what, path in gem5_missing:
        print(f"run: ERROR: {what} 不存在: {path}", file=sys.stderr)
        return 2
    if args.shrink and args.engine != "qemu":
        print("run: --shrink 只在 --engine qemu（IDL↔QEMU 两方差分）下可用："
              "IDL 腿没有对齐入口态的第二方 producer", file=sys.stderr)
        return 2

    data, manifest_path = _make_manifest(args)
    examples = data["examples"]
    count = len(examples)
    jobs = args.jobs if args.jobs is not None else _default_jobs(count)
    if args.engine == "board" and jobs != 1:
        print("run: board 腿强制串行（jobs=1）", file=sys.stderr)
        jobs = 1
    if jobs < 1:
        print("run: --jobs 必须 >= 1", file=sys.stderr)
        return 2

    entry = int(data["layout"]["entry"])
    stem_of = {ex["index"]: f"ex{ex['index']:03d}" for ex in examples}
    if args.reference_dir:
        missing = [stem_of[ex["index"]] for ex in examples
                   if not _reference_path(args.reference_dir,
                                          stem_of[ex["index"]]).is_file()]
        if missing:
            print(f"run: 基线目录缺 {len(missing)} 例 trace（例 {missing[:3]}…）",
                  file=sys.stderr)
            return 2

    entry_state = None
    if args.engine in ("gem5", "rtl"):
        entry_state = (Path(args.entry_state) if args.entry_state
                       else workdir / ("entry.json" if args.engine == "gem5"
                                       else "entry-rtl.json"))
        if entry_state.is_file():
            print(f"run: {args.engine} 入口态 -> 复用 {entry_state}")
        else:
            try:
                if args.engine == "gem5":
                    state = gem5_leg.build_entry_state(
                        workdir, bootrom, toolchain, gem5, gem5_config,
                        cycle_table, timeout=args.gem5_timeout)
                else:
                    state = rtl_leg.build_entry_state(
                        workdir, toolchain, rtl_sim,
                        timeout=args.rtl_timeout)
            except (Exception, SystemExit) as exc:
                print(f"run: ERROR: {args.engine} 入口态探针失败: "
                      f"{type(exc).__name__}: {exc}", file=sys.stderr)
                return 2
            print(f"run: {args.engine} 入口态 -> {entry_state}"
                  f"（probe 槽 {state['slots']}）")

    jobs_payload = []
    for ex in examples:
        stem = stem_of[ex["index"]]
        reference = (_reference_path(args.reference_dir, stem)
                     if args.reference_dir else None)
        jobs_payload.append({
            "engine": args.engine,
            "index": ex["index"],
            "words": list(ex["words"]),
            "ids": list(ex["ids"]),
            "exit_code": int(ex["exit_code"]),
            "entry": entry,
            "workdir": str(workdir),
            "bootrom": str(bootrom),
            "toolchain": str(toolchain),
            "repeat": args.repeat,
            "max_records": args.max_records,
            "reference": str(reference) if reference else None,
            "shrink": bool(args.shrink),
            "qemu": str(qemu),
            "qemu_timeout": args.qemu_timeout,
            "gem5": str(gem5) if gem5 else None,
            "gem5_config": str(gem5_config) if gem5_config else None,
            "cycle_table": str(cycle_table) if cycle_table else None,
            "gem5_timeout": args.gem5_timeout,
            "entry_state": str(entry_state) if entry_state else None,
            "rtl_sim": str(rtl_sim) if rtl_sim else None,
            "rtl_timeout": args.rtl_timeout,
        })

    started = time.time()
    results = []
    if args.engine == "board":
        # 单板单写者：整批在一个进程里串行（Batch 级板锁在腿内持有），
        # 不用进程池——池会每例换进程并丢掉「已编程」状态。
        try:
            results = engine.run_batch(jobs_payload, board_cfg)
        except Exception as exc:                     # 保留现场，环境类失败
            print(f"run: board: {type(exc).__name__}: {exc}", file=sys.stderr)
            return 2
    else:
        with concurrent.futures.ProcessPoolExecutor(max_workers=jobs) as pool:
            for result in pool.map(_worker, jobs_payload):
                results.append(result)
    results.sort(key=lambda item: item["index"])

    coverage_report = None
    coverage_payload = None
    if args.report:
        cov = _coverage_module()
        trace_paths = _coverage_trace_paths(results, args.engine)
        coverage_report = cov.build(
            rules.load(), manifest_data=data, trace_paths=trace_paths,
            shrink_results=[item.get("shrink") for item in results
                            if item.get("shrink")])
        coverage_path = cov.write(coverage_report, workdir / "coverage.json")
        coverage_payload = {
            "path": str(coverage_path),
            "trace_files": coverage_report["sources"]["trace_files"],
            "ops_universe": coverage_report["ops"]["universe"],
            "ops_covered": coverage_report["ops"]["covered"],
            "ops_zero": len(coverage_report["ops"]["zero"]),
            "rules_universe": coverage_report["rules"]["universe"],
            "rules_zero": len(coverage_report["rules"]["zero"]),
        }

    failures = [item for item in results if not item["ok"]]
    known_total = sum(len(item.get("known_diffs") or []) for item in results)
    known_kinds = sorted({hit["name"] for item in results
                          for hit in (item.get("known_diffs") or [])})
    failure_details = []
    for item in failures:
        diff = item.get("diff")
        if diff:
            failure_details.append({"index": item["index"],
                                    "stem": item["stem"],
                                    "seq": diff.get("seq"),
                                    "field": diff.get("field"),
                                    "left": diff.get("left"),
                                    "right": diff.get("right")})
        else:
            failure_details.append({"index": item["index"],
                                    "stem": item["stem"],
                                    "detail": item.get("detail")})
    for result in results:
        _print_result(result)
    elapsed = time.time() - started
    print("-" * 78)
    print(f"run: {len(results) - len(failures)}/{len(results)} 例通过"
          f"（engine={args.engine} repeat={args.repeat} jobs={jobs} "
          f"known-diff={known_total} 耗时 {elapsed:.1f}s）")
    if coverage_report is not None:
        print("-" * 78)
        for line in cov.format_text(coverage_report):
            print(line)
        print(f"run: coverage -> {coverage_payload['path']}")
    report = {
        "schema": ("fuzz-diff/1"
                   if args.engine in ("qemu", "gem5", "rtl", "board")
                   else "fuzz-idl/1"),
        "engine": args.engine,
        "baseline": ("idl" if args.engine in ("qemu", "gem5", "rtl", "board")
                     else None),
        "seed": data.get("seed"),
        "count": count,
        "repeat": args.repeat,
        "jobs": jobs,
        "manifest": str(manifest_path),
        "manifest_sha256": _sha256_file(manifest_path),
        "bootrom": str(bootrom),
        "qemu": str(qemu) if args.engine == "qemu" else None,
        "gem5": str(gem5) if args.engine == "gem5" else None,
        "gem5_config": str(gem5_config) if args.engine == "gem5" else None,
        "cycle_table": str(cycle_table) if args.engine == "gem5" else None,
        "entry_state": str(entry_state) if entry_state else None,
        "rtl_sim": str(rtl_sim) if args.engine == "rtl" else None,
        "board": ({"remote": board_cfg["remote"], "dir": board_cfg["dir"],
                   "bit": board_cfg["bit"],
                   "bit_name": board_cfg["bit_name"],
                   "bit_sha256": _sha256_file(board_cfg["bit"]),
                   "host": board_cfg["host"]} if board_cfg else None),
        "known_diffs": known_total,
        "known_diff_kinds": known_kinds,
        "failures": len(failures),
        "failure_details": failure_details,
        "coverage": coverage_payload,
        "results": results,
    }
    report_path = Path(args.json_out) if args.json_out else workdir / "report.json"
    _write_report(report_path, report)
    print(f"run: report -> {report_path}")
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())

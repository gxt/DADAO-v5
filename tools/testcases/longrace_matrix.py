#!/usr/bin/env python3
"""longrace_matrix.py — longrace覆盖矩阵 / 单例阈值 / 预构建表的单一真源。

本模块只描述“有哪些成员、怎么跑、拿什么当单例、什么结构不适用”，
不含执行逻辑；执行在 ``longrace.py``。矩阵真源 = 用户 2026-12-05 口径
（``.tao/tasks/infra/m20-infra-042-longrace 重建.md`` 第 4 条）：

* tiny  —— QEMU system / gem5 FS atomic / chipyard Tiny；
* vast  —— QEMU system / gem5 FS timing / chipyard Vast；
* user  —— QEMU user / gem5 SE atomic / gem5 SE timing。

每条成员都显式给出环境、引擎、套件、引擎类别（决定单例阈值）与命令。
**结构不适用**的格子也显式列出（``STRUCTURAL``），不静默消失；依赖未完成的
成员标 ``pending_dep``（报告单列，不计失败）。
"""

from __future__ import annotations

from dataclasses import dataclass

# 运行时默认路径（运行期目录；仓库内相对路径）。测试程序/产物统一落
# `.dadao/tests`（用户 2026-12-06 20:39）；组件私有构建仍在 `.longrace`。
WORK = ".dadao/tests/longrace-members"
TEST_ARTIFACTS = ".dadao/tests"
TOOLCHAIN = ".dadao/cross-toolchain/bin"
GEM5 = ".work/source/gem5/build/DADAO/gem5.opt"
GEM5_FAST = ".work/source/gem5/build/DADAO/gem5.fast"
GEM5_FS = ".work/source/gem5/configs/dadao/fs.py"
GEM5_SE = ".work/source/gem5/configs/dadao/se.py"
CHIPYARD_TINY = (".work/source/chipyard/sims/verilator/"
                 "simulator-chipyard.harness-WumingTinyConfig")
CHIPYARD_VAST = (".work/source/chipyard/sims/verilator/"
                 "simulator-chipyard.harness-WumingVastConfig")
BOOTROM_TINY = ".dadao/tests/bootrom/tiny/bootrom_tiny.bin"

# 单例墙钟阈值（秒）；用户口径：QEMU < 30 min、gem5 < 60 min、RTL < 120 min。
ENGINE_CLASSES = ("qemu", "gem5", "rtl")
DEFAULT_THRESHOLDS = {"qemu": 30 * 60, "gem5": 60 * 60, "rtl": 120 * 60}
DEFAULT_BUDGET_SECONDS = 8 * 3600

# 结构不适用（env, engine, suite, reason）。矩阵格必须“在场但显式 N/A”，
# 不允许因为驱动不支持就从清单里消失（用户 2026-12-05 口径）。
STRUCTURAL = (
    ("tiny", "gem5-fs", "embench",
     "run_embench_tiny 只支持 --engine qemu|chipyard；gem5 FS Tiny 无该套件驱动"),
    ("tiny", "gem5-fs", "picolibc",
     "run_picolibc_tests_tiny 只支持 --engine qemu|chipyard"),
    ("tiny", "chipyard", "ansibench",
     "run_ansibench_tiny 只支持 --engine qemu|gem5（chipyard 无 semihost 文件/计时路径）"),
    ("user", "qemu-user", "inst",
     "裸机 inst 语料需要 BootROM + 物理装载，user 模式无该系统态载体"),
    ("user", "qemu-user", "arch",
     "裸机 arch 语料（cfx/PTW/cache）需要系统态机器，user 模式结构不适用"),
    ("user", "qemu-user", "idl",
     "IDL 四方需要 qemu-system/gem5-fs/chipyard 三方系统态载体"),
    ("user", "gem5-se", "inst",
     "裸机 inst 语料需要 BootROM + 物理装载，gem5 SE 无系统态载体"),
    ("user", "gem5-se", "arch",
     "裸机 arch 语料需要系统态机器，gem5 SE 结构不适用"),
    ("user", "gem5-se", "idl",
     "IDL 四方需要系统态三方载体"),
    ("vast", "chipyard", "linux-ltp",
     "chipyard RTL 只跑裸机语料；Linux 需要系统态内存/中断模型，结构不适用"),
    ("vast", "chipyard", "linux-kselftest",
     "chipyard RTL 不跑 Linux 套件（结构不适用）"),
    ("vast", "chipyard", "linux-embench",
     "chipyard RTL 不跑 Linux 内 tset（结构不适用）"),
    ("vast", "chipyard", "linux-ansibench",
     "chipyard RTL 不跑 Linux 内 tset（结构不适用）"),
    ("vast", "chipyard", "linux-libc-test",
     "chipyard RTL 不跑 Linux 内 tset（结构不适用）"),
    # tiny 只有 IDL 四方跨引擎成员；单引擎套件格子已在上方列出。
)

# 逐 case 剔除（m20-infra-066）：键 = ``(scope, case)``，值 = 理由。
# 只影响列出的 scope；同 case 在其它 scope 仍照常枚举。名单主要来自
# ``m20-testcases-068`` 的 6 h（21600 s）复测：17 条仍超时（atomic 7 + timing 10），
# 见该任务书完成区/审阅记录；以及 ``m20-testcases-072``（第七轮 triage）的
# picolibc 编译器后端口径。调度器枚举时跳过并记 ``catalog_info[key]
# ["excluded"]``；覆盖断言 = ``items + excluded == catalog``。
_EXC_068_6H = "m20-testcases-068：6 h（21600 s）预算内未完成"
_EXC_067_SLOW = ("m20-testcases-067：qemu 墙钟 >120 s，gem5 不跑"
                 "（lua/mafft/XSBench/nbench/SimpleMOC）；"
                 "第七轮 6 h 实测仍超时")
_EXC_025_6H = ("m20-gem5-025：TLB 修复后 timing 实测 21601 s 超 6 h"
               "（atomic 同例 17030 s，中位比 1.39 ⇒ 约 6.6 h）")
# m20-testcases-072: LLVM DADAO 后端在 binary128（long double）codegen 上
# 直接 fatal error（LegalizeTypes："unsupported library call operation"），
# 最小复现 = 用 meson 的 target 参数编译 test-ceil.c 并加 -D_TEST_LONG_DOUBLE
# （去掉该 define 即 rc=0）。这是编译器能力缺口，另立 LLVM 任务修
# ``DADAOSubtarget.cpp`` 缺失的 f128 libcall（CEIL_F128/NEARBYINT_F128 等）；
# 在修好前这三个 picolibc 用例不调度（它们是 compiler-gap，不是链接溢出）。
_EXC_072_F128_BACKEND = (
    "m20-testcases-072：clang DADAO 后端 f128（long double）codegen 缺口 —— "
    "LegalizeTypes 报 'unsupported library call operation'"
    "（-D_TEST_LONG_DOUBLE 的 test-ceil.c 最小复现；RTLIB::CEIL_F128/"
    "NEARBYINT_F128 未注册）；另立 LLVM 任务")
_EXC_072_CHIPYARD_RESPONDER = (
    "m20-testcases-072：chipyard WumingSemi responder 在 SYS_GET_CMDLINE 之后"
    "弄坏客态参数块/文件名指针（test-stat 第 3 次 SYS_OPEN 对已存在文件报 "
    "ENOENT、SYS_REMOVE 同报 ENOENT；semihost-times/-gettimeofday 报 "
    "guest-memory read outside the window）；同一 ELF 在 qemu 全 PASS ⇒ "
    "引擎侧 gap，另立 chipyard 任务（chipyard picolibc 已 marathon-only）")
CASE_EXCLUDE = {
    ("tiny-qemu-system", "test-ceil"): _EXC_072_F128_BACKEND,
    ("tiny-qemu-system", "test-math-funcs"): _EXC_072_F128_BACKEND,
    ("tiny-qemu-system", "test-long-double"): _EXC_072_F128_BACKEND,
    ("tiny-chipyard", "test-ceil"): _EXC_072_F128_BACKEND,
    ("tiny-chipyard", "test-math-funcs"): _EXC_072_F128_BACKEND,
    ("tiny-chipyard", "test-long-double"): _EXC_072_F128_BACKEND,
    # m20-testcases-072: chipyard WumingSemi responder family gap -- after
    # SYS_GET_CMDLINE the guest's parameter block/filename pointer is corrupted
    # (test-stat's 3rd SYS_OPEN returns ENOENT while the file exists, then
    # SYS_REMOVE also ENOENT; semihost-times/-gettimeofday die with
    # "guest-memory read at 0x… is outside the window").  The identical ELFs
    # PASS under qemu (semihost-times/-gettimeofday) / qemu test-stat PASSES
    # with the per-case cwd fix, so the gap is the harness responder, not the
    # corpus; chipyard picolibc is marathon-only anyway (ISS-m20-804).
    ("tiny-chipyard", "test-stat"): _EXC_072_CHIPYARD_RESPONDER,
    ("tiny-chipyard", "semihost-times"): _EXC_072_CHIPYARD_RESPONDER,
    ("tiny-chipyard", "semihost-gettimeofday"): _EXC_072_CHIPYARD_RESPONDER,
    # atomic 7
    ("user-gem5-se-atomic", "MultiSource/Applications/aha"): _EXC_068_6H,
    ("user-gem5-se-atomic", "MultiSource/Applications/obsequi"): _EXC_068_6H,
    ("user-gem5-se-atomic",
     "MultiSource/Benchmarks/DOE-ProxyApps-C/Pathfinder"): _EXC_068_6H,
    ("user-gem5-se-atomic",
     "MultiSource/Benchmarks/MiBench/automotive-basicmath"): _EXC_068_6H,
    ("user-gem5-se-atomic", "MultiSource/Benchmarks/SciMark2-C"): _EXC_068_6H,
    ("user-gem5-se-atomic",
     "SingleSource/Benchmarks/BenchmarkGame/fannkuch"): _EXC_068_6H,
    ("user-gem5-se-atomic", "linpack"): _EXC_068_6H,
    # timing 10
    ("user-gem5-se-timing", "MultiSource/Applications/aha"): _EXC_068_6H,
    ("user-gem5-se-timing",
     "MultiSource/Benchmarks/DOE-ProxyApps-C/Pathfinder"): _EXC_068_6H,
    ("user-gem5-se-timing",
     "MultiSource/Benchmarks/DOE-ProxyApps-C/miniGMG"): _EXC_068_6H,
    ("user-gem5-se-timing", "MultiSource/Benchmarks/Ptrdist/ks"): _EXC_068_6H,
    ("user-gem5-se-timing", "MultiSource/Benchmarks/SciMark2-C"): _EXC_068_6H,
    ("user-gem5-se-timing",
     "SingleSource/Benchmarks/BenchmarkGame/fannkuch"): _EXC_068_6H,
    ("user-gem5-se-timing",
     "SingleSource/Benchmarks/BenchmarkGame/puzzle"): _EXC_068_6H,
    ("user-gem5-se-timing",
     "SingleSource/Benchmarks/Linpack/linpack-pc"): _EXC_068_6H,
    ("user-gem5-se-timing", "SingleSource/Benchmarks/Misc/fbench"): _EXC_068_6H,
    ("user-gem5-se-timing",
     "SingleSource/Benchmarks/Misc/fp-convert"): _EXC_068_6H,
    # 第七轮（2026-12-09）实测 6 h 仍超时的 gem5 用例
    ("user-gem5-se-atomic", "MultiSource/Benchmarks/nbench"): _EXC_067_SLOW,
    ("user-gem5-se-atomic", "MultiSource/Applications/lua"): _EXC_067_SLOW,
    ("user-gem5-se-atomic", "MultiSource/Benchmarks/mafft"): _EXC_067_SLOW,
    ("user-gem5-se-atomic",
     "MultiSource/Benchmarks/DOE-ProxyApps-C/XSBench"): _EXC_067_SLOW,
    ("user-gem5-se-atomic",
     "MultiSource/Benchmarks/DOE-ProxyApps-C/SimpleMOC"): _EXC_067_SLOW,
    ("user-gem5-se-atomic", "nbench"): _EXC_067_SLOW,
    ("user-gem5-se-timing", "MultiSource/Benchmarks/nbench"): _EXC_067_SLOW,
    ("user-gem5-se-timing", "MultiSource/Applications/lua"): _EXC_067_SLOW,
    ("user-gem5-se-timing", "MultiSource/Benchmarks/mafft"): _EXC_067_SLOW,
    ("user-gem5-se-timing",
     "MultiSource/Benchmarks/DOE-ProxyApps-C/XSBench"): _EXC_067_SLOW,
    ("user-gem5-se-timing",
     "MultiSource/Benchmarks/DOE-ProxyApps-C/SimpleMOC"): _EXC_067_SLOW,
    ("user-gem5-se-timing",
     "SingleSource/Benchmarks/BenchmarkGame/recursive"): _EXC_067_SLOW,
    ("user-gem5-se-timing", "nbench"): _EXC_067_SLOW,
    ("tiny-gem5-fs", "linpack"): _EXC_067_SLOW,
    # 第八轮（2026-12-09）实测 6 h 超时（025 修复后才真正执行的长例）
    ("user-gem5-se-timing", "MultiSource/Benchmarks/MallocBench/cfrac"): _EXC_067_SLOW,
    ("user-gem5-se-timing", "MultiSource/Applications/JM/lencod"): _EXC_067_SLOW,
    ("user-gem5-se-timing",
     "MultiSource/Benchmarks/MiBench/automotive-basicmath"): _EXC_067_SLOW,
    ("user-gem5-se-timing", "stream"): _EXC_067_SLOW,
    ("user-gem5-se-atomic", "coremark"): _EXC_067_SLOW,
    # timing 补 1（m20-gem5-025 修复后才可跑，实测仍超 6 h）
    ("user-gem5-se-timing", "MultiSource/Applications/obsequi"): _EXC_025_6H,
}


@dataclass(frozen=True)
class Member:
    env: str                 # tiny / vast / user
    engine: str              # qemu-system / qemu-user / gem5-fs / gem5-se / chipyard
    suite: str               # inst / arch / embench / ...
    cmd: str                 # 完整命令（相对仓库根）
    singleton_cmd: str       # 单例探查命令（只跑一个代表 case）
    engine_class: str        # qemu / gem5 / rtl（阈值档）
    singleton_case: str      # 单例代表 case id（报告用）
    singleton_basis: str = "filter"   # filter / member
    case_source: str = ""    # 运行后落地的 per-case JSON（相对仓库根）
    case_schema: str = ""    # inst / embench / picolibc / libc / llvm / ansibench / arch / suite
    pending_dep: str = ""    # 非空 ⇒ PENDING_DEP，不执行
    pending_reason: str = ""
    work_dir: str = ""
    scope_name: str = ""     # --member 覆盖时保留调用者给出的 scope
    always_run: bool = False # 独立成员：不参与单例筛选/马拉松，longrace 每次跑
    # 非空 ⇒ **强制进 marathon**（用户 2026-12-09 裁定）：常规轮次不跑，
    # 由 `make marathon` 单独执行；值为理由，写进 marathon.tsv 的 cause 列。
    marathon_reason: str = ""
    selector: str = ""       # case 选择开关（覆盖 schema 默认；tiny/user 同名套件不同）
    single_case: bool = False  # 整个成员就是一个用例（逐一点名，禁止默认兜底）
    # 共享写点：非空 ⇒ 该成员的 item 在**同一节点**上必须串行（m20-infra-061）。
    # 调度器按 (node, lane) 排他；不同节点仍并行。Linux 套件每例都会
    # `make headers_install` 写**共享内核构建树**（非 reuse 的内核构建也写它），
    # 未给私有 --work-dir 时 LTP 构建/镜像还写共享 suite 根；并发会互相踩坏
    # （实测 unifdef ... .tmp / libltp.a did not build）。
    shared_lane: str = ""

    @property
    def scope(self) -> str:
        return self.scope_name or f"{self.env}-{self.engine}"

    @property
    def key(self) -> tuple[str, str]:
        return (self.scope, self.suite)


def _mk(env: str, engine: str, suite: str, cmd: str, singleton_cmd: str,
        engine_class: str, singleton_case: str, case_schema: str,
        case_source: str | None = None, singleton_basis: str = "filter",
        pending_dep: str = "", pending_reason: str = "",
        scope_name: str = "", always_run: bool = False,
        selector: str = "", single_case: bool = False,
        shared_lane: str = "", marathon_reason: str = "") -> Member:
    wd = f"{WORK}/{env}-{engine}/{suite}"
    cmd = f"mkdir -p {wd} && " + cmd
    singleton_cmd = f"mkdir -p {wd} && " + singleton_cmd
    return Member(env=env, engine=engine, suite=suite, cmd=cmd,
                  singleton_cmd=singleton_cmd, engine_class=engine_class,
                  singleton_case=singleton_case,
                  singleton_basis=singleton_basis,
                  case_source=case_source if case_source is not None
                  else f"{wd}.json",
                  case_schema=case_schema, work_dir=wd,
                  pending_dep=pending_dep, pending_reason=pending_reason,
                  scope_name=scope_name, always_run=always_run,
                  selector=selector, single_case=single_case,
                  shared_lane=shared_lane, marathon_reason=marathon_reason)


def _tiny_inst(engine: str, platforms: str, engine_class: str) -> Member:
    wd = f"{WORK}/tiny-{engine}/inst"
    base = (f"DADAO_TEST_PROFILE=tiny python3 tests/ee-tiny/run_inst_tiny.py"
            f" --platforms {platforms} --json-out {wd}.json")
    return _mk("tiny", engine, "inst", base,
               base + " --vectors tests/inst/01-load-store", engine_class,
               "01-load-store", "inst", singleton_basis="vectors")


def _tiny_embench(engine: str, engine_class: str, sysroot_engine: str) -> Member:
    wd = f"{WORK}/tiny-{engine}/embench"
    base = (f"DADAO_TEST_PROFILE=tiny python3 tests/ee-tiny/run_embench_tiny.py"
            f" --profile tiny --engine {sysroot_engine} --opt O2 --jobs 8"
            f" --json-out {wd}.json")
    return _mk("tiny", engine, "embench", base,
               base + " --only crc32", engine_class, "embench/crc32-O2",
               "embench")


def _tiny_ansibench(engine: str, engine_class: str, drv_engine: str) -> Member:
    wd = f"{WORK}/tiny-{engine}/ansibench"
    base = (f"DADAO_TEST_PROFILE=tiny python3 tests/ee-tiny/run_ansibench_tiny.py"
            f" --profile tiny --engine {drv_engine} --json-out {wd}.json")
    return _mk("tiny", engine, "ansibench", base,
               base + " --only coremark --coremark-iterations 1",
               engine_class, "coremark", "ansibench")


def _tiny_picolibc(engine: str, engine_class: str,
                   drv_engine: str, marathon_reason: str = "") -> Member:
    wd = f"{WORK}/tiny-{engine}/picolibc"
    base = (f"DADAO_TEST_PROFILE=tiny python3 tests/ee-tiny/run_picolibc_tests_tiny.py"
            f" --profile tiny --engine {drv_engine} --jobs 8 --json {wd}.json")
    return _mk("tiny", engine, "picolibc", base,
               base + " --only basename", engine_class, "basename", "picolibc",
               marathon_reason=marathon_reason)


def _user_suite(suite: str, driver: str, engine: str, engine_class: str,
                extra: str = "") -> Member:
    """user 环境 tset 成员：qemu-user / gem5 SE（atomic|timing）。"""
    wd = f"{WORK}/user-{engine}/{suite}"
    json_out = f"{wd}.json"
    if engine.startswith("gem5-se"):
        ename = "gem5-se"
        if engine.endswith("timing"):
            # gem5 SE timing exits 1 without a cycle table (se.py requires
            # --cycle-table or the three explicit latencies).  The value must be
            # an **absolute** path expanded at run time: the worker runs
            # `cd <repo> && bash -c <cmd>`, so $(pwd) is the repo root.  Double
            # quotes (not single) are required for $(pwd) to expand.
            prefix = ('DADAO_GEM5_SE_SIM_ARGS="--cpu-type timing'
                      ' --cycle-table $(pwd)/contracts/wuming-cycles.yaml" ')
        else:
            prefix = "DADAO_GEM5_SE_SIM_ARGS='--cpu-type atomic' "
    else:
        ename = "qemu"
        prefix = ""
    if suite == "ansibench":
        base = (f"{prefix}python3 tests/ee-user/run_ansibench_user.py --link-mode static"
                f" --engine {ename} --jobs 48 --json-out {json_out}{extra}")
        single = base + " --only coremark"
    else:
        base = (f"{prefix}python3 {driver} --link-mode static --engine {ename}"
                f" --jobs 48 --json-out {json_out}{extra}")
        single = base + (" --filter 'basename'" if suite == "libc-test" else
                         (" --limit 1" if suite == "llvm-ts" else
                          " --filter 'crc32'"))
    return _mk("user", engine, suite, base, single, engine_class,
               "coremark" if suite == "ansibench" else
               ("basename" if suite == "libc-test" else
                ("simd" if suite == "llvm-ts" else "embench/crc32-O2")),
               "ansibench" if suite == "ansibench" else
               ("libc" if suite == "libc-test" else
                ("llvm" if suite == "llvm-ts" else "embench")),
               selector="--only" if suite in ("llvm-ts", "ansibench")
               else "--filter")


USER_DRIVERS = {
    "libc-test": "tests/ee-user/run_libc_test_user.py",
    "llvm-ts": "tests/ee-user/run_llvm_ts_user.py",
    "embench": "tests/ee-user/run_embench_user.py",
}


def _vast_linux(suite: str, only: str, engine: str, engine_class: str,
                pending_dep: str, pending_reason: str = "") -> Member:
    wd = f"{WORK}/vast-{engine}/{suite}"
    # Every Linux-suite member writes the **shared** kernel build tree
    # (headers_install; the kernel build when the node leg does not pass
    # --reuse-kernel) and may write the shared suite root (LTP build/image).
    # Two such items on one node corrupt each other, so the scheduler runs at
    # most one per node (m20-infra-061: `shared_lane`).
    lane = "linux-shared-tree"
    if engine.startswith("gem5"):
        # gem5 FS 启动 Linux（m20-gem5-021）未完成前，Linux 成员不能执行。
        base = f"# PENDING_DEP {pending_dep}: gem5 FS Linux console path"
        return _mk("vast", engine, suite, base, base, engine_class, only,
                   "suite", pending_dep=pending_dep,
                   pending_reason=pending_reason, shared_lane=lane)
    if suite.startswith("linux-"):
        # Linux 内 tset（embench/ansibench/libc-test）的 guest 装载器随
        # m20-gem5-021 的 Linux 链交付；此前显式 PENDING_DEP，不静默跳过。
        base = f"# PENDING_DEP {pending_dep}: {pending_reason or 'Linux 内 tset 装载器未交付'}"
        return _mk("vast", engine, suite, base, base, engine_class, only,
                   "suite", pending_dep=pending_dep,
                   pending_reason=pending_reason or "Linux 内 tset 装载器未交付",
                   shared_lane=lane)
    # Node leg (m20-infra-057): the controller builds the kernel
    # (`linux-vmlinux` prebuild, `.longrace/build/linux/vmlinux`) and syncs it;
    # the node reuses it (`--reuse-kernel`, no shared-tree write) and builds
    # only this case's archive in its private --work-dir.  Without the reuse
    # flag every concurrent per-case item would rebuild `.work/build/linux`
    # and the writer guard refuses the siblings (measured: rc=75), which is a
    # different red than the case's own verdict.
    base = (f"DADAO_LINUX_BUILD=.longrace/build/linux "
            f"python3 tools/linux/suite/run_suite.py --suite {suite}"
            f" --task-id m20-infra-042 --initrd-mode external --reuse-kernel"
            f" --skip-checks --json-out {wd}.json")
    return _mk("vast", engine, suite, base,
               base + f" --only {only}", engine_class, only, "suite",
               pending_dep=pending_dep, pending_reason=pending_reason,
               shared_lane=lane)


def _vast_arch(engine: str, platforms: str, engine_class: str,
               env_prefix: str = "") -> Member:
    wd = f"{WORK}/vast-{engine}/arch"
    base = (f"{env_prefix}DADAO_TEST_PROFILE=vast python3 tests/arch/run_arch.py"
            f" --platforms {platforms} --level all --cache-model off"
            f" --work-dir {wd} --json-out {wd}.json")
    if platforms == "gem5":
        base += f" --gem5 {GEM5} --gem5-config {GEM5_FS}"
    elif platforms == "chipyard":
        base += f" --chipyard-sim {CHIPYARD_VAST}"
    return _mk("vast", engine, "arch", base, base + " --case arch-umon-001",
               engine_class, "arch-umon-001", "arch")


def build_matrix() -> list[Member]:
    members: list[Member] = []
    # ---------------- tiny ----------------
    members.append(_tiny_inst("qemu-system", "qemu", "qemu"))
    members.append(_tiny_embench("qemu-system", "qemu", "qemu"))
    members.append(_tiny_ansibench("qemu-system", "qemu", "qemu"))
    members.append(_tiny_picolibc("qemu-system", "qemu", "qemu"))
    members.append(_tiny_inst("gem5-fs", "gem5", "gem5"))
    members.append(_tiny_ansibench("gem5-fs", "gem5", "gem5"))
    members.append(_tiny_inst("chipyard", "chipyard", "rtl"))
    members.append(_tiny_embench("chipyard", "rtl", "chipyard"))
    # 用户 2026-12-09 裁定：RTL picolibc 单例 4–7 h（ISS-m20-804），
    # 常规轮次不跑，移 marathon（`make marathon` 单独执行）。
    members.append(_tiny_picolibc(
        "chipyard", "rtl", "chipyard",
        marathon_reason="ISS-m20-804：单例 4–7 h（3000 万 cycle 级），"
                        "常规轮次移 marathon（用户 2026-12-09 裁定）"))
    # IDL 四方：`--only <tests/inst case id>` 逐 case 拆（m20-infra-049）。
    # 直接调驱动（`make check-idl-full` 不接受 --only，无法逐 case 分发）；
    # 三方平台与 jobs 与原 make 目标一致。
    idl_cmd = ("python3 idl/tools/idl_four_way.py "
               "--platforms qemu,gem5,chipyard --jobs 48")
    members.append(_mk("tiny", "four-way", "idl", idl_cmd,
                       idl_cmd + " --only ld.o_rrii_rd", "rtl",
                       "ld.o_rrii_rd", "idl", case_source="",
                       singleton_basis="filter", selector="--only"))
    # ---------------- vast ----------------
    members.append(_vast_arch("qemu-system", "qemu", "qemu"))
    members.append(_vast_linux("kselftest", "mm-map-fixed-noreplace",
                               "qemu-system", "qemu", ""))
    members.append(_vast_linux("ltp", "ltp-fcntl01",
                               "qemu-system", "qemu", ""))
    members.append(_vast_arch("gem5-fs", "gem5", "gem5",
                              env_prefix="PARITY_GEM5_ARGS='--cpu-type timing' "))
    members.append(_vast_arch("chipyard", "chipyard", "rtl"))
    members.append(_vast_linux("kselftest", "mm-map-fixed-noreplace",
                               "gem5-fs", "gem5", "m20-gem5-021",
                               "gem5 FS 启动 Linux 未完成"))
    members.append(_vast_linux("ltp", "ltp-fcntl01",
                               "gem5-fs", "gem5", "m20-gem5-021",
                               "gem5 FS 启动 Linux 未完成"))
    for suite in ("linux-embench", "linux-ansibench", "linux-libc-test"):
        members.append(_vast_linux(suite, "bench", "qemu-system", "qemu",
                                   "m20-gem5-021",
                                   "Linux 内 tset 装载器随 gem5 FS Linux 链交付"))
        members.append(_vast_linux(suite, "bench", "gem5-fs", "gem5",
                                   "m20-gem5-021",
                                   "Linux 内 tset 装载器随 gem5 FS Linux 链交付"))
    # ---------------- user ----------------
    for suite, driver in USER_DRIVERS.items():
        members.append(_user_suite(suite, driver, "qemu-user", "qemu"))
        members.append(_user_suite(suite, driver, "gem5-se-atomic", "gem5"))
        members.append(_user_suite(suite, driver, "gem5-se-timing", "gem5"))
    members.append(_user_suite("ansibench", "", "qemu-user", "qemu"))
    members.append(_user_suite("ansibench", "", "gem5-se-atomic", "gem5"))
    members.append(_user_suite("ansibench", "", "gem5-se-timing", "gem5"))
    # HINT 已移出 longrace 阵容（用户 2026-12-06 22:47）：实测 qemu-user 单例
    # `--only hint -DRUNTM=0.01` 跑到 30 min 仍未结束（> qemu case 超时 1800 s），
    # gem5/RTL 只会更慢；按「超时就不放进 longrace」的裁定整体移除，不设超时例外。
    # `run_ansibench_user.SEPARATE_MEMBERS` 仍把 hint 排除在 ansibench catalog 外，
    # 避免它作为普通 case 重新进来后被 1800 s 掐死。
    #   ~/DADAO 的 ansibench-hint 历史数据保留在运行期证据目录，供后续单独立项。
    return members


DEFAULT_MEMBERS = build_matrix()


# 预构建表：组件 + 测试套件。构建在longrace 窗口外执行；每行独立计时、落产物 sha256。
# ``rebuild`` 行先删除工作目录再跑，证明“不复用旧二进制”。
PRIVATE = ".longrace"

# 预构建分区（用户 2026-12-06 三条硬裁定）：
#   shared   —— 只读复用 `.dadao` 已安装内容 + md5 锁，**不在 longrace 重建**；
#   private  —— longrace 在 `.longrace/source|build` 真构建，**不引用 `.work` 产物**。
SHARED_FROM_DADAO = ("llvm", "musl", "picolibc")
PRIVATE_BUILD = ("linux", "busybox", "qemu", "gem5", "chipyard")

PREBUILD_COMPONENTS = (
    # B 方案（用户 2026-12-06）：llvm 只读复用共享 `.dadao/cross-toolchain` 与
    # `.work/{source,build}/llvm`，**不私有重建**（旧行会把 build/llvm 复制成
    # 46 GiB 的私有树并造成断链）；`shared=True` 行只做软链 + md5 锁定。
    {"name": "llvm", "kind": "component", "shared": True,
     "cmd": ("# SHARED: 只读引用 .dadao/cross-toolchain + .work/source/llvm-project"
             " + .work/build/llvm（md5 锁定），不重建"),
     "manual": ("llvm 复用共享工具链（B 方案）：.longrace/{source/llvm-project,"
                "build/llvm} 软链到主工作树，clang/lld 取 .dadao/cross-toolchain"),
     "artifacts": [".dadao/cross-toolchain/bin/clang",
                   ".dadao/cross-toolchain/bin/lld"]},
    {"name": "musl", "kind": "component", "shared": True,
     "cmd": "# SHARED: musl 安装于 .dadao/dadao-linux-musl（只读 + md5）",
     "manual": ("musl 复用 .dadao/dadao-linux-musl（crt0*/libc.a/libc.so）；"
                "不在 longrace 重建"),
     "artifacts": [".dadao/dadao-linux-musl/lib/libc.a",
                   ".dadao/dadao-linux-musl/lib/crt1.o"]},
    {"name": "picolibc", "kind": "component", "shared": True,
     "cmd": "# SHARED: picolibc 安装于 .dadao/dadao-unknown-elf（只读 + md5）",
     "manual": ("picolibc 复用 .dadao/dadao-unknown-elf（include + lib）；"
                "主控机 build-picolibc 后安装，节点同步；不在 longrace 重建"),
     "artifacts": [".dadao/dadao-unknown-elf/lib/libc.a",
                   ".dadao/dadao-unknown-elf/lib/picolibc.ld"]},
    {"name": "busybox", "kind": "component", "private": True,
     "cmd": ("mkdir -p " + PRIVATE + "/source && cp -a .work/source/busybox "
             + PRIVATE + "/source/busybox && "
             "DADAO_BUSYBOX_SOURCE=" + PRIVATE + "/source/busybox "
             "DADAO_BUSYBOX_BUILD=" + PRIVATE + "/build/busybox "
             "make build-busybox JOBS=32"),
     "artifacts": [f"{PRIVATE}/build/busybox/busybox"]},
    {"name": "qemu", "kind": "component", "private": True,
     "cmd": ("DADAO_PRIVATE_ROOT=.longrace tools/infra/private_source.sh qemu m20-infra-042 && "
             "DADAO_SOURCE_ROOT=" + PRIVATE + "/source "
             "make build-qemu QEMU_BUILD=" + PRIVATE + "/build/qemu JOBS=32"),
     "artifacts": [f"{PRIVATE}/build/qemu/qemu-system-dadao",
                   f"{PRIVATE}/build/qemu/qemu-dadao"]},
    {"name": "gem5", "kind": "component", "private": True,
     "cmd": ("DADAO_PRIVATE_ROOT=.longrace tools/infra/private_source.sh gem5 m20-infra-042 && "
             "python3 tools/gem5/build_gem5.py --source "
             + PRIVATE + "/source/gem5 --build " + PRIVATE
             + "/build/gem5 --jobs 32"),
     "cmd_fast": ("DADAO_PRIVATE_ROOT=.longrace tools/infra/private_source.sh gem5 m20-infra-042 && "
                  "python3 tools/gem5/build_gem5.py --source "
                  + PRIVATE + "/source/gem5 --build " + PRIVATE
                  + "/build/gem5 --jobs 32 --variant fast"),
     "artifacts": [f"{PRIVATE}/source/gem5/build/DADAO/gem5.opt"],
     "artifacts_fast": [f"{PRIVATE}/source/gem5/build/DADAO/gem5.fast"]},
    {"name": "chipyard-sim", "kind": "component", "private": True,
     "cmd": ("mkdir -p " + PRIVATE + "/source && cp -a .work/source/chipyard "
             + PRIVATE + "/source/chipyard && make -C " + PRIVATE
             + "/source/chipyard/sims/verilator -j32 "
             "simulator-chipyard.harness-WumingTinyConfig "
             "simulator-chipyard.harness-WumingVastConfig"),
     "artifacts": [f"{PRIVATE}/source/chipyard/sims/verilator/"
                   "simulator-chipyard.harness-WumingTinyConfig",
                   f"{PRIVATE}/source/chipyard/sims/verilator/"
                   "simulator-chipyard.harness-WumingVastConfig"]},
    {"name": "linux-vmlinux", "kind": "component", "private": True,
     "cmd": ("DADAO_PRIVATE_ROOT=.longrace tools/infra/private_source.sh linux m20-infra-042 && "
             "DADAO_LINUX_SOURCE=" + PRIVATE + "/source/linux "
             "DADAO_LINUX_BUILD=" + PRIVATE + "/build/linux "
             "python3 tools/linux/make_defconfig.py && "
             "DADAO_LINUX_SOURCE=" + PRIVATE + "/source/linux "
             "DADAO_LINUX_BUILD=" + PRIVATE + "/build/linux "
             "python3 tools/linux/make_vmlinux.py && "
             "DADAO_LINUX_SOURCE=" + PRIVATE + "/source/linux "
             "DADAO_LINUX_BUILD=" + PRIVATE + "/build/linux "
             "python3 userland/images/minifs/make_initramfs.py"),
     "artifacts": [f"{PRIVATE}/build/linux/vmlinux",
                   f"{PRIVATE}/build/linux/initramfs/initramfs.cpio"],
     "rebuilt_by": "linux-kselftest,linux-ltp"},
)

PREBUILD_SUITES = (
    {"name": "arch", "kind": "suite", "schema": "arch",
     "cmd": f"DADAO_TEST_PROFILE=vast python3 tests/arch/run_arch.py"
            f" --platforms qemu --level all --cache-model off"
            f" --case arch-umon-001 --work-dir {WORK}/prebuild/work-arch",
     "artifacts": [f"{WORK}/prebuild/work-arch/run.json"],
     "rebuild": f"{WORK}/prebuild/work-arch"},
    {"name": "inst", "kind": "suite", "schema": "inst",
     "cmd": f"DADAO_TEST_PROFILE=tiny python3 tests/ee-tiny/run_inst_tiny.py"
            f" --platforms qemu --vectors tests/inst/01-load-store"
            f" --work-dir {WORK}/prebuild/work-inst"
            f" --json-out {WORK}/prebuild/inst.json",
     "artifacts": [f"{WORK}/prebuild/inst.json"],
     "rebuild": f"{WORK}/prebuild/work-inst"},
    {"name": "embench", "kind": "suite", "schema": "embench",
     "cmd": f"DADAO_TEST_PROFILE=tiny python3 tests/ee-tiny/run_embench_tiny.py"
            f" --profile tiny --engine qemu --opt O2 --only crc32 --jobs 1"
            f" --json-out {WORK}/prebuild/embench.json",
     "artifacts": [f"{WORK}/prebuild/embench.json"],
     "rebuild": f"{WORK}/prebuild/work-embench"},
    {"name": "ansibench", "kind": "suite", "schema": "ansibench",
     "cmd": f"python3 tests/ee-user/run_ansibench_user.py --link-mode static"
            f" --engine qemu --only coremark --jobs 1"
            f" --json-out {WORK}/prebuild/ansibench.json",
     "artifacts": [f"{WORK}/prebuild/ansibench.json"],
     "rebuild": f"{WORK}/prebuild/work-ansibench"},
    {"name": "picolibc", "kind": "suite", "schema": "picolibc",
     "cmd": f"DADAO_TEST_PROFILE=tiny python3 tests/ee-tiny/run_picolibc_tests_tiny.py"
            f" --profile tiny --engine qemu --only basename --force"
            f" --json {WORK}/prebuild/picolibc.json",
     "artifacts": [f"{WORK}/prebuild/picolibc.json"],
     "rebuild": f"{WORK}/prebuild/work-picolibc"},
    {"name": "libc-test", "kind": "suite", "schema": "libc",
     "cmd": f"python3 tests/ee-user/run_libc_test_user.py --link-mode static"
            f" --engine qemu --filter basename --jobs 1"
            f" --json-out {WORK}/prebuild/libc-test.json",
     "artifacts": [f"{WORK}/prebuild/libc-test.json"],
     "rebuild": f"{WORK}/prebuild/work-libc-test"},
    {"name": "llvm-ts", "kind": "suite", "schema": "llvm",
     "cmd": f"python3 tests/ee-user/run_llvm_ts_user.py --link-mode static"
            f" --engine qemu --limit 1 --jobs 1"
            f" --json-out {WORK}/prebuild/llvm-ts.json",
     "artifacts": [f"{WORK}/prebuild/llvm-ts.json"],
     "rebuild": f"{WORK}/prebuild/work-llvm-ts"},
    {"name": "linux-kselftest", "kind": "suite", "schema": "suite",
     "cmd": ("DADAO_LINUX_SOURCE=" + PRIVATE + "/source/linux "
             "DADAO_LINUX_BUILD=" + PRIVATE + "/build/linux "
             "python3 tools/linux/suite/run_suite.py --suite kselftest"
             " --task-id m20-infra-042 --initrd-mode external"
             " --only mm-map-fixed-noreplace --skip-checks"),
     "artifacts": [TEST_ARTIFACTS + "/linux-suite/runs/*/results.json"]},
    {"name": "linux-ltp", "kind": "suite", "schema": "suite",
     "cmd": ("DADAO_LINUX_SOURCE=" + PRIVATE + "/source/linux "
             "DADAO_LINUX_BUILD=" + PRIVATE + "/build/linux "
             "python3 tools/linux/suite/run_suite.py --suite ltp"
             " --task-id m20-infra-042 --initrd-mode external"
             " --only ltp-fcntl01 --skip-checks"),
     "artifacts": [TEST_ARTIFACTS + "/linux-suite/runs/*/results.json"]},
)

PREBUILD = PREBUILD_COMPONENTS + PREBUILD_SUITES


def by_key(members: list[Member]) -> dict[tuple[str, str], Member]:
    return {m.key: m for m in members}

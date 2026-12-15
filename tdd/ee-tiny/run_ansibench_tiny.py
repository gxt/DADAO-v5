#!/usr/bin/env python3
"""run_ansibench_tiny.py — ansibench 四件在 Kaiwu-Tiny 上的 picolibc 实际应用验证。

背景
----
picolibc 此前只有自测/冒烟，没有真实应用跑通。embench 不再拆
freestanding/picolibc 两套，改用 ansibench 语料里「text+data+bss <
Tiny 装载窗口 image_window（0x3_2000 = 200 KiB）」的四个基准作为 picolibc 的
实际应用验证：

    coremark   dhrystone   linpack   whetstone

范围外的 ansibench 件（不是懒加载，是结构不适用）：``stream``（默认数组 bss
809 KB）、``hint``（fopen 文件）、``nbench``（popen/pipe）、``tripforce``
（OpenSSL）。

链接契约（与 picolibc 自测驱动同一条）
-------------------------------------
    安装版 ``lib/picolibc_noflash.ld``
  + ``tdd/ee-tiny/crt0_tiny_picolibc.S``（栈桩：Tiny ``-kernel`` 路径不设 rb1）
  + ``lib/crt0-semihost.o``（``--redefine-sym _start=_picolibc_start``）
  + 语料目标文件
  + ``libsemihost.a`` / ``libc.a`` / ``libm.a`` / compiler-rt builtins

``crt0_tiny_picolibc.S`` 必须排在 ld.lld 输入的第一个（它的 ``.text.start``
决定 e_entry = Tiny 固定应用入口）；``-Map`` 不需要。

判定（fail-closed，逐件）
-------------------------
* guest ``exit 0``；
* 关键输出行 **逐条** 命中（CoreMark ``Correct operation validated.``、
  其余件的结果行 / 浮点结果行以正则断言）；
* 由 picolibc 归档实际拉起的 **能力符号** 都在最终 ELF 里被定义
  （printf / malloc / free / clock / times / libm 数学函数 …）：归档成员只有
  被引用才会被拉入，所以「符号已定义」= 该能力真的被这条链接用到；
* ``text+data+bss <= image_window``（Tiny ``0x3_2000``，来自
  ``tdd/ee-tiny/runtime.yaml``；上限现场从 machine_profile 读取）；
* 计时数字 **只记录**，从不断言（见下）。
* **时基分类（ISS-545，`SYS_ELAPSED = A`）**：``SYS_ELAPSED`` 的 tick 由实现
  定义——QEMU 返回宿主时钟（``host-clock``），gem5/chipyard 返回仿真 tick
  （``sim-tick``）。coremark/dhrystone 语料自带的 ``>=10 s`` / ``2 s`` 时间门槛
  只影响它们自己的「valid」打印：本驱动把「valid」与「太短」分别标成
  ``time-valid`` / ``time-short`` 两个**分类**，两者都保留功能判据（coremark
  的算法 CRC、dhrystone 的 should-be 行），**不跨平台比较秒值**、也不把短跑一律
  判 PASS。功能判据之外的计时数字只记录。

clock 口径（已由闭合）
-----------------------------------------------------------------
picolibc 的 ``clock`` 经 ``times`` 返回 SYS_ELAPSED 的 tick；``times``
现在按 ``sys_semihost_tickfreq/CLOCKS_PER_SEC`` 缩放，所以
``clock/CLOCKS_PER_SEC`` 与 ``gettimeofday`` 一致。修前它曾大 1000×
（当时基线日志 raw≈94.7 s vs wall≈0.095 s，仅作历史对照，不作断言）。

* clock 一致性的**判定**由 picolibc 驱动
  ``tdd/ee-tiny/run_picolibc_clock_probe.py`` 承担（同一段忙等里比较
  ``clock/CLOCKS_PER_SEC`` 与 ``gettimeofday``，要求 ≤5%）。本驱动
  不做该比较（探针与 ansibench 四件无依赖）；
* 基准自身依赖 clock 的输出（CoreMark iterations/sec、Dhrystone 速率、
  Linpack 的 Time(s)/KFLOPS、Whetstone Duration）**只记录、不断言**；
* 本驱动不再用任何 clock shim：linpack 的 ``while (linpack < 10.)``
  按真实秒自停（修后语义正确）。

缓存（提醒）：本驱动 **不落地判定缓存**——每次运行都 ``rm -rf``
单件的对象目录、重新编译/链接/执行，判定只用本次进程内的输出；所以没有
``.done`` 之类的复用键，也不受 picolibc 库指纹变化影响。

退出码：0 = 四件全 PASS；1 = 有 FAIL；2 = 环境/参数错误。
``--inject`` 把一条期望改坏后重新判定（必须 FAIL），用于证明比较是活的。

参数按 Tiny 缩小（单件 < 2 min；耗时不设阈值，只记录）：coremark 迭代 300
（语料自校验要求 >=10 s；不足时按 ``time-short`` 分类，功能 CRC 仍是硬判据）、
dhrystone runs 100000、linpack N 100、whetstone n 20000（200000 实测 101 s）。
``--engine gem5`` 走 gem5 FS Tiny（``sim-tick``）；``--coremark-iterations N``
可缩短 coremark 用于跨引擎短跑。
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

# `tdd/ee-tiny/run_ansibench_tiny.py` ⇒ 仓库根在 2 层之上。
_REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_REPO_ROOT / "tools" / "infra"))
import paths  # noqa: E402
import writer_guard  # noqa: E402
sys.path.insert(0, str(_REPO_ROOT / "tdd" / "tools" / "lib"))
sys.path.insert(0, str(_REPO_ROOT / "tdd" / "shared"))
import machine_profile  # noqa: E402
import signature  # noqa: E402
import suite_build_cache # noqa: E402 (shared crt0 prelude)

REPO_ROOT = paths.repo_root()
TOOLCHAIN_BIN = paths.host_toolchain_bin()
SYSROOT = paths.picolibc_sysroot_dir()
ANSIBENCH_SRC = REPO_ROOT / ".work" / "source" / "ansibench"
CRT0_STUB = REPO_ROOT / "tdd" / "ee-tiny" / "crt0_tiny_picolibc.S"
PICOLIBC_LDS = SYSROOT / "lib" / "picolibc_noflash.ld"
TINY_BOOTROM = paths.test_artifacts_dir() / "bootrom" / "tiny" / "bootrom_tiny.bin"

CLANG = TOOLCHAIN_BIN / "clang"
LLD = TOOLCHAIN_BIN / "ld.lld"
LLVM_MC = TOOLCHAIN_BIN / "llvm-mc"
LLVM_OBJCOPY = TOOLCHAIN_BIN / "llvm-objcopy"
LLVM_NM = TOOLCHAIN_BIN / "llvm-nm"
LLVM_SIZE = TOOLCHAIN_BIN / "llvm-size"
QEMU = TOOLCHAIN_BIN / "qemu-system-dadao"

DEFAULT_TIMEOUT = 300
DEFAULT_WORK_DIR = paths.test_artifacts_dir() / "ansibench-tiny"
DEFAULT_GEM5 = REPO_ROOT / ".work" / "source" / "gem5" / "build" / "DADAO" / "gem5.opt"
DEFAULT_GEM5_CONFIG = REPO_ROOT / ".work" / "source" / "gem5" / "configs" / "dadao" / "fs.py"

BASE_CFLAGS = ("-target", "dadao-unknown-elf", "-O2", "-std=gnu99",
               "-fno-builtin")

# semihosting 时基语义的显式分类标签（ISS-545 / SYS_ELAPSED = A）：
# 同一条用例的判据不得跨平台比较秒值，只按「功能标记 + 同一运行内相对量」
# 判定；语料自带的时间有效性门槛按下面的标签分类，不当作移植失败。
TIMEBASE_CLASSES = {
    "host-clock": "SYS_ELAPSED = 宿主墙钟（qemu；秒值可与宿主比较但只在本平台内）",
    "sim-tick": "SYS_ELAPSED = 仿真时间（gem5/chipyard；秒值只与同次运行内的 ticks 自洽）",
}

# (有效标记, 短跑分类标记)：语料在「时长不足」时打印的是分类消息，不是功能错误。
TIME_CLASSES = {
    "coremark-10s": {
        # "CoreMark 1.0 : …" 只在 total_errors==0（含 >=10 s 时间门槛）时打印，
        # 故属于有效跑标记，不是功能判据。
        "valid": ("Correct operation validated.", "CoreMark 1.0 :"),
        "short": ("ERROR! Must execute for at least 10 secs for a valid result!",),
    },
    "dhrystone-2s": {
        "valid": ("Microseconds for one run through Dhrystone:",
                  "Dhrystones per Second:"),
        "short": ("Measured time too small to obtain meaningful results",),
    },
}


@dataclass(frozen=True)
class Case:
    """一件 ansibench 基准：构建输入 + 判据。

    ``expect`` 是必须逐条命中 stdout 的字面行；``patterns`` 是需要正则命中的
    结果行（浮点/数值，只要求格式，不锁定数值）；``symbols`` 是必须被链接进
    最终 ELF 的 picolibc 能力符号；``records`` 是只记录不断言的计时行；
    ``time_class`` 指向 ``TIME_CLASSES`` 的时基分类键（没有语料时间门槛则为 None）。
    """

    name: str
    sources: tuple[str, ...]
    includes: tuple[str, ...]
    defines: tuple[str, ...]
    argv: tuple[str, ...]
    expect: tuple[str, ...]
    patterns: tuple[tuple[str, str], ...]
    symbols: tuple[str, ...]
    caps: str
    records: tuple[str, ...] = ()
    time_class: str | None = None


CASES = (
    Case(
        name="coremark",
        sources=tuple("coremark/src/%s.c" % s for s in (
            "core_main", "core_matrix", "core_list_join", "core_state",
            "core_util", "core_portme")),
        includes=("coremark/include",),
        defines=('-DUINTPTR_TYPE',
                 '-DFLAGS_STR="-O2 picolibc Tiny"',
                 '-DMEM_LOCATION="Main memory (heap)"',
                 '-DPRINT_CRC'),
        argv=("coremark", "0x0", "0x0", "0x66", "300", "7", "1", "2000"),
        # 功能判据与时间无关：malloc 总区 2000 按 3 个算法均分为 666，落到
        # coremark 的 known_id 3；三个算法 CRC 是固定值
        # （coremark/src/core_main.c 的 *_known_crc[3]），迭代数/平台无关。
        expect=("2K performance run parameters for coremark.",
                "CoreMark Size    : 666"),
        patterns=(("float printf (Total time (secs), %f)",
                   r"Total time \(secs\): \d+\.\d{6}"),
                  ("coremark list CRC", r"\[0\]crclist\s+:\s+0xe714"),
                  ("coremark matrix CRC", r"\[0\]crcmatrix\s+:\s+0x1fd7"),
                  ("coremark state CRC", r"\[0\]crcstate\s+:\s+0x8e3a")),
        symbols=("printf", "malloc", "free", "clock", "times"),
        caps="printf(%f) malloc free clock",
        records=(r"Total time \(secs\): .*",
                 r"Iterations/Sec   : .*"),
        time_class="coremark-10s",
    ),
    Case(
        name="dhrystone",
        sources=("dhrystone/src/dhry_1.c", "dhrystone/src/dhry_2.c"),
        includes=("dhrystone/include",),
        defines=("-DMSC_CLOCK",),
        argv=("dhrystone", "100000"),
        # 功能判据只认算法输出（字符串与 Int_* 的 should-be 行）；计时行是
        # 语料时间门槛的输出，按 TIME_CLASSES 分类，不进硬判据。
        expect=("Dhrystone Benchmark, Version 2.1 (Language: C)",
                "Execution ends",
                "should be:   DHRYSTONE PROGRAM, 2'ND STRING"),
        patterns=(),
        symbols=("printf", "malloc", "free", "clock", "times"),
        caps="printf(%f) malloc free clock",
        records=(r"Microseconds for one run through Dhrystone:.*",
                 r"Dhrystones per Second:.*"),
        time_class="dhrystone-2s",
    ),
    Case(
        name="linpack",
        sources=("linpack/src/linpack.c",),
        includes=(),
        defines=(),
        argv=("linpack", "100"),
        expect=("LINPACK benchmark, Double precision.",
                "Array size 100 X 100.",
                "Average rolled and unrolled performance:"),
        patterns=(("linpack result row (Reps/Time/KFLOPS)",
                   r"(?m)^\s*\d+\s+\d+\.\d\d\s+\d+\.\d\d%.*\d+\.\d{3}$"),),
        symbols=("printf", "malloc", "free", "fabs", "clock"),
        caps="printf(%f) malloc free fabs clock",
        records=(r"(?m)^\s*\d+\s+\d+\.\d\d\s+.*$",),
    ),
    Case(
        name="whetstone",
        sources=("whetstone/src/whetstone.c",),
        includes=(),
        defines=(),
        argv=("whetstone", "20000"),
        expect=("Loops: 20000, Iterations: 1, Duration:",
                "C Converted Double Precision Whetstones:"),
        patterns=(("float printf (Whetstone KIPS/MWIPS, %.1f)",
                   r"C Converted Double Precision Whetstones: \d+\.\d [MK]WIPS"),),
        symbols=("printf", "sin", "cos", "atan", "log", "exp", "sqrt",
                 "time"),
        caps="printf(%f) libm(sin/cos/atan/log/exp/sqrt) time()",
        records=(r"Loops: .*", r"C Converted Double Precision Whetstones: .*"),
    ),
)


# ansibench 全量覆盖声明的结构不适用件（用户 2026-12-05 口径 8：不静默跳过）。
# 每条都给出语料自身证据；tiny 只有四件可跑，其余在此列明。
STRUCTURAL_EXCLUSIONS = (
    ("stream",
     "默认 STREAM_ARRAY_SIZE=10,000,000 ⇒ a/b/c 三数组 bss ≈ 240 MiB，"
     "远大于 Tiny image_window（0x3_2000 = 200 KiB）",
     "stream/src/stream.c:96,180-182；image_window 见 tdd/ee-tiny/runtime.yaml"),
    ("hint",
     '语料 fopen("data/hint.dat","w") 写文件；Tiny -kernel semihosting 无文件系统',
     "hint/src/hint.c:103"),
    ("nbench",
     "popen/pipe 采集 CPU 信息 + fopen /proc/cpuinfo；Tiny 无 pipe/文件系统",
     "nbench/src/hardware.c:45,79；nbench/src/nbench0.c:361,463"),
    ("tripforce",
     "makefile 链 -lcrypto（OpenSSL）；DADAO sysroot 无 libcrypto",
     "tripforce/makefile 的 XFLAGS `-lcrypto`；${SYSROOT}/lib 无 libcrypto*"),
)


@dataclass
class Result:
    name: str
    status: str = "ERROR"          # PASS / FAIL / TIMEOUT / ERROR
    rc: int | None = None
    wall: float = 0.0
    size: int | None = None
    reasons: list[str] = field(default_factory=list)
    evidence: list[str] = field(default_factory=list)
    records: list[str] = field(default_factory=list)
    caps: str = ""
    symbols: set[str] = field(default_factory=set)
    sim_log: str = ""

    @property
    def ok(self) -> bool:
        return self.status == "PASS"


def run(cmd, timeout=None, env=None):
    """Run ``cmd``; return ``(rc, combined output, timed_out)``.

    The child's own exit code is captured directly (no shell pipe can swallow
    it).  ``rc`` is ``None`` on timeout.
    """
    try:
        res = subprocess.run(cmd, stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, text=True,
                             timeout=timeout, env=env)
    except subprocess.TimeoutExpired as exc:
        out = exc.output or ""
        if isinstance(out, bytes):
            out = out.decode("utf-8", "replace")
        return None, out, True
    return res.returncode, res.stdout, False


def _require(path: Path, what: str) -> None:
    if not path.exists():
        sys.stderr.write("ansibench-tiny: ERROR: %s 不存在：%s\n"
                         "                先跑 'make install-host' / "
                         "'make build-picolibc' / 'make build-bootrom'\n"
                         % (what, path))
        raise SystemExit(2)


def builtins_archive() -> Path:
    """compiler-rt builtins 归档（由驱动自己报路径，不猜 resource-dir）。"""
    res = run([str(CLANG), "-target", "dadao-unknown-elf", "-rtlib=compiler-rt",
               "-print-libgcc-file-name"])
    lines = (res[1] or "").strip().splitlines()
    path = Path(lines[0]) if res[0] == 0 and lines else None
    if path is None or not path.is_file():
        sys.stderr.write("ansibench-tiny: ERROR: compiler-rt builtins 归档找不到"
                         "（驱动报 %r）；先跑 'make install-host'\n" % (path,))
        raise SystemExit(2)
    return path


def _build_prelude_into(out_dir: Path) -> None:
    """栈桩 + 改名的 picolibc crt0（写进缓存构建的临时目录）。"""
    out_dir = Path(out_dir)
    stub = out_dir / "crt0_tiny_picolibc.o"
    rc, out, _ = run([str(LLVM_MC), "--triple=dadao-unknown-elf",
                      "-filetype=obj", "-I", str(REPO_ROOT),
                      str(CRT0_STUB), "-o", str(stub)])
    if rc != 0:
        sys.stderr.write("ansibench-tiny: ERROR: 汇编 %s 失败 rc=%s\n%s\n"
                         % (CRT0_STUB.name, rc, out))
        raise SystemExit(2)
    crt = out_dir / "crt0-semihost-renamed.o"
    rc, out, _ = run([str(LLVM_OBJCOPY), "--redefine-sym",
                      "_start=_picolibc_start",
                      str(SYSROOT / "lib" / "crt0-semihost.o"), str(crt)])
    if rc != 0:
        sys.stderr.write("ansibench-tiny: ERROR: 改名 crt0-semihost.o 失败 "
                         "rc=%s\n%s\n" % (rc, out))
        raise SystemExit(2)


def build_prelude(out_dir: Path) -> list[Path]:
    """crt0 prelude from the node-wide build cache.

    It depends only on the stub + the installed crt0 + llvm-mc/objcopy, not on
    the case, so per-item assembly was duplicate work.
    """
    key, _manifest = suite_build_cache.fingerprint(
        sources=[CRT0_STUB, SYSROOT / "lib" / "crt0-semihost.o"]
                + [REPO_ROOT / "tdd" / "shared" / "asm" / name
                   for name in ("machine-tiny.inc", "power_rearm.inc")],
        compilers=[LLVM_MC, LLVM_OBJCOPY],
        options=["--triple=dadao-unknown-elf",
                 "-I " + str(REPO_ROOT),
                 "redefine-sym _start=_picolibc_start"],
        extra={"suite": "ansibench", "kind": "tiny-prelude"})
    entry = suite_build_cache.get_or_build(
        "ansibench", key, _build_prelude_into,
        log=lambda msg: sys.stderr.write(msg + "\n"))
    return [entry.path / "crt0_tiny_picolibc.o",
            entry.path / "crt0-semihost-renamed.o"]


def compile_case(case: Case, obj_dir: Path):
    """编译一件；返回 ``(objs, error_text)``。"""
    d = obj_dir / case.name
    shutil.rmtree(d, ignore_errors=True)
    d.mkdir(parents=True, exist_ok=True)
    incs = [x for rel in case.includes for x in ("-I", str(ANSIBENCH_SRC / rel))]
    objs = []
    for rel in case.sources:
        src = ANSIBENCH_SRC / rel
        obj = d / (src.stem + ".o")
        rc, out, timed = run([str(CLANG), *BASE_CFLAGS, *case.defines, *incs,
                              "-c", str(src), "-o", str(obj)])
        if timed or rc != 0:
            return None, "compile %s rc=%s\n%s" % (src.name, rc, out[-2000:])
        objs.append(obj)
    return objs, ""


def link_case(case: Case, objs: list[Path], prelude: list[Path],
              obj_dir: Path):
    """链接一件；返回 ``(elf, error_text)``。"""
    elf = obj_dir / case.name / (case.name + ".elf")
    # libsemihost.a 在 libc.a 前：libc.a 的 sysconf 是弱兜底（返回 -1），
    # libsemihost.a 的强 sysconf 后置时不会被拉入（ISS-m20-800）。
    cmd = [str(LLD), "-L", str(SYSROOT / "lib"),
           "-T", str(PICOLIBC_LDS), *map(str, prelude), *map(str, objs),
           str(SYSROOT / "lib" / "libsemihost.a"),
           str(SYSROOT / "lib" / "libc.a"),
           str(SYSROOT / "lib" / "libm.a"),
           str(builtins_archive()), "-o", str(elf)]
    rc, out, timed = run(cmd)
    if timed or rc != 0:
        return None, "link rc=%s\n%s" % (rc, out[-2000:])
    return elf, ""


def elf_size(elf: Path) -> int | None:
    """``text + data + bss``（Berkeley ``llvm-size`` 行的前三列）。"""
    rc, out, _ = run([str(LLVM_SIZE), str(elf)])
    if rc != 0:
        return None
    for line in out.splitlines():
        parts = line.split()
        if len(parts) >= 4 and all(p.isdigit() for p in parts[:3]):
            return sum(int(p) for p in parts[:3])
    return None


def elf_symbols(elf: Path) -> set[str]:
    """最终 ELF 定义的全局符号（= 归档里被真正拉起的成员）。"""
    rc, out, _ = run([str(LLVM_NM), "--defined-only", "--extern-only", str(elf)])
    if rc != 0:
        return set()
    return {line.split()[-1] for line in out.splitlines() if line.split()}


def image_window() -> int:
    """Tiny 装载窗口（``tdd/ee-tiny/runtime.yaml`` 的 ``image_window``）。"""
    prof = machine_profile.load("tiny")
    return int(prof.get("image_window"))


def time_class_status(name: str | None, out: str):
    """语料自带时间门槛 → ``(label, reasons, evidence)``。

    ``label``：``time-valid``（时长达到语料门槛）或 ``time-short``
    （短跑分类；``SYS_ELAPSED`` 的 tick 由实现定义，短跑不是移植失败）。
    两者必须恰好出现一个，否则判红——不把「差异」一律当 PASS。
    """
    if not name:
        return None, [], []
    spec = TIME_CLASSES[name]
    has_valid = all(marker in out for marker in spec["valid"])
    has_short = any(marker in out for marker in spec["short"])
    if has_valid == has_short:
        return None, ["时基分类不唯一（%s）：valid=%s short=%s"
                      % (name, has_valid, has_short)], []
    label = "time-valid" if has_valid else "time-short"
    return label, [], ["timeclass: %s (%s)" % (label, name)]


def relative_reasons(name: str | None, out: str) -> list[str]:
    """同一运行内的相对量自洽（禁止跨平台秒值比较）。

    目前 coremark 同时打印 ``Iterations`` / ``Total time (secs)`` /
    ``Iterations/Sec``；三者都来自同一次运行 ⇒ 只校验 ``Iterations/Sec`` 与
    ``Iterations / secs`` 的相对一致，不比较任何跨平台秒数。
    """
    if name != "coremark":
        return []
    m_iter = re.search(r"Iterations\s*:\s*(\d+)", out)
    m_secs = re.search(r"Total time \(secs\):\s*([0-9.]+)", out)
    m_ips = re.search(r"Iterations/Sec\s*:\s*([0-9.]+)", out)
    if not (m_iter and m_secs and m_ips):
        return ["缺相对量字段（Iterations / Total time (secs) / Iterations/Sec）"]
    iterations = float(m_iter.group(1))
    secs = float(m_secs.group(1))
    reported = float(m_ips.group(1))
    if secs <= 0.0 or reported <= 0.0:
        return ["相对量为非正值：Iterations/Sec=%r Total time (secs)=%r"
                % (reported, secs)]
    calc = iterations / secs
    if abs(calc - reported) / reported > 0.01:
        return ["同一运行内 Iterations/Sec=%r 与 Iterations/secs=%r 不一致（>1%%）"
                % (reported, calc)]
    return []


def judge(case: Case, rc, out: str, symbols: set[str], size: int | None,
          window: int, expect_override=None,
          sim_log: str = "") -> tuple[str, list[str], list[str]]:
    """单件判定（唯一真源，``--inject`` 走同一函数）。

    ``sim_log`` 是模拟器日志（路径或文本）：gem5 的 ``DADAO SE: signal``
    终止行写在该日志而非 guest console，退出分类以它为信号证据源；QEMU
    无该日志时沿用 console 流。
    Returns ``(status, reasons, evidence)``.
    """
    expect = case.expect if expect_override is None else expect_override
    reasons: list[str] = []
    evidence: list[str] = []

    if rc is None:
        return "TIMEOUT", ["主机超时：guest 没给出退出码"], evidence
    if rc != 0:
        source = sim_log or out
        why = signature.classify_exit(rc, source) if rc > 0 else "signal %d" % -rc
        reasons.append("guest exit %s (%s)" % (rc, why))
    for line in expect:
        if line in out:
            evidence.append(line)
        else:
            reasons.append("缺关键输出行：%r" % line)
    for label, pat in case.patterns:
        m = re.search(pat, out)
        if m:
            evidence.append(m.group(0).strip())
        else:
            reasons.append("结果行未命中（%s）：/%s/" % (label, pat))
    _label, tc_reasons, tc_evidence = time_class_status(case.time_class, out)
    reasons.extend(tc_reasons)
    evidence.extend(tc_evidence)
    reasons.extend(relative_reasons(case.name, out))
    missing = [s for s in case.symbols if s not in symbols]
    if missing:
        reasons.append("能力符号未链接进 ELF：%s" % ", ".join(missing))
    else:
        evidence.append("symbols: " + ", ".join(case.symbols))
    if size is None:
        reasons.append("llvm-size 读不到 text+data+bss")
    elif size > window:
        reasons.append("text+data+bss=%d 超出 Tiny 装载窗口 %d" % (size, window))
    return ("FAIL" if reasons else "PASS"), reasons, evidence


def record_lines(case: Case, out: str) -> list[str]:
    """只记录不断言的计时行（耗时数字不设阈值）。"""
    got = []
    for pat in case.records:
        found = re.findall(pat, out)
        if found:
            got.append(found[-1].strip())
    return got


def run_qemu(elf: Path, argv: tuple[str, ...], timeout: int):
    cfg = "enable=on,target=native" + "".join(",arg=" + a for a in argv)
    return run([str(QEMU), "-machine",
                "kaiwu-tiny,bootrom-image=" + str(TINY_BOOTROM),
                "-kernel", str(elf), "-semihosting-config", cfg,
                "-display", "none", "-nographic", "-monitor", "none"],
               timeout=timeout)


def run_gem5(elf: Path, argv: tuple[str, ...], timeout: int, gem5: Path,
             gem5_config: Path, out_dir: Path):
    """gem5 FS Tiny + semihosting；返回 ``(rc, console, timed_out, log_path)``。"""
    sys.path.insert(0, str(REPO_ROOT / "tdd" / "shared"))
    import signature  # noqa: E402

    d = out_dir / "gem5"
    d.mkdir(parents=True, exist_ok=True)
    log_path = d / "gem5.log"
    rc, blob, _ = signature.capture(
        "gem5", image=elf, config=gem5_config, bootrom=TINY_BOOTROM,
        out=d / "console.out", log=log_path, outdir=d / "m5out",
        timeout=timeout, gem5=gem5, semihost_args=tuple(argv))
    if rc == -2:
        return None, "", True, str(log_path)
    return (rc, (blob.decode("utf-8", "replace") if blob else ""), False,
            str(log_path))


def run_case(case: Case, prelude: list[Path], obj_dir: Path,
             timeout: int, *, engine: str = "qemu", argv: tuple[str, ...] | None = None,
             gem5: Path | None = None,
             gem5_config: Path | None = None) -> tuple[Result, str]:
    """构建 + 跑一件；返回 ``(Result, raw_output)``。"""
    res = Result(name=case.name, caps=case.caps)
    objs, err = compile_case(case, obj_dir)
    if objs is None:
        res.status = "FAIL"
        res.reasons.append(err)
        return res, ""
    elf, err = link_case(case, objs, prelude, obj_dir)
    if elf is None:
        res.status = "FAIL"
        res.reasons.append(err)
        return res, ""
    res.size = elf_size(elf)
    res.symbols = elf_symbols(elf)
    run_argv = tuple(argv) if argv is not None else case.argv
    t0 = time.monotonic()
    if engine == "gem5":
        rc, out, _, sim_log = run_gem5(elf, run_argv, timeout,
                                       gem5 or DEFAULT_GEM5,
                                       gem5_config or DEFAULT_GEM5_CONFIG,
                                       obj_dir / case.name)
    else:
        rc, out, _ = run_qemu(elf, run_argv, timeout)
        sim_log = ""
    res.wall = time.monotonic() - t0
    res.rc = rc
    res.sim_log = sim_log
    res.status, res.reasons, res.evidence = judge(
        case, rc, out, res.symbols, res.size, image_window(), sim_log=sim_log)
    res.records = record_lines(case, out)
    if res.status == "TIMEOUT":
        res.reasons = ["主机超时 %ds：guest 没给出退出码" % timeout]
    return res, out


def report(res: Result, window: int, stream=sys.stdout) -> None:
    head = ("  %-9s %-7s exit=%-4s wall=%6.1fs size=%s/%d"
            % (res.name, res.status,
               "-" if res.rc is None else res.rc, res.wall,
               "-" if res.size is None else res.size, window))
    stream.write(head + "\n")
    if res.caps:
        stream.write("            caps: %s\n" % res.caps)
    for line in res.evidence:
        stream.write("            [out] %s\n" % line)
    for line in res.records:
        stream.write("            [record] %s\n" % line)
    for reason in res.reasons:
        for i, line in enumerate(reason.splitlines()):
            stream.write("            [%s] %s\n"
                         % ("why" if i == 0 else "   ", line))
    stream.flush()


def main() -> int:
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--profile",
                    default=os.environ.get("DADAO_TEST_PROFILE") or "tiny",
                    choices=sorted(machine_profile.all_profiles()),
                    help="机器 profile（本驱动只支持 tiny）")
    ap.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT,
                    help="单件主机超时（qemu；秒，默认 %d）" % DEFAULT_TIMEOUT)
    ap.add_argument("--engine", choices=("qemu", "gem5"),
                    default=os.environ.get("DADAO_TEST_ENGINE") or "qemu",
                    help="执行引擎：qemu（Tiny 系统，host-clock）或 gem5（FS Tiny，sim-tick）")
    ap.add_argument("--timeout-gem5", type=int, default=300,
                    help="gem5 单件主机超时（秒，默认 300）")
    ap.add_argument("--gem5", default=str(DEFAULT_GEM5))
    ap.add_argument("--gem5-config", default=str(DEFAULT_GEM5_CONFIG))
    ap.add_argument("--coremark-iterations", type=int, default=None,
                    help="coremark 迭代数覆盖（跨引擎短跑用；默认沿用 CASES）")
    ap.add_argument("--only", default=None,
                    help="逗号分隔的子集（coremark,dhrystone,linpack,whetstone）")
    ap.add_argument("--list-cases", dest="list_cases", action="store_true",
                    help="打印可执行 case id（一行一个）后退出：只做发现，"
                         "不构建、不执行（longrace 调度用）")
    ap.add_argument("--work-dir", default=str(DEFAULT_WORK_DIR))
    ap.add_argument("--json-out", default=None,
                    help="逐件 JSON（夜跑报告消费；含结构不适用清单）")
    ap.add_argument("--inject", action="store_true",
                    help="反例自检：改坏一条期望后重新判定，必须 FAIL")
    writer_guard.add_arguments(ap)
    args = ap.parse_args()

    if args.list_cases:
        # 只做发现（不查工具、不建目录）：longrace 的 case catalog。
        selected = [c for c in CASES]
        if args.only:
            wanted = {x.strip() for x in args.only.split(",") if x.strip()}
            unknown = wanted - {c.name for c in CASES}
            if unknown:
                sys.stderr.write("ansibench-tiny: ERROR: --only 未知项：%s\n"
                                 % ", ".join(sorted(unknown)))
                return 2
            selected = [c for c in CASES if c.name in wanted]
        for case in selected:
            print(case.name)
        return 0

    prof = machine_profile.load(args.profile)
    if prof.name != "tiny":
        sys.stderr.write("ansibench-tiny: ERROR: ansibench 四件只跑 Tiny"
                         "（profile=%r）\n" % prof.name)
        return 2
    if not machine_profile.suite_enabled(prof, "unit/picolibc"):
        sys.stderr.write("ansibench-tiny: ERROR: profile %r 不跑 picolibc"
                         "（sdd/data/tests-matrix.yaml）\n" % prof.name)
        return 2

    required = [(CLANG, "clang"), (LLD, "ld.lld"),
                (LLVM_MC, "llvm-mc"), (LLVM_OBJCOPY, "llvm-objcopy"),
                (LLVM_NM, "llvm-nm"), (LLVM_SIZE, "llvm-size"),
                (QEMU, "qemu-system-dadao"), (TINY_BOOTROM, "Tiny BootROM"),
                (SYSROOT / "lib" / "libsemihost.a", "picolibc libsemihost.a"),
                (SYSROOT / "lib" / "libc.a", "picolibc libc.a"),
                (PICOLIBC_LDS, "picolibc_noflash.ld")]
    if args.engine == "gem5":
        required += [(Path(args.gem5), "gem5.opt"),
                     (Path(args.gem5_config), "gem5 fs.py")]
    for path, what in required:
        _require(path, what)
    if not ANSIBENCH_SRC.is_dir():
        sys.stderr.write("ansibench-tiny: ERROR: ansibench 语料不存在：%s\n"
                         "                先跑 'make fetch'（组件 ansibench）\n"
                         % ANSIBENCH_SRC)
        return 2

    selected = [c for c in CASES]
    if args.only:
        wanted = {x.strip() for x in args.only.split(",") if x.strip()}
        unknown = wanted - {c.name for c in CASES}
        if unknown:
            sys.stderr.write("ansibench-tiny: ERROR: --only 未知项：%s\n"
                             % ", ".join(sorted(unknown)))
            return 2
        selected = [c for c in CASES if c.name in wanted]

    guard_inputs = [str(CLANG), str(LLD), str(LLVM_MC), str(LLVM_OBJCOPY),
                    str(LLVM_NM), str(QEMU), str(TINY_BOOTROM),
                    str(SYSROOT / "lib" / "libsemihost.a"),
                    str(SYSROOT / "lib" / "libc.a"),
                    str(SYSROOT / "lib" / "libm.a")]
    if args.engine == "gem5":
        guard_inputs += [args.gem5, args.gem5_config]
    guard = writer_guard.start_guard(args, guard_inputs, label="ansibench_tiny")

    work = Path(args.work_dir)
    work.mkdir(parents=True, exist_ok=True)
    window = image_window()

    prelude = build_prelude(work)

    timebase = "host-clock" if args.engine == "qemu" else "sim-tick"
    run_timeout = args.timeout if args.engine == "qemu" else args.timeout_gem5
    sys.stdout.write(
        "ansibench-tiny: Tiny 装载窗口 %d B；crt0=%s；lds=%s；"
        "engine=%s timebase=%s\n"
        % (window, CRT0_STUB.name, PICOLIBC_LDS.name, args.engine, timebase))
    sys.stdout.write(
        "  clock() 一致性由 picolibc 驱动 run_picolibc_clock_probe.py 判定；"
        "基准计时只记录；时间门槛按 timeclass 分类\n")
    sys.stdout.flush()

    def case_argv(case: Case) -> tuple[str, ...]:
        # 跨引擎短跑：只覆盖 coremark 的迭代数（argv[4]），其余参数不动。
        if case.name == "coremark" and args.coremark_iterations is not None:
            return case.argv[:4] + (str(args.coremark_iterations),) + case.argv[5:]
        return case.argv

    results: list[Result] = []
    raw: dict[str, tuple] = {}
    for case in selected:
        res, out = run_case(case, prelude, work, run_timeout,
                            engine=args.engine, argv=case_argv(case),
                            gem5=Path(args.gem5),
                            gem5_config=Path(args.gem5_config))
        report(res, window)
        results.append(res)
        raw[case.name] = (res.rc, out, res.symbols, res.size, res.sim_log)

    passed = [r for r in results if r.ok]
    sys.stdout.write("\nansibench-tiny: %d/%d PASS (逐项现场统计)\n"
                     % (len(passed), len(results)))
    for name, reason, evidence in STRUCTURAL_EXCLUSIONS:
        sys.stdout.write("  STRUCTURAL %s: %s（证据：%s）\n"
                         % (name, reason, evidence))
    if args.json_out:
        out = Path(args.json_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps({
            "schema": "ansibench-tiny/1", "profile": prof.name,
            "engine": args.engine, "total": len(results),
            "structural_excluded": [
                {"name": n, "reason": r, "evidence": e}
                for n, r, e in STRUCTURAL_EXCLUSIONS],
            "cases": [{"name": r.name, "klass": r.status, "exit": r.rc,
                       "run_seconds": round(r.wall, 3),
                       "caps": r.caps, "reason": "; ".join(r.reasons)}
                      for r in results]}, ensure_ascii=False, indent=2) + "\n")

    # ---- 内建反例自检（可达 FAIL 的活比较） -----------------------------
    if args.inject:
        target = next((r for r in results if r.ok), None)
        if target is None:
            sys.stderr.write("INJECT: FAIL —— 没有 PASS 的用例可注入\n")
            return 2
        case = next(c for c in CASES if c.name == target.name)
        rc, out, syms, size, sim_log = raw[case.name]
        wrong = (case.expect[0] + " (injected-wrong)",) + case.expect[1:]
        status, reasons, _ = judge(case, rc, out, syms, size, window,
                                   expect_override=wrong, sim_log=sim_log)
        sys.stdout.write("INJECT: %s 首条期望 -> %r\n"
                         % (case.name, wrong[0]))
        if status == "FAIL":
            sys.stdout.write("INJECT: PASS —— 改坏期望后判定为 FAIL（%s）\n"
                             % reasons[0])
        else:
            sys.stderr.write("INJECT: FAIL —— 改坏期望后仍然 PASS，比较不是活的\n")
            return 1
        return 0 if writer_guard.finish_guard(guard) else 1

    guard_ok = writer_guard.finish_guard(guard)
    if not passed:
        sys.stdout.write("ansibench-tiny: FAIL\n")
        return 1
    if len(passed) != len(results):
        failed = ", ".join(r.name for r in results if not r.ok)
        sys.stdout.write("ansibench-tiny: FAIL（%s）\n" % failed)
        return 1
    if not guard_ok:
        return 1
    sys.stdout.write("ansibench-tiny: PASS\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

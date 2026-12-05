#!/usr/bin/env python3
"""`tests/arch/common/runlimit.py` — arch 载体的失败形态上限。

**问题形态**：arch 载体（QEMU/gem5）在「未装载当前模式监视器」等异常路径上
拿不到 semihosting `SYS_EXIT`，模拟器会一直跑到超时；同时 `-d cpu` 把每条
指令都写进 dump。实测本机 QEMU 约 **200 MB/s**，60 s 就是 ~12 GB（
记录 11.7 GB / tmpfs 16 G 被打满）。

**本模块只提供一处机制**（所有 arch carrier 共用，避免各驱动各写一份）：

  * **短时限**：默认 `DEFAULT_TIMEOUT` = 10 s，`DADAO_ARCH_TIMEOUT` 可放宽
    （调试长用例时用；非法值**显式失败**，不静默回退）；
  * **dump 上限**：`-d cpu` 的输出文件在**运行中**按 `DADAO_ARCH_DUMP_MAX`
    （默认 128 MiB）实时监视，超限立刻终止进程 ⇒ 判据在写满磁盘**之前**
    结束，不是等进程自己停；子进程另设 `RLIMIT_FSIZE`（= `ulimit -f`，略高于
    轮询上限）作内核硬上限：**证据脚本被外部强杀、模拟器成孤儿时仍被截住**
    （`m16-testcases-021` 并入）；
  * **进程组**：执行/组杀/遗留子进程校验统一委托 `tools/testcases/run_group.py`
    （`setsid` + SIGTERM → kill-after → SIGKILL + `/proc` 回扫，`ISS-465` /
    `ISS-m20-050`）；`-d`/`-D` 调试 dump 缺窗口（`-dfilter` /
    `--debug-start`+`--debug-end`）⇒ `RunLimitError`，不静默放行；
  * **失败即截断**：超时/超限/非零退出后把 dump 截断到头部 `HEAD_BYTES`
    （保留最小失败现场），通过时保留完整 dump 作证据；
  * **RSS 上限**（`m20-infra-039`）：`qemu-system-dadao` 的 `VmRSS` 按轮询
    监视，超过 `DADAO_QEMU_RSS_LIMIT_MB`（默认 16384 MiB；`0`/负值禁用）即
    先落 `smaps_rollup`/`status` 现场、再组杀，`rc = -4`（`res.rss_capped`）；
    dump 旁自动生成 `<dump>.rss-limit.smaps.txt`（`smaps_out` 可覆盖）。
    机制本身在 `tools/testcases/rss_guard.py`，本模块只负责透传。

`rc` 约定（沿用各驱动既有约定，新增 `-3`/`-4`）：`-2` = 超时、`-3` = dump
超限（进程已被终止）、`-4` = qemu RSS 超限（进程已被终止，现场在 smaps
文件）；其余 = 进程自身退出码。

用法：

    res = runlimit.run(cmd, timeout=runlimit.timeout(TIMEOUT), dump=cpu_log,
                       cwd=str(work))
    if res.timed_out:
        problems.append("模拟器超时（%ds）" % res.timeout)
    elif res.dump_capped:
        problems.append("`-d cpu` dump %d B 超过上限 %d B（已终止并截断）"
                        % (res.dump_bytes, runlimit.max_dump_bytes()))
    elif res.rss_capped:
        problems.append("qemu RSS 超过上限 %s MB（已终止）" % res.rss_limit_mb)
    elif res.rc != 0:
        problems.append("模拟器退出码 %d" % res.rc)
    ...
    runlimit.finish_dump(cpu_log, res) # 读完 MODE 观测之后调用
"""
from __future__ import annotations

import os
import resource
import sys
from dataclasses import dataclass, field
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[3]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from tools.testcases import run_group             # noqa: E402

DEFAULT_TIMEOUT = 10            # s：失败路径不再等 60 s
TIMEOUT_ENV = "DADAO_ARCH_TIMEOUT"
DEFAULT_MAX_DUMP = 128 << 20    # B：`-d cpu` dump 上限
DUMP_ENV = "DADAO_ARCH_DUMP_MAX"
HEAD_BYTES = 1 << 20            # B：失败后保留的 dump 头部

RC_TIMEOUT = -2
RC_DUMP_CAPPED = -3


class RunLimitError(ValueError):
    """时限/上限的环境变量非法（显式失败，不静默用缺省顶替）。"""


def _env_int(name, default, minimum):
    raw = os.environ.get(name)
    if raw is None or not raw.strip():
        return default
    try:
        value = int(raw, 0)
    except ValueError:
        raise RunLimitError("%s=%r 不是整数" % (name, raw))
    if value < minimum:
        raise RunLimitError("%s=%r 必须 ≥ %d" % (name, raw, minimum))
    return value


def timeout(default=DEFAULT_TIMEOUT):
    """本次运行的模拟器时限（秒）；`DADAO_ARCH_TIMEOUT` 放宽。"""
    return _env_int(TIMEOUT_ENV, default, 1)


def max_dump_bytes():
    """`-d cpu` dump 的字节上限；`DADAO_ARCH_DUMP_MAX` 调整。"""
    return _env_int(DUMP_ENV, DEFAULT_MAX_DUMP, 1)


def dfilter(lo, hi):
    """`-dfilter` 参数（观测过滤，不影响 guest 语义）；窗口为空 ⇒ 显式失败。"""
    if hi <= lo:
        raise RunLimitError("-dfilter 窗口为空: [%#x, %#x)" % (lo, hi))
    return ["-dfilter", "0x%x+0x%x" % (lo, hi - lo)]


@dataclass
class RunResult:
    rc: int
    output: bytes
    timed_out: bool
    dump_capped: bool
    dump_bytes: int
    timeout: int
    survivors: list = field(default_factory=list)
    rss_capped: bool = False
    rss_limit_mb: int | None = None


def _set_fsize_limit(limit):
    """子进程侧 `RLIMIT_FSIZE`（`ulimit -f`）：孤儿进程的内核硬上限。"""
    def _apply():
        try:
            resource.setrlimit(resource.RLIMIT_FSIZE, (limit, limit))
        except (ValueError, OSError):
            pass
    return _apply


def run(cmd, *, timeout, dump=None, env=None, cwd=None,
        rss_limit_mb=None, smaps_out=None):
    """跑一条模拟器命令，带时限、dump 上限与 qemu RSS 上限；返回 `RunResult`。

    `smaps_out` 缺省时落在 dump 旁（`<dump>.rss-limit.smaps.txt`），保证
    RSS 现场与失败 dump 在同一证据目录；`rss_limit_mb` 缺省读环境变量。
    """
    timeout = int(timeout)
    if timeout <= 0:
        raise RunLimitError("timeout 必须 > 0（收到 %r）" % timeout)
    dump_path = Path(dump) if dump is not None else None
    if dump_path is not None:
        dump_path.parent.mkdir(parents=True, exist_ok=True)
    if smaps_out is None and dump_path is not None:
        smaps_out = dump_path.with_name(dump_path.name + ".rss-limit.smaps.txt")
    limit = max_dump_bytes()
    # 内核上限略高于轮询上限：让轮询先命中，保留 FAIL 形态可判。
    preexec = _set_fsize_limit(limit + HEAD_BYTES) if dump_path is not None else None
    try:
        res = run_group.run(cmd, timeout=timeout, dump=dump_path, max_dump=limit,
                            env=env, cwd=cwd, require_debug_window=True,
                            preexec_fn=preexec, rss_limit_mb=rss_limit_mb,
                            smaps_out=smaps_out)
    except run_group.RunGroupError as exc:
        # 无窗口的 `-d`/`-D` dump 是 usage 错误（也可由 max()/timeout() 抛出）。
        raise RunLimitError(str(exc)) from exc
    if res.survivors:
        print("runlimit: LEAK leftover pid(s) %s after %s"
              % (res.survivors, cmd[0]), file=sys.stderr)
    if res.rss_capped:
        print("runlimit: RSS_LIMIT qemu %s exceeded %s MB (killed; smaps=%s)"
              % (cmd[0], res.rss_limit_mb, smaps_out), file=sys.stderr)
    return RunResult(rc=res.rc, output=res.output, timed_out=res.timed_out,
                     dump_capped=res.dump_capped, dump_bytes=res.dump_bytes,
                     timeout=int(res.timeout), survivors=res.survivors,
                     rss_capped=res.rss_capped, rss_limit_mb=res.rss_limit_mb)


def finish_dump(path, res, head=HEAD_BYTES):
    """失败/超限时把 dump 截断到头部；通过的运行保留完整 dump（证据）。"""
    if path is None:
        return
    p = Path(path)
    if not p.is_file():
        return
    if not (res.timed_out or res.dump_capped or res.rc != 0):
        return
    if p.stat().st_size > head:
        with p.open("r+b") as stream:
            stream.truncate(head)

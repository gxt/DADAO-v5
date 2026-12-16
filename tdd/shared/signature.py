#!/usr/bin/env python3
"""signature.py — 签名流（signature）机制 host 侧：解析 / 比对 / 三平台取流。

判据来源（真源，不写魔数）：
 * 槽宽 8 字节、大端、64 位：`contract-see` / （与
    `tdd/shared/asm/signature.inc` 的 `SIG_SLOT` 同一口径）；
  * 未写哨兵 `0xdeadbeef`：`tdd/shared/asm/signature.inc` 的 `SIG_UNWRITTEN`
    （漏跑可见：报「槽 N 未写」，不静默当 0）；
  * 收尾输出通道 = semihosting `SYS_WRITE`（handle 1 块写）/ `SYS_WRITEC`
    逐字节回退（`contract-semihosting`）。

两类使用者（**机制只此一份**）：
  * `tdd/ee-tiny/run_inst_tiny.py`：三平台取流 + 跨平台比对（`capture`/`parse`）；
  * `tdd/arch/`：word-builder 探针用 `Emitter` 产 `SIG_BEGIN`/`SIGUPD`/`SIG_DUMP`
    等价指令序列，host 侧用同一 `parse`/`compare` 判定。

对外 API：
  parse(blob, count)      -> list[int | None]（None = 未写哨兵）
  compare(got, want)      -> list[str]（每条 = 「槽 N 期望 0x… 实际 0x…」）
  unwritten(slots)        -> list[str]（只用「漏跑可见」的 scope 用）
  is_short_or_empty(blob, count) -> bool（空/短流重试判定，`ISS-m20-005` 兜底）
  capture(platform, ...)  -> (rc, blob, log_path)
  run(cmd, ...)           -> (rc, blob, log_path)
  staging_path(out)       -> Path（同目录唯一暂存名；`run` 原子 rename 用）
  Emitter(asm)            -> begin/upd/dump（word-builder 形态）
  fault_name(code)        -> str | None（实有 cfxHA / monitor cause ⇒ 名）
  guest_signal_death(log, rc) -> int | None（128+signo 且 sim log 有证据）
  classify_exit(rc, log)  -> str（退出码的人类可读分类，供 reason 串）
  classify_guest_exit(rc, log) -> (kind, note)（driver 判分类用；note="" 表示非故障/信号窗口）

`capture` 的 platform：`qemu`（Tiny `-bios`/`-kernel`）、`gem5`（FS
`--console-out`）、`chipyard`（Verilator harness `+semiout`）、`qemu-bootrom`
（Vast 探针，`-machine ...,bootrom-image=`）。
退出码：`rc = -2` 表示超时（不是任何 guest 退出码）。
"""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path

# ``/``: 模拟器进程组（setsid + kill-after + 遗留子进程校验）。
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tdd.tools import run_group  # noqa: E402

# 与 tdd/shared/asm/signature.inc 同一口径
SLOT = 8
UNWRITTEN = 0xDEADBEEF
ARG_TAIL = 0x7F8          # SIG_DUMP 参数块在签名区尾部（容量 0x800）
MAX_SLOTS = 127           # inst 检查点上限（tdd/inst/README.md）
SIG_RETRY_LIMIT = 3       # 空/短流并发假红的**重试**上限（初始 1 次 + 至多 3 次）

SEMIHOST_TAG = 0x3FF00
SYS_WRITEC = 0x03
SYS_WRITE = 0x05
# semihosting 的 cfxha 固定 = cfx_hmon(3)：`contract-semihosting §1` /
# `sdd/spec/Kaiwu §5.1`（`cfxha == 3` 且 `immu18[17:8] == 0x3FF`）；别名数值见
# `sdd/contracts/contract-cfx-aliases.md`。调用点不得写裸 3。
SEMIHOST_CFXHA = 3

# 退出码的 monitor/fault 段（`sdd/spec/Kaiwu`，原 `run_qemu_test.py`；ISS-m20-059
# 随 YAML 载体退役迁入本模块，供 ee-tiny 驱动解释 guest 退出码）。
EXIT_FAULT_MIN = 0x80
EXIT_FAULT_MAX = 0xFF
EXIT_MONITOR_MIN = 0xC0

# `sdd/spec/DADAO-12 §1`：只有这些 cfxHA 有定义（其余为 reserved）。0x80–0xBF
# 退出码的 bit5:0 是 cfxHA，但 reserved（6-14/16-31/34-60）不得造 `CFX<..>`
# 名——141（128+SIGPIPE 13）不是 CFX13。
OTHER_CFX_HA = frozenset((0, 1, 2, 3, 4, 5, 15, 32, 33, 61, 62, 63))

# guest 被未捕获信号杀死时，模拟器按 Linux 口径给出 128+signo（signo ∈ 1..64）。
GUEST_SIGNAL_RC_MIN = 128
GUEST_SIGNAL_RC_MAX = 128 + 64
# gem5 SE 在 sim log 里点名终止信号；qemu 不打印该行 ⇒ 那里恒为「无证据」。
GUEST_SIGNAL_RE = re.compile(
    r"DADAO SE: signal (\d+) terminates the guest \(default action\)")

MONITOR_FAULT_NAMES = {
    0: "CFXTRAP",
    1: "CFXMEM",
    2: "CFXREG",
    3: "CFXESC",
    7: "CFXPERM",
    8: "ILLI",
    9: "UNDI",
    10: "RASOF",
    11: "RASUF",
    12: "MALIGN",
    13: "IALIGN",
}


def fault_name(code):
    """已知 cause 名；保留/未知段返回 ``None``（不造名）。

    monitor 段（0xC0–0xFF）按 cause index（bit3:0）命名；其它 cfx 段
    （0x80–0xBF）的 bit5:0 是 cfxHA，只命名 `DADAO-12 §1` 实有者
    （0-5/15/32/33/61-63），reserved 6-14/16-31/34-60 ⇒ None
    （例如 141 是 128+SIGPIPE 13，不是 CFX13）。
    """
    if EXIT_MONITOR_MIN <= code <= EXIT_FAULT_MAX:
        return MONITOR_FAULT_NAMES.get(code & 0xF)
    if EXIT_FAULT_MIN <= code < EXIT_MONITOR_MIN:
        cfxha = code & 0x3F
        if cfxha in OTHER_CFX_HA:
            return "CFX%d" % cfxha
    return None


def guest_signal_death(sim_log, rc):
    """``rc`` 是 128+signo 的 guest 信号死亡时返回 signo，否则 ``None``。

    ``sim_log`` 可以是路径或原始文本；缺失/不可读 = 无证据。只有**最后一条**
    signal 终止行能解释最终退出码（更早的行属于被处理掉的信号）。
    """
    if not sim_log or not GUEST_SIGNAL_RC_MIN < rc <= GUEST_SIGNAL_RC_MAX:
        return None
    if os.path.isfile(sim_log):
        try:
            text = Path(sim_log).read_text(encoding="utf-8", errors="replace")
        except OSError:
            return None
    else:
        text = sim_log
    sig = rc - GUEST_SIGNAL_RC_MIN
    last = None
    for m in GUEST_SIGNAL_RE.finditer(text):
        last = int(m.group(1))
    return sig if last == sig else None


def classify_exit(rc, sim_log=""):
    """退出码的人类可读分类（reason 串用），不造 reserved cfxHA 名。

    顺序：sim log 的信号证据 → monitor 段/实有 cfxHA → 128+signo 兜底 →
    ``unrecognised``。0x8F 既是 CFX15 又是 128+15：有 signal 日志 ⇒
    ``signal 15``，无证据 ⇒ ``CFX15``（只有证据充分时才把实有 cfxHA 归为信号）。
    """
    sig = guest_signal_death(sim_log, rc)
    if sig is not None:
        return "signal %d" % sig
    name = fault_name(rc)
    if name is not None:
        return "machine fault %s (0x%02X)" % (name, rc)
    if GUEST_SIGNAL_RC_MIN < rc <= GUEST_SIGNAL_RC_MAX:
        return "signal %d" % (rc - GUEST_SIGNAL_RC_MIN)
    return "unrecognised machine-fault code (0x%02X)" % rc


def classify_guest_exit(rc, sim_log=""):
    """把 guest 退出码归类为信号死亡 / 机器故障，返回 ``(kind, note)``。

    ``kind``：``"signal"`` / ``"fault"`` / ``"unrecognised"``；``rc`` 不在
    故障/信号窗口时为 ``None``，``note`` 为 ``""``。``note`` 是各 driver
    reason 串使用的固定措辞：先看 sim log 的 signal 证据，再查实有 cfxHA /
    monitor cause 名，最后按 128+signo 窗口兜底（>192 不再造名）。
    """
    sig = guest_signal_death(sim_log, rc)
    if sig is not None:
        return "signal", "guest died from signal %d" % sig
    name = fault_name(rc)
    if name is not None:
        return "fault", "machine fault %s (0x%02X)" % (name, rc)
    if rc > GUEST_SIGNAL_RC_MIN:
        sig = rc - GUEST_SIGNAL_RC_MIN
        if sig <= 64:
            return "signal", "guest died from signal %d" % sig
        return "unrecognised", (
            "guest exit 0x%02X (unrecognised machine-fault code)" % rc)
    return None, ""


class SignatureError(Exception):
    """签名流不可解析：长度不是 `count × 8`，或槽数超出上限。"""


# ---------------------------------------------------------------------------
# 解析 / 比对
# ---------------------------------------------------------------------------
def parse(blob: bytes, count: int, sentinel: bool = True) -> list:
    """把字节流切成 `count` 个 8 字节大端槽。

    `sentinel=True`（默认，签名区由 `SIG_BEGIN` 预填的 scope 用）：`0xdeadbeef`
    ⇒ `None`（未写）；`sentinel=False`：原样返回值 —— 用于**不带预填**的既有
    inst 镜像（`tdd/inst` 的槽全部由 `__REC` 写出，且合法结果本身就可能等于
    `0x00000000deadbeef`，不能把它当「未写」）。

    长度**必须**恰为 `count × 8`（fail-closed：短流/长流都抛 `SignatureError`，
    不按「能读多少读多少」静默放过）。
    """
    if count < 0 or count > MAX_SLOTS:
        raise SignatureError("槽数 %d 不在 0..%d" % (count, MAX_SLOTS))
    want = count * SLOT
    if len(blob) != want:
        raise SignatureError(
            "签名字节数 %d ≠ %d（%d 槽 × %d 字节）" % (len(blob), want, count, SLOT))
    slots = []
    for i in range(count):
        value = int.from_bytes(blob[i * SLOT:(i + 1) * SLOT], "big")
        slots.append(None if (sentinel and value == UNWRITTEN) else value)
    return slots


def compare(got, want) -> list:
    """逐槽比对，返回问题列表（空 = 全等）。

    每条写明槽号与两侧值（16 进制）；`None` = 0xdeadbeef 未写哨兵 ⇒
    「槽 N 未写」，不是「值为 0」。
    """
    problems = []
    if len(got) != len(want):
        problems.append("槽数 %d ≠ 期望 %d" % (len(got), len(want)))
    for i, (g, w) in enumerate(zip(got, want)):
        if g is None:
            problems.append("槽 %d 未写（期望 0x%016x）" % (i, w))
        elif g != w:
            problems.append("槽 %d 期望 0x%016x 实际 0x%016x" % (i, w, g))
    return problems


def unwritten(slots) -> list:
    """只检查「每个槽都被写过」（跨平台流的判定用它；`None` ⇒ 槽 N 未写）。"""
    return ["槽 %d 未写" % i for i, v in enumerate(slots) if v is None]


def is_short_or_empty(blob, count) -> bool:
    """空/短签名流判定：`count > 0` 且 `len(blob) < count × SLOT`。

    只用于**并发偶发空/短流的有限重试**触发（`ISS-m20-005` 兜底），不替代
    `parse` 的 fail-closed 长度断言：0 槽镜像（`count == 0`）的空流是合法
    形态 ⇒ False（不重试）；满长流 ⇒ False；长流也不在此判据（由 `parse`
    判红，不重试）。
    """
    return count > 0 and len(blob) < count * SLOT


# ---------------------------------------------------------------------------
# 取流
# ---------------------------------------------------------------------------
def staging_path(out) -> Path:
    """`out` 的同目录唯一临时名（原子 `os.replace` 的目标暂存，`ISS-m20-005`）。

    同目录 ⇒ `os.replace` 不跨文件系统（原子）；名称含 pid + 12 位随机 hex ⇒ 同一路径的
    并发写者各写各的暂存，读方永远只看到「旧的完整流」或「新的完整流」，不会
    看到 `unlink` 后的缺失态 / 仿真器 `"wb"` 截断后的半写态。
    """
    path = Path(out)
    return path.with_name("%s.tmp.%d.%s"
                          % (path.name, os.getpid(), os.urandom(6).hex()))


def run(cmd, *, out=None, log=None, timeout=120, env=None, staging=None):
    """执行一条命令并取签名流，返回 `(rc, blob, log_path)`。

    `out` 给定 ⇒ 流走**文件通道**（QEMU/semihosting chardev、gem5
    `--console-out`、chipyard `+semiout`），从该文件读字节；
    否则读进程 stdout。`log` 收 stdout+stderr（交互式调试不截断）。
    超时 ⇒ `rc = -2`、blob 为空（区别于任何 guest 退出码）。

    `staging` 给定 ⇒ 命令把流写到该唯一临时路径，读完再**原子 rename** 到
    `out`（`ISS-m20-005`）：不再起跑前 `unlink(out)`，避免并发写同一 `out` 时
    别的读方看到缺失/截断态。暂存起跑前先建成空文件，仿真器不产流时也以空流
    覆盖旧 `out`（不把上次结果当本次）。`out` 无 `staging`（旧调用方）时直接
    读 `out`，由调用方自行清理旧文件（`power_vast` 起跑前自己 unlink）。

    进程组（``/``）：模拟器以 `setsid` 起在自己的会话里，超时
    按「SIGTERM → kill-after → SIGKILL」**整组**终止，并回扫 `/proc` 确认无遗留
    子进程；有遗留 ⇒ 打印 `LEAK` 到 stderr（属工具链缺陷，必须可见）。
    `-d`/`-D` 调试 dump 没有 `-dfilter` 窗口 ⇒ `DebugWindowError`（不静默放行）。
    """
    staged = None
    if out is not None and staging is not None:
        staged = Path(staging)
        staged.parent.mkdir(parents=True, exist_ok=True)
        staged.write_bytes(b"")          # 占位：不产流时以空流覆盖旧 out
    full_env = dict(os.environ)
    if env:
        full_env.update(env)
    res = run_group.run(cmd, timeout=timeout, log=log, env=full_env,
                        require_debug_window=True)
    if res.survivors:
        print("signature.run: LEAK leftover pid(s) %s after %s"
              % (res.survivors, cmd[0]), file=sys.stderr)
    rc = res.rc
    blob = res.output if log is None else b""
    if res.timed_out:
        blob = b""
    if out is not None:
        path = Path(out)
        src = staged if staged is not None else path
        blob = src.read_bytes() if src.is_file() else b""
        if staged is not None:
            if staged.is_file():
                path.parent.mkdir(parents=True, exist_ok=True)
                os.replace(staged, path)  # 原子：读方只见旧/新完整流
            else:
                path.unlink(missing_ok=True)
    return rc, blob, log


def capture(platform, **kw):
    """按平台构造命令并取流；返回 `(rc, blob, log_path)`。

    platform 与必需参数：
      * `qemu`: image, bootrom, out, log, timeout
      * `gem5`: image, config, bootrom, out, log, outdir, timeout, extra,
        gem5, semihost_args（guest argv）
      * `chipyard`: image, out, log, timeout, env, max_cycles
      * `qemu-bootrom`: rom, machine, out, log, timeout
    """
    if platform == "qemu":
        return _capture_qemu(**kw)
    if platform == "gem5":
        return _capture_gem5(**kw)
    if platform == "chipyard":
        return _capture_chipyard(**kw)
    if platform == "qemu-bootrom":
        return _capture_qemu_bootrom(**kw)
    raise ValueError("unknown signature platform %r" % (platform,))


def _capture_qemu(image, bootrom, out, log, timeout, qemu="qemu-system-dadao"):
    staged = staging_path(out)
    cmd = [str(qemu), "-M", "kaiwu-tiny", "-bios", str(bootrom),
           "-kernel", str(image),
           "-semihosting-config", "enable=on,target=native,chardev=semi",
           "-chardev", "file,id=semi,path=%s" % staged,
           "-nographic"]
    return run(cmd, out=out, staging=staged, log=log, timeout=timeout)


CYCLE_TABLE = (Path(__file__).resolve().parents[2]
               / "sdd" / "data" / "wuming-cycles.yaml")


def _with_cycle_table(extra) -> list:
    """Add an absolute ``--cycle-table`` for a timed CPU (``timing``/``minor``).

    gem5 ``fs.py``/``se.py`` exit non-zero for a timed CPU without a cycle
    table, and the config default (``sdd/data/wuming-cycles.yaml``) is
    relative to gem5's ``--outdir`` cwd, so it only works when the caller
    exports ``DADAO_WUMING_CYCLE_TABLE``.  Drivers that pass the CPU through
    ``--gem5-args`` (l2/l3/s1) would otherwise be red; make the table explicit
    and absolute (path is derived from this file, not from the cwd).
    """
    args = list(extra)
    timed = ("timing" in args or "minor" in args
             or any(a in ("--cpu-type=timing", "--cpu-type=minor")
                    for a in args))
    if not timed:
        return args
    if ("--cycle-table" in args
            or any(a.startswith("--cycle-table=") for a in args)):
        return args
    return args + ["--cycle-table", str(CYCLE_TABLE)]


def _capture_gem5(image, config, bootrom, out, log, outdir, timeout, extra=(),
                  gem5="gem5.opt", semihost_args=()):
    staged = staging_path(out)
    cmd = [str(gem5), "--outdir=%s" % outdir, str(config),
           "--profile", "tiny", "--bootrom", str(bootrom),
           "--kernel", str(image), "--semihost", "on",
           "--console-out", str(staged)]
    cmd += _with_cycle_table(extra)
    # guest argv（ansibench 等需要参数的应用）；每个元素一个 --semihost-arg。
    for arg in semihost_args:
        cmd += ["--semihost-arg", str(arg)]
    return run(cmd, out=out, staging=staged, log=log, timeout=timeout)


def _capture_chipyard(image, out, log, timeout, env, max_cycles,
                      sim="simulator-chipyard.harness-WumingTinyConfig"):
    staged = staging_path(out)
    cmd = [str(sim), "+permissive",
           "+loadmem=%s" % image, "+semiout=%s" % staged,
           "+max-cycles=%s" % max_cycles, "+permissive-off", "none"]
    return run(cmd, out=out, staging=staged, log=log, timeout=timeout, env=env)


def _capture_qemu_bootrom(rom, machine, out, log, timeout,
                          qemu="qemu-system-dadao"):
    staged = staging_path(out)
    cmd = [str(qemu), "-machine",
           "%s,bootrom-image=%s" % (machine, rom), "-nographic",
           "-semihosting-config", "enable=on,target=native,chardev=semi",
           "-chardev", "file,id=semi,path=%s" % staged]
    return run(cmd, out=out, staging=staged, log=log, timeout=timeout)


# ---------------------------------------------------------------------------
# word-builder 形态（`tdd/arch` 探针：与 signature.inc 同一语义）
# ---------------------------------------------------------------------------
class Emitter:
    """把签名机制落到 word 列表 builder 上。

    `asm` 提供编码器：`load_rd`/`load_rb`（返回 word 列表）、`st_o`/`add_si`/
    `add_si_rb`/`trap`（返回单 word）；`seq` 提供 `.e(*words)`/`.mark(label)`/
    `.b(kind, rd, label, rdb=0)`（自相对分支，见 `arch/node_probe_prelude.Seq`）。
    寄存器约定与 `signature.inc` 相同：`rb30` = 写指针。
    """

    def __init__(self, asm, ptr=30, tmp_rd=20, tmp_rb=20):
        self.asm = asm
        self.ptr = ptr
        self.tmp_rd = tmp_rd
        self.tmp_rb = tmp_rb
        self._tag = 0

    def begin(self, seq, buf, count):
        """预填 `count` 个 `0xdeadbeef` 槽，`rb30` 指区首（= `SIG_BEGIN`）。"""
        if count > MAX_SLOTS:
            raise SignatureError("槽数 %d > %d" % (count, MAX_SLOTS))
        seq.e(*self.asm.load_rb(self.ptr, buf))
        seq.e(*self.asm.load_rd(self.tmp_rd, UNWRITTEN))
        for i in range(count):
            seq.e(self.asm.st_o(self.tmp_rd, self.ptr, i * SLOT))

    def upd(self, seq, reg):
        """追加一个观测点（= `SIGUPD`）。"""
        seq.e(self.asm.st_o(reg, self.ptr, 0))
        seq.e(self.asm.add_si_rb(self.ptr, SLOT))

    def dump(self, seq, buf, count):
        """整段输出（= `SIG_DUMP`：块写失败则逐字节回退）。"""
        if count <= 0:
            return
        self._tag += 1
        fb, dn, lp = ("sig_fb_%d" % self._tag, "sig_dn_%d" % self._tag,
                      "sig_lp_%d" % self._tag)
        nbytes = SLOT * count
        argb = buf + ARG_TAIL
        seq.e(*self.asm.load_rb(self.tmp_rb, argb))
        seq.e(*self.asm.load_rd(self.tmp_rd, 1))            # 句柄 1
        seq.e(self.asm.st_o(self.tmp_rd, self.tmp_rb, 0))
        seq.e(*self.asm.load_rd(self.tmp_rd, buf))
        seq.e(self.asm.st_o(self.tmp_rd, self.tmp_rb, 8))
        seq.e(*self.asm.load_rd(self.tmp_rd, nbytes))
        seq.e(self.asm.st_o(self.tmp_rd, self.tmp_rb, 16))
        seq.e(*self.asm.load_rd(16, SYS_WRITE))
        seq.e(*self.asm.load_rb(16, argb))
        seq.e(self.asm.trap(SEMIHOST_CFXHA, SEMIHOST_TAG + SYS_WRITE))
        seq.e(*self.asm.load_rd(self.tmp_rd, nbytes))
        seq.b("z", 8, dn)                    # rd8 == 0：全部写完
        seq.b("eq", 8, fb, self.tmp_rd)      # rd8 == 长度：整段未写
        seq.b("nn", 8, fb)                   # rd8 < 0：句柄无效
        # 部分写（0 < rd8 < 长度）：不重复写，交给 host 长度断言
        seq.b("z", 0, dn)                    # rd0 恒零 ⇒ 无条件跳过回退块
        seq.mark(fb)
        seq.e(*self.asm.load_rb(16, buf))
        seq.e(*self.asm.load_rd(16, SYS_WRITEC))
        seq.e(*self.asm.load_rd(17, nbytes))
        seq.mark(lp)
        seq.e(self.asm.trap(SEMIHOST_CFXHA, SEMIHOST_TAG + SYS_WRITEC))
        seq.e(self.asm.add_si_rb(16, 1))
        seq.e(self.asm.add_si(17, -1))
        seq.b("nz", 17, lp)
        seq.mark(dn)

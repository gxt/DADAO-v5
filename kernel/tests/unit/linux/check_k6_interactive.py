#!/usr/bin/env python3
"""check_k6_interactive.py — interactive busybox ash over the K6 image pty.

Builds the K6 delivery image (busybox + minifs initramfs + kernel) just like
``check_k6.py`` and boots it with the semihosting console attached to a host
pty (``-chardev pty``), then drives the interactive shell byte-for-byte:

  I0  built busybox config has line editing / tab completion / job control
  I1  up/down arrow history recall and execution
  I2  command-name and file-name Tab completion
  I3  in-line cursor move/insert and backspace editing
  I4  ^C interrupts the foreground command and returns to the prompt
  I5  ^Z stops the foreground job, jobs shows Stopped, bg/fg work, kill %1 ends it
  I6  cmd & + jobs + wait
  I7  SAVEHISTORY off: HISTFILE unset, no /.ash_history in the writable root

Exit status: 0 = every check passed; 1 = a check failed; 2 = build/setup error.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import re
import select
import subprocess
import sys
import time
import tty
from pathlib import Path

_REPO = Path(__file__).resolve().parents[4]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

from kernel.tools.linux import paths as linux_paths  # noqa: E402

# check_k6 owns the K6 image build (config slice, busybox, initramfs, kernel).
_BASE = Path(os.environ.get("K6I_TMP")
             or (linux_paths.linux_build_dir().parent / "k6-interactive"))
PHASE = os.environ.get("K6I_PHASE", "default")
SCRATCH = _BASE / PHASE
LOG_DIR = SCRATCH / "log"
os.environ.setdefault("K6G_TMP", str(_BASE / PHASE))

from kernel.tests.unit.linux import check_k6 as k6  # noqa: E402

STEP_TIMEOUT = float(os.environ.get("K6I_STEP_TIMEOUT", "10"))
BOOT_TIMEOUT = float(os.environ.get("K6I_BOOT_TIMEOUT", "60"))
KILL_TIMEOUT = 15.0

BUSYBOX_CONFIG_REL = "userland/busybox/config.min"
INJECTIONS = {
    "editing-off": {
        "path": BUSYBOX_CONFIG_REL,
        "old": "CONFIG_FEATURE_EDITING=y\nCONFIG_FEATURE_TAB_COMPLETION=y\n",
        "new": "CONFIG_FEATURE_EDITING=n\nCONFIG_FEATURE_TAB_COMPLETION=n\n",
        "expect": "I1",
        "why": "行编辑改为 n ⇒ 历史/补全/行内编辑检查 FAIL",
    },
    "job-control-off": {
        "path": BUSYBOX_CONFIG_REL,
        "old": "CONFIG_ASH_JOB_CONTROL=y\n",
        "new": "CONFIG_ASH_JOB_CONTROL=n\n",
        "expect": "I5",
        "why": "作业控制改为 n ⇒ ^Z/jobs/bg/fg/kill 检查 FAIL",
    },
}


class SetupError(RuntimeError):
    """A build/setup input is missing (exit 2)."""


class StepError(RuntimeError):
    """The console did not produce the expected bytes in time."""


class Report:
    def __init__(self, quiet: bool = False) -> None:
        self.total = 0
        self.fails: list[str] = []
        self.quiet = quiet

    def check(self, cid: str, name: str, expected, actual) -> bool:
        self.total += 1
        ok = expected == actual
        if not ok:
            self.fails.append(f"{cid} {name}: 期望={expected} 实际={actual}")
        if not self.quiet:
            print(f"  [{'PASS' if ok else 'FAIL'}] {cid} {name} | "
                  f"期望={expected} 实际={actual}", flush=True)
        return ok

    def info(self, text: str) -> None:
        if not self.quiet:
            print(f"  [INFO] {text}", flush=True)

    def stat(self, text: str) -> None:
        if not self.quiet:
            print(f"  [STAT] {text}", flush=True)


def md5(path: Path) -> str:
    return hashlib.md5(Path(path).read_bytes()).hexdigest()


def busybox_config() -> dict[str, str]:
    path = k6.busybox_module().build_dir() / ".config"
    if not path.is_file():
        raise SetupError(f"{path} missing (run make build-busybox)")
    return k6.busybox_module().config_state(path.read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# pty console driver
# ---------------------------------------------------------------------------

class Console:
    """Host side of the semihosting pty for one interactive shell session."""

    def __init__(self, fd: int, proc: subprocess.Popen, log: Path) -> None:
        self.fd = fd
        self.proc = proc
        self.log = log
        self.buf = bytearray()
        self.pos = 0
        self._raw = log.with_name(log.stem + "-console.bin").open("wb")

    def _pump(self, timeout: float) -> bool:
        r, _, _ = select.select([self.fd], [], [], timeout)
        if not r:
            return False
        data = os.read(self.fd, 4096)
        if not data:
            raise StepError(f"pty EOF (log {self.log})")
        self.buf.extend(data)
        self._raw.write(data)
        self._raw.flush()
        return True

    def expect(self, pattern: bytes, timeout: float, what: str) -> bytes:
        rx = re.compile(pattern)
        start = self.pos
        deadline = time.monotonic() + timeout
        while True:
            m = rx.search(self.buf, start)
            if m:
                self.pos = m.end()
                return bytes(self.buf[start:m.end()])
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                tail = bytes(self.buf[start:])[-200:]
                raise StepError(f"timeout waiting for {what!r} "
                                f"(log {self.log}); tail={tail!r}")
            if not self._pump(min(remaining, 0.2)):
                continue

    def send(self, data: bytes) -> None:
        view = memoryview(data)
        while view:
            n = os.write(self.fd, view)
            if n <= 0:
                raise StepError("pty write failed")
            view = view[n:]

    def close(self) -> None:
        self._raw.close()


def start_qemu(tag: str) -> Console:
    vmlinux = linux_paths.linux_build_dir() / "vmlinux"
    if not vmlinux.is_file():
        raise SetupError(f"{vmlinux} missing (build the K6 image)")
    qemu = linux_paths.toolchain_bin() / "qemu-system-dadao"
    if not os.access(qemu, os.X_OK):
        raise SetupError(f"{qemu} missing (run make install-host)")
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    SCRATCH.mkdir(parents=True, exist_ok=True)
    link = SCRATCH / f"{tag}.pty"
    if link.exists() or link.is_symlink():
        link.unlink()
    log = LOG_DIR / f"{PHASE}-{tag}.log"
    rom = k6.firmware()
    cmd = [str(qemu), "-machine", f"kaiwu-vast,bootrom-image={rom}",
           "-display", "none", "-serial", "none", "-monitor", "none",
           "-chardev", f"pty,id=semi,path={link}",
           "-semihosting-config", "enable=on,target=native,chardev=semi",
           "-kernel", str(vmlinux)]
    logf = log.open("wb")
    proc = subprocess.Popen(cmd, cwd=str(_REPO), stdin=subprocess.DEVNULL,
                            stdout=logf, stderr=subprocess.STDOUT)
    deadline = time.monotonic() + 15
    while not link.exists():
        if proc.poll() is not None:
            logf.close()
            raise StepError(f"qemu exited early rc={proc.returncode} "
                            f"(log {log})")
        if time.monotonic() > deadline:
            proc.kill()
            logf.close()
            raise StepError(f"qemu did not create the pty (log {log})")
        time.sleep(0.02)
    fd = os.open(link, os.O_RDWR | os.O_NOCTTY)
    tty.setraw(fd)
    return Console(fd, proc, log)


def run_marked(con: Console, cmd: str, name: str,
               timeout: float = STEP_TIMEOUT) -> bytes:
    marker = f"MK-{name}"
    line = f"m={name}; {cmd}; echo MK-$m"
    con.send(line.encode() + b"\r")
    head = con.expect(re.escape(marker).encode(), timeout, marker)
    tail = con.expect(rb"dadao# ", timeout, "prompt after marker")
    return head + tail


def run_echo(con: Console, text: str, timeout: float = STEP_TIMEOUT) -> bytes:
    """Run ``echo <text>`` and consume both the echoed input and its output."""
    con.send(f"echo {text}\r".encode())
    head = con.expect(re.escape(f"echo {text}\r\n".encode()), timeout,
                      f"echo {text} input")
    body = con.expect(re.escape(f"{text}\r\n".encode()), timeout,
                      f"{text} output")
    tail = con.expect(rb"dadao# ", timeout, f"prompt after {text}")
    return head + body + tail


def run_scenario(con: Console, timeout: float,
                 obs: dict[str, bytes]) -> dict[str, bytes]:
    """Drive one interactive session and fill raw segments into @obs."""
    con.expect(rb"dadao# ", BOOT_TIMEOUT, "first prompt")
    obs["boot_prompt"] = bytes(con.buf[:con.pos])

    # I1: history up/up/down selects the older then the newer entry; Enter runs it.
    cmd1 = "echo HIST-one"
    cmd2 = "echo HIST-two"
    obs["hist_setup1"] = run_echo(con, "HIST-one", timeout)
    obs["hist_setup2"] = run_echo(con, "HIST-two", timeout)
    con.send(b"\x1b[A")
    obs["hist_up1"] = con.expect(re.escape(cmd2.encode()), timeout, "up->cmd2")
    con.send(b"\x1b[A")
    obs["hist_up2"] = con.expect(re.escape(cmd1.encode()), timeout, "up->cmd1")
    con.send(b"\x1b[B")
    obs["hist_down"] = con.expect(re.escape(cmd2.encode()), timeout, "down->cmd2")
    con.send(b"\r")
    obs["hist_exec"] = (con.expect(rb"HIST-two\r\n", timeout, "history exec")
                        + con.expect(rb"dadao# ", timeout, "prompt after history"))

    # I2: command name completion ("ec" -> "echo ") and path completion.
    con.send(b"ec\t")
    obs["tab_cmd_redraw"] = con.expect(rb"dadao# echo ", timeout, "echo completion")
    con.send(b"TAB-DONE; a=ok; echo TC-$a\r")
    obs["tab_cmd_exec"] = (con.expect(rb"TC-ok", timeout, "tab cmd exec")
                           + con.expect(rb"dadao# ", timeout, "prompt after tab cmd"))
    obs["tab_setup"] = run_marked(
        con, "mkdir -p /tmp/k6i && touch /tmp/k6i/tab_target", "tabsetup",
        timeout)
    con.send(b"ls /tmp/k6i/tab_\t")
    obs["tab_file_redraw"] = con.expect(rb"dadao# ls /tmp/k6i/tab_target ",
                                        timeout, "file completion")
    con.send(b"; b=ok; echo TF-$b\r")
    obs["tab_file_exec"] = (con.expect(rb"TF-ok", timeout, "tab file exec")
                            + con.expect(rb"dadao# ", timeout, "prompt after tab file"))

    # I3: line editing — cursor left/right insert plus backspace.
    con.send(b"echo ac\x1b[Db\x1b[Cd\r")
    obs["edit_insert"] = (con.expect(rb"\r\nabcd\r\n", timeout, "cursor insert")
                          + con.expect(rb"dadao# ", timeout, "prompt after insert"))
    con.send(b"echo abcdX\x7f\r")
    obs["edit_bs"] = (con.expect(rb"\r\nabcd\r\n", timeout, "backspace edit")
                      + con.expect(rb"dadao# ", timeout, "prompt after bs"))
    # Show the final edited line for the log/assertions (the redraw emitted on
    # completion is the command text plus the cursor-erase suffix).
    obs["edit_redraw"] = obs["edit_insert"] + obs["edit_bs"]

    # I4: ^C interrupts a foreground command blocked on the tty.
    con.send(b"cat\r")
    con.expect(rb"cat\r\n", timeout, "cat started")
    con.send(b"\x03")
    obs["ctrl_c"] = (con.expect(re.escape(b"^C"), timeout, "^C echo")
                     + con.expect(rb"dadao# ", timeout, "prompt after ^C"))
    obs["after_int"] = run_marked(con, "echo INT-alive", "afterint", timeout)

    # I5: ^Z stops a foreground job; jobs shows Stopped, bg/fg resume it, and
    # kill %1 terminates a running background job.
    con.send(b"cat\r")
    con.expect(rb"cat\r\n", timeout, "cat job started")
    con.send(b"\x1a")
    obs["stop_seg"] = (con.expect(re.escape(b"^Z"), timeout, "^Z echo")
                       + con.expect(rb"Stopped", timeout, "Stopped status")
                       + con.expect(rb"dadao# ", timeout, "prompt after ^Z"))
    obs["jobs_stopped"] = run_marked(con, "jobs", "jobs1", timeout)
    obs["bg_cmd"] = run_marked(con, "bg %1", "bg1", timeout)
    con.send(b"fg %1\r")
    obs["fg_cmd"] = con.expect(rb"cat\r\n", timeout, "fg job resumed")
    con.send(b"hello-fg\r")
    obs["fg_io"] = (con.expect(rb"hello-fg", timeout, "fg input echo")
                    + con.expect(rb"hello-fg", timeout, "fg cat output"))
    con.send(b"\x03")
    obs["fg_int"] = (con.expect(re.escape(b"^C"), timeout, "fg ^C echo")
                     + con.expect(rb"dadao# ", timeout, "prompt after fg ^C"))
    con.send(b"yes > /dev/null &\r")
    obs["bg_yes_start"] = con.expect(rb"dadao# ", timeout, "prompt after yes &")
    obs["bg_jobs_yes"] = run_marked(con, "jobs", "jobs2", timeout)
    obs["kill_cmd"] = run_marked(
        con, "kill %1; rc=$?; echo KILLRC-$rc; wait; wrc=$?; "
             "echo KILLWAIT-$wrc", "kill1", timeout)
    obs["jobs_after_kill"] = run_marked(con, "jobs", "jobs4", timeout)

    # I6: asynchronous command + jobs + wait.
    con.send(b"sleep 2 &\r")
    obs["bg_start"] = con.expect(rb"dadao# ", timeout, "prompt after &")
    obs["bg_jobs"] = run_marked(con, "jobs", "jobs5", timeout)
    obs["bg_wait"] = run_marked(
        con, "wait; rc=$?; echo WAITRC-$rc", "wait1", timeout)

    # I7: default SAVEHISTORY has no side effect when HOME/HISTFILE are unset.
    obs["histfile"] = run_marked(
        con, "echo HOME=[$HOME]; echo HISTFILE=[$HISTFILE]; ls -a /; "
             "ls -a /tmp", "histfile", timeout)

    con.send(b"exit 0\r")
    try:
        con.proc.wait(timeout=KILL_TIMEOUT)
    except subprocess.TimeoutExpired:
        con.proc.kill()
        con.proc.wait()
    obs["_rc"] = str(con.proc.returncode).encode()
    return obs


# ---------------------------------------------------------------------------
# assertions
# ---------------------------------------------------------------------------

def judge(rep: Report, obs: dict[str, bytes], config: dict[str, str]) -> None:
    g = "I0"
    for sym in ("CONFIG_FEATURE_EDITING", "CONFIG_FEATURE_TAB_COMPLETION",
                "CONFIG_ASH_JOB_CONTROL", "CONFIG_HUSH_JOB"):
        rep.check(g, f"busybox .config {sym} = y", "y", config.get(sym, "absent"))

    g = "I1"
    rep.check(g, "上方向键召回最近命令（H2）", True,
              b"echo HIST-two" in obs.get("hist_up1", b""))
    rep.check(g, "再按上方向键召回更早命令（H1）", True,
              b"echo HIST-one" in obs.get("hist_up2", b""))
    rep.check(g, "下方向键回到较新命令（H2）", True,
              b"echo HIST-two" in obs.get("hist_down", b""))
    rep.check(g, "回车执行召回的 H2 命令", True,
              b"HIST-two\r\n" in obs.get("hist_exec", b""))

    g = "I2"
    rep.check(g, "命令名前缀 + Tab 补全为 echo", True,
              b"dadao# echo " in obs.get("tab_cmd_redraw", b""))
    rep.check(g, "补全后的命令执行输出 TC-ok", True,
              b"TC-ok" in obs.get("tab_cmd_exec", b""))
    rep.check(g, "路径前缀 + Tab 补全文件名", True,
              b"dadao# ls /tmp/k6i/tab_target " in obs.get("tab_file_redraw", b""))
    rep.check(g, "补全后的路径命令执行输出 TF-ok", True,
              b"TF-ok" in obs.get("tab_file_exec", b""))

    g = "I3"
    rep.check(g, "左右移动光标并插入字符（echo ac -> abcd）", True,
              b"\r\nabcd\r\n" in obs.get("edit_insert", b""))
    rep.check(g, "退格删除行尾字符（abcdX -> abcd）", True,
              b"\r\nabcd\r\n" in obs.get("edit_bs", b""))

    g = "I4"
    rep.check(g, "^C 回显并中断前台 cat、回到提示符", True,
              b"\x03" in obs.get("ctrl_c", b"") or b"^C" in obs.get("ctrl_c", b""))
    rep.check(g, "中断后 shell 仍可执行命令", True,
              b"INT-alive" in obs.get("after_int", b""))

    g = "I5"
    rep.check(g, "^Z 停住前台作业并回提示符", True,
              b"^Z" in obs.get("stop_seg", b"")
              and b"Stopped" in obs.get("stop_seg", b""))
    rep.check(g, "jobs 显示 Stopped 与作业命令", True,
              b"Stopped" in obs.get("jobs_stopped", b"")
              and b"cat" in obs.get("jobs_stopped", b""))
    rep.check(g, "bg %1 把作业放入后台", True,
              b"[1]" in obs.get("bg_cmd", b""))
    rep.check(g, "fg %1 恢复前台运行并处理输入", True,
              b"cat" in obs.get("fg_cmd", b"")
              and obs.get("fg_io", b"").count(b"hello-fg") >= 2)
    rep.check(g, "fg 后 ^C 中断前台作业回提示符", True,
              b"^C" in obs.get("fg_int", b""))
    rep.check(g, "后台作业 jobs 显示 Running", True,
              b"Running" in obs.get("bg_jobs_yes", b"")
              and b"yes" in obs.get("bg_jobs_yes", b""))
    rep.check(g, "kill %1 返回 0 且 wait 观察到终止", True,
              b"KILLRC-0" in obs.get("kill_cmd", b"")
              and b"KILLWAIT-0" in obs.get("kill_cmd", b""))
    rep.check(g, "kill %1 后作业表清空", True,
              b"yes" not in obs.get("jobs_after_kill", b"")
              and b"Running" not in obs.get("jobs_after_kill", b"")
              and b"Stopped" not in obs.get("jobs_after_kill", b""))

    g = "I6"
    rep.check(g, "sleep 2 & 后 jobs 显示 Running", True,
              b"Running" in obs.get("bg_jobs", b"")
              and b"sleep 2" in obs.get("bg_jobs", b""))
    rep.check(g, "wait 等后台作业结束并返回 0", True,
              b"WAITRC-0" in obs.get("bg_wait", b""))

    g = "I7"
    hist = obs.get("histfile", b"")
    rep.check(g, "关闭 SAVEHISTORY：HISTFILE 未设置且不生成 .ash_history", True,
              b"HISTFILE=[]" in hist and b".ash_history" not in hist)

    g = "E"
    rep.check(g, "交互会话以 exit 0 结束（QEMU rc=0）", "0",
              obs.get("_rc", b"").decode())


# ---------------------------------------------------------------------------
# selfcheck (synthetic observations flip each group, no build/boot)
# ---------------------------------------------------------------------------

def synthetic_obs() -> tuple[dict[str, bytes], dict[str, str]]:
    cfg = {sym: "y" for sym in (
        "CONFIG_FEATURE_EDITING", "CONFIG_FEATURE_TAB_COMPLETION",
        "CONFIG_ASH_JOB_CONTROL", "CONFIG_HUSH_JOB")}
    obs = {
        "hist_up1": b"dadao# echo HIST-two\x1b[J",
        "hist_up2": b"dadao# echo HIST-one\x1b[J",
        "hist_down": b"dadao# echo HIST-two\x1b[J",
        "hist_exec": b"HIST-two\r\ndadao# ",
        "tab_cmd_redraw": b"dadao# echo \x1b[J",
        "tab_cmd_exec": b"TC-ok\r\ndadao# ",
        "tab_file_redraw": b"dadao# ls /tmp/k6i/tab_target \x1b[J",
        "tab_file_exec": b"TF-ok\r\ndadao# ",
        "edit_insert": b"echo ac\x08bc\x08cd\r\nabcd\r\ndadao# ",
        "edit_bs": b"echo abcdX\x08\x1b[J\r\nabcd\r\ndadao# ",
        "ctrl_c": b"cat\r\n^C\r\n\r\ndadao# ",
        "after_int": b"INT-alive\r\ndadao# ",
        "stop_seg": b"^Z\r\n[1]+  Stopped                    cat\r\ndadao# ",
        "jobs_stopped": b"jobs\r\n[1]+  Stopped                    cat\r\nMK-jobs1",
        "bg_cmd": b"bg %1\r\n[1] cat\r\nMK-bg1",
        "fg_cmd": b"fg %1\r\ncat\r\n",
        "fg_io": b"hello-fg\r\nhello-fg\r\n",
        "fg_int": b"^C\r\n\r\ndadao# ",
        "bg_jobs_yes": b"jobs\r\n[1]+  Running                    yes 1>/dev/null\r\nMK-jobs2",
        "kill_cmd": b"kill %1\r\nKILLRC-0\r\nKILLWAIT-0\r\nMK-kill1",
        "jobs_after_kill": b"jobs\r\nMK-jobs4",
        "bg_jobs": b"jobs\r\n[1]+  Running                    sleep 2\r\nMK-jobs5",
        "bg_wait": b"WAITRC-0\r\ndadao# ",
        "histfile": b"HOME=[/]\r\nHISTFILE=[]\r\n/bin\r\nk6i\r\nMK-histfile",
        "_rc": b"0",
    }
    return obs, cfg


def selfcheck() -> int:
    problems: list[str] = []
    obs, cfg = synthetic_obs()
    base = Report(quiet=True)
    judge(base, obs, cfg)
    clean = not base.fails
    print(f"  [{'PASS' if clean else 'FAIL'}] selfcheck base | "
          f"期望=无失败 实际={base.fails[:2]}", flush=True)
    if not clean:
        problems.append("selfcheck base not green")

    flips = [
        ("I0", "config FEATURE_EDITING=n", "config", {"CONFIG_FEATURE_EDITING": "n"}),
        ("I1", "历史召回缺失", "obs", {"hist_up2": b"dadao# echo HIST-one\x1b[J"[:0] + b"dadao# \x1b[J"}),
        ("I2", "Tab 补全缺失", "obs", {"tab_file_redraw": b"dadao# ls /tmp/k6i/tab_\x1b[J"}),
        ("I3", "行内编辑缺失", "obs", {"edit_bs": b"echo abcdX\x08\x1b[J\r\nabXcd\r\ndadao# "}),
        ("I4", "^C 未中断", "obs", {"ctrl_c": b"cat\r\n"}),
        ("I5", "^Z 未停住", "obs", {"stop_seg": b"dadao# "}),
        ("I5", "kill %1 未终止", "obs", {"jobs_after_kill": b"[1]+ Running yes 1>/dev/null\r\n"}),
        ("I6", "wait 未返回 0", "obs", {"bg_wait": b"WAITRC-1\r\n"}),
        ("I7", "生成 .ash_history", "obs", {"histfile": b"HOME=[/]\r\nHISTFILE=[]\r\n.ash_history\r\n"}),
        ("E", "退出码非 0", "obs", {"_rc": b"1"}),
    ]
    for cid, why, kind, patch in flips:
        o = dict(obs)
        c = dict(cfg)
        if kind == "obs":
            o.update(patch)
        else:
            c.update(patch)
        rep = Report(quiet=True)
        judge(rep, o, c)
        red = any(f.startswith(cid + " ") for f in rep.fails)
        ok = red
        print(f"  [{'PASS' if ok else 'FAIL'}] selfcheck {cid} | "
              f"注入「{why}」⇒ 期望={cid} 变红 实际={'红' if red else '未变红'}",
              flush=True)
        if not ok:
            problems.append(f"selfcheck {cid}: 未翻转（{why}）")
    if problems:
        print(f"check_k6_interactive --selfcheck: FAIL ({len(problems)} 问题)")
        for p in problems:
            print("  - " + p)
        return 1
    print(f"check_k6_interactive --selfcheck: PASS ({len(flips)} 路注入可翻转)")
    return 0


# ---------------------------------------------------------------------------
# build / run / injection
# ---------------------------------------------------------------------------

def build_image() -> int:
    rc, _config, _manifest = k6.build_image()
    return rc


def boot_and_judge(rep: Report, tag: str, timeout: float) -> list[str]:
    con = None
    obs: dict[str, bytes] = {}
    try:
        con = start_qemu(tag)
        run_scenario(con, timeout, obs)
    except StepError as exc:
        rep.info(f"{tag}: {exc}")
    finally:
        if con is not None:
            if con.proc.poll() is None:
                try:
                    con.proc.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    con.proc.kill()
                    con.proc.wait()
            fd = con.fd
            con.close()
            try:
                os.close(fd)
            except OSError:
                pass
    cfg = busybox_config()
    before = len(rep.fails)
    judge(rep, obs, cfg)
    return rep.fails[before:]


def run_injection(rep: Report, name: str) -> None:
    spec = INJECTIONS[name]
    path = _REPO / spec["path"]
    original = path.read_bytes()
    before = md5(path)
    tmp = SCRATCH / f"inject-{name}.orig"
    tmp.parent.mkdir(parents=True, exist_ok=True)
    tmp.write_bytes(original)
    text = original.decode()
    if spec["old"] not in text:
        rep.check(f"INJECT {name}", "注入点存在于 config.min", True, False)
        return
    path.write_text(text.replace(spec["old"], spec["new"], 1), encoding="utf-8")
    try:
        rep.check(f"INJECT {name}", "注入改动了 config.min", True,
                  path.read_bytes() != original)
        rc = build_image()
        rep.check(f"INJECT {name}", f"注入后可构建（{spec['why']}）", 0, rc)
        if rc != 0:
            return
        inj_rep = Report(quiet=True)
        boot_and_judge(inj_rep, f"inject-{name}", min(STEP_TIMEOUT, 4.0))
        fails = inj_rep.fails
        rep.info(f"inject {name}: red={fails[:3]}")
        rep.check(f"INJECT {name}", spec["why"], True,
                  any(f.startswith(spec["expect"] + " ") for f in fails))
    finally:
        path.write_bytes(tmp.read_bytes())
        rep.check(f"INJECT {name}", "还原（cp + md5 对账）", before, md5(path))
        rc = build_image()
        rep.check(f"INJECT {name}", "还原后可构建", 0, rc)
        if rc == 0:
            rest_rep = Report(quiet=True)
            boot_and_judge(rest_rep, f"restored-{name}", STEP_TIMEOUT)
            rep.check(f"INJECT {name}", "还原后全部回绿", [], rest_rep.fails[:5])


def main() -> int:
    parser = argparse.ArgumentParser(description="interactive K6 shell gate")
    parser.add_argument("--selfcheck", action="store_true",
                        help="prove every check can fail (no build/boot)")
    parser.add_argument("--no-build", action="store_true",
                        help="assert on the existing build products only")
    parser.add_argument("--inject", action="append", default=[], metavar="NAME",
                        help=f"run this injection (repeatable); one of: "
                             f"{', '.join(sorted(INJECTIONS))}")
    parser.add_argument("--all-inject", action="store_true",
                        help="run every injection")
    args = parser.parse_args()

    if args.selfcheck:
        return selfcheck()

    if not args.no_build and not args.inject and not args.all_inject:
        rc = build_image()
        if rc != 0:
            rep = Report()
            rep.check("I0", "K6 镜像可构建（busybox + initramfs + kernel）", 0, rc)
            print(f"check_k6_interactive: {rep.total - len(rep.fails)}/"
                  f"{rep.total} passed, {len(rep.fails)} FAILED")
            return 1

    rep = Report()
    if not args.inject and not args.all_inject:
        boot_and_judge(rep, "gate", STEP_TIMEOUT)

    names = list(args.inject)
    if args.all_inject:
        names += sorted(INJECTIONS)
    for name in names:
        if name not in INJECTIONS:
            raise SystemExit(f"check_k6_interactive: unknown injection {name!r}")
        run_injection(rep, name)

    print()
    if rep.fails:
        print(f"check_k6_interactive: {rep.total - len(rep.fails)}/"
              f"{rep.total} passed, {len(rep.fails)} FAILED")
        for name in rep.fails:
            print(f"  - {name}")
        return 1
    print(f"check_k6_interactive: {rep.total}/{rep.total} passed")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except SetupError as exc:
        print(f"check_k6_interactive: SETUP ERROR: {exc}", file=sys.stderr)
        raise SystemExit(2)

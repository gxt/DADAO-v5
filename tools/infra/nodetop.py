#!/usr/bin/env python3
"""nodetop — tmux-like 2×4 pane view of the eight build/test nodes.

Each pane is one node: a header line (cores, 1-min load, memory, disk, how many
test processes are running, ssh latency) followed by the **hottest processes**
(default 10).  A node that times out shows ``ERR`` and keeps its last good
numbers (marked ``~``, and never judged red), so one dead node never blanks the
grid.  Rows are sized in **display columns** (CJK = 2) so a red ``满载`` marker
cannot wrap and push the frame off the screen.

``clab`` is the controlling machine and is probed locally (no ssh); ``zzx`` is
the reverse-tunnel evaluation node (ssh alias ``zzx202``).

Usage
-----
    python3 tools/infra/nodetop.py                  # live grid, 2 s refresh, q 退出
    python3 tools/infra/nodetop.py --procs 12 --interval 3
    python3 tools/infra/nodetop.py --once           # one plain table (pipe-friendly)
    python3 tools/infra/nodetop.py --hosts ics150,server207
    python3 tools/infra/nodetop.py --layout list    # live, one block per node

Keys: ``q`` / ``Q`` / Esc quit, ``p`` pause/resume, ``+``/``-`` change refresh.
Transport is plain ``ssh -o BatchMode=yes <host>`` (hosts from
``~/.ssh/config``, same assumption as ``tools/infra/remote.py``); the remote
side is a short POSIX shell script fed on stdin, so there is no quoting.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import os
import re
import select
import shutil
import subprocess
import sys
import time
import unicodedata

# Grid is filled row-major (4 per row): the local/controller group sits on the top
# row, the four ics evaluation nodes on the bottom row.
#   row1 = clab / zzx / server207 / server208
#   row2 = ics150 / ics160 / ics170 / ics180
DEFAULT_HOSTS = ["clab", "zzx", "server207", "server208",
                 "ics150", "ics160", "ics170", "ics180"]
# Display name -> ssh alias (``clab`` is the local controller, probed without ssh).
HOST_ALIASES = {"zzx": "zzx202"}
LOCAL_HOSTS = {"clab", "localhost", "127.0.0.1"}
SSH = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=4",
       "-o", "ServerAliveInterval=2", "-o", "ServerAliveCountMax=1"]

# Remote probe: one key=value per line; process lines are "p=<cpu>\t<name>\t<detail>".
PROBE = r"""
repo="$1"; n="$2"
echo "cores=$(nproc 2>/dev/null || echo 0)"
awk '{print "load1=" $1; print "load5=" $2}' /proc/loadavg 2>/dev/null
awk '/^MemTotal:/{t=$2} /^MemAvailable:/{a=$2} END{print "mem_total_kb=" t+0; print "mem_avail_kb=" a+0}' /proc/meminfo
if [ -d "$repo" ]; then
  df -Pk "$repo" 2>/dev/null | awk 'NR==2{print "disk_used_kb=" $3; print "disk_total_kb=" $2}'
fi
echo "tests=$(pgrep -c -f 'harness-WumingTinyConfig|qemu-system-dadao|gem5\.opt' 2>/dev/null || echo 0)"
ps -eo pcpu=,vsz=,etime=,args= --sort=-pcpu 2>/dev/null | grep -vE '[p]s -eo|[p]grep -c|[d]f -Pk|[s]h -s --|[a]wk /|grep -oE' | head -"$n" | while read -r cpu vsz etime args; do
  name=$(printf '%s' "$args" | awk '{print $1}' | sed 's#.*/##')
  detail=$(printf '%s' "$args" | grep -oE '\+loadmem=[^ ]+' | sed 's#.*/##' | head -1)
  [ -z "$detail" ] && detail=$(printf '%s' "$args" | grep -oE '/tmp/opencode/[a-z0-9-]+|\.dadao/tests/[a-z0-9-]+' | head -1 | sed 's#.*/##')
  case "$name" in simulator-chipyard*|qemu-system*|gem5.opt) [ -z "$detail" ] && detail="?" ;; esac
  printf 'p=%s\t%s\t%s\t%s\t%s\n' "$cpu" "$vsz" "$etime" "$name" "$detail"
done
"""

INT_FIELDS = {"cores": "cores", "tests": "tests", "mem_total_kb": "mem_total",
              "mem_avail_kb": "mem_avail", "disk_used_kb": "du", "disk_total_kb": "dt"}
FLOAT_FIELDS = {"load1": "load1", "load5": "load5"}


class Sample:
    __slots__ = ("cores", "load1", "load5", "mem_total", "mem_avail", "du", "dt",
                 "tests", "procs", "stamp", "latency", "err")

    def __init__(self) -> None:
        self.cores = 0
        self.load1 = 0.0
        self.load5 = 0.0
        self.mem_total = 0
        self.mem_avail = 0
        self.du = 0
        self.dt = 0
        self.tests = 0
        self.procs: list[tuple[float, int, str, str, str]] = []
        self.stamp = 0.0
        self.latency = 0.0
        self.err = ""


def probe(host: str, repo: str, nprocs: int, timeout: float) -> Sample:
    s = Sample()
    t0 = time.time()
    try:
        if host in LOCAL_HOSTS:
            cmd = ["sh", "-s", "--", repo, str(nprocs)]
        else:
            cmd = SSH + [HOST_ALIASES.get(host, host), f"sh -s -- {repo} {nprocs}"]
        cp = subprocess.run(cmd, input=PROBE,
                            text=True, capture_output=True, timeout=timeout)
        if cp.returncode != 0:
            msg = (cp.stderr or "").strip().splitlines()
            s.err = msg[-1][:40] if msg else f"ssh rc={cp.returncode}"
        for line in cp.stdout.splitlines():
            if line.startswith("p="):
                parts = line[2:].split("\t")
                if len(parts) >= 4:
                    try:
                        s.procs.append((float(parts[0]), int(float(parts[1] or 0)),
                                        parts[2], parts[3],
                                        parts[4] if len(parts) > 4 else ""))
                    except ValueError:
                        pass
                continue
            if "=" not in line:
                continue
            k, v = line.split("=", 1)
            v = v.strip()
            if k in INT_FIELDS:
                try:
                    setattr(s, INT_FIELDS[k], int(float(v)))
                except ValueError:
                    pass
            elif k in FLOAT_FIELDS:
                try:
                    setattr(s, FLOAT_FIELDS[k], float(v))
                except ValueError:
                    pass
    except subprocess.TimeoutExpired:
        s.err = "timeout"
    except Exception as exc:  # noqa: BLE001 - one host must never kill the view
        s.err = type(exc).__name__
    s.latency = time.time() - t0
    s.stamp = time.time()
    return s


def fmt_kb(kb: float) -> str:
    if kb <= 0:
        return "-"
    for unit in ("K", "M", "G", "T"):
        if kb < 1024 or unit == "T":
            return f"{kb:.0f}{unit}"
        kb /= 1024
    return f"{kb:.0f}T"


def fit(text: str, width: int) -> str:
    """Truncate to `width` display columns, marking the cut with ``…``."""
    if width <= 0:
        return ""
    if dwidth(text) <= width:
        return text
    return _cut(text, width - 1) + "…"


ANSI_RE = re.compile(r"\033\[[0-9;]*m")


def ch_width(ch: str) -> int:
    """Terminal columns of one char: CJK/emoji are double width, combining 0."""
    if unicodedata.combining(ch):
        return 0
    return 2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1


def dwidth(text: str) -> int:
    """Display columns of `text` (ANSI SGR sequences have zero width)."""
    return sum(ch_width(ch) for ch in ANSI_RE.sub("", text))


def _cut(text: str, width: int) -> str:
    """Longest prefix of `text` whose display width fits in `width` columns."""
    out, used = [], 0
    for ch in ANSI_RE.sub("", text):
        w = ch_width(ch)
        if used + w > width:
            break
        out.append(ch)
        used += w
    return "".join(out)


def dpad(text: str, width: int) -> str:
    """Pad/truncate to exactly `width` display columns (CJK-aware ljust)."""
    text = fit(text, width)
    return text + " " * max(0, width - dwidth(text))


RED, YEL, DIM, OFF = "\033[31m", "\033[33m", "\033[2m", "\033[0m"


def paint_cell(cell: str, width: int) -> str:
    """Pad one pane cell and colour it by *that pane's* own state only.

    Colouring used to be applied to the whole 4-pane row, so a single loaded
    node painted its three idle neighbours red — the row then looked red no
    matter which node actually recovered (user 2026-12-06: "红了之后不会恢复").
    """
    text = dpad(cell, width)
    if "满载" in cell or "磁盘!" in cell:
        return RED + text + OFF
    if "ERR" in cell:
        return YEL + text + OFF
    return text


def fmt_vsz(kb: int) -> str:
    """ps VSZ is in KiB; keep the column 5 chars wide (999K / 12M / 1.2G)."""
    if kb <= 0:
        return "-"
    if kb < 1024:
        return f"{kb}K"
    if kb < 1024 * 1024:
        return f"{kb // 1024}M" if kb // 1024 < 1000 else f"{kb / 1048576:.1f}G"
    return f"{kb / 1048576:.1f}G"


def compact_etime(raw: str) -> str:
    """ps etime (`[[dd-]hh:]mm:ss`) -> fixed 5 chars: mm:ss / hh:mm / Nd HH."""
    raw = raw.strip()
    days = 0
    if "-" in raw:
        d, raw = raw.split("-", 1)
        try:
            days = int(d)
        except ValueError:
            return raw[:5]
    parts = raw.split(":")
    try:
        nums = [int(x) for x in parts]
    except ValueError:
        return raw[:5]
    if days:
        return f"{days}d{nums[0] if nums else 0:02d}"
    if len(nums) == 3:
        return f"{nums[0]:02d}:{nums[1]:02d}"
    if len(nums) == 2:
        return f"{nums[0]:02d}:{nums[1]:02d}"
    return raw[:5]


DETAIL_W = 14   # test-program name column
NO_TEST = "(no +loadmem)"


def proc_line(cpu: float, vsz: int, etime: str, name: str, detail: str, width: int) -> str:
    """CPU% | VSZ | elapsed | binary | test-program hint.

    The hint (the ELF actually under test) wins the space: a long binary name is
    tail-truncated (``...WumingTinyConfig``) so the test name stays visible; no
    invented aliases are ever used.
    """
    prefix = f"{cpu:>4.0f}% {fmt_vsz(vsz):>5} {compact_etime(etime):>5} "
    avail = width - len(prefix)
    if avail <= 0:
        return fit(prefix, width)
    if detail == "?":
        detail = NO_TEST          # a test binary invoked without +loadmem/-kernel
    if not detail:
        shown = name if len(name) <= avail else ("…" + name[-(avail - 1):] if avail > 1 else name[:avail])
        return fit(prefix + shown, width)
    # Fixed-width hint column keeps the table aligned: binary name takes the
    # rest and is tail-truncated, the test program name is never dropped.
    dw = min(DETAIL_W, max(6, avail - 12))
    hint = detail if len(detail) <= dw else "…" + detail[-(dw - 1):]
    name_room = max(6, avail - dw - 1)
    shown = name if len(name) <= name_room else "…" + name[-(name_room - 1):]
    return fit(prefix + shown + " " + hint, width)


def pane(s: Sample | None, host: str, w: int, nlines: int, now: float) -> list[str]:
    """One header line (all gauges + ssh latency) then nlines process lines."""
    if s is None:
        lines = [fit(f"{host}  等待采样…", w)]
        return lines + [""] * nlines
    loadpct = (s.load1 / s.cores * 100) if s.cores else 0.0
    diskpct = (s.du / s.dt * 100) if s.dt else 0.0
    # Severity (red) must come from a *live* sample only: a failed probe keeps
    # the last good numbers, and painting them red is what made a node look
    # permanently "满载" long after its load dropped.  Stale numbers are marked
    # with a leading ``~`` and never turn the row red.
    stale = "~" if s.err else ""
    state = ""
    if s.err:
        state = f" ERR {s.err}({max(0, now - s.stamp):.0f}s前)"
    elif loadpct >= 100:
        state = " 满载"
    elif diskpct >= 90:
        state = " 磁盘!"
    head = (f"{host} {s.cores}c L{stale}{s.load1:.1f}({loadpct:.0f}%) "
            f"M{fmt_kb(s.mem_avail)} D{stale}{diskpct:.0f}% T{s.tests} "
            f"ssh{s.latency:.2f}s{state}")
    lines = [fit(head, w)]
    for cpu, vsz, etime, name, detail in s.procs[:nlines]:
        lines.append(proc_line(cpu, vsz, etime, name, detail, w))
    while len(lines) < 1 + nlines:
        lines.append("")
    return lines[: 1 + nlines]


def pane_lines(h: int, cap: int = 0, rows: int = 2) -> int:
    """Process rows per pane that keep the whole frame inside `h` lines.

    Frame budget: top line (title+legend merged) + top rule (=2)
    + (header + N) * rows + (rows - 1) inter-row rules
    + bottom rule + footer (=rows + 2)
    => fixed = 2*rows + 3, and N = (h - fixed) // rows.
    """
    n = max(3, (h - (2 * rows + 3)) // rows)
    return min(n, cap) if cap > 0 else n


def render_grid(hosts, state, w, h, nlines, color, tick, interval) -> str:
    now = time.time()
    cols = 4
    rows = max(1, (len(hosts) + cols - 1) // cols)
    gutter = 1
    pane_w = max(24, (w - (cols - 1) * gutter) // cols)
    panes = []
    for i, host in enumerate(hosts):
        panes.append(pane(state.get(host), host, pane_w, nlines, now))

    title = (f"nodetop {time.strftime('%H:%M:%S')} {interval:g}s {nlines}/pane "
             f"q=quit p=pause +/-  |  L=负载(占核%) M=可用内存 D=磁盘% T=测试进程 "
             f"ssh=延迟")
    out = [fit(title, w), "-" * w]
    for r in range(rows):
        chunk = panes[r * cols:(r + 1) * cols]
        for line_i in range(1 + nlines):
            cells = [c[line_i] if line_i < len(c) else "" for c in chunk]
            if color:
                row = ("│" * gutter).join(paint_cell(cell, pane_w)
                                          for cell in cells)
            else:
                row = ("│" * gutter).join(dpad(cell, pane_w) for cell in cells)
            out.append(fit(row, w))
        if r < rows - 1:
            out.append("┼" * w)
    out.append("-" * w)
    out.append(fit("进程行：CPU% ｜ 虚存 ｜ 已运行 ｜ 进程名   "
                   "阈值：LOAD% ≥100% 红｜DISK% ≥90% 先清｜节点可多任务共占", w))
    out = out[:h]          # hard cap: never scroll the top rows off the screen
    # Fill to the full terminal height: a row left unpainted would keep whatever
    # the previous (possibly red) frame drew there.  Pad with spaces (not empty
    # strings) so the joined frame does not end in a newline — that extra LF on
    # an exactly-full screen scrolls the title line away every refresh.
    while len(out) < h:
        out.append(" " * w)
    text = "\n".join(out)
    if not color:
        return text
    painted = []
    # ``split("\n")`` (not ``splitlines()``) keeps the trailing blank rows that
    # pad the frame to the terminal height; dropping them left the bottom screen
    # row unpainted, so an old coloured line could survive there forever.
    for ln in text.split("\n"):
        if ln.startswith("nodetop") or ln.startswith("-") or ln.startswith("┼") \
                or ln.startswith("进程行"):
            painted.append(DIM + ln + OFF)
        else:
            painted.append(ln)
    return "\n".join(painted)


def render_list(hosts, state, w, nprocs, now) -> str:
    out = [f"nodetop {time.strftime('%H:%M:%S')}  (list)", "-" * min(w, 150)]
    for h in hosts:
        s = state.get(h)
        if s is None:
            out.append(f"{h}: 等待采样…")
            continue
        loadpct = (s.load1 / s.cores * 100) if s.cores else 0.0
        diskpct = (s.du / s.dt * 100) if s.dt else 0.0
        flag = f"  ERR {s.err}" if s.err else ""
        out.append(f"{h:<10} {s.cores:>3}c  L{s.load1:5.1f} ({loadpct:3.0f}%)  "
                   f"M{fmt_kb(s.mem_avail):>8}  D{diskpct:3.0f}%  T{s.tests:>3}  "
                   f"ssh {s.latency * 1000:4.0f}ms{flag}")
        for cpu, vsz, etime, name, detail in s.procs[:nprocs]:
            out.append(("           " + proc_line(cpu, vsz, etime, name, detail, w - 11)).rstrip())
    return "\n".join(out)


def read_key(timeout: float) -> str:
    """Return one key press ('' when none) without blocking."""
    if not sys.stdin.isatty():
        time.sleep(timeout)
        return ""
    r, _, _ = select.select([sys.stdin], [], [], timeout)
    if not r:
        return ""
    return sys.stdin.read(1)


def main() -> int:
    ap = argparse.ArgumentParser(description="tmux-like 2x4 pane view of the build nodes")
    ap.add_argument("--hosts", default=os.environ.get("DADAO_NODES", ""),
                    help="comma/space separated; default $DADAO_NODES or the eight known nodes")
    ap.add_argument("--repo", default=os.environ.get("DADAO_NODE_REPO", "/home/ubuntu/DADAO-v5"))
    ap.add_argument("--procs", type=int, default=0,
                    help="max processes per node; 0 (default) = fill the pane height")
    ap.add_argument("--interval", type=float, default=5.0)
    ap.add_argument("--timeout", type=float, default=6.0)
    ap.add_argument("--layout", choices=("grid", "list"), default="grid")
    ap.add_argument("--once", action="store_true", help="one plain list snapshot, then exit")
    ap.add_argument("--no-color", action="store_true")
    args = ap.parse_args()

    hosts = args.hosts.replace(",", " ").split() or DEFAULT_HOSTS
    color = sys.stdout.isatty() and not args.no_color
    state: dict[str, Sample] = {}

    def snapshot(nprocs: int) -> None:
        with concurrent.futures.ThreadPoolExecutor(max_workers=len(hosts)) as ex:
            futures = {ex.submit(probe, h, args.repo, max(1, nprocs), args.timeout): h
                       for h in hosts}
            for fut in concurrent.futures.as_completed(futures):
                h = futures[fut]
                new = fut.result()
                if new.err and h in state:
                    state[h].err = new.err
                else:
                    state[h] = new

    if args.once:
        w, h = shutil.get_terminal_size((150, 40))
        nlines = args.procs or 20
        snapshot(nlines)
        print(render_list(hosts, state, w, nlines, time.time()))
        return 0 if any(not s.err for s in state.values()) else 1

    pause = False
    tick = 0
    old_term = None
    if sys.stdin.isatty():
        import termios
        import tty
        old_term = termios.tcgetattr(sys.stdin.fileno())
        tty.setcbreak(sys.stdin.fileno())
    try:
        if color:
            sys.stdout.write("\033[?25l")
        while True:
            w, h = shutil.get_terminal_size((150, 44))
            rows = max(1, (len(hosts) + 3) // 4)
            nlines = pane_lines(h, args.procs, rows)
            if not pause:
                tick += 1
                snapshot(nlines)
            if args.layout == "grid":
                body = render_grid(hosts, state, w, h, nlines, color, tick, args.interval)
            else:
                body = render_list(hosts, state, w, nlines, time.time())
            sys.stdout.write("\033[H\033[J" + body)
            sys.stdout.flush()
            waited = 0.0
            while waited < max(0.2, args.interval):
                key = read_key(0.1)
                waited += 0.1
                if key in ("q", "Q", "\x1b"):
                    raise KeyboardInterrupt
                if key in ("p", "P"):
                    pause = not pause
                if key in ("+", "="):
                    args.interval = max(0.5, args.interval - 0.5)
                if key in ("-", "_"):
                    args.interval = min(60.0, args.interval + 0.5)
                if key:
                    break
    except KeyboardInterrupt:
        pass
    finally:
        if old_term is not None:
            import termios
            termios.tcsetattr(sys.stdin.fileno(), termios.TCSADRAIN, old_term)
        if color:
            sys.stdout.write("\033[?25h\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())

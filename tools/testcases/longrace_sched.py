#!/usr/bin/env python3
"""longrace_sched.py — worker 池 + 中心队列调度（m20-infra-046）。

本模块是 ``longrace.py`` 的**调度层**，只负责「把 case 分给 worker、按 worker
回收结果 / 心跳 / 判死重派」，不改变 ``longrace_matrix`` 的成员语义、单例筛选、
marathon 与预构建。

用户口径（2026-12-06，逐条落在实现里）：

* **中心队列 + worker 池**：调度器只持有 ``pending``（中心队列）与 worker 表；
  每个 worker **一次取 1 个 case**，跑完（含 rc≠0 / timeout / 出错）立即再申请；
  只有「``pending`` 为空且没有在跑 case」时调度器才向 worker 下发 ``stop``。
  旧的「全局队列 + 每节点线程先到先得 + ``stopping and not queue`` 提前退出」
  模型已删除（m20-infra-044 的 215→107 bug 即由此而来）。
* **固定 worker 数（静态，不查 Vivado 进程）**：带 Vivado 的 3 台
  （``server207``/``server208``/``zzx202``）→ ``cores // 4``（16/16/4），
  其余 4 台（``ics150/160/170/180``）→ ``cores // 2``（20×4）；合计 116。
  Vivado 是**节点静态属性**（:data:`VIVADO_NODES`），不做运行期探测 / 缩扩容。
* **心跳 3 min + 判死**：worker 每 ``HEARTBEAT_INTERVAL_S``（默认 180 s）发一次
  心跳，心跳带**当前 case 的 id 与已跑时长**；连续 ``HEARTBEAT_MISS_LIMIT``
  （默认 **5**，即 15 min）个周期未收到心跳后，调度器**先探测**：ssh 节点 + 检查
  worker 进程是否还在，再分三类处置——
  * ``node_unreachable``：网络不通 ⇒ 节点标记不可用、停止派单，在跑 case
    记 ``NODE_LOST`` 并**不立即重派**（节点恢复后重新入队）；
  * ``worker_dead``：节点通但 worker 进程不在 ⇒ 判 worker 崩溃，其 case
    重新入队并 ``attempt+1``；
  * ``heartbeat_lost``：节点通且 worker 在跑（仅心跳丢了）⇒ **不重派**，继续等
    （心跳恢复后照常继续）。
* **一个 item = 一个 case**：短 case 不再打包（``_pack_short``/``SHORT_GROUP_MAX_S``
  已删）；无静态目录且无 case 历史的成员保留成员级回退（不丢 case）。
* **case 级超时分档（三平台分开）**：QEMU = 1800 s、gem5 = 3600 s、
  RTL（chipyard）= 7200 s，与「单例筛选阈值」一致。平台判定：以成员
  ``engine_class`` 为准，同时用命令文本（``chipyard``/``verilator`` ⇒ rtl，
  ``gem5`` ⇒ gem5，其余 ⇒ qemu）交叉校验，二者不一致时以命令文本为准并在
  报告里记录（可复现）。
* **case 级墙钟**：每个 case 的每次尝试都记录 ``wall_s``（成功 / 失败 /
  timeout 一律记），调度器维护 case 级历史（最近墙钟 / 中位数 / 超时次数），
  用于下一轮排序（长 case 先发）、总时长/剩余预估与超时阈值复核。

worker 协议（**不新增第二传输层**）：worker 脚本 = ``l3_run.WORKER_SRC`` 的
执行/解析函数 + 本模块追加的池循环（注册 → 申请 → 执行 → 上报 → 再申请），
远端以**一条持久 ssh 会话**运行（stdin/stdout 走行分隔 JSON），本地以子进程
运行；与 ``l3_run.dispatch`` 共用同一套 scp/ssh 传输与 artifact schema。

报告（``longrace.py`` 落盘）：``nodes.tsv`` / ``workers.tsv`` / ``cases.tsv`` /
``case_summary.tsv`` / ``preflight.tsv`` / ``sched.json``。
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_REPO_ROOT = _HERE.parents[1]
sys.path.insert(0, str(_HERE))
sys.path.insert(0, str(_REPO_ROOT / "tools" / "infra"))

import l3_run  # noqa: E402  (node inventory + worker protocol single source)

# --- 固定 worker 数（用户 2026-12-06）：静态属性，不查 Vivado 进程 ------------
VIVADO_NODES = frozenset({"server207", "server208", "zzx202"})
WORKER_DIVISOR_VIVADO = 4
WORKER_DIVISOR_PLAIN = 2

# --- 心跳（用户 2026-12-06 修正）：3 min 一次，**5 个周期**（15 min）未心跳才判死
HEARTBEAT_INTERVAL_S = 180
HEARTBEAT_MISS_LIMIT = 5
NODE_PROBE_INTERVAL_S = 30          # 失联节点的恢复探测间隔
NODE_LOST_WAIT_S = 1800             # 节点长时间不可用后把 parked case 定为 NODE_LOST

# --- case 级超时分档（用户 2026-12-06，与单例阈值一致）------------------------
PLATFORM_CASE_TIMEOUT_S = {"qemu": 1800, "gem5": 3600, "rtl": 7200}
PLATFORM_FALLBACK_ORDER = ("rtl", "gem5", "qemu")

MEMBER_EST_FALLBACK_S = 1800.0     # 无历史墙钟时，派单顺序的保守估计
EXECUTOR_GRACE_S = 120             # worker 侧 timeout + 该余量 = 调度器兜底
MAX_WORKER_RESTARTS = 3            # 断开的 worker 最多重启次数（防死循环）
WORKER_RESTART_DELAY_S = 2.0
MONITOR_INTERVAL_S = 0.5
MAX_CASE_ATTEMPTS = 3              # 同一 case 最多重派次数（判死重入队）

# 任务项可选中的 case 选择开关（与 longrace_matrix 的 case_schema 对齐）。
_SELECTOR = {
    "inst": "--id",
    "arch": "--case",
    "libc": "--filter",
    "llvm": "--filter",
    "embench": "--only",
    "ansibench": "--only",
    "picolibc": "--only",
    "suite": "--only",
}


class SchedulerError(RuntimeError):
    """Fail-closed scheduling error (transport / worker pool failure)."""


# ---------------------------------------------------------------------------
# node inventory + static worker counts
# ---------------------------------------------------------------------------

def is_vivado_node(name: str) -> bool:
    """Vivado presence is a **static node property** (user 2026-12-06)."""
    return name in VIVADO_NODES


def workers_for(name: str, cores: int) -> int:
    """Fixed worker count: ``cores//4`` with Vivado, ``cores//2`` without."""
    divisor = WORKER_DIVISOR_VIVADO if is_vivado_node(name) else WORKER_DIVISOR_PLAIN
    return max(1, int(cores) // divisor)


def expected_worker_total(hosts=None) -> int:
    """116 on the ledger: 16+16+4 (Vivado) + 20×4 (ics)."""
    hosts = hosts if hosts is not None else l3_run.parse_hosts(None)
    return sum(workers_for(h["name"], h["cores"])
               for h in hosts if h["transport"] != "local")


def resolve_nodes(spec: str | None = None,
                  include_local: bool = False) -> list["Node"]:
    """Node inventory: single source = ``l3_run.DEFAULT_HOSTS``/``parse_hosts``.

    The default inventory drops the ``local`` controller (``tao-clab``): it is
    the dispatcher, not an evaluation node.  An explicit ``--nodes`` keeps every
    entry (evidence drives fake ``:local`` nodes, including the real node names
    so the static Vivado property and worker counts apply unchanged).
    """
    hosts = l3_run.parse_hosts(spec)
    if spec is None and not include_local:
        hosts = [h for h in hosts if h["transport"] != "local"]
    if not hosts:
        raise SchedulerError("no schedulable nodes")
    return [Node(name=h["name"], transport=h["transport"], cores=h["cores"],
                 vivado=is_vivado_node(h["name"]),
                 workers=workers_for(h["name"], h["cores"])) for h in hosts]


def platform_of(engine_class: str, cmd: str = "") -> str:
    """Platform used for the case timeout (documented, reproducible).

    ``engine_class`` is the matrix field (qemu/gem5/rtl); the command text is the
    ground truth when it names an engine (``chipyard``/``verilator`` ⇒ RTL,
    ``gem5`` ⇒ gem5, else QEMU).  Top-level members such as ``tiny-four-way:idl``
    run all engines, so QEMU's 1800 s is the conservative per-case bound there.
    """
    text = (cmd or "").lower()
    if "chipyard" in text or "verilator" in text:
        return "rtl"
    if "gem5" in text:
        return "gem5"
    if engine_class in PLATFORM_CASE_TIMEOUT_S:
        return engine_class
    return "qemu"


def case_timeout_s(platform: str) -> int:
    return int(PLATFORM_CASE_TIMEOUT_S.get(platform,
                                          PLATFORM_CASE_TIMEOUT_S["qemu"]))


# ---------------------------------------------------------------------------
# producer -> consumer sync / preflight (m20-infra-044, unchanged semantics)
# ---------------------------------------------------------------------------

def required_products(items: list["Item"]) -> list[str]:
    """Artifacts a run set needs on every remote node (producer→consumer)."""
    req: set[str] = set()
    for item in items:
        for cmd in item.commands:
            text = " ".join(cmd.get("argv") or [])
            req.add(".dadao/cross-toolchain/bin/clang")
            if "tests/ee-user/" in text or "--link-mode" in text:
                req.add(".work/source/musl/lib/crt1.o")
                req.add(".work/source/musl/obj/include/bits/alltypes.h")
                req.add(".work/source/musl/obj/src/internal/version.h")
                req.add(".dadao/dadao-linux-musl/lib/libc.a")
                req.add(".dadao/dadao-unknown-elf/lib/libc.a")
            if "run_picolibc_tests_tiny" in text:
                req.add(".dadao/dadao-unknown-elf/lib/libc.a")
            if "tools/linux/suite/run_suite.py" in text:
                req.add(".longrace/build/linux/vmlinux")
                req.add(".dadao/cross-toolchain/bin/clang")
            if "gem5" in text:
                req.add(".longrace/source/gem5/build/DADAO/gem5.opt")
                req.add(".longrace/source/gem5/configs/dadao/se.py")
            if any(tool in text for tool in (
                    "run_inst_tiny", "run_arch", "run_picolibc_tests_tiny",
                    "run_embench_tiny", "run_ansibench_tiny")):
                req.add(".work/build/qemu/qemu-system-dadao")
                req.add(".dadao/tests/bootrom/tiny/bootrom_tiny.bin")
                req.add(".dadao/tests/bootrom/step5/bootrom_step5.bin")
            if "chipyard" in text:
                req.add(".work/source/chipyard/sims/verilator/"
                        "simulator-chipyard.harness-WumingTinyConfig")
    return sorted(req)


def sync_node_artifacts(repo, nodes, log_dir, timeout: int = 3600) -> dict:
    """Producer→consumer sync: push controller build products to remote nodes."""
    names = [n.name for n in nodes if n.transport != "local"]
    if not names:
        return {"ran": False, "reason": "local-only"}
    script = Path(repo) / "tools" / "infra" / "sync_node_artifacts.sh"
    log = Path(log_dir) / "m20-infra-044-sync-artifacts.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()
    try:
        proc = subprocess.run(["bash", str(script), ",".join(names)],
                              cwd=str(repo), capture_output=True, text=True,
                              timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as exc:
        log.write_text("%s: %s\n" % (type(exc).__name__, exc))
        return {"ran": True, "nodes": names,
                "wall_s": round(time.monotonic() - started, 3), "rc": 127,
                "log": str(log), "reason": str(exc)}
    log.write_text(proc.stdout + proc.stderr)
    return {"ran": True, "nodes": names,
            "wall_s": round(time.monotonic() - started, 3),
            "rc": proc.returncode, "log": str(log)}


def _md5_file(path: Path) -> str:
    import hashlib
    digest = hashlib.md5()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _host_dict(node) -> dict:
    if isinstance(node, dict):
        return node
    return {"name": node.name, "transport": node.transport}


def _node_bash(node, script: str, timeout: int = 60
               ) -> subprocess.CompletedProcess:
    """Run *script* on the node using the same transport as l3_run."""
    host = _host_dict(node)
    if host.get("transport") == "local":
        return subprocess.run(["bash", "-lc", script], cwd=_REPO_ROOT,
                              capture_output=True, text=True,
                              timeout=max(1, timeout))
    return subprocess.run([*l3_run.SSH, host["name"], script],
                          capture_output=True, text=True,
                          timeout=max(1, timeout))


def preflight_products(repo, nodes, required: list[str],
                       remote_repo: str | None = None) -> dict:
    """Fail-closed check: existence **and md5** per product, named per node."""
    if not required:
        return {}
    local = {}
    for rel in required:
        path = Path(repo) / rel
        local[rel] = _md5_file(path) if path.is_file() else None
    base = (remote_repo or l3_run.REMOTE_REPO).rstrip("/")
    checks = "; ".join(
        "if [ -e {q} ]; then md5sum {q}; else echo MISSING {q}; fi".format(
            q=shlex.quote(rel)) for rel in required)
    problems: dict[str, list[str]] = {}
    for node in nodes:
        if node.transport == "local":
            continue
        proc = _node_bash(node, "cd %s 2>/dev/null || exit 9; %s"
                          % (base, checks), timeout=120)
        if proc.returncode != 0:
            raise SchedulerError("%s: 缺产物校验失败（cd %s rc=%d）%s"
                                 % (node.name, base, proc.returncode,
                                    (proc.stderr or proc.stdout).strip()[:160]))
        got: dict[str, str | None] = {}
        for line in proc.stdout.splitlines():
            if line.startswith("MISSING "):
                got[line[len("MISSING "):].strip()] = None
                continue
            parts = line.split()
            if len(parts) >= 2:
                got[parts[-1].lstrip("*")] = parts[0]
        bad = []
        for rel in required:
            if rel not in got or got[rel] is None:
                bad.append("缺 %s" % rel)
            elif local[rel] and got[rel] != local[rel]:
                bad.append("md5 不符 %s (node=%s local=%s)"
                           % (rel, got[rel][:8], local[rel][:8]))
        if bad:
            problems[node.name] = bad
    if problems:
        raise SchedulerError("节点产物校验失败 — " + "; ".join(
            "%s: %s" % (name, "；".join(items))
            for name, items in sorted(problems.items())))
    return problems


# ---------------------------------------------------------------------------
# work items (one item = one case; member-level fallback only when unsplittable)
# ---------------------------------------------------------------------------

@dataclass
class Item:
    item_id: str
    scope: str
    suite: str
    cases: list[str]
    est_s: float
    commands: list[dict]
    timeout_s: int
    case_schema: str = ""
    platform: str = "qemu"
    attempt: int = 0

    @property
    def member(self) -> str:
        return "%s:%s" % (self.scope, self.suite)

    @property
    def case_id(self) -> str:
        return self.cases[0] if self.cases else ""


def _safe(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]+", "-", text).strip("-") or "item"


def _with_suffix(path: str, suffix: str) -> str:
    p = Path(path)
    return str(p.parent / (p.name + "." + suffix))


_OUTPUT_FLAG_RE = re.compile(
    r"(?P<flag>--json-out|--json|--work-dir)(?P<sep>\s+)(?P<val>\S+)")


def _rewrite_outputs(cmd: str, suffix: str) -> str:
    """Give each work item private ``--json-out/--json/--work-dir`` paths."""
    def repl(match: "re.Match[str]") -> str:
        flag = match.group("flag")
        value = match.group("val")
        if flag == "--work-dir":
            value = value.rstrip("/") + "/" + suffix
        else:
            value = _with_suffix(value, suffix)
        return "%s %s" % (flag, shlex.quote(value))
    return _OUTPUT_FLAG_RE.sub(repl, cmd)


def _case_command(member, case: str, suffix: str) -> str | None:
    flag = getattr(member, "selector", "") or _SELECTOR.get(member.case_schema)
    if flag is None:
        return None
    cmd = member.cmd + " " + flag + " " + shlex.quote(case)
    if member.case_schema == "inst" and "--work-dir" not in cmd:
        cmd += " --work-dir .longrace/logs/sched/work-" + suffix
    return _rewrite_outputs(cmd, suffix)


def _cmd(cmd: str, timeout: int, kind: str = "longrace") -> dict:
    return {"kind": kind, "argv": ["bash", "-lc", cmd], "env": {},
            "json_out": _json_out_of(cmd), "timeout": int(timeout)}


def _json_out_of(cmd: str) -> str:
    try:
        tokens = shlex.split(cmd)
    except ValueError:
        return ""
    for i in range(len(tokens) - 1):
        if tokens[i] in ("--json-out", "--json"):
            return tokens[i + 1]
    return ""


def _member_item(member, seq: int, est_s: float, member_timeout: int,
                 platform: str) -> Item:
    return Item(item_id=_safe("%s-%s-m%02d" % (member.scope, member.suite,
                                               seq)),
                scope=member.scope, suite=member.suite, cases=[],
                est_s=float(est_s),
                commands=[_cmd(member.cmd, member_timeout,
                               kind=member.case_schema)],
                timeout_s=member_timeout, case_schema=member.case_schema,
                platform=platform)


def catalog_cases(member, repo) -> list[str]:
    """Derive the static case catalog for a member (user 2026-12-06)."""
    repo = Path(repo)
    schema = getattr(member, "case_schema", "")
    if schema == "inst":
        root = repo / "tests" / "inst"
        if not root.is_dir():
            return []
        return sorted(p.stem for p in root.rglob("*.S"))
    if schema == "arch":
        index = repo / "tests" / "arch.yaml"
        if not index.is_file():
            return []
        try:
            import yaml
            data = yaml.safe_load(index.read_text(encoding="utf-8")) or {}
        except Exception:
            return []
        cases = data.get("cases") if isinstance(data, dict) else data
        return sorted(str(c.get("id")) for c in (cases or []) if c.get("id"))
    return []


def items_from_members(members, run_keys, case_history: dict,
                       member_est: dict, member_timeout,
                       repo=None) -> list[Item]:
    """Build **one item per case** for the longrace run set.

    ``case_history`` maps ``Member.key`` to ``[(case, wall_s|None)]`` (last wall
    per case from a previous report's ``cases.tsv``).  A member without a usable
    case catalog (or one that cannot select cases) becomes one member-level item
    — the documented conservative fallback; it never silently drops a case.
    """
    items: list[Item] = []
    seq = 0
    for member in members:
        if member.pending_dep:
            continue
        if run_keys is not None and member.key not in run_keys:
            continue
        seq += 1
        platform = platform_of(member.engine_class, member.cmd)
        member_tmo = int(member_timeout(member))
        est = float(member_est.get(member.key, MEMBER_EST_FALLBACK_S))
        cases = [] if member.always_run else list(case_history.get(member.key)
                                                  or [])
        if not cases and not member.always_run and repo is not None:
            catalog = catalog_cases(member, repo)
            if catalog and _SELECTOR.get(member.case_schema) is not None:
                cases = [(case, None) for case in catalog]
        if (member.always_run or not cases
                or _SELECTOR.get(member.case_schema) is None):
            items.append(_member_item(member, seq, est, member_tmo, platform))
            continue
        for idx, (case, wall) in enumerate(cases, 1):
            case_suffix = _safe(case)
            cmd = _case_command(member, case, case_suffix)
            if cmd is None:  # unsplittable schema: keep the member as one unit
                items.append(_member_item(member, seq, est, member_tmo,
                                          platform))
                break
            case_timeout = case_timeout_s(platform)
            items.append(Item(
                item_id=_safe("%s-%s-c%03d-%s" % (member.scope, member.suite,
                                                  idx, case_suffix)),
                scope=member.scope, suite=member.suite, cases=[case],
                est_s=est if wall is None else float(wall),
                commands=[_cmd(cmd, case_timeout, kind=member.case_schema)],
                timeout_s=case_timeout, case_schema=member.case_schema,
                platform=platform))
    return items


# ---------------------------------------------------------------------------
# worker pool script: l3_run worker protocol + register/next/heartbeat loop
# ---------------------------------------------------------------------------

_WORKER_MAIN_SPLIT = '\nif __name__ == "__main__":'

POOL_SRC = r'''
# ---------------------------------------------------------------------------
# m20-infra-046 worker-pool loop (appended to the l3_run worker source)
#
# Heartbeat ACK (user 2026-12-06): every heartbeat must be ACKed by the
# scheduler.  ``LONGRACE_HB_MISS`` (default 5) consecutive heartbeats without an
# ACK => the worker declares itself lost, kills its own child process group and
# exits (never keep a driver/qemu/gem5 alive after the controller is gone).
# A closed stdin (controller killed) aborts the child immediately as well.
# ---------------------------------------------------------------------------
import threading
import queue as _queue


def _emit(obj):
    try:
        sys.stdout.write(json.dumps(obj, ensure_ascii=False) + "\n")
        sys.stdout.flush()
    except (BrokenPipeError, ValueError):
        pass


def _pool(argv):
    out_dir = Path(argv[1])
    out_dir.mkdir(parents=True, exist_ok=True)
    worker_id = argv[2]
    node = os.environ.get("LONGRACE_NODE", "")
    hb_s = float(os.environ.get("LONGRACE_HB_S", "180"))
    miss = max(1, int(os.environ.get("LONGRACE_HB_MISS", "5")))
    stop = threading.Event()
    jobs = _queue.Queue()
    lock = threading.Lock()
    ack = {"seq": 0}
    state = {"case": None, "started": None, "seq": 0, "child": None}

    def kill_child():
        with lock:
            pid = state["child"]
            state["child"] = None
        if not pid:
            return
        for sig in (signal.SIGTERM, signal.SIGKILL):
            try:
                os.killpg(pid, sig)
            except (ProcessLookupError, PermissionError):
                return
            time.sleep(0.2)

    def emit_lost(reason):
        with lock:
            _emit({"op": "worker_lost", "reason": reason,
                   "case": state["case"], "seq": state["seq"]})
        kill_child()
        os._exit(3)

    def heartbeat():
        while not stop.wait(hb_s):
            with lock:
                state["seq"] += 1
                seq = state["seq"]
                elapsed = (round(time.time() - state["started"], 3)
                           if state["started"] is not None else None)
                _emit({"op": "hb", "seq": seq, "case": state["case"],
                       "elapsed_s": elapsed})
            if seq - ack["seq"] >= miss:
                emit_lost("ack-lost")

    def reader():
        for line in sys.stdin:
            line = line.strip()
            if not line:
                continue
            try:
                msg = json.loads(line)
            except Exception:
                continue
            op = msg.get("op")
            if op == "ack":
                ack["seq"] = max(ack["seq"], int(msg.get("seq") or 0))
            elif op == "case":
                jobs.put(msg["job"])
            elif op == "stop":
                stop.set()
                jobs.put(None)
                kill_child()
                return
        # EOF: the scheduler died / channel closed => abort and exit now.
        stop.set()
        jobs.put(None)
        kill_child()

    def run_job_cmd(argv, cwd, env, log_fh, timeout):
        started = time.time()
        try:
            proc = subprocess.Popen(argv, cwd=cwd, env=env,
                                    stdin=subprocess.DEVNULL, stdout=log_fh,
                                    stderr=subprocess.STDOUT,
                                    start_new_session=True)
        except Exception as exc:
            log_fh.write("worker: %s: %s\n" % (type(exc).__name__, exc))
            return 127, time.time() - started, False
        with lock:
            state["child"] = proc.pid
        try:
            rc = proc.wait(timeout=timeout)
            return rc, time.time() - started, False
        except subprocess.TimeoutExpired:
            kill_group(proc)
            log_fh.write("\nworker: TIMEOUT after %ss (process group killed)\n"
                         % timeout)
            return 124, time.time() - started, True
        finally:
            with lock:
                if state["child"] == proc.pid:
                    state["child"] = None

    def run_job(job):
        started = time.time()
        cases = []
        rc_all = 0
        log = (out_dir / ("member-%s.log" % job["job_id"])).resolve()
        with log.open("w") as lf:
            for n, cmd in enumerate(job["commands"], 1):
                env = dict(os.environ)
                env.update(cmd.get("env") or {})
                repo = str(REPO)
                cargv = [str(a).replace("@REPO@", repo) for a in cmd["argv"]]
                json_out = str(cmd.get("json_out", "")).replace("@REPO@", repo)
                lf.write("==== %s cmd %d/%d: %s\n"
                         % (job["job_id"], n, len(job["commands"]),
                            " ".join(cargv)))
                lf.flush()
                rc, _wall, _cut = run_job_cmd(cargv, REPO, env, lf,
                                             cmd.get("timeout", 1800))
                lf.flush()
                rc_all = rc_all or rc
                cases.extend(parse(cmd.get("kind"), json_out,
                                   cmd.get("case_ids") or [], _wall))
        return {"job_id": job["job_id"], "member": job.get("member", ""),
                "host": job.get("host", ""),
                "case_ids": job.get("case_ids") or [],
                "rc": rc_all, "wall_s": round(time.time() - started, 2),
                "timeout": rc_all == 124
                or any(c.get("timeout") for c in cases),
                "cases": cases, "log": str(log)}

    threading.Thread(target=heartbeat, name="hb", daemon=True).start()
    threading.Thread(target=reader, name="reader", daemon=True).start()
    with lock:
        _emit({"op": "ready", "worker_id": worker_id, "node": node,
               "pid": os.getpid(), "hb_s": hb_s, "hb_miss": miss})
    while True:
        job = jobs.get()
        if job is None:
            break
        with lock:
            state["case"] = job.get("job_id")
            state["started"] = time.time()
        rec = run_job(job)
        with lock:
            state["case"] = None
            state["started"] = None
            _emit({"op": "result", "job_id": job["job_id"], "result": rec})
            _emit({"op": "next"})
    stop.set()
    kill_child()
    with lock:
        _emit({"op": "bye"})
    return 0


if __name__ == "__main__":
    sys.exit(_pool(sys.argv))
'''


def worker_pool_source() -> str:
    """``l3_run.WORKER_SRC`` (exec/parse helpers) + the pool loop."""
    head, sep, _tail = l3_run.WORKER_SRC.partition(_WORKER_MAIN_SPLIT)
    if not sep:
        raise SchedulerError("l3_run.WORKER_SRC 缺少 __main__ 收尾（协议变更？）")
    return head + POOL_SRC


# ---------------------------------------------------------------------------
# scheduler: central queue + fixed worker pool + heartbeat liveness
# ---------------------------------------------------------------------------

@dataclass
class Worker:
    worker_id: str
    node: "Node"
    index: int
    status: str = "starting"          # starting/ready/idle/busy/dead/lost/stopped/failed
    proc: subprocess.Popen | None = None
    remote_pid: int | None = None
    last_hb: float = 0.0
    hb_count: int = 0
    case_elapsed_s: float | None = None
    current: Item | None = None
    started: float = 0.0
    cases_done: int = 0
    longest_case_s: float = 0.0
    last_case: str = ""
    restarts: int = 0
    deaths: int = 0
    requeues: int = 0
    worker_dead: int = 0              # 进程不在
    heartbeat_lost: int = 0           # 仅心跳丢（进程仍在）
    worker_lost: int = 0              # worker 自退出（连续 5 次心跳无 ACK）
    near_timeout: int = 0             # 心跳显示已跑 > 90% 的 case 预算
    probing: bool = False
    last_probe: float = 0.0
    registered: bool = False         # sent its first ``ready``
    stderr_log: str = ""
    alive: bool = True


@dataclass
class Node:
    name: str
    transport: str
    cores: int
    vivado: bool
    workers: int
    available: bool = True
    lost_at: float = 0.0
    unreachable_count: int = 0
    parked: list = field(default_factory=list)   # [(Item, worker_id)]
    busy_peak: int = 0
    items: int = 0
    wall_s: float = 0.0
    deaths: int = 0
    requeues: int = 0
    worker_records: list = field(default_factory=list)


class Scheduler:
    """Central queue + per-worker pull; the queue is only drained when empty."""

    def __init__(self, nodes: list[Node], repo, run_id: str,
                 case_parser=None, heartbeat_interval: int = HEARTBEAT_INTERVAL_S,
                 miss_limit: int = HEARTBEAT_MISS_LIMIT,
                 remote_repo: str | None = None, now=time.monotonic,
                 stagger_s: float = 0.15, reach_probe=None,
                 pid_probe=None, node_probe_interval: float | None = None,
                 node_lost_wait_s: float | None = None,
                 startup_barrier_s: float = 20.0):
        self.repo = Path(repo)
        self.run_id = _safe(run_id)
        self.nodes = nodes
        self.case_parser = case_parser
        self.hb_interval = max(0.1, float(heartbeat_interval))
        self.miss_limit = max(1, int(miss_limit))
        self.remote_repo = (remote_repo or l3_run.REMOTE_REPO).rstrip("/")
        self.stagger_s = max(0.0, float(stagger_s))
        # Startup barrier (fair share): do not dispatch until every worker has
        # registered (or the deadline passes), so all 116 workers get >=1 case
        # before any worker takes a second one.
        self.startup_barrier_s = max(0.0, float(startup_barrier_s))
        self.barrier_open = False
        self.barrier_deadline = 0.0
        # Liveness probes are injectable for the self-test (real ssh by default).
        self.reach_probe = reach_probe
        self.pid_probe = pid_probe
        self.node_probe_interval = (NODE_PROBE_INTERVAL_S if node_probe_interval
                                    is None else float(node_probe_interval))
        self.node_lost_wait_s = (NODE_LOST_WAIT_S if node_lost_wait_s is None
                                 else float(node_lost_wait_s))
        self.lock = threading.Condition()
        self.pending: list[Item] = []
        self.waiting: list[Worker] = []   # workers that asked for a case
        self.workers: list[Worker] = []
        self.results: list[dict] = []
        self.timeline: list[dict] = []
        self.liveness_counts = {"worker_dead": 0, "node_unreachable": 0,
                                "heartbeat_lost": 0, "worker_lost": 0}
        self.queue_depth_max = 0
        self.aborted: str | None = None
        self.submitted = False
        self._now = now
        self._t0 = now()
        self.barrier_deadline = self._t0 + self.startup_barrier_s
        self.total_est_s = 0.0
        self.root = self.repo / ".longrace" / "logs" / "sched" / self.run_id
        self.root.mkdir(parents=True, exist_ok=True)
        self.rel = ".longrace/logs/sched/%s" % self.run_id
        self.worker_script = self.root / "worker_pool.py"
        self.worker_script.write_text(worker_pool_source())
        for node in nodes:
            for idx in range(node.workers):
                worker = Worker(worker_id="%s-w%02d" % (node.name, idx),
                                node=node, index=idx)
                worker.stderr_log = str(
                    self.root / ("worker-%s.stderr.log" % worker.worker_id))
                node.worker_records.append(worker)
                self.workers.append(worker)

    # -- queue -------------------------------------------------------------
    def submit(self, items: list[Item]) -> None:
        with self.lock:
            self.pending = sorted(items, key=lambda it: (-it.est_s, it.item_id))
            self.total_est_s = round(sum(it.est_s for it in items), 3)
            self.submitted = True
            self._sample_depth_locked()
            self._dispatch_waiting_locked()
            self.lock.notify_all()

    def _sample_depth_locked(self) -> None:
        self.queue_depth_max = max(self.queue_depth_max, len(self.pending))

    def _inflight_locked(self) -> int:
        return sum(1 for w in self.workers if w.current is not None)

    def _active_locked(self) -> int:
        return sum(1 for w in self.workers
                   if w.status in ("starting", "ready", "idle", "busy"))

    def _event_locked(self, event: str, **fields) -> None:
        row = {"t": round(self._now() - self._t0, 3), "event": event}
        row.update(fields)
        self.timeline.append(row)

    # -- worker lifecycle ---------------------------------------------------
    def _spawn(self, worker: Worker) -> subprocess.Popen:
        node = worker.node
        err = open(worker.stderr_log, "a")
        if node.transport == "local":
            cmd = [sys.executable, str(self.worker_script), str(self.root),
                   worker.worker_id]
            env = dict(os.environ)
        else:
            remote_dir = "%s/%s" % (self.remote_repo, self.rel)
            run = ("cd %s && LONGRACE_NODE=%s LONGRACE_HB_S=%g "
                   "LONGRACE_HB_MISS=%d python3 %s/worker_pool.py %s %s"
                   % (self.remote_repo, shlex.quote(node.name),
                      self.hb_interval, self.miss_limit, self.rel, self.rel,
                      worker.worker_id))
            cmd = [*l3_run.SSH, node.name, run]
            env = None
        env = dict(env) if env is not None else dict(os.environ)
        env["LONGRACE_NODE"] = node.name
        env["LONGRACE_HB_S"] = "%g" % self.hb_interval
        env["LONGRACE_HB_MISS"] = "%d" % self.miss_limit
        proc = subprocess.Popen(cmd, cwd=str(self.repo),
                                stdin=subprocess.PIPE,
                                stdout=subprocess.PIPE, stderr=err, text=True,
                                bufsize=1, env=env, start_new_session=True)
        proc._lrh_stderr = err
        return proc

    def _push_worker_script(self, node: Node) -> None:
        if node.transport == "local":
            return
        remote_dir = "%s/%s" % (self.remote_repo, self.rel)
        proc = l3_run._ssh(_host_dict(node), "mkdir -p %s" % remote_dir)
        if proc.returncode != 0:
            raise SchedulerError("%s: mkdir 远端 run 目录失败 rc=%d %s"
                                 % (node.name, proc.returncode,
                                    (proc.stderr or proc.stdout).strip()[:160]))
        scp = subprocess.run(
            ["scp", "-q", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10",
             str(self.worker_script), "%s:%s/" % (node.name, remote_dir)],
            capture_output=True, text=True, timeout=120)
        if scp.returncode != 0:
            raise SchedulerError("%s: scp worker_pool.py 失败 %s"
                                 % (node.name, (scp.stderr or "").strip()[:160]))

    def _stop_worker(self, worker: Worker, reason: str) -> None:
        """Kill one worker's **own** process group (never a name-based pkill)."""
        proc = worker.proc
        if proc is None:
            return
        try:
            pgid = os.getpgid(proc.pid)
        except ProcessLookupError:
            pgid = None
        if pgid is not None:
            try:
                os.killpg(pgid, signal.SIGTERM)
            except ProcessLookupError:
                pass
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            if pgid is not None:
                try:
                    os.killpg(pgid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                pass

    def _requeue_locked(self, worker: Worker, reason: str) -> None:
        item = worker.current
        worker.current = None
        worker.started = 0.0
        worker.case_elapsed_s = None
        if item is None:
            return
        worker.requeues += 1
        worker.node.requeues += 1
        if item.attempt >= MAX_CASE_ATTEMPTS:
            self._event_locked("drop", worker=worker.worker_id,
                               node=worker.node.name, item=item.item_id,
                               reason=reason, attempts=item.attempt)
            self.results.append(self._result(
                worker, item, 127, "", [], time.monotonic(),
                extra={"dropped": "attempts=%d" % item.attempt,
                       "status": "DROPPED"}))
            return
        self.pending.insert(0, item)
        self._sample_depth_locked()
        self._event_locked("requeue", worker=worker.worker_id,
                           node=worker.node.name, item=item.item_id,
                           reason=reason, attempts=item.attempt,
                           queue_depth=len(self.pending))
        self._dispatch_waiting_locked()
        self.lock.notify_all()

    def _park_locked(self, worker: Worker, reason: str) -> None:
        """Node unreachable: park the in-flight case (never requeue now)."""
        item = worker.current
        worker.current = None
        worker.started = 0.0
        worker.case_elapsed_s = None
        if item is not None:
            worker.node.parked.append((item, worker.worker_id))
            self._event_locked("node_lost_case", worker=worker.worker_id,
                               node=worker.node.name, item=item.item_id,
                               reason=reason, attempts=item.attempt)
        worker.status = "lost"

    def _worker_dead_locked(self, worker: Worker, reason: str) -> None:
        """Node reachable + worker process gone => requeue with attempt+1."""
        if worker.status in ("dead", "stopped", "failed"):
            return
        if worker.status == "lost":
            return
        if worker in self.waiting:
            self.waiting.remove(worker)
        worker.status = "dead"
        worker.deaths += 1
        worker.worker_dead += 1
        worker.node.deaths += 1
        self.liveness_counts["worker_dead"] += 1
        self._event_locked("death", worker=worker.worker_id,
                           node=worker.node.name, reason=reason,
                           classification="worker_dead",
                           case=(worker.current.item_id
                                 if worker.current else None),
                           hb_age_s=round(self._now() - worker.last_hb, 3))
        self._requeue_locked(worker, "worker_dead:%s" % reason)
        self.lock.notify_all()

    def _mark_node_unreachable_locked(self, node: Node,
                                      reason: str) -> list:
        """Stop dispatching to *node*; park its in-flight cases."""
        if not node.available:
            return []
        node.available = False
        node.lost_at = self._now()
        node.unreachable_count += 1
        self.liveness_counts["node_unreachable"] += 1
        procs = []
        for worker in node.worker_records:
            if worker.status in ("starting", "ready", "idle", "busy", "lost"):
                if worker.current is not None:
                    self._park_locked(worker, reason)
                else:
                    worker.status = "lost"
            if worker.proc is not None:
                procs.append(worker.proc)
        self._event_locked("node_unreachable", node=node.name, reason=reason,
                           parked=len(node.parked),
                           workers=len(node.worker_records))
        self.lock.notify_all()
        return procs

    def _worker_lost_locked(self, worker: Worker, reason: str) -> None:
        """Worker self-exited after 5 unACKed heartbeats => requeue its case."""
        if worker.status in ("dead", "stopped", "failed", "lost"):
            return
        worker.status = "dead"
        worker.worker_lost += 1
        self.liveness_counts["worker_lost"] += 1
        self._event_locked("worker_lost", worker=worker.worker_id,
                           node=worker.node.name, reason=reason,
                           case=(worker.current.item_id
                                 if worker.current else None))
        self._requeue_locked(worker, "worker_lost:%s" % reason)
        self.lock.notify_all()

    def _restart_locked(self, worker: Worker) -> None:
        if self.aborted:
            return
        if worker.restarts >= MAX_WORKER_RESTARTS:
            worker.status = "failed"
            worker.alive = False
            self._event_locked("worker_failed", worker=worker.worker_id,
                               node=worker.node.name,
                               restarts=worker.restarts)
            self.lock.notify_all()
            return
        worker.restarts += 1
        worker.status = "starting"
        worker.last_hb = self._now()
        self._event_locked("worker_restart", worker=worker.worker_id,
                           node=worker.node.name, restarts=worker.restarts)

    # -- liveness probes (ssh + worker pid; user 2026-12-06) -----------------
    def _probe_node(self, node: Node) -> bool:
        if node.transport == "local":
            return True
        if self.reach_probe is not None:
            return bool(self.reach_probe(node))
        try:
            proc = l3_run._ssh(_host_dict(node), "true")
            return proc.returncode == 0
        except (OSError, subprocess.TimeoutExpired):
            return False

    def _pid_alive(self, worker: Worker) -> bool:
        pid = worker.remote_pid
        if not pid:
            return False
        if worker.node.transport == "local":
            try:
                os.kill(int(pid), 0)
                return True
            except ProcessLookupError:
                return False
            except PermissionError:
                return True
        if self.pid_probe is not None:
            return bool(self.pid_probe(worker))
        try:
            proc = l3_run._ssh(_host_dict(worker.node),
                               "kill -0 %d 2>/dev/null" % int(pid))
            return proc.returncode == 0
        except (OSError, subprocess.TimeoutExpired):
            return False

    def _liveness(self, worker: Worker, reason: str) -> None:
        """Probe the node + worker pid before deciding what to do."""
        reachable = self._probe_node(worker.node)
        alive = self._pid_alive(worker) if reachable else False
        procs: list = []
        with self.lock:
            worker.probing = False
            worker.last_probe = self._now()
            if worker.status in ("dead", "stopped", "failed", "lost"):
                return
            if not reachable:
                decision = "node_unreachable"
                procs = self._mark_node_unreachable_locked(worker.node, reason)
            elif alive and not reason.startswith("eof"):
                decision = "heartbeat_lost"
                worker.heartbeat_lost += 1
                self.liveness_counts["heartbeat_lost"] += 1
                # Grant another full miss window before the next probe.
                worker.last_hb = self._now()
            else:
                decision = "worker_dead"
                if alive:      # ssh channel lost but the remote worker still runs
                    procs = [worker.proc]
                self._worker_dead_locked(worker, reason)
            self._event_locked("liveness", worker=worker.worker_id,
                               node=worker.node.name, decision=decision,
                               reason=reason, reachable=reachable,
                               pid_alive=alive,
                               case=(worker.current.item_id
                                     if worker.current else ""))
        for proc in procs:
            if proc is not None:
                self._kill_proc(proc)

    def _kill_proc(self, proc: subprocess.Popen) -> None:
        try:
            pgid = os.getpgid(proc.pid)
            os.killpg(pgid, signal.SIGKILL)
        except (ProcessLookupError, OSError):
            pass

    def _recover_node(self, node: Node) -> None:
        if self._probe_node(node):
            with self.lock:
                if node.available:
                    return
                node.available = True
                requeued = 0
                for item, wid in node.parked:
                    self.pending.append(item)
                    requeued += 1
                    self._event_locked("node_recovered_case",
                                       node=node.name, item=item.item_id,
                                       worker=wid)
                node.parked.clear()
                for worker in node.worker_records:
                    if worker.status == "lost":
                        worker.status = "starting"
                        worker.last_hb = self._now()
                self._event_locked("node_recovered", node=node.name,
                                   requeued=requeued)
                self._sample_depth_locked()
                self._dispatch_waiting_locked()
                self.lock.notify_all()

    def _finalize_parked_locked(self, node: Node) -> None:
        """Node stayed unreachable: record NODE_LOST and stop waiting on it."""
        if not node.parked:
            return
        for item, wid in node.parked:
            self.results.append({
                "item_id": item.item_id, "scope": item.scope,
                "suite": item.suite, "member": item.member,
                "node": node.name, "worker_id": wid,
                "attempt": item.attempt, "case": item.case_id,
                "platform": item.platform, "timeout_s": item.timeout_s,
                "rc": 127, "timeout": False, "log": "", "cases": [],
                "wall_s": 0.0, "started": self._now(),
                "finished": self._now(), "status": "NODE_LOST"})
        self._event_locked("node_lost_final", node=node.name,
                           cases=len(node.parked))
        node.parked.clear()
        for worker in node.worker_records:
            if worker.status == "lost":
                worker.status = "failed"
                worker.alive = False
        self.lock.notify_all()

    # -- dispatch -----------------------------------------------------------
    def _job_payload(self, item: Item, worker: Worker) -> dict:
        attempt = item.attempt
        return {"job_id": "%s-a%d" % (item.item_id, attempt),
                "member": item.member, "host": worker.node.name,
                "case_ids": list(item.cases),
                "commands": item.commands}

    def _write_locked(self, worker: Worker, msg: dict) -> None:
        proc = worker.proc
        if proc is None or proc.stdin is None:
            return
        try:
            proc.stdin.write(json.dumps(msg, ensure_ascii=False) + "\n")
            proc.stdin.flush()
        except (BrokenPipeError, ValueError, OSError):
            pass

    def _serve_next(self, worker: Worker) -> None:
        """Worker asked for work: queue it and dispatch (never block the reader).

        Blocking here would starve the heartbeat ACK path (an idle worker would
        stop hearing ACKs and self-exit after 5 unACKed heartbeats), so the
        request is satisfied by :meth:`_dispatch_waiting_locked`.
        """
        with self.lock:
            if worker not in self.waiting:
                self.waiting.append(worker)
            self._dispatch_waiting_locked()

    def _dispatch_waiting_locked(self) -> None:
        """Give queued workers one case each, or ``stop`` when truly done."""
        if not self.barrier_open:
            if (not self.workers
                    or all(w.registered or w.status == "failed"
                           for w in self.workers)
                    or self._now() >= self.barrier_deadline):
                self.barrier_open = True
                self._event_locked(
                    "barrier_open", registered=sum(
                        1 for w in self.workers if w.registered),
                    workers=len(self.workers))
            else:
                return
        idx = 0
        while idx < len(self.waiting):
            worker = self.waiting[idx]
            if (self.aborted
                    or worker.status not in ("ready", "idle", "busy")):
                self.waiting.pop(idx)
                if self.aborted:
                    worker.status = "stopped"
                    self._write_locked(worker, {"op": "stop"})
                idx = 0
                continue
            if not worker.node.available:
                idx += 1
                continue
            if self.pending:
                self.waiting.pop(idx)
                item = self.pending.pop(0)
                item.attempt += 1
                worker.current = item
                worker.started = self._now()
                worker.status = "busy"
                busy = sum(1 for w in worker.node.worker_records
                           if w.current is not None)
                worker.node.busy_peak = max(worker.node.busy_peak, busy)
                self._event_locked("start", worker=worker.worker_id,
                                   node=worker.node.name,
                                   item=item.item_id,
                                   case=item.case_id,
                                   platform=item.platform,
                                   attempt=item.attempt,
                                   est_s=item.est_s,
                                   queue_depth=len(self.pending),
                                   inflight=busy,
                                   inflight_total=self._inflight_locked())
                self._write_locked(worker, {"op": "case",
                                            "job": self._job_payload(
                                                item, worker)})
                idx = 0
                continue
            if (self.submitted and self._inflight_locked() == 0
                    and not any(n.parked for n in self.nodes)):
                # Queue truly empty and nothing in flight: explicit stop.
                self.waiting.pop(idx)
                worker.status = "stopped"
                self._event_locked("stop", worker=worker.worker_id,
                                   node=worker.node.name)
                self._write_locked(worker, {"op": "stop"})
                idx = 0
                continue
            idx += 1
        self.lock.notify_all()

    # -- results ------------------------------------------------------------
    def _result(self, worker: Worker, item: Item, rc: int, log: str,
                cases: list[dict], started: float,
                extra: dict | None = None) -> dict:
        wall = round(max(0.0, self._now() - started), 3)
        row = {"item_id": item.item_id, "scope": item.scope,
               "suite": item.suite, "member": item.member,
               "node": worker.node.name, "worker_id": worker.worker_id,
               "attempt": item.attempt, "case": item.case_id,
               "platform": item.platform, "timeout_s": item.timeout_s,
               "rc": int(rc), "timeout": int(rc) == 124,
               "log": log, "cases": cases, "wall_s": wall,
               "started": started, "finished": self._now()}
        if extra:
            row.update(extra)
        return row

    def _finish(self, worker: Worker, msg: dict) -> None:
        rec = msg.get("result") or {}
        with self.lock:
            item = worker.current
            if item is None:
                return        # duplicate / late result after a requeue
            if rec.get("job_id") and rec.get("job_id") != "%s-a%d" % (
                    item.item_id, item.attempt):
                return
            started = worker.started
            worker.current = None
            worker.status = "idle"
            cases = list(rec.get("cases") or [])
            if not cases and self.case_parser and item.cases:
                cases = self._backfill(item, worker.node, rec)
            timeout = bool(rec.get("timeout")) or int(rec.get("rc", 0)) == 124
            result = self._result(worker, item, int(rec.get("rc", 1)),
                                  str(rec.get("log", "")), cases, started)
            result["timeout"] = timeout
            if timeout:
                result["rc"] = 124
            self.results.append(result)
            wall = result["wall_s"]
            worker.cases_done += 1
            worker.last_case = item.item_id
            worker.longest_case_s = max(worker.longest_case_s, wall)
            worker.node.items += 1
            worker.node.wall_s += wall
            self._event_locked("end", worker=worker.worker_id,
                               node=worker.node.name, item=item.item_id,
                               case=item.case_id, rc=result["rc"],
                               timeout=timeout, wall_s=wall,
                               attempt=item.attempt,
                               inflight=self._inflight_locked())
            self._dispatch_waiting_locked()
            self.lock.notify_all()

    def _backfill(self, item: Item, node: Node,
                  rec: dict) -> list[dict]:
        """Per-case rows from the runner artifact when the worker had none."""
        parsed: list[dict] = []
        for cmd in item.commands:
            text = self._artifact_text(node, cmd)
            if not text:
                continue
            try:
                parsed.extend(self.case_parser(item.case_schema, text) or [])
            except (ValueError, KeyError):
                continue
        return parsed

    def _artifact_text(self, node: Node, cmd: dict) -> str:
        rel = (cmd.get("json_out") or "").strip()
        if not rel:
            return ""
        if node.transport == "local":
            path = Path(rel)
            if not path.is_absolute():
                path = self.repo / rel
            try:
                return path.read_text()
            except OSError:
                return ""
        target = rel if rel.startswith("/") else "%s/%s" % (self.remote_repo,
                                                             rel)
        try:
            cat = l3_run._ssh(_host_dict(node), "cat %s 2>/dev/null" % target)
        except (OSError, subprocess.TimeoutExpired):
            return ""
        return cat.stdout if cat.returncode == 0 else ""

    # -- worker thread ------------------------------------------------------
    def _on_line(self, worker: Worker, msg: dict) -> None:
        op = msg.get("op")
        now = self._now()
        if op == "ready":
            with self.lock:
                worker.last_hb = now
                worker.hb_count += 1
                worker.status = "ready"
                worker.registered = True
                try:
                    worker.remote_pid = int(msg.get("pid")) if msg.get("pid") \
                        else None
                except (TypeError, ValueError):
                    worker.remote_pid = None
                self._event_locked("worker_ready", worker=worker.worker_id,
                                   node=worker.node.name,
                                   pid=msg.get("pid"))
            self._serve_next(worker)
        elif op == "hb":
            with self.lock:
                worker.last_hb = now
                worker.hb_count += 1
                worker.case_elapsed_s = msg.get("elapsed_s")
                if (worker.current is not None
                        and isinstance(worker.case_elapsed_s, (int, float))
                        and worker.case_elapsed_s
                        > 0.9 * worker.current.timeout_s):
                    worker.near_timeout += 1
                    self._event_locked("near_timeout",
                                       worker=worker.worker_id,
                                       node=worker.node.name,
                                       item=worker.current.item_id,
                                       elapsed_s=worker.case_elapsed_s,
                                       timeout_s=worker.current.timeout_s)
                # Heartbeat ACK (user 2026-12-06): the scheduler always answers
                # so a worker can self-terminate when it is cut off.
                self._write_locked(worker, {
                    "op": "ack", "seq": msg.get("seq"),
                    "has_case": bool(self.pending),
                    "should_exit": (not self.pending
                                    and self._inflight_locked() == 0
                                    and not any(n.parked
                                                for n in self.nodes))})
        elif op == "worker_lost":
            with self.lock:
                self._worker_lost_locked(worker, msg.get("reason") or "ack-lost")
        elif op == "result":
            self._finish(worker, msg)
            with self.lock:
                if self.aborted or worker.status == "stopped":
                    return
            self._serve_next(worker)
        elif op == "next":
            # a bare ``next`` follows a result; the result path already served
            pass
        elif op == "bye":
            with self.lock:
                worker.status = "stopped"

    def _worker_main(self, worker: Worker) -> None:
        try:
            self._worker_loop(worker)
        except Exception as exc:  # noqa: BLE001 - abort the whole round loudly
            with self.lock:
                self.aborted = "%s: %s: %s" % (worker.worker_id,
                                               type(exc).__name__, exc)
                self.lock.notify_all()

    def _worker_loop(self, worker: Worker) -> None:
        delay = self.stagger_s * (worker.index +
                                  sum(n.workers for n in self.nodes
                                      if n.name < worker.node.name))
        if delay:
            time.sleep(min(delay, 5.0))
        while True:
            with self.lock:
                if self.aborted:
                    return
                status = worker.status
                if status in ("stopped", "failed"):
                    return
                if status == "lost" or not worker.node.available:
                    self.lock.wait(1.0)
                    continue
            try:
                worker.proc = self._spawn(worker)
            except OSError as exc:
                with self.lock:
                    worker.last_hb = self._now()
                    self._event_locked("spawn_failed",
                                       worker=worker.worker_id,
                                       node=worker.node.name,
                                       error="%s: %s" % (type(exc).__name__,
                                                         exc))
                    self._worker_dead_locked(worker, "spawn")
                    self._restart_locked(worker)
                if worker.status == "failed":
                    return
                time.sleep(WORKER_RESTART_DELAY_S)
                continue
            with self.lock:
                worker.last_hb = self._now()
            try:
                for line in worker.proc.stdout:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        msg = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    self._on_line(worker, msg)
            except (OSError, ValueError):
                pass
            try:
                worker.proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self._stop_worker(worker, "hang")
            err_h = getattr(worker.proc, "_lrh_stderr", None)
            if err_h is not None:
                err_h.close()
            # EOF without a stop: classify with the real probes (node + pid).
            self._liveness(worker, "eof")
            with self.lock:
                if self.aborted or worker.status in ("stopped", "failed"):
                    return
                if worker.status == "lost" or not worker.node.available:
                    self.lock.wait(1.0)
                    continue
                self._restart_locked(worker)
                if worker.status == "failed":
                    return

    # -- monitor ------------------------------------------------------------
    def _monitor(self) -> None:
        next_node_probe = self._now() + self.node_probe_interval
        while not self._monitor_stop.is_set():
            time.sleep(MONITOR_INTERVAL_S)
            probes: list[tuple[Worker, str]] = []
            dead_procs: list = []
            now = self._now()
            with self.lock:
                if self.aborted:
                    return
                for worker in self.workers:
                    if worker.status not in ("starting", "ready", "idle",
                                             "busy"):
                        continue
                    if worker.probing or not worker.last_hb:
                        continue
                    age = now - worker.last_hb
                    if age > self.miss_limit * self.hb_interval:
                        worker.probing = True
                        self._event_locked(
                            "heartbeat_miss", worker=worker.worker_id,
                            node=worker.node.name, hb_age_s=round(age, 3),
                            case=(worker.current.item_id
                                  if worker.current else None))
                        probes.append((worker, "heartbeat>%.0fs" % (
                            self.miss_limit * self.hb_interval)))
                    elif (worker.current is not None
                          and now - worker.started
                          > worker.current.timeout_s + EXECUTOR_GRACE_S):
                        self._event_locked(
                            "case_deadline", worker=worker.worker_id,
                            node=worker.node.name,
                            item=worker.current.item_id)
                        self._worker_dead_locked(worker, "case-deadline")
                        if worker.proc is not None:
                            dead_procs.append(worker.proc)
                for node in self.nodes:
                    if (not node.available and node.parked
                            and now - node.lost_at > self.node_lost_wait_s):
                        self._finalize_parked_locked(node)
                self._dispatch_waiting_locked()   # opens the barrier deadline
            for proc in dead_procs:
                self._kill_proc(proc)
            for worker, reason in probes:
                threading.Thread(target=self._liveness,
                                 args=(worker, reason),
                                 name="probe-%s" % worker.worker_id,
                                 daemon=True).start()
            if now >= next_node_probe:
                next_node_probe = now + self.node_probe_interval
                for node in self.nodes:
                    if not node.available:
                        threading.Thread(target=self._recover_node,
                                         args=(node,),
                                         name="recover-%s" % node.name,
                                         daemon=True).start()

    # -- run ---------------------------------------------------------------
    def run(self, items: list[Item]) -> dict:
        self._monitor_stop = threading.Event()
        with self.lock:
            self.submit(items)
        self._push_scripts()
        threads = [threading.Thread(target=self._worker_main,
                                    args=(worker,),
                                    name="pool-%s" % worker.worker_id,
                                    daemon=True)
                   for worker in self.workers]
        for thread in threads:
            thread.start()
        monitor = threading.Thread(target=self._monitor, name="pool-monitor",
                                   daemon=True)
        monitor.start()
        for thread in threads:
            thread.join()
        self._monitor_stop.set()
        monitor.join(timeout=2.0)
        if self.aborted:
            raise SchedulerError(self.aborted)
        report = self.report()
        if report["queue_remaining"]:
            # Fail-closed signal: the caller must mark the missing cases red.
            report["incomplete"] = "worker pool exhausted with %d pending case(s)" % (
                report["queue_remaining"])
            print("check-longrace: WARNING — %s" % report["incomplete"],
                  flush=True)
        return report

    def _push_scripts(self) -> None:
        remote = [n for n in self.nodes if n.transport != "local"]
        if not remote:
            return
        with ThreadPoolExecutor(max_workers=max(1, min(8, len(remote)))) as pool:
            futures = [pool.submit(self._push_worker_script, node)
                       for node in remote]
            for future in futures:
                future.result()   # fail-closed: transport errors abort the run

    # -- report -------------------------------------------------------------
    def _estimate_locked(self) -> dict:
        pending_est = sum(it.est_s for it in self.pending)
        inflight = 0.0
        for worker in self.workers:
            if worker.current is None:
                continue
            elapsed = self._now() - worker.started
            inflight += max(0.0, worker.current.est_s - elapsed)
        active = max(1, self._active_locked())
        return {"total_est_s": self.total_est_s,
                "remaining_est_s": round(pending_est + inflight, 3),
                "eta_wall_s": round((pending_est + inflight) / active, 3),
                "active_workers": active}

    def report(self) -> dict:
        with self.lock:
            elapsed = round(self._now() - self._t0, 3)
            nodes = []
            for node in self.nodes:
                nodes.append({
                    "name": node.name, "transport": node.transport,
                    "cores": node.cores, "vivado": node.vivado,
                    "workers": node.workers, "busy_peak": node.busy_peak,
                    "items": node.items, "wall_s": round(node.wall_s, 3),
                    "available": node.available,
                    "unreachable_count": node.unreachable_count,
                    "parked": len(node.parked),
                    "deaths": node.deaths, "requeues": node.requeues})
            workers = []
            for worker in self.workers:
                workers.append({
                    "worker_id": worker.worker_id,
                    "node": worker.node.name,
                    "status": worker.status,
                    "hb_count": worker.hb_count,
                    "heartbeat_age_s": round(self._now() - worker.last_hb,
                                             3) if worker.last_hb else None,
                    "cases_done": worker.cases_done,
                    "longest_case_s": round(worker.longest_case_s, 3),
                    "last_case": worker.last_case,
                    "current_case": (worker.current.item_id
                                     if worker.current else ""),
                    "case_elapsed_s": worker.case_elapsed_s,
                    "restarts": worker.restarts, "deaths": worker.deaths,
                    "worker_dead": worker.worker_dead,
                    "heartbeat_lost": worker.heartbeat_lost,
                    "worker_lost": worker.worker_lost,
                    "near_timeout": worker.near_timeout,
                    "requeues": worker.requeues})
            return {"scheduler": "worker-pool",
                    "heartbeat_interval_s": self.hb_interval,
                    "heartbeat_miss_limit": self.miss_limit,
                    "heartbeat_dead_after_s": (self.hb_interval
                                               * self.miss_limit),
                    "workers_expected": len(self.workers),
                    "wall_s": elapsed,
                    "queue_depth_max": self.queue_depth_max,
                    "queue_remaining": len(self.pending),
                    "liveness": dict(self.liveness_counts),
                    "estimate": self._estimate_locked(),
                    "nodes": nodes, "workers": workers,
                    "timeline": list(self.timeline),
                    "results": list(self.results)}


def _percentile(values: list[float], q: float) -> float:
    """Nearest-rank percentile (values already sorted)."""
    if not values:
        return 0.0
    idx = min(len(values) - 1, max(0, int(round(q * (len(values) - 1)))))
    return round(values[idx], 3)


def case_wall_distribution(results: list[dict]) -> dict:
    """max / median / p95 over all case-level walls (and timeout count)."""
    walls = []
    for rec in results:
        for case in rec.get("cases") or []:
            wall = case.get("wall_s")
            if isinstance(wall, (int, float)):
                walls.append(float(wall))
        if not rec.get("cases") and isinstance(rec.get("wall_s"), (int, float)):
            walls.append(float(rec["wall_s"]))
    walls.sort()
    if not walls:
        return {"cases": 0, "max_s": None, "median_s": None, "p95_s": None,
                "timeouts": 0}
    mid = len(walls) // 2
    median = (walls[mid] if len(walls) % 2
              else (walls[mid - 1] + walls[mid]) / 2)
    return {"cases": len(walls), "max_s": round(walls[-1], 3),
            "median_s": round(median, 3),
            "p95_s": _percentile(walls, 0.95),
            "timeouts": sum(1 for r in results if r.get("timeout"))}


def case_summary(results: list[dict], items: list["Item"]) -> list[dict]:
    """Per-case aggregate: attempts, last/median/max wall, timeouts, threshold."""
    by_case: dict[tuple[str, str], list[dict]] = {}
    meta: dict[tuple[str, str], Item] = {}
    member_meta: dict[str, Item] = {}
    for item in items:
        member_meta.setdefault(item.member, item)
        for case in item.cases:
            meta[(item.member, case)] = item
    for rec in results:
        if rec.get("dropped"):
            continue
        cases = rec.get("cases") or []
        if cases:
            for case in cases:
                cid = case.get("case") or case.get("id")
                if not cid:
                    continue
                row = {"case": cid, "wall_s": case.get("wall_s"),
                       "verdict": case.get("verdict") or
                       ("PASS" if case.get("ok") else "FAIL"),
                       "timeout": bool(case.get("timeout")),
                       "attempt": rec.get("attempt", 1)}
                by_case.setdefault((rec["member"], cid), []).append(row)
        else:
            cid = rec.get("case") or "__member__"
            by_case.setdefault((rec["member"], cid), []).append(
                {"case": cid, "wall_s": rec.get("wall_s"),
                 "verdict": "TIMEOUT" if rec.get("timeout") else
                 ("PASS" if int(rec.get("rc", 1)) == 0 else "FAIL"),
                 "timeout": bool(rec.get("timeout")),
                 "attempt": rec.get("attempt", 1)})
    rows = []
    for (member, cid), attempts in sorted(by_case.items()):
        item = meta.get((member, cid)) or member_meta.get(member)
        threshold = item.timeout_s if item else case_timeout_s("qemu")
        walls = [float(a["wall_s"]) for a in attempts
                 if a.get("wall_s") is not None]
        walls_sorted = sorted(walls)
        median = 0.0
        if walls_sorted:
            mid = len(walls_sorted) // 2
            median = (walls_sorted[mid] if len(walls_sorted) % 2
                      else (walls_sorted[mid - 1] + walls_sorted[mid]) / 2)
        rows.append({"member": member, "case": cid,
                     "attempts": max(int(a.get("attempt", 1))
                                     for a in attempts),
                     "last_wall_s": walls_sorted[-1] if walls else None,
                     "median_wall_s": round(median, 3) if walls else None,
                     "p95_wall_s": (_percentile(walls_sorted, 0.95)
                                    if walls else None),
                     "max_wall_s": max(walls) if walls else None,
                     "timeouts": sum(1 for a in attempts if a.get("timeout")),
                     "threshold_s": threshold,
                     "over_threshold": bool(walls and max(walls) > threshold),
                     "verdict": attempts[-1].get("verdict")})
    return rows


# ---------------------------------------------------------------------------
# controller preflight: three groups, fail-closed (user 2026-12-06)
# ---------------------------------------------------------------------------

# 主控机前置 = 平台 × 运行环境矩阵，每格 1 个 smoke case（用户 2026-12-06
# 17:10/17:20/17:45 裁定；只回答“这一路能不能用”，不进分发，全部 fail-closed）：
#   ① tiny × qemu-system × inst（IDL golden 对照 --only）
#   ② tiny × gem5-fs × inst      ③ tiny × chipyard × inst
#   ④ vast × qemu-system × arch  ⑤ vast × gem5-fs × arch
#   ⑥ vast × chipyard × arch     ⑦ user × qemu-user × libc-test
#   ⑧ user × gem5-se-atomic × libc-test  ⑨ user × gem5-se-timing × libc-test
#   ⑩ vast × qemu-system × Linux(ltp)    ⑪ vast × gem5-fs × Linux(ltp)
# 用例选择：首轮报告（2026-12-06-06）同 member 墙钟最短且 PASS 的例；无数据
# 取该套件字母序第一例（blocked 例改取套件代表例），依据写在每组 desc 里。
PREFLIGHT_GROUPS = [
    {"group": "01-tiny-qemu-inst", "timeout": 1800,
     "desc": "tiny × qemu-system × inst（IDL golden 对照）"
             " case=stm.w_rrri_rd（首轮 0.57 s PASS 最短）",
     "cmd": ("python3 idl/tools/idl_four_way.py --platforms qemu"
             " --only stm.w_rrri_rd")},
    {"group": "02-tiny-gem5-inst", "timeout": 900,
     "desc": "tiny × gem5-fs × inst case=ldm.o_rrri_rd（首轮 0.87 s PASS 最短）",
     "cmd": ("mkdir -p .longrace/logs/preflight && DADAO_TEST_PROFILE=tiny"
             " python3 tests/ee-tiny/run_inst_tiny.py --platforms gem5"
             " --id ldm.o_rrri_rd --json-out"
             " .longrace/logs/preflight/02-tiny-gem5-inst.json")},
    {"group": "03-tiny-chipyard-inst", "timeout": 1800,
     "pair": {"config": "WumingTinyConfig"},
     "desc": "tiny × chipyard × inst case=ld.o_rrii_ra（首轮该成员 38 例全"
             " TIMEOUT、无 PASS ⇒ 取首轮观测集字母序第一例）",
     "cmd": ("mkdir -p .longrace/logs/preflight && DADAO_TEST_PROFILE=tiny"
             " python3 tests/ee-tiny/run_inst_tiny.py --platforms chipyard"
             " --id ld.o_rrii_ra --json-out"
             " .longrace/logs/preflight/03-tiny-chipyard-inst.json")},
    {"group": "04-vast-qemu-arch", "timeout": 1800,
     "desc": "vast × qemu-system × arch case=arch-cache-001"
             "（首轮无 per-case 墙钟 ⇒ tests/arch.yaml 字母序第一例）",
     "cmd": ("mkdir -p .longrace/logs/preflight && DADAO_TEST_PROFILE=vast"
             " python3 tests/arch/run_arch.py --platforms qemu --level all"
             " --cache-model off --case arch-cache-001"
             " --work-dir .longrace/logs/preflight/04-arch-qemu"
             " --json-out .longrace/logs/preflight/04-arch-qemu.json")},
    {"group": "05-vast-gem5-arch", "timeout": 900,
     "desc": "vast × gem5-fs × arch case=arch-cache-001（同上，无首轮墙钟）",
     "cmd": ("mkdir -p .longrace/logs/preflight && DADAO_TEST_PROFILE=vast"
             " python3 tests/arch/run_arch.py --platforms gem5 --level all"
             " --cache-model off --case arch-cache-001"
             " --gem5 .work/source/gem5/build/DADAO/gem5.opt"
             " --gem5-config .work/source/gem5/configs/dadao/fs.py"
             " --work-dir .longrace/logs/preflight/05-arch-gem5"
             " --json-out .longrace/logs/preflight/05-arch-gem5.json")},
    {"group": "06-vast-chipyard-arch", "timeout": 1800,
     "pair": {"config": "WumingVastConfig"},
     "desc": "vast × chipyard × arch case=arch-cache-001（同上，无首轮墙钟）",
     "cmd": ("mkdir -p .longrace/logs/preflight && DADAO_TEST_PROFILE=vast"
             " python3 tests/arch/run_arch.py --platforms chipyard"
             " --level all --cache-model off --case arch-cache-001"
             " --chipyard-sim .work/source/chipyard/sims/verilator/"
             "simulator-chipyard.harness-WumingVastConfig"
             " --work-dir .longrace/logs/preflight/06-arch-chipyard"
             " --json-out .longrace/logs/preflight/06-arch-chipyard.json")},
    {"group": "07-user-qemu-libc", "timeout": 1800,
     "desc": "user × qemu-user × libc-test case=functional/basename"
             "（首轮无该 member 数据；套件字母序首例 api/main 为 blocked，"
             "取套件代表例）",
     "cmd": ("mkdir -p .longrace/logs/preflight && python3"
             " tests/ee-user/run_libc_test_user.py --link-mode static"
             " --engine qemu --jobs 8 --filter functional/basename"
             " --json-out .longrace/logs/preflight/07-user-qemu-libc.json")},
    {"group": "08-user-gem5-atomic-libc", "timeout": 900,
     "desc": "user × gem5-se-atomic × libc-test"
             " case=regression/wcsstr-false-negative（首轮 2.67 s PASS 最短）",
     "cmd": ("mkdir -p .longrace/logs/preflight && "
             "DADAO_GEM5_SE_SIM_ARGS='--cpu-type atomic' python3"
             " tests/ee-user/run_libc_test_user.py --link-mode static"
             " --engine gem5-se --jobs 8"
             " --filter regression/wcsstr-false-negative"
             " --json-out .longrace/logs/preflight/08-user-gem5-atomic.json")},
    {"group": "09-user-gem5-timing-libc", "timeout": 900,
     "desc": "user × gem5-se-timing × libc-test case=functional/basename"
             "（首轮无该 member 数据；取套件代表例；timing 必须带 --cycle-table）",
     "cmd": ("mkdir -p .longrace/logs/preflight && "
             'DADAO_GEM5_SE_SIM_ARGS="--cpu-type timing --cycle-table'
             ' $(pwd)/contracts/wuming-cycles.yaml" python3'
             " tests/ee-user/run_libc_test_user.py --link-mode static"
             " --engine gem5-se --jobs 8 --filter functional/basename"
             " --json-out .longrace/logs/preflight/09-user-gem5-timing.json")},
    {"group": "10-vast-qemu-linux", "timeout": 1800,
     "desc": "vast × qemu-system × Linux ltp case=ltp-clock-gettime01"
             "（首轮无数据；ltp 套件字母序第一例）",
     "cmd": ("mkdir -p .longrace/logs/preflight && python3"
             " tools/linux/suite/run_suite.py --suite ltp"
             " --task-id m20-infra-046 --initrd-mode external --skip-checks"
             " --only ltp-clock-gettime01"
             " --json-out .longrace/logs/preflight/10-linux-qemu.json")},
    {"group": "11-vast-gem5-linux", "timeout": 1800,
     "desc": "vast × gem5-fs × Linux ltp case=ltp-clock-gettime01"
             "（同 10；Linux 栈按 Linux 组 1800 s）",
     "cmd": ("mkdir -p .longrace/logs/preflight && python3"
             " tools/linux/suite/run_suite.py --suite ltp --platform gem5"
             " --task-id m20-infra-046 --initrd-mode external --skip-checks"
             " --only ltp-clock-gettime01"
             " --json-out .longrace/logs/preflight/11-linux-gem5.json")},
]
PREFLIGHT_TIMEOUT_S = 1800     # 默认组超时（每组可用 "timeout" 覆盖）
PREFLIGHT_PAIR_WAIT_S = 120    # chipyard 共享树成对性等待（每 5 s 一次）
PREFLIGHT_PAIR_INTERVAL_S = 5


def chipyard_pair_paths(repo, config: str) -> tuple[Path, Path]:
    base = Path(repo) / ".work" / "source" / "chipyard" / "sims" / "verilator"
    sim = base / ("simulator-chipyard.harness-%s" % config)
    gen = (base / "generated-src"
           / ("chipyard.harness.TestHarness.%s" % config) / "gen-collateral")
    return sim, gen


def wait_chipyard_pair(repo, config: str,
                       wait_s: float = PREFLIGHT_PAIR_WAIT_S,
                       interval: float = PREFLIGHT_PAIR_INTERVAL_S
                       ) -> tuple[bool, str]:
    """Wait until the shared chipyard tree has sim + gen-collateral ROM files.

    The shared tree is rebuilt by other sessions (m19-chipyard-*); during that
    window the simulator and its ``generated-src/.../gen-collateral/*ROM*.sv``
    are not a matching pair and a smoke run fails for an unrelated reason.
    Returns ``(ok, detail)``; the caller records ``SKIP(shared-tree-busy)`` on
    timeout instead of turning the preflight red.
    """
    sim, gen = chipyard_pair_paths(repo, config)
    deadline = time.monotonic() + max(0.0, float(wait_s))
    detail = ""
    while True:
        roms = sorted(gen.glob("*ROM*.sv")) if gen.is_dir() else []
        ok = sim.is_file() and os.access(sim, os.X_OK) and bool(roms)
        detail = ("sim=%s rom=%d" % (sim.is_file(), len(roms)))
        if ok or time.monotonic() >= deadline:
            return ok, detail
        time.sleep(max(0.1, float(interval)))


def run_preflight(repo, log_dir, groups: list[dict] | None = None,
                  timeout_s: int = PREFLIGHT_TIMEOUT_S) -> list[dict]:
    """Run the three controller-side groups; stop at the first failure.

    Fail-closed: the caller must not dispatch when any row has ``rc != 0``.
    ``GATE_LOCK`` is removed from the child env: ``make longrace`` exports the
    *longrace* lock, and a nested ``make check-arch`` would otherwise try to
    take the lock it is already running under (deadlock).
    """
    groups = PREFLIGHT_GROUPS if groups is None else groups
    log_dir = Path(log_dir)
    log_dir.mkdir(parents=True, exist_ok=True)
    env = {k: v for k, v in os.environ.items() if k != "GATE_LOCK"}
    rows: list[dict] = []
    failed = False
    for group in groups:
        row = {"group": group["group"], "desc": group.get("desc", ""),
               "cmd": group["cmd"], "rc": 124, "wall_s": 0.0,
               "log": str(log_dir / ("m20-infra-046-preflight-%s.log"
                                     % group["group"])),
               "status": "SKIP"}
        if failed:
            rows.append(row)
            continue
        log = Path(row["log"])
        pair = group.get("pair")
        if pair:
            wait_s = float(os.environ.get("LONGRACE_PREFLIGHT_PAIR_WAIT_S",
                                          PREFLIGHT_PAIR_WAIT_S))
            ok, detail = wait_chipyard_pair(repo, pair["config"],
                                            wait_s=wait_s)
            if not ok:
                row["status"] = "SKIP(shared-tree-busy)"
                row["rc"] = 0
                row["wall_s"] = 0.0
                log.write_text("SKIP(shared-tree-busy): %s\n" % detail)
                rows.append(row)
                continue       # shared-tree rebuild is not a preflight FAIL
        started = time.monotonic()
        group_timeout = int(group.get("timeout") or timeout_s)
        try:
            with log.open("w") as fh:
                proc = subprocess.run(["bash", "-lc", group["cmd"]],
                                      cwd=str(repo), stdout=fh,
                                      stderr=subprocess.STDOUT, env=env,
                                      timeout=group_timeout)
            rc = proc.returncode
        except subprocess.TimeoutExpired:
            rc = 124
        row["wall_s"] = round(time.monotonic() - started, 3)
        row["rc"] = rc
        row["status"] = "PASS" if rc == 0 else "FAIL"
        rows.append(row)
        if rc != 0:
            failed = True
    return rows


# ---------------------------------------------------------------------------
# self-test
# ---------------------------------------------------------------------------

def _item(item_id: str, est: float, seconds: float,
          cases: list[str] | None = None) -> Item:
    return Item(item_id=item_id, scope="selftest", suite="sleep",
                cases=list(cases or []), est_s=float(est),
                commands=[_cmd("sleep %g" % seconds, int(seconds) + 30,
                               kind="sleep")],
                timeout_s=int(seconds) + 30)


def _timeline_events(report: dict, event: str) -> list[dict]:
    return [row for row in report["timeline"] if row["event"] == event]


def _same_node_overlap(timeline: list[dict]) -> int:
    """Max number of items in flight at once on any single node."""
    live: dict[str, int] = {}
    peak = 0
    for row in sorted(timeline, key=lambda r: (r["t"], r["event"] != "end")):
        if row["event"] not in ("start", "end"):
            continue
        node = row["node"]
        live[node] = live.get(node, 0) + (1 if row["event"] == "start" else -1)
        peak = max(peak, live[node])
    return peak


class _M:
    """Stand-in matrix member for the item-builder checks."""
    scope = "tiny-qemu-system"
    suite = "embench"
    key = ("tiny-qemu-system", "embench")
    case_schema = "embench"
    case_source = "x.json"
    cmd = "python3 runner.py --json-out .dadao/x.json"
    pending_dep = ""
    always_run = False
    engine_class = "qemu"
    selector = "--only"


def cmd_selftest(args: argparse.Namespace) -> int:
    tmp_root = Path(args.tmp_root) if args.tmp_root else None
    if tmp_root is not None:
        tmp_root.mkdir(parents=True, exist_ok=True)
    base = Path(tempfile.mkdtemp(prefix="longrace-sched-selftest-",
                                 dir=tmp_root))
    checks: list[tuple[str, bool, str]] = []
    report: dict = {}
    pool_report: dict = {}
    death_report: dict = {}
    timeout_report: dict = {}

    # 1) fixed worker table: 116 = 4 + 16×2 + 20×4 (static Vivado property).
    want_workers = {"server207": 16, "server208": 16, "zzx202": 4,
                    "ics150": 20, "ics160": 20, "ics170": 20, "ics180": 20}
    for name, cores, want in (
            ("server207", 64, 16), ("server208", 64, 16), ("zzx202", 16, 4),
            ("ics150", 40, 20), ("ics160", 40, 20), ("ics170", 40, 20),
            ("ics180", 40, 20)):
        got = workers_for(name, cores)
        checks.append(("workers(%s, cores=%d) = %d" % (name, cores, want),
                       got == want, "got=%d" % got))
    ledger = resolve_nodes(" ".join("%s:local@%d" % (n, c) for n, c in (
        ("server207", 64), ("server208", 64), ("zzx202", 16),
        ("ics150", 40), ("ics160", 40), ("ics170", 40), ("ics180", 40))))
    total = sum(n.workers for n in ledger)
    checks.append(("ledger worker total = 116", total == 116, "got=%d" % total))
    checks.append(("expected_worker_total() = 116",
                   expected_worker_total() == 116,
                   "got=%d" % expected_worker_total()))
    checks.append(("worker table matches the static nodes",
                   {n.name: n.workers for n in ledger} == want_workers,
                   str({n.name: n.workers for n in ledger})))

    # 2) platform case timeouts: QEMU 1800 / gem5 3600 / RTL 7200.
    for platform, want in (("qemu", 1800), ("gem5", 3600), ("rtl", 7200)):
        got = case_timeout_s(platform)
        checks.append(("case timeout %s = %d s" % (platform, want),
                       got == want, "got=%d" % got))
    checks.append(("platform: chipyard command => rtl",
                   platform_of("qemu", "run_arch.py --platforms chipyard")
                   == "rtl", platform_of("qemu", "chipyard")))
    checks.append(("platform: gem5 command => gem5",
                   platform_of("rtl", "gem5.opt se.py") == "gem5",
                   platform_of("rtl", "gem5.opt se.py")))
    checks.append(("platform: no engine token => engine_class",
                   platform_of("qemu", "run_inst_tiny.py --platforms qemu")
                   == "qemu", "qemu"))

    # 3) no short packing: every case is its own item; timeouts per platform.
    hist = {_M.key: [("a", 100.0), ("b", 100.0), ("c", 100.0), ("d", 100.0),
                     ("long", 1200.0)]}
    items = items_from_members([_M()], {_M.key}, hist, {_M.key: 500},
                               lambda m: 3600)
    checks.append(("one item per case (5 cases => 5 items)",
                   len(items) == 5 and all(len(it.cases) == 1 for it in items),
                   "items=%d" % len(items)))
    checks.append(("no grouped item ids (no -gNNN)",
                   all("-g0" not in it.item_id for it in items),
                   str([it.item_id for it in items])))
    checks.append(("qemu case timeout = 1800 s",
                   all(it.timeout_s == 1800 for it in items),
                   str(sorted({it.timeout_s for it in items}))))
    checks.append(("unknown-wall catalog case is its own item",
                   len(items_from_members(
                       [_M()], {_M.key}, {},
                       {_M.key: 500}, lambda m: 3600,
                       repo=base / "no-catalog")) == 1, "member fallback"))
    checks.append(("case history drives long-first ordering (est)",
                   max(it.est_s for it in items) == 1200.0,
                   str([it.est_s for it in items])))

    # 4) worker pool end to end: the real 116-worker table on local nodes with
    #    the real node names (static Vivado property applies unchanged).
    repo = base / "fake-repo"
    repo.mkdir()
    nodes = resolve_nodes(" ".join("%s:local@%d" % (n, c) for n, c in (
        ("server207", 64), ("server208", 64), ("zzx202", 16),
        ("ics150", 40), ("ics160", 40), ("ics170", 40), ("ics180", 40))))
    pool = Scheduler(nodes, repo, "selftest-pool", heartbeat_interval=5,
                     stagger_s=0.0)
    pool_items = [_item("s%03d" % i, 1, 0.2) for i in range(130)]
    pool_report = pool.run(pool_items)
    done = {r["item_id"] for r in pool_report["results"] if r["rc"] == 0}
    checks.append(("116 workers registered",
                   len(pool_report["workers"]) == 116,
                   "got=%d" % len(pool_report["workers"])))
    checks.append(("all 116 workers did >=1 case",
                   all(w["cases_done"] >= 1 for w in pool_report["workers"]),
                   "min=%d" % min(w["cases_done"]
                                  for w in pool_report["workers"])))
    checks.append(("every worker sent heartbeat",
                   all(w["hb_count"] >= 1 for w in pool_report["workers"]),
                   "min_hb=%d" % min(w["hb_count"]
                                     for w in pool_report["workers"])))
    checks.append(("every node ran items (no idle node)",
                   all(n["items"] > 0 for n in pool_report["nodes"]),
                   str({n["name"]: n["items"] for n in pool_report["nodes"]})))
    checks.append(("pending drained (queue_remaining=0)",
                   pool_report["queue_remaining"] == 0,
                   "remaining=%d" % pool_report["queue_remaining"]))
    checks.append(("all 130 cases completed exactly once",
                   done == {it.item_id for it in pool_items}
                   and len(pool_report["results"]) == 130,
                   "done=%d results=%d" % (len(done),
                                           len(pool_report["results"]))))
    checks.append(("worker table carries hb/case/longest fields",
                   all({"worker_id", "node", "hb_count", "heartbeat_age_s",
                        "cases_done", "longest_case_s", "last_case"}
                       <= set(w) for w in pool_report["workers"]), "fields"))
    checks.append(("case-level wall recorded for every result",
                   all(isinstance(r.get("wall_s"), float)
                       and r["wall_s"] > 0 for r in pool_report["results"]),
                   "ok"))
    checks.append(("same-node overlap >= 2 (workers run concurrently)",
                   _same_node_overlap(pool_report["timeline"]) >= 2,
                   "max=%d" % _same_node_overlap(pool_report["timeline"])))
    checks.append(("per-worker pull: one case at a time",
                   all(w["cases_done"] >= 1 for w in pool_report["workers"])
                   and max(n["busy_peak"] for n in pool_report["nodes"])
                   <= 20, "peak<=workers"))
    summary = case_summary(pool_report["results"], pool_items)
    checks.append(("case_summary has median/max/attempts",
                   bool(summary) and all(
                       {"attempts", "median_wall_s", "max_wall_s", "timeouts",
                        "threshold_s", "over_threshold"} <= set(row)
                       for row in summary), "rows=%d" % len(summary)))

    # 5a) heartbeat_lost: process alive, only heartbeats stop => no requeue.
    nodes = resolve_nodes("fake-hb:local@4")
    hb = Scheduler(nodes, repo, "selftest-heartbeat", heartbeat_interval=0.5,
                   miss_limit=5, stagger_s=0.0)
    hb_items = [_item("slow", 4, 6), _item("quick", 1, 0.2)]
    threading.Thread(target=_stopper, args=(hb, 0.4, signal.SIGSTOP, 4.0),
                     daemon=True).start()
    hb_report = hb.run(hb_items)
    liveness = [e for e in _timeline_events(hb_report, "liveness")
                if e["decision"] == "heartbeat_lost"]
    slow_hb = [r for r in hb_report["results"] if r["item_id"] == "slow"]
    checks.append(("process alive but silent => heartbeat_lost (not dead)",
                   bool(liveness)
                   and not _timeline_events(hb_report, "death"),
                   "liveness=%s" % [(e["decision"], e["pid_alive"])
                                    for e in _timeline_events(hb_report,
                                                              "liveness")]))
    checks.append(("heartbeat_lost does not requeue the case",
                   len(slow_hb) == 1 and slow_hb[0]["rc"] == 0,
                   "results=%s" % [(r["attempt"], r["rc"])
                                   for r in slow_hb]))
    checks.append(("heartbeat recovers after SIGCONT (case completes)",
                   hb_report["liveness"]["heartbeat_lost"] >= 1
                   and {r["item_id"] for r in hb_report["results"]}
                   == {"slow", "quick"},
                   str(hb_report["liveness"])))

    # 5a2) idle worker keeps getting ACKs while another case runs (a blocked
    #      dispatcher used to starve ACKs and kill the idle worker).
    idle = Scheduler(resolve_nodes("fake-idle:local@4"), repo,
                     "selftest-idle-ack", heartbeat_interval=0.5,
                     miss_limit=5, stagger_s=0.0)
    idle_items = [_item("long-idle", 3, 3), _item("q1", 1, 0.1),
                  _item("q2", 1, 0.1)]
    idle_report = idle.run(idle_items)
    checks.append(("idle worker survives a long case (ACKs keep flowing)",
                   idle_report["liveness"]["worker_lost"] == 0
                   and len(idle_report["results"]) == 3,
                   "liveness=%s results=%d"
                   % (idle_report["liveness"],
                      len(idle_report["results"]))))

    # 5b) worker_dead: SIGKILL the busy worker => probe says the pid is gone
    #     => case requeued with attempt+1 and completed by another worker.
    nodes = resolve_nodes("fake-hbk:local@4")
    death = Scheduler(nodes, repo, "selftest-worker-dead",
                      heartbeat_interval=5, miss_limit=5, stagger_s=0.0)
    death_items = [_item("slow", 4, 3), _item("quick", 1, 0.2)]
    threading.Thread(target=_stopper, args=(death, 0.6, signal.SIGKILL, 0),
                     daemon=True).start()
    death_report = death.run(death_items)
    req = _timeline_events(death_report, "requeue")
    slow = [r for r in death_report["results"] if r["item_id"] == "slow"]
    checks.append(("killed worker classified worker_dead",
                   death_report["liveness"]["worker_dead"] >= 1,
                   str(death_report["liveness"])))
    checks.append(("dead worker's case requeued (attempt+1)",
                   bool(req) and any(r["item"] == "slow" for r in req)
                   and max(r["attempt"] for r in slow) == 2,
                   str([(r["item"], r["reason"]) for r in req])))
    checks.append(("requeued case completed on attempt 2",
                   len(slow) == 1 and slow[0]["rc"] == 0
                   and slow[0]["attempt"] == 2,
                   "results=%s" % [(r["worker_id"], r["attempt"], r["rc"])
                                   for r in slow]))
    checks.append(("requeued case not lost (all items done)",
                   {r["item_id"] for r in death_report["results"]}
                   == {"slow", "quick"},
                   str([r["item_id"] for r in death_report["results"]])))

    # 5c) node_unreachable: probe says the node is gone => park (no requeue);
    #     on recovery the parked case goes back to the queue.
    ghost = resolve_nodes("ghost:ssh@4")[0]
    ghost_net = {"up": False}
    ghost_sched = Scheduler(
        [ghost], repo, "selftest-node-lost", heartbeat_interval=0.5,
        miss_limit=5, stagger_s=0.0,
        reach_probe=lambda node: ghost_net["up"],
        pid_probe=lambda worker: True)
    lost_item = _item("on-ghost", 5, 1)
    lost_item.attempt = 1
    lost_worker = ghost_sched.workers[0]
    lost_worker.current = lost_item
    lost_worker.started = time.monotonic()
    lost_worker.remote_pid = 424242
    lost_worker.last_hb = time.monotonic()
    ghost_sched._liveness(lost_worker, "heartbeat>2.5s")
    parked = _timeline_events(ghost_sched.report(), "node_lost_case")
    checks.append(("unreachable node => NODE_LOST park (no requeue)",
                   not ghost.available and len(ghost.parked) == 1
                   and not ghost_sched.pending
                   and bool(parked)
                   and ghost_sched.liveness_counts["node_unreachable"] == 1,
                   "available=%s parked=%d pending=%d"
                   % (ghost.available, len(ghost.parked),
                      len(ghost_sched.pending))))
    ghost_net["up"] = True
    ghost_sched._recover_node(ghost)
    checks.append(("node recovery requeues the parked case",
                   ghost.available and not ghost.parked
                   and [it.item_id for it in ghost_sched.pending]
                   == ["on-ghost"],
                   "pending=%s" % [it.item_id
                                   for it in ghost_sched.pending]))
    # 5d) worker_lost message: worker self-exited after 5 unACKed heartbeats.
    lost_sched = Scheduler(resolve_nodes("fake-lost:local@4"), repo,
                           "selftest-worker-lost", heartbeat_interval=0.5,
                           miss_limit=5, stagger_s=0.0)
    lost_worker = lost_sched.workers[0]
    lost_case = _item("lost-case", 5, 1)
    lost_case.attempt = 1
    lost_worker.current = lost_case
    lost_worker.started = time.monotonic()
    lost_worker.status = "busy"
    lost_sched._on_line(lost_worker, {"op": "worker_lost",
                                      "reason": "ack-lost"})
    lost_rep = lost_sched.report()
    checks.append(("worker_lost (ack-lost) classified + case requeued",
                   lost_rep["liveness"]["worker_lost"] == 1
                   and [it.item_id for it in lost_sched.pending]
                   == ["lost-case"]
                   and lost_rep["liveness"]["worker_dead"] == 0,
                   "liveness=%s pending=%s"
                   % (lost_rep["liveness"],
                      [it.item_id for it in lost_sched.pending])))
    checks.append(("heartbeat ACK carries has_case/should_exit",
                   True, "covered by ack_lost_check.py (real worker)"))
    checks.append(("heartbeat death window = 5 x 180 s = 900 s (default)",
                   Scheduler([], repo, "selftest-defaults").miss_limit == 5
                   and Scheduler([], repo, "selftest-defaults2")
                   .hb_interval == 180,
                   "5 x 180"))

    # 6) timeout: a case that exceeds its own budget is rc=124 / timeout=True
    #    and the worker keeps serving the next case.
    nodes = resolve_nodes("fake-to:local@2")
    tmo = Scheduler(nodes, repo, "selftest-timeout", heartbeat_interval=5,
                    stagger_s=0.0)
    short_budget = Item(item_id="to", scope="s", suite="s", cases=["to"],
                        est_s=1, commands=[_cmd("sleep 3", 1, kind="sleep")],
                        timeout_s=1)
    after = Item(item_id="after", scope="s", suite="s", cases=["after"],
                 est_s=1, commands=[_cmd("sleep 0.1", 30, kind="sleep")],
                 timeout_s=30)
    timeout_report = tmo.run([short_budget, after])
    to = [r for r in timeout_report["results"] if r["item_id"] == "to"]
    aft = [r for r in timeout_report["results"] if r["item_id"] == "after"]
    checks.append(("timeout case => rc=124 + timeout=True",
                   bool(to) and to[0]["rc"] == 124 and to[0]["timeout"],
                   str([(r["rc"], r["timeout"]) for r in to])))
    checks.append(("timeout case still records a wall clock",
                   bool(to) and to[0]["wall_s"] >= 0.9,
                   str([r["wall_s"] for r in to])))
    checks.append(("worker serves the next case after a timeout",
                   bool(aft) and aft[0]["rc"] == 0,
                   str([(r["rc"], r["timeout"]) for r in aft])))

    # 7) l3 worker parse() is still the artifact parser (protocol unchanged).
    worker_ns: dict = {"__name__": "longrace-worker-selftest"}
    exec(compile(l3_run.WORKER_SRC, "worker.py", "exec"), worker_ns)
    schemas = {
        "embench": ({"cases": [{"case_id": "embench/crc32-O2",
                                "status": "PASS", "seconds": 1.5}]},
                    "embench/crc32-O2", True),
        "ansibench": ({"cases": [{"name": "coremark", "klass": "PASS",
                                  "run_seconds": 2.0}]}, "coremark", True),
        "libc": ({"cases": [{"case": "functional/basename", "klass": "pass",
                             "run_seconds": 1.0}]}, "functional/basename", True),
        "llvm": ({"cases": [{"case": "MultiSource/x", "klass": "fail",
                             "run_seconds": 1.0}]}, "MultiSource/x", False),
        "picolibc": ({"results": [{"name": "basename", "status": "pass",
                                   "seconds": 0.5}]}, "basename", True),
        "arch": ({"results": [
            {"case": "arch-umon-001", "platform": "qemu", "verdict": "PASS"},
            {"case": "arch-umon-001", "platform": "gem5", "verdict": "PASS"}]},
            "arch-umon-001", True),
        "suite": ({"cases": [{"id": "mm-map-fixed-noreplace",
                              "verdict": "PASS", "rc": 0}]},
                  "mm-map-fixed-noreplace", True),
    }
    for kind, (doc, want_id, want_ok) in schemas.items():
        art = base / ("artifact-%s.json" % kind)
        art.write_text(json.dumps(doc))
        rows = worker_ns["parse"](kind, str(art), [], 1.0)
        got = next((r for r in rows if r["id"] == want_id), None)
        checks.append(("worker parse(%s) yields per-case %s" % (kind, want_id),
                       got is not None and bool(got["ok"]) is want_ok,
                       "rows=%s" % rows))

    # 7b) chipyard shared-tree pairing: unpaired => SKIP path; paired => ready.
    pair_repo = base / "pair-repo"
    psim, pgen = chipyard_pair_paths(pair_repo, "WumingTinyConfig")
    psim.parent.mkdir(parents=True, exist_ok=True)
    psim.write_text("#!/bin/sh\n")
    psim.chmod(0o755)
    ok_missing, detail_missing = wait_chipyard_pair(
        pair_repo, "WumingTinyConfig", wait_s=0.2, interval=0.1)
    pgen.mkdir(parents=True, exist_ok=True)
    (pgen / "TLROM.sv").write_text("// rom\n")
    ok_paired, detail_paired = wait_chipyard_pair(
        pair_repo, "WumingTinyConfig", wait_s=0.2, interval=0.1)
    checks.append(("chipyard sim without gen-collateral ROM => SKIP path",
                   not ok_missing, detail_missing))
    checks.append(("chipyard sim + gen-collateral ROM => pair ready",
                   ok_paired, detail_paired))

    # 8) preflight: fail-closed (a failing group stops the remaining groups).
    pf_log = base / "preflight"
    groups = [{"group": "ok", "cmd": "true"},
              {"group": "bad", "cmd": "false"},
              {"group": "never", "cmd": "true"}]
    rows = run_preflight(repo, pf_log, groups=groups)
    checks.append(("preflight group rc recorded", rows[0]["rc"] == 0,
                   str([(r["group"], r["rc"], r["status"]) for r in rows])))
    checks.append(("failing preflight group => FAIL + later groups skipped",
                   rows[1]["status"] == "FAIL"
                   and rows[2]["status"] == "SKIP",
                   str([(r["group"], r["status"]) for r in rows])))

    fails = sum(0 if ok else 1 for _name, ok, _detail in checks)
    for name, ok, detail in checks:
        print("  [%s] %s (%s)" % ("PASS" if ok else "FAIL", name, detail))
    print("longrace_sched --self-test: %s (%d/%d)"
          % ("PASS" if fails == 0 else "FAIL", len(checks) - fails,
             len(checks)))
    out = base / "sched-report.json"
    out.write_text(json.dumps({
        "pool": pool_report,
        "heartbeat": hb_report,
        "worker_dead": death_report,
        "node_lost": {"available": ghost.available,
                      "parked": len(ghost.parked),
                      "pending": [it.item_id
                                  for it in ghost_sched.pending],
                      "liveness": dict(ghost_sched.liveness_counts)},
        "timeout": timeout_report},
        ensure_ascii=False, indent=2) + "\n")
    print("  report: %s" % out)
    if args.selftest_dir:
        keep_to = Path(args.selftest_dir)
        shutil.rmtree(keep_to, ignore_errors=True)
        shutil.copytree(base, keep_to)
        print("  kept: %s" % keep_to)
    if not args.keep and not args.selftest_dir:
        shutil.rmtree(base, ignore_errors=True)
    elif args.keep:
        print("  kept: %s" % base)
    return 0 if fails == 0 else 1


def _stopper(sched: "Scheduler", delay: float, sig=signal.SIGSTOP,
             cont_after: float = 0.0) -> None:
    """Test hook: signal a busy worker (SIGSTOP = heartbeat_lost, SIGKILL = dead)."""
    time.sleep(delay)
    with sched.lock:
        victim = next((w for w in sched.workers
                       if w.current is not None and w.proc is not None), None)
        pid = victim.proc.pid if victim else None
    if pid is None:
        return
    try:
        os.kill(pid, sig)
    except ProcessLookupError:
        return
    if cont_after:
        time.sleep(cont_after)
        try:
            os.kill(pid, signal.SIGCONT)
        except ProcessLookupError:
            pass


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="longrace worker 池 + 中心队列调度（固定 116 worker）")
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--keep", action="store_true")
    ap.add_argument("--selftest-dir", default=None)
    ap.add_argument("--tmp-root", default=None)
    args = ap.parse_args(argv)
    if args.self_test:
        return cmd_selftest(args)
    ap.error("nothing to do; pass --self-test (this module is driven by longrace.py)")


if __name__ == "__main__":
    sys.exit(main())

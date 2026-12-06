#!/usr/bin/env python3
"""longrace_sched.py — 节点调度层（Vivado 感知 slot + 全局工作队列 work-stealing）。

本模块是 ``longrace.py`` 的**调度层**（m20-infra-043），只负责「把任务项分到
评测节点、按节点动态 slot 领任务/归还」，不改变 ``longrace_matrix`` 的成员语义、
单例筛选或成员级 timeout 倍数。

用户口径（2026-12-05，逐条落在实现里）：

* **节点探测**：核数用节点自身 ``nproc`` 口径（``sched_getaffinity``，退化到
  ``os.cpu_count``）；Vivado 按 ``/proc/<pid>/cmdline`` 精确匹配
  ``/tools/Xilinx/2025.1`` 下的 ``vivado`` 可执行（进程名/cmdline，不用宽泛
  ``pgrep -f``）。
* **动态 slot**：检测到 Vivado ⇒ ``floor(cores / 4)``；否则
  ``floor(cores * 3 / 4)``；最小 1。每 60 s 重查：出现 ⇒ 缩容（不再派新任务，
  在跑的自然结束）；退出 ⇒ 扩容。
* **全局队列 + 完成即取**：所有任务项先入一个全局队列（长项在前），节点每完成
  一项就领下一项；节点权重 = 当前 slot。任务项粒度 = **case 级**：短 case 打包
  成组（组墙钟估计 ≤15 min），长 case 单独成组。
* **尾部分散**：某节点只剩 1 个在跑且该任务为长任务、全局队列非空时，优先补
  最短的短组（长 + 短并存），不把长尾拖成整轮。
* **不新增并行通道**：节点执行复用 ``l3_run.py`` 的 worker 协议（``WORKER_SRC``
  + jobs.json/results.jsonl，scp/ssh 或本地子进程），探针走同一条 ssh/本地路径。

case 目录来自**上一轮报告的 ``cases.tsv``**（首轮无历史 ⇒ 该成员退化为一个
成员级任务项，绝不静默丢 case）；报告写 ``nodes.tsv`` + ``sched.json``。

报告字段（每节点）：``slots`` / ``vivado`` / ``peak_inflight`` /
``queue_depth`` / ``longest_remaining_s``（后两者是调度期内观测到的峰值；
``queue_depth`` 是全局队列深度在该节点派单/归还时的高水位）。
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import shutil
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

VIVADO_ROOT_DEFAULT = "/tools/Xilinx/2025.1"
SHORT_GROUP_MAX_S = 15 * 60        # 用户口径：短 case 每组墙钟 ≤15 min
SLOT_PROBE_INTERVAL_S = 60         # 用户口径：每 60 s 重查 Vivado
MEMBER_EST_FALLBACK_S = 1800.0     # 无历史墙钟时，派单顺序的保守估计
MIN_CASE_TIMEOUT_S = 60
MAX_CASE_TIMEOUT_S = 4 * 3600
CASE_TIMEOUT_FACTOR = 3.0          # 与成员级 timeout×3 同口径
EXECUTOR_GRACE_S = 120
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

# 在节点上跑的探针（Python，读 /proc 逐进程精确匹配）。
PROBE_SRC = r'''
import os
root = os.environ.get("LONGRACE_VIVADO_ROOT", "/tools/Xilinx/2025.1").rstrip("/")

def under(path, base):
    return path == base or path.startswith(base + "/")

def is_vivado_arg(arg):
    if os.path.basename(arg.rstrip("/")) != "vivado":
        return False
    return arg == "vivado" or under(arg, root)

def find_vivado():
    me = os.getpid()
    for pid in os.listdir("/proc"):
        if not pid.isdigit() or int(pid) == me:
            continue
        try:
            with open("/proc/%s/cmdline" % pid, "rb") as fh:
                raw = fh.read()
        except OSError:
            continue
        args = [a.decode("utf-8", "replace") for a in raw.split(b"\0") if a]
        if args and any(is_vivado_arg(a) for a in args[:2]):
            return pid
        try:
            comm = open("/proc/%s/comm" % pid).read().strip()
        except OSError:
            comm = ""
        if comm == "vivado" and (not args or is_vivado_arg(args[0])):
            return pid
    return ""

try:
    cores = len(os.sched_getaffinity(0))
except AttributeError:
    cores = os.cpu_count() or 1
print("cores=%s" % cores)
print("vivado=%s" % (find_vivado() or "none"))
'''


class SchedulerError(RuntimeError):
    """Fail-closed scheduling error (probe failure / executor failure)."""


# ---------------------------------------------------------------------------
# node probing + slots
# ---------------------------------------------------------------------------

def slots_for(cores: int, vivado: bool) -> int:
    """floor(cores/4) with Vivado, else floor(cores*3/4); always ≥1."""
    if vivado:
        return max(1, int(cores) // 4)
    return max(1, int(cores) * 3 // 4)


def _is_vivado_arg(arg: str, root: str) -> bool:
    root = root.rstrip("/")
    if os.path.basename(arg.rstrip("/")) != "vivado":
        return False
    return arg == "vivado" or arg == root or arg.startswith(root + "/")


def probe_local(vivado_root: str = VIVADO_ROOT_DEFAULT,
                proc_root: Path = Path("/proc")) -> dict:
    """Probe this host: affinity core count + exact Vivado process match."""
    try:
        cores = len(os.sched_getaffinity(0))
    except AttributeError:  # pragma: no cover - non-Linux
        cores = os.cpu_count() or 1
    me = os.getpid()
    vivado = False
    for entry in proc_root.iterdir():
        if not entry.name.isdigit() or int(entry.name) == me:
            continue
        try:
            raw = (entry / "cmdline").read_bytes()
        except OSError:
            continue
        args = [a.decode("utf-8", "replace") for a in raw.split(b"\0") if a]
        if args[:2] and any(_is_vivado_arg(a, vivado_root) for a in args[:2]):
            vivado = True
            break
        try:
            comm = (entry / "comm").read_text().strip()
        except OSError:
            comm = ""
        if comm == "vivado" and (not args or _is_vivado_arg(args[0],
                                                           vivado_root)):
            vivado = True
            break
    return {"cores": int(cores), "vivado": vivado}


def required_products(items: list["Item"]) -> list[str]:
    """Artifacts a run set needs on every remote node (producer→consumer).

    The nodes are execution consumers: they must receive the controller's build
    products (musl/sysroot/kernel/gem5/QEMU/bootrom), otherwise a runner exits
    with a fast rc=2 that looks like a real failure (m20-infra-044).  Derive the
    set from the actual item commands so a qemu-only round never demands gem5.
    """
    req: set[str] = set()
    for item in items:
        for cmd in item.commands:
            text = " ".join(cmd.get("argv") or [])
            req.add(".dadao/cross-toolchain/bin/clang")
            if "tests/ee-user/" in text or "--link-mode" in text:
                req.add(".work/source/musl/lib/crt1.o")
                req.add(".work/source/musl/obj/include/bits/alltypes.h")
                req.add(".work/source/musl/obj/src/internal/version.h")
                # 045 新 sysroot 名：musl 独立在 .dadao/dadao-linux-musl；
                # 编译器 target sysroot 仍是 .dadao/dadao-unknown-elf。
                req.add(".dadao/dadao-linux-musl/lib/libc.a")
                req.add(".dadao/dadao-unknown-elf/lib/libc.a")
            if "run_picolibc_tests_tiny" in text:
                # 045 新 sysroot 名：picolibc = .dadao/dadao-unknown-elf。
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
    """Producer→consumer sync: push controller build products to remote nodes.

    Reuses ``tools/infra/sync_node_artifacts.sh`` (idempotent md5/rsync) so there
    is one artifact inventory.  The step and its wall time are recorded in the
    report.  Local-only rounds are a no-op.
    """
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


def preflight_products(repo, nodes, required: list[str],
                       remote_repo: str | None = None) -> dict:
    """Fail-closed check: existence **and md5** per product, named per node.

    Only remote nodes are checked — the controller is the producer and owns the
    local trees.  A missing/different product is reported as
    ``节点 X 缺/异 Y`` instead of letting the runner exit with a silent rc=2.
    Returns ``{node: [problem...]}`` (empty = OK); raises ``SchedulerError`` on
    any mismatch.
    """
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


def _host_dict(node) -> dict:
    """Coerce a ``Node`` (or already-dict host) to l3_run's dict protocol."""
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


def probe_node(node, vivado_root: str = VIVADO_ROOT_DEFAULT,
               timeout: int = 60) -> dict:
    """Probe one node (``Node`` or ``name``/``transport`` host dict)."""
    host = _host_dict(node)
    if host.get("transport") == "local":
        return probe_local(vivado_root)
    cmd = "LONGRACE_VIVADO_ROOT=%s python3 -c %s" % (
        shlex.quote(vivado_root), shlex.quote(PROBE_SRC))
    proc = _node_bash(host, cmd, timeout)
    if proc.returncode != 0:
        raise SchedulerError(
            "%s: probe rc=%d %s" % (host["name"], proc.returncode,
                                    (proc.stderr or proc.stdout).strip()[:200]))
    info = {}
    for line in proc.stdout.splitlines():
        key, _, value = line.partition("=")
        if key in ("cores", "vivado"):
            info[key] = value
    try:
        return {"cores": int(info["cores"]), "vivado": info["vivado"] != "none"}
    except (KeyError, ValueError):
        raise SchedulerError("%s: malformed probe output %r"
                             % (host["name"], proc.stdout[:200]))


def resolve_nodes(spec: str | None = None,
                  include_local: bool = False) -> list["Node"]:
    """Node inventory: single source = ``l3_run.DEFAULT_HOSTS``/``parse_hosts``.

    The default inventory drops the ``local`` controller (``tao-clab``): it is
    the dispatcher, not an evaluation node.  An explicit ``--nodes`` keeps every
    entry, so evidence can drive fake ``:local`` nodes.
    """
    hosts = l3_run.parse_hosts(spec)
    if spec is None and not include_local:
        hosts = [h for h in hosts if h["transport"] != "local"]
    if not hosts:
        raise SchedulerError("no schedulable nodes")
    return [Node(name=h["name"], transport=h["transport"], cores=h["cores"],
                 slots=slots_for(h["cores"], False)) for h in hosts]


# ---------------------------------------------------------------------------
# work items (case-level groups)
# ---------------------------------------------------------------------------

@dataclass
class Item:
    item_id: str
    scope: str
    suite: str
    cases: list[str]
    est_s: float
    commands: list[dict]
    long: bool
    timeout_s: int
    case_schema: str = ""

    @property
    def member(self) -> str:
        return "%s:%s" % (self.scope, self.suite)


def _safe(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]+", "-", text).strip("-") or "item"


def _with_suffix(path: str, suffix: str) -> str:
    p = Path(path)
    return str(p.parent / (p.name + "." + suffix))


_OUTPUT_FLAG_RE = re.compile(
    r"(?P<flag>--json-out|--json|--work-dir)(?P<sep>\s+)(?P<val>\S+)")


def _rewrite_outputs(cmd: str, suffix: str) -> str:
    """Give each work item private ``--json-out/--json/--work-dir`` paths.

    Concurrent items of the same member may land on one node; without a
    per-item suffix their runner artifacts would overwrite each other.  A
    token-level ``shlex.split``/``join`` would quote the shell's ``&&`` and
    turn ``mkdir -p X && python3 ...`` into ``mkdir -p X '&&' python3``
    (m20-infra-044 regression), so rewrite the value in place instead.
    """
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
        # run_inst_tiny defaults to one shared work dir; concurrent items on
        # the same node would collide, so pin it next to the per-item JSON.
        cmd += " --work-dir .longrace/logs/sched/work-" + suffix
    return _rewrite_outputs(cmd, suffix)


def _cmd(cmd: str, timeout: int, kind: str = "longrace") -> dict:
    """Wrap *cmd* as an l3_run worker job command.

    ``json_out`` is the runner's per-case artifact; the worker parses it back
    into ``cases`` so a member-level run still yields per-case rows.  It must
    point at the (already per-item-rewritten) ``--json-out``/``--json`` path.
    """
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



def _case_timeout(wall: float | None, member_timeout: int) -> int:
    if wall is None:
        return min(member_timeout, MAX_CASE_TIMEOUT_S)
    value = int(round(max(MIN_CASE_TIMEOUT_S, wall * CASE_TIMEOUT_FACTOR)))
    return min(value, member_timeout, MAX_CASE_TIMEOUT_S)


def _member_item(member, seq: int, est_s: float,
                 member_timeout: int) -> Item:
    return Item(item_id=_safe("%s-%s-m%02d" % (member.scope, member.suite,
                                               seq)),
                scope=member.scope, suite=member.suite, cases=[],
                est_s=float(est_s),
                commands=[_cmd(member.cmd, member_timeout,
                               kind=member.case_schema)],
                long=True, timeout_s=member_timeout,
                case_schema=member.case_schema)


def _pack_short(cases: list[tuple[str, float]], limit_s: int
                ) -> list[list[tuple[str, float]]]:
    """First-fit-decreasing packing; each group's estimated wall ≤ limit_s."""
    bins: list[list[tuple[str, float]]] = []
    loads: list[float] = []
    for case, wall in sorted(cases, key=lambda c: (-c[1], c[0])):
        for idx, load in enumerate(loads):
            if load + wall <= limit_s:
                bins[idx].append((case, wall))
                loads[idx] = load + wall
                break
        else:
            bins.append([(case, wall)])
            loads.append(wall)
    return bins


def catalog_cases(member, repo) -> list[str]:
    """Derive the static case catalog for a member (user 2026-12-06).

    ``inst`` and ``arch`` have a repository-level catalog (``tests/inst/**/*.S``
    and ``tests/arch.yaml``), so a member without any per-case history can still
    be split into one item per case instead of one giant member-level item.
    Suites whose catalog is only knowable from the driver keep the conservative
    member-level fallback.
    """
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
                       short_group_max_s: int = SHORT_GROUP_MAX_S,
                       timeout_factor: float = CASE_TIMEOUT_FACTOR,
                       repo=None) -> list[Item]:
    """Build case-level work items for the longrace run set.

    ``case_history`` maps ``Member.key`` to ``[(case, wall_s|None)]`` (from a
    previous report's ``cases.tsv``).  A member without a usable case catalog
    (or one that cannot select cases) becomes one member-level item, which is
    the documented conservative fallback — it never silently drops a case.
    """
    items: list[Item] = []
    seq = 0
    for member in members:
        if member.pending_dep:
            continue
        if run_keys is not None and member.key not in run_keys:
            continue
        seq += 1
        timeout_s = int(member_timeout(member))
        est = float(member_est.get(member.key, MEMBER_EST_FALLBACK_S))
        cases = [] if member.always_run else list(case_history.get(member.key)
                                                  or [])
        if not cases and not member.always_run and repo is not None:
            # No per-case history yet: split by the static catalog so a single
            # heavy case cannot hold a whole member (user 2026-12-06).
            catalog = catalog_cases(member, repo)
            if catalog and _SELECTOR.get(member.case_schema) is not None:
                cases = [(case, None) for case in catalog]
        if (member.always_run or not cases
                or _SELECTOR.get(member.case_schema) is None):
            items.append(_member_item(member, seq, est, timeout_s))
            continue
        long_cases = []
        short_cases = []
        for case, wall in cases:
            if wall is None or float(wall) >= short_group_max_s:
                long_cases.append((case, None if wall is None else float(wall)))
            else:
                short_cases.append((case, float(wall)))
        # Long cases first (globally longest-first via est ordering later).
        for idx, (case, wall) in enumerate(long_cases, 1):
            cmd = _case_command(member, case, _safe("%s-c" % _safe(case)))
            if cmd is None:
                items.append(_member_item(member, seq * 100 + idx, est,
                                          timeout_s))
                continue
            case_timeout = _case_timeout(wall, timeout_s)
            items.append(Item(
                item_id=_safe("%s-%s-c%03d" % (member.scope, member.suite, idx)),
                scope=member.scope, suite=member.suite, cases=[case],
                est_s=est if wall is None else float(wall),
                commands=[_cmd(cmd, case_timeout, kind=member.case_schema)],
                long=True, timeout_s=case_timeout,
                case_schema=member.case_schema))
        for gidx, group in enumerate(
                _pack_short(short_cases, short_group_max_s), 1):
            commands = []
            total = 0.0
            for case, wall in group:
                cmd = _case_command(member, case,
                                    _safe("%s-g%02d" % (_safe(case), gidx)))
                if cmd is None:  # mixed schema; keep the member as one unit
                    commands = None
                    break
                case_timeout = _case_timeout(wall, timeout_s)
                commands.append(_cmd(cmd, case_timeout,
                                     kind=member.case_schema))
                total += case_timeout
            if commands is None:
                items.append(_member_item(member, seq * 100 + gidx, est,
                                          timeout_s))
                continue
            items.append(Item(
                item_id=_safe("%s-%s-g%03d" % (member.scope, member.suite,
                                               gidx)),
                scope=member.scope, suite=member.suite,
                cases=[case for case, _wall in group],
                est_s=round(sum(w for _c, w in group), 3),
                commands=commands, long=False,
                timeout_s=int(total + 60),
                case_schema=member.case_schema))
    return items


# ---------------------------------------------------------------------------
# executor: l3_run worker protocol (no second parallel channel)
# ---------------------------------------------------------------------------

def _read_jsonl(path: Path) -> list[dict]:
    if not path.is_file():
        return []
    rows = []
    for line in path.read_text().splitlines():
        if line.strip():
            rows.append(json.loads(line))
    return rows


def _remote_timeout(item: Item) -> int:
    """SSH wait budget for one remote item.

    The node runs ``timeout -k 10 <item.timeout_s + EXECUTOR_GRACE_S>``; the
    outer ssh call must outlast that remote deadline plus transport/overhead
    slack, or a valid-but-slow item is cut early and misreported as rc=127.
    """
    return int(item.timeout_s + EXECUTOR_GRACE_S + 60)


class WorkerExecutor:
    """Run one work item on one node with l3_run's worker protocol.

    Local nodes run the same worker in a child process; remote nodes get
    ``worker.py`` + ``jobs-<id>.json`` copied into ``<remote-repo>/.longrace/
    logs/sched/<run-id>/`` and return ``results-<id>.jsonl`` — exactly the
    mechanism ``l3_run.dispatch`` uses, so there is no new transport.

    ``case_parser`` (supplied by ``longrace.py``) turns a runner artifact into
    ``[{case, wall_s, verdict}]``.  The l3 worker only understands ``inst`` /
    ``results`` artifacts, so the suite runners (``cases`` key) would otherwise
    lose their per-case rows; the parser fills them in.
    """

    def __init__(self, repo: Path, run_id: str, remote_repo: str | None = None,
                 case_parser=None):
        self.repo = Path(repo)
        self.run_id = _safe(run_id)
        self.root = self.repo / ".longrace" / "logs" / "sched" / self.run_id
        self.root.mkdir(parents=True, exist_ok=True)
        self.worker = self.root / "worker.py"
        self.worker.write_text(l3_run.WORKER_SRC)
        self.remote_repo = (remote_repo or l3_run.REMOTE_REPO).rstrip("/")
        self.rel = ".longrace/logs/sched/%s" % self.run_id
        self.case_parser = case_parser

    def __call__(self, node: "Node", item: Item) -> dict:
        return self.run_item(node, item)

    def _artifact_text(self, node: "Node", cmd: dict) -> str:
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

    def _augment_cases(self, node: "Node", item: Item,
                       records: list[dict]) -> list[dict]:
        """Fill ``cases`` from the runner artifact when the worker had none."""
        if not self.case_parser or not item.case_schema or not records:
            return records
        if any(rec.get("cases") for rec in records):
            return records
        parsed: list[dict] = []
        for cmd in item.commands:
            text = self._artifact_text(node, cmd)
            if not text:
                continue
            try:
                parsed.extend(self.case_parser(item.case_schema, text) or [])
            except (ValueError, KeyError):
                continue
        if parsed:
            records[-1]["cases"] = parsed
        return records

    def _result(self, node: "Node", item: Item, rc: int, log: str,
                cases: list[dict], started: float) -> dict:
        return {"item_id": item.item_id, "scope": item.scope,
                "suite": item.suite, "member": item.member, "node": node.name,
                "rc": int(rc), "log": log, "cases": cases,
                "started": started, "finished": time.monotonic(),
                "wall_s": round(time.monotonic() - started, 3)}

    def run_item(self, node: "Node", item: Item) -> dict:
        started = time.monotonic()
        job = {"job_id": item.item_id, "member": item.member,
               "host": node.name, "case_ids": list(item.cases),
               "commands": item.commands}
        if node.transport == "local":
            job_path = self.root / ("jobs-%s.json" % item.item_id)
            out_path = self.root / ("results-%s.jsonl" % item.item_id)
            err_path = self.root / ("m20-infra-043-%s-exec.log" % item.item_id)
            job_path.write_text(json.dumps([job]))
            try:
                proc = subprocess.run(
                    [sys.executable, str(self.worker), str(job_path),
                     str(out_path)],
                    cwd=self.repo, capture_output=True, text=True,
                    timeout=item.timeout_s + EXECUTOR_GRACE_S)
            except (OSError, subprocess.TimeoutExpired) as exc:
                err_path.write_text("%s: %s\n" % (type(exc).__name__, exc))
                return self._result(node, item, 127, str(err_path), [], started)
            if proc.returncode != 0:
                err_path.write_text(proc.stdout + proc.stderr)
            records = self._augment_cases(node, item, _read_jsonl(out_path))
            return self._from_records(node, item, records, started,
                                      str(err_path) if not records
                                      else str(out_path))

        # remote: same scp/ssh shape as l3_run.dispatch, per-item names.
        # ``remote_repo`` may start with ``~/`` (expanded by the node shell),
        # so these trusted paths stay unquoted exactly as l3_run does.
        remote_dir = "%s/%s" % (self.remote_repo, self.rel)
        remote_out = "%s/%s" % (remote_dir, "results-%s.jsonl" % item.item_id)
        job_path = self.root / ("jobs-%s.json" % item.item_id)
        job_path.write_text(json.dumps([job]))
        out_name = "results-%s.jsonl" % item.item_id
        err_path = self.root / ("m20-infra-043-%s-exec.log" % item.item_id)
        host = _host_dict(node)
        try:
            l3_run._ssh(host, "mkdir -p %s" % remote_dir)
            for src in (self.worker, job_path):
                subprocess.run(
                    ["scp", "-q", "-o", "BatchMode=yes",
                     "-o", "ConnectTimeout=10", str(src),
                     "%s:%s/" % (host["name"], remote_dir)],
                    check=True, capture_output=True, timeout=120)
            run = ("cd %s && timeout -k 10 %d python3 %s/worker.py "
                   "%s/jobs-%s.json %s/%s </dev/null"
                   % (self.remote_repo,
                      item.timeout_s + EXECUTOR_GRACE_S, self.rel,
                      self.rel, item.item_id, self.rel, out_name))
            proc = subprocess.run([*l3_run.SSH, host["name"], run],
                                  capture_output=True, text=True,
                                  timeout=_remote_timeout(item))
            cat = l3_run._ssh(host, "cat %s" % remote_out)
            records = self._augment_cases(
                node, item, _read_jsonl_text(cat.stdout))
            if proc.returncode != 0 and not records:
                err_path.write_text(proc.stdout + proc.stderr)
                return self._result(node, item, 127, str(err_path), [],
                                    started)
            return self._from_records(node, item, records, started,
                                      str(out_name))
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired,
                OSError, SchedulerError) as exc:
            err_path.write_text("%s: %s\n" % (type(exc).__name__, exc))
            return self._result(node, item, 127, str(err_path), [], started)

    def _from_records(self, node: "Node", item: Item, records: list[dict],
                      started: float, fallback_log: str) -> dict:
        if not records:
            return self._result(node, item, 127, fallback_log, [], started)
        rc = 0
        cases: list[dict] = []
        logs = []
        for rec in records:
            if rec.get("rc"):
                rc = max(rc, int(rec["rc"]))
            cases.extend(rec.get("cases") or [])
            if rec.get("log"):
                logs.append(rec["log"])
        log = ";".join(logs) if logs else fallback_log
        return self._result(node, item, rc, log, cases, started)


def _read_jsonl_text(text: str) -> list[dict]:
    rows = []
    for line in text.splitlines():
        if line.strip():
            rows.append(json.loads(line))
    return rows


# ---------------------------------------------------------------------------
# scheduler
# ---------------------------------------------------------------------------

@dataclass
class Node:
    name: str
    transport: str
    cores: int
    slots: int
    vivado: bool = False
    inflight: dict = field(default_factory=dict)
    peak_inflight: int = 0
    queue_depth: int = 0
    longest_remaining_s: float = 0.0
    items: int = 0
    wall_s: float = 0.0
    slots_history: list = field(default_factory=list)
    probe_errors: int = 0


class Scheduler:
    """Global FIFO-ish queue + completion-driven stealing, slot-bounded."""

    def __init__(self, nodes: list[Node], executor, probe=None,
                 probe_interval: int = SLOT_PROBE_INTERVAL_S,
                 vivado_root: str = VIVADO_ROOT_DEFAULT,
                 now=time.monotonic):
        self.nodes = nodes
        self.executor = executor
        self.probe = probe
        self.probe_interval = max(0, int(probe_interval))
        self.vivado_root = vivado_root
        self.lock = threading.Condition()
        self.queue: list[Item] = []
        self.results: list[dict] = []
        self.timeline: list[dict] = []
        self.stopping = False
        self.aborted: str | None = None
        self.queue_depth_max = 0
        self.probe_errors: list[str] = []
        self._now = now
        self._t0 = now()

    # -- queue -------------------------------------------------------------
    def submit(self, items: list[Item]) -> None:
        with self.lock:
            self.queue.extend(items)
            self.queue.sort(key=lambda it: (-it.est_s, it.item_id))
            self._sample_depth_locked()
            self.lock.notify_all()

    def _sample_depth_locked(self) -> None:
        self.queue_depth_max = max(self.queue_depth_max, len(self.queue))

    def _remaining_locked(self, node: Node) -> float:
        now = self._now()
        remaining = 0.0
        for rec in node.inflight.values():
            remaining = max(remaining,
                            max(0.0, rec["item"].est_s - (now - rec["start"])))
        return remaining

    def _pick_locked(self, node: Node) -> Item | None:
        if not self.queue or len(node.inflight) >= node.slots:
            return None
        # Tail spread (user 2026-12-05): a node that is keeping exactly one
        # long item alive should top up with the shortest waiting group.
        if len(node.inflight) == 1:
            only = next(iter(node.inflight.values()))["item"]
            if only.long:
                return min(self.queue, key=lambda it: (it.est_s, it.item_id))
        return self.queue[0]

    def _take_locked(self, node: Node, item: Item) -> None:
        if len(node.inflight) >= node.slots:  # hard invariant (shrink-safe)
            raise SchedulerError("%s: dispatch beyond slots (%d >= %d)"
                                 % (node.name, len(node.inflight), node.slots))
        depth = len(self.queue)
        node.queue_depth = max(node.queue_depth, depth)
        self._sample_depth_locked()
        self.queue.remove(item)
        node.inflight[item.item_id] = {"item": item, "start": self._now()}
        node.peak_inflight = max(node.peak_inflight, len(node.inflight))
        node.longest_remaining_s = max(node.longest_remaining_s,
                                       self._remaining_locked(node))
        self.timeline.append({
            "t": round(self._now() - self._t0, 3), "event": "start",
            "node": node.name, "item": item.item_id, "long": item.long,
            "est_s": item.est_s, "queue_depth": depth,
            "inflight": len(node.inflight), "slots": node.slots})

    def _finish_locked(self, node: Node, item: Item, result: dict) -> None:
        rec = node.inflight.pop(item.item_id, None)
        if rec is None:
            return
        wall = max(0.0, self._now() - rec["start"])
        node.items += 1
        node.wall_s += wall
        node.longest_remaining_s = max(node.longest_remaining_s,
                                       self._remaining_locked(node))
        result = dict(result)
        result.setdefault("wall_s", round(wall, 3))
        self.results.append(result)
        self.timeline.append({
            "t": round(self._now() - self._t0, 3), "event": "end",
            "node": node.name, "item": item.item_id,
            "rc": result.get("rc"), "wall_s": result.get("wall_s"),
            "inflight": len(node.inflight), "slots": node.slots})
        self.lock.notify_all()

    # -- probing -----------------------------------------------------------
    def _apply_probe(self, node: Node, info: dict) -> None:
        with self.lock:
            cores = int(info.get("cores") or node.cores)
            vivado = bool(info.get("vivado"))
            slots = slots_for(cores, vivado)
            changed = (cores, vivado, slots) != (node.cores, node.vivado,
                                                 node.slots)
            node.cores, node.vivado, node.slots = cores, vivado, slots
            if changed:
                node.slots_history.append(
                    (round(self._now() - self._t0, 3), slots))
                self.timeline.append({
                    "t": round(self._now() - self._t0, 3),
                    "event": "slots", "node": node.name,
                    "cores": cores, "vivado": vivado, "slots": slots,
                    "inflight": len(node.inflight)})
            self.lock.notify_all()

    def _initial_probe(self) -> None:
        if not self.probe:
            for node in self.nodes:
                node.slots_history.append((0.0, node.slots))
            return

        def one(node: Node) -> tuple[Node, dict]:
            try:
                return node, self.probe(node)
            except Exception as exc:  # noqa: BLE001 - fail closed, name it
                raise SchedulerError("%s: probe failed: %s" % (node.name, exc))

        with ThreadPoolExecutor(max_workers=max(1, min(8, len(self.nodes)))) as pool:
            for node, info in pool.map(one, self.nodes):
                self._apply_probe(node, info)
        for node in self.nodes:
            if not node.slots_history:
                node.slots_history.append((0.0, node.slots))

    def _reprobe(self) -> None:
        def one(node: Node) -> tuple[Node, dict | None, str | None]:
            try:
                return node, self.probe(node), None
            except Exception as exc:  # noqa: BLE001 - keep last known slots
                return node, None, "%s: reprobe failed: %s" % (node.name, exc)

        with ThreadPoolExecutor(max_workers=max(1, min(8, len(self.nodes)))) as pool:
            for node, info, error in pool.map(one, self.nodes):
                if error:
                    with self.lock:
                        node.probe_errors += 1
                        self.probe_errors.append(error)
                elif info is not None:
                    self._apply_probe(node, info)
                with self.lock:
                    node.longest_remaining_s = max(
                        node.longest_remaining_s, self._remaining_locked(node))

    # -- threads -----------------------------------------------------------
    def _node_loop(self, node: Node) -> None:
        try:
            while True:
                with self.lock:
                    while True:
                        if self.aborted:
                            return
                        item = self._pick_locked(node)
                        if item is not None:
                            self._take_locked(node, item)
                            break
                        if self.stopping and not self.queue:
                            return
                        self.lock.wait(0.2)
                result = self.executor(node, item)
                with self.lock:
                    self._finish_locked(node, item, result)
        except Exception as exc:  # noqa: BLE001 - abort the whole round loudly
            with self.lock:
                self.aborted = "%s: %s: %s" % (node.name, type(exc).__name__,
                                               exc)
                self.lock.notify_all()

    def _monitor(self, done: threading.Event) -> None:
        if not self.probe or not self.probe_interval:
            return
        next_at = self._now() + self.probe_interval
        while not done.is_set():
            time.sleep(min(0.2, self.probe_interval / 10.0))
            if done.is_set() or self._now() < next_at:
                continue
            next_at += self.probe_interval
            self._reprobe()

    def run(self, items: list[Item]) -> dict:
        self._initial_probe()
        self.submit(items)
        with self.lock:
            self.stopping = True
            self.lock.notify_all()
        done = threading.Event()
        # Per-node concurrency (m20-infra-044): one worker thread cannot keep a
        # node's slots busy (take → execute → take serialises every item).  Spawn
        # a **fixed upper bound** of workers per node = the widest slot count the
        # node can offer (Vivado absent).  Live concurrency stays bounded by
        # ``_pick_locked``/``_take_locked`` against ``node.slots``, so a Vivado
        # shrink makes idle threads stop picking (in-flight items finish) and a
        # grow lets the waiting threads resume — no per-resize thread churn and
        # no slot-accounting leak.
        # Priority start (user 2026-12-06): the ics nodes are first in line
        # (they have no Vivado), then the server nodes, then zzx202.  Start
        # each priority group and give it a moment to claim its share of the
        # queue; otherwise the first two large-slot nodes swallow every item
        # and the rest stay idle (observed 68/68 on server207+208).
        def _prio(name: str) -> int:
            if name.startswith("ics"):
                return 0
            if name.startswith("server"):
                return 1
            return 2

        groups: dict[int, list] = {0: [], 1: [], 2: []}
        for node in self.nodes:
            groups[_prio(node.name)].append(node)
        threads = []
        for pri in (0, 1, 2):
            group_threads = []
            for node in groups[pri]:
                width = max(1, node.slots, slots_for(node.cores, False))
                group_threads.extend(
                    threading.Thread(target=self._node_loop, args=(node,),
                                     name="sched-%s-%02d" % (node.name, idx),
                                     daemon=True)
                    for idx in range(width))
            for thread in group_threads:
                thread.start()
            threads.extend(group_threads)
            if pri < 2 and group_threads and self.queue:
                time.sleep(1.0)
        monitor = threading.Thread(target=self._monitor, args=(done,),
                                   name="sched-monitor", daemon=True)
        monitor.start()
        for thread in threads:
            thread.join()
        done.set()
        monitor.join(timeout=max(1.0, self.probe_interval / 10.0 + 1.0))
        if self.aborted:
            raise SchedulerError(self.aborted)
        return self.report()

    def report(self) -> dict:
        with self.lock:
            elapsed = round(self._now() - self._t0, 3)
            nodes = []
            for node in self.nodes:
                nodes.append({
                    "name": node.name, "transport": node.transport,
                    "cores": node.cores, "vivado": node.vivado,
                    "slots": node.slots, "peak_inflight": node.peak_inflight,
                    "queue_depth": node.queue_depth,
                    "longest_remaining_s": round(node.longest_remaining_s, 3),
                    "items": node.items, "wall_s": round(node.wall_s, 3),
                    "slots_history": list(node.slots_history),
                    "probe_errors": node.probe_errors})
            return {"scheduler": "workqueue",
                    "probe_interval_s": self.probe_interval,
                    "wall_s": elapsed, "queue_depth_max": self.queue_depth_max,
                    "nodes": nodes, "probe_errors": list(self.probe_errors),
                    "timeline": list(self.timeline),
                    "results": list(self.results)}


# ---------------------------------------------------------------------------
# self-test
# ---------------------------------------------------------------------------

def _item(item_id: str, est: float, seconds: float, cases: list[str] | None = None
          ) -> Item:
    return Item(item_id=item_id, scope="selftest", suite="sleep",
                cases=list(cases or []), est_s=float(est),
                commands=[_cmd("sleep %g" % seconds, int(seconds) + 30,
                               kind="sleep")],
                long=float(est) >= SHORT_GROUP_MAX_S, timeout_s=int(seconds) + 30)


def _timeline_events(report: dict, event: str) -> list[dict]:
    return [row for row in report["timeline"] if row["event"] == event]


def _same_node_overlap(timeline: list[dict]) -> int:
    """Max number of items in flight at once on any single node."""
    live: dict[str, int] = {}
    peak = 0
    for row in sorted(timeline, key=lambda r: (r["t"], r["event"] != "end")):
        node = row["node"]
        live[node] = live.get(node, 0) + (1 if row["event"] == "start" else -1)
        peak = max(peak, live[node])
    return peak


def cmd_selftest(args: argparse.Namespace) -> int:
    tmp_root = Path(args.tmp_root) if args.tmp_root else None
    if tmp_root is not None:
        tmp_root.mkdir(parents=True, exist_ok=True)
    base = Path(tempfile.mkdtemp(prefix="longrace-sched-selftest-",
                                 dir=tmp_root))
    checks: list[tuple[str, bool, str]] = []
    report: dict = {}

    # 1) slot table (user 2026-12-05 numbers)
    for cores, vivado, want in ((64, True, 16), (64, False, 48),
                                (40, True, 10), (40, False, 30),
                                (16, True, 4), (16, False, 12),
                                (1, False, 1), (2, False, 1)):
        got = slots_for(cores, vivado)
        checks.append(("slots(cores=%d, vivado=%s) = %d" % (cores, vivado, want),
                       got == want, "got=%d" % got))

    # 1b) remote wait budget must outlast the node-side ``timeout`` (F1).
    for tmo in (60, 14520, 4 * 3600):
        budget = _remote_timeout(Item(item_id="t", scope="s", suite="s",
                                      cases=[], est_s=1.0, commands=[],
                                      long=False, timeout_s=tmo))
        want_min = tmo + EXECUTOR_GRACE_S
        checks.append(("remote ssh timeout >= item budget (timeout_s=%d)" % tmo,
                       budget >= want_min,
                       "got=%d want>=%d" % (budget, want_min)))

    # 1c) per-item job commands carry the runner artifact path (F2 plumbing).
    art_cmd = _cmd("python3 runner.py --json-out .dadao/x.json --only a", 60)
    checks.append(("job command records --json-out artifact path",
                   art_cmd["json_out"] == ".dadao/x.json",
                   "json_out=%r" % art_cmd["json_out"]))
    compound = ("mkdir -p .longrace/logs/x && python3 r.py "
                "--json-out .longrace/x.json --only a")
    rewritten = _rewrite_outputs(compound, "s1")
    checks.append(("compound command keeps `&&` a shell operator, not an arg",
                   "mkdir -p .longrace/logs/x && python3 r.py" in rewritten
                   and "'&&'" not in rewritten
                   and ".longrace/x.json.s1" in rewritten, rewritten))


    # 2) Vivado probe: a real (fake-binary) process under a fake Xilinx root.
    fake_root = base / "tools" / "Xilinx" / "2025.1"
    exe = fake_root / "Vivado" / "bin" / "vivado"
    exe.parent.mkdir(parents=True, exist_ok=True)
    exe.write_text("#!/bin/sh\nsleep 60\n")
    exe.chmod(0o755)
    proc = subprocess.Popen([str(exe)], start_new_session=True,
                            stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL)
    try:
        info_on = probe_local(str(fake_root))
        checks.append(("fake vivado process detected on cmdline",
                       info_on["vivado"] is True, repr(info_on)))
        checks.append(("vivado => slot = floor(cores/4)",
                       slots_for(info_on["cores"], info_on["vivado"])
                       == max(1, info_on["cores"] // 4),
                       "cores=%d slots=%d" % (
                           info_on["cores"],
                           slots_for(info_on["cores"], info_on["vivado"]))))
    finally:
        try:
            os.killpg(os.getpgid(proc.pid), 15)
        except ProcessLookupError:
            pass
        proc.wait(timeout=10)
    info_off = probe_local(str(fake_root))
    checks.append(("vivado exit => 3/4 slots again",
                   info_off["vivado"] is False
                   and slots_for(info_off["cores"], False)
                   == max(1, info_off["cores"] * 3 // 4),
                   "vivado=%s cores=%d" % (info_off["vivado"],
                                           info_off["cores"])))

    # 3) tail spread unit check: one long in flight + queue [long, short].
    nodes = resolve_nodes("fake-a:local@3 fake-b:local@2")
    sched = Scheduler(nodes, executor=lambda node, item: {"rc": 0}, probe=None)
    node_a = nodes[0]
    long_item = Item(item_id="L0", scope="s", suite="s", cases=[], est_s=20,
                     commands=[], long=True, timeout_s=10)
    node_a.inflight["L0"] = {"item": long_item, "start": time.monotonic()}
    longer = Item(item_id="L1", scope="s", suite="s", cases=[], est_s=12,
                  commands=[], long=True, timeout_s=10)
    short = Item(item_id="S0", scope="s", suite="s", cases=[], est_s=1,
                 commands=[], long=False, timeout_s=10)
    sched.queue = [longer, short]
    picked = sched._pick_locked(node_a)
    checks.append(("tail spread picks the short group over a queued long",
                   picked is not None and picked.item_id == "S0",
                   "picked=%s" % (picked.item_id if picked else None)))
    node_a.inflight["L0"]["start"] = time.monotonic()
    node_a.slots = 1
    checks.append(("slot-full node gets no task",
                   sched._pick_locked(node_a) is None,
                   "slots=1 inflight=1"))

    # 4) per-node concurrency: one 20 s task + three 1 s tasks on 2×3-slot
    #    nodes.  peak_inflight must be >1 **within one node** (the old
    #    one-thread-per-node loop gave exactly 1 everywhere).
    repo = base / "fake-repo"
    repo.mkdir()
    nodes = resolve_nodes("fake-a:local@4 fake-b:local@4")
    executor = WorkerExecutor(repo, "selftest")
    sched = Scheduler(nodes, executor, probe=None)
    items = [_item("long", 20, 20), _item("s1", 1, 1), _item("s2", 1, 1),
             _item("s3", 1, 1)]
    report = sched.run(items)
    starts = _timeline_events(report, "start")
    ends = _timeline_events(report, "end")
    long_start = next((r["t"] for r in starts if r["item"] == "long"), None)
    long_end = next((r["t"] for r in ends if r["item"] == "long"), None)
    short_starts = [r["t"] for r in starts if r["item"].startswith("s")]
    wall = report["wall_s"]
    checks.append(("long task dispatched first", bool(starts)
                   and starts[0]["item"] == "long",
                   "first=%s" % (starts[0]["item"] if starts else None)))
    checks.append(("long task started at t=0", long_start is not None
                   and long_start < 0.5, "t=%s" % long_start))
    checks.append(("short tasks run while the long task is in flight",
                   bool(short_starts) and long_end is not None
                   and max(short_starts) < long_end,
                   "short_starts=%s long_end=%s" % (short_starts, long_end)))
    overlap = 0
    inflight_peak = 0
    for row in sorted(report["timeline"], key=lambda r: (r["t"], r["event"] != "end")):
        overlap += 1 if row["event"] == "start" else -1
        inflight_peak = max(inflight_peak, overlap)
    checks.append(("work stealing keeps 2 slots busy",
                   inflight_peak >= 2, "peak=%d" % inflight_peak))
    per_node_peak = {}
    for row in report["nodes"]:
        per_node_peak[row["name"]] = row["peak_inflight"]
    checks.append(("one node runs ≥2 items concurrently (peak_inflight>1)",
                   max(per_node_peak.values(), default=0) >= 2,
                   "peak=%s slots=%s" % (
                       per_node_peak,
                       {n["name"]: n["slots"] for n in report["nodes"]})))
    checks.append(("timeline shows same-node start overlap",
                   _same_node_overlap(report["timeline"]) >= 2,
                   "max_same_node_overlap=%d"
                   % _same_node_overlap(report["timeline"])))
    checks.append(("wall ≈ 20 s, not serial 23 s",
                   wall < 22.5, "wall=%ss" % wall))
    checks.append(("every node reports the new fields",
                   all({"slots", "vivado", "peak_inflight", "queue_depth",
                        "longest_remaining_s"} <= set(row)
                       for row in report["nodes"]),
                   json.dumps([sorted(row) for row in report["nodes"]])))
    checks.append(("report keeps vivado booleans",
                   all(isinstance(row["vivado"], bool)
                       for row in report["nodes"]), "ok"))

    # 5) dynamic slots: reprobe flips vivado on (shrink) then off (grow).
    dyn = resolve_nodes("fake-dyn:local@4")
    state = {"vivado": False}
    dyn_exec = WorkerExecutor(repo, "selftest-dyn")
    dyn_sched = Scheduler(
        dyn, dyn_exec, probe=lambda node: {"cores": 4,
                                           "vivado": state["vivado"]},
        probe_interval=1)
    dyn_items = [_item("d%02d" % i, 1, 0.5) for i in range(18)]

    def toggler() -> None:
        time.sleep(0.9)
        state["vivado"] = True
        time.sleep(1.2)
        state["vivado"] = False

    flip = threading.Thread(target=toggler, daemon=True)
    flip.start()
    dyn_report = dyn_sched.run(dyn_items)
    history = [s for _t, s in dyn_report["nodes"][0]["slots_history"]]
    checks.append(("Vivado appears => slots shrink to 1", 1 in history,
                   "slots_history=%s" % history))
    checks.append(("Vivado exits => slots grow back to 3",
                   history and history[-1] == 3,
                   "slots_history=%s" % history))
    # A shrink cannot evict in-flight items, so ``end`` rows may briefly show
    # inflight > slots; the dispatch invariant is on every **start** row (the
    # hard assertion in ``_take_locked``).  Also prove the assertion itself by
    # forcing an over-capacity take and expecting SchedulerError.
    dyn_starts = [r for r in dyn_report["timeline"] if r["event"] == "start"]
    checks.append(("shrink never over-dispatches a node (start rows respect slots)",
                   all(r["inflight"] <= r["slots"] for r in dyn_starts),
                   "starts=%d" % len(dyn_starts)))
    probe_node = dyn[0]
    probe_node.slots = 1
    probe_item = _item("hard", 1, 0.1)
    probe_node.inflight = {"x": {"item": probe_item, "start": time.monotonic()}}
    try:
        dyn_sched._take_locked(probe_node, probe_item)
        raised = False
    except SchedulerError:
        raised = True
    checks.append(("_take_locked hard assertion rejects over-capacity dispatch",
                   raised, "raised=%s" % raised))

    # 6) items_from_members: short packing + long case separately.
    class _M:
        scope = "tiny-qemu-system"
        suite = "embench"
        key = ("tiny-qemu-system", "embench")
        case_schema = "embench"
        case_source = "x.json"
        cmd = ("python3 runner.py --json-out .dadao/x.json --work-dir .work/x")
        pending_dep = ""
        always_run = False

    history_cases = {_M.key: [("a", 100.0), ("b", 100.0), ("c", 100.0),
                              ("d", 100.0), ("long", 1200.0)]}
    items = items_from_members([_M()], {_M.key}, history_cases, {_M.key: 500},
                               lambda m: 3600, short_group_max_s=900)
    short_items = [it for it in items if not it.long]
    long_items = [it for it in items if it.long]
    checks.append(("short cases packed into groups ≤15 min",
                   bool(short_items) and all(it.est_s <= 900 for it in short_items)
                   and sum(len(it.cases) for it in short_items) == 4,
                   "groups=%s" % [(it.item_id, it.est_s, it.cases)
                                  for it in short_items]))
    checks.append(("long case is its own item",
                   len(long_items) == 1 and long_items[0].cases == ["long"],
                   "long=%s" % [it.cases for it in long_items]))
    group_cmds = [c["argv"][-1] for it in short_items for c in it.commands]
    checks.append(("group commands carry per-item output paths",
                   bool(group_cmds) and all("-g01" in cmd for cmd in group_cmds)
                   and all("--work-dir" in cmd for cmd in group_cmds),
                   "commands=%d" % len(group_cmds)))

    # 7) worker parse() recognizes every artifact schema (per-case backfill).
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

    fails = sum(0 if ok else 1 for _name, ok, _detail in checks)
    for name, ok, detail in checks:
        print("  [%s] %s (%s)" % ("PASS" if ok else "FAIL", name, detail))
    print("longrace_sched --self-test: %s (%d/%d)"
          % ("PASS" if fails == 0 else "FAIL", len(checks) - fails,
             len(checks)))
    out = base / "sched-report.json"
    out.write_text(json.dumps({"static": report, "dynamic": dyn_report},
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


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="longrace 节点调度层（Vivado slot + work-stealing）")
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--keep", action="store_true")
    ap.add_argument("--selftest-dir", default=None)
    ap.add_argument("--tmp-root", default=None)
    ap.add_argument("--vivado-root", default=VIVADO_ROOT_DEFAULT)
    args = ap.parse_args(argv)
    if args.self_test:
        return cmd_selftest(args)
    ap.error("nothing to do; pass --self-test (this module is driven by longrace.py)")


if __name__ == "__main__":
    sys.exit(main())

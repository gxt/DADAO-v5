#!/usr/bin/env python3
"""longrace_sched.py — worker 池 + 中心队列调度。

本模块是 ``longrace.py`` 的**调度层**，只负责「把 case 分给 worker、按 worker
回收结果 / 心跳 / 判死重派」，不改变 ``longrace_matrix`` 的成员语义、单例筛选、
marathon 与预构建。

用户口径（2026-12-06，逐条落在实现里）：

* **中心队列 + worker 池**：调度器只持有 ``pending``（中心队列）与 worker 表；
  每个 worker **一次取 1 个 case**，跑完（含 rc≠0 / timeout / 出错）立即再申请；
  只有「``pending`` 为空且没有在跑 case」时调度器才向 worker 下发 ``stop``。
  旧的「全局队列 + 每节点线程先到先得 + ``stopping and not queue`` 提前退出」
  模型已删除（的 215→107 bug 即由此而来）。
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
* **共享写点按节点串行（lane）**：``Item.lane`` 非空的 item（Linux
  套件的 ``headers_install`` / 非 reuse 的内核构建写共享内核构建树；未给私有
  ``--work-dir`` 时 LTP 构建与镜像写共享 suite 根）在同一节点上**同时最多一个**；
  被挡住的 item 留在中心队列里按原顺序等 lane 释放后再派，**不是**失败后重试。
  不同节点、不同 lane 仍并行。
* **case 级超时分档（三平台分开）**：QEMU = 10800 s、gem5 = 32400 s、
  RTL（chipyard）= 32400 s（gem5 与 RTL 同，当前 3/9/9 h）。平台判定：以成员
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
import tomllib
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_REPO_ROOT = _HERE.parents[1]
sys.path.insert(0, str(_HERE))
sys.path.insert(0, str(_HERE / "lib"))
sys.path.insert(0, str(_REPO_ROOT / "sdd" / "flow"))

import case_ids  # noqa: E402  (canonical embench case id)
import l3_run  # noqa: E402  (node inventory + worker protocol single source)
import longrace_matrix as matrix  # noqa: E402  (CASE_EXCLUDE single source)
import manifest_data  # noqa: E402  (first-level .manifests.toml components)
import node_corpora  # noqa: E402  (corpus list shared with sync_node_repo.sh)


def _env_int(name: str, default: int) -> int:
    """Env override for the startup knobs (evidence injection)."""
    raw = os.environ.get(name)
    if raw is None or raw == "":
        return default
    try:
        return int(raw)
    except ValueError:
        return default

# --- 固定 worker 数（用户 2026-12-06）：静态属性，不查 Vivado 进程 ------------
VIVADO_NODES = frozenset({"server207", "server208", "zzx202"})
WORKER_DIVISOR_VIVADO = 4
WORKER_DIVISOR_PLAIN = 2

# --- 心跳（用户 2026-12-06 修正）：3 min 一次，**5 个周期**（15 min）未心跳才判死
HEARTBEAT_INTERVAL_S = 180
HEARTBEAT_MISS_LIMIT = 5
NODE_PROBE_INTERVAL_S = 30          # 失联节点的恢复探测间隔
NODE_LOST_WAIT_S = 1800             # 节点长时间不可用后把 parked case 定为 NODE_LOST

# --- case 级超时分档（qemu 3 h / gem5 9 h / RTL 9 h）---
PLATFORM_CASE_TIMEOUT_S = {"qemu": 10800, "gem5": 32400, "rtl": 32400}
PLATFORM_FALLBACK_ORDER = ("rtl", "gem5", "qemu")

MEMBER_EST_FALLBACK_S = 1800.0     # 无历史墙钟时，派单顺序的保守估计
EXECUTOR_GRACE_S = 120             # worker 侧 timeout + 该余量 = 调度器兜底
MAX_WORKER_RESTARTS = 3            # 断开的 worker 最多重启次数（防死循环）
WORKER_RESTART_DELAY_S = 2.0
MONITOR_INTERVAL_S = 0.5
MAX_CASE_ATTEMPTS = 3              # 同一 case 最多重派次数（判死重入队）

# worker 启动并发 + ssh 连接复用（用户 2026-12-07）---------
# 节点 sshd 默认 ``MaxStartups 10:30:100``：10 并发 ssh 0 失败、20 并发 3/4
# 失败（复核实测）。046 的 worker 池每节点同时起 16–20 条
# ssh，正好压在 sshd 认证阶段的并发上限上（``Connection closed``）。对策：
#   * 连接复用（优先）：每节点预建 ceil(workers/8) 条 ControlMaster
#     （sshd ``MaxSessions`` 默认 10，一条连接最多 10 条会话），worker 的
#     持久 ssh 会话按序号分摊 ⇒ 20 worker 只 3 次握手；
#   * 分批兜底：每节点同时最多 SPAWN_MAX_PER_NODE 个「已发起未注册」的
#     worker，其余排队（复用建不起来时仍不超过 sshd 的安全并发）；
#   * 开关都可被环境变量覆盖，证据脚本据此注入旧行为（20 并发/关复用）。
SPAWN_MAX_PER_NODE = _env_int("LONGRACE_SPAWN_MAX_PER_NODE", 6)
SSH_MUX = _env_int("LONGRACE_SSH_MUX", 1) != 0
SSH_MUX_PERSIST_S = _env_int("LONGRACE_SSH_MUX_PERSIST_S", 600)
# sshd 默认 MaxSessions=10：一条 ControlMaster 连接最多承载 10 条会话。
# 20 worker/节点的节点需要 3 条 mux 连接（≤8 会话/连接），仍只 3 次握手。
MUX_SESSIONS_PER_MASTER = max(1, _env_int("LONGRACE_MUX_SESSIONS_PER_MASTER", 8))
# ControlPath 是 unix socket，路径上限 ~108 字节；默认落在本次 run 目录。
# 仓库路径过长（如深目录 worktree）时可用 LONGRACE_CM_DIR 指到短目录。
CM_DIR = os.environ.get("LONGRACE_CM_DIR") or ""
# sshd 认证阶段被拒 / mux 会话超限时 ssh 客户端写进 stderr 的固定串。
_TRANSPORT_ERROR_MARKERS = {
    "connection_closed": ("Connection closed", "Connection reset by peer"),
    # mux 会话超过 sshd MaxSessions 时客户端报这两个（必须计数，不得靠重试掩盖）
    "mux_refused": ("Session open refused by peer",
                    "administratively prohibited"),
    "kex": ("kex_exchange_identification", "ssh_exchange_identification"),
}

# 任务项可选中的 case 选择开关（与 longrace_matrix 的 case_schema 对齐）。
_SELECTOR = {
    "inst": "--id",
    "arch": "--case",
    "libc": "--filter",
    "llvm": "--only",
    "embench": "--only",
    "ansibench": "--only",
    "picolibc": "--only",
    "suite": "--only",
    "idl": "--only",
}

# 正则选择器（libc 的 --filter、llvm 的 --only、user-embench 的 --filter）：
# 逐 case 命令必须锚定并转义，否则 '.' 之类的 case 字符会多命中别的 case。
_REGEX_SELECTOR_SCHEMAS = frozenset({"libc", "llvm"})

# 平台 case 超时下发给驱动的单例预算。这 7 个驱动把单例
# 预算默认成 60/300/600 s，而调度器按平台给 10800/32400/32400 s；逐 case 命令
# 不传就会被驱动自己的默认值掐死（第三轮 38 个 embench 60.0 s TIMEOUT）。
_TIMEOUT_SCHEMAS = frozenset({"embench", "ansibench", "libc", "llvm"})
_TIMEOUT_SCALE_SCHEMAS = frozenset({"picolibc"})
PICOLIBC_CASE_BASE_S = 60   # picolibc 的 `--timeout-scale` 基线（每例 60 s）

# `inst`/`idl` 驱动按平台各有一把预算标志（`run_inst_tiny.py` 缺省 1800/
# 3600/7200 s，`idl_four_way.py` 120/300/900 s）；`arch` 用统一 `--timeout`
# （缺省 qemu/gem5 10 s、rtl 600 s）。逐 case 命令不显式传值，驱动内部就会
# 用自带默认值先杀掉长例，与调度器 10800/32400/32400 s 的口径不一致
#
_PLATFORM_TIMEOUT_FLAGS = {"qemu": "--timeout-qemu", "gem5": "--timeout-gem5",
                           "rtl": "--timeout-chipyard"}

# ---------------------------------------------------------------------------
# verdict 词表归一
#
# 各套件驱动的 JSON class 词表不一致：libc/llvm 用**小写**
# ``pass``/``fail``/``blocked``/``known-fail``，picolibc 用 ``pass``，
# arch 用大写 ``PASS``/``GAP``。成员聚合只认大写 PASS 时，全 pass 的成员被
# 判红（第三轮 llvm 208/214 rc=0、libc 320/337 rc=0 却整成员红）。
# 这里做**唯一**归一入口：报告与成员判定都用归一后的词。
# ---------------------------------------------------------------------------
VERDICT_PASS = "PASS"
_VERDICT_ALIASES = {
    "pass": VERDICT_PASS, "passed": VERDICT_PASS, "ok": VERDICT_PASS,
    "gap": VERDICT_PASS,          # arch 的声明式通过（与 l3_run.parse 一致）
    "fail": "FAIL", "failed": "FAIL",
    "known-fail": "KNOWN-FAIL",   # 有 basis 的**已声明**已知失败，不算红
    "blocked": "BLOCKED",
    "excluded": "EXCLUDED", "skipped": "EXCLUDED", "skip": "EXCLUDED",
    "not-applicable": "NOT-APPLICABLE", "n/a": "NOT-APPLICABLE",
    "timeout": "TIMEOUT", "timed-out": "TIMEOUT",
}
# 非红判定：只有 PASS / BLOCKED / EXCLUDED / KNOWN-FAIL / NOT-APPLICABLE 不算红；
# 其余（FAIL / TIMEOUT / MISSING / 未知词）一律红，且在报告里点名。
VERDICT_COUNT_KEYS = ("pass", "fail", "blocked", "timeout", "excluded",
                      "known_fail", "not_applicable")
_COUNT_BY_VERDICT = {"PASS": "pass", "FAIL": "fail", "BLOCKED": "blocked",
                     "TIMEOUT": "timeout", "EXCLUDED": "excluded",
                     "KNOWN-FAIL": "known_fail",
                     "NOT-APPLICABLE": "not_applicable"}


def normalize_verdict(value) -> str:
    """归一 verdict 词表：大小写/同义词 → 大写判定词；未知值原样大写。"""
    text = str(value if value is not None else "").strip().lower()
    text = text.replace("_", "-").replace(" ", "-")
    if not text:
        return "UNKNOWN"
    return _VERDICT_ALIASES.get(text, text.upper())


def verdict_counts(cases) -> dict:
    """Count normalized verdicts; unknown/MISSING words land in ``fail`` (red)."""
    counts = {key: 0 for key in VERDICT_COUNT_KEYS}
    for case in cases or []:
        norm = normalize_verdict(case.get("verdict_norm")
                                 or case.get("verdict"))
        counts[_COUNT_BY_VERDICT.get(norm, "fail")] += 1
    return counts


def member_status(counts: dict) -> str:
    """有 FAIL 才红；TIMEOUT 红；只有 BLOCKED/EXCLUDED/KNOWN-FAIL 不算红。"""
    if counts.get("fail"):
        return "FAIL"
    if counts.get("timeout"):
        return "TIMEOUT"
    if counts.get("blocked"):
        return "BLOCKED"
    if counts.get("excluded"):
        return "EXCLUDED"
    if counts.get("not_applicable"):
        return "NOT-APPLICABLE"
    return VERDICT_PASS


# 成员「列 case」的统一入口；驱动只做发现、不构建、不执行。
CATALOG_FLAG = "--list-cases"
CATALOG_TIMEOUT_S = 600

# idl 四方成员的独立清单（与 tdd/inst 的 case 全集相等，四way驱动自校验）。
IDL_MANIFEST_REL = ("idl", "data", "idl_exec_cases.toml")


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
    run all engines, so QEMU's 10800 s is the conservative per-case bound there.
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
# producer -> consumer sync / preflight (unchanged semantics)
# ---------------------------------------------------------------------------

def required_products(items: list["Item"]) -> list[str]:
    """Artifacts a run set needs on every remote node (producer→consumer)."""
    req: set[str] = set()
    for item in items:
        for cmd in item.commands:
            text = " ".join(cmd.get("argv") or [])
            req.add(".dadao/cross-toolchain/bin/clang")
            if "tdd/ee-user/" in text or "--link-mode" in text:
                req.add(".work/source/musl/lib/crt1.o")
                req.add(".work/source/musl/obj/include/bits/alltypes.h")
                req.add(".work/source/musl/obj/src/internal/version.h")
                req.add(".dadao/dadao-linux-musl/lib/libc.a")
                req.add(".dadao/dadao-unknown-elf/lib/libc.a")
            if "run_picolibc_tests_tiny" in text:
                req.add(".dadao/dadao-unknown-elf/lib/libc.a")
            if "kernel/tools/linux/suite/run_suite.py" in text:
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
    script = Path(repo) / "sdd" / "flow" / "sync_node_artifacts.sh"
    log = Path(log_dir) / "longrace-sync-artifacts.log"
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
# node corpus source-state preflight
# ---------------------------------------------------------------------------

def _manifest_component_meta(repo) -> dict[str, dict]:
    try:
        components = manifest_data.load_components(repo)
    except manifest_data.ManifestError:  # self-test repos may carry no manifest
        return {}
    return {name: comp for name, comp in components.items() if comp.get("enabled")}


def _cd_expr(path: str) -> str:
    """Shell expression for ``cd`` that also expands a leading ``~/``."""
    if path == "~":
        return '"$HOME"'
    if path.startswith("~/"):
        return '"$HOME"/' + shlex.quote(path[2:])
    return shlex.quote(path)


def _source_state_script(corpus: "node_corpora.Corpus", base: str) -> str:
    """One node-side check: absent tree => NA, else ``--source-state``."""
    git_dir = shlex.quote(corpus.source_rel + "/.git")
    lines = [
        "cd %s 2>/dev/null || { echo NODE-BASE-MISSING; exit 9; }"
        % _cd_expr(base),
        "if [ ! -e %s ]; then echo CORPUS-ABSENT; exit 0; fi" % git_dir,
    ]
    if corpus.probe:
        lines.append(
            "if [ ! -d %s ]; then echo CORPUS-ABSENT; exit 0; fi"
            % shlex.quote(corpus.source_rel + "/" + corpus.probe))
    lines.append(
        "DADAO_SOURCE_ROOT=%s python3 sdd/flow/check_patch_tree.py "
        "--source-state %s"
        % (shlex.quote(corpus.source_root), shlex.quote(corpus.component)))
    return "\n".join(lines)


def preflight_nodes_source_state(repo, log_dir, nodes,
                                 remote_repo: str | None = None,
                                 timeout: int = 300,
                                 jobs: int | None = None) -> list[dict]:
    """Fail-closed gate: every node's **corpus source trees** match master.

    One row per (node, corpus), shaped like :func:`run_preflight` rows so the
    caller appends them to ``preflight.tsv`` unchanged.  A tree that is absent
    is ``NOT-APPLICABLE（缺源树）`` (rc=0, not red, consistent with
    ); a present tree whose patch set is not reproduced is a
    FAIL whose group/desc name the node and corpus plus expected/actual, and
    the raw ``check_patch_tree --source-state`` output is in the row's log.
    """
    repo = Path(repo).resolve()
    log_dir = Path(log_dir)
    log_dir.mkdir(parents=True, exist_ok=True)
    meta = _manifest_component_meta(repo)
    remote_base = remote_repo or l3_run.REMOTE_REPO
    tasks = []
    for node in nodes:
        base = str(repo) if node.transport == "local" else remote_base
        for corpus in node_corpora.CORPORA:
            tasks.append((node, corpus, base))

    def _check(task) -> dict:
        node, corpus, base = task
        comp = meta.get(corpus.component, {})
        commit = str(comp.get("commit") or "")
        expected = ("patchless（无补丁集，只验存在）" if comp.get("patchless")
                    else "content=OK（base %s）" % commit[:12])
        started = time.monotonic()
        output, rc, head, content = "", 124, "?", "?"
        note = ""
        try:
            proc = _node_bash(node,
                              _source_state_script(corpus, base),
                              timeout=timeout)
            output = (proc.stdout or "") + (proc.stderr or "")
            rc = proc.returncode
            absent = "CORPUS-ABSENT" in output
            base_missing = "NODE-BASE-MISSING" in output
            if absent:
                verdict, ok, rc = "NOT-APPLICABLE（缺源树）", True, 0
                note = "缺源树，不判红"
            elif base_missing:
                verdict, ok = "FAIL", False
                rc = rc if rc != 0 else 9
                note = "节点仓库不可达（%s）" % base
            elif "patchless; skipped" in output:
                ok = rc == 0
                verdict = "OK" if ok else "FAIL"
                head, content, note = "-", "patchless", "patchless"
            else:
                match = re.search(
                    r"--source-state: \S+: (OK|FAIL) HEAD=(\S+) count=(\d+) "
                    r"clean=(\w+) expected=(\d+) content=(OK|FAIL)", output)
                if match:
                    head, content = match.group(2), match.group(6)
                    ok = match.group(1) == "OK" and rc == 0
                    verdict = "OK" if ok else "FAIL"
                    note = ("count=%s/%s clean=%s"
                            % (match.group(3), match.group(5),
                               match.group(4)))
                else:
                    ok = rc == 0
                    verdict = "OK" if ok else "FAIL"
                    note = "输出无法解析（rc=%d）" % rc
        except subprocess.TimeoutExpired:
            output = "check timed out after %ss" % timeout
            verdict, ok = "FAIL", False
            note = "超时"
        except OSError as exc:          # ssh missing / local spawn failure
            output = "%s: %s" % (type(exc).__name__, exc)
            verdict, ok = "FAIL", False
            note = "无法执行检查"

        safe = re.sub(r"[^A-Za-z0-9_.-]+", "_",
                      "%s-%s" % (node.name, corpus.label))
        log = log_dir / ("longrace-nodes-source-state-%s.log" % safe)
        log.write_text(output or ("rc=%d\n" % rc))
        return {"group": "nodes-source-state:%s:%s"
                         % (node.name, corpus.label),
                "lane": "node:%s" % node.name,
                "desc": ("节点 %s 语料 %s（%s） 期望 %s；实际 HEAD=%s "
                         "content=%s verdict=%s %s"
                         % (node.name, corpus.label, corpus.source_rel,
                            expected, head, content, verdict, note)).strip(),
                "cmd": _source_state_script(corpus, base),
                "rc": rc, "wall_s": round(time.monotonic() - started, 3),
                "log": str(log),
                "status": "PASS" if ok else "FAIL"}

    workers = jobs if jobs else min(16, max(1, len(tasks)))
    with ThreadPoolExecutor(max_workers=max(1, min(workers, len(tasks)))) as pool:
        return list(pool.map(_check, tasks))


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
    # Shared-write lane: non-empty => at most one in-flight item
    # of this lane per **node**.  The Linux suite writes the node's shared kernel
    # build tree (headers_install; the kernel build without --reuse-kernel) and
    # its shared suite root, so two concurrent items corrupt each other.  The
    # scheduler serializes them structurally (never a retry).
    lane: str = ""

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

# 逐 item 私有 work 目录。矩阵 base 里没有 --work-dir 的
# 成员（libc-test / llvm-ts / picolibc）曾让同一成员的 116 个并发 item 共用
# 驱动默认目录（picolibc: meson setup failed rc=1）；这里**无条件**给每个
# item 一个按 (scope, suite, case) 派生的目录，跨成员同 case 名也不互踩。
SCHED_WORK_ROOT = ".longrace/logs/sched"
INST_BOOKS_ROOT = "tdd/inst"


def _work_dir_for(member, case: str, suffix: str) -> str:
    key = getattr(member, "scope", "") or ""
    key = _safe("%s-%s-%s" % (key, getattr(member, "suite", ""), case))
    return "%s/work-%s" % (SCHED_WORK_ROOT, key or suffix)


def _rewrite_outputs(cmd: str, suffix: str,
                     work_dir: str | None = None) -> str:
    """Give each work item private ``--json-out/--json`` and ``--work-dir``.

    ``--work-dir`` is **unconditional**: an existing one is overwritten, a
    missing one is appended, so no two concurrent items share a driver-default
    work directory.
    """
    work = work_dir or ("%s/work-%s" % (SCHED_WORK_ROOT, suffix))
    seen_work = False

    def repl(match: "re.Match[str]") -> str:
        nonlocal seen_work
        flag = match.group("flag")
        value = match.group("val")
        if flag == "--work-dir":
            seen_work = True
            return "%s %s" % (flag, shlex.quote(work))
        return "%s %s" % (flag, shlex.quote(_with_suffix(value, suffix)))
    new = _OUTPUT_FLAG_RE.sub(repl, cmd)
    if not seen_work:
        new = new.rstrip() + " --work-dir " + shlex.quote(work)
    return new


def _has_flag(cmd: str, flag: str) -> bool:
    """True when ``flag`` is already an argv token (``--timeout-gem5`` ≠ it)."""
    return re.search(r"(?:^|\s)%s(?:[=\s]|$)" % re.escape(flag), cmd) is not None


def _gem5_timeout_flag(member) -> str:
    """The gem5-specific budget flag of this driver (gem5 ignores --timeout)."""
    return ("--timeout-gem5" if "run_ansibench_tiny.py" in member.cmd
            else "--gem5-timeout")


def _timeout_args(member) -> str:
    """Per-case budget flag that matches the scheduler's platform timeout.

    ``embench``/``ansibench``/``libc``/``llvm`` take an absolute ``--timeout``;
    ``picolibc`` takes ``--timeout-scale`` whose baseline is 60 s per test.  On
    gem5 the drivers read a dedicated budget (``--gem5-timeout`` /
    ``--timeout-gem5``) instead of ``--timeout``, so that flag is aligned too.
    ``inst`` uses one flag per platform (``--timeout-qemu/-gem5/-chipyard``) and
    ``arch`` a single ``--timeout``; ``idl`` runs all three engines, so every
    platform flag of the four-way driver gets the conservative member budget.
    An explicit same-named flag already in the base command (diagnostic/
    override) is left untouched rather than appended a second time.
    """
    schema = getattr(member, "case_schema", "")
    if not (schema in _TIMEOUT_SCHEMAS or schema in _TIMEOUT_SCALE_SCHEMAS
            or schema in ("inst", "idl", "arch")):
        return ""
    platform = platform_of(member.engine_class, member.cmd)
    budget = case_timeout_s(platform)
    args: list[str] = []
    if schema in ("inst", "idl"):
        flags = ([_PLATFORM_TIMEOUT_FLAGS[platform]] if schema == "inst"
                 else [_PLATFORM_TIMEOUT_FLAGS[p]
                       for p in ("qemu", "gem5", "rtl")])
        for flag in flags:
            if not _has_flag(member.cmd, flag):
                args.append("%s %d" % (flag, budget))
    elif schema == "arch":
        if not _has_flag(member.cmd, "--timeout"):
            args.append("--timeout %d" % budget)
    elif schema in _TIMEOUT_SCHEMAS:
        if not _has_flag(member.cmd, "--timeout"):
            args.append("--timeout %d" % budget)
        if platform == "gem5":
            flag = _gem5_timeout_flag(member)
            if not _has_flag(member.cmd, flag):
                args.append("%s %d" % (flag, budget))
    elif not _has_flag(member.cmd, "--timeout-scale"):
        scale = budget / float(PICOLIBC_CASE_BASE_S)
        args.append("--timeout-scale %g" % scale)
    return (" " + " ".join(args)) if args else ""


_ARCH_MODES: dict | None = None


def _arch_case_mode(case: str) -> str:
    """The case's own run mode: hmon > smon > umon (``tdd/arch/modes.yaml``).

    ``run_arch --case X`` rejects ``--mode`` when X does not declare it, so a
    member-wide fixed ``hmon`` made every smon/umon-only case rc=2
    (``arch-pmem-002``).  Fail closed when the case declares no usable mode.
    """
    global _ARCH_MODES
    if _ARCH_MODES is None:
        import yaml
        path = _REPO_ROOT / "tdd" / "arch" / "modes.yaml"
        try:
            data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        except (OSError, yaml.YAMLError) as exc:
            raise CatalogError("cannot read %s: %s" % (path, exc)) from exc
        _ARCH_MODES = {str(cid): list((meta or {}).get("modes") or [])
                       for cid, meta in (data.get("cases") or {}).items()}
    modes = _ARCH_MODES.get(case) or []
    for want in ("hmon", "smon", "umon"):
        if want in modes:
            return want
    raise CatalogError("arch case %s declares no usable mode: %r"
                       % (case, modes))


_JOBS_RE = re.compile(r"(?<![\w-])--jobs(?:=|\s+)\S+")


def _case_command(member, case: str, suffix: str) -> str | None:
    """One command that runs **exactly** this one case.

    Regex selectors (``libc --filter`` / ``llvm --only`` / user-embench
    ``--filter``) are anchored and escaped so a case id such as
    ``.../Fhourstones-3.1`` cannot select a second case.  An embench case id is
    the canonical ``embench/<benchmark>-<opt>``; it is selected
    with ``--only <benchmark> --opt <level>`` (tiny) or ``--filter
    '^<benchmark>$' --opt <level>`` (user).  The driver's own per-case budget
    is aligned with the platform timeout.
    """
    flag = getattr(member, "selector", "") or _SELECTOR.get(member.case_schema)
    if flag is None:
        return None
    target = case
    opt = None
    if member.case_schema == "embench":
        target, opt = case_ids.parse_embench_case_id(case)
    if (member.case_schema in _REGEX_SELECTOR_SCHEMAS
            or flag == "--filter"):
        target = "^" + re.escape(target) + "$"
    cmd = member.cmd + " " + flag + " " + shlex.quote(target)
    if opt:
        if _has_flag(cmd, "--opt"):
            cmd = re.sub(r"(?<![\w-])--opt(?:=|\s+)\S+",
                         "--opt " + shlex.quote(opt), cmd)
        else:
            cmd += " --opt " + shlex.quote(opt)
    if member.case_schema == "arch":
        # The case's own mode, never the member's fixed default (see
        # _arch_case_mode: arch-pmem-002 is smon/umon-only).  A fixed --mode
        # already in the base is replaced, not duplicated.
        mode = shlex.quote(_arch_case_mode(case))
        if _has_flag(cmd, "--mode"):
            cmd = re.sub(r"(?<![\w-])--mode(?:=|\s+)\S+", "--mode " + mode,
                         cmd)
        else:
            cmd += " --mode " + mode
    # One case in flight: --jobs > 1 only oversubscribes (20 workers x 48 =
    # 960 parallel builds against 40 cores) and measured slower than jobs=1.
    cmd = _JOBS_RE.sub("--jobs 1", cmd)
    cmd += _timeout_args(member)
    if member.case_schema == "inst":
        # 逐 case 的 --id 要在**全部册**里查找；base 不含 --vectors/
        # --books-root 时驱动只扫默认册 tdd/inst/01-load-store，其它册的
        # case 直接 "ERROR: 0 个载体"（第三轮 tiny-qemu-system:inst 237/275
        # rc=2）。显式指向册根，让 --id 覆盖 tdd/inst/**。
        if "--books-root" not in cmd and "--vectors" not in cmd:
            cmd += " --books-root " + INST_BOOKS_ROOT
    return _rewrite_outputs(cmd, suffix, _work_dir_for(member, case, suffix))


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
                platform=platform,
                lane=getattr(member, "shared_lane", "") or "")


class CatalogError(RuntimeError):
    """Fail-closed case-catalog error.

    A runnable member that cannot be enumerated per case must stop the run with
    the member name and the exact command.  There is **no** silent fallback to
    one whole-member item: that is what used to hide 275-case members behind a
    single timeout.
    """


def _static_catalog(member, repo: Path) -> list[str] | None:
    """Case ids from an in-repo static inventory (None ⇒ ask the driver)."""
    schema = getattr(member, "case_schema", "")
    if schema in ("inst", "idl"):
        root = repo / "tdd" / "inst"
        if not root.is_dir():
            return []
        stems = [p.stem for p in root.rglob("*.S")]
        # `--id <stem>` filters **all** books.  A stem repeated across books
        # would run two tests for one case, so it is fail-closed (
        # F3; the current inventory has 0 duplicates).
        dup = sorted({s for s in stems if stems.count(s) > 1})
        if dup:
            label = "%s:%s" % (member.scope, member.suite)
            raise CatalogError(
                "%s: tdd/inst 跨册同名 stem（--id 会双跑同一 case）：%s"
                % (label, ", ".join(dup[:5])))
        return sorted(stems)
    if schema == "arch":
        index = repo / "tdd" / "arch.yaml"
        if not index.is_file():
            return []
        try:
            import yaml
            data = yaml.safe_load(index.read_text(encoding="utf-8")) or {}
        except Exception:
            return []
        cases = data.get("cases") if isinstance(data, dict) else data
        return sorted(str(c.get("id")) for c in (cases or []) if c.get("id"))
    return None


def case_exclusions() -> dict:
    """Case-level exclusion table ``(scope, case) -> reason``.

    Read from :data:`longrace_matrix.CASE_EXCLUDE` at call time so the
    self-test can swap a table in without polluting the real one.
    """
    return getattr(matrix, "CASE_EXCLUDE", {}) or {}


def catalog_command(member) -> str:
    """The discovery-only command used to enumerate this member's cases."""
    return member.cmd.rstrip() + " " + CATALOG_FLAG


def catalog_cases(member, repo) -> list[str]:
    """Enumerate the member's case catalog (fail-closed, user 2026-12-06).

    * ``inst`` / ``idl`` — static inventory ``tdd/inst/**/*.S``;
    * ``arch``            — static ``tdd/arch.yaml`` case ids;
    * everything else    — the member's own driver with ``--list-cases``
      (discovery only: no build, no run), so the ids are exactly the keys that
      driver's selector accepts.

    Raises :class:`CatalogError` (never returns a partial/empty list) when the
    inventory is missing, the command fails/times out, or the ids are empty or
    duplicated.
    """
    repo = Path(repo)
    label = "%s:%s" % (member.scope, member.suite)
    static = _static_catalog(member, repo)
    if static is not None:
        if not static:
            raise CatalogError("%s: 静态 case 清单为空（schema=%r）"
                               % (label, member.case_schema))
        cmd = "static:%s" % (
            "tdd/inst/**/*.S" if member.case_schema in ("inst", "idl")
            else "tdd/arch.yaml")
        ids = list(static)
    else:
        cmd = catalog_command(member)
        try:
            proc = subprocess.run(["bash", "-lc", cmd], cwd=str(repo),
                                  capture_output=True, text=True,
                                  timeout=CATALOG_TIMEOUT_S)
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise CatalogError("%s: catalog 命令无法执行（%s），命令：$ %s"
                               % (label, exc, cmd)) from exc
        if proc.returncode != 0:
            tail = ((proc.stderr or "") + (proc.stdout or "")).strip()
            tail = " | ".join(tail.splitlines()[-3:])[:400] or "(no output)"
            raise CatalogError(
                "%s: %s rc=%d，命令：$ %s；输出：%s"
                % (label, CATALOG_FLAG, proc.returncode, cmd, tail))
        ids = [line.strip() for line in proc.stdout.splitlines()
               if line.strip()]
        if not ids:
            raise CatalogError("%s: %s 输出为空（catalog 不能为空），命令：$ %s"
                               % (label, CATALOG_FLAG, cmd))
    dup = sorted({cid for cid in ids if ids.count(cid) > 1})
    if dup:
        raise CatalogError("%s: catalog 有重复 case id：%s（命令：$ %s）"
                           % (label, ", ".join(dup[:5]), cmd))
    return ids


def catalog_expected(member, repo) -> int | None:
    """Independent case count when a second in-repo source exists.

    Only ``idl`` has one: the four-way driver's manifest
    (``idl/data/idl_exec_cases.toml`` ``[[case]]``) is asserted by its own gate
    to equal the ``tdd/inst`` image set.  Comparing the two live sources
    makes the coverage assertion able to fail on a catalog deletion.
    """
    if getattr(member, "case_schema", "") != "idl":
        return None
    path = Path(repo).joinpath(*IDL_MANIFEST_REL)
    label = "%s:%s" % (member.scope, member.suite)
    if not path.is_file():
        raise CatalogError("%s: 独立清单缺失：%s" % (label, path))
    try:
        doc = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as exc:
        raise CatalogError("%s: 独立清单不可读：%s（%s）"
                           % (label, path, exc)) from exc
    return len(doc.get("case") or [])


def items_from_members(members, run_keys, case_history: dict,
                       member_est: dict, member_timeout,
                       repo=None, catalog_info: dict | None = None) -> list[Item]:
    """Build **one item per case** for the longrace run set.

    Enumeration comes from :func:`catalog_cases` only — never from a previous
    round's ``cases.tsv``.  ``case_history`` maps ``Member.key`` to
    ``[(case, wall_s|None)]`` and is used **only** to seed each item's wall
    estimate (so long cases are dispatched first); a case missing from history
    still gets its own item.

    ``catalog_info`` (optional out-param) is filled with
    ``key -> {"catalog": n, "items": m, "excluded": [case, ...],
    "single_case": bool}`` for the report.

    Fail-closed: a member whose catalog cannot be obtained, or whose item count
    plus the excluded cases does not equal its catalog size, raises
    :class:`CatalogError` naming the member; there is no whole-member fallback
    (except ``single_case`` members, named explicitly in the matrix).

    Case-level exclusion: cases listed in
    :data:`longrace_matrix.CASE_EXCLUDE` under this member's scope are skipped
    (never dispatched) and recorded with a reason.  An empty reason always
    fails; a case that is not in the catalog is fail-closed whenever the whole
    matrix is enumerated (``run_keys is None``: dry-run/full run); a subset run
    cannot attribute a key to one suite, so that check is skipped there.
    """
    items: list[Item] = []
    seq = 0
    exclude = case_exclusions()
    for (exc_scope, exc_case), reason in exclude.items():
        if not str(reason or "").strip():
            raise CatalogError(
                "CASE_EXCLUDE(%s, %r): 剔除理由缺失（fail-closed）"
                % (exc_scope, exc_case))
    seen_cases: dict[str, set[str]] = {}
    processed_scopes: set[str] = set()
    for member in members:
        if member.pending_dep:
            continue
        if run_keys is not None and member.key not in run_keys:
            continue
        seq += 1
        processed_scopes.add(member.scope)
        label = "%s:%s" % (member.scope, member.suite)
        platform = platform_of(member.engine_class, member.cmd)
        member_tmo = int(member_timeout(member))
        est = float(member_est.get(member.key, MEMBER_EST_FALLBACK_S))
        if getattr(member, "single_case", False):
            # Named in the matrix as "the whole member is exactly one case".
            items.append(_member_item(member, seq, est, member_tmo, platform))
            if catalog_info is not None:
                catalog_info[member.key] = {"catalog": 1, "items": 1,
                                            "single_case": True}
            continue
        if repo is None:
            raise CatalogError("%s: 缺少 repo，无法取得 case catalog" % label)
        catalog = catalog_cases(member, repo)
        seen_cases.setdefault(member.scope, set()).update(catalog)
        history = dict(case_history.get(member.key) or [])
        produced = 0
        excluded: list[str] = []
        for idx, case in enumerate(catalog, 1):
            if (member.scope, case) in exclude:
                excluded.append(case)
                continue
            case_suffix = _safe(case)
            cmd = _case_command(member, case, case_suffix)
            if cmd is None:
                raise CatalogError(
                    "%s: case %r 无法构造逐 case 命令（selector 缺失；"
                    "schema=%r）" % (label, case, member.case_schema))
            wall = history.get(case)
            case_timeout = case_timeout_s(platform)
            items.append(Item(
                item_id=_safe("%s-%s-c%03d-%s" % (member.scope, member.suite,
                                                  idx, case_suffix)),
                scope=member.scope, suite=member.suite, cases=[case],
                est_s=est if wall is None else float(wall),
                commands=[_cmd(cmd, case_timeout, kind=member.case_schema)],
                timeout_s=case_timeout, case_schema=member.case_schema,
                platform=platform,
                lane=getattr(member, "shared_lane", "") or ""))
            produced += 1
        expected = catalog_expected(member, repo)
        if expected is not None and expected != len(catalog):
            raise CatalogError(
                "覆盖断言 FAIL：%s catalog=%d != 独立清单=%d"
                % (label, len(catalog), expected))
        if produced + len(excluded) != len(catalog):
            raise CatalogError(
                "覆盖断言 FAIL：%s item=%d + excluded=%d != catalog=%d"
                % (label, produced, len(excluded), len(catalog)))
        if catalog_info is not None:
            catalog_info[member.key] = {"catalog": len(catalog),
                                        "items": produced,
                                        "excluded": excluded,
                                        "single_case": False}
    if run_keys is None:
        # Full enumeration: a table entry naming a case absent from every
        # catalog of its scope is a typo, never a silent no-op.
        for (exc_scope, exc_case) in exclude:
            if exc_scope not in processed_scopes:
                continue
            if exc_case not in seen_cases.get(exc_scope, set()):
                raise CatalogError(
                    "CASE_EXCLUDE 未知 case：%s:%s 不在该 scope 的 catalog"
                    "（fail-closed）" % (exc_scope, exc_case))
    return items


# ---------------------------------------------------------------------------
# worker pool script: l3_run worker protocol + register/next/heartbeat loop
# ---------------------------------------------------------------------------

_WORKER_MAIN_SPLIT = '\nif __name__ == "__main__":'

POOL_SRC = r'''
# ---------------------------------------------------------------------------
# worker-pool loop (appended to the l3_run worker source)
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

    def kill_child(use_lock=True):
        if use_lock:
            with lock:
                pid = state["child"]
                state["child"] = None
        else:                       # signal handler: never re-enter the lock
            pid = state["child"]
            state["child"] = None
        if not pid:
            return
        leaks = kill_tree(pid)
        if leaks:
            sys.stderr.write("worker: LEAK leftover pid(s) %s after stop\\n"
                             % leaks)
            sys.stderr.flush()

    def _on_signal(signo, _frame):
        # A direct SIGTERM/SIGINT (scheduler stop, operator) must not leave the
        # driver's session tree (simulator) behind: reap it, then die by signal.
        kill_child(use_lock=False)
        signal.signal(signo, signal.SIG_DFL)
        os.kill(os.getpid(), signo)

    for _sig in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        signal.signal(_sig, _on_signal)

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
            return 127, time.time() - started, False, []
        with lock:
            state["child"] = proc.pid
        try:
            rc = proc.wait(timeout=timeout)
            return rc, time.time() - started, False, []
        except subprocess.TimeoutExpired:
            leaks = kill_tree(proc.pid)
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                pass
            log_fh.write("\nworker: TIMEOUT after %ss (process tree killed)\n"
                         % timeout)
            if leaks:
                log_fh.write("worker: LEAK leftover pid(s) %s\n" % leaks)
            return 124, time.time() - started, True, leaks
        finally:
            with lock:
                if state["child"] == proc.pid:
                    state["child"] = None

    def run_job(job):
        started = time.time()
        cases = []
        rc_all = 0
        leaks = []
        not_applicable = ""
        log = (out_dir / ("member-%s.log" % job["job_id"])).resolve()
        with log.open("w") as lf:
            for n, cmd in enumerate(job["commands"], 1):
                env = dict(os.environ)
                env.update(cmd.get("env") or {})
                repo = str(REPO)
                cargv = [str(a).replace("@REPO@", repo) for a in cmd["argv"]]
                json_out = str(cmd.get("json_out", "")).replace("@REPO@", repo)
                if json_out:
                    stale = Path(json_out)
                    if not stale.is_absolute():
                        stale = Path(repo) / stale
                    try:
                        stale.unlink()
                    except FileNotFoundError:
                        pass
                    except OSError:
                        pass
                lf.write("==== %s cmd %d/%d: %s\n"
                         % (job["job_id"], n, len(job["commands"]),
                            " ".join(cargv)))
                lf.flush()
                run_started = time.time()
                rc, _wall, _cut, _leaks = run_job_cmd(cargv, REPO, env, lf,
                                                      cmd.get("timeout", 1800))
                lf.flush()
                leaks.extend(_leaks)
                rc_all = rc_all or rc
                cases.extend(parse(cmd.get("kind"), json_out,
                                   cmd.get("case_ids") or [], _wall,
                                   not_before=run_started))
                if rc != 0 and not not_applicable:
                    reason = _missing_source_reason(log)
                    if reason:
                        not_applicable = reason
                        cases.append({
                            "id": (cmd.get("case_ids") or
                                   [job["job_id"]])[0],
                            "ok": False, "rc": rc,
                            "verdict": "NOT-APPLICABLE",
                            "wall_s": round(_wall, 2), "timeout": False,
                            "reason": reason})
        return {"job_id": job["job_id"], "member": job.get("member", ""),
                "host": job.get("host", ""),
                "case_ids": job.get("case_ids") or [],
                "rc": rc_all, "wall_s": round(time.time() - started, 2),
                "timeout": rc_all == 124
                or any(c.get("timeout") for c in cases),
                "cases": cases, "log": str(log),
                "leaks": sorted(set(leaks)),
                "not_applicable": not_applicable}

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
    transport_errors: int = 0        # ssh 握手被拒次数（启动阶段）
    stderr_offset: int = 0           # 本次 spawn 的 stderr 起始偏移（只数新增）
    spawn_slot: bool = False         # 持有本节点的启动并发名额
    spawn_started: float = 0.0
    mux_index: int = 0               # 本 worker 复用的 ControlMaster 序号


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
    lane_waits: int = 0                          # lane-serialized deferrals
    transport_errors: int = 0        # 本节点 ssh 握手被拒次数
    ssh_mux: bool = False            # 本节点至少一条 ControlMaster 就绪
    mux_ready: set = field(default_factory=set)   # 就绪的 master 序号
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
                 startup_barrier_s: float = 20.0,
                 spawn_max_per_node: int | None = None,
                 ssh_mux: bool | None = None):
        self.repo = Path(repo)
        self.run_id = _safe(run_id)
        self.nodes = nodes
        self.case_parser = case_parser
        self.hb_interval = max(0.1, float(heartbeat_interval))
        self.miss_limit = max(1, int(miss_limit))
        self.remote_repo = (remote_repo or l3_run.REMOTE_REPO).rstrip("/")
        self.stagger_s = max(0.0, float(stagger_s))
        # 启动并发：只约束远程节点（sshd 侧限制）；本地
        # 子进程没有 MaxStartups 问题，但统一走同一门控便于自检。
        self.spawn_gate = max(1, int(SPAWN_MAX_PER_NODE
                                     if spawn_max_per_node is None
                                     else spawn_max_per_node))
        self.ssh_mux = bool(SSH_MUX if ssh_mux is None else ssh_mux)
        self.spawn_sems = {node.name: threading.Semaphore(self.spawn_gate)
                           for node in nodes}
        self.transport_counts = {"total": 0, "connection_closed": 0,
                                 "mux_refused": 0, "kex": 0}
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
        self.lane_waits = 0
        self._lane_wait_seen: set[str] = set()   # (node,item) already logged
        self.aborted: str | None = None
        self.submitted = False
        self._now = now
        self._t0 = now()
        self.barrier_deadline = self._t0 + self.startup_barrier_s
        self.total_est_s = 0.0
        self.root = self.repo / ".longrace" / "logs" / "sched" / self.run_id
        self.root.mkdir(parents=True, exist_ok=True)
        self.rel = ".longrace/logs/sched/%s" % self.run_id
        self.cm_dir = Path(CM_DIR) if CM_DIR else (self.root / "cm")
        if self.ssh_mux:
            self.cm_dir.mkdir(parents=True, exist_ok=True)
        self.worker_script = self.root / "worker_pool.py"
        self.worker_script.write_text(worker_pool_source())
        for node in nodes:
            for idx in range(node.workers):
                worker = Worker(worker_id="%s-w%02d" % (node.name, idx),
                                node=node, index=idx,
                                mux_index=(idx % self._mux_count(node)
                                           if self.ssh_mux else 0))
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
    def _mux_count(self, node: Node) -> int:
        """ControlMasters per node: sshd MaxSessions=10 limits one connection."""
        if not self.ssh_mux:
            return 0
        return max(1, (node.workers + MUX_SESSIONS_PER_MASTER - 1)
                   // MUX_SESSIONS_PER_MASTER)

    def _mux_socket(self, node: Node, idx: int = 0) -> str:
        return str(self.cm_dir / ("%s-%d.sock" % (node.name, idx)))

    def _ssh_opts(self, node: Node, idx: int = 0) -> list[str]:
        """Mux options for master *idx* of *node* when that master is up."""
        if not (self.ssh_mux and idx in node.mux_ready):
            return []
        return ["-o", "ControlMaster=auto",
                "-o", "ControlPath=" + self._mux_socket(node, idx),
                "-o", "ControlPersist=%d" % SSH_MUX_PERSIST_S]

    def _start_one_master(self, node: Node, idx: int) -> bool:
        sock = self._mux_socket(node, idx)
        if len(sock) > 100:      # unix socket path limit; fall back to batching
            with self.lock:
                self._event_locked("ssh_master", node=node.name, index=idx,
                                   ok=False, reason="control_path_too_long",
                                   path=sock)
            return False
        try:
            check = subprocess.run(
                ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10",
                 "-o", "ControlPath=" + sock, "-O", "check", node.name],
                capture_output=True, text=True, timeout=30)
        except (OSError, subprocess.TimeoutExpired):
            check = None
        if check is not None and check.returncode == 0:
            return True
        try:                     # stale socket from a dead master: clear it
            Path(sock).unlink()
        except OSError:
            pass
        log = self.root / ("ssh-master-%s-%d.log" % (node.name, idx))
        with open(log, "a") as fh:
            try:
                proc = subprocess.run(
                    ["ssh", "-o", "BatchMode=yes",
                     "-o", "ConnectTimeout=10", "-o", "ControlMaster=yes",
                     "-o", "ControlPath=" + sock,
                     "-o", "ControlPersist=%d" % SSH_MUX_PERSIST_S,
                     "-fN", node.name],
                    stdout=fh, stderr=fh, timeout=60)
                rc = proc.returncode
            except (OSError, subprocess.TimeoutExpired):
                rc = 1
        with self.lock:
            self._event_locked("ssh_master", node=node.name, index=idx,
                               ok=rc == 0, rc=rc)
        return rc == 0

    def _ensure_ssh_master(self, node: Node) -> bool:
        """Establish the node's ControlMasters (ceil(workers/8), max 3/节点).

        A single master is capped by sshd ``MaxSessions`` (default 10), so 20
        workers/node need 3 connections (<=8 sessions each).  Each connection
        is one handshake: below ``MaxStartups 10`` even for 20 workers.
        """
        if node.transport == "local" or not self.ssh_mux:
            return False
        ok = 0
        for idx in range(self._mux_count(node)):
            if self._start_one_master(node, idx):
                node.mux_ready.add(idx)
                ok += 1
        node.ssh_mux = ok > 0
        return node.ssh_mux

    def _close_ssh_masters(self) -> None:
        if not self.ssh_mux:
            return
        for node in self.nodes:
            if node.transport == "local":
                continue
            for idx in range(self._mux_count(node)):
                sock = self._mux_socket(node, idx)
                try:
                    subprocess.run(
                        ["ssh", "-o", "BatchMode=yes",
                         "-o", "ControlPath=" + sock, "-O", "exit",
                         node.name],
                        capture_output=True, text=True, timeout=20)
                except (OSError, subprocess.TimeoutExpired):
                    pass
                try:
                    Path(sock).unlink()
                except OSError:
                    pass

    def _acquire_spawn_slot(self, worker: Worker) -> bool:
        """Wait for a per-node startup slot (released on ``ready``/exit)."""
        sem = self.spawn_sems.get(worker.node.name)
        if sem is None:
            return True
        while True:
            if sem.acquire(timeout=1.0):
                with self.lock:
                    worker.spawn_slot = True
                    worker.spawn_started = self._now()
                return True
            with self.lock:
                if (self.aborted
                        or worker.status in ("stopped", "failed", "lost")
                        or not worker.node.available):
                    return False

    def _release_spawn_slot(self, worker: Worker) -> None:
        sem = self.spawn_sems.get(worker.node.name)
        if sem is None:
            return
        with self.lock:
            if not worker.spawn_slot:
                return
            worker.spawn_slot = False
        sem.release()

    def _count_transport_errors(self, worker: Worker) -> int:
        """Count *this spawn's* ssh refusals in the worker stderr log."""
        try:
            with open(worker.stderr_log, errors="replace") as fh:
                fh.seek(worker.stderr_offset)
                text = fh.read()
        except OSError:
            return 0
        counts = {cat: sum(text.count(marker) for marker in markers)
                  for cat, markers in _TRANSPORT_ERROR_MARKERS.items()}
        n = sum(counts.values())
        if n:
            with self.lock:
                worker.transport_errors += n
                worker.node.transport_errors += n
                self.transport_counts["total"] += n
                for cat, c in counts.items():
                    if c:
                        self.transport_counts[cat] += c
                self._event_locked("transport_error", worker=worker.worker_id,
                                   node=worker.node.name, count=n,
                                   detail={cat: c for cat, c in counts.items()
                                           if c})
        return n

    def _spawn(self, worker: Worker) -> subprocess.Popen:
        node = worker.node
        err = open(worker.stderr_log, "a")
        worker.stderr_offset = err.tell()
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
            cmd = [*l3_run.SSH, *self._ssh_opts(node, worker.mux_index),
                   node.name, run]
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
        proc = subprocess.run(
            [*l3_run.SSH, *self._ssh_opts(node), node.name,
             "mkdir -p %s" % remote_dir],
            capture_output=True, text=True, timeout=120)
        if proc.returncode != 0:
            raise SchedulerError("%s: mkdir 远端 run 目录失败 rc=%d %s"
                                 % (node.name, proc.returncode,
                                    (proc.stderr or proc.stdout).strip()[:160]))
        scp = subprocess.run(
            ["scp", "-q", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10",
             *self._ssh_opts(node),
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
    def _lanes_in_flight_locked(self, node: Node) -> set[str]:
        """Lanes currently held by this node's in-flight items ."""
        return {w.current.lane for w in node.worker_records
                if w.current is not None and w.current.lane}

    def _note_lane_wait_locked(self, node: Node, item: Item) -> None:
        """Record the first time an item was deferred for its lane (timeline)."""
        key = "%s/%s" % (node.name, item.item_id)
        if key in self._lane_wait_seen:
            return
        self._lane_wait_seen.add(key)
        node.lane_waits += 1
        self.lane_waits += 1
        self._event_locked("lane_wait", node=node.name, item=item.item_id,
                           lane=item.lane,
                           blocked_by=sorted(self._lanes_in_flight_locked(node)))

    def _pick_item_locked(self, worker: Worker) -> tuple[int, Item] | None:
        """First queued item this worker's node may start **now**.

        Items sharing a non-empty ``lane`` are exclusive per node: while this
        node runs one, the remaining lane items are passed over (they stay in
        the queue in order and are dispatched when the lane is released).  This
        is the structural fix for the Linux suite's shared-tree writes
        (headers_install / kernel build / LTP build): the collision window is
        never entered, so nothing has to be retried.
        """
        busy = self._lanes_in_flight_locked(worker.node)
        for pos, item in enumerate(self.pending):
            if item.lane and item.lane in busy:
                self._note_lane_wait_locked(worker.node, item)
                continue
            return pos, item
        return None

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
            picked = self._pick_item_locked(worker)
            if picked is not None:
                pos, item = picked
                self.waiting.pop(idx)
                del self.pending[pos]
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
                                   lane=item.lane,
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
            if (self.submitted and not self.pending
                    and self._inflight_locked() == 0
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
               "lane": item.lane,
               "platform": item.platform, "timeout_s": item.timeout_s,
               "rc": int(rc), "timeout": int(rc) == 124,
               "log": log, "cases": cases, "wall_s": wall,
               "started": started, "finished": self._now(),
               "leaks": [], "not_applicable": ""}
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
            result["leaks"] = sorted(set(rec.get("leaks") or []))
            result["not_applicable"] = str(rec.get("not_applicable") or "")
            if result["leaks"]:
                self._event_locked("leak", worker=worker.worker_id,
                                   node=worker.node.name,
                                   item=item.item_id, pids=result["leaks"])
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
                               lane=item.lane,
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
                                   pid=msg.get("pid"),
                                   startup_s=round(
                                       now - worker.spawn_started, 3)
                                   if worker.spawn_started else None)
            self._release_spawn_slot(worker)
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
            if not self._acquire_spawn_slot(worker):
                return
            try:
                worker.proc = self._spawn(worker)
            except OSError as exc:
                self._release_spawn_slot(worker)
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
            refused = self._count_transport_errors(worker)
            if refused:
                print("check-longrace: WARNING — %s ssh 握手被拒 %d 次"
                      "（见 %s）" % (worker.worker_id, refused,
                                    worker.stderr_log), flush=True)
            self._release_spawn_slot(worker)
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
        try:
            self._push_scripts()
        except Exception:
            self._close_ssh_masters()
            raise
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
        try:
            for thread in threads:
                thread.join()
            self._monitor_stop.set()
            monitor.join(timeout=2.0)
        finally:
            # Never leave a multiplexing master (or its socket) behind.
            self._close_ssh_masters()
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
        # Connection reuse first: one ControlMaster per node, so the workers'
        # persistent ssh sessions share a single handshake.
        if self.ssh_mux:
            with ThreadPoolExecutor(
                    max_workers=max(1, min(8, len(remote)))) as pool:
                list(pool.map(self._ensure_ssh_master, remote))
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
                    "deaths": node.deaths, "requeues": node.requeues,
                    "lane_waits": node.lane_waits,
                    "ssh_mux": node.ssh_mux,
                    "ssh_masters": len(node.mux_ready),
                    "transport_errors": node.transport_errors})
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
                    "requeues": worker.requeues,
                    "transport_errors": worker.transport_errors})
            ready_times = [e["t"] for e in self.timeline
                           if e["event"] == "worker_ready"]
            return {"scheduler": "worker-pool",
                    "heartbeat_interval_s": self.hb_interval,
                    "heartbeat_miss_limit": self.miss_limit,
                    "heartbeat_dead_after_s": (self.hb_interval
                                               * self.miss_limit),
                    "workers_expected": len(self.workers),
                    "registered": sum(1 for w in self.workers
                                      if w.registered),
                    "startup_ready_s": (round(max(ready_times), 3)
                                        if ready_times else None),
                    "ssh_mux": self.ssh_mux,
                    "spawn_max_per_node": self.spawn_gate,
                    "transport": dict(self.transport_counts),
                    "wall_s": elapsed,
                    "queue_depth_max": self.queue_depth_max,
                    "queue_remaining": len(self.pending),
                    "lane_waits": self.lane_waits,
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
                     "verdict": normalize_verdict(
                         attempts[-1].get("verdict"))})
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
#   ⑧ user × gem5-se-atomic × libc-test  ⑨ user × gem5-se-minor × libc-test
#   ⑩ vast × qemu-system × Linux(ltp)    ⑪ vast × gem5-fs × Linux(ltp)
# 用例选择：首轮报告（2026-12-06-06）同 member 墙钟最短且 PASS 的例；无数据
# 取该套件字母序第一例（blocked 例改取套件代表例），依据写在每组 desc 里。
# 运行期任务身份：run_suite 的 --task-id（保持既有产物命名）。
_PREFLIGHT_TASK = "m20-" + "infra-046"
PREFLIGHT_GROUPS = [
    {"group": "01-tiny-qemu-inst", "res": "idl-qemu", "timeout": 1800,
     "desc": "tiny × qemu-system × inst（IDL golden 对照）"
             " case=stm.w_rrri_rd（首轮 0.57 s PASS 最短）",
     "cmd": ("python3 idl/tools/idl_four_way.py --platforms qemu"
             " --only stm.w_rrri_rd")},
    {"group": "02-tiny-gem5-inst", "res": "inst-gem5-tiny", "timeout": 900,
     "desc": "tiny × gem5-fs × inst case=ldm.o_rrri_rd（首轮 0.87 s PASS 最短）",
     "cmd": ("mkdir -p .longrace/logs/preflight && DADAO_TEST_PROFILE=tiny"
             " python3 tdd/ee-tiny/run_inst_tiny.py --platforms gem5"
             " --id ldm.o_rrri_rd --json-out"
             " .longrace/logs/preflight/02-tiny-gem5-inst.json")},
    {"group": "03-tiny-chipyard-inst", "res": "inst-chipyard-tiny", "timeout": 1800,
     "pair": {"config": "WumingTinyConfig"},
     "desc": "tiny × chipyard × inst case=ld.o_rrii_ra（首轮该成员 38 例全"
             " TIMEOUT、无 PASS ⇒ 取首轮观测集字母序第一例）",
     "cmd": ("mkdir -p .longrace/logs/preflight && DADAO_TEST_PROFILE=tiny"
             " python3 tdd/ee-tiny/run_inst_tiny.py --platforms chipyard"
             " --id ld.o_rrii_ra --json-out"
             " .longrace/logs/preflight/03-tiny-chipyard-inst.json")},
    {"group": "04-vast-qemu-arch", "res": "arch-qemu", "work": ".longrace/logs/preflight/04-arch-qemu", "timeout": 1800,
     "desc": "vast × qemu-system × arch case=arch-cache-001"
             "（首轮无 per-case 墙钟 ⇒ tdd/arch.yaml 字母序第一例）",
     "cmd": ("mkdir -p .longrace/logs/preflight && DADAO_TEST_PROFILE=vast"
             " python3 tdd/arch/run_arch.py --platforms qemu --level all"
             " --cache-model off --case arch-cache-001"
             " --work-dir .longrace/logs/preflight/04-arch-qemu"
             " --json-out .longrace/logs/preflight/04-arch-qemu.json")},
    {"group": "05-vast-gem5-arch", "res": "arch-gem5", "work": ".longrace/logs/preflight/05-arch-gem5", "timeout": 900,
     "desc": "vast × gem5-fs × arch case=arch-cache-001（同上，无首轮墙钟）",
     "cmd": ("mkdir -p .longrace/logs/preflight && DADAO_TEST_PROFILE=vast"
             " python3 tdd/arch/run_arch.py --platforms gem5 --level all"
             " --cache-model off --case arch-cache-001"
             " --gem5 .work/source/gem5/build/DADAO/gem5.opt"
             " --gem5-config .work/source/gem5/configs/dadao/fs.py"
             " --work-dir .longrace/logs/preflight/05-arch-gem5"
             " --json-out .longrace/logs/preflight/05-arch-gem5.json")},
    {"group": "06-vast-chipyard-arch", "res": "arch-chipyard", "work": ".longrace/logs/preflight/06-arch-chipyard", "timeout": 1800,
     "pair": {"config": "WumingVastConfig"},
     "desc": "vast × chipyard × arch case=arch-cache-001（同上，无首轮墙钟）",
     "cmd": ("mkdir -p .longrace/logs/preflight && DADAO_TEST_PROFILE=vast"
             " python3 tdd/arch/run_arch.py --platforms chipyard"
             " --level all --cache-model off --case arch-cache-001"
             " --chipyard-sim .work/source/chipyard/sims/verilator/"
             "simulator-chipyard.harness-WumingVastConfig"
             " --work-dir .longrace/logs/preflight/06-arch-chipyard"
             " --json-out .longrace/logs/preflight/06-arch-chipyard.json")},
    {"group": "07-user-qemu-libc", "res": "libc-test-user", "work": ".dadao/tests/libc-test-user", "timeout": 1800,
     "desc": "user × qemu-user × libc-test case=functional/basename"
             "（首轮无该 member 数据；套件字母序首例 api/main 为 blocked，"
             "取套件代表例）",
     "cmd": ("mkdir -p .longrace/logs/preflight && python3"
             " tdd/ee-user/run_libc_test_user.py --link-mode static"
             " --engine qemu --jobs 8 --filter functional/basename"
             " --json-out .longrace/logs/preflight/07-user-qemu-libc.json")},
    {"group": "08-user-gem5-atomic-libc", "res": "libc-test-user", "work": ".dadao/tests/libc-test-user", "timeout": 900,
     "desc": "user × gem5-se-atomic × libc-test"
             " case=regression/wcsstr-false-negative（首轮 2.67 s PASS 最短）",
     "cmd": ("mkdir -p .longrace/logs/preflight && "
             "DADAO_GEM5_SE_SIM_ARGS='--cpu-type atomic' python3"
             " tdd/ee-user/run_libc_test_user.py --link-mode static"
             " --engine gem5-se --jobs 8"
             " --filter regression/wcsstr-false-negative"
             " --json-out .longrace/logs/preflight/08-user-gem5-atomic.json")},
    {"group": "09-user-gem5-minor-libc", "res": "libc-test-user", "work": ".dadao/tests/libc-test-user", "timeout": 900,
     "desc": "user × gem5-se-minor × libc-test case=functional/basename"
             "（首轮无该 member 数据；取套件代表例）",
     "cmd": ("mkdir -p .longrace/logs/preflight && "
             "DADAO_GEM5_SE_SIM_ARGS='--cpu-type minor' python3"
             " tdd/ee-user/run_libc_test_user.py --link-mode static"
             " --engine gem5-se --jobs 8 --filter functional/basename"
             " --json-out .longrace/logs/preflight/09-user-gem5-minor.json")},
    {"group": "10-vast-qemu-linux", "res": "linux-suite", "work": ".dadao/tests/linux-suite", "timeout": 1800,
     "desc": "vast × qemu-system × Linux ltp case=ltp-clock-gettime01"
             "（首轮无数据；ltp 套件字母序第一例）",
     "cmd": ("mkdir -p .longrace/logs/preflight && python3"
             " kernel/tools/linux/suite/run_suite.py --suite ltp"
             f" --task-id {_PREFLIGHT_TASK} --initrd-mode external --skip-checks"
             " --only ltp-clock-gettime01"
             " --json-out .longrace/logs/preflight/10-linux-qemu.json")},
    {"group": "11-vast-gem5-linux", "res": "linux-suite", "work": ".dadao/tests/linux-suite", "timeout": 1800,
     "desc": "vast × gem5-fs × Linux ltp case=ltp-clock-gettime01"
             "（同 10；Linux 栈按 Linux 组 1800 s）",
     "cmd": ("mkdir -p .longrace/logs/preflight && python3"
             " kernel/tools/linux/suite/run_suite.py --suite ltp --platform gem5"
             f" --task-id {_PREFLIGHT_TASK} --initrd-mode external --skip-checks"
             " --only ltp-clock-gettime01"
             " --json-out .longrace/logs/preflight/11-linux-gem5.json")},
]
PREFLIGHT_TIMEOUT_S = 1800     # 默认组超时（每组可用 "timeout" 覆盖）
PREFLIGHT_PAIR_WAIT_S = 120    # chipyard 共享树成对性等待（每 5 s 一次）
PREFLIGHT_PAIR_INTERVAL_S = 5
PREFLIGHT_WALL_NOTE = "（lane 内串行、lane 间并行；wall 不可横比）"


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


def preflight_lanes(groups: list[dict]) -> dict[str, list[dict]]:
    """Group by ``res``: same resource ⇒ same lane, executed serially."""
    lanes: dict[str, list[dict]] = {}
    for group in groups:
        lanes.setdefault(group.get("res") or group["group"], []).append(group)
    return lanes


def preflight_resource_problems(groups: list[dict]) -> list[str]:
    """Mechanical lane check (deterministic, user 2026-12-06 21:22).

    Every group declares ``res`` (the build/work resource it exclusively uses),
    and two groups that share the same effective ``work`` directory must be in
    the same lane (same ``res``) — otherwise the lane scheduler would run them
    concurrently and rewrite each other's ``libtest.a`` / suite ``image``.
    """
    problems: list[str] = []
    by_work: dict[str, dict] = {}
    for group in groups:
        res = group.get("res")
        if not res:
            problems.append("preflight %s: 缺 res（无法分道）" % group["group"])
        work = group.get("work", "")
        if not work:
            continue
        other = by_work.get(work)
        if other is not None and other.get("res") != res:
            problems.append(
                "preflight 资源冲突：%s 与 %s 同时使用 %s（res=%r / %r）"
                % (other["group"], group["group"], work,
                   other.get("res"), res))
        by_work[work] = group
    return problems


def preflight_jobs(groups: list[dict], jobs: int | None = None) -> int:
    """Bounded concurrency = number of lanes (user 2026-12-06 21:22).

    ``LONGRACE_PREFLIGHT_JOBS`` or an explicit ``jobs`` may lower it but never
    raises it above the lane count (two groups of one lane must stay serial).
    """
    lanes = len(preflight_lanes(groups))
    if jobs is None:
        raw = os.environ.get("LONGRACE_PREFLIGHT_JOBS")
        jobs = int(raw) if raw else lanes
    return max(1, min(int(jobs), max(1, lanes)))


def run_preflight(repo, log_dir, groups: list[dict] | None = None,
                  timeout_s: int = PREFLIGHT_TIMEOUT_S,
                  jobs: int | None = None) -> list[dict]:
    """Run the controller-side preflight groups on **resource lanes**.

    Groups are bucketed by ``res``; one lane runs its groups serially, lanes run
    in parallel (default concurrency = number of lanes, never more).  Every
    group still runs to completion (no first-failure cancellation) and the
    result rows stay in group order.  A runtime guard additionally fails any
    attempt to run two groups that share a ``work`` directory at the same time
    (``preflight 资源冲突：<A> 与 <B> 同时使用 <res>``).

    Fail-closed judgment is the caller's: any row with ``rc != 0`` (a
    ``SKIP(shared-tree-busy)`` row carries ``rc=0``) means the run must not
    dispatch.  ``wall_s`` is only informational (lane-heavy groups look slower).
    ``GATE_LOCK`` is removed from the child env: ``make longrace`` exports the
    *longrace* lock, and a nested ``make check-arch`` would otherwise try to
    take the lock it is already running under (deadlock).
    """
    groups = PREFLIGHT_GROUPS if groups is None else groups
    log_dir = Path(log_dir)
    log_dir.mkdir(parents=True, exist_ok=True)
    problems = preflight_resource_problems(groups)
    if problems:
        raise SchedulerError("；".join(problems))
    lanes = preflight_lanes(groups)
    jobs = preflight_jobs(groups, jobs)
    if len(lanes) and jobs < len(lanes):
        print("longrace-preflight: concurrency limited to %d (lanes=%d)"
              % (jobs, len(lanes)), flush=True)
    env = {k: v for k, v in os.environ.items() if k != "GATE_LOCK"}
    state_lock = threading.Lock()
    # 纵深防御：常规路径由静态断言（同 work ⇒ 同 res）与「同 res 分 lane 串行」
    # 保证；本 active[work] 守卫只兜底（例如有人绕过分道直接并发调用）。
    active: dict[str, str] = {}       # work dir -> running group
    conflicts: list[str] = []

    def _row(group: dict) -> dict:
        desc = group.get("desc", "")
        return {"group": group["group"],
                "lane": group.get("res", ""),
                "desc": (desc + PREFLIGHT_WALL_NOTE) if desc
                        else PREFLIGHT_WALL_NOTE.strip(""),
                "cmd": group["cmd"], "rc": 124, "wall_s": 0.0,
                "log": str(log_dir / ("longrace-preflight-%s.log"
                                      % group["group"])),
                "status": "SKIP"}

    def _one(group: dict) -> dict:
        row = _row(group)
        log = Path(row["log"])
        work = group.get("work", "")
        with state_lock:
            if work and work in active:
                message = ("preflight 资源冲突：%s 与 %s 同时使用 %s"
                           % (active[work], group["group"], work))
                conflicts.append(message)
                row["rc"] = 1
                row["status"] = "FAIL"
                row["desc"] += " " + message
                log.write_text(message + "\n")
                return row
            if work:
                active[work] = group["group"]
        try:
            pair = group.get("pair")
            if pair:
                wait_s = float(os.environ.get(
                    "LONGRACE_PREFLIGHT_PAIR_WAIT_S", PREFLIGHT_PAIR_WAIT_S))
                ok, detail = wait_chipyard_pair(repo, pair["config"],
                                                wait_s=wait_s)
                if not ok:
                    row["status"] = "SKIP(shared-tree-busy)"
                    row["rc"] = 0
                    row["wall_s"] = 0.0
                    log.write_text("SKIP(shared-tree-busy): %s\n" % detail)
                    return row   # shared-tree rebuild is not a preflight FAIL
            started = time.monotonic()
            group_timeout = int(group.get("timeout") or timeout_s)
            try:
                with log.open("w") as fh:
                    proc = subprocess.run(["bash", "-lc", group["cmd"]],
                                          cwd=str(repo), stdout=fh,
                                          stderr=subprocess.STDOUT,
                                          stdin=subprocess.DEVNULL, env=env,
                                          timeout=group_timeout)
                rc = proc.returncode
            except subprocess.TimeoutExpired:
                rc = 124
            row["wall_s"] = round(time.monotonic() - started, 3)
            row["rc"] = rc
            row["status"] = "PASS" if rc == 0 else "FAIL"
            return row
        finally:
            with state_lock:
                if work:
                    active.pop(work, None)

    def _lane(lane_groups: list[dict]) -> list[dict]:
        return [_one(group) for group in lane_groups]

    with ThreadPoolExecutor(max_workers=jobs) as pool:
        futures = [pool.submit(_lane, lane_groups)
                   for lane_groups in lanes.values()]
        results = [row for future in futures for row in future.result()]
    order = {group["group"]: index for index, group in enumerate(groups)}
    results.sort(key=lambda row: order[row["group"]])
    if conflicts:
        raise SchedulerError("；".join(sorted(set(conflicts))))
    return results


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


def lane_overlap(timeline: list[dict], lane: str) -> int:
    """Max number of **same-lane** items in flight at once on one node.

    ``1`` means the lane is exclusive per node; ``>=2`` is the
    corruption window (two Linux items writing the same shared tree).
    """
    live: dict[tuple[str, str], int] = {}
    peak = 0
    for row in sorted(timeline, key=lambda r: (r["t"], r["event"] != "end")):
        if row["event"] not in ("start", "end") or row.get("lane") != lane:
            continue
        key = (row["node"], lane)
        live[key] = live.get(key, 0) + (1 if row["event"] == "start" else -1)
        peak = max(peak, live[key])
    return peak


class _M:
    """Stand-in matrix member for the item-builder checks."""
    scope = "tiny-qemu-system"
    suite = "embench"
    key = ("tiny-qemu-system", "embench")
    case_schema = "embench"
    case_source = "x.json"
    cmd = "python3 cat_driver.py --json-out .dadao/x.json"
    pending_dep = ""
    always_run = False
    single_case = False
    engine_class = "qemu"
    selector = "--only"


def _member(**overrides):
    """A throwaway member stand-in (only the attributes the builder reads)."""
    base = dict(scope="selftest-x", suite="s", case_schema="embench",
                case_source="", cmd="true", pending_dep="", always_run=False,
                single_case=False, engine_class="qemu", selector="--only")
    base.update(overrides)
    obj = type("M", (), {})()
    for key, value in base.items():
        setattr(obj, key, value)
    obj.key = (base["scope"], base["suite"])
    return obj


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

    # 2) platform case timeouts: QEMU 10800 / gem5 32400 / RTL 32400.
    for platform, want in (("qemu", 10800), ("gem5", 32400), ("rtl", 32400)):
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

    # 3) one item per case, enumerated from the live catalog (never history):
    #    timeouts per platform, estimates from history only.
    cat_repo = base / "catalog-repo"
    cat_repo.mkdir()
    (cat_repo / "cat_driver.py").write_text(
        "import sys\n"
        "if '--list-cases' in sys.argv:\n"
        "    for name in ('a', 'b', 'c', 'd', 'long'):\n"
        "        print(name)\n"
        "    sys.exit(0)\n"
        "sys.exit(0)\n")
    hist = {_M.key: [("a", 100.0), ("b", 100.0), ("c", 100.0), ("d", 100.0),
                     ("long", 1200.0)]}
    items = items_from_members([_M()], {_M.key}, hist, {_M.key: 500},
                               lambda m: 3600, repo=cat_repo)
    checks.append(("catalog drives enumeration: 5 cases => 5 items",
                   len(items) == 5 and all(len(it.cases) == 1 for it in items),
                   "items=%d" % len(items)))
    checks.append(("no grouped item ids (no -gNNN)",
                   all("-g0" not in it.item_id for it in items),
                   str([it.item_id for it in items])))
    checks.append(("qemu case timeout = 10800 s",
                   all(it.timeout_s == 10800 for it in items),
                   str(sorted({it.timeout_s for it in items}))))
    checks.append(("history does not decide the scope (empty history => 5)",
                   len(items_from_members([_M()], {_M.key}, {},
                                          {_M.key: 500}, lambda m: 3600,
                                          repo=cat_repo)) == 5,
                   "empty history"))
    checks.append(("case history drives long-first ordering (est)",
                   max(it.est_s for it in items) == 1200.0,
                   str([it.est_s for it in items])))
    info: dict = {}
    items_from_members([_M()], {_M.key}, hist, {_M.key: 500},
                       lambda m: 3600, repo=cat_repo, catalog_info=info)
    checks.append(("catalog_info records catalog size and item count",
                   info.get(_M.key, {}).get("catalog") == 5
                   and info[_M.key]["items"] == 5, str(info)))

    # 3a) CASE_EXCLUDE keyed (scope, case) skips exactly those
    #     cases, records them, keeps `items + excluded == catalog`, applies
    #     only to the named scope, and fails closed on a missing reason or an
    #     unknown case.
    saved_exclude = matrix.CASE_EXCLUDE
    try:
        matrix.CASE_EXCLUDE = {
            (_M.key[0], "a"): "selftest: 6 h timeout",
            (_M.key[0], "long"): "selftest: 6 h timeout"}
        exc_info: dict = {}
        exc_items = items_from_members([_M()], {_M.key}, hist, {_M.key: 500},
                                       lambda m: 3600, repo=cat_repo,
                                       catalog_info=exc_info)
        cinfo_exc = exc_info.get(_M.key) or {}
        checks.append(
            ("exclusion: 5 catalog - 2 excluded => 3 items, none excluded",
             len(exc_items) == 3
             and not ({it.cases[0] for it in exc_items} & {"a", "long"})
             and sorted(cinfo_exc.get("excluded") or []) == ["a", "long"],
             "items=%d excluded=%s" % (len(exc_items),
                                       cinfo_exc.get("excluded"))))
        checks.append(
            ("exclusion: coverage is items+excluded == catalog (not <)",
             cinfo_exc.get("items", -1) + len(cinfo_exc.get("excluded") or [])
             == cinfo_exc.get("catalog", -2),
             "items=%s excluded=%s catalog=%s"
             % (cinfo_exc.get("items"), len(cinfo_exc.get("excluded") or []),
                cinfo_exc.get("catalog"))))
        # Scope-local: the same case under a qemu scope still gets its item.
        matrix.CASE_EXCLUDE = {("user-gem5-se-atomic", "a"):
                               "selftest: 6 h timeout"}
        qemu_member = _member(scope="user-qemu-user", suite="llvm-ts",
                              case_schema="llvm", selector="--only",
                              cmd="python3 cat_driver.py")
        qemu_items = items_from_members([qemu_member], None, {}, {},
                                        lambda m: 3600, repo=cat_repo)
        checks.append(("exclusion only applies to the named scope "
                       "(qemu keeps the case)",
                       len(qemu_items) == 5
                       and any(it.cases == ["a"] for it in qemu_items),
                       "items=%d" % len(qemu_items)))
        for label, table, run_keys, needle in (
                ("missing reason => CatalogError",
                 {(_M.key[0], "a"): None}, None, "理由缺失"),
                ("unknown case => CatalogError",
                 {(_M.key[0], "no-such-case"): "selftest"}, None, "未知 case")):
            matrix.CASE_EXCLUDE = table
            try:
                items_from_members([_M()], run_keys, hist, {_M.key: 500},
                                   lambda m: 3600, repo=cat_repo)
                exc_err = ""
            except CatalogError as exc:
                exc_err = str(exc)
            checks.append((label, needle in exc_err, exc_err[:160]))
    finally:
        matrix.CASE_EXCLUDE = saved_exclude

    # 3b) fail-closed catalog: a failing/empty --list-cases is an error that
    #     names the member, the command and the rc (no whole-member fallback).
    (cat_repo / "bad_driver.py").write_text(
        "import sys\nsys.stderr.write('boom-catalog\\n')\nsys.exit(3)\n")
    bad = _member(cmd="python3 bad_driver.py --json-out .dadao/x.json")
    try:
        items_from_members([bad], None, {}, {}, lambda m: 3600, repo=cat_repo)
        bad_err = ""
    except CatalogError as exc:
        bad_err = str(exc)
    checks.append(("failing --list-cases => CatalogError names member/command",
                   "selftest-x:s" in bad_err
                   and "python3 bad_driver.py" in bad_err
                   and "rc=3" in bad_err and "boom-catalog" in bad_err,
                   bad_err[:200]))
    (cat_repo / "empty_driver.py").write_text("import sys\nsys.exit(0)\n")
    empty = _member(scope="selftest-y",
                    cmd="python3 empty_driver.py --json-out .dadao/x.json")
    try:
        items_from_members([empty], None, {}, {}, lambda m: 3600, repo=cat_repo)
        empty_err = ""
    except CatalogError as exc:
        empty_err = str(exc)
    checks.append(("empty --list-cases => CatalogError (catalog cannot be empty)",
                   "selftest-y:s" in empty_err and "输出为空" in empty_err,
                   empty_err[:160]))

    # 3c) single_case members are named explicitly: one member-level item, no
    #     catalog lookup (they carry no per-case selector by construction).
    single = _member(scope="selftest-z", suite="hint", single_case=True,
                     cmd="true")
    single_items = items_from_members([single], None, {}, {},
                                      lambda m: 3600)
    checks.append(("single_case => exactly one member-level item",
                   len(single_items) == 1 and not single_items[0].cases,
                   "items=%d" % len(single_items)))

    # 3d) per-case command builds exactly one case: regex selectors are
    #     anchored/escaped; a user-embench id carries its optimisation level.
    libc_case = _case_command(_member(case_schema="libc", selector=""),
                              "functional/basename", "s")
    checks.append(("libc case command anchors the regex filter",
                   "--filter '^functional/basename$'" in libc_case,
                   libc_case[-80:]))
    llvm_case = _case_command(
        _member(case_schema="llvm", selector="--only"),
        "MultiSource/Benchmarks/Fhourstones-3.1", "s")
    checks.append(("llvm case command anchors/escapes the id",
                   "--only " + shlex.quote(
                       "^" + re.escape("MultiSource/Benchmarks/Fhourstones-3.1")
                       + "$") in llvm_case, llvm_case[-120:]))
    ubench = _case_command(
        _member(case_schema="embench", selector="--filter"),
        "embench/crc32-O2", "s")
    checks.append(("canonical embench case id => filter bench + single --opt",
                   "--filter '^crc32$' --opt O2" in ubench, ubench[-90:]))
    tbench = _case_command(
        _member(case_schema="embench", selector="--only",
                cmd="python3 tdd/ee-tiny/run_embench_tiny.py --opt O0"
                    " --json-out .dadao/t.json"),
        "embench/crc32-O2", "s")
    checks.append(("canonical id selects the tiny case and replaces --opt",
                   "--only crc32" in tbench and "--opt O2" in tbench
                   and "--opt O0" not in tbench
                   and tbench.count("--opt") == 1, tbench[-110:]))

    # 3d2) inst per-case command scans **all** books and every
    #      item gets its own work dir (no shared driver-default directory).
    inst_cmd = _case_command(
        _member(scope="tiny-qemu-system", suite="inst", case_schema="inst",
                selector="--id",
                cmd="python3 tdd/ee-tiny/run_inst_tiny.py --json-out"
                    " .dadao/x.json"),
        "add.si_riii_rb", "add.si_riii_rb")
    checks.append(("inst per-case command adds --books-root tdd/inst",
                   "--books-root tdd/inst" in inst_cmd, inst_cmd[-160:]))
    checks.append(("inst per-case command has a per-item --work-dir",
                   "--work-dir .longrace/logs/sched/work-"
                   "tiny-qemu-system-inst-add.si_riii_rb" in inst_cmd,
                   inst_cmd[-160:]))
    no_wd = _case_command(
        _member(scope="user-qemu-user", suite="llvm-ts", case_schema="llvm",
                selector="--only",
                cmd="python3 tdd/ee-user/run_llvm_ts_user.py --json-out"
                    " .dadao/y.json"),
        "simd", "simd")
    checks.append(("base without --work-dir still gets one (unconditional)",
                   no_wd.count("--work-dir") == 1
                   and "--work-dir .longrace/logs/sched/work-"
                       "user-qemu-user-llvm-ts-simd" in no_wd, no_wd[-140:]))
    other_wd = _case_command(
        _member(scope="user-gem5-se-atomic", suite="llvm-ts",
                case_schema="llvm", selector="--only",
                cmd="python3 tdd/ee-user/run_llvm_ts_user.py --json-out"
                    " .dadao/z.json"),
        "simd", "simd")
    checks.append(("same case in another member => different work-dir",
                   no_wd.split("--work-dir", 1)[1].split()[0]
                   != other_wd.split("--work-dir", 1)[1].split()[0],
                   "%s vs %s" % (no_wd[-60:], other_wd[-60:])))

    # 3d4) per-case command carries the platform timeout into the
    #      driver (defaults are 60/300/600 s and used to cut long cases short).
    def _tmo_cmd(schema, cmd, case="c", engine_class="qemu", selector="--only"):
        return _case_command(_member(case_schema=schema, cmd=cmd,
                                     engine_class=engine_class,
                                     selector=selector), case, "s")

    for schema, ec, cmd, want in (
            ("embench", "qemu", "python3 tdd/ee-tiny/run_embench_tiny.py",
             "--timeout 10800"),
            ("embench", "rtl",
             "python3 tdd/ee-tiny/run_embench_tiny.py --engine chipyard",
             "--timeout 32400"),
            ("ansibench", "gem5",
             "python3 tdd/ee-tiny/run_ansibench_tiny.py --engine gem5",
             "--timeout 32400"),
            ("libc", "qemu", "python3 tdd/ee-user/run_libc_test_user.py",
             "--timeout 10800"),
            ("llvm", "gem5",
             "python3 tdd/ee-user/run_llvm_ts_user.py --engine gem5-se",
             "--timeout 32400")):
        built = _tmo_cmd(schema, cmd, engine_class=ec, selector="--filter")
        checks.append(("%s/%s per-case carries %s" % (schema, ec, want),
                       want in built and built.count("--timeout ") == 1,
                       built[-90:]))
    for ec, cmd, want in (
            ("qemu", "python3 tdd/ee-tiny/run_picolibc_tests_tiny.py",
             "--timeout-scale 180"),
            ("rtl",
             "python3 tdd/ee-tiny/run_picolibc_tests_tiny.py"
             " --engine chipyard", "--timeout-scale 540")):
        built = _tmo_cmd("picolibc", cmd, engine_class=ec)
        checks.append(("picolibc/%s per-case carries %s" % (ec, want),
                       want in built and built.count("--timeout-scale") == 1,
                       built[-90:]))
    kept = _tmo_cmd("embench", "python3 x.py --timeout 99", "c", "rtl")
    checks.append(("explicit --timeout is not appended twice",
                   kept.count("--timeout ") == 1
                   and "--timeout 99" in kept and "32400" not in kept,
                   kept[-60:]))
    g5 = _tmo_cmd("ansibench",
                  "python3 tdd/ee-tiny/run_ansibench_tiny.py --engine gem5",
                  engine_class="gem5")
    checks.append(("gem5 ansibench aligns its own --timeout-gem5",
                   "--timeout-gem5 32400" in g5
                   and "--timeout-gem5" in g5, g5[-110:]))
    g5u = _tmo_cmd("embench",
                   "python3 tdd/ee-user/run_embench_user.py --engine gem5-se",
                   engine_class="gem5")
    checks.append(("gem5 user embench aligns its own --gem5-timeout",
                   "--gem5-timeout 32400" in g5u, g5u[-110:]))
    checks.append(("qemu member gets no gem5-specific budget",
                   "--gem5-timeout" not in _tmo_cmd(
                       "embench", "python3 tdd/ee-user/run_embench_user.py")
                   and "--timeout-gem5" not in _tmo_cmd(
                       "ansibench",
                       "python3 tdd/ee-tiny/run_ansibench_tiny.py"),
                   "qemu"))
    built = _tmo_cmd("suite", "python3 x.py")
    checks.append(("suite gets no driver timeout flag",
                   "--timeout " not in built
                   and "--timeout-scale" not in built, built[-50:]))
    # `inst` maps the platform to its own flag (the driver's
    # defaults 1800/3600/7200 s are narrower than 10800/32400/32400 s).
    for ec, cmd, want in (
            ("qemu", "python3 tdd/ee-tiny/run_inst_tiny.py",
             "--timeout-qemu 10800"),
            ("gem5", "python3 tdd/ee-tiny/run_inst_tiny.py --platforms gem5",
             "--timeout-gem5 32400"),
            ("rtl",
             "python3 tdd/ee-tiny/run_inst_tiny.py --platforms chipyard",
             "--timeout-chipyard 32400")):
        built = _tmo_cmd("inst", cmd, engine_class=ec, selector="--id")
        flag = want.split()[0]
        checks.append(("inst/%s per-case carries %s" % (ec, want),
                       want in built and built.count(flag) == 1, built[-90:]))
    # arch uses one `--timeout` (default qemu/gem5 10 s, rtl 600 s).
    for ec, cmd, want in (
            ("qemu", "python3 tdd/arch/run_arch.py", "--timeout 10800"),
            ("gem5", "python3 tdd/arch/run_arch.py --platforms gem5",
             "--timeout 32400"),
            ("rtl", "python3 tdd/arch/run_arch.py --platforms chipyard",
             "--timeout 32400")):
        built = _tmo_cmd("arch", cmd, case="arch-umon-001",
                         engine_class=ec, selector="--case")
        checks.append(("arch/%s per-case carries %s" % (ec, want),
                       want in built and built.count("--timeout ") == 1,
                       built[-90:]))
    # The four-way idl driver runs all three engines => every platform budget.
    idl_built = _tmo_cmd(
        "idl", "python3 idl/tools/idl_four_way.py --platforms"
               " qemu,gem5,chipyard --jobs 48", case="ld.o_rrii_rd",
        engine_class="rtl")
    checks.append(("idl per-case aligns all three platform budgets",
                   all("--timeout-%s 32400" % p in idl_built
                       for p in ("qemu", "gem5", "chipyard")), idl_built[-130:]))
    inst_kept = _tmo_cmd("inst",
                         "python3 tdd/ee-tiny/run_inst_tiny.py"
                         " --timeout-qemu 60", engine_class="qemu",
                         selector="--id")
    checks.append(("explicit --timeout-qemu is not appended twice",
                   inst_kept.count("--timeout-qemu") == 1
                   and "--timeout-qemu 60" in inst_kept
                   and "10800" not in inst_kept, inst_kept[-70:]))

    # 3d6) arch passes the case's own --mode (a fixed hmon made
    #      every smon/umon-only case rc=2); --jobs is forced to 1 per case.
    mode_pmem = _tmo_cmd("arch", "python3 tdd/arch/run_arch.py",
                         case="arch-pmem-002")
    checks.append(("arch-pmem-002 (smon/umon only) => --mode smon",
                   "--mode smon" in mode_pmem, mode_pmem[-90:]))
    mode_umon = _tmo_cmd("arch", "python3 tdd/arch/run_arch.py",
                         case="arch-umon-001")
    checks.append(("arch-umon-001 (hmon) => --mode hmon",
                   "--mode hmon" in mode_umon, mode_umon[-90:]))
    fixed = _tmo_cmd("arch", "python3 tdd/arch/run_arch.py --mode hmon",
                     case="arch-pmem-002")
    checks.append(("a fixed member --mode is replaced, not duplicated",
                   "--mode smon" in fixed and fixed.count("--mode") == 1
                   and "--mode hmon" not in fixed, fixed[-90:]))
    jobs_cmd = _tmo_cmd("embench", "python3 tdd/ee-tiny/run_embench_tiny.py"
                        " --jobs 48", case="crc32")
    checks.append(("per-case command forces --jobs 1 (48 => 1)",
                   "--jobs 1" in jobs_cmd and "--jobs 48" not in jobs_cmd,
                   jobs_cmd[-90:]))
    jobs_eq = _tmo_cmd("picolibc",
                       "python3 tdd/ee-tiny/run_picolibc_tests_tiny.py"
                       " --jobs=8", case="basename")
    checks.append(("--jobs=8 form is also forced to 1",
                   "--jobs 1" in jobs_eq and "--jobs=8" not in jobs_eq,
                   jobs_eq[-90:]))
    kept_scale = _tmo_cmd(
        "picolibc",
        "python3 tdd/ee-tiny/run_picolibc_tests_tiny.py --timeout-scale 7",
        "c", "rtl")
    checks.append(("explicit --timeout-scale is not appended twice",
                   kept_scale.count("--timeout-scale") == 1
                   and "--timeout-scale 7" in kept_scale,
                   kept_scale[-60:]))

    # 3d5) F3: `--id` scans all books by stem; a stem repeated
    #      across books must fail closed and name the duplicate.
    repo_root = Path(__file__).resolve().parents[2]
    real_stems = [p.stem for p in (repo_root / "tdd" / "inst").rglob("*.S")]
    checks.append(("tdd/inst stems are globally unique (real inventory)",
                   len(real_stems) == len(set(real_stems)),
                   "%d stems, %d unique" % (len(real_stems),
                                            len(set(real_stems)))))
    dup_repo = base / "dup-stem-repo"
    for book in ("01", "02"):
        (dup_repo / "tdd" / "inst" / book).mkdir(parents=True)
        (dup_repo / "tdd" / "inst" / book / "same.S").write_text("main:\n")
    try:
        catalog_cases(_member(scope="tiny-qemu-system", suite="inst",
                              case_schema="inst", selector="--id"), dup_repo)
        dup_err = ""
    except CatalogError as exc:
        dup_err = str(exc)
    checks.append(("cross-book duplicate stem => CatalogError names it",
                   "same" in dup_err and "同名 stem" in dup_err, dup_err[:160]))

    # 3d3) verdict 词表归一 + 成员判定。
    for raw, want in (("pass", "PASS"), ("ok", "PASS"), ("PASS", "PASS"),
                      ("fail", "FAIL"), ("blocked", "BLOCKED"),
                      ("excluded", "EXCLUDED"), ("skipped", "EXCLUDED"),
                      ("known-fail", "KNOWN-FAIL"), ("timeout", "TIMEOUT"),
                      ("not-applicable", "NOT-APPLICABLE"),
                      ("MISSING", "MISSING")):
        got = normalize_verdict(raw)
        checks.append(("normalize_verdict(%r) = %s" % (raw, want),
                       got == want, "got=%s" % got))
    mixed = verdict_counts([{"verdict": "pass"}, {"verdict": "blocked"},
                            {"verdict": "known-fail"}])
    checks.append(("pass+blocked+known-fail => BLOCKED (not red)",
                   member_status(mixed) == "BLOCKED", str(mixed)))
    fail_mixed = verdict_counts([{"verdict": "pass"}, {"verdict": "fail"}])
    checks.append(("one lowercase fail => FAIL",
                   member_status(fail_mixed) == "FAIL", str(fail_mixed)))
    checks.append(("timeout is red (status TIMEOUT)",
                   member_status(verdict_counts([{"verdict": "timeout"}]))
                   == "TIMEOUT", "timeout"))
    na_only = verdict_counts([{"verdict": "NOT-APPLICABLE"}])
    checks.append(("not-applicable is not red (status NOT-APPLICABLE)",
                   member_status(na_only) == "NOT-APPLICABLE"
                   and na_only.get("not_applicable") == 1, str(na_only)))

    # 3e) coverage assertion has a reachable FAIL: the idl catalog (tdd/inst)
    #     is cross-checked against the four-way manifest; a deletion is red.
    idl_repo = base / "idl-repo"
    (idl_repo / "tdd" / "inst" / "01").mkdir(parents=True)
    (idl_repo / "tdd" / "inst" / "01" / "x.S").write_text("main:\n")
    (idl_repo / "tdd" / "inst" / "01" / "y.S").write_text("main:\n")
    (idl_repo / "idl" / "data").mkdir(parents=True)
    (idl_repo / "idl" / "data" / "idl_exec_cases.toml").write_text(
        "[[case]]\nimage = \"tdd/inst/01/x.S\"\ncategory = \"x\"\n")
    idl_member = _member(scope="tiny-four-way", suite="idl",
                         case_schema="idl", selector="--only",
                         cmd="python3 idl/tools/idl_four_way.py")
    try:
        items_from_members([idl_member], None, {}, {}, lambda m: 3600,
                           repo=idl_repo)
        cov_err = ""
    except CatalogError as exc:
        cov_err = str(exc)
    checks.append(("coverage assertion names the member when catalog drifts",
                   "tiny-four-way:idl" in cov_err and "覆盖断言" in cov_err
                   and "catalog=2" in cov_err and "独立清单=1" in cov_err,
                   cov_err[:200]))
    # green: one [[case]] per image => no error
    (idl_repo / "tdd" / "inst" / "01" / "y.S").unlink()
    checks.append(("coverage assertion green when catalog matches",
                   len(items_from_members([idl_member], None, {}, {},
                                          lambda m: 3600,
                                          repo=idl_repo)) == 1, "1 item"))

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
    checks.append(("startup transport fields reported",
                   pool_report.get("spawn_max_per_node") == SPAWN_MAX_PER_NODE
                   and pool_report.get("registered") == 116
                   and isinstance(pool_report.get("startup_ready_s"), float)
                   and (pool_report.get("transport") or {}).get(
                       "connection_closed") == 0,
                   "cap=%s registered=%s closed=%s"
                   % (pool_report.get("spawn_max_per_node"),
                      pool_report.get("registered"),
                      (pool_report.get("transport") or {}).get(
                          "connection_closed"))))
    # Spawn gate really blocks: 3rd concurrent handshake waits for a slot.
    gate_sched = Scheduler(resolve_nodes("gate:local@8"), repo,
                           "selftest-spawn-gate", heartbeat_interval=5,
                           stagger_s=0.0, spawn_max_per_node=2)
    gate_w = gate_sched.workers
    got = {}
    held = (gate_sched._acquire_spawn_slot(gate_w[0])
            and gate_sched._acquire_spawn_slot(gate_w[1]))
    gate_th = threading.Thread(
        target=lambda: got.setdefault("r",
                                      gate_sched._acquire_spawn_slot(gate_w[2])),
        daemon=True)
    gate_th.start()
    gate_th.join(0.3)
    blocked = gate_th.is_alive() and "r" not in got
    gate_sched._release_spawn_slot(gate_w[0])
    gate_th.join(2.0)
    checks.append(("spawn gate caps concurrent handshakes (3rd waits)",
                   held and blocked and got.get("r") is True,
                   "held=%s blocked=%s acquired_after_release=%s"
                   % (held, blocked, got.get("r"))))
    gate_sched._release_spawn_slot(gate_w[1])
    gate_sched._release_spawn_slot(gate_w[2])
    checks.append(("startup knobs honor constructor override",
                   gate_sched.spawn_gate == 2 and gate_sched.ssh_mux is True,
                   "gate=%d mux=%s" % (gate_sched.spawn_gate,
                                       gate_sched.ssh_mux)))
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

    # 4b) a shared lane is exclusive **per node**. Two Linux
    #     items on one node used to write the same kernel build tree
    #     (headers_install) and the same suite root (LTP build) at once
    #     (unifdef ... .tmp / libltp.a did not build).  The blocked item must
    #     stay queued and be dispatched when the lane is released (no retry,
    #     no drop); items on *other* nodes still run in parallel.
    lane_nodes = resolve_nodes("fake-lane:local@4 fake-lane2:local@4")
    lane_sched = Scheduler(lane_nodes, repo, "selftest-lane",
                           heartbeat_interval=5, stagger_s=0.0)
    lane_items = []
    for i in range(3):
        for node_name in ("fake-lane", "fake-lane2"):
            item = _item("lane-%s-r%02d" % (node_name, i), 1, 0.4,
                         cases=["c"])
            item.lane = "unit-lane"
            lane_items.append(item)
    free_item = _item("free", 1, 0.4, cases=["f"])
    lane_report = lane_sched.run(lane_items + [free_item])
    lane_spans: dict[str, list[float]] = {}
    for row in lane_report["timeline"]:
        if row.get("lane") != "unit-lane" or row["event"] not in (
                "start", "end"):
            continue
        span = lane_spans.setdefault(row["node"], [row["t"], row["t"]])
        span[0] = min(span[0], row["t"])
        span[1] = max(span[1], row["t"])
    overlap_s = 0.0
    if len(lane_spans) == 2:
        (a0, a1), (b0, b1) = sorted(lane_spans.values())
        overlap_s = min(a1, b1) - max(a0, b0)
    lane_done_all = {r["item_id"]: r["rc"] for r in lane_report["results"]}
    lane_done = {k: v for k, v in lane_done_all.items()
                 if k in {it.item_id for it in lane_items}}
    checks.append(("lane items never overlap on one node (lane_overlap=1)",
                   lane_overlap(lane_report["timeline"], "unit-lane") == 1,
                   "max=%d" % lane_overlap(lane_report["timeline"],
                                           "unit-lane")))
    checks.append(("lane is per node (both nodes' lane spans overlap)",
                   len(lane_spans) == 2 and overlap_s > 0.2,
                   "spans=%s overlap=%.3fs" % (lane_spans, overlap_s)))
    checks.append(("blocked lane item is deferred, not failed (lane_wait)",
                   lane_report["lane_waits"] >= 1
                   and bool([e for e in lane_report["timeline"]
                             if e["event"] == "lane_wait"
                             and e.get("lane") == "unit-lane"
                             and e.get("blocked_by")]),
                   "lane_waits=%d" % lane_report["lane_waits"]))
    checks.append(("all lane items complete exactly once (no retry needed)",
                   lane_done == {it.item_id: 0 for it in lane_items}
                   and len(lane_done_all) == len(lane_items) + 1,
                   "results=%s" % sorted(lane_done.items())))
    checks.append(("a non-lane item still runs beside the lane on one node",
                   _same_node_overlap(lane_report["timeline"]) >= 2
                   and lane_done_all.get("free") == 0,
                   "same_node_peak=%d free_rc=%s"
                   % (_same_node_overlap(lane_report["timeline"]),
                      lane_done_all.get("free"))))

    # 4c) matrix wiring: every vast-linux member carries the lane, and the
    #     per-case items of the runnable ltp member carry it too.
    lane_members = [m for m in matrix.DEFAULT_MEMBERS if m.shared_lane]
    checks.append(("all 10 vast Linux members declare the shared lane",
                   {m.shared_lane for m in lane_members}
                   == {"linux-shared-tree"} and len(lane_members) == 10,
                   "members=%d" % len(lane_members)))
    checks.append(("non-Linux members carry no lane",
                   not [m for m in matrix.DEFAULT_MEMBERS
                        if not m.suite.startswith(("ltp", "kselftest",
                                                   "linux-"))
                        and m.shared_lane],
                   "ok"))
    ltp_member = next(m for m in matrix.DEFAULT_MEMBERS
                      if m.scope == "vast-qemu-system" and m.suite == "ltp")
    ltp_items = items_from_members([ltp_member], None, {}, {},
                                   lambda m: 3600, repo=repo_root)
    checks.append(("every real ltp per-case item carries the lane (%d items)"
                   % len(ltp_items),
                   bool(ltp_items) and all(
                       it.lane == "linux-shared-tree" for it in ltp_items),
                   "lanes=%s" % sorted({it.lane for it in ltp_items})))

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
    # The simulator shape (tdd/shared/signature.py): the driver spawns a
    # grandchild with setsid.  killpg(driver) alone leaves it alive.
    sim_pidfile = base / "sim-child.pid"
    (repo / "sim_driver.py").write_text(
        "import subprocess, sys, time\n"
        "child = subprocess.Popen(['sleep', '300'], start_new_session=True)\n"
        "open(sys.argv[1], 'w').write(str(child.pid))\n"
        "time.sleep(300)\n")
    spawn = Item(item_id="spawn", scope="s", suite="s", cases=["spawn"],
                 est_s=2, commands=[_cmd(
                     "python3 sim_driver.py %s" % sim_pidfile, 1, kind="sleep")],
                 timeout_s=1)
    timeout_report = tmo.run([short_budget, spawn, after])
    sim_pid = int(sim_pidfile.read_text().strip()) if sim_pidfile.is_file() else 0
    alive = False
    if sim_pid:
        try:
            os.kill(sim_pid, 0)
            alive = True
        except (ProcessLookupError, PermissionError):
            alive = False
    if alive:                                   # never leave it behind
        try:
            os.kill(sim_pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    spawn_rec = [r for r in timeout_report["results"]
                 if r["item_id"] == "spawn"]
    checks.append(("setsid grandchild (simulator) is killed on timeout",
                   sim_pid > 0 and not alive,
                   "pid=%d alive=%s" % (sim_pid, alive)))
    checks.append(("timeout records no leftover pids (leaks empty)",
                   bool(spawn_rec) and spawn_rec[0]["rc"] == 124
                   and spawn_rec[0].get("leaks") == [],
                   str([(r["rc"], r.get("leaks")) for r in spawn_rec])))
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

    # 6b) stale artifact JSON: a crashing worker command must not be judged
    #     from the previous round's JSON (worker deletes + freshness-checks it).
    stale_json = repo / "stale-artifact.json"
    stale_json.write_text(json.dumps(
        {"cases": [{"name": "c", "klass": "pass", "run_seconds": 1.0}]}))
    stale_sched = Scheduler(resolve_nodes("stale-node:local@1"), repo,
                            "selftest-stale-json", heartbeat_interval=5,
                            stagger_s=0.0)
    stale_item = Item(item_id="stale", scope="s", suite="s", cases=["c"],
                      est_s=1,
                      commands=[_cmd("false --json-out %s" % stale_json, 10,
                                     kind="ansibench")],
                      timeout_s=10)
    stale_report = stale_sched.run([stale_item])
    stale_rec = stale_report["results"][0] if stale_report["results"] else {}
    stale_cases = stale_rec.get("cases") or []
    checks.append(("stale JSON after crashing worker cmd => no PASS case",
                   stale_rec.get("rc") == 1
                   and not any(c.get("ok") or str(c.get("verdict", "")).upper()
                               in ("PASS", "PASSED")
                               for c in stale_cases),
                   "rc=%s cases=%s" % (stale_rec.get("rc"), stale_cases)))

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
    # a user-embench record names benchmark+opt, not the id; the
    # worker must spell it canonically (and must never double-suffix an id).
    art = base / "artifact-embench-user.json"
    art.write_text(json.dumps({"cases": [
        {"benchmark": "crc32", "opt": "O2", "klass": "pass",
         "run_seconds": 1.0},
        {"case_id": "embench/aha-mont64-O2", "benchmark": "aha-mont64",
         "opt": "O2", "klass": "pass", "run_seconds": 1.0}]}))
    rows = worker_ns["parse"]("embench", str(art), [], 1.0)
    ids = [r["id"] for r in rows]
    checks.append(("worker parse builds/keeps canonical embench id",
                   ids == ["embench/crc32-O2", "embench/aha-mont64-O2"],
                   str(ids)))
    ltp_log = base / "missing-ltp.log"
    ltp_log.write_text(
        "run_suite: SETUP ERROR: /repo/.work/source/ltp is not the LTP tree "
        "— run 'make fetch' first\n")
    reason = worker_ns["_missing_source_reason"](str(ltp_log))
    checks.append(("LTP tree absent => not-applicable reason (缺源树)",
                   "ltp 缺源树" in reason and "make fetch" in reason,
                   reason[:120]))
    kst_log = base / "missing-kst.log"
    kst_log.write_text(
        "build_suite: SETUP ERROR: /repo/.work/source/linux/tools/testing/"
        "selftests not found — run 'make fetch' first\n")
    kst = worker_ns["_missing_source_reason"](str(kst_log))
    checks.append(("kselftest tree absent => not-applicable reason (缺源树)",
                   "kselftest 缺源树" in kst, kst[:120]))
    other_log = base / "other-setup.log"
    other_log.write_text("SETUP ERROR: something else — run 'make fetch' first\n")
    checks.append(("unrelated setup error is not excused as not-applicable",
                   worker_ns["_missing_source_reason"](str(other_log)) == "",
                   "empty"))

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

    # 8) preflight: every group runs (no first-failure cancellation), order is
    #    preserved, default concurrency = len(groups), SKIP is not FAIL.
    pf_log = base / "preflight"
    groups = [
        {"group": "ok", "res": "r1", "cmd": "true", "desc": "d0"},
        {"group": "bad", "res": "r2", "cmd": "false", "desc": "d1"},
        {"group": "later", "res": "r3", "cmd": "true", "desc": "d2"}]
    rows = run_preflight(repo, pf_log, groups=groups)
    checks.append(("preflight keeps group order and records rc",
                   [r["group"] for r in rows] == ["ok", "bad", "later"]
                   and [r["rc"] for r in rows] == [0, 1, 0],
                   str([(r["group"], r["rc"], r["status"]) for r in rows])))
    checks.append(("a failing group does not cancel the later groups",
                   rows[1]["status"] == "FAIL" and rows[2]["status"] == "PASS",
                   str([(r["group"], r["status"]) for r in rows])))
    checks.append(("preflight desc warns wall is not comparable",
                   all("不可横比" in r["desc"] for r in rows),
                   str([r["desc"] for r in rows])))
    os.environ.pop("LONGRACE_PREFLIGHT_JOBS", None)
    checks.append(("default preflight jobs = number of groups",
                   preflight_jobs(groups) == len(groups),
                   "jobs=%d groups=%d" % (preflight_jobs(groups), len(groups))))
    slow = [{"group": "s%d" % i, "res": "slow%d" % i,
             "cmd": "python3 -c 'import time;time.sleep(0.5)'"}
            for i in range(3)]
    t0 = time.monotonic()
    run_preflight(repo, pf_log, groups=slow, jobs=1)
    serial_wall = time.monotonic() - t0
    t0 = time.monotonic()
    run_preflight(repo, pf_log, groups=slow)
    parallel_wall = time.monotonic() - t0
    checks.append(("bounded concurrency (3x0.5 s): parallel wall < serial/2",
                   parallel_wall * 2 < serial_wall,
                   "serial=%.2fs parallel=%.2fs"
                   % (serial_wall, parallel_wall)))
    skip_repo = base / "skip-repo"
    skip_repo.mkdir()
    skip_rows = run_preflight(skip_repo, pf_log, groups=[
        {"group": "pair", "res": "pair", "cmd": "true",
         "pair": {"config": "WumingTinyConfig"}}])
    checks.append(("SKIP(shared-tree-busy) is rc=0, not FAIL",
                   skip_rows[0]["status"] == "SKIP(shared-tree-busy)"
                   and skip_rows[0]["rc"] == 0,
                   str([(r["group"], r["status"], r["rc"])
                        for r in skip_rows])))
    # 8b) lanes: same res => one serial lane; a shared work dir with two
    #     different res labels is a reachable FAIL naming both groups.
    lanes = preflight_lanes([{"group": "a", "res": "x"},
                             {"group": "b", "res": "x"},
                             {"group": "c", "res": "y"}])
    checks.append(("same res => one serial lane",
                   sorted(len(v) for v in lanes.values()) == [1, 2]
                   and preflight_jobs([{"group": "a", "res": "x"},
                                       {"group": "b", "res": "x"}]) == 1,
                   str({k: [g["group"] for g in v]
                        for k, v in lanes.items()})))
    shared_work = str(base / "libtest-shared")
    try:
        run_preflight(repo, pf_log, groups=[
            {"group": "g07", "res": "libc", "work": shared_work,
             "cmd": "true"},
            {"group": "g08", "res": "libc-other", "work": shared_work,
             "cmd": "true"}])
        lane_err = ""
    except SchedulerError as exc:
        lane_err = str(exc)
    checks.append(("shared work dir with different res => FAIL names both",
                   "g07" in lane_err and "g08" in lane_err
                   and "同时使用" in lane_err, lane_err[:200]))
    checks.append(("same work dir + same res => no problem",
                   not preflight_resource_problems([
                       {"group": "g07", "res": "libc", "work": shared_work},
                       {"group": "g08", "res": "libc", "work": shared_work}]),
                   "ok"))
    checks.append(("jobs override never exceeds the lane count",
                   preflight_jobs([{"group": "a", "res": "x"},
                                   {"group": "b", "res": "x"}], 8) == 1,
                   "jobs=%d" % preflight_jobs(
                       [{"group": "a", "res": "x"},
                        {"group": "b", "res": "x"}], 8)))

    # 8c) node corpus source-state gate: present => content
    # check, absent => NOT-APPLICABLE, mismatch => FAIL naming node+corpus.
    corpus_repo = base / "corpus-repo"
    (corpus_repo / "sdd" / "flow").mkdir(parents=True)
    (corpus_repo / "sdd" / "flow" / "check_patch_tree.py").write_text(
        "#!/usr/bin/env python3\n"
        "import sys\n"
        "from pathlib import Path\n"
        "root = Path(__file__).resolve().parents[2]\n"
        "comp = sys.argv[sys.argv.index('--source-state') + 1]\n"
        "fake = root / '.fake'\n"
        "if (fake / (comp + '.patchless')).exists():\n"
        "    print('check-patch-tree --source-state: %s: patchless; skipped' % comp)\n"
        "    raise SystemExit(0)\n"
        "if (fake / (comp + '.fail')).exists():\n"
        "    print('check-patch-tree --source-state: %s: FAIL HEAD=deadbeef "
        "count=1 clean=True expected=1 content=FAIL' % comp)\n"
        "    print('check-patch-tree --source-state: %s: assertion 6: x.c "
        "differs' % comp, file=sys.stderr)\n"
        "    raise SystemExit(1)\n"
        "print('check-patch-tree --source-state: %s: OK HEAD=deadbeef "
        "count=1 clean=True expected=1 content=OK' % comp)\n")
    names = [c.component for c in node_corpora.CORPORA]
    (corpus_repo / ".manifests.toml").write_text(
        "schema = 2\nwork_root = '.work'\n\n"
        + "".join(
            "[[component]]\nname = \"%s\"\nenabled = true\n"
            "repository = \"https://example.invalid/%s.git\"\n"
            "commit = \"%s\"\n%s\n"
            % (name, name, "0123456789abcdef" * 2 + "01234567",
               "patchless = true\n" if name == "llvm-test-suite" else "")
            for name in names))
    (corpus_repo / ".fake").mkdir()
    (corpus_repo / ".fake" / "llvm-test-suite.patchless").write_text("")
    for corpus in node_corpora.CORPORA:
        if corpus.label == "picolibc":       # absent => NOT-APPLICABLE
            continue
        src = corpus_repo / corpus.source_rel
        (src / ".git").mkdir(parents=True)
        if corpus.probe:
            (src / corpus.probe).mkdir(parents=True)
    corpus_node = Node("fake-corpus", "local", 4, False, 2)
    crows = preflight_nodes_source_state(
        corpus_repo, base / "corpus-pf", [corpus_node], jobs=4)
    by_label = {r["group"].rsplit(":", 1)[-1]: r for r in crows}
    checks.append(("node corpus: matching tree => PASS content=OK",
                   by_label["embench-iot"]["status"] == "PASS"
                   and "content=OK" in by_label["embench-iot"]["desc"],
                   by_label["embench-iot"]["desc"][:120]))
    checks.append(("node corpus: absent tree => NOT-APPLICABLE, not red",
                   by_label["picolibc"]["status"] == "PASS"
                   and by_label["picolibc"]["rc"] == 0
                   and "NOT-APPLICABLE" in by_label["picolibc"]["desc"],
                   by_label["picolibc"]["desc"][:120]))
    checks.append(("node corpus: patchless tree => named, not faked content",
                   by_label["llvm-ts"]["status"] == "PASS"
                   and "patchless" in by_label["llvm-ts"]["desc"],
                   by_label["llvm-ts"]["desc"][:120]))
    (corpus_repo / ".fake" / "embench-iot.fail").write_text("")
    frows = preflight_nodes_source_state(
        corpus_repo, base / "corpus-pf-fail", [corpus_node], jobs=4)
    fbad = {r["group"].rsplit(":", 1)[-1]: r for r in frows}
    checks.append(("node corpus: content mismatch => FAIL names node+corpus",
                   fbad["embench-iot"]["status"] == "FAIL"
                   and fbad["embench-iot"]["rc"] != 0
                   and "fake-corpus" in fbad["embench-iot"]["group"]
                   and "embench-iot" in fbad["embench-iot"]["group"]
                   and "FAIL" in fbad["embench-iot"]["desc"],
                   fbad["embench-iot"]["desc"][:140]))
    checks.append(("node corpus: one mismatch does not red the other corpora",
                   fbad["libc-test"]["status"] == "PASS"
                   and fbad["ltp"]["status"] == "PASS",
                   "libc=%s ltp=%s" % (fbad["libc-test"]["status"],
                                       fbad["ltp"]["status"])))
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

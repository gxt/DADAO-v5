#!/usr/bin/env bash
# sync_node_repo.sh — 把主控机当前 master 同步到构建节点，并把节点工作树恢复干净。
#
# 背景（用户 2026-11-09）：「server207 中的仓库已经非常乱了……建议每次远程任务之后
# 都同步一次仓库」。节点只承担构建/运行/调试，**所有仓库修改在主控机**；节点工作树
# 出现改动或未跟踪文件，说明同步方式（rsync 文件 / 手动 checkout）没有更新 git 状态。
#
# 做法：git bundle（只含 master）+ ssh fetch + reset --hard + clean -fd。
#   - `.work/`、`.cache/` 是 gitignore，`clean -fd` 不会删（不加 -x）。
#   - 节点上若有本地改动，会先打印清单再丢弃（符合「节点不承担仓库修改」）。
#
# 并发（ISS-m20-763）：bundle 名带 PID + 纳秒时间戳，本地与节点侧都用这个唯一名；
# 两个会话同时同步同一节点时互不覆盖（固定名会被 `git bundle` 的 `.lock` 拒绝，
# 或多个会话 scp/fetch 同一个正在写的文件 ⇒ rc=128）。本地 bundle 退出时删除。
# 节点侧的 fetch/reset/clean 与组件重放仍共用同一个工作树，故整段用 `flock`
# 串行化（等待而不是失败；不得靠重试掩盖）。
#
# 测试语料源树默认对齐（m20-infra-055）：节点只需要测试语料源树，不需要
# qemu/gem5/chipyard/linux/musl/busybox 的构建源（那些由主控机 .longrace 私有树
# 构建后只同步产物）。默认对每个**存在且可重放**的 `.work/source/<corpus>`
# （embench-iot / libc-test / picolibc / ltp）跑 `replay_source.sh <corpus>`；
# 缺树只告警、不判错（节点可只跑不需要该语料的成员）。llvm-ts 无补丁集、
# kselftest 在私有 `.longrace/source/linux`，两者由 longrace 门控只验存在/内容。
# 清单与 longrace 前置共用 `tools/infra/node_corpora.py`，避免一边加、一边漏。
#
# `--reset-components`（ISS-left-017）：**仓库**同步干净不等于**组件源树**可重放。
# 节点 `.work/source/<c>` 停在旧的 `dadao: <c> patch series` 提交时，
# `apply_series --component <c>` 会以「HEAD is neither base nor base+1 …」拒绝，整个
# 远端构建就卡在一步手工 `git reset`。该选项在仓库同步后，对每个 enabled 且非
# patchless 的组件跑 `tools/infra/replay_source.sh <c>`（按 `components.lock.toml`
# 的 base reset + 重放 master 补丁集 + E1 自检）；`REBUILD=1` 时再跑对应的
# `make build-*`（映射见下；chipyard 的 Verilator 重建代价大，只提示不自动跑）。
#
# 用法:
#   tools/infra/sync_node_repo.sh                       # 用 $DADAO_NODES
#   tools/infra/sync_node_repo.sh gxt@host1,gxt@host2
#   tools/infra/sync_node_repo.sh --reset-components    # 同步 + 组件源树重置
#   REBUILD=1 tools/infra/sync_node_repo.sh --reset-components gxt@host1
#   REPO=~/DADAO-v5 tools/infra/sync_node_repo.sh       # 节点仓库路径（默认 ~/DADAO-v5）
#
# 退出码: 0 = 全部节点 HEAD 与主控机一致且工作树干净（含要求的组件重置/重建）；
#         非零 = 任一节点失败。
set -euo pipefail

usage() {
    sed -n '2,42p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//' >&2
    exit 2
}

RESET_COMPONENTS=0
HOSTS_ARG=""
while [ "$#" -gt 0 ]; do
    case "$1" in
        -h|--help) usage ;;
        --reset-components) RESET_COMPONENTS=1 ;;
        --) shift; break ;;
        -*) echo "sync-node-repo: ERROR: 未知选项 $1（见 --help）" >&2; exit 2 ;;
        *) [ -z "$HOSTS_ARG" ] || { echo "sync-node-repo: ERROR: 多余参数 $1" >&2; exit 2; }
           HOSTS_ARG="$1" ;;
    esac
    shift
done

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT"

HOSTS="${HOSTS_ARG:-${DADAO_NODES:-}}"
REMOTE_REPO="${REPO:-}"
BUNDLE_DIR="$ROOT/.work/node-sync"
# Unique per process: concurrent sessions must never share a bundle path
# (ISS-m20-763).  The remote name is derived from it, so the node fetch below
# reads this run's bundle only.
BUNDLE_BASENAME="DADAO-v5-master.$$.$(date +%s%N).bundle"
BUNDLE="$BUNDLE_DIR/$BUNDLE_BASENAME"
trap 'rm -f "$BUNDLE"' EXIT
PYTHON="${PYTHON:-python3}"

if [ -z "$HOSTS" ]; then
    echo "sync-node-repo: ERROR: 没有节点清单；传参数或用 DADAO_NODES" >&2
    exit 2
fi

# 组件清单（本地 manifest 是唯一真源；节点侧只按名字重放）。
COMPONENTS=""
if [ "$RESET_COMPONENTS" -eq 1 ]; then
    COMPONENTS="$("$PYTHON" - "$ROOT" <<'PY'
import sys
import tomllib
from pathlib import Path

repo = Path(sys.argv[1])
with (repo / "manifests/components.lock.toml").open("rb") as stream:
    manifest = tomllib.load(stream)
names = [c["name"] for c in manifest.get("component", [])
         if c.get("enabled") and not c.get("patchless")]
print(" ".join(names))
PY
)"
    echo "sync-node-repo: --reset-components: $COMPONENTS"
fi

# m20-infra-055: corpus source trees are aligned on every sync (no flag to
# remember).  The list is the same one longrace's nodes-source-state gate uses.
CORPUS_COMPONENTS="$("$PYTHON" - "$ROOT" <<'PY'
import sys
from pathlib import Path

repo = Path(sys.argv[1])
sys.path.insert(0, str(repo / "tools" / "infra"))
import node_corpora

print(" ".join(node_corpora.shared_replayable()))
PY
)"
echo "sync-node-repo: corpus sources default-aligned: $CORPUS_COMPONENTS"

mkdir -p "$BUNDLE_DIR"
LOCAL_HEAD="$(git rev-parse master)"
echo "sync-node-repo: local master = $LOCAL_HEAD"
git bundle create "$BUNDLE" master >/dev/null
echo "sync-node-repo: bundle = $BUNDLE ($(du -h "$BUNDLE" | cut -f1)) head=$(git bundle list-heads "$BUNDLE" | awk '{print $1}')"

fail=0
IFS=',' read -ra ARR <<< "$HOSTS"
for host in "${ARR[@]}"; do
    host="${host// /}"
    [ -n "$host" ] || continue
    echo "---- $host"
    scp -q "$BUNDLE" "$host:$BUNDLE_BASENAME"
    if ! ssh -o BatchMode=yes "$host" \
        "REMOTE_REPO='$REMOTE_REPO' WANT='$LOCAL_HEAD' BUNDLE='$BUNDLE_BASENAME' COMPONENTS='$COMPONENTS' CORPUS_COMPONENTS='$CORPUS_COMPONENTS' REBUILD='${REBUILD:-0}' bash -s" <<'EOF'
set -euo pipefail
# One writer per node worktree: a second concurrent sync waits here instead of
# racing the index (`index.lock`) or a component replay (ISS-m20-763).
exec 9>"$HOME/.dadao-sync.lock"
flock -w 1800 9
target="${REMOTE_REPO:-$HOME/DADAO-v5}"
bundle="$HOME/$BUNDLE"
trap 'rm -f "$bundle"' EXIT
cd "$target"
dirty="$(git status --porcelain -uall | wc -l)"
if [ "$dirty" -ne 0 ]; then
    echo "  [warn] 节点工作树不干净（$dirty 项），将被 reset+clean 丢弃："
    # ``|| true``: with ``set -o pipefail``, ``head`` closing the pipe makes
    # ``git status`` die on SIGPIPE (141) ⇒ the pipeline fails and ``set -e``
    # aborted the sync right after printing the warning (dirty node ⇒ no sync).
    git status --porcelain -uall | head -10 | sed 's/^/    /' || true
fi
git fetch "$bundle" master >/dev/null 2>&1
git reset --hard FETCH_HEAD >/dev/null
git clean -fd >/dev/null
node_head="$(git rev-parse HEAD)"
left="$(git status --porcelain -uall | wc -l)"
echo "  head=$node_head dirty=$left"
[ "$left" -eq 0 ] || { echo "  [fail] 清理后仍不干净" >&2; exit 1; }
[ "$node_head" = "$WANT" ] || { echo "  [fail] HEAD 与主控机不一致（want $WANT）" >&2; exit 1; }

# Corpus source trees: present => replay the master patch set by default; a
# node that does not have a corpus tree simply cannot run that suite, which is
# NOT-APPLICABLE at run time, so warn and skip (do not fail the sync).
for c in $CORPUS_COMPONENTS; do
    case " $COMPONENTS " in *" $c "*) continue ;; esac
    if [ -e "$target/.work/source/$c/.git" ]; then
        echo "  [corpus] $c: present -> replay master patch set"
        "$target/tools/infra/replay_source.sh" "$c"
    else
        echo "  [warn] corpus source .work/source/$c absent; skipped (NA)" >&2
    fi
done

rebuild_target() {
    case "$1" in
        llvm-project) echo "install-host" ;;
        qemu)         echo "build-qemu" ;;
        gem5)         echo "build-gem5" ;;
        musl)         echo "build-musl" ;;
        picolibc)     echo "build-picolibc" ;;
        busybox)      echo "build-busybox" ;;
        linux)        echo "linux-vmlinux" ;;
        *)            echo "" ;;
    esac
}

for c in $COMPONENTS; do
    echo "  [reset] $c: base + master patch set"
    "$target/tools/infra/replay_source.sh" "$c"
    if [ "${REBUILD:-0}" = "1" ]; then
        tgt="$(rebuild_target "$c")"
        if [ -n "$tgt" ]; then
            echo "  [rebuild] $c -> make $tgt"
            make -C "$target" "$tgt" "JOBS=${JOBS:-32}"
        else
            echo "  [rebuild] $c: 无自动重建目标（Verilator 代价大），请按需手工 make" >&2
        fi
    fi
done
EOF
    then
        echo "  [fail] $host"
        fail=1
        continue
    fi
done

if [ "$fail" -ne 0 ]; then
    echo "sync-node-repo: FAIL（至少一个节点失败）" >&2
    exit 1
fi
echo "sync-node-repo: PASS（全部节点 = $LOCAL_HEAD 且工作树干净）"

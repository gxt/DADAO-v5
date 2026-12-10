#!/usr/bin/env bash
# sync_node_artifacts.sh — 把主控机的**评测产物**同步到评测节点（幂等，md5 校验）。
#
# 背景（用户 2026-11-14）：ics 节点上产物是 11-13 的旧构建，没人用导致全空转；
# 本脚本只同步**必要的二进制/工具链**，并用 md5 逐件校验，使各节点与主控机一致。
#
# 同步对象（可重建，节点侧只读用）：
#   .work/source/chipyard/sims/verilator/simulator-chipyard.harness-{WumingTinyConfig,WumingVastConfig}
#   .work/source/chipyard/sims/verilator/generated-src/chipyard.harness.TestHarness.<Config>/
#       gen-collateral/{TLROM.sv,SparseTLROM.sv}          （TLROM 守卫的判据源，ISS-429）
#   .dadao/tests/bootrom/{tiny/bootrom_tiny.bin,step5/bootrom_vast.bin}
#                                                           （同上：canonical 固件）
#   .work/build/qemu/qemu-system-dadao
#   .work/source/gem5/build/DADAO/gem5.opt
#   .longrace/build/linux/vmlinux              （suite 节点腿 --reuse-kernel 的内核）
#   .dadao/tests/linux-suite/image/            （Linux 套件引导镜像；049 落点，m20-infra-057）
#   chipyard 运行库（ISS-m20-140）：libriscv.so / libdramsim.so / libatomic.so.1*
#     主控机在 .work/conda/chipyard/{riscv-tools/lib,lib}；节点可能在树内
# .conda-env/…⇒ 逐节点探测后落到该节点实际用的那个根。
#   .dadao/cross-toolchain/{bin,lib,share/dadao}（默认同步；TOOLCHAIN=0 可跳过；
#     share/dadao/cfx-aliases.txt 是汇编器运行期别名表，缺它节点会拒绝 cfx_blk 等新别名）
#   .dadao/dadao-linux-musl/                    （musl target sysroot，恒同步）
#   .dadao/dadao-unknown-elf/                   （picolibc target sysroot，恒同步）
#
# 用法:
#   tools/infra/sync_node_artifacts.sh                       # 用 $DADAO_NODES
#   tools/infra/sync_node_artifacts.sh ics150,ics160,...
#   REPO=/home/ubuntu/DADAO-v5 TOOLCHAIN=0 tools/infra/sync_node_artifacts.sh ...
#   DRY_RUN=1 ...                                            # 只打印计划
#
# 退出码: 0 = 全部节点逐件 md5 与主控机相同；非零 = 任一失败。
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT"

HOSTS="${1:-${DADAO_NODES:-}}"
REMOTE_REPO="${REPO:-/home/ubuntu/DADAO-v5}"  # 绝对路径：远端 md5sum/mkdir 不走 shell 的 ~ 展开
DRY="${DRY_RUN:-0}"
TOOLCHAIN="${TOOLCHAIN:-1}"

if [ -z "$HOSTS" ]; then
    echo "sync_node_artifacts: ERROR: 没有节点清单；传参数或用 DADAO_NODES" >&2
    exit 2
fi

CY=".work/source/chipyard"
# 同路径文件（主控机与节点用同一相对路径）
FILES=(
  "$CY/sims/verilator/simulator-chipyard.harness-WumingTinyConfig"
  "$CY/sims/verilator/simulator-chipyard.harness-WumingVastConfig"
  "$CY/sims/verilator/generated-src/chipyard.harness.TestHarness.WumingTinyConfig/gen-collateral/TLROM.sv"
  "$CY/sims/verilator/generated-src/chipyard.harness.TestHarness.WumingVastConfig/gen-collateral/SparseTLROM.sv"
  ".dadao/tests/bootrom/tiny/bootrom_tiny.bin"
  ".dadao/tests/bootrom/tiny/bootrom_tiny.layout.json"
  ".dadao/tests/bootrom/step5/bootrom_vast.bin"
  ".dadao/tests/bootrom/step5/bootrom_step5.bin"
  ".dadao/tests/bootrom/step5/bootrom_step5_inst.bin"
  ".dadao/tests/bootrom/step5/power.bin"
  ".dadao/tests/bootrom/step5/bootrom_step5.layout.json"
  ".dadao/tests/bootrom/step5/bootrom_step5_inst.layout.json"
  ".dadao/tests/bootrom/step5/bootrom_vast.layout.json"
  ".dadao/tests/bootrom/step5/bootrom_vast_fpga.layout.json"
  ".work/build/qemu/qemu-system-dadao"
  ".work/source/gem5/build/DADAO/gem5.opt"
  # BootROM 是**生成物**且 `.dadao/` 被 gitignore：仓库同步带不过去，
  # 不同步就会让节点用旧几何固件（ISS-m20-181）。
  ".dadao/tests/bootrom/tiny/bootrom_tiny.bin"
  ".dadao/tests/bootrom/step5/bootrom_step5.bin"
  ".dadao/tests/bootrom/step5/bootrom_step5_inst.bin"
  ".dadao/tests/bootrom/step5/bootrom_vast.bin"
  ".dadao/tests/bootrom/step5/power.bin"
  # 两套 target sysroot 的关键库（md5 逐件校验；整目录由 DIRS 再同步一次）
  ".dadao/dadao-linux-musl/lib/libc.a"
  ".dadao/dadao-linux-musl/lib/libc.so"
  ".dadao/dadao-linux-musl/lib/libc_pic.a"
  ".dadao/dadao-unknown-elf/lib/libc.a"
  ".dadao/dadao-unknown-elf/lib/libsemihost.a"
  # 私有五件套产物（longrace 自建）；缺项跳过，由 preflight 显式报缺。
  ".longrace/build/qemu/qemu-system-dadao"
  ".longrace/source/gem5/build/DADAO/gem5.opt"
  ".longrace/build/linux/vmlinux"
  # Linux suite boot image: the 049 delivery landing (`.dadao/tests/linux-suite`),
  # not the retired `.longrace/build/linux-suite` copy.  `run_suite.py` boots
  # this archive (`suite_paths.boot_image()`); md5 is verified like every FILES
  # entry (m20-infra-057).
  ".dadao/tests/linux-suite/image/initramfs.cpio"
  ".dadao/tests/linux-suite/image/manifest.json"
  ".longrace/build/busybox/busybox"
)
# chipyard 运行库（相对 env 根）：节点 env 根逐节点探测
LIBS=(
  "riscv-tools/lib/libriscv.so"
  "riscv-tools/lib/libdramsim.so"
  "lib/libatomic.so.1.2.0"   # 目标文件先于符号链接（md5sum 跟随链接）
  "lib/libatomic.so.1"
)
# 主控机的 env 根（2026-11-28 起迁到 .work/conda/<env>；旧布局兜底）
LOCAL_ENV=".work/conda/chipyard"
[ -d "$LOCAL_ENV/riscv-tools/lib" ] || LOCAL_ENV="$CY/.conda-env"
DIRS=(
  ".dadao/dadao-linux-musl"
  ".dadao/dadao-unknown-elf"
  ".dadao/host-tools"
  # user 驱动链接/编译所需 musl 生成头（public 头 + obj 生成头）。
  ".work/source/musl/lib"
  ".work/source/musl/obj"
  ".work/source/gem5/configs"
  ".dadao/tests/linux-suite/image"
)
[ "$TOOLCHAIN" = "1" ] && DIRS+=(".dadao/cross-toolchain/bin" ".dadao/cross-toolchain/lib" ".dadao/cross-toolchain/share/dadao")
# `.longrace` 私有树**默认同步**（用户 2026-12-06 硬裁定）；LONGRACE_PRIVATE=0 关闭。
# 共享软链（musl/llvm/picolibc）不外传：节点上的绝对目标是主控机路径，传过去会断链。
RSYNC_EXCLUDES=(--exclude='*.tmp.*')
if [ "${LONGRACE_PRIVATE:-1}" = "1" ]; then
  DIRS+=(".longrace/source" ".longrace/build")
  # 每个 DIRS 以 `$d/` 为 rsync 传输根，排除式必须锚到该根（不是仓库相对
  # 的 `source/musl`，那永远匹配不到）。`/musl` 只匹配根下的 musl。
  RSYNC_EXCLUDES+=(
    --exclude='/musl' --exclude='/llvm' --exclude='/picolibc'
  )
fi

# 组装 "src|dst"（dst = 节点相对路径）；env_rel 由逐节点探测给出
entries_for() {  # $1 = 节点 env 根
    local env_rel="$1" f
    for f in "${FILES[@]}"; do printf '%s|%s\n' "$f" "$f"; done
    for f in "${LIBS[@]}"; do
        printf '%s|%s\n' "$LOCAL_ENV/$f" "$env_rel/$f"
    done
}

md5_local() { md5sum "$1" 2>/dev/null | cut -d' ' -f1 || true; }

fail=0
IFS=',' read -ra ARR <<< "$HOSTS"
LOG_DIR=$(mktemp -d "${TMPDIR:-/tmp}/sync-node-XXXXXX")
sync_one() {
    local host="$1"
    echo "---- $host"
    if ! ssh -o BatchMode=yes -o ConnectTimeout=10 "$host" true 2>/dev/null; then
        echo "  ssh FAIL"; return
    fi
    # 节点 chipyard env 根：优先 .work/conda/chipyard，否则树内 .conda-env
    env_rel=$(ssh -o BatchMode=yes "$host" \
        "if [ -d '$REMOTE_REPO/.work/conda/chipyard/riscv-tools/lib' ]; then echo .work/conda/chipyard; else echo $CY/.conda-env; fi" </dev/null) || env_rel=""
    if [ -z "$env_rel" ]; then echo "  env probe FAIL"; return; fi
    echo "  chipyard env: $env_rel"
    mapfile -t ENTRIES < <(entries_for "$env_rel")
    # 只建真正要写的目录（逐件 rsync 不会自建父目录）
    dirs=()
    for e in "${ENTRIES[@]}"; do
        d="${e#*|}"; d="${d%/*}"
        case " ${dirs[*]-} " in *" $d "*) ;; *) dirs+=("$d");; esac
    done
    ssh -o BatchMode=yes "$host" "mkdir -p $(printf "'$REMOTE_REPO/%s' " "${dirs[@]}")" </dev/null
    for e in "${ENTRIES[@]}"; do
        f="${e%%|*}"; dst="${e#*|}"
        src_md5=$(md5_local "$f")
        if [ -z "$src_md5" ]; then echo "  skip (missing): $f"; continue; fi
        dst_md5=$(ssh -o BatchMode=yes "$host" "md5sum '$REMOTE_REPO/$dst' 2>/dev/null | cut -d' ' -f1" || true)
        if [ "$src_md5" = "$dst_md5" ]; then
            echo "  same: $dst"
            continue
        fi
        if [ "$DRY" = "1" ]; then echo "  [dry-run] rsync $f -> $host:$REMOTE_REPO/${dst%/*}/"; continue; fi
        if rsync -a --checksum "$f" "$host:$REMOTE_REPO/${dst%/*}/" >/dev/null 2>&1; then
            after=$(ssh -o BatchMode=yes "$host" "md5sum '$REMOTE_REPO/$dst' | cut -d' ' -f1")
            if [ "$after" = "$src_md5" ]; then echo "  synced+md5 OK: $dst"; else echo "  md5 MISMATCH: $dst"; fail=1; fi
        else
            echo "  rsync FAIL: $f"; fail=1
        fi
    done
    for d in "${DIRS[@]}"; do
        [ -d "$d" ] || { echo "  skip (missing dir): $d"; continue; }
        if [ "$DRY" = "1" ]; then echo "  [dry-run] rsync $d/ -> $host:$REMOTE_REPO/$d/"; continue; fi
        # 排除 atomic-install 的中断残留（`clang.tmp.<pid>` 之类，见过 2.4 GB）：
        # 它们不是产物，同步过去只会拖慢节点（ISS-m20-180）。
        if rsync -a --checksum --delete "${RSYNC_EXCLUDES[@]}" "$d/" "$host:$REMOTE_REPO/$d/" >/dev/null 2>&1; then
            echo "  synced dir: $d"
        else
            echo "  rsync FAIL (dir): $d"; fail=1
        fi
    done
    # 逐件最终校验
    if [ "$DRY" != "1" ]; then
        ok=1
        for e in "${ENTRIES[@]}"; do
            f="${e%%|*}"; dst="${e#*|}"
            a=$(md5_local "$f"); b=$(ssh -o BatchMode=yes "$host" "md5sum '$REMOTE_REPO/$dst' 2>/dev/null | cut -d' ' -f1" || true)
            [ -n "$a" ] && [ "$a" != "$b" ] && { echo "  verify FAIL: $dst"; ok=0; }
        done
        [ "$ok" = "1" ] && echo "  verify: OK" || fail=1
        # 运行时库判据（m20-infra-020）：仿真器内嵌的是**构建机**的绝对 RPATH，
        # 节点上必须用本机 env 目录的 LD_LIBRARY_PATH 才能解析。ldd 仍报
        # `not found` ⇒ chipyard 在 guest 跑起来前就以 rc=127 退出，arch 驱动读
        # 到空签名流（`stream truncated: got 0 slots`）。md5 相同不等于能跑。
        for sim in "$CY/sims/verilator/simulator-chipyard.harness-WumingTinyConfig" \
                   "$CY/sims/verilator/simulator-chipyard.harness-WumingVastConfig"; do
            miss=$(ssh -o BatchMode=yes "$host" \
                "LD_LIBRARY_PATH='$REMOTE_REPO/$env_rel/riscv-tools/lib:$REMOTE_REPO/$env_rel/lib' ldd '$REMOTE_REPO/$sim' 2>&1 | grep -E 'not found|No such file'" || true)
            if [ -n "$miss" ]; then
                echo "  runtime libs FAIL: $(basename "$sim"): $miss"; fail=1
            else
                echo "  runtime libs OK: $(basename "$sim")"
            fi
        done
    fi
}

pids=()
for host in "${ARR[@]}"; do
    sync_one "$host" > "$LOG_DIR/$host.log" 2>&1 &
    pids+=($!)
done
wait "${pids[@]}"
for host in "${ARR[@]}"; do
    cat "$LOG_DIR/$host.log"
    grep -q "FAIL" "$LOG_DIR/$host.log" && fail=1
done
rm -rf "$LOG_DIR"

[ "$fail" = "0" ] && echo "sync_node_artifacts: PASS" || echo "sync_node_artifacts: FAIL"
exit "$fail"

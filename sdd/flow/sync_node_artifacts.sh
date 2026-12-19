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
#   .dadao/tests/linux-suite/image/ （Linux 套件引导镜像；049 落点）
# chipyard 运行库：libriscv.so / libdramsim.so / libatomic.so.1*
#     主控机在 .work/conda/chipyard/{riscv-tools/lib,lib}；节点可能在树内
# .conda-env/…⇒ 逐节点探测后落到该节点实际用的那个根。
#   .dadao/cross-toolchain/{bin,lib,share/dadao}（默认同步；TOOLCHAIN=0 可跳过；
#     share/dadao/cfx-aliases.txt 是汇编器运行期别名表，缺它节点会拒绝 cfx_blk 等新别名）
#   .dadao/dadao-linux-musl/                    （musl target sysroot，恒同步）
#   .dadao/dadao-unknown-elf/                   （picolibc target sysroot，恒同步）
#
# 用法:
#   sdd/flow/sync_node_artifacts.sh                       # 用 $DADAO_NODES
#   sdd/flow/sync_node_artifacts.sh ics150,ics160,...
#   REPO=/home/ubuntu/DADAO-v5 TOOLCHAIN=0 sdd/flow/sync_node_artifacts.sh ...
#   DRY_RUN=1 ...                                            # 只打印计划
#   sdd/flow/sync_node_artifacts.sh --self-test              # 隔离 stub 自检，不连节点
#
# 退出码: 0 = 全部节点逐件 md5 与主控机相同；非零 = 任一失败。
set -euo pipefail

# 每个节点后台 job 必须同时满足：退出码 0、日志非空、完成标记存在；
# 完成标记只在整节点同步/校验/运行库检查全部通过后写入。
self_test() {
    local self_script base stub
    self_script="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/$(basename "${BASH_SOURCE[0]}")"
    base=$(mktemp -d "${TMPDIR:-/tmp}/sync-node-selftest-XXXXXX")
    trap 'rm -rf "$base"' RETURN
    stub="$base/stub"
    mkdir -p "$stub" "$base/tmp"

    cat > "$stub/ssh" <<'STUB'
#!/usr/bin/env bash
set -u
while [ "$#" -gt 0 ]; do
    case "$1" in
        -o) shift 2 ;;
        -*) shift ;;
        *) break ;;
    esac
done
host="$1"; shift
cmd="$*"
if [ -n "${STUB_ABORT_HOST:-}" ] && [ "$host" = "$STUB_ABORT_HOST" ] && \
   [ -n "${STUB_ABORT_PATTERN:-}" ] && [[ "$cmd" == *"$STUB_ABORT_PATTERN"* ]]; then
    exit 255
fi
if [ -n "${STUB_KILL_HOST:-}" ] && [ "$host" = "$STUB_KILL_HOST" ] && \
   [ -n "${STUB_KILL_PATTERN:-}" ] && [[ "$cmd" == *"$STUB_KILL_PATTERN"* ]]; then
    kill -9 "$PPID"
    exit 137
fi
cmd="${cmd//"$STUB_FAKE_REMOTE"/"$STUB_STATE/remote/$host"}"
bash -c "$cmd"
STUB
    cat > "$stub/rsync" <<'STUB'
#!/usr/bin/env bash
set -u
echo "$*" >> "$STUB_STATE/rsync.calls"
args=("$@")
src=""; dst=""
for ((i = 0; i < ${#args[@]}; i++)); do
    a="${args[$i]}"
    case "$a" in
        --exclude) i=$((i + 1)) ;;
        --exclude=*|-a|--checksum|--delete) ;;
        -*) ;;
        *) if [ -z "$src" ]; then src="$a"; else dst="$a"; fi ;;
    esac
done
host="${dst%%:*}"
rpath="${dst#*:}"
if [ -n "${STUB_RSYNC_FAIL_HOST:-}" ] && [ "$host" = "$STUB_RSYNC_FAIL_HOST" ]; then
    exit 1
fi
target="${rpath/#"$STUB_FAKE_REMOTE"/"$STUB_STATE/remote/$host"}"
if [ -d "$src" ]; then
    mkdir -p "$target"
    cp -a "$src"/. "$target"/
else
    mkdir -p "$target"
    cp -a "$src" "$target"/
fi
STUB
    cat > "$stub/ldd" <<'STUB'
#!/usr/bin/env bash
set -u
if [ "$#" -lt 1 ]; then
    echo "ldd: missing file operand" >&2
    exit 1
fi
if [ ! -e "$1" ]; then
    echo "ldd: $1: No such file or directory" >&2
    exit 1
fi
if [ -n "${STUB_LDD_MISSING:-}" ]; then
    echo "	libriscv.so => not found"
fi
if [ -n "${STUB_LDD_FAIL_RC:-}" ]; then
    exit "$STUB_LDD_FAIL_RC"
fi
echo "	libc.so.6 => /lib/x86_64-linux-gnu/libc.so.6 (0x00007f0000000000)"
exit 0
STUB
    chmod +x "$stub/ssh" "$stub/rsync" "$stub/ldd"

    ST_FAIL=0
    st_check() {
        if [ "$2" = "$3" ]; then
            echo "self-test: OK $1"
        else
            echo "self-test: FAIL $1 (expected=$2 actual=$3)" >&2
            ST_FAIL=1
        fi
    }
    st_fixture() {
        local name="$1" hosts="$2" h
        local root="$base/$name"
        mkdir -p "$root/repo/sdd/flow" "$root/state/remote"
        cp "$self_script" "$root/repo/sdd/flow/sync_node_artifacts.sh"
        chmod +x "$root/repo/sdd/flow/sync_node_artifacts.sh"
        mkdir -p "$root/repo/.work/source/chipyard/sims/verilator"
        printf 'tiny\n' > "$root/repo/.work/source/chipyard/sims/verilator/simulator-chipyard.harness-WumingTinyConfig"
        printf 'vast\n' > "$root/repo/.work/source/chipyard/sims/verilator/simulator-chipyard.harness-WumingVastConfig"
        mkdir -p "$root/repo/.dadao/tests/bootrom/tiny"
        printf 'bootrom\n' > "$root/repo/.dadao/tests/bootrom/tiny/bootrom_tiny.bin"
        mkdir -p "$root/repo/.dadao/host-tools" "$root/repo/.longrace/build" \
            "$root/repo/.dadao/cross-toolchain/bin"
        printf 'ht\n' > "$root/repo/.dadao/host-tools/keep.txt"
        printf 'lr\n' > "$root/repo/.longrace/build/keep.txt"
        printf 'tc\n' > "$root/repo/.dadao/cross-toolchain/bin/keep.txt"
        IFS=',' read -ra st_hosts <<< "$hosts"
        for h in "${st_hosts[@]}"; do
            mkdir -p "$root/state/remote/$h/.work/conda/chipyard/riscv-tools/lib"
        done
        printf '%s\n' "$root"
    }
    st_run() {
        local label="$1" root="$2" hosts="$3"; shift 3
        local out="$base/$label.out"
        ST_RC=0
        env REPO=/fake-remote-node \
            STUB_FAKE_REMOTE=/fake-remote-node \
            STUB_STATE="$root/state" \
            PATH="$stub:$PATH" \
            TMPDIR="$base/tmp" \
            "$@" \
            bash "$root/repo/sdd/flow/sync_node_artifacts.sh" "$hosts" \
            > "$out" 2>&1 || ST_RC=$?
        ST_OUT="$out"
    }
    st_count() { grep -c "$1" "$ST_OUT" 2>/dev/null || true; }

    local root loc_md5 rem_md5
    root=$(st_fixture ok good1,good2)
    st_run ok "$root" good1,good2
    st_check "success:rc" 0 "$ST_RC"
    st_check "success:PASS" 1 "$(st_count '^sync_node_artifacts: PASS$')"
    loc_md5=$(md5sum "$root/repo/.dadao/tests/bootrom/tiny/bootrom_tiny.bin" | cut -d' ' -f1)
    rem_md5=$(md5sum "$root/state/remote/good1/.dadao/tests/bootrom/tiny/bootrom_tiny.bin" 2>/dev/null | cut -d' ' -f1 || true)
    st_check "success:remote-md5" "$loc_md5" "$rem_md5"
    st_check "success:default-dirs" yes "$([ -f "$root/state/remote/good2/.longrace/build/keep.txt" ] && [ -f "$root/state/remote/good2/.dadao/cross-toolchain/bin/keep.txt" ] && echo yes || echo no)"
    st_check "success:runtime-libs-ok" 4 "$(st_count '  runtime libs OK:')"

    root=$(st_fixture lddsshfail lddbad)
    st_run lddsshfail "$root" lddbad STUB_ABORT_HOST=lddbad STUB_ABORT_PATTERN=' ldd '
    st_check "ldd-ssh-fail:rc-nonzero" nonzero "$([ "$ST_RC" -ne 0 ] && echo nonzero || echo zero)"
    st_check "ldd-ssh-fail:no-PASS" 0 "$(st_count '^sync_node_artifacts: PASS$')"
    st_check "ldd-ssh-fail:FAIL" 1 "$(st_count '^sync_node_artifacts: FAIL$')"
    st_check "ldd-ssh-fail:reported" 1 "$(st_count 'runtime libs FAIL: simulator-chipyard.harness-WumingTinyConfig')"
    st_check "ldd-ssh-fail:no-OK" 0 "$(st_count '  runtime libs OK:')"

    root=$(st_fixture lddmissing lddmiss)
    st_run lddmissing "$root" lddmiss STUB_LDD_MISSING=1
    st_check "ldd-missing:rc-nonzero" nonzero "$([ "$ST_RC" -ne 0 ] && echo nonzero || echo zero)"
    st_check "ldd-missing:FAIL" 1 "$(st_count '^sync_node_artifacts: FAIL$')"
    st_check "ldd-missing:reported" 2 "$(st_count 'runtime libs FAIL:.*libriscv.so => not found')"

    root=$(st_fixture lddcmdrc lddrc)
    st_run lddcmdrc "$root" lddrc STUB_LDD_FAIL_RC=2
    st_check "ldd-cmd-fail:rc-nonzero" nonzero "$([ "$ST_RC" -ne 0 ] && echo nonzero || echo zero)"
    st_check "ldd-cmd-fail:FAIL" 1 "$(st_count '^sync_node_artifacts: FAIL$')"
    st_check "ldd-cmd-fail:reported" 2 "$(st_count 'runtime libs FAIL:.*ldd_rc=2')"

    root=$(st_fixture sshfail bad,good)
    st_run sshfail "$root" bad,good STUB_ABORT_HOST=bad STUB_ABORT_PATTERN='mkdir -p'
    st_check "ssh-mid-fail:rc-nonzero" nonzero "$([ "$ST_RC" -ne 0 ] && echo nonzero || echo zero)"
    st_check "ssh-mid-fail:no-PASS" 0 "$(st_count '^sync_node_artifacts: PASS$')"
    st_check "ssh-mid-fail:FAIL" 1 "$(st_count '^sync_node_artifacts: FAIL$')"
    st_check "ssh-mid-fail:marker-missing" 1 "$(st_count 'completion marker missing: bad')"

    root=$(st_fixture rsyncfail bad,good)
    st_run rsyncfail "$root" bad,good STUB_RSYNC_FAIL_HOST=bad
    st_check "rsync-fail:rc-nonzero" nonzero "$([ "$ST_RC" -ne 0 ] && echo nonzero || echo zero)"
    st_check "rsync-fail:no-PASS" 0 "$(st_count '^sync_node_artifacts: PASS$')"
    st_check "rsync-fail:FAIL" 1 "$(st_count '^sync_node_artifacts: FAIL$')"

    root=$(st_fixture killed killed,good)
    st_run killed "$root" killed,good STUB_KILL_HOST=killed STUB_KILL_PATTERN='mkdir -p'
    st_check "killed:rc-nonzero" nonzero "$([ "$ST_RC" -ne 0 ] && echo nonzero || echo zero)"
    st_check "killed:no-PASS" 0 "$(st_count '^sync_node_artifacts: PASS$')"
    st_check "killed:FAIL" 1 "$(st_count '^sync_node_artifacts: FAIL$')"
    st_check "killed:marker-missing" 1 "$(st_count 'completion marker missing: killed')"
    st_check "killed:nonzero-exit" 1 "$(st_count 'node job exit: killed rc=137')"

    root=$(st_fixture dryrun good1)
    st_run dryrun "$root" good1 DRY_RUN=1
    st_check "dryrun:rc" 0 "$ST_RC"
    st_check "dryrun:PASS" 1 "$(st_count '^sync_node_artifacts: PASS$')"
    st_check "dryrun:no-rsync" 0 "$(if [ -f "$root/state/rsync.calls" ]; then wc -l < "$root/state/rsync.calls"; else echo 0; fi)"

    root=$(st_fixture switches good1)
    st_run switches "$root" good1 TOOLCHAIN=0 LONGRACE_PRIVATE=0
    st_check "switches:rc" 0 "$ST_RC"
    st_check "switches:PASS" 1 "$(st_count '^sync_node_artifacts: PASS$')"
    st_check "switches:no-longrace" no "$([ -e "$root/state/remote/good1/.longrace/build/keep.txt" ] && echo yes || echo no)"
    st_check "switches:no-toolchain" no "$([ -e "$root/state/remote/good1/.dadao/cross-toolchain" ] && echo yes || echo no)"

    if [ "$ST_FAIL" = "0" ]; then
        echo "sync_node_artifacts --self-test: PASS"
        return 0
    fi
    echo "sync_node_artifacts --self-test: FAIL" >&2
    return 1
}

if [ "${1:-}" = "--self-test" ]; then
    self_test
    exit $?
fi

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
  # 不同步就会让节点用旧几何固件。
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
  # entry.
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
    local node_fail=0
    echo "---- $host"
    if ! ssh -o BatchMode=yes -o ConnectTimeout=10 "$host" true 2>/dev/null; then
        echo "  ssh FAIL"; return 1
    fi
    # 节点 chipyard env 根：优先 .work/conda/chipyard，否则树内 .conda-env
    env_rel=$(ssh -o BatchMode=yes "$host" \
        "if [ -d '$REMOTE_REPO/.work/conda/chipyard/riscv-tools/lib' ]; then echo .work/conda/chipyard; else echo $CY/.conda-env; fi" </dev/null) || env_rel=""
    if [ -z "$env_rel" ]; then echo "  env probe FAIL"; return 1; fi
    echo "  chipyard env: $env_rel"
    mapfile -t ENTRIES < <(entries_for "$env_rel")
    # 只建真正要写的目录（逐件 rsync 不会自建父目录）
    dirs=()
    for e in "${ENTRIES[@]}"; do
        d="${e#*|}"; d="${d%/*}"
        case " ${dirs[*]-} " in *" $d "*) ;; *) dirs+=("$d");; esac
    done
    if ! ssh -o BatchMode=yes "$host" "mkdir -p $(printf "'$REMOTE_REPO/%s' " "${dirs[@]}")" </dev/null; then
        echo "  mkdir FAIL"; return 1
    fi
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
            if [ "$after" = "$src_md5" ]; then echo "  synced+md5 OK: $dst"; else echo "  md5 MISMATCH: $dst"; node_fail=1; fi
        else
            echo "  rsync FAIL: $f"; node_fail=1
        fi
    done
    for d in "${DIRS[@]}"; do
        [ -d "$d" ] || { echo "  skip (missing dir): $d"; continue; }
        if [ "$DRY" = "1" ]; then echo "  [dry-run] rsync $d/ -> $host:$REMOTE_REPO/$d/"; continue; fi
        # 排除 atomic-install 的中断残留（`clang.tmp.<pid>` 之类，见过 2.4 GB）：
        # 它们不是产物，同步过去只会拖慢节点。
        if rsync -a --checksum --delete "${RSYNC_EXCLUDES[@]}" "$d/" "$host:$REMOTE_REPO/$d/" >/dev/null 2>&1; then
            echo "  synced dir: $d"
        else
            echo "  rsync FAIL (dir): $d"; node_fail=1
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
        [ "$ok" = "1" ] && echo "  verify: OK" || node_fail=1
        # 运行时库判据：仿真器内嵌的是**构建机**的绝对 RPATH，
        # 节点上必须用本机 env 目录的 LD_LIBRARY_PATH 才能解析。ldd 仍报
        # `not found` ⇒ chipyard 在 guest 跑起来前就以 rc=127 退出，arch 驱动读
        # 到空签名流（`stream truncated: got 0 slots`）。md5 相同不等于能跑。
        # 探针须区分「ssh/命令失败」与「无缺库」：ssh 断线时无输出不能被当成 OK。
        # 结束标记与 ldd 退出码一起回传，任一缺失/非零/命中 not found 均判 FAIL。
        for sim in "$CY/sims/verilator/simulator-chipyard.harness-WumingTinyConfig" \
                   "$CY/sims/verilator/simulator-chipyard.harness-WumingVastConfig"; do
            probe_rc=0
            probe=$(ssh -o BatchMode=yes -o ConnectTimeout=10 "$host" \
                "LD_LIBRARY_PATH='$REMOTE_REPO/$env_rel/riscv-tools/lib:$REMOTE_REPO/$env_rel/lib' ldd '$REMOTE_REPO/$sim' 2>&1; printf '\n__LDD_RC=%s\n' \$?" 2>&1) || probe_rc=$?
            miss=$(printf '%s\n' "$probe" | grep -E 'not found|No such file' || true)
            ldd_rc=$(printf '%s\n' "$probe" | sed -n 's/^__LDD_RC=\([0-9][0-9]*\)$/\1/p' | tail -n 1)
            if [ "$probe_rc" != "0" ] || [ -z "$ldd_rc" ] || [ "$ldd_rc" != "0" ] || [ -n "$miss" ]; then
                detail="${miss:-$(printf '%s\n' "$probe" | head -n 1)}"
                echo "  runtime libs FAIL: $(basename "$sim"): ssh_rc=$probe_rc ldd_rc=${ldd_rc:-missing} $detail"; node_fail=1
            else
                echo "  runtime libs OK: $(basename "$sim")"
            fi
        done
    fi
    [ "$node_fail" = "0" ] || return 1
    : > "$LOG_DIR/$host.done"
}

pids=()
for host in "${ARR[@]}"; do
    sync_one "$host" > "$LOG_DIR/$host.log" 2>&1 &
    pids+=($!)
done
for i in "${!ARR[@]}"; do
    host="${ARR[$i]}"
    pid="${pids[$i]}"
    log="$LOG_DIR/$host.log"
    rc=0
    wait "$pid" || rc=$?
    if [ -f "$log" ]; then cat "$log"; fi
    if [ ! -s "$log" ]; then
        echo "  log missing/empty: $host"
        fail=1
    fi
    if [ "$rc" != "0" ]; then
        echo "  node job exit: $host rc=$rc"
        fail=1
    fi
    if [ ! -f "$LOG_DIR/$host.done" ]; then
        echo "  completion marker missing: $host"
        fail=1
    fi
    if [ -f "$log" ] && grep -q "FAIL" "$log"; then
        fail=1
    fi
done
rm -rf "$LOG_DIR"

[ "$fail" = "0" ] && echo "sync_node_artifacts: PASS" || echo "sync_node_artifacts: FAIL"
exit "$fail"

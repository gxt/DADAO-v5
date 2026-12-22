# DADAO-v5 top-level orchestration.
#
# Make is the stable user interface (ADR-0002: .tao/adr/adr-0002-build-orchestration.md); the actual manifest/fetch/patch
# logic is delegated to Python standard-library scripts under sdd/flow/. All
# disposable data lives under .work/ (gitignored); persistent upstream mirrors
# live under .cache/ and are never touched by clean-work.

PYTHON ?= python3

# Install/product directory paths — single source of truth from
# userland/.manifests.toml [install_dirs] via sdd/flow/paths.py.
# These are absolute, realpath-resolved paths.  To change them, edit the
# manifest; do NOT hardcode paths here.
REPO_ROOT          := $(shell $(PYTHON) sdd/flow/paths.py repo_root)
SDK_DIR            := $(shell $(PYTHON) sdd/flow/paths.py sdk_dir)
HOST_TOOLCHAIN_DIR := $(shell $(PYTHON) sdd/flow/paths.py host_toolchain_dir)
HOST_TOOLCHAIN_BIN := $(shell $(PYTHON) sdd/flow/paths.py host_toolchain_bin)
HOST_TOOLS_BIN     := $(shell $(PYTHON) sdd/flow/paths.py host_tools_bin)
TARGET_SYSROOT_DIR := $(shell $(PYTHON) sdd/flow/paths.py target_sysroot_dir)
PICOLIBC_SYSROOT_DIR := $(shell $(PYTHON) sdd/flow/paths.py picolibc_sysroot_dir)
TEST_ARTIFACTS_DIR := $(shell $(PYTHON) sdd/flow/paths.py test_artifacts_dir)

# Non-empty guard: abort if any path variable is empty (manifest missing/corrupt).
_install_dir_vars = REPO_ROOT SDK_DIR HOST_TOOLCHAIN_DIR HOST_TOOLCHAIN_BIN HOST_TOOLS_BIN TARGET_SYSROOT_DIR PICOLIBC_SYSROOT_DIR TEST_ARTIFACTS_DIR
$(foreach v,$(_install_dir_vars),$(if $($v),,$(error $v is empty — check userland/.manifests.toml [install_dirs] and sdd/flow/paths.py)))

# Component source/build trees (all under the disposable .work/ root). The
# llvm source is the monorepo checkout with its `llvm/` project subdirectory.
#
# DADAO_SOURCE_ROOT is the shared component checkout root and has a single
# write owner: the merge action (main session, AGENTS.md §3).  Every component
# source path below derives from it; a task points it at its private tree
# (`sdd/flow/private_source.sh <c> <task-id>` prints the export line) rather
# than writing the shared one.  The default value is unchanged.
DADAO_SOURCE_ROOT ?= .work/source
# Python tools read the same override; pass it only when it differs from the
# default so the default command lines (and their output) stay byte-identical.
SOURCE_ROOT_ENV = $(if $(filter .work/source,$(DADAO_SOURCE_ROOT)),,DADAO_SOURCE_ROOT=$(DADAO_SOURCE_ROOT) )
# Components whose build scripts still hardcode the shared component path
# (the fix is a follow-up task): a private-root
# override must fail loudly instead of silently building the shared tree.
guard_private_source_root = $(if $(filter-out .work/source,$(DADAO_SOURCE_ROOT)),$(error $1: DADAO_SOURCE_ROOT=$(DADAO_SOURCE_ROOT) is not supported by this target yet — its script reads the shared component path; build from a private worktree ))
QEMU_SRC   ?= $(DADAO_SOURCE_ROOT)/qemu
QEMU_BUILD ?= .work/build/qemu
LLVM_SRC   ?= $(DADAO_SOURCE_ROOT)/llvm-project/llvm
LLVM_BUILD ?= .work/build/llvm
# Config stamps must name the real tree, not its path spelling: a task
# worktree's `.work` is a symlink to the main tree, so `abspath` differs
# between checkouts sharing one build tree and would reconfigure on every
# path switch.  `realpath -m` resolves symlinks and accepts a leaf that does
# not exist yet; the fallback keeps a value when realpath is unavailable.
canonical_path = $(shell realpath -m -- '$(1)' 2>/dev/null || printf '%s\n' '$(abspath $(1))')
# cfx alias runtime table : *data*, not code.  llvm-mc/llvm-objdump
# (and clang's inline assembler) read <exe-dir>/../share/dadao/cfx-aliases.txt,
# so aliases are names/numbers resolved at run time -- renaming a cfx or
# renumbering its registers needs only a copy, never an LLVM rebuild.
# Source of truth: sdd/data/cfx-aliases.txt (generated from spec; drift gate
# `check-cfx-alias-table`).
CFX_ALIAS_TABLE_SRC     ?= sdd/data/cfx-aliases.txt
CFX_ALIAS_TABLE_BUILD   ?= $(LLVM_BUILD)/share/dadao/cfx-aliases.txt
CFX_ALIAS_TABLE_INSTALL ?= $(HOST_TOOLCHAIN_DIR)/share/dadao/cfx-aliases.txt
GEM5_SRC   ?= $(DADAO_SOURCE_ROOT)/gem5
GEM5_BUILD ?= .work/build/gem5
# gem5 builds with SCons; no SCons is vendored in the repo.  Point this at a
# venv/install if `scons` is not on PATH (build-gem5 then reports BLOCKED, not
# a fake PASS).
GEM5_SCONS ?= scons

# ccache : wired into the LLVM configure (CMake compiler launcher)
# and the QEMU configure (CC/CXX prefix) below.  Enabled only when ccache is on
# PATH; `make ... CCACHE=` forces it off, and an empty value also falls back to
# a plain build.  ccache's own configuration (CCACHE_DIR / max_size /
# sloppiness) is deliberately left alone — no environment forcing, no PATH
# shims.
CCACHE ?= $(shell command -v ccache 2>/dev/null)

.DEFAULT_GOAL := help

.PHONY: help check-manifest doctor status fetch fetch-refs apply-series prepare sync-node-repo \
        clean-work clean-evidence build-mc build-mc-lite build-mc-reconfig build-lld \
        build-builtins build-qemu build-qemu-reconfig build-gem5 check-gem5-decode check-chipyard-decode check-tiny-hmon build-bootrom build-picolibc \
        build-musl build-musl-shared test-picolibc-smoke install-host install-cfx-aliases \
        install-host-private check-module check-module-gates check \
        linux-defconfig linux-vmlinux linux-initramfs linux-shell fpga-linux-shell \
        check-linux-toolchain check-linux-boot-contract check-config-pins check-config-stamps \
        check-linux-k0 check-linux-k1 \
        check-linux-k2 check-linux-k5 check-linux-k6 check-linux-k6-interactive check-linux-switch-last check-linux-ra0 check-linux-memras \
        check-userland \
        check-picolibc-tests check-picolibc-tests-full \
        check-modules check-full check-components check-knowledge-refs check-comment-refs check-task-number-refs check-milestone-residue \
        check-inst-asm check-qemu-regressions check-isa-fuzz inst-signature-data check-tests-index check-inst-headers check-inst-macro-scope check-arch check-arch-smoke \
        check-unit check-unit-full check-tset-libc-smoke check-tset-llvm-smoke check-tset-embench-smoke \
        check-tset-libc-full check-tset-llvm-full check-tset-embench-full \
        clean-tests test-repro longrace marathon night-run check-longrace-report check-night-report check-l3-report \
        check-vectors check-spec-refs check-spec-drift check-asm-list \
        check-legality-drift check-interface check-encoding check-opcodes-repro check-scope \
        check-rule-refs check-fp-contract check-instrinfo \
        check-dirs check-root-entries check-no-residue check-manifests-guard check-cfx-aliases check-asm-prose check-lit \
        check-idl-parse check-idl check-idl-full \
        check-cfx-alias-table check-cfx-alias-install check-cfx-vectors \
        check-lit-full \
        check-run-artifacts \
        check-gate-naming \
        check-test-reports \
        check-test-artifacts \
        check-temp-dirs \
        check-private-dirs \
        check-writer-guards \
        test-codegen test-elf test-m6 \
        check-patch-tree check-index-blobs check-source-state check-asm-list-drift size-report \
        check-musl-freshness check-builtins-freshness check-install-tools check-milestones-fresh \
        check-tasks check-archive check-spec-codeblocks check-legality-invariants \
        check-isa-coverage check-spec-numbering check-spec-changelog check-spec-archive \
        check-contracts-dir \
        check-spec-archive-verify check-milestone check-sync-nonmaskable \
        check-component-changelog check-chipyard-decode check-syscall-abi check-spec-purity check-spec-cite-targets \
        check-width-sizes check-code-range check-runner-reap check-semihosting-timebase check-contract-spec-facts

# ── 共享构建树/安装根写者护栏 (ISS-373) ────────────────────────────────────────
# 任务 worktree 把 `.work`/`.dadao` 软链到主工作树 ⇒ 一个会话重建 gem5.opt /
# qemu / 安装根时，另一个会话的**跑批读到半截或已被替换的二进制**（假红），反之
# 亦会**假绿**（通过的不能证明当前源码正确）。`gate.lock`（下一节）只串行化同一
# make 树内的门控目标，且对直接调用的跑批入口（reviewer 直接跑
# `python3 tdd/tools/...`）一无所知。
#
# 写者侧：`WRITER_TARGET_COMPONENTS`（**单一真源**：目标 → 组件）里的每个目标由
# `sdd/flow/writer_guard.py run` 包一层 —— 在**持锁开始写之后**落状态文件
# `$(WRITER_STATE_DIR)/<component>.json`（target/pid/host/start/duration/git_head），
# 结束（finally + SIGTERM/INT/HUP）删除。同一 make 树内的嵌套写者（记录持有者
# pid 是本进程祖先）直接放行、不重复登记、不覆盖外层记录。异常退出（SIGKILL /
# 重启）留下的记录由下次启动按「pid 不在 / pid 被复用 / 过期」机械判 stale 并清理。
# 读方侧：跑批/证据入口调 `writer_guard.start_guard/finish_guard` —— 启动时该组件
# 有活跃写者 ⇒ **默认拒绝**（rc=75），显式 `--allow-concurrent`
# （`DADAO_ALLOW_CONCURRENT=1`）才继续并把覆盖写进 `overrides.log`；启动/结束各记
# 一次所读二进制的 md5，**结束 ≠ 启动 ⇒ FAIL**。规范见 sdd/process/Process-07 §2.1。
WRITER_STATE_DIR_DEFAULT := $(SDK_DIR)/writers
WRITER_STATE_DIR    ?= $(WRITER_STATE_DIR_DEFAULT)
WRITER_DURATION     ?= 14400
WRITER_GUARD_TOOL    = $(PYTHON) sdd/flow/writer_guard.py
comma               := ,
# 目标 → 写者组件（`<target>:<component>[,<component>...]`）。组件集合 =
# sdd/flow/writer_guard.py 的 COMPONENTS；`install-host` 同时写安装根的 LLVM
# 工具与 QEMU 二进制 ⇒ 两个组件。`check-writer-guards` 机械断言「所有写共享树的
# 门控目标（build-*/install-*）都在本表里」「本表里的目标都在
# $(GATE_LOCKED_TARGETS) 里」「组件名都真实存在」。
WRITER_TARGET_COMPONENTS = install-host:llvm,qemu install-cfx-aliases:llvm \
                           build-mc:llvm build-mc-lite:llvm build-mc-reconfig:llvm \
                           build-lld:llvm build-builtins:llvm \
                           build-qemu:qemu build-qemu-reconfig:qemu build-gem5:gem5 \
                           build-bootrom:bootrom \
                           build-picolibc:sysroot build-musl:sysroot build-musl-shared:sysroot \
                           build-busybox:busybox \
                           linux-defconfig:linux linux-vmlinux:linux linux-initramfs:linux
# 读方（Python 脚本）用同一个状态目录：仅非默认目录才显式导出/传 `--state-dir`，
# 默认路径由 writer_guard.py 自解析（与 SDK 默认目录相同，不构成覆盖）。
WRITER_STATE_OVERRIDE = $(if $(filter-out $(abspath $(WRITER_STATE_DIR_DEFAULT)),$(abspath $(WRITER_STATE_DIR))),1)
ifneq ($(strip $(WRITER_STATE_OVERRIDE)),)
export DADAO_WRITER_STATE_DIR := $(WRITER_STATE_DIR)
endif

# ── 构建前磁盘预检 (ISS-464) ─────────────────────────────────────────────────
# 实测：共享构建树 + 运行期证据把盘写满，一次 qemu 增量构建就因
# ENOSPC 失败。`check-disk` 早已存在，但只在有人手动跑时生效。这里把它挂成**每个写
# 共享构建树的目标**的前置（集合从 `WRITER_TARGET_COMPONENTS` 机械派生，不另列清单，
# 新增 build-*/install-* 自动带上）；预检只报警不删文件（见 check_disk.py）。
# 证据目录的到期归档 = `make archive-evidence MILESTONE=M<nn>`（`--apply` 才移动）。
WRITER_TARGET_NAMES  = $(foreach e,$(WRITER_TARGET_COMPONENTS),$(firstword $(subst :, ,$(e))))
DISK_PREFLIGHT_TARGETS = $(filter build-% install-% linux-%,$(WRITER_TARGET_NAMES))
$(DISK_PREFLIGHT_TARGETS): check-disk
# ISS-389: a task worktree that has its own (real) `.work` would start a from-zero
# build into tmpfs.  Refuse *before* any build/install target runs; only the
# current worktree is judged, so another session's broken tree never turns this
# make red.
$(DISK_PREFLIGHT_TARGETS): check-worktree-links

# $(call writer-entry,<target>)      -> `<target>:<components>` 或空
# $(call writer-components,<target>) -> `llvm,qemu` / 空（逗号分隔）
# $(call writer-wrapped,<target>)    -> 实际写命令（写者目标先登记再重入 make）
writer-entry      = $(filter $(1):%,$(WRITER_TARGET_COMPONENTS))
writer-components = $(patsubst $(1):%,%,$(call writer-entry,$(1)))
writer-wrapped    = $(if $(call writer-entry,$(1)),$(WRITER_GUARD_TOOL) run $(addprefix --component ,$(subst $(comma), ,$(call writer-components,$(1)))) --target $(1) --duration $(WRITER_DURATION) $(if $(strip $(WRITER_STATE_OVERRIDE)),--state-dir "$(WRITER_STATE_DIR)" )-- ,)$(MAKE) -f $(firstword $(MAKEFILE_LIST)) --no-print-directory _locked-$(1)

# ── 工作树互斥锁 (ISS-229) ─────────────────────────────────────────
# 同一工作树内会写共享状态的目标 —— 构建树 `.work/build/**`、安装根 $(SDK_DIR)、
# SDK 产物目录 $(TEST_ARTIFACTS_DIR) —— 以及跑这些写者的门控，全部**串行化**：
# `GATE_LOCKED_TARGETS` 里每个名字都是**门控目标**（目标体 + 其前置在
# `_locked-<name>`），由 sdd/flow/gate_lock.py 在一个 flock(2) 上运行，锁文件
# = $(GATE_LOCK)。这是 `ISS-229` 的机械化：L2 与 L3 并发曾读到瞬态不完整的安装根
# ⇒ Embench 假 FAIL（`stddef.h not found`）；手动 `build-mc` 与 L2 内
# `install-host` 并发 ⇒ 构建树写坏。规范见 sdd/process/Process-07 §2。
#
# 语义（细节 + 自测见 sdd/flow/gate_lock.py）：
#   * **嵌套放行**：同一 make 树内 `check-modules → check-arch-smoke → install-host →
#     build-mc` 通过 DADAO_GATE_LOCK_HELD 直接通过（并由「持有者 pid 是本进程祖先」
#     校验，环境标记本身不能关掉互斥），不会自锁。
#   * **独立进程等待有上界**：GATE_LOCK_WAIT 秒（默认 3600，够一次 L3 持有）；
#     超时打印「锁文件 + 持有者 pid/开始时间/目标/命令」，rc=75。
#   * **fail-fast**：`GATE_LOCK_FAILFAST=1` ⇒ 一次非阻塞尝试失败即 rc=75 + 提示。
#   * **锁不可用**（父目录不可写 / 无 flock(2)）⇒ rc=69 且**不运行**目标（不静默跳过）。
#   * 锁文件 `.dadao/gate.lock` 在 .gitignore 的 `.dadao/` 下，不入库。
GATE_LOCK          ?= $(REPO_ROOT)/.dadao/gate.lock
GATE_LOCK_WAIT     ?= 3600
GATE_LOCK_FAILFAST ?= 0
GATE_LOCK_TOOL      = $(PYTHON) sdd/flow/gate_lock.py

# 互斥面的**单一真源**（文档只指这里，不另列清单，避免漂移）。
GATE_LOCKED_TARGETS = install-host install-cfx-aliases clean-work \
                      build-mc build-mc-lite build-mc-reconfig build-lld build-qemu build-qemu-reconfig \
                      build-gem5 check-gem5-decode check-tiny-hmon \
                      build-builtins build-bootrom build-picolibc build-musl build-musl-shared \
                      build-busybox \
                      linux-defconfig linux-vmlinux linux-initramfs \
                      check-linux-k0 check-linux-k1 check-linux-k2 check-linux-k5 check-linux-k6 check-linux-k6-interactive check-linux-switch-last check-linux-ra0 check-linux-memras \
                      test-codegen test-elf test-m6 test-picolibc-smoke \
                      check-lit check-lit-full \
                      check-inst-asm check-qemu-regressions check-isa-fuzz check-idl check-arch check-arch-smoke \
                      check-arch-smoke-gem5 check-arch-smoke-chipyard \
                      check-gem5-fs-minor \
                      check-unit check-unit-full check-tset-libc-smoke check-tset-llvm-smoke check-tset-embench-smoke \
                      check-tset-libc-full check-tset-llvm-full check-tset-embench-full \
                      clean-tests test-repro \
                      check-picolibc-tests check-picolibc-tests-full \
                      check-manifests-guard check-task-number-refs check-milestone-residue \
                      check check-modules check-full

# $(call gate-locked,<target>): 在锁下重入 make 跑 `_locked-<target>`。
# 必须重入而不能只锁 recipe：`install-host: build-mc build-lld ...` 的**前置**
# 才是写者，而前置在 recipe 之前执行。`-f $(firstword $(MAKEFILE_LIST))` 让重入
# 读同一个 makefile（`make -f`/探针 makefile 亦然）。一行（不用 `\` 续行，避免
# recipe 被拆行）。
# 共享树的写者目标还经 `$(call writer-wrapped,...)` 包一层写者登记（ISS-373）：
# 登记发生在**拿到锁之后**（排队等锁期间不算"正在写"），见上一节。
gate-locked = $(GATE_LOCK_TOOL) run --lock "$(GATE_LOCK)" --wait $(GATE_LOCK_WAIT) --failfast $(GATE_LOCK_FAILFAST) --target $(1) -- $(call writer-wrapped,$(1))

# 每个被锁目标 = 一条只做「进锁 + 重入」的门控规则；`_locked-<name>` 是原规则。
# `+` = make 的「recursive invocation」标记：把 jobserver 交给重入的 make，否则
# `make -jN` 会在子 make 里退化成 `-j1` 并打印 "jobserver unavailable"（本仓库
# `make -n` 本就不可用，见 Process-07 §1，`+` 使其在 -n 下也执行此行，同任何含
# $(MAKE) 的行）。
define gate-locked-rule
$(1):
	+@$$(call gate-locked,$(1))
endef
$(foreach t,$(GATE_LOCKED_TARGETS),$(eval $(call gate-locked-rule,$(t))))
.PHONY: $(GATE_LOCKED_TARGETS) $(addprefix _locked-,$(GATE_LOCKED_TARGETS))

# ── 回归运行独立锁 (目标仍名 longrace，历史名) ─────────────────────
# 回归运行是**观测**（只读构建产物、只写自己的报告目录），不是门控 ⇒ 用**独立锁**
# `.dadao/longrace.lock`，**不列入** `GATE_LOCKED_TARGETS`，不占共享 `.dadao/gate.lock`：
# 回归运行跑一小时期间，L1/L2/L3 与手动构建照常拿 gate.lock，不被回归运行挡住。
# 外层 gate_lock.py 串行化两次回归运行；子 make 用 `GATE_LOCK=$(LONGRACE_LOCK)` 继承，
# 回归运行成员（`check-tset-*-full` / `check-arch`）经 ancestor 嵌套检测直接放行，
# 因此成员也不会去抢共享锁。规范见 sdd/process/Process-07 §2。
LONGRACE_LOCK      ?= $(REPO_ROOT)/.dadao/longrace.lock
LONGRACE_LOCK_WAIT ?= $(GATE_LOCK_WAIT)
# 只跑一个成员（自测/分片）：LONGRACE_MEMBERS='scope:suite=cmd'；空 = 默认 4 成员。
LONGRACE_MEMBERS   ?=

longrace:
	+@$(GATE_LOCK_TOOL) run --lock "$(LONGRACE_LOCK)" --wait $(LONGRACE_LOCK_WAIT) --failfast $(GATE_LOCK_FAILFAST) --target longrace -- $(MAKE) -f $(firstword $(MAKEFILE_LIST)) --no-print-directory GATE_LOCK=$(LONGRACE_LOCK) _locked-longrace
.PHONY: longrace _locked-longrace

# $(call component-enabled,<name>) exits 0 only when <name> is enabled in
# first-level .manifests.toml [[component]] entries. Build targets use it to refuse to pretend
# they built a component whose upstream commit is still pending.
component-enabled = $(PYTHON) -c "import sys;sys.path.insert(0,'sdd/flow');import manifest_data as m;c=m.load_components('.').get('$(1)');sys.exit(0 if c and c.get('enabled') else 1)"

help:
	@echo "DADAO-v5 orchestration"
	@echo ""
	@echo "  make help            Show this help"
	@echo "  make check-manifest  Validate specification/component/reference locks"
	@echo "  make doctor          Check host or container build prerequisites"
	@echo "  make status          Show locked components and references"
	@echo "  make fetch           Fetch enabled components at exact commits"
	@echo "  make fetch-refs      Fetch locked reference repositories"
	@echo "  make apply-series    Apply ordered patch series then auto-commit (E5)"
	@echo "  make prepare         Fetch enabled components and apply their patch series"
	@echo "  make check-source-state  Report each source tree's E1 state (clean + base+1; incl. submodules)"
	@echo "  make build-mc        Build LLVM MC+CodeGen+clang+lli from one config (targets DADAO;X86, projects clang;lld)"
	@echo "  make build-mc-lite   Build LLVM MC/objdump/FileCheck/not only (no objcopy/readobj/CodeGen/clang/lli)"
	@echo "  make build-mc-reconfig  Force cmake re-run then build the full LLVM tool set"
	@echo "  make build-lld       Build LLD linker (bin/ld.lld); shares the one-shot LLVM config"
	@echo "  make build-qemu      Compile QEMU (reconfigures only when the stamped config/ccache state changes)"
	@echo "  make build-qemu-reconfig  Force configure re-run then compile QEMU"
	@echo "  ccache               $(if $(CCACHE),$(CCACHE) (auto-detected on PATH; pass CCACHE= to disable),off — ccache not on PATH; LLVM uses the cmake compiler launcher, QEMU the CC/CXX prefix, Linux the CC wrapper)"
	@echo "  make build-gem5      Build gem5 with the DADAO arch skeleton (SCons; GEM5_SCONS=... if not on PATH)"
	@echo "  make check-gem5-decode  Regenerate/compare the decode table and run the 264-row decode assertions"
	@echo "  make check-chipyard-decode  Reconcile the WumingDecoder sub-table bitmaps with sdd/data/opcodes.yaml (ISS-448; build-free, in L1)"
	@echo "  make check-tiny-hmon  Run the Tiny cfx_power + cfx3 hmon unit case on the gem5 FS profile (needs build-gem5 + install-host; on-demand, not in L1-L3)"
	@echo "  make build-bootrom   Assemble+link the SEE bootrom firmware and sample app (needs install-host)"
	@echo "  make build-picolibc  Build picolibc for dadao-unknown-elf and install it into the target sysroot (needs install-host + fetch/apply-series)"
	@echo "  make build-musl      Build the static musl libc (libc.a + crt) for dadao-unknown-elf in .work/source/musl (needs install-host + fetch/apply-series)"
	@echo "  make build-musl-shared  Build musl shared/PIC libc.so + the PIC static archive libc_pic.a (for -static-pie) + link a dynamic smoke executable (PT_INTERP/DT_NEEDED), and install libc.so + libc_pic.a + the ld-musl-dadao.so.1 symlink into the target sysroot ( stage A1/B1, needs install-host + fetch/apply-series)"
	@echo "  make build-builtins  Rebuild the compiler-rt builtins with the current build-tree clang and stage the archive into that clang's resource dir (ISS-293; needs build-mc + a configured compiler-rt build tree)"
	@echo "  make build-busybox   Build the static musl busybox 1.38.0 (minimal applet set from userland/busybox/config.min) for dadao-unknown-elf (K6; needs install-host + build-musl + fetch/apply-series)"
	@echo "  make linux-defconfig  Configure the Linux kernel for dadao (glibc-free defconfig; script lands in a later task)"
	@echo "  make linux-vmlinux   Build the Linux kernel image (JOBS= parallel make; script lands later)"
	@echo "  make linux-initramfs Build the initramfs image (script lands later)"
	@echo "  make linux-shell     Boot the K6 delivery image to a busybox shell (interactive console; LINUX_SHELL_ARGS=\"--build --command '...'\" for CI)"
	@echo "  make fpga-linux-shell CORE=wuming|wuqing  Explicit controller-side FPGA Linux + interactive guest /bin/sh entry (ssh -tt fire, Board lock, TSI DDR load; FPGA_LINUX_SHELL_ARGS=\"--print-plan\" / \"--help\" for the controller/scp/fire plan; CORE=wuming pins the Wuming bit and CORE=wuqing pins the Wuqing Vast bit; --bit/--expect-bit-md5 override)"
	@echo "  make check-linux-toolchain  Check the dadao cross toolchain can build the kernel (L1)"
	@echo "  make check-linux-boot-contract  Check the boot ABI contract against sdd/spec/Kaiwu (L1)"
	@echo "  make check-config-pins  Every gate's CONFIG_PINS == all config DADAO_* of Kconfig.debug (slice derived from it, fail-closed; L1; ISS-470)"
	@echo "  make check-config-stamps  LLVM/QEMU configure stamps identify the real tree across symlink/worktree path spellings; config change still reconfigures (L1)"
	@echo "  make check-linux-k0  K0 closure gate: vmlinux ELF/boot-ABI + initramfs (reproducible, /init) + toolchain matrix + boot contract + apply-series idempotence (L2)"
	@echo "  make check-linux-k1  K1 closure gate: Vast end-to-end power->hmon->smon->kernel->start_kernel->SYS_EXIT(0) before any clock; boot info + kernel-built PTBR (L2)"
	@echo "  make check-linux-k2  K2 closure gate: supv exception channel (declared vs undeclared CFXMEM) + clock (freq/time/interval) + IE masking (+1 release) + K0/K1 no regression (L2)"
	@echo "  make check-linux-k5  K5 closure gate: user-mode closure (/init runs, syscall round trip, errno/TLS/frame) + clone/thread + futex/atomics (incl. shared futex on an anon page) + clock + signals/frame round trip + 64 KiB ABI + reverse assertions + §4a/K3 retirement (L2)"
	@echo "  make check-linux-k6  K6 closure gate: busybox sh boots on the semihosting console + representative commands (echo/mkdir/cat/ls/rm + ps/mount/df, incl. failure arms) + shell exit status + initramfs size cap + reverse assertions + §4a/K6 retirement (L2)"
	@echo "  make check-linux-k6-interactive  K6 interactive busybox ash over a pty: arrow-key history, Tab completion, line editing, ^C, ^Z/jobs/bg/fg/kill %1, cmd & + jobs + wait (L3)"
	@echo "  make check-userland  userland end-to-end: one Buildroot target + sd.img on qemu-user / gem5-SE and QEMU/gem5 Vast (mount erofs ro + tmpfs, load outputs, manifest reconciliation); on-demand, not in L1-L3; CHECK_USERLAND_ARGS=..."
	@echo "  make test-picolibc-smoke  Compile/link/run a minimal picolibc printf program (QEMU semihosting)"
	@echo "  make check-picolibc-tests  Run the picolibc self-test representative set (L2)"
	@echo "  make check-picolibc-tests-full  Run the full picolibc self-test set (opt-in/L3-like)"
	@echo "  make check-tset-libc-smoke  libc-test user-mode smoke representative set (L2)"
	@echo "  make check-tset-llvm-smoke  llvm-test-suite user-mode smoke representative set (L2)"
	@echo "  make check-tset-embench-smoke  Embench-IoT user-mode full set -O0/-O2 (L2)"
	@echo "  make check-tset-{libc,llvm,embench}-full  tset full set, both link modes (longrace only)"
	@echo "  make check-builtins-freshness  compiler-rt builtins archive must be the one the current clang built (build-id sidecar), in every consumer copy (L1; ISS-293)"
	@echo "  make install-host    Install needed tools: cross toolchain (clang/llc/ld.lld …) into \$$(HOST_TOOLCHAIN_BIN) + host lli into \$$(HOST_TOOLS_BIN); adr-0016 D3/D4/D5/D11"
	@echo "  make install-host-private COMPONENT=<llvm|qemu|gem5> TASK_ID=<id>  Install that component into the task's private install root (symlink mirror; no shared gate lock); gem5 stages source-tree products + mirrors the llvm toolchain, chipyard is refused rc=2/006"
	@echo "  make check-module COMPONENT=<c> TASK_ID=<id>  Run that component's module gates against the task's private source/build/install (mapping: sdd/flow/module_gates.toml)"
	@echo "  make check-module-gates  Validate module_gates.toml targets exist in the Makefile"
	@echo "  make install-cfx-aliases  Copy sdd/data/cfx-aliases.txt to the build tree + install root only (no rebuild)"
	@echo "  make clean-work      Remove generated .work content only"
	@echo "  make clean-evidence  Retire old-milestone run evidence (keep current; dry-run by default, APPLY=1 deletes)"
	@echo "  make check-vectors  Validate tdd/inst vectors schema/inventory/coverage (L1)"
	@echo "  make check           Run repository-level structural checks (L1: static + component smoke)"
	@echo "  make check-modules   Run L2 = four engine paths (qemu/gem5-SE/gem5-FS/chipyard) with seeded corpus samples + check-qemu-regressions (QEMU unit probes; L2 smoke target); total <=300 s at 48 jobs, over-budget rc!=0"
	@echo "  make check-full      Run L3 = QEMU full (inst+arch) + sampled gem5/chipyard + check-unit-full + test-m6, fanned out to 8 hosts (weighted LPT, case-level shards), report .dadao/tests/l3/<UTC>/"
	@echo "  make longrace       Run the regression set (tset full x3 + long arch: QEMU system cfx + gem5 FS inst/arch; gem5 SE static x3) into .dadao/tests/longrace/<date>/ under its own lock; workspace .longrace (fresh rebuild each launch; LONGRACE_KEEP=1 to reuse); member timeout = last PASS wall x3 (LONGRACE_TIMEOUT_FACTOR 2-3; first run 4 h); observation only (setsid nohup)"
	@echo "  make marathon       MARATHON_MODE=list|run: list or run only the singleton-over-threshold long-tail set (user-started; shares --singleton-json/--threshold with longrace)"
	@echo "  make night-run      DEPRECATED alias of 'make longrace' (kept for existing scripts)"
	@echo "  make check-night-report  DEPRECATED alias of 'make check-longrace-report'"
	@echo "  make check-longrace-report  Observe: regression report exists + structurally complete (QEMU tset/arch + gem5 SE/FS members) + green (on-demand diagnostics, NOT a milestone gate)"
	@echo "  make check-l3-report  Gate: the latest L3 report exists, covers four scopes, and is fully green (milestone closure)"
	@echo "  make clean-tests     Remove one scope's generated artifacts (SCOPE=inst|arch|unit|tset|longrace|l3|all; DRY_RUN=1 to list)"
	@echo "  make test-repro      Prove build products regenerate byte-identically (SCOPE=...)"
	@echo "  make check-components  Component availability smoke (llc/clang --print-targets/qemu; L1)"
	@echo "  make check-inst-asm    inst .S carriers (all ids, QEMU only; L2)"
	@echo "  make check-qemu-regressions  QEMU unit probes: gpf_fragment/ptw_oob/ret_precise/sram_oob (system) + pi_futex/sigframe_ra (user); L2 automatic via check-modules (smoke target) and qemu module gate"
	@echo "  make check-isa-fuzz    Random instruction stream IDL<->QEMU differential smoke (100 cases, fixed seed)"
	@echo "  make inst-signature-data  Regenerate tdd/data/inst-signature/ from tdd/inst/**/*.S (generator only; slot criteria are in check-idl)"
	@echo "  make check-inst-headers  inst .S header minimal field set: id/语义/清单 only, fixed order (L1)"
	@echo "  make check-inst-macro-scope  Assembly macro scope: shared=跨册 / 册 .inc=本册 / .S 内=本文件 / 死宏 0 (L1)"
	@echo "  make check-knowledge-refs  Dangling .work/** reference gate (L1)"
	@echo "  make check-comment-refs  Report numeric section refs (§N) in code/tests/tools/docs (report-only; --check for phase B)"
	@echo "  make check-task-number-refs  Task ids outside the Process-04 whitelist (L1; AGENTS 'comments and provenance')"
	@echo "  make check-milestone-residue  Milestone numbers (M<nn>) and milestone-prefixed paths outside the whitelist (L1)"
	@echo "  make check-run-artifacts  Run-directory three-piece set + .work/log new-name gate (L1)"
	@echo "  make check-gate-naming  Gate/test target naming rules: L1 all check-*, no validate-*/*-check, test-* ⊆ whitelist, old names absent (L1)"
	@echo "  make check-test-reports  docs/TestReports/ naming/layout + no runtime paths + snapshot marker + header four items gate (L1)"
	@echo "  make check-test-artifacts  Test programs/artifacts land under .dadao/tests (picolibc/ansibench/linux-suite defaults + scope registration; L1)"
	@echo "  make check-temp-dirs  Stale task temp dirs (non-active worktree, in-use task exempt, mtime > 2 h) + stale large files (> 100 MiB) + /tmp usage > 70% gate; report only, never delete (L1)"
	@echo "  make check-private-dirs  Stale .work/private/<task-id>/ dirs (in-use task book exempt, verified/unknown/non-task + mtime > 2 h FAIL); report only, never delete (L1)"
	@echo "  make check-writer-guards  Shared build-tree/install-root writer guard self-test: active writer refuses batch entries, replacement mid-batch FAILs, stale records cleaned, normal path unharmed + wiring assertions (L1; ISS-373)"
	@echo "  make check-width-sizes  64-bit width + ELF64/rela/got + DWARF64 addr_size probe (L1)"
	@echo "  make check-code-range  DADAO code-span gate: REL26 edge ≤ 32 MiB + exec_span < 30 MiB (L1; ADR-0036)"
	@echo "  make check-contracts-dir  Whitelist gate for sdd/contracts/ + sdd/data/ top level (L1)"
	@echo "  make check-manifests-guard  Directory manifests (.manifests.toml) gate: bidirectional file/subdir sets + sha256, recursive option (L1)"
	@echo "  make check-idl-sync  idl/*.idl rendered into sdd/spec/ IDL markers, byte-exact (L1)"
	@echo "  make check-idl-parse  IDL subset parser: 13 sources -> AST + frozen construct signatures + reject/accept sets (L1)"
	@echo "  make check-idl-exec-anchor  Executor provenance lock: per-op body + idl/lib/*.idl sha256 vs @sem impls (L1)"
	@echo "  make check-idl      IDL four-way differential (IDL+QEMU in L2; signature slots + exit codes vs expected.tsv)"
	@echo "  make check-idl-full  IDL full four-way differential (IDL/QEMU/gem5/chipyard; longrace member; not in L1/L2/L3)"
	@echo "  make check-component-changelog  Component changelog list-form/milestone-section gate (L1)"
	@echo "  make check-syscall-abi  syscall argument-bank tables agree across musl C stub / cancellable asm / QEMU host, and cover every syscall musl can issue (L1; ISS-249)"
	@echo "  make check-contracts-pending  Contract pending markers (待定/待裁定/TODO/TBD) must carry an ADR-/ISS- pointer (L1; 2026-10-17)"
	@echo "  make check-contract-relocs  contract-elf §2.2 vs contract-dynlink §4.3 relocation type-table agreement (L1; 2026-10-17)"
	@echo "  make check-contract-spec-facts  Content-level facts: reserved cfx set / cause bitmap / exit-code segments / run modes / address windows / PTE fields / async cfxha / code hand-copied intervals, two-sided derived (L1)"
	@echo "  make check-semihosting-timebase  Tests must not compare SYS_ELAPSED/SYS_TICKFREQ against seconds/timeouts (ADR-0058 D1; L1)"
	@echo "  make check-milestones-fresh  milestone ledgers three-table gate: class/coverage/length/order/format + per-milestone ledger routing (现存活册存在则校验；归档册已删除) (L1)"
	@echo "  make check-archive   .tao/archive/M<i>/ structure + task-book fields + README five sections + issues snapshot (L1)"
	@echo "  make check-milestone  Milestone closure: SIMRISC archive + sha + sync-nonmaskable + ledger-listed task ids exist (m-book mechanism removed 2026-11-10) + L3 report + check-tasks --strict (not L1; longrace run is observation only)"
	@echo "  make check-sync-nonmaskable  Sync exception causes must not be maskable (only IPI/TIMER/UART*/… may; not L1)"
	@echo "  make check-interface  Check cross-module interface alignment (L1)"
	@echo "  make check-encoding  Validate opcodes.yaml encoding consistency"
	@echo "  make check-opcodes-repro  Re-render opcodes.yaml from sdd/tools/generate_opcodes.py and compare byte for byte (L1; ISS-416)"
	@echo "  make check-scope     Check opcodes.yaml scope partition (m1/fp/excluded)"
	@echo "  make check-spec-drift  Audit contract provenance against README versions"
	@echo "  make check-spec-refs Audit spec references in contract-*.md (L1)"
	@echo "  make check-isa-coverage  ISA<->backend coverage matrix drift gate (L1)"
	@echo "  make check-spec-numbering  Check 21-volume heading numbering structure (L1)"
	@echo "  make check-spec-changelog  Check 21-volume appendix changelog structure (L1)"
	@echo "  make check-spec-archive  Check SimRISC per-version archives exist (milestone closure)"
	@echo "  make check-spec-archive-verify  Verify archive content sha256 against snapshot provenance (milestone closure)"
	@echo "  make check-spec-purity  sdd/spec/*.md must not carry task-id/ADR/ISS/.tao/contract refs (SimRISC-* also scope/milestone/v5) (L1)"
	@echo "  make check-spec-cite-targets  Every spec_cite book+section must exist in sdd/spec/ (L1)"
	@echo "  make check-asm-list  Check spec embedded assembly table consistency"
	@echo "  make check-asm-prose  Check prose assembly format gate (strict mode)"
	@echo "  make check-spec-codeblocks  Check spec prose \`\`\`simrisc blocks vs opcodes.yaml (ISS-077)"
	@echo "  make check-unit       unit scope representative set: lit + codegen/elf + ir-lli + picolibc fast (L2)"
	@echo "  make check-unit-full  unit scope full set: check-unit + lit full (L3 only)"
	@echo "  make check-lit        Run lit MC + CodeGen + E2E tests (requires install-host; check-unit member)"
	@echo "  make check-lit-full   Run full generated lit MC suite from sdd/data/opcodes.yaml (opt-in)"
	@echo "  make test-codegen     Run CodeGen E2E gate (llc->llvm-mc->objcopy->qemu; check-unit member)"
	@echo "  make test-elf         Run multi-TU/multi-section ELF E2E gate (llc->ld.lld->qemu; check-unit member)"
	@echo "  make check-arch-smoke  arch smoke: tdd/arch.yaml level=smoke rep set (QEMU, run_arch.py) + 25 svc + ptw/tlb carrier (L2; probe root under TEST_ARTIFACTS_DIR — )"
	@echo "  make check-arch-smoke-gem5  arch gem5 smoke reps (smoke_platforms contains gem5): run_arch --platforms gem5 --cpu-type minor (按需)"
	@echo "  make check-gem5-fs-minor  Vast FS Minor cycle report: 3 arch cases on Minor (numCycles/每指令); WITH_RTL=1 adds Vast RTL ratio (不读周期表; 按需, 分钟级)"
	@echo "  make check-arch-smoke-chipyard  arch chipyard RTL smoke reps (smoke_platforms contains chipyard): run_arch --platforms chipyard --chipyard-sim (按需)"
	@echo "  make check-arch      arch L3 member: run_arch.py --level all full corpus (45 cases, QEMU replaces the old smoke+echo shell)"
	@echo "  make test-m6          Run E2E gate (lli value-level diff + Embench all benches -O0/-O2 + full lit MC suite; opt-in)"
	@echo "  make check-patch-tree  Check component + submodule patch sets (sdd/process/Process-01, 10 assertions)"
	@echo "  make check-index-blobs  Check new-file patch index blob hashes (ISS-119)"
	@echo "  make check-legality-drift  Check LEGALITY section drift gate"
	@echo "  make check-legality-invariants  Check ftroot/foroot n=2 + rule-rename gate (ISS-079)"
	@echo "  make check-rule-refs  Check rule_refs bidirectional gate"
	@echo "  make check-fp-contract  Check FP semantics contract completeness"
	@echo "  make check-instrinfo  Cross-check DADAOInstrInfo.td against opcodes.yaml"
	@echo "  make check-cfx-aliases  Check cfx alias table drift gate"
	@echo "  make check-cfx-alias-table  sdd/data/cfx-aliases.txt (runtime table) == spec projection (L1)"
	@echo "  make check-cfx-alias-install  Runtime table copies (build tree + install root) == source (needs install-host)"
	@echo "  make check-cfx-vectors  Re-derive the cfx MC vector encodings from opcodes.yaml + alias contract (L1)"
	@echo "  make check-asm-list-drift  Check assembly-list drift gate"
	@echo "  make check-dirs      Validate install-dirs paths and symlink prefix guard"
	@echo "  make check-root-entries  Repo-root entries must be git-tracked or whitelisted in root .manifests.toml [gate].repo_root_allow (names with ':' always fail)"
	@echo "  make check-no-residue  Detect unexpected untracked temp files"
	@echo "  make size-report  Report added-component-file sizes (advisory, not a gate)"
	@echo "  make check-tasks  Report tasks with filled 完成区 but status still 待验收 (advisory; --strict to fail)"

check-manifest:
	@$(PYTHON) sdd/flow/manifest_check.py

doctor:
	@$(PYTHON) sdd/flow/doctor.py

status:
	@$(PYTHON) sdd/flow/status.py

fetch: check-manifest
	@$(PYTHON) sdd/flow/fetch.py

fetch-refs: check-manifest
	@$(PYTHON) sdd/flow/fetch_refs.py

# E5: after applying, apply_series.py commits locally (message
# "dadao: <component> patch series") so the worktree ends clean at base+1.
apply-series: check-manifest
	@$(SOURCE_ROOT_ENV)$(PYTHON) sdd/flow/apply_series.py

# 节点仓库同步（用户 2026-11-09）：每次远程任务后把 master 推到节点并恢复干净工作树。
# 节点清单来自 DADAO_NODES；仓库路径来自 REPO（默认 ~/DADAO-v5）。
sync-node-repo:
	@sdd/flow/sync_node_repo.sh

prepare: fetch apply-series

# DADAO is registered by adding it to LLVM_ALL_TARGETS in llvm/CMakeLists.txt
# (see ADR-0007).
#
# : ONE cmake configuration for the whole LLVM tool set.  The tree
# .work/build/llvm is shared by build-mc / build-mc-lite / build-lld, so all of
# them must agree on the configuration; otherwise each would keep switching the
# tree back and forth.  The single configuration is:
#   - targets  DADAO + X86   (X86 is needed by lli's JIT value-level oracle)
#   - projects clang + lld   (clang compiler binary + ld.lld linker)
# and produces all four tools (clang/llc/ld.lld + lli) from one source commit.
# The config is stamped into the disposable build tree; the incremental fast
# path reconfigures only when the stamp differs, so a stale tree can never be
# silently reused (use build-mc-reconfig to force).  ADR-0016 D3/D11.
# : the stamp also records the ccache decision and, when ccache is
# available, the compiler launcher is passed on the cmake command line (the
# CMakeCache is never hand-edited; LLVM_CCACHE_BUILD is intentionally NOT used
# because it disables PCH and hard-fails when ccache is missing).
LLVM_TARGETS ?= DADAO;X86
LLVM_PROJECTS ?= clang;lld
LLVM_BUILD_CONFIG = source=$(call canonical_path,$(LLVM_SRC)) targets=$(LLVM_TARGETS) projects=$(LLVM_PROJECTS) build_type=RelWithDebInfo assertions=ON ccache=$(if $(CCACHE),$(CCACHE),off)
LLVM_STAMP = $(call canonical_path,$(LLVM_BUILD))/.dadao-llvm-config

# Single-line shell snippet: (re)configure $(LLVM_BUILD) only when its stamped
# configuration differs.  A failing cmake aborts before the stamp is written.
LLVM_CONFIGURE = echo '$(LLVM_BUILD_CONFIG)' | cmp -s - $(LLVM_STAMP) 2>/dev/null || { echo "llvm: configuring $(LLVM_BUILD) [$(LLVM_BUILD_CONFIG)] (ccache: $(if $(CCACHE),$(CCACHE),off))"; cmake -G Ninja -B $(LLVM_BUILD) -S $(call canonical_path,$(LLVM_SRC)) -DLLVM_TARGETS_TO_BUILD="$(LLVM_TARGETS)" -DLLVM_ENABLE_PROJECTS="$(LLVM_PROJECTS)" -DCMAKE_BUILD_TYPE=RelWithDebInfo -DLLVM_ENABLE_ASSERTIONS=ON $(if $(CCACHE),-DCMAKE_C_COMPILER_LAUNCHER=$(CCACHE) -DCMAKE_CXX_COMPILER_LAUNCHER=$(CCACHE)) || exit 1; echo '$(LLVM_BUILD_CONFIG)' > $(LLVM_STAMP); }

#  : the kernel build needs llvm-ar/llvm-ranlib/llvm-strip
# (plus the same-batch llvm-link/llvm-config/llvm-profdata/llvm-size/llvm-cov).
# Upstream forms (read-only source check): llvm-ar is a real tool
# (llvm/tools/llvm-ar/CMakeLists.txt `add_llvm_tool`), llvm-ranlib is
# `add_llvm_tool_symlink(llvm-ranlib llvm-ar)`, and llvm-strip is
# `add_llvm_tool_symlink(llvm-strip llvm-objcopy)`; the aliases dispatch on
# argv[0].  Each name still has its own ninja target, so all of them are listed
# here even though two are symlink-generation steps.  LLVM_MC_LITE_TARGETS is
# deliberately unchanged (lite = the minimal MC set).
LLVM_MC_FULL_TARGETS = llvm-mc llvm-objdump llvm-objcopy llvm-readobj llvm-nm llvm-readelf llvm-dwarfdump FileCheck not LLVMDADAOCodeGen llc lli clang llvm-ar llvm-ranlib llvm-strip llvm-link llvm-config llvm-profdata llvm-size llvm-cov
LLVM_MC_LITE_TARGETS = llvm-mc llvm-objdump FileCheck not

_locked-build-mc: check-manifest
	@$(call component-enabled,llvm-project) || { \
	  echo "build-mc: component 'llvm-project' is not enabled / commit pending (its [[component]] entry); refusing to fake success"; \
	  exit 1; \
	}
	@$(LLVM_CONFIGURE)
	ninja -j$(JOBS) -C $(LLVM_BUILD) $(LLVM_MC_FULL_TARGETS)
	@echo "build-mc: PASS"

# build-mc-lite: same as build-mc but omits llvm-objcopy, llvm-readobj,
# LLVMDADAOCodeGen, lli and clang.  Sufficient for lit MC tests + encoding
# oracle + FileCheck.  Shares the one-shot configuration above.
_locked-build-mc-lite: check-manifest
	@$(call component-enabled,llvm-project) || { \
	  echo "build-mc-lite: component 'llvm-project' is not enabled / commit pending; refusing to fake success"; \
	  exit 1; \
	}
	@$(LLVM_CONFIGURE)
	ninja -j$(JOBS) -C $(LLVM_BUILD) $(LLVM_MC_LITE_TARGETS)
	@echo "build-mc-lite: PASS"

# build-mc-reconfig: force a cmake re-run (drops the config stamp first).
_locked-build-mc-reconfig: check-manifest
	@$(call component-enabled,llvm-project) || { \
	  echo "build-mc-reconfig: component 'llvm-project' is not enabled / commit pending; refusing to fake success"; \
	  exit 1; \
	}
	@rm -f $(LLVM_STAMP)
	@$(LLVM_CONFIGURE)
	ninja -j$(JOBS) -C $(LLVM_BUILD) $(LLVM_MC_FULL_TARGETS)
	@echo "build-mc-reconfig: PASS"

# build-lld: build the LLD linker (produces .work/build/llvm/bin/ld.lld).
# See .
#
# Since lld is part of the single shared configuration
# (LLVM_ENABLE_PROJECTS=clang;lld), so build-lld no longer needs its own cmake
# re-run: it reuses the stamped configuration via $(LLVM_CONFIGURE).
#
# The ninja target is `lld` (not `ld.lld`): lld/CMakeLists.txt creates the
# `ld.lld`/`lld-link`/`ld64.lld`/`wasm-ld` names as POST_BUILD copies of the
# `lld` executable (add_lld_symlink -> ALWAYS_GENERATE), so no separate ninja
# target named ld.lld exists.  Building `lld` writes bin/ld.lld.
LLD_TARGETS = lld

_locked-build-lld: check-manifest
	@$(call component-enabled,llvm-project) || { \
	  echo "build-lld: component 'llvm-project' is not enabled / commit pending (its [[component]] entry); refusing to fake success"; \
	  exit 1; \
	}
	@$(LLVM_CONFIGURE)
	ninja -j$(JOBS) -C $(LLVM_BUILD) $(LLD_TARGETS)
	@echo "build-lld: PASS"

# build-qemu reconfigures only when the stamped configuration differs
# .  The stamp records the configure arguments *and* the ccache
# decision, so toggling ccache on/off re-runs configure and an old build.ninja
# generated with a different compiler setup is never silently reused.  After
# applying patches that only touch .c/.h files (not meson.build), the
# incremental path compiles only changed objects (~3s for one file).
# Use build-qemu-reconfig to force a full configure (e.g. after changing
# meson.build or configure options).
QEMU_CONFIGURE_ARGS = --target-list=dadao-softmmu,dadao-linux-user --enable-tcg --disable-werror
QEMU_BUILD_CONFIG = source=$(call canonical_path,$(QEMU_SRC)) ccache=$(if $(CCACHE),$(CCACHE),off) args=$(QEMU_CONFIGURE_ARGS) cc=$(if $(CCACHE),$(CCACHE) gcc,default) cxx=$(if $(CCACHE),$(CCACHE) g++,default)
QEMU_STAMP = $(call canonical_path,$(QEMU_BUILD))/.dadao-qemu-config

# Single-line shell snippet, same shape as $(LLVM_CONFIGURE): (re)configure
# $(QEMU_BUILD) only when the stamped configuration differs.  ccache is passed
# through the environment variables QEMU's configure reads (CC/CXX); its
# meson_quote splits `ccache gcc` into ['ccache','gcc'], so no quoting trap.
# A failing configure aborts before the stamp is written.
QEMU_CONFIGURE = echo '$(QEMU_BUILD_CONFIG)' | cmp -s - $(QEMU_STAMP) 2>/dev/null || { echo "qemu: configuring $(QEMU_BUILD) [$(QEMU_BUILD_CONFIG)] (ccache: $(if $(CCACHE),$(CCACHE),off))"; mkdir -p $(QEMU_BUILD) && cd $(QEMU_BUILD) && $(if $(CCACHE),CC="$(CCACHE) gcc" CXX="$(CCACHE) g++") $(call canonical_path,$(QEMU_SRC))/configure $(QEMU_CONFIGURE_ARGS) || exit 1; echo '$(QEMU_BUILD_CONFIG)' > $(QEMU_STAMP); }

_locked-build-qemu: check-manifest
	@$(call component-enabled,qemu) || { \
	  echo "build-qemu: component 'qemu' is not enabled / commit pending (its [[component]] entry); refusing to fake success"; \
	  exit 1; \
	}
	@$(QEMU_CONFIGURE)
	PYTHONHASHSEED=0 $(MAKE) -C $(QEMU_BUILD) -j$(JOBS)
	@echo "build-qemu: PASS"

# build-qemu-reconfig: always re-run configure (for when meson.build changes).
_locked-build-qemu-reconfig: check-manifest
	@$(call component-enabled,qemu) || { \
	  echo "build-qemu-reconfig: component 'qemu' is not enabled / commit pending; refusing to fake success"; \
	  exit 1; \
	}
	@rm -f $(QEMU_STAMP)
	@$(QEMU_CONFIGURE)
	PYTHONHASHSEED=0 $(MAKE) -C $(QEMU_BUILD) -j$(JOBS)
	@echo "build-qemu-reconfig: PASS"

# build-gem5 : compile the DADAO arch skeleton with gem5's own
# SCons build (build_opts/DADAO).  Missing SCons => rc=2 (BLOCKED), never a
# fake PASS.  See sim/tools/gem5/build_gem5.py.
_locked-build-gem5: check-manifest
	@$(call component-enabled,gem5) || { \
	  echo "build-gem5: component 'gem5' is not enabled / commit pending (its [[component]] entry); refusing to fake success"; \
	  exit 1; \
	}
	@$(PYTHON) sim/tools/gem5/build_gem5.py --source $(GEM5_SRC) \
	  --build $(GEM5_BUILD) --jobs $(JOBS) --scons "$(GEM5_SCONS)"

# check-gem5-decode : regenerate/compare the contract-driven decode
# table, then compile and run the 264-row assertion harness.  Standalone
# (opt-in) L1-style check; it does not require a gem5 build.
_locked-check-gem5-decode:
	@$(PYTHON) sim/tools/gem5/gen_decode_table.py --check --source $(GEM5_SRC)
	@$(PYTHON) sim/tools/gem5/check_decode.py --source $(GEM5_SRC) \
	  --out $(GEM5_BUILD)/dadao-decode-test

# check-chipyard-decode (ISS-448): derive the WumingDecoder
# sub-table bitmaps from sdd/data/opcodes.yaml and compare them with the RTL
# patch mirror.  Build-free and read-only, so it is part of L1 but not of
# GATE_LOCKED_TARGETS.
check-chipyard-decode:
	@$(PYTHON) hdl/tools/chipyard/check_decode_bitmap.py

# check-tiny-hmon : the Tiny cfx_power + cfx3 hmon unit case on
# the gem5 FS profile.  It builds the 8 KiB BootROM and the SRAM-only app with
# the host toolchain, runs gem5, and compares against expected.yaml.  The
# driver exits 2 when gem5/config/toolchain are missing (no fake PASS); this
# is an on-demand case, not a member of L1/L2/L3 (see sim/tests/unit/gem5/README.md).
# It writes $(TEST_ARTIFACTS_DIR)/tiny-hmon, so it is serialized by gate.lock
# like every other target that writes the shared artifacts root.
_locked-check-tiny-hmon:
	@$(PYTHON) sim/tests/unit/gem5/check_tiny_hmon.py \
	  --gem5 $(GEM5_SRC)/build/DADAO/gem5.opt \
	  --config $(GEM5_SRC)/configs/dadao/fs.py \
	  --toolchain-bin $(HOST_TOOLCHAIN_BIN) \
	  --work-dir $(TEST_ARTIFACTS_DIR)/tiny-hmon

# install-host (ADR-0016 D3/D4/D5/D11): stage only the needed host
# tool set from the .work/ build trees into the install root's bin/, install the
# lit runner (package + launcher) so the install root is self-contained, and lay
# down the target sysroot skeleton.  .work/ stays the single build truth (D9);
# the install root is a cache — re-run after rebuilding the components.
#
# D11 scope: just the tools the gates/executors need — llvm-mc/llvm-objdump/
# llvm-readobj/llvm-nm/llvm-readelf/llvm-dwarfdump/FileCheck/not (lit MC +
# symbol/ELF/DWARF inspection),
# llc (CodeGen), llvm-objcopy (test-codegen), lld + ld.lld (test-elf), clang
# ( cross compiler), qemu-system-dadao (D4), llvm-lit (lit runner).
#   adds the kernel-build binutils: llvm-ar (real copy),
# llvm-ranlib/llvm-strip (zero-copy argv[0] aliases), plus llvm-link,
# llvm-config, llvm-profdata, llvm-size and llvm-cov.
# No full `cmake --install`.  (llvm-nm/llvm-readelf: ISS-261.)
#
#  dual destination: the cross toolchain (clang/llc/ld.lld) and the
# other target/cross tools go into $(HOST_TOOLCHAIN_BIN); the host-only lli
# value-level oracle goes into $(HOST_TOOLS_BIN) (resolved via paths.py, D7).
# The build tree's bin/clang is a symlink to a versioned clang-NN, so install
# with `cp -L` to dereference it (otherwise the installed symlink dangles).
#
# : every install writes to a per-process temp name and then rename(2)s
# it over the destination ($(call atomic-install,...)).  rename(2) atomically
# replaces an existing regular file *or* a stale (e.g. previously dangling)
# symlink, so re-runs stay idempotent — and two concurrent `make install-host`
# runs can no longer hit `cp: cannot create regular file ...: File exists`.
# That error came from `cp -L --remove-destination`, which unlinks then opens
# O_CREAT|O_EXCL (a non-atomic pair): the loser's O_EXCL open fails EEXIST when
# the winner recreates the destination in between (ISS-172).
#
# NOTE (concurrency): install-host's *writes* are race-safe ( above),
# and concurrent runs of the writers/gates in one worktree are now *serialized*
# mechanically rather than by convention (ISS-229): every target in
# $(GATE_LOCKED_TARGETS) — install-host and the build-*/test-*/check* targets
# that share the build trees, this install root and $(TEST_ARTIFACTS_DIR) — runs
# under one flock(2) on $(GATE_LOCK) via sdd/flow/gate_lock.py.  Independent
# processes wait (bounded by GATE_LOCK_WAIT, rc=75 with the holder's pid/target
# on timeout) or are refused at once with GATE_LOCK_FAILFAST=1; nested calls
# from the same make tree pass through.  See sdd/process/Process-07 §2.
HOST_LLVM_TOOLS = llvm-mc llvm-objdump llvm-objcopy llvm-readobj llvm-nm llvm-dwarfdump FileCheck not llc clang llvm-ar llvm-link llvm-config llvm-profdata llvm-size llvm-cov
# Zero-copy aliases, `<link>:<target>` (both live in $(HOST_TOOLCHAIN_BIN)).
# Single source of truth for the install aliases: the install recipe creates
# them and sdd/flow/check_install_tools.py asserts their shape.  Relative
# symlinks resolve inside the install root and cost no bytes, unlike
# atomic-install (cp -aL) which would copy the (multi-GB) target again.
#
#   llvm-readelf -> llvm-readobj : upstream builds llvm-readelf as that same
#     binary (llvm/tools/llvm-readobj/CMakeLists.txt: `add_llvm_tool_symlink`),
#     so the GNU-style dumper is llvm-readobj in GNU output mode.  The build
#     tree's bin/llvm-readelf is a relative symlink too (ISS-261).
#   clang++ -> clang : same binary as the C driver .
#   ld.lld -> lld    : lld's post-build copies .
#   llvm-ranlib -> llvm-ar : upstream `add_llvm_tool_symlink(llvm-ranlib
#     llvm-ar)`; ranlib mode writes the archive symbol table (argv[0] dispatch).
#     NOT in HOST_LLVM_TOOLS: atomic-install would `cp -aL` dereference it into a
#     second multi-hundred-MB copy and break the "alias is the same binary"
#     assertion.
#   llvm-strip -> llvm-objcopy : upstream `add_llvm_tool_symlink(llvm-strip
#     llvm-objcopy)`; strip mode is objcopy's strip options (argv[0] dispatch).
#     Same zero-copy reasoning as llvm-ranlib .
HOST_LLVM_TOOL_SYMLINKS = ld.lld:lld clang++:clang llvm-readelf:llvm-readobj llvm-ranlib:llvm-ar llvm-strip:llvm-objcopy
HOST_LIT_DIR = $(HOST_TOOLCHAIN_DIR)/share/lit

# $(call atomic-install,<src>,<dst>): install <src> over <dst> via a per-process
# temp file + rename(2).  Idempotent and race-free (ISS-172).
# `cp -L` dereferences a source symlink (e.g. bin/clang -> clang-NN); rename(2)
# atomically replaces a regular/symlink destination, including a dangling one.
# Content-aware (sdd/flow/install_stage.py): an identical destination is not
# replaced, so an idempotent install-host leaves the tool binaries' inode/ctime
# untouched (downstream toolchain stamps stay stable).
define atomic-install
$(PYTHON) sdd/flow/install_stage.py file $(1) $(2)
endef

# $(call atomic-install-dir,<srcdir>,<dstdir>): same temp+rename(2) convention as
# atomic-install, for a directory tree.  A rename(2) cannot overwrite a
# *non-empty* directory (ENOTEMPTY), so the previous <dstdir> is removed just
# before the final rename; the staged copy is always complete before it is
# exposed and re-runs are idempotent .
define atomic-install-dir
$(PYTHON) sdd/flow/install_stage.py dir $(1) $(2)
endef

# clang builtin (resource-dir) headers — ISS-174.
#
# Source: the `lib/clang/<ver>/include` tree emitted by the clang build (upstream
# `clang/lib/Headers/**` — freestanding headers such as stddef.h/stdint.h/
# stdbool.h/stdarg.h/limits.h/float.h).  A clang binary resolves its resource dir
# from its own prefix as `$(HOST_TOOLCHAIN_DIR)/lib/clang/<ver>`, so that dir must
# contain a real `include/` tree or every `#include <stddef.h>` fails with
# "file not found".
#
# <ver> is probed *live* from the build tree (never hardcoded): it is the same
# version the just-built clang reports via `-print-resource-dir`, so the staged
# dir lines up with what the installed clang looks for.
#
# The whole clang builtin `include/` tree is staged (these are the compiler's own
# freestanding headers — no target libc/OS/syscall header is introduced).  The
# resource-dir `lib/` gets exactly one entry: the DADAO compiler-rt builtins
# archive ( below), which the driver links itself.  These headers and
# that archive belong to the *host* compiler (D3), not to the target sysroot
# (D5) — ADR-0016 D3/D5/D11 scope is unchanged.
CLANG_RESOURCE_VER = $(shell ls -1 $(LLVM_BUILD)/lib/clang 2>/dev/null | head -n1)
CLANG_HEADERS_SRC  = $(LLVM_BUILD)/lib/clang/$(CLANG_RESOURCE_VER)/include
CLANG_RESOURCE_DIR = $(HOST_TOOLCHAIN_DIR)/lib/clang/$(CLANG_RESOURCE_VER)

# DADAO compiler-rt builtins (ADR-0027 D5): the independent
# builtins archive is produced by the compiler-rt standalone project into its
# per-target runtime dir (LLVM_ENABLE_PER_TARGET_RUNTIME_DIR=ON).  It is
# installed into the clang resource dir at exactly the path the driver reports
# for `-rtlib=compiler-rt -print-libgcc-file-name`; that relative path is
# probed live from the build-tree clang (never hardcoded), so the installed
# archive and the driver lookup cannot drift apart.
# Deliberately recursively expanded (`=`): the probe must run when the recipe
# runs, i.e. *after* build-mc has produced bin/clang, not at parse time (a clean
# checkout has neither the clang binary nor the archive yet).
COMPILER_RT_BUILD     ?= .work/build/compiler-rt-builtins
# ISS-293: the *source* of the install copy is `<build dir>/<the path the driver
# reports>`, not "the first archive matching a wildcard" -- the build tree also
# holds a retired narrow-scope archive under lib/linux/ , and a
# wildcard that picked it would install the wrong library.  Both sides of the
# copy then provably share one relative path.
#
# ISS-301: ONE probe, ONE path.  `-print-libgcc-file-name` is the only
# authoritative answer to "which archive does the build-tree clang link", and it
# names `<llvm-build>/lib/clang/<ver>/<resource-rel>`.  The previous derivation
# dropped the `clang/<ver>/` half, so `build-builtins` re-staged into
# `<llvm-build>/<resource-rel>` -- a directory no consumer reads -- while the
# copy the clang actually links stayed stale (and the freshness gate went red).
# Every consumer below (build-builtins stage target, install-host destination,
# and sdd/flow/check_builtins_freshness.py, which splits the same probe) now
# derives from this one variable, so the three copies cannot drift apart again.
# The probe answers with an absolute path; it is reduced to the part below
# `lib/clang/` (`<ver>/lib/<triple>/libclang_rt.builtins.a`), which is byte-for-
# byte the same in the build tree and in the install root.
BUILTINS_RESOURCE_PATH = $(shell $(LLVM_BUILD)/bin/clang --target=dadao-unknown-elf -rtlib=compiler-rt -print-libgcc-file-name 2>/dev/null | sed -e 's|^.*/lib/clang/||')
BUILTINS_RESOURCE_VER  = $(firstword $(subst /, ,$(BUILTINS_RESOURCE_PATH)))
# Same file in the build tree (what bin/clang links) and in the install root
# (what install-host must refresh) -- one shape, two prefixes.
BUILTINS_BUILD_DST     = $(if $(BUILTINS_RESOURCE_PATH),$(LLVM_BUILD)/lib/clang/$(BUILTINS_RESOURCE_PATH))
BUILTINS_ARCHIVE_DST   = $(if $(BUILTINS_RESOURCE_PATH),$(HOST_TOOLCHAIN_DIR)/lib/clang/$(BUILTINS_RESOURCE_PATH))
# compiler-rt's own tree mirrors the resource dir *below* `lib/` (no `<ver>`):
# `<build dir>/lib/<triple>/libclang_rt.builtins.a`.
BUILTINS_BUILD_REL     = $(patsubst $(BUILTINS_RESOURCE_VER)/%,%,$(BUILTINS_RESOURCE_PATH))
BUILTINS_ARCHIVE_SRC   = $(if $(BUILTINS_BUILD_REL),$(COMPILER_RT_BUILD)/$(BUILTINS_BUILD_REL))

# build-builtins (ISS-293): rebuild the compiler-rt builtins with the *current*
# build-tree clang and re-stage the archive into that clang's resource dir.
#
# Why a clean rebuild: nothing in ninja tracks the compiler *binary* as an
# input of these objects, so after a codegen change ( moved `shl`) an
# incremental `ninja` reports "no work to do" and the archive keeps the retired
# encoding -- the new qemu then decodes it as undefined and the guest dies with
# SIGILL.  `-t clean` forces the whole target set through the current compiler
# (a few seconds; 148 tiny sources).
#
# Why the staging copy: `.work/build/llvm/bin/clang` links the archive from its
# own resource dir (`-print-libgcc-file-name`), and nothing else ever refreshed
# that copy -- it is a third consumer beside the build product and the install
# root.  `make install-host` stages the same archive into the install root.
#
# Why a producer sidecar : the gate used to order mtimes (archive
# >= clang).  A deterministic relink after `touch one .td` moves clang's mtime
# without changing its bytes, so the proxy demanded a full builtins rebuild
# .  `sdd/flow/toolchain_id.py --write` records the clang/ld.lld
# **content identity** (GNU build-id) + the archive sha256 next to the build
# product; `check-builtins-freshness` compares identity, not time.
#
# It depends on build-mc + build-lld so `make -j install-host` cannot run the
# rebuild before the compiler/linker exist (the recipe probes would fail); with
# the tree already built those prerequisites are no-ops.  build-lld is here, not
# only in install-host's list, because -jN would otherwise start builtins
# concurrently with lld and hit "ld.lld not found" on a cold tree (ISS-513).
_locked-build-builtins: check-manifest build-mc build-lld
	@$(call component-enabled,llvm-project) || { \
	  echo "build-builtins: component 'llvm-project' is not enabled / commit pending (its [[component]] entry); refusing to fake success"; \
	  exit 1; \
	}
	@test -f $(LLVM_BUILD)/bin/clang || { echo "build-builtins: ERROR: $(LLVM_BUILD)/bin/clang not found -- run 'make build-mc' first"; exit 1; }
	@test -f $(LLVM_BUILD)/bin/ld.lld || { echo "build-builtins: ERROR: $(LLVM_BUILD)/bin/ld.lld not found -- run 'make build-lld' first (the producer sidecar records clang and ld.lld content identity)"; exit 1; }
	@test -f $(COMPILER_RT_BUILD)/build.ninja || { echo "build-builtins: ERROR: no configured compiler-rt build tree at $(COMPILER_RT_BUILD) -- configure it once first"; exit 1; }
	@test -n "$(BUILTINS_BUILD_DST)" || { echo "build-builtins: ERROR: cannot resolve the builtins path from '$(LLVM_BUILD)/bin/clang --target=dadao-unknown-elf -rtlib=compiler-rt -print-libgcc-file-name'"; exit 1; }
	@if [ -f $(BUILTINS_ARCHIVE_SRC) ] && $(PYTHON) sdd/flow/check_builtins_freshness.py --build-dir $(COMPILER_RT_BUILD) >/dev/null 2>&1; then \
	  echo "build-builtins: up to date (content identity unchanged; skipping rebuild)"; \
	else \
	  ninja -C $(COMPILER_RT_BUILD) -t clean || exit 1; \
	  ninja -j$(JOBS) -C $(COMPILER_RT_BUILD) builtins || exit 1; \
	  mkdir -p $(dir $(BUILTINS_BUILD_DST)) || exit 1; \
	  $(call atomic-install,$(BUILTINS_ARCHIVE_SRC),$(BUILTINS_BUILD_DST)) || exit 1; \
	  $(PYTHON) sdd/flow/toolchain_id.py --write $(COMPILER_RT_BUILD)/.dadao-builtins-toolchain --tool-dir $(LLVM_BUILD)/bin --archive $(BUILTINS_ARCHIVE_SRC) || exit 1; \
	fi
	@test -f $(BUILTINS_ARCHIVE_SRC) || { echo "build-builtins: ERROR: archive not produced at $(BUILTINS_ARCHIVE_SRC)"; exit 1; }
	@echo "build-builtins: PASS"

# clang++ : the C++ driver is the *same binary* as the C driver
# (upstream bin/clang++ is itself a symlink to clang-NN), so install it as a
# relative symlink to the already-installed `clang` — mirroring the ld.lld -> lld
# precedent.  Deliberately NOT added to $(HOST_LLVM_TOOLS): the clang binary
# is ~4 GB, so atomic-install would copy it a second time.  Being relative and
# resolving to the installed `clang`, it is zero-copy and same-source/same-commit.
# Same reasoning for llvm-readelf : upstream builds it as a symlink
# to llvm-readobj, so it must not be copied as a 319 MB standalone file.
# All three aliases are enumerated in $(HOST_LLVM_TOOL_SYMLINKS) (one variable,
# consumed by the recipe below and by sdd/flow/check_install_tools.py).
# Module run : check-module exports DADAO_MODULE_INSTALL_ROOT =
# the private install root it already prepared with install-host-private.  Then
# install-host must NOT run its build-* prerequisites (they write the shared
# build trees) and has nothing left to install.  The value must name the
# resolved install root, so a stray export cannot skip a real install; a module
# run always checks the private tools exist before it starts (`check_module.py`).
ifneq ($(strip $(DADAO_MODULE_INSTALL_ROOT)),)
ifneq ($(abspath $(DADAO_MODULE_INSTALL_ROOT)),$(abspath $(SDK_DIR)))
$(error DADAO_MODULE_INSTALL_ROOT=$(DADAO_MODULE_INSTALL_ROOT) does not match the resolved install root $(SDK_DIR); refusing to skip install-host)
endif
endif

ifeq ($(strip $(DADAO_MODULE_INSTALL_ROOT)),)
_locked-install-host: install-cfx-aliases build-mc build-lld build-qemu build-builtins
	@mkdir -p $(HOST_TOOLCHAIN_BIN) $(HOST_TOOLS_BIN)
	@for t in $(HOST_LLVM_TOOLS); do \
	  $(call atomic-install,$(LLVM_BUILD)/bin/$$t,$(HOST_TOOLCHAIN_BIN)/$$t) || exit 1; \
	done
	@$(call atomic-install,$(LLVM_BUILD)/bin/lld,$(HOST_TOOLCHAIN_BIN)/lld)
	@for s in $(HOST_LLVM_TOOL_SYMLINKS); do \
	  tgt=$${s#*:}; link=$${s%%:*}; \
	  if [ "$$(readlink $(HOST_TOOLCHAIN_BIN)/$$link 2>/dev/null)" = "$$tgt" ]; then \
	    :; \
	  else \
	    ln -sfn $$tgt $(HOST_TOOLCHAIN_BIN)/$$link || exit 1; \
	  fi; \
	done
	@$(call atomic-install,$(LLVM_BUILD)/bin/lli,$(HOST_TOOLS_BIN)/lli)
	@$(call atomic-install,$(QEMU_BUILD)/qemu-system-dadao,$(HOST_TOOLCHAIN_BIN)/qemu-system-dadao)
	@$(call atomic-install,$(QEMU_BUILD)/qemu-dadao,$(HOST_TOOLCHAIN_BIN)/qemu-dadao)
	@mkdir -p $(HOST_LIT_DIR)
	@$(call atomic-install-dir,$(LLVM_SRC)/utils/lit/lit,$(HOST_LIT_DIR)/lit)
	@printf '%s\n' '#!/usr/bin/env python3' '# DADAO install-root lit launcher: the lit package is installed in ../share/lit' 'import os' 'import sys' '' '_prefix = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))' 'sys.path.insert(0, os.path.join(_prefix, "share", "lit"))' '' 'from lit.main import main' '' 'if __name__ == "__main__":' '    main()' | $(PYTHON) sdd/flow/install_stage.py stdin $(HOST_TOOLCHAIN_BIN)/llvm-lit --mode 755
	@test -n "$(CLANG_RESOURCE_VER)" || { echo "install-host: ERROR: clang resource version not found under $(LLVM_BUILD)/lib/clang (clang not built? run 'make build-mc')"; exit 1; }
	@test -d $(CLANG_HEADERS_SRC) || { echo "install-host: ERROR: clang builtin headers not found at $(CLANG_HEADERS_SRC) — build tree incomplete (run 'make build-mc')"; exit 1; }
	@mkdir -p $(CLANG_RESOURCE_DIR)
	@$(call atomic-install-dir,$(CLANG_HEADERS_SRC),$(CLANG_RESOURCE_DIR)/include)
	@test -f $(BUILTINS_ARCHIVE_SRC) || { echo "install-host: ERROR: compiler-rt builtins archive not found under $(COMPILER_RT_BUILD)/lib/ — build the compiler-rt standalone 'builtins' target first "; exit 1; }
	@case "$(BUILTINS_BUILD_REL)" in lib/*) ;; *) echo "install-host: ERROR: cannot resolve the builtins install path from '$(LLVM_BUILD)/bin/clang --target=dadao-unknown-elf -rtlib=compiler-rt -print-libgcc-file-name' (got '$(BUILTINS_RESOURCE_PATH)')"; exit 1 ;; esac
	@mkdir -p $(dir $(BUILTINS_ARCHIVE_DST))
	@$(call atomic-install,$(BUILTINS_ARCHIVE_SRC),$(BUILTINS_ARCHIVE_DST))
	@$(PYTHON) sdd/flow/check_install_tools.py
	@$(PYTHON) toolchain/tools/llvm/check_cfx_alias_install.py
	@mkdir -p $(TARGET_SYSROOT_DIR)/include $(TARGET_SYSROOT_DIR)/lib $(PICOLIBC_SYSROOT_DIR)/include $(PICOLIBC_SYSROOT_DIR)/lib
	@printf '%s\n' '# DADAO musl target sysroot (dadao-linux-musl)' '' 'Layout per ADR-0016 D5 (.tao/adr/adr-0016-dadao-install-layout.md):' '' '- include/ — musl headers (the compiler input is the source tree)' '- lib/     — musl libraries (libc.a, crt1.o, libc.so, libc_pic.a, ld-musl-dadao.so.1)' '' 'Consumers resolve this path from userland/.manifests.toml [install_dirs] via' 'sdd/flow/paths.py (target_sysroot_dir()), never hardcode it.' | $(PYTHON) sdd/flow/install_stage.py stdin $(TARGET_SYSROOT_DIR)/README.md --mode 644
	@printf '%s\n' '# DADAO picolibc target sysroot (dadao-unknown-elf)' '' 'Layout per ADR-0016 D5 (.tao/adr/adr-0016-dadao-install-layout.md):' '' '- include/ — picolibc headers' '- lib/     — picolibc libraries (libc.a, crt0*.o, picolibc*.ld, libsemihost.a)' '' "Installed by 'make build-picolibc'. Consumers resolve this path from" 'userland/.manifests.toml [install_dirs] via sdd/flow/paths.py' '(picolibc_sysroot_dir()), never hardcode it.' | $(PYTHON) sdd/flow/install_stage.py stdin $(PICOLIBC_SYSROOT_DIR)/README.md --mode 644
	@echo "install-host: PASS"
else
_locked-install-host:
	@echo "install-host: skipped — private install root $(SDK_DIR) was prepared by install-host-private (module run)"
endif

# install-cfx-aliases : stage the data-only cfx alias table into the
# build tree and the install root.  Deliberately **only copies** -- after an
# alias rename/renumber this is the whole update (no build-mc, no relink); the
# next llvm-mc/llvm-objdump run picks the new names up.  (`install-cfx-aliases`
# itself is the gate-locked wrapper; this is its body.)
_locked-install-cfx-aliases:
	@test -f $(CFX_ALIAS_TABLE_SRC) || { echo "install-cfx-aliases: ERROR: missing $(CFX_ALIAS_TABLE_SRC) -- regenerate with 'python3 toolchain/tools/llvm/gen_cfx_alias_table.py'"; exit 1; }
	@mkdir -p $(dir $(CFX_ALIAS_TABLE_BUILD)) $(dir $(CFX_ALIAS_TABLE_INSTALL))
	@$(call atomic-install,$(CFX_ALIAS_TABLE_SRC),$(CFX_ALIAS_TABLE_BUILD))
	@$(call atomic-install,$(CFX_ALIAS_TABLE_SRC),$(CFX_ALIAS_TABLE_INSTALL))
	@echo "install-cfx-aliases: PASS"

# ── 私有安装根 + 模块级门控  ───────────────────────────────────
# 一个任务只测一个组件时，门控必须读**它自己的**源码/构建树/安装根：既有消费者
# 全是单绝对路径（$(HOST_TOOLCHAIN_BIN)/llvm-mc），所以私有安装根做成共享根的
# symlink 镜像（未拥有的条目 ln -s 回共享根，拥有的产物真实落盘），不改任何消费者。
#
# install-host-private：装指定组件到 .work/private/<id>/install；**不进**
# $(GATE_LOCKED_TARGETS)（不拿共享 gate.lock；只读共享根、只写私有根）。共享根写
# 守卫在 sdd/flow/private_install.py（目标是共享根且 DADAO_SHARED_INSTALL_OWNER
# 为空 ⇒ rc=2，同  的 token 风格）。
# check-module：解析私有源/构建/安装根 + 私有 gate.lock，按数据映射
# sdd/flow/module_gates.toml 跑该组件门控；映射里每个 target 必须真实存在
# （check-module-gates 机械校验，缺失 rc=2）。
COMPONENT ?=
TASK_ID   ?=
_private_usage = { echo "usage: make $@ COMPONENT=<llvm|qemu|gem5> TASK_ID=<id>  (chipyard is refused: run idl_four_way.py --platforms chipyard)"; exit 2; }
# gem5: empty = private_install derives the task's own tree; pass a value only
# when the caller overrides the shared defaults, so the shared binaries are
# never staged silently as this task's "owned" guards.
_private_gem5_src   = $(if $(filter .work/source,$(DADAO_SOURCE_ROOT)),,$(GEM5_SRC))
_private_gem5_build = $(if $(filter .work/build/gem5,$(GEM5_BUILD)),,$(GEM5_BUILD))

install-host-private:
	@test -n "$(COMPONENT)" || $(call _private_usage)
	@test -n "$(TASK_ID)" || $(call _private_usage)
	+@$(PYTHON) sdd/flow/private_install.py --component "$(COMPONENT)" --task-id "$(TASK_ID)" \
	  --llvm-build "$(LLVM_BUILD)" --qemu-build "$(QEMU_BUILD)" \
	  --gem5-src "$(_private_gem5_src)" --gem5-build "$(_private_gem5_build)" \
	  --llvm-tools "$(HOST_LLVM_TOOLS)" --llvm-symlinks "$(HOST_LLVM_TOOL_SYMLINKS)" \
	  --clang-ver "$(CLANG_RESOURCE_VER)" --clang-headers "$(CLANG_HEADERS_SRC)" \
	  --builtins-src "$(BUILTINS_ARCHIVE_SRC)" --builtins-rel "$(BUILTINS_RESOURCE_PATH)" \
	  --lit-src "$(LLVM_SRC)/utils/lit/lit" --cfx-src "$(CFX_ALIAS_TABLE_SRC)"

check-module:
	@test -n "$(COMPONENT)" || $(call _private_usage)
	@test -n "$(TASK_ID)" || $(call _private_usage)
	+@$(PYTHON) sdd/flow/check_module.py run --component "$(COMPONENT)" --task-id "$(TASK_ID)"

check-module-gates:
	@$(PYTHON) sdd/flow/check_module.py validate

# build-bootrom (ADR-0020 D12): assemble and link the SEE bootrom
# firmware with the project toolchain (llvm-mc + ld.lld + tdd/ee-tiny/ sources;
# ADR-0003 / ADR-0019 / contract-elf §6.1.2), plus the sample user application
# loaded by `-kernel`.  Tools come from the install root
# (ADR-0016 D9); run `make install-host` first.  Outputs live under the SDK
# test-artifacts root (ADR-0016 D6, resolved via paths.py):
#   $(BOOTROM_DIR)/{tiny/{power,hmon}.{o,elf},tiny/bootrom_tiny.bin,
#                     }
BOOTROM_DIR = $(TEST_ARTIFACTS_DIR)/bootrom
STEP5_BOOTROM_DIR = $(BOOTROM_DIR)/step5
# : Kaiwu-Tiny fixed BootROM firmware image
# (power + hmon flat segments, 8-byte aligned, sdd/spec/Kaiwu §6.1/§6.2); the
# chipyard `wuming` resource is the same image.
TINY_BOOTROM_DIR = $(BOOTROM_DIR)/tiny
TINY_BOOTROM = $(TINY_BOOTROM_DIR)/bootrom_tiny.bin
# Kaiwu-Vast 64 KiB BootROM : supplied through the
# `bootrom-image` machine property; the reset vector is the image start.
# : two hmon fault-policy variants from the same hmon_vast.S:
#   bootrom_step5.bin      HMON_FAULT_POLICY=0 (resume: arch / check-arch*)
#   bootrom_step5_inst.bin HMON_FAULT_POLICY=1 (exit: inst harness observes
#                          the machine-fault exit code instead of 0xB7)
# Vast 的两份 BootROM 仍由 `build-bootrom` 产出（其他工具/手册引用），但 **check-inst
# 退役后 Makefile 不再直接消费**（原 `VAST_BOOTROM`/`VAST_BOOTROM_INST` 变量随之删除）。
_locked-build-bootrom:
	@test -x $(LLVM_MC_BIN) || { echo "build-bootrom: ERROR: $(LLVM_MC_BIN) not found — run 'make install-host' first"; exit 1; }
	@test -x $(LLD_BIN) || { echo "build-bootrom: ERROR: $(LLD_BIN) not found — run 'make install-host' first"; exit 1; }
	@test -x $(LLVM_OBJCOPY_BIN) || { echo "build-bootrom: ERROR: $(LLVM_OBJCOPY_BIN) not found — run 'make install-host' first"; exit 1; }
	@test -x $(LLVM_NM_BIN) || { echo "build-bootrom: ERROR: $(LLVM_NM_BIN) not found — run 'make install-host' first"; exit 1; }
	@mkdir -p $(BOOTROM_DIR) $(STEP5_BOOTROM_DIR) $(TINY_BOOTROM_DIR)
	@# flat power+hmon(+smon) images, 8-byte aligned, no
	@# index table.  The builder computes the segment offsets/sizes and
	@# injects them into the firmware with --defsym (sdd/spec/Kaiwu §6.1).
	$(PYTHON) firmware/build/build_tiny_bootrom.py \
	  --out-dir $(TINY_BOOTROM_DIR) \
	  --power-src firmware/tiny/cfx_power_tiny.S \
	  --power-lds firmware/tiny/cfx_power_tiny.lds \
	  --hmon-src firmware/tiny/cfx_hmon_tiny.S \
	  --hmon-lds firmware/tiny/cfx_hmon_tiny.lds \
	  --llvm-mc $(LLVM_MC_BIN) --ld-lld $(LLD_BIN) \
	  --llvm-objcopy $(LLVM_OBJCOPY_BIN) --llvm-nm $(LLVM_NM_BIN) \
	  --hex-out $(TINY_BOOTROM_DIR)/bootrom.tiny.hex
	$(PYTHON) firmware/build/build_step5_bootrom.py \
	  --out-dir $(STEP5_BOOTROM_DIR) \
	  --power-src firmware/vast/power_vast.S --power-lds firmware/vast/power_vast.lds \
	  --hmon-src firmware/vast/hmon_vast.S --hmon-lds firmware/vast/hmon_vast.lds \
	  --smon-src firmware/vast/smon_vast.S --smon-lds firmware/vast/smon_vast.lds \
	  --llvm-mc $(LLVM_MC_BIN) --ld-lld $(LLD_BIN) \
	  --llvm-objcopy $(LLVM_OBJCOPY_BIN) --llvm-nm $(LLVM_NM_BIN)
	$(PYTHON) firmware/build/build_step5_bootrom.py \
	  --out-dir $(STEP5_BOOTROM_DIR) \
	  --power-src firmware/vast/power_vast.S --power-lds firmware/vast/power_vast.lds \
	  --hmon-src firmware/vast/hmon_vast.S --hmon-lds firmware/vast/hmon_vast.lds \
	  --smon-src firmware/vast/smon_vast.S --smon-lds firmware/vast/smon_vast.lds \
	  --llvm-mc $(LLVM_MC_BIN) --ld-lld $(LLD_BIN) \
	  --llvm-objcopy $(LLVM_OBJCOPY_BIN) --llvm-nm $(LLVM_NM_BIN) \
	  --hmon-defsym HMON_FAULT_POLICY=1 \
	  --out-name bootrom_step5_inst.bin
	$(PYTHON) firmware/build/build_step5_bootrom.py \
	  --compare $(STEP5_BOOTROM_DIR)/bootrom_step5.bin \
	            $(STEP5_BOOTROM_DIR)/bootrom_step5_inst.bin
	@# Vast image for the chipyard RTL harness (power RTL
	@# body also copies smon; hmon is the shared Tiny save-and-jump handler).
	$(PYTHON) firmware/build/build_step5_bootrom.py \
	  --out-dir $(STEP5_BOOTROM_DIR) \
	  --power-src firmware/vast/power_vast.S --power-lds firmware/vast/power_vast.lds \
	  --hmon-src firmware/tiny/cfx_hmon_tiny.S --hmon-lds firmware/tiny/cfx_hmon_tiny.lds \
	  --smon-src firmware/vast/smon_vast.S --smon-lds firmware/vast/smon_vast.lds \
	  --llvm-mc $(LLVM_MC_BIN) --ld-lld $(LLD_BIN) \
	  --llvm-objcopy $(LLVM_OBJCOPY_BIN) --llvm-nm $(LLVM_NM_BIN) \
	  --power-defsym POWER_RTL_BODY=1 \
	  --out-name bootrom_vast.bin \
	  --hex-out $(STEP5_BOOTROM_DIR)/bootrom.vast.hex
	$(PYTHON) firmware/build/build_step5_bootrom.py \
	  --check-hex $(STEP5_BOOTROM_DIR)/bootrom_vast.bin \
	              $(STEP5_BOOTROM_DIR)/bootrom.vast.hex
	@# FPGA board image — same flat no-table layout, plus the
	@# hmon-window VERSION/MAILBOX release poll (`sdd/spec/Kaiwu §6.2.1`).
	$(PYTHON) firmware/build/build_step5_bootrom.py \
	  --out-dir $(STEP5_BOOTROM_DIR) \
	  --power-src firmware/vast/power_vast.S --power-lds firmware/vast/power_vast.lds \
	  --hmon-src firmware/tiny/cfx_hmon_tiny.S --hmon-lds firmware/tiny/cfx_hmon_tiny.lds \
	  --smon-src firmware/vast/smon_vast.S --smon-lds firmware/vast/smon_vast.lds \
	  --llvm-mc $(LLVM_MC_BIN) --ld-lld $(LLD_BIN) \
	  --llvm-objcopy $(LLVM_OBJCOPY_BIN) --llvm-nm $(LLVM_NM_BIN) \
	  --power-defsym POWER_RTL_BODY=1 --power-defsym POWER_FPGA_RELEASE=1 \
	  --out-name bootrom_vast_fpga.bin \
	  --hex-out $(STEP5_BOOTROM_DIR)/bootrom.vast.fpga.hex
	$(PYTHON) firmware/build/build_step5_bootrom.py \
	  --check-hex $(STEP5_BOOTROM_DIR)/bootrom_vast_fpga.bin \
	              $(STEP5_BOOTROM_DIR)/bootrom.vast.fpga.hex
	@# Linux k0 chain image (power -> hmon_k0 -> smon_k0 -> kernel); the
	@# QEMU variant has no release poll, the FPGA variant reuses the same
	@# hmon/smon sources plus the hmon-window VERSION/MAILBOX release poll.
	$(PYTHON) firmware/build/build_step5_bootrom.py \
	  --out-dir $(STEP5_BOOTROM_DIR) \
	  --power-src firmware/vast/power_vast.S --power-lds firmware/vast/power_vast.lds \
	  --hmon-src tdd/ee-vast/hmon_k0_vast.S --hmon-lds tdd/ee-vast/hmon_k0_vast.lds \
	  --smon-src tdd/ee-vast/smon_k0_vast.S --smon-lds tdd/ee-vast/smon_k0_vast.lds \
	  --llvm-mc $(LLVM_MC_BIN) --ld-lld $(LLD_BIN) \
	  --llvm-objcopy $(LLVM_OBJCOPY_BIN) --llvm-nm $(LLVM_NM_BIN) \
	  --out-name bootrom_vast_linux.bin
	$(PYTHON) firmware/build/build_step5_bootrom.py \
	  --out-dir $(STEP5_BOOTROM_DIR) \
	  --power-src firmware/vast/power_vast.S --power-lds firmware/vast/power_vast.lds \
	  --hmon-src tdd/ee-vast/hmon_k0_vast.S --hmon-lds tdd/ee-vast/hmon_k0_vast.lds \
	  --smon-src tdd/ee-vast/smon_k0_vast.S --smon-lds tdd/ee-vast/smon_k0_vast.lds \
	  --llvm-mc $(LLVM_MC_BIN) --ld-lld $(LLD_BIN) \
	  --llvm-objcopy $(LLVM_OBJCOPY_BIN) --llvm-nm $(LLVM_NM_BIN) \
	  --power-defsym POWER_FPGA_RELEASE=1 \
	  --hmon-defsym OPEN_SUPV_BLK=0 \
	  --out-name bootrom_vast_linux_fpga.bin \
	  --hex-out $(STEP5_BOOTROM_DIR)/bootrom.vast.linux.fpga.hex
	$(PYTHON) firmware/build/build_step5_bootrom.py \
	  --check-hex $(STEP5_BOOTROM_DIR)/bootrom_vast_linux_fpga.bin \
	              $(STEP5_BOOTROM_DIR)/bootrom.vast.linux.fpga.hex
	$(PYTHON) firmware/build/build_step5_bootrom.py \
	  --out-dir $(STEP5_BOOTROM_DIR) \
	  --power-src firmware/vast/power_vast.S --power-lds firmware/vast/power_vast.lds \
	  --hmon-src firmware/vast/hmon_vast.S --hmon-lds firmware/vast/hmon_vast.lds \
	  --smon-src firmware/vast/smon_vast.S --smon-lds firmware/vast/smon_vast.lds \
	  --llvm-mc $(LLVM_MC_BIN) --ld-lld $(LLD_BIN) \
	  --llvm-objcopy $(LLVM_OBJCOPY_BIN) --llvm-nm $(LLVM_NM_BIN) \
	  --self-test
	@echo "build-bootrom: PASS (outputs under $(BOOTROM_DIR))"

# build-picolibc : build the DADAO port of picolibc with Meson and
# install it into the picolibc target sysroot (headers under
# $(PICOLIBC_SYSROOT_DIR)/include, libraries under .../lib).  The cross file,
# the machine directory and the semihosting syscall stubs live in the component
# patch set (toolchain/picolibc/patches/**); run 'make fetch apply-series'
# first.  The target is idempotent (Meson reconfigure + incremental Ninja +
# install).  Requires the install-root clang (run 'make install-host' first).
_locked-build-picolibc:
	@test -x $(HOST_TOOLCHAIN_BIN)/clang || { echo "build-picolibc: ERROR: $(HOST_TOOLCHAIN_BIN)/clang not found — run 'make install-host' first"; exit 1; }
	@$(call guard_private_source_root,build-picolibc)$(PYTHON) toolchain/tools/infra/build_picolibc.py --jobs $(JOBS)

# test-picolibc-smoke : minimal end-to-end check — a printf("hi")
# program is compiled against the installed picolibc, linked with the project
# crt0/linker script and run under QEMU via semihosting; the guest must print
# "hi" and exit 0.  Needs 'make build-picolibc' + 'make install-host' first.
_locked-test-picolibc-smoke: build-picolibc build-bootrom
	@DADAO_TEST_PROFILE=tiny $(PYTHON) toolchain/tools/infra/test_picolibc_smoke.py

# check-picolibc-tests (L2): the picolibc upstream self-test
# representative set — one test per Meson suite, mechanically derived by the
# harness (no hand-picked list).  The harness configures the picolibc Meson test
# build (for the authoritative test inventory), then compiles/links/runs each
# test under qemu-system-dadao -machine kaiwu-tiny + semihosting.  Fails if any
# representative reports a genuine test failure (fail=0); backend/library gaps
# are reported separately as `blocked`, never as silent skips.
_locked-check-picolibc-tests: build-picolibc build-bootrom
	@DADAO_TEST_PROFILE=tiny $(PYTHON) tdd/ee-tiny/run_picolibc_tests_tiny.py --stage fast --jobs $(TEST_JOBS)

# check-picolibc-tests-full : the full picolibc self-test set
# (opt-in; L3-like — hundreds of compile/link/QEMU runs, several minutes).
_locked-check-picolibc-tests-full: build-picolibc build-bootrom
	@DADAO_TEST_PROFILE=tiny $(PYTHON) tdd/ee-tiny/run_picolibc_tests_tiny.py --stage full --jobs $(TEST_JOBS)

# ── tset smoke（L2）──────────────────────────────────────────
# 三个 user-mode 上游套件驱动已迁 `tdd/ee-user/`（旧 `tdd/tools/tset/` 路径
# 已删除；`tdd/tools/run_*.py` 仍留薄 wrapper，命令行等价）；代表集由
# `run_{libc_test,llvm_ts}_smoke.py` **机械派生**
# （libc-test: 每顶层语料类别取源码最小用例；llvm-ts: 每棵树取源码最小用例；
# embench: 全量 benchmark，任务口径 ~1 min），计数现场统计、不写死。
# 运行目录/三件套仍按 `sdd/process/Process-08`（`<test-artifacts>/<suite>-user/...`）。
# JSON 落 `$(TSET_GATE_JSON_DIR)`（易失汇总，非运行目录；权威记录仍是各驱动在
# `<test-artifacts>/<suite>-user/<UTC>-.../` 下的三件套，A2 只查时间戳目录）。
TSET_GATE_JSON_DIR = .work/tests/gates

# check-tset-libc-smoke: libc-test 代表集（每顶层类别 1 例，static）。
_locked-check-tset-libc-smoke:
	@$(call guard_private_source_root,check-tset-libc-smoke)
	@mkdir -p .work/log/testcases $(TSET_GATE_JSON_DIR)
	@test -x $(HOST_TOOLCHAIN_BIN)/clang || { echo "check-tset-libc-smoke: ERROR: $(HOST_TOOLCHAIN_BIN)/clang not found — run 'make install-host'"; exit 1; }
	@test -f $(DADAO_SOURCE_ROOT)/musl/lib/libc.a || { echo "check-tset-libc-smoke: ERROR: $(DADAO_SOURCE_ROOT)/musl/lib/libc.a not found — run 'make build-musl'"; exit 1; }
	@DADAO_TEST_PROFILE=tiny $(PYTHON) tdd/ee-user/run_libc_test_smoke_user.py --link-mode static \
	    --json-out $(TSET_GATE_JSON_DIR)/check-tset-libc-smoke.json \
	    > .work/log/testcases/check-tset-libc-smoke.log 2>&1; \
	  rc=$$?; \
	  grep -E "^(check-tset-libc-smoke|  (类别数|结构断言)|结果:)" .work/log/testcases/check-tset-libc-smoke.log | tail -6; \
	  if [ $$rc -ne 0 ]; then echo "check-tset-libc-smoke: FAIL (rc=$$rc; log .work/log/testcases/check-tset-libc-smoke.log)"; exit $$rc; fi; \
	  echo "check-tset-libc-smoke: PASS"

# check-tset-llvm-smoke: llvm-test-suite 代表集（每棵树 1 例，static）。
_locked-check-tset-llvm-smoke:
	@$(call guard_private_source_root,check-tset-llvm-smoke)
	@mkdir -p .work/log/testcases $(TSET_GATE_JSON_DIR)
	@test -x $(HOST_TOOLCHAIN_BIN)/clang || { echo "check-tset-llvm-smoke: ERROR: $(HOST_TOOLCHAIN_BIN)/clang not found — run 'make install-host'"; exit 1; }
	@test -f $(DADAO_SOURCE_ROOT)/musl/lib/libc.a || { echo "check-tset-llvm-smoke: ERROR: $(DADAO_SOURCE_ROOT)/musl/lib/libc.a not found — run 'make build-musl'"; exit 1; }
	@test -d $(DADAO_SOURCE_ROOT)/llvm-test-suite || { echo "check-tset-llvm-smoke: ERROR: $(DADAO_SOURCE_ROOT)/llvm-test-suite not found — run 'make fetch'"; exit 1; }
	@DADAO_TEST_PROFILE=tiny $(PYTHON) tdd/ee-user/run_llvm_ts_smoke_user.py --link-mode static --jobs $(TEST_JOBS) \
	    --json-out $(TSET_GATE_JSON_DIR)/check-tset-llvm-smoke.json \
	    > .work/log/testcases/check-tset-llvm-smoke.log 2>&1; \
	  rc=$$?; \
	  grep -E "^(check-tset-llvm-smoke|  (树数|结构断言)|结果:)" .work/log/testcases/check-tset-llvm-smoke.log | tail -6; \
	  if [ $$rc -ne 0 ]; then echo "check-tset-llvm-smoke: FAIL (rc=$$rc; log .work/log/testcases/check-tset-llvm-smoke.log)"; exit $$rc; fi; \
	  echo "check-tset-llvm-smoke: PASS"

# check-tset-embench-smoke: Embench-IoT 全量 benchmark（默认 -O0/-O2，static）。
_locked-check-tset-embench-smoke:
	@$(call guard_private_source_root,check-tset-embench-smoke)
	@mkdir -p .work/log/testcases $(TSET_GATE_JSON_DIR)
	@test -x $(HOST_TOOLCHAIN_BIN)/clang || { echo "check-tset-embench-smoke: ERROR: $(HOST_TOOLCHAIN_BIN)/clang not found — run 'make install-host'"; exit 1; }
	@test -f $(DADAO_SOURCE_ROOT)/musl/lib/libc.a || { echo "check-tset-embench-smoke: ERROR: $(DADAO_SOURCE_ROOT)/musl/lib/libc.a not found — run 'make build-musl'"; exit 1; }
	@test -d $(DADAO_SOURCE_ROOT)/embench-iot || { echo "check-tset-embench-smoke: ERROR: $(DADAO_SOURCE_ROOT)/embench-iot not found — run 'make fetch'"; exit 1; }
	@DADAO_TEST_PROFILE=tiny $(PYTHON) tdd/ee-user/run_embench_user.py --link-mode static \
	    --json-out $(TSET_GATE_JSON_DIR)/check-tset-embench-smoke.json \
	    > .work/log/testcases/check-tset-embench-smoke.log 2>&1; \
	  rc=$$?; \
	  tail -3 .work/log/testcases/check-tset-embench-smoke.log; \
	  if [ $$rc -ne 0 ]; then echo "check-tset-embench-smoke: FAIL (rc=$$rc; log .work/log/testcases/check-tset-embench-smoke.log)"; exit $$rc; fi; \
	  echo "check-tset-embench-smoke: PASS"

# ── tset full（回归运行成员，P6）────────────────────────────────────
# 「full」= 该套件的**全部可枚举用例 × 两种链接档**（static / dynamic），**只在**
# `make longrace` 里跑；不进 L2/L3（否则每次 check-full 变成回归运行）。
# 三个驱动的 `--link-mode` 口径：libc-test / embench 只接受 static|dynamic，llvm-ts
# 另有 both —— 这里**逐档各跑一次**，三套件同一口径（日志、rc 逐档记录）。
TSET_FULL_MODES ?= static dynamic

_locked-check-tset-libc-full:
	@$(call guard_private_source_root,check-tset-libc-full)
	@test -n "$(TSET_FULL_MODES)" || { echo "check-tset-libc-full: ERROR: TSET_FULL_MODES 为空（禁 vacuous 绿）"; exit 1; }
	@mkdir -p .work/log/testcases $(TSET_GATE_JSON_DIR)
	@test -x $(HOST_TOOLCHAIN_BIN)/clang || { echo "check-tset-libc-full: ERROR: $(HOST_TOOLCHAIN_BIN)/clang not found — run 'make install-host'"; exit 1; }
	@test -f $(DADAO_SOURCE_ROOT)/musl/lib/libc.a || { echo "check-tset-libc-full: ERROR: $(DADAO_SOURCE_ROOT)/musl/lib/libc.a not found — run 'make build-musl'"; exit 1; }
	@fail=0; for m in $(TSET_FULL_MODES); do \
	  echo "check-tset-libc-full: [$$m] full suite"; \
	  $(PYTHON) tdd/ee-user/run_libc_test_user.py --link-mode $$m \
	    --json-out $(TSET_GATE_JSON_DIR)/check-tset-libc-full-$$m.json \
	    > .work/log/testcases/check-tset-libc-full-$$m.log 2>&1; \
	  rc=$$?; tail -3 .work/log/testcases/check-tset-libc-full-$$m.log; \
	  if [ $$rc -ne 0 ]; then echo "check-tset-libc-full: FAIL ($$m rc=$$rc)"; fail=1; fi; \
	done; if [ $$fail -ne 0 ]; then exit 1; fi; echo "check-tset-libc-full: PASS"

_locked-check-tset-llvm-full:
	@$(call guard_private_source_root,check-tset-llvm-full)
	@test -n "$(TSET_FULL_MODES)" || { echo "check-tset-llvm-full: ERROR: TSET_FULL_MODES 为空（禁 vacuous 绿）"; exit 1; }
	@mkdir -p .work/log/testcases $(TSET_GATE_JSON_DIR)
	@test -x $(HOST_TOOLCHAIN_BIN)/clang || { echo "check-tset-llvm-full: ERROR: $(HOST_TOOLCHAIN_BIN)/clang not found — run 'make install-host'"; exit 1; }
	@test -f $(DADAO_SOURCE_ROOT)/musl/lib/libc.a || { echo "check-tset-llvm-full: ERROR: $(DADAO_SOURCE_ROOT)/musl/lib/libc.a not found — run 'make build-musl'"; exit 1; }
	@test -d $(DADAO_SOURCE_ROOT)/llvm-test-suite || { echo "check-tset-llvm-full: ERROR: $(DADAO_SOURCE_ROOT)/llvm-test-suite not found — run 'make fetch'"; exit 1; }
	@fail=0; for m in $(TSET_FULL_MODES); do \
	  echo "check-tset-llvm-full: [$$m] full suite"; \
	  $(PYTHON) tdd/ee-user/run_llvm_ts_user.py --link-mode $$m --jobs $(TEST_JOBS) \
	    --json-out $(TSET_GATE_JSON_DIR)/check-tset-llvm-full-$$m.json \
	    > .work/log/testcases/check-tset-llvm-full-$$m.log 2>&1; \
	  rc=$$?; tail -3 .work/log/testcases/check-tset-llvm-full-$$m.log; \
	  if [ $$rc -ne 0 ]; then echo "check-tset-llvm-full: FAIL ($$m rc=$$rc)"; fail=1; fi; \
	done; if [ $$fail -ne 0 ]; then exit 1; fi; echo "check-tset-llvm-full: PASS"

_locked-check-tset-embench-full:
	@$(call guard_private_source_root,check-tset-embench-full)
	@test -n "$(TSET_FULL_MODES)" || { echo "check-tset-embench-full: ERROR: TSET_FULL_MODES 为空（禁 vacuous 绿）"; exit 1; }
	@mkdir -p .work/log/testcases $(TSET_GATE_JSON_DIR)
	@test -x $(HOST_TOOLCHAIN_BIN)/clang || { echo "check-tset-embench-full: ERROR: $(HOST_TOOLCHAIN_BIN)/clang not found — run 'make install-host'"; exit 1; }
	@test -f $(DADAO_SOURCE_ROOT)/musl/lib/libc.a || { echo "check-tset-embench-full: ERROR: $(DADAO_SOURCE_ROOT)/musl/lib/libc.a not found — run 'make build-musl'"; exit 1; }
	@test -d $(DADAO_SOURCE_ROOT)/embench-iot || { echo "check-tset-embench-full: ERROR: $(DADAO_SOURCE_ROOT)/embench-iot not found — run 'make fetch'"; exit 1; }
	@fail=0; for m in $(TSET_FULL_MODES); do \
	  echo "check-tset-embench-full: [$$m] full suite"; \
	  $(PYTHON) tdd/ee-user/run_embench_user.py --link-mode $$m \
	    --json-out $(TSET_GATE_JSON_DIR)/check-tset-embench-full-$$m.json \
	    > .work/log/testcases/check-tset-embench-full-$$m.log 2>&1; \
	  rc=$$?; tail -3 .work/log/testcases/check-tset-embench-full-$$m.log; \
	  if [ $$rc -ne 0 ]; then echo "check-tset-embench-full: FAIL ($$m rc=$$rc)"; fail=1; fi; \
	done; if [ $$fail -ne 0 ]; then exit 1; fi; echo "check-tset-embench-full: PASS"

# build-musl : configure and build the static musl libc for
# dadao-unknown-elf inside .work/source/musl (the DADAO port lives as a
# tree-shaped patch set, toolchain/musl/patches/**; run 'make fetch
# apply-series' first).  P1 is the STATIC subset: --disable-shared is
# deliberate (the dynamic linker is P2, ADR-0025 D6).  Products:
# lib/libc.a + lib/crt{1,i,n}.o.  The target is idempotent (configure is
# skipped once config.mak exists and records the same mode) and, by default,
# also links and verifies a minimal static program (see
# toolchain/tools/infra/build_musl.py).  Requires the install-root clang (run
# 'make install-host' first).  Stale objects are guarded: a change in the
# toolchain binaries (clang / ld.lld stamp, obj/.dadao-toolchain-stamp) or a
# tree without a stamp runs 'make clean' before building; the decision
# ("... => 'make clean'" / "... => incremental build") is printed.  Applies to
# build-musl-shared too (same script, same in-tree build directory).
_locked-build-musl:
	@test -x $(HOST_TOOLCHAIN_BIN)/clang || { echo "build-musl: ERROR: $(HOST_TOOLCHAIN_BIN)/clang not found — run 'make install-host' first"; exit 1; }
	@$(call guard_private_source_root,build-musl)$(PYTHON) toolchain/tools/infra/build_musl.py --jobs $(JOBS)

# build-musl-shared ( stage A1): the SHARED/PIC counterpart -- same
# source tree, configured *without* --disable-shared so musl links lib/libc.so
# from -fPIC objects, with -Wl,--hash-style=gnu and -Wl,-soname,libc.so pinning
# the dynamic-section shape (contract-dynlink.md §5 rulings 6/7, §6.1).  Checks
# libc.so is ET_DYN/big-endian with DT_SONAME + DT_GNU_HASH and without
# DT_HASH/DT_RELR/version sections, then installs libc.so plus the
# ld-musl-dadao.so.1 -> libc.so symlink into the target sysroot lib dir
# (ADR-0016 D5).  The static line is checked in the same run (lib/libc.a is
# built from the same non-PIC objects), so the two modes cannot drift apart.
# Stage B1 : the same run links a dynamic EXECUTABLE with the
# interpreter passed explicitly (-dynamic-linker /lib/ld-musl-dadao.so.1,
# contract-dynlink.md §6.1 / ADR-0026 D2) and checks PT_INTERP + DT_NEEDED.
# Running/loading it is P3 (qemu-user) and is not done here.
_locked-build-musl-shared:
	@test -x $(HOST_TOOLCHAIN_BIN)/clang || { echo "build-musl-shared: ERROR: $(HOST_TOOLCHAIN_BIN)/clang not found — run 'make install-host' first"; exit 1; }
	@$(call guard_private_source_root,build-musl-shared)$(PYTHON) toolchain/tools/infra/build_musl.py --jobs $(JOBS) --shared

# ── Linux 内核（目标名与脚本路径由  一次声明）─────────────────
# 本块只声明目标，脚本随各任务落地（..006 / m14-infra-00x）；以后
# 加目标才改这里。路径解析唯一来源 = kernel/tools/linux/paths.py（脚本不得各自拼路径）。
# 写者（defconfig/vmlinux/initramfs/semihosting-smoke）与会**增量构建**的
# check-linux-k0 / check-linux-k1 / check-linux-k2 / check-linux-k5 / check-linux-k6 列入 $(GATE_LOCKED_TARGETS)
# （sdd/process/Process-07 §2）；三个只读门控（check-linux-toolchain /
# check-linux-boot-contract / check-config-pins）不占锁。
# L1/L2 成员接线：
# L1 `_locked-check` 含 check-linux-toolchain + check-linux-boot-contract +
# check-config-pins；
# L2 `_locked-check-modules` 含 check-linux-k0（K0 收口）、check-linux-k1（K1 收口）、
# check-linux-k2（K2 收口）、check-linux-k5（K5 收口）与 check-linux-k6（K6 收口）。
# check-linux-k5 的成员 = S/C/F/T/G/P/R 七组：S 用户态闭环（/init 真跑、syscall/
# errno/TLS/cg5 帧）、C clone/线程、F futex/原子（含匿名页上的 shared futex）、
# T 时钟（clocksource/clockevent/tick）、G 信号（SIGSEGV/exit/rlimit/帧往返/
# 默认动作）、P 64 KiB ABI、R 反向断言 + §4a 退役 + K3 整体退役机械断言。
# check-linux-k6 的成员 = S/C/E/R 四组：S 启动（/init -> busybox sh、横幅/提示符、
# 镜像为构建产物、伪文件系统挂载点齐全、尺寸 ≤ 生成器上限）、C 代表命令
# （echo/mkdir/cat/ls/rm + ps/mount/df，含失败臂；ps 必须列出 PID 1/sh 自身，
# 项数现场派生）、E shell 退出码、
# R 反向断言 + §4a.3 退役（K6 收口 ps 镜像面）。
# K3 收口门控随 K3 阶段整体退役（用户 2026-11-20 裁定；替代 = 本门控 + 各探针，
# 记录见 sdd/process/Process-07 §4a.2）。
# 并行度经环境变量 JOBS 传给脚本；check-linux-k0 的增量构建/apply-series 超时可用
# K0_{VMLINUX,INITRAMFS,TOOLCHAIN,BOOT_CONTRACT,SERIES}_TIMEOUT 调（`timeout` ⇒ rc 124 判 FAIL）。
# check-linux-k1 的 QEMU/构建超时用 K1_{QEMU,BUILD}_TIMEOUT 调（同上判 FAIL）。
# check-linux-k2 的 QEMU/构建/回归超时用 K2G_{QEMU,BUILD,REGRESS}_TIMEOUT 调（同上判 FAIL）。
# check-linux-k5 的 QEMU/构建超时用 K5G_{QEMU,BUILD}_TIMEOUT 调（同上判 FAIL）。
_locked-linux-defconfig:
	@JOBS=$(JOBS) $(PYTHON) kernel/tools/linux/make_defconfig.py

_locked-linux-vmlinux:
	@JOBS=$(JOBS) $(PYTHON) kernel/tools/linux/make_vmlinux.py

_locked-linux-initramfs:
	@JOBS=$(JOBS) $(PYTHON) userland/images/minifs/make_initramfs.py

# linux-shell：一条命令启动到 busybox shell（K6 交付镜像）。
# 用法：make linux-shell [LINUX_SHELL_ARGS="--build --command 'echo hi'"]
# 交互时 console 直连终端；--command 非交互喂 stdin，shell 的 `exit N` 即本目标
# 退出码。**不占 gate.lock**：它不写共享安装根，只增量构建本树 .work 产物
# （与门控并行时把 DADAO_LINUX_SOURCE/DADAO_LINUX_BUILD 指到私有树）。
linux-shell:
	@$(PYTHON) kernel/tools/linux/boot_busybox.py $(LINUX_SHELL_ARGS)

# fpga-linux-shell: explicit FPGA Linux + interactive guest /bin/sh entry.
# Runs on the controller (repo checkout): holds .dadao/board.lock locally,
# stages host/bit/program.tcl/vmlinux/initramfs to fire with scp, programs the
# bit with Vivado Lab (unless --no-program) and bridges the local terminal via
# `ssh -tt fire` into `dadao_tsi_host --semihost-interactive`.  CORE=wuming
# and CORE=wuqing share this target/script and each pin their own Vast Linux
# bit in the runner profile (explicit --bit/--expect-bit-md5 override).
# `--print-plan` prints the complete controller/scp/fire/lock commands without
# touching hardware.
CORE ?= wuming
fpga-linux-shell:
	@$(PYTHON) tdd/unit/host/fpga_linux_shell.py --core $(CORE) $(FPGA_LINUX_SHELL_ARGS)

# build-busybox：K6 的静态 musl busybox（最小 applet 集，真源
# = userland/busybox/config.min）。前置：install-host 工具链 + build-musl 的
# crt1.o/libc.a + `make fetch`/`apply_series.py --component busybox` 的源树；
# 缺任一条脚本显式报错（不静默退化）。产物 .work/build/busybox/busybox。
_locked-build-busybox:
	@$(call guard_private_source_root,build-busybox)JOBS=$(JOBS) $(PYTHON) userland/busybox/build.py --jobs $(JOBS)

_locked-check-linux-k0:
	@export DADAO_SHARED_SOURCE_OWNER=gate-sole-writer; JOBS=$(JOBS) $(PYTHON) kernel/tests/unit/linux/check_k0.py

_locked-check-linux-k1:
	@JOBS=$(JOBS) $(PYTHON) kernel/tests/unit/linux/check_k1.py

_locked-check-linux-k2:
	@JOBS=$(JOBS) $(PYTHON) kernel/tests/unit/linux/check_k2.py

_locked-check-linux-k5:
	@JOBS=$(JOBS) $(PYTHON) kernel/tests/unit/linux/check_k5.py

_locked-check-linux-k6:
	@JOBS=$(JOBS) $(PYTHON) kernel/tests/unit/linux/check_k6.py

# Interactive shell gate: reuses the K6 image build and drives the semihosting
# console through a host pty (`-chardev pty`), so it takes the gate lock too.
_locked-check-linux-k6-interactive:
	@JOBS=$(JOBS) $(PYTHON) kernel/tests/unit/linux/check_k6_interactive.py

_locked-check-linux-switch-last:
	@JOBS=$(JOBS) $(PYTHON) kernel/tests/unit/linux/k4_switch_probe.py --case S2 --no-inject

# L2 (not L1): 's RA0 end phase in the same switch image.  The
# probe expects the test-only depth-64 overflow to end the boot as RASOF.
_locked-check-linux-ra0:
	@JOBS=$(JOBS) $(PYTHON) kernel/tests/unit/linux/k4_switch_probe.py --case RA0 --no-inject

# L2 (not L1): 's initial stack top + 64 KiB MemRAS, judged on a
# K6-style image (`CONFIG_DADAO_MEMRAS_SELFTEST=y`).  It builds its own image,
# so it stays off the L1 path like the other end-to-end Linux gates.
_locked-check-linux-memras:
	@JOBS=$(JOBS) $(PYTHON) kernel/tests/unit/linux/memras_probe.py

# ── userland 端到端 ─────────────────────────────────────────────────────
# 按需模块门控（L2 候选，**不进 L1**）：同一 Buildroot target + sd.img 跑
# user 模式两引擎（qemu-dadao -L / gem5 SE --interp-dir）与 Vast 两引擎
# （boot.py 的 QEMU -M kaiwu-vast / gem5 FS），并做 manifest 逐文件对账。
# 它启动内核、跑 gem5 FS（分钟级），不满足 L1 的秒级判据，故不挂进 `check`；
# 是否并入 L2/L3 由里程碑收尾裁定（userland/tests/README.md）。
# 产物先由 `userland/images/rootfs/build.sh --kernel` 生成；本目标只读运行期产物。
# 过滤/注入用的参数经 CHECK_USERLAND_ARGS 透传（例如 --engines user-qemu）。
check-userland:
	@$(PYTHON) userland/tests/check_userland.py $(CHECK_USERLAND_ARGS)

check-linux-toolchain:
	@$(PYTHON) kernel/tests/unit/linux/check_toolchain.py

check-linux-boot-contract:
	@$(PYTHON) kernel/tests/unit/linux/check_boot_contract.py

# CONFIG_DADAO_* 钉子全集（ISS-470；F30/F41 两次复发）：每个切片脚本的模块级
# CONFIG_PINS 键集合必须 == Kconfig 真源全集，且切片由 config_pins.config_lines()
# 派生（无手写字面量），int 钉 "n" 须依赖确实不满足；Kconfig 解析不到符号 ⇒ 红
# （fail-closed）。`--self-test` 6 类注入。只读静态（不建、不跑）⇒ L1。
check-config-pins:
	@$(PYTHON) kernel/tests/unit/linux/check_config_pins.py

_locked-clean-work:
	@$(PYTHON) sdd/flow/clean_work.py

# ── 门控分层 (用户 2026-10-09 裁定，落 milestones「规划中」) ─────────
# L1 `make check`（实测 ≈1–2 min）      = 仓库完整性（静态检查）+ 组件可用性冒烟
# L2 `make check-modules`= **四引擎路径**（qemu / gem5-SE /
#   gem5-FS / chipyard）按 seed 抽样；Linux K/差分/全量在 L3；
#   总量护栏 300 s（48 jobs），超时 rc≠0（`tdd/tools/l2_run.py`）。
# L3 `make check-full`= **QEMU 全量（inst+arch）+ gem5/chipyard 按
#   seed 抽样 + check-unit-full + test-m6**，全用例按单例成本降序做加权 LPT 扇出到 8 台
#   （`tdd/tools/l3_run.py`；只在合并后 master 上跑）。`L3_SEED=<seed>` 透传
#   seed（可复现）；单例中位 > 90 s 的格归longrace（报告 `deferred-longtail`），单例硬超时
#   `min(max(60,3×中位),120)` s。
# 回归运行 `make longrace`（小时级）     = tset full×3 + 长 arch + gem5 SE×3 + gem5 FS；报告 `.dadao/tests/longrace/<date>/`
# tset：smoke 只在 L2（`check-modules`），full 只在回归运行（`longrace`）；
# L3 不直接列 tset smoke；`test-m6` 的 Embench E2E 属集成步骤（sdd/process/Process-07 §4）。
# 说明：`check-interface`/`check-code-range` 只做静态/合成 fixture 断言
# ⇒ 按 sdd/process/Process-07 §3 判据 1 归 L1（原在 L2）。FP 探针（原 rnd/minmax/fma/clmul）
# 已**全部退役**（前三个 ）⇒ L3 不再有
# inst scope 成员；FP 语义由 `07-floating-point` 的 `.S` 载体 + lit/e2e 承担。
# 「层间不重复」= 同一检查只在一层「直接」列出；触发点见 AGENTS.md「门控分层与触发点」。
# 旧名 `check-qemu-semantics`/`check-qemu-smoke`/`test-semihost`/`check-{libc-test,llvm-ts,embench}-smoke`
# 已于  删除（P6 收口）；现行名 = check-inst-asm / check-arch-smoke /
# check-tset-{libc,llvm,embench}-smoke。`check-inst`/`check-inst-smoke` 随 YAML 退役删除
# 。
# Linux：`check-linux-toolchain`（工具链矩阵声明==实测）与
# `check-linux-boot-contract`（§6.3 ↔ 契约 ↔ 投影三方一致）只读静态/探针、不跑被测语义
# ⇒ 归 L1（sdd/process/Process-07 §1.1 登记）；K0 收口 `check-linux-k0` 归 L2（见下）。
# 两条排在 `check-temp-dirs` **之前**：它们在 `$DADAO_TMP`（`check_toolchain.py`
# 默认建任务临时目录）下跑探针，先跑可让该目录 mtime 保持新鲜，避免陈旧临时
# 目录误报；`check_k0.py`（L2）另行把 DADAO_TMP 指到自己的 scratch。
_locked-check: check-manifest check-vectors check-spec-drift check-patch-tree check-index-blobs check-asm-list check-asm-list-drift check-asm-prose check-spec-codeblocks check-legality-drift check-legality-invariants check-encoding check-scope check-rule-refs check-fp-contract check-instrinfo check-opcodes-repro check-isa-coverage check-cfx-aliases check-cfx-alias-table check-cfx-vectors check-case-ledger check-tests-index check-inst-headers check-inst-macro-scope check-decodetree-repro check-qemu-forms check-dirs check-root-entries check-no-residue check-manifests-guard check-idl-sync check-idl-parse check-idl-exec-anchor check-spec-refs check-knowledge-refs check-task-number-refs check-milestone-residue check-contracts-dir check-spec-numbering check-spec-changelog check-spec-purity check-spec-cite-targets check-component-changelog check-chipyard-decode check-syscall-abi check-musl-freshness check-builtins-freshness check-milestones-fresh check-archive check-contracts-pending check-contract-relocs check-contract-spec-facts check-run-artifacts check-test-reports check-test-artifacts check-width-sizes check-components check-interface check-code-range check-runner-reap check-semihosting-timebase check-linux-toolchain check-linux-boot-contract check-config-pins check-config-stamps check-writer-guards check-gate-naming check-temp-dirs check-private-dirs
	@$(PYTHON) sdd/flow/check_issues.py
	@$(PYTHON) -m compileall -q sdd/flow
	@echo "repository checks (L1): PASS"

# L2 = 四 scope 的 **smoke** 集（收口；2026-10-27 用户裁定「L2 只保留四 scope
# smoke」⇒ FP 探针**移出** L2，只在 L3；四类探针 rnd/minmax/fma/clmul 此后已**全部退役**
# ——前三类 ）
#   inst : seed 抽样（qemu-system），全量由 L3 的 inst qemu cell 承担
#   idl  : check-idl（IDL + QEMU 两方基线；签名槽 + 退出码，``。全四方
#          `--platforms qemu,gem5,chipyard` 由节点/收口调用，不在 L2 依赖 gem5/Verilator）
#   arch : check-arch-smoke
#   unit : check-unit（= check-lit + test-codegen + test-elf + ir-lli + picolibc fast）
#   tset : check-tset-{libc,llvm,embench}-smoke
#   linux: check-linux-k0（K0 收口：vmlinux + initramfs + 矩阵 + 启动契约 + 补丁集幂等；
#         只读产物 + 增量构建，秒级）。K1/K2/K5/K6 端到端全量已在本件
#         移入 L3（`l3_run.DEFAULT_MEMBERS` 的 linux 成员），不在 L2 预算内。
# L2= **四引擎路径**（qemu / gem5-SE / gem5-FS / chipyard）按 seed
# 抽样（四条路径全部）+ QEMU unit regressions（`L2_SMOKE_TARGETS` 经既有
# smoke_phase 在四路之后执行，计入 300 s 总预算，失败 ⇒ rc≠0）。预算不够
# 只压每路条数、不减路数；总量护栏 300 s（48 jobs，超时 rc≠0）。inst/arch 的 qemu
# 全量在 L3（`check-arch` / `l3_run` 的 qemu 成员）承担，L2 这里只抽代表集。
# 报告/seed 落 `<TESTS_ROOT>/l2/<UTC>/`（seed.json 可复现）。
L2_SEED ?= 20261201
L2_BUDGET_S ?= 300
L2_SMOKE_TARGETS ?= check-qemu-regressions
_locked-check-modules:
	@$(PYTHON) tdd/tools/l2_run.py --seed "$(L2_SEED)" \
	  --budget-s $(L2_BUDGET_S) --jobs 12 \
	  --smoke-targets "$(L2_SMOKE_TARGETS)" --report-dir "$(TESTS_ROOT)/l2/$$(date -u +%Y%m%dT%H%M%SZ)"
	@echo "module checks (L2): PASS"

# L3= QEMU 全量 + gem5/chipyard 抽样 + unit/test-m6，扇出到 8 台。
#   inst/arch : 由 `l3_run.py` 的 cell 承担——qemu-system **全量**（inst 每 `.S` 一镜像、
#               arch `--level all`），gem5 FS {atomic,minor} / chipyard {Tiny,Vast}
#               按 seed 抽样（缺省每型号 inst 20 / arch 8，不得为 0）；gem5-SE / qemu-user
#               对裸机 corpus 结构性不适用（覆盖矩阵逐格写理由）。
#   arch 全量 : `check-arch` 现在真的跑 `run_arch.py --level all`（不再是 smoke+echo）。
#   unit 全量 : check-unit-full（= check-unit + check-lit-full）。
#   tset      : test-m6 的 Embench E2E 属集成步骤（不算 tset smoke 重复）。
#   分片      : 权重 LPT（核数×3/4，共 276 slots）+ **用例级分片**；节点失联/缺产物/
#               例数不符 ⇒ rc≠0；报告 `coverage.tsv` 逐格对账；seed.json 可复现。
#   触发口径  : 只在合并后 master 上跑（脏树 / HEAD≠master ⇒ 拒绝；`L3_ALLOW_NONMASTER=1`
#               仅证据/自测）。
#   整链      : test-m6（Embench E2E + ir-lli + 全量 lit；其 [1/3] 亦跑 check-lit-full）
#   报告      : 由 l3_run.py 逐 cell/成员跑并按 `scope:suite` 记 rc，落
#               `<TESTS_ROOT>/l3/<YYYYMMDDTHHMMSSZ>/`（manifest.tsv/meta.json/run.log/
#               coverage.tsv/seed.json），由里程碑层 `check-l3-report` 消费。
L3_HOSTS ?=
L3_SERIAL ?= 0
L3_ALLOW_NONMASTER ?= 0
L3_SEED ?=
_locked-check-full:
	@if [ "$(L3_SERIAL)" = "1" ]; then \
	  $(PYTHON) tdd/tools/l3_run.py --serial --root "$(TESTS_ROOT)"; \
	else \
	  $(PYTHON) tdd/tools/l3_run.py --root "$(TESTS_ROOT)" \
	    $(if $(L3_HOSTS),--hosts "$(L3_HOSTS)") \
	    $(if $(L3_SEED),--seed "$(L3_SEED)") \
	    --budget-s 1800 $(if $(filter 1,$(L3_ALLOW_NONMASTER)),--allow-nonmaster); \
	fi

# Vector schema/inventory/coverage gate . Requires the
# encoding table (sdd/data/opcodes.yaml) to exist.
check-vectors: sdd/data/opcodes.yaml
	@$(PYTHON) tdd/tools/validate_vectors.py

# 配置戳记路径归一化门控 (L1): LLVM/QEMU 戳记与 configure 源路径用
# canonical_path（realpath -m）识别真实树；同一构建树经符号链接/worktree
# 路径访问不重配，配置真变仍重配，未创建目标目录路径仍为规范值。
# `--self-test` 用 temp Makefile 副本把归一化换回 abspath，要求 FAIL。
check-config-stamps:
	@$(PYTHON) sdd/flow/check_config_stamps.py

# 门控/测试目标命名规范门控 (L1): 解析 Makefile 断言 L1 依赖全为 check-*
# 且非空无重复、顶层无 validate-* 或 *-check、test-* 仅现役白名单、旧名不回潮、
# 三个归一目标在 L1；`--self-test` 内置 good fixture + 逐类注入各达 FAIL。
# 规则见 sdd/process/Process-07「门控与测试目标命名 / 脚本落点规范」。
check-gate-naming:
	@$(PYTHON) sdd/flow/check_gate_naming.py

# spec drift check : fail-closed provenance audit for contract-*.md.
check-spec-drift:
	@$(PYTHON) sdd/tools/check_spec_drift.py

# 21-volume heading numbering gate ( 并入 L1): depth <= 4,
# `N`/`N.M`/`N.M.K` shape, per-volume uniqueness + contiguity, no orphan parent.
check-spec-numbering:
	@$(PYTHON) sdd/tools/check_numbering.py

# 21-volume appendix changelog gate ( 并入 L1): appendix
# exists and is last, version segments strictly reversed, header consistency,
# no table rows / task-ids.  Counts are recomputed live, never hardcoded.
check-spec-changelog:
	@$(PYTHON) sdd/tools/check_spec_changelog.py

# spec 纯净度门控 (L1): `sdd/spec/SimRISC-*` 只写规范内容——禁用词表
# （scope / 里程碑 / 任务号 / ADR- / ISS- / contract-*.md / .tao/ / 旧表名 / v5）
# 任一命中即红；`--self-test` 含 ≥3 类注入。
check-spec-purity:
	@$(PYTHON) sdd/tools/check_spec_purity.py

# spec_cite 目标存在性 (L1): `sdd/data/*.yaml` + `tdd/**/*.yaml` 的
# `spec_cite` 必须指向 `sdd/spec/` 中真实存在的「书 + 节」（数字节号或节标题）。
check-spec-cite-targets:
	@$(PYTHON) sdd/tools/check_spec_cite_targets.py

# SimRISC 版本归档门控 (规则见 sdd/process/Process-06 §8): 册头 ∪ 附录声明的
# 每个版本须有 `.tao/archive/SimRISC-<ver>/`（非空、含 SimRISC-00*、文件数与派生清单一致）。
# 只校验存在性与文件集，不校验内容（`-rc` 为时点快照）。派生失败 ⇒ 只查 A1/A2。
# **里程碑收尾**专项（用户 2026-10-25 裁定）：归档是只读历史快照，只在
# 发布/里程碑边界变化 ⇒ 结构与内容 sha 都**不入 L1**，挂 `check-milestone`。
check-spec-archive:
	@$(PYTHON) sdd/tools/check_spec_archive.py

# 归档**内容**校验 (里程碑收尾): 以各目录 `PROVENANCE.md` 的
# 快照提交为锚，逐文件 sha256 + 版本组合 sha256 全等；`-rc` 跳过（预发布）。
# 判据真源 = sdd/tools/gen_spec_archive.py，此处只接线、不改判据。
check-spec-archive-verify:
	@$(PYTHON) sdd/tools/gen_spec_archive.py --verify

# 组件补丁集校验 (2026-09-23): 树形补丁集断言（现 9 条），见 sdd/process/Process-01-组件补丁组织与构建编排.md。
check-patch-tree:
	@$(SOURCE_ROOT_ENV)$(PYTHON) sdd/flow/check_patch_tree.py

# new-file 补丁 index blob hash 卫生 (ISS-119): 按补丁自身内容用
# `git hash-object --stdin` 重算 new-file 补丁的 index 新 hash；失配 ⇒ FAIL。
# 修改类补丁（有 old hash）不在此检查范围内，明确跳过。
check-index-blobs:
	@$(PYTHON) sdd/flow/check_index_blobs.py

# E7 模块自检 (2026-10-03): 报告每个源树的 E1 状态（worktree 干净 + base+1）。
check-source-state:
	@$(SOURCE_ROOT_ENV)$(PYTHON) sdd/flow/check_patch_tree.py --source-state

# 组件源文件规模报告 : 仅报告（非强制），不进门控。
# 规则见 sdd/process/Process-01 §11「组件源文件规模约定」。
size-report:
	@$(PYTHON) sdd/flow/size_report.py

# 待收尾任务自查 : 报告型，列出「完成区已填 + 待验收」的漏 /complete 任务。
# 默认退出码 0，不并入 `make check` 阻断路径；--strict 时命中 >0 则失败。
check-tasks:
	@$(PYTHON) sdd/flow/check_tasks.py

# 测试运行产物与日志命名门控 (L1): A1 三个 user-mode 驱动无固定
# 默认输出（`--json-out` 必填、无 DEFAULT_LOG_DIR 回落）；A2 `.work/tests/**`
# 与 test-artifacts 根下每个 `YYYYMMDDTHHMMSSZ-*` 运行目录须有
# run.json/run.log/meta.json（meta 含 command/started_utc/toolchain 摘要）；
# A3 `.work/log/**` 新增文件名须为 `check-<name>.log` 或
# `<任务号>-<用途>.(log|json|txt)`（存量按 `.run-artifacts-epoch` +
# `.run-artifacts-baseline` 豁免；标记缺失 ⇒ SKIP 并打印）。
# 规则真源 = sdd/process/Process-08；可达 FAIL 见 `--self-test`。
check-run-artifacts:
	@$(PYTHON) tdd/tools/check_run_artifacts.py

# 测试报告目录门控 (L1)：`docs/TestReports/` 下报告须满足
# R1 无运行期绝对路径（`/tmp/**`、`/home/**`、具体 `.work/**`；规则文本里的
#    glob 形态不命中）；R2 快照（正文含 `<!-- 现场生成，勿手改 -->`）首行须为
#    该标记且至少一份快照存在（全删标记 ⇒ vacuous FAIL）；R3 文件名
#    `<M>-<主题>[-<后缀>].md`（`M` + 数字、无日期/空白）且无二级主题子目录；
# R4 册头（前 40 行）含 生成时间/数据来源/机器指纹/复现 四项。
# 规则真源 = docs/TestReports/README.md + sdd/process/Process-09「测试报告归属」；
# `--self-test` 逐条注入可达 FAIL。`README.md` 为规则册，R1/R2/R4 不检查它。
check-test-reports:
	@$(PYTHON) tdd/tools/check_test_reports.py

# 测试程序/产物落点门控 (L1; 用户 2026-12-06 20:39): 4 类驱动
# （picolibc-tests / ansibench-tiny / ansibench-user / linux-suite）的默认 work-dir
# 必须在 `<test-artifacts>`（`.dadao/tests`）下、已在 manage_tests.SCOPE_MAP 登记、
# `.dadao/tests` 顶层无未归属目录；longrace 用例 work-dir/json 不得回 `.work`。
check-test-artifacts:
	@$(PYTHON) tdd/tools/check_test_artifacts.py

# 陈旧临时目录 / 陈旧大文件 + /tmp 占用门控 (146t, L1): 扫 `/tmp/opencode`
# 与 `$TMPDIR/opencode` 的**直接子目录**，排除 `git worktree list` 的活动 worktree；
# **在用任务豁免**（目录名以任务号开头且任务书状态 ∈ 待开始/待验收/待返工）；其余
# 目录 **mtime > 2 h** ⇒ FAIL（`du` 体积前 5 大 + 陈旧总数/总体积）；根**直接子文件**
# **> 100 MiB 且 mtime > 2 h** ⇒ 列清单后 FAIL；根所在文件系统**占用 > 70%** ⇒ FAIL
# （`df` 实测、不写死）。**只报告不删除**（清理由任务收尾执行）；无 `/tmp/opencode`
# ⇒ PASS（不 vacuous 失败）。用户授权：「临时目录没有清理，这种事情不要一再发生…
# 不要靠记忆，而是靠规则」。`--self-test` 覆盖：陈旧 ⇒ FAIL / 活动 worktree 豁免 /
# 在用任务豁免 / 已验证任务 FAIL / 缺根 PASS / 占用阈值注入 / 大文件 FAIL /
# 只列前 5 大 / 只报告不删除。
# clean-stale-tmp（2026-12-01）：清理 >2h 且未被在跑任务引用的 /tmp/opencode 与
# .work/private 目录。门控只报告不删除，收尾用它（默认 dry-run，--APPLY=1 才删）。
clean-stale-tmp:
	@$(PYTHON) sdd/flow/clean_stale_tmp.py $(if $(filter 1,$(APPLY)),--apply,)

check-temp-dirs:
	@$(PYTHON) sdd/flow/check_temp_dirs.py

# 任务私有目录陈旧门控 (L1): 扫 `.work/private/` 的**直接子目录**，目录名
# 须为现行任务号 `mNN-<module>-<NNN[N]>`（允许 `-<后缀>`）；任务书 `**状态**` ∈
# 待开始/待验收/待返工 ⇒ 在用豁免（不限时龄）；其余（非任务号 / 任务号无任务书 /
# 已验证等非在用状态）**mtime > 2 h** ⇒ FAIL（`du` 体积前 5 大 + 陈旧总数/总体积）。
# **只报告不删除**（用户 2026-11-28 裁定；清理由任务收尾执行）；无 `.work/private`
# ⇒ PASS（不 vacuous 失败）。`--self-test` 覆盖：陈旧 FAIL / 在用豁免 / 已验证 FAIL /
# 未知任务号 FAIL / 非任务号 FAIL / 缺根 PASS / 阈值注入 / 只列前 5 大 / 只报告不删除。
check-private-dirs:
	@$(PYTHON) sdd/flow/check_private_dirs.py

# 共享构建树/安装根写者护栏自测 (ISS-373, L1): 临时树里跑四类（写者活跃 ⇒ 真实
# 跑批入口拒绝且不执行二进制 / 跑批中替换二进制 ⇒ FAIL / stale 可清理且不拦读方 /
# 正常路径不误伤），每类都带可控绿对照；外加接线断言（读入口仍调 guard、Makefile
# 写者表覆盖所有 build-*/install- 门控目标、make 真把写者目标展开成 writer_guard
# 命令、本目标在 L1 里）。**不写仓库跟踪状态、不碰真实 registry、不跑构建**（stub
# 二进制 + 临时状态目录；唯一副作用 = 真实入口允许放行时在 gitignored 产物根的
# `harness/` 下留临时子集文件）。规范见 sdd/process/Process-07 §2.1。
check-writer-guards:
	@$(PYTHON) sdd/flow/check_writer_guards.py

# 磁盘水位（用户 2026-11-10）：主控机与节点在**安排评测类任务前**先查磁盘，
# **> 90% 报警**（`check-disk` 对主控机；节点用 `sdd/flow/remote.py status`
# 的 `disk_use_pct`/`disk_alert` 行）。本目标**不删**任何东西。
check-disk:
	@$(PYTHON) sdd/flow/check_disk.py --path .

# ISS-464: 运行期证据按里程碑归档。默认 dry-run（只列计划）；`MILESTONE= APPLY=1`
# 才把  及更早的证据移到运行期归档根（不删除，引用材料仍有副本）。
# 构建目标的前置预检见上方 `DISK_PREFLIGHT_TARGETS`。
archive-evidence:
	@$(PYTHON) sdd/flow/archive_evidence.py $(if $(MILESTONE),--milestone $(MILESTONE),) $(if $(APPLY),--apply,)

# 用户 2026-12-03 裁定：`.work/evidence` 只保留当前在跑的里程碑（默认 早期阶段），
# 更早的到期即删（不再搬归档）。默认 dry-run（只报告，有候选时 rc=1）；
# `APPLY=1` 才真删。可选 `KEEP_MILESTONES=早期阶段` / `MAX_AGE_DAYS=7`。
# **不入** L1/L2/L3；在跑任务（活跃 worktree / 台账进行中）与 unmapped 无条件保留。
clean-evidence:
	@$(PYTHON) sdd/flow/clean_evidence.py $(if $(KEEP_MILESTONES),--keep-milestones $(KEEP_MILESTONES),) $(if $(MAX_AGE_DAYS),--max-age-days $(MAX_AGE_DAYS),) $(if $(APPLY),--apply,)

# 里程碑收尾门控 (2026-10-17, A2; 归 **L2 层 / 里程碑收尾专项**，**不入** `check-modules`):
# ⓪ SimRISC 归档：结构（`check-spec-archive`）+ 内容 sha256（`check-spec-archive-verify`）
#    ——归档只在发布/里程碑边界变化，故不入 L1（用户 2026-10-25 裁定）；
# ① 里程碑台账（自动发现 `.tao/knowledge/milestones*.md`：
#    `milestones-m20.md`/`milestones-m21.md`…；亦可 `--file` 指定）逐本须有
#    `项目里程碑 = M<n>` 断言（否则 vacuous FAIL）；
# ② 台账列出的全部任务号须在 `.tao/tasks/**`（或 `.tao/archive/**`，已完成并归档）
#    有对应任务书；台账零任务号 ⇒ vacuous FAIL（防「漏立任务」）；
#    —— **核验册（`m` 册）机制已删除**（用户 2026-11-10 经主会话转达：「可删掉核验册机制」；
#    此前 2026-11-08 已定 不建 m 册、编号 `mNN-<module>-<NNNN>` 无后缀）。
# ③ 接 `check_tasks.py --strict`（漏收尾 = 0）。
# ④ 同步异常不可屏蔽（`check-sync-nonmaskable`，用户 2026-10-26 裁定「同步异常全部不可屏蔽；
#    仅异步可屏蔽」）——扫 DADAO-12/22/23 异常原因表，异步源（IPI/TIMER/UART*/…）之外出现「可」即红。
# ⑤ 回归运行**不阻断收口**（用户 2026-11-06 裁定 A）：回归运行 = 观测，成员/期望/known-fail
#    随演进随时调整；`check-longrace-report` 保留为**按需诊断**（`make check-longrace-report`，
#    判据与 `--self-test` 不变），**不列入本目标依赖**。
# ⑥ L3 报告存在性/结构/四 scope 覆盖/结果（`check-l3-report`）——没跑
#    L3 即红（`.dadao/tests/l3/<UTC>/` 三件套 + 四 scope + 全 rc=0 + exit marker 一致）。
# 不并入 L1 的理由：收尾专项依赖归档 / L3 报告等收口产物（日常不存在）⇒ 必然红，
# 日常 L1 不应常态红。
check-milestone: check-spec-archive check-spec-archive-verify check-sync-nonmaskable check-l3-report
	@$(PYTHON) sdd/flow/check_milestone_tasks.py
	@$(PYTHON) sdd/flow/check_tasks.py --strict
	@echo "check-milestone: PASS (归档结构 + 内容 sha + 同步不可屏蔽 + L3 报告 + 台账任务号存在 + 漏收尾 = 0)"

# 同步异常不可屏蔽 (里程碑层): 扫 DADAO-12/22/23 异常原因表的「是否可屏蔽」列，
# 只有异步源（IPI / TIMER / UART* / 占位行 …）允许「可」；`--self-test` 内置注入→FAIL→还原→PASS。
check-sync-nonmaskable:
	@$(PYTHON) sdd/tools/check_sync_nonmaskable.py

# spec 引用审计 : Check 1 引用有效性 + Check 2 无引用规范断言.
# L1 成员 : 静态引用完整性检查（改后 0 误报）。覆盖 SimRISC-/DADAO-/
# Toolchain-01/Machine-01；数值节号 (§7.2) 命中标题 `7.2 …`；模板占位 (§x/§N) 跳过。
check-spec-refs:
	@$(PYTHON) sdd/tools/check_spec_refs.py

# 被引用 `.work/**` 材料悬空门控: 扫 AGENTS.md/sdd/spec/
# .tao/knowledge/sdd/contracts/.tao/tasks 中对 `.work/**` 的引用；悬空即红。L1 成员。
# 口径 (见 AGENTS.md「文档分层与单一真源」): 占位/通配/前缀截断跳过；
# `.work/build`/`.work/source` 豁免；删除语境引用不校验；其余具体路径要求存在。
check-knowledge-refs:
	@$(PYTHON) sdd/flow/check_knowledge_refs.py

# 注释交叉引用盘查 (**报告式，不入 L1**): `hdl/**` / `tdd/**` /
# `sdd/flow/**` / `docs/**` 的数字章节引用（`§N`）会随规范换序全仓失效；本目标只打印分目录
# 统计与命中，退出 0。阶段 B 收尾用 `python3 sdd/flow/check_comment_refs.py --check`
# 按阈值返回 1。`sdd/spec/`、契约、`idl/`、ADR、任务书与 `archive/` 与规范同源或属历史事实 ⇒
# 豁免。`--self-test` 注入一处数字引用 ⇒ `--check` rc=1、删除 ⇒ rc=0（双向可达）。
# 规则见 sdd/process/Process-09 第 1 节。
check-comment-refs:
	@$(PYTHON) sdd/flow/check_comment_refs.py

# 任务号门控 (**L1 成员**): 非白名单文件不得引用任务号（审计链只在 `.tao/**`、
# 组件 `changelog.md`、根 README、历史快照/数据与流程示例；`AGENTS.md`「注释与出处」
# + `sdd/process/Process-04 §8` 封闭白名单）。扫描根覆盖 `Makefile`、`sdd/contracts`
# 与全部非白名单根；报告按扫描根给文件数/次数与样例命中，`--check` 命中即 rc=1；
# `--self-test` 现代/旧式/ISS 三种形态、各根与白名单豁免分别注入、各自可达 FAIL。
_locked-check-task-number-refs:
	@$(PYTHON) sdd/flow/check_task_number_refs.py --check

# 里程碑号/文件名残留门控 (**L1 成员**): 同样的 Process-04 §8 白名单与扫描根下，
# 非白名单不得出现独立里程碑号（`M<nn>`）、`M<nn>`/`m<nn>-`/`milestones-m<nn>`/
# `issues-m<nn>` 文件或目录名；`--check` 命中即 rc=1，`--self-test` 内容注入、
# 文件名/目录名注入、白名单与二进制豁免、缺根/空树各自可达 FAIL。
_locked-check-milestone-residue:
	@$(PYTHON) sdd/flow/check_milestone_residue.py --check

# 目录清单门控 (**L1 成员**): 按必需清单注册表
# 根 `.manifests.toml` 的 `[gate].dir_guard_roots` 逐个校验——目录的**直接子文件**（清单自身不计）== `files`
# 键、直接子目录 == `subdirs`，多一个/少一个都 FAIL；带 `sha256` 的条目逐字节校验；
# `recursive = true` 时对子目录递归套用（单向 ⊆）。`owner` 只打印。**能力并入**原「spec
# 只读册 sha256 锁」门控（spec 册新增/删除/改哈希）与原「`.tao/knowledge/` 顶层白名单」门控
# ⇒ 两者脚本与目标已删。fail-closed：注册表缺失 / 登记目录缺清单或不存在 / 游离清单 ⇒ FAIL
# （删某份清单不关闭约束）。`--self-test` 覆盖结构/集合/递归/`ignore` 等类注入（条数现场统计）。
# 规则见 sdd/process/Process-06 §5 + sdd/process/Process-07。
_locked-check-manifests-guard:
	@$(PYTHON) sdd/flow/check_manifests_guard.py

# ISA 语义渲染门控 (**L1 成员**): `idl/*.idl` 是语义源，`sdd/spec/SimRISC-*` 里的
# ```idl 块是它的渲染结果（`<!-- IDL:<id> BEGIN/END -->` 之间）。本目标重渲染并与磁盘**逐字节**
# 比对；源 id 不在 `sdd/data/opcodes.yaml`、落点缺标记/空标记/串册、块被手改 ⇒ FAIL。
# 规则见 sdd/process/Process-06 §9 + sdd/process/Process-07。
check-idl-sync:
	@$(PYTHON) idl/tools/idl_render.py --check

# IDL 子集解析门控 (**L1 成员**): `idl/tools/idl_parser.py` 用 Python 标准库把 13 个源
# （12 册 + `idl/lib/fp.idl`）解析成 AST，并按 `idl/docs/syntax-subset.md` 的口径**只实现实际用到的
# 构造**（§8 的 while/assert/sizeof/struct/bitfield/tuple/include/fetch/X[]/CSR[]/复合赋值/
# 变量作复制次数一律显式报错）。判据：① 全量解析（operation 条数与 `sdd/data/opcodes.yaml` 的
# `- id:` 独立对账）；② 每个 operation/function/enum/常量的构造签名与 `idl/data/idl_parse_fixture.json`
# 逐条一致（改 `.idl` 或改 AST 形状须显式 `--update`）；③ 拒绝集每条必须按预期报错（静默跳过 = FAIL）；
# ④ 接受集合法样例必须通过且含预期节点（防过度拒绝）。**不做语义**（求值在）。
# 规则见 sdd/process/Process-07 §1.1/§7。
check-idl-parse:
	@$(PYTHON) idl/tools/idl_parser.py --check

# IDL 执行器「依据锁」门控 (**L1 成员**): `idl/data/exec_anchor.toml` 锁住执行器
# 实现所依据的正文——`[[op]]` 逐条 operation（`# id:` 行起、至下一条之前，切分复用
# `idl_render.py`）+ `impl`（`@sem` 注册的实现函数名）+ `[[lib]]` 逐 `idl/lib/*.idl` 文件 sha256。
# 判据：集合相等（现场派生、无重复）+ 每条 sha 命中 + `impl` 在 `@sem` 注册里；sha 差异 rc=1、
# 集合/结构错 rc=2，逐条打印 id/book/expected/actual。改 `.idl`（含库文件）⇒ 必须 `--update`
# 并在评审说明实现是否跟改。纯静态、无需安装根。规则见 sdd/process/Process-07 §1.1/§7。
check-idl-exec-anchor:
	@$(PYTHON) idl/tools/idl_check_anchor.py --check

# IDL 四方差分门控 (**L2 成员**): 主清单 `idl/data/idl_exec_cases.toml`
# `[[case]]` 的镜像逐例跑 IDL + QEMU（L2 只两方：主控机不依赖 gem5/Verilator 构建），
# 判据 = 签名槽流（8 B/槽，逐槽）与退出码全等，且每方槽值再对独立 oracle
# `tdd/data/inst-signature/expected.tsv` 逐槽比对（四方一致但全错仍红）。
# 清单集合断言：主清单 == `tdd/inst/*/*.S` − `07-floating-point` − `[[pending]]`
# （现场派生，脚本内 fail-closed）。全四方（+gem5/chipyard）走 longrace 成员
# `make check-idl-full`（本文件下方；不进 L1/L2/L3）。
# 缺 QEMU 安装根/固件 ⇒ ERROR（不静默跳过）。读方护栏：登记 qemu/bootrom/llvm。
# 规则见 idl/docs/four-way.md + sdd/process/Process-07。
IDL_FOUR_WAY_LOG = .work/log/idl/check-idl.log
_locked-check-idl:
	@mkdir -p .work/log/idl
	@test -x $(QEMU_BIN) || { echo "check-idl: ERROR: $(QEMU_BIN) not found — run 'make install-host' first"; exit 1; }
	@test -f $(TINY_BOOTROM) || { echo "check-idl: ERROR: $(TINY_BOOTROM) not found — run 'make build-bootrom' first"; exit 1; }
	@$(PYTHON) idl/tools/idl_four_way.py --jobs $(TEST_JOBS) \
	    > $(IDL_FOUR_WAY_LOG) 2>&1; \
	  rc=$$?; \
	  grep -E "^(check_four_way|  \[FAIL\])" $(IDL_FOUR_WAY_LOG) || true; \
	  tail -3 $(IDL_FOUR_WAY_LOG); \
	  if [ $$rc -ne 0 ]; then echo "check-idl: FAIL (rc=$$rc)"; exit $$rc; fi; \
	  echo "check-idl: PASS"

# IDL 全四方门控 (**longrace 成员**；**不进** L1/L2/L3): 同一主清单镜像跑
# IDL + QEMU + gem5 + chipyard 四方（判据同 check-idl：签名槽流 + 退出码全等，且每方对
# `tdd/data/inst-signature/expected.tsv` 逐槽）。L2 的 `check-idl` 仍只有 IDL+QEMU
# （主控机不依赖 gem5/Verilator），gem5/RTL 侧漂移由此处常驻守。
# 缺任一引擎/固件 ⇒ rc=2（`idl_four_way.py` 打印缺项，**不静默跳过**）。
# 只读构建产物 ⇒ **不在** `GATE_LOCKED_TARGETS`、不占 `gate.lock`；日志落运行期日志目录。
IDL_FOUR_WAY_FULL_LOG = .work/log/idl/check-idl-full.log
check-idl-full:
	@mkdir -p .work/log/idl
	@$(PYTHON) idl/tools/idl_four_way.py --platforms qemu,gem5,chipyard --jobs $(TEST_JOBS) \
	    > $(IDL_FOUR_WAY_FULL_LOG) 2>&1; \
	  rc=$$?; \
	  grep -E "^(check_four_way|  \[FAIL\])" $(IDL_FOUR_WAY_FULL_LOG) || true; \
	  tail -3 $(IDL_FOUR_WAY_FULL_LOG); \
	  if [ $$rc -ne 0 ]; then echo "check-idl-full: FAIL (rc=$$rc)"; exit $$rc; fi; \
	  echo "check-idl-full: PASS"

# 契约目录顶层白名单门控 (L1 成员; 守两处): `sdd/contracts/` 顶层只允许
# `contract-*.md` / `README.md` / 子目录; `sdd/data/` 顶层只允许 `*.yaml` / `README.md` /
# 子目录（`contract-*.md` 随 Phase B 迁出作废）。白名单外文件 / 目录缺失 / vacuous 即 FAIL。
check-contracts-dir:
	@$(PYTHON) sdd/tools/check_contracts_dir.py

# 组件 changelog 形态门控 (L1 成员): `hdl/*/changelog.md` +
# `sim/*/changelog.md`（仿真器层）+ `toolchain/*/changelog.md`
# （工具链层）+ `tdd/tset/*/changelog.md`
# + `toolchain/tests/tset/*/changelog.md`（测试集补丁台账在 tset 目录）下的变更记录必须为
# 「列表式（无表格）+ 按里程碑分节」形态（体例真源 sdd/process/Process-01 §10）——① 无表格分隔行
# ② 条目 `- **<日期> …**` ③ 条目紧接 `  - 摘要：` 缩进行 ④ `## M<k>` 节序严格递增
# ⑤ 覆盖六处扫描面（glob 现场派生；空集 vacuous FAIL；两个套件根里带 `series` 的 tset
# 套件缺 changelog 即 FAIL）。**只做形态断言**，不做内容校验；计数现场统计、不写死。
# 可达 FAIL 见 `--self-test`。
# syscall 参数银行三载体一致性 (ISS-249, L1): musl __dadao_argmask / 可取消 asm 派发 /
# QEMU dadao_argmask 逐项一致 + 完整性（musl 能发出的 syscall 名全覆盖）。
# 有 .work/source 时读工作树，否则退回工具链层的补丁树（toolchain/musl/patches）
# ——新克隆也能跑。
check-syscall-abi:
	@$(PYTHON) sdd/tools/check_syscall_abi.py

# musl 产物新鲜度 (ISS-258): 安装根 libc.so 必须由当前 musl 源 + 工具链构建
# （build_musl.py 成功构建后在 obj/ 落 toolchain/source 戳记；源 digest 变即
# 强制 make clean；安装副本与构建产物逐字节一致）。工具链判据 = clang/ld.lld
# 的**内容标识**（GNU build-id，退路 sha256，mtime/size 不参与）；
# 旧 `mtime=` 格式戳记判一次 stale 并打印 `migrated`。无构建树 / 无共享产物 ⇒
# SKIP；有产物则缺戳记即 FAIL。成本 ~1.2 s（内容摘要），按 sdd/process/Process-07
# §1.1 归 L1（静态溯源，不跑被测语义）。
check-musl-freshness:
	@$(PYTHON) toolchain/tools/infra/check_musl_freshness.py

# compiler-rt builtins 归档新鲜度 (ISS-293, L1): 工具链消费的三份归档（构建树产物 /
# 构建树 clang 资源目录副本 / 安装根副本）必须同一内容，且其**生产者标识**
# （build-builtins 写的 sidecar：clang/ld.lld build-id + 归档 sha256）等于当前
# 工具链；逐成员按**内容**对 .c.o，不看 mtime。旧编码残留 → 新
# qemu 按 ILLI 打 SIGILL。`--self-test`：内容变必红 / 仅 mtime 变不假红。
check-builtins-freshness:
	@$(PYTHON) sdd/flow/check_builtins_freshness.py --build-dir $(COMPILER_RT_BUILD)

# 安装集断言 (ISS-261): 安装根须带上门控/执行器要用的工具，且每个都仍是
# 构建树同一个二进制（真值源 = 本 Makefile 的 HOST_LLVM_TOOLS + HOST_LLVM_TOOL_SYMLINKS，
# 脚本解析本文件，不另写第二份清单）。挂载点 = install-host 收尾（装完即断言），
# 亦可 `make check-install-tools` 单独调。**不入 L1**：未跑过 install-host 的新克隆
# 必然红（与 check-milestone 同类理由，层归属见 sdd/process/Process-07 §1.1）。
check-install-tools:
	@$(PYTHON) sdd/flow/check_install_tools.py

# 台账三分表门控 (L1；前身双表 139t): 分类（待开始 / 进行中 待验收+待返工 /
# 已验证）== 任务书 `**状态**` / 三表并集覆盖 / 一句改动 ≤120 字符 / 仅已验证按完成时间倒序 /
# 三表各 3 格且无状态列 / 预估时间格式 / 完成时间不带 `（登记）`；规则见 sdd/process/Process-07 §1.1。
# R1 台账一致性：`git worktree list` 检出的任务分支或**未合并**本地任务分支
# ⇒ 该任务号不得在「待开始」，须在「进行中」（册已 `已验证` 则须在「已验证」表），逐条指名。
# 台账分册：已归档台账均已合并进 `.tao/archive/<M>/` 并删除；
# 现行活册 M25、M26；**存在则校验**（一本都没有 ⇒ 本目标 vacuous，由 `check_archive`
# 承担归档校验）；新里程碑在 MILESTONES_ACTIVE 登记后自动校验；`--file` 选台账，任一红即红。
MILESTONES_ACTIVE := .tao/knowledge/milestones-m25.md .tao/knowledge/milestones-m26.md

check-milestones-fresh:
	@for f in $(MILESTONES_ACTIVE); do \
	  if [ -f "$$f" ]; then \
	    $(PYTHON) sdd/flow/check_milestones_fresh.py --file "$$f"; rc=$$?; \
	    [ $$rc -eq 0 ] || exit $$rc; \
	  else \
	    echo "check-milestones-fresh: $$f 不存在 ⇒ 跳过（只校验存在的台账）"; \
	  fi; \
	done; \
	[ -n "$(MILESTONES_ACTIVE)" ] || echo "check-milestones-fresh: 无活台账 ⇒ 跳过（只校验存在的台账）"

# 归档结构门控 (L1 成员): `.tao/archive/M<i>/` 只允许三件套 + 模块子目录，
# 每册 `**状态**` ∈ {已验证,里程碑}、`**项目里程碑**` 号 == 归档号，README §1 计数 == 目录
# 实际册数、流水 ID == t 册或 t+m 集合（+）、MEMORY/指针/终局证据节、issues 快照非空。
# 规则 = sdd/process/Process-04 §5–§8。计数现场统计、不写死。
#  归一后 = 严格默认 起 m 册统一放模块目录（根级仅三件套）。
check-archive:
	@$(PYTHON) sdd/flow/check_archive.py

check-component-changelog:
	@$(PYTHON) sdd/flow/check_component_changelog.py

# 契约「待定」指针门控 (2026-10-17, B4; L1 成员): `sdd/contracts/**` 出现
# 「待…定 / 待裁定 / TODO / TBD」类标记时，该行须同时含 `ADR-<n>` / `ISS-<n>` 指针
# （只认带编号的落点；光写「待后继 ADR 定」不算）；行内代码跨度与「」引用不计。
# 计数现场统计、不写死；可达 FAIL 见 `--self-test`。
check-contracts-pending:
	@$(PYTHON) sdd/tools/check_contracts_pending.py

# 契约重定位类型表一致门控 (2026-10-17, B5; L1 成员): `contract-elf.md §2.2` 与
# `contract-dynlink.md §4.3` 的**现行表**逐行比对（类型号 ↔ 名）；只解析两小节内的
# 表格行 ⇒ 历史注记 / 其它小节的历史表不参与（旧值可留在注记里，以现行表为准）。
# 附加自洽：表非空、号/名唯一、号 0 起密集；可达 FAIL 见 `--self-test`。
check-contract-relocs:
	@$(PYTHON) sdd/tools/check_contract_relocs.py

# 契约↔spec↔yaml 内容级事实双向比对 + 代码手抄保留集扫描。
# A 类现场派生后比对（不内置期望表）；C 类冲突只登记；spec 附录与 .tao/archive/
# .tao/tasks 历史值排除。`--self-test` 含 16 类注入；`--strict` 忽略临时豁免。
check-contract-spec-facts:
	@$(PYTHON) sdd/tools/check_contract_spec_facts.py

# cfx alias drift gate : verify sdd/contracts/contract-cfx-aliases.md is up-to-date.
# 前置自检 `cfx_allocation`：cfxha 分配派生（表达式/保留区间）的
# 合成 + 现场往返；opcodes/legality 生成器与 invariant 门控都从这里取值。
check-cfx-aliases:
	@$(PYTHON) sdd/tools/cfx_allocation.py --self-test
	@$(PYTHON) sdd/tools/check_cfx_aliases.py

# cfx alias runtime-table drift gate (L1): sdd/data/cfx-aliases.txt
# (the file llvm-mc/llvm-objdump read at run time) must equal the spec
# projection; the generator's --check names the first differing line.
check-cfx-alias-table:
	@$(PYTHON) toolchain/tools/llvm/gen_cfx_alias_table.py --check

# cfx alias table install gate (needs install-host): source table ==
# build-tree copy == install-root copy, byte for byte.  A stale/missing copy
# would silently change what the assembler accepts / the disassembler prints.
check-cfx-alias-install:
	@$(PYTHON) toolchain/tools/llvm/check_cfx_alias_install.py

# cfx MC vector independent oracle (wired into L1 by ).
check-cfx-vectors:
	@$(PYTHON) toolchain/tests/unit/llvm/lit/MC/DADAO/validate_cfx_vectors.py

# Install/product directory path guard : validates
# userland/.manifests.toml [install_dirs] and scans for symlink prefix violations.
check-dirs:
	@$(PYTHON) sdd/flow/check_dirs.py --strict-worktrees

# Repository-root entry guard : every direct entry at the repo
# root must be git-tracked or listed in root .manifests.toml [gate].repo_root_allow; a name
# containing ':' is an unconditional failure (remote `host:path` leak).
check-root-entries:
	@$(PYTHON) sdd/flow/check_root_entries.py

# ISS-389: build/install precondition -- the current task worktree must share the
# main tree's `.work`/`.dadao`; otherwise a from-zero LLVM build fills tmpfs.
.PHONY: check-worktree-links
check-worktree-links:
	@$(PYTHON) sdd/flow/check_dirs.py --require-current-links

# Residue gate : detect unexpected untracked temp files.
check-no-residue:
	@$(PYTHON) sdd/flow/check_dirs.py --residue

# 组件可用性冒烟 (L1): llc / clang --print-targets / qemu-system-dadao
# 可执行且确实认识 `dadao` 目标；不跑被测语义（那是 L2/L3）。
check-components:
	@$(PYTHON) sdd/flow/check_components.py

# 位宽 / DWARF64 探针 (L1): DADAO 是 64 位原生目标（ADR-0036 D1）——
# ① 逐条静态断言编译 sizeof(void*/long/size_t)==8、_Alignof(max_align_t)==16、
#    sizeof(long double)==16、__BIGGEST_ALIGNMENT__==16；
# ② `-g -c` 必须 rc=0（修复前 `.debug_addr` 落 4 字节字段，汇编器拒绝 48 位重定位）；
# ③ `llvm-readelf -h` Class=ELF64；所有 RELA 段 entsize=24；`.got` 项宽 = 8
#    （`.got` size == 8 × `.rela.got` 条数，条数现场统计）；
# ④ `llvm-dwarfdump --debug-info`（在**链接后**的 `-g` 产物上；`.o` 的 ABS48 重定位
#    无法被 libObject 应用 ⇒ dwarfdump rc=1）每个 CU 的 `addr_size = 0x08` 且
#    `format = DWARF64`（驱动默认 `-gdwarf64`；显式 `-gdwarf32` 由驱动报错，DADAO
#    无 32 位 DWARF 重定位通道）。逐条可达 FAIL 见 `--self-test`（假工具注入，无需构建）。
# 需要安装根（未跑 `make install-host` 时 FAIL 并给出提示）；按 sdd/process/Process-07 §1
# 归 L1（只做静态/尺寸断言，不跑被测语义）。
check-width-sizes:
	@$(PYTHON) toolchain/tools/llvm/check-width-sizes.py

# 代码跨度门控 (L2; ADR-0036 D4/D7): 读链接后 DADAO ELF 的
# `--emit-relocs` 重定位，报告每个产物的最远 REL26 边 + 余量、REL20/REL14 边、
# 全部 SHF_EXECINSTR 段的 exec_span。判据：任一 REL26 边 > 32 MiB 或
# exec_span ≥ 30 MiB ⇒ 红（阈值单一真源在 sdd/flow/check_code_range.py）。
# 目标体用合成 fixture 自检（正常绿 / 远距红 / 缺 --emit-relocs fail-closed），
# 不依赖 toolchain 重建；可达 FAIL 见脚本 `--self-test`。
check-code-range:
	@$(PYTHON) sdd/flow/check_code_range.py --self-test

# check-runner-reap (L1): runner 被外部信号杀死后不留 qemu/子进程
# 孤儿。合成驱动 + 伪 qemu，不编译、不跑被测语义；可达 FAIL 见任务证据注入。
check-runner-reap:
	@$(PYTHON) tdd/tools/check_runner_reap.py --mode helper

# Semihosting 时基判据门控 (L1): 测试代码不得把
# `SYS_ELAPSED`/`SYS_TICKFREQ`（tick 由实现定义，允许宿主时钟）与秒/超时阈值
# 比较——性能/超时判据用 guest 自有时基 `cfx_time` 或指令数（ADR-0058 D1）。
# 注释/字符串先剥掉；`--self-test` 用临时树做注入/回绿自检。
check-semihosting-timebase:
	@$(PYTHON) tdd/tools/check_semihosting_timebase.py --self-test
	@$(PYTHON) tdd/tools/check_semihosting_timebase.py

# Spec embedded assembly list consistency .
check-asm-list:
	@$(PYTHON) sdd/tools/check_asm_list_consistency.py

# Assembly-list drift gate : verify sdd/contracts/contract-asm-list.md
# is up-to-date (regenerates to a temp file, byte-diff; never overwrites).
check-asm-list-drift:
	@$(PYTHON) sdd/tools/check_asm_list_drift.py

# Assembly prose format gate : detect old-format assembly
# in prose fenced-code blocks.  --strict: exit 1 if any violation (baseline=0).
check-asm-prose:
	@$(PYTHON) sdd/tools/check_asm_prose.py --strict

# Spec prose ```simrisc code-block gate (ISS-077): every instruction
# line in sdd/spec/**/*.md must use a mnemonic
# from sdd/data/opcodes.yaml (pseudo-instructions excepted) with a valid
# operand count.
check-spec-codeblocks:
	@$(PYTHON) sdd/tools/check_spec_codeblocks.py

# lit gate : run llvm-lit on MC (早期阶段) + CodeGen (L2) + E2E.
# MC needs llvm-mc/llvm-objdump/FileCheck; CodeGen needs llc + FileCheck; E2E
# needs llvm-objcopy + qemu-system-dadao + the fixed BootROM firmware (all built
# by `make install-host` + `make build-bootrom`).
# llvm-lit missing => explicit error (never silent skip).
#  (ADR-0016 D9): tools are taken from the install root, not .work/build.
# : L2 成员（功能代表集，受控子集）——已从 L1 `make check` 移出。
LIT_BIN = $(HOST_TOOLCHAIN_BIN)/llvm-lit
_locked-check-lit: build-bootrom
	@test -x $(LIT_BIN) || { echo "check-lit: ERROR: $(LIT_BIN) not found — run 'make install-host' first"; exit 1; }
	$(LIT_BIN) toolchain/tests/unit/llvm/lit/MC/DADAO toolchain/tests/unit/llvm/lit/CodeGen/DADAO toolchain/tests/unit/llvm/e2e/lit -v

# lit 全量档 : 由 sdd/data/opcodes.yaml 机械生成的全部 lit MC
# 编码用例（快档受控子集已随 check-lit 进 L2；本目标承载规模）。
# : 归 **L3**（经 `check-full` → `test-m6` 步骤 [1/3] 承载；本目标亦可单独调）。
# 先跑结构+编码检查器，再跑 lit。
# 计数不写死：由 check_lit_gen.py / llvm-lit **现场统计**；本目标不设硬编码门限。
_locked-check-lit-full:
	@test -x $(LIT_BIN) || { echo "check-lit-full: ERROR: $(LIT_BIN) not found — run 'make install-host' first"; exit 1; }
	@$(PYTHON) tdd/tools/check_lit_gen.py \
	  --full-dir toolchain/tests/unit/llvm/lit/MC/DADAO-gen \
	  --fast-file toolchain/tests/unit/llvm/lit/MC/DADAO/gen-fast.s
	$(LIT_BIN) toolchain/tests/unit/llvm/lit/MC/DADAO-gen -v

#  CodeGen end-to-end gate .  Tools are taken from the install
# root (ADR-0016 D9); install-host keeps it in sync with the .work/ build trees.
# Pipeline (single TU, per ADR-0003 D5):
#   llc -march=dadao <prog.ll> -> .s; cat crt0_user.s prog.s -> .s;
#   llvm-mc --triple=dadao -filetype=obj -> .o;
#   llvm-objcopy -O binary --only-section=.text -> .bin;
#   qemu-system-dadao -M kaiwu-tiny -bios <64 KiB firmware> -kernel .bin ...
# The guest process exit code is compared against toolchain/tests/unit/llvm/codegen/expected.yaml.
# Fail-closed: any mismatch / timeout / machine fault => non-zero exit.
LLC_BIN = $(HOST_TOOLCHAIN_BIN)/llc
LLVM_MC_BIN = $(HOST_TOOLCHAIN_BIN)/llvm-mc
LLVM_OBJCOPY_BIN = $(HOST_TOOLCHAIN_BIN)/llvm-objcopy
LLVM_NM_BIN = $(HOST_TOOLCHAIN_BIN)/llvm-nm
LLVM_STRIP_BIN = $(HOST_TOOLCHAIN_BIN)/llvm-strip
QEMU_BIN = $(HOST_TOOLCHAIN_BIN)/qemu-system-dadao
# Work dir under the SDK test-artifacts root (ADR-0016 D6), resolved via
# paths.py (D7) — never the source tree.
CODEGEN_E2E_WORK = $(TEST_ARTIFACTS_DIR)/codegen-e2e
CODEGEN_E2E_LOG = .work/log/integ/test-codegen.log
_locked-test-codegen: install-host
	@test -x $(LLC_BIN) || { echo "test-codegen: ERROR: $(LLC_BIN) not found"; exit 1; }
	@test -x $(LLVM_MC_BIN) || { echo "test-codegen: ERROR: $(LLVM_MC_BIN) not found"; exit 1; }
	@test -x $(LLVM_OBJCOPY_BIN) || { echo "test-codegen: ERROR: $(LLVM_OBJCOPY_BIN) not found"; exit 1; }
	@test -x $(QEMU_BIN) || { echo "test-codegen: ERROR: $(QEMU_BIN) not found"; exit 1; }
	@rm -rf $(CODEGEN_E2E_WORK); \
	  mkdir -p .work/log/integ; \
	  DADAO_TEST_PROFILE=tiny $(PYTHON) tdd/tools/unit/run_codegen_e2e.py \
	    --llc $(LLC_BIN) --llvm-mc $(LLVM_MC_BIN) --llvm-objcopy $(LLVM_OBJCOPY_BIN) \
	    --qemu $(QEMU_BIN) \
	    --crt0 tdd/ee-user/crt0_user.s \
	    --vectors-dir toolchain/tests/unit/llvm/codegen \
	    --expected toolchain/tests/unit/llvm/codegen/expected.yaml \
	    --work-dir $(CODEGEN_E2E_WORK) \
	    > $(CODEGEN_E2E_LOG) 2>&1; \
	  rc=$$?; \
	  tail -20 $(CODEGEN_E2E_LOG); \
	  if [ $$rc -ne 0 ]; then echo "test-codegen: FAIL (rc=$$rc)"; exit $$rc; fi; \
	  echo "test-codegen: PASS"

#  multi-TU / multi-section ELF end-to-end gate .  Tools are taken
# from the install root (ADR-0016 D9); install-host keeps it in sync with the
# build trees.  Pipeline (multi-object, per contract-elf.md §6.1.2):
#   llvm-mc --triple=dadao -filetype=obj tdd/ee-user/crt0_user.s -> crt0.o;
#   per TU llc -march=dadao -filetype=obj                            -> <tu>.o;
#   ld.lld -T tdd/ee-tiny/tests_freestanding_tiny.lds crt0.o <tu>.o ... -o <prog>.elf;
#   qemu-system-dadao -M kaiwu-tiny -kernel <prog>.elf ...
# The guest process exit code is compared against the independent  manifest
# toolchain/tests/unit/llvm/codegen/m4/expected.yaml (032t).
# Fail-closed: any mismatch / timeout / build-step non-zero => non-zero exit.
# Coexists with test-codegen (raw-bin path: kept as-is).
LLD_BIN = $(HOST_TOOLCHAIN_BIN)/ld.lld
# Work dir under the SDK test-artifacts root (ADR-0016 D6), resolved via
# paths.py (D7); coexists with test-codegen's dir.
CODEGEN_ELF_WORK = $(TEST_ARTIFACTS_DIR)/elf-e2e
CODEGEN_ELF_LOG = .work/log/integ/test-elf.log
_locked-test-elf: install-host build-bootrom
	@test -x $(LLC_BIN) || { echo "test-elf: ERROR: $(LLC_BIN) not found"; exit 1; }
	@test -x $(LLVM_MC_BIN) || { echo "test-elf: ERROR: $(LLVM_MC_BIN) not found"; exit 1; }
	@test -x $(LLD_BIN) || { echo "test-elf: ERROR: $(LLD_BIN) not found"; exit 1; }
	@test -x $(QEMU_BIN) || { echo "test-elf: ERROR: $(QEMU_BIN) not found"; exit 1; }
	@rm -rf $(CODEGEN_ELF_WORK); \
	  mkdir -p .work/log/integ; \
	  DADAO_TEST_PROFILE=tiny $(PYTHON) tdd/tools/unit/run_elf_e2e.py \
	    --llc $(LLC_BIN) --llvm-mc $(LLVM_MC_BIN) --ldlld $(LLD_BIN) \
	    --qemu $(QEMU_BIN) --crt0 tdd/ee-user/crt0_user.s \
	    --lds tdd/ee-tiny/tests_freestanding_tiny.lds \
	    --bootrom $(TINY_BOOTROM) \
	    --vectors-dir toolchain/tests/unit/llvm/codegen/m4 \
	    --expected toolchain/tests/unit/llvm/codegen/m4/expected.yaml \
	    --work-dir $(CODEGEN_ELF_WORK) \
	    > $(CODEGEN_ELF_LOG) 2>&1; \
	  rc=$$?; \
	  tail -20 $(CODEGEN_ELF_LOG); \
	  if [ $$rc -ne 0 ]; then echo "test-elf: FAIL (rc=$$rc)"; exit $$rc; fi; \
	  echo "test-elf: PASS"

# unit scope 门控（Process-09 §6/§8 分层）
# 用例资产：`toolchain/tests/unit/llvm/`（lit MC/CodeGen、codegen m3/m4/m6、ir-lli manifest）
#          + `toolchain/tests/unit/picolibc/`（picolibc 自测仍只在 picolibc 构建下跑）
# 判据与原 L2 成员**逐条未改**，只搬家 + 接线：
#   1. check-lit（MC + CodeGen + e2e lit）
#   2. test-codegen（15 程序）
#   3. test-elf（5 程序）
#   4. ir-lli 值级差分（host lli vs DADAO target；include 条数现场统计）
#   5. check-picolibc-tests fast（picolibc 上游自测代表集）
# 旧目标名全部保留、可单独调用（等价）；删除旧入口只在  做。
UNIT_IR_LLI_LOG = .work/log/unit/check-unit-ir-lli.log
_locked-check-unit: check-lit test-codegen test-elf check-picolibc-tests
	@mkdir -p .work/log/unit
	@echo "check-unit: [4/5] ir-lli value-level differential (host X86 vs DADAO target)"; \
	  $(PYTHON) $(DIFF_IR_LLI) --work-dir $(IR_LLI_WORK) > $(UNIT_IR_LLI_LOG) 2>&1; \
	  rc=$$?; \
	  tail -n 6 $(UNIT_IR_LLI_LOG); \
	  if [ $$rc -ne 0 ]; then echo "check-unit: FAIL (ir-lli rc=$$rc)"; exit $$rc; fi
	@echo "check-unit: PASS (lit + codegen + elf + ir-lli + picolibc fast)"

# unit scope **全量**（L3 专属，2026-10-27 用户裁定「一个检查只在一层」）。
# 构成 = L2 的 `check-unit`（**经前置依赖**跑到，不在 L3 直接列出）+ `check-lit-full`
#       （由 sdd/data/opcodes.yaml 机械生成的全量 MC 编码档）
# ⇒ lit 全量 + codegen + elf + ir-lli + picolibc 全覆盖；`check-unit` 本身只归 L2。
UNIT_FULL_LOG = .work/log/unit/check-unit-full.log
_locked-check-unit-full: check-unit check-lit-full
	@mkdir -p .work/log/unit
	@echo "check-unit-full: PASS (check-unit + check-lit-full)" > $(UNIT_FULL_LOG)
	@cat $(UNIT_FULL_LOG)

# arch scope 端到端门控（Process-09 §6/§8 分层 重写）
# 用例资产：`tdd/arch/` 按 cfx 分目录；根级清单 `tdd/arch.yaml`。
# 驱动：`tdd/arch/run_arch.py`（arch scope 唯一驱动）。
# 代表集（用户 2026-11-22 裁定）：
#   * `check-arch-smoke` = `tdd/arch.yaml` 中 `level: smoke` 的条目，由
#     `run_arch.py --level smoke --platforms qemu --cache-model off` **现场派生**
#     （条数不写死），并**保留** 25 服务覆盖（`min_rom_probe_046t`）作为 smoke 一部分；
#   * `check-arch` = **真全量** `run_arch.py --level all`（45 例现场派生
#     取消旧的「依赖 smoke + echo」空壳）。smoke 仍可按需单独调，但不再代表 L3。
#   * cfx4 PTW/TLB carrier（`ARCH_PTW_CARRIER`）**并入 smoke**，两目标同跑 15 条。
# 旧 `ARCH_CFX_PROBES`（010 后 14 项、无 `tlb`）**不再被 check-arch 调用**；文件与变量
# 保留，**待 cfx4 迁移任务处理**。
# fail-closed：代表集为空 / 驱动或索引缺失 / 任一 case 失败 ⇒ 非零（不得 `|| true`）。
# 工具/LD 从安装根取（ADR-0016 D9），bootrom 由 `make build-bootrom` 产出。
ARCH_DRIVER = tdd/arch/run_arch.py
ARCH_INDEX = tdd/arch.yaml
ARCH_MIN_ROM_DIR = tdd/tools/arch
ARCH_RUN_WORK = $(TEST_ARTIFACTS_DIR)/arch/run_arch
# Probe scratch root : persistent, git-ignored artifact tree.  It must
# **not** live under `/tmp`: `check-temp-dirs` (L1) flags non-active `/tmp/opencode`
# dirs older than 2 h, and this root is refreshed by L2/L3 only ⇒ self-triggered red.
ARCH_PROBE_WORK = $(TEST_ARTIFACTS_DIR)/arch/probes
ARCH_SMOKE_LOG = .work/log/arch/check-arch-smoke.log
ARCH_PROBE_LOG = .work/log/arch/check-arch-smoke-svc.log
ARCH_CARRIER_LOG = .work/log/arch/check-arch-smoke-carrier.log
# L3 旧 cfx 场景探针清单（**保留但不再被 check-arch 调用**；待 cfx4 迁移任务处理）：
# `044t` = SEE 基础；`045t` = trap/escape/cfx2* 全寄存器面；`049t` = RAM 映射 + 越界 cause；
# `integ039t` = 地址空间 Step 2 页表步进/页权限（ADR-0040）；
# `integ040t` = 地址空间 Step 3 TLB/G-A-D/PTWERR（ADR-0041）；
# `integ042t` = Step 4 cfx_pmem 64 KiB SRAM + SRAM<->PA DMA + PMEM_DMA（ADR-0042）；
# `integ044t` = cfx 两轴权限模型（四类同步 mask / 两类中断 mask / CFXPERM/CFXESC）；
# `integ046t` = power->hmon->hypv 链 + hmon 帧（25 服务覆盖另由 046t 在 smoke 内跑）；
# `integ047t` = cg7/power 面；`integ048t` = cfx_time/hart；`integ049t` = cg7 内部空间描述；
# `integ050t` = cfx_time 1 GHz/64 位 + 单 hart cfx_hart；`integ051t` = 统一异步中断仲裁；
# `integ007t` = Tiny hmon「最小保存-跳转」算法（QEMU 先行契约）。
# `tlb` 已由  从本清单拆出，成为 `ARCH_PTW_CARRIER`
# （`tdd/arch/ptw/ptw_carrier_tlb.py`，15 条 TLB/PTW 探针）。
ARCH_CFX_PROBES = 044t 045t 049t integ039t integ040t integ042t integ044t integ046t integ047t integ048t integ049t integ050t integ051t integ007t
ARCH_PTW_CARRIER = tdd/arch/ptw/ptw_carrier_tlb.py

_locked-check-arch-smoke: install-host build-bootrom
	@test -f $(ARCH_DRIVER) || { echo "check-arch-smoke: ERROR: $(ARCH_DRIVER) not found"; exit 1; }
	@test -f $(ARCH_INDEX) || { echo "check-arch-smoke: ERROR: $(ARCH_INDEX) not found"; exit 1; }
	@test -f $(ARCH_PTW_CARRIER) || { echo "check-arch-smoke: ERROR: $(ARCH_PTW_CARRIER) not found"; exit 1; }
	@test -x $(LLVM_MC_BIN) || { echo "check-arch-smoke: ERROR: $(LLVM_MC_BIN) not found"; exit 1; }
	@test -x $(LLVM_OBJCOPY_BIN) || { echo "check-arch-smoke: ERROR: $(LLVM_OBJCOPY_BIN) not found"; exit 1; }
	@test -x $(QEMU_BIN) || { echo "check-arch-smoke: ERROR: $(QEMU_BIN) not found"; exit 1; }
	@test -f $(ARCH_MIN_ROM_DIR)/min_rom_probe_046t.py || { echo "check-arch-smoke: ERROR: min_rom_probe_046t.py not found"; exit 1; }
	@test -f $(BOOTROM_DIR)/step5/bootrom_step5.bin || { echo "check-arch-smoke: ERROR: $(BOOTROM_DIR)/step5/bootrom_step5.bin not found (run 'make build-bootrom')"; exit 1; }
	@mkdir -p .work/log/arch
	@rm -rf $(ARCH_RUN_WORK) $(ARCH_PROBE_WORK)
	@echo "check-arch-smoke: [1/3] tdd/arch.yaml level=smoke representative set (run_arch.py; derived)"; \
	  DADAO_TEST_PROFILE=vast $(PYTHON) $(ARCH_DRIVER) --level smoke --platforms qemu --cache-model off \
	    --qemu $(QEMU_BIN) --llvm-mc $(LLVM_MC_BIN) --llvm-objcopy $(LLVM_OBJCOPY_BIN) \
	    --bootrom $(BOOTROM_DIR)/step5/bootrom_step5.bin --work-dir $(ARCH_RUN_WORK) \
	    > $(ARCH_SMOKE_LOG) 2>&1; \
	  rc=$$?; \
	  tail -n 30 $(ARCH_SMOKE_LOG); \
	  if [ $$rc -ne 0 ]; then echo "check-arch-smoke: FAIL (run_arch rc=$$rc)"; exit $$rc; fi
	@echo "check-arch-smoke: [2/3] 25-service table coverage (min_rom_probe_046t; Vast profile)"; \
	  DADAO_TEST_PROFILE=vast $(PYTHON) $(ARCH_MIN_ROM_DIR)/min_rom_probe_046t.py --qemu $(QEMU_BIN) > $(ARCH_PROBE_LOG) 2>&1; \
	  rc=$$?; \
	  tail -n 4 $(ARCH_PROBE_LOG); \
	  if [ $$rc -ne 0 ]; then echo "check-arch-smoke: FAIL (service coverage rc=$$rc)"; exit $$rc; fi
	@echo "check-arch-smoke: [3/3] cfx4 PTW/TLB carrier (20 cases; Vast profile)"; \
	  DADAO_TEST_PROFILE=vast $(PYTHON) $(ARCH_PTW_CARRIER) --qemu $(QEMU_BIN) --mode hmon --cfx-access 0,2,4,32,63 > $(ARCH_CARRIER_LOG) 2>&1; \
	  rc=$$?; \
	  tail -n 4 $(ARCH_CARRIER_LOG); \
	  if [ $$rc -ne 0 ]; then echo "check-arch-smoke: FAIL (ptw_carrier_tlb rc=$$rc)"; exit $$rc; fi
	@echo "check-arch-smoke: PASS (level=smoke representative set + 25-service + ptw/tlb carrier)"

# ── arch smoke 三平台代表集（用户 2026-11-22 选 A）──────────
# 口径：三个承载**各自**一份少量代表集，覆盖该承载独有语义（不追求数量、不要求
# 同一集合）。派生源 = `tdd/arch.yaml` 的 `smoke_platforms`（条数现场派生，
# 不写死）：
#   * QEMU   = `level: smoke`（[1/3] 已派生；`smoke_platforms` 必含 qemu）；
#   * gem5   = `smoke_platforms` 含 gem5 的条目，按 `--cpu-type minor` 跑；
#              PTW 走 minor，cache 用例由 modes.yaml 的 `cache_model: on`
#              打开 `--caches`（gem5 独有的时序/TLB/cache 建模）；
#   * chipyard = 含 chipyard 的条目，跑真实 cfx 通道（RTL 仿真不进 L2/L3）。
# 每条用例的运行模式按 `tdd/arch/modes.yaml` **现场派生**（
# 异步中断代表例只出 umon；有 hmon 的仍以 hmon 跑，保持原口径）。
# 代表集为空 ⇒ 显式 FAIL（不得把空集合当 vacuous 绿灯）。两目标按需调，
# 不入 `check`/`check-modules`/`check-full`。
ARCH_SMOKE_GEM5_WORK ?= $(TEST_ARTIFACTS_DIR)/arch/smoke-gem5
ARCH_SMOKE_CHIPYARD_WORK ?= $(TEST_ARTIFACTS_DIR)/arch/smoke-chipyard
ARCH_SMOKE_LOG_DIR ?= .work/log/arch
GEM5_OPT = $(GEM5_SRC)/build/DADAO/gem5.opt
GEM5_FS_CONFIG = $(GEM5_SRC)/configs/dadao/fs.py
CHIPYARD_SIM ?= .work/source/chipyard/sims/verilator/simulator-chipyard.harness-WumingVastConfig

_locked-check-arch-smoke-gem5: install-host build-bootrom
	@test -f $(ARCH_DRIVER) || { echo "check-arch-smoke-gem5: ERROR: $(ARCH_DRIVER) not found"; exit 1; }
	@test -x $(GEM5_OPT) || { echo "check-arch-smoke-gem5: ERROR: $(GEM5_OPT) not found (make build-gem5)"; exit 1; }
	@test -f $(GEM5_FS_CONFIG) || { echo "check-arch-smoke-gem5: ERROR: $(GEM5_FS_CONFIG) not found"; exit 1; }
	@ids=$$($(PYTHON) -c 'import yaml;print(" ".join(e["id"] for e in yaml.safe_load(open("$(ARCH_INDEX)")) if "gem5" in (e.get("smoke_platforms") or [])))'); \
	if [ -z "$$ids" ]; then echo "check-arch-smoke-gem5: FAIL (tdd/arch.yaml 无 smoke_platforms 含 gem5 的代表例)"; exit 1; fi; \
	mkdir -p $(ARCH_SMOKE_LOG_DIR); rm -rf $(ARCH_SMOKE_GEM5_WORK); \
	rc=0; n=0; for cid in $$ids; do \
	  n=$$((n+1)); \
	  cmode=$$($(PYTHON) -c 'import sys,yaml;m=yaml.safe_load(open("tdd/arch/modes.yaml"))["cases"][sys.argv[1]]["modes"];print("hmon" if "hmon" in m else m[0])' $$cid) || exit 2; \
	  echo "check-arch-smoke-gem5: [$$n] $$cid (--mode $$cmode; --cpu-type minor; cache 用例带 caches)"; \
	  DADAO_TEST_PROFILE=vast PARITY_GEM5_ARGS="--cpu-type minor" \
	    $(PYTHON) $(ARCH_DRIVER) --level all --case $$cid --mode $$cmode --platforms gem5 \
	      --gem5 $(GEM5_OPT) --gem5-config $(GEM5_FS_CONFIG) \
	      --qemu $(QEMU_BIN) --llvm-mc $(LLVM_MC_BIN) --llvm-objcopy $(LLVM_OBJCOPY_BIN) \
	      --bootrom $(STEP5_BOOTROM_DIR)/bootrom_step5.bin \
	      --work-dir $(ARCH_SMOKE_GEM5_WORK)/$$cid \
	      > $(ARCH_SMOKE_LOG_DIR)/check-arch-smoke-gem5-$$cid.log 2>&1 || rc=$$?; \
	  tail -n 3 $(ARCH_SMOKE_LOG_DIR)/check-arch-smoke-gem5-$$cid.log; \
	done; \
	if [ $$rc -ne 0 ]; then echo "check-arch-smoke-gem5: FAIL (rc=$$rc)"; exit $$rc; fi; \
	echo "check-arch-smoke-gem5: PASS ($$n case(s); gem5 minor/caches)"

_locked-check-arch-smoke-chipyard: install-host build-bootrom
	@test -f $(ARCH_DRIVER) || { echo "check-arch-smoke-chipyard: ERROR: $(ARCH_DRIVER) not found"; exit 1; }
	@test -f $(CHIPYARD_SIM) || { echo "check-arch-smoke-chipyard: ERROR: $(CHIPYARD_SIM) not found (chipyard Vast build)"; exit 1; }
	@ids=$$($(PYTHON) -c 'import yaml;print(" ".join(e["id"] for e in yaml.safe_load(open("$(ARCH_INDEX)")) if "chipyard" in (e.get("smoke_platforms") or [])))'); \
	if [ -z "$$ids" ]; then echo "check-arch-smoke-chipyard: FAIL (tdd/arch.yaml 无 smoke_platforms 含 chipyard 的代表例)"; exit 1; fi; \
	mkdir -p $(ARCH_SMOKE_LOG_DIR); rm -rf $(ARCH_SMOKE_CHIPYARD_WORK); \
	rc=0; n=0; for cid in $$ids; do \
	  n=$$((n+1)); \
	  cmode=$$($(PYTHON) -c 'import sys,yaml;m=yaml.safe_load(open("tdd/arch/modes.yaml"))["cases"][sys.argv[1]]["modes"];print("hmon" if "hmon" in m else m[0])' $$cid) || exit 2; \
	  echo "check-arch-smoke-chipyard: [$$n] $$cid (--mode $$cmode; Vast RTL)"; \
	  DADAO_TEST_PROFILE=vast $(PYTHON) $(ARCH_DRIVER) --level all --case $$cid --mode $$cmode --platforms chipyard \
	    --cache-model on --chipyard-sim $(CHIPYARD_SIM) --timeout 300 \
	    --work-dir $(ARCH_SMOKE_CHIPYARD_WORK)/$$cid \
	    > $(ARCH_SMOKE_LOG_DIR)/check-arch-smoke-chipyard-$$cid.log 2>&1 || rc=$$?; \
	  tail -n 3 $(ARCH_SMOKE_LOG_DIR)/check-arch-smoke-chipyard-$$cid.log; \
	done; \
	if [ $$rc -ne 0 ]; then echo "check-arch-smoke-chipyard: FAIL (rc=$$rc)"; exit $$rc; fi; \
	echo "check-arch-smoke-chipyard: PASS ($$n case(s); Vast RTL)"

# check-gem5-fs-minor: on-demand Vast FS Minor cycle report.
# Not in L1/L2/L3: the RTL leg is minutes per case and only the Vast arch
# subset is applicable; the L2 300 s budget keeps the four engine paths.
# WITH_RTL=1 adds the same kernel's Vast RTL cycle count for the ratio.
# The report reads no cycle table (Minor numCycles is structural).
MINOR_CYCLES_CASES ?= arch-ptw-002,arch-ptw-007,arch-ptw-022
MINOR_CYCLES_WORK ?= $(TEST_ARTIFACTS_DIR)/gem5-minor-cycles
WITH_RTL ?= 0
MINOR_CYCLES_RTL_FLAG = $(if $(filter 1,$(WITH_RTL)),--with-rtl,)
_locked-check-gem5-fs-minor: install-host build-bootrom
	@test -x $(GEM5_OPT) || { echo "check-gem5-fs-minor: ERROR: $(GEM5_OPT) not found (make build-gem5)"; exit 1; }
	@test -f $(GEM5_FS_CONFIG) || { echo "check-gem5-fs-minor: ERROR: $(GEM5_FS_CONFIG) not found"; exit 1; }
	@test -f $(STEP5_BOOTROM_DIR)/bootrom_step5.bin || { echo "check-gem5-fs-minor: ERROR: step5 BootROM not found"; exit 1; }
	@mkdir -p .work/log
	@$(PYTHON) sim/tools/gem5/check_minor_cycles.py \
	  --cases $(MINOR_CYCLES_CASES) --work-dir $(MINOR_CYCLES_WORK) \
	  --gem5 $(GEM5_OPT) --config $(GEM5_FS_CONFIG) \
	  --bootrom $(STEP5_BOOTROM_DIR)/bootrom_step5.bin \
	  --toolbin $(HOST_TOOLCHAIN_BIN) --chipyard-sim $(CHIPYARD_SIM) \
	  $(MINOR_CYCLES_RTL_FLAG) \
	  > .work/log/check-gem5-fs-minor-cycles.log 2>&1; \
	rc=$$?; tail -n 20 .work/log/check-gem5-fs-minor-cycles.log; \
	if [ $$rc -ne 0 ]; then echo "check-gem5-fs-minor: FAIL (rc=$$rc)"; exit $$rc; fi; \
	echo "check-gem5-fs-minor: PASS"

ARCH_FULL_WORK = $(TEST_ARTIFACTS_DIR)/arch/check-arch-full
ARCH_FULL_LOG = .work/log/arch/check-arch.log
# L3：**真全量** `tdd/arch.yaml`（`--level all`，45 例现场派生
# 取消旧的「依赖 smoke + echo」空壳）。QEMU 是 L3 的全量承载；gem5/chipyard 的
# arch 抽样由 `l3_run.py` 的 cell 承担（不在这里重复跑）。
_locked-check-arch: install-host build-bootrom
	@test -f $(ARCH_DRIVER) || { echo "check-arch: ERROR: $(ARCH_DRIVER) not found"; exit 1; }
	@test -f $(ARCH_INDEX) || { echo "check-arch: ERROR: $(ARCH_INDEX) not found"; exit 1; }
	@test -x $(QEMU_BIN) || { echo "check-arch: ERROR: $(QEMU_BIN) not found"; exit 1; }
	@mkdir -p .work/log/arch
	@rm -rf $(ARCH_FULL_WORK)
	@rc=0; for m in hmon smon umon; do \
	  echo "check-arch: mode=$$m run_arch.py --level all"; \
	  DADAO_TEST_PROFILE=vast $(PYTHON) $(ARCH_DRIVER) --level all --mode $$m --platforms qemu --cache-model off \
	    --qemu $(QEMU_BIN) --llvm-mc $(LLVM_MC_BIN) --llvm-objcopy $(LLVM_OBJCOPY_BIN) \
	    --bootrom $(STEP5_BOOTROM_DIR)/bootrom_step5.bin --work-dir $(ARCH_FULL_WORK)/$$m \
	    > .work/log/arch/check-arch-$$m.log 2>&1 || rc=$$?; \
	  tail -n 6 .work/log/arch/check-arch-$$m.log; \
	done; \
	$(PYTHON) tdd/tools/check_arch_union.py "$(ARCH_FULL_WORK)" "$(ARCH_INDEX)" || rc=1; \
	if [ "$$rc" -ne 0 ]; then echo "check-arch: FAIL (rc=$$rc; union coverage or a case was red)"; exit $$rc; fi; \
	echo "check-arch: PASS (level=all full corpus, modes union)"

#  end-to-end gate .  Three components, all fail-closed:
#   1. value-level differential: the same LLVM IR runs on the host `lli` (X86)
#      and on the DADAO target; both must expose the same value channel
#      (`@main` return low byte) -- tdd/tools/diff_ir_lli.py (038t).
#   2. Embench-IoT E2E: every benchmark under <embench-src>/src/ is compiled,
#      linked and run at -O0 and -O2; judgement = guest exit code 0
#      (support/main.c returns !correct) -- tdd/ee-tiny/run_embench_tiny.py.
#   3. the full generated lit MC suite (check-lit-full, 037t), driven through a
#      sub-make so its own exit code is captured.
# opt-in: NOT part of `make check` (the fast lit subset is already in check-lit).
# Tools come from the install root (ADR-0016 D9): run 'make install-host' first.
# Landing: work dirs under the SDK test-artifacts root (ADR-0016 D6 /
# Process-05 §6), resolved via paths.py (D7) -- never hardcoded.
DIFF_IR_LLI = tdd/tools/diff_ir_lli.py
EMBENCH_E2E = tdd/ee-tiny/run_embench_tiny.py
EMBENCH_SRC = $(DADAO_SOURCE_ROOT)/embench-iot
IR_LLI_WORK = $(TEST_ARTIFACTS_DIR)/ir-lli-diff
EMBENCH_E2E_WORK = $(TEST_ARTIFACTS_DIR)/m6-embench
IR_LLI_LOG = .work/log/integ/test-m6-ir-lli.log
EMBENCH_E2E_LOG = .work/log/integ/test-m6-embench.log
LIT_FULL_LOG = .work/log/integ/test-m6-lit-full.log
_locked-test-m6: install-host build-bootrom
	@test -x $(HOST_TOOLS_BIN)/lli || { echo "test-m6: ERROR: $(HOST_TOOLS_BIN)/lli not found — run 'make install-host'"; exit 1; }
	@test -x $(HOST_TOOLCHAIN_BIN)/clang || { echo "test-m6: ERROR: $(HOST_TOOLCHAIN_BIN)/clang not found — run 'make install-host'"; exit 1; }
	@test -d $(EMBENCH_SRC) || { echo "test-m6: ERROR: $(EMBENCH_SRC) not found — run 'make fetch'"; exit 1; }
	@mkdir -p .work/log/integ
	@echo "test-m6: [1/3] lit full MC suite (check-lit-full)"; \
	  $(MAKE) --no-print-directory check-lit-full > $(LIT_FULL_LOG) 2>&1; \
	  rc=$$?; \
	  tail -n 5 $(LIT_FULL_LOG); \
	  if [ $$rc -ne 0 ]; then echo "test-m6: FAIL (check-lit-full rc=$$rc)"; exit $$rc; fi
	@echo "test-m6: [2/3] lli value-level differential (host X86 vs DADAO target)"; \
	  $(PYTHON) $(DIFF_IR_LLI) --work-dir $(IR_LLI_WORK) > $(IR_LLI_LOG) 2>&1; \
	  rc=$$?; \
	  tail -n 6 $(IR_LLI_LOG); \
	  if [ $$rc -ne 0 ]; then echo "test-m6: FAIL (diff_ir_lli rc=$$rc)"; exit $$rc; fi
	@echo "test-m6: [3/3] Embench E2E (all benchmarks x -O0/-O2; judge guest exit 0)"; \
	  $(PYTHON) $(EMBENCH_E2E) --embench-src $(EMBENCH_SRC) --work-dir $(EMBENCH_E2E_WORK) \
	    > $(EMBENCH_E2E_LOG) 2>&1; \
	  rc=$$?; \
	  tail -n 8 $(EMBENCH_E2E_LOG); \
	  if [ $$rc -ne 0 ]; then echo "test-m6: FAIL (embench rc=$$rc)"; exit $$rc; fi
	@echo "test-m6: PASS (lit full + lli value-level diff + Embench E2E)"

# Legality drift gate : verifies LEGALITY sections in
# sdd/spec/SimRISC-01..12 exactly match content rendered from sdd/data/.
check-legality-drift:
	@$(PYTHON) sdd/tools/check_legality_drift.py

# Legality invariants gate (ISS-079): ftroot/foroot n=2 constraint
# and rule-rename registry (new id effective, old id 0 hits) per sdd/data/.
check-legality-invariants:
	@$(PYTHON) sdd/tools/check_legality_invariants.py

# Interface alignment gate: cross-module
# contract↔implementation consistency (LLVM/QEMU/opcodes/inventory).
check-interface:
	@$(PYTHON) sdd/tools/check_interface_alignment.py

# Encoding validation gate : opcodes.yaml encoding consistency
# (value/mask, field overlap, bank, legality refs, decode conflicts).
check-encoding: sdd/data/opcodes.yaml
	@$(PYTHON) sdd/tools/validate_encoding.py sdd/data/opcodes.yaml

# opcodes.yaml 生成一致性门控 (ISS-416, L1): `sdd/data/opcodes.yaml` 是
# `sdd/tools/generate_opcodes.py` 的**生成物**（单一写者）。本目标重新渲染并与
# 入库文件**逐字节**比较：手改 yaml、或改了表的生成器未重跑 ⇒ 红。只读静态
# （不写盘、不建、不跑）⇒ 不在 $(GATE_LOCKED_TARGETS)。
check-opcodes-repro:
	@$(PYTHON) sdd/tools/generate_opcodes.py --check

# InstrInfo cross-check gate (ISS-103): the committed
# DADAOInstrInfo.td (the .td truth, read from its patch) must match
# sdd/data/opcodes.yaml (the encoding truth).  Hermetic: reads only repo files,
# no .work/source checkout needed.
check-instrinfo:
	@$(PYTHON) toolchain/tools/llvm/validate_instrinfo.py

# ISA<->backend coverage matrix drift gate ( 并入 L1):
# regenerates the two-layer projection from sdd/data/opcodes.yaml + the DADAO
# patch tree and byte-compares it against the committed matrix; drift => FAIL
# (AGENTS.md「验证脚本反例门控」: generated projections need a drift gate).  Needs llvm-mc
# (run 'make install-host' first); counts are recomputed live, never hardcoded.
check-isa-coverage:
	@$(PYTHON) toolchain/tools/llvm/gen_isa_coverage.py --check

# 逐条用例/pattern 删除哨兵 (ISS-102+ISS-118 合并, L1):
# 由现场语料重派生「身份清单」并与入库的 tdd/case-ledger.tsv 逐字节比对；
# 删任一 vector 用例 / 任一 lit @@ OBJ: pattern ⇒ 少一行 ⇒ FAIL。
# 清单是生成物（--write 重生成），不含任何计数，无手写期望。
check-case-ledger:
	@$(PYTHON) tdd/tools/check_case_ledger.py

# 测试根级索引门控 (L1): tdd/{inst,arch,unit,tset}.yaml
# 只做静态校验（不跑 guest）：ID 全局唯一、file 存在于本 scope 目录、字段/
# platforms/level 合法、根级 *.yaml 的 scope 合法、载体集 == 索引集（双向）；
# 计数现场派生、不写死。
# `--self-test` = 干净基线 + 各类注入（各自可达 FAIL，含缺失 scope 目录、
# 载体未入索引 / 索引指向非载体）。
check-tests-index:
	@$(PYTHON) tdd/tools/check_tests_index.py

# inst 头注释最小字段集门控 (L1)：`tdd/inst/**/*.S` 首个
# `.include` 之前只允许 3 个必填字段（id / 语义 / 清单），顺序固定、各 1 行；
# `清单` 为固定指针模板；字段外只允许不带标签的自由注释。`tdd/inst.yaml` 是
# 唯一真源（头注释不重复 file/profiles/level/requires、opc/mask/value/覆盖率等）。
# `--selfcheck` = 干净基线 + 5 类注入（删字段/加字段/乱序/模板漂移/重复 id）。
check-inst-headers:
	@$(PYTHON) tdd/tools/check_inst_headers.py

# 汇编宏作用域门控 (L1)：`tdd/inst/**` 的宏按**使用者**分三层
# —— 跨册（≥2 册）留共享层 `macros/inst_test.inc`、单册放 `tdd/inst/<册>/<册>.inc`、
# 单文件直接写在该 `.S` 内；死宏必须为 0；`.S` 的 include 接线（共享层在前、册层在
# 其后）机械核对。`--selfcheck` = 干净基线 + 5 类注入（各自可达 FAIL）。
check-inst-macro-scope:
	@$(PYTHON) tdd/tools/check_inst_macro_scope.py

# decodetree 可复现性 (ISS-058, L1): build-qemu recipe 必须固定 PYTHONHASHSEED=0；
# .work/source/qemu 在盘时实跑 decodetree 两种 seed，确认「敏感 ⇒ 已固定」。
check-decodetree-repro:
	@$(PYTHON) sim/tools/qemu/check_decodetree_repro.py

# QEMU 形态哨兵 (ISS-225, L1): dadao-v5 的 umon syscall 接管实现符号 0 命中
# （helper.c.patch 必须存在且被扫描）。无需 qemu 二进制。
check-qemu-forms:
	@$(PYTHON) sim/tools/qemu/semantics_gate.py --form-check

# Scope partition gate (089t 去计数): scope ∈
# {m1,fp,excluded,m3,m8,m9}；并集==全量、两两不交、每 scope 非空、
# excluded <=> decode ILLI (m1/fp/m3/m8/m9 carry none)、fp => id endswith _rf。
check-scope:
	@$(PYTHON) sdd/tools/check_scope.py

# Rule references bidirectional gate : checks rule_refs in opcodes.yaml
# against legality_rules.yaml (ID existence + orphan detection with exemptions).
check-rule-refs: sdd/data/opcodes.yaml
	@$(PYTHON) sdd/tools/check_rule_refs.py

# FP semantics contract gate ( 去计数): scope: fp 语义投影
# 完备性（id 集合双向/族集合现场双向/spec_cite/required_keys/规则引用由 legality
# 表达式现场派生/legality 双源/锚点/版本头）——不写死条数或族计数。
check-fp-contract:
	@$(PYTHON) sdd/tools/check_fp_contract.py

# inst 语义执行：**只**由 L2 `check-inst-asm`（`.S` 载体全量、单平台 QEMU）承担。
# `check-inst`（L3，Vast 全量 + Tiny 子集）与 `check-inst-smoke`（L2 代表集）曾以
# `tdd/inst/**/*.yaml` 为载体；YAML 于 `` 全退役（用户 2026-11-14
# 裁定「Vast 明确放弃 ISA 级执行覆盖」）⇒ 两个目标删除，`sim/tools/qemu/semantics_gate.py`
# 的向量执行模式标历史（仅保留 `--form-check`，由 L1 `check-qemu-forms` 使用）。
# Vast 的 ISA 语义由 `sdd/spec/` +  三平台差分矩阵承担（sdd/process/Process-07 §1）。

# `.S` 载体门控 (ISS-413, L2)：`tdd/inst/<册>/*.S` 的**全部**
# 迁移 id（12 册）逐镜像执行 —— 同一份 ELF 交给 QEMU `kaiwu-tiny`：链例比结果
# 字节流（`8 × 检查点数`，逐字节）、故障例比 monitor 段退出码（`0xF0|异常位`）。
# 载体数 / 镜像数 / 检查点数一律**现场统计**（`run_inst_tiny.py` 解析 `.S`），本
# 目标与脚本都不写死。**单平台**：chipyard/gem5 的三方逐字节是各册任务的验收口径
# （分钟级~小时级），不进 L2；L2 要的是「YAML 退役后每条已迁 id 仍有可执行回归」。
# 前置只要求**已存在**的固定 64 KiB 固件与 QEMU：不挂 `build-bootrom` 前置 ⇒ L2
# 门控不在并行窗口里重建共享产物（`AGENTS.md`「禁边构建边测试」；分层见
# `sdd/process/Process-07`）。
INST_ASM_LOG = .work/log/qemu/check-inst-asm.log
_locked-check-inst-asm:
	@mkdir -p .work/log/qemu
	@test -x $(QEMU_BIN) || { echo "check-inst-asm: ERROR: $(QEMU_BIN) not found — run 'make install-host' first"; exit 1; }
	@test -f $(TINY_BOOTROM) || { echo "check-inst-asm: ERROR: $(TINY_BOOTROM) not found — run 'make build-bootrom' first"; exit 1; }
	@DADAO_TEST_PROFILE=tiny $(PYTHON) tdd/ee-tiny/run_inst_tiny.py \
	    --books-root tdd/inst --platforms qemu --jobs $(TEST_JOBS) \
	    > $(INST_ASM_LOG) 2>&1; \
	  rc=$$?; \
	  grep -E "^run_asm_suite:" $(INST_ASM_LOG); \
	  tail -5 $(INST_ASM_LOG); \
	  if [ $$rc -ne 0 ]; then echo "check-inst-asm: FAIL (rc=$$rc)"; exit $$rc; fi; \
	  echo "check-inst-asm: PASS"

# QEMU 单元回归门控（L2 自动入口 = check-modules 的 `L2_SMOKE_TARGETS`；
# 另为 qemu 模块门控成员；不入 L1）：
# `sim/tests/unit/qemu/` 的回归探针。系统探针跑 `qemu-system-dadao`
# （Vast profile：gpf_fragment / ptw_oob / ret_precise / sram_oob），用户态探针跑
# `qemu-dadao`（pi_futex / sigframe_ra）；判据在各脚本内（guest 退出码 +
# 断言计数，期望值独立派生自规范），任一失败或缺失二进制 ⇒ ERROR/非零。
# 前置只要求已存在的安装根二进制（不挂 build），读方由 gate.lock 串行化；
# 工作目录在已归属的 `unit` scope 下（避免在测试产物根留下未归属顶层目录）。
QEMU_UNIT_PROBES_SYS = check_gpf_fragment check_ptw_oob check_ret_precise check_sram_oob
QEMU_UNIT_PROBES_USER = check_pi_futex check_sigframe_ra
QEMU_UNIT_PROBES_TOTAL = $(words $(QEMU_UNIT_PROBES_SYS) $(QEMU_UNIT_PROBES_USER))
QEMU_UNIT_WORK = $(TEST_ARTIFACTS_DIR)/unit/qemu-unit-regressions
QEMU_UNIT_LOG = .work/log/qemu/check-qemu-regressions.log
_locked-check-qemu-regressions:
	@test $(QEMU_UNIT_PROBES_TOTAL) -gt 0 || { echo "check-qemu-regressions: ERROR: probe list is empty"; exit 1; }
	@mkdir -p $(dir $(QEMU_UNIT_LOG))
	@test -x $(QEMU_BIN) || { echo "check-qemu-regressions: ERROR: $(QEMU_BIN) not found — run 'make install-host' first"; exit 1; }
	@test -x $(HOST_TOOLCHAIN_BIN)/qemu-dadao || { echo "check-qemu-regressions: ERROR: $(HOST_TOOLCHAIN_BIN)/qemu-dadao not found — run 'make install-host' first"; exit 1; }
	@work=$(QEMU_UNIT_WORK)/$$$$; mkdir -p "$$work"; \
	: > $(QEMU_UNIT_LOG); rc=0; failed=""; \
	for probe in $(QEMU_UNIT_PROBES_SYS); do \
	  echo "check-qemu-regressions: [$$probe] qemu-system-dadao"; \
	  DADAO_TEST_PROFILE=vast $(PYTHON) sim/tests/unit/qemu/$$probe.py \
	    --qemu $(QEMU_BIN) --work-dir "$$work/$$probe" \
	    > "$$work/$$probe.log" 2>&1; \
	  prc=$$?; \
	  cat "$$work/$$probe.log" >> $(QEMU_UNIT_LOG); \
	  tail -n 2 "$$work/$$probe.log"; \
	  if [ $$prc -ne 0 ]; then failed="$$failed $$probe"; rc=$$prc; fi; \
	done; \
	for probe in $(QEMU_UNIT_PROBES_USER); do \
	  echo "check-qemu-regressions: [$$probe] qemu-dadao"; \
	  $(PYTHON) sim/tests/unit/qemu/$$probe.py \
	    --qemu $(HOST_TOOLCHAIN_BIN)/qemu-dadao \
	    --work-dir "$$work/$$probe" \
	    > "$$work/$$probe.log" 2>&1; \
	  prc=$$?; \
	  cat "$$work/$$probe.log" >> $(QEMU_UNIT_LOG); \
	  tail -n 2 "$$work/$$probe.log"; \
	  if [ $$prc -ne 0 ]; then failed="$$failed $$probe"; rc=$$prc; fi; \
	done; \
	if [ $$rc -ne 0 ]; then echo "check-qemu-regressions: FAIL ($$failed; workdir kept: $$work)"; exit $$rc; fi; \
	rm -rf "$$work"; \
	echo "check-qemu-regressions: PASS ($(QEMU_UNIT_PROBES_TOTAL) probes; log $(QEMU_UNIT_LOG))"

# 随机指令流差分冒烟：固定种子 100 例，QEMU system 跑同一份
# 随机镜像，与 IDL 参考执行器（种子到 QEMU 观测的入口态）按 `seq` 逐字段比；
# 未登记差异即 FAIL，已登记差异只经 `tdd/fuzz/legs/qemu.py` 的 `KNOWN_DIFFS`
# 显式豁免（进报表，不静默）。例数/种子/清单哈希一律取脚本输出，不写死判据。
# 只读共享产物（QEMU/BootROM/契约）；批跑产物落 `.dadao/tests/harness/isa-fuzz/`，
# 日志落 `.work/log/isa-fuzz/` ⇒ 不挂 build 前置。
# 卫生：**成功后删掉本次 workdir**（单次 ≈5 GB 的 `-d cpu` dump）；失败保留现场并
# 打印路径。删除只针对本进程生成的精确目录（带 `harness/isa-fuzz/` 前缀校验），
# 不做通配清根，并发会话的 workdir 不受影响。
ISA_FUZZ_SEED ?= 21011
ISA_FUZZ_COUNT ?= 100
ISA_FUZZ_LOG = .work/log/isa-fuzz/check-isa-fuzz.log
_locked-check-isa-fuzz:
	@mkdir -p .work/log/isa-fuzz
	@test -x $(QEMU_BIN) || { echo "check-isa-fuzz: ERROR: $(QEMU_BIN) not found — run 'make install-host' first"; exit 1; }
	@test -f $(TINY_BOOTROM) || { echo "check-isa-fuzz: ERROR: $(TINY_BOOTROM) not found — run 'make build-bootrom' first"; exit 1; }
	@workdir=$(TEST_ARTIFACTS_DIR)/harness/isa-fuzz/$$$$; \
	 $(PYTHON) tdd/fuzz/run.py --engine qemu --seed $(ISA_FUZZ_SEED) \
	    --count $(ISA_FUZZ_COUNT) --repeat 2 --jobs $(TEST_JOBS) \
	    --workdir "$$workdir" \
	    > $(ISA_FUZZ_LOG) 2>&1; \
	  rc=$$?; \
	  grep -E "^run: [0-9]+/[0-9]+ 例通过" $(ISA_FUZZ_LOG) || true; \
	  if [ $$rc -ne 0 ]; then tail -20 $(ISA_FUZZ_LOG); \
	    if [ -d "$$workdir" ]; then kept="kept: $$workdir"; \
	    else kept="not created: $$workdir"; fi; \
	    echo "check-isa-fuzz: FAIL (rc=$$rc; workdir $$kept)"; exit $$rc; fi; \
	  case "$$workdir" in */harness/isa-fuzz/*) : ;; \
	    *) echo "check-isa-fuzz: ERROR: 拒绝删除非预期路径: $$workdir"; exit 1 ;; esac; \
	  rm -rf "$$workdir"; \
	  echo "check-isa-fuzz: PASS（workdir 已删: $$workdir）"

# 签名区「槽 → 期望值」生成器（``；执行门控 `check-inst-sig` 已退役，
# ``）：同一份 `tdd/data/inst-signature/` 的槽级判据由 L2 `check-idl`
# 承担（每方对 `expected.tsv` 逐槽 + 互比）。本目标只重生成数据，不跑 QEMU。
inst-signature-data:
	@$(PYTHON) tdd/tools/inst/check_inst_sig.py --write

# ── 生成物管理 + 回归运行（P6）─────────────────────────────────────
# 生成物根 = `test_artifacts_dir`（`userland/.manifests.toml` 的 `[install_dirs]`，禁硬编码）。
# scope → 目录的**映射表**单一真源 = `tdd/tools/manage_tests.py`（`SCOPE_MAP`）；
# 顶层出现未归属目录 ⇒ 红（防新产物目录悄悄长出）。
TESTS_ROOT ?= $(TEST_ARTIFACTS_DIR)
SCOPE ?=
DRY_RUN ?=
PRODUCER ?=
INJECT ?=
LONGRACE_DATE ?=
LONGRACE_DRY_RUN ?=
LONGRACE_ALLOW_OVERWRITE ?=
LONGRACE_MACHINE_ID ?=
LONGRACE_MEMBERS ?=
LONGRACE_SINGLETONS ?=
LONGRACE_THRESHOLD ?=
LONGRACE_ONLY_MEMBER ?=
LONGRACE_TIMEOUT_FACTOR ?=
LONGRACE_KEEP ?=
MARATHON_MODE ?= list

# make clean-tests SCOPE=inst|arch|unit|tset|longrace|l3|all [DRY_RUN=1]
_locked-clean-tests:
	@$(PYTHON) tdd/tools/manage_tests.py clean --scope "$(SCOPE)" --root "$(TESTS_ROOT)" $(if $(DRY_RUN),--dry-run,)

# make test-repro SCOPE=... [DRY_RUN=1] [PRODUCER='...'] [INJECT='...']
# 两次生产 + md5 逐文件比对；产物数 == 0 ⇒ 红（比较不为空）。
_locked-test-repro:
	@$(PYTHON) tdd/tools/manage_tests.py repro --scope "$(SCOPE)" --root "$(TESTS_ROOT)" $(if $(DRY_RUN),--dry-run,) $(if $(PRODUCER),--producer "$(PRODUCER)",) $(if $(INJECT),--inject "$(INJECT)",)

# make longrace  —— **由主会话** `setsid nohup make longrace > log 2>&1 &` 启动
# （本目标不自带 nohup，避免嵌套）；成员 = tset full×3 + 长 arch + gem5 SE×3 + gem5 FS；报告只读落
# `<TESTS_ROOT>/longrace/<YYYY-MM-DD-HH>/`（manifest.tsv / meta.json / run.log）。
# 独立锁（`LONGRACE_LOCK`，不在 `GATE_LOCKED_TARGETS` 内）⇒ 回归运行不阻断 L1/L2/L3。
# `LONGRACE_MEMBERS='scope:suite=cmd'` 只跑单个成员（自测/分片）；`LONGRACE_MACHINE_ID`
# 覆盖 meta.machine_id（默认 hostname）。
_locked-longrace:
	@GATE_LOCK="$(GATE_LOCK)" $(PYTHON) tdd/tools/longrace.py --root "$(TESTS_ROOT)" $(if $(LONGRACE_DATE),--date $(LONGRACE_DATE),) $(if $(LONGRACE_DRY_RUN),--dry-run,) $(if $(LONGRACE_ALLOW_OVERWRITE),--allow-overwrite,) $(if $(LONGRACE_MEMBERS),--member "$(LONGRACE_MEMBERS)",) $(if $(LONGRACE_MACHINE_ID),--machine "$(LONGRACE_MACHINE_ID)",) $(if $(LONGRACE_SINGLETONS),--singleton-json "$(LONGRACE_SINGLETONS)",) $(if $(LONGRACE_THRESHOLD),--threshold "$(LONGRACE_THRESHOLD)",) $(if $(LONGRACE_ONLY_MEMBER),--only-member "$(LONGRACE_ONLY_MEMBER)",) $(if $(LONGRACE_TIMEOUT_FACTOR),--timeout-factor "$(LONGRACE_TIMEOUT_FACTOR)",) $(if $(LONGRACE_KEEP),--keep,)

# 兼容别名（deprecated）：旧脚本仍可用，等价于 longrace。
night-run: longrace
	@echo "night-run: DEPRECATED — use 'make longrace' (alias kept for existing scripts)" >&2
.PHONY: night-run

# make marathon —— 只列/只跑「单例墙钟超阈值」的长尾集合（用户单独启动）。
# MARATHON_MODE=list（默认，打印清单）/ run（执行该集合）。
# 单例墙钟与阈值来自 --singleton-json / --threshold（与 longrace 同一口径）。
_locked-marathon:
	@GATE_LOCK="$(GATE_LOCK)" $(PYTHON) tdd/tools/longrace.py --marathon "$(MARATHON_MODE)" --allow-dirty --root "$(TESTS_ROOT)" $(if $(LONGRACE_DATE),--date $(LONGRACE_DATE),) $(if $(LONGRACE_SINGLETONS),--singleton-json "$(LONGRACE_SINGLETONS)",) $(if $(LONGRACE_THRESHOLD),--threshold "$(LONGRACE_THRESHOLD)",) $(if $(LONGRACE_ONLY_MEMBER),--only-member "$(LONGRACE_ONLY_MEMBER)",) $(if $(LONGRACE_MEMBERS),--member "$(LONGRACE_MEMBERS)",) $(if $(LONGRACE_MACHINE_ID),--machine "$(LONGRACE_MACHINE_ID)",)

marathon:
	+@$(GATE_LOCK_TOOL) run --lock "$(LONGRACE_LOCK)" --wait $(LONGRACE_LOCK_WAIT) --failfast $(GATE_LOCK_FAILFAST) --target marathon -- $(MAKE) -f $(firstword $(MAKEFILE_LIST)) --no-print-directory GATE_LOCK=$(LONGRACE_LOCK) _locked-marathon
.PHONY: marathon _locked-marathon

# make check-longrace-report —— **按需诊断**（观测口径，**不入**里程碑收口；用户 2026-11-06
# 裁定 A）：报告**存在性 + 结构 + 结果**（不跑长套件）；未跑回归运行 ⇒ 明确 FAIL（不是 SKIP）。
# `LONGRACE_DATE=` 指定日期，默认最新。
check-longrace-report:
	@$(PYTHON) tdd/tools/check_longrace_report.py --root "$(TESTS_ROOT)" $(if $(LONGRACE_DATE),--date $(LONGRACE_DATE),)

# 兼容别名（deprecated）：旧脚本仍可用，等价于 check-longrace-report。
check-night-report: check-longrace-report
	@echo "check-night-report: DEPRECATED — use 'make check-longrace-report' (alias kept for existing scripts)" >&2
.PHONY: check-night-report

# make marathon —— 列/跑 marathon 集合（见 _locked-marathon）。

# make check-l3-report —— 里程碑层：L3 报告**存在性 + 结构 + 四 scope 覆盖 + 结果**
# （不跑长套件）；未跑 L3 ⇒ 明确 FAIL（不是 SKIP）。`L3_STAMP=` 指定戳，默认最新。
check-l3-report:
	@$(PYTHON) tdd/tools/check_l3_report.py --root "$(TESTS_ROOT)" $(if $(L3_STAMP),--stamp $(L3_STAMP),)

# 并行度（用户 2026-11-30 修订）：构建固定 32；测试用「核数 × 3/4」（64⇒48 / 40⇒30；不得手写 8/16 之类的经验值）
NPROC := $(shell nproc 2>/dev/null || echo 4)
JOBS ?= 32
TEST_JOBS ?= $(shell expr $(NPROC) \* 3 / 4)

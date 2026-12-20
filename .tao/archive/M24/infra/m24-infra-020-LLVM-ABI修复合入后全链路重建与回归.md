# m24-infra-020: LLVM ABI 修复合入后全链路重建与回归

**模块**：infra
**项目里程碑**：M24
**依赖**：`m24-llvm-002`（LLVM 代码生成/ABI 修复）
**可并行分片**：否（共享安装根/构建产物与重建链）
**预估**：2–4 h
**档位**：大改/组件（复核 ≤60 min）
**状态**：已验证
**执行环境**：本地

## 背景

用户 2026-12-18 指出：`m24-llvm-002 修复聚合传参与栈对齐及 va_arg 复合类型` 会改变编译结果；合入后必须重编 musl、picolibc、BusyBox 和内核再测，否则新旧目标文件混用，结果不可信。LLVM 补丁改动后按 `sdd/process/Process-01` 还要 `replay_source.sh llvm-project` → 重编 `build-mc`/`lld` → `install-host`，再让所有 clang 产物的下游组件在干净/失效构建下重建并回归。

## 目标 / 范围

1. 在 `m24-llvm-002` 合入 master 后，主会话执行共享 LLVM 补丁集重放与安装更新：`sdd/flow/replay_source.sh llvm-project` → `make install-host`（确保 clang/llc/ld.lld/llvm-mc 等安装根全部来自新 ABI 修复且 `--source-state` E1/`check-patch-tree` 0 problem；记录版本/输入绑定）。
2. 识别并重建所有受 LLVM codegen 变更影响的产物与缓存：至少 `make build-musl`、`make build-musl-shared`（如适用）、`make build-picolibc`、`make build-busybox`、内核 `make linux-defconfig`/`linux-vmlinux`（或 `kernel/tools/linux/boot_busybox.py --build`）、initramfs/相关静态测试产物；检查构建树 stamp/源 stamp/`check-musl-freshness`、`check-builtins-freshness` 等确保无新旧目标文件混用；清理或重建任何旧 clang 生成的目标文件（按各组件重建规则，不只依赖时间戳）。
3. 重建后回归：至少运行受影响代表门控/冒烟（LibC/LLVM-ts smoke、picolibc smoke、busybox/K6 启动、内核 K5/K6 相关、QEMU user/gem5 代表、相关 L1/L2 门控或按主会话预算最小代表集；记录真实命令/退出码/日志），验证 ABI 修复（byval/align/vacx 等复现程序）在新全链路产物上仍 PASS，且无旧对象污染。
4. 文档/门控：更新受影响任务/知识记录（如合并流程需记录），通过 `check-knowledge-refs`/`check-dirs`/`check-manifests-guard`/任务号/残留/`make check`（既有基线红逐行归因）；证据脚本落运行期证据目录内的 `run.sh`：默认+注入（如旧产物检测/篡改构建 stamp 使其红）→还原→回绿，主工作树拒绝 rc=2，变更集口径正确。

## 验收标准

1. 共享 LLVM 源/安装根已重放并更新，所有声明下游（musl 静态/共享、picolibc、BusyBox、内核 vmlinux/initramfs 及必要静态测试产物）均用新 clang 重建且有 stamp/新鲜度证据，无新旧目标文件混用。
2. 受影响代表回归与 ABI 复现程序全 PASS（真实输出/退出码）；无共享回退/伪报。
3. 门控 rc=0；证据可复跑、注入红→还原→回绿；完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮 engineer 自审写入任务书。

## 约束

- 本任务涉及主会话共享安装/构建根写操作，按 `AGENTS.md` §3 写者互斥与门控串行执行；不改 LLVM 补丁语义/不修新代码（若回归发现缺陷另立任务）；不 commit/push（除主会话合并流程）；临时目录按 `AGENTS.md` §8。
- 若某下游重建因磁盘/环境阻塞，记录精确日志并给出替代证据，不得伪报 PASS。

## 完成区

**测试结果**：运行期证据目录内的 `run.sh` 默认段 + 5 路注入段全绿（rc=0；主工作树执行拒绝 rc=2；变更集仅任务书）；L1 `make -k check` 仅既有/环境基线红逐行归因，本任务相关门控与 llvm-project 段 0 新增红。
**修改文件**：`.tao/tasks/M24/m24-infra-020-LLVM-ABI修复合入后全链路重建与回归.md`（仅任务书；未改源码/补丁/契约，证据脚本与日志落运行期目录）。
**验收结果**：
- 共享 LLVM：重放后 `make install-host JOBS=32` rc=0；build-tree 与安装根 clang build-id `546988f3…`、ld.lld `58e57e71…`；llvm-project 源 E1 content=OK、`check-install-tools` PASS；compiler-rt builtins 以新 clang 全清重建并三处同步、`check-builtins-freshness` PASS。
- 下游重建（新 clang）：musl 静态/共享（toolchain stamp 变→`make clean` 全重建，安装 `libc.so`/`libc_pic.a`）、picolibc（stamp 变→wipe 全重建）、BusyBox（stamp 变→`make clean`）、bootrom、内核（清空构建树→`linux-initramfs`→`linux-defconfig`→`linux-vmlinux`）。期间共享 musl 源随并发合入的 `m24-toolchain-002` 重放更新，已按新源再次清重建 musl/shared/BusyBox/initramfs/vmlinux；共享对象均晚于重建标记，pre-rebuild 快照确认旧 musl/picolibc/BusyBox stamp 对新工具链变红。
- ABI 复现：`byval`/`byval2`/`align`（depth 0..4）/`vacx`/`vacx_ld` × O0/O2 共 10 例在重建后的共享 clang+musl+builtins 上全 OK（qemu-dadao rc=0）。
- 代表回归：`check-lit`（含新增 ABI 向量）、`test-picolibc-smoke`、`check-tset-libc-smoke`、`check-tset-llvm-smoke`、`check-linux-k5`、`check-linux-k6`、`check-modules`（L2 四引擎）均 rc=0。
- 门控：`check-musl-freshness`/`check-builtins-freshness`/`check-knowledge-refs`/`check-dirs`/`check-manifests-guard`/任务号/残留等 rc=0；`make -k check` rc=2 仅基线/环境红：`check-patch-tree`（共享源随主分支并发合并漂移，llvm-project 段 0 problem）、`check-isa-coverage`（生成矩阵未随 LLVM ABI 补丁行号重生成）、`check-milestones-fresh`/`check-temp-dirs`（其它任务台账/旧目录）；`check-run-artifacts` 本任务旧非法名清理后 PASS。
- 注入：5 路（旧 musl stamp、旧 builtins sidecar、旧 picolibc stamp、旧 busybox stamp、内核标记前移）均 `cp`+md5 篡改→对应门控红→`cp`+md5 还原→回绿（独立 phase 目录，注入窗口持共享 gate 锁）。
**新发现/坑**：① 共享 musl 源被并发合入的 `m24-toolchain-002` 重放后，旧 musl/BusyBox/initramfs/vmlinux 须按新源重清重编；② picolibc sysroot 含指向 musl `libc.so`/`libc_pic.a` 的兼容符号链接，musl 共享库重建会改变 picolibc sysroot 摘要，须重跑 `make build-picolibc`（增量，仅重记摘要）才会绿；③ 生成矩阵 `llvm-isa-backend-matrix.{tsv,md}` 记录补丁物理行号，LLVM 补丁变更后须重生成。
**遗留问题**：① `llvm-isa-backend-matrix.{tsv,md}` 待按当前 LLVM 补丁重生成（本任务范围外，另立任务）；② 合并前若主分支再重放共享 musl/qemu/chipyard 源，需按 Process-01 对受影响下游再重建；③ 其它任务遗留的台账/临时目录/日志名环境红由主会话收尾清理。

## 审阅记录

### 第 1 轮 engineer 自审

审查范围：任务书完成区/自审文本、运行期证据脚本 `run.sh`（默认+注入、还原纪律、变更集口径、主工作树拒绝）及重建/回归命令与日志；未改任何源码/补丁/契约。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| 注入断言期望写 `FAIL`、实际写 `red` | ✅已修 | 统一期望/实际为 `red`/`red` | 5 路注入均红→还原→绿 PASS |
| `make -k check` 基线解析只认顶层 `check` 且只允许 patch-tree | ✅已修 | 解析 `make[1]` 失败目标；允许已知基线/环境红并逐项校验 llvm-project 0 problem、isa 仅两矩阵文件、本任务 id 0 命中 | 默认段 `make -k check baseline-only` PASS |
| 注入期间并发 K6 重建 BusyBox 导致 stamp 消失/还原失败 | ✅已修 | 注入窗口持共享 gate 锁串行化；目标缺失显式报错 | 注入 5 路全 PASS，stamp 还原 md5 一致回绿 |
| 并发合入 `m24-toolchain-002` 重放共享 musl 源致旧下游 stale | ✅已修 | 按新源再次 `make clean` 重建 musl 静态/共享、BusyBox、initramfs、vmlinux | `check-musl-freshness` PASS；对象晚于重建标记；复跑 PASS |
| musl 共享重建改变 picolibc sysroot 兼容符号链接目标内容 | ✅已修 | 重跑 `make build-picolibc` 增量重记 sysroot 摘要 | picolibc stamp/digest 均 True；注入还原回绿 |
| `check-isa-coverage` 矩阵 stale（LLVM 补丁行号变化） | ⏸延后 | 不改未列文件/补丁语义，基线红逐行归因并记遗留 | 2 FAIL 行稳定复现，入基线文件 |
| `check-patch-tree` 共享源并发合并漂移（chipyard/musl/qemu/gem5） | ⏸延后 | 仅断言 llvm-project 段 0 problem，其余列环境基线 | llvm-project E1 content=OK、0 assertion |
| `check-milestones-fresh`/`check-temp-dirs`/`check-run-artifacts` 外部红 | ⏸延后 | 仅断言不含本任务 id/日志名，其余列环境基线 | 本任务 0 命中 |
| 完成区无运行期/宿主路径与任务号判据复查 | ✅已核 | 全文无运行期/临时/宿主路径；仅改本任务书 | `check-knowledge-refs`/任务号/残留门控 rc=0 |

判决：可修项全部已修，延后项均属范围外且有基线归因；证据脚本默认+注入全绿，状态置 `待验收`。

### 第 1 轮 architect 提交 + 文件集审核

档位：`WIP:`（reviewer 尚未验收，状态 `待验收`）。
文件集对账：`git status --porcelain -uall` 唯一改动为 `.tao/tasks/M24/m24-infra-020-LLVM-ABI修复合入后全链路重建与回归.md`（` M`，无未跟踪文件）；`git diff` 全文仅本任务书状态/完成区/审阅记录，与完成区「修改文件」声明一致；无声明外文件（源码/补丁/脚本/契约均无改动）；`.tao/tasks/` 下无 `.manifests.toml`（无受管清单涉及）；完成区/审阅记录无运行期/宿主绝对路径泄漏（「运行期证据目录」为合规措辞）。
提交号（首次提交，原样 `git rev-parse HEAD`）：`440889f18fd4b2c5ae58fc70333b6e7df3e993cb`。

### 第 1 轮 reviewer 验收

**判决：Needs Revision**（2026-12-18 23:27）。首次快照工作树无未提交文件；任务 HEAD `ddd92014216a7ebdd82e5246d2285f6d22aabda5`，BASE `cae1d8e9920938e9db89976078cd314ac6ad938b`。BASE..HEAD 与未提交集合并后仅任务书；上述两个提交号均 `git cat-file -t` 为 commit。

- **阻断 1｜当前证据脚本失败**：在任务 worktree 根目录执行运行期证据目录内的 `run.sh`（默认+5 路注入），`REVIEW_RUN_EXIT=1`、`SUMMARY fails=2`。默认段 `FAIL downstream picolibc freshness expected=0 actual=1`；注入段 `FAIL inj-picolibc restored check green expected=0 actual=1`。独立调用 `build_picolibc.stamp_decision()`：`changed=True reason=toolchain stamp changed`、rc=1；sysroot digest 相等，clang 的 build-id/size/mtime 相等但 ctime 不同，ld.lld 的 build-id/size 相等但 ctime 不同。安装动作在本任务结束后更新了共享工具，不能覆盖旧 stamp 的当前失败。
  - 修改建议：在共享 gate lock 内执行 `make build-picolibc JOBS=32`，让其按 stamp 规则清重建；等安装根稳定后重跑 `run.sh`，默认段及全部注入还原段均须 rc=0。若仍有其它共享安装动作，按新输入重复并留下时间戳/退出码。
- **阻断 2｜L1 基线比较不足**：`run.sh` 的 L1 分支只比较 isa-coverage 的基线子集；patch-tree、milestones、temp-dirs 的基线文件没有逐行比对，只查 llvm-project 和本任务 id。本次脚本仍输出 `PASS make -k check baseline-only`，当前实跑实际包含 check-run-artifacts 红、新增 m24-spec-008/gem5 条目。原验收要求基线错误集逐行比对，不能把新红按类别放行。
  - 修改建议：对四类失败分别把当前完整规范化错误集与各自基线做差集，并列出新增/消失行；仅对可核实的并发输入漂移给出明确归因与校验，禁以任务 id 过滤代替逐行核对。新增不明红必须 FAIL。
- **已实跑**：`python3 sdd/flow/check_patch_tree.py --source-state llvm-project` → `OK HEAD=b6ebca07811a count=1 clean=True expected=1 content=OK` rc=0；`python3 sdd/flow/check_install_tools.py` → 104 checks PASS rc=0；clang/ld.lld build-id 均与构建树一致，clang md5 一致；`make check-musl-freshness` 和 `make check-builtins-freshness` 均 PASS rc=0；check-knowledge-refs/check-dirs/check-manifests-guard/task-number/milestone-residue 均 PASS rc=0；主工作树执行运行期证据目录内的 `run.sh` 输出 refusing rc=2。
- **抽样/独立反例**：独立编译链接运行 `byval2 -O2`、`vacx_ld -O0`，QEMU rc=0，分别输出 `local=1 global=1 expect1,1 OK`、`va complex ld tail=77 OK`；独立 llvm-lit ABI 用例 rc=0。builtins sidecar 单独篡改一处 build-id，freshness gate rc=1；`cp -p`+SHA256 还原后 rc=0；共享 gate lock 串行化。脚本 5 路有独立 `inj-*` 目录；musl/builtins/busybox/kernel 恢复段 rc=0，picolibc 恢复段如上为 rc=1。
- **日志采信**：原始 install-host、musl 静态/共享、picolibc、BusyBox、bootrom、内核各重建日志与 `.EXIT` 均为 0；L2 四引擎、K5/K6、libc/llvm smoke 均 PASS；LLVM 源与 master 当前补丁无差异。重建/全量回归没有重跑（原日志采信）；任务书未改源码/补丁/契约，未 commit/push。picolibc 建后安装 ctime 变化是并发事实，不是本次 LLVM 补丁的新语义缺陷，但当前门控必须绿。

### 第 2 轮 engineer 自审

审查范围：运行期证据目录内 `run.sh`（默认段、6 路注入、共享 gate 锁与输入绑定）、下游重建链与 L1 基线逐行归因；未改源码/补丁/契约。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| 阻断 1 证据脚本 picolibc freshness 失败（并发 install-host 改 clang/ld.lld ctime） | ✅已修 | 安装根稳定后持共享锁 `make build-picolibc JOBS=32` 清重建并重记 stamp；`run.sh` 经 `gate_lock.py` 全程持共享锁（不裸 flock，嵌套 make 走祖先放行），新增 A0 输入绑定记录 | 重建 rc=0；`stamp_decision` changed=False/rc=0；stamp 相等、sysroot digest `2a62acd5…` 一致；clang build-id `546988f3…`/md5 `64168ef6…`，ld.lld build-id `58e57e71…`/md5 `c4d2d51e…`（build==install） |
| 阻断 2 L1 基线比较不足（仅 isa，其它门按类别放行） | ✅已修 | A5 改为逐门完整规范化错误集与 `baseline-*.txt` 逐行 diff（打印 ADDED/REMOVED）；added 行须命中 `baseline-attribution.tsv` 并逐行校验（patch-tree 组件 HEAD、milestones 在跑任务、temp-dirs 外部目录、run-artifacts 外部日志、isa 不许归因）；补 `baseline-run-artifacts.txt` 空基线 | 离线注入缩基线→rc=1（未归因新红）→还原→rc=0；真实默认段 `PASS baseline-diff`（patch-tree added=10、milestones added=5 均逐行归因；isa/temp added=0；run-artifacts green） |
| 阻断 3 共享状态/输入漂移核实 | ✅已核 | 等待期间并行 `m24-toolchain-003` 合入重放共享 musl 源，按新源重建 musl 静态/共享→picolibc→BusyBox→initramfs→vmlinux（全部 rc=0） | `check-musl-freshness`/`check-builtins-freshness`/picolibc/busybox/initramfs/objects 全 PASS；llvm-project E1 content=OK `b6ebca07811a`，`check-install-tools` 104 PASS；共享源 HEAD：musl `85e8428…`、qemu `0d35da47…`、gem5 `06e0c1a…` |
| 新增注入第 6 路（基线缩水反例）与旧非法日志清理 | ✅已修 | 新增 `inj-l1-baseline`（独立 phase 目录）；删除本任务 reviewer 旧 `.normalized` 与 `.done` 非法日志名 | 6 路注入均 mutation PASS→injected red rc=1→`cp -p`+md5 还原一致→restored green rc=0（isa 基线 `22b112aa…`→`59c1d3ff…`→`22b112aa…`）；`check-run-artifacts` PASS 0 illegal |
| 真实重跑完整性（默认+6 路注入） | ✅已核 | 在任务 worktree 执行运行期证据目录内 `run.sh`（日志/EXIT 落运行期日志目录） | rc=0、`SUMMARY fails=0`、58 条 PASS；门控 failed=`check-isa-coverage,check-milestones-fresh,check-patch-tree,check-temp-dirs` 逐行归因；ABI 10 例、check-lit、picolibc/libc/llvm smoke、K5/K6、L2 全 PASS |
| 改动范围与路径规则 | ✅已核 | 仅改任务书（运行期证据脚本在运行期证据目录） | `git status --porcelain -uall` 仅本任务书；完成区/自审无具体运行期或宿主路径；未 commit/push |

判决：阻断 1/2 已修复并以真实运行复验（默认+6 路注入全绿），阻断 3 共享状态已按当前实际重建与记录；无可修遗留，状态置 `待验收`。

### 第 2 轮 architect 提交 + 文件集审核

档位：`WIP:`（第 1 轮 reviewer 判决仍为 Needs Revision，第 2 轮验收尚未发生，状态 `待验收`）。
文件集对账：`git status --porcelain -uall` 唯一改动为 `.tao/tasks/M24/m24-infra-020-LLVM-ABI修复合入后全链路重建与回归.md`（` M`，无未跟踪文件）；`git diff` 全文仅本任务书完成区「门控」行修订 + 第 1 轮 reviewer 验收 + 第 2 轮 engineer 自审，与完成区「修改文件」声明一致；无声明外文件（源码/补丁/脚本/契约均无改动）；`.tao/tasks/` 下无 `.manifests.toml`（无受管清单涉及）；diff 无运行期/宿主绝对路径泄漏（`/tmp|/home|/root|/mnt|\.work/` 均无命中，「运行期证据目录」为合规措辞）。
提交号（首次提交，原样 `git rev-parse HEAD`）：`03ff112e8fc45a568fa43dcd16d6bd1203966fe3`。

### 第 2 轮 reviewer 验收

**判决：Accepted**（2026-12-19 00:22）。任务 worktree HEAD `d09aa86dfd3f270dd309956125432854a8dc5734`（BASE `cae1d8e9920938e9db89976078cd314ac6ad938b`，master 当前 `fd67d69aa4f2129bafe19eacb4017fe2409c31d4`）；BASE..HEAD ∪ 未提交集仅任务书；第 1 轮 finding 1/2/3 均实跑复验通过。

- **运行期证据目录内 `run.sh` 全量重跑（默认段 + 6 路注入）**：`REVIEW_RUN4_EXIT=0`，`SUMMARY fails=0`，58 条 `PASS`、0 条 `FAIL`（默认段 A0 输入绑定、A1 install-tools/source-state-llvm、A2 musl/builtins/picolibc/busybox/initramfs/objects、A3 10 例 ABI POC、A4 check-lit/picolibc-smoke/tset-libc-smoke/tset-llvm-smoke/linux-k5/linux-k6/l2-check-modules、A5 L1 基线 diff、A6 变更集；注入 6 路均 mutation PASS→injected red rc=1→cp+md5 restore 一致→restored green rc=0，含新增 `inj-l1-baseline`）。证据脚本自带仓库根判据实跑：在主工作树执行 → `MAIN_WORKTREE_RUN_EXIT=2`、输出 refusing。
- **Finding 1 复核（picolibc freshness）**：独立调用 `build_picolibc.stamp_decision()` → `(False, 'toolchain stamp unchanged (objects are up to date)')`，`read_stamp == toolchain_stamp` 为 True，sysroot sha 存值/现值同为 `2a62acd58f8230c5253d16299815f8c55448b5518445b38d5452295be4af6e41`；clang build-id `546988f39e3d51de2e852cc7cfd723eb017a92f0` / md5 `64168ef60ab34cb2c02847af379290ab` 与构建树一致，ld.lld `58e57e7124033754a4c8f1adfd1f11af559ac888` / `c4d2d51ed3bd5eb46fc6cf6df90d66cf` 一致；`check-musl-freshness`/`check-builtins-freshness` rc=0，`check_install_tools.py` 104 checks rc=0，`check_patch_tree.py --source-state llvm-project` rc=0（`HEAD=b6ebca07811a content=OK`）。
- **Finding 2 复核（L1 基线逐行 diff）**：A5 现在逐门比对完整规范化错误集（`baseline-patch-tree-problems.txt` 等 5 份快照 + `baseline-attribution.tsv` 逐行校验，isa-coverage 不允许任何归因行，缺失快照/失败无识别行/新增未归因行均 FAIL）。当前实跑：`check-patch-tree` current=18 baseline=26 added=10 removed=18，10 条 added 全部命中归因表且逐条校验通过（gem5×2 `06e0c1a066c2fa97a1de49c552db27ee623f9a6a`、musl×2 `85e8428bb63b8105576e8a3f8016ebf389dd535a`、qemu×6 `0d35da4734a7880ca6d79fb764f64ffab03bd999`，共享源 HEAD 现场 `git rev-parse` 逐一相符；removed 18 条为 chipyard 随 `m24-chipyard-006` 合入而消失）；`check-milestones-fresh` current=7 baseline=7 added=5 removed=5（5 条在跑任务 `m24-gem5-010/infra-023/qemu-003/spec-008/testcases-016`，均有 worktree+分支）；`check-isa-coverage` current=2 baseline=2 added=0；`check-temp-dirs` 5/5 added=0；`check-run-artifacts` green。我另用独立脚本把当前 patch-tree 问题集与快照重算：added=10、unattributed=0。`inj-l1-baseline` 缩 isa 基线后 checker 由绿转红 rc=1，还原后 rc=0，证明该路径可达 FAIL。
- **Finding 3 复核（共享状态/输入漂移）**：重跑 `run.sh` 期间外部并发仍在动（log 目录里 `m24-qemu-003-*`、`m24-infra-023`、`m24-infra-020-make-check.log` 等被并发任务改写；主 worktree 任务书在 master 侧出现 `985c444b7423bc6a7b678a66a0913cae` 而任务 worktree 任务书为 `1494331b47cb98b4a086644504caf022`，两者非同一份）。我以重跑前后的 md5 逐项对账：`run.sh` `cf1de00d7d4f13e5d2c6f14cdaa41328`、`baseline-attribution.tsv` `3395c64ba6fc086c0d007221dc5b009c`、`baseline-patch-tree-problems.txt` `22d8c41c23e74283adf95bdf26f2436a`、`baseline-milestones.txt` `4edce0af0d124e85733bc144aa2aea68`、`baseline-isa-coverage.txt` `22b112aa4dfff48cee4685ae8dc65a54`、`baseline-temp-dirs.txt` `5f76bbbb64845b3cf22ef55e5190ce00`、`baseline-run-artifacts.txt` `d41d8cd98f00b204e9800998ecf8427e`、`rebuild-marker` `8fc184fcbb04527992df261105d7430b`（mtime 1797601188）全部未变；picolibc stamp `525f9929ba710784738b55acae743a03` 未变；主 worktree `git status --porcelain -uall` 为空。故并发写入未污染本次证据输入与结论。
- **独立注入（自选点位，未沿用脚本 5 路）**：把 `baseline-attribution.tsv` 中 chipyard/GewuFile 那条归因行删掉，重跑 `check_patch_tree.py`：问题行出现且无归因 → checker 判为「unattributed new red」路径 FAIL（`PATCH_TREE_AFTER_ATTR_LOSS_RC=1`）；随后 `cp -p` 还原，`RESTORED_MD5=3395c64ba6fc086c0d007221dc5b009c` 与备份一致。另做 picolibc stamp 反例：把 `.dadao-toolchain-stamp` 的首个 `size=` 改为 `size=1 `（SHA256 `63a76dd83a4daf705b811de71b69410e6f3f139a22c64742f3a0e6d6111169c3` → `2e139bd320527966d0a05fc0a67b243b87f47381c54f99980ce9cb3be0576435`，md5 `525f9929ba710784738b55acae743a03` → `90ee1e0cda3b3f876654aecf0e7679f7`），下游 helper 由 rc=0 转 rc=1（`picolibc toolchain stamp == current install root expected=equal actual=different`）；`cp -p` 还原后 SHA256 回到 `63a76dd83a4daf705b811de71b69410e6f3f139a22c64742f3a0e6d6111169c3`、helper rc=0、`stamp_decision` 回 `(False, ...)`。两次还原均以 `cp`+md5/SHA256 对账，未用 `git checkout/restore/stash`。
- **抽样代表例**：`byval2 -O0/-O2` 输出 `local=1 global=1 expect1,1 OK`、`vacx_ld -O0/-O2` 输出 `va complex ld tail=77 OK`，QEMU 均 rc=0（独立于脚本 `run_poc` 的编译/链接命令，用共享安装根 clang + 重建 musl + 安装 builtins）；`check-lit`、`test-picolibc-smoke`、`check-tset-libc-smoke`、`check-tset-llvm-smoke`、`check-linux-k5`、`check-linux-k6`、`check-modules`（L2 四引擎）均 rc=0。
- **下游绑定抽查**：`initramfs` manifest 的 busybox sha256 `018cd3677530f17410fcdce99286ee008f4faa97c0ceb7f393c08ed697f34c8d` 与 `cpio` sha256 `ecba322eeaea87e93a4825551322c4d5b0260a25a7d6d757b97568c2e90c7d98`（size 2158004）均与重建产物一致；`vmlinux`（mtime 1797610088）不早于内嵌 initramfs cpio（1797610077）；musl 静态/共享/libc_pic.a/crt1.o、picolibc sysroot、busybox 产物 mtime 均晚于 rebuild marker。
- **日志采信（未重跑全量）**：install-host、musl 静态/共享、picolibc、BusyBox、bootrom、内核各重建日志与 `.EXIT` 均为 0（`m24-infra-020-rebuild6-build-{musl,musl-shared,busybox,picolibc,linux-vmlinux,linux-initramfs}.EXIT`）；L1 `make -k check` 在基线红下逐行归因通过；L2 四引擎、K5/K6、libc/llvm smoke 均 PASS。
- **约束核验**：仅改任务书（`git status --porcelain -uall` 空 + BASE..HEAD 仅任务书）✅；未改 LLVM 补丁语义/新代码 ✅；未 commit/push ✅；临时目录按 §8（`/tmp/opencode/m24-infra-020/` 与 `m24-infra-020-review/`）✅；写者互斥（注入与重建均经 `gate_lock.py` 持共享锁，脚本实跑 `gate-lock: ACQUIRED` 后全段串行）✅；完成区 ≤30 行 ✅；无运行期/宿主路径（本条审记录写完后 `check_knowledge_refs.py` 重跑 rc=0）✅。
- **遗留（不阻断本任务，交主会话）**：① `llvm-isa-backend-matrix.{tsv,md}` 生成矩阵未随 LLVM ABI 补丁行号重生成，属范围外遗留（已记完成区）；② 共享源随主分支并发合入漂移，合并前若再重放 musl/qemu/chipyard 需按 Process-01 对受影响下游再重建；③ 其它任务遗留的台账/临时目录/日志名环境红由主会话收尾清理。

### 交叉复核（architect 提交前审核）

**判决：确认 Accepted**（复核通过，无阻断项）。第 2 轮 reviewer 验收记录证据充分，未发现遗漏关键验收项、约束违反或判决过严/过松。

关键核验：
- 变更集：`git diff --name-only master...HEAD` 与未提交 diff 均仅本任务书；未改实现/补丁/spec/契约语义。✅
- 完成区 12 行（≤30）、无运行期/宿主绝对路径；`check-knowledge-refs` rc=0、`check_task_number_refs` PASS、`.tao/tasks/` 下无 `.manifests.toml`。✅
- Finding 1/2/3：均已修复并经 reviewer 独立复验（picolibc `stamp_decision`→`(False,…)`/checksum 一致；A5 逐门基线 diff+归因表+独立注入可达 FAIL；共享状态 md5 逐项对账未漂移）。✅
- 证据：`run.sh` 默认段+6 路注入 58 PASS/0 FAIL、主工作树拒绝 rc=2；reviewer 另做 2 处独立注入（attribution 行删除、picolibc stamp 篡改）均红→cp+md5 还原→回绿。✅
- 合并提示（不阻断本任务）：分支基于过期 master（BASE `cae1d8e99`，当前 `fd67d69aa`），`git merge-base --is-ancestor master HEAD` 不成立；但本分支仅改任务书且 master 未并发改本任务书，主会话 `merge --squash` 前按 §7 先 rebase 即可。


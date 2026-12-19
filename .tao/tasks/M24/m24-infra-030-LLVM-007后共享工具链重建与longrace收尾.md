# m24-infra-030: LLVM-007 后共享工具链重建与 longrace 收尾

**模块**：infra
**项目里程碑**：M24
**依赖**：`m24-llvm-007/008`、`m24-toolchain-004/005`、`m24-qemu-006`、`m24-chipyard-010/011/012/013`、`m24-gem5-011`、`m24-spec-009/010`（已合入并 replay，见 `db5b9c82a` 及之前提交）；长跑观测 `longrace` run1 结束（勿在长跑运行中替换共享安装根）
**可并行分片**：否（共享安装根/构建产物与节点同步）
**预估**：2–4 h
**档位**：大改/组件（复核 ≤60 min）
**状态**：已验证
**执行环境**：本地

## 背景

- `m24-llvm-007`（通用聚合返回按每 bank K=8 寄存器承载）、`m24-llvm-008`（栈重对齐/帧指针间接尾调用/sret 尾调用等复审修复）、`m24-toolchain-004/005`（musl TLS/栈最小值与 `PTHREAD_STACK_MIN=64KiB` 可用栈 + MemRAS 口径）、`m24-qemu-006`（QEMU PI futex/SRAM）、`m24-gem5-011`（gem5 FP 下溢 after-rounding、LR/SC 写内存清保留、prctl 子集）、`m24-chipyard-010/011/012/013`（GewuCache BRAM 单写口、RTL FP 下溢、页表物理访问 `PTWFAULT+PTWACCERR`、RTL 注释清理）等已合入 master 并 replay 共享源树（llvm/musl/qemu/gem5/chipyard 均 `--source-state` content=OK），但共享安装根 clang/ld.lld/llc、qemu 二进制、gem5 构建产物、chipyard Vast/Tiny 生成物与下游 musl/picolibc/BusyBox/bootrom/内核产物仍为旧代码；按 `Process-01` 与 LLVM ABI 修复合入后全链重建口径，需刷新安装根、重编 qemu/gem5 与 chipyard Vast/Tiny 验证、重建 musl 静态+共享/picolibc/BusyBox/bootrom/内核并回归（含 `m24-llvm-007/008` 新向量、`check_pi_futex`/`check_sram_oob` 等新 QEMU 回归、`m24-toolchain-005` 线程栈/`PTHREAD_STACK_MIN=64KiB` 验证、gem5 FP/LR/SC 与 chipyard PTWACCERR/RTL 注释清理后的重放校验）。
- `m24-infra-027` 启动的 longrace run1 已于 2026-12-19 17:11 结束：`EXIT=0`，报告目录 `.dadao/tests/longrace/2026-12-19-08`；`PASS (26 member(s) green; BUDGET_OVER; timeout=2)`（总墙钟 32823.317s > 预算 28800s）；无 FAIL 成员，2 个 TIMEOUT 为 `user-gem5-se-minor:llvm-ts`（8 例）与 `user-gem5-se-minor:ansibench`（2 例）连续 32400s 被截断，属 gem5 Minor 速度/超时预算已知观测（2026-12-18-08 同 3 成员 TIMEOUT），按 `m24-infra-027` 记录属观测非红项；7 个 noted（EXCLUDED/NOT-APPLICABLE/BLOCKED）非红；`liveness: worker_dead=0 node_unreachable=0 heartbeat_lost=0`，preflight/sync rc=0；可在本任务记录分诊后执行重建与节点同步。
- `m24-infra-027` 记录遗留：longrace 结束后需补一次 `sync_node_repo.sh` 使 7 节点 HEAD 与 master 一致（当前节点 `5700602db`，落后多个文档/工具/LLVM 补丁提交）。

## 目标 / 范围

1. longrace run1 已结束（`EXIT=0`，报告 `.dadao/tests/longrace/2026-12-19-08`）：读取报告复核通过/失败/TIMEOUT 成员并记录分诊结论（已知 2 个 gem5 Minor TIMEOUT 属观测）；若复核发现新红项，按 `AGENTS.md §4` 当日立任务或在本任务内修（仅当根因简单且明确属本任务范围，否则立新任务）。
2. 节点同步：`sdd/flow/sync_node_repo.sh` 同步 7 节点到当前 master，核 `head=master`、`dirty=0`、无 `[fail]`；复核 `preflight_nodes_source_state` 无 FAIL（期望计数现场派生），必要冒烟（不改节点仓库外内容）。
3. 共享工具链重建：
   - `make install-host JOBS=32`（llvm-008 后 clang/llc/ld.lld/llvm-mc/llvm-lit 等，核 build-tree == install-root md5/build-id，`check_install_tools.py` 全 PASS，`llvm-lit --version` 正常且 launcher `main()`）；重建共享 QEMU（`build-qemu` 及安装根副本，核 `.work/build/qemu` 与 `.dadao/cross-toolchain/bin` 下 qemu 二进制一致）；重建共享 gem5（按 `sim/gem5` 既有构建口径，核二进制/依赖真实产物）；重建/验证共享 chipyard 生成物（`WumingVastConfig`/`WumingTinyConfig` `make verilog`，核 `%Error=0`、RTL 注释清理/PTWACCERR 生效）；
   - 用新 clang 干净重建受影响下游：`build-musl`、`build-musl-shared`、`build-picolibc`、`build-busybox`、`build-bootrom`、内核清空构建树后 `linux-initramfs`→`linux-defconfig`→`linux-vmlinux`（按 `m24-infra-024` 相同口径；每步真实 rc/日志/EXIT，共享门锁串行）。
4. 回归与新鲜度：
   - `check-musl-freshness`/`check-builtins-freshness`/picolibc stamp/sysroot digest/busybox stamp/initramfs manifest/内核对象重建标记全 PASS；
   - 用共享安装根跑 `m24-llvm-007` 新增 mixed aggregate lit/E2E 与既有 HFA/i128/`ret_pair_abi`/`stack_f32_abi`/`abi_fixes` 代表（O0/O2），`check-lit` 224/225（仅既有基线 `data-directive-unique-set.s`）、`check-modules`（L2）最小代表、`make check`（L1）；
   - 回归共享 QEMU 新增项（`check_pi_futex`/`check_sram_oob` 等）、`m24-toolchain-005` 线程栈 `m18_pthread_probe` 完整链路（O0/O2 + libc-test 代表）、gem5 FP/LR/SC 新测试、chipyard `ptw-acc`/`arch-ptw` 代表与私有/共享 `check-patch-tree` 0 problem；`check-musl-freshness`/`check-builtins-freshness` 等新鲜度全 PASS。
   - 证据脚本落运行期证据目录内 `run.sh`：默认+独立注入（如篡改 stamp/工具链或测试期望→红→`cp`+md5 还原→回绿；主工作树拒绝 rc=2；变更集口径）；共享工具链/下游重建按 §4 长跑证据规则做输入绑定+抽样+独立反例（不重复全量多小时重建为 reviewer 义务，但证据须完整留痕）。
5. 完成区≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮自审写入任务书；只改本任务书（运行期重建/同步产物不入库）；不 commit/push；临时目录 `AGENTS.md §8`；日志命名规则；勿用裸 flock 包 make。

## 验收标准

1. longrace run1 结果已记录与分诊（EXIT/报告/红项处置）；7 节点同步到当前 master 且预检无 FAIL。
2. `make install-host` rc=0、build==install 绑定；下游 musl 静态/共享、picolibc、busybox、bootrom、内核全部用新工具链干净重建 rc=0；freshness 全 PASS。
3. 共享安装根回归：llvm-007 混合聚合新向量与既有 ABI 代表通过、check-lit/check-modules/L1 通过或既有基线红逐行归因；证据脚本默认+注入+主工作树拒绝 rc=2 合规。
4. 无 spec/contracts/组件补丁语义改动与版本号升级；完成区/审阅记录格式合规。

## 约束

- 允许改：本任务书、`.tao/knowledge/` 台账/记录（主会话放行）、运行期重建产物；不改源码/补丁/spec/contracts/版本号；不 commit/push（提交权归 architect）；不改 longrace 超时/预算/成员集合口径；硬件操作不涉及；节点只作评测执行；日志命名符合 `<任务号>-<用途>.log`。

## 完成区

**测试结果**：运行期证据目录内的 `run.sh` 默认段 103/103 PASS（rc=0）、注入段 21/21 PASS（合计 124/124）（5 路独立注入均红→`cp -p`+md5 还原→回绿）、主工作树拒绝 rc=2；longrace run1 EXIT=0、报告 `2026-12-19-08`、`PASS (26 member(s) green; BUDGET_OVER; timeout=2)`（32400s 截断仅 `user-gem5-se-minor:llvm-ts`/`ansibench`，fail=0、7 noted 非红、liveness 全 0、preflight 53/53、sync-artifacts rc=0）；诊断 `check-longrace-report` rc=1 的 5 条 case 集合差异与 2026-12-18-08 基线逐行同集（new=0），属已知 gem5 部分/超时观测；node sync 7/7 `head=4bc38b2d7 dirty=0` 无 fail，现场语料源预检 42/42 PASS（7×6 派生）。
**修改文件**：`.tao/tasks/M24/m24-infra-030-LLVM-007后共享工具链重建与longrace收尾.md`（仅任务书；运行期证据/日志不入库）。
**验收结果**：
- 共享工具链：`make install-host JOBS=32` rc=0（LLVM 3607 步 + QEMU 2438 步重建）；clang build-id `dfddb4a8dfc9bbdd5479fbf2d9e67f63ea6e5db1`/md5 `54b2badb…`，ld.lld `514d45ce…`/`b1bc3444…`，llc `d3142116…`，llvm-mc `c50da36e…`，build-tree==install-root；`check-install-tools` 108 PASS；`llvm-lit` 23.1.3dev（launcher `main()`）；qemu-dadao md5 `bb4e9a4b…`、qemu-system-dadao `9235e802…` 构建==安装。
- 下游重建：bootrom、musl 静态（toolchain 变→`make clean` 全重建）/共享（builtins 变→relink libc.so）、picolibc（stamp 变→wipe 全重建）、busybox（`make clean`）、内核（清空构建树→`linux-initramfs`→`linux-defconfig`→`linux-vmlinux`）、gem5、chipyard Vast/Tiny `verilog`+simulator 全 rc=0 且 `%Error=0`；gem5.opt md5 `2152cbfe…`，chipyard sim Vast `38855ce4…`/Tiny `bb41a96d…`。
- 新鲜度/门控：`check-musl-freshness`/`check-builtins-freshness` PASS；picolibc stamp+sysroot digest、busybox stamp、initramfs manifest（busybox/cpio）、下游对象计数 2710/1127/631/823 全 0 older、vmlinux≥cpio 均 PASS；`check-patch-tree` 14 集 555 补丁 OK、`--source-state` 14 OK 0 FAIL。
- 回归：LLVM 新向量+ABI 代表 lit 20/20 PASS；`check-lit` 224/225（仅既有基线 `data-directive-unique-set.s`）；QEMU 5 探针+`check_sram_oob` 5/5、`check_pi_futex` fails=0 order=True；栈探针 O0/O2 `stack_min=65536` `DONE fails=0`，`m18_pthread_probe` 1 boot 57/57 PASS，libc-test smoke/functional-pthread 7/7 PASS；gem5 `check_b6` 30/30、`check_b7` 53/53（oracle mismatch=0）、`check_tiny_hmon` 304 checks、FP/LR/SC/prctl 探针 78/78 PASS；chipyard `ptw-acc` 026/027 PASS、`arch-ptw` 002/006/007/009 rc=0；`check-modules` L2 rc=0（40s，paths_red=0）。
- L1 `make -k check` 全绿 rc=0（`check-run-artifacts`/`check-test-artifacts`/`check-patch-tree`/musl/builtins freshness 均 PASS）；`check-temp-dirs`/`check-private-dirs` 的 3 个他任务陈旧临时/私有目录（`restore-musl`/`check_blob_442251`/`m24-chipyard-012`）已由主会话清理，本轮复核 rc=0。
**新发现/坑**：① 共享 build 树沿用前任务 worktree 路径（CMakeCache/build.ninja）在新 worktree 下 cmake 拒绝；本次清空 LLVM/QEMU 构建树并以规范绝对 `LLVM_BUILD`/`QEMU_BUILD` 重配（install-host 首次 rc=2，第 1/3 次重试 rc=0），后续任务默认 make 可复用同一规范路径。② gem5 探针脚本 `cd` 后必须使用绝对 `gem5.opt` 路径（首次 rc=127，修正后 78/78 PASS）。③ `make check-qemu-regressions` 会遗留空顶层测试产物目录导致 `check-test-artifacts` 红，本任务探针改在临时工作目录直跑并在收尾清空该空目录；日志子目录名仍受 `check-run-artifacts` 校验，须扁平合法名。
**遗留问题**：`check-temp-dirs` 2 个陈旧临时目录与 `check-private-dirs` 的 `m24-chipyard-012` 陈旧私有目录属他任务残留，已由主会话清理（本轮复核 rc=0）；longrace 2 个 gem5 Minor TIMEOUT 属速度/预算观测（连续两轮同成员超时），未改口径，后续由 longrace 观测/另立优化任务；证据脚本调用 `sync_node_repo --self-test` 未设 `TMPDIR`（自检临时目录短暂落系统临时目录已清理，非阻断，后续建议指向任务临时目录）；无待裁定。

## 审阅记录

### 第 1 轮 engineer 自审

自主逐行审查运行期证据目录内 `run.sh`（默认段+5 路独立注入、输入绑定/回归/L1-L2 基线归因、`cp`+md5 还原），并核对重建日志、门控与变更集；未改源码/补丁/契约/版本号。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 `install-host` 首次 rc=2：共享 CMakeCache/build.ninja 仍指前任务 worktree 路径 | ✅已修 | 清空 LLVM/QEMU 构建树并以规范绝对构建路径重配重建（重试 1/3） | `install-host` rc=0，3607+2438 步；build==install md5/build-id |
| F2 gem5 探针首次 rc=127/全红：`cd` 后仍用相对 `gem5.opt` 路径 | ✅已修 | 探针脚本改用绝对 `gem5.opt`/`se.py` 路径（重试 1/3） | 78/78 PASS、`failed=0` |
| F3 自建探针日志置运行期日志子目录且 basename 不合规，L1 `check-run-artifacts` 报 60 项 | ✅已修 | 改扁平 `m24-infra-030-*` 合法名；证据脚本新日志落运行期临时目录 | `check-run-artifacts` PASS（0 illegal） |
| F4 `make check-qemu-regressions` 遗留空顶层测试产物目录致 `check-test-artifacts` FAIL | ✅已修 | 移空该本任务产物目录；证据脚本各 QEMU 探针改临时工作目录直跑 | `check-test-artifacts` PASS |
| F5 证据默认段首次 run 因任务书未更新，变更集断言 FAIL（expected=任务书 actual=空） | ✅已修 | 完成区/状态落定后重跑证据脚本 | 最终默认段 103/103 PASS、rc=0 |
| F6 证据脚本含未用 `inject_file` 桩与重复 `"0"` 判断 | ✅已修 | 删除桩与去重条件后重跑注入段 | 注入段 21/21 PASS、rc=0 |

判决：全部 finding 已修并复验（默认段+注入段 rc=0、主工作树拒绝 rc=2）；无未修项，状态置 `待验收`。

### 第 1 轮 architect 文件集审核与提交（WIP）

- **档位**：WIP（reviewer 尚未验收，状态 `待验收`）。
- **文件集对账**：`git status --porcelain -uall` 仅任务书 ` M`；显式 staging `git add -- .tao/tasks/M24/m24-infra-030-…`，`git diff --cached --name-only` 与完成区「修改文件」逐项一致（仅任务书，无新增/删除/改名，无越界，无运行期产物入库）。受管目录 `.tao/` 无新增/删除/改名文件，不需改 `.manifests.toml`；`check-manifests-guard`/`check-knowledge-refs` 在 L1 中 PASS。
- **事实抽查（不重跑多小时重建）**：`m24-infra-030-source-state.log` 14 OK + 2 patchless skipped；`check-patch-tree.log` 14 集 555 补丁 OK；`sync-nodes.log` 尾部「sync-node-repo: PASS（全部节点 = 4bc38b2d7… 且工作树干净）」EXIT=0；`check-longrace-report.log` 5 条 case 集合差异 rc=1（与完成区一致）；`make-check2.log` 仅 `check-temp-dirs`（2 陈旧目录）/`check-private-dirs`（`m24-chipyard-012`）两项外部基线红，主会话已清（`ls` 均 No such file），其余门控全 PASS；`check-modules` EXIT=0。
- **提交**：`3dbeefc7c56203db1f8c37f61af5d79c03dad83d`（engineer 任务书）。
- 未 merge master、未 push、未删 worktree、未改主工作树台账、未 replay/重建共享源树。

### 第 1 轮 reviewer 验收

- **重跑**：任务 worktree 内运行期证据目录内 `run.sh --all` rc=0（`SUMMARY pass=124 fail=0`，default 计分项 103、inject 计分项 21）；主工作树内 `run.sh --default` rc=2（拒绝，输出 `refusing to run in the main worktree`）。
- **输入绑定**：`check_patch_tree.py --source-state` rc=0（14 OK/0 FAIL）；`check_patch_tree.py` rc=0（`14 patch set(s), 555 patches OK`）；clang/ld.lld/llc/llvm-mc build==install md5+build-id 一致，qemu-dadao/qemu-system-dadao build==install；`check_install_tools.py` rc=0（108 PASS）；`llvm-lit --version`=`lit 23.1.3dev`；chipyard Vast/Tiny verilog+sim EXIT=0、`%Error=0`，gem5/chipyard 产物 md5 与完成区一致。
- **节点**：只读 `remote.py status` rc=0（7 节点 `commit=4bc38b2d7`、`dirty=0`）；`sync-nodes.log` PASS/EXIT=0；preflight 42/42 PASS。
- **longrace**：报告 `2026-12-19-08` `PASS (26 member(s) green; BUDGET_OVER; timeout=2)`、EXIT=0；`check_longrace_report` 当前 rc=1（5 case 集合差异）对基线 `2026-12-18-08` rc=1 逐行 diff `new=0`；member fail=0、2 TIMEOUT、7 noted、liveness 全 0。
- **回归/门控**：`make check-lit` rc=2（224/225，仅 `data-directive-unique-set.s` 既有基线，与既有基线日志一致）；`make check-modules JOBS=32` rc=0（`paths_red=0 smoke_red=0`）；本轮 `make -k check JOBS=32` rc=0；musl/builtins freshness rc=0；对象计数 2710/1127/631/823 全 0 older；LLVM reps 20/20、QEMU 6 探针、m18 57/57、libc-test pthread 7/7、gem5 b6/b7/hmon/FP-LR-SC、chipyard ptw-acc/arch-ptw 均 PASS。
- **独立注入**：非 engineer 5 路点位，对 busybox build stamp 追加字节→`run.sh --default` rc=1（`[FAIL] busybox build stamp: expected=equal actual=different`、`FAIL downstream checks: 1`、`SUMMARY pass=102 fail=1`）→`cp -p`+md5 还原（md5 5388922a… 一致）→`run.sh --default` rc=0（`SUMMARY pass=103 fail=0`）。
- **约束核验**：变更集 `BASE..HEAD` 仅任务书（33+/6-），无 spec/contracts/版本/源码改动；`git cat-file -t` 两个提交号均为 commit；完成区 10 行、本轮 reviewer 记录 12 行（≤40）；无具体运行期/宿主路径（构建树路径按豁免）；不 commit/push、无硬件操作、节点只读、日志命名合规。
- **采信边界**：多小时 LLVM/QEMU/gem5/chipyard/musl/picolibc/busybox/内核重建未重跑（按长跑证据规则），以输入绑定+下游 freshness+回归抽样+独立注入核过；节点同步未重跑，以 sync 日志+只读 status 核过。
- **finding（非阻断）**：① 证据脚本调用 `sync_node_repo --self-test` 时未设 `TMPDIR`，自检临时目录短暂落在系统临时目录（已清理，建议后续指到任务临时目录）；② 文档级：完成区「check-lit 218/219」与现场 224/225 不同（现场数），「L1 rc=2」为主会话清理前记录，本轮已绿；longrace 诊断为基线子集（new=0）。
- **判决：Accepted**（待 architect 终审）。

### 第 1 轮 architect 交叉复核（终审）

- **结论**：维持 reviewer **Accepted**；无遗漏验收项、无约束违反、无过严过松。
- **关键核验（不重跑多小时重建）**：
  - 基线/变更集：`master=4bc38b2d716b13553f395cea4bde775b5389911c` 为 `HEAD=8b50991d6` 的祖先（`merge-base --is-ancestor` 成立，分支未基于过期 master）；`git diff master...HEAD --name-only` 与未提交 diff 均仅任务书，无 spec/contracts/组件补丁/源码/版本改动；`git cat-file -t` 三处引用提交号均 commit。
  - 现场证据：reviewer `run.sh --all` `SUMMARY pass=124 fail=0`（review-run-sh.log）、`--source-state` 14 OK + 2 patchless skipped（review-source-state.log）、7 节点 `commit=4bc38b2d7 dirty=0`（review-nodes-status.log）逐项与完成区一致；独立注入 red `pass=102 fail=1`/EXIT=1 → green `pass=103 fail=0`/EXIT=0；主工作树拒绝 `refusing to run`（rc=2）。
  - 门控现状：`check-temp-dirs`/`check-private-dirs` 本轮复核均 PASS（rc=0，3 个他任务陈旧目录已清）；`check-manifests-guard`/`check-knowledge-refs`（0 具体 `.work/**` 引用）/`check-task-number-refs` 均 PASS；check-lit 现场 225 tests、1 FAIL=`data-directive-unique-set.s`（224/225）。
- **finding 处置**：
  - F-R1（`sync_node_repo --self-test` 未设 `TMPDIR`）：非阻断，记入完成区「遗留问题」，未改证据脚本（不影响可重跑）。
  - F-R2（文档级）：按最小修正——目标/范围 check-lit 218/219→224/225；完成区 L1 rc=2→全绿 rc=0 并注明 3 目录已清；longrace 基线子集 new=0 原已正确。
- **文件集对账**：`git status --porcelain -uall` 仅任务书 ` M`；显式 staging `git add -- .tao/tasks/M24/m24-infra-030-LLVM-007后共享工具链重建与longrace收尾.md`，`git diff --cached --name-only` 与完成区「修改文件」逐项一致（仅任务书，无新增/删除/改名，无越界，无运行期产物入库）。受管目录 `.tao/` 无新增/删除/改名文件，不需改 `.manifests.toml`。
- **档位**：正常提交（reviewer Accepted）。
- 未 merge master、未 push、未删 worktree、未改主工作树台账、未 replay/重建共享源树。

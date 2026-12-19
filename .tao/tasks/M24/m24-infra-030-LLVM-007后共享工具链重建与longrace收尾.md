# m24-infra-030: LLVM-007 后共享工具链重建与 longrace 收尾

**模块**：infra
**项目里程碑**：M24
**依赖**：`m24-llvm-007/008`、`m24-toolchain-004/005`、`m24-qemu-006`、`m24-chipyard-010/011/012/013`、`m24-gem5-011`、`m24-spec-009/010`（已合入并 replay，见 `db5b9c82a` 及之前提交）；长跑观测 `longrace` run1 结束（勿在长跑运行中替换共享安装根）
**可并行分片**：否（共享安装根/构建产物与节点同步）
**预估**：2–4 h
**档位**：大改/组件（复核 ≤60 min）
**状态**：待开始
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
   - 用共享安装根跑 `m24-llvm-007` 新增 mixed aggregate lit/E2E 与既有 HFA/i128/`ret_pair_abi`/`stack_f32_abi`/`abi_fixes` 代表（O0/O2），`check-lit` 218/219（仅既有基线 `data-directive-unique-set.s` 或按当前现场数）、`check-modules`（L2）最小代表、`make check`（L1）；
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

**测试结果**：待填。
**修改文件**：待填。
**验收结果**：待填。
**遗留问题**：待填。

## 审阅记录

（待填）

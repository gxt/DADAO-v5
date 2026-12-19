# m24-infra-034: 第三轮修复合入后共享重建与 L2/L3/longrace/多节点验证

**模块**：infra
**项目里程碑**：M24
**依赖**：第三轮复审修复合入（`m24-llvm-009`、`m24-gem5-012/013`、`m24-infra-033`、`m24-linux-008` 已合入并 replay；`m24-chipyard-014` 为验证任务不改代码）；第三轮复审报告第 4 节第 2 项
**可并行分片**：否（共享安装根/构建产物/节点同步）
**预估**：8–10 h（含 longrace 长跑；启动前按规则告知用户预计耗时）
**档位**：大改/组件（长跑/组件，复核 ≤60 min 按长跑规则）
**状态**：待开始
**执行环境**：本地

## 背景

第三轮复审为静态/局部实测，没有跑 L2、L3、夜间全量 `longrace` 和多节点同步。当前 `m24-llvm-009`（LLVM 返回 ABI 修复/重建 clang）与 `m24-gem5-012`（gem5 prctl/重建 gem5）等将改动共享工具链/gem5 输入；需在其合入并 replay 共享源树后做共享重建，再在最新 master 上跑 L2/L3/longrace 与节点同步验证，确保第三轮修复后全链回归真实通过。

## 目标 / 范围

1. 等依赖修复全部合入并 `replay_source.sh` 后（确认所有组件 `--source-state` content=OK / `check_patch_tree` 0 problem）：
   - 共享工具链/产物重建：`make install-host JOBS=32`（LLVM 改动后 clang/llc/ld.lld 等）、重建共享 gem5（prctl 修复）；重建受影响下游（musl 静态+共享、picolibc、busybox、bootrom、内核清空重建 initramfs/defconfig/vmlinux，按 `m24-infra-030` 同口径；若 QEMU 未变则确认二进制一致/按需重建）；每步真实 rc/日志/EXIT，共享门锁串行；不得在长跑运行中替换安装根。
   - 确认 freshness（`check-musl-freshness`/`check-builtins-freshness`/picolibc/busybox/initramfs/内核标记）全 PASS；`check-patch-tree` 0 problem。
2. 验证门控与长跑：
   - `make check`（L1，期望全绿；环境红逐行归因）；
   - `make check-modules`（L2，含 `m24-infra-033` 新接的 QEMU unit regressions 自动 smoke；≤300s 预算）；
   - `make check-full`（L3，按 `sdd/process/Process-07` 口径；记录耗时/结果，如存在既有基线红按 diff 判据逐行归因）；
   - 夜间全量 `make longrace`（使用当前 singleton/设计口径；启动前告知用户预计耗时；记录 PID/日志/`*_EXIT`、报告目录、通过/失败/TIMEOUT 成员、预算/红项分诊；红项按当日立任务规则）；
   - 7 节点 `sync_node_repo.sh` 同步到当前 master 并做 `preflight_nodes_source_state` 复核（head/dirty/FAIL 计数现场派生；节点只作评测执行）；同步后做必要的就绪冒烟。
3. 证据与报告：运行期证据脚本落运行期证据目录内 `run.sh`（默认+注入≥2 路：如篡改 freshness/stamp 或门控期望→FAIL→`cp`+md5 还原→回绿；主工作树拒绝 rc=2；变更集口径）；长跑按 §4 输入绑定+抽样+独立反例规则留痕（reviewer 不全量重跑，只需输入绑定、抽样、注入）；完成区≤30 行、无运行期/宿主路径；第 1 轮自审写任务书；`**状态**` 改 `待验收`；不 commit/push；不改源码/补丁/spec/contracts/版本/长跑口径；临时目录按 `AGENTS.md §8`；日志命名规则；勿用裸 `flock` 包 make。

## 待裁定/暂停点

- longrace 属长时间门槛（预计 8–10 h，含夜间长跑）：启动前必须向用户报告预计耗时；若与其它会话共享安装根/节点冲突，需按规则让路。其余无需裁定。

## 验收标准

1. 共享工具链/gem5/下游产物用最新修复重建 rc=0、build==install/新鲜度全 PASS、patch-tree 0 problem。
2. L1/L2/L3 门控按层通过（或既有基线红逐行归因）；longrace 运行完成并记录/分诊结果（红项当日立任务或明确观测）；7 节点同步至当前 master 且 preflight 无 FAIL。
3. 证据脚本默认+注入+主树拒绝 rc=2 合规；无越界/版本改动；完成区/审阅记录格式合规。

## 约束

- 允许改：本任务书、运行期重建/同步/证据/日志；不改源码/补丁/spec/contracts/版本/长跑预算与成员口径；不 push；不物理硬件操作；节点只评测；临时目录按 `AGENTS.md §8`；日志命名按 `AGENTS.md`；勿用裸 `flock` 包 make。

## 完成区

**测试结果**：待填。
**修改文件**：待填。
**验收结果**：待填。
**遗留问题**：待填。

## 审阅记录

（待填）

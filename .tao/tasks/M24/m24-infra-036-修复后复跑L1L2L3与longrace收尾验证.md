# m24-infra-036: 修复后复跑 L1/L2/L3 与 longrace 收尾验证

**模块**：infra
**项目里程碑**：M24
**依赖**：`m24-infra-034`（已合入）、`m24-testcases-019`、`m24-infra-035` 合入并 replay/构建；本任务等其完成后执行
**可并行分片**：否（共享门控/长跑/节点）
**预估**：8–10 h（含 longrace 长跑）
**档位**：大改/组件（长跑规则）
**状态**：待开始
**执行环境**：本地

## 背景

`m24-infra-034` 与后续修复（`m24-testcases-019` longrace 成员状态/预构建软链；`m24-infra-035` L3 门控/副作用）合入后，需要重新跑完整 L1/L2/L3 与 longrace，确认 `make check-full` 默认预检与 `make longrace` 无规则红/工具红（既有基线红按 diff 判据逐行归因），并把节点同步到最终 master，形成 M24 收尾前的最新整链验证证据。

## 目标 / 范围

1. 确认依赖任务合入、共享源树 replay 与 L1/L2 状态（如 `m24-testcases-019`/`035` 改工具/构建入口则按任务书复核共享重建影响；必要时重建受影响产物，保持 freshness 全 PASS）。
2. 运行：
   - `make check`（L1，应全绿；无陈旧目录/私有目录）；
   - `make check-modules`（L2，含 QEMU unit regressions smoke；≤300s）；
   - `make check-full`（L3，默认入口应不再 REFUSED/DRIFT；记录 21 成员结果、运行时间/节点/报告；既有 check-lit 基线红逐行归因；`unit/full`/`tset/m6-integration`/`balance_status` 按 035 修复结果核验）；
   - `make longrace`（使用 `LONGRACE_SINGLETONS=.dadao/tests/prebuild/2026-12-17-22/singletons.json` 或当前规范；启动前落 PID/日志/EXIT，长跑期间不替换安装根/干扰；报告 EXIT/成员状态/预算/TIMEOUT/红项分诊；`m24-testcases-019` 修复后 6 成员规则红应消失，真正失败/TIMEOUT 按规则记录；任何新红项按当日立任务规则处理）；
   - 7 节点 `sync_node_repo.sh` 同步到最终 master（`DADAO_NODES=...`）并核 head/dirty/preflight；必要时 `sync_node_artifacts.sh` 校验一致性。
3. 证据脚本 `run.sh` 落运行期证据目录内（默认+注入≥2路：如篡改 freshness/门控期望/报告判据→FAIL→`cp`+md5 还原回绿；主树拒绝 rc=4? 以脚本约定 rc=2；变更集口径）；长跑按 §4 输入绑定+抽样+反例（reviewer 不全量重跑，但需完整留痕）；完成区≤30行、无运行期/宿主路径；第1轮自审写任务书；`**状态**`改`待验收`；不 commit/push；不改源码/补丁/spec/contracts/版本/长跑口径；不物理硬件操作；临时目录按 `AGENTS.md §8`；日志命名规则；勿用裸 `flock` 包 make。

## 验收标准

1. L1 全绿；L2 rc=0；L3 默认 `make check-full` 不再预检 REFUSED/DRIFT，成员结果与既有基线归因清晰（新红=0 或已处置）；longrace 完成且 6 个规则红按 019 修复消失、无未分诊红项/新问题；节点同步最终 master 且 preflight PASS。
2. 证据/门控/证据合规；无越界/版本改动；完成区/自审格式合规。

## 约束

- 允许改：本任务书、运行期日志/证据/构建产物；不改源码/补丁/spec/contracts/版本/长跑预算与成员口径；不 commit/push；不物理硬件操作；临时目录按 `AGENTS.md §8`；日志命名规则；勿用 `git add -A`/`git checkout/restore/stash`/裸 `flock` 包 make。

## 完成区

**测试结果**：待填。
**修改文件**：待填。
**验收结果**：待填。
**遗留问题**：待填。

## 审阅记录

（待填）

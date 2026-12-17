# m24-chipyard-004: cfx_time 时基定为核 cycle

**模块**：chipyard
**项目里程碑**：M24
**依赖**：`m24-infra-014`
**可并行分片**：否（同 `hdl/chipyard` 组件，须与 `m24-chipyard-003` 串行）
**预估**：1–2 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地

## 背景

M22 `m22-chipyard-009`/`014` 将 `GewuTime` 参数化为 `GewuTimeCoreCycle`（默认）与 `GewuTimeDivider(n)`，但「最终时间源」一直标「未定」并挂在 `discussing.md`。用户 2026-12-18 裁定：**时间源定为核 cycle（`GewuTimeCoreCycle`）**。当前实现默认已走核 cycle，但文档仍写「未定/待裁」，且配置是否全部显式落到该源需核对。本任务只固化口径与必要同步，不改 spec 语义、不升版本号（多核场景后续再议）。

## 目标 / 范围

1. 核对 `GewuTime` 及所有使用配置（Wuming/Wuqing、Tiny/Vast、RTL/FPGA 配置）的 `tickSource` 实例化：确认均使用/落到 `GewuTimeCoreCycle`；若存在未显式指定或误用 `Divider` 的配置，改为显式核 cycle。保留 `Divider` 参数化备选但不得成为默认/配置选中项；如需写注释说明裁定事实（不写任务号）。
2. 更新文档口径：`docs/core-gewu-machine-state.md`、`hdl/chipyard/README.md`、`hdl/chipyard/changelog.md`（以及 `docs` 中仍标时间源未定的相关段落）将「未定（核 cycle vs 专用计数器）」改为已定「核 cycle = `GewuTimeCoreCycle`；专用计数器仅备选未启用；单 hart 下 `cfx_time_value` 与 `cfx_hart cycle` 同源同基准，多核共享时间基准后续处理」；同步 `discussing.md` 删除已裁项（如仍列出该条）。
3. 验证：`arch-time-001/002` 在可用平台（至少 qemu + 私有 chipyard 重建或现有新构建）PASS；`arch-hart-*` 受 `cycle` 影响的代表用例不回归；`grep` 相关文档无「未定」时间源残留；`check-patch-tree`（若补丁改动则 0 problem/`--source-state`）、`check-component-changelog`、`check-knowledge-refs`、`check-dirs`、`check-manifests-guard`、`check_task_number_refs.py --check` rc=0。
4. 证据脚本落运行期证据目录 `run.sh`：默认段 rc=0、注入（把配置改回 `GewuTimeDivider` 或改动同源断言 ⇒ 检查红）`cp`+md5 还原回绿、主工作树拒绝 rc=2、变更集 = 未提交 ∪ `$BASE..HEAD`。

## 验收标准

1. 最终时间源明确为核 cycle，配置/默认/注释无分叉；`Divider` 仅备选且无配置启用；文档与 `discussing.md` 同步（已裁项从 discussing 移除）。
2. 时间/周期相关测试与门控全绿；无 spec/contracts 语义或版本号改动；证据脚本与完成区合规。
3. 完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮自审写入任务书。

## 约束

- 允许改：`hdl/chipyard/patches/**`（必要）、`hdl/chipyard/README.md`、`hdl/chipyard/changelog.md`、`docs/core-gewu-machine-state.md` 及相关文档、`.tao/knowledge/discussing.md`、本任务书；不改 `sdd/spec`/`sdd/contracts` 语义或版本号；同组件与 `m24-chipyard-003` 串行；不 commit/push；临时目录按 `AGENTS.md` §8。

## 完成区

（待填写）

## 审阅记录

（待填写）

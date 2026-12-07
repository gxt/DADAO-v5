# m20-infra-055: 节点组件输入「就绪门控」（逐组件 content 校验）

**模块**：infra
**项目里程碑**：M20
**依赖**：`m20-testcases-063`
**可并行分片**：否
**预估**：2–3 h
**档位**：中改
**状态**：待开始
**执行环境**：本地 + 节点

## 背景（2026-12-07 08:44，`m20-testcases-063` 暴露）

节点「慢 31×」的真因是 **`.work/source/<component>` 陈旧**：ics150 的 `embench-iot` 仍是旧 board shim（`trap cfx_umon` 应为 `cfx_hmon`），guest 每 5 s 重启 10842 次、预算耗尽，被记成 `timeout(900s)`。

同一轮只读核查发现：**ics150 还有 musl/qemu/picolibc/chipyard(+testchipip)/linux 五处 `check-patch-tree --source-state` = `content=FAIL`**；ics160 的 `embench-iot` 同缺陷。

根因：`sync_node_repo.sh` 默认只同步**仓库**（git bundle + reset + clean），组件源树要 `--reset-components` 才重放补丁集；而 longrace 前置的「产物 md5」只校验**产物**，不校验**源树**。于是「仓库对、源树旧、产物旧或行为异常」可以静默通过。


## 范围修正（2026-12-07 09:04 实测）

`sync_node_repo.sh --reset-components` 在 5/7 台节点失败于 `missing shared source .work/source/busybox — run 'make fetch' first`。核实：**节点不需要组件源树**（qemu/gem5/chipyard/linux/musl/busybox 的构建由主控机 `.longrace` 私有树完成，节点只用产物），节点真正需要的是**测试语料源树**（embench-iot、libc-test、llvm-ts、picolibc、ltp/kselftest）。

因此门控对象改为**测试语料源树**（按 `manifests/components.lock.toml` 里 kind=test 的条目，或显式清单），而不是全部组件；对缺源的语料，前置按 `NOT-APPLICABLE（缺源树）` 记录（与 `m20-infra-054` 的口径一致），不判红。

已完成的手工修复（本任务只补门控，不重复）：7 台节点 `embench-iot` 已重放到 master 补丁集，全部 `content=OK HEAD=faaa9911cdb8`。

## 范围

1. **前置新增节点源树校验**：longrace 前置（或 `sync_node_repo.sh` 的就绪判定）逐节点、逐 enabled 组件跑 `check-patch-tree --source-state`，`content` 不一致即 fail-closed 并指名「节点 + 组件 + 期望/实际」。
2. **同步默认对齐源树**：把 `--reset-components` 纳入节点同步的默认路径（或前置在检测到不一致时自动重放并复检），避免「记得加参数」。
3. 报告：前置 `preflight.tsv` 增一行「nodes-source-state」，列出每节点每组件 `OK/FAIL`。

## 验收

1. 注入：在某个节点把某组件的 `boardsupport.c` 改回 `cfx_umon` ⇒ 前置 **fail-closed** 并指名「节点+组件」；重放后回绿；
2. 7 节点全量：`check-patch-tree --source-state` 全 `content=OK`（或明确列出仍旧的组件与原因）；
3. `run.sh` 正例 PASS + 注入 FAIL；两套 self-test 全绿。

## 约束

不改 `spec/`、`.tao/contracts/`、版本号；不改测试语义；日志 `<任务ID>-<purpose>.log`；不提交 git。

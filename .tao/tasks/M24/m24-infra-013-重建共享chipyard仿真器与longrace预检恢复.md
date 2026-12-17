# m24-infra-013: 重建共享 chipyard 仿真器并恢复 longrace 预检

**模块**：infra
**项目里程碑**：M24
**依赖**：无
**可并行分片**：否（操作共享源树仿真器产物并触发回归长跑）
**预估**：1–2 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地 + 共享源树（重建由主会话按合并动作执行）

## 背景

2026-12-17 `make longrace` 在预检组 `06-vast-chipyard-arch` 失败：`arch-cache-001` 载体返回 rc=1，控制器 fail-closed 跳过全部分派，报告内 26 个成员全记红并非各用例实际失败。现场核对：`check_cache_rtl.py` 的 21 槽签名与 expected 完全相同；7 条缓存日志断言失败是日志解析得到 0 个事件——共享源树的 `WumingVastConfig` 仿真器仍是旧构建（日志打印 `WumingCache[icache|dcache]`），而当前补丁集 RTL 源码与生成物标签是 `GewuCache[icache|dcache]`。根因是 chipyard 补丁树合入/重放后未重建共享源树仿真器与 generated-src（此前任务只在私有构建树构建）；`WumingTinyConfig` 的旧 generated-src 还残留旧的宿主绝对路径。`check_cfx5_maint.py` 同样按 `GewuCache` 解析。主会话已重建共享 `WumingVastConfig` 仿真器并用 `arch-cache-001`（hmon）验证 PASS，Tiny 清理旧 generated-src 后重建中。

## 目标 / 范围

1. 主会话从当前共享补丁源树重建共享 `WumingVastConfig`、`WumingTinyConfig` 仿真器（`JOBS=32`；Tiny 先清除陈旧 generated-src），落重建日志、退出码、产物 md5 与时间戳。
2. 验证：新建仿真器跑 `arch-cache-001/002/003`（`check_cache_rtl.py` hmon）PASS；跑 longrace 预检组 `06-vast-chipyard-arch` PASS，并确认日志出现 `GewuCache[`、无 `WumingCache[`；**不得**改测试驱动去接受旧日志前缀。
3. 预检通过后，主会话后台重启 `make longrace` 并记录报告目录、PID、日志与退出标记；不把小时级长跑完成作为本任务验收前置，长跑作为运行观测另报。
4. 运行期证据目录内 `run.sh`：校验共享仿真器新构建（md5/日志标签）、预检 06 PASS、`arch-cache-001` PASS、主工作树拒绝 rc=2、变更集 = 未提交 ∪ `$BASE..HEAD`。

## 验收标准

1. 两个共享仿真器重建 rc=0，Vast 仿真器字符串/运行日志为 `GewuCache[`；旧 `WumingCache[` 仅在历史证据中出现。
2. `arch-cache-001/002/003` 在新 Vast 仿真器上全 PASS（含 `/hmon`）；longrace 预检组 `06-vast-chipyard-arch` PASS；预检 03 Tiny chipyard 代表例 PASS。
3. 已后台重启 `make longrace`，记录启动证据；若启动前预检其它组失败，如实记录并不得伪报已运行。
4. 门控：`check-knowledge-refs`、`check-dirs`、`check-manifests-guard`、`check_task_number_refs.py --check` rc=0；`make check` 基线红逐行归因。
5. 证据脚本默认段 rc=0、注入（把日志标签改回 `WumingCache` 或换旧仿真器路径 ⇒ 校验红）`cp`+md5 还原回绿；完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮自审写入任务书。

## 约束

- 不改 `tdd/arch/cache/check_cache_rtl.py`、`check_cfx5_maint.py`（它们与当前源码一致）；不改 RTL/补丁集/spec/合约/其它任务书。
- 共享源树仿真器重建由主会话执行；任务分支只改本任务书。不直接烧录/操作硬件；临时目录按 `AGENTS.md` §8。
- 不 commit、不 push（architect 除外）。

## 完成区

（待填写）

## 审阅记录

（待填写）

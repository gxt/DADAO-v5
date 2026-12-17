# m24-infra-013: 重建共享 chipyard 仿真器并恢复 longrace 预检

**模块**：infra
**项目里程碑**：M24
**依赖**：无
**可并行分片**：否（操作共享源树仿真器产物并触发回归长跑）
**预估**：1–2 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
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

**测试结果**：通过 45/45（主会话补长跑启动后复跑默认段 rc=0）；填写前预跑 44/45，唯一 FAIL 为变更集期望任务书已改而尚空（预期）。
**修改文件**：`.tao/tasks/M24/m24-infra-013-重建共享chipyard仿真器与longrace预检恢复.md`（运行期证据脚本落运行期证据目录内的 `run.sh`，不入库）
**验收结果**：
- 共享 Vast/Tiny 仿真器存在可执行且 mtime 晚于各自构建起始；Vast 构建日志 rc=0、二进制含 `GewuCache[` 且无 `WumingCache[`；Tiny 构建日志 rc=0、generated-src 陈旧宿主绝对路径残留 0。
- `check_cache_rtl.py --only arch-cache-001/002/003 --sim <新 Vast sim> --mode hmon` 全 rc=0 PASS，仿真日志均 `GewuCache[`（分别 91/168/42 次）且无 `WumingCache[`。
- longrace 预检组 `06-vast-chipyard-arch` 等价命令 rc=0（`run_arch: PASS`、JSON result rc=0），日志含 `GewuCache[` 无 `WumingCache[`。
- 预检组 `03-tiny-chipyard-inst` 等价命令 rc=0（1/1 镜像通过，JSON `ok:true`、chipyard rc=0），writer-guard 证明使用当前重建 Tiny sim。
- 证据脚本默认段 rc=0：主工作树调用 rc=2；变更集=未提交∪`$BASE..HEAD`=本任务书；注入段在独立 phase 目录把日志改回 `WumingCache[` 校验 rc=1，`cp`+md5 还原回 rc=0。
- 门控：`make check-knowledge-refs` / `check-dirs` / `check-manifests-guard` / `python3 sdd/flow/check_task_number_refs.py --check` 全 rc=0；原 `make check` 唯一红项为共享构建 `.PID` 命名，主会话移出后复跑 `python3 tdd/tools/check_run_artifacts.py` rc=0 PASS。
**新发现/坑**：共享构建总日志末尾 `rc=2` 为 Tiny 陈旧 generated-src 失败（旧宿主绝对路径），Vast 段已 `rc=0`，Tiny 清 generated-src 后独立重建 `rc=0`；判「重建成功」须按段取 rc，不能只看总 EXIT。`make longrace` 必须带既有 singleton JSON（`LONGRACE_SINGLETONS`），否则无 singleton 直接 rc=2 拒绝；主会话首次未带参数 rc=2 为启动参数问题，不作长跑失败。
**遗留问题**：`make longrace` 已由主会话后台重启（带既有 singleton JSON；启动 PID 记录在运行期证据目录内的 `longrace-2026-12-18.PID`，日志/退出标记落运行期日志），不等待长跑完成；本任务预检片已完成。

## 审阅记录

### 第 1 轮 engineer 自审

**审查范围**：运行期证据目录内的 `run.sh`（新增）、任务书完成区。
**逐行审查意见**：
- 脚本头主工作树拒绝 + `$BASE` 变更集口径正确；断言失败累计且最终非零退出，无 `tee` 吞码。
- 每条断言打印 expected/actual；日志标签谓词 `label_ok` 同时用于默认段与注入段（注入可达 FAIL，非两支同结果）。
- 注入目标为运行期日志副本（非 git 跟踪文件），以 md5 变化 + 标签计数翻转证明注入非空，替代 `git diff` 非空检查；还原用 `cp`+md5 对账，不用 git 还原。
- 默认段与注入段分别落独立 phase 目录，互不复用现场。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1：任务书未填时变更集断言空集 FAIL | ✅已修 | 填写任务书后复跑 | 默认段 rc=0，变更集=本任务书 |
| F2：注入段需与默认段目录隔离 | ✅已修 | 独立注入 phase 目录 | 注入段与默认段现场并存 |
| F3：共享构建总日志末段 rc=2 易误判 | ⏸延后 | 按段取 rc 判 Vast/Tiny | 完成区「新发现/坑」登记 |
| F4：`make check` 红在共享构建 `.PID` 日志名 | ✅已修 | 主会话移出 `.PID` | `python3 tdd/tools/check_run_artifacts.py` rc=0 PASS；run.sh 默认段 45/45 rc=0 |

**结论**：无未修代码级 finding；状态置 `待验收`。

### 第 1 轮 reviewer 验收

**审查范围**：任务书完成区、运行期证据脚本 `run.sh`、共享仿真器产物、longrace 预检、门控。
**重跑记录**（仓库根执行）：
- `git diff --name-only 6805a0fab..HEAD` → 仅任务书 1 文件；`git status --short -uall` 空。
- 运行期证据目录内的 `run.sh` → rc=0，`RESULT: PASS (45 checks)`；A 产物 12 项、B arch-cache 001/002/003 各 4 项（标签 91/168/42）、C1 预检 06 5 项、C2 预检 03 4 项、D 主工作树拒绝 2 项、E 变更集 3 项、F 注入 8 项全 PASS。
- 运行期证据目录内的 `run.sh --inject` → rc=0，`RESULT: PASS (8 checks)`；注入后 `WumingCache[=91` 校验 rc=1，`cp`+md5 还原后回绿。
- `python3 tdd/arch/cache/check_cache_rtl.py --only arch-cache-001 --sim <共享 Vast sim> --mode hmon --work-dir <独立临时目录>` → rc=0，`check_cache_rtl: PASS（arch-cache-001/hmon）`。
- `python3 tdd/tools/check_run_artifacts.py` → rc=0，`check-run-artifacts: PASS`。
- `make check-knowledge-refs` → rc=0；`make check-dirs` → rc=0；`make check-manifests-guard` → rc=0；`python3 sdd/flow/check_task_number_refs.py --check` → rc=0。
**约束核验**：
- 文件集：仅任务书 1 文件，无驱动/RTL/补丁/spec/合约改动 ✓
- 产物：Vast/Tiny 仿真器 mtime 2026-12-18 重建，md5 与 longrace writer-guard 一致；Vast 含 `GewuCache[` 无 `WumingCache[`；Tiny generated-src 无旧宿主绝对路径残留 ✓
- 预检：06/03 PASS（run.sh 现场 + longrace 日志 11 组全 PASS）✓
- longrace：PID 存活，日志/EXIT 机制正确（EXIT 未生成，符合预期）✓
- 证据脚本：默认段 rc=0、--inject rc=0、主工作树拒绝 rc=2、变更集=未提交∪`$BASE..HEAD`、无 `tee` 吞码 ✓
- 门控：全 rc=0 ✓
- 任务书：状态 `待验收`、完成区 ≤30 行、无运行期/宿主路径 ✓
**判决**：Accepted

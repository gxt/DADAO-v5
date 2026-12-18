# m24-spec-008: 精简 spec 中 PTWFAULT 与 PTWACCERR 重复描述

**模块**：spec
**项目里程碑**：M24
**依赖**：`m24-spec-003`、`m24-spec-007`（同改 `sdd/spec/.manifests.toml`，串行）
**可并行分片**：否（跨 spec 分册去重，需统一口径）
**预估**：1–2 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地

## 背景

用户 2026-12-18 指出：spec 中关于 `PTWFAULT` 与 `PTWACCERR`（用户口语写作 `PTWACCESS`，全仓实际名称为 `PTWACCERR`）的描述普遍重复、臃肿，带有模板化/说教式措辞，要求“该删除的删除，只在必要的地方保留清晰的描述”。

现状：`PTWFAULT` 在 `DADAO-12` 出现 32 处、`contract-tlb` 25 处、`contract-see` 11 处、`Kaiwu` 6 处、`DADAO-22` 4 处、`DADAO-13` 1 处；`PTWACCERR` 在 `DADAO-12` 12 处、`contract-tlb` 8 处、`contract-see` 6 处、`DADAO-22` 5 处、`Kaiwu` 1 处。大量重复以下长句/告警：
- 每次重复完整写 `PTWFAULT`（`1<<15`）+ `cfx_ptw cg8 rc4` 的 `PTWACCERR`（bit15）+ `CFXMEM`/`CFXPERM` = 0 + `cause_info` = PTE 物理地址 + 目标 monitor；
- 反复写「二者不得互换或混写：不得把 `PTWACCERR` 写进异常原因表，也不得把 `PTWFAULT` 当作 `cg8 rc4` 的位名」；
- 多处重复「不再进入 `cfx_ptw` 异常入口」「不再由 `cfx_ptw` 处理」「不归 `CFXPERM`」等否定式说明；
- 同一行为在 §2.2、§3.5、§4.1、§4.5、§5.2/§5.3、§6 及 SBI/测试机/合约分册重复展开。

## 目标 / 范围

1. 明确单一权威定义位置并去重：
   - 在 `sdd/spec/DADAO-12-SEE-主管系统运行环境.md` 保留清晰定义：§3.5（或既有同步 cause 定义处）说明 `PTWFAULT` = `excp_cause_id` 的 `1<<15`；§4.5 说明 `cfx_ptw cg8 rc4` 的 16 位 one-hot 细节及 bit15 `PTWACCERR` = PTE 物理访问/回写失败、`cause_info` 与目标 monitor 规则；
   - 其余章节（§2.2 步进/权限、§3.5、§4.1、§4.5 其它段、§5.2/§5.3、§6 等）只保留必要行为与简明交叉引用，删除重复的位号长括号、重复 `CFXMEM`/`CFXPERM`/`cause_info`/monitor 复述和重复告诫句；必要的行为语义（回写失败保留条目、步骤优先级、回写失败归属、`cause_info` 取值）不能丢；
   - 同步清理 `sdd/spec/DADAO-22-SBI-主管系统二进制接口.md`、`sdd/spec/Kaiwu-测试机运行环境.md`、`sdd/spec/DADAO-13-HEE-超管系统运行环境.md` 中的同源重复描述为简短引用（若某处是历史变更记录，仅压缩重复解释/告诫，保留必要历史事实，不改写历史结论）；
   - 合约投影 `sdd/contracts/contract-see.md`、`sdd/contracts/contract-tlb.md` 如有同源重复告警/长句，做最小同步去重，保持语义与条款编号不变。
2. 原则：**语义零变化**（异常编号、位定义、细节位表、cause_info、目标模式、权限/优先级、异常进入/退出流程、A/D 回写失败语义均不变）；不新增规范行为；不删必要行为约束。只删除重复/冗余/说教式表述，保留必要的一处清晰描述与引用处最短语义。
3. 版本号：用户未授权升版本，**不得升 `sdd/spec`/`sdd/contracts` 版本号**；按既有变更记录惯例只记必要事实（如该册有可追加的变更记录则简洁记一笔，不新增教训式文字）。改动的 spec 文件须同步 `sdd/spec/.manifests.toml` 的 sha256。
4. 验证：`check-spec-drift`、`check-contract-spec-facts`、`check-spec-refs`、`check-contract-relocs`、`check-spec-numbering`、`check-spec-changelog`、`check-spec-purity`、`check-manifests-guard`、`check-knowledge-refs`、`check-dirs`、`check_task_number_refs.py --check`、`check_milestone_residue.py --check`、`make check`（既有基线红逐行归因）。证据脚本落运行期证据目录内 `run.sh`：默认段含去重/权威定义唯一性/必要事实存在断言；至少 1 路注入（放回重复告警长句或删除权威定义句）→ 红 → `cp`+md5 还原 → 回绿；主工作树拒绝 rc=2；变更集 = 未提交 ∪ `$BASE..HEAD` 仅声明文件。

## 验收标准

1. `PTWFAULT` / `PTWACCERR` 的权威定义只在 `DADAO-12` 必要位置清晰出现一次；全 spec/contracts 不再有重复的完整位号/告警/否定式段落，引用处简短且能定位到权威定义。
2. 行为约束无缺失、无语义变化（逐项核对原句是否仍有对应条款或权威定义覆盖）；合约投影与 spec 一致；版本号未升；manifest sha256 全部一致。
3. 相关门控 rc=0；证据脚本可失败可回绿；主工作树拒绝 rc=2；完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮 engineer 自审写入任务书。

## 约束

- 允许改：`sdd/spec/DADAO-12-*.md`、`sdd/spec/DADAO-13-*.md`、`sdd/spec/DADAO-22-*.md`、`sdd/spec/Kaiwu-测试机运行环境.md`、`sdd/contracts/contract-see.md`、`sdd/contracts/contract-tlb.md`、`sdd/spec/.manifests.toml`、必要任务书；不改实现/工具/测试/RTL/其它 spec 分册/版本号；不新增规范语义。
- 注释与文档遵循 `AGENTS.md` §9；不写运行期/宿主路径；不 commit/push；临时目录按 `AGENTS.md` §8；证据脚本写运行期证据目录内 `run.sh`。

## 完成区

（待填写）

## 审阅记录

（待填写）

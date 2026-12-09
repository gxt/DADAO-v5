# m23-spec-003: contract-see 补 cfx33 与 BLK 异步源

**模块**：spec
**项目里程碑**：M23
**依赖**：`m23-spec-001`（cfx_blk 契约）、`m23-qemu-001` + `m23-gem5-002`（Vast 两平台已实现，均已验证）
**可并行分片**：否（单合约文件 + 引用面）
**预估**：3–5 h
**档位**：大改/契约（复核 ≤40 min）
**状态**：已验证

## 背景

`m23-spec-001` 把 `cfx_blk`（cfxha 33）写进 `spec/DADAO-12 §4.12`；QEMU/gem5 的 Vast 实现已合入并验证。但 `.tao/contracts/contract-see.md` 仍是旧口径：

- §3 的 `Kaiwu-Vast` 实现范围**未列 cfx33**（只列 cfx0/1/2/3/63、cfx4、cfx32、cfx15、cfx61、cfx62、cfx5）；
- 异步源表仍只有 `TIMER`=15、`PMEM_DMA`=32、`UART`=61，**无 `BLK`=33**（§3 多条、§6.3/§6.4、mask 位说明）；
- `tests/data/cfx/cfx-platform-applicability.tsv` 的 `cfx61 uart` note 还写「contract-see §3 未列 cfx_uart」（M20 遗留漂移，现行 §3 已列）。

本任务只补合约投影，不改 spec 正文、不改实现。

## 目标

1. `contract-see §3` 的 Vast 实现范围加入 **`cfx33`（blk）**：寄存器面 `cg8`/`cg15`/`cg16`、命令 `INFO/READ/WRITE/FLUSH`、DMA 与中断面；**无核内 SRAM 窗口**（空间描述全 `exists=0`）；范围外未实现 cfx 仍 ⇒ `CFXREG`。
2. 所有异步源清单/位说明加入 **`BLK` = 33**（源侧 `cfx_blk cg16 rc16/17/18`；handler 回源读 `cfx_blk cg15 rc6`（status）/`rc7`（err_code））；涉及 §3 的「异步源接口」「异步边界」「统一异步中断」、§6.3/§6.4 与 mask 位索引说明。
3. 同步修 `cfx61 uart` 的旧 note（改为「§3 已列 cfx61」），措辞与现状一致。
4. `contract-see` 文末变更记录追加一行；**版本号不变**（spec-sourced 合约版本仍投影已发布 SEE 0.8.4，内容随 0.8.5-rc 在研段；若门控要求升号，停下报告，不自行升）。
5. 若合约投影有生成物（`contract-*.md` 生成链），按现有生成方式重跑；不手改生成物。

## 接口规范

- 输入：`spec/DADAO-12 §4.12`、`m23-spec-001`/`m23-qemu-001`/`m23-gem5-002` 的已定语义、现有 `contract-see` 结构。
- 输出：`contract-see` 的 cfx33/BLK 条目 + 变更记录；`cfx61` note 修正。
- 约束：只改 `.tao/contracts/contract-see.md`（必要时其生成输入）；不改 spec 正文、实现、`tests/data/cfx`（矩阵翻转归 `m23-testcases-002`）。

## 验收标准（逐条贴真实 rc/输出）

1. `grep` 断言：`contract-see` 中 `cfx33`/`BLK`=33 出现在 §3 实现范围、异步源清单、§6.3/§6.4、mask 位索引；每处至少一条，且语义一致（贴各节原文行）。
2. `cfx61` 旧 note 0 处（grep）。
3. `check-spec-drift`/`check-contract-spec-facts`/`check-spec-numbering`/`check-spec-refs`/`check-tasks`/`check-knowledge-refs`/`check-dirs` rc=0。
4. 版本号未变（`git diff .tao/contracts/contract-see.md` 无版本头/号变化）；变更记录有本行。
5. **可达 FAIL**：删除任一 `BLK`/`cfx33` 提及 ⇒ 第 1 条 grep 断言红；`cp`+md5 还原后回绿。
6. 完成区 ≤30 行、不写运行期路径。

## 约束

- 不 commit、不 push；失败保留现场继续推进；临时目录 `/tmp/opencode/m23-spec-003/`。
- 若发现 spec 与合约语义不一致，停下写「待裁定」，不自行改 spec。

## 完成区

**测试结果**：一键证据脚本（运行期证据目录内的 `run.sh`）rc=0，30 项 PASS / 0 项 FAIL：内容断言 17 项（§3 cg16 部位、§3 异步源接口、§3 Vast 实现范围、§3 cg6、§3 `cfx_blk` 条、§3 异步边界、§3 统一异步、§6.1 handler 回读、§6.3 标题/入口/源身份、§6.4 单旋钮/编号、附录 A §3 行、版本头 0.8.4、变更记录、`cfx61` 旧 note 0 处）、版本头 diff 0 处、7 项门控 rc=0、注入段 5 项（注入生效 md5 变、注入后红、`cp`+md5 还原、回绿、还原 md5 对账）。
**修改文件**：`.tao/contracts/contract-see.md`（§3 新增 `cfx_blk` 条 + 并入 cfx33/BLK、§6.1/§6.3/§6.4、附录 A、§7 变更记录）；本任务书。
**验收结果**：门控 `check-spec-drift`/`check-contract-spec-facts`/`check-spec-numbering`/`check-spec-refs`/`check-tasks`/`check-knowledge-refs`/`check-dirs` 全部 rc=0；`contract-see` 版本头仍 `0.8.4`（diff 无版本行）；§7 新增「2026-12-09 补 `cfx_blk` 投影」行并注明版本不变；`cfx33`/`BLK`=33 在 §3 实现范围、异步源接口/边界/统一异步、§6.1/§6.3/§6.4、附录 A 各至少一处，原文行见返回说明。
**新发现/坑**：① `check-contract-spec-facts` 的 A7 `ext_async_pairs` 只抓 `TIMER|PMEM_DMA|UART`，`BLK`=33 未入门控（建议后续扩 regex 与期望表）；② `tests/data/cfx/cfx-platform-applicability.tsv` 仍按旧契约标 `33 blk` 未实现、basis 指 `contract-see §3`，与本次投影相反，按任务约束归 `m23-testcases-002` 翻转；③ `cfx61 uart` 旧 note 仅存在于 `tests/data/cfx/cfx-platform-applicability.tsv`（`contract-see` 内 0 处），本任务不改，同归 `m23-testcases-002`。
**遗留问题**：无本任务遗留；矩阵翻转与 `cfx61` note 修正归 `m23-testcases-002`（见「新发现/坑」②③）。

## 审阅记录

#### 第 1 轮 engineer 自审

**自审方式**：自主逐行审查（subagent_depth=1，无法嵌套）。审查面：`contract-see` 全文改动（§3 六处、§6.1/§6.3/§6.4、附录 A、§7）逐条对照 `spec/DADAO-12 §4.12`/`§5.3`/`§3.7` 与两平台实现（`cg6` 无 SRAM、`cg16` 源侧中断面、`BUSY` 期间写忽略）。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 §6.3 标题原只列 `TIMER`/`PMEM_DMA`，正文却含 `UART`；本次补 `BLK` 时顺带对齐 | ✅已修 | §6.3 标题改为 `TIMER`/`PMEM_DMA`/`BLK`/`UART` | `run.sh` §6.3 标题断言 PASS；`check-spec-refs` rc=0 |
| F2 同日两条 2026-12-09 变更记录并存，上一条仍写「异步源表不变」易误读 | ❌不修 | 新条目置于其上并写「承接本日保留集改动（33 已分配）」；不改历史条目（禁改写已记变更） | 变更记录断言（含「版本仍 0.8.4」）PASS；两行并存无门控冲突 |
| F3 A7 门控 `ext_async_pairs` 只抓 `TIMER/PMEM_DMA/UART`，`BLK`=33 编号漂移无法机械判 | ⏸延后 | 不改门控（任务约束只允许 `contract-see` 及生成输入） | 已登记「新发现/坑」①，交后续 infra 小项 |
| F4 注入选择删除「`cfx_blk` ⇒ bit 33」需唯一命中，防空注入假绿 | ✅已修 | 证据脚本注入前断言 `count==1`，并校验注入后 md5 变化 | 注入 apply rc=0、md5 `3a0e1d5d…→f4f47328…`、注入后红、还原 md5 回 `3a0e1d5d…` |

**结论**：F1/F4 已修并复验；F2 有据不修；F3 超出任务文件范围延后登记。交付物齐全、7 门控全绿、版本号未变，与状态「待验收」对账。

#### 第 1 轮 reviewer 验收

**重跑记录**（命令在任务 worktree 执行，退出码均现场取 `cmd; echo $?`）：
1. 仓库根执行运行期证据目录内的 `run.sh` → `RESULT: PASS` rc=0；`grep -c '^PASS'`=30、`grep -c '^FAIL'`=0，与完成区「30 PASS / 0 FAIL」逐字一致；内容断言 17 项 + 版本头/变更记录/旧 note 3 项 + 7 门控 + 注入段逐行 PASS。
2. 7 门控独立逐条 `make <g>`（不经 `run.sh`）→ `check-spec-drift`（错误 0 个）/`check-contract-spec-facts`（A 类双侧一致 PASS）/`check-spec-numbering`/`check-spec-refs`（0 violations）/`check-tasks`（仅报告型提示「①完成区已填、状态待验收」）/`check-knowledge-refs`（0 具体 `.work/**` 引用）/`check-dirs` 全 rc=0。
3. 主工作树内执行同一 `run.sh` → rc=2 `refusing to run in the main worktree`（ISS-left-019 判据实测成立）。
4. **独立注入**（非 engineer 自检）：`cp` 备份 + md5 `3a0e1d5d…` → 删 §3「统一异步中断」行 `…PMEM_DMA = 32、BLK = 33…`（脚本式 `count==1` 断言通过，md5→`95afd6b0…`）→ 重跑 `run.sh` rc=1，`FAIL §3 unified async source identity… missing ['BLK = 33']` → `cp` 还原 + `md5sum -c` OK（回 `3a0e1d5d…`）→ 重跑 rc=0 回绿。
5. 内容/版本核：`cfx33` 2 行、`BLK` 11 行、`BLK…33|bit 33` 唯一式样 4（与提交审计一致）；`未列 cfx_uart` 在本合约 0 处（grep rc=1）；基线与 HEAD 版本头均 `0.8.4`，`git diff b768f39b7..HEAD` 无 `> **版本` 行（rc=1）；§7 有 2026-12-09 行并注「版本仍 `0.8.4`」。
6. 语义对照 `spec/DADAO-12 §4.12`：cg8 几何/cg15 命令+DMA+status/err_code 两段 one-hot、`INFO`/`READ`/`WRITE`/`FLUSH`、单请求无队列、`BUSY=1` 写忽略、56 位 PA 8 字节对齐、cg16 mask/pending/ack bit0、源身份 cfxha 33、handler 回读 `cg15 rc6/rc7` —— 合约逐条一致；`§3.7` 要求静态 16 块表 ⇒ 两实现对 cfx_blk `cg6` 全 `exists=0`（QEMU `dadao_cg6_space_reg()` 无 SRAM 分支返 0、gem5 `sramGeometry()` case 33 返 false），QEMU `DADAO_CFXHA_BLK=33`、`DADAO_ASYNC_SRC_BLK=(1ULL<<33)`，与 `m23-qemu-001`/`m23-gem5-002` 一致。
7. 文件集：`git diff --name-only b768f39b7..HEAD` = 2 项（`contract-see.md` + 本任务书），与完成区「修改文件」逐项一致，未动 `tests/data/cfx`；完成区 5 非空行 ≤30，无运行期路径（证据写「运行期证据目录内的 `run.sh`」）。

**约束核验**：未 commit/push（HEAD 仍为 architect WIP `9bc098246`/`3814907e2`）；只改合约 + 任务书；spec 正文/实现/矩阵未动；版本号未升（升号须用户认可）。

**finding（均非阻断）**：F-a 证据脚本 `diff has no version-header change` 用工作树 vs 索引的 `git diff`，交付物已提交时恒为 0（该断言不可达 FAIL）；等价判据已由「version header stays 0.8.4」+ 上述基线 diff 覆盖，建议改比 `$BASE..HEAD`。F-b `check-contract-spec-facts` A7 regex 只含 `TIMER|PMEM_DMA|UART`（实读 `tools/infra/check_contract_spec_facts.py` 的 `ext_async_pairs`），`BLK`=33 未入门控，属后续 infra 小项，已登记。F-c 任务书目标 3 与「约束」冲突（`cfx61` 旧 note 实存于 `tests/data/cfx` 矩阵，禁改），工程师按约束转 `m23-testcases-002` 并在完成区披露，处置正确。

**判决：Accepted** —— 验收命令块在本人重跑下全部通过、独立注入红→还原→回绿、7 门控 rc=0、约束无违反、无文档级差错。

#### 提交审计（architect）
- **档位**：`WIP:`（reviewer 最新判决尚未 Accepted，任务书状态 `待验收`）。
- **提交号**：`9bc098246`（`WIP: m23-spec-003 contract-see 补 cfx33 与 BLK 异步源`）。
- **文件集对账**：暂存 2 项 = `.tao/contracts/contract-see.md` + 本任务书，与完成区「修改文件」逐项一致，无漏提/多提/越界。
- **抽核 rc**：`check-spec-drift`/`check-contract-spec-facts`/`check-spec-numbering`/`check-spec-refs`/`check-tasks`/`check-knowledge-refs`/`check-dirs` 均 rc=0。
- **内容核验**：§3 Vast 范围含 `cfx33`（无 SRAM 窗口、范围外仍 `CFXREG`）；§3 异步源接口/边界/统一异步、§6.1、§6.3（标题/入口/源身份）、§6.4（单旋钮/编号）、附录 A、§7 变更记录均含 `BLK`=33；`cfx61` 旧 note 在 contract-see 内 0 处；版本头仍 `0.8.4`（diff 无版本行变化）。grep：`cfx33`=2、`BLK`=11、`BLK…33|bit 33`=4。

#### 验收后提交（architect）
- **交叉复核结论**：独立重跑 `run.sh` rc=0（30 PASS/0 FAIL，内含注入段 FAIL→还原→回绿）；grep 计数 `cfx33`=2/`BLK`=11/`BLK…33|bit 33`=4/`cfx61 旧 note`=0；`check-spec-drift`/`check-contract-spec-facts` 抽核 rc=0；版本头 `0.8.4` 未变；文件集 2 项一致。F-a/F-b/F-c 均为非阻断，Accepted 合理。F-b（A7 `ext_async_pairs` regex 只含 `TIMER|PMEM_DMA|UART`）确认属实，不在本件修，待 infra 小项。
- **验收提交号**：`2668e6da4`（`m23-spec-003: 第 1 轮验收记录（reviewer Accepted）`）。

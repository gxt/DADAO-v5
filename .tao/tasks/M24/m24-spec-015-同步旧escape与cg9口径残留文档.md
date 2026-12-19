# m24-spec-015: 同步旧 escape/cg9 口径残留文档

**模块**：spec
**项目里程碑**：M24
**依赖**：`m24-spec-014` reviewer 观察 R1（范围外旧 escape/cg9 残留）；`m24-spec-011/012/013/014` 已合入
**可并行分片**：否（共享 knowledge/tdd/sim/hdl 文档）
**预估**：30–60 min
**档位**：小改（≤20 min）
**状态**：待开始
**执行环境**：本地

## 背景

`m24-spec-014` 已同步三份契约的旧 `escape` 偏移/`cg9` 帧选择与旧 semihosting 口径；reviewer 指出范围外仍残留旧口径的现行文档：
- `.tao/knowledge/MEMORY.md` 第 81 行：仍写 `escape` 的 `imms18` bit1 选帧（0=cg5、1=cg9）、cg5 偏移 0/+4、cg9 只允许 0、`imms20 ∈ {0,4,8}`；
- `tdd/inst/inventory.md` 第 182 行：`escape_ciii_cfx` 条目仍写旧 `imms20 {0,4,8}`/`cg9` 帧选择 legality；
- `sim/gem5/README.md` 第 57–58 行（及可能相关当前说明）：仍写 `escape` 旧偏移/`cg9`/`imms20`；
- `hdl/chipyard/README.md` 若干段（第 257/651–681 行附近）含旧 `immu18>=0x3FF00`/`cg9` 帧选择/`escape` 旧语义——需区分现行有效描述与明确标为历史/旧方案的段落，只修当前仍作现行口径的段落，历史记录保留但不误导；
- `sdd/spec/Toolchain-01` §3.1/§8 仍有旧 `escape`/`-multiple-to-single` 状态（**spec 改册需用户明确授权，本任务不改 spec，只在任务书待裁定记录**）。

## 目标 / 范围

1. 按现行 spec/契约（`DADAO-12 §5.1`/`SimRISC-11`、`Kaiwu §5.1`、`Toolchain-01 §5`、`Toolchain-02 §4.2`、`contract-isa/asm/see` 最新）修正上述**非 spec** 现行文档中的旧口径：
   - `.tao/knowledge/MEMORY.md` 第 81 行改为当前 `escape cfxHA` 单操作数/`imms18=0`/非0⇒ILLI/出口意图取自 cg5 rc0–rc3 口径（保留“cfx 不是 CSR”“excp_cause_ip 可写不等于安全边界”等有效事实）；
   - `tdd/inst/inventory.md` escape 条目、`sim/gem5/README.md` 当前说明、`hdl/chipyard/README.md` 当前有效描述按现行 spec/契约改写；全仓 grep 其它现行非 spec 文档中旧 `imms20 {0,4,8}`/`cg9` 帧选择/旧 semihosting 范围残留（历史/changelog/archive/ADR 不改，若历史段落需明确标注历史或保留原文，请记录判断依据并对可能误导的现行段落修正）。
   - 不修改 `sdd/spec/`、`sdd/contracts/`、归档 ADR 正文、历史 changelog、运行期产物；不改代码/补丁/测试/版本/组件 pin；不修改 `.manifests.toml` 数据（清单只写数据）。
2. 验证：grep 全仓旧串确认范围；`check_knowledge_refs`/`check_manifests_guard`/`check_dirs`/`check_task_number_refs --check`/`check_milestone_residue --check`/`check_reports`/`make check`（L1）；证据脚本 `run.sh` 落运行期证据目录内（默认+注入≥2 路如回退旧 MEMORY/inventory/README 段落→检查/门控 FAIL→`cp`+md5 还原→回绿；主树拒绝 rc=2、变更集口径）；完成区≤30 行、无运行期/宿主路径；第 1 轮自审写任务书；`**状态**` 改 `待验收`；不 commit/push；临时目录按 `AGENTS.md §8`；日志命名规则；勿用 `git add -A`/`git checkout/restore/stash`。

## 验收标准

1. 指定/全仓现行非 spec 文档中旧 escape/cg9/semihosting 口径已同步为最新口径，历史部分处置有据；`Toolchain-01` spec 未越权改动并记录待授权。
2. 门控全绿、证据脚本默认+注入可达 FAIL→还原回绿/主树拒绝 rc=2、无越界/版本改动；完成区/自审合规。

## 约束

- 允许改：本任务书、`.tao/knowledge/MEMORY.md`、`tdd/inst/inventory.md`、`sim/gem5/README.md`、`hdl/chipyard/README.md`（仅现行口径段落）、其它发现的现行非 spec 文档（改前在任务书自审列出）、运行期证据/日志。
- 不改 `sdd/spec/`（含 Toolchain-01）、`sdd/contracts/`、ADR/归档正文、历史 changelog、源码/补丁/测试/版本/manifest 数据；不 commit/push；不物理硬件操作；临时目录按 `AGENTS.md §8`；日志命名规则；勿用 `git add -A`/`git checkout/restore/stash`。

## 待裁定（需用户授权改册，本任务不改）

- `sdd/spec/Toolchain-01 §3.1`（旧 escape 偏移/imms20/cg9 帧口径）与 `§8`（`-multiple-to-single` 旧“尚未实现”）需用户明确授权改册为已实现/默认关/四条拒绝（与 `Toolchain-02 §4.2` 对齐）。

## 完成区

**测试结果**：待填。
**修改文件**：待填。
**验收结果**：待填。
**遗留问题**：待填。

## 审阅记录

（待填）

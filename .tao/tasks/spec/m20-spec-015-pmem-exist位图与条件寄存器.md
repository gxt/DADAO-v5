# m20-spec-015: pmem_exist 位图与条件寄存器（cg12/13/14 仅 exist 置位可访问）

**模块**：spec
**项目里程碑**：M20
**依赖**：无
**可并行分片**：否（单点改动集中于 `DADAO-12 §4.8` + `DADAO-22 §8` + `spec/.manifests.toml`，跨册互锁同步 + 别名表派生，无独立切片）
**预估**：2–3 h
**档位**：中改（复核 ≤40 min；跨册语义 + 别名表派生 + manifest sha 同步）
**状态**：待开始
**执行环境**：本地（只改 `spec/` 正文 + 派生别名表，不 build、不跑引擎）

## 背景（用户裁定 2026-12-04，来源 `.tao/knowledge/discussing.md` N10）

`cfx_pmem` 的 PM 区域存在性与 `cg12/13/14` 访问规则此前未定稿，本次裁定：

1. `cfx_pmem_exist`（`cg8 rc0`，RO，64 位）用**位图**：bit i = 第 i 个 PM 区域存在，上电由硬件设置；
2. `cg12/cg13/cg14` 不再固定 64×3 个寄存器：只有 `pmem_exist` 置位的区域，其 `start/size/attr` 三个寄存器可访问；访问不存在区域 ⇒ **CFXREG**；
3. **删除**「最多支持 64 个不连续 PM 区域」这句话（`spec/DADAO-12` 第 713 行）；没有这种规定。

> 本任务只落 spec 正文 + SBI 定义 + 派生别名表，**不改版本号**（用户未批升号）。引擎实现（qemu/gem5/chipyard 的 CFXREG 判定）另立任务（`discussing.md` N10 已标注）。

## 范围

### ① `spec/DADAO-12-SEE-主管系统运行环境.md` §4.8 cfx_pmem

> **注意**：裁定原文写「§4.9」，但 `cfx_pmem` 节实际是 **§4.8**（`§4.9` 是 `cfx_time`）。本任务以 §4.8 为准。

1. **`cfx_pmem_exist` 位图定义（第 746 行 `cg8 rc0` 行）**：`说明` 列由「硬件设置，指示PM区域是否存在」改为位图语义——**RO、64 位、上电由硬件设置；bit i = 第 i 个 PM 区域存在**。
2. **`cg12/13/14` 条件可访问（第 747–749 行）**：`pmem start/size/attr` 三行改为「仅 `pmem_exist` 置位的 rc 可访问，访问不存在（exist=0）区域 ⇒ `CFXREG`」（不再表述为固定 64×3 个寄存器）。`regname`/`rc` 列的写法（`cfx_pmem_start[i]` / rc 范围）须与别名表生成器 `tools/spec/gen_cfx_aliases.py` 一致（见 ③）。
3. **删除第 713 行「最多支持 64 个不连续 PM 区域」**：该句改为「cfx_pmem 管理物理存储器（Physical Memory, PM）区域。PM 仅指普通 DRAM 存储器……」；**保留**第 761 行「多个 PM 区域可以不连续。若区域地址重叠，按编号小的优先级高」。
4. **同步检查第 761 行**：「按 PM 编号从 0 开始匹配，匹配到的第一个区域」须与位图语义一致——只匹配 `exist` 置位的区域；若现文有歧义，补「存在（exist 置位）的区域」限定（内容改，不升号）。

### ② `spec/DADAO-22-SBI-主管系统二进制接口.md` §8 物理存储器管理

1. **把 `pmem_exist` 的 TODO 换成正式定义**（第 397 行代码块注释）：`@@ TODO: 遍历 cfx_pmem_exist 位图，统计置 1 的位数 = PM 区域数` → 改为 **PM 区域数 = `popcount(cfx_pmem_exist)`**（不再遍历/扫描未知编码）。
2. **同步第 348 行 `SBI_PMEM_GET_PM_COUNT` 说明**：`返回 PM 区域总数` 补 `（= popcount(cfx_pmem_exist)）`，与 SEE §4.8 位图定义互锁。

### ③ 同类表述同步检查（只同步、不扩散）

`grep` 全仓确认以下位置是否有「最多支持 64 个不连续 PM 区域」或「固定 64×3 个 PM 寄存器」类表述，**有则同步、无则记录 0 命中**：

- `spec/SimRISC-*`（预期 0 命中）；
- `.tao/contracts/contract-see.md`（已查 §2/§3 只述 SRAM/DMA，无 `pmem_exist`/64 区域表述，预期 0 命中）；
- `contracts/legality_rules.yaml`（指令编码合法性，与 PM 区域无关，预期 0 命中）。

**别名表派生**：`DADAO-12 §4.8` 寄存器表的 `regname`/`rc` 列若改动，须重跑 `tools/spec/gen_cfx_aliases.py` **重新生成** `.tao/contracts/contract-cfx-aliases.md`（该文件 `AUTO-GENERATED`，**禁手工改**），并跑 `make check-cfx-aliases check-cfx-alias-table` 确认 0 problem；若只改 `说明` 列、`regname`/`rc` 列不变，则别名表不动（仍需跑门控自证）。

### ④ 版本号与变更记录

- **不改版本号**（`DADAO-12`/`DADAO-22` 均保持 `0.8.4`）。
- 两册附录「版本与变更记录」的 `### 0.8.4（2026-12-04）` 段各追加一条，标题用 **「（内容改，版本仍 0.8.4）」** 标记，正文简述位图 + 条件寄存器 + 删 64 不连续表述；**不带任务号 / ADR 号 / 表格**（`check-spec-changelog` 硬约束）。
- 同步 `spec/.manifests.toml` 中 `DADAO-12-SEE-…` 与 `DADAO-22-SBI-…` 两文件的 `sha256` 为改后实际值（`check-manifests-guard` 双向校验）。

## 验收

1. `make check-spec-drift check-spec-changelog check-spec-numbering check-contract-spec-facts check-manifests-guard check-cfx-aliases check-cfx-alias-table` 全部 rc=0（贴真实输出 + 退出码）。
2. `grep -rn '最多支持 64 个不连续' spec/` 返回 0 命中（**判据用「不连续 PM 区域」而非裸「最多支持 64」**：`DADAO-12` 第 18 行「最多支持 64 个核芯功能扩展」是合法表述、不在删除范围）。
3. 两册变更记录含「内容改，版本仍 0.8.4」，且版本号字段仍为 `0.8.4`（`check-spec-changelog` 册头/互锁组一致）。
4. `spec/.manifests.toml` 中 DADAO-12 / DADAO-22 的 `sha256` 与改后文件 `sha256sum` 一致（`check-manifests-guard` rc=0）。
5. 可达 FAIL：证据 `run.sh` 含注入反例（如临时把某册版本号或「最多支持 64 个不连续」回写 → 断言 FAIL → `cp`+md5 还原 → 回绿），贴「注入 → FAIL → 还原 → 回绿」真实输出。

## 约束

独立 worktree（分支 `m20-spec-015`）；**只改** `spec/DADAO-12-SEE-…`、`spec/DADAO-22-SBI-…`、`spec/.manifests.toml`，以及（仅当 ③ 触发时）`.tao/contracts/contract-cfx-aliases.md`（须经 `gen_cfx_aliases.py` 生成，禁手工改）；**不改版本号**；不提交 git；还原一律 `cp`+md5（禁 `git checkout/restore/stash`）；证据脚本 = 运行期证据目录内固定名 `run.sh`，日志命名 `<TASK-ID>-<purpose>.log`；完成区 ≤30 行、无运行期路径；`cfx_pmem_exist` 术语用「位图」、`bank` 仍指寄存器组（术语红线）。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

### 第 1 轮 engineer 自审

（待填）

### 第 1 轮 reviewer 验收

（待填）

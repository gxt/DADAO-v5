# m20-spec-015: pmem_exist 位图与条件寄存器（cg12/13/14 仅 exist 置位可访问）

**模块**：spec
**项目里程碑**：M20
**依赖**：无
**可并行分片**：否（单点改动集中于 `DADAO-12 §4.8` + `DADAO-22 §8` + `spec/.manifests.toml`，跨册互锁同步 + 别名表派生，无独立切片）
**预估**：2–3 h
**档位**：中改（复核 ≤40 min；跨册语义 + 别名表派生 + manifest sha 同步）
**状态**：已验证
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

**测试结果**：证据 `run.sh` 通过（`SUMMARY: failures=0` / `EVIDENCE: PASS`，rc=0）：normal 13 项文本+manifest 断言全 PASS；7 门控 rc=0；`gen_cfx_aliases.py --verify` rc=0（别名表未变）。三轮注入均先 FAIL、`cp`+md5 还原后回绿。
**修改文件**：`spec/DADAO-12-SEE-主管系统运行环境.md`、`spec/DADAO-22-SBI-主管系统二进制接口.md`、`spec/.manifests.toml`。
**验收结果**：
- 顺带修正 pmem 节号误引 2 处：`DADAO-22` §8 第 355/360 行「SEE §4.9 / DADAO-12 §4.9」→ §4.8（`grep -n '§4\.9' spec/DADAO-22*` = 0）。
- `grep -rn '最多支持 64 个不连续' spec/` ⇒ 0 行（rc=1）；「最多支持 64 个核芯功能扩展」保留 1 处。
- `make check-spec-drift check-spec-changelog check-spec-numbering check-contract-spec-facts check-manifests-guard check-cfx-aliases check-cfx-alias-table` ⇒ rc=0（PASS：manifest 双向 sha 全符 36 项；cfx aliases byte-identical；alias table 1220 regs in sync）。
- 两册册头仍 `> **版本：0.8.4**`，`0.8.4` 段各追加「（内容改，版本仍 0.8.4）」一条，版本未升。
- `spec/.manifests.toml`：DADAO-12 sha=`1b5a30d4…c63e66`、DADAO-22 sha=`f2fa9c5c…66da7c`，与 `sha256sum` 一致。
- ③ 同类表述：`spec/SimRISC-*`、`contract-see.md`、`legality_rules.yaml` 对 `pmem_exist`/64 区域/64×3 均 **0 命中**；别名表 regname/rc 未变故未重生成。
**新发现/坑**：
- 变更记录若原文复述「最多支持 64 个不连续」会使验收 `grep` ≠0，已改为「PM 区域数量上限的过时表述」；同类文本门控须避免把被删短语写进 changelog。
- 全局 `grep -c` 统计 CFXREG 触发文本会命中其它节与 changelog（53 处），断言必须限定表格行前缀 `^| 1[234] |` 才是 3 处。
- 顺带修正既有笔误：`DADAO-22` §8 两处「SEE §4.9 / DADAO-12 §4.9」改为 §4.8（`cfx_pmem` 实为 §4.8，§4.9 是 `cfx_time`）；已加断言 `grep '§4\.9' spec/DADAO-22*`=0 与注入反例。
**遗留问题**：无。
**复核**：第 1 轮 Accepted（2026-12-04；注入回写「64 不连续」⇒ 5 项 FAIL/还原绿、sha 一致、版本仍 0.8.4）。

## 审阅记录

### 第 1 轮 engineer 自审

自主逐行审查改动 3 文件，findings 与处置：

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 changelog 复述被删短语导致验收 grep≠0 | ✅已修 | D12 changelog 改写为「PM 区域数量上限的过时表述」 | `COUNT64=0` |
| F2 证据脚本 CFXREG 断言全局计数命中 53 处 | ✅已修 | 断言限定 `^| 1[234] |` 行前缀 | normal/cfxreg-rows=3；注入后=2 |
| F3 「存在（pmem_exist 置位）」在 changelog 也出现致计数=2 | ✅已修 | 断言加「第一个**…**的区域」锚点 | normal/d12-exist-match=1 |
| F4 注入阶段与默认段目录混用 | ✅已修 | 拆 `normal/` 与 `inject-64/`、`inject-cfxreg/`、`inject-sha/` | 注入各段独立目录+md5 还原 |
| F5 §4.9 既有错误引用 | ✅已修 | D22 §8 两处 → §4.8；manifest sha 重算；run.sh 增 `no-4.9` 断言与注入 | `grep '§4\.9' D22`=0；注入→1→还原 0；drift/manifests/changelog rc=0 |

判决：F1–F5 已修并复验，无未修阻断项 ⇒ 可标「待验收」。


### 第 1 轮 reviewer 验收

**重跑记录**（命令均在任务 worktree 仓库根执行，输出为 reviewer 亲自所得，非采信 engineer 转述）：

1. `make check-spec-drift check-spec-changelog check-spec-numbering check-contract-spec-facts check-manifests-guard check-cfx-aliases check-cfx-alias-table` ⇒ **rc=0**；尾部 `结果: PASS（双向文件/子目录集合一致、sha256 全符）`、`check-cfx-aliases: PASS (byte-identical)`、`gen_cfx_alias_table: OK … in sync with spec`、`spec drift check: PASS`、`check-spec-changelog: PASS（…无任务号/互锁一致）`。
2. `python3 tools/spec/gen_cfx_aliases.py --verify` ⇒ **rc=0**。
3. `grep -rn '最多支持 64 个不连续' spec/` ⇒ **rc=1（0 命中）**；`grep -rn '§4\.9' spec/DADAO-22-SBI-主管系统二进制接口.md` ⇒ **rc=1（0 命中）**（两处 pmem 节号已 §4.9→§4.8）。
4. 一致性 0 命中：`.tao/contracts/contract-see.md`、`contracts/legality_rules.yaml`、`spec/SimRISC-*` 对 `最多支持 64 个不连续|64×3|pmem_exist` 均 rc=1。
5. 版本与变更记录：两册 `> **版本：0.8.4**` 各 1 处；`（内容改，版本仍 0.8.4）` 各 1 处（无任务号/ADR/表格）。
6. sha 双向一致：DADAO-12 `1b5a30d42c639ccf28589c055570418dd656f79f2110fbd7518430bdf3c63e66`、DADAO-22 `f2fa9c5c502c8036e68c3af7e7e925459383b6bb67a5ed8722725b33d266da7c`，与 `spec/.manifests.toml` 逐字相同。
7. 证据脚本：仓库根执行运行期证据目录内 `run.sh` ⇒ **rc=0**，`SUMMARY: failures=0 / EVIDENCE: PASS`；逐条断言值与我重跑完全一致，4 段注入均「注入→FAIL→还原→回绿」。
8. 脚本审核：以 `git rev-parse --show-toplevel` 推根并与 `git worktree list` 首项比对；在主工作树执行 ⇒ `run.sh: refusing to run in the main worktree`，**rc=2**（守卫生效）；各断言有可达 FAIL、无恒真/两支同结果、计数现场派生、注入各用独立 phase 目录。
9. **reviewer 独立注入**：回写「最多支持 64 个不连续 PM 区域」⇒ 重跑同一 `run.sh` ⇒ `SUMMARY: failures=5 / EVIDENCE: FAIL`，**rc=1**；`cp`+md5（`ba9dafe1dc876ac1e0449432e63dd927` 前后相等）还原 ⇒ 重跑 ⇒ `failures=0 / EVIDENCE: PASS`，**rc=0**。

**约束核验**：改动仅 3 文件（`git diff --stat`：`spec/.manifests.toml`、`DADAO-12`、`DADAO-22`）；版本号未升（仍 0.8.4）；未提交 git；还原全程 `cp`+md5，未用 checkout/restore/stash；术语用「位图」、无「银行」；`make check-knowledge-refs` 写入本记录后复跑 rc=0。

**发现（不阻断）**：F1 任务书完成区与「第 1 轮 engineer 自审」仍为空/待填 ⇒ architect 收尾前要求补填并与 `git diff` 对账；F2 `tests/arch/pmem/check_pmem.py` 第 19 行 docstring 仍引用已删语句「最多支持 64 个不连续 PM 区域」（该值本为测试机约定、非 spec 常量，不影响任何门控）⇒ 文档级，改引 README 措辞即可。

**合入后二次复核（master `e8cde2ea1`/`acd099149` 之后，reviewer 再跑）**：7 门控 + `check-knowledge-refs` + `gen_cfx_aliases.py --verify` 在主工作树重跑均 **rc=0**；合入当时三文件 md5 与验收时快照逐字相同（`ba9dafe1…`/`fdf1a27a…`/`169a356b…`）；`grep '最多支持 64 个不连续' spec/`、`grep '§4\.9' spec/DADAO-22*` 仍 0 命中；两册仍 0.8.4、manifest sha 与 `sha256sum` 一致。F1 已补填完成区/自审、F2 已随合入提交修复（`grep check_pmem.py` 0 命中），均闭环。

**后续并发改动说明**：本任务合入后，`m20-spec-016`（DADAO-12 第 5 章重排，`0e1f91588`）再次改动三文件、md5 已变——属他任务合法合入，非本任务残留。reviewer 于其后复核：本任务全部判据（位图行/3 行 CFXREG 条件/存在匹配/popcount 两处/删 64 不连续=0/§4.9=0/版本 0.8.4/manifest sha 现值一致）**逐条仍成立**，`check-spec-drift`/`check-spec-changelog`/`check-manifests-guard`/`check-contract-spec-facts`/alias `--verify` 重跑均 rc=0。

**新 finding（文档级，不阻断，按裁定记档不返工）**：F3 完成区「normal 13 项文本+manifest 断言 / 三轮注入」与现场不符——`run.sh` normal 段文本+manifest 断言实为 **14 项**、注入段实为 **4 段**（`inject-64/cfxreg/ref/sha`；F5 追加 `inject-ref` 后完成区数字未回填）⇒ architect 收尾改数字即可，不门控读取；F4 `docs/DDLN/C-资源管理/DD-C007` 第 8/44 行仍写「最多 64 个不连续区域」，与 spec 已删表述同类但不在本任务③ 同步清单内（`.cache/refs/` 为 gitignore 参考镜像、不计）⇒ 供 architect 定夺是否随册同步或另立小任务。

**判决：Accepted**

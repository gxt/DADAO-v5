# m20-chipyard-002: RTL cfx 寄存器与异常迁移

**模块**：chipyard
**项目里程碑**：M20
**依赖**：W1（`m20-spec-002`/`m20-idl-001`/`m20-llvm-004`）；可与 W2 并行，验收排后
**可并行分片**：否（RTL 组件写者）
**预估**：8–12 h
**档位**：大改（RTL）
**状态**：已验证

## 背景

执行 `m20-spec-001` 已决口径：新 cg4/5/6/7、scratch 2..16、PTWFAULT/PTWACCERR、cfx 编号、UART32/33（cfxha61 异步源）、中断删除、每 cfx 五种原因。

## 范围

- `components/chipyard/patches/**` 的 Gewu/Cfx 寄存器组、decoder、cause 位图、PTW/TLB；
- UART32/33、time=62、uart=61、power、hart；IPI/UART 中断/power 后三项删除；
- `tests/arch` 的 RTL 代表探针、changelog、补丁序列。

## 验收

1. RTL 与 spec/契约一致；旧 cg/旧编号/旧名称残留 0；资源/时序变化有记录。
2. Verilator/`check-arch` RTL 代表集真 rc；`check-patch-tree` chipyard 段 0 problem。
3. PTW 用例按既有 PTW 路径适配为 `PTWFAULT 1<<15` + `cfx_ptw cg8 rc4` ID；不新增专用 PTWFAULT/PTWACCERR 用例。
4. 至少一条可达 FAIL；证据落运行期证据目录内 `run.sh`；RTL 长构建按节点/本地已有流程。

## 约束

独立 worktree（分支 = `m20-chipyard-002`）；不提交 git；不改 `spec/`、契约、qemu/gem5/内核/LLVM；组件补丁按 `docs/Process-01` 重导。

## 完成区

**测试结果**：私有 RTL/Verilator 构建 Vast/Tiny 均 rc=0、`%Error`=0（Vast elab+sim 275–280 s）；`run.sh` A/C/D `PASS=11 FAIL=0`、`--inject` `PASS=13 FAIL=0`。Vast 探针 27/27（time=62/UART=61/PTW=4、PTW detail `0x10`、保留行/窗口外/保留 cfxha 三类故障）；Tiny `01-load-store` 的 `ld.o_rrii_ra`/`st.o_rrii_rd`/`ldm.ut_rrri_rd` 全绿（8 个 `stm.*` 为 master 基线红，未归因本件）。`check-patch-tree` 464 patches OK（chipyard 31 + testchipip 2）、`--source-state chipyard` base+1 clean、`check-cfx-coverage` PASS、`check-component-changelog`/`check-no-residue` PASS。
**修改文件**：组件补丁 9 份（`GewuFile`、`WumingCore`、`WumingPtw`、`WumingTlb`、`WumingParams`、`WumingDecoder`、`WumingCache`、tiny/vast BootROM hex）；`components/chipyard/README.md`/`changelog.md`；`tests/ee-vast/power_vast.S`；`tools/chipyard/cfx/{m20cfx.S,m20cfx.lds,check_m20cfx.py}`。
**验收结果**：Vast sim md5 `cc640f75…`、Tiny `4fbfd60d…`（`ISS-453`：md5 仅记录）；Tiny/Vast hex md5 `9bb32ced…`/`608882ba…`；`GewuFile.scala.patch` md5 `4165aa56…`。注入 `PTWFAULT_BIT 15→14`（GewuFile md5 `c439d985…`→`38931c38…`）⇒ 探针 FAIL（`ptw_cause expected=0x8000 actual=0x4000`）；`cp`+md5 还原、`touch` 重建 ⇒ PASS 且源 md5 回 `c439d985…`、私有树 clean。
**新发现/坑**：① Vast RTL `POWER_RTL_BODY` 的 hmon 返回槽仍是 `HMON_BASE+0xF8`，`m19-testcases-005` 把数据页迁到 `0xC00` 后所有 Vast 探针在 hmon 入口反复 `CFXREG`；本件改到 `HMON_BASE+0xC18` 并重出 Vast hex。② `+loadmem` 同时装核内窗口与 PA 窗口；PTW 缺页探针须在 PA0 显式装零 L1 表项，否则未初始化 PA RAM 使 walker 走非 PTW 分支（detail=0）。③ `make_patch` 的 E1 要求 base+1：私有树的工作提交须 `--amend` 到 `apply_series` 的提交后再导出。④ conda 的 `python3` 是 3.10（无 `tomllib`），证据脚本只在 `build_cfg` 内前置 conda PATH。⑤ `+verbose` + 大模型下 Vast 仿真约 8k cycles/s，探针有效段 ~122k cycles。
**遗留问题**：`tests/inst/11-cfx` 4 个旧向量与 `tests/arch/**` 的旧 cfx/PTW 期望仍红，归 `m20-testcases-006`；`cfx_uart` 无设备事件源，`pending` 恒 0（寄存器面/源位已实现）；Tiny 的 `cg0`–`cg2`/`cg3 rc12` 仍未实现（`commonRows` 未开，沿用既有 Tiny 部分面），本件未扩面。

## 审阅记录

#### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 cg4/cg5/cg6/cg7 重排只覆盖 common cfx | ✅已修 | `GewuFile` 的 `CommonEntry` 对每个已实现 cfx 建立；cg4–cg7 走 base/cfg，`commonRows` 只门控 cg0–2/cg3 rc12 | 探针 27 槽（time/UART/ptw 的 cg5/cg6/cg7 行）全绿 |
| F2 PTW detail=0 被误当 PTWFAULT | ✅已修 | `WumingCore` 对 `r.detail==0` 走 `enterMemFault`（plain CFXMEM），非零才 `enterPtwFault` | 探针首次红（detail=0）后改；最终 `ptw_detail=0x10`、`ptw_cause=0x8000` |
| F3 Vast 探针在 hmon 入口循环 CFXREG | ✅已修 | `power_vast.S` 返回槽 `0xF8`→`HMON_BASE+0xC18`；重出 Vast hex | 修复前探针超时；修复后 27/27 PASS |
| F4 PTW 缺页探针依赖未初始化 PA RAM | ✅已修 | 探针 ELF 增 PA0 的零 L1 表项 PT_LOAD | `ptw_detail=0x10`（MISSDGP）稳定 |
| F5 导出被 E1 拒绝（base+2） | ✅已修 | 私有树工作提交 `--amend` 到 apply-series 提交 | `make_patch` 8 written/23 unchanged；`--source-state` base+1 clean |
| F6 证据脚本用 conda python（无 tomllib） | ✅已修 | `run.sh` 去掉全局 conda PATH，只在 `build_cfg` 内前置 | A/C/D 由 rc=1 转 `PASS=11 FAIL=0` |
| F7 旧 cg/PTW/名称残留 | ✅已修 | 清理 RTL 注释与常量；`grep` gate | `old cfx/PTW symbols in RTL sources=0` |

**判决**：全部 finding 已修；RTL 探针、Tiny 非回归、门控与注入/还原证据均真实通过，状态置 `待验收`。

#### 第 1 轮 reviewer 验收

**重跑**（仓库根执行运行期证据目录内的 `run.sh`，2026-11-29 03:47–04:55）：
1. `ONLY=A,C,D SKIP_BUILD=1` → `evidence: PASS=11 FAIL=0` rc=0：check-patch-tree rc=0（464 patches OK）、source-state base+1 clean、cfx-coverage PASS、旧符号 grep=0、Vast 探针 `PASS (27 slots)` rc=0、Tiny 3 例 rc=0。
2. `--inject` → `PASS=13 FAIL=0` rc=0：注入 `PTWFAULT_BIT 15→14` ⇒ 探针 rc=1 报 FAIL；`cp`+md5 还原（`c439d985…` 相等）+ 重建 ⇒ rc=0 回绿、私有树 status 空。
3. reviewer 独立注入：`WumingParams val time 62→34`（md5 `918f6a4c…`→`0f6c8ca6…`）⇒ 重建（elab/verilator rc=0）后探针 rc=1（semiout 0 B，trace `cfx2 ha=62 ok=0` 循环）；`cp` 还原 md5 回 `918f6a4c…`、重建 rc=0 ⇒ `PASS (27 slots)` rc=0。（我方前 2 次手工构建因 tmpdir 传相对路径失败，根因在我方命令，改绝对路径后成功，重试 2 次已记。）
4. 直接跑 `check_m20cfx.py --sim <私有构建的 Vast sim>`：27/27 rc=0，sim md5 `cc640f75…`；`--self-test` 期望现场派生（time=62/uart=61/ptw=4、PTWFAULT=0x8000、MISSDGP=0x10、scratch N=2）。
5. BootROM hex：tiny 由 `tests/ee-tiny` 源重出 image `--check-hex` rc=0、hex md5 `9bb32ced…` 与入库相等；vast 按 `make build-bootrom` 的 RTL 腿（`POWER_RTL_BODY=1`+tiny hmon+smon）重出，与入库逐字节相同（`608882ba…`）⇒ 构建产物、非手改。

**红集归因**（同向量在本件私有 sim 与共享 master 源树 sim 双跑）：
- `stm.o_rrri_rd`/`stm.b_rrri_rd`：mine rc=1 & master rc=1 ⇒ master 基线红，非本件引入（同族共 8 个）。
- `tests/inst/11-cfx`：`cfx2rc`/`cfx2rd`/`escape` mine rc=1、master rc=0 ⇒ **由本件 RTL 迁移引入**（旧向量期望旧编号/布局，任务书遗留问题已声明归 `m20-testcases-006`）；`fence` 双 rc=1（基线红）；其余 3 例双绿。本件上共 4 红，与完成区数量一致。
- `check_ptw_rtl.py --only arch-ptw-002` rc=2：SETUP `check_ptw_regs: spec §3.6 not found` —— `m20-spec-002` 合入后 §3.6 已改为 cg5 出口现场、旧高位位图表消失 ⇒ spec 迁移既有失配，非本件引入。

**约束核验**：
- 范围：`git status -uall` 16 行 = 9 份组件补丁 + README/changelog + `power_vast.S` + 3 个 cfx 工具 + 任务书；无 spec/契约/qemu/gem5/内核/LLVM 改动；共享 chipyard 源树 status 空、源文件 mtime 均早于本件 ⇒ 未被写。
- 语义抽查与探针期望一致：`PTWFAULT_BIT=15`、`PTWACCERR=bit15`（`cfx_ptw cg8 rc4`）、`WumingCfxHa{ptw4,uart61,time62,power63,hart15}`、decoder 可实现集 `0–5/15/32/61–63`、UART `cg32/cg33`+`cg16`+cfxha61；无 IPI/power 后三项残留。
- `power_vast.S`：master 为 `[HMON_BASE,0xF8]`，`m19-testcases-005` 迁数据页 `0xC00` 后槽应为 `+0xC18`，`m19-testcases-006` 完成区明确豁免该处 ⇒ 既有失配，本件修正，非改坏。
- 完成区 9 行（≤30）、grep 无运行期路径；`run.sh` 判据全为 rc/内容，sim md5 仅 echo（ISS-453：md5 不作判据）。

**finding（不阻断）**：① README 既有段落仍写 `HMON_BASE+0xF8`（文档小错，交 architect 收尾改）；② `run.sh` A 段 `464 patches OK` 为写死计数（实测恰 464、非恒真，建议改现场派生）。

**快照对账与并发改动披露**：验收后 `git status -uall` 行集与验收前快照逐行相同（16 行）、22 份目标文件中 21 份 md5 全等；`tests/ee-vast/power_vast.S` 于验收期间 04:03:35 被第三方并发改动（md5 `84307f7e…`→`05d6e82a…`，仅新增一行注释 `cg5 rc2`→`cg4 rc2` 的语义修正，与 0.8.1 一致），发生在我全部重跑之前/之中且为纯注释，不影响任何探针/构建/对照结论（hex 重出于其后、与入库仍逐字节相同）；共享 chipyard 源树 status 空、私有树还原后 status 空。

**判决**：**Accepted** —— 验收命令块在我方重跑下全绿、独立注入真红并回绿、约束无违反；11-cfx 中 3 例为本件引入的预期迁移红（已披露归 `m20-testcases-006`），arch/PTW 红根因在 `m20-spec-002`，均不构成本件验收面缺口。

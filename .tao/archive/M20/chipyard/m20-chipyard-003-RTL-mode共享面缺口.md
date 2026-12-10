# m20-chipyard-003: RTL mode/共享面缺口（Vast cfx3/cfx4、Tiny cfx3/cfx63；暂不派）

**模块**：chipyard
**项目里程碑**：M20
**依赖**：**`m21-chipyard-001`（迭代除法 RTL）合入后再派**（同一 chipyard 组件写者，避免与 M19 冲突；暂不派）
**可并行分片**：否（chipyard 组件写者）
**预估**：4–8 h
**档位**：大改（RTL，复核 ≤60 min）
**状态**：已验证
**执行环境**：本地（私有树 + 探针；不改其它引擎）

## 背景（ISS-m20-018 的非 cfx1 部分）

RTL 的 mode/共享面缺口（`m20-integ-002` 实测，477 条已登记差异的主体）：

- ① Vast cfx3/cfx4 的 `cg0–cg2`、`cg3 rc12` 返回 `CFXREG`（QEMU/gem5 通过）；
- ② Tiny cfx3/cfx63 同类 mode rows + cfx3 `cg15 rc3`；
- ③ Vast cfx1 `jmon` 未实现 —— **本件不覆盖**（用户 2026-11-29 裁定 Vast 不实现 cfx1，矩阵已由 `m20-testcases-020` 收口）。

期望见 `tests/data/cfx/three-way-report.md`。处置：按 `DADAO-12 §3.1–§3.3` 补 RTL 共享面/模式行（`switch_run_mode`/`excp_vector` 复位 2/0、`cg3 rc12` 委托面、`cg15 rc3` 异步掩码），补探针。

## 目标

1. 补 Vast cfx3/cfx4 的 `cg0–cg2` 共享面 + `cg3 rc12`；Tiny cfx3/cfx63 同类 mode rows + cfx3 `cg15 rc3`。
2. 复位/模式值符合 `DADAO-12 §3.1–§3.3`（`switch_run_mode`=2、`excp_vector`=0 等）。
3. 补探针断言（负控可达 FAIL）。

## 范围（真源与落点）

- `components/chipyard/patches/**`（Wuming RTL 的 cfx 寄存器/decoder；改 patch 源，不直接改工作源码树）。
- 探针（`tools/chipyard/` 或 `tools/testcases/` 对应断言）；`components/chipyard/changelog.md`、本任务书。

## 约束

1. 独立 `git worktree`（分支 = `m20-chipyard-003`）；**暂不派，等 `m21-chipyard-001` 合入后再派**；不提交 git。
2. 届时用私有树：`tools/infra/private_source.sh chipyard m20-chipyard-003` → 改补丁 → 删源树 → fetch → apply_series → rebuild；判据 `check-patch-tree` chipyard 段 0 problem + 探针；不改 qemu/gem5/linux/LLVM/spec/契约。
3. 期望值以 `DADAO-12 §3.1–§3.3` + `tests/data/cfx/three-way-report.md` + 矩阵（cfx1 已 not-applicable）为准。

## 验收（逐条贴真实 rc）

1. 修复后：Vast cfx3/cfx4 `cg0–cg2`/`cg3 rc12`、Tiny cfx3/cfx63 mode rows + `cg15 rc3` 读回符合 `DADAO-12 §3.1–§3.3`。
2. 探针断言 PASS；`check-patch-tree` chipyard 段 0 problem；`check-component-changelog` rc=0。
3. **可达 FAIL ≥1 路**：注入把某共享面改回 `CFXREG` ⇒ 探针红；`cp`+md5 还原重建回绿。

## 完成区

**测试结果**：运行期证据脚本 A–F 全绿（`evidence: PASS=44 FAIL=0`，rc=0）。私有树 Vast `make verilog`+Verilator 289 s、Tiny 86 s（rc=0、`%Error`=0；sim md5 `68ee22eb…`/`391939f2…`，与首轮构建一致）。定点探针：`check_m20cfx`（Vast）27/27（改前改后同）、`check_moderows` 两机各 81/81；`run_probe --engines chipyard --machines vast,tiny --groups g1,g2,g6`：改前（共享树 base+1 的基线 sim，行为与本件基线的 76/75 槽红一致）`diffs=231 accepted=231`，改后 `PASS diffs=0 accepted=0 fatal=0`，本件范围（cfx3/cfx4/cfx63 的 cg0–cg2 全 rc、cg3 rc12、Tiny cfx3 cg15 rc3）125 个采样点 0 差异。改前 `check_moderows` 基线同两探针红：Vast 76 槽、Tiny 75 槽（cause=0x4 `CFXREG`）。注入 `cfx_ptw commonRows=false`（私有源 md5 `d40ce451…`→`ff03ad97…`）⇒ 探针 rc=1（`ptw_cg0_rc0_read.cause` 期望 0、实际 0x4）；`cp`+md5 还原（回 `d40ce451…`）重建 ⇒ 81/81 PASS、私有树 status 空。`check-index-blobs` rc=0（359 份 new-file 全绿；改前 3 mismatch）、`check-patch-tree --source <私有>` 466 patches / 0 problem / `--source-state` base+1 clean、`check-cfx-coverage` PASS、`check-component-changelog` rc=0。
**修改文件**：`components/chipyard/patches/generators/dadao-gewu/src/main/scala/gewu/GewuFile.scala.patch`、`.../dadao-wuming/src/main/scala/wuming/common/WumingParams.scala.patch`（内容）；`.../chipyard/src/main/scala/config/DadaoConfigs.scala.patch`、`.../dadao-wuming/.../WumingLoadMem.scala.patch`、`.../WumingTile.scala.patch`（仅 `index` 行）；`components/chipyard/README.md`、`components/chipyard/changelog.md`；新增 `tools/chipyard/cfx/{moderows.S,moderows-vast.lds,moderows-tiny.lds,check_moderows.py}`；本任务书。证据脚本 `run.sh` 落运行期证据目录（不入库）。
**验收结果**：见 `run.sh` 逐项输出；`run_probe` 报告 `PASS diffs=0 accepted=0 fatal=0`（`accepted=0` ⇒ 本件范围内原 `ACCEPTED_DIFFS` 条目已不再命中，未改 `ACCEPTED_DIFFS`）。Tiny `01-load-store` 三个代表例（`ld.o_rrii_ra`/`st.o_rrii_rd`/`ldm.ut_rrri_rd`）rc=0 不回归。
**新发现/坑**：① **手改 new-file 补丁必须同步 `@@ -0,0 +1,N @@` 的行数**：body 行数不符时 `git apply` 不报错而是按 N 截断（本轮 `GewuFile` 末行 `}` 被吃掉，编译报 `'}' expected but eof found`）。② **`make_patch` 的 §6.2 比较会归一化 `index` 行**，故「重导」不会刷新陈旧 index（`ISS-left-026` 的根因）；修复只能删目标补丁后重导（或 `check_index_blobs.py --fix`）。③ Tiny 模拟器与 Vast 不同，须带 `+permissive-off <binary>`，否则 `No binary specified` + 空签名流。④ 无故障捕获的探针在缺行时不是"报红"而是**陷入固件重试**（实测 300 s / 905k cycles 仍未到 SIG_BEGIN）；每次访问前把 `cg5 rc2` 指向落地槽才能让缺行变成逐槽 `CFXREG`。
**遗留问题**：`tests/shared/asm/perm_hypv.inc` 的注释仍写「`ptw/cache/power` 的 `cg3 rc12` 是 `CFXREG`」——本件后 `cfx_ptw`/`cfx_power` 的 `cg3 rc12` 已实现（`cfx_cache` 早已实现），该注释成旧口径；属共享文件、不在本件范围，建议随下次 `tests/shared` 改动一并更正。`ACCEPTED_DIFFS` 的 chipyard 条目（`ISS-m20-021`）仍保留，现为死条目。`check_dead_refs` 基线红（`tools/linux/suite/build_suite.py` 的 `tools/include` 缺失，与 master 逐行相同），非本件引入。

## 审阅记录

#### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 new-file 补丁手改后 hunk 行数未同步 ⇒ `git apply` 截断末行 | ✅已修 | 按实际 body 行数改 `@@ -0,0 +1,N @@`（2390/501），重放后 `tail` 校验文件尾 `}` | 首次构建 elab rc=2（`'}' expected but eof found`）；修正后 Vast/Tiny elab+Verilator rc=0 |
| F2 `make_patch` 归一化 `index` 行 ⇒ 重导不修陈旧 index | ✅已修 | 删 5 份目标补丁后从私有树重导（5 written/27 unchanged） | `check-index-blobs` 先 3/5 mismatch → 后 rc=0（359 份 OK） |
| F3 Tiny 仿真器缺 `+permissive-off <binary>` ⇒ 空签名流 | ✅已修 | `check_moderows.run_sim` 命令改与 `run_probe` 同形 | 改前 `stream length expected=648 actual=0`；改后 tiny 81 槽 |
| F4 探针无故障捕获 ⇒ 缺行陷入固件重试（超时） | ✅已修 | `OBS_ARM/OBS_READ/OBS_WRITE`：访问前设 `cg5 rc2` 落地槽 + 清 cause，逐槽记 cause/值（81 槽） | 改前基线 300 s 超时（905k cycles）；改后基线 76/75 槽红、改后 0 红 |
| F5 `asyncIntrMaskOpt` 与 `cfx_hart` 绑定 ⇒ Tiny 无 `cg15 rc3` | ✅已修 | 存储改无条件 `val asyncIntrMask`（4 处调用点改直取），`asyncModel` 仍只管进入判定 | Tiny `hmon_cg15_rc3_read/readback` PASS；run.sh 断言 `asyncIntrMaskOpt` 残留=0 |
| F6 `commonRows` 的 `require` 白名单缺 `cfx_ptw`（开 ptw 会 elaboration 失败） | ✅已修 | `require` 加 `ptw.exists(_.cfxId == c.id)` 并更新 message | Vast/Tiny elab rc=0；`cfx_ptw` 的 17 槽全绿 |
| F7 README「Tiny 不开 commonRows」成旧口径 | ✅已修 | 该句加 `m20-chipyard-003` 起两机型都开；新增本件小节 | `docs` 与代码一致；A 段门控全绿 |
| F8 `tests/shared/asm/perm_hypv.inc` 注释（ptw/cache/power 的 `cg3 rc12` 是 CFXREG）已过时 | ⏸延后 | 不改（共享文件、不在本件范围） | 已在完成区「遗留问题」登记 |

**判决**：F1–F7 已修并有真实复验证据；F8 延后已登记（纯注释，不影响判据）。探针、门控、注入/还原均真实通过，状态置 `待验收`。

#### 第 1 轮 reviewer 验收

**重跑（仓库根执行运行期证据目录内的 `run.sh`，无参全量）**：`evidence: PASS=44 FAIL=0`、`RUNSH_EXIT=0`。分段真实输出：A 静态 11/11（`check-index-blobs rc=0 / 359 new-file OK`；私有源 `check-patch-tree rc=0 / 12 patch set(s), 466 patches OK`、`--source-state chipyard base+1 clean`；`check-cfx-coverage PASS all checks`；`check-component-changelog rc=0`；`asyncIntrMaskOpt` 残留 0）；B `Vast 287s / Tiny 87s`、elab+verilator `rc=0`、`%Error=0`、sim md5 `68ee22eb…`/`391939f2…`；C `check_m20cfx: PASS (27 slots)`、`check_moderows: PASS (vast, 81 slots)`、`PASS (tiny, 81 slots)`、FAIL 行 0/0；D `run_probe rc=0` + `in-scope scan: OK (observed=125 expected=125 diffs=0)`，全量 `diffs=0`（两机各 328 行 PASS）；E 三例 `rc=0`；F `md5 d40ce451…→ff03ad97…` ⇒ `probe rc=1`、`ptw_cg0_rc0_read.cause expected=0x0 actual=0x4`，还原 `d40ce451…` ⇒ `PASS (vast, 81 slots)`、私有树 status 空。
**独立注入（reviewer 自改被测产物，不采信自审）**：pre `md5=d40ce451…`/mtime `14:36:25` → 改 `cfx_ptw commonRows=false` → 重建 `303s rc=0` → `check_moderows: FAIL (vast, 37)`、`ptw_cg0_rc0_read.cause expected=0x0 actual=0x4` → `cp -p` 还原（还原前复查 md5 一致）回 `d40ce451…`、私有树 status 空 → **先删构建产物再重建** `300s rc=0`、sim md5 回 `68ee22eb…` → `check_moderows: PASS (vast, 81 slots)`、FAIL=0。坑：只 `cp -p` 不删构建产物时 make 因 mtime 更旧**不重建**、探针仍红（我首还原实测 1s 重建 + FAIL 37）；`run.sh` 的 `build_cfg` 先 `rm -rf` 故其还原有效。回绿后另跑 `ONLY=A,C,D` ⇒ `evidence: PASS=21 FAIL=0`、`EXIT=0`。
**index 收口**：独立重算 5 份 new-file 补丁 hunk 内容的 blob sha1 与 `index` 字面量逐份相等（`55ff199…`/`249df1e…`/`9ed5fcf…`/`130640b…`/`d02c660…`），hunk 行数 `368/2390/148/501/212` 与 body 行数一致，且 patch body 与私有树源文件**逐字节相同** ⇒ 非手改 index、与「删 5 份后重导」一致；`git diff` 显示 `DadaoConfigs`/`WumingLoadMem`/`WumingTile` 仅 `index` 行变化、`GewuFile`/`WumingParams` 为内容变化；整仓 `check-index-blobs rc=0`。
**RTL/spec**：`asyncIntrMaskOpt→asyncIntrMask`（4 处调用点、残留 0）、`require` 增 `ptw.exists(_.cfxId == c.id)`；`WumingParams` 的 hmon/ptw/power `commonRows = true`（power 由 `p.useVM` 改恒开，`runCfxReset=power` 使 require 可过）。抽查槽（期望取自矩阵 reset，矩阵由 spec 派生）：vast `hmon_cg0_rc0=0x7ffffffffffffff7`、`ptw_cg0_rc0=0xfffffffffffffff7`、`ptw_cg1_rc14=0x2`；tiny `power_cg1_rc14=0x2`、`power_cg2_rc15` 写后 `0x123456789abcffc`、`hmon_cg15_rc3=0xffffffffffffffff` —— 与 `DADAO-12 §3.1`–`§3.4`（switch_run_mode 复位 2、excp_vector 复位 0、deleg 全1/bit3 恒 1）一致；**期望非实测值**：本件未改 `tests/`、`spec/`、`.tao/contracts/`，`ACCEPTED_DIFFS` 未改（故 `accepted=0` 是真收敛）。
**范围/形态**：注入前后 `git status -uall` 快照逐行相同，12 项 = 5 patch + README/changelog + 4 个新 `tools/chipyard/cfx/*` + 任务书；无 spec/契约/qemu/gem5/linux/LLVM 改动。完成区 7 行 ≤30；任务书对「运行期证据目录 / 临时目录 / 宿主绝对路径」形态的 grep rc=1（无运行期路径）。5 份 patch 的 md5 与验收前快照一致（`1f839632…`/`f9b51fe4…` 等）。
**发现（文档级，不阻断）**：① `run_probe.py` 报告「结论」把 4 类跨引擎不一致写死，本件后第 2/3 类已不成立（`results.json` 已 `diffs=0`），共享工具叙述陈旧，建议登记/随下件更正；② `changelog` 记 Vast 386 s、Tiny 84 s，完成区记 289 s/86 s，我实测 287 s/87 s（数字笔误，非判据）。改前基线 76/75 红、`diffs=231 accepted=231`：采信工程师 before 日志（FAIL 行 76/75、`diffs=231` 自洽），可达 FAIL 已由我的独立注入独立复证。
**判决**：**Accepted** —— 验收命令在 reviewer 自己的重跑下全绿（`run.sh` 44/44、独立注入红→还原回绿、index/范围/约束逐条过），无阻断项；上述 2 条文档级 finding 交 architect 收尾时改。

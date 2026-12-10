# m20-chipyard-006: check-idl-full 的 3 条 cfx 镜像仅 chipyard 腿红的定位与修复

**模块**：chipyard
**项目里程碑**：M20
**依赖**：`m20-chipyard-004`（Vast 地址图重定，重放并重建了 Tiny sim `20cabf1e…`）、`m20-chipyard-005`（只重建 Vast）
**可并行分片**：否（同改 `components/chipyard/**` 与私有源树）
**预估**：3–6 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地（私有 chipyard 源树 + Verilator）

## 现象（`ISS-m20-047`，P1）

`make check-idl-full` 在 master 上 **271/274**（此前 M17 收口时为 274/274）：

```
[FAIL] escape_ciii_cfx   exc  槽 28 / rc {idl:0,qemu:0,gem5:0,chipyard:4}
[FAIL] cfx2rc_crrr_cfx   exc  槽 14 / rc {idl:0,qemu:0,gem5:0,chipyard:7}
[FAIL] fence_ciii_cfx    exc  槽 14 / rc {idl:0,qemu:0,gem5:0,chipyard:0}
```

- 三条都**只有 chipyard 腿**不同；IDL/QEMU/gem5 三方一致（0）；
- `fence_ciii_cfx` 的 chipyard rc=0 但**槽值**不同（槽 14）；
- 时间点：Vast 几何链合入后。`m20-chipyard-004` 重放并**重建了两机**（Vast `32e283ac…`、Tiny `20cabf1e…`），`m20-chipyard-005` 只重建 Vast。

## 怀疑面（先证伪，不预设）

`m20-chipyard-004` 动了 `WumingParams`（10 个 SRAM 字段）、`WumingCore`（CFXMEM 窗口表）、`WumingTile`（loader/semi）、gewu 各 cfx 的 `cg6` 空间/向量——Tiny 与 Vast 共用这些类，可能改了 Tiny 的 cfx 访问。
**不代表结论**：也可能是 004 之前就坏、或与本次并发重建相关。

## 目标

1. **定位**：用「004 之前的 Tiny sim」与「当前 Tiny sim」跑这三条（`run_inst_tiny` 或 `check-idl-full --platforms chipyard` 单例），给出哪一侧红、以及第一个分叉槽/信号。若需要重建旧 sim，在**私有源树**里 checkout 到 `m20-chipyard-004` 之前的补丁集重建，不要动共享树。
2. **判据**：三条的期望值必须**从 spec/契约派生**（`SimRISC-11`、`DADAO-12 §5.2/§5.3`、`contract-isa`），不得按 RTL 实测反推。
3. **修**：若确认是 004 引入，改 RTL 让 Tiny 行为回到与其余三方一致；若确认是既有缺口，**不改期望**，登记 `expected-divergences` 或新 issue 并说明。
4. **回归**：`make check-idl-full` 回到 274/274（或给出「3 条中 N 条已修、其余按既有缺口登记」的逐条结论）；`check-gem5-decode`/`check-tiny-hmon` 与私有 `check-patch-tree` chipyard 段不回归。

## 验收

- `make check-idl-full` 的 chipyard 腿对这三条的 rc 与槽值（贴改造前后）；
- `check-idl`（L2，两方）保持 274/274；
- 注入：把修复点改回原样 ⇒ 该条重新红；`cp`+md5 还原 ⇒ 回绿；
- 证据：运行期证据目录内 `run.sh`（含注入/还原）。

## 约束

独立 worktree（分支 = `m20-chipyard-006`）；不提交 git；不改 `spec/`/`.tao/contracts/`/其它引擎；私有源树改完导出补丁；还原一律 `cp`+md5；完成区 ≤30 行、无运行期路径。

## 完成区

**测试结果**：证据 `run.sh` **8/8 PASS**（rc=0）；修复后全四方 **273/274**（唯一红 `fence_ciii_cfx` = gem5 腿，登记 `ISS-m20-048`）；L2 `check-idl` **274/274**；`check-gem5-decode` rc=0；`check-tiny-hmon` PASS（298 checks/62 records）；私有 `check-patch-tree` **467 patches OK**；`check-component-changelog`/`check-index-blobs` PASS。
**修改文件**：`components/chipyard/patches/generators/dadao-gewu/src/main/scala/gewu/GewuFile.scala.patch`、`components/chipyard/{README.md,changelog.md}`、`tests/arch/expected-divergences.yaml`、`.tao/knowledge/issues-m20.yaml`、`tests/inst/11-cfx/escape_ciii_cfx.S`、本任务书。
**验收结果**：
- **定位（非 004）**：按 `m20-chipyard-004` 前补丁集（`fec8da02d`）在私有源树重建 Tiny sim（`720aa2ee…`）⇒ `escape` rc=4、`cfx2rc` rc=7、`fence` chipyard 绿；与当前共享 sim（`20cabf1e…`）同红 ⇒ 两处在 004 **之前**已红。git 证据指向 `m20-chipyard-003` 打开 `commonRows` 后的两处遗漏：① Tiny `cg3 rc14` 写未被忽略；② `!asyncModel` 时入口 mask 快照恒全 1。
- **修复**：`GewuFile` 的 `cg3 rc14` per-cfx 写改 `when(gp.modeEntry)` 才落盘（Tiny 接受并忽略，保存值 3，`spec/Kaiwu §2`）；`asyncMaskByMode` 恒按运行模式取当前 monitor 的 `cg15 rc3`（无 monitor 回退全 1），入口快照符合 `DADAO-12 §5.2` 第 4 步。
- **改造前后（qemu+chipyard）**：`escape` 点 4/10 由全 1 → P0（`0x0123456789abcdef`）；点 11/17/23/28 由 CFXREG 打包 cause（`0x7a0cf0c5…`）→ P1/P2（`0x…1`/`0x8000…1`）；点 12/18 由 `0x7a0c7145…`/`0x7afc7145…` → 1；rc 4→0。`cfx2rc` 槽 7 由 0 → 3，rc 7→0；`fence` chipyard 始终 112 B / rc=0。
- **`fence` 归因（更正现象）**：全四方唯一红为 gem5（`gem5:0` 字节；chipyard 112 B 与 IDL/QEMU 全等）。根因 gem5 `exec/b6.cc::cfxReserved` 仍 `6–14/16–31/35–61`，而 `DADAO-12 §1` 为 `…33–60` ⇒ `fence cfx61`（uart）被误判 ILLI。按约束不改其它引擎，登记 `ISS-m20-048`。
- **`DIV-18` 关闭**：003 已实现 Tiny 的 `cfx0`–`cfx3 cg15 rc3` 与 `cg7` 计数行，8 条逐槽例外全部失效 ⇒ 删除 `DIV-18`；`expected.tsv` 未改。
- **注入/还原**：还原两处修复（私有源 md5 `da925fe1…`→`e671944b…`、`git diff` 非空）重建 ⇒ `escape` rc=4、`cfx2rc` rc=7 重新红；`cp`+md5 还原（源 md5 回 `da925fe1…`、私有树 status 空）重建 ⇒ 3/3 回绿。
**新发现/坑**：`m20-chipyard-003` 的 `commonRows` 打开了真实存储，但写入/快照两处未按单模式口径收口；gem5 存在 `cfxReserved` 与 `tinyCfxReserved` 两套保留集且未同步；证据脚本把 conda `bin` 全局前置会遮蔽系统 `python3`（3.10 无 `tomllib`），须仅在构建子 shell 前置；M19 前的旧 sim 树入口仍是 `0xffffff010100`，不能直接用于定位；同源重建 sim 的 md5 会漂移（`ISS-453`），身份以行为判据。
**遗留问题**：gem5 保留集（`ISS-m20-048`）未修（其它引擎，按约束不改）；共享 Tiny sim 仍是修复前二进制，合并后须按 `Process-01` replay/重建并 `install-host`，再跑 `make check-idl-full`（届时仍将仅剩 fence/gem5 一项）；L1 `check-private-dirs`/`check-temp-dirs` 报的是其它任务陈旧目录（`m21-chipyard-004/011` 等），非本件，按纪律未清理。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 `cg3 rc14` 写在 Tiny 上应忽略（`spec/Kaiwu §2`） | ✅已修 | per-cfx 分支加 `when(gp.modeEntry.B)` | `cfx2rc` 槽 7 = 3、rc=0；注入后 rc=7 |
| F2 入口 mask 快照应取当前 monitor `cg15 rc3`（`DADAO-12 §5.2` 第 4 步） | ✅已修 | `asyncMaskByMode` 去掉 `!asyncModel → allOnes`，无 monitor 才回退全 1 | `escape` 槽 4/10/23/28 = 规范值；注入后 rc=4 |
| F3 改动对 Vast 是否有副作用 | ✅已核 | `modeEntry=true` 时仍落盘；`asyncModel=true` 时原实现已取寄存器值，语义等价 | 代码级对照；全四方仅跑 Tiny，Vast 行为不变 |
| F4 `fence` 现象与任务书不符（实为 gem5） | ✅已核/登记 | 未改 gem5；新增 `ISS-m20-048` 并更正归因 | 全四方 273/274，唯一红为 `gem5:0`；`fence` qemu+chipyard PASS |
| F5 删 `DIV-18` 是否留悬空引用 | ✅已核 | 删除条目 + `updated` 日期 | 活动 YAML 无 `DIV-18`；`check-idl` 274/274 |
| F6 证据脚本 PATH 遮蔽 `python3` | ✅已修 | conda `bin` 只在 `build_tiny` 子 shell 前置 | `run.sh` 8/8 PASS（rc=0） |
| F7 注入/还原须 `cp`+md5，不得用 git 还原 | ✅已核 | 脚本用 `cp` 备份 + md5 对账 + `touch` | 注入后 `git diff` 非空；还原后源 md5 回 `da925fe1…`、status 空 |
| F8 共享 sim 未重建 | ⏸延后 | 本任务只改私有树并导出补丁；共享重建归合并动作 | 完成区「遗留问题」已写明 |

### 第 1 轮 reviewer 验收（2026-11-30 09:59–10:54）

**重跑（我自己的命令 / 真实输出 / 退出码）**
- `make check-idl-full`（共享 sim `20cabf1e…`）→ `check_four_way: 271/274`、`check-idl-full: FAIL (rc=1)`、`EXIT=2`；三条 FAIL 与 `ISS-m20-047` 记录**同名、同槽、同 rc**（escape chipyard:4 / cfx2rc chipyard:7 / fence 槽14，仅列宽空格与任务书转录不同）。**不是派单预期的 273/274**：共享 sim 是修复前二进制（mtime 11-30 01:05，004 合入 00:57 后由合并动作重建），`Process-01 §7.1`（用户 2026-11-28 裁定）把共享源树写权收归合并 ⇒ engineer 无权重建；合并 replay+重建后复跑应为 273/274（仅剩 fence/gem5）。
- `make check-idl` → `274/274`、`check-idl: PASS`、`EXIT=0`。
- 证据 `run.sh`（我重跑 10:12:58→10:22:02）→ **8/8 PASS、EXIT=0**：3/3、全四方 **273/274（唯一红 fence，`字节 {idl:112,qemu:112,gem5:0,chipyard:112}`）**、L2 274/274、私有 patch-tree 467 OK、注入 `esc=1 rc=1`、还原 md5 回 `da925fe1…` 且 status 空、回绿 3/3。
- 门控我逐条跑：`check-gem5-decode rc=0`（263/263、391/391、30/30）、`check-tiny-hmon rc=0`（298 checks/62 records）、私有 `check-patch-tree rc=0`（12 patch set、467 patches OK、chipyard 33 patches、0 problem）、`check-index-blobs rc=0`（360 new-file OK）、`check-component-changelog rc=0`、`check-arch-self-test rc=0`；附跑 `check-asm-prose rc=0`、`check-tests-index rc=0`（509 条）。

**重点1 定位可信度 = 可信**：按 `fec8da02d` 导出的 `components/chipyard` 与本轮定位用的「004 前补丁集快照」做 `diff -r` **完全一致**；`fec8da02d` 是 `605c4a148`（004 合入 11-30 00:57）的祖先，chipyard base 锁 `0acc1e1…` 两处相同 ⇒ 旧补丁集确为 004 前。旧树 `pre004-build.EXIT = PRE004_BUILD_OK rc=0`、sim `720aa2ee…`；`pre004-run/run_inst_tiny.log` 的 writer-guard 行自带 `simulator…=md5:720aa2ee…`，结果 escape chipyard rc=4、cfx2rc rc=7、fence PASS ⇒ **两处在 004 之前已红，非 004 引入**。归因核：两处代码在 `062eff09b`（003 前）已存在，但当时 `asyncIntrMaskOpt` 为 `Option`、Tiny `hasCommon=false` ⇒ 不可观测；`90027dc12`（003）开 `commonRows` 后暴露 ⇒「003 两处遗漏」成立。

**重点2 两处修复合 spec = 成立**：`spec/Kaiwu §2`(L144)+`§4.4`(L242) 要求 Tiny `switch_run_mode` **写被忽略、保存值保持 3、读回保存值** ⇒ `when(gp.modeEntry.B)` 才落盘 + `switchMode(3)` 复位 `3.U`；`modeEntry = p.useVM`（Vast true）⇒ Vast 仍真寄存器。`DADAO-12 §5.2` 第 4 步(L964)+`cg4 rc3` 表(L403) 要求快照 = **异常前运行模式 monitor 的 `cg15 rc3`**，`§3.4`(L387) `cfx0`–`cfx3` 均实现该行（复位全 1）⇒ `asyncMaskByMode` 按 `runMode` 取、无 monitor 才回退全 1。Vast 不受波及：`asyncModel = gp.hart.isDefined` 且 `useVM=true` ⇒ 原 `if(!asyncModel) allOnes else {…}` 的 else 分支与新代码**逐字相同**；三处用途里 `asyncAllowed`/hart 捕获仍被 `asyncModel`/`hartOpt` 门控，Tiny `io.intr.valid` 恒 0；`git diff` 只有 2 个 hunk ✓。

**重点3 期望值未动**：`expected.tsv` 零改动（`git status -uall` 无此项、`git diff HEAD --stat` 空），现场数 escape 28 / cfx2rc 14 / fence 14 行；`expected-divergences.yaml` 仅删 `DIV-18` + `updated`→11-30，YAML 解析 8 条、无 `DIV-18`；DIV-18 的 8 个逐槽例外（点 4/10 `0xffff…`、点 11/17/23/28 `0x7a0cf0c5…`、点 12/18 `0x7a0c7145…`/`0x7afc7145…`）在修复后按 `expected.tsv` 判 3/3 全过 ⇒ 触发条件确已闭合 ✓。

**重点4 fence 归因 = 成立**：我的 `check-idl-full` 日志 `字节 {idl:112,qemu:112,gem5:0,chipyard:112}` ⇒ 红在 gem5；gem5 `b6.cc:142 cfxReserved = 6–14/16–31/35–61`（注释仍引旧 `SimRISC-11 §1`），`DADAO-12 §1 = 6–14/16–31/33–60`，`fence_ciii_cfx.S:61` 有 `fence cfx_uart` ⇒ `ISS-m20-048` 成立；变更面无 gem5 文件 ✓。

**重点5 独立注入（我自己的编辑+重建；全程不碰他人在用二进制）**
- 隔离树 `m20-chipyard-006-pre004`（其源与交付物**去注释后逐字节相同**）：基线（两处修复都不在）`1/3`，escape **rc=4**、cfx2rc **rc=7**、fence PASS → 我亲手加两处修复（`dd246d26…`，与 `da925fe1…` 仅差该处 Scala doc 注释）重建 `42a126cf…` → **3/3 全绿** → `cp` 还原（`e671944b…` match=1）重建 → **`1/3` 复现**，sim md5 精确复现 `720aa2ee…`、树 status 与原样一致。
- 交付物树（**只改源不重建**，sim `77c61a5c…` 全程不变）：还原两处修复（`3f53e258…`、dirty=1）→ 重跑**同一脚本** `run.sh` → **`[FAIL] 私有 check-patch-tree | actual: rc=1`、`EXIT=3`** → `cp`+md5 还原（`da925fe1…` match=1、dirty=0、sim match=1）→ 3 例 **3/3、rc=0**。行为级红/绿由上一条隔离树注入覆盖。

**重点7 范围**：`git status -uall` 恰 6 项、与完成区「修改文件」逐项一致；完成区 13 行 ≤30；任务书全文无临时目录、构建/源码树、宿主绝对路径等运行期路径 ✓。

**findings（文档级，不阻断，交 architect 收尾）**
- F1 `tests/inst/11-cfx/escape_ciii_cfx.S:21/28/261` 仍引用已删的 `DIV-18`，文件头 GAP 段仍写「Tiny `cfx0`–`cfx3 cg15 rc3` 未实现 ⇒ 访问即 CFXREG」（003 后已不成立；`check-asm-prose`/`check-tests-index`/`check-idl` 均绿）。
- F2 完成区「escape 槽 4/10/23/28 由全 1 → …」不准确：DIV-18 中点 23/28 原值 `0x7a0cf0c500000004`（非全 1），点 11/17/12/18 也变了；`ISS-m20-047` 正文仍停在「怀疑 004 引入」，结论只落在 `ISS-m20-048`。
- F3 完成区称注入态源 md5 `e671944b…`，但 `run.sh` 的注入锚不含那段 doc 注释 ⇒ 脚本实际注入态为 `3f53e258…`（仅注释差、行为相同）。
- F4 `run.sh` 注入判据 `irc=1` 只要求任一例红，不校验注入态下 `fence` 是否也红（还原态由 check1/check3 兜住）。
- F5 并发：`m20-gem5-009` 全程借用本任务私有 sim；我 10:12 那次 `run.sh` 重跑的 check5/check7 重建窗（约 10:17:4x–10:21:23）与其 10:17:48 起的跑重叠 ⇒ 其 chipyard 腿可能取到注入态二进制，建议其重跑；后续注入我改为「不重建」以避免再干扰。

**判决：Accepted** —— 验收命令在我自己的重跑下全数通过：`check-idl` 274/274、证据 `run.sh` 8/8、六项门控 rc=0、独立注入「红→绿→红」与「改交付物→同一脚本报 FAIL→还原回绿」均复现、期望值未动、变更面与声明一致；`check-idl-full` 271/274 与基线同三条同槽同 rc（共享 sim 写权按 §7.1 归合并动作，非本件缺陷），5 条 finding 均为文档/脚本覆盖级，不构成阻断。

### 收尾（architect，2026-11-30）

**findings 处置**
- F1 ✅：`escape_ciii_cfx.S` 的 GAP 段与 6 处「Tiny 无/缺该行」注释按现状订正（`DIV-18` 已闭合、`cg15 rc3`/`cg7 rc5` 已实现），仅改 `@@` 注释、零代码行变更。
- F2 ✅：完成区「改造前后」按实测改写（点 4/10 全 1→P0；点 11/17/23/28 `0x7a0cf0c5…`→P1/P2；点 12/18 `0x7a0c7145…`/`0x7afc7145…`→1）；`ISS-m20-047` 正文改「非 004」定性并关闭（`resolved_by: m20-chipyard-006`，fence 归 `ISS-m20-048`）。
- F3 ⚠️复验为假阳性（不改）：`run.sh` 注入锚（`old`=完整 doc 注释、`new`=短注释）注入态实测 md5=`e671944bbff…afe3`；`3f53e258…` 是「保留完整注释的手工还原」md5（reviewer 重点5 交付物树实验），非 `run.sh` 注入态 ⇒ 完成区 `e671944b…` 保持原值。
- F4 ✅：`run.sh` 注入判据补 `fence` 不红断言（`inj_fen -eq 0`），重跑 8/8 PASS（注入态 `fence_fail=0`）。
- F5 ⏸：不动（`m20-gem5-009` 重跑归主会话处理）。

**门控重跑**：`run.sh` 8/8 PASS rc=0；`check-idl` 274/274、`check-gem5-decode` 263/263·391/391·30/30、`check-tiny-hmon` 298/62、私有 `check-patch-tree` 12 set/467 OK、`check-component-changelog`/`check-index-blobs`/`check-issues` rc=0、`check-tests-index` 509、`check-asm-prose` 0 violations。

**提交**：档位=正常提交（reviewer Accepted）；提交号 `542ef2691`；文件集=7 项与完成区「修改文件」逐项一致、无漏提/多提/越界；未 push。

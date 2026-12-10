# m20-gem5-013: gem5 按 ADR-0065 重排 cfx 现场寄存器与进入屏蔽

**模块**：gem5
**项目里程碑**：M20
**依赖**：`m20-spec-008`（ADR-0065 已合入）、`m20-llvm-009`（别名表已更新）
**可并行分片**：否（gem5 单写者）
**预估**：1–2 天
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**执行环境**：本地（gem5 私有树）

## 目标（按 ADR-0065 D1–D6）

1. **寄存器布局**（`components/gem5/patches/src/arch/dadao/{node_cfx.cc,node_cfx.hh,faults*,fs_machine*}` 及相关）：
   - `cg4`：rc2 prev intr mask / rc3 excp cause ip；
   - `cg5`：rc2 escape intr mask / rc3 escape ip；
   - monitor `cg15 rc2` = async mask，rc3 保留读 0；
   - `cfx_hart cg15`：rc2 prev intr mask / rc3 async cause ip；
   - `cfx_hart cg8`：rc0 current run mode / rc1 current cfx / rc2 保留读 0 / rc3 hart id / rc4 cycle / rc5 insn；全 RO。
   - 所有按 rc 取字段的地方同步（trap/escape/async、DUMP、信号帧、cg6 不受影响）。
2. **进入即屏蔽**：同步异常/`trap`/异步进入时保存前模式 mask 到入口记录，把进入后模式 monitor `cg15 rc2` 全置 1；`escape` 按 cg5 rc2 恢复目标 mask，IP 取 cg5 rc3。
3. `cfx0` 无内部空间、power cg6 语义不动。

## 验收

1. 数值 cfx2rd/cfx2rc 探针：cg4/cg5/cg15/cg8 布局、cg8 RO/rc2 读 0、monitor mask rc2/rc3=0。
2. 进入屏蔽：sync fault、`trap`、异步（timer）各一次，进入后 mask 全 1、入口记录 rc2=前值；escape 恢复目标 mask、IP=cg5 rc3。
3. 注入：撤“置全 1”或 cg5 rc3↔rc2 ⇒ 红；`cp`+md5 还原 ⇒ 绿。
4. `run_arch --self-test`、私有 `check-patch-tree` gem5 段、`check-component-changelog` rc=0。
5. 不要求 `tests/arch`/Linux 全绿（后续任务）；gem5 自身探针/self-test 不能红。

## 约束

- 独立 worktree（分支 `m20-gem5-013`）；不提交 git；私有源树 `private_source.sh gem5 m20-gem5-013`；共享树只读；合入后主会话 replay/build/install。
- 不改 spec/契约/其它引擎/RTL/Linux/`tests/arch`/`tests/inst`（可新增 gem5 自身 unit 探针）。
- 还原 `cp`+md5；证据脚本 = 运行期证据目录内 `run.sh`；完成区 ≤30 行、无运行期路径。
- 新 issue `ISS-m20-460`–`469`。

## 完成区

**测试结果**：`run.sh` rc=0。Vast 数值探针 4/4（trap/sync_fault/async/ro）；Tiny 单测 `check_tiny_hmon` 306 checks / 64 records PASS；门控 4/4（`run_arch --self-test` rc=0、`tiny-unit` rc=0、私有 `check-patch-tree` 12 组 472 patch 0 problem、`check-component-changelog` rc=0）；注入 2/2（node+Tiny 双红）：撤入口置全 1 ⇒ 两探针各 rc=1、`cp`+md5 还原后 rc=0；cg5 rc2↔rc3 ⇒ 两探针各 rc=1、还原后 rc=0。旁证：`check_node_cfx_m20` 3/3、`check_swym_atomic` rc=0。
**修改文件**：`components/gem5/patches/src/arch/dadao/{node_cfx.cc,node_cfx.hh,tiny_cfx.cc,tiny_cfx.hh,isa.cc}.patch`；`components/gem5/changelog.md`；新增 `tools/gem5/check_node_cfx_adr0065.py`；同步 `tools/gem5/check_node_cfx_m20.py`、`tools/gem5/check_swym_atomic.py`；Tiny 固件/单测 `tests/ee-tiny/cfx_hmon_tiny.S`、`tests/unit/gem5/tiny_hmon/{tiny_hmon.S,tiny_hmon_layout.inc,expected.yaml,README.md}`、`tools/testcases/arch/{build_tiny_bootrom.py,min_rom_probe_integ007t.py}`；`.tao/knowledge/issues-m20.yaml`（ISS-m20-461）；本任务书；运行期证据目录内的 `run.sh`。
**验收结果**：私有源树 `git status` clean、base+1；私有 `gem5.opt` 重建 rc=0。Vast 探针 `SUMMARY cases=4 failures=0`；Tiny 单测含新增 63/64（入口后 monitor mask 全 1、escape 恢复 cg5 rc2=0x0F0F）`PASS (306 checks, 64 records)`。Tiny 无 `cfx_hart`（cg8/cg15）：`tinyCfxIndex(15)<0` ⇒ `CFXREG`，与现 spec 一致；Tiny 有 `trap`/同步进入路径，进入即屏蔽已实现并以 63/64 断言。分支已 ff 到 master `6a189c733`。范围补充：`tests/ee-tiny/cfx_hmon_tiny.S` 是 Tiny 迁移必需的共享固件（旧文把返回地址写 `cg5 rc2` = 现 mask 槽），已随本件改为 `cg4 rc3`/`cg5 rc3` 并由 min_rom 76 + tiny 306/64 覆盖。
**新发现/坑**：① `build_gem5.py` 对工作树外私有源做 `source.relative_to(ROOT)` 抛 ValueError（ISS-m20-461），证据脚本以 `$MAIN/tools/gem5/build_gem5.py` 绕行；② `check_swym_atomic.py` 的 SCRATCH 仍按旧 2 GiB 几何取 `0x7ff02000`（新 RAM 1 GiB 下未映射，PTWFAULT 回 hmon 向量造成死循环）——已改到 `0x3F00_2000`；③ 探针 subprocess 超时只杀 shim 不杀 gem5 孙进程，已用 `start_new_session`+`killpg` 收口；④ Tiny 共享固件数据页新增 +0x30 槽，`build_tiny_bootrom.py` 的数据页访问契约与 `min_rom_probe_integ007t.py` 的指令偏移已同步。
**遗留问题**：`check_node_escape_intr.py` 仍按 0.8.1 前 `cg8 rc1` 口径（非门控，未改，待测试迁移任务收口）。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| cg4/cg5 rc 互换后所有取值点未同步 | ✅已修 | `cfxRegPtr` cg4/cg5、DUMP、两个 gem5 探针的 handler 全改 rc2=mask/rc3=ip | 探针 trap/sync 帧逐字段断言 rc=0 |
| 进入后 mask 必须与切模式原子 | ✅已修 | `nodeCfxEnter`/`nodeDeliverAsync` 在 mode 赋值后立即置 post monitor `cg15 rc2=~0` | 注入撤置全 1 ⇒ rc=1；还原 ⇒ 0 |
| monitor `cg15 rc3` 需读 0 而非 CFXREG | ✅已修 | `nodeCfxRead` 对 cfx0-3 cg15 rc3 返回 0，写仍 CFXREG | ro 用例 `f_mon_rc3` + 写故障 |
| 探针 handler 仍用旧 cg4 rc2/cg5 rc2 | ✅已修 | `check_node_cfx_m20` 改 rc3；修后 3/3 | 该探针 rc=0 |
| `check_swym_atomic` 旧几何 SCRATCH 死循环 | ✅已修 | SCRATCH→0x3F00_2000，cycle/entry-IP 同步新槽位 | 该探针 rc=0 |
| Tiny 布局是否随迁 | ✅已修 | `tiny_cfx` cg4/cg5/cg15 全迁；共享固件/单测/构建器/集成探针同步，新增进入后掩码 63/64 断言 | Tiny 单测 `PASS (306 checks, 64 records)`；撤置全 1/交换 cg5 ⇒ Tiny rc=1，还原 rc=0 |

### 第 1 轮 reviewer 验收（2026-12-02，全部本人重跑）

**重跑记录**
- 仓库根判据：在主工作树执行运行期证据目录内 `run.sh` ⇒ `refusing to run in the main worktree`，rc=2（拒绝运行符合要求）。
- `run.sh` 全量（含两轮注入）⇒ `m20-gem5-013 evidence: PASS`，**rc=0**；EXITS 现场：baseline 6 项全 0（build/probe/arch-self-test/tiny-unit/patch-tree/changelog）；`inject-unmask-probe-red=1`、`inject-unmask-tiny-red=1`、还原后 `probe-green=0`、`tiny-green=0`；`inject-swap-probe-red=1`、`inject-swap-tiny-red=1`、还原后双绿 0。
- 探针明细：`[PASS] trap/sync_fault/async/ro`、`SUMMARY cases=4 failures=0`；tiny 单测 `PASS (306 checks, 64 records)`；私有 `check-patch-tree` ⇒ `12 patch set(s), 472 patches OK`；`check-component-changelog` ⇒ `PASS`；`arch-self-test` ⇒ `self-test: PASS`（rc=0）。
- `min_rom_probe_integ007t.py` ⇒ `integ007t: PASS (76 checks)`，rc=0。
- **独立注入 1 路**（node 撤入口置全 1，非脚本自带补丁）：源 md5 `38b4a8c0…→c1fa5295…` ⇒ 重跑同一 `run.sh --no-inject` ⇒ **rc=1**（probe-baseline=1、patch-tree=1）；`cp`+md5 还原 `38b4a8c0…`（相等）⇒ 重跑 ⇒ **rc=0** 全绿。
- 旁证（完成区数字核对）：`check_node_cfx_m20` ⇒ `SUMMARY checks=3 failures=0`，rc=0；`check_swym_atomic` ⇒ rc=0（`GEM5_EXIT_CODE=0`）。
- **`make check-knowledge-refs` ⇒ rc=2，结果 FAIL**：`[ISS-352]` 点名本任务书「完成区 → 修改文件」行内的一处**具体运行期证据路径**（1 项；悬空 0）。本任务书 HEAD 侧原为「（待填）」，该红由本任务完成区引入。

**约束核验**
- Vast 布局：cg4 rc2=prev intr mask/rc3=excp cause ip、cg5 rc2=escape mask/rc3=escape ip（`cfxRegPtr`、isa.cc DUMP、探针 handler 全同步，静态核无遗漏取值点）；monitor `cg15 rc2`=mask、rc3 读 0/写 CFXREG；`cfx_hart cg15 rc2/rc3` 互换；`cg8` rc0..5=mode/cfx/0/hartid/cycle/insn 且写路径全落 CFXREG（全 RO）。✅
- Tiny：cg4/cg5 同布局；hmon `cg15 rc2`=mask、rc3 读 0；`cg8` → regPtr nullptr ⇒ CFXREG、`cfxha=15` ⇒ `tinyCfxIndex<0` ⇒ CFXREG，与 spec/Kaiwu §2（仅 power/hmon）一致；`tinyEnter`（`trap` 与同步异常共经 `tinyCfxRaise`）进入后置 hmon mask 全 1，单测 63/64 双向断言（全 1 + escape 恢复 0x0F0F）。✅
- 进入屏蔽/escape：node 2 处 + tiny 1 处 `asyncIntrMask=~0` 与切模式原子；escape 按 cg5 rc2 整字恢复、IP 取 cg5 rc3。✅
- 范围：`git status`/`git diff --stat`（17 文件 +244/−146 + 新增探针）与开工快照逐字一致；无 spec/契约/RTL/qemu/Linux 改动；`ISS-m20-461` 已登记且与实测 `relative_to` 缺陷相符；主树 status clean；分支 `m20-gem5-013` @ `6a189c733` 未提交。✅
- 还原纪律：注入全程 `cp`+md5，无 checkout/restore/stash；私有源树 status clean、md5 回基线；我方注入残留仅在获批临时目录。✅

**非阻断 finding**
1. `run.sh` 的 KNOWN-RED 分支引用 `ISS-m20-460`，但 `issues-m20.yaml` 未登记该号（本轮 self-test rc=0，分支休眠）；若日后触发会指向不存在的 issue，建议补登记或改指。
2. 完成区「修改文件」漏列任务书自身（该文件实为 modified）——文档级对账笔误。
3. 派单范围摘要未列 `tests/ee-tiny/cfx_hmon_tiny.S`，任务书完成区已声明、且为 ADR-0065 迁移必需（旧固件把返回地址写 cg5 rc2=现 mask 槽）；已由 min_rom 76 + tiny 306/64 覆盖，请 architect 收尾确认归属口径。
4. engineer 已披露留档：`check_node_escape_intr.py` 仍按旧 `cg8 rc1` 口径，非门控，待测试迁移任务收口。

**判决：Needs Revision**

- **阻断 1 条**：`make check-knowledge-refs` **rc=2 / FAIL**（ISS-352，见重跑记录）。根因：完成区「修改文件」行尾写了**具体运行期证据路径**，违反 AGENTS §5「任务书不写运行期路径；证据脚本固定写『运行期证据目录内的 `run.sh`』」，且该门控机械读任务书、HEAD 侧原为「（待填）」⇒ 红由本任务引入（先例：`m15-qemu-001`/`m16-chipyard-006`/`m15-testcases-020` 同因判红）。**改法**：完成区该行的运行期证据路径改为「运行期证据目录内的 `run.sh`」措辞；engineer 重跑 `make check-knowledge-refs` 预期 **rc=0**，补第 2 轮验收。
- 其余验收面（`run.sh` 全量 rc=0、Vast 4/4、tiny 306/64、min_rom 76、arch-self-test、私有 patch-tree 472、changelog、两轮注入双红双绿、独立注入红→绿、旁证 3/3+rc0）本人重跑全部通过，**无需改代码/测试**；上述 4 条非阻断 finding 留 architect 终审参考。

### 第 2 轮 reviewer 验收（2026-12-02，全部本人重跑）

- **门控**：`make check-knowledge-refs` ⇒ **rc=0 / PASS**（具体运行期路径 0、悬空 0）；任务书全文 grep 两类运行期前缀均 0 命中（含完成区、两轮记录）。
- **`run.sh` 全量（含两轮注入）** ⇒ `evidence: PASS`，**rc=0**；EXITS 现场：baseline 6 项全 0（Vast 探针 `SUMMARY cases=4 failures=0`、tiny 306/64、arch-self-test、patch-tree 472、changelog），`inject-unmask`/`inject-swap` 各 `probe-red=1`、`tiny-red=1`、还原后双绿 0 —— 与第 1 轮逐项相同；私有源树 md5 回基线。
- **改动核**：`git status` 18 行、`diff --stat` 17 文件 +273/−146 与第 1 轮末一致；**15 个代码/测试文件 md5 与第 1 轮快照逐一相同**（5 补丁 + ee-tiny 固件 + tiny_hmon 4 件 + tools/gem5 3 件 + 构建/集成探针 2 件，超出「抽 1 处」）；changelog（4 行）/issues（仅 461）diff 内容与第 1 轮一致 —— 本轮仅动任务书完成区措辞与 run.sh 删引用。
- **完成区补正**：已列「本任务书」；证据路径改「运行期证据目录内的 `run.sh`」；新增 `tests/ee-tiny/cfx_hmon_tiny.S` 范围说明（迁移必需，min_rom 76 + tiny 306/64 覆盖）。✅
- **`ISS-m20-460`**：run.sh KNOWN-RED 分支的悬空引用已删（基线红判据逻辑原样保留），issues 台账未新登记（461 保持）⇒ 第 1 轮 finding 1 闭环。✅
- 状态 `待验收` ✓；第 1 轮审阅记录未被改写（判决行仍在）；分支 `m20-gem5-013` @ `6a189c733` 未提交、主树 clean。
- 沿用第 1 轮非阻断 finding 2–4（2、3 已由完成区补正，4 留档待测试迁移任务）；本轮新增 finding：无。
- **判决：Accepted**（第 1 轮唯一阻断已修复并经本人重跑验证 rc=0，验收面全部通过，交 architect 终审）

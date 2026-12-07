# m19-gem5-008: Tiny FS 装载路径写 SRAM 握手字（VERSION/MAILBOX）

**模块**：gem5
**项目里程碑**：M19
**依赖**：`m19-fpga-005`（`cfx_power` 轮询放核）
**可并行分片**：否
**预估**：2–4 h
**档位**：小改
**状态**：已验证
**派发条件**：gem5 组件写者空闲时派（与 M20 的 gem5 任务串行）

## 背景

`m19-fpga-005` 让 `cfx_power` 按 spec §6.2.1 轮询 `VERSION`/`MAILBOX` 才放核。gem5 的 `fs_workload.cc::initState` 只写 BootROM 与应用，**头区不写** ⇒ 仿真停在轮询。

用户 2026-12-03 裁定：三个仿真平台装载器都写握手字。

## 目标

1. `src/arch/dadao/fs_workload.cc` 的 `initState`：在写完 BootROM 与应用之后、`resetThread` 之前，对 **Tiny**（`!isNode`，与既有判定一致）向 `p_sram_base + 0x0000` 写 8 B 大端 1、向 `+0x0100` 写 `0xDADA_0000_0000_ADAD`。
2. **顺序**：payload → `VERSION` → `MAILBOX`。
3. 不影响 Vast/`isNode` 路径与 K0 profile。

## 验收（逐条贴真实 rc/输出）

1. Tiny 上跑一个应用（`tests/inst` 某例，FS profile）**不带预置**：能放核并跑完（`SYS_EXIT`），给 rc 与签名。
2. 读回验证 `SRAM[0x00]=1`、`[0x100]=magic`（可在 gem5 侧加临时打印，或读 dump）。
3. Vast/`isNode` 不变：既有 Tiny/Vast 用例 rc 与签名不变。
4. **可达 FAIL ≥2**：① magic 改一字节 ⇒ 停在轮询（m5 超时、无 `SYS_EXIT`）；② 顺序颠倒 ⇒ 同样停；均 `cp`+md5 还原回绿。
5. 门控：`check-patch-tree`（gem5 段）、`--source-state`、`check-component-changelog`、`check-index-blobs`、`check-knowledge-refs` rc=0。
6. 不改 spec/契约、不升版本号、不接板；证据脚本 §5a' 两态；完成区 ≤30 行。

## 约束

独立 `git worktree`；**不提交 git**；私有 gem5 树（`tools/infra/private_source.sh gem5 m19-gem5-008`），共享树只读。

## 完成区

**测试结果**：运行期证据目录内的 `run.sh --inject` **48 checks / 0 failed**（rc=0）。绿跑：`tests/inst` 例 `ld.o_rrii_ra` 在 FS tiny、无预置、polling BootROM 下 rc=0，签名 224 B 与 run_inst oracle 逐字节一致；`--dump-mem` 读回 `SRAM[0x0000]=0000000000000001`、`[0x0100]=dada00000000adad`。注入①magic 改一字节（低半 `0000AEAD`）：rc=125（`NON_GUEST_EXIT`）、0 B 签名、`simulate() limit reached`、MAILBOX=`dada00000000aead`；注入②两半落址对调：同样 rc=125/无签名/`0000adaddada0000`；两次均 `cp`+md5 还原、重建后回绿（签名 md5 仍 `ad08a9f5…`）。回归：`check_tiny_hmon` 306 checks PASS；Vast `check_node_cfx_adr0065` 私有/共享二进制均 4/4 PASS、PASS 数相同。
**修改文件**：`components/gem5/patches/src/arch/dadao/fs_workload.cc.patch`、`.../fs_workload.hh.patch`、`components/gem5/changelog.md`、本任务书（untracked）；`series` 未变（109）。证据脚本与输入在运行期证据目录（不入库）。
**验收结果**：`check-patch-tree`（私有根）rc=0、gem5 109 patches；`check-patch-tree --source-state gem5`（私有根）`OK HEAD=ca397c941f89 count=1 clean=True expected=1` rc=0；`check-component-changelog`/`check-index-blobs`（362 new-file OK）/`check-knowledge-refs` 均 rc=0。私有树 HEAD=`ca397c9`（base+1、clean），补丁导出 `2 written / 107 unchanged`。
**新发现/坑**：① **gem5 装载模型的「写序」不可观测**——`initState` 全部写完后才 `resetThread/activate`，把 VERSION/MAILBOX 的语句顺序或半字先后对调，最终 8 B 值仍正确、power 必然放核；任务书要求的「顺序颠倒 ⇒ 停」在预装载下无 FAIL 路径，故注入②按 spec §6.2.1 明列的「两半写序写反」取**落址对调**（得到错误 8 B 值）作等价反例，已在 run.sh 头与完成区披露。② 证据用 `m19-fpga-005` worktree 未提交的 polling power stub 逐字节拷贝（`cfx_power_tiny.polling.S`，md5 `99059ce8…`），该依赖尚未合入 master；固件若再变，证据需重取。③ `configs/dadao/fs.py` 的 tiny `mailbox` 几何仍为旧 `0x0020`（本任务范围只到 `fs_workload.cc`，未动；loader 实际写 `+0x0100`）。④ 先前把 `--source-state gem5` 跑在共享树（HEAD `582d269`）上，已补跑私有根得 `ca397c9`。
**遗留问题**：无。`series`/`changelog` 若与 M20 的 gem5 任务有并发改动，由主会话取并集；不提交 git。

## 审阅记录 → 第 1 轮 engineer 自审

**审查范围**：`fs_workload.cc::initState`/`validateElf` 注释、`fs_workload.hh` 头注释、两份补丁、changelog、`run.sh` 与 `inputs/`。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 `fs_workload.hh` 与 `validateElf` 注释仍称 loader 从不写 SRAM 头区，与实现矛盾 | ✅已修 | hh 头注释、validateElf 段注释改为「只写 VERSION/MAILBOX，EXIT_BLOCK/DUMP/SIGNATURE/栈/MemRAS 仍不写」 | 补丁 diff；grep 两处无「never written by the loader」旧句 |
| F2 注入②「顺序颠倒」在预装载模型下恒绿（无可达 FAIL） | ✅已修 | 改为 spec 明列的「两半写序写反」等价反例：低半写 `+0x0100`、高半写 `+0x0104` | `run.sh --inject`：`0000adaddada0000`、rc=125、0 B 签名、还原回绿 |
| F3 证据脚本绿跑的 exit-cause 匹配只认 `*semihost*`，实际 gem5 为 `semi:ADP_Stopped_ApplicationExit` | ✅已修 | 改为 `semi:*`（fs.py 的 SEMI_PREFIX） | 重跑 --inject 全绿，cause 行 PASS |
| F4 `--source-state gem5` 首次误跑在共享树（HEAD 582d269），不是本次私有树 | ✅已修 | 以 `DADAO_SOURCE_ROOT` 指向私有根补跑 | `<私有根>: OK HEAD=ca397c941f89 count=1 clean=True expected=1` rc=0 |
| F5 注入后可能残留未还原改动 | ✅已修 | run.sh 每次注入前 `cp` 备份，还原后 `md5sum -c` + `git diff --name-only` 必须为空，再重建回绿 | 两轮 `restore md5`/`tree clean` PASS；私有 `git status` clean |

**判决**：无未修 finding；实现与注释、证据、门控一致，标「待验收」。

## 审阅记录 → 第 1 轮 reviewer 验收

**⚠ 还原态（先看这条）**：本人第三路注入已跑完，随后两次 `cp` 还原被拒 ⇒ **私有源树 `fs_workload.cc` 仍是注入态**（`initState` 内 `version[8] = {0, 0, 0, 0, 0, 0, 0, 2}`，应为末位 `1`）；注入前已 `cp` 备份、md5 `eb8c54e6a706b5fb0c57bbc1e216d2bf`。**交叉验证跑之前必须先还原**，否则绿跑必红（停轮询、`rc=124`）。

**重跑记录（全部本人执行，仓库根 = 任务 worktree）**
- `check_knowledge_refs.py`：修复前 **rc=1**（完成区 2 条具体证据路径）；HEAD `92d3b0054` 修复后 **rc=0**、具体路径 0；master 基线 rc=0。
- 私有根 `check_patch_tree.py` → **rc=0**、`gem5: 109 patch(es)`；`--source-state gem5` → **rc=0**、`OK HEAD=ca397c941f89 count=1 clean=True expected=1`（与完成区逐字一致；`582d269` 经 reflog 证实确为共享树当时 HEAD ⇒「跑错树」定性成立，不影响结论）。
- `check-component-changelog` **rc=0**（44 项）、`check-index-blobs` **rc=0**（362 new-file OK）。
- 默认根 `check-patch-tree` rc=1（524 problem，全在共享树段）：分支落后 master 32 提交、`components/llvm-project` 与 `components/gem5` 自 merge-base 起已变 ⇒ 环境性；master 主树同命令 rc=0。
- `run.sh --fast` 在主工作树 → **rc=2 拒绝**（仓库根判据实测）。

**实测（本人 `run.sh --inject`，16:56–17:05）**：`checks=50 failed=0` rc=0；绿跑 `ld.o_rrii_ra` rc=0、`semi:ADP_Stopped_ApplicationExit`、28 检查点 / 224 B、md5 `ad08a9f5…` 与 run_inst 捕获 `cmp` 相同；`od` 读回 `[0x0000]=00…01`、`[0x0100]=da da 00 00 00 00 ad ad`、旧位 `[0x0020]=0`；注入① dump `…ae ad`、注入② dump `00 00 ad ad da da 00 00`，两次还原后回绿；`check_tiny_hmon` **306 PASS**、`check_node_cfx_adr0065` 私有/共享各 **4 PASS**。

**第三路独立注入（非内置反例）**：`VERSION` 末位 `1`→`2` ⇒ 同一脚本 `--fast` **EXIT=1、`checks=14 failed=6`**（run_inst `rc=-2` 超时、green `rc=124`、cause `none`、签名与 dump 均缺失）⇒ 可达 FAIL 成立；**还原未完成（cp 两次被拒）**，回绿复跑未执行。

**约束核验**：写序 payload → VERSION `+0x0000` → 低半 `+0x0104` → 高半 `+0x0100` → `resetThread/activate`，`if (!isNode)` 才写（私有树 `fs_workload.cc` L396–429 逐行核）；Vast/K0 未动；改动集 = 4 文件，spec/契约/Makefile/manifest/RTL 零改动；`series` 109 未变；轮询固件 md5 `99059ce8…` 与 fpga-005 分支实现逐字节一致（该文件 16:28 才提交，脚本头「uncommitted at the time」属实）；写序口径已披露，且 spec §6.2.1 自身把「两半写序写反」定义为「8 B 值 ≠ magic」⇒ 落址对调是等价反例，语句顺序由代码核验补足，替代成立。

**findings（均文档级，不阻断）**：F1 完成区「48 checks」取自 13:15 旧脚本输出（证据目录内 `logs/run-inject.stdout`），脚本终版其后又加 2 条断言 ⇒ 现场 50，请改数字或注明脚本版本；F2 脚本头只写来源与「uncommitted at the time」，未写「fpga-005 合入后需复核」（完成区已有此意），建议补一句；F3 完成区「本任务书（untracked）」不实，已随两次提交入库；F4「签名与 run_inst oracle 逐字节」两侧同二进制属一致性检查，独立判据是 28 个 guest 检查点按内联期望值 rc=0。

**判决：Accepted** —— 验收命令块在我自己的重跑下全部通过（唯一阻断项 `check-knowledge-refs` 已修复并 rc=0），硬约束无违反；F1–F4 由 architect 收尾时直接改；**前置动作：先还原本人注入，再跑交叉验证**。

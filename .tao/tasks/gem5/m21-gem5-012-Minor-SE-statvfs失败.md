# m21-gem5-012: Minor SE `statvfs` 失败（`f_bsize`/`f_blocks` 返回 0）

**模块**：gem5
**项目里程碑**：M21
**依赖**：`m21-gem5-008`（Minor SE 完整度，验收后派）
**可并行分片**：否（`inst.cc`/SE syscall 路径单写者）
**预估**：2–4 h（无同类、粗估）
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地（私有 gem5 树）

## 背景（008 证据）

`m21-gem5-008` 发现 Minor SE `regression/statvfs` 失败：Minor 下 `f_bsize=0`/`f_blocks=0`，atomic 通过（reviewer 双侧各 2 次复现，非偶发）。

## 范围

1. 根因先查 `statvfs`/`fstatfs`/`f_bsize` 在 Minor 的返回路径（SE syscall 实现 + Minor 下 `statvfs` 结构填充），定位为何 Minor 下 `f_bsize`/`f_blocks` 归 0。
2. 修 gem5（只 `components/gem5/patches/**`）；改后跑 libc `statvfs` 定向 + 全量 libc 337 回归。
3. 不回归 atomic（`statvfs` 仍通过）。

## 接口规范

- 输入：`src/arch/dadao/`（SE syscall / `statvfs`）、`m21-gem5-008` 的 `regression/statvfs` 证据。
- 输出：`statvfs` Minor 修复 + libc 回归证据。
- 约束：不改 `spec/`、`contracts/`、`.tao/contracts/`、版本号；只改 `components/gem5/patches/**` + 本任务书。

## 验收标准（含「注入 → FAIL → 还原 → 回绿」）

1. `regression/statvfs` 在 Minor 下 PASS（`f_bsize`/`f_blocks` 非 0，与 atomic 一致）。
2. 全量 libc 337 回归不退化（Minor/atomic 对照）。
3. **注入**：把修复回退（`f_bsize`/`f_blocks` 归 0）⇒ `statvfs` FAIL；`cp`+md5 还原 ⇒ 回绿。

## 约束

只改 `components/gem5/patches/**`（+ 本任务书）；私有 gem5 树构建，共享树只读；任务树 `.work`/`.dadao` 软链；`cp`+md5 还原；完成区 ≤30 行、无运行期路径；日志 `<TASK-ID>-<purpose>.log`。

## 待裁定

- **T1**：若根因是 `statvfs` syscall 在 Minor 下走 functional 读路径（与 `m21-gem5-010` 同源），并入 010 并关闭本件；否则独立修。

## 完成区

**测试结果**：根因（A/B 证据见运行期证据目录内 `probe3.c`）：SE syscall 在 execute 级用 functional 访存读写 guest 缓冲，而 Minor 把已执行未写回的 store 留在 LSQ。musl `statvfs` 先整块清零 `struct statfs`（clang 发 15 个地址**降序** `st.o`）紧跟 `trap`；functional write 落内存后，排队中的清零 store 回写把 off8（`f_bsize`）/off16（`f_blocks`）覆盖成 0。同一 ELF 内 A/B：降序 ⇒ `0/0`；升序/不清零 ⇒ `4096/25119164`；`write(2)` 的 functional 视图同样读到 0（内存被覆盖，非 load 转发）。atomic 下 store 立即写回故通过。**T1 判定：非 010 同源实例** —— 010 只叠加 FS semihosting 的 functional **read**，SE syscall 路径未经过它（010 合入后的 master 二进制仍复现），方向也不同（写被覆盖）⇒ 独立修。
**修改文件**：`components/gem5/patches/src/arch/dadao/se_workload.cc.patch`、`components/gem5/patches/src/cpu/minor/{lsq.hh,lsq.cc,cpu.hh,cpu.cc}.patch`；本任务书。运行期证据目录：`run.sh`/`suite-baseline.sh`/`full-run.sh`/`probe3.c`/`compare_libc.py`/`REPORT.md`。
**验收结果**：`regression/statvfs` Minor **PASS**（driver JSON `klass=pass`、exit=0；`f_bsize=4096`、`f_blocks=25119164`，与 atomic 逐字段相同）。全量 libc 337（同 driver/同工具链，`--jobs 24 --gem5-timeout 180`）：Minor 修复后 308/8/5/16，修复前（套件级注入）307/9/5/16，`compare_libc.py` 逐例**只 statvfs fail→pass、0 退化**；atomic 300/2/5/30（statvfs pass；其余为 ISS-m21-004 MALIGN host abort 与 SE timeout，非本件引入）。证据脚本：默认段 **35/35 PASS** rc=0；`--inject` **47/47 PASS** rc=0（回退门控 ⇒ 降序 `bsize=0`、升序仍 4096、真测试 rc=1 且报 `bogus f_bsize`；`cp`+md5 还原 5 文件全等 ⇒ 回绿）。墙钟：Minor 4.4 min（修复后）vs 4.1 min（修复前），同量级；制品身份见证据目录 `REPORT.md`。补丁树自洽：`check-patch-tree`（源=私有树）rc=0（`12 patch set(s), 498 patches OK`）；共享树未合入时该门控对任务分支 ⑥/⑨ 必红，合并期由主会话复跑。
**新发现/坑**：① SE syscall 的 functional **读**也会漏掉已执行未写回的 store——同一门控一并修好（010 在 SE 侧的对应缺口）；② FS semihosting 的**写**方向仍有同类风险（010 只做读叠加），不在本件范围；③ 010 的 `overlayPendingStores` 与本件 `hasPendingStores` 共用三队列遍历，可后续合并；④ libc driver 的 known-fail 分类随 `m20-testcases-072` 变化（4 例 blocked→known-fail），跨 run 比较必须用同 driver 基线，本件已补「修复前」套件级基线；⑤ 私有树的 `build-gem5` 因构建目录已存在真目录而不建软链，二进制落在私有树的 in-tree 构建目录（证据脚本已兼容两种落点）。
**遗留问题**：无。T1 已判（独立修，不并入 010）；坑 ② 属 FS 侧后续任务，非本件范围。

## 审阅记录

#### 第 1 轮 engineer 自审

**审查方式**：逐行审查 5 个补丁改动 + 证据脚本；用同 ELF A/B、注入/还原、全量套件修复前后对照逐条复验；断言可达 FAIL 双向核对（降序 0 vs 升序 4096）。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 `run.sh` 用 `index($0,tag)==1` 匹配，探针输出为 `<tag> rc=… guest: …`，12 条断言读到 `absent` 假红 | ✅已修 | `probe3.c` 输出改 `<tag> guest rc= bsize= blocks= bfree=`，`field()` 前缀匹配同步 | 默认段 13 条 false FAIL → 35/35 PASS |
| F2 driver 的 Minor 腿 rc=2（`no GEM5_EXIT_CAUSE`）：wrapper 需 `DADAO_REPO_ROOT`，脚本只在直接运行分支导出 | ✅已修 | `run.sh` 头统一 `export DADAO_REPO_ROOT` | `driver_minor_rc=0`、`klass=pass` |
| F3 还原后 `restore.md5_all_equal` 假红：`md5.before` 记绝对路径、比较时又拼 `$SRC` | ✅已修 | 记录/比较都改为 `(cd "$SRC" && md5sum 相对路径)` | `--inject` 47/47 PASS，5 文件 md5 全等 |
| F4 注入断言须非恒真：只验「降序=0」可能是解析失败 | ✅已修 | 同次注入同时断言「升序 bsize≠0 且 =4096」与真测试 rc=1+`bogus f_bsize` | `inject.asc_bsize_nonzero=1`、`inject.real_reports_bogus=1` |
| F5 门控是否会活锁（store 永不应答） | ⏸已论证（不修） | 判据只算 store，store buffer 槽位在 `recvTimingResp` 删除；SE 内存必应答 | 全量 337 未见 hang（两轮 4.1/4.4 min，无新增 timeout） |
| F6 门控放在统计计数之前 | ✅已修 | 置于 `Process::syscall` 统计调用之前 | 代码审阅；retry 不计入 syscall 统计 |
| F7 跨线程 store 不在判据内 | ⏸披露（与 010 同口径） | 过滤 `inst->id.threadId == tid` | REPORT §6「已知限制」 |
| F8 补丁/源码一致性：注入还原后树须干净且导出 0 变更 | ✅已修（验证） | `git status` 0、`make_patch.py` 二次导出 `0 written, 119 unchanged` | 见「验收结果」 |


#### 第 1 轮 reviewer 验收

**审查方式**：只读复核（未改仓库文件、未提交）。独立重跑运行期证据目录内 `run.sh`（默认 / `--inject`）+ **自行注入**（改被测源 `LSQ::hasPendingStores` 恒 `false` → 重建 → FAIL → `cp`+md5 还原 → 回绿）+ 门控逐条重跑 + JSON 全量复算。

**重跑记录（本审查者真实输出 / 退出码）**：
- `bash 运行期证据目录内/run.sh` → **rc=0**，`SUMMARY checks=35 failed=0`、`RESULT: PASS`。
- `bash 运行期证据目录内/run.sh --inject` → **rc=0**，`checks=47 failed=0`；`inject.gate_removed=1`、`inject.desc_bsize_is_zero=1`、`inject.asc_bsize_nonzero=1`、`inject.real_rc=1`、`inject.real_reports_bogus=1`、`restore.md5_all_equal=1`、`restore.real_rc=0`。
- 在**主工作树**执行同一脚本 → `refusing to run in the main worktree`、**rc=2**（`ISS-left-019` 仓库根判据有效）。
- **独立注入**（私有源 `lsq.cc` 的 `hasPendingStores` 头部插 `return false;`，md5 `91ffe721…`）→ 重建 `build-gem5: PASS` → 同一 `run.sh` **rc=1、checks=35 failed=10**：`minor.desc_bsize_eq_none expected=4096 actual=0`、`desc_blocks_nonzero=0`、`driver_minor_klass fail`、`real_minor.rc=1`、`real_minor.bogus_fields=2`；probe 三序 `none/asc=4096·25119164`、`desc=0/0`，且 **`desc functional bsize=0`**（functional 视图同样 0 ⇒ 内存被覆盖，非 load 转发）；atomic 三序全 `4096/25119164`。
- 还原：`md5` 相等 `91ffe721…`、私有树 `git status` 空、重建 rc=0 → 同一 `run.sh` **rc=0、checks=35 failed=0**。
- JSON 复算：修复后 **308/8/5/16**、修复前 **307/9/5/16**、atomic **300/2/5/30**（total 均 337）；`compare_libc.py` → `changed=1 regressed=0`，仅 `regression/statvfs fail/1 -> pass/0`；两侧 `blocked` 同为 16（无新增 timeout ⇒ 无活锁实证）。
- `make check-patch-tree DADAO_SOURCE_ROOT=<私有 gem5 源>` → **rc=0**、`12 patch set(s), 498 patches OK`；本件 5 补丁与私有树 `git diff c8222cc..HEAD` 逐份 **md5 相等**（补丁==源码）。
- `make check` → **rc=2**，仅 `check-patch-tree` 11 problem = 5×⑥+5×⑨（本件 5 补丁未合入共享源树，已披露）+ `chipyard ⑦ ?? .conda-env`（共享树既有、与本件无关）；其余 66 项逐条 PASS；`check-milestones-fresh` FAIL=`m20-testcases-074/075/076`（他件 worktree 未入表）、`check-temp-dirs` FAIL=陈旧临时目录 `m21-gem5-008-review2` 2.5 h（前次审查残留）—— 两者均非本件引入。
- `check-gem5-decode` **rc=0**（`positive 263/263, negative 391/391, legality 30/30, legacy 2/2, failures 0`）；`tools/gem5/check_b1..b7.py` 7/7 **rc=0**；`check-index-blobs`、`check-knowledge-refs`、`check-spec-changelog`、`check-component-changelog`、`check-decodetree-repro`、`check-chipyard-decode`、`check-arch-self-test` 均 PASS。

**约束核验**：改动 = 5 补丁 + 本任务书（`git status -uall` 前后快照逐行相同、6 文件 md5 全等，与完成区「修改文件」逐项对账一致）；`spec/`、`contracts/`、`.tao/contracts/` 0 改动；私有 gem5 树 `git status` 空、共享源树只读；`series` 未变（无新增补丁文件）；完成区 7 行、自审 17 行；任务书无运行期目录、家目录、临时目录、宿主绝对路径形态引用。**修法正确性**：门控仅在 `dynamic_cast<MinorCPU *>` 成立且本线程有未应答 store 时置 `syscallRetry`（置于 `Process::syscall` 统计之前）；`hasPendingStores` 遍历 `storeBuffer.slots`/`transfers`/`requests` 三队列、排除 `isLoad`/`skipped`、按 `inst->id.threadId==tid` 过滤（`FailedDataRequest`/`BarrierDataRequest` 构造为 load ⇒ 只算数据 store）；与 010 `overlayPendingStores` 同口径，010 的 overlay 仅 `semihosting.hh` 一处调用 ⇒ **T1「非 010 同源」成立**；atomic/timing 走 `dynamic_cast` 空指针分支不受影响（atomic 300/2/5/30、statvfs pass）。补丁纯增量、约 +50 行，通用非 DADAO 专属，可上游（`arch/dadao` 直接 include `cpu/minor/cpu.hh` 略欠分层，非阻断）。

**判决：Accepted**（验收命令块在本审查者重跑下全绿、独立注入→FAIL→还原→回绿成立、硬约束无违反）。

**验证范围声明**：已亲验 = `run.sh` 默认/`--inject`、独立注入回退与还原、主工作树拒跑、JSON 全量复算与逐例对比、补丁==私有源、上述全部门控与 b1–b7；**采信**（按派单指示未重跑）= 全量 libc 337 回放本身与两轮套件级注入基线的原始运行（其产物 JSON 由本审查者逐字段复算）。

**非阻断缺陷（记录，不返工）**：
- 台账 `milestones-m21.md` 中本任务仍在「待开始」表，而任务书已「待验收」且已有 worktree（表位置即状态）⇒ 主会话 `/complete` 前移表并补派单时间；`check-milestones-fresh` 只扫 m20 册故未抓。
- `REPORT.md` 的二进制 md5 每次重建都不同（本审查者三次：`9cca0fa1…`、`30200675…`、`0e33b0bd…`）⇒ md5 不能当制品身份判据，按 AGENTS §3 用「commit + 补丁集 + 工具链 + 单例冒烟」判等价（文档级）。
- `se_workload.cc` 直接 include `cpu/minor/cpu.hh` + `dynamic_cast`：可上游但不如 BaseCPU 虚接口干净。

**follow-up（非本件缺陷，待 architect 定夺）**：① FS semihosting **写**方向同类风险（010 只做读叠加）→ 建议立 issue/任务；② `overlayPendingStores` 与 `hasPendingStores` 三队列遍历合并（DRY）；③ 跨线程 store 不在判据内（与 010 同口径），多线程 SE 出现时需扩展；④ libc driver known-fail 分类随 `m20-testcases-072` 变化 → 跨 run 比较必须同 driver 基线；⑤ 共享源树合入后由主会话复跑 `make check-patch-tree`（现仅私有源 rc=0 / 498 OK），`chipyard ⑦ ?? .conda-env` 为共享树既有红；⑥ `check-temp-dirs` 的陈旧临时目录 `m21-gem5-008-review2`（2.5 h）与 `check-milestones-fresh` 的 `m20-testcases-074/075/076` 属他件残留，归各自收尾清理。

#### 收尾（F2/F3 文档口径，architect）

- **F2（制品身份口径）**：`REPORT.md`/完成区的「制品身份 md5」改为 **AGENTS §3 口径**——「commit + 补丁集 + 工具链版本 + 单例冒烟」判等价；三次重建 md5 不同（`9cca0fa1…`/`30200675…`/`0e33b0bd…`）是**编译时间戳**所致，**不作同一性判据**。
- **F3（代码风格披露）**：`se_workload.cc` 直接 include `cpu/minor/cpu.hh` + `dynamic_cast`（非 BaseCPU 虚接口），**可上游但不如虚接口干净，暂不重构**（非阻断）。

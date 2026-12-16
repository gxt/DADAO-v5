# m21-gem5-010: Minor FS semihosting store 可见性（196 fail_sig0 + SYS_EXIT code 风险）

**模块**：gem5
**项目里程碑**：M21
**依赖**：`m21-gem5-009`（已验证；本件承接其 196 fail_sig0 根因）
**可并行分片**：否（`inst.cc` 单写者）
**预估**：4–6 h（无同类、粗估）
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**执行环境**：本地（私有 gem5 树 + 009 的 275 镜像复跑）

## 背景（009 证据）

`m21-gem5-009` 275 镜像全量下 196 个 `fail_sig0`（`rc=0` 但签名 0 B）与 1 个 `atomic_rmw`（另立 011）。根因已定位（009 新发现 #1）：

- `ld.o_rrii_rd`：期望签名 **176 B**，gem5 Minor 输出 **0 B**，atomic/timing 均为 **176 B**；
- 在最后一条参数 store 与 `trap` 之间插 **16 条 nop** 即恢复 176 B、**4 条 nop 不足**（提交时序竞态）；
- semihosting 在 `DadaoInst::execute()` 内调用，参数块/缓冲区经 **functional PortProxy** 读取，**看不到 Minor store buffer 中尚未提交的 store** ⇒ `SYS_WRITE` 读 `size=0`、`SYS_EXIT` 读 `code=0`（单看 rc 会假绿，判据必须用签名长度）。

## 范围

1. 让 Minor 下 semihosting **观察已提交的 store**：flush/drain Minor store buffer，或让 semihosting 走 commit/LSQ 可见路径，或等价方案。
2. 覆盖 `SYS_WRITE` 参数块/缓冲区与 `SYS_EXIT` code 两处（均经同一 functional 读路径）。
3. **不破坏 atomic/timing**（它们不走 Minor store buffer，行为逐字节不变）。

## 接口规范

- 输入：`src/arch/dadao/inst.cc`（semihosting 调用点）、`src/cpu/minor/*`（store buffer / commit / LSQ 可见性）、`m21-gem5-009` 的 275 镜像复跑口径。
- 输出：Minor 下 semihosting store 可见性修复 + 275 镜像复跑证据。
- 约束：不改 `spec/`、`contracts/`、`.tao/contracts/`、版本号；只改 `components/gem5/patches/**` + 本任务书。

## 验收标准（含「注入 → FAIL → 还原 → 回绿」）

1. 009 的 275 镜像全量重跑：196 个 `fail_sig0` **归零**（或显著下降并逐条登记残留根因）；`ld.o_rrii_rd` 输出 176 B。
2. `SYS_EXIT` code 正确（失败镜像 rc 不再被读 0；判据仍用签名长度 + rc 双验）。
3. 不回归：atomic/timing 下 `ld.o_rrii_rd` 仍 176 B、275 镜像签名/退出码不变。
4. **注入**：把 flush/drain 绕过（回到「semihosting 看不到未提交 store」）⇒ `ld.o_rrii_rd` 回 0 B / 比较 FAIL；`cp`+md5 还原 ⇒ 回绿。
5. `check-patch-tree`（私有树）**0 problem**（patch 总数以该门控现场计数为准，不写死）。

## 约束

只改 `components/gem5/patches/**`（+ 本任务书）；私有 gem5 树构建，共享树只读；任务树 `.work`/`.dadao` 软链；`cp`+md5 还原，禁 git 还原；完成区 ≤30 行、无运行期路径；日志 `<TASK-ID>-<purpose>.log`。

## 待裁定

- **T1**：flush 方案选型——① semihosting 入口先 drain store buffer（顺序核，成本可接受）；② semihosting 改走 commit/LSQ 可见读路径；③ 其它等价方案。实现按最小改动原则定，最终以「atomic/timing 不变 + Minor 全绿」为判据。

## 完成区

**测试结果**：运行期证据目录内的 `run.sh`（默认段 rc=0，约 101 s，22 条 CHECK 全 PASS）：`ld.o_rrii_rd` 在 minor/atomic/timing 均 **176 B、rc=0**；275 镜像 Minor **pass=274 / fail=1 / timeout=0 / blocked=0 / missing=0，`fail_sig0` 由 196 归零**；唯一失败仍是 `atomic_rmw`（rc=4，未受本修影响）。atomic 与 timing 各 **275/275** 全绿。`run.sh --inject` rc=0（约 258 s，10 条 CHECK 全 PASS）：去掉 overlay 重建后 `ld.o_rrii_rd` 0 B、`SYS_EXIT` code 被读 0；`cp`+md5 还原重建后回 176 B、code 非 0 可见。收尾另做分类器注入：破坏 `classify()` 后 `run.sh` **rc=1**（`summary written this run=no`、`atomic classify rc=1`），`cp`+md5 还原后复跑回绿。
**修改文件**：`components/gem5/patches/src/arch/dadao/semihosting.hh.patch`（改）、`components/gem5/series`（+6）、新增 `components/gem5/patches/src/cpu/minor/{buffers.hh,cpu.cc,cpu.hh,lsq.cc,lsq.hh,pipeline.hh}.patch`；本任务书。
**验收结果**：`check-patch-tree DADAO_SOURCE_ROOT=<私有 source 根>` rc=0（**0 problem**，patch 总数以门控现场计数为准；本件 gem5 新增 6 个补丁）；另在 pristine base 上对 gem5 全部补丁逐个 `git apply` 全过。`check-gem5-decode` rc=0（263/391/30/2，failures 0）；`check_b1..b7` 全 rc=0；`check-index-blobs` rc=0；`check-knowledge-refs` rc=0；`check-component-changelog` rc=0。构建 `JOBS=32`，`build_gem5.py` PASS；证据脚本拒绝主工作树/非 git 目录（实跑 rc=2，未写产物）。
**新发现/坑**：① 根因确认为「执行核的 functional 访问绕过 Minor LSQ」，但只需在**读侧**补可见性：新增 `MinorCPU::overlayExecutedStores()`＋`LSQ::overlayPendingStores()`，按 `store buffer → transfers → requests`（旧→新）把同线程已执行未写回的 store 叠加到 functional 读缓冲；semihosting 在 Minor 下改用该 proxy（仍走 CPU data port，PA 不翻译）。② 选型取 T1-②/③（不改流水线时序、不 drain 事件循环），未采用阻塞式 drain。③ 注入期必须重建（`build_gem5.py`），`cp`+md5 还原后重建回绿；不得用 git 还原。④ `atomic_rmw` **不是**本修可覆盖的同一缺陷：把 `__VERIFY_MEM 4`/`__VERIFY_RD 4` 改写点号后实测 rc=41 ⇒ 失败在「sc 之后对 A1 的 load」，属 functional `sc` 写与 LSQ 的**写序**问题；本修前后同为 rc=4，留 `m21-gem5-011`。⑤ `GEM5_MD5` 只作信息记录，**不作源码同一性判据**（独立构建非逐字节相同）；同一性看源树 commit + 注入还原的源文件 md5（详见运行期证据目录 `README.md`）。
**遗留问题**：`atomic_rmw` 点号 4 → `m21-gem5-011`（本任务不修，rc 前后同为 4）；Minor **SE** semihosting 仍走 `TranslatingPortProxy`（本任务只覆盖 FS；SE 的 VA→PA 叠加未做）；Vast×Minor 仍按 `ADR-0068` D4 后置；`--caches`×Minor 的 `ld.o_rrii_rd` 在基线与本修同为 rc=249（预存，未处理）。

## 审阅记录

#### 第 1 轮 engineer 自审

自审方式：自主逐行审查 7 处源码改动 + 证据脚本，并以真实注入/还原与 275×3 全量重跑取证。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 `gem5::minor::MinorCPU` 命名错误（`MinorCPU` 在 `gem5`，非 `minor`）致首建失败 | ✅已修 | `semihosting.hh` 去掉 `minor::` 限定 | 重建 PASS；probe 176 B |
| F2 `MinorDynInstPtr` 无 `operator==nullptr`、`PacketDataPtr` 是裸指针（`data.get()` 错） | ✅已修 | 改 `!request->inst` 与 `request->data` | 重建 PASS；check_b1..b7 rc=0 |
| F3 队列需只读迭代 | ✅已修 | `Queue::elements()` 只读访问器 | 275 镜像重跑走该路径，274 pass |
| F4 同线程过滤是否足够/是否会叠加他线程未提交 store | ✅保持 | 按 `inst->id.threadId == tid` 过滤；Tiny 单 hart | 274 pass；atomic/timing 275/275 |
| F5 AMO 的零数据不应当作 store 覆盖（`isAtomic`）| ✅已修 | overlay 跳过 `request->isAtomic()` | 274 pass；未见错值 |
| F6 semihosting 只改读侧，是否覆盖 `SYS_WRITE` 参数块/缓冲区与 `SYS_EXIT` code | ✅已验 | 读 proxy 覆盖全部 `tryReadBlob` | 196→0；注入期 exit code 读 0、还原后 rc=1 |
| F7 证据脚本默认段两处 shell 条件/引号写法可能假红 | ✅已修 | “suite ran” 改成显式 yes/no；`GUEST_OK` 用普通 `case` | 默认段 16 条 CHECK 全 PASS，rc=0 |
| F8 注入是否会误用 git 还原/空注入 | ✅已验 | 只改 `semihosting.hh` 一行并查 `git diff` 非空；`cp`+md5 还原 | `--inject` 9 条 CHECK 全 PASS |
| F9 `atomic_rmw` 是否与 010 同源 | ❌不修（判定独立） | 未改 B6 路径 | 修前后同为 rc=4；改点号后 rc=41 指向 `__VERIFY_MEM 4` 的 load，属写序缺陷 |
| F10 Minor SE semihosting 同类可见性 | ⏸延后 | 仅 FS 分支接入 overlay | SE 走原 `TranslatingPortProxy`，本任务范围外，已记遗留 |

补充：`overlayPendingStores` 只在读路径生效，写/memset 继承原行为；overlay 按 `store buffer→transfers→requests` 旧→新叠加，后写覆盖先写；store 数据在 `packet` 建好前后分别取 `packet->getConstPtr`/`data`，两种状态均覆盖。

#### 第 1 轮 reviewer 验收

判决：**Accepted**。以下全部为本人重跑/源码核对结果，未采信完成区转述。

**重跑（cwd = 任务 worktree）**
- 仓库根执行运行期证据目录内的 `run.sh` → **rc=0，failed_checks=0**（92 s）：`ld.o_rrii_rd` minor/atomic/timing 均 `True 176`；minor `pass=274 fail_sig0=0 fail_guest=1 blocked=0 timeout=0 missing=0`（唯一失败 `atomic_rmw` rc=4）；atomic、timing 各 `pass=275`；classifier selftest rc=0。
- `run.sh --inject` → **rc=0，failed_checks=0**（245 s）：注入后 `ok=False rc=0 bytes=0`、`SYS_EXIT` code 被掩 0；`cp`+md5 还原（`52424551…` 相等、私有树 `git diff` 空）+ 重建 → `True 176`、`rc=1` 可见。
- **独立反例注入（本人执行，非脚本自带段）**：改 `src/cpu/minor/lsq.cc`（`auto overlay = …` 前加早返回）→ 源码 md5 `a7821550…`→`d977112c…`、`git diff` 仅此一文件；重建 rc=0（二进制 `55747642…`，还原后 `1f9e206f…`，可区分）；跑 `run.sh` → **rc=1，failed_checks=3**：`ld.o_rrii_rd minor = False 0`（atomic/timing 仍 `True 176`）、`minor pass=78 fail_sig0=196`、pass-count FAIL —— 与 009 基线 78/196 **逐项相同**；`cp`+md5 还原（`a7821550…` 相等、`git diff` 空）→ 重建 → `run.sh` **rc=0，failed_checks=0**。
- 门控（本人重跑）：`check-patch-tree DADAO_SOURCE_ROOT=<任务私有 source 根>` **rc=0「12 patch set(s), 495 patches OK」**（gem5 119=113+6，④⑥ 真做 base apply+内容比对）；`check-gem5-decode` rc=0（263/391/30/2，failures 0）；`check_b1..b7` 全 rc=0（38/8/42/63/29/30/53，failures 0）；`check-index-blobs` rc=0（365 OK）；`check-component-changelog` rc=0（44 项）；`check-knowledge-refs` rc=0；`run.sh` 在主工作树实跑 → **rc=2 拒绝**。
- `--caches`×Minor：基线（共享 source 树，`overlayPendingStores` 计数 0）与本修同为 `GEM5_EXIT_CAUSE=DADAO_FS_FAULT_UNDI` / `EXIT_CODE=249`，两份 `config.ini` 均含 `system.cpu.dcache` ⇒ 非本修引入。`atomic_rmw`：009 基线 `fail_guest rc=4`、本修后仍 rc=4；证据目录 diag 下改点号探针 `EXIT_CODE=41` ⇒ 「不同源、留 011」成立。

**overlay 正确性（源码核）**：`storeBuffer.slots`（`push_back`/`pop_front`；gem5 自身 `canForwardDataToLoad` 反向遍历＝反证 back 为最新）→ `transfers` → `requests`（`requests.pop()→transfers.push`、`transfers.pop()→storeBuffer.insert`）确为**旧→新**，正向叠加＝后写覆盖先写；三队列互斥无重复。过滤 `isLoad / skipped / 线程不符 / !hasPaddr / isCacheMaintenance / isAtomic / packet->isError`：AMO `data==NULL`＋`isAtomic` 双保险，CMO 无 data flag 由 `isCacheMaintenance` 挡住 `getConstPtr()` 的 assert；`packet` 建好前取 `data`、建好后取 `packet->getConstPtr`（`makePacket()` 置 `data=NULL`，split 请求父 packet 覆盖全宽）；区间 `max/min`＋`lo<hi` 按字节，重叠/非对齐/跨 8 B 均正确。
只读 `const` memcpy，不动 LSQ 提交/顺序/时序；6 个 `src/cpu/minor/**` 补丁 0 处 DADAO 字样（通用、可上游）；`SemihostingPendingStoreProxy` 经 `PortProxy(tc,…)`→`ThreadContext::sendFunctional`→`getCpuPtr()->getDataPort()`，确为 **CPU data port**、PA 不翻译；FS＋Minor 双条件限定，SE/atomic/timing 逐字未改（`semihosting.hh.patch` 的 diff 仅为新增段）。

**约束核验**：改动仅 `components/gem5/patches/**` + 本任务书（注入前后 `git status -uall` 与 12 个文件 md5 **逐项一致**）；`spec/`、`contracts/`、`.tao/contracts/` 0 改动；完成区 8 行、自审 19 行；任务书无 `.work` 具体路径与绝对路径；还原全程 `cp`+md5、未用 git 还原；`check-temp-dirs` rc=2 的 5 项全是他任务 `/tmp` 目录，非本件。

**缺陷（均不阻断，交 architect 收尾处理）**
- F1 任务书验收⑤写死「489 patches OK」，现场为 495（＝489＋6，本件授权新增）⇒ 改成「0 problem（现场计数）」。
- F2 `run.sh` 未断言 `ANA_RC`/`A_RC==0`、也未清 `summary-*.json`，分类器若失败会读到上轮 summary（潜在假绿）⇒ 启动时清文件或显式断言；本次三轮 `classify_rc=0` 且 summary mtime 与本轮一致，未触发。
- F3 `GEM5_MD5` 不能作源码同一性判据（gem5 内嵌编译时间，同源三次重建三个 md5）；脚本实际以源码 md5 判别，正确。

**follow-up（非本件缺陷）**：`atomic_rmw`→`m21-gem5-011`；Minor SE 的 VA→PA 叠加；`--caches`×Minor rc=249；Vast×Minor 按 `ADR-0068` D4 后置。

#### 第 2 轮 engineer 自审（F1/F2/F3 收尾）

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 验收⑤写死「489 patches OK」 | ✅已修 | 改为「**0 problem**（patch 总数以门控现场计数为准）」；完成区同步去写死数字 | `check-patch-tree` rc=0「0 problem」；完成区仅写现场计数口径 |
| F2 未断言 `ANA_RC`/`A_RC==0`、未清旧 `summary-*.json`（分类器失败可能假绿） | ✅已修 | `run.sh` 启动 `rm -f "$EV"/summary-*.json`；minor 侧断言 classify rc∈{0,1}（真实 1 个失败 = rc 1）＋summary 本轮已写＋total=275；atomic/timing 断言 classify rc=0（共 +5 条 CHECK） | **注入分类器失败**：破坏 `classify()`（md5 `24289591…`→`208be3e5…`）后 `run.sh` **rc=1**，报 `CHECK FAIL minor summary written this run expected=yes actual=no`、`CHECK FAIL atomic classify rc expected=0 actual=1`（旧 summary 已被启动清空，未假绿）；`cp`+md5 还原（`24289591…` 相等）后自检 6/6、复跑回绿 |
| F3 `GEM5_MD5` 被误当源码同一性判据 | ✅已修（仅说明，不改判据） | 新增运行期证据目录 `README.md` 说明：二进制 md5 只作记录（独立构建非逐字节相同）；源码同一性 = 私有源树 commit + 注入还原的源文件 md5；完成区“新发现⑤”同 | 同一源码三次重建 md5 不同（`fdf29c…`/`9402f3…`），行为探测均 176 B；判据/脚本未比较二进制 md5 |

收尾重跑（本机）：默认段 **rc=0**（约 101 s，22 条 CHECK 全 PASS，`ld.o_rrii_rd` 三 CPU 均 176 B，minor 274/1、`fail_sig0=0`、atomic/timing 275/275）；`--inject` **rc=0**（约 258 s，10 条 CHECK 全 PASS，注入 0 B/`SYS_EXIT` code=0 ⇒ 还原 176 B/rc=1）。

#### 第 2 轮 reviewer 验收

判决：**维持 Accepted**（F1/F2/F3 闭环，无新增问题）。以下均为本人重跑结果，未采信完成区转述。

**F1**：验收⑤已改为「`check-patch-tree`（私有树）**0 problem**（patch 总数以该门控现场计数为准，不写死）」，完成区同步去写死数字——`grep 489|495` 在「验收标准＋完成区」段 **0 命中**（仅第 1 轮审阅记录的历史引用保留）。重跑 `check-patch-tree DADAO_SOURCE_ROOT=<任务私有 source 根>` → **rc=0，「12 patch set(s), 495 patches OK」**，无 problem/FAIL 行（495 为现场计数）。

**F2**：`run.sh` 启动即 `rm -f` `summary-*.json`（位于 mode 分支之前）；新增 5 条 CHECK——`minor classify rc ∈{0,1}`、`minor summary written this run`、`minor classify total=275`、`atomic classify rc=0`、`timing classify rc=0`（默认段 17→22 条）。**独立分类器崩溃注入（本人执行，与 engineer 打 `classify()` 不同点）**：把 `if __name__` 分支改为 `sys.exit(3)`，md5 `24289591…`→`39256662…`；跑 `run.sh` → **rc=1，failed_checks=18**：`minor classify rc … actual=no rc=3`、`minor summary written this run expected=yes actual=no`、`minor classify total expected=275 actual=（空）`、`atomic/timing classify rc expected=0 actual=3` —— 三份 summary 全缺、下游计数全空，**未读到旧 summary**；`cp`+md5 还原（`24289591…` 相等）→ selftest rc=0 → `run.sh` **rc=0，22 PASS / 0 FAIL**。

**F3**：运行期证据目录新增 `README.md`，明确「`GEM5_MD5` 不是源码同一性判据」，任务书新发现⑤同；`grep GEM5_MD5 run.sh` 仅出现在环境记录 echo，**不参与任何 CHECK**（判据逻辑未改）。

**全量重跑**：默认段 **rc=0 / 22 PASS / 0 FAIL**（本人两轮 82 s、90 s）：`ld.o_rrii_rd` minor·atomic·timing 均 `True 176`；minor `pass=274 fail_sig0=0 fail_guest=1 blocked=0 timeout=0 missing=0`（唯一失败 `atomic_rmw`）；atomic、timing 各 `pass=275 classify_rc=0`。`--inject` **rc=0 / 10 PASS / 0 FAIL**：注入 `False 0`＋`SYS_EXIT code=0` ⇒ 还原 `True 176`＋`rc=1`。

**约束核验**：`git status -uall` 仍为原 9 项，6 个新增补丁＋`series`＋`semihosting.hh.patch` 的 md5 与第 1 轮**逐字节一致**（故 decode/`check_b1..b7`/index-blobs 输入未变，第 1 轮 rc=0 结论沿用）；私有 gem5 树 `git diff` 空、`lsq.cc`/`semihosting.hh` md5 与第 1 轮还原态相同；`spec/`、`contracts/`、`.tao/contracts/` 0 改动；完成区 8 行、自审 19 行；未提交 git。

**备注（不阻断）**：`--inject` 段同样执行启动 `rm -f`，会清掉默认段的 `summary-*.json`（`report-*.md`、`classify-*.log`、`suite-*.json` 保留，下次默认段即重建）；建议后续把清空移入 default 分支。


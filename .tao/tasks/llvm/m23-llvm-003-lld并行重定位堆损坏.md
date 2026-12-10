# m23-llvm-003: ld.lld 并行重定位堆损坏（大共享库链接）

**模块**：llvm
**项目里程碑**：M23
**依赖**：`m23-userland-005`（证据：`libpython3.12.so` 链接 3/3 `rc=134`，`--threads=1` 稳定）
**可并行分片**：否（调查/定位单点）
**预估**：8–16 h
**档位**：大改/组件（复核 ≤60 min）
**状态**：已验证

## 背景

`m23-userland-005` 用 `ld.lld` 链接共享 `libpython3.12.so`（700+ 对象）时，并行重定位扫描阶段堆损坏：`realloc(): invalid old size`，进程 `rc=134`（3/3 复现）。加 `-Wl,--threads=1` 后稳定通过，当前作为 workaround 写在 python3 补丁里。

影响面：**任何较大的共享库/可执行文件链接**都可能触发，不只是 python3；不能长期靠单线程规避。

## 目标

1. **最小复现**：写一个确定性脚本，生成 N 个对象（目标文件含跨段重定位），用 `ld.lld` 以默认线程数链接共享库；找到稳定的最小 N/线程组合，3/3 复现 `realloc(): invalid old size`。
2. **归属判定**：确定是本仓 `components/llvm-project` 的 DADAO 相关补丁引入，还是上游 lld 公共代码缺陷。方法至少包括：
   - 同一脚本在 x86_64 目标（或纯上游 lld）上跑同规模链接；
   - 逐段排除本仓补丁（如仅在 `ELF/DADAO` 相关改动），或 bisect 补丁集；
   - 若可复现，抓 `MALLOC_CHECK_`/ASAN 或 gdb backtrace，指出出错的数据结构与调用栈。
3. **修复或结论**：
   - 若属本仓补丁 ⇒ 修复并给出 A/B；
   - 若属上游 ⇒ 记录影响版本、上游 issue 链接（若已存在）、本仓临时规避与性能影响，并给出升级/回补建议。
4. **回归**：修复后同一链接默认线程数连续 5 次 rc=0；`--threads=1` 仍 rc=0。

## 验收标准（逐条贴真实 rc/输出）

1. 复现脚本与最小输入规模、线程数；修复前 3/3 rc=134（贴 stderr）；修复后 5/5 rc=0。
2. 归属证据：x86_64 对照 / 补丁排除 / backtrace（至少两项）。
3. 若改代码：`check-patch-tree`（私有源根）0 problem、`check-lld` 或现有 lld 门控 rc=0；注入（撤修复）⇒ 复现红，还原回绿。
4. 若判定上游：不改代码，交付「复现脚本 + backtrace + 影响面 + workaround + 上报链接」；`check-patch-tree` 0 problem。
5. 不改 spec/契约/QEMU/gem5；不擅自升级组件 manifest 版本号；完成区 ≤30 行、不写运行期路径。

## 约束

- 只改 `components/llvm-project/**`（若需修复）、新增最小复现脚本（落 `tools/` 或 `tests/` 前先确认门控归属）与本任务书；不改 `userland/`。
- 不 commit、不 push；临时目录 `/tmp/opencode/m23-llvm-003/`；复现脚本放运行期证据目录，入库形式在完成区说明。

## 完成区

**测试结果**：运行期证据目录内的 `run.sh` 连续两次 rc=0（0 failing checks；单次 2.5–10.5 min，未崩的链接走 120 s 超时判红）。合成 64 对象共享库、默认线程（=宿主 64 核）：修复前 6 次尝试**每次全部非零**，rc 混有 134（abort）/139（SIGSEGV）/124（损坏向量死循环挂死），如一批 `134 134 134 134 134 134`、另一批 `134 124 134 134 134 134`；`MALLOC_CHECK_=3` 批次 3/3 非零（`134 134 134`、`134 139 124`）。`--threads=1` 2/2 rc=0。修复后 5/5 rc=0，默认线程输出与 `--threads=1` 逐字节相同、重定位表 455 行全同（含 128 条 TLS_DTPMOD）。真实 `libpython3.12`（111 个 `LIBRARY_OBJS`）：修复前 3/3 非零（double free / SIGSEGV），修复后 3/3 rc=0。
**修改文件**：`components/llvm-project/patches/lld/ELF/Arch/DADAO.cpp.patch`（`scanTLSSlot` 透传 `shard`、改用 `addReloc</*concurrent=*/true>`）、`components/llvm-project/changelog.md`（M23 一条）、本任务书。
**验收结果**：
- 复现（修复前）：64 对象 / 默认 64 线程，6/6 全崩（rc 见上）；另有一批 3/3 rc=134 且 stderr 恰为 `realloc(): invalid old size`（`epoch/prefix-n64.*.log`），与本任务证据中 m23-userland-005 的现象一致。
- 归属（两项以上）：gdb 显示 15 个扫描线程同时调用 `addAddendOnlyRelocIfNonPreemptible`/`addSymbolReloc`（顺序 API，写未分片的 `relaDyn->relocs`），栈顶为 `Arch/DADAO.cpp:794 scanTLSSlot` —— 本仓补丁新增文件；同一个 lld 链接同形 64 个 x86_64 对象 3/3 rc=0；同批 DADAO 对象删去 TLS 槽后 3/3 rc=0。⇒ 属本仓补丁，非上游公共代码。
- 修复 A/B：注入（`cp` 回退 + md5 + `ninja`）⇒ 6/6 全崩；还原（`cp` + md5）⇒ 2/2 rc=0，还原后 lld 二进制 md5 与修复版一致。
- 阈值扫描（修复前，3 次/点，多次运行）：N=4 → 0–2/3、N=8 → 1–3/3、N=12 → 2–3/3、N=32 → 3/3、N=64 → 3/3（每点都在竞态抖动）；稳定阈值 N≈32，选定 N=64。
- 门控：`check-patch-tree`（私有源根）rc=0（523 patches OK）；`ninja check-lld` rc=0（3223 tests：2064 passed / 0 failed / 1159 unsupported）；私有源树从基线 commit 重放 `apply_series` 后与工作树仅差 `__pycache__`（内容全同）。
- `make check` rc=2，`check-patch-tree`（共享源根）4 problems：llvm 2 条（断言 ⑥⑨，本分支改补丁后共享树未 replay，合并动作 `replay_source.sh llvm-project` → 重建 → `install-host` 后转绿）+ gem5 2 条（断言 ⑥⑨ 于 `se_workload.cc`，因本分支落后 master 已合入的该补丁；master 上同一命令 rc=0）。另两项无关红：`check-milestones-fresh` rc=2（`m23-userland-004` 的他会话 worktree 未在本分支台账，master 侧已更新）、`check-temp-dirs` rc=2（他任务遗留的陈旧临时目录；本任务临时目录已清空）。
**新发现/坑**：并行 scan 里 `ctx.in.relaDyn->addSymbolReloc` / `addAddendOnlyRelocIfNonPreemptible` 都是雷——`relocs` 未分片，只有 `addReloc<true>/addRelativeReloc<true>(…, shard)` 并发安全（`SyntheticSections.h` 注释即写「Concurrent callers must pass distinct shards」）。堆损坏表现不稳定：rc=134（`realloc`/`double free`/断言）、rc=139（SIGSEGV）、以及**死循环挂住**（只锁单一信号会误判，须按「崩溃计数」判红）；挂死时按 120 s 超时兜底，一次运行可能因此拉长到 ~10 min。崩溃 core 含 lld 调试信息约 2 GB，经 apport 处理极慢且改变时序 ⇒ 证据脚本 `ulimit -c 0` + 每链接 `timeout 120`。合成 64 对象即复现，不必 700 对象。
**遗留问题**：① `userland/buildroot` 的 python3 补丁里 `-Wl,--threads=1` workaround 已无必要，建议另立 userland 任务移除（本任务不改 userland）。② 未入库回归测试：建议在 `lld/test/ELF` 增 DADAO 多对象 TLS GOT + `--threads=64` 的 lit 用例，并把 lld lit 纳入组件门控；按约束本任务未擅自加门控，复现脚本只在运行期证据目录。③ 合并动作须 replay 共享源树并更新台账（含把本任务一句改动改为「复现/定位/修复」）。④ 系统 apport 的 core 目录里留有本任务 gdb 会话的 1.5 GB core（root 属主，无 sudo 删不掉，需协调者清理）。

## 审阅记录

#### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
| --- | --- | --- | --- |
| 内联 `addReloc<true>` 是否与两个 helper 逐字段等价 | ✅已修（核验后保留） | 对照 `SyntheticSections.cpp:1476-1495`：非抢占分支 `isAgainstSymbol=false / expr=R_ABS / addend=0 / addendRelType=symbolicRel`；抢占分支 `true / R_ADDEND / addend / noneRel`，两处一致 | `run/inj` 与 `run/main` 重定位表 455 行全同；`--threads=1` 输出字节相同 |
| `shard` 是否会越界写 `relocsVec` | ✅已修（核验） | 核对 `Relocations.cpp:1196-1225`（shard < numWorkers ≤ threadCount）与 `SyntheticSections.cpp:4443/4446`（`relaDyn` 并发度 = threadCount） | `run.sh` 5/5 rc=0 无断言失败 |
| `sec.addReloc` 在并行段是否同样竞争 | ✅已修（核验） | `next.fetch_add` 领取文件，一个 section 只被一个 worker 扫描 | 同上 |
| 阈值断言曾因竞态抖动误红（N=12 首轮 2/3） | ✅已修 | sweep 段改为仅报告 + 只断言选定 N=64（3/3） | `run.sh` 三次连跑 rc=0 |
| 堆损坏可能表现为挂死（rc=124） | ✅已修 | 每链接加 `timeout 120`，rc=124 计入「堆损坏」判据 | 观察到 rc=124 后脚本仍正确判红 |
| changelog 一度误改到主工作树 | ✅已修 | 已还原（主树 `git diff` 为空），改在任务工作树重做 | `git status` 仅 3 个文件 |
| 共享根 `check-patch-tree` 红是否属本任务缺陷 | ❌不修（证据充分） | 私有根 rc=0 + 私有树自基线重放内容一致 + master 上补丁集自洽 | 见「验收结果」第 5、6 条 |
| reviewer 第 1 轮 F1–F5（返工，未动实现补丁） | ✅已修 | F1：`run.sh` 的 pre-fix 三条断言改为**崩溃计数**（`6/6`/`3/3`，rc∈{134,139,124} 及堆/断言消息统一计「abnormal」），不再锁单一信号；F4：字节比对前先断言两个 `.so` 存在；F5：按进程组 `kill -TERM -3732650`（仅含 3732650/3735930 两个本任务进程）后 `ps -p` 为空，并删除本任务临时目录；F2/F3：完成区按 pass3/pass4 现场数改写（6/6 全崩、rc 混 134/139/124；阈值 N=4 0–2/3 … N=64 3/3），共享根改为「4 problems = llvm×2 分支态 + gem5×2 落后 master」 | `epoch/run-sh-pass3.log`、`epoch/run-sh-pass4.log` 均 `== summary: PASS (0 failing checks) ==`（rc=0）；`gates/check-patch-tree-{shared,master}.log`、`gates/check-milestones-fresh.log`、`gates/check-temp-dirs.log` |


#### 第 1 轮 reviewer 验收

**重跑记录（任务工作树、仓库根相对路径；`ulimit -c 0` + `timeout`；判决只认我自己的输出）**
- 证据目录内 `run.sh` 第 1 次：**rc=1**，`== summary: FAIL (1 failing checks) ==`。唯一红：`FAIL pre-fix + MALLOC_CHECK_=3: 3/3 rc=134 expected=3 actual=2`（现场 `prefix-mc3 run 1 rc=139`、run2/run3 rc=134）。同次其余全绿：固定版默认线程 5/5 rc=0、默认 vs `--threads=1` md5 同 `18f1c314d9bc…`、x86_64 对照 3/3、去 TLS 对照 3/3、pre-fix 默认线程 6/6 非零（4×rc=134 + 2×挂 rc=124）、sweep N=64 3/3 rc=134、pre-fix `--threads=1` 2/2 rc=0、还原后 2/2 rc=0、私有源根 `check-patch-tree` 523 OK。
- 独立注入（撤修复，`cp`+md5）：证据目录 fixed 副本换成 pre-fix（`b852f80c…`）→ **重跑同一脚本 rc=1、7 项 FAIL**，含核心断言 `fixed, default threads: 5/5 rc=0 expected=0 actual=5`；`cp` 还原后 md5 复核 `0b9d0d8780734de5…`。
- 还原回绿：第 3 次 `run.sh` **rc=0**（0 failing checks；该次 mc3 恰 3/3 rc=134）⇒ 注入→FAIL→还原→回绿闭环成立，但**修复在位时 3 次里有 1 次自红**。
- 真实 `libpython3.12`：111 对象（63 个含 `R_DADAO_TLS_*`）修复版默认线程 **3/3 rc=0**，`--threads=1` 输出同 md5 `718fe1208cc3…`（产物 6940176 B，与完成区产物同尺寸）。
- `ninja check-lld`：**rc=0**，3223 tests / 2064 passed / 0 failed / 1159 unsupported。
- 门控：私有源根 `check-patch-tree` rc=0（13 组 523 patches OK）；`check-component-changelog` / `check-tasks` / `check-knowledge-refs` / `check-dirs` / `check-index-blobs` 均 rc=0（手工 `git hash-object` = `6e9018d51…` 与补丁 index 行一致）；共享源根 rc=2（6 problems = 2 条本补丁⑥⑨ + 4 条 chipyard⑥⑨）；master 上 rc=0 / 523 OK；`make check` rc=2（停在 `check-patch-tree`）；`check-milestones-fresh` rc=2（1 项：`m23-userland-004` 台账「待开始」有 worktree）、`check-temp-dirs` rc=2（5 个陈旧目录，无本任务/本次审查产生者）。
- 归属（**我自跑** gdb：共享 pre-fix lld + 64 合成对象）：SIGABRT `double free or corruption (!prev)` 栈 `addReloc<false>(shard=0)`（SyntheticSections.h:504）→ `addSymbolReloc` → `scanTLSSlot` → `DADAO::scanSectionImpl`（`Arch/DADAO.cpp:818`）→ `scanRelocations` 并行 lambda（shard=7）；配合 x86_64、去 TLS 两对照均 rc=0 ⇒ 属本仓补丁，非上游。

**约束核验**：变更仅 3 文件（补丁 / changelog / 任务书），补丁内唯一 `diff --git` = `lld/ELF/Arch/DADAO.cpp`；`series` 100 行未动，无 Makefile / 门控 / manifest / spec / 契约改动，manifest 版本未升；changelog 一条且门控 PASS；全程 `cp`+md5，未用 git 还原，未 commit / push，未改实现；补丁两处与 `SyntheticSections.cpp:1476-1495` 两个 helper 逐字段等价（非抢占 `false/R_ABS/0/symbolicRel`、抢占 `true/R_ADDEND/addend/noneRel`，`relocsVec[shard]` 由 `mergeRels()` 重新分类），注释写明并发约束；主工作树 `git status` 为空（changelog 误改已还原）。

**判决：Needs Revision**

- **F1（阻断·门控退出码）**：`run.sh` 第 1 次 rc=1。`pre-fix + MALLOC_CHECK_=3: 3/3 rc=134` 把期望锁死为「退出码恰为 134」，与任务书「新发现/坑」自述的 134 / 139 / 挂三种表现冲突（我实测混入 rc=139）。改法：该条改为按**崩溃**计 `check "…3/3 crash" 3 "$crashes"`（仍要求 3/3 全崩、不锁信号，与派单口径 rc=134/139/挂一致），改后连跑 ≥2 次 `run.sh` 须 rc=0。
- **F2（阻断·计数）**：完成区「修复前 6/6 rc=134」「mc3 3/3 rc=134」与现场不符（我实测 6/6 非零 = 4×134 + 2×挂；mc3 2/3 rc=134 + 1×139）；按 F1 改后重取现场数并改写。
- **F3（非阻断）**：共享源根 6 problems 中 4 条属 chipyard 分支基线漂移（master rc=0），完成区写成「唯一红 = 本补丁⑥⑨」不准确；`check-milestones-fresh` 现场原因也与完成区所述不同，建议改写。
- **F4（非阻断）**：`default-thread output == serial output` 在两侧都崩、无产物时会空过（两侧 md5 皆空），建议先断言两个 `.so` 存在。
- **F5（非阻断·残留）**：ad-hoc 复现遗留**挂死** `ld.lld`（PID 3735930 + 父 bash 3732650，已 >60 min，用共享 pre-fix lld）与任务临时目录残留；收尾须按精确 PID / 进程组清理，禁 `pkill -f` 通用名。
- 采信未复跑项：工程师原始 `run.sh rc=0` 与「私有树自基线重放仅差 `__pycache__`」两条（前者我的 3 次重跑已覆盖，后者属合并动作前置，不影响本判决）。

#### 第 2 轮 reviewer 验收

**重跑记录（任务工作树、仓库根相对路径；`ulimit -c 0` + `timeout`；判决只认我自己的输出）**
- 证据目录内 `run.sh` 第 1 次（修复在位）：**rc=0**、`== summary: PASS (0 failing checks) ==`；现场 `prefix rc list: 134 134 134 134 124 134`、`prefix-mc3 rc list: 134 134 139`，两条 `6/6 crash`+`6/6 abnormal`、`3/3 crash`+`3/3 abnormal` 全 PASS ⇒ **断言不再锁单一 rc**；F4 的 `byte-compare links rc=0` 与 `both byte-compare outputs exist` 均 PASS；sweep N=32 / N=64 各 3/3。
- 独立注入（撤修复，`cp`+md5 `b852f80c…`）→ 重跑同一脚本：**rc=1、8 项 FAIL**，红因全是崩溃/产物断言而非脚本错误——`fixed, default threads: 5/5 rc=0 actual=5`、`0 abnormal terminations actual=5`、`byte-compare links rc=0 (default/serial) actual=134 0`、`restored 2/2 rc=0 actual=2`，另 4 条为注入本身的元检查（sources differ / binary differs / private tree clean / private patch-tree rc）。
- `cp` 还原（md5 回 `0b9d0d8780734de5…`）→ 第 2 次 `run.sh`：**rc=0、0 failing checks**（`prefix 134 134 134 134 134 134`、`prefix-mc3 134 134 134`、私有源根 523 OK）⇒ 注入→红→还原→回绿闭环成立，修复在位连跑 2 次全绿。
- 完成区数字抽样 2 条对 `epoch/` 原文：pass3 `prefix rc list: 134 134 134 134 134 134`、pass4 `prefix rc list: 134 124 134 134 134 134`；mc3 pass3 `134 134 134`、pass4 `134 139 124` —— 与完成区**逐字一致**；阈值按 pass1–4 现场 N=4 1–2/3、N=8 1–3/3、N=12 2–3/3、N=32/64 3/3，与「N≈32」一致。
- 进程清理：`ps -o pid,pgid,args -p 3735930,3732650` 无输出（rc=1），PGID 3732650 下无残留，任务临时目录已删；kill 时点≈02:15（会话输出「before kill: full listing」仅 2 个本任务进程）；linux 构建 `make … -j32 vmlinux`（PID 1358159，**PGID 1171290 ≠ 3732650**）不受该 kill 影响，其 `vmlinux` 于 02:37 正常产出（DADAO ELF 完整）、进程随后自然退出（02:37 起 `ps -p` 已 not found）；当前他人构建 4 件仍在跑 ⇒ **无误杀**。apport 遗留 core 实测 1.45 GiB（系统 apport core 目录、目录 root 属主须 root 清理），与完成区「1.5 GB」一致。
- 门控（我亲跑）：私有源根 `check-patch-tree` rc=0（523 OK，`run.sh` 每轮执行）；`check-component-changelog` / `check-tasks` / `check-dirs` / `check-knowledge-refs`（写入本记录后复跑）均 rc=0；`ninja check-lld` rc=0（3223 / 2064 passed / 0 failed / 1159 unsupported）；共享源根 rc=2 = **4 problems**（llvm 2 条⑥⑨ + gem5 `se_workload.cc` 2 条⑥⑨），master rc=0 / 523 OK；`check-milestones-fresh` rc=2（`m23-userland-004` 有 worktree 但台账「待开始」，master rc=0）；`check-temp-dirs` rc=2（5 个他任务陈旧目录，无本任务）。与 `epoch/gates/*.log` 逐条一致。

**约束核验**：实现补丁未改（HEAD 仍 `73a0849b5`，补丁 / changelog md5 与第 1 轮一致 `946a766a…` / `f5691ce7…`），任务工作树仅任务书 1 项改动；本轮全程 `cp`+md5，未用 git 还原、未 commit / push、未改实现；第 1 轮记录原样保留（本轮只追加）。

**判决：Accepted**
- F1 ✅ 断言改崩溃计数且不锁单一 rc（我两次绿跑 mc3 分别为 `134 139 124` 混合与 `134 134 134`，均 PASS）；F2 ✅ 完成区数字与 `epoch/` 现场逐字一致；F3 ✅ 共享根 4 problems / gem5 归因与我实测一致（`check-milestones-fresh` 措辞略含糊，属文字不属判据）；F4 ✅ 两条产物断言已加且在注入轮真实 FAIL（`byte-compare links rc=0 actual=134 0`）；F5 ✅ 进程与临时目录已清、无误杀。
- 非阻断备注：① `both byte-compare outputs exist` 会吃到上一轮残留 `.so`（注入轮该项 PASS），但同组 `byte-compare links rc=0` 已封死空过路径，建议后续改为比对前先删旧产物；② `epoch/prefix-n64.*.log` 只存 stderr，该批「3/3 rc=134」的 rc 不在日志内（可由 abort 语义推得）；③ 共享源根 4 problems 待合并动作 replay 后转绿。

#### 提交审计（architect）

- 对账：`git status -uall --short` 3 项（patch / changelog / 任务书）与完成区「修改文件」一致；无 Makefile/门控/manifest 改动，组件 manifest 版本号未升级。
- 补丁核：`scanTLSSlot` 增加 `shard` 参数；两处 helper 替换为 `addReloc</*concurrent=*/true>(..., shard)`，字段与 `SyntheticSections.cpp:1476-1495` 逐字段一致（非抢占 `false/R_ABS/0/symbolicRel`；抢占 `true/R_ADDEND/addend/noneRel`）；注释写明并发约束；未改上游公共代码（补丁仅改新增的 `lld/ELF/Arch/DADAO.cpp`）。
- changelog 一条，`check-component-changelog` PASS（rc=0）。
- 抽核：`check-patch-tree`（私有源根）rc=0（13 组 / 523 patches OK，llvm-project 100 patches）；独立最小复现 N=64 默认线程 5/5 rc=0、`--threads=1` rc=0 且输出 md5 与默认一致（`18f1c31…`）。
- 档位：WIP（reviewer 未验收）。

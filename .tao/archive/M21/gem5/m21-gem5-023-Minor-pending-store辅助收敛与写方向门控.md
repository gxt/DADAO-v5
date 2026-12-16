# m21-gem5-023: Minor pending-store 辅助收敛/SE 写方向门控/field trace retry（ISS-m21-016）

**模块**：gem5
**项目里程碑**：M21
**依赖**：`m21-gem5-019`（同组件串行；019 负责 SE 半主机读方向修复，本件处理其余同源项）
**可并行分片**：否（`sim/gem5/patches/**` 单写者）
**预估**：8–12 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地（私有 gem5 树）

## 背景（ISS-m21-016）

`m21-gem5-010`/`014` 的 FS semihosting pending-store overlay 留有三项：
1. Minor 两套 pending-store 辅助（`overlayPendingStores`/`hasPendingStores`）三队列遍历重复；
2. SE semihosting 写方向当前不可达未门控（若将来可达需正确行为）；
3. FS field trace 激活时写方向 retry 走 `fieldTraceAbort` 丢记录。

与 `ISS-m21-021`（SE 读方向，由 `m21-gem5-019` 修）同源；**019 已同时修掉 SE 写方向未门控项**（写门控去 `FsWorkload` 限制 + `SyscallRetryFault`），本件做收敛/field trace 剩余项并对 SE 写方向回归核验，不重复实现。

## 目标

1. 按 `m21-gem5-019` 落地后的实际实现，收敛重复的 pending-store 辅助为单一路径（保持等价语义；三队列遍历差异写清）。
2. SE 写方向：**019 已补齐并验证**；本件只回归核验其行为/断言不回归，并确保收敛后仍保持一致。
3. FS field trace 激活时写方向 retry：修复 `fieldTraceAbort` 丢记录（保记录且正确 retry）并加定向验证。
4. 不改 ISA/契约语义；不改 `sdd/`；兼容既有 `m21-gem5-010/014/019` 场景。

## 验收

1. 三队列遍历/辅助收敛：diff 显示重复消除、行为等价（定向例覆盖 FS 读/写方向、SE 读/写、field trace 激活）；
2. SE 写方向可达性门控/补齐有明确断言与注入（关闭门控或破坏 retry ⇒ 红；`cp`+md5 还原绿）；
3. 回归：FS 275 Minor、SE 代表集、`m21-gem5-010/014/019` 用例不回退；
4. 门控：私有 gem5 树 `check-patch-tree --source-state gem5` OK、全量 patch-tree 0 problem、`check-gem5-decode`、`check-component-changelog`、`check-index-blobs`、`check-knowledge-refs`、`check-manifests-guard` rc=0；`sdd/` 0 改；未提交/未 push；完成区 ≤30 无运行期路径；`**状态**` 改 `待验收`；第 1 轮自审。
5. 证据固定运行期证据目录 `run.sh`、日志与 `*_EXIT`；独立 oracle 来自 `sdd/spec/`，不从 gem5 生成期望。

## 约束

- 只改 `sim/gem5/patches/**` + `sim/gem5/series` + `sim/gem5/changelog.md` + 任务书；组件补丁私有树重建/导出；不提交/不 push。
- 若 019 的实现改变相关函数名/接口，以 019 合入后基为准并在完成区说明；不重复做 019 已修内容。

## 待裁定

- 无（若发现必须改 gem5 用户可见默认参数/语义，写本段由主会话转用户）。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` 默认段 **91/91 CHECK PASS**（rc=0，239 s）：静态收敛检查 PASS；定向 A/B 矩阵（FS 读/写、SE 读/写，atomic/timing/minor 对应 CPU）退出码与控制台修前/修后逐字节一致；FS Minor `--trace-field` 写方向 retry 探针修前基线 seq 断号（缺 1298/1320）判红、修复后 1345 条记录连续且两个 trap 记录含 `rd8=0` 判绿、除 seq 外逐记录等价；FS 275 镜像 Minor **275/275**、`ld.o_rrii_rd` 176 B；SE libc 代表集 5 例 ×3 CPU 全 pass 且一致；`m21-gem5-021` 信号竞争/信号帧探针三 CPU `c0=10 c1=5`、`landed checks=63`；`m21-gem5-022` IALIGN 探针三 CPU `ialign checks=000000 PASS`。`run.sh --inject` **46/46 CHECK PASS**（rc=0，693 s）：F1 回退 `fieldTraceRetry` ⇒ seq 断号红；F2 关写方向门控 ⇒ FS 写探针 rc=226、SE 写探针 rc=228 均 `CLOBBERED` 红；F3 忽略 `retryPending` ⇒ FS 探针 rc=227 `probe: short read`、SE 探针 rc=228 `CLOBBERED` 红；三段均 `cp`+md5 还原、重建回绿。
**修改文件**：`sim/gem5/patches/src/arch/dadao/{inst.cc,isa.hh}.patch`、`sim/gem5/patches/src/cpu/minor/lsq.cc.patch`（3 份既有补丁更新，`series` 123 行未变）、`sim/gem5/changelog.md`、本任务书；运行期证据目录内 `run.sh`、`trace_check.py`、`trace_compare.py`、`convergence_check.py`、`compare_libc.py`、`probes/` 及基线/日志/`*_EXIT`。
**验收结果**：私有 gem5 树 `check-patch-tree --source-state gem5` OK（content=OK）；全量 patch-tree 0 problem；`check-gem5-decode`、`check-component-changelog`、`check-index-blobs`、`check-knowledge-refs`、`check-manifests-guard` rc=0；`make_patch.py` 二次导出 0 written/123 unchanged；变更集 `sdd/`、`tdd/` 0 改、任务分支无提交/无暂存；主工作树执行 `run.sh` 拒绝 rc=2。
**新发现/坑**：① 原重复点是 `overlayPendingStores`/`hasPendingStores` 各自遍历 store buffer→transfers→requests；收敛为匿名命名空间 `visitPendingStores()`（公共过滤 null/load/skipped/线程 + 三队列 oldest-first），两调用方只保留各自过滤/叠加回调，行为等价。② field trace 丢记录的直接表现是重试指令被 `fieldTraceAbort` 打墓碑并消耗 seq，重执行再取新 seq 造成输出断号；`fieldTraceRetry()` 释放 active/suppress 并回退 `fieldTraceNextSeq`，重执行重新快照且记录保持单条连续。③ 破坏 `retryPending`（F3）时写服务不执行且 PC 前进，探针呈 `short read`（0xE3）而非写覆盖（0xE2），注入判据按实际红态区分。④ 证据脚本基线结果取自改前构建的定向探针输出并保存于证据目录，field trace 基线保留断号文件作改前红对照。
**遗留问题**：无功能遗留；ISS-m21-016 剩余两项（三队列遍历重复、field trace retry 丢记录）已闭合，SE 写方向由 `m21-gem5-019` 修复并在本件回归保持，建议按本证据关闭 ISS-m21-016；**非阻断 finding 处置（记档，不返工）**：② `run.sh` A/B 段未机械断言基线来源（provenance 只留在基线 sim.log 命令行里），建议补一条基线二进制路径断言，防未来基线被同源重建；**后续可派**：`m21-gem5-024`（依赖已合入的 020、同组件串行）在 023 合入后即可派，`m21-gem5-025` 依赖 `m21-testcases-021`、排序在 024 之后串行待派。

## 审阅记录

#### 第 1 轮 engineer 自审

自审方式：逐行审查 3 份补丁、探针/检查器与 `run.sh`；以静态收敛检查、定向 A/B、field trace 基线/修复/注入、回归与门控真实运行取证。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 `fieldTraceRetry` 回退序号是否安全 | ✅已修 | 仅当 `seq+1==nextSeq` 时回退；active 期间无其它 begin 可消耗 seq | F1 注入红/还原绿；默认 trace 连续 |
| F2 重试期间发生信号边界会闭错记录？ | ❌不成立（已核） | `fieldTraceRetry` 在 `execute()` 返回时立即清 active 并回退序号；重执行若被信号先令 `done`，handler 记录正常分配该 seq | 代码审阅 + 021 探针回归绿 |
| F3 两辅助过滤条件差异是否被合并丢失 | ✅保留 | 公共遍历只做三项通用过滤；overlay 的 paddr/cacheMaint/atomic/error/data 过滤留在回调，`hasPendingStores` 全 store 命中 | 定向 FS/SE 读/写四类探针 A/B 一致 |
| F4 收敛静态检查可达 FAIL | ✅已验证 | `convergence_check.py` 断言单 helper、三队列各一次、两调用方无自遍历 | 默认段 CHECK PASS；diff 审阅重复消除 |
| F5 F3 注入红态预期误写为 CLOBBERED | ✅已修 | 按实测改为 `rc=227` + `probe: short read`（服务未执行、PC 已前进） | 重跑 `--inject` 46/46 全 PASS |
| F6 注释与出处规则 | ✅已复查 | 新注释仅契约/不变量/非显然排序约束，无任务号、无辩解型 | 3 补丁逐行审阅 + 任务号门控 |
| F7 证据脚本还原与主树拒绝 | ✅已验证 | 注入段独立 `inj/f*` 目录、`cp`+md5、未用 git 还原；主树 `--gates` 实跑 rc=2 | `--inject` 全 PASS；默认段主树拒绝 CHECK PASS |
| F8 `sdd/`/`tdd/` 与范围边界 | ✅已验证 | 仅改 3 补丁 + changelog + 任务书；`series` 未变 | 门控变更集 CHECK PASS |

#### 第 1 轮 reviewer 验收

**重跑**（仓库根后台串行，日志落运行期日志目录 `<任务号>-reviewer-*.log`；命令 = 运行期证据目录内的 `run.sh` 加参数）：默认段 **91/91 CHECK PASS rc=0（114 s）**、`--inject` **46/46 rc=0（688 s）**、`--gates` **19/19 rc=0（8 s）**，`CHECK FAIL` 计数 0（完成区 91/91、46/46、19/19 全部对上；耗时差异为热缓存）。主工作树执行 `run.sh --gates` 实测 **rc=2**（默认段内 `main worktree refusal` expected=2 actual=2）。注入段红态实据：F1 `TRACE_CHECK FAIL line 1298 seq=1299 expected=1298` → 还原后 `TRACE_CHECK PASS records=1345`；F2 FS rc=226 / SE rc=228 均 `CLOBBERED`；F3 FS rc=227 `probe: short read` / SE rc=228；三段 `cp`+md5 相等且私有树 `git status` 空。

**独立注入**（reviewer 自选，非 engineer 脚本）：私有树 `lsq.cc` 的 `visitPendingStores` 公共过滤改为 `if (request != nullptr) return false;`（跳过全部请求），增量重建后跑同一 `run.sh` 默认段 ⇒ **rc=1、26 项红**（FS 读 rc 0/字节空、FS 写 rc=225 `open failed`、SE 读 rc 0、SE 写 rc=228 `CLOBBERED`、field trace `records=0`、FS 275 仅 53 pass、source-state/patch-tree/make_patch 因树脏同红）；`cp`+md5 还原（`ce1c1493…` 两侧相等、私有树 0 脏）→ 重建 → 同一脚本 **91/91 rc=0 回绿**。全程未改任何交付文件（3 补丁 md5 复核未变）。

**实现核验**：`visitPendingStores` 三队列顺序（store buffer→transfers→requests，oldest first）与公共过滤（null/load/skipped/线程）同旧两函数逐行等价；overlay 的 paddr/cache-maint/atomic/packet-error/data 空过滤全留在回调（`return false`=继续遍历），`hasPendingStores` 首命中即真、短路语义不变；`storeBuffer/transfers/requests` 位于 `lsq.hh` `public:` 段，匿名命名空间自由函数可访问。`lsq.cc.patch` 内 `m21-gem5-020` 的三处 `activatedContexts()` hunk 本次未动，合并语义不受影响。

**fieldTraceRetry**：`fieldTraceBegin` 仅在 `!done` 时 `seq=nextSeq++`，retry 路径必经 `active=true`；跳过 `fieldTraceEnd` ⇒ 不落墓碑、`nextEmit` 不越号；仅 `seq+1==nextSeq` 才回退，避免复用已发号；重执行重新 begin 取回同一号 ⇒ 单条连续记录（实测 1345 条、缺号 0，两个 trap 记录 `rd8=0`，除 seq 外与改前逐记录等价）。`fieldTraceAbort` 仍只用于无架构 frame 路径；与 019/020/021/022 无冲突（021 信号探针 `c0=10 c1=5`/`landed checks=63`、022 IALIGN 三 CPU 实测绿）。

**基线非自比**：A/B 基线 `fs-*/se-*` 的 sim 命令行指向 **`m21-gem5-022` 私有树**（改前构建）；field trace 基线采自改前（缺 1298/1320，脚本 `pre-change baseline RED expected=1 actual=1` 实测成立）。

**输入绑定/门控**：`check-patch-tree --source-state gem5` `content=OK`；全量 **14 patch set / 552 patches OK、0 problem**（完成区未写死数量）；`series` 123 行未变、`make_patch` 0 written/123 unchanged；`check-gem5-decode`、`check-component-changelog`、`check-index-blobs`、`check-knowledge-refs`、`check-manifests-guard` rc=0；`check-task-number-refs` 0 命中。

**边界**：变更集 = 未提交 ∪ `$BASE..HEAD` 恰 5 文件（3 补丁 + changelog + 本任务书），`sdd/`/`tdd/` 0 改、无暂存、无提交、无 upstream、HEAD=基线 `4b3f78a91856d477c8db8671ba66bf4f0aa565e6`；完成区 5 行 ≤30、全文无运行期路径；`**状态**`=待验收；快照前后 `git status` 与交付 md5 逐项对账一致。

**判决：Accepted**。建议按本证据关闭 `ISS-m21-016`（三队列重复已收敛、SE 写方向由 `m21-gem5-019` 修并本件回归保持、field trace retry 保记录，三项均红/绿实证）。`m21-gem5-024`（依赖已合入的 020、同组件串行）在 023 合入后即可派；`m21-gem5-025` 依赖 `m21-testcases-021` 且排序在 024 之后，串行待派。
**非阻断 finding**：① 自审表 F5 行写「`--inject` 38/38」与完成区 46/46 不符（数字笔误，architect 收尾改）；② `run.sh` A/B 段未机械断言基线来源（provenance 只留在基线 sim.log 命令行里），建议补一条基线二进制路径断言，防未来基线被同源重建。

# m20-gem5-025: gem5 timing `DADAO timing data read … did not translate` panic（13 例）

**模块**：gem5
**项目里程碑**：M20
**依赖**：`m20-testcases-068`
**可并行分片**：否
**预估**：4–6 h
**档位**：大改
**状态**：已验证
**执行环境**：本地

## 背景（068 实测）

新 gem5 二进制（含 022/023/024）下，llvm-ts 有 **13 例**在 `gem5-se-timing` 触发同一 panic（atomic 同例 0 例）：

```
src/arch/dadao/inst.cc:494: panic: DADAO timing data read of N B at 0x… did not translate;
the exec cores read memory synchronously (inst.cc |functionalMem|)
```

067 的 12 例中 11 例复现；`pcompress2` 已由 022 修复消失；新增 `JM/lencod`、`CoMD` 2 例。**023 修的是 `completeIfetch` 断言，与本 panic 不同**。

复现例（068 报告）：`Burg`、`ClamAV`、`JM/lencod`、`SIBsim4`、`obsequi`、`SMG2000`、`Fhourstones`、`Fhourstones-3.1`、`18-imp`、`Misc/ffbench`、`Shootout/ary3`、`Shootout/hash`、`CoMD`。

## 范围

1. 定位 `inst.cc:494` 的 timing 数据读「未翻译」路径（多半是跨页/非对齐多字节读或 `functionalMem` 与 `initiateAcc` 的地址翻译不一致）；
2. 判断是实现缺陷（应翻译）还是用例越界（不该发生）；给出 trace/断点证据；
3. 修或给出「为何不可修 + not-applicable 依据」；若修，覆盖 13 例两引擎对照（atomic 必须保持 PASS）。

## 验收

- 13 例在 timing 下 PASS（或明确的能力缺口结论 + 证据 + 建议标注）；
- atomic 同 13 例仍 PASS（不得回归）；
- 证据 `run.sh` 正例 PASS + 注入 FAIL（把修复关掉 ⇒ panic 复现）。

## 约束

不改 `spec/`、契约；组件补丁按 Process-01；日志 `<任务ID>-<purpose>.log`；不提交 git。

## 完成区

**根因**：SE+timing 的数据访问走 `functionalMem()`→`SETranslatingPortProxy`，其 `translateFunctional` 以 `guestAccess=false` 进 `TLB::translate`，跳过 atomic 路径的 `growDown`/`MemState::fixupFault`；对「VMA 已映射、页框未分配」的页（anon mmap / BSS / 栈）首次读翻译失败并触发 `inst.cc:494` panic。gdb（pre-fix 的 Burg）：vaddr `0x1fffd8e58`、page `0x1fffd0000`，`fixupFault()=true`、fixup 前 `pTable->translate=false`、fixup 后 `true`（paddr `0xd8e58`）⇒ 合法惰性页而非越界；最小探针 `mmap(64K)+首读` 在 pre-fix 二进制同址 `0x1ffff0000` 复现同一 panic。
**修改文件**：`components/gem5/patches/src/arch/dadao/inst.cc.patch`（SE timing 分支改 `translateAtomic` guest 语义 + 功能物理访问，失败置 `memFault` 同 atomic，不再 panic；移除不再使用的 include）；本任务书。
**测试结果**：13 例 × atomic/timing 全量重跑（运行期证据目录 `data/` 原始 JSON）。timing：11 PASS、1 与 atomic 同因 BLOCKED（ClamAV `syscall 82 fsync not implemented`）、1 超 6h（obsequi；同 host atomic 17028 s，11 对实测 timing/atomic 中位 1.39（0.75–1.47）⇒ 约 6.6h，刚过 6h 预算）；**13/13 无 `did not translate` panic**。atomic：12 PASS（obsequi 17028 s，068 曾超时→本机通过）、ClamAV 同 068 能力缺口；0 回归。
**验收结果**：运行期证据目录内 `run.sh` → `RESULT: PASS`（13/13 导出无 panic；Burg 两引擎 PASS；注入 rc=134 + panic；`cp`/重建还原回绿）。`DADAO_SOURCE_ROOT=<私有树> check-patch-tree --source-state gem5` → `OK HEAD=832a3de3 count=1 clean=True content=OK`。`make check-knowledge-refs` → PASS。
**新发现/坑**：`check-gem5-decode` 在 master 即红（共享树 `exec/cfx_alloc.inc` stale，主树复现 rc=2），非本任务引入。SE 惰性页首次读是常态（BSS/anon mmap/栈），不是用例越界。节点机对该批负载约为主控机 3× 慢（Fhourstones atomic 15301 vs 5201 s）。
**遗留问题**：obsequi timing 仅因 6h 预算未 PASS（无 panic，建议 ≥8h 复核）；`check-gem5-decode` 基线红需另立 issue；合并侧须 `replay_source.sh gem5` 后重跑 L2。

## 审阅记录

### 第 1 轮 engineer 自审

逐行审查 SE 分支改动、`derive.py`、`run.sh`：`translateAtomic` 与 `AtomicSimpleCPU::readMem` 同源（同 TLB、同惰性分配/权限/guest fault），物理访问仍走 `tc->sendFunctional`（与原代理同一端口），只去掉时间建模；fault 经 `memFault` 返回，与 atomic 分支一致。DADAO 访存 ≤8B 且自然对齐 ⇒ 不跨 64KiB 页，单次翻译足够；LR/SC 的 ACQUIRE/RELEASE 原样透传。防造假：fixed/inject 由私有树重建（非旧二进制），md5 不同；每条断言有可达 FAIL；脚本用 `; rc=$?` 取码，无 `tee`。

| finding | 处置 | 改了什么 | 复验证据 |
| --- | --- | --- | --- |
| obsequi timing 6h 超时是缺陷还是预算？ | ❌不修 | — | 11 对 timing/atomic 中位 1.39（0.75–1.47），17028×1.39≈6.6h>6h；全程无 panic |
| 注入是否空注入（同一二进制）？ | ✅已修 | `run.sh` 增加 fixed/inject md5 不等断言 | fixed `9b3c62d5…` vs inject `9f7b7712…` |
| derive 把 068 的 obsequi timeout 当基准，improvement 判 FAIL | ✅已修 | baseline=timeout 时接受 pass/timeout | `derive.py` → `CHECK OK` |

### 第 1 轮 reviewer 验收（大改/组件；下列命令与输出均为本人执行所得）

**重跑记录**

1. 证据脚本：在任务 worktree 执行运行期证据目录内 `run.sh` → 逐项 `PASS`、末行 `RESULT: PASS`、rc=0（fixed/inject md5 不等；lazy timing rc=0；oob timing rc=139 且 `signal 11 terminates the guest`=1；Burg 两引擎 verdict=pass；derive `CHECK OK`；注入 rc=134+panic=1；还原 rc=0）。
2. 仓库根判据（ISS-left-019）：在主工作树执行同一脚本 → `run.sh: refusing to run in the main worktree`，rc=2。
3. 越界/惰性探针 2 引擎 × 2 二进制（本人 8 次）：fixed：lazy timing=0、atomic=0；oob timing=139、atomic=139（panic 均 0、signal 11 均 1）。inject：lazy timing=134+panic、oob timing=134+panic；lazy atomic=0、oob atomic=139 ⇒ 真实越界两引擎同为 guest SIGSEGV（rc=139），删 panic 未吞越界；修前 timing 两探针 rc=134。
4. 13 例对账：两份原始 JSON 各 13 例（timing 11 pass + ClamAV syscall + obsequi timeout；atomic 12 pass + ClamAV syscall）；运行期 `work/` 下 26 份 `sim.log` 全量 `grep -c 'did not translate'`=0；ClamAV 两引擎 reason=`syscall 82 (fsync) not implemented`；obsequi timing reason=`timeout after 21600s`、sim.log 无 panic、atomic 17030 s pass；derive `n=11 min=0.75 med=1.39 max=1.47`。慢例 SIBsim4 / Fhourstones / Fhourstones-3.1 / JM-lencod / CoMD JSON 均 pass 且 sim.log 0 panic。
5. 自跑 6 例 × 两引擎（Burg、18-imp、SMG2000、hash、ary3、ffbench；固定二进制 md5 `9b3c62d5…`）：timing `total=6 pass=6 fail=0 blocked=0` EXIT=0；atomic 同 EXIT=0；run_seconds（timing/atomic）= 3.32/3.17、493.75/338.88、684.17/489.75、1655.2/1197.6、1842.41/1350.84、2121.36/1634.69，timing 全部不高于 engineer 批次（3.47/518.05/700.75/1698.61/1884.32/2264.71）；本次 work 下 `grep -c 'did not translate'`=0。
6. atomic 不回归：Burg、18-imp、SMG2000 atomic pass（含在第 5 条）。
7. 独立注入（reviewer 自建临时副本，未改任务分支任何文件）：`cp` 预修复 `inst.cc`（md5 `fbbfee06…`）→ scons rc=0 → lazy timing rc=134+panic、oob timing rc=134+panic；`cp -p` 还原（md5 `f9bf2587…` 与备份相等）→ scons rc=0 → lazy timing rc=0、oob timing 139+signal 11、lazy atomic rc=0；同一自建二进制跑 Burg 两引擎均 pass（0 panic）。
8. 门控：`DADAO_SOURCE_ROOT=<私有树>/source python3 tools/infra/check_patch_tree.py --source-state gem5` → `OK HEAD=832a3de35650 count=1 clean=True expected=1 content=OK` rc=0；`make check-component-changelog` rc=0 `PASS`；主树 `git status --porcelain -uall` 空，分支改动仍仅任务书 + `inst.cc.patch`（与开工快照逐行一致），`spec/`、`.tao/contracts/` 未动；`make check-knowledge-refs` rc=0 `PASS`（本记录写入后重跑）。
9. `check-gem5-decode` 澄清：`tools/gem5/check_decode.py` 主树与私有树均 rc=0（`positive 263/263, negative 391/391, legality 30/30, legacy 2/2, failures 0`）；`make check-gem5-decode` 主树 rc=2，来自 `gen_decode_table --check` 报 `stale: src/arch/dadao/exec/cfx_alloc.inc`（共享树与私有树该文件 md5 相同、分支未改它）⇒ 工程师「master 即红 rc=2」属实、非本任务引入。

**特别判断**

- 性能/时序语义：timing 下数据访问**本就是功能访问**（`functionalMem()`），改前改后都不造 packet、不进时序队列（`PortProxy::readBlobPhys`→`sendFunctional`）；`translateAtomic` 只换翻译入口（`TLB::translate(…, guestAccess=true)`，与 `AtomicSimpleCPU::readMem` 同源）。差异仅 guest 语义（权限 / growDown / 惰性 fixup），**不会把 timing 洗成 atomic**；ld/st 仍由 wuming 周期模型记账（m16-gem5-006 口径不变），每访问多一次权限/fixup 检查，开销可忽略（第 5 条实测无劣化）。
- 覆盖面：改动只在 SE 分支；FS 走 `functionalFsAccess` 未动（含 `--caches` 时经 CPU 数据口 `sendAtomic` 的缓存路径），024 的 `physProxy` 与 semihosting `PortProxy` 未动；被删 include 在 `inst.cc` 已无使用（自建二进制 rc=0）。

**发现（不阻断，交 architect）**

- `root-cause/README.md` 记 fixed `inst.cc` md5 `59c4aa1d…`，与当前补丁/私有树的 `f9bf2587…` 不符（补丁 12:03 改写、fixed 二进制 11:47 构建）。我比对两版 `inst.o` 反汇编：15302 行仅 34 行不同且全是 `__LINE__` 立即数 +1 ⇒ 该次改写只增 1 行注释、可执行逻辑字节等价，结论不受影响；README 的 md5 需订正。
- 分支 `make check-index-blobs` rc=2（`configs/dadao/se.py.patch` index 失配）：该文件分支未改、与分叉点相同，根因是分支落后 master 17 提交、缺 `4e3ec4797` 的 index 重算；master 上 rc=0 ⇒ 合入后转绿，非本任务引入。
- 分支完整 `check-patch-tree` rc=2（⑨/⑥ 各 1 条）：均为「补丁改动未提交 + 共享树尚未 replay」的合入侧状态（master rc=0），与完成区遗留「合并侧须 replay 后重跑 L2」一致。

**判决**：Accepted

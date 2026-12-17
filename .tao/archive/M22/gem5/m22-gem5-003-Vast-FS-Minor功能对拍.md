# m22-gem5-003: Vast FS Minor 功能对拍（PTW/写在途/两阶段）

**模块**：gem5
**项目里程碑**：M22
**依赖**：`m22-gem5-002`（已验证：Vast FS Minor 类/配置/冒烟）
**可并行分片**：否（`sim/gem5` 单写者）
**预估**：16–24 h
**档位**：大改（模型 + 对拍，复核 ≤60 min）
**状态**：已验证
**派发条件**：`m22-gem5-002` 已验证

## 背景

- Vast×Minor 与 Tiny×Minor 的差别不在流水线，而在：`DadaoNodeMMU` 的 `translateTiming`/PTW、PA RAM、`node_cfx` 的 DMA/时间/中断、以及 `--caches` 下 cfx5 维护。
- Minor 的 LSQ 要真实的 `initiateAcc`/`completeAcc`：`ld/st` 与 `ldm/stm` 宏操作各微操作都要发请求；DADAO 的 `execute()` 是一次函数读内存，Tiny 侧已用两阶段/微操作改造（`m21-gem5-001/002`），Vast 需要同口径。
- 已知风险：store 在途时 semihosting 读参数块（`SYS_EXIT` code 掩码）、cfx_pmem DMA 与 D-cache 一致性、`escape`/同步异常帧、PTW 走查期间 cache 端口争用。

## 目标

1. 功能对拍：同一 ELF 在 **Vast FS Minor ↔ Vast FS Atomic ↔ QEMU（`-M kaiwu-vast`）** 上跑 `tdd/arch` 的 cfx4/5/0/2/15/32/62/63 代表集与 Vast `tdd/inst` 代表集；比签名/退出码，Minor 与 Atomic/QEMU 一致（golden 最终仍以 RTL 为准）。
2. 修复 Minor 暴露的 Vast 专项差异：
   - `DadaoNodeMMU` 的 `translateTiming`/PTW 在 Minor 下的两阶段路径；
   - `ldm/stm` 宏操作与单元素访存的两阶段；
   - store 在途可见性（semihosting `SYS_EXIT`/`SYS_WRITE` 参数块）；
   - `--caches` 下 cfx5 维护命令作用于 tag；`cfx_pmem` DMA 不 snoop（软件 clean/invalidate 口径）。
3. 登记 KNOWN-DIFF（只登记有根因的差异，不静默跳过）；不得用 Atomic 的结果反推 RTL。
4. 可达 FAIL ≥1 路：把两阶段改回 functional（或 store 不 drain）⇒ 对拍用例红；恢复后绿（`cp`+md5）。
5. 门控：gem5 补丁集/门控 rc=0；不提交 git。

## 验收（逐条贴真实 rc/输出）

1. 对拍矩阵：每 cfx/inst 用例在三平台的签名/退出码；Minor 与 Atomic/QEMU 不一致项逐条给根因与处置。
2. 修复点：`translateTiming`/PTW、两阶段、store 可见性、cfx 维护/DMA 的具体代码位置。
3. KNOWN-DIFF 清单：用例、平台、根因、是否影响 M22 结论。
4. 可达 FAIL（见目标 4），注入/还原 `cp`+md5。
5. 不回归：Tiny FS Minor 代表集、Vast Atomic、Tiny Atomic 不变。
6. 门控 rc=0；完成区 ≤30 行；不写运行期路径。

## 约束

- 独立 `git worktree`（分支 = 任务号）；gem5 用 `private_source.sh gem5 m22-gem5-003`；补丁只 `make_patch`。
- 不改 ISA/ABI/spec/contracts；不改 RTL；Minor 只作结构参考，不承诺逐拍一致（`ADR-0068` D7）。
- 代码/注释不新增任务号；完成区不写运行期路径。

## 待裁定

- `cfx_pmem` DMA 在 gem5 下是否要模拟与 D-cache 的时序/一致性，还是保持「软件维护」的功能口径；默认保持功能口径并在文档写明。
- `escape`/异步进入在 Minor 的投递点（D3 首期不迁）是否影响 Vast 用例；由对拍结果决定。

## 完成区

**测试结果**：运行期证据目录内 `run.sh`：默认段 21/21 PASS（rc=0）；`--inject` 段 10/10 PASS（rc=0）。arch 代表集（cfx 0/2/3/4/5/15/32/62/63，hmon/smon/umon 共 28 个 case-mode）在 QEMU / Vast FS Atomic / Vast FS Minor 三平台逐槽签名与退出码一致 27 项；`arch-hart-004`（Minor 异步投递点）登记 KNOWN-DIFF。Vast `tdd/inst` 代表集 50 镜像三平台 rc+签名逐字节一致（12 个镜像的三平台 guest rc 同非零，属 Vast 共用差异，非 Minor 分歧）。Tiny FS Minor/Atomic 各 304 checks / 64 records PASS；gem5 增量构建 rc=0。
**修改文件**：`sim/gem5/patches/src/arch/dadao/{inst.cc,isa.hh,node_cfx.cc,node_tlb.cc}.patch`、`sim/gem5/patches/src/cpu/minor/lsq.hh.patch`、`sim/gem5/README.md`、`sim/gem5/changelog.md`、本任务书；证据脚本与 wrapper 在运行期证据目录。
**验收结果**：可达 FAIL：G1 关闭 Minor pending-store overlay ⇒ Vast inst 签名 0 B；G2 关闭 `cfx_cache` store-drain retry ⇒ `arch-cache-001` Minor rc=1。两次 `cp`+md5 还原并重建后分别 176 B / rc=0 回绿（md5 `91ffe721…`、`7a5de0cb…`；私有树 clean）。门控全 rc=0：`check-patch-tree`（gem5 120 patch、13 套 546 patches OK、0 problem）、`--source-state`（gem5 clean/OK）、`check-component-changelog`、`check-index-blobs`、`check-dirs`、`check-no-residue`、`check-knowledge-refs`、`check-tasks`。
**新发现/坑**：① Minor 的 PTE 读须叠加 LSQ 已执行未写回 store（软件写 PTE 后立即访存）；② 非 PA RAM（cfx SRAM/BootROM）两阶段访问须 `UNCACHEABLE`，否则 hmon boot 写 PMEM SRAM 停在 D cache，cfx_pmem functional DMA 读到空页表，PTW 全程 PTWFAULT；③ cfx5 `clean` 的 `CleanSharedReq` 会把私有 L1 行降 Shared，随后 store 触发 `UpgradeReq`，SimpleMemory panic（clean 后恢复 WritableBit）；④ cfx5 维护命令在 Minor 有未排空 store 时用 `SyscallRetryFault` 重执行，否则 invalidate 被随后 store 重新弄脏；⑤ Minor 的 DcachePort 缺 `recvAtomicSnoop`，原子维护/PTE 写引发 dirty victim 回写时 panic；⑥ `run_arch --cache-model on` 未传给无 modes.yaml 显式 cache_model 的 driver（`ctx` 无该字段），本任务三平台同口径不影响结论，建议后续修；⑦ Vast inst 需链到 `0x10_0000` 且 Vast hmon resume 走 `cg5 rc3`，与 Tiny 的 data-page 返回槽不同，证据只跑 chain（跳过 fault chain）。
**遗留问题**：`arch-hart-004` 的 Minor 异步投递点属 `ADR-0068` D3 首期不迁，KNOWN-DIFF；Vast inst 12 个三平台同非零 rc 的镜像根因未逐一诊断（Tiny 通过、Vast 三引擎一致，不构成本任务 Minor 分歧）；`run_arch` 的 cache-model 传递缺陷建议另立任务；Vast inst 的 Vast 链接/chain-only wrapper 仅在证据目录，未入库为工具。

## 审阅记录

#### 第 1 轮 engineer 自审

审查方式：逐行审查 5 份补丁改动 + 证据脚本，并以默认/注入两段真跑、私有树重建、门控重跑取证。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| PTE 读在 Minor 两阶段下看不到 LSQ 已执行 store | ✅已修 | `node_tlb.cc` 的 `readPte` 叠加 `MinorCPU::overlayExecutedStores` | `arch-ptw-002/003/005/007/011/013/016/022/023` 全 PASS |
| 非 PA RAM 两阶段访问经 L1 tag，cfx_pmem DMA 读不到 hmon 写的 PMEM SRAM | ✅已修 | `initiateElement` 先功能翻译，`ISA::cacheablePaddr` 判非 RAM ⇒ `Request::UNCACHEABLE` | Vast inst 50/50 三平台一致；`arch-pmem-001/003` PASS |
| cfx5 `clean` 把私有 L1 行降 Shared，后续 store 触发 `UpgradeReq` 使 SimpleMemory panic | ✅已修 | `cacheMaintainLine` 增 `tags/keepWritable`，clean 后恢复 `WritableBit` | `arch-cache-001/002/003` 全 PASS（修前 rc=125/签名错） |
| cfx5 维护命令早于 Minor 未排空 store，invalidate 被随后 store 重新弄脏 | ✅已修 | `inst.cc` 的 `cfx2rc cfx_cache` ctrl 在 `hasPendingStores` 时返回 `SyscallRetryFault` | `arch-cache-001` PASS；G2 注入 rc=1、还原后 rc=0 |
| Minor 的 DcachePort 缺 `recvAtomicSnoop`，dirty victim 回写 snoop 触发 panic | ✅已修 | `lsq.hh` 的 `DcachePort` 增 `recvAtomicSnoop`（转 `recvTimingSnoopReq`，返回 0） | `arch-umon-011`（三模式）、`arch-cache-*` PASS；修前 rc=125 |
| `cacheablePaddr` 的 `paddr-base` 无符号下溢/边界 | ✅已修 | 先判 `paddr >= base`，再判范围与 `bytes` 尾部 | 构建 rc=0；50 镜像 + 28 arch case-mode 无越界 panic |
| `initiateElement` 的功能翻译会额外填 TLB/A-D | ❌不修 | 保留功能翻译探针（不改真实访问的走查语义） | 28 arch case-mode / 50 inst 逐槽签名未变 |
| Vast inst 只跑 chain、跳过 fault chain | ✅已披露 | 证据 wrapper 只在运行期目录，不入库；完成区/README 写明 Vast hmon resume 与 Tiny 不同 | `tdd/inst` 50 镜像三平台一致；arch 用例覆盖异常帧 |
| `arch-hart-004` Minor 与 Atomic/QEMU 不一致 | ⏸延后 | 不改异步投递点（`ADR-0068` D3 首期不迁） | 登记 KNOWN-DIFF；Atomic/QEMU PASS，Minor rc=1 |

补充：`run_arch --cache-model on` 的 driver 传递缺陷经源码核对（`ctx` 无 `cache_model`），本任务三平台同口径，不改变对拍结论，已记遗留。

#### 第 1 轮 reviewer 验收

**重跑记录（均为 reviewer 本人执行，原样输出/退出码；证据 = 仓库根执行运行期证据目录内的 `run.sh`）**

1. 默认段：`RESULT: PASS (21 checks, phase=default)`，`RC=0`；arch 三组 `21/2/5 cases, 0 failure(s), 1 known-diff(s)`；inst `vast inst parity: 50 images, 0 mismatch(es), 12 image(s) with a non-zero guest exit identical on all engines`；Tiny 双侧 `PASS (304 checks, 64 records)`；8 门控 rc=0（`13 patch set(s), 546 patches OK`、`gem5: 120 patch(es)`、`--source-state gem5: OK HEAD=652b725201d0 count=1 clean=True content=OK`）。本轮重跑后 111 个 `run.json`、83 个 `signature.bin` mtime 全部落在本轮（无上轮残留掩盖失败）。
2. `--inject` 段：`RESULT: PASS (10 checks, phase=--inject)`，`RC=0`；G1 注入 `rc=0:0B` → 还原 md5 `91ffe72100fb389e95bd6225d0a9da89` → `rc=0:176B`；G2 注入 `arch-cache-001` `rc=1` → 还原 md5 `7a5de0cbca5dc77534bbc95d46928770` → `rc=0`；私有源树 `0 files`。注入段 phase 目录与默认段分离。
3. 独立注入 A（reviewer 自写，非 engineer 脚本）：`node_tlb.cc` 关 PTE pending-store overlay ⇒ `arch-ptw-002`/`arch-ptw-007` 由 `rc=0` → `rc=1`；`cp`+md5 `b4af126350508ff1bbddb5bfd7626314` 还原、重建 `rc=0` ⇒ 两例回 `rc=0`；私有树 `0 files`。
4. 独立注入 B：`node_cfx.cc` 关 `keepWritable` ⇒ `arch-cache-001` `rc=0` → `rc=1`；`cp`+md5 `f43547d32ee59a85302c3cef1d6fa295` 还原、重建 ⇒ 回 `rc=0`；同注入下 `arch-cache-002/003` 仍 `rc=0`（见 F3）。
5. 另跑门控：`check-manifests-guard` rc=0（`清单 10；受检目录 10；文件 87；sha256 36`）、`check-dirs`/`check-no-residue`/`check-knowledge-refs` rc=0；`check_task_number_refs` `PASS (0 hits under the scan roots)`（扫描根含 `sim`）。
6. 对账：变更集 = 8 文件，与完成区「修改文件」逐项一致；分支 0 commit（`BASE=2aa0c5aa8` = HEAD，未提交）；无 `sdd/`、`hdl/` 改动；新增行无任务号/ISS 引用。

**约束核验**

- 对拍 27/28 ✓（hmon 21 + smon 2 + umon 5 = 28 case-mode，逐槽签名与退出码一致）。`arch-hart-004`：Minor `rc=1`、无 signature，Atomic/QEMU `rc=0`/200 B；Minor run.log 无 panic/abort，capture 槽全未写 ⇒ 异步进入未发生；与 `ADR-0068` D3「首期不迁投递点、Vast/异步后置」一致（用例把进入点钉在 `sc`，Minor `commitInst` 对 memref 走 `executeMemRefInst` 不调 `execute()`，而 `nodeDeliverAsync` 只在 `execute()` 内）。KNOWN-DIFF 已在 4 处登记：证据脚本 `--known-diff`+reason、README、changelog、任务书遗留问题。
- inst 50/50 三平台 rc+签名一致 ✓；12 个非零 rc 三平台同值（7/6/7/33/35/28/17/22/31/24/7/4）且均 0 B，根因未诊断、任务书已如实登记 ✓。
- 5 个修复点逐条对 `contract-cache`（CACHE-20/22/24/30）、`contract-tlb` 与 Vast 内存图（RAM `[0,0x4000_0000)`，cfx SRAM/BootROM 均在其外）一致；改动只在 `sim/gem5/**`，不改 RTL、不改 `sdd/` ✓。
- 可达 FAIL ✓（G1/G2 + 独立注入 A/B，四路均红→绿）；回归 ✓（Tiny 304/64 双侧、Vast Atomic 代表集全 PASS、gem5 构建 rc=0、两段 rc=0）；门控/纪律 ✓（9 门控 rc=0、未提交、改动集与完成区一致、无任务号）。
- 合并风险：分支落后 master 7 个 commit（master `6c6b8a9e9`），与本任务 8 文件**零重叠**（`comm -12` 为空；master 侧 `sim/gem5/**`、本任务书、`tdd/arch/run_arch.py` 均未变）；squash 前须先 rebase，改动未提交故无冲突面。

**非阻断 finding（交 architect 收尾处理）**

- F1 `arch-hart-004` 根因机制未在记录中钉死：现场 slot07=`0x0123456789abcdef`、slot08=`1`、slot09+ 未写，单由「投递点未迁」不能完全解释；建议补一次 debug trace 定案，并在 `tdd/arch/expected-divergences.yaml`（三方差异登记真源）补 DIV 条目。
- F2 12/50 镜像三平台 rc≠0 且 0 B ⇒ 这 12 例的断言面实际未跑到；现仅登记「未诊断」，建议按 fault-chain/机器差异逐例诊断。
- F3 自审表把 `arch-cache-001/002/003` 并列归到 `keepWritable` 行（「修前 rc=125」）不精确：单独关 `keepWritable` 只红 `arch-cache-001`（实测 rc=1，非 125），002/003 仍 rc=0。
- F4 `run.sh` 鲁棒性：默认段不清理 arch 结果树（本轮 111 个 `run.json` 全新写、未踩到，但残留可掩盖失败）；G2 的红结果被同目录绿跑覆盖，红证据只留在 stdout。
- F5 `arch_compare.py --known-diff` 对命中 case 不论差异形态一律转 KNOWN-DIFF（本例合理，换类差异也会被吞）。

**判决：Accepted**

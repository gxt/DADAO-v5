# m22-gem5-003: Vast FS Minor 功能对拍（PTW/写在途/两阶段）

**模块**：gem5
**项目里程碑**：M22
**依赖**：`m22-gem5-002`（Vast FS Minor 类/配置/冒烟）
**可并行分片**：否（`sim/gem5` 单写者）
**预估**：16–24 h
**档位**：大改（模型 + 对拍，复核 ≤60 min）
**状态**：待开始
**派发条件**：`m22-gem5-002` Accepted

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

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

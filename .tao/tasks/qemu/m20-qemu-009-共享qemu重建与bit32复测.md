# m20-qemu-009: 共享 qemu-system-dadao 重建与 async src_pending bit32（PMEM_DMA）运行时复测

**模块**：qemu
**项目里程碑**：M20
**依赖**：`m20-chipyard-018`（ISS-m20-450 静态修复已落地：bootrom `hmon_vast.S` 与 `node_probe_prelude` 在 DMA 完成后写 `cfx_pmem cg16 rc18` 清 bit0）
**可并行分片**：否（qemu 单写者；共享 `.work/build/qemu` 由本件 gate-locked 目标独占重建，禁与其它 qemu 构建并行）
**预估**：1–2 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地（主控机共享 `.work/source/qemu` + 共享构建树；`make build-qemu` gate-locked、`JOBS=32`）

## 背景

`ISS-m20-720`（P3，`m20-chipyard-018` 发现）：主控机共享 `.work/build/qemu/qemu-system-dadao`（2026-12-03 21:12）与当前 `.work/source/qemu` 源树不一致——源里 `dadao_pmem_dma_complete` 置 `env->pmem_dma_pending`、`cg16 rc17` 读回该字段（`helper.c:2561/2744`），但同一二进制上自建 DMA 完成后读 `cg16 rc17` 返回 0、`cg16 rc16/rc17` 读数像串到别的寄存器；`tests/arch/pmem` 的 ack 槽仍全绿（写路径/部分读路径可用）。由此，`ISS-m20-450` 的 async `src_pending`（`cfx_hart cg15 rc5`）bit32（`DADAO_ASYNC_SRC_PMEM = 1ULL<<DADAO_CFXHA_PMEM`）运行时探针无法可信复测。

`ISS-m20-450` 已由 018 落地**静态修复**（部分关闭）：定位为改前 bootrom 只 `cfx2rd cg15 rc4` 轮询、未 W1C ack 源 pending；`hmon_vast.S` 与 `node_probe_prelude` 在 DMA 完成后写 `cfx_pmem cg16 rc18` 清 bit0（W1C，ADR-0064 D3；QEMU 侧 `helper.c:2763` `pmem_dma_pending &= ~(val & DADAO_PMEM_DMA_EVENT)`）。运行时 bit32 复测转本件。

## 目标

1. **重建共享 qemu**：`make build-qemu`（gate-locked、`JOBS=32`）重建 `.work/build/qemu/qemu-system-dadao`；记录产物 md5 与构建提交（`.work/source/qemu` 的 git HEAD 相对 manifest base）。若源树与 manifest base 不一致，先按 `tools/infra/replay_source.sh qemu` 复位再 build（判据 `check-patch-tree` qemu 段 0 problem）。确认 `-d cpu` 解码面可用（QEMU 日志/反汇编不报错）。
2. **复跑 450 bit32 探针**：在 qemu-system `kaiwu-vast`（bootrom step5，hmon 载体）自建一次 PMEM DMA，读 `src_pending`（`cfx_hart cg15 rc5`）bit32 → 写 `cfx_pmem cg16 rc18`（W1C ack）→ 再读 `src_pending`，确认 ack 后 bit32 清 0；并核 `cg16 rc16`（mask）/`rc17`（pending）与 `src_pending` bit32 联动（rc17 置 1 ⇒ src_pending bit32 置 1；W1C 后两者归 0）。
3. **若仍残留 bit32**：按现象定位（qemu 侧模型 vs RTL vs 载体 bootrom/prelude）并修/登记 KNOWN-RED；需语义裁定则写「待裁定」，不自行改契约。
4. **核 018 静态修复与运行时一致**：bootrom `hmon_vast.S`/`node_probe_prelude` 的 W1C ack（`cfx_pmem cg16 rc18`）与 qemu 模型 ack 语义一致，运行时可观测 bit32 清除。

## 验收

1. 重建后 450 探针 **PASS**：ack 后 `src_pending` bit32 = 0；`cg16 rc17`（pending）ack 前 1 / ack 后 0；`cg16 rc16`（mask）读回 `DADAO_PMEM_DMA_EVENT`（bit0）。
2. **注入**（去掉/不执行 ack，即不写 `cfx_pmem cg16 rc18`）⇒ 探针读到 bit32 残留 ⇒ 红；`cp`+md5 还原 ⇒ 绿（两条断言均有可达 FAIL 路径）。
3. **门控 rc=0**：`make check-qemu-forms`、`python3 tools/qemu/check_qemu_trans.py --strict`、`make check-arch-smoke`；`make check-patch-tree` qemu 段 0 problem（全仓 480/0 口径）。
4. **关闭 `ISS-m20-720`**（`closed_in: M20`、`resolved_by: m20-qemu-009`）；在 `ISS-m20-450` 条目追加「运行时复测通过」，并写清 450 最终口径（保持 closed-部分 或升级为完全关闭）。

## 约束

- 独立 worktree（分支 `m20-qemu-009`）；`.work`/`.dadao` 为主工作树软链（ISS-389）；worktree 缺 `.cache` 时先软链到主工作树。
- 重建用 gate-locked 目标 `build-qemu`、`JOBS=32`；禁手工 `cp` 进制安装根；禁 `pkill -f`，按进程组收尾。
- 若定位出 qemu 侧缺陷需改源：私有树 `private_source.sh qemu m20-qemu-009` → 改 → `make_patch` 导出（`--source-state` OK）；不改 spec/契约/其它引擎/RTL，不改 gem5/linux/chipyard。
- 证据脚本 = 运行期证据目录内 `run.sh`；完成区 ≤30 行；日志命名 `<TASK-ID>-<purpose>.log`；不提交 git（issue 台账更新由主会话收尾按完成区结论执行）。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

### 第 1 轮 engineer 自审

（待 engineer 填写）

### 第 1 轮 reviewer 验收

（待 reviewer 填写）

# m20-qemu-009: 共享 qemu-system-dadao 重建与 async src_pending bit32（PMEM_DMA）运行时复测

**模块**：qemu
**项目里程碑**：M20
**依赖**：`m20-chipyard-018`（ISS-m20-450 静态修复已落地：bootrom `hmon_vast.S` 与 `node_probe_prelude` 在 DMA 完成后写 `cfx_pmem cg16 rc18` 清 bit0）
**可并行分片**：否（qemu 单写者；共享 `.work/build/qemu` 由本件 gate-locked 目标独占重建，禁与其它 qemu 构建并行）
**预估**：1–2 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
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

**测试结果**：运行期证据 `run.sh` **38 项全 PASS / 0 failure**（rc=0）：`make build-qemu` PASS；26 槽自建 DMA 探针 PASS（ack 前 `cfx_pmem cg16 rc17`=1、`cfx_hart cg15 rc5` bit32=`0x1_0000_0000`；`cg16 rc18` W1C 后两者=0；`rc16` mask=1；两次 DMA 均可重触发）；`-d cpu` 约 7.5 万行（现场值，抖动）可读、无 disas 报错；bootrom-无-ack 注入 ⇒ 入口 pending=1 / bit32 置位（复现 ISS-450）红；probe-无-ack 注入 ⇒ ack 后 bit32 残留红；`cp`+md5 还原两次回绿。
**修改文件**：`tools/testcases/arch/run_m5_e2e.py`（旁路修复：`-d cpu` 补 `-dfilter`，见下）；`.tao/knowledge/issues-m20.yaml`；`manifests/issues-counts.lock.toml`；本任务书。qemu 无源码改动（二进制按源重建）。
**验收结果**：源树 `check_patch_tree --source-state qemu` OK（HEAD `ca7e55a`）；强制重编译 `target/dadao/helper.c`+重链后 `qemu-system-dadao` md5 前后同为 `8fb1d5bbd937e459c44f777f417bfa60`（`m20-qemu-009-build-qemu-rebuild.log`），即旧二进制本已与源一致、ISS-720 的「源/二进制不一致」不成立；`install-host` rc=0 且安装根与构建树 `cmp` 相等。门控：`check-qemu-forms` rc=0、`check_qemu_trans --strict` 263/263 rc=0、`check-arch-smoke` rc=0、`check-patch-tree` 480/0 rc=0、`check_issues` rc=0（m20 `open=5/closed=143`）。
**复核**：第 1 轮 Accepted（2026-12-04；38/0、独立注入删 `-dfilter` ⇒ 10 项红/还原绿、重编后 md5 `8fb1d5bb…` 不变）
**新发现/坑**：① ISS-720 的「cg16 读数串位」不可复现；真正入口残留 = bootrom step5 未 W1C ack（018 静态修复已补），用「hmon 无-ack 副本 + 隔离 bootrom」在运行时可精确复现/恢复，qemu 模型本身符合 contract-see/ADR-0064 D3。② `make build-qemu` 在源未变时是空操作（仅 qemu-version.h），不能证明二进制==源；须 touch 目标源文件强制重编译。③ `m20-infra-033` 的 ISS-465 守卫（`-d cpu` 必须带 `-dfilter`）未同步 `run_m5_e2e.py`，使 `check-arch-smoke` 在本基线红 10 条（`arch-umon-001..010`）；已在该文件补 `-dfilter`（reset/bootrom + ENTRY 窗口）后 12/12 PASS。④ 首次误把台账写入主工作树，已用 worktree 原文件 `cp` 还原并 md5 对账（主树该文件 `git status` 干净）。
**遗留问题**：本任务范围无。台账 720/450 已按验收口径更新（由本件提交）；`run_m5_e2e.py` 的 `-dfilter` 属越界旁路修复，经注入证明确为 ISS-465 守卫硬要求（不加则 `check-arch-smoke` 必红 10 条），无需单列 issue，已披露。分支基于 `a5ba593c2`；收尾时 master 已前进至 `47fcd24b4`（9 个提交：`m19-spec-007`/`m20-integ-014`/`m20-infra-035`/`m19-testcases-016`/`m19-fpga-011` 与上板套件任务等，含 `issues-m20.yaml` ISS-554 裁定B注、spec/contracts/docs 改动，未触碰 `components/`/`manifests/` 组件清单）；`git merge master` 因本树未提交 `issues-m20.yaml` 被拒，按「同步未触碰组件」路径核：这些提交无一触碰组件源树，无需 `git archive` 同步；唯一重叠 `issues-m20.yaml`（本件 ISS-450/720 与 master ISS-554 注）落在不同区域，squash 三方合并自动保留双方。

## 审阅记录

### 第 1 轮 engineer 自审

逐行复核 `run_m5_e2e.py` 的 `-dfilter` 构造（`PROFILE["bootrom_size"]`/`PROFILE.entry` 实测进 cmdline：`0xffffffff0000+0x10000,0x100000+0x20000`）、`check_probe.py` 的 26 槽 oracle（均由 contract-see/spec/DADAO-12 位义派生，未从观测反推）、`run.sh` 两条注入的可达 FAIL/还原路径、台账 720/450 与计数锁。发现与处置：

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| `make build-qemu` 空操作，不能证明二进制==源 | ✅已修 | touch `target/dadao/helper.c` 后重编译+重链 | md5 前后同 `8fb1d5bb…`；`build-qemu-rebuild.log`；探针 PASS |
| ISS-720 把入口残留归因于二进制/源不一致 | ✅已修（结论订正） | 无 qemu 源码改动；以 bootrom-无-ack 注入定位到载体 | 无-ack bootrom ⇒ 入口 bit32 置位；正常 bootrom ⇒ 0 |
| `check-arch-smoke` 基线红（ISS-465 守卫） | ✅已修 | `run_m5_e2e.py` 的 `-d cpu` 加 `-dfilter`（reset+body 窗口） | 该门控 12/12 PASS、rc=0；单例 `m5_perm_reserved_illi` PASS |
| 探针 `and.o rd9, rd9, 1` 非法立即数 | ✅已修 | 先 `set.rd rd10,1` 再寄存器 `and.o` | `llvm-mc` rc=0、26 槽 PASS |
| 台账一度写到主工作树同名文件 | ✅已修 | worktree 原文件 `cp` 回主树 + md5 对账 | 两树 md5 相等；主树该文件 `git status` 干净 |

**判决**：可交付「待验收」。


### 第 1 轮 reviewer 验收

**重跑记录**（命令一律仓库根、相对路径；证据脚本 = 运行期证据目录内 `run.sh`；运行期路径按红线不落盘）
1. 主工作树执行 `run.sh` ⇒ `run.sh: refusing to run in the main worktree (…)`、rc=2（ISS-left-019 仓库根判据生效，非恒真）。
2. 重跑 #1 基线：`run.sh: 38 check(s), 0 failure(s)`、`BASELINE_EXIT=0`；`binary: 8fb1d5bbd937e459c44f777f417bfa60`；`install-root-synced PASS rc=0`（`cmp` 构建树/安装根 rc=0）；探针 `probe-baseline PASS`：`cg16 rc16 mask=0x1`、入口 `rc17=0`/`bit32=0`、dma1/dma2 `rc17` ack 前 1→后 0、`bit32` ack 前 `0x100000000`→后 0、两轮 DMA 均重触发；`dcpu-decode-face PASS lines=75198`，`grep -c disas` = 0（rc=1）。
3. **独立注入**（reviewer 删 `tools/testcases/arch/run_m5_e2e.py` 的 `"-dfilter", dfilter,` 一行，`cp`+md5 `5eac97154e6129ad516f6fe466a4cb55` 备份）⇒ 重跑 #2：`CHECK gate-arch-smoke FAIL rc=2`、`run.sh: 38 check(s), 1 failure(s)`、`INJECT_EXIT=1`；现场 `run_arch: FAIL（10 项）` = `arch-umon-001..010`，`run.log` 尾因 `tools.testcases.run_group.DebugWindowError: debug dump without -dfilter … (ISS-465: …)`。`cp` 还原 + md5 相等 ⇒ 重跑 #3：`38 check(s), 0 failure(s)`、`RESTORE_EXIT=0`。
4. 其它独立命令：`python3 tools/infra/check_issues.py` rc=0（`12 open, 181 closed`）；m20 台账现场重数 `closed=143 / open=5 / total=148` = 计数锁 `5/143/148`；`make check-knowledge-refs` rc=0；`check_patch_tree --source-state qemu` OK（HEAD `ca7e55a`、源树干净）；源树除被 touch 的 `helper.c`（内容未变）外全部 mtime ≤ 12-03 21:11，早于旧二进制 21:12。

**关键结论核验（不采信转述）**：`m20-qemu-009-build-qemu-rebuild.log` 真实含 `[2/5] Compiling … target_dadao_helper.c.o` + `[5/5] Linking target qemu-system-dadao`，重编后 md5 仍 `8fb1d5bb…`；旧二进制 md5 由 `m20-testcases-053` 与 `issues-left` 在 12-03 **独立**记为同一 `8fb1d5bb…`；`helper.c:2744` 读 `pmem_dma_pending`、`:2763` W1C 清位、`DADAO_CFXHA_PMEM=32` ⇒ bit32 语义与探针 oracle 一致。⇒「源/二进制不一致」前提确实不成立，入口残留真因 = bootrom step5 未 W1C ack（018 已修），bootrom-无-ack / probe-无-ack 两段注入红、还原回绿均可复现。✔

**约束核验**：分支未提交；改动仅 4 文件且与完成区「修改文件」逐条对上，审阅前后 `git status --porcelain -uall` 与 4 个 md5 逐行相等；无 spec/契约/其它引擎/RTL 改动；无 `pkill -f`、无 `checkout/restore/stash`；台账 720 `status: closed / resolved_by: m20-qemu-009`、450 追加「运行时复测通过 ⇒ 完全关闭」与实测一致；`run.sh` 38 项覆盖验收 1–4。✔

**findings（不阻断）**：① 完成区「`-d cpu` 74,202 行」与现场不符——我三次重跑为 75,198 / 75,198 / 75,530（该值本身抖动），门控判据只取「有 `PC:` 且无 `disas`」，非门控值 ⇒ 文档数字笔误，architect 收尾改写为「约 7.5 万行（现场值）」。② `run_m5_e2e.py` 补 `-dfilter` 属越界旁路修复：经注入证明确为 ISS-465 守卫硬要求（不加则 `check-arch-smoke` 必红 10 条），属该修且已披露；守卫语义已由 ISS-465 登记 ⇒ **无需单列 issue**。③ 审查期间另一会话并跑 `check-arch-smoke`，共享 run_arch 产物目录（经共享 gate.lock 串行），已记现场，未见相互污染。

**判决**：**Accepted**（验收命令块在我自己的重跑下全部通过、约束无违反；最终接受由 architect 终审）。

# m20-linux-002: linux async_trap.S 读序（先刷新 cg15 再读现场）

**模块**：linux
**项目里程碑**：M20
**依赖**：`m20-linux-001`（cfx/PTW 迁移已完成；非阻塞）
**可并行分片**：否（linux 组件写者）
**预估**：2–4 h（含私有树 rebuild + K 系门控）
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地

## 背景（ISS-m20-015）

`components/linux/patches/arch/dadao/kernel/async_trap.S.patch` 读序与 master 相反：

- 第 2 步（约 L114-118）：`set.rb rb4, dadao_async_cause_ip` + `ld.o` 读 `frame.ip`；`set.rb rb4, dadao_async_prev_mode` + `ld.o` 读 `frame.status` —— **早于**从 `cg15` 刷新。
- 第 4 步（约 L133-157）：`cfx2rd cfx_hart, cg15, rc0/rc1/rc2/rc4` 读入口记录，**覆盖** `dadao_async_prev_mode`/`dadao_async_prev_cfx`/`dadao_async_cause_ip`/`dadao_async_src_frame` 全局。

故第 2 步读到的是**上一异步入口的旧值**（cg15 尚未刷新）。master 是先刷新 cg15 再读。`m20-linux-001` 复核确认
K6 红集非本件引入（master 48/68、本件 50/68、交集 18、本件独有 0），不阻断，但读序可能导致异步现场取旧值。
处置：与 master 对齐为先刷新 cg15 再读现场，或加 K6 异步探针现场断言。

## 目标

1. `async_trap.S` 改为**先刷新 cg15 入口记录（第 4 步）再读 `frame.ip`/`frame.status`（第 2 步）**，与 master 对齐；`frame.ip`/`frame.status` 取当次异步入口的 `cause_ip`/`prev_mode`。
2. K6 异步探针加现场断言（异步入口后 `frame.ip`/`frame.status` == cg15 刷新值，负控可达 FAIL）。

## 范围（真源与落点）

- `components/linux/patches/arch/dadao/kernel/async_trap.S.patch`（改 patch 源，不直接改工作源码树）。
- K6 探针（`tests/unit/linux/` 或 `tools/linux/` 对应断言脚本）。
- `components/linux/changelog.md`、本任务书。

## 约束

1. 独立 worktree（分支 = `m20-linux-002`）；不提交 git；证据脚本 = 运行期证据目录内 `run.sh`；完成区 ≤30 行、无运行期路径。
2. 私有树：`tools/infra/private_source.sh linux m20-linux-002` → 改补丁 → 删源树 → fetch → apply_series → `build-linux`；判据 `check-patch-tree` linux 段 0 problem + K 系门控（`check-linux-k0/k1/k2/k5/k6`）。
3. 不改 qemu/gem5/RTL/LLVM/spec/契约；期望值以 `DADAO-12 §5.2/§5.3` + `ADR-0061`（异步帧）为准。

## 验收（逐条贴真实 rc）

1. 修复前复现：异步入口后 `frame.ip`/`frame.status` 取旧值（留真实输出/探针）。
2. 修复后：K6 异步探针断言 `frame.ip`/`frame.status` == cg15 刷新值 PASS；`check-linux-k6`（及受影响 K 系门控）rc=0。
3. `check-patch-tree` linux 段 0 problem；`check-component-changelog` rc=0。
4. **可达 FAIL ≥1 路**：注入把读序改回（先读后刷新）⇒ 探针红；`cp`+md5 还原重建回绿。
5. 基线红判据：K6 红集若属基线（master 48/68），证据按「与基线逐行相同」登记 KNOWN-RED，不假绿。

## 完成区

**测试结果**：私有树 106 补丁重建 rc=0；`check-linux-k0` 146/146、`k1` 113/113、`k2` 170/170、`k5` 285/285、`k6` **82/82**，均 rc=0。K6 修前基线 **50/68（18 红）**：修后 18 红全部转 PASS、无 PASS→FAIL；项数 68→82 是门控按 shell 实际输出展开的条件检查，非新增判据。
**修改文件**：`components/linux/patches/arch/dadao/kernel/async_trap.S.patch`（读序 + 步骤编号 + index blob）、`components/linux/patches/arch/dadao/kernel/entry_common.c.patch`（越界披露：`K2 async user` 行增打 `cause_ip` 供断言）、`tests/unit/linux/m18_async_ret_probe.py`（新增 `frame.ip == cause_ip` 断言）、`components/linux/changelog.md`、本任务书。
**验收结果**：运行期证据目录内 `run.sh` → `EVIDENCE: PASS (FAIL=0)`。`check-patch-tree` linux 段 0 problem（466 patches OK）、`check-component-changelog` rc=0。async probe 修复后 **7/7**（164 samples、0 mismatched）；注入旧读序 md5 `4ae1…`→`f569…` ⇒ 新断言 **FAIL**（1 mismatched of 1）；`cp`+`touch` 还原回 `4ae1…` ⇒ **7/7 PASS**。
**新发现/坑**：① K6 50/68 红根因即本读序：`frame.ip` 取上一入口值，用户返回落到内核 `mmap_region`；修复后 shell 全通。② 还原 `cp -p` 保留旧 mtime，make 会跳过重建（一度假红）；源码还原后必须 `touch` 再构建。③ 改 new-file patch 内容须同步 `index 000000000..<blob>`（否则 `check-index-blobs` 红）。
**遗留问题**：无。

## 审阅记录

#### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 读序仍可能取旧全局 | ✅已修 | `async_trap.S` 把 cg15/cg5 刷新前移到 frame.ip/status 之前，步骤重编号 2–9 | K6 18 红全转绿；probe 164 samples 0 mismatch |
| F2 新断言缺运行期输入 | ✅已修 | `entry_common.c` 的 `K2 async user` 增打当次 `cause_ip` | probe 解析并通过；旧读序下 1 mismatch |
| F3 注入还原后未重编 | ✅已修 | 还原后 `touch` 源文件再构建 | 注入 FAIL → 还原 7/7 PASS |

#### 第 1 轮 reviewer 验收（2026-11-29；全部独立重跑，不采信完成区转述）

**重跑记录**（仓库根执行运行期证据目录内的 `run.sh`，无参数）
- `bash <运行期证据目录>/run.sh` ⇒ 26 条 `[PASS]`、末行 `EVIDENCE: PASS (FAIL=0)`，rc=0。
- K 系取被检命令自身退出码：k0 146/146、k1 113/113、k2 170/170、k5 285/285、k6 **82/82**；五份日志 `[FAIL]` 行均 0。
- `check-patch-tree`（私有树口径）rc=0：`12 patch set(s), 466 patches OK`、`linux: 106 patch(es)`、0 problem；`check-component-changelog` rc=0。
- `check-index-blobs` rc=1 的 3 处 mismatch 全在 chipyard 补丁，主树 HEAD 同样 rc=1 ⇒ 基线红，非本件。
- `make check-knowledge-refs` ⇒ FAIL（2 处不可复现引用），全部在 `m20-infra-007`（infra 小修批）任务书；该文件未被本件改动、与分支 HEAD 逐字节相同，且分支落后主干（主干已改写为「运行期日志目录」）⇒ 错误集与基线逐行相同，非本件引入；本件审阅记录未新增该类引用。

**K6 68→82 可信度**
- 基线：`S 11/14 C 3/16 E 2/4 R 34/34 items=68`、`50/68 passed, 18 FAILED`；证据内 baseline PASS/RED 名单与基线日志 `diff` 0 差异（与 m20-linux-001 复核记录的 50/68、交集 18 一致 ⇒ 采信 + 旁证）。
- 修后：`S 14/14 C 30/30 E 4/4 R 34/34 items=82`、`82/82 passed`；基线 68 个检查名**全部存在（缺失 0）**、18 红**全转 PASS**、50 PASS **回退 0**。
- 新增 14 项全为 C 组命令输出/失败臂检查；`check_k6.py` **未被本件改动**，`judge_c()` 中 `region()` 取不到命令行即 `continue` ⇒ 条件展开。基线控制台无 `/init` 行/横幅/提示符、QEMU rc=0 而期望 7（shell 未起），与读序 bug 吻合 ⇒ 非少判假绿；修后 shell 全跑 ⇒ 30/30 满判。

**独立注入（reviewer 自做，非采信 engineer）**：由 `git show HEAD` 的 async_trap.S 补丁自行还原旧读序，md5 `f569fbe3…` 与 engineer 注入件**逐字节相同**；`cp`+`touch` ⇒ 探针 rc=1、`[FAIL] frame.ip == … | 实际=1 mismatched of 1`；`cp -p`+`touch` 还原 md5 `4ae1b48b…` ⇒ rc=0、`7/7 checks passed`（samples 现场 168/174，完成区 164 同量级，样本数为现场值）。

**约束核验**
1. 独立 worktree、未提交 ✓；`git status -uall` 恰 5 项（2 补丁 + changelog + probe + 任务书），无 spec/契约/qemu/gem5/RTL/LLVM ✓；完成区 7 行 ≤30、全书无运行期路径 ✓。
2. 读序改动 ✓：刷新块前移到 `frame.ip`/`frame.status` 之前，步骤 0–9 连续无重号、无死代码（每条语句仅一处），`index …58d9794…` 与源文件 `git hash-object` 相等；`entry_common.c` 仅给 `dadao_early_printf` 增一个实参（全仓仅 probe 解析该行）⇒ 不影响语义；新断言 `bool(pairs) and not mismatched` fail-closed（0 样本即红），未弱化既有断言、未改任何门控。
3. 主树 `git status --porcelain -uall` 空（开工、收尾各一次，脚本内亦断言 0）✓。
4. 门控 rc、注入红→绿见上 ✓。
5. 修后 82/82 全绿，无需按基线红登记 KNOWN-RED ✓。

**Finding（不阻断，`/complete` 必做）**：证据与门控日志现落任务临时目录（AGENTS §8 口径，tmpfs 易失），未落运行期证据目录/运行期日志目录；`check-temp-dirs` 因任务「待验收」豁免，状态转「已验证」即红 ⇒ 收尾须先迁移到运行期证据目录与运行期日志目录、删临时目录，并订正完成区「运行期证据目录内 `run.sh`」措辞（迁移后方成立）。另注：默认源根下 `check-patch-tree` linux 段 4 红＝本件补丁尚未由合并动作重放共享源树（单写者规则，非本件可改），私有树口径 0 problem。

**判决：Accepted** —— 验收命令块在我自己的重跑下全部通过、约束无实质违反；架构师仍可按上述 Finding 终审处置。

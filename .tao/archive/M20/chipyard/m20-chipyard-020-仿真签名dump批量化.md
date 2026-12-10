# m20-chipyard-020: 仿真签名 dump 批量化（去掉逐字节 hmon+tohost 往返）

**模块**：chipyard
**项目里程碑**：M20
**依赖**：`m19-chipyard-030`（semihosting 单形态收敛，已实现待验收）
**可并行分片**：否（改 inst harness + 写协议）
**预估**：4–8 h
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**派发条件**：`m19-chipyard-030` 合入 master（同一 sim harness 不双写）

## 背景

`m19-chipyard-030` 把仿真收敛到与 FPGA 相同的 `trap → hmon → tohost` 单形态后，实测新共享 sim 相对旧 sim（同用例、3 次中位数）：

- `trap_semihosting` 7.88 → 13.30 s（1.69×）
- `ld.o_rrii_ra` 8.78 → 33.18 s（3.78×）
- `st.o_rrii_rb` 8.68 → 28.73 s（3.31×）
- `cs.eq_rrrr_rd` 8.28 → 21.81 s（2.63×）

030 的测量结论：根因是 inst harness 的逐字节 `SIG_DUMP_CHARS`（每字节一次 hmon+tohost 往返），不是 trap 路径本身。

## 目标

1. **量化分解**：在固定用例上给出往返次数 / 单次往返周期与墙钟、trap/服务/串行开销占比；改造前后同口径各测 3 次取中位数。
2. **批量 dump**：一次 semihosting 调用承载多字节或一段签名（harness 侧先收集再批量写；如必须扩 hmon 写服务，按既有流程重建 BootROM 并回灌 canonical hex）。**保持 ABI 单形态**——不得重新引入 DPI 短路或第二个 semihosting 形态。
3. **签名不变**：`tests/data/inst-signature/expected.tsv` 与改造前逐字节一致；任何差异逐例解释，不得少例/放宽。
4. **性能目标**：上述四例相对旧 sim 目标 ≤1.3×（以实测标定）；达不到须给剩余长尾分解，是否接受由用户裁定。
5. **门控与重建**：sim 重建；`check_tiny_hmon`、`check-inst-asm`、`check-idl`、`check-patch-tree`、`--source-state`、`check-component-changelog`、`check-index-blobs` 全绿。
6. 不改 spec 正文、不升版本号、不接板、不提交 git；完成区 ≤30 行。

## 验收（逐条贴真实 rc/输出）

1. 改造前后四例各 3 次中位数与倍数表；往返次数现场计数（不得写死）。
2. 签名 `expected.tsv` 逐字节一致（逐例计数现场派生）。
3. **可达 FAIL**：关闭批量路径回到逐字节 ⇒ 性能断言红；批量边界错位（少/多一字节）⇒ 签名断言红；还原后回绿。
4. 门控全绿（见目标 5），贴 rc 与关键输出。
5. 补丁以 manifest base 重导出，`check-patch-tree` 0 problem；若动 BootROM，附 canonical hex 回灌与 md5。

## 约束

独立 `git worktree`；私有源树 apply/构建；共享 sim 由合并动作重建；禁 `git checkout/restore/stash` 还原、禁 `git add -A`、禁 `pkill -f`；证据脚本固定写「运行期证据目录内的 `run.sh`」，正文不写具体 `.work/**` 路径。

## 完成区

**测试结果**：`run.sh`（运行期证据目录）rc=0、全部检查 PASS；`check-inst-asm` 275/275；`check-idl` 275/275（idl,qemu）；四例定向四方 4/4（idl,qemu,gem5,chipyard）；`check-arch-smoke` PASS（36/36 + 25 svc + ptw/tlb）；`check-arch-self-test` PASS；`check-inst-macro-scope` PASS；`check-patch-tree` 486 patches OK；`--source-state` OK；`check-component-changelog` PASS；`check-index-blobs` rc=0；`check-chipyard-decode` PASS；`check-tiny-hmon` 306/306；`check_cache_rtl arch-cache-001` PASS（Vast sim）。
**修改文件**：`tests/inst/macros/inst_test.inc`、`tests/shared/asm/signature.inc`、`tests/shared/README.md`、`tests/arch/common/env-{hmon,smon,umon}/env.S`、`tests/arch/common/env/cfx_perm.inc`、`tests/arch/common/env-README.md`、`tests/arch/cache/cache_rtl.S`、`tools/testcases/lib/inst_expected.py`、`tests/data/inst-signature/inputs.sha256`（11 个）。
**验收结果**：
- 量化（同机、同 sim、3 次中位数）：旧 sim（DPI）`ld 8.979 / st 8.818 / cs 8.354 s`（trap 用 m19-030 记录 7.880）；改造前新 sim 逐字节 `trap 14.161 / ld 36.039 / st 30.991 / cs 23.023`；改造后批量 `trap 9.364 / ld 8.971 / st 9.190 / cs 8.809`。倍数 = **1.19 / 1.00 / 1.04 / 1.05**（均 ≤1.3）。
- 往返：批量四例均 **1 次**；逐字节 = 40/224/184/120 次。SYS_EXIT cycle 差现场派生 **634–641 cycle/往返**（墙钟 ≈0.120 s；cycle 口径 = ÷字节数，÷(字节数−1) 为 643–650）；串行占比（逐字节−批量）/逐字节 = trap 34%、ld 75%、st 71%、cs 62%。
- 签名：`expected.tsv` 与 HEAD 逐字节同（`git diff` 空）；四例 value/table 槽逐槽对 expected；四例四方逐槽一致；byte 与 batch 输出字节相同。
- 可达 FAIL：batch 关回逐字节 ⇒ 往返=224、byte/batch=3.94× ⇒「往返=1」「≤1.3×」断言红；`SIG_DUMP` 长度 −1/+1 ⇒ 223/225 B ⇒ 签名断言红；cp+md5 还原 ⇒ 回绿（均由 `run.sh` 内置自检打印）。
- 未动 BootROM/RTL/spec/版本号、未接板；因此**无需重建 sim**，证据用现行共享 Tiny sim（md5 `805f7263…`，bootrom guard canonical `b7bbee6e…` 通过）。
**复核**：第 1 轮 Accepted（2026-12-06；run.sh rc=0、注入 rc=1/还原绿、四例 1.18/0.98/0.99/1.03、签名 cmp 逐字节相同）
**新发现/坑**：
- master 的 `inputs.sha256` 已有陈旧项（`tests_inst_tiny.lds` 记 `a1cd…`，实际 `e6bc…`）；按任务重生成时顺带修正，`expected.tsv` 不变。
- `run_inst_tiny --id` 默认只扫 01-load-store；跑 00/02 册须同时 `--books-root tests/inst`，否则 rc=2。
- 旧 sim（pre-030 DPI）无法跑现行 `trap_semihosting`（帧断言无条件）⇒ trap 旧基准只能取 m19-030 的 7.880 s。
- arch/cache 的 RTL 载体须用 `WumingVastConfig` sim；Tiny sim 会报 `e_entry 0x0fff…` 非固定入口。
- 单次 ~640 cycle 是「请求→hmon→tohost→轮询」串行本身；批量只把次数降为 1，trap 例仍余 hmon 单请求 + 启动固定开销（1.19×）。
**遗留问题**：无（`cache_rtl` 只抽测 `arch-cache-001`，其余 3 例共用同一 `DUMP_AND_EXIT` 展开）。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 误把改动写到主工作树（`.work` 证据除外） | ✅已修 | `git apply -R` 撤回主树改动后，全部改动只落任务 worktree | 主树 `git status` 空；worktree `git status` 仅 11 个任务文件 |
| F2 直接替换 `SIG_DUMP_CHARS` 会丢掉 gem5 的逐字节回退 | ✅已修 | 只改调用点为 `SIG_DUMP`（内部先块写、未写回退 `SIG_DUMP_CHARS`） | 四例四方含 gem5 4/4 PASS；byte/batch 字节一致 |
| F3 arch 环境若全部内联块写可能撑破 `.envtail/.envcode` 窗口 | ✅已修 | 仅替换 dump 宏，不新增数据；smon/umon/hmon 三态实跑 | `check-arch-smoke` PASS；chipyard umon `arch-cache-001` PASS |
| F4 `inputs.sha256` 重生成会带入 lds 陈旧哈希 | ✅已修 | 按生成器重写并 `sha256sum -c` 校验 | `sha256sum -c` rc=0；`expected.tsv` `git diff` 空 |
| F5 证据脚本的“旧 sim”路径不可复现 | ✅已修 | 将 pre-030 sim 复制进证据资产；trap 旧基准注明 m19-030 记录值 | `run.sh` 现场跑旧 sim ld/st/cs 均 rc=0 并算得 ≤1.3 |

### 第 1 轮 reviewer 验收（2026-12-06）

**判决：Accepted**（以下全部由 reviewer 本人重跑，不采信完成区转述）

**重跑记录**
1. 仓库根执行运行期证据目录内的 `run.sh` 第 1 次：**rc=0、全部 PASS**；完成独立注入后第 3 次：**rc=0、回绿**。在主工作树执行同脚本 **rc=2 拒绝**（主树判据有效）。
2. **独立反例注入**：`cp` 备份 `tests/shared/asm/signature.inc`（md5 `588b6da6…`）→ 把 `SIG_DUMP` 块写句柄 `1` 改 `2` → 重跑同一 `run.sh` ⇒ **rc=1、6 FAIL**（`inputs.sha256`、四例 `batch 签名` 实测 0 B ≠ 224 B、`还原后签名回绿`）；`cp` 还原后 md5 与备份逐位相同 ⇒ 第 3 次全绿。
3. **门控（我自跑，rc 均 0）**：`check-inst-asm` 275/275；`check-idl` 275/275（idl,qemu）；`check-arch-smoke` 36/36 + 25 svc + ptw/tlb；`check-arch-self-test` PASS；`check-inst-macro-scope` PASS；`check-patch-tree` 486 patches OK；`check-source-state` OK；`check-component-changelog`/`check-index-blobs`/`check-chipyard-decode` PASS；`check-tiny-hmon` 306 checks（含 bootrom canonical `b7bbee6e…` guard）；`check_cache_rtl --only arch-cache-001` PASS（Vast sim）。
4. **四例定向四方**：首跑 rc=2（writer-guard 拒：另一会话 `install-host` 正在写 llvm/qemu ⇒ 环境干扰，记第 1/3 次）；重跑 **rc=0、`4/4 例四方一致（parties=idl,qemu,gem5,chipyard）`**。
5. **性能（同机同 sim，3 次中位数，我复算）**：trap/ld/st/cs = `9.334 / 8.884 / 8.984 / 8.832 s` vs 旧 sim `7.880 / 9.083 / 9.033 / 8.632 s` ⇒ **1.18 / 0.98 / 0.99 / 1.03**，均 ≤1.3×；往返 batch 恒 `[1,1,1]`、逐字节 **40/224/184/120**（日志现场计数）；byte/batch = 3.95–4.01×。
6. **签名不变**：`expected.tsv` `git diff HEAD` 空；四例 batch 输出与逐字节输出 `cmp` **逐字节相同**（md5 相同，40/224/184/120 B）。
7. **cycle 复算**：(逐字节 `SYS_EXIT` − 批量 `SYS_EXIT`) ÷ 字节数 = 634.3/640.7/640.0/637.6 ⇒ 完成区「634–641」可复现。
8. **约束**：主工作树 `git status` 0 行；本分支无新提交、无 stash；改动 = 11 文件与完成区一致，未触 `spec/`、`manifests/`、`components/`、BootROM/RTL/版本号；sim 未重建（md5 `805f7263…`，mtime 早于派单）；全树无 `SIG_DUMP_CHARS` 直接调用点（仅剩 `SIG_DUMP` 内回退）。

**finding（均非阻断）**：F1 `idl/docs/four-way.md:48`「tests/inst 载体本身用 `SIG_DUMP_CHARS`」本任务后已过时 ⇒ architect 收尾改；F2 `run.sh` 逐字节模式只跑 1 次 rep，完成区「改造前 3 次中位数」四例数字脚本内不可复现（我单例 ld byte/batch 3.95–4.01× 量级一致）；F3 cycle 口径是 ÷字节数，÷(字节数−1) 则 643–650，建议注明；F4 trap 旧基准沿用 m19-030 的 7.880 s（旧 sim 无法跑现行 trap）**可接受**，1.18–1.20× 仍远低于阈值；F5 `inputs.sha256` 陈旧项**已修正**（master 记 `a1cd…`、实际 `e6bc…`，master 上 `sha256sum -c` 确红，本任务 rc=0/287 OK、`expected.tsv` 未变）；F6 `sigcheck` 只断言 value/table 槽（39 relation 槽无数值，与 `idl_four_way` 既有口径一致，非本任务弱化）。

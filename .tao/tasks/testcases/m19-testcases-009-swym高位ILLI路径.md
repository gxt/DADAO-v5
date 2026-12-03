# m19-testcases-009: `swym` 高位非零的 ILLI 路径与 hmon 返回策略（ISS-542）

**模块**：testcases
**项目里程碑**：M19
**依赖**：`m19-chipyard-003`（新语义）、`m19-testcases-007`
**可并行分片**：否
**预估**：2–4 h
**档位**：小改
**状态**：已验证

## 背景

`ISS-542`：`tests/inst/12-misc/swym_oiii_imm.S` 在 chipyard 手跑**超时**——新语义下高位非零的 `swym` 进 `ILLI`，hmon 默认返回后回到 BootROM 重启，用例等不到 `SYS_EXIT`。

## 目标

1. 先定性：该用例**应有的期望路径**是什么——
   - 若「高位非零 = 非法」是 spec 语义，则用例应断言 `ILLI`（例如进入 hmon 后被框架终止并给出退出码），**不是**重启；
   - 若该编码合法，则 RTL/解码器有 bug（另立任务）。
   给 spec 条款出处（`SimRISC-*` 的 `swym` 编码 + `Kaiwu §4.4`/`§7.1` 的 ILLI 退出码）。
2. 按定性结果二选一落地：
   - 用例侧：把该例改为断言 ILLI 路径（hmon 处理 → 固定退出码），并更新签名/期望；
   - 框架侧：hmon 默认返回策略改为「非法指令 ⇒ 终止并报告」而非重启（限 Tiny 测试形态）。
3. 同步 `tests/inst` 代表集（若改动该例）与 `m19-testcases-007` 的签名数据。

## 验收（逐条贴真实 rc/输出）

1. 该用例在 chipyard 上**不再超时**：给退出码与签名，且与 QEMU 一致（或明确说明两平台差异及原因）。
2. 定性依据：spec 条款 + 现有实现行为对齐，写进完成区。
3. **可达 FAIL**：把期望退出码改一字节 ⇒ 该例红；还原回绿。
4. 门控：`check-case-ledger`、`check-tests-index`、`validate-vectors`、`check-inst-macro-scope` rc=0。
5. 关闭 `ISS-542`；不改 RTL 语义（若确属 RTL bug，停下列任务并写「待裁定」）；不升版本号；不提交 git。
6. 完成区 ≤30 行。

## 约束

独立 `git worktree`；**不提交 git**；向量与期望值须独立派生自 `spec/`。

## 完成区

**测试结果**：证据脚本（运行期证据目录内 `run.sh`）`PASS=64 FAIL=0`、rc=0（`--inject` 24/24 rc=0）；门控 5 项全 rc=0。
**修改文件**：`.tao/knowledge/issues-m19.yaml`（ISS-542 → closed）、`manifests/issues-counts.lock.toml`（`check_issues.py --update`：m19 open 4→3 / closed 7→8）、本任务书。**未改** `.S`/spec/契约/引擎/RTL——定性后确认「用例侧 ILLI 断言」已由 `m19-testcases-001` 落地，本任务为复验 + 关闭陈旧 issue。
**验收结果**：
- 定性：`spec/SimRISC-12 §2` 原文「`immu18[17:12]` 为 SBZ（必须为 0，非 0 ⇒ **ILLI** 异常）」；`contracts/opcodes.yaml` 的 `swym_oiii_imm`：opc `0x47` / ha `0x22` / mask `0xFFFC0000` / value `0x47880000` / `legality: immu18[17:12] == 0`。4 条故障字独立按 `0x47880000 | (H<<12) | N` 重算 = `0x47881000/0x478A0000/0x478BFFFF/0x478A0007`（H=1/0x20/0x3F/0x20、N=0/0/0xFFF/7）⇒ 属 ILLI 语义，非 RTL 解码 bug。
- 现状：`m19-testcases-001`（58f9867bf，2026-11-28）已把该例改为 4 条 `TEST_FAULT_ENC … ILLI` 链式故障例：触发前写 hmon 数据页 `+0x18` = TEST_PAD；hmon 写 `cg5 rc3` 后 `escape cfx_hmon`；落点按 `cause_id[15:0]` one-hot = `0x0100` 核对后跳下一例，末尾 `__EXIT(0)`。即「进入 hmon 后由框架返回/终止，而非回 BootROM 重启」。
- chipyard（sim md5 `fda3427d…`、bootrom `cabdd290…`）：完整镜像 rc=0、88 B / 11 槽、wall < 300 s（实测约 11 s，不再超时）；签名逐槽 == `tests/data/inst-signature/expected.tsv`；log `SYS_EXIT … code=0x0`、无 max-cycles fatal。QEMU rc=0、88 B，与 chipyard 逐字节相同。`run_inst_tiny --platforms qemu,chipyard --id swym_oiii_imm` rc=0（`1/1 镜像通过`；`[PASS] … {'chipyard': 88, 'qemu': 88} B / rc {'chipyard': 0, 'qemu': 0}`）。
- 可达 FAIL：① 期望退出码改一字节（`__EXIT 0`→`__EXIT 1`）⇒ chipyard rc=1 红；`cp`+md5（`df0e7dd8…`）还原后 rc=0 / 88 B 回绿。② ILLI one-hot 期望改一字节（`0x0100`→`0x0200`）⇒ chipyard rc=12 红；还原后回绿。两路注入使用独立 phase 目录。
- 门控：`check-case-ledger` 5899 条 rc=0；`check-tests-index` 514 条 rc=0；`validate-vectors` 156/156、274 载体 rc=0；`check-inst-macro-scope` PASS rc=0；`check-knowledge-refs` 0 具体 `.work/**`、0 悬空 rc=0；`check_issues.py` rc=0（75 open / 109 closed）。
**新发现/坑**：① ISS-542 为陈旧登记——修复早在 `m19-testcases-001` 合入，`m19-chipyard-003` 的完成区文字被后续 issue 分诊当成仍开；本任务未改载体。② 既有漂移（非本任务）：`check_inst_sig.py --data-only` rc=1——`m19-fpga-006` 给 `tests/ee-tiny/tests_inst_tiny.lds` 加 `.text.semihost_tohost` 后未重生成 `tests/data/inst-signature/{inputs.sha256,expected.tsv}`（swym 段不受影响；本任务 5 项门控不含该判据）。③ 共享 chipyard 有别的会话构建，读跑用 `DADAO_ALLOW_CONCURRENT=1`，脚本前后对账 sim/bootrom md5（均未变）。④ 计数基线按本分支快照更新（75/109）；若与 `m19-idl-002`（关闭 ISS-543）并行合入，合并后须重跑 `check_issues.py --update`。
**遗留问题**：无（RTL/spec 未动；未接板；未提交 git）。上述 ② 为跨任务既有漂移，待主会话裁定归属。

## 审阅记录

### 第 1 轮 engineer 自审

审查范围：`issues-m19.yaml` 三字段、`issues-counts.lock.toml` 计数、证据脚本 64 条断言与两路注入、本任务书。逐行核对：每条断言有可达 FAIL（两路注入实测 rc=1/12 红，恢复回绿）；注入用 `cp` 备份 + md5（`df0e7dd8…`）还原并断言相等；脚本头部拒绝主工作树、注入用独立 phase 目录；未用 `git checkout/restore`。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 证据脚本 `ck` 对「期望红」判据恒 FAIL（要求 rc=0） | ✅已修 | 增 `ckv` 仅比值；两路注入改用 `ckv` | `--inject` 24/24 rc=0；全量 64/64 rc=0 |

观察（非本任务缺陷，不构成本轮未修 finding）：① ISS-542 标题保留「超时」原文，关闭口径写在 `resolved_by`（与已关闭 issue 惯例一致，`check_issues.py` rc=0）；② `check_inst_sig --data-only` 的既有红来自 `m19-fpga-006`（`git log` 指向 2f2205f67），本任务未改 lds/签名数据，已在完成区披露。

### 第 1 轮 reviewer 验收

**重跑记录**（全部由 reviewer 自己执行，命令在本任务 worktree 仓库根、证据脚本 = 运行期证据目录内的 `run.sh`）

- **定性**：`spec/SimRISC-12-其它指令.md` §2 原文「`immu18[17:12]` 为 SBZ（必须为 0，非 0 ⇒ **ILLI** 异常）」；`contracts/opcodes.yaml` `swym_oiii_imm` = opc `0x47`/ha `0x22`/mask `0xFFFC0000`/value `0x47880000`/`legality: immu18[17:12] == 0`，逐项相符。四字独立重算：`0x47881000/0x478A0000/0x478BFFFF/0x478A0007` → `(w & 0xFFFC0000) == 0x47880000` 全真、H=`1/32/63/32` 均非 0 ⇒ ILLI；`Kaiwu §4.4` `ILLI = 1 << 8` 与宏 `__onehot = 0x0100` 一致。
- **脚本审核**：基线项 `ck` 要求 `rc==0 && exp==act`，期望红项走 `ckv`（只比值），两支期望 `1`/`12` 不同 ⇒ 无恒真、无两支同结果；注入用独立 phase 目录（`inj-exitcode`/`inj-onehot`）；仓库根守卫**实跑**（主工作树执行）⇒ `run.sh: refusing to run in the main worktree` **rc=2**。
- **重跑全量**：`PASS=64 FAIL=0`、**rc=0**，断言清单与工程师首跑逐行相同；`--inject` ⇒ `PASS=24 FAIL=0`、**rc=0**。
- **实测**：chipyard rc=0 / 88 B / 11 槽逐槽 == `expected.tsv`、`SYS_EXIT(0x18) reason=0x20026 code=0x0`、无 max-cycles fatal；QEMU rc=0 / 88 B、`cmp` 逐字节相同；官方跑批 `run_asm_suite: 1/1 镜像通过` + `[PASS] swym_oiii_imm.S chain 检查点 11 / {'chipyard': 88, 'qemu': 88} B / rc {'chipyard': 0, 'qemu': 0}`。
- **reviewer 独立注入①**：`contracts/opcodes.yaml` 的 `swym_oiii_imm` `ha` `0x22`→`0x23`（注入前 `cp`+md5 `8d2c5ce8…`）⇒ `[FAIL] A spec/contract/encoding oracle … rc=1`、`PASS=63 FAIL=1`、脚本 **rc=1**；`cp` 还原 md5 回 `8d2c5ce8…`。
- **reviewer 独立注入②**：`tests/data/inst-signature/expected.tsv` 槽 9 期望 `0x…0014`→`0x…0015`（备份 `ed34c6e2…`）⇒ `[FAIL] B chipyard slot 9` + `[FAIL] C qemu slot 9`、`PASS=62 FAIL=2`、**rc=1**；`cp` 还原 md5 回 `ed34c6e2…`。
- **还原回绿**：全量重跑 `PASS=64 FAIL=0`、**rc=0**；`git status --porcelain -uall` 空、三目标文件 md5 与验收前快照逐行相同（`01ae9916…`/`d1dd7790…`/`d4e689ea…`）。
- **门控实跑 rc**：`check-case-ledger`=0（5899 条）、`check-tests-index`=0（514）、`validate-vectors`=0（156/156、274 载体）、`check-inst-macro-scope`=0（PASS）、`check-knowledge-refs`=0（0 具体 `.work/**`、0 悬空）、`check_issues.py`=0（75 open / 109 closed，`resolved_by`/`closed_in` 约束 OK）。
- **漂移披露属实**：`check_inst_sig.py --data-only` **rc=1**；`inputs.sha256` 入库 `22d4a6e1…` vs 现场 `a1cd9f8b…`，现场 lds sha = `a1cd9f8b…`，末次改 lds = `m19-fpga-006`（`2f2205f67`，新增 `*(.text.semihost_tohost)`）；`check-inst-sig` 执行门控已退役（Makefile 注），主会话已立 `m19-testcases-011` 承接 ⇒ 不阻断。
- **变更集**：`git diff --name-only master...HEAD` 恰 3 文件，与完成区「修改文件」一致；未动 `.S`/spec/契约/RTL、未升版本号、未提交 git。

**约束核验**：独立 worktree ✓；不提交 git ✓；期望值独立派生自 spec（`expected.tsv` 头注明由 `__CHECK_*` 内联常量生成、非实测反推）✓；完成区 13 行 ≤30 ✓；未改契约/spec/测试凑绿 ✓。

**发现（不阻断）**：F1 完成区把 `check_inst_sig --data-only` 的红**全部**归因 `m19-fpga-006`/lds，但 `expected.tsv` 第 1043 行不一致实来自 `e4d577fe2`（`cs.p_rrrr_rf` 链例 14→15 未重生成），lds 只影响 `inputs.sha256` —— 归因不全，文档级，随 `m19-testcases-011` 修。F2 计数锁：本分支 `m19` 3/8、master 亦 3/8（master 已关 `ISS-543`），两边各关一条 ⇒ 合并后应为 **2/9**，合并后**必须**跑 `check_issues.py --update`；完成区措辞「若与 `m19-idl-002` 并行合入」不准（该任务已在 master）。

**判决：Accepted**（验收命令在我方重跑下全绿、可达 FAIL 双向实证、硬约束无违反；F1/F2 由 architect 收尾处理）。

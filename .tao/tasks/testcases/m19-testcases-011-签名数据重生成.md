# m19-testcases-011: 重生成 inst 签名数据（`tests_inst_tiny.lds` 漂移）

**模块**：testcases
**项目里程碑**：M19
**依赖**：`m19-fpga-006`（增加了 `.text.semihost_tohost` 段）
**可并行分片**：否
**预估**：1–2 h
**档位**：小改
**状态**：待验收

## 背景

`m19-fpga-006` 给 `tests/ee-tiny/tests_inst_tiny.lds` 增加了 `.text.semihost_tohost` 段（板级 tohost 客户端），但**没有重新生成 inst 签名数据**。现场：

```
python3 tools/testcases/inst/check_inst_sig.py --data-only
check-inst-sig: DATA-FAIL: inputs.sha256:1 行不一致：
  生成='a1cd9f8b…  tests/ee-tiny/tests_inst_tiny.lds'
  入库='22d4a6e1…  tests/ee-tiny/tests_inst_tiny.lds'
```

即 `tests/data/inst-signature/inputs.sha256` 记录的 lds sha 与现场不符。该执行门控已退役（`m17-testcases-003`），现在只有 `make inst-signature-data` 负责重生成；但**数据漂移本身是事实**，会让任何按该数据比对的路径失真。

## 目标

1. 用 `make inst-signature-data`（或 `check_inst_sig.py --write`）重生成 `tests/data/inst-signature/` 下的槽级判据与 `inputs.sha256`。
2. 核对：重生成**只**改变与 `.text.semihost_tohost` 相关的期望（lds sha 及其影响到的槽），**逐槽签名值**是否真的不变——若变，逐条解释（板级客户端段不参与 inst 用例执行，预期不变）。
3. 用 `--data-only` 复核 rc=0；并跑一次 `check-idl`（L2 承担槽级判据）确认没被这次重生成带红。

## 验收（逐条贴真实 rc/输出）

1. 重生成前后 `git diff` 的**逐文件摘要**：哪些文件变了、变了几行；`inputs.sha256` 的 lds 行由旧 sha 变为 `a1cd9f8b…`。
2. `check_inst_sig.py --data-only` rc=0。
3. **可达 FAIL**：手工把 `inputs.sha256` 改回旧值 ⇒ DATA-FAIL（贴输出）；还原回绿。
4. 门控：`check-case-ledger`、`check-tests-index`、`validate-vectors`、`check-knowledge-refs` rc=0。
5. 不改 RTL/spec/契约、不升版本号、不提交 git；完成区 ≤30 行。

## 约束

独立 `git worktree`；**不提交 git**。

## 审阅记录

### 第 1 轮 engineer 自审

实现为纯生成数据 + 证据脚本。自审 finding 与处置：

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| 证据脚本注入段备份目录未清理 | ✅已修 | `restore()` 同时 `rm -rf "$INJ"` | 重跑 rc=0，`logs/` 外无残留 inj 目录 |
| 新增槽来源检查写死第 80 行 | ✅已修 | 改为按 `__CHECK_MEM 15,.*0x3333…` 模式匹配 | 重跑该 CHECK PASS |

判决：全部 finding 已修，数据逐槽与旧基线比对无值变化；状态置「待验收」。

## 完成区

**测试结果**：运行期证据目录内的 `run.sh` 14/14 PASS，rc=0（含 `check-idl`）。
**修改文件**：`tests/data/inst-signature/expected.tsv`（+29/−28 行）、`tests/data/inst-signature/inputs.sha256`（284/286 行变）、本任务书（状态/完成区）。
**验收结果**：
1. 逐文件 diff：`expected.tsv` 仅 +1 槽（`02-reg-copy/cs.p_rrrr_rf.S` 槽 15，值 `0x3333…`，源码 `__CHECK_MEM 15` 早由 `m20-testcases-027 B`/`e4d577fe2` 加入）+28 行仅来源行号 252→251（`11-cfx/escape_ciii_cfx.S`，`m20-testcases-047` 注释清理）；与旧数据逐槽比 `kind/value/detail` **0 变化**。
2. `inputs.sha256`：lds 行 `22d4a6e1…`→`a1cd9f8b…`；另 283 行 hash 变（`signature.inc` 与 282 个 inst 源/inc：278 个仅注释/空行，5 个含代码改动——`cs.p_rrrr_rf.S` 新用例、`signature.inc`/`inst_test.inc` 的 tohost 客户端、`cfx2rc_crrr_cfx.S` rc2→rc3、`escape_ciii_cfx.S` 指令序/rc 操作数；均来自本分支之前的提交），2 行未变（`05-arith-addr.inc`、`machine-tiny.inc`）；条目数 286 无增删。
3. `check_inst_sig.py --data-only` rc=0（274 镜像 / 4688 槽，静态 4650 / 关系 38）。
4. 可达 FAIL：注入旧 lds sha ⇒ `DATA-FAIL: inputs.sha256:1` rc=1；`cp`+md5 还原（`0b34285c…`）⇒ rc=0。
5. 门控 rc=0：`check-case-ledger`、`check-tests-index`（514）、`validate-vectors`（156/156）、`check-knowledge-refs`、`check-idl`（274/274 四方一致）。
6. lds 独立性：含/去掉 `*(.text.semihost_tohost)` 的段址均 `0xffffff002000 / 0xffffff007000`，expected 渲染完全相同。
7. 未改 RTL/spec/契约、未升版本号、未提交 git。
**新发现/坑**：`_first_diff` 每文件只报首条差异，故任务书只见 lds 行；实际 `inputs.sha256` 已因 `m20-testcases-047` 注释批及更早提交全量漂移，`expected.tsv` 还含更早 `m20-testcases-027 B` 新增槽与 047 行号位移——签名数据未随源提交同步重生成。`make check-idl` 在工作树内要求运行期产物目录与工具链入口目录软链到主树（本 worktree 初建缺失，已补软链，非仓库改动）。建议把 `inst-signature-data` 重生成纳入测试注释批次收尾清单。
**遗留问题**：无。

### 第 1 轮返工记录（reviewer Needs Revision）

- 完成区路径改为「运行期证据目录内的 `run.sh`」；全文 grep 确认无运行期目录具体路径、无宿主绝对路径。
- 修正 hash 归因：283 行中 278 行为注释/空行改动，5 行含代码改动（`cs.p_rrrr_rf.S` 新用例、`signature.inc`/`inst_test.inc` tohost 客户端、`cfx2rc_crrr_cfx.S` rc2→rc3、`escape_ciii_cfx.S` 指令序/rc 操作数），均来自本分支之前提交。
- 按最终态重跑：`--data-only` rc=0；`check-case-ledger` / `check-tests-index`（514）/ `validate-vectors`（156/156）/ `check-knowledge-refs` / `check-idl`（274/274）均 rc=0；证据脚本 14/14 rc=0。
- 已清运行期证据目录内 `inj.*` 注入备份（保留 `logs/`）。

### 第 2 轮 reviewer 验收（2026-12-03 21:02–21:05）

- **原阻断项已解**：任务 worktree `make check-knowledge-refs` → **rc=0**（`结果: PASS (0 具体运行期引用…)`）；任务书全文 grep 运行期目录前缀与宿主绝对路径形态 **0 命中**。
- **hash 归因已改**：完成区第 2 条改为「278 个仅注释/空行，5 个含代码改动」并逐个点名（`cs.p_rrrr_rf.S` 新用例、`signature.inc`/`inst_test.inc` tohost 客户端、`cfx2rc_crrr_cfx.S` rc2→rc3、`escape_ciii_cfx.S` 指令序/rc 操作数），与第 1 轮我方独立统计（278/283 + 5）一致。
- **门控数字为最终态真实值**（reviewer 重跑）：`--data-only` rc=0（274 镜像 / 4688 槽）；`check-case-ledger` rc=0（5899）、`check-tests-index` rc=0（514）、`validate-vectors` rc=0（156/156）、`check-knowledge-refs` rc=0、`check-idl` rc=0（274/274）。
- **证据脚本**：仓库根执行运行期证据目录内 `run.sh` → **rc=0，checks=14 pass=14 fail=0**（含注入 rc=1、还原 md5 一致、check-idl PASS）。
- **运行期残留**：`inj.*` 注入备份目录已删，`logs/` 保留。
- **范围核验**：`git diff 88debabf9..ab6abc806` 仅任务书（+10/−3），`tests/` 下 0 差异；数据 md5 仍 `00b5ecd2…` / `0b34285c…` / `0a0479cf…`；worktree `git status --porcelain -uall` 空。

**判决：Accepted**（原唯一阻断项解除，回归全绿；返工只动任务书，数据/源码未变，未提交 git）

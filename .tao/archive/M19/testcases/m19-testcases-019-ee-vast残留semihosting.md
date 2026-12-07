# m19-testcases-019: `tests/ee-vast` 残留 semihosting 收口（3 处 `cfx_umon`）

**模块**：testcases
**项目里程碑**：M19
**依赖**：`m19-testcases-014`（tests/ 收口，漏了这 3 处）、`m19-integ-005`（仿真收紧后会暴露）
**可并行分片**：是（只动 `tests/ee-vast/*.S` 与必要探针/期望）
**预估**：1–2 h
**档位**：小改（复核 ≤20 min）
**状态**：已验证
**派发条件**：无

## 背景（`m19-integ-004` 复核发现）

`m19-testcases-014` 声称「`tests/` 非 `cfx_hmon` semihosting = 0」，但仍有 3 处（`.if *_MARK` 守卫内）：

- `tests/ee-vast/hmon_k0_vast.S:51`：`trap cfx_umon, 0x3FF00`（SYS_WRITE0）
- `tests/ee-vast/power_vast.S:64`：同上
- `tests/ee-vast/smon_k0_vast.S:113`：同上

它们依赖「仿真只按 `immu18` 短路」；`m19-integ-005` 把三方收紧为 `cfxha==3` 后，这些会变成普通 trap/ILLI ⇒ 探针失败。

## 目标

1. 把 3 处 semihosting 改为 `trap cfx_hmon, 0x3FF00`（Vast 有 hmon，语义正确）；若是「故意用 cfx_umon 验证 umon 向量」的用例则保留并说明，但必须**不依赖 semihosting 短路**。
2. **全仓重扫**（不只 ee-vast）：`tests/` 内所有形态的 semihosting 调用点（文本 `trap cfx*, 0x3FF`、`.if`/宏内、`.inc`、生成脚本），排除 `__pycache__`；给模式与 0 残留输出。
3. 与 `m19-integ-005` 协调：在收紧后的仿真上跑这 3 个探针 PASS；若 integ-005 未合入，先在本地用其分支验证。

## 验收（逐条贴真实 rc/输出）

1. 3 处改动 + 全仓扫描 0 残留（给模式/输出）。
2. 3 个探针在收紧后的仿真（或 integ-005 分支）PASS；H-MARK/S-MARK 构建各一。
3. **可达 FAIL**：把一处改回 `cfx_umon` ⇒ 收紧后仿真红；还原回绿。
4. 门控：`check-case-ledger`/`check-tests-index`/`validate-vectors`/`check-knowledge-refs`/`--data-only` rc=0。
5. 不改 RTL/spec；不升版本号；不提交 git；完成区 ≤20 行。

## 约束

独立 `git worktree`；**不提交 git**；与 integ-005 不同组件（tests vs qemu/gem5/chipyard）。

## 完成区

**测试结果**：5/5 门控 rc=0；探针 green/red/restore 均按预期（最终 rc=0）
**修改文件**：`tests/ee-vast/hmon_k0_vast.S`、`power_vast.S`、`smon_k0_vast.S`（各 1 行，均在 `.if *_MARK` 内）
**验收结果**：
- 3 处 `trap cfx_umon, 0x3FF00` → `trap cfx_hmon, 0x3FF00`（3 insertions/3 deletions，均不改变默认镜像）。
- 全仓扫描（`tests/`，排除 `__pycache__`）：`trap cfx*, 0x3FFxx` 非 hmon 残留 **0**；宏/生成器 `(SEMIHOST_TAG|0x3FF)` 非 hmon 残留 **0**；`signature.py SEMIHOST_CFXHA==3` **1**；`.if` 守卫由原文扫描覆盖，`.inc` 全为 `cfx_hmon`。
- 探针（收紧 qemu = integ-005 私有构建 md5 `8015f0b8…`，已快照入证据目录）：green rc=0、3/3 标记（power/hmon/smon）；注入 hmon 改回 `cfx_umon` ⇒ TIMEOUT、1/3 标记；还原（源 md5 不变）⇒ rc=0、3/3。
- 门控 rc：`check-case-ledger`/`check-tests-index`/`validate-vectors`/`check-knowledge-refs`/`--data-only` 全 **0**（`check-knowledge-refs` 于证据路径改写后复跑 rc=0）。
- 证据：运行期证据目录内的 `run.sh`（含 qemu-tight + probe_marks.py；逐项 PASS，rc=0）。
**新发现/坑**：`tests/unit/host/check_board_inst_exit.py:79` 的 semihosting 判定仍是旧口径 `cfxha != 63`（当前镜像全为 cfx_hmon 故不误判），建议随该 checker 触碰时改为 `cfxha == 3`；integ-005 仍是未提交分支，本次用其私有构建快照验证。
**遗留问题**：无（integ-005 合入后建议在其最终 qemu 上复跑本证据一次，不改本次结论）。

## 审阅记录

### 第 1 轮 engineer 自审

- 逐行审 3 处改动：均在 `.if *_MARK` 守卫内（默认镜像字节不变）；`cfx_hmon` = cfxha 3，符合 `contract-semihosting §1`；标记指针仍为 PA，注释未失效。
- 探针可达 FAIL：注入 `cfx_umon` 后 hmon 起不再短路（TIMEOUT），仅 power 标记到达，符合语义。
- 防造假：green/red/restore 均为真实 qemu 输出；红态为自然 TIMEOUT；还原靠重建而非改源，源 md5 前后一致。
- finding：无。判决：可标「待验收」。

### 第 1 轮 reviewer 验收

- 重跑（仓库根执行运行期证据目录内的 `run.sh`）⇒ **rc=1**：qemu-tight md5 `8015f0b8…` PASS；扫描 pattern1/pattern2 残留 0 PASS；探针 green rc=0 markers=3/3、red-inj TIMEOUT 1/3 FAIL-AS-EXPECTED、restore rc=0 3/3、源 md5 未变 PASS；门控 `check-case-ledger`/`check-tests-index`/`validate-vectors`/`--data-only` rc=0，**`check-knowledge-refs` rc=2**。
- 独立重跑 5 项门控：rc=0/0/**2**/0 与 `--data-only` rc=0；唯一红因 = 完成区第 49 行写了证据脚本的具体运行期路径（ISS-352，悬空 0）。门控 07:01 的日志副本为 PASS（具体路径 0），完成区 07:02:59 写入该路径后转红 ⇒ 交付态下「门控全 0」不成立（记录写完才跑门控）。
- 改动正确性：3 处均在 `.if *_MARK` 内；默认构建（无 MARK）HEAD 与 `9ce7aa1d1` 三件 `.o`/`.elf` md5 逐一对同，64 KiB BootROM `a29b6be7…` 两侧 `cmp` IDENTICAL。
- 独立全仓扫描（文本窗口 trap 84 行全 `cfx_hmon`；非 hmon 的 45 行 trap 全在 0x3FF00–0x3FFFF 之外；`SEMI_CALL`/`signature.inc`/`inst_test.inc` 与 `signature.py SEMIHOST_CFXHA=3` 均 hmon；`.inc` 无非 hmon）⇒ 残留 0。
- 独立注入：`tests/ee-vast/power_vast.S:64` 改回 `cfx_umon` 后重跑同一脚本 ⇒ **rc=1、4 failed**（扫描残留 1、green TIMEOUT 0/3、restore TIMEOUT 0/3）；`cp` 还原 md5 `f1bf75fb…` 复原，重跑仅剩 `check-knowledge-refs` 红。
- 独立抽 1 探针：仅 `SMON_MARK=1` 构建 + 同一收紧 qemu ⇒ rc=0、`K1 stage smon` 命中（power/hmon 无）。
- 约束：变更集 = 3 个 `.S`（`3d4de3a6a`）∪ 未跟踪任务书，无 spec/RTL/版本号；主树收审 `git status` 与开审一致；脚本在主工作树执行 rc=2 拒绝；注入用独立 `red-inj` 目录。
- 口径：3 处为 `rd16=0x04` SYS_WRITE0 阶段标记（`tests/unit/linux/check_k1.py` 消费 K1 stage 三标记），非「验 umon 向量」用例（后者用 `trap cfx_umon, 0/0x0123`，在窗口外）。
- integ-005 依赖：收紧补丁（`ha==DADAO_CFXHA_HMON(3) && immu18>=0x3FF00`）仍在 005 未提交分支，快照=其私有构建；005 最终实现若变化，3 处改动的正确性不变（依据 `contract-semihosting §1`），但 green/red 探针证据须在其最终 qemu 上复跑。
- **判决：Needs Revision** — 验收 4 不成立：`make check-knowledge-refs` rc=2（完成区第 49 行具体证据路径，ISS-352），完成区「门控全 0」与重跑不符。修法：该行改为「运行期证据目录内的 `run.sh`」、重跑该门控至 rc=0 并回填真实 rc；不改代码，其余项已达标。

### 第 2 轮 reviewer 验收

- 唯一返工点：完成区与全文均无具体运行期证据路径（正向 grep 无命中 rc=1）；5 项门控我方独立重跑 rc=0/0/0/0/**0**，`check-knowledge-refs` 输出「具体路径 0 / 悬空 0 / 结果: PASS」⇒ 回填的「全 0」真实。
- 证据脚本整跑 **rc=0**（`RESULT: 0 failed`）：扫描残留 0、探针 green 3/3、red-inj TIMEOUT 1/3、restore 3/3、收紧 qemu 快照 md5 `8015f0b8…`。
- 未改代码：3 个 `.S` md5 与第 1 轮一致（`03d5f87e…`/`f1bf75fb…`/`0d63a6e4…`），`trap cfx_umon, 0x3FF00` 残留 rc=1；完成区 10 非空行。
- 变更集 = `3d4de3a6a`+`8ace063df`（3 个 `.S` + 任务书，返工提交仅任务书 73 行）∪ status 空；主树开审/收审一致（`M tools/infra/check_writer_guards.py`、HEAD `4cbae36e8`）。
- **判决：Accepted**。

# m25-testcases-001: 修复 br.nz/br.z 语义注记并补 br.p INT64_MIN 边界

**模块**：testcases
**项目里程碑**：M25
**依赖**：无
**可并行分片**：否（同改 `tdd/inst/06-control-flow/` 与签名/台账生成物）
**预估**：30–60 min
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地

## 背景

用户 2026-12-21 复核 `br.*` 测试向量时指出两项问题：

1. `tdd/inst/06-control-flow/br.nz_riii_rd.S`、`br.nz_riii_rb.S`、`br.z_riii_rd.S`、`br.z_riii_rb.S` 第 2 行均混入错误注记「条件按**整 64 位有符号**判（不是 32 位符号扩展后的值）」。`br.nz`/`br.z` 是判零指令，不是有符号比较：按 `sdd/spec/SimRISC-06-控制流.md` §1 与其 IDL 块，判据分别是 `rd[rdHA] != 64'd0`（`br.nz_riii_rd`）、`rd[rdHA] == 64'd0`（`br.z_riii_rd`）、`rb[rbHA] != 64'd0`（`br.nz_riii_rb`）、`rb[rbHA] == 64'd0`（`br.z_riii_rb`），即按整 64 位判零/非零。
2. `tdd/inst/06-control-flow/br.p_riii_rd.S` 缺少 `INT64_MIN`（`0x8000000000000000`）边界测试。按 `sdd/spec/SimRISC-06-控制流.md` §1 与 IDL 块 `br.p_riii_rd`：条件 = 第 63 位为 0 且低 63 位不全为 0；`INT64_MIN` 第 63 位为 1 ⇒ 不成立。

对照：同文件族 `br.n_riii_rd.S`/`br.nn_riii_rd.S`/`br.np_riii_rd.S` 已有 `INT64_MIN` 语义用例；`br.p_riii_rd.S` 现有 semantic 仅覆盖 `1`、`INT64_MAX`、`0`、`-1`、`0x00000000FFFFFFFF`。

## 目标 / 范围

只改以下 5 个 `.S` 与生成物，不改宏、`tdd/inst.yaml`、`inventory.md`、spec/contracts、其它册：

1. 上述 4 个 `br.nz`/`br.z` 文件第 2 行：删除错误注记「条件按**整 64 位有符号**判（不是 32 位符号扩展后的值）」及其造成语病的前后拼接；语义判据写成与 SimRISC-06 IDL 一致的形式（`rd[rdHA] != 64'd0` / `== 64'd0`；`-rb` 版 `rb[rbHA] != 64'd0` / `== 64'd0`；整 64 位判零/非零）；保留原有 `rd0` 恒假/恒真、`rb0` 读出当前 IP 等正确说明。仅改第 2 行注释，不改用例/编码/点号。
   - 注意：`br.n_riii_rd.S`/`br.nn_riii_rd.S`/`br.p_riii_rd.S`/`br.np_riii_rd.S` 第 2 行的「整 64 位有符号」是有符号比较的正确描述，**不得改动**。
2. `br.p_riii_rd.S`：semantic 段补 1 条 `INT64_MIN` 边界用例 `TEST_BR1 <pt>, br.p, rd5, 0x8000000000000000, 0`（注释 `INT64_MIN ⇒ 不成立`）；点号重排为全文件连续唯一 1..15（原 8..14 顺延，overlap/rd0/boundary/fault 点号与对应标签同步顺延；`.text` 布局与落点期望不变）。
3. 重生成入库数据（禁手改）：
   - `make inst-signature-data`（更新 `tdd/data/inst-signature/{expected.tsv,inputs.sha256}`）
   - `python3 tdd/tools/check_case_ledger.py --write`（必要时更新 `tdd/case-ledger.tsv`）
   期望值按 `sdd/spec/SimRISC-06` 独立推导（不从模拟器实测反推）。

## 验收标准

1. 5 个 `.S` 改动仅限上述范围：4 个 `br.nz`/`br.z` 第 2 行不再含「整 64 位有符号」错误注记且判据表达式与 SimRISC-06 IDL 一致；`br.p_riii_rd.S` 含 `INT64_MIN`（`0x8000000000000000` ⇒ 不成立）用例、点号 1..15 连续唯一；其余 4 个有符号 `br.*` 文件未被改动；无任务号/运行期路径/辩解型注释（遵循 `AGENTS.md` §9）。
2. 生成物按 `make inst-signature-data` / `check_case_ledger.py --write` 重生成并验证幂等；`python3 tdd/tools/inst/check_inst_sig.py --data-only` rc=0；`sha256sum -c tdd/data/inst-signature/inputs.sha256` 全 OK；`make check-vectors` rc=0；`make check-case-ledger` rc=0。
3. `make check-inst-asm` rc=0（全部 275/275 镜像 PASS；记录受影响 5 镜像的检查点数/字节数）。
4. 受影响 5 镜像在 `qemu`、`gem5`、`chipyard` 三平台实跑 PASS（`tdd/ee-tiny/run_inst_tiny.py --vectors tdd/inst/06-control-flow --id <受影响 id> --platforms chipyard,qemu,gem5`；若某平台环境不可用，保留现场并如实记录原因与替代证据，不得伪报 PASS）。
5. 可达 FAIL 注入（独立 phase 目录；`cp`+md5 还原、`git diff --name-only` 非空确认）：
   - `br.p` 新增 `INT64_MIN` 用例初值改为成立侧（或期望改错）⇒ 对应镜像失败并点名该检查点；
   - 至少一个 `br.nz`/`br.z` 第 2 行回退错误注记 ⇒ 文本断言 FAIL；
   - 还原后回绿，md5 对账一致。
6. 一键证据脚本落运行期证据目录内的 `run.sh`：默认段与注入段均 rc=0；主工作树执行拒绝 rc=2；变更集 = 未提交 ∪ `$BASE..HEAD`（`BASE=$(git merge-base HEAD master)`）仅含本任务声明文件。
7. 门控 rc=0：`check-inst-headers`、`check-inst-macro-scope`、`check-tests-index`、`check-knowledge-refs`、`check-dirs`、`check-manifests-guard`、`check_task_number_refs.py --check`、`check_milestone_residue.py --check`、`make check`（既有基线红按逐行 diff 归因，非本任务引入须写明）。完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮 engineer 自审写入本任务书。

## 约束

- 允许改：上述 5 个 `.S`、`tdd/data/inst-signature/{expected.tsv,inputs.sha256}`、`tdd/case-ledger.tsv`（若现场派生变化）、本任务书；不改宏/其它册/`tdd/inst.yaml`/`inventory.md`/`sdd/spec`/`sdd/contracts`/sdd 代码。
- 不 commit、不 push；临时目录按 `AGENTS.md` §8；注入还原禁 `git checkout/restore/stash`；日志命名按 `AGENTS.md` §8。
- 若 `br.p` 新增用例导致 `.text` 布局/落点冲突，先按 `tests_inst_tiny.lds` 断言定位并调整，不放松断言。

## 完成区

**测试结果**：通过 29/29（运行期证据目录内的 `run.sh`，默认段+注入段 rc=0；主工作树执行拒绝 rc=2）。
**修改文件**：`tdd/inst/06-control-flow/{br.nz_riii_rd,br.nz_riii_rb,br.z_riii_rd,br.z_riii_rb,br.p_riii_rd}.S`、`tdd/data/inst-signature/{expected.tsv,inputs.sha256}`、`tdd/case-ledger.tsv`、本任务书。
**验收结果**：
- 5 个 `.S`：4 个 br.nz/br.z 第 2 行判据与 SimRISC-06 IDL 一致（`rd[rdHA] !=/== 64'd0`、`rb[rbHA] !=/== 64'd0`），错误注记已删，rd0/rb0 说明保留；`br.p_riii_rd.S` 补 `INT64_MIN ⇒ 不成立`（点 8），点号连续唯一 1..15；br.n/br.nn/br.np 未动，br.p 第 2 行与 BASE 一致。
- 生成物：`make inst-signature-data`、`check_case_ledger.py --write` rc=0 且二次重生成 md5 不变；`check_inst_sig.py --data-only` rc=0；`sha256sum -c inputs.sha256` 287 OK/0 non-OK；`make check-vectors` rc=0（156/156 identities，275 carriers）；`make check-case-ledger` rc=0（6029 条）。
- `make check-inst-asm` rc=0：275/275 镜像 PASS（654 例）；受影响 5 镜像：br.nz_riii_rd/br.nz_riii_rb/br.z_riii_rd/br.z_riii_rb = 12 检查点 / 96 B，br.p_riii_rd = 13 检查点 / 104 B。
- 三平台（chipyard,qemu,gem5）：上述 5 镜像 5/5 PASS，三平台均 rc=0 且签名流一致（96/96/96 B、96/96/96 B、104/104/104 B、96/96/96 B、96/96/96 B）。
- 注入：br.nz_riii_rd 第 2 行回退错误注记 ⇒ 文本断言 rc=1 FAIL；br.p `INT64_MIN` 用例初值改成立侧 ⇒ `run_inst_tiny` rc=1、qemu rc=8（点 8）；均 `cp` 备份 + md5 对账还原，还原后文本断言 rc=0、br.p qemu rc=0 回绿。
- 门控：check-inst-headers / check-inst-macro-scope / check-tests-index / check-dirs / check-manifests-guard / check_task_number_refs.py --check / check_milestone_residue.py --check 全 rc=0；按变更集口径（未提交 ∪ BASE..HEAD）仅含声明文件。
- 已知基线红：`check-knowledge-refs` 脚本 rc=1（`make check-knowledge-refs` 包装 rc=2；`discussing.md:15 contract-uart.md` 悬空），与 BASE 逐行 diff 相同（base_rc=1/cur_rc=1/diff_rc=0）；`make check`/`make -k check` 仅此一项红（rc=2），非本任务引入。
**新发现/坑**：
- `make validate-vectors` 在当前 Makefile 无此目标（rc=2，No rule to make target）；现行目标为 `make check-vectors`（rc=0）。
- 注入「回退到 BASE 第 2 行」会使该文件与 HEAD 相同、从单个文件 git diff 消失；注入有效性应以 md5 变化 + 整体 `git diff --name-only` 非空确认（本脚本已按此实现）。
- 基线红 `check-knowledge-refs` 使用 `--root` 归档 BASE 后逐行 diff 归因，已确认非本任务引入。
**遗留问题**：无（已知基线红及 `validate-vectors` 目标名差异见上，非本任务引入）。

## 审阅记录

### 第 1 轮 engineer 自审

审查范围：5 个 `.S` 改动、3 个生成物、任务书；逐行核对 SimRISC-06 §1 与 IDL 块、`AGENTS.md` §9、`AGENTS.md` §4 反例门控。
- 逻辑：br.p 新增 INT64_MIN（位 63=1）期望 0 与 IDL `rd[rdHA][63]==0 && [62:0]!=0` 一致；点号顺延后 1..15 无重复，`.org` 布局与落点期望未变，全镜像 13 检查点/104 B。
- 注释：仅第 2 行事实契约，未留任务号/日期/辩解句；br.n/br.nn/br.np 与 br.p 第 2 行未动。
- 防造假：证据脚本实际输出 29 项 PASS；生成物幂等由 md5 前后比对；注入均 md5 对账还原；门控真实退出码已核。
| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 证据脚本 br.p INT64_MIN 行比对漏前导 tab | ✅已修 | 行比较改 `lstrip()` | 运行期脚本默认段文本断言 rc=0 |
| F2 注入回退 BASE 第 2 行后该文件从 `git diff --name-only` 消失，单文件路径断言误报 no-op | ✅已修 | 注入有效性改为 md5 变化 + 整体 `git diff --name-only` 非空 | run.sh PASS=29 FAIL=0 |
| F3 `make validate-vectors` 无此目标 | ✅已修（绕行） | 改用现行 `make check-vectors` | stdout 156/156 identities, 275 carriers, rc=0 |
判决：全部 finding 已修/绕行，无未修项；状态改 `待验收`。

### 第 1 轮 architect 提交与文件集审核（2026-12-21）

- 档位：`**状态** = 待验收`（reviewer 尚未判决）⇒ **WIP 提交**；分支 `m25-testcases-001`，**未 push**。
- 提交号：`cd95993c4a6b551a31c6bbf3927f60b37e5a0e9c` — `WIP: m25-testcases-001 修复 br.nz/br.z 语义注记并补 br.p INT64_MIN 边界（待验收）`，9 文件 / +60 −35。
- 文件集对账（`git diff --cached --name-only` ↔ 完成区「修改文件」）：**逐项一致，无漏提/多提/越界**——5 个 `.S`（`br.nz_riii_rd`/`br.nz_riii_rb`/`br.z_riii_rd`/`br.z_riii_rb`/`br.p_riii_rd`）+ 2 生成物（`expected.tsv`/`inputs.sha256`）+ `case-ledger.tsv` + 本任务书 = 9 文件；未暂存/未跟踪为 0。
- 注释合规（`AGENTS.md` §9）：4 个 br.nz/br.z 第 2 行错误注记删除、判据与 SimRISC-06 IDL 一致（`rd[rdHA] !=/== 64'd0`、`rb[rbHA] !=/== 64'd0`）；`br.p_riii_rd.S` 补 `INT64_MIN ⇒ 不成立`（点 8）并点号重排 1..15 连续唯一；br.n/br.nn/br.np 与 br.p 第 2 行「整 64 位有符号」未动；无任务号/日期/辩解句（`check-task-number-refs` rc=0）。
- 门控：check-manifests-guard rc=0 · check-dirs rc=0 · check-task-number-refs rc=0 · check-milestone-residue rc=0 · check-case-ledger rc=0（6029 条）· check-tests-index rc=0（521 条）。
- 已知基线红：`check-knowledge-refs` rc=2（悬空 `.tao/knowledge/discussing.md:15 contract-uart.md`）；该文件不在本变更集（`git diff --name-only $BASE..HEAD` 为空）、与 BASE 第 15 行逐行相同，属预存、非本任务引入。

### 第 1 轮 reviewer 验收（2026-12-21）

**重跑记录**（任务 worktree 内执行，rc 为命令自身退出码）：
- 证据脚本「运行期证据目录内的 `run.sh`」：主工作树执行 ⇒ **rc=2 拒绝**；任务树执行 ⇒ **rc=0**（`PASS=29 FAIL=0`，默认段+注入段）
- `make check-inst-asm` ⇒ rc=0：**275/275 镜像、654 例**；受影响 5 镜像 = br.nz/br.z ×4 各 **12 检查点 / 96 B**、br.p **13 检查点 / 104 B**
- `python3 tdd/tools/inst/check_inst_sig.py --data-only` ⇒ rc=0（275 镜像 / 4809 槽）；`sha256sum -c tdd/data/inst-signature/inputs.sha256` ⇒ rc=0（**287 OK / 0 non-OK**）
- `make check-vectors` ⇒ rc=0（156/156 identities、275 carriers）；`make check-case-ledger` ⇒ rc=0（6029 条）
- 5 镜像 × chipyard,qemu,gem5 ⇒ rc=0，**5/5 PASS**（三平台字节 96×4 / 104 一致）
- 门控：check-inst-headers / check-inst-macro-scope / check-tests-index / check-dirs / check-manifests-guard / `check_task_number_refs.py --check` / `check_milestone_residue.py --check` 全 rc=0
- `make check` ⇒ rc=2，唯一红 = check-knowledge-refs（1 悬空 `discussing.md:15 contract-uart.md`）；与 BASE 逐行 diff **0 字节**、该文件不在变更集 ⇒ 预存基线红
- `make validate-vectors` ⇒ rc=2（Makefile 无此目标）⇒ 见 F1

**独立注入（reviewer 自选，非脚本内注入；均 `cp` 备份 + md5 对账还原）**：
- br.p 点 8 期望 0→1（期望改错）⇒ `run_inst_tiny --platforms qemu` **rc=1、guest rc=8 点名点 8**；还原 md5=`dbff9691…` 后 rc=0、104 B 回绿
- br.z_riii_rd 第 2 行回退 BASE 错误注记 ⇒ 重跑同一 `run.sh` **rc=1**（文本断言点名该行；连带 inputs.sha256 幂等 FAIL）；还原 md5=`da071733…` + 重生成 ⇒ 树干净、`run.sh` rc=0（29/0）

**约束核验**：变更集（未提交 ∪ `$BASE..HEAD`）= 9 文件与完成区「修改文件」逐项一致、无越界；4 个 br.nz/br.z 第 2 行判据与 SimRISC-06 IDL 一致（`rd[rdHA]`/`rb[rbHA]` `!=/== 64'd0`）、错误注记已删、rd0/rb0 说明保留；br.n/br.nn/br.np 与 br.p 第 2 行与 BASE 相同；br.p 点号 **1..15 连续唯一**、`INT64_MIN`（位 63=1 ⇒ 不成立）与 IDL `rd[rdHA][63]==0 && [62:0]!=0` 一致；生成物重生成幂等（md5 不变）；无任务号/日期/辩解型注释、无运行期/宿主路径；完成区 17 行、本记录 ≤40 行；留痕提交号 `cd95993c4a6b551a31c6bbf3927f60b37e5a0e9c`、HEAD `0fa70319d1f3fd8a410faceefcaf8691acacb869` 与 `git cat-file -t` 对账一致。

**F1（文档级，不阻断）**：任务书验收 2 写 `make validate-vectors rc=0`，该目标在现行 Makefile 不存在（实测 rc=2）；现行等价门控 `make check-vectors` rc=0（156/156）。属任务书措辞过时，建议收尾提交改名，不影响判定。

**判决：Accepted**（F1 由 architect 收尾提交修正）。

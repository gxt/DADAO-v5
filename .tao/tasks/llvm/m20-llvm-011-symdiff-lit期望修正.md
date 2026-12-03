# m20-llvm-011: LLVM lit `symdiff-imm-err.s` 期望串修正（对齐汇编器实际输出）

**模块**：llvm
**项目里程碑**：M20
**依赖**：无（承接 `ISS-m20-553`；先例 `m20-llvm-009`（lit 期望对齐）已合入，非阻塞）
**可并行分片**：是（只动 `tests/unit/llvm/lit/MC/DADAO/symdiff-imm-err.s` 及可能的同类 lit 行 + `issues-m20.yaml`；与 LLVM 组件源码/补丁类任务不相交）
**预估**：30 min
**档位**：小改（复核 ≤20 min）
**状态**：待验收
**执行环境**：本地

## 背景（ISS-m20-553，P3）

`m20-testcases-047`（提交 `6ce5bcd5a`）把 `symdiff-imm-err.s` 的 4 处 `ERR-NEXT` 期望串中**逗号后的空格删掉**（`rb1, . - _start` → `rb1,. - _start` 等），但汇编器/集成汇编器实际打印 `rb1, .`（逗号后带空格，与源操作数书写一致）。`m20-llvm-010` 全量 lit 191/192，唯一红即此；该文件与 master 逐字相同、master 与私有工具链 `llvm-mc` stderr `diff` 为空 ⇒ 非 010 引入，属 testcases 侧期望漂移。

**处置**：testcases/lit 侧按实际输出修正期望（不改 MC 输出、不放宽断言），并给「修正前红 → 修正后绿」真实输出。

## 范围

1. `tests/unit/llvm/lit/MC/DADAO/symdiff-imm-err.s` 的 4 处 `ERR-NEXT` 期望（第 17/23/25/27 行）恢复逗号后空格：
   - `{{.*}}aip.si{{.*}}rb1,. - _start` → `{{.*}}aip.si{{.*}}rb1, . - _start`
   - `{{.*}}add.si{{.*}}rb3,. - _start` → `{{.*}}add.si{{.*}}rb3, . - _start`
   - `{{.*}}add.si{{.*}}rb4, rb4,. - _start` → `{{.*}}add.si{{.*}}rb4, rb4, . - _start`
   - `{{.*}}set.zw{{.*}}rb6, wp0,. - other` → `{{.*}}set.zw{{.*}}rb6, wp0, . - other`
   以 `llvm-mc`/`clang` 现场 stderr 为准（先确认现场输出，不手改反推）。
2. 顺带全仓扫同类「期望与 mc 输出空格/格式不符」的 lit 行（`tests/unit/llvm/lit/**`），只改**明显同类**（逗号后空格、操作数回显格式）且经现场输出验证的，不批量放宽断言。
3. 关闭 `ISS-m20-553`：`.tao/knowledge/issues-m20.yaml` 该项 `status: closed`、`closed_in: M20`、`resolved_by: m20-llvm-011`，并 `python3 tools/infra/check_issues.py --update` 重写基线。
4. **不改** LLVM 源码/补丁、`contracts/`、`spec/`、`.tao/contracts/`、`Makefile`、MC 输出、其它 lit 用例（除同类修正外）。

## 验收

1. 修正前跑该 case 红：`$(LIT_BIN) tests/unit/llvm/lit/MC/DADAO/symdiff-imm-err.s -v`（或经 `make check-lit`）贴真实 rc 与失败点（FileCheck `ERR-NEXT` 失配）。
2. 修正后 `make check-lit` **192/192** 全绿 rc=0。
3. 注入：把期望改回旧串（去逗号后空格）⇒ 该 case 红（贴 rc）；`cp`+md5 还原 ⇒ 回绿。
4. `check-case-ledger`、`check-patch-tree`、`check-component-changelog` rc=0；`python3 tools/infra/check_issues.py` rc=0。

## 约束

- 独立 worktree（分支 `m20-llvm-011`）；不提交 git；证据脚本 = 运行期证据目录内 `run.sh`；完成区 ≤30 行、无运行期路径。
- 期望以现场 `llvm-mc`/`clang` 输出为准（不改 MC 输出、不放宽断言）；还原一律 `cp`+md5；禁 `git checkout`/`restore`/`stash`。
- 不升版本号；不改 `spec/`/`.tao/contracts/`/`Makefile`。

## 完成区

**测试结果**：修正后 `make check-lit` 192/192 绿 rc=0（计数现场解析，passed==discovered）；修正前该 case rc=1（FileCheck `ERR-NEXT` line 17 失配 `rb1,.` vs 实际 `rb1, .`）。注入（改回旧串，md5 `d7197963…`，与 HEAD 逐字节相同）⇒ rc=1 红；`cp`+md5 还原（`8329f840…`）⇒ 回绿。
**修改文件**：`tests/unit/llvm/lit/MC/DADAO/symdiff-imm-err.s`（第 17/23/25/27 行 4 处 `ERR-NEXT` 恢复逗号后空格）、`.tao/knowledge/issues-m20.yaml`（`ISS-m20-553` → closed/closed_in M20/resolved_by m20-llvm-011）、`manifests/issues-counts.lock.toml`（`--update` 重写：m20 open 26→25、closed 120→121）。
**验收结果**：`run.sh` rc=0（默认段：mc stderr 4 条渲染逐条命中、4 条 `ERR-NEXT` 逐条唯一匹配、单 case PASS、192/192、同类扫描 0 行、4 个门控 rc=0、ISS 关闭校验 PASS）；`run.sh --inject` rc=0（备份 md5 一致 → 注入改文件 → case rc=1 且日志 FAIL → 同类扫描 4 行 → 还原 md5 与备份一致 → 回绿）。`check-patch-tree`：`12 patch set(s), 480 patches OK`，无 problem/mismatch。`check_issues`：48 open / 143 closed / 191 entries。
**复核**：第 1 轮 Accepted（2026-12-04；192/192、独立注入 rc=1/还原 rc=0、现场 stderr `cat -A` 逐字一致）
**新发现/坑**：① 注入「旧串」恰好等于 HEAD 内容 ⇒ 注入后 `git diff` 反而变空，**不能用 diff 非空判注入生效**，须 md5 对比（已修脚本）；② 同类扫描结论：`@@` 风格全仓仅这 4 行；`; CHECK*` 风格另有 27 行贴邻逗号但属前缀匹配、均 PASS、不改；`encoding: [0x22,0x04,…]` 字节注释内（该处本就不带空格）不属同类、不改；`m4-roundtrip.s` 的 `@norm` 无空格形式是给独立 oracle 的归一化标注，非 lit 期望；③ MC 的诊断回显是**源行原文**（caret 下划线），故期望串必须与 `.s` 书写逐字一致，删空格必然失配。
**遗留问题**：注入段 `inject-scan.txt` 未落盘（`run.sh --inject` 未读该参数，断言走 stdout、FAIL 路径可达），留痕缺口、不阻断（第 1 轮 Accepted）。

## 审阅记录

### 第 1 轮 engineer 自审（2026-12-04）

逐行审查 `symdiff-imm-err.s` 4 行改动与 `run.sh`：期望串取自现场 `llvm-mc` stderr（`aip.si  rb1, . - _start` 等 4 条，`cat -A` 确认无行尾空格），非由旧值反推；未触碰 MC 输出/源码/契约/版本号。`run.sh` 各断言均有可达 FAIL 路径，计数现场解析。

| finding | 处置 | 改了什么 | 复验证据 |
| --- | --- | --- | --- |
| `git diff` 非空判注入失效（注入内容 == HEAD） | ✅已修 | 改判 md5：注入前/后不等 | `injection changed the file (8329f840… -> d7197963…)` |
| 同类扫描正则首版漏匹配（`\]` 误写） | ✅已修 | 扫描并入 `run.sh`，仅 `<alnum}>,<非空格>` 且排除 `encoding: [` | 默认段 0 行 / 注入段 4 行 |

### 第 1 轮 reviewer 验收（2026-12-04）

**重跑**：仓库根执行运行期证据目录内 `run.sh` → `checks failed: 0`、rc=0；同目录 `run.sh --inject` → `checks failed: 0`、rc=0；其 `lit-all.log` 现场解析 `Total Discovered Tests: 192 / Passed: 192 (100.00%)`；同一脚本在主工作树执行 → `refusing to run in the main worktree`、rc=2（仓库根判据成立）。
**独立反例注入**（我自己 `cp`+md5，不采信脚本自检）：`8329f840…` → 注入旧串 → `d7197963…`（等于 HEAD 版本 md5，即修正前状态）→ `llvm-lit <该 case> -v` rc=1、`FAIL: DADAO-MC :: symdiff-imm-err.s`、`:17:14: error: ERR-NEXT: expected string not found in input` → `cp` 还原 → `8329f840…` → rc=0、`PASS`。
**修正依据**：我现场跑 `llvm-mc --triple=dadao-unknown-elf -filetype=obj`，stderr 经 `cat -A`（行尾 `$` 前无空格）为 `aip.si  rb1, . - _start`、`add.si  rb3, . - _start`、`add.si  rb4, rb4, . - _start`、`set.zw  rb6, wp0, . - other`，与第 17/23/25/27 行期望逐字一致 ⇒ 取自现场输出，非反推硬凑。
**门控（我自己跑）**：`check-case-ledger` rc=0（现场 5902 条，清单==现场派生）；`check-patch-tree` rc=0（`12 patch set(s), 480 patches OK`，无 problem/mismatch）；`check-component-changelog` rc=0（PASS，44 项）；`check_issues` rc=0（48 open / 143 closed / 191 entries）；`check-knowledge-refs` rc=0（0 具体运行期引用）。
**同类扫描**：`@@` 风格贴邻逗号行 = 0（注入时恰 4）；`encoding: [` 字节数组 107 行、`@@ Encoding:` 公式 14 行均无贴邻逗号且非本类；`@norm` 由 `tools/testcases/validate_mc_vectors.py` 消费、非 FileCheck 期望；192/192 全绿 ⇒ 无第二处「期望与输出不符」。
**范围**：`git status --porcelain -uall` 仅 4 文件（.s 4 行 + issues yaml + counts lock + 任务书）；master 树 status 空；`llvm-mc` mtime 2026-12-04 01:15 早于本分支建册 02:58 ⇒ MC 输出未动；无 `spec/`/`contracts/`/`Makefile`/版本号改动；双方均未提交 git。
**finding（文档级，不阻断）**：完成区「其余 `X,Y` 命中全在 `encoding: [` 内」只对 `@@` 子集成立——脚本扫描要求行首 `@@`，lit 目录另有 27 行 `; CHECK*` 风格贴邻逗号（6 个 `.ll`，均 PASS），非同类、不改正确，但措辞应收敛为「`@@` 风格全仓仅这 4 行」；另注入段 `inject-scan.txt` 未落盘（脚本未读该参数），断言走 stdout、FAIL 路径可达，属留痕缺口。
**判决：Accepted** —— 验收 1–4 与全部硬约束在我的重跑下通过；上述 finding 由 architect 收尾改措辞。


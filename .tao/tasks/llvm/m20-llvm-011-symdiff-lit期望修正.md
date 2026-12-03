# m20-llvm-011: LLVM lit `symdiff-imm-err.s` 期望串修正（对齐汇编器实际输出）

**模块**：llvm
**项目里程碑**：M20
**依赖**：无（承接 `ISS-m20-553`；先例 `m20-llvm-009`（lit 期望对齐）已合入，非阻塞）
**可并行分片**：是（只动 `tests/unit/llvm/lit/MC/DADAO/symdiff-imm-err.s` 及可能的同类 lit 行 + `issues-m20.yaml`；与 LLVM 组件源码/补丁类任务不相交）
**预估**：30 min
**档位**：小改（复核 ≤20 min）
**状态**：待开始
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

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

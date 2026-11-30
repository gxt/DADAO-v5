# m20-integ-008: 工具/门控小修 A 批（007 二次复核 ≤30 min 项，不涉 tests/arch 代码与 components）

**模块**：integ
**项目里程碑**：M20
**依赖**：`m20-integ-007`（全量 issue 二次复核，已给出逐条现码证据/落点/预估）
**可并行分片**：否（同目录单写者；同属「小修」一条任务书收口）
**预估**：3–4 h（组内逐条 10–40 min，合计 ~4.4 h × 0.6 ≈ 2.6 h，加证据 run.sh 与门控重跑余量 → 3–4 h）
**档位**：小改（≤3 文件/单点语义为主，复核 ≤20 min；含 2 条多文件，整体按中改 ≤40 min 复核）
**状态**：待开始
**执行环境**：本地

## 背景

`m20-integ-007` 把 44 条 open issue 判为「可自动处理」。本批收其中**≤30 min、且不触碰 `tests/arch/**` 代码与 `components/**`** 的工具/文档/门控小修。范围：`tools/**`、`docs/**`、`.tao/**`、`idl/docs`、`idl/tools`、`Makefile`、`tests/ee-user/**`、`tests/unit/linux/**`（仅文档/常量级）。**禁动**：`tests/arch/**` 的代码/载体、`components/**`。

## 接口规范（逐条：id → 现码证据 → 要改的文件:行 → 验收命令）

| id | 现码证据（file:line） | 要改 | 验收命令（可贴 rc） |
| --- | --- | --- | --- |
| ISS-left-002 | `idl/docs/trace-format.md:78` 引全仓不存在的 `check_trace_parity.py` | 该行改为运行期工具名或不指名 | `grep -n check_trace_parity idl/docs/trace-format.md` ⇒ 0 命中 |
| ISS-407 | `.tao/knowledge/lessons.md` 无该条 | 补一行「声明左右/先后/边界须由探针 dump 证明两侧状态不同」后关 | `grep -n '探针 dump' .tao/knowledge/lessons.md` ⇒ 命中 |
| ISS-449 | `tools/llvm/check-width-sizes.py:76` 自建 `/tmp/opencode/LLVM-130t` scratch；`tools/infra/check_temp_dirs.py:64` `_TASK_ID` 只认 `mNN-*`、无门控白名单 | 门控收尾 `rmdir` 或 check_temp_dirs 登记门控自有目录 | 复跑受影响门控后 `ls -d /tmp/opencode/{INFRA-102t,INFRA-106t,LLVM-130t,TESTCASES-085t}` ⇒ 无空目录残留；`python3 tools/infra/check_temp_dirs.py` rc=0 |
| ISS-372 | `tests/ee-user/run_gem5se_pool_user.py:86-87`（目录绑 m13-testcases-005）、`:192`（键只有 case）、`:714`（driver_md5 取主控机）；全仓零引用 | **归档退役**（零引用，首选）；若保留则键改 `(case,link_mode)`+目录参数化+指纹取节点侧 | `grep -rn run_gem5se_pool_user tools/ tests/ Makefile` ⇒ 仅本 issue 与归档；或保留后 `python3 -c 'import ast; ast.parse(...)'` 通过 + 现场键含 link_mode |
| ISS-m20-031 | `tools/infra/check_run_artifacts.py:216-238`（check_a2）无年龄/`.inprogress` 豁免 | A2 加「mtime<10 min 或存在 `.inprogress` ⇒ 跳过」，保留陈旧空目录判据 | 造一个带 `.inprogress` 的半写目录 → `python3 tools/infra/check_run_artifacts.py` 不报 A2；删标记后仍报 |
| ISS-m20-034 | `tests/ee-user/run_libc_test_smoke_user.py:33` DRIVER 指向不存在的 `run_libc_test_user_suite.py`；`:39` import 命中 `tools/testcases/run_libc_test_user_suite.py`（import 期 runpy ⇒ SystemExit） | DRIVER/import 指向 `tests/ee-user/run_libc_test_user.py` 并改 importlib 显式加载 | `make check-tset-libc-smoke` 代表数 = 类别数（非 337），`--filter` 生效 |
| ISS-m20-037 | `tests/arch/vast-arch-inventory.md:135` cfx4 段仍写 `cg8 rc8 ptw_enable`，无 0.8.1 后 `PTWFAULT + cg8 rc4` | 同步该段（**仅文档**，不动 tests/arch 代码） | `grep -n 'cg8 rc8' tests/arch/vast-arch-inventory.md` ⇒ 0；出现 `PTWFAULT`+`cg8 rc4` |
| ISS-m20-046 | `tests/unit/linux/check_k0.py:952` phase_series 直接跑 apply-series、无 token；`Makefile` `_locked-check-linux-k0` 起手未 export | 门控起手 `export DADAO_SHARED_SOURCE_OWNER=gate-sole-writer` + `docs/Process-07` 写明「L2/L3 跑批 = sole writer 合法场景」 | `make check-linux-k0`（不带环境变量）K12 不再红；`grep -n sole writer docs/Process-07` 命中 |
| ISS-451 | `qemu 源树 scripts/qemu-version.sh:12` 用 `git describe --dirty`；nodes.md/Process-07 无「基线 md5 须干净树」条款 | `docs/` + `.tao/knowledge/nodes.md` 加一句「基线 md5 须在干净树取」 | `grep -n '干净树' docs/ .tao/knowledge/nodes.md` ⇒ 命中 |
| ISS-543 | `idl/tools/idl_qemu_trace.py:201` `table_off = 0xE000`，8 KiB BootROM 迁后应为 0x1F00 | 同口径改 0x1F00 + 跑一次 idl_exec/four_way 复验 | `grep -n 'table_off' idl/tools/idl_qemu_trace.py` ⇒ 0x1F00；`idl_exec_trace`/`idl_four_way` rc=0 |

## 验收标准

1. 逐条跑通上表「验收命令」，贴真实 rc 与关键输出（禁转述/估算）。
2. **每条须有可达 FAIL 自证**：改坏 → 红（贴 rc）→ `cp` 备份 + md5 对账还原 → 绿。证据 `run.sh` 固定在运行期证据目录内。
3. 范围对账：`git status -uall` 只含上表列出的文件 + 任务书；无 `tests/arch/**` 代码、无 `components/**` 改动。
4. 收尾跑受影响门控：`python3 tools/infra/check_issues.py`、`check-knowledge-refs`、`make check-tset-libc-smoke`（如涉 m20-034）rc=0。

## 约束

独立 worktree（分支 = `m20-integ-008`）；不提交 git；还原一律 `cp`+md5；完成区 ≤30 行、无运行期路径；**新发现按 `ISS-m20-053` 起登记**（不得与主会话/并行任务撞号）；**与 `m20-integ-009`/`m20-testcases-034` 无同目录写者冲突**（本批只碰 tools/infra、tools/llvm、tests/ee-user、tests/unit/linux、docs、Makefile、idl，均不与 033 的 `tests/arch/**`、`tools/chipyard/**`、`tools/integ/cfx3/**` 重叠）。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

#### 第 1 轮 engineer 自审
（待填）

#### 第 1 轮 reviewer 验收
（待填）

# m20-integ-008: 工具/门控小修 A 批（007 二次复核 ≤30 min 项，不涉 tests/arch 代码与 components）

**模块**：integ
**项目里程碑**：M20
**依赖**：`m20-integ-007`（全量 issue 二次复核，已给出逐条现码证据/落点/预估）
**可并行分片**：否（同目录单写者；同属「小修」一条任务书收口）
**预估**：3–4 h（组内逐条 10–40 min，合计 ~4.4 h × 0.6 ≈ 2.6 h，加证据 run.sh 与门控重跑余量 → 3–4 h）
**档位**：小改（≤3 文件/单点语义为主，复核 ≤20 min；含 2 条多文件，整体按中改 ≤40 min 复核）
**状态**：已验证
**执行环境**：本地

## 背景

`m20-integ-007` 把 44 条 open issue 判为「可自动处理」。本批收其中**≤30 min、且不触碰 `tests/arch/**` 代码与 `components/**`** 的工具/文档/门控小修。范围：`tools/**`、`docs/**`、`.tao/**`、`idl/docs`、`idl/tools`、`Makefile`、`tests/ee-user/**`、`tests/unit/linux/**`（仅文档/常量级）。**禁动**：`tests/arch/**` 的代码/载体、`components/**`。

## 接口规范（逐条：id → 现码证据 → 要改的文件:行 → 验收命令）

| id | 现码证据（file:line） | 要改 | 验收命令（可贴 rc） |
| --- | --- | --- | --- |
| ISS-left-002 | `idl/docs/trace-format.md:78` 引全仓不存在的 `check_trace_parity.py` | 该行改为运行期工具名或不指名 | `grep -n check_trace_parity idl/docs/trace-format.md` ⇒ 0 命中 |
| ISS-407 | `.tao/knowledge/lessons.md` 无该条 | 补一行「声明左右/先后/边界须由探针 dump 证明两侧状态不同」后关 | `grep -n '探针 dump' .tao/knowledge/lessons.md` ⇒ 命中 |
| ISS-449 | `tools/llvm/check-width-sizes.py:76` 自建 `<运行期临时目录>/LLVM-130t` scratch；`tools/infra/check_temp_dirs.py:64` `_TASK_ID` 只认 `mNN-*`、无门控白名单 | 门控收尾 `rmdir` 或 check_temp_dirs 登记门控自有目录 | 复跑受影响门控后 `ls -d <运行期临时目录>/{INFRA-102t,INFRA-106t,LLVM-130t,TESTCASES-085t}` ⇒ 无空目录残留；`python3 tools/infra/check_temp_dirs.py` rc=0 |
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

独立 worktree（分支 = `m20-integ-008`）；不提交 git；还原一律 `cp`+md5；完成区 ≤30 行、无运行期路径；**新发现按 `ISS-m20-054` 起登记**（不得与主会话/并行任务撞号）；**与 `m20-integ-009`/`m20-testcases-034` 无同目录写者冲突**（本批只碰 tools/infra、tools/llvm、tests/ee-user、tests/unit/linux、docs、Makefile、idl，均不与 033 的 `tests/arch/**`、`tools/chipyard/**`、`tools/integ/cfx3/**` 重叠）。

## 完成区

**测试结果**：证据脚本 PASS 55/0（逐条注入→红→cp+md5 还原→绿）；`make check`（L1）PASS rc=0；`check-linux-k0` 146/146、`check-idl` 274/274、`check-tset-libc-smoke` 类别 5/代表 5、`check_issues` rc=0、`check-knowledge-refs` rc=0、`check-run-artifacts` rc=0、`check-width-sizes` 15/15、`check-temp-dirs` rc=0。
**修改文件**：`.tao/tasks/integ/m20-integ-008-工具门控小修A批.md`、`idl/docs/trace-format.md`、`.tao/knowledge/lessons.md`、`tools/llvm/check-width-sizes.py`、`tools/infra/check_temp_dirs.py`、`tests/ee-user/run_gem5se_pool_user.py`（删）、`tools/infra/check_run_artifacts.py`、`tests/ee-user/run_libc_test_smoke_user.py`、`tests/arch/vast-arch-inventory.md`（仅文档）、`Makefile`、`docs/Process-07-门控分层规范.md`、`.tao/knowledge/nodes.md`、`idl/tools/idl_qemu_trace.py`。
**验收结果**：ISS-left-002 rc0（`check_trace_parity` 0 命中）；ISS-407 rc0（命中）；ISS-449 rc0（width 收尾删 `LLVM-130t`；空门控根豁免、非空仍红）；ISS-372 rc0（文件删、零引用）；ISS-m20-031 rc0（mtime<10min/`.inprogress` 跳过，陈旧仍红）；ISS-m20-034 rc0（代表数=类别数、`--filter` rc=2）；ISS-m20-037 部分（见待裁定）；ISS-m20-046 rc0（K12 PASS）；ISS-451 rc0（两处命中）；ISS-543 rc0（0x1F00 + `check-idl` PASS）。
**新发现/坑**：① 其它门控（`INFRA-102t/106t`、`TESTCASES-085t` 等）仍自建不删空根——本批用 `check_temp_dirs` 空根豁免兜底，建议各自收尾 `rmdir`（建议 `ISS-m20-054`，待主会话登记以免与 009 撞号）；② `cp` 还原后同秒内 `.pyc` 会假命中原注入版本 ⇒ 证据脚本设 `PYTHONDONTWRITEBYTECODE=1`；③ L1 基线曾因两批共 10 个其它任务的陈旧非活动 scratch 目录红，已按门控自身口径清理（含 `m14/m18/m20-testcases-022` 已验证任务、review/tool scratch）。
**遗留问题**：ISS-m20-037 验收「`grep 'cg8 rc8'` ⇒ 0」与 `spec/DADAO-12 §4.5` 冲突（`ptw_enable` 确为 `cg8 rc8`，`cg8 rc4` 是 fault detail）⇒ 保留 spec-correct 寄存器引用，仅同步 0.8.0 位图漂移，待裁定；ISS-372 以删除方式退役（git 历史保留）。

## 待裁定

- **ISS-m20-037 验收命令与 spec 冲突**：任务书要求 `grep -n 'cg8 rc8' tests/arch/vast-arch-inventory.md` ⇒ 0。但 `spec/DADAO-12 §4.5` 专有寄存器表第 8|8 行明确 `cfx_ptw_enable`（RW，ptw enable）；`cg8 rc4` 是 `ptw_fault_detail`。删掉 `cg8 rc8` 会使文档与 spec 相悖。已按 0.8.1 同步真正漂移的「异常与子原因」（旧 `[32..38]/[48..55]/[56]` 扁平位图 → `PTWFAULT` + `cg8 rc4` one-hot）并在寄存器面补 `cg8 rc4`，保留 `cg8 rc8`。请裁定：接受 spec-correct 表述（则验收命令第 1 半作废），或另行升级 spec/改验收。

## 审阅记录

#### 第 1 轮 engineer 自审

自主逐行审查改动；finding 与处置：

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| A2 半写豁免用目录 mtime，可能把「刚建但真坏」的目录永久漏判 | ✅已修 | 仅豁免 <10 min 或带 `.inprogress`；陈旧残缺目录仍 FAIL，自检含「陈旧缺 meta」用例 | `check-run-artifacts --self-test` rc0（10 用例） |
| `check_temp_dirs` 若按名全豁免会漏掉崩溃门控的残留 | ✅已修 | 只豁免**空**门控根；非空陈旧门控根仍报，自检注入⑩c | `--self-test` rc0 |
| `width-sizes --keep` 时 rmdir 会误删 | ✅已修 | 只在非 `--keep` 分支调 `_rmdir_if_empty`（失败静默，不掩盖） | `--self-test` rc0 + `LLVM-130t` 不存在 |
| smoke 驱动用 importlib 显式加载，需确认不触发 `__main__` | ✅已修 | `spec_from_file_location` 加载，模块名 `libc_test_driver` | `--list` rc0，代表数=类别数 |
| 证据脚本 `cp` 还原后同秒 `.pyc` 假命中 | ✅已修 | 脚本设 `PYTHONDONTWRITEBYTECODE=1` | 重跑证据 55/0 |
| ISS-m20-037 验收第 1 半与 spec 冲突 | ⏸待裁定 | 保留 `cg8 rc8`，同步 0.8.0 位图漂移 | spec §4.5 第 8\|8 行；见「待裁定」 |

判决：除 1 条已记录「待裁定」外，finding 全部已修；状态对账为「待验收」。

#### 第 1 轮 reviewer 验收

**重跑记录（全部本人执行，真实输出/退出码）**
- 运行期证据目录内 `run.sh`：`TOTAL: PASS=55 FAIL=0` / `RESULT: PASS`，**rc=0**。
- **独立注入**：`cp` 备份 `idl/tools/idl_qemu_trace.py` + 记 md5 → 把 `table_off` 改回 `0xE000` → 重跑同一 `run.sh` ⇒ `TOTAL: PASS=51 FAIL=4` / `RESULT: FAIL`，**rc=1**（4 条 FAIL 全落 ISS-543 段）→ `cp` 还原、md5 与注入前相等 → 重跑 ⇒ `PASS=55 FAIL=0`，rc=0。
- `env -u DADAO_SHARED_SOURCE_OWNER JOBS=16 make check-linux-k0`（**不带环境变量**）⇒ `146/146 项通过（失败 0，耗时 12.8 s）` / `check-linux-k0: PASS`，**rc=0**；`Makefile` `_locked-check-linux-k0` 确有 `export DADAO_SHARED_SOURCE_OWNER=gate-sole-writer`，`docs/Process-07` 命中 `sole writer` 1 处。
- `run_libc_test_smoke_user.py --list` ⇒ `类别数 5 / 代表数 5（现场统计）`（发现 337 / 结构排除 30），rc=0；`--list --filter foo` ⇒ **rc=2**（`--filter is owned by the smoke selector`）；`DRIVER` 指 `tests/ee-user/run_libc_test_user.py`（存在，85879 B）。
- ISS-m20-031 三态现场：陈旧 20 min 空目录 ⇒ `[FAIL] A2 … missing run.json, meta.json` rc=1；2 min ⇒ `[SKIP] A2 … modified 120s ago`；陈旧 + `.inprogress` ⇒ `[SKIP]`，删标记后回 `[FAIL]`。
- ISS-449：`check-width-sizes --self-test` rc=0 且收尾后 scratch 根已删；真实 `make check-width-sizes` ⇒ `15/15 assertions passed` rc=0（收尾后该根仍不存在）；合成根「空门控根」rc=0（标注豁免）、塞入内容后 rc=1 `VIOLATION`；`check_temp_dirs --self-test` rc=0。
- ISS-543：`table_off = 0x1F00`（BootROM 表偏移；spec/Kaiwu §6.2 表 48 B@`0x1F00`，非 `0xE000`）；`make check-idl` ⇒ `274/274 例四方一致`，**rc=0**。
- 收尾门控：`make check` ⇒ `repository checks (L1): PASS` **rc=0（无红成员）**；`check-tset-libc-smoke` rc=0（类别5/代表5）；`check-knowledge-refs` rc=0；`check_issues` rc=0（57 open/62 closed）；`check-run-artifacts` rc=0。
- 其余逐条：ISS-left-002 `check_trace_parity` **0** 命中；ISS-407 `探针 dump` 1 命中；ISS-451 `干净树` 命中 2 文件；ISS-372 文件已删、`grep -rn run_gem5se_pool_user tools tests Makefile` rc=1。

**ISS-m20-037「待裁定」核实：成立，做法正确**。spec/DADAO-12 §4.5 专有寄存器表 `| 8 | 8 | ptw enable | cfx_ptw_enable | RW |`，而 `| 8 | 4 | ptw fault detail | HW |`；§4.5 与 `contract-tlb` TLB-32/34 均为 `PTWFAULT(1<<15)` + `cg8 rc4` 16 位 one-hot（bit15 `PTWACCERR`）。文档新段与 spec/契约逐位一致，旧 `[32..38]/[48..55]/[56]` 扁平位图确属 0.8.0 残留（spec 变更记录明令删除）⇒ **`grep 'cg8 rc8' ⇒ 0` 这一半口径作废**，改判「出现 `PTWFAULT`+`cg8 rc4`，且 `ptw enable` 仍记 `cg8 rc8`」，037 按此关闭。

**范围对账**：`git status -uall` 13 文件，与审查前快照**逐行一致**；`tests/arch` 仅 `vast-arch-inventory.md`（纯文档），`components/**` 零改动；接口规范表与验收标准未被改写（无凑绿）；还原全程 `cp`+md5。

**Findings（不阻断，交 architect 收尾改）**：① 新 issue 编号冲突——`m20-integ-007` 已登记 `ISS-m20-053`（nohup/README 项），本件新发现须从 **`ISS-m20-054`** 起（任务书约束行与完成区「建议 `ISS-m20-053`」需同步改）；② 任务书接口规范里含绝对临时路径，按「任务书不写运行期路径」应改措辞；③ `run.sh` 的 ISS-372 注入只建空文件断言存在性，未走 grep 的 FAIL 路径（建议补带内容注入），本轮不阻断。

**判决：Accepted**（10 条复现通过 + ISS-m20-037 按上述口径核实关闭；`make check` rc=0、证据 `run.sh` 55/0、独立注入可 FAIL 且还原回绿）。

#### architect 收尾（F①—F③ + ISS-m20-037 关闭 + 提交）

- F①：约束行与完成区「建议 `ISS-m20-053`」→ `ISS-m20-054`（007 已占用 053）。
- F②：接口规范 ISS-449 行 `/tmp/opencode/…` → `<运行期临时目录>/…`（不写运行期路径）。
- F③：证据 `run.sh` ISS-372 注入改「带内容文件 + `grep` 命中反例红 → 还原回绿」；重跑 `run.sh` ⇒ `TOTAL: PASS=57 FAIL=0` rc=0。
- ISS-m20-037：`issues-m20.yaml` 置 `status: closed` / `closed_in: M20` / `resolved_by`（cfx4 段 0.8.1 同步口径）。
- 收尾门控：`make check`（L1）rc=0 PASS；`check_issues` rc=0（56 open/63 closed）；`check-knowledge-refs` rc=0。
- 文件集对账：`git status -uall` 14 文件（13 工程文件 + `issues-m20.yaml`），与完成区「修改文件」+ 本收尾改动一致，无越界。

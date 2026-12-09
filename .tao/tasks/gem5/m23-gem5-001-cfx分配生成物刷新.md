# m23-gem5-001: cfx 分配同步：gem5 生成物刷新（cfxha 33）

**模块**：gem5
**项目里程碑**：M23
**依赖**：`m23-spec-001`（已验证：`cfxha 33` 分配给 `cfx_blk`，SEE/SBI 0.8.5-rc）
**可并行分片**：否（单组件生成物）
**预估**：2–4 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证

## 背景

`m23-spec-001` 合入后，共享树检查发现 gem5 的两个**生成物**仍按旧分配：

- `.work/source/gem5/src/arch/dadao/exec/cfx_alloc.inc`（由 `components/gem5/patches/src/arch/dadao/exec/cfx_alloc.inc.patch` 承载）：`kCfxAllocated[33] = false`，即 gem5 仍把 33 当 reserved ⇒ `trap`/`escape`/`cfx2rd`/`cfx2rc` 到 33 会走 ILLI，违反 `DADAO-12 §1`（33 已分配、按「未实现 cfx」处理）。
- `components/gem5/decode-assertions.tsv`（生成物）：同样落后于当前 `contracts/opcodes.yaml`。

`make check-gem5-decode` 当前报 `stale: .../cfx_alloc.inc` 与 `stale: components/gem5/decode-assertions.tsv`（该门控为 opt-in，不在 `make check`，但生成物必须与契约一致）。

## 目标

1. 用 `tools/gem5/gen_decode_table.py --source <gem5 源根>`（非 `--check`）从当前 `contracts/opcodes.yaml` 重新生成：`src/arch/dadao/decode/decode_table.inc`、`decode_assertions.inc`、`src/arch/dadao/exec/cfx_alloc.inc`、`components/gem5/decode-assertions.tsv`、`components/gem5/decode-negative.tsv`。
2. 用私有树 + `make_patch.py gem5 --source <私有树>` 重导出变更的 `cfx_alloc.inc.patch`（**禁手改 `.patch`**）；`series` 行数不变；其余生成物直接入库（非 patch 的 `components/gem5/*.tsv`）。
3. 私有 gem5 构建 rc=0，并跑一条 cfx 33 行为探针：`trap cfx33` / `escape cfx33` 应走「已分配未实现」路径（按 `DADAO-12` 与 `contract-see` 的未实现 cfx 语义，而非 reserved ILLI）；若现成探针不支持 33，新增最小探针并落 `tests/arch` 或 `tools/gem5`（按现有载体选择，不新建大套件）。
4. `components/gem5/changelog.md` 增一条（2026-12-09，`m23-gem5-001`）。

## 接口规范

- 输入：`contracts/opcodes.yaml`、`.tao/contracts/contract-cfx-aliases.md`、`tools/gem5/gen_decode_table.py`。
- 输出：刷新后的 gem5 生成物（含 patch 与非 patch 数据）、changelog、探针证据。
- 约束：不改 spec/契约；不改 qemu/chipyard/内核/userland；生成物只由生成器产出。

## 验收标准（逐条贴真实 rc/输出）

1. `tools/gem5/gen_decode_table.py --check --source <私有树>` rc=0（生成物与契约逐字节一致）。
2. `make check-gem5-decode` rc=0（264 行断言；stale 清零）。
3. `make check-patch-tree DADAO_SOURCE_ROOT=<私有源根>` rc=0（gem5 段 0 problem，`series` 未变）。
4. `cfx_alloc.inc` 中 `kCfxAllocated[33] == true`，且 `[34] == false`（探针或静态断言，双侧 dump）。
5. cfx 33 行为探针 rc=0：33 按已分配未实现处理（与 reserved 34 的 ILLI 形成对照，贴两侧期望与实际）。
6. **可达 FAIL**：把 `cfx_alloc.inc` 的 33 位改回 false ⇒ `gen_decode_table.py --check` 红；`cp`+md5 还原后回绿。
7. `check-component-changelog` rc=0；`check-tasks`/`check-knowledge-refs`/`check-dirs` rc=0；完成区 ≤30 行、不写运行期路径。

## 约束

- 私有树构建（`private_source.sh gem5 m23-gem5-001`），不写共享 `.work/source`；共享重放由主会话合并后做。
- 不 commit、不 push；失败保留现场继续推进。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` rc=0（41 PASS / 0 FAIL，默认段+注入段）。`gen_decode_table --check` rc=0（263 行）；`make check-gem5-decode` rc=0（positive 263/263、negative 391/391、legality 30/30、legacy 2/2、failures 0）；`check_b6.py` rc=0（B6 30/30、0 FAIL）；私有 `build_gem5.py --jobs 32` rc=0；Vast 探针 `check_node_cfx_m20.py --selfcheck` `SUMMARY checks=4 failures=0`（含负控）。静态门控 `check-component-changelog`/`check-tasks`/`check-knowledge-refs`/`check-dirs` 与私有源根 `check-patch-tree`（12 集 489 patches）rc=0。
**修改文件**：`components/gem5/{changelog.md,decode-assertions.tsv}`、`components/gem5/patches/src/arch/dadao/decode/{decode_table.inc,decode_assertions.inc}.patch`、`components/gem5/patches/src/arch/dadao/exec/{cfx_alloc.inc,b6_test.cc}.patch`、`tools/gem5/check_node_cfx_m20.py`、本任务书。
**验收结果**：`kCfxAllocated[33]=1 kCfxAllocated[34]=0`（编译期回读、双侧 dump）；Vast `reserved` 体 33 的 `trap`/`cfx2rd` 期望 CFXREG(0x4)、34 的期望 ILLI(0x100)，实测 body exit=0；`series` 113 行与分叉点一致；注入（33→false）：alloc 回读 0/0、`gen --check` rc≠0 且报 `stale: .../cfx_alloc.inc`、`check_b6` rc≠0；`cp`+md5 还原（`b2f708a5…`）后两类检查回绿。
**新发现/坑**：① 任务 worktree 无 `.cache`，`private_source.sh` 需补 `.cache` 软链（`gitignore` 已忽略）；② 私有树 `make_patch.py` 按 E1 要求 base+1 且 clean，导出前须把私有树改动 amend 进 `apply_series` 的那一个 commit；③ gem5 的 B6 保留判定读生成物 `cfx_alloc.inc`，平台层另有一份 `nodeCfxReserved`/`tinyCfxReserved` 硬编码（`m23-spec-001` 已改 34–60）——两处需同步，建议后续把平台层改为引用 `cfxAllocated`（不在本任务范围）。
**遗留问题**：无（未改 spec/契约/qemu/chipyard/内核/userland）。

## 审阅记录

#### 第 1 轮 engineer 自审

**结论**：待验收（默认段 41 PASS / 0 FAIL）。

| finding | 处置 | 改了什么 | 复验证据 |
| --- | --- | --- | --- |
| F1 `run.sh` 的 alloc 探针返回编译 rc、忽略运行 rc，注入时假绿 | ✅已修 | 编译失败才返回编译码，否则返回运行码 | 注入段 `injected alloc probe rc expected=1 actual=1` |
| F2 注入“树已改动”按计数断言却期望 0 | ✅已修 | 期望改为 1（命中 `cfx_alloc.inc` 的路径数） | `injection touched tree expected=1 actual=1` |
| F3 变更集用默认 `git diff`，中文任务书路径被 quote 导致误报 | ✅已修 | 改 `git -c core.quotepath=false`（diff + ls-files） | 重跑 `no unexpected changed files` PASS |
| F4 B6 只验证 33 到达平台 hook，平台 CFXREG 由 Vast 探针覆盖 | ✅说明 | 未改 | `check_node_cfx_m20` reserved 体 PASS（33⇒CFXREG、34⇒ILLI） |
| F5 生成物未手改 | ✅确认 | 全部由生成器写回 | `gen_decode_table: OK`（逐字节一致） |

#### 第 1 轮 reviewer 验收

**重跑（2026-12-09 09:12–09:16，全部为 reviewer 本人执行的真实输出/退出码）**
1. 主工作树执行 `bash` 运行期证据目录内的 `run.sh` ⇒ `rc=2` 并打印 refusing to run（ISS-left-019 判据成立）。
2. 任务树重跑同一 `run.sh` ⇒ `rc=0`、`41 PASS / 0 FAIL`、耗时 28.07 s；还原后再跑一轮输出与首轮 `diff` 无差异。
3. 单条直跑（`DADAO_SOURCE_ROOT` = 运行期证据目录内 fresh replay 树）：`gen_decode_table.py --check` rc=0（263 rows）；`make check-gem5-decode` rc=0（positive 263/263、negative 391/391、legality 30/30、legacy 2/2、failures 0、stale 0）；`check_b6.py` rc=0（B6 30/30、0 FAIL）；`check_node_cfx_m20.py --selfcheck` rc=0（`SUMMARY checks=4 failures=0`，negative-control 224/224）；`check_patch_tree.py` 带私有源根 rc=0（12 集 489 patches，`--source-state gem5: content=OK clean=True`）；`check-component-changelog`/`check-tasks`/`check-knowledge-refs`/`check-dirs --strict-worktrees` rc=0。
4. 注入①（私有注入树 `cfx_alloc.inc` 的 33 位改 false）：`gen_decode_table --check` rc=1 且报 `stale: …/cfx_alloc.inc`；`check_b6.py` rc=1（6 条 cfx33 `[FAIL]`）；`cp`+md5 还原（`b2f708a57a3993a28914e4c6bc8170c2` 前后相等）后两者 rc=0、该树 `git status` 空。
5. 注入②（被测产物 `cfx_alloc.inc.patch` 的 33 位改 false，重跑**同一** `run.sh`）：`rc=1`、`36 PASS / 5 FAIL`（`private_source`、`check-patch-tree --source-state` content、`check-patch-tree` 三项红）；`cp`+md5 还原（`b231a72e66f9fc8fb33ce9af0aefa674` 相等）后重跑 `rc=0`、`41 PASS / 0 FAIL`。全程未用 `git checkout/restore/stash`。

**内容核验**：① `cfx_alloc.inc` 的 32–39 行为 `true, true, false, …` ⇒ `[33]=true`/`[34]=false`，编译期回读 `kCfxAllocated[33]=1 kCfxAllocated[34]=0`（双侧 dump，私有树与注入树 md5 相同）；② 3 份生成物 patch 仅改 legality 串（`(cfxha >= 32 && cfxha <= 33)`）与 `index` 哈希，生成器头在位，与 `contracts/opcodes.yaml` 的 5 处 legality 一致，`decode-assertions.tsv` 264 行（263 断言+表头）与 `gen --check` 逐字节一致；③ `b6_test.cc.patch` 把 33 移出 4 处 reserved 列表、加入合法边界表并新增 trap/escape/cfx2rd/cfx2rc 33 正例（diff 72+/8−，无既有断言被删或弱化，被测语义未变）；④ `check_node_cfx_m20.py` 只新增 `f5m/f5n`（33 ⇒ `0x4`）及对应 exit 码，34 对照 `0x100` 未动，cause 取值符合 `spec/DADAO-12 §4.1`（`1<<2 CFXREG`、`1<<8 ILLI`），`reserved` 体 exit=0 即两侧实测命中；⑤ `series` 113 行、对分叉点 `git diff` 为空；变更集 8 项与完成区「修改文件」逐项一致；完成区 5 段 ≤30 行、无运行期路径（仅 `.work/source/**` 豁免形）。

**约束核验**：未 commit/push（HEAD 仍 `be152a199`）、未改 spec/契约/qemu/chipyard/内核/userland；写入本记录前 `git status --porcelain -uall` 为空、目标 8 文件 md5 逐项相等（本记录写入后仅任务书一项变动）；注入段用独立证据子目录，不与默认段共写；证据脚本以 `git rev-parse --show-toplevel` + `worktree list` 首项拒绝主工作树。

**判决**：**Accepted**——验收标准 1–7 在 reviewer 独立重跑下全部通过，无阻断项；主会话可将状态改为「已验证」。
**finding（非阻断，供 architect 收尾处置）**：① `run.sh` 的 `build_gem5` 段本次复用既有构建目录（校验式通过、未增量编译），但 Vast 探针行为已证明二进制含新生成物，建议完成区注明「增量复用」口径；② 平台层 `nodeCfxReserved`/`tinyCfxReserved` 仍硬编码保留集，完成区已记遗留建议，转后续任务即可。

#### 提交审计（architect）

**档位**：`WIP:`（reviewer 未验收，第 1 轮验收「待填」）。
**文件集对账**：显式暂存 8 项，与完成区「修改文件」逐项一致；`git status -uall --short` 8 改 0 未跟踪，无漏/多/越界。
**重点核**：`series` 113 行、对分叉点 `git diff` 为空（未变）；`cfx_alloc.inc` `kCfxAllocated[33]=true`/`[34]=false`（私有树 + alloc-probe 双侧 dump）；`decode-assertions.tsv` 与生成器一致（`gen_decode_table --check --source <私有>` rc=0，含全部 6 生成物）；`check_node_cfx_m20.py` 仅新增 33 的 trap/cfx2rd ⇒ CFXREG(0x4) 两条 `cause_case`（对照 34 ⇒ ILLI），不改变被测语义。
**make check-gem5-decode 是否真跑**：共享 `make check-gem5-decode`（默认 `GEM5_SRC=.work/source/gem5`）**未跑**——共享树仍是旧 `cfxha == 32`，按约束「不写共享源」须合并后才回放；engineer 实为 `DADAO_SOURCE_ROOT=<私有证据源> make check-gem5-decode` 覆盖私有树跑通。独立复核：`gen_decode_table.py --check --source <私有>` rc=0（263 行）；`check_decode.py --source <私有> --out <tmp>` rc=0（positive 263/263、negative 391/391、legality 30/30、legacy 2/2、failures 0）。
**抽核 rc**：`check_b6.py` rc=0（30/30、0 FAIL）；`check_component_changelog` rc=0；`check_patch_tree DADAO_SOURCE_ROOT=<私有>` rc=0（12 集 489 patches）；`check-tasks`/`check-knowledge-refs`/`check-dirs` rc=0。
**结论**：一致，提交 `WIP: m23-gem5-001 gem5 生成物随 cfxha 33 刷新`。
**验收后提交**：reviewer Accepted（第 1 轮验收记录）提交号 `f76e1a7c0`。

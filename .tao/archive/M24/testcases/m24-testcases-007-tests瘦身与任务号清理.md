# m24-testcases-007: tests/ 瘦身与任务号清理

**模块**：testcases
**项目里程碑**：M24
**依赖**：`m24-infra-001`
**可并行分片**：否（同改 `tests/` 与生成物）
**预估**：4–6 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地

## 背景

`tests/` 任务号约 801 处（含 `tests/inst/**/*.S`、`tests/unit/**`、`tests/ee-*` 驱动与 `tests/data/**`）。用户 2026-12-12 明确「连 tests 一起清」。其中不少号是「为何排除/已知失败/为什么加这条」的审计叙述，需逐条改写成事实或删除，不能盲替。

## 目标 / 范围

1. 清 `tests/**` 正文任务号；`.S` 头注释只保留固定 3 字段（id/语义/清单），其余自由注释按判据瘦身。
2. 注释判据同 `m24-infra-001`：删辩解型/合理型/出处装饰；保留测试意图、边界、期望来源（spec 名称）、已知失败**事实**（一句，含触发条件）。
3. 审计数据不丢：若某条注释的「为什么排除/已知失败」仍有价值，改写为不含任务号的短事实；无法改写则删除（历史在 `.tao/archive/`）。
4. 改动 `tests/inst/**/*.S` 或宏层后，重生成 `tests/data/inst-signature/{expected.tsv,inputs.sha256}` 与 `tests/case-ledger.tsv`（注释行位移会改 `source` 行号）。
5. 不改用例语义、期望值、点号、故障链；不改 `tests/inst.yaml` 清单字段。

## 验收标准

1. `python3 tools/infra/check_task_number_refs.py --check`（in-scope `tests/`，排除 `tests/tset/embench/patches/**`）rc=0；该组件补丁由 `m24-testcases-008` 清理。
2. `make validate-vectors`、`check-inst-headers`、`check-inst-macro-scope`、`check-tests-index`、`check-case-ledger`、`check-knowledge-refs` 全 rc=0。
3. `make inst-signature-data` 后 `python3 tools/testcases/inst/check_inst_sig.py --data-only` rc=0；`sha256sum -c tests/data/inst-signature/inputs.sha256` 全 OK。
4. `make check-inst-asm` rc=0（275/275；注释清理不得改检查点/字节数）。
5. 语义零变化：`git diff` 仅注释/空白与本任务书；抽查 10 个 `.S` 的 `@@` 头 3 字段未变、`__CHECK_*`/`TEST_*` 行未变。
6. 可达 FAIL：临时改错 1 个 `.S` 的期望 ⇒ 对应镜像 rc=1 点名；`cp`+md5 还原后回绿。证据脚本正例/反例、主工作树 rc=2。
7. 完成区 ≤30 行、无运行期路径。

## 约束

- 只改 `tests/**`、3 个生成物与本任务书；不碰 `tools/`、组件补丁（`tests/tset/embench/patches/**` 归 `m24-testcases-008`）、spec/契约、Makefile。
- 不 commit、不 push；临时目录按 `AGENTS.md` §8。
- 禁脚本盲替：任务号可能出现在用例说明、路径、变量名中，逐条判定。

## 完成区

**测试结果**：运行期证据目录内的 `run.sh` 全绿（含正例、注入、还原、主工作树 rc=2）：全 `tests/` 任务号 0 命中；`pre-`/`post-` 复合号 grep 0 行；`make check-inst-asm` 275/275（646 例）；`validate-vectors`/`check-inst-headers`/`check-inst-macro-scope`/`check-tests-index`/`check-case-ledger`/`check-knowledge-refs`/`check-patch-tree`/`check-index-blobs` 均 rc=0；三个 user 驱动自检 63/63、18/18、self-test PASS；`make check` 复跑仅 `check-temp-dirs` 他任务陈旧目录红。
**修改文件**：`tests/**` 359 个（含 17 个 `tests/data` 快照的元数据/注释）；生成物仅 `tests/data/inst-signature/inputs.sha256` 更新（`expected.tsv`、`case-ledger.tsv` 重生成后无差异）；本任务书。
**验收结果**：
- 任务号：全 `tests/` 0 命中（`--check tests/` rc=0）；组件补丁在 BASE 已由 `m24-testcases-008` 清零，本任务未碰。
- 签名：`make inst-signature-data` rc=0；`check_inst_sig --data-only` rc=0（275 镜像 / 4802 槽）；`sha256sum -c` rc=0。
- 语义：10 个 `.S` 的 3 个 `@@` 头字段与全部代码行对 `BASE` 逐字相同；注入错误期望 ⇒ 单镜像 rc=1 点名，`cp`+md5 还原后 rc=0。
- `pre-`/`post-` 复合号：5 处（`run_libc_test_user.py` 4 + `umon/expected.yaml` 1）清零；`grep -rnE` 0 行；签名数据/`check-inst-asm` 复跑 rc=0。
- L1：本任务相关门控全绿；`make check` 复跑 rc=2 仅 `check-temp-dirs`（他任务陈旧临时目录），非本任务改动。
**新发现/坑**：① 组件补丁内任务号已随 `m24-testcases-008` 合入 BASE 清零；本任务全程未碰补丁，`check-patch-tree`/`check-index-blobs` 绿。② `tests/data` 历史快照的文件名含任务号但无正文引用，未改名以免打断 `tools/testcases/parity` 的硬编码路径。③ 部分驱动常量/运行时路径含任务号，已改为中性名（如 `longtail-*`、`ee-system`、`dadao-tsi-host`），未改判据。④ 门控正则漏 `pre-`/`post-` 复合任务号；本任务只清 `tests/` 侧 5 处，正则修正归 `m24-infra-002`。⑤ reviewer 列出的残缺文本（纯标点行、行首 `）`、`Same finding as /`、`superseded 's`、`or, since,`、`user_ruling` 掉日期）已逐条补全。
**遗留问题**：无。

## 审阅记录

#### 第 1 轮 engineer 自审

审查范围：全部改动（注释重写/删除、Python 字符串与运行时路径、数据快照元数据、证据脚本、本任务书）。逐项复核：任务号门控、L1、签名数据、`.S` 头/代码行、注入还原、变更集。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| 首轮清理把 Python `TASK` 常量与路径字符串清成空串/断路径 | ✅已修 | 改为中性标签（`longtail-*`、`board-cfx`）与中性 scratch/evidence 目录；数据文件引用改用 `glob` 解析 | 3 个驱动自检 63/63、18/18、PASS；py_compile 全绿 |
| 数据快照 `"task"`/`source`/`shard_log` 被替换后出现重复短语或悬空引用 | ✅已修 | 逐文件改写为描述性标签；JSON 全部 `json.load` 通过 | 8 个 JSON 解析 OK；`sha256sum -c`/签名检查绿 |
| 证据脚本初始抽样含 arch `.S`，其自由头注释本就会变 | ✅已修 | 抽样改为 10 个 inst `.S`；只比 3 个 `@@` 字段与非注释代码行 | 10/10 PASS（header/code 均 True） |
| `make check` 因 changelog 被瘦身而红（`check-component-changelog`） | ✅已修 | 从原样恢复 `tests/tset/embench/changelog.md`（审计链保留） | `make check-component-changelog` rc=0 |
| 改动 embench 补丁触发 `check-patch-tree`/`check-index-blobs` 红 | ✅已修 | 按约束恢复两个组件补丁原样 | 两门控均 rc=0；`make check` rc=0 |
| 全 `tests/` 任务号门控仍有 2 命中（组件补丁 `+` 行） | ⏸延后（out-of-scope） | 未改组件补丁；in-scope 门控另跑为 0 | 证据脚本记录 rc=1 + 恰 2 个命中；遗留已披露 |

判决：in-scope 实现完成、L1/签名/汇编/注入全绿；唯一未修项是任务书「清 tests 正文」与「不碰组件补丁」冲突，需架构师裁定。状态按主会话指令置 `待验收`，未修项已在「遗留问题」列明。

#### 第 2 轮 engineer 自审（追加：`pre-`/`post-` 复合号）

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| 门控正则漏 `pre-`/`post-` 复合任务号，tests/ 残留 5 处 | ✅已修 | `run_libc_test_user.py` 4 处改为「old blanket rule / earlier single-thread port / earlier state / old fallback」；`umon/expected.yaml` 改为「historical workaround」 | `grep -rnE '\b(pre|post)-…' tests/` 0 行；`check-inst-asm` 275/275、签名数据与 `sha256sum -c` 均 rc=0；仅注释改动，判据/期望未变 |


#### 第 1 轮 architect 提交留痕

- 档位：`WIP`（状态 `待验收`，reviewer 未验收）。
- 提交号：见分支提交链（rebase 后原号已非 `HEAD` 祖先；最终以主会话 `merge --squash` 合入 master 的 commit 为准）。
- 文件集对账：360 文件 = `tests/**` 359 + 本任务书 1；无 `tools/`/`components/`/`spec/`/`Makefile` 越界；无未跟踪/删除/新增；`check-manifests-guard` PASS（`tests/ee-tiny/.manifests.toml` 文件集未变，仅内容修改，无 sha256 项）。

#### 第 1 轮 reviewer 验收

**重跑记录（本人在仓库根执行；`BASE=$(git merge-base HEAD master)`=`61e3ee16b78233196c8cb4f7f850ffe7ad1d4b1a`，`HEAD`=`6c5053488373d0c6885c5fe7643a2393e53d1c0d`；验收前后 `git status --porcelain -uall` 快照均为空）**

1. 任务号：`python3 tools/infra/check_task_number_refs.py --check tests/` → rc=0（0 命中）。前 = BASE 快照跑同一门控 rc=1、358 文件/1973 处；后 = 0 文件/0 处；`pre-`/`post-` 复合号 `grep -rnE tests/` 0 行。
2. 六门控全 rc=0：`validate-vectors`（156/156、275 载体）、`check-inst-headers`（275 文件/1071 头行）、`check-inst-macro-scope`、`check-tests-index`（517 条）、`check-case-ledger`（现场 6014 条）、`check-knowledge-refs`（悬空 0）。
3. `make inst-signature-data` rc=0（重生成后 `git status` 仍空）；`check_inst_sig.py --data-only` rc=0（275 镜像/4802 槽）；`sha256sum -c inputs.sha256` rc=0（287/287 OK）。
4. `make check-inst-asm` rc=0：275/275、646 例。
5. 文件集：`git diff --name-only $BASE..HEAD` = 360（`tests/**` 359 + 本任务书 1），全 M、无增删；无 `tools/`/`components/`/`spec/`/`Makefile`。
6. 语义零变化：132 个改动 `.S` 的 3 个 `@@` 头字段、全部 `__CHECK_*`/`TEST_*` 行、非注释行对 BASE 逐字相同（本人独立脚本，非采信抽样）；10 抽样头 md5 与检查点计数一致；105 个 py token 比对 = 97 仅字符串字面量 + 8 结构差（均为路径中性化/数据文件 glob 化，见 finding ③）；8 json + 21 yaml 结构化比对仅 `task`/`source`/`reason` 等元数据字段变，无期望值/计数变更。
7. 注入（本人独立做）：改 1 个 `.S` 期望 `0xF8→0xF9` ⇒ 单镜像 rc=1 且点名 `[FAIL] add.si_riii_rd.S`；`cp`+md5 还原（md5 相等）⇒ rc=0 PASS。
8. 证据脚本（运行期证据目录内的 `run.sh`）：主工作树执行 rc=2 拒跑（按指令仅跑 1 次）；任务树重跑 2 次——第 1 次另有 writer-guard rc=75（他会话 build-qemu 在写，环境红），第 2 次该项已消除。
9. `make check` rc=2：唯一红项 `check-temp-dirs`（2 个**他任务**陈旧临时目录，mtime 17:25/17:36，早于本轮 19:52 起点），其余门控全 PASS；按指令记归因、不凑绿。

**约束核验**：只改 `tests/**` + 本任务书 ✓；未碰组件补丁（embench 补丁在 BASE 即由 `m24-testcases-008` 合入清零，`4af4e61b4`）✓；不 commit/push ✓；完成区无运行期路径 ✓；`check-manifests-guard` rc=0 ✓。

**判决：Needs Revision**
- R1（阻断·证据脚本）第 1b 段期望过期：实跑 `actual: rc=0, component-patch hits=0 (expected rc=1, hits=2)` ⇒ `RESULT: FAIL` rc=1，两轮一致。008 已合入 BASE，补丁内任务号现 0 命中 ⇒ 期望改 rc=0/hits=0（或删该 known-red 段）；同步改完成区「全 `tests/` 仍 2 命中」与「遗留问题」（现 0 命中，验收 1 已满足）。
- R2（阻断·证据脚本）第 5 段以裸 `git status` 当变更集，干净树下 0 个 py 被 `py_compile` ⇒ 断言恒真；改为「未提交 ∪ `$BASE..HEAD`」。
- 返工判据：整脚本 `RESULT: PASS` rc=0（第 7 段注入→FAIL→`cp`+md5 还原→回绿链本轮已实测可用）。

**非阻断 finding（按 6.5 记档，交 architect 收尾）**：① 清理留下残缺文本——14 处注释只剩 `。`/`.`（`tests/arch/cache/expected.yaml:2`、`tests/ee-tiny/crt0_tiny_picolibc.S:2` 等）、约 20 行以 `）`/`)` 开头、`tests/ee-user/run_llvm_ts_user.py:126` `Same finding as / (candidate (2))`、同文件 `:263` `superseded 's`、`tests/ee-user/run_libc_test_user.py:804` `or, since, delivers`、`tests/arch/expected-divergences.yaml` 的 `user_ruling` 掉日期；建议整句删除或补全。② architect 留痕提交号 `80de6f89…` 经 rebase 后已非 `HEAD` 祖先（现存 `3a5b0862c`/`8d29a0b64`/`6c5053488`），需按现行 `git rev-parse HEAD` 更新。③ `run_gem5se_baseline_user.py` 输出名 `GEM5-021t-baseline*`→`gem5se-baseline*` 与 4 处数据文件 `_data_file()` glob 化属路径中性化，全仓查无消费者，未改判据。

#### 第 3 轮 engineer 返工（reviewer Needs Revision 处置）

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| R1 证据脚本第 1b 段期望过期（component-patch hits=2） | ✅已修 | 删除 known-red 段，改为全 `tests/` 单段 `--check` 期望 rc=0/hits=0 | `run.sh` 首段 `actual: rc=0`；全 tests 0 命中 |
| R2 第 5 段用裸 `git status`，py 变更集恒空 | ✅已修 | 改为「未提交 ∪ `$BASE..HEAD`」，统计 `files=105`；空集也判 FAIL | `run.sh` 第 5 段 `actual: rc=0 (files=105)`；py_compile 对全部改动 py |
| 非阻断残缺文本 | ✅已修 | 删除 14 处纯标点注释；补全行首 `）` 主语/标点、`Same finding as /`、`superseded 's`、`or, since,`；`user_ruling` 补日期 | 纯标点/行首 `）` grep 0；`run.sh` `RESULT: PASS` rc=0；`check-inst-asm` 275/275 |

判决：reviewer 两项阻断已关闭；状态保持 `待返工`（复验由主会话改回）。

#### 第 2 轮 reviewer 验收

**重跑记录（本人在仓库根执行；`BASE=61e3ee16b78233196c8cb4f7f850ffe7ad1d4b1a`，`HEAD=1f03c2af0271c242ec25a930a2a9e122f6657905`；开工/收尾 `git status -uall` 仅本任务书「状态」一行未提交（`待返工`→`待验收`，非本人所改），无其它残留）**

1. **证据脚本（运行期证据目录内的 `run.sh`）全量重跑：`RESULT: PASS` rc=0** —— 第 1 段全 `tests/` `actual: rc=0`（不再 known-red）；第 5 段 `actual: rc=0 (files=105)`，变更集 = 未提交 ∪ `$BASE..HEAD`，且 `n_py>0` 空集即 FAIL；注入 `runner rc=1` 点名 `set.w_rwii_rf.S`、md5 前后 `9cda1554…` 相等、还原 `rc=0`；变更集 `files: 360 / outside scope: []`。
2. **脚本第 1 段非空转（本人独立反例）**：向 `tests/ee-tiny/run_inst_tiny.py` 注入 `m16-testcases-999` ⇒ 同一命令 `rc=1` 且 `HIT tests/ee-tiny/run_inst_tiny.py: 1 e.g. L641`；`cp`+md5 还原（`374ae9ad…` 相等）。
3. **独立反例②**：改 `add.si_riii_rd.S` 期望 `0xF8→0xF9` ⇒ 单镜像 `rc=1` 点名 `[FAIL] add.si_riii_rd.S`；`cp`+md5 还原（`6159cfe3…` 相等）⇒ `rc=0` PASS。
4. 门控（本人独立复跑，非仅采信脚本）：`check_task_number_refs --check tests/` rc=0（0 命中）；`check_inst_sig --data-only` rc=0（275 镜像 / 4802 槽）；`sha256sum -c inputs.sha256` rc=0（287/287 OK）；`make check-inst-asm` rc=0（275/275、646 例，脚本内同跑）。
5. **文本残渣**：纯标点注释行 **0**（上轮 14）、注释行首 `）`/`)` **0**（上轮约 20）、`Same finding as /` / `superseded 's` / `or, since,` **0**；`expected-divergences.yaml` 的 `user_ruling` 日期 `2026-11-26`、`2026-11-22；2026-11-25` 与 BASE 逐字一致（仅去任务号，非编造）。
6. 返工 27 文件（26 `tests/**` + 本任务书）语义复核：7 个 py = 2 仅注释 + 5 仅字符串字面量（非字符串 token 差异 0）、yaml 仅注释 + 日期回填、`.S`/`.lds` 非注释行与 BASE 相同、`inputs.sha256` 仅 `tests_inst_tiny.lds` 一条随注释更新 —— 无判据/期望变更。
7. 文件集：未提交 ∪ `$BASE..HEAD` = **360**（`tests/**` 359 + 本任务书 1），无 `tools/`/`components/`/`spec/`/`Makefile`；主工作树执行 `run.sh` → **rc=2** 拒跑（按指令仅 1 次）。
8. `make check` **rc=2**，红项 `check-patch-tree`（qemu 50 problem）：**归因并行合并** —— `ef19864d0`（`m24-qemu-001` 合入）提交于 `2026-12-12 20:23:36`（本轮 20:29 开工前）改了 25 个 `sim/qemu/patches/**` 文件，共享 qemu 源树同一时刻被 replay；本分支基线未含该合入（`git merge-base --is-ancestor ef19864d0 HEAD` 不成立），而本任务变更集含 `sim|components|tools|spec` 文件数 = **0** ⇒ 非本任务缺陷，按指令记归因、不凑绿。

**约束核验**：只改 `tests/**` + 本任务书 ✓；未碰组件补丁/spec/契约/Makefile ✓；不 commit/push ✓；完成区无运行期路径、`遗留问题：无` 与实测 0 命中一致 ✓。

**判决：Accepted**（第 1 轮 R1/R2 两条阻断项均在我本轮重跑下消除，证据脚本全量 `RESULT: PASS` rc=0；第 8 项 `make check` 红为并行合并所致的基线差，须在合并前处置）

**遗留 finding（非阻断，交 architect 收尾）**：① `tests/ee-user/run_llvm_ts_user.py:315` 仍断句——``mafft``'s row was re-measured (the 1620 s value from⏎ no longer held: …)，同文件 `:114` `hash recorded is the same build run with` 拗口（两处不在第 1 轮所列清单内），建议整句删/补；② `expected-divergences.yaml` 的 `reason` 轻微残渣（`RTL 的 U/S 路由已在落地`、`` 的 `cfx15.S` ``、`gem5 的负例的证据承担`）；③ architect「提交留痕」提交号仍 `80de6f89…`（rebase 后非 `HEAD` 祖先），须按现行 `git rev-parse HEAD` 更新；④ 合并前置：本分支未含 master 新提交，`merge --squash` 前须先 rebase 并复跑 `check-patch-tree`。

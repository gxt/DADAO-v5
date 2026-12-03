# m20-infra-031: patch-tree 源结构自检（补丁最终内容的括号平衡）

**模块**：infra
**项目里程碑**：M20
**依赖**：无（扩展现有 `patch_integrity`，源自 `m20-integ-009`；无前置任务）
**可并行分片**：否（单文件 `tools/infra/check_patch_tree.py` + `docs/Process-01` 一处 + issue 台账，同一门控脚本，不可并行）
**预估**：2–3 h（参照 `m20-integ-009` 加 `patch_integrity` 的派单→合入实测）
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地

## 背景

`m18-linux-016` 重导 gem5 补丁时，`.work/source/gem5` 自身缺 `} // namespace gem5` 闭合行（括号 544:543 不平衡）；`make_patch.py` 如实导出了缺行补丁，`check-patch-tree` **rc=0**（补丁与坏源树一致），错误被固化、编译前不可见。已登记 `ISS-left-008`。

**现有部分实现（`m20-integ-009`，2026-11-30）**：`check_patch_tree.py::patch_integrity`（当前 147–213 行）对**补丁文本**做三条廉价检查——文件以换行结尾、每个 `@@` hunk 的 `-`/`+` 行数匹配头、**新增文件**的 `{`/`}` 计数平衡（`_STRING_OR_COMMENT` 去字符串/字符字面量/`//` 行注释）。它只覆盖「新增文件 + 单一 `{}` + 补丁文本」，**不检查最终收敛内容**（受改文件）、不含 `()`/`[]`、不含 `/* */` 块注释、无 `--self-test`，故 `ISS-left-008` 仍 open。

**用户裁定（2026-12-03，ISS-left-008 选 A）**：给 `check_patch_tree`（L1）加**廉价结构自检**，不编译。本任务把检查面从「补丁文本 / 仅新增文件」扩展到**每个 patch set 的最终收敛文件内容**（scratch index 应用后的 blob），覆盖 C/C++/Obj-C/Scala/Java 的 `{}`/`()`/`[]` 三对括号平衡，并补 `--self-test` 与文档。

## 范围（逐条）

### 1. 最终文件内容的结构断言（核心）

在 `check_patch_set` 的断言⑥循环内（当前 507–532 行，`idx_content = idx_result.stdout` 已读出 scratch index 的收敛 blob），对每个 `target_path` 的**最终收敛内容**（`idx_content`，即补丁集应用到 base 后的文件内容，非工作树文件、非单份补丁文本）加结构断言：

- **扩展名集**（命中才检查）：C/C++/Obj-C `.c/.cc/.cpp/.cxx/.c++/.h/.hh/.hpp/.hxx/.h++/.inc/.m/.mm`，Scala `.scala`，Java `.java`。**其余扩展名跳过并打印一条 stdout 信息行**（如 `check-patch-tree: <label>: structure check skipped for <path> (unknown extension)`；不是 problem、不进 stderr）。
- **去注释与字符串字面量后计数**：扩展 `_STRING_OR_COMMENT`（当前 97–98 行，只处理 `"…"`/`'…'`/`//…`）——**必须补 `/* … */` 块注释**（跨行）；C++ 原始字符串 `R"(…)"`、行续接 `\` 等导致误报时，按「低风险」原则扩补或对该扩展名保守处理。
- **三对括号平衡**：分别计数 `{`/`}`、`(`/`)`、`[`/`]`，任一对不相等即 problem，**problem 行点名文件路径 + 计数**（如 `<path>: unbalanced braces (544:543)`）。
- **末尾不停在未闭合结构**：加一个最小栈式（或深度计数）判定——任一括号类型「中途变负」或「结束时未归零」即 problem；只做静态计数/深度，**不做语法解析**。
- **低风险**：只对上述静态规则；命中上述扩展名但判定不可靠的个案（预处理器宏展开等）允许按「master 基线全绿」硬门控反向收紧——**若某扩展名在现有 479 patches 上产生假红，且无法廉价消除，则从扩展名集排除该扩展名并在 docstring 记明理由**，不得靠放宽计数蒙混。

### 2. 新增文件的额外断言（纳入同一检查）

新增文件（补丁含 `new file mode`，或其 base 上不存在）的最终收敛内容 = 其完整定义，须满足：namespace/大括号平衡 + 末尾不停在未闭合结构。本项由第 1 条对最终内容的检查**天然覆盖**（新增文件也是 `target_path`），无需另写一套；保留现有 `patch_integrity` 的补丁文本级检查（换行/hunk 计数/新增 `{}`）不动，二者互补不冲突。

### 3. 性能（L1 秒级）

对全仓 **12 patch set / 479 patches** 跑 `make check-patch-tree`，**实测前后 wall time**，给出结构断言的**增量时间**（目标 **<5 s**；检查本身是 O(受影响文件字节数) 的计数，应远低于此）。证据落到 `run.sh`（`time` 包裹、贴真实输出与 rc）。

### 4. `--self-test`

给 `check_patch_tree.py` 加 `--self-test`（布尔 flag，与 `--source-state` 同级互斥；命中则只跑自检并退出，不跑正常检查）：

- 内置**平衡 / 不平衡**用例：给一段平衡的 C++/Scala/Java 片段 ⇒ 无 problem；**删一个 `}`**（或构造 `}{` 反嵌套、块注释内含 `{`、字符串内含 `(` 等）⇒ 各方向均**可达 FAIL**、problem 行点名文件名 + 计数；还原 ⇒ 回绿。
- 自检 rc：所有用例符合预期 ⇒ 0，任一不符 ⇒ 非 0。
- 不并入 `_locked-check` / `make check` 阻断路径（**不改其它门控**）；如需独立 Makefile 目标可加 `check-patch-tree-self-test`，但不强制。

### 5. 文档

`docs/Process-01` §8「机器检查（10 条断言）」补一条说明（表格增一行或在 ①–⑩ 之后补一段「廉价结构自检」注记，口径与 docstring 一致）；脚本顶部 docstring 同步更新断言清单。

### 6. 不动项

不改 `apply/export` 语义（`make_patch.py`/`apply_series.py` 不碰）；不改其它门控（`check-index-blobs`/`manifest_check` 等不碰）；不改 `spec/`、`.tao/contracts/`；不升任何版本号。

## 验收

1. `python3 tools/infra/check_patch_tree.py`（= `make check-patch-tree`）在 master 基线**全绿**：12 patch set / 479 patches，`N patch set(s), M patches OK`、0 problem——新断言**不引入任何假红**。
2. `python3 tools/infra/check_patch_tree.py --self-test` rc=0：平衡用例无 problem、不平衡（删 `}` / `}{` / 块注释含 `{` / 字符串含 `(`）各方向可达 FAIL 且 problem 行点名文件名。
3. **注入可达 FAIL（端到端）**：私有源树 `private_source.sh gem5 <task-id>` 删一个 `}` → `make_patch`（`DADAO_SOURCE_ROOT` 指向私有树）重导 → `check_patch_tree`（同 `DADAO_SOURCE_ROOT`）该组件**红**、problem 行点名文件 + 计数；`cp`+md5 还原 → 回绿（贴真实 rc 与 problem 行）。
4. 增量时间实测 <5 s（前后 `time` 对比，证据入 `run.sh`）。
5. `git diff` 逐行核对：仅 `tools/infra/check_patch_tree.py` + `docs/Process-01` + `.tao/knowledge/issues-left.yaml` + `manifests/issues-counts.lock.toml` 改动；无 `apply/export`、无其它门控改动。
6. 关闭 `ISS-left-008`：`status` → `closed`、`closed_in: M20`、`resolved_by: m20-infra-031`，并 `python3 tools/infra/check_issues.py --update` 同步 `manifests/issues-counts.lock.toml` 计数基线（open 数递减）。

## 约束

- 独立 worktree（分支 `m20-infra-031`）；私有源树 `tools/infra/private_source.sh gem5 <task-id>` + 私有 build；不写共享源树/安装根、不提交 git（由 architect 收尾显式 staging 提交）。
- 证据脚本 = 运行期证据目录内固定名 `run.sh`；完成区 ≤30 行、审阅记录每轮 ≤40 行、无运行期具体路径（`.work/**` 一律 FAIL）。
- 只动本任务书列出的 4 个文件；越界改动须在完成区披露。
- 低风险静态规则：不做语法解析、不引入第三方依赖；对无法判定的扩展名跳过并打印（stdout 信息行，非 problem、不污染 rc）。

## 完成区

**测试结果**：`run.sh` 全部 PASS（0 failure）；默认门控 rc=0（12 set/479 patches，0 problem）；`--self-test` 13/13 rc=0；注入后 rc=1、恰 1 条 problem（新断言，23:22）且无 patch-integrity/⑥内容行；cp+md5 还原后 rc=0。
**修改文件**：`tools/infra/check_patch_tree.py`、`docs/Process-01-组件补丁组织与构建编排.md`、`.tao/knowledge/issues-left.yaml`、`manifests/issues-counts.lock.toml`（`git status` 仅此 4 项）。
**验收结果**：`make check-patch-tree` rc=0，14.43s；A/B（各取 2 次最小值，master 基线 vs 本分支）13924ms → 14343ms，**增量 419ms < 5 s**；注入实测见运行期证据 `logs/inject/red.err`；还原 md5 `-c` OK。
**复核**：第 1 轮 Accepted（2026-12-03；self-test 13/13、独立注入 mis-nested/unbalanced 各恰 1 条 problem、还原绿、增量 221 ms）
**新发现/坑**：`private_source.sh` 依赖 `.cache/<c>.git` 与 `.work` 软链，新建 worktree 需自行补（未入库）；结构自检的「skipped」信息行按路径各一条（116 行）会拉长 stdout，但判据仍是 rc/problem 行，符合输出契约；未来补丁若出现 `#if 0` 内不平衡括号会假红，届时按 Process-01 §8 的口径处理（当前 479 patches 全绿，无扩展名需排除）。
**遗留问题**：无。

## 审阅记录

#### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| 结构检查若放在 ⑥ 的 worktree 存在性判断之后，会漏掉「index 有、worktree 缺」的文件 | ✅已修 | 检查紧接 `cat-file` 成功后执行，早于 worktree 存在性/内容比对 | 注入时仅新断言报红，⑥ 内容行 0 |
| 仅判计数相等会放过 `}{`（计数相等、嵌套非法） | ✅已修 | 增加全括号栈：闭合必须匹配栈顶，EOF 栈非空即 problem | self-test `reversed-braces` PASS |
| 块注释/原始字符串/三引号文本里的括号会误报 | ✅已修 | 扩展 `_STRING_OR_COMMENT`（raw string、三引号、`/* */`、`re.S`） | self-test 4 个正例 + 479 patches 全绿 |
| 新断言可能只由 patch_integrity 触发（新增文件 `{}`），无法证明是「最终内容」检查 | ✅已修 | 注入选 **modified** 文件 `src/arch/generic/isa.hh`，并断言 `patch integrity`/`⑥内容不一致` 行数为 0 | `logs/inject/red.err` 仅 1 条新断言行 |
| 自检若永远返回 `[]` 或永远失败都能"过" | ✅已修 | 13 个互异用例，8 正 5 负，负例要求 problem 点名文件+计数 | `--self-test` 13/13 |
| 增量耗时可能被单次抖动掩盖 | ✅已修 | A/B 各跑 2 次取最小值再比较 | run.sh `TIME before=13924ms after=14343ms delta=419ms` |
| 116 条 skipped 信息行是否污染判据 | ❌不修 | 任务书明确要求逐扩展名外路径打印信息行；仍走 stdout、不进 problem/rc | `make check-patch-tree` rc=0、problem 0 |

#### 第 1 轮 reviewer 验收（2026-12-03 22:57–23:2x 独立重跑）

**重跑记录（均为我方命令与退出码）**
- `python3 tools/infra/check_patch_tree.py --self-test` → rc=0，`13/13 case(s) as expected`（8 正 5 负，负例 problem 均点名文件+计数）；`--self-test --source-state gem5` → rc=2 互斥生效，`--source-state` 单独仍 rc=0。
- 仓库根执行运行期证据目录内 `run.sh` → rc=1：FAIL 7 项**全部**是默认相位「基线/新脚本/还原后共享根」rc；注入相位 12 项、自测 5 项、`cp`+md5 还原、变更集恰 4 文件**全 PASS**，同轮实测 `TIME before=13392ms after=14134ms delta=742ms`；主工作树执行同一 `run.sh` → rc=2 拒绝且日志未被删。
- 共享根 22:58 直接跑（合并前）：rc=0、`12 patch set(s), 479 patches OK`、0 problem、116 条 skip 信息行走 stdout。23:04 起 rc=1，仅 2 行 = libc-test 断言⑨ + ⑥内容不一致；**同树跑 master 基线脚本同样这 2 行**（同态 A/B stderr 逐行相同）⇒ 非本任务引入。根因：master `c5c2ec848`（22:59:40 合入 libc-test 修复）更新共享源树，本分支 merge-base `c6f83a33d` 未合 master ⇒ 分支陈旧；master 树基线 rc=0、479 OK。
- 一次性校验树（branch HEAD 合入 master + 本脚本）：`make check-patch-tree` 两次 rc=0、`12 patch set(s), 479 patches OK`、0 problem（14436/14015 ms）；同态 A/B 各 2 次取小 `before=13698ms after=13919ms delta=221ms < 5s`。
- 计数现场核对 479 = 任务书 477 + 2，差异来源 `dcdc7f18c`（m20-integ-011，`components/qemu/series` +2：console.h/console.c）。
- 独立注入（私有源树，非工程师路径，均 `cp`+md5）：① 追加 `}{`（计数相等、顺序错）→ rc=1、**恰 1 条** `assertion ⑥: src/base/loader/elf_object.cc: mis-nested braces close at char 10674`，patch-integrity/内容不一致 0；② 追加 `}` → rc=1、**恰 1 条** `unbalanced braces (51:52)`；还原后私有根 rc=0、`479 patches OK`，分支仅剩 5 个声明文件、md5 与审查前快照逐个相同。
- `python3 tools/infra/check_issues.py` → rc=0（60 open/126 closed，字段约束 OK）；`--update` 幂等（锁 md5 不变）；ISS-left-008 = `closed`/`M20`/`resolved_by` 含任务号，锁 27/6/33 与 yaml 一致。
- 变更面：`git diff --name-only` = 4 个声明文件 + 任务书；无 Makefile/spec/contracts、无 apply/export；`docs/Process-01 §8` 两段与 `STRUCTURE_SUFFIXES`、stdout skip 行、problem 格式逐项一致；docstring 同步。
- 写入本记录后重跑 `make check-knowledge-refs`：分支 rc=2，6 条全部落在本任务**未改**的 m20-infra-029 任务书（分支缺 master `d2a22ab72`/`52019b781` 清理提交 ⇒ 基线红、错误集与基线逐行相同，本任务文件 0 条）；master 树 rc=0，合入态 rc=0。

**约束核验**：⑥ 检查对象 = scratch index 收敛 blob（`idx_content`，在 worktree 比对之前）✓；字符串/字符/raw string/三引号/`//`/`/* */` 剥离 + 三对括号计数相等 + 栈式嵌套 ✓；未知扩展名只打印 skip、不改 rc ✓；`--self-test` 不进 `make check` ✓；未提交 git、未用 checkout/restore/stash/pkill ✓；注入还原全部 `cp`+md5 对账 ✓。

**判决：Accepted**。非阻塞 finding：① 证据脚本把基线临时文件写进 `tools/infra/`（trap 已删，建议改放临时目录）；② 任务书写 477、现场 479（+2 来源见上），由 architect 收尾改数。分支陈旧导致的共享根红非本任务缺陷，收尾合 master 后须复跑 `make check-patch-tree`（我已在合入态实测 rc=0）。

# m20-infra-031: patch-tree 源结构自检（补丁最终内容的括号平衡）

**模块**：infra
**项目里程碑**：M20
**依赖**：无（扩展现有 `patch_integrity`，源自 `m20-integ-009`；无前置任务）
**可并行分片**：否（单文件 `tools/infra/check_patch_tree.py` + `docs/Process-01` 一处 + issue 台账，同一门控脚本，不可并行）
**预估**：2–3 h（参照 `m20-integ-009` 加 `patch_integrity` 的派单→合入实测）
**档位**：中改（复核 ≤40 min）
**状态**：待开始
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
- **低风险**：只对上述静态规则；命中上述扩展名但判定不可靠的个案（预处理器宏展开等）允许按「master 基线全绿」硬门控反向收紧——**若某扩展名在现有 477 patches 上产生假红，且无法廉价消除，则从扩展名集排除该扩展名并在 docstring 记明理由**，不得靠放宽计数蒙混。

### 2. 新增文件的额外断言（纳入同一检查）

新增文件（补丁含 `new file mode`，或其 base 上不存在）的最终收敛内容 = 其完整定义，须满足：namespace/大括号平衡 + 末尾不停在未闭合结构。本项由第 1 条对最终内容的检查**天然覆盖**（新增文件也是 `target_path`），无需另写一套；保留现有 `patch_integrity` 的补丁文本级检查（换行/hunk 计数/新增 `{}`）不动，二者互补不冲突。

### 3. 性能（L1 秒级）

对全仓 **12 patch set / 477 patches** 跑 `make check-patch-tree`，**实测前后 wall time**，给出结构断言的**增量时间**（目标 **<5 s**；检查本身是 O(受影响文件字节数) 的计数，应远低于此）。证据落到 `run.sh`（`time` 包裹、贴真实输出与 rc）。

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

1. `python3 tools/infra/check_patch_tree.py`（= `make check-patch-tree`）在 master 基线**全绿**：12 patch set / 477 patches，`N patch set(s), M patches OK`、0 problem——新断言**不引入任何假红**。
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

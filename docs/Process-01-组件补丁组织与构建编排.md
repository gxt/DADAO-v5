# 组件补丁组织与构建编排规范

> **状态**：生效（2026-09-23）｜**上位依据**：`ADR-0002 D4`（rev. 2026-09-23）
> **机器检查**：`tools/infra/check_patch_tree.py`（接入 `make check`）
> **关键词**：本规范用「**必须**（MUST）／**应当**（SHOULD）／**可以**（MAY）」表达规范性等级；凡标 **必须** 者，均由上述 checker 机械校验。
> **参考业界同类物**：quilt / Debian `debian/patches`（补丁序列）、`git-apply(1)`、Linux `submitting-patches`（补丁形态）。

---

## 1. 范围与术语

- **组件（component）**：由 `manifests/components.lock.toml` 锁定、并在 `.work/source/<name>` 建立工作树的上游仓库（当前为 `llvm-project`、`qemu`）。
- **补丁集（patch set）**：`components/<name>/patches/`（**工具链层**（LLVM/musl/picolibc）在 `toolchain/<name>/patches/`，`m23-toolchain-001`；**测试集套件**则在 `tests/tset/<suite>/patches/` 或工具链层的 `toolchain/tests/tset/<suite>/patches/`；**镜像层自有组件**（busybox、Buildroot）则在 `userland/<name>/patches/`，`ADR-0071` D2/D3）下的全部补丁，用于把上游工作树从其锁定 base commit 改造为 DADAO 定制状态。
- **树形补丁（tree-shaped patch）**：目录结构镜像上游源码树、文件名等于「上游相对路径 + `.patch`」的补丁文件。
- **目标路径（target path）**：一份补丁所作用的上游相对路径。
- **终态（final state）**：某路径在补丁集**全部应用后**的内容。

## 2. 目录形态

```
<补丁集根>/          # 组件 = components/<name>/；工具链层 = toolchain/<name>/；
                     # 测试集 = tests/tset/<suite>/ 或 toolchain/tests/tset/<suite>/；镜像层 = userland/<name>/
├── README.md      # 简明扼要，供人查阅（该组件是什么、补丁集概况）
├── changelog.md   # 每次改动，简洁（按任务一条，追加式；列表式 + 按里程碑分节）
├── series         # 补丁清单：一行一个，路径**相对 patches/**（如 target/dadao/translate.c.patch）
└── patches/       # 路径镜像树（**纯镜像**：只含 <上游相对路径>.patch）
    └── <上游相对路径>.patch
```

- `patches/` 下的目录结构**必须**镜像上游源码树；补丁文件路径**必须**为 `<上游相对路径>.patch`。
- **测试集补丁集**（补丁只改测试语料/胶水的套件，如 `embench`、`libc-test`）形态相同，位置随套件：`tests/tset/<suite>/{README.md,changelog.md,series,patches/}`（工具链层套件在 `toolchain/tests/tset/<suite>/`，`m23-toolchain-001`）；对应 manifest 的 `patch_dir`/`patch_series` 指向该目录（`INFRA-125t` 起）。
- `patches/` **必须**为**纯镜像**：其下**只**允许 `<上游相对路径>.patch` 文件；清单等元数据一律置于 `patches/` **之外**。
- **必须**保留补丁集根下的 `series`（组件 `components/<name>/series`；工具链层 `toolchain/<name>/series`；镜像层 `userland/<name>/series`），其内容为补丁相对 `patches/` 的路径，一行一个，**顺序按路径字典序**。
- 上述两个路径**必须**在 `manifests/components.lock.toml` 中显式声明：`patch_dir`（镜像树根）与 `patch_series`（清单文件）；脚本**不得**从其一推导其二。
- **不得**设 `newfiles/`、`fixups/` 等多层目录；新增文件亦以补丁表达（见「新增文件」）。
- **空补丁集首态**（2026-11-13 用户裁定；`m14-linux-001` 起）：组件**可以**先声明 `patch_dir`/`patch_series` 而 `series` 零条目——这是补丁集的首态（首个补丁尚未落地），**不是** `patchless`。合法条件三条**同时**成立，缺一即 FAIL：
  1. `series` 存在且**零个非注释条目**（注释行不计条目）；
  2. `patches/` 下 `.patch` 文件数为 **0**；
  3. 组件条目**不是** `patchless`（`patchless` 与 `patch_dir`/`patch_series` 仍互斥，见 `tools/infra/manifest_check.py`）。
- **`.gitkeep` 是断言⑤的唯一例外**：空补丁集允许 `patches/` **根下恰好一个** `.gitkeep`（空目录否则不被 git 跟踪）；它**仅**在 `series` 零条目时合法——`series` 一旦非空，`patches/` 下出现 `.gitkeep` **即 FAIL**（不得借它夹带非补丁文件，嵌套目录下的 `.gitkeep` 同样 FAIL）。

## 3. 命名

- 补丁文件名**必须**为 `<上游相对路径>.patch`，**不得**带 `NNNN` 等编号前缀。
- 例：上游 `target/dadao/translate.c` → `patches/target/dadao/translate.c.patch`。

## 4. 一文件一补丁（双向唯一）

- **必须**满足：**一份补丁只含一个 `diff --git` 条目**（不得多文件一补丁）。
- **必须**满足：**一个目标路径在补丁集中只被一份补丁触及**（不得多补丁改同一文件）。
- 由「机器检查」断言 ①、② 机械校验。

## 5. 新增文件

- 新增文件**必须**同样以补丁表达（`new file mode` + 全文 `+` 行），**不得**以裸源码文件形式存放于补丁集。
- 新增文件的补丁**必须**是其**终态**：即该路径**不得**再被补丁集中的任何其它补丁触及（与「一文件一补丁（双向唯一）」的第二条一致，但对新增文件尤须保证）。

## 6. 生成流程（源树 → 补丁集）

### 6.1 提交式流程与不变量（E1 / E8）

- **硬规则**：补丁文件**不得**手工编辑或直接修改（「硬规则：不得手工编辑补丁」）；改组件源码**必须**在 working tree（`.work/source/<name>`）中进行。
- **不变量 E1**：`.work/source/<name>` 在**任何时刻**都**必须**满足：
  1. **worktree 干净**：`git status --porcelain` 输出为空；
  2. **HEAD = 上游 base commit + 期望条数**：`git rev-list --count <base>..HEAD == 1`（非空补丁集）；空补丁集首态为 `== 0`（无补丁可应用 ⇒ 钉住的 base 就是收敛态，判据见「目录形态」/「机器检查」）。
- **E8 澄清**：导出的补丁**仍是裸 `git diff <base>`**（**不含**作者/提交信息）；本地 commit **只用于维持干净工作树**，**永不推送上游**。
- E1 由「机器检查」断言 ⑦⑧⑨ 机械校验；模块改动前/后可用「模块自检」的 `--source-state` 自检。

#### 6.1.1 硬规则：不得手工编辑补丁

- 补丁文件**不得**手工编辑或直接修改。
- 违反此规则会导致 `@@` 头行数错误、尾部截断等不可预见问题。

### 6.2 生成幂等

- 导出时**必须先与现有补丁比较**；**逐字节一致 ⇒ 不替换**（保持原文件与时间戳不变），避免 `index`/头部信息被无谓刷新。
- 由 `tools/infra/make_patch.py` 实现。

### 6.3 任务起点（E2）与导出步骤（E3）

- **E2 任务起点**：动组件**前**先自检 E1（「模块自检」）。若 `.work/source/<name>` 不干净，**必须**先把既有改动提交/收敛成「base+1 且干净」（「收敛为 1 个 commit」）；**不干净不得开始新改动**。
- **导出步骤**：
  1. **导出前必须校验 E1**，不满足**拒绝导出**（`tools/infra/make_patch.py` 以非零退出码拒绝并打印原因）。
  2. 对**每个相对 base commit 有改动的路径**，执行
     `git -C .work/source/<name> diff <base_commit> -- <path>`，输出写入 `patches/<path>.patch`。
     - **必须**使用**裸 `git diff`** 输出（非 mbox、无邮件头）。
     - **不得**使用 `git format-patch`（其不支持 pathspec，且会引入 mbox 头与编号）。
     - 因 E1 要求改动已 commit，新增文件已在 HEAD 中，`git diff <base>` 天然可见；**原 `git add -N`（intent-to-add）技巧作废，不再使用**。
  3. 生成 `series`（`components/<name>/series`）：列出全部补丁相对 `patches/` 的路径，按**路径字典序**排序。
  4. 由 `tools/infra/make_patch.py` 实现。

### 6.4 收敛为 1 个 commit（E4）

- 若在当前 base 之上已累积了本地 commit（不论 1 个还是多个），**必须**把它们收敛为**恰好 1 个**以恢复 E1：
  `git reset --soft HEAD~` → `git add -A` → `git commit`。
  - 上面按**最外层恰好 1 个本地 commit** 计；若累积了多个，改为 `git reset --soft <base>` 后重新提交。

> **补注（2026-10-02 事故；2026-10-03 按 E8 改写）**
>
> **「补丁可重建源树」的机械核对**：应用产物与 `.work/source/<name>` 内容一致 + `make check-patch-tree` 断言⑥（「机器检查」）。这是捕获 `@@` 头行数错误、尾部截断等手工编辑事故的唯一机械手段。
>
> **陷阱：含 `new file mode` 且无 hunk 的补丁可绕过 `git apply --check`**（2026-10-02 事故根因之一）。实测（git 2.43.0）：**0 字节文件**、**仅含 `diff --git` 头**（无论是否带 `---`/`+++` 行）但**不含 `new file mode`** ⇒ `git apply --check` **报错 rc=128**。**但**：只要含 `new file mode`（无论 blob 是否为空、无论是否缺 `index`/`---`/`+++` 行），**只要无 hunk** ⇒ `git apply --check` **静默通过**（rc=0）；而断言①（每份补丁恰含一个 `diff --git` 条目）和断言③（`series` ↔ `patches/` 双向一致）均无法捕获此类无 hunk 补丁。此时须靠**断言⑥**（应用产物 blob 一致性）兜底；人工审查时亦应核对补丁**含有效 hunk**。

## 7. 应用流程（补丁集 → 源树）

1. **前置校验（E5 放宽）**：工作树 HEAD **必须**属于 `{base, base+1 且该 commit 内容 == 补丁集}`；其余一律**拒绝应用**。
2. **已应用幂等（E5）**：若 HEAD == base+1、该 commit 内容 == 补丁集、且 worktree 干净 ⇒ 视为**已应用**，**跳过**（**不产生**第 2 个 commit）。
3. **逐补丁应用幂等**：按 `series` 顺序**逐补丁**处理：
   - 先对单份补丁执行 `git apply --check --reverse`：**成功 ⇒ 该补丁已应用，跳过**（不执行 `git apply`，不改 mtime）。
   - 失败 ⇒ 先 `git apply --check`（预检），再 `git apply`（应用）。
   - （动机：避免"重放⇒时间戳全变⇒几乎全量重编"，与 `INFRA-018t` 同源。）
4. **应用后自动提交（E5）**：应用完补丁集后，**自动**执行 `git add -A` + `git commit -m "dadao: <component> patch series"`。
   - **不设** local `user.name`/`user.email`（使用环境/仓库既有身份）。
   - **不设** `GIT_AUTHOR_DATE`/`GIT_COMMITTER_DATE`。
   - `<component>` 为组件名，如 `dadao: qemu patch series`。
   - 提交完成后工作树干净且 HEAD = base+1，恢复 E1。
5. **不得**使用 `git am`（本规范不保留作者与提交信息）；上述本地 commit **永不推送上游**。
6. 由 `tools/infra/apply_series.py` 实现。
7. **子模块补丁集**：同一套规则在子模块仓库内执行（base = `submodule_lock` 的 pin），组件随后把子模块新 HEAD 记为 gitlink 并随组件自己的 commit 落地；见「子模块（submodule）的获取、镜像与补丁集」。

### 7.1 写权：共享树只归合并，任务用私有树（m20-infra-003，用户 2026-11-28 裁定）

- **不变量**：`.work/source/<c>` 由**合并**动作（主会话）写成且只写成 `master` 补丁集 ⇒「机器检查」的 ⑥⑨ 不会因任务而漂。
- **任务侧**：先 `tools/infra/private_source.sh <component> <task-id>` 建私有树（`.work/private/<task>/source/<c>`，从 `.cache/<c>.git` 检出 manifest base 并应用补丁集），再以 `--source <私有树>` 或 `DADAO_SOURCE_ROOT=<私有 source 根>` 调 `apply_series.py` / `make_patch.py` / 构建；**不写共享树**（⑥⑨ 对共享树的红绿结论保持不变）。`make fetch` 只维护共享树，私有树一律由 `private_source.sh` 建。
- **合并侧**：落地 `master` 后跑 `tools/infra/replay_source.sh <component>`（`reset --hard <base>` → 应用 master 补丁集 → `--source-state` 复核 E1）；这是主控机上唯一写共享树的入口。**节点引导**（`tools/infra/bootstrap_node.sh` step 5）由脚本自证 `DADAO_SHARED_SOURCE_OWNER=node-single-writer` 写本机共享树；节点整机单写者，主控机上的**任务**不得写。
- **重放 ≠ 配置生效**：补丁集里含配置补丁（`defconfig.patch` / `Kconfig*`）时，`replay_source.sh` 之后必须重跑该组件的**配置步骤**（linux：`make linux-defconfig`）再重建；否则 `.config` 仍是旧值，`make linux-vmlinux` 因时间戳判定「无需重编」而产出**假重建**（`m20-infra-010` 实测：vmlinux 尺寸与 `CONFIG_DEVTMPFS` 均未变）。
- **守卫**：`apply_series.py` / `make_patch.py` 的目标落在共享根且 `DADAO_SHARED_SOURCE_OWNER` 为空/空白 ⇒ **rc=2** 拒绝；非空 token 放行。token 只表示「调用者自证是本共享树的唯一写者」，**不是身份认证**（主会话用 `main-session`，节点引导用 `node-single-writer`；任务不设）。

> **补注（E5 推论）：本地 commit 已存在后再改补丁时的恢复**
>
> 组件已按 E5 收敛（HEAD = base+1）**之后**若又改动了补丁集，`apply_series.py` 的前置校验会因 HEAD（base+1，其内容 ≠ 新补丁集）落在 `{base, base+1 且内容 == 补丁集}` 之外而**拒绝应用**（见步骤 1）。恢复步骤：
>
> 1. `git -C .work/source/<component> reset --hard <base>`——丢弃旧本地 commit，回到**纯 base**；
> 2. `python3 tools/infra/apply_series.py`（或 `make apply-series`）——重放**新**补丁集并自动收敛为新的 base+1（步骤 4）；
> 3. `python3 tools/infra/check_patch_tree.py --source-state`（或 `make check-source-state`）——确认 E1（worktree 干净 + `base..HEAD` 恰好 1 个 commit）。
>
> 属 E5 的**直接推论**（如何回到可应用状态），**不改** E5 决策。

### 7.2 合并后重建的判据：输入一致 + 内容级验证（m20-gem5-005 实测，用户 2026-11-29 裁定）

组件补丁合入后，共享树重建「是否等同任务私有构建」**不得**用二进制 md5 判定：

- **为什么**：`gem5.opt` 每次 relink 都内嵌构建时间戳，同源多次 relink 的 md5 必不相同（`m20-gem5-005` 实测 4 个不同值）；qemu/llvm 也可能因构建路径/时间戳产生差异。md5 只能作**记录**，不能作判据。
- **判据（三条必须同时满足）**：
  1. **输入一致**：`replay_source.sh <c>` 后 `--source-state` E1（worktree 干净 + base+1），且 `check-patch-tree` 该组件段 0 problem；
  2. **构建配置一致**：构建树 stamp（`.dadao-llvm-config` / `.dadao-qemu-config` 等）与私有构建相同；
  3. **内容级验证**：在被测二进制上跑内容判据（`--version`/`--build-info`、decode 汇总、模块探针/代表例），结果与私有构建一致。
- **例外（仍用逐字节比对）**：确定性**数据产物**——cfx 别名表、BootROM hex、`expected.tsv`/`inputs.sha256`、生成的 `.inc`/manifest 等，不经过编译，用 sha256/md5 逐字节比对是正确的。
- **归因**：内容判据不一致时，先排除输入/配置差异，再判实现差异；不得以 md5 不等直接判「重建失败」。

## 8. 机器检查（10 条断言）

`tools/infra/check_patch_tree.py` **必须**对每个补丁集断言（顶层集与每个 `submodule_patch` 集各一套，见「子模块（submodule）的获取、镜像与补丁集」）：

| # | 断言 | 说明 |
|---|---|---|
| ① | **每份补丁恰含一个 `diff --git` 条目** | 覆盖「一文件一补丁（双向唯一）」第一条 |
| ② | **目标路径全局唯一** | 覆盖「一文件一补丁（双向唯一）」第二条与「新增文件」（新增文件终态） |
| ③ | **`series` ↔ `patches/` 树双向一致** | 无遗漏、无多余、顺序为路径字典序 |
| ④ | **应用后最终 tree 与期望一致** | 见「应用后一致性」 |
| ⑤ | **`patches/` 为纯镜像** | 其下每个文件均为 `<上游相对路径>.patch`；覆盖「目录形态」的纯镜像要求。**唯一例外**：空补丁集（`series` 零条目）的 `patches/.gitkeep`，仅根下至多一个（「目录形态」） |
| ⑥ | **应用产物内容一致性** | 补丁集全量应用到 base 后，各受影响路径 blob **必须** == `.work/source` 对应文件；不一致 ⇒ FAIL |
| ⑦ | **worktree 干净（E6）** | `.work/source/<name>` 的 `git status --porcelain` 为空 |
| ⑧ | **HEAD = base + 期望条数（E6）** | `git rev-list --count <base>..HEAD == 1`（非空补丁集）／`== 0`（空补丁集首态，「目录形态」） |
| ⑨ | **HEAD 的净 diff == 补丁集（E6）** | `git diff <base> HEAD` 的净 diff（按路径、`index` 行归一化后）与补丁集**逐路径一致** |
| ⑩ | **组件 HEAD 记录子模块 HEAD（仅子模块补丁集）** | 组件 `HEAD:<子模块 path>` 的 gitlink **必须** == 该子模块 HEAD（组件 commit 钉住了打过补丁的子模块；缺此则组件工作树永远不可能干净） |

- 断言 ①–⑨ 对**每个**补丁集各跑一次（组件顶层集与每个 `submodule_patch` 集，见「子模块（submodule）的获取、镜像与补丁集」）；子模块集在**子模块仓库**里判（base = `submodule_lock` 中该 `path` 的 commit），⑩ 是组件侧的补充断言。
- 断言 ⑥ 与 ⑨ 分工不同：**⑥**＝补丁应用产物 vs **工作树**；**⑨**＝**HEAD commit** vs **补丁集**。
- **断言 ⑥ 附带的廉价结构自检**（`ISS-left-008`，`m20-infra-031`）：对断言 ⑥ 已读出的**最终收敛 blob**（补丁集应用到 base 后的内容，非单份补丁文本、非工作树），按扩展名（C/C++/Obj-C 的 `.c/.cc/.cpp/.cxx/.c++/.h/.hh/.hpp/.hxx/.h++/.inc/.m/.mm`、`.scala`、`.java`）去除字符串/字符字面量/C++ 原始字符串与 `//`、`/* */` 注释后，校验 `{}`/`()`/`[]` 三对括号**计数相等**且**嵌套合法**（中途不得反向闭合、EOF 不得有未闭合项）；不满足 ⇒ 断言 ⑥ problem 行点名文件与计数（如 `<path>: unbalanced braces (544:543)`）。其余扩展名**跳过并打印一条 stdout 信息行**（非 problem、不改 rc）。只做静态计数/栈判定，不做语法解析；新增文件因此天然被覆盖。判据实现 = `check_patch_tree.py::code_structure_problems`，正/负用例见 `--self-test`。
- 断言 ⑥ 的结构自检解决的是「补丁与**本来就坏**的源树一致」这一类：`m18-linux-016` 重导 gem5 补丁时源树缺 `} // namespace gem5`（括号 544:543），补丁如实导出、旧断言全绿，错误被固化到编译前不可见。
- **空补丁集首态的口径**（「目录形态」；判定实现 = `check_patch_tree.py::expected_commit_count`，断言 ⑦⑧⑨ 与 `--source-state` 共用同一函数，不得两套判据）：期望条数 `expected = 1 if series 非空 else 0`；断言 ④⑥ 因无可应用内容而**明确打印跳过**（不是静默通过）。非空补丁集的口径**一字不放宽**：`base+1`、`patches/` 纯镜像、`.gitkeep` 即 FAIL。
- 若 `.work/source/<name>` 缺失：沿用既有「跳过 apply 检查」的通知语义，**断言 ⑦⑧⑨ 亦随之明确打印跳过**（不得静默）。
- 任一断言失败 **必须**以非零退出码终止。

### 8.1 模块自检（E7）

- 修改某组件的模块，**改动前/改动后各查一次** E1：
  `python3 tools/infra/check_patch_tree.py --source-state`（或 `make check-source-state`）；只看一个组件时可加组件名（`--source-state <component>`，m20-infra-003）。
- 输出 HEAD、commit count 与干净状态；E1 成立 ⇒ exit 0，否则 ⇒ exit 非零。
- 不干净 ⇒ **先排查自身**（本模块改动是否遗留未提交/未收敛），**不得**带脏树继续。
- `--source-state` **复用断言 ⑦⑧ 的判定逻辑**，不另写一套。

> **检查器实现注意（路径类 grep）**：**路径类** grep/遍历检查（残留物、路径合规等）须**排除 `__pycache__`**——`tools/**/__pycache__/*.pyc` 会内嵌旧 docstring 字符串，使 `grep -r` 报 `binary file matches` 造成误报；实现时加 `--exclude-dir=__pycache__`（或先清理再扫描）。

## 9. 应用后一致性

- 补丁集全量应用后，工作树的**最终内容**必须与 DADAO 定制状态一致；校验方式为**逐组件比对 tree hash**（`git write-tree` 或等价）与参考值一致。
- 参考值由 M1 补丁集重整时记录（见组件/工具链层/镜像层/测试集 changelog：`components/*/changelog.md` + `toolchain/*/changelog.md` + `userland/*/changelog.md` + `tests/tset/*/changelog.md` + `toolchain/tests/tset/*/changelog.md`）。
- 断言 ⑥（「机器检查」）进一步验证：补丁集应用到 base 后各受影响文件的 blob 必须等于 `.work/source/<name>` 中对应文件的 blob（内容一致性，捕获 `@@` 头错误等手工编辑事故）。

## 10. 文档约定

- `components/<name>/README.md`（工具链层则是 `toolchain/<name>/README.md`）：**简明扼要**，供人查阅；说明该组件是什么、补丁集概况（不写逐补丁开发史）。**测试集补丁集**的 README 随套件落在 `tests/tset/<suite>/README.md`（工具链层套件在 `toolchain/tests/tset/<suite>/README.md`），同一要求。
- `components/<name>/changelog.md` + `tests/tset/<suite>/changelog.md`（**测试集补丁台账在 tset 目录**）：记录**每次改动**，简洁；**按任务一条**，追加式。**体例 = 列表式（不用表格）+ 按里程碑分节**：每条 = `- **<日期> <任务号或 —>**` + **摘要另起缩进行** `  - 摘要：<正文，逐字保留>`（原表其余列各占一条缩进行）；节 = `## M<k>`（节序 M1→M2→…，**节内按日期升序**；**新里程碑到来时在文末开新节**，不留空节）。形态由 L1 门控 `check-component-changelog`（`tools/infra/check_component_changelog.py`）机械校验（扫描面 = `components/*/changelog.md` + `toolchain/*/changelog.md` + `userland/*/changelog.md` + `tests/tset/*/changelog.md` + `toolchain/tests/tset/*/changelog.md`）。**入本文件判据 = 「模块 = `<name>` 的任务」∪「落地提交改过 `components/<name>/**` 的任务（本组件本体/生成物；台账本文件除外，不限模块字段；工具链层组件读作 `toolchain/<name>/**`，`m23-toolchain-001`）」**——两类任务收尾均须在「同一变更」内追加一条（即与改动同批提交，不留断档；早期任务书无 `**模块**` 字段者按该任务「变更主体是否本模块」判；**仅顺带改 `tests/**`/`docs/**`/其它模块的 `tools/**` 等、未动本组件目录者不入本文件**，属各自模块台账；口径由 `INFRA-069t` 定、2026-10-15 `LLVM-092t` 订正）。
- 补丁的开发脉络**不**在补丁集内叙述；必要时写入代码注释、组件 README/changelog 或仓库级文档。

## 11. 组件源文件规模约定

> **定位**：本节是**建议性约定**（**非强制**），**不进门控**——`make check` 不因本节阈值 FAIL。目的是**规模可视化**：当新增/修改的组件源文件过大时提醒用户，是否拆分由**人**决定。

- **规则（口径 A：我们新增的文件）**：新增的组件源文件**建议 ≤1000 行**；**>1000 行须提醒用户**；**>2000 行须考虑拆分**。
- **判据口径**：
  - **只统计「我们新增的文件」的整文件行数**（`wc -l` 等价）；
  - **修改上游文件只看「我们的增量行」**（`git diff <base> HEAD` 的 `+` 行数），**不以上游文件总行数计**。
- **报告**：`make size-report`（`tools/infra/size_report.py`）**仅报告、不阻断**——列出 **>1000 行**的新增文件（**组件 / 路径 / 行数**）与 **>2000 行**的**建议拆分**提示，并给出 **900–1000 行**「逼近」提醒；修改类文件报告**我们的增量**，并打印口径 B 的**最大增量**对照行。
- **判读**：报告为**提示性**，是否拆分由人决定；阈值（默认 1000/2000）为约定值，**非门控判据**。
- **例外**：模板/生成物按**普通新增文件**计（**不豁免**）；如需例外，另行评估并在此补记。

### 11.1 规模统计口径

| 口径 | 对象 | 统计量 | 阈值 |
|---|---|---|---|
| **A** | **我们新增的文件** | **整文件行数** | ≤1000 建议；>1000 提醒用户；>2000 考虑拆分 |
| **B** | **我们修改的上游文件** | **我们的增量行**（`+`） | 只作对照，不以上游文件总行数计 |

- **新增文件**识别：`git diff --name-status <base> HEAD` 中状态为 `A`；
- **修改文件**识别：同上状态为 `M`，增量取 `git diff --numstat <base> HEAD -- <path>` 的 `+` 数；
- rename/delete/mode 变更等**暂不纳入**统计，见「边界情况（待定）」。

## 12. 边界情况（**待定**）

以下情形在 M1 补丁集中**无实例**（实测：16 份补丁中 rename / delete / mode 变更均为 0），故本规范**暂不规定**，待出现实例时再议并补入本节：

- **重命名（rename）**：一个 git diff 条目涉及两个路径时，如何计「一文件一补丁」、补丁名用哪个路径。
- **删除（delete）**：`deleted file mode` 条目的补丁命名与计数。
- **净效果为零**：文件在补丁集内「先建后删」或「改了又改回」时，是否产出补丁。
- **mode 变更**（可执行位）、**二进制文件**。

## 14. 子模块（submodule）的获取、镜像与补丁集

- **适用范围**：带子模块的组件（当前仅 `chipyard`，共 55 个子模块）。子模块是**平台内部结构**；**只有为 DADAO 必须改动、且改动落在子模块自身源码里的文件**才以「子模块补丁集」登记（不批量纳入，只登记实际要改的），其余子模块既不打补丁也不登记补丁位。
- **锁定**：`manifests/chipyard-submodules.lock.toml` 逐条记录 `path` / `url` / `commit`，并用两个标记区分「要不要取」：
  - `lite = true` = **chipyard 上游最小构建集**（上游 `scripts/init-submodules-no-riscv-tools.sh` 的默认集），语义不得被本仓库的额外需求改写；
  - `dadao_extra = true` = **本仓库在上游最小集之外额外需要**的子模块（当前仅 `toolchains/riscv-tools/riscv-isa-sim`：conda `riscv-tools` 不含 fesvr，需其源码编 `libfesvr.a`）。
  两者在镜像与离线分发上**同等对待**，取用条件恒为 **`lite or dadao_extra`**；两者皆为 false 的条目只登记、不初始化。
- **为什么必须单列一类补丁集**：组件自己的补丁集只能改**组件工作树里的文件**；组件索引对该子模块路径只有一个 **gitlink**（`160000`），`git apply --cached` 会报 `does not exist in index`，打完 `git status` 也必然非空。因此子模块的改动必须在**子模块仓库**里成集、成 commit，组件只记录结果。
- **声明**：`manifests/components.lock.toml` 的组件条目用 `[[component.submodule_patch]]` 逐条声明，三个键都**必须**给出、互不推导：`path`（子模块相对路径）、`patch_dir`（镜像树根）、`patch_series`（清单文件）。该子模块补丁集的 **base commit 不在这里重复**，恒为同一 `path` 在组件 `submodule_lock` 中的 `commit`（两处不可能漂移）。
- **目录形态**：`components/<component>/submodules/<子模块 path>/{series,patches/}`，`patches/` 同样是**纯镜像**（`<子模块内相对路径>.patch`）；「目录形态」至「新增文件」的全部规则（一文件一补丁、目标路径唯一、新增文件以其终态表达、清单按字典序）对子模块补丁集**同样适用**。台账（README/changelog）随**组件**的 `components/<component>/{README,changelog}.md`，不另建。
- **应用（E5 同规则，各判各的 E1）**：`apply_series.py` 对每个声明的子模块补丁集，在 `<源树>/<path>` 内按「应用流程」应用并生成本地 commit（message `dadao: <component>/<path> patch series`），子模块自身满足 `clean + base+1`；随后**组件的**本地 commit 记录该子模块的新 HEAD 作为 gitlink 更新，使组件工作树同样 `clean + base+1`。顶层与子模块两类补丁集互不干扰（各自仓库、各自 base、各自 commit）。
- **生成**：`make_patch.py` 同时导出顶层与子模块补丁集，`E1/E3` 对两者分别校验；组件顶层集**不得**把 gitlink 路径导出成补丁（那不是文件改动，其内容就是子模块补丁集本身），实现里按声明路径显式跳过。
- **门控**：`check_patch_tree.py` 对**每个**补丁集（顶层 + 每个子模块）跑断言 ①–⑨，在**子模块仓库**里跑（那里是普通 tree，断言④才有意义）；另加断言⑩：组件 HEAD 记录的 gitlink **必须**等于子模块 HEAD。`check_index_blobs.py` 的扫描面同样包含子模块补丁集的 `patch_dir`；`manifest_check.py` 校验声明三键齐备、目录/清单存在、`path` 在 `submodule_lock` 里确有 pin。
- **获取与镜像**：`make fetch` 在组件声明 `submodule_lock` 时，对每个 `lite or dadao_extra` 子模块执行「`submodule init` → 把 `submodule.<path>.url` 指向本地镜像 → `submodule update --init --checkout`」。**已就绪的判据** = `HEAD == lock 中的 commit`，**或** HEAD 是它的后代且工作树干净（= 已应用该子模块补丁集的状态，见「应用流程」E5）——后者**不得**被 `checkout` 覆盖，否则会静默丢掉本地补丁 commit（与组件级「已打过补丁就放过」同一口径）。镜像缺失时**必须**明确失败并提示从主控机同步，**不得**退回公网直连。
- **镜像位置**：子模块以 bare 镜像存放于 `.cache/submodules/<由 path 确定性派生的名字>.git`；不得用 `basename` 命名（可能重名）。
- **一致性**：`tools/infra/sync_cache.py` 除组件镜像外，**必须**校验各节点子模块镜像含 lock 中全部 `lite or dadao_extra` commit（与 `fetch.py` 同一并集，不得各写一份）；缺任一即判该节点失败。子模块补丁集的本地 commit **不推送上游**（与组件本地 commit 同理），但**必须**由 `sync_cache.py` 从共享已应用树导出进子模块镜像（`refs/dadao/patched/<mirror>/<commit>`）并校验节点可取——缺该记录提交即判该节点失败。节点不再只核 lock pin：`apply_series.py` 以**固定身份/日期**（`dadao <dadao@localhost>`、日期取 base commit 的 committer 日期）提交，同一 tree 在任意节点重放得到**同一 gitlink 哈希**，与共享树记录逐项相等。
- **补丁集变更后的恢复**：子模块补丁集改动后，恢复步骤是「应用流程」的「E5 推论」的**父仓**版本——`git -C <源树> reset --hard <组件 base>` → `make apply-series`（子模块已在 `base+1` 时逐补丁幂等跳过，再重新记录 gitlink）。
- **改动尺度的硬要求**：子模块是**全组共享**的上游代码（RISC-V 配置也在用），补丁**必须**最小、且**不得**改变默认行为——凡会改变其它配置行为的分支，一律加显式开关（如 `+loadmem_be` 这样的 plusarg）并默认关闭。
- **理由（镜像）**：构建机访问 GitHub 时通时不通，逐个直连不可复现；镜像体量小（当前 30 条合计约 275 MiB，`du` 现场统计），与组件镜像同处 `.cache`，可随一次同步分发。

## 13. 迁移与变更记录

- 本规范于 2026-09-23 生效，同时 M1 补丁集由「16 份编号补丁 + `git am`」重整为「树形补丁集（67 份）+ `git apply`」。
- **rev. 2026-09-25**：补丁清单由 `patches/series` 迁至 `components/<name>/series`，`patches/` 成为**纯镜像**；manifest 新增 `patch_dir` 字段（与 `patch_series` 并列，脚本不再互相推导）；断言由 4 条增至 5 条（新增⑤纯镜像）。动机：①使「镜像上游源码树」成为字面成立且可机械校验的不变量；②`make_patch.py` 导出前整体清空 `patches/`，清单置于其外可避免「先删后建」。属 D4 的派生实现细节，未触及 D4 决策，经用户 2026-09-25 裁定**不需新 ADR**。
- **rev. 2026-10-03**（E1–E8，T3 文档分层改造）：确立「提交式流程」——E1 不变量（worktree 干净 + HEAD = base + 恰好 1 个 commit）；E2 任务起点；E3 导出前校验 E1、不满足拒绝导出、废止 `git add -N`；E4 收敛为 1 个 commit；E5 应用后自动提交（不固定 author/日期，message 固定 `dadao: <component> patch series`）、重复应用幂等、HEAD 校验放宽为 `{base, base+1 且内容 == 补丁集}`；E6 断言追加 ⑦⑧⑨（不重排 ①–⑥）；E7 模块改动前/后自检 `--source-state`（并入 `check_patch_tree.py`）；E8 澄清补丁仍为裸 `git diff`、本地 commit 永不推送上游。相应改造 `tools/infra/{make_patch,apply_series,check_patch_tree}.py`。**不改 decision 语义**，为 D4 的派生实现细节。
- **rev. 2026-10-03（INFRA-027t 收尾）**：「应用流程」补「本地 commit 已存在后再改补丁」的**恢复步骤**（`reset --hard <base>` → 重放 → `--source-state` 复核 E1），属 E5 的直接推论、**不改 E5 决策**；「模块自检」补「路径类 grep/遍历检查须排除 `__pycache__`」的实现注意。
- **rev. 2026-10-03（INFRA-028t）**：新增「组件源文件规模约定」（口径 A＝我们新增文件的整文件行数；口径 B＝修改上游文件只看我们的增量行；**非强制、不进门控**），并新增报告工具 `make size-report`（`tools/infra/size_report.py`，报告型、退出码恒 0）；原「边界情况」、「迁移与变更记录」顺延为第 12、13 节。属**新增约定**，**不改**原有各节正文与 `ADR-0002 D4`。
- **rev. 2026-10-12（INFRA-069t）**：「文档约定」增维护规则「模块 = `<name>` 的任务，任务收尾须在同一变更内追加一行」（该规则口径于 2026-10-15 经 `LLVM-092t` 由路径式口径订正，并最终定案为「模块 = `<name>` 的任务 ∪ 落地提交改过 `components/<name>/**` 的任务」，见「文档约定」）；配套把三道机械检查 `check-isa-coverage`（`toolchain/tools/llvm/gen_isa_coverage.py --check`）/`check-spec-numbering`（`tools/spec/check_numbering.py`）/`check-spec-changelog`（`tools/spec/check_spec_changelog.py`）并入 L1 `make check`。属**新增约定/门控**，**不改**原有各节正文与 `ADR-0002 D4`。
- **rev. 2026-10-15（INFRA-084t）**：「文档约定」补明组件 changelog **体例 = 列表式（不用表格）+ 按里程碑分节 + 摘要另起缩进行 + 新里程碑文末开新节**（4 个 `components/*/changelog.md` 由表格迁为列表、照旧信息无损；判据内容不变，仅「追加一行」改「追加一条」、判据标签「入表判据/不入本表」统一为「入本文件判据/不入本文件」）；「目录形态」的目录树注同步。新增 **L1 形态门控** `check-component-changelog`（`tools/infra/check_component_changelog.py`，并入 `make check`，`docs/Process-07「门控登记」` 登记；**只做形态断言**）。属**新增约定/门控**，**不改**原有各节正文与 `ADR-0002 D4`。
- **rev. 2026-11-05（INFRA-125t）**：**测试集补丁集**（`embench`、`libc-test`）随套件落 `tests/tset/<suite>/`（manifest `patch_dir`/`patch_series` 指向该目录，上游 commit 不变）；「范围与术语」/「目录形态」/「应用后一致性」/「文档约定」的台账/位置表述同步为 `components/*/changelog.md` + `tests/tset/*/changelog.md`（测试集补丁台账在 tset 目录），`check-component-changelog` 扫描面同步（**5 条断言与门控逻辑不变**）。属位置/文档同步，**不改** `ADR-0002 D4`。
- **rev. 2026-11-08（INFRA-138t）**：新增「子模块（submodule）的获取、镜像与补丁集」——子模块按 `manifests/chipyard-submodules.lock.toml` 锁定（`lite` 标最小集）、**不参与补丁集**、以 `.cache/submodules/` bare 镜像离线分发，`fetch` 校验 commit、`sync_cache` 校验节点镜像。属**新增约定**，不改 `ADR-0002 D4`。
- **rev. 2026-11-08（INFRA-140t）**：「子模块（submodule）的获取、镜像与补丁集」拆出两个标记——`lite` 保持 chipyard 上游最小集原义，新增 `dadao_extra` 表示本仓库额外需要的子模块（`riscv-isa-sim` / fesvr）；取用条件统一为 `lite or dadao_extra`，`fetch` 与 `sync_cache` 用同一并集。属**新标记 + 派生实现**，不改 `ADR-0002 D4`。
- **rev. 2026-11-09（m12-infra-003，用户裁定「我们当然需要给子模块打 patch，现在不做，以后也要做」）**：「子模块（submodule）的获取、镜像与补丁集」由「子模块不参与补丁集」改为「子模块补丁集」——新增 manifest 声明 `[[component.submodule_patch]]`（`path`/`patch_dir`/`patch_series`，base 取 `submodule_lock` 的 pin）、目录落 `components/<component>/submodules/<path>/`、应用为「子模块内 base+1 + 组件 commit 记录 gitlink」、断言增至 ⑩（组件 HEAD 钉住子模块 HEAD）、`fetch` 的就绪判据放宽为「pin 或其后代且干净」；「应用流程」增第 7 条、「机器检查」增断言⑩。属**新增能力 + 派生实现**（E1/E5/E6 语义不变，各仓库各判一次），不改 `ADR-0002 D4`。
- **rev. 2026-11-13（m14-linux-001，用户裁定「空 series 合法首篇」）**：新增**空补丁集首态**——组件可先声明 `patch_dir`/`patch_series` 而 `series` 零条目（合法条件三条见「目录形态」），`patches/.gitkeep` 为其唯一例外（`series` 非空即 FAIL）；E1 期望条数随之为 `base+0`（非空仍 `base+1`），「目录形态」/「提交式流程与不变量」/「机器检查」口径同步，判定收敛到 `check_patch_tree.py::expected_commit_count` 单一函数（断言 ⑦⑧⑨ 与 `--source-state` 共用）。属**新增合法状态 + 同笔收紧**（非空集断言一字不放宽），不改 `ADR-0002 D4`。
- **rev. 2026-11-28（m20-infra-003，用户裁定「共享源树写权收归合并」）**：新增「写权：共享树只归合并，任务用私有树」——共享 `.work/source/<c>` 只由合并动作（`tools/infra/replay_source.sh`）或节点引导（`bootstrap_node.sh` step 5，单写者自证）写，任务用 `tools/infra/private_source.sh` 的私有树；`apply_series.py`/`make_patch.py` 对共享根加 rc=2 写守卫（非空 `DADAO_SHARED_SOURCE_OWNER` token 放行，空值拒绝；token 是单写者自证，不是身份认证）；`DADAO_SOURCE_ROOT` 统一源树根（默认值不变）。断言 ①–⑩ 语义不变，⑥⑨ 的红绿结论不变。
- **rev. 2026-12-04（m20-chipyard-018）**：「子模块（submodule）的获取、镜像与补丁集」的「一致性」改写——子模块补丁集的本地 commit 由 `sync_cache.py` 导出并校验（`refs/dadao/patched/<mirror>/<commit>`），`apply_series.py` 以固定身份/日期提交使同一 tree 的 gitlink 可复现；废止「不进镜像 / 节点自行生成」旧口径（与 `m20-chipyard-007` 的 `sync_cache.py` 能力对齐）。属**新增约定 + 派生实现细节**，不改 `ADR-0002 D4`。
- **rev. 2026-12-10（m23-infra-004，`ADR-0071` D2/D3）**：补丁集位置参数化到**补丁集根**——镜像层自有组件（busybox 迁入、Buildroot 新增）在 `userland/<name>/{patches,series,README.md,changelog.md}`，与 `components/<name>/` 同一套 `apply_series`/`make_patch`/`check_patch_tree`（路径全取自 manifest 的 `patch_dir`/`patch_series`，工具零逻辑改动）；`check-component-changelog` 扫描面加 `userland/*/changelog.md`。属**位置/文档同步**，不改 `ADR-0002 D4`。
- 相关决策变更记录见 `.tao/adr/adr-0002-build-orchestration.md` 的 `## 修订`（rev. 2026-09-23）。

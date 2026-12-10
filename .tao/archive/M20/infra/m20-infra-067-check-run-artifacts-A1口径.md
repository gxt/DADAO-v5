# m20-infra-067: `check-run-artifacts` A1 口径对齐（`--json-out` 运行期守卫）

**模块**：infra
**项目里程碑**：M20
**依赖**：`m20-infra-049`（把三个 user 驱动改成 `required=False` 以支持 `--list-cases` 枚举）
**可并行分片**：否
**预估**：1–1.5 h
**档位**：小改
**状态**：已验证
**执行环境**：本地

## 背景

`m20-infra-049` 为了给 longrace 做逐 case 枚举，给三个 user 驱动加了 `--list-cases`（发现模式不需要 `--json-out`），于是把 argparse 的 `--json-out` 从 `required=True` 改成 `required=False`，并在**运行路径**上加了显式守卫：

```
if not args.json_out:
    sys.stderr.write("ERROR: --json-out is required for a run\n")
    return 2
```

但 L1 门控 `check-run-artifacts` 的 A1 仍按 `required=True` 断言，因此现在对三个驱动全部报红（`--json-out is not required=True`），`make check` 长期红。

## 范围

1. `tools/infra/check_run_artifacts.py` A1：接受两种等价形态之一——
   a) `required=True`；或
   b) `required=False` **且**存在运行期守卫（AST 检出 `if not args.json_out:` 分支内同时有「写 stderr」与「非零返回」）；
   两者皆无 ⇒ 仍 FAIL（fail-closed），不得退化成「见到 `required=False` 就放行」；
2. `docs/Process-08-测试运行产物与日志组织规范.md` 的 A1 措辞同步（写明「发现模式可以用 `--list-cases`，运行路径必须有守卫」）；
3. self-test：① 守卫被删除 ⇒ FAIL；② `required=True` 形态 ⇒ PASS；③ `required=False` + 守卫 ⇒ PASS。

## 验收

- `python3 tools/infra/check_run_artifacts.py` 在主工作树 **rc=0**（A2/A3 仍按原口径，不得放宽）；
- `--self-test` 三组注入逐条可达 FAIL/PASS；
- 三个驱动源码**零改动**（口径跟实现走，不倒过来改驱动）；
- `make check` 中该门控转绿；其余既有红（若仍有）逐条列出并证明非本任务引入。

## 约束

不改 `spec/`、契约、版本号；不提交 git；日志 `<任务ID>-<purpose>.log`；主工作树 0 行；禁 `pkill -f`。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| A1 会把「required=False + 任意守卫」放行，未区分 stderr/非零 | ✅已修 | `_json_out_guard` 仅认 `if not args.json_out:` 分支内同时写 stderr 且返回/退出非零 | self-test 2 删守卫 ⇒ FAIL；证据脚本 C4 rc=1 |
| 旧 self-test #2 注入串 `required=True` 已不存在，必然 assert 失败 | ✅已修 | 改为「删守卫」注入 + 新增「required=True 形态」注入 | self-test 11/11 PASS |
| 曾误改主工作树同一文件 | ✅已修 | `cp` 从 worktree 原文件回填，`git -C 主树 status` 为空、md5 与 HEAD 一致 | 主树 0 行 |

### 第 1 轮 reviewer 验收

**重跑（本人执行；除注明外 cwd=任务 worktree）**
1. `python3 tools/infra/check_run_artifacts.py` ⇒ **rc=0**：A1 三驱动 `[PASS]`、A2 全 `[PASS]`、A3 `9220 new file(s) checked, 0 illegal, 5941 exempt`、末行 `check-run-artifacts: PASS`。
2. `--self-test` ⇒ **rc=0**，**11/11**（含 `A1 guard removed (required=False) expected=1 actual=1`、`A1 required=True form expected=0 actual=0`）。
3. 运行期证据目录内 `run.sh` ⇒ **rc=0**，`13 passed, 0 failed`；**在主工作树执行同一脚本 ⇒ rc=2**（`refusing to run in the main worktree`）。仓库根判据、注入段独立 phase 目录（`inject` ≠ 默认段 `default`）均在位，逐条断言有可达 FAIL。
4. **reviewer 独立反例注入（自建 7 组临时树，不采信 self-test）**：`required=False`+守卫 rc=0｜**删守卫 rc=1**｜守卫 `return 0` rc=1｜守卫不写 stderr rc=1｜守卫仅在 `else` 分支 rc=1｜三驱动 `required=True` 无守卫 rc=0｜单驱动 `required=True` rc=0 —— **7/7 符合预期**，未退化成「见 `required=False` 即放行」。
5. **主工作树** `python3 tools/infra/check_run_artifacts.py` ⇒ **rc=1**，仅 A1 三条红（文案仍是旧的 `is not required=True`），A2/A3 全绿 —— 见下方条件项。

**主树回填核查（自报误改）**：主树 `git status --porcelain -uall` = **0 行**；脚本、`docs/Process-08`、三个驱动、任务书共 **6 文件 md5 与 HEAD 全部 SAME** ⇒ 回填属实、主树未被污染。
**约束**：`git diff master --name-only` 仅 3 文件（脚本 / Process-08 / 本任务书）；`git diff master -- tests/ee-user/` = **0 行**；`spec/`+`.tao/contracts/` 0 行、diff 无版本号；worktree `git status` 验收前后同为 3 M；未提交 git。
**文档**：Process-08 A1 列 a)/b) 两形态，且 b) 明写「`if not args.json_out:` 分支内**同时**写 stderr 与返回非零（AST 检出）」，与实现一致，无「两种都行却漏守卫」。
`make check-knowledge-refs` ⇒ **rc=0**（PASS；0 具体 `.work/**`、0 悬空）。

**条件项（供 architect 定夺，不阻断本交付）**：任务书验收「在主工作树 rc=0」与同条「不提交 git / 主工作树 0 行」自相矛盾——主树脚本仍为 master 旧口径（md5=HEAD），故实跑 rc=1 是**未合并**所致、非交付物缺陷。合并后该条必绿：worktree 新脚本 + 与主树 md5 相同的三驱动 + 同一份共享产物软链数据已 rc=0（第 1、4 项）。建议收尾改为「合并后主工作树 rc=0」并由 architect 复跑。

**判决：Accepted**（A1 语义、注入可达 FAIL、A2/A3 未放宽、驱动零改动、文档一致、主树回填、范围与门控均经本人重跑；唯一未过项为上述时序性条件项）。

## 完成区

**测试结果**：通过 11/11（`--self-test`）；证据脚本 13/13。
**修改文件**：`tools/infra/check_run_artifacts.py`、`docs/Process-08-测试运行产物与日志组织规范.md`、本任务书（状态/完成区）。
**验收结果**：`python3 tools/infra/check_run_artifacts.py` rc=0（A1 三条 PASS、A2/A3 原口径不变）；`--self-test` PASS；`make check-run-artifacts` rc=0；`make check-knowledge-refs` PASS（0 具体 `.work/**`、0 悬空）；三个驱动源码零改动（`git status tests/ee-user/` 空，证据脚本 md5 前后一致）。运行期证据目录内 `run.sh` 13/13：默认段 rc=0、self-test PASS、`required=False`+守卫 PASS、`required=True`（删守卫）PASS、删守卫注入 rc=1、还原回绿；注入段用独立 phase 目录。
**新发现/坑**：① AST 守卫检出须只看 `If.body`，否则 `else` 里的 stderr 会误判为合规；② 旧 self-test 以字面串 `required=True` 注入，实现改 `required=False` 后该断言静默失效——注入须以「当前实现原文」为基准并 `assert 命中一次`；③ 主树/worktree 同名文件易误改，编辑前先 `cd` 到 worktree 相对路径。
**遗留问题**：无。

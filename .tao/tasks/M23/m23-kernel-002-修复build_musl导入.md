# m23-kernel-002: 修复 `build_musl` 导入失效（两处）

**模块**：kernel
**项目里程碑**：M23
**依赖**：无
**可并行分片**：否
**预估**：30–60 min
**档位**：小改（复核 ≤20 min）
**状态**：已验证

## 背景

`build_musl.py` 随 `m23-toolchain-001` 迁到 `toolchain/tools/infra/`，但两个 kernel 侧消费者仍按旧位置导入，脚本在入口即 `ImportError`：

- `kernel/tools/linux/make_ldso_image.py:84`：`from tools.infra import build_musl as musl_elf`；
- `kernel/tests/unit/linux/m18_pthread_probe.py:60`：同一行。

实测（本任务立项时）：`python3 kernel/tools/linux/make_ldso_image.py --help` ⇒ `ImportError: cannot import name 'build_musl' from 'tools.infra'`、rc=1。该缺陷在迁移后即存在，非新引入代码逻辑问题。

## 目标

1. 两处改为导入新位置（按仓库既有的 `sys.path` 约定，例如把 `toolchain/tools/infra` 加入 `sys.path` 后 `import build_musl as musl_elf`，或使用包形式 `from toolchain.tools.infra import build_musl`；选与同目录脚本一致的写法）。
2. 同时核对两文件内其它 `tools.infra.*` 导入是否仍存在于 `tools/infra/`（`paths`/`writer_guard`/`manifest_data`/`heartbeat` 仍在，属正常，不改）。
3. 不改镜像内容、断言、测试判据。

## 验收标准（逐条贴真实 rc/输出）

1. `python3 kernel/tools/linux/make_ldso_image.py --help` rc=0；`python3 kernel/tests/unit/linux/m18_pthread_probe.py --help`（若无 `--help` 则 `python3 -c "import ..."` 等最小导入验证）rc=0。
2. 两文件对 `build_musl` 的导入指向 `toolchain/tools/infra/`；无 `from tools.infra import build_musl` 残留。
3. `check-patch-tree`/`check-dirs`/`check-knowledge-refs`/`check-comment-refs`/`check-task-number-refs` rc=0；`make check` rc=0。
4. 注入：把导入改回旧路径 ⇒ 上述命令 rc≠0；`cp`+md5 还原后回绿。
5. 完成区 ≤30 行、不写运行期路径。

## 约束

- 只改上述两个文件的导入（及必要的 `sys.path` 行）；不改 `build_musl.py` 本身、不改镜像构建逻辑。
- 不 commit、不 push；临时目录 `/tmp/opencode/m23-kernel-002/`。

## 完成区

**测试结果**：运行期证据目录内的 `run.sh --full-check` 18/18 全绿，RESULT: PASS（耗时 1m38s，含 `make check`）；无失败项。
**修改文件**：`kernel/tools/linux/make_ldso_image.py`、`kernel/tests/unit/linux/m18_pthread_probe.py`（各 +1 行 `sys.path`、改 1 行 import）；运行期证据目录内 `run.sh`。
**验收结果**：
- `make_ldso_image.py --help` rc=0；`m18_pthread_probe.py --help` rc=0；两脚本 `musl_elf.__file__` = `toolchain/tools/infra/build_musl.py`（导入前 rc=1，`ImportError: cannot import name 'build_musl' from 'tools.infra'`）。
- 两文件内 `from tools.infra import build_musl` 残留 0 处；两文件已无其它 `tools.infra.*` 导入（`paths`/`writer_guard`/`manifest_data`/`heartbeat` 属其它脚本，均在 `tools/infra/`，未动）。
- `check-dirs`/`check-comment-refs`/`check-task-number-refs`/`check-patch-tree`/`check-knowledge-refs` 各 rc=0；`make check` rc=0。
- 注入（两文件改回旧导入）：`--help` 均 rc=1 且 ldso 日志为 `ImportError`（`git status` 显示 2 文件被改，非空注入）；`cp` 还原后 md5 双侧一致（`4fda3836…`/`cd593aa5…`），复跑 `--help` 均 rc=0。
- 证据脚本在主工作树执行即 rc=2 且不写产物。
**新发现/坑**：同类缺陷还有**第三处**未修：`tdd/ee-system/system_lib.py` 的 `toolchain_bin()`/`musl_src()` 内仍 `from tools.infra import build_musl`，实测调用即 `ImportError`（该目录 6 个驱动都经 `system_lib` 取工具链路径）。另：本类「脚本入口 ImportError」**无 L1 门控覆盖**——缺陷存在期间 `make check` 仍是绿的，回归只能靠入口 `--help` 冒烟。
**遗留问题**：`tdd/ee-system/system_lib.py` 两处旧导入属任务书范围外，未改，建议另立任务（并考虑加一条「关键脚本 `--help` 冒烟」门控，避免同类静默失效）。

## 审阅记录

#### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 写法是否与仓库既有跨层导入一致 | ✅已修 | 采用 `sys.path.insert(0, str(_REPO / "toolchain" / "tools" / "infra"))` + `import build_musl as musl_elf`，与 `sdd/tools/check_asm_list_consistency.py`、`toolchain/tools/infra/check_musl_freshness.py` 同型（同目录入 path、直名导入），未引入包形式 | 两脚本 `musl_elf.__file__` 指向 `toolchain/tools/infra/build_musl.py` |
| F2 `# noqa: E402` 列对齐被改坏 | ✅已修 | 新 import 行按邻行主列对齐（`col=65`/`col=71`） | 逐行打印列号复核，同块主列一致 |
| F3 插入 path 是否遮蔽既有模块 | ✅已修（核对） | 该目录仅 `build_musl`/`build_picolibc`/`check_musl_freshness`/`test_picolibc_smoke`，与两脚本其余导入名不冲突；`tools.infra.*` 仍按 `_REPO` 解析 | `--help` rc=0、`make check` rc=0 |
| F4 注释是否触犯「禁辩解型/任务号/复述语义」 | ✅已修 | 仅保留 `# noqa: E402`；未加迁移缘由说明 | 人工核对改动行 |
| F5 入口 rc 判据是否可真红 | ✅已修（核对） | 注入段独立 phase 目录、`git status` 证非空注入、`cp`+md5 还原、`make check` 只在前置绿态跑 | 注入 rc=1/1 且 `ImportError`，还原后 rc=0/0 |
| F6 第三处同类缺陷（`tdd/ee-system/system_lib.py`） | ⏸延后 | 不属本任务文件范围，未改；已写入「新发现/坑」「遗留问题」 | 实测 `system_lib.toolchain_bin()` 抛 `ImportError: cannot import name 'build_musl'` |

**判决**：无需再修项，状态置「待验收」。

#### 第 1 轮 reviewer 验收

**判决：Accepted**（下述 rc/输出全部为 reviewer 本人现场执行，不采信 engineer 转述）

- **变更集对账**：`BASE=$(git merge-base HEAD master)` = `a0a9db9f8…`；`git diff $BASE` = 3 文件（两代码 + 本任务书），`git status --porcelain -uall` 空（注入前后两次快照一致）。两代码 diff 逐行：各 +1 行 `sys.path.insert(0, str(_REPO / "toolchain" / "tools" / "infra"))`、改 1 行 `import build_musl as musl_elf`（`# noqa: E402` 保留、列对齐随改）；无其它逻辑/注释改动，`build_musl.py` 未动；两文件 md5 `4fda3836…`/`cd593aa5…` 与完成区一致。
- **入口重跑**：`make_ldso_image.py --help` rc=0；`m18_pthread_probe.py --help` rc=0；importlib 载入两模块打印 `musl_elf.__file__` ⇒ 均为仓库根下 `toolchain/tools/infra/build_musl.py`（rc=0）。两文件 `grep 'from tools\.infra import build_musl'` 0 命中、`grep tools.infra` 0 行（无其它同类导入）。
- **门控重跑**：`check-dirs`/`check-comment-refs`/`check-task-number-refs`/`check-patch-tree` 各 rc=0（`13 patch set(s), 544 patches OK`）；`make check` rc=0、`repository checks (L1): PASS`。
- **证据脚本审核 + 重跑**：运行期证据目录内的 `run.sh` 逐条读过——每条断言有可达 FAIL 路径（计数现场派生、`sed` 未命中 ⇒ 注入计数 0 ⇒ 红、注入断言 `=2`、`trap restore EXIT` + md5 双侧比对），注入段用独立 phase 目录，非恒真、非两支同果。实跑（任务 worktree）rc=0、`RESULT: PASS` 17/17；在主工作树执行 ⇒ `refusing to run in the main worktree`、rc=2 且无写入（`git status` 空）。
- **独立注入**（`cp` 备份 + 记 md5，不用 git 还原）：把 `make_ldso_image.py` 该行改回 `from tools.infra import build_musl as musl_elf`（注入后 md5 `96f74fba…`、`git status` 显示 1 文件改，非空注入）⇒ `--help` rc=1 且日志含 `ImportError: cannot import name 'build_musl' from 'tools.infra'`；`cp` 还原 ⇒ md5 回 `4fda3836…`（与注入前相等）、`--help` rc=0、`git status` 空。
- **遗留核实**：`tdd/ee-system/system_lib.py` L71/L76 仍为旧导入，实测调 `toolchain_bin()` ⇒ `ImportError: cannot import name 'build_musl'`（属实）；承接任务书 `.tao/tasks/M23/m23-tdd-002-修复ee-system导入.md` 存在、台账 `milestones-m23.md` 有该行（派单 2026-12-13 16:08，进行中）。「`make check` 不覆盖此类入口失效」属实：全仓门控无引用这两脚本，且在**注入态**（`--help` rc=1）复跑 `make check` 仍 rc=0、`repository checks (L1): PASS`，随后已还原回绿。
- **约束核验**：未 commit/push、未改实现（变更集 = 两代码 + 本任务书）、还原一律 `cp`+md5（以 md5 相等判成功）、未代写验证脚本、临时目录已删除。
- **finding（文档级，不阻断，交 architect 收尾改）**：「提交审计」段记「提交号 `ec84359f7…`」，现场 `HEAD` = `0010c8785…`（前者为其父 WIP 提交，`git cat-file -t` 确认存在）；建议补记最终 HEAD。

#### 提交审计（architect，WIP）

- **档位**：`WIP:`（engineer 返回、reviewer 未验收，状态「待验收」）。
- **文件集对账**：`git status -uall --short` 3 项（`kernel/tools/linux/make_ldso_image.py`、`kernel/tests/unit/linux/m18_pthread_probe.py`、本任务书）与完成区「修改文件」闭合；运行期 `run.sh` 未入库（越界披露成立，仅运行期证据脚本）。
- **diff 核验**：两文件各 +1 行 `sys.path.insert(0, str(_REPO / "toolchain" / "tools" / "infra"))`、改 1 行 `from tools.infra import build_musl as musl_elf` → `import build_musl as musl_elf`；`# noqa: E402` 保留、列对齐调整；无逻辑/注释改动。
- **独立重跑**：两脚本 `--help` rc=0；`musl_elf.__file__` = `toolchain/tools/infra/build_musl.py`；两文件 `from tools.infra import build_musl` 残留 0、无其它 `tools.infra.*` 导入。
- **门控**：`check-dirs`/`check-comment-refs`/`check-task-number-refs`/`check-patch-tree`（13 patch set、544 OK）各 rc=0；`make check` rc=0（rebase 后复跑；rebase 前 rc=2 系 worktree 台账落后 master，`check-milestones-fresh` R1 误报 m23-tdd-002，rebase 后消除，非本任务缺陷）。
- **注入**：`make_ldso_image.py` 改回旧导入 ⇒ `--help` rc=1（`ImportError`）；`cp`+md5 还原（`4fda3836…`）⇒ rc=0。
- **完成区对账**：两文件 md5 `4fda3836…`/`cd593aa5…` 与现场一致；第三处缺陷 `tdd/ee-system/system_lib.py` L71/L76 仍 `from tools.infra import build_musl`（遗留问题属实，已由 m23-tdd-002 承接）。
- **提交号**：WIP `ec84359f726d44d0cb53f27b4664d8856752bdbc` → 最终 HEAD `0010c87850fa729a8a5d31d993d4591e060e991f`

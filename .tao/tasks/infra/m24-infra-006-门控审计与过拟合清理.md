# m24-infra-006: 门控审计与过拟合清理（retirement / 行锚 / 条目数）

**模块**：infra
**项目里程碑**：M24
**依赖**：`m24-infra-001`
**可并行分片**：否
**预估**：2–3 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地

## 背景

用户 2026-12-12：排查「针对某一行代码或某个条目数专门加的门控」，该删的删，不确定的交用户裁定。已先期定位到 `kernel/tests/unit/linux/check_k5.py`/`check_k6.py` 的 §4a retirement 锚点：它们断言 `docs/Process-07` 某行含特定任务号与旧/新文案，属文档行锚 + 一次性迁移表，已随阶段完成失去判据价值，且会随文档改动误红。

## 目标 / 范围

1. **审计**：遍历 L1/L2 门控（Makefile `_locked-check*` + `tools/**/check_*.py` + `kernel/tests/unit/linux/check_*.py`），按下列三类产出清单（写进本任务书「审计结论」）：
   - A 结构性/通用判据（保留）：集合双向、现场派生、schema/形状、fail-closed；
   - B 明确过拟合（本次删除）：文档行/标题锚、一次性 retirement 表、绑定单一任务号或单一历史文案的断言；
   - C 不确定（交用户裁定，不删）：条目数锁、单行权限/顺序锚、任意数量下限等。
2. **删除 B 类（本任务确定项）**：
   - `check_k5.py`：§4a.2 文档锚（`"4a.2" in doc and "m14-linux-029" in doc`）及随后对 `RETIREMENTS` 的文档行覆盖断言；删除 `RETIREMENTS` 表与相关 helper（若仅服务该断言）。
   - `check_k6.py`：§4a.3/§4a.4 文档锚、`RETIREMENTS`/`AUDIT` 的文档行覆盖断言；删除仅服务这些断言的表/helper。
   - 保留 K5/K6 的运行判据（启动、退出码、无 panic、配置 pin 等）；**不得**削弱功能门控。
3. **C 类清单**（不删，报告给用户）：至少含 `check_issues` 计数锁（`manifests/issues-counts.lock.toml`）、`check_hmon_cfx_perm`（单条权限宏 + 顺序）、`check_se_path_resolution` 的 `len(shared) >= 20` 下限、`check_ptewriteback`/`check_wuming-cycles`（若为单特性）、`check_arch_self_test` 的 `expected.yaml`、`check_manifests_guard` 文件清单；逐条写「它锁什么、为什么可能过拟合、删除/保留的代价」。
4. 不改 `tools/` 下门控脚本（由 `m24-infra-002` 在跑）；本任务只动 `kernel/tests/unit/linux/` 两个文件与本任务书。

## 验收标准

1. `git diff` 仅 `check_k5.py`、`check_k6.py`、本任务书；删除的断言/表可逐条指认，功能判据未动。
2. `python3 -m py_compile kernel/tests/unit/linux/check_k5.py kernel/tests/unit/linux/check_k6.py` rc=0。
3. 能实跑的门控实跑并贴 rc：`check_k5/k6` 若需要运行期日志则给 setup 错误说明；至少 `--selfcheck`/`--self-test`（若有）与 `make check` rc=0。
4. 反证：临时把一条保留的功能断言改错 ⇒ 对应 gate 红（若可运行）；`cp`+md5 还原后回绿。
5. 审计清单 A/B/C 三类齐全，B 类每条有「删了什么/为何」；C 类含代价。
6. 证据脚本正例/反例、主工作树 rc=2；完成区 ≤30 行、无运行期路径。

## 约束

- 只改 `kernel/tests/unit/linux/check_k5.py`、`check_k6.py`、本任务书；不碰 `tools/`、`tests/`、spec/契约、其它内核脚本。
- 不 commit、不 push；临时目录按 `AGENTS.md` §8。

## 审计结论

扫描面：Makefile 的 `_locked-check` / `_locked-check-modules` / `_locked-check-full` 目标表，`tools/**/check_*.py`（含任务号/`file:line` 锚的脚本现场统计 69 个），`kernel/tests/unit/linux/check_*.py`，`sim/tools/**/check_*.py`。判据：断言是否绑定**单一任务号、单一历史文案、文档行位置或一次性迁移表**；是则 B，结构性/派生式则 A，拿不准则 C。

### A 类（结构性/通用判据，保留）

- **集合双向**：`check-manifests-guard` A2/A3（清单 ↔ 磁盘）、K6「applet 集 == `config.min` ∩ busybox applet 表」、Makefile PHONY/`GATE_LOCKED_TARGETS` 成员、`check_tests_index` 载体↔索引双向。
- **现场派生计数**：K6 命令/用例数取自 `COMMANDS`，K5 页大小取自镜像 `.config` 与 `spec/DADAO-12 §2.2.2` 两侧一致，PT_LOAD 数读 ELF，cause id 取 `spec/DADAO-13 §2`，clocksource freq 取 `contract-see §3`。
- **schema/形状**：arch `expected.yaml` 签名流结构（`run_arch --self-test`）、issue 字段约束与分册归属、`.manifests.toml` schema v1 未知键即红。
- **fail-closed**：输入/构建树缺失 ⇒ `SystemExit`（exit 2）或「镜像可构建」直接红，不静默通过。
- **可翻转自检 + 真实注入**：两门控 `--selfcheck` 逐组翻转；`--inject` 走真实重建并以 `cp`+md5 还原。

### B 类（明确过拟合，本次删除）

1. `check_k5.py`
   - §4a.2 文档锚：`"4a.2" in doc and "m14-linux-029" in doc`（文档标题位置 + 单一任务号）。
   - `RETIREMENTS`（5 行）× 3 条文档行覆盖断言（行覆盖 / 处置三态 / 替代判据指向）——绑定 `docs/Process-07` 某行文案。
   - `retirement_problems` 的双向文案断言（新文案在 / 旧文案不在）——旧文案是一次性迁移态，无回归价值。
   - `STATIC_INJECTIONS`（`retired-back`、`retired-back-stack`）与 `run_static_injection`——只服务上述断言。
   - 随之失去引用的 `PROCESS_07` 常量、`repo_text` helper 一并删除。
2. `check_k6.py`
   - §4a.3/§4a.4 文档锚 2 条 + 文档行覆盖/审计行 19 条，依赖 4 张迁移表：`RETIREMENTS`（2 行）、`AUDIT`（6 行）、`RETIREMENTS_44`（3 行）、`AUDIT_44`（1 行）。
   - `retirement_problems` / `retirement44_problems`、静态注入 2 路（`retired-back`、`retired-back-44`）与 `run_static_injection`。
   - 随之失去引用的 `flat`、`repo_text` helper 一并删除。
3. **保留未动**：K5 的 S/T/P 组、K3 退役零命中、Makefile/L3 接线；K6 的 S/C/E 组、R 组的 panic/探针/`-d`/Makefile/L3/Process-07 目标-层表断言。删除后 `--inject` 只余真实构建注入（K5 3 路、K6 6 路）；`--selfcheck` 的 R 组改为 panic 翻转（K5 新增，K6 原有），仍逐组可翻转。

### C 类（不确定，未删，交用户裁定）

- **`check_issues` 计数锁（`manifests/issues-counts.lock.toml`）**：锁每本 issue 册的 open/closed/total 计数。可能过拟合：数字是快照，任何合法增删都要 `--update`，存在「为记账而记账」；但它挡住「删掉一条 open 条目在全部门控里静默消失」。删的代价：open issue 无声蒸发；留的代价：每次改动多一步 `--update`。
- **`check_hmon_cfx_perm`（单条权限宏 + 顺序）**：锁 `hmon_k0_vast.S` 中恰一条 `OPEN_SUPV_REGS cfx_blk`、位于 `cfx_time` 之后 `cfx_power` 之前，并对固件反汇编与 `OPEN_SUPV_ALL=0` 反例双向核对。可能过拟合：绑定单一宏名与相邻顺序，hmon 固件若改用别的授权机制或重排会红。删的代价：该回归曾有实测（宏被重写删除 ⇒ 内核首次访问块设备 CFXPERM），行为门控覆盖不到；留的代价：固件布局改写必须保留这一行。
- **`check_se_path_resolution` 的 `len(shared) >= 20`**：锁跨引擎断言行数下限。可能过拟合：20 是随探针当前断言数取的任意下限，探针合法精简到 19 条即红。删的代价：探针只剩两三条也能「与 host 一致」真空通过；留的代价：动探针要改常数。
- **`check-pte-writeback`（单特性结构守卫）**：锁 gem5 `writePteOr` 在有 cache model 时走 CPU 数据口、并保留 `physProxy` 回退，且 `readPte` 对称。可能过拟合：锁函数结构，重命名/重构即红；但该缺陷行为上自愈（下一次 walk 覆盖），没有别的可观测判据。删的代价：A/D 位被陈旧写回覆盖无门控；留的代价：改这两个函数要同步改门控。
- **`check-wuming-cycles`（单特性、文档即真源）**：锁 264/264 覆盖、类集 == 文档 §2、每条周期文本必须是所引文档行的逐字子串、生成物逐字节等于现场重解析。可能过拟合：264 随指令契约规模变化，文档合法改写只要动了周期措辞就必须保持逐字；但它是防「手抄周期表」的唯一机械手段。删的代价：周期表可与规范脱钩；留的代价：文档编辑受逐字约束。
- **`check_arch_self_test` 的 `expected.yaml`**：`run_arch --self-test` 校验 arch.yaml 的 profiles/kind、各 `expected.yaml` 的签名流结构、驱动 `--selfcheck`、后端 fail-closed。可能过拟合：签名槽形状随 ISA/用例演进，属结构而非取值断言。删的代价：形状坏的 `expected.yaml` 会让 arch 跑批真空通过；留的代价：改签名流格式要同步自检。
- **`check_manifests_guard` 文件清单**：锁注册表目录的 `.manifests.toml` 双向文件/子目录集合、sha256、`ignore` 合法性。可能过拟合：任何合法新增文档都要同批改清单（设计意图，但摩擦大）。删的代价：新增逃逸与删除无声重新出现；留的代价：受管目录每次增删都改数据。
- **附带候选（本轮扫描新发现，未动）**：`sim/tools/gem5/check_converge.py` 在 5 处硬编码 263 个 id（契约本身可由 `contracts/opcodes.yaml` 派生，加一条指令就要改门控）；`check_k2.py` G12 的 `len(asserts) >= 4`、`check_k0.py` 的 `PT_LOAD 数 >= 1`、`cpio 条目数 >= 2` 属任意下限（防真空，代价低）；K6 R 组保留的 Process-07 目标-层表行锚与 Makefile 断言重复，同属「文档行锚」但不在本任务删除枚举内。

## 完成区

**测试结果**：`py_compile` rc=0；`check_k5 --selfcheck` rc=0（S×2/T/P/R 各一翻转）；`check_k6 --selfcheck` rc=0（S×2/C×2/E/尺寸/R）；`check_k5 --only R` 10/10 rc=0；`check_k6 --only R --no-build` 16/16 rc=0；`make check` PASS rc=0（0 条 FAILED）；证据脚本 13/13、rc=0（注入→红→`cp`+md5 还原→回绿）。两文件 -375/+33 行，K5 R 组不再读 `docs/Process-07`。
**修改文件**：`kernel/tests/unit/linux/check_k5.py`、`kernel/tests/unit/linux/check_k6.py`、本任务书。
**验收结果**：`make check` 末行 `repository checks (L1): PASS`；K5 R 含 K3 退役零命中、Makefile/L3 接线；K6 R 含 panic/探针/`-d`、Makefile/L3、Process-07 目标-层表断言；注入臂实测 `--only R` rc=1 且命中「入 PHONY」失败行，还原 md5 一致后 rc=0。
**新发现/坑**：① K5 `--selfcheck` 基线即 `NameError: sigsegv`（HEAD 版复现同样报错），已改用 `signal_number("SIGSEGV")`；② K6 自检/门控需 `PYTHONPATH=toolchain`（`userland/busybox/build.py` 的 `from tools.infra import build_musl` 只在 `toolchain` 在搜索路径时解析），属既有环境前置；③ `docs/Process-07 §4a` 正文仍写 `--inject retired-back`，静态注入已随断言删除，待文档批次同步（本任务禁改 docs）；④ 证据脚本运行中再编辑脚本会令 bash 按字节偏移续读并报 EOF，长脚本须先定稿再跑。
**遗留问题**：C 类 8 项（见「审计结论」）待用户裁定；Process-07 §4a 的静态注入描述待后续文档批次同步。

## 审阅记录

### 第 1 轮 engineer 自审

判决：通过（无未修 finding）。逐行复核：删除后无残留引用（grep `RETIREMENTS|STATIC_INJECTIONS|retirement_problems|PROCESS_07|flat(` 全 0）；新增/改写注释只述事实（R 组职责、scan_scope 豁免原因），未引入任务号；所有输出取自真实运行。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| K5 selfcheck R 传参类型错（`judge_r` 要 runs 映射） | ✅已修 | 包一层 `{"S": {"rc","text","cmd"}}` | selfcheck rc=0，R 翻转 PASS |
| 两次编辑方向写反，误把 helper 改回 | ✅已修 | 按 `grep` 定位逐处修正 | py_compile rc=0；删除项 0 命中 |
| K5 selfcheck 基线 `NameError: sigsegv` | ✅已修 | 改用 `signal_number("SIGSEGV")` | HEAD 版复现同错；现 selfcheck rc=0 |
| 证据脚本 report 期望/实际字符串不同构致假红 | ✅已修 | 条件成立时输出与期望同构 | 全量重跑 13/13 rc=0 |
| 运行中编辑证据脚本致 bash EOF | ✅已修（规程） | 定稿后重跑、运行期不再编辑 | 重跑 rc=0 |

#### 第 1 轮 reviewer 验收

判决：**Accepted**（2 条文档级 finding，交 architect 收尾改）。HEAD `66e83ec1a`；验收前后 `git status --porcelain -uall` 空、k5 `ef438147…` / k6 `e07f2948…` md5 相等（注入已还原）。

**重跑记录（全部本人执行）**
- `git show --numstat 66e83ec1a` → 3 文件：k5 +25/−152、k6 +8/−223、任务书 +55/−6；`git diff --name-only a81d92018..HEAD` 恰这 3 文件，越界=0（`components/`、`tests/` 零差异）。
- 删除核验：`grep -n "RETIREMENTS|STATIC_INJECTIONS|retirement_problems|PROCESS_07|repo_text|retired-back|4a.2|4a.3|4a.4|run_static_injection"` 两文件 → 命中仅 K6 的 `PROCESS_07` 常量与其 3 条**目标-层表**断言（L3 / 非 L2 / 代表命令），K5 仅 docstring 与日志目录名（均为基线已有）；K5 已不读 `docs/`（grep 0）。删除行逐条指认 = 迁移表 / 文档锚 / 静态注入 / 只服务它们的 helper，无功能断言被删。
- 功能保留抽查：`check_k5 --selfcheck` rc=0（S×2/T/P/R 各一翻转）；`check_k6 --selfcheck` rc=0（S×2/C×2/E/尺寸/R）；`check_k5 --only R` **10/10** rc=0（K3 退役零命中 + PHONY/lock/L3/help）；`check_k6 --only R --no-build` **16/16** rc=0（panic/探针/`-d`/Process-07 目标-层表）。
- `python3 -m py_compile` 两文件 rc=0。
- `make check` 共 8 次：**2 次 rc=0 PASS**（本人首跑、证据脚本首跑）；6 次 rc=2，全部同错误集 `check-patch-tree: 20 problem(s)`（embench-iot / chipyard）。根因=并发+过期基线：master 于 17:50–17:54 合入 4 笔（`4af4e61b4`、`e4ea46cb5`、`c4dcf538a`）并重放共享源树（源树 mtime 17:50:00 / 17:54:19 与合入时刻吻合）；本分支基线 `a81d92018` 落后；代表性文件源树 HEAD diff == **master** 补丁（diff rc=0）、≠ 本分支补丁（rc=1）。判**基线红/环境并发**，不归因本任务；architect 合并前本须 rebase，rebase 后须复跑 `make check` 确认回绿。
- 可达 FAIL（本人独立注入）：向 k6 注入已删标记 `RETIREMENTS_44` → 在仓库根执行运行期证据目录内的 `run.sh` → `[FAIL] B 类删除项… 实际=k6 RETIREMENTS` + `[FAIL] make check rc`，`RESULT: FAIL` **rc=1**；`cp` 还原后 md5 `e07f2948…` 相等、`git status` 空 → 重跑除基线性 `make check` 外 12 项全 PASS。脚本自带注入亦实测：`保留断言被改错 ⇒ R 红 = rc=1 且命中失败行`、还原 md5 一致、R 回绿 rc=0。
- 主工作树执行同一 `run.sh` → `refusing to run in the main worktree` **rc=2**（按约定只跑一次）。变更集断言用 `BASE=$(git merge-base HEAD master)` 的「未提交 ∪ BASE..HEAD」= 声明 3 文件（PASS）。

**约束核验**：只动 k5/k6/任务书 ✓；未 commit/push（HEAD 仍 `66e83ec1a`）✓；审计清单 A/B/C 齐全，B 类逐条有「删了什么/为何」，C 类 8 项（含 converge 263）逐条有锁什么/过拟合点/删留代价 ✓；本任务未删 C 类 ✓；完成区 ≤30 行、无运行期路径 ✓；新增注释只述事实、无任务号/日期 ✓。

**Finding（文档级，不阻断，按 6.5 交 architect 收尾改）**：F1 完成区「证据脚本 11/11」实为 **13 项**（脚本 13 条 report，13/13 PASS）；F2 `make check` 后期基线红须 rebase 后复跑确认（见上，非本任务改动引起）。

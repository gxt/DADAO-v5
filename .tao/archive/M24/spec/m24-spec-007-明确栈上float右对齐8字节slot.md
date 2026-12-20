# m24-spec-007: 明确栈上 float 右对齐 8 字节 slot

**模块**：spec
**项目里程碑**：M24
**依赖**：无
**可并行分片**：否（改 spec/contract 文本）
**预估**：30–60 min
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地

## 背景

审查基线 `ea800173b` 清单 #48 的「栈上 float 位置」项经用户 2026-12-18 裁定：**选 A（栈上 `float` 右对齐到 8 字节 slot 的 bytes 4..7，bytes 0..3 为填充/不作规定）**。`sdd/spec/DADAO-21-ABI-应用程序二进制接口.md` §3.2.2 / §3.2.4 / §3.3 目前只在可变参数 §3.3 给出「8 字节 slot 内 N 字节有效值右对齐（byte 8-N..7），低地址字节为扩展/填充位」的笼统表述，未明确普通命名栈溢出参数、HFA `float` 叶子栈槽及 `va_arg` 栈路径的 `float` 位置（现有 LLVM 实现在栈路径把 4 字节 `float` 放在 slot 起始 bytes 0..3，而 RF 寄存器保存区在 bytes 4..7）。需把用户裁定的 A 口径写成无歧义的 ABI 规范并同步投影。

## 目标 / 范围

1. 修改 `sdd/spec/DADAO-21-ABI-应用程序二进制接口.md`（§3.2.2 标量参数、§3.2.4 栈溢出规则、§3.3 可变参数/大端序 slot 布局及必要处）：明确规定 **8 字节栈参数/保存槽内 `float`（binary32）占低 32 位即第 4..7 字节（右对齐），第 0..3 字节为填充且不作规定**；与 RF 寄存器低 32 位经大端 `stm.o` 落到 bytes 4..7、以及 §3.3 的 N 字节值右对齐规则一致；明确同样适用于命名参数栈溢出、HFA 的 `float` 叶子栈槽、`va_arg` 栈溢出路径（C 默认实参提升的 `float→double` 规则不变）。
2. 同步归一化合约 `sdd/contracts/contract-abi.md` 的相关投影（§4.2/§4.3/§6.4 等如有 `float` 栈槽表述）与 `sdd/spec/.manifests.toml`（DADAO-21 sha256）；核对是否有其它 spec 分册/数据需要同义同步，做最小同步。
3. 版本号：用户未授权升版本号，**不得升 `sdd/spec`/`sdd/contracts` 版本号**；按变更记录惯例记事实。
4. 验证：`check-spec-drift`/`check-contract-spec-facts`/`check-spec-refs`/`check-contract-relocs`/`check-spec-numbering`/`check-spec-changelog`/`check-spec-purity`/`check-manifests-guard`/`check-knowledge-refs`/`check-dirs`/`check_task_number_refs.py --check`/`check_milestone_residue.py --check`/`make check`（既有基线红逐行归因）；证据脚本落运行期证据目录内的 `run.sh`：默认+至少 1 路文档断言/一致性注入红→`cp`+md5 还原→回绿、主工作树拒绝 rc=2、变更集=未提交∪`$BASE..HEAD` 仅声明文件。

## 验收标准

1. `DADAO-21` 明确规定栈上 `float` 在 8 字节 slot 右对齐 bytes 4..7、bytes 0..3 填充未规定，覆盖命名栈参数/HFA 栈叶/va_arg 栈路径；contract-abi 投影同步；版本号未升。
2. 不修改 LLVM/QEMU/gem5/RTL/内核/musl 实现代码（实现修复由 `m24-llvm-005` 等后续任务完成）；不改其它语义/测试判据。
3. 相关门控 rc=0；证据脚本可失败可回绿；主工作树拒绝 rc=2；完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮 engineer 自审写入任务书。

## 约束

- 允许改：`sdd/spec/DADAO-21-ABI-应用程序二进制接口.md`、`sdd/contracts/contract-abi.md`、`sdd/spec/.manifests.toml`、必要同义文档/任务书；不改实现/RTL/组件补丁/测试判据；不改版本号；不 commit/push；临时目录按 `AGENTS.md` §8。
- 文档遵循 `AGENTS.md` §9；不写运行期/宿主路径。

## 完成区

**测试结果**：通过 49/49（运行期证据目录内的 `run.sh` 默认段 + 注入段全 PASS，含 4 路注入红→`cp`+md5 还原回绿）；spec/contract 专项门控全 rc=0；`make check` 既有基线红 3 类，非本任务引入。
**修改文件**：`sdd/spec/DADAO-21-ABI-应用程序二进制接口.md`、`sdd/contracts/contract-abi.md`、`sdd/spec/.manifests.toml`（DADAO-21 sha256 `d5a4811d…` 同步）、本任务书、运行期证据目录内的 `run.sh`
**验收结果**：`run.sh` 默认段 PASS（spec/contract 锚点 + manifest sha256；`check-spec-drift`/`check-contract-spec-facts`/`check-spec-refs`/`check-contract-relocs`/`check-spec-numbering`/`check-spec-changelog`/`check-spec-purity`/`check-spec-cite-targets`/`check-manifests-guard`/`check-knowledge-refs`/`check-dirs`/`check-task-number-refs --check`/`check-milestone-residue --check` 全 rc=0；主工作树拒绝 rc=2；变更集 = 未提交 ∪ BASE..HEAD 仅 spec/contract/manifest/任务书）；注入段 4 路（§3.2.2 改 `bytes 0..3` / 删 §4.2 bullet / manifest sha256 改 0 / 加越界文件）均红后还原回绿；版本仍 0.9.5 未升。`make check` 在 `check-patch-tree` 处因既有基线红停止：该红 20 行与干净主工作树逐行 diff=0；其余 L1 目标补跑后仅 `check-isa-coverage`（2 项，基线同）、`check-cfx-aliases`（DADAO-12 行号差 1，基线同）、`check-temp-dirs`（5 条他会话陈旧目录）红，均非本任务引入且与基线逐行相同。
**新发现/坑**：`DADAO-21` 原「大端序 slot 布局」把低地址字节笼统写为「符号/零扩展位」，与 `float` 填充未规定冲突，已按整数扩展位 / `float` 填充位拆分；`sdd/data/abi.yaml` 与其它 spec 分册无 `float` 栈槽同义事实，无需同步；`make check` 曾等待共享 gate.lock 前人 stale 占用 36.8s 后取得，非阻断。
**遗留问题**：无（实现修复归后续 `m24-llvm-005`；基线红与基线逐行相同，不阻断）。

## 审阅记录

### 第 1 轮 engineer 自审

- **变更范围**：4 个受控文件（spec/contract/manifest/任务书）；无实现/组件/测试/RTL 改动；版本号未升；`sdd/data/abi.yaml`、其它 spec 分册无同义事实需同步。
- **Finding 1（已修）**：§3.2.2 初稿「C 默认实参提升不变」紧邻命名标量参数，易被误读为命名 `float` 也提升；改为「C 标准默认实参提升（`float` 提升为 `double`，见 §可变参数）不受本条影响」。复验：`run.sh` spec 锚点 PASS。
- **Finding 2（已修）**：`run.sh` 注入 E1 只替换首处 `bytes 4..7`，同段后句仍含该串导致 token 检查假绿；改为断言唯一措辞「即大端序下的 `bytes 4..7`」，重跑注入红并点名该 token、还原回绿（49/49）。复验：`run.sh` PASS。
- **Finding 3（已核）**：原 §3.3 笼统「低地址字节为符号/零扩展位」与 `float` 填充语义冲突；已拆为整数扩展位 / `float` 填充位且不作规定。复验：`run.sh` `spec:s33_old_blanket_float_extension_removed` PASS。
- **Finding 4（已核）**：`contract-abi` 新增引用 `[DADAO-21 §可变参数 §大端序 slot 布局]` 等可解析；`check-spec-refs`/`check-spec-drift` rc=0；spec 变更记录无 §/任务号/表格；manifest sha256 与实测一致。复验：门控日志全 PASS。
- **注释/出处（§9）**：规范正文只写 ABI 契约事实，无任务号/日期/辩解句；`check-spec-purity` PASS（23 册 0 命中）。
- **自审判决**：所有 finding 已修或已核，无未决项；状态 `待验收`。

### 第 1 轮 architect 提交与文件集审核

- **档位**：WIP（状态 `待验收`，reviewer 尚未验收）。
- **首个提交**：`ca4a25dc9216d1a8f34c26e5fa9c54705b3f7c39`（`WIP: m24-spec-007 明确栈上 float 右对齐 8 字节 slot`）。
- **文件集对账**：显式 staging 4 文件 = 完成区「修改文件」声明（`run.sh` 为运行期证据不入库），全在任务范围（spec/contract/manifest/任务书）内，无越界/多提/漏提；`sdd/spec/.manifests.toml` 已同步 DADAO-21 sha256（`d5a4811d…`）且 `check_manifests_guard.py` RC=0 PASS（受管目录清单一致）；版本号未升（仍 0.9.5）。
- **未 push**、未 merge master、未删 worktree、未改主工作树台账。

### 第 1 轮 reviewer 验收

- **输入绑定**：`BASE=$(git merge-base HEAD master)=ad4e149168d1908d482046fd1c6f1b0e23875839`；任务书引用提交 `3387e30f1f94f6d67a7a37c32aeb279fd916fd43`、`ca4a25dc9216d1a8f34c26e5fa9c54705b3f7c39` 均 `git cat-file -t`=commit；变更集=未提交∪BASE..HEAD=4 文件（spec/contract/manifest/任务书），无未提交残留；任务树的运行期目录软链指向主工作树（与任务树创建方式一致）；spec sha256 `d5a4811dd78bebd3932ffbec931cb7a7db476f3cf6c2d95db6fcd9e8fc7eff06` 与 manifest 一致。
- **run.sh 实跑**（任务 worktree，运行期证据目录内 `run.sh` 无参）：rc=0，72 行 `[PASS]`、0 `[FAIL]`、`RESULT: PASS (49 checks)`；其中 13 个门控（spec-drift/contract-spec-facts/spec-refs/contract-relocs/spec-numbering/spec-changelog/spec-purity/spec-cite-targets/manifests-guard/knowledge-refs/dirs/task-number-refs --check/milestone-residue --check）实测 `expected_rc=0 actual_rc=0`；脚本内含主工作树拒绝 `expected=2 actual=2` 与四路注入红→还原回绿断言。另行在干净主工作树执行 `run.sh --default`：`MAIN_RUN_EXIT=2` + `refusing to run in the main worktree`；分支任务树 `run.sh --inject`：rc=0，`RESULT: PASS (29 checks)`。
- **独立门控复跑**：`check-spec-drift`/`check-contract-spec-facts`/`check-spec-refs`/`check-contract-relocs`/`check-spec-numbering`/`check-spec-changelog`/`check-spec-purity`/`check-spec-cite-targets`/`check-manifests-guard`/`check-knowledge-refs`/`check-dirs` 全 rc=0；`check_task_number_refs.py --root . --check` rc=0；`check_milestone_residue.py --check` rc=0。与 spec/contract 无关的 L1 基线红按「日志核对」采信完成区逐行 diff=0 归因，未重跑。
- **独立注入（不同于 engineer 注入点）**：在临时 git 仓库内复制的 spec/contract 树（不在任务树）把 §3.3「大端序 slot 布局」的 `float`（binary32，N=4）为填充位、不作规定（原句 `**不作规定**`）改为「符号扩展位」→ `run.sh --inject` rc=1，`RESULT: FAIL (5 failed / 24 passed)`，失败项名 `spec:s33_bigendian_slot_float_padding`，期望 `[]`，实测缺失两项：`float`（binary32，N=4）为填充位 / 不作规定，连带 manifest sha 失配、change-set 失配；`cp`+md5 还原（改前/改后 md5 同为 `7ca6acdfcdfd29cf741e46ddc1c9e919`，与任务树该 spec 文件 md5 一致；md5 已不再写入判据）后任务树 `run.sh --inject` rc=0 `RESULT: PASS (29 checks)`。
- **技术核对**：§3.2.2 明文「右对齐、低 32 位、大端 `bytes 4..7`、`bytes 0..3` 填充不作规定」，覆盖命名栈溢出/HFA `float` 叶子/`va_arg` 栈路径、C 默认提升不变；§3.2.4、§3.3（步进 3、大端序布局、float 寄存器表示）、contract-abi §4.2/§4.3/§6.4 同义；与 RF 保存区（`stm.o` 落 bytes 4..7）一致；版本 0.9.5 未升（无 0.9.6）；sdd/data/abi.yaml 经 grep 确认无 float 栈槽同义事实；无实现/组件/RTL/测试改动。
- **finding**：无阻断。进程/资源事件（非任务产物、不影响交付判定）：验收中任务 worktree 与运行期证据目录（主工作树侧共享目录）被并发会话删除（`git worktree list` 显示 prunable）；reviewer 用 `git worktree add` 按原 HEAD 重建并恢复软链，文件内容未变（4 文件 md5 与注入前一致，变更集仍只有 4 个声明文件）。并行 reviewer 的 `make check-modules` 在跑，本任务未触发 `make check`，避免装共享安装根。
- **判决**：Accepted（快检查全量重跑 + 独立注入红→还原→回绿；约束全守住）。

### 第 1 轮 architect 交叉复核（/complete 步骤 2.5）

- **复核结论**：确认 reviewer 第 1 轮 Accepted 成立——验收标准 3 项全核、约束无违反、判决不严不松；无遗漏关键验收项。
- **关键核验**：spec §3.2.2（新增「栈上 float 的槽布局」）/§3.2.4/§3.3（步进 3、大端序 slot 布局拆整数扩展位与 float 填充位、float 寄存器表示）与 contract-abi §4.2/§4.3/§6.4 均明写 `float` 右对齐 `bytes 4..7`、`bytes 0..3` 填充不作规定，覆盖命名栈溢出/HFA `float` 叶/`va_arg` 栈路径，C 默认提升不变；版本仍 0.9.5（grep 无 0.9.6），changelog 记「（内容改，版本仍 0.9.5）」；manifest DADAO-21 sha256 `d5a4811d…` 与实测 `sha256sum` 逐字一致；`check-manifests-guard` / `check-knowledge-refs` / `check-task-number-refs` 均 PASS；spec/contract 新增行无运行期/宿主路径、无任务号/日期/辩解句（`check-spec-purity` 由 reviewer 复跑 PASS）；完成区 7 行 ≤30；变更集 = 未提交 ∪ `BASE..HEAD` 仅 4 声明文件，无实现/组件/RTL/测试改动。
- **并发删除事件观察**：worktree 现 HEAD `3387e30f1`、branch `m24-spec-007`、`git worktree list` 无 prunable；`.work`/`.dadao` 软链指向主工作树；`git status --porcelain -uall` 仅任务书未提交，spec/contract/manifest 与 HEAD 逐字节一致（spec sha256 与 manifest 相符），故并发删除/重建未影响提交内容。
- **提交**：显式 staging 仅本任务书（含 reviewer 验收记录 + 本交叉复核记录），提交到分支 `m24-spec-007`；未 push、未 merge master、未删 worktree、未改主工作树台账。注意：master 已领先分支基点 `ad4e14916` 4 提交（infra/qemu/chipyard/testcases/toolchain，均不触及 spec DADAO-21/contract-abi/manifest），主会话 `merge --squash` 前需按 `AGENTS.md` 先验 `git merge-base --is-ancestor master <分支>`、不成立则 rebase。

# m23-testcases-003: BootROM 向 smon 开放 cfx_blk

**模块**：testcases
**项目里程碑**：M23
**依赖**：`m23-spec-001`（cfxha 33 已分配）、`m23-linux-001`（内核驱动需要 supv 权限；本件为其前置）
**可并行分片**：否（单固件一行 + 回归）
**预估**：1–2 h
**档位**：小改（复核 ≤20 min）
**状态**：已验证

## 背景

内核在 `cfx_umon`（ADR-0066 D1）上下文，`cfx_blk` 的 supv source 0 需要内核 early pass 打开，但 **BootROM 仍须先把 cfx33 交给 smon**（`tests/ee-vast/hmon_k0_vast.S` 的 `OPEN_SUPV_REGS` 列表没有 `cfx_blk`）。`m23-linux-001` 打开 `CONFIG_DADAO_BLK=y` 后，默认 K6 镜像在首次访问 cfx_blk 处 `CFXPERM` 停机（`die mode=2 code=0xe7`）；该任务已用一行固件变体验证驱动完整功能，但按约束未改本文件。

## 目标

1. `tests/ee-vast/hmon_k0_vast.S` 在 `OPEN_SUPV_ALL` 块内加 `OPEN_SUPV_REGS cfx_blk`（放在 cfx_time 之后、cfx_power 之前）；同步该段注释（如列举 cfx 的说明）。
2. 不改其它 cfx 的开放面；`OPEN_SUPV_ALL=0` 的权限负例变体不含 cfx_blk（与本件语义一致）。
3. 若 `cfx_blk` 别名在汇编层不可用，按 `contracts/cfx-aliases.txt`/`.tao/contracts/contract-cfx-aliases.md` 确认别名已存在（`m23-spec-001` 已加）；不得手写数字替代别名。

## 接口规范

- 输入：`tests/ee-vast/hmon_k0_vast.S`、`contracts/cfx-aliases.txt`、`m23-linux-001` 的 `CFXPERM` 证据。
- 输出：固件一行 + 注释；K0/K6 回归证据。
- 约束：只改 `tests/ee-vast/**`；不改内核/qemu/gem5/spec/契约。

## 验收标准（逐条贴真实 rc/输出）

1. `grep` 显示 `OPEN_SUPV_REGS cfx_blk` 在 `OPEN_SUPV_ALL` 块内、且 `OPEN_SUPV_ALL=0` 负例路径不含它。
2. `make check-linux-k0` rc=0（146/146，与基线同）；`make check-linux-k6` rc=0（111/111，与基线同）。
3. 组装/固件构建 rc=0；`check-arch-self-test`/`check-inst-asm` rc=0。
4. **可达 FAIL**：删该行 ⇒ 用 `m23-linux-001` 的驱动分支（或最小 cfx_blk 访问探针）实测 `CFXPERM`；`cp`+md5 还原后回绿（若内核分支不可用，至少用权限位探针/负例证明）。
5. `check-tasks`/`check-knowledge-refs`/`check-dirs` rc=0；完成区 ≤30 行、不写运行期路径。

## 约束

- 不 commit、不 push；失败保留现场；临时目录 `/tmp/opencode/m23-testcases-003/`。

## 完成区

**测试结果**：运行期证据目录内的 `run.sh` **PASS 32/32，rc=0**（计数取脚本 `SUMMARY` 现场输出）：`make check-linux-k0` rc=0（146/146，改前基线 146/146）、`make check-linux-k6` rc=0（111/111，改前基线 111/111）；cfx_blk supv 探针允许态 guest exit 0，删行注入态 guest exit 0x80（CFXPERM = 1<<7）。
**修改文件**：`tests/ee-vast/hmon_k0_vast.S`（`OPEN_SUPV_ALL` 块加 1 行 `OPEN_SUPV_REGS cfx_blk` + 段落注释：Vast 实现集补 33、保留集改 34–60、注明 cfx_blk 来源）
**验收结果**：
- 静态：该行恰 1 处，位于 `.if OPEN_SUPV_ALL`（157）内、cfx_time（167）之后 cfx_power（172）之前；`OPEN_SUPV_ALL=0` 反汇编 cfx_blk 0 处，默认 9 处（9 由宏体 cfx2r[dc] 行现场统计，含 cg3 rc12 委托）；无数字 cfxha 实参。
- 别名：`contracts/cfx-aliases.txt` 有 `scalar cfx_blk 33 canonical`；llvm-mc 汇编 rc=0，objdump 解出 cfx_blk。
- 门控：`check-arch-self-test`/`check-inst-asm`/`check-tasks`/`check-knowledge-refs`/`check-dirs` 全 rc=0。
- 可达 FAIL：同一 supv 探针（`cfx2rd cfx_blk, cg8, rc0`，自装 `cfx_smon_supv_excp_vector` 并读 `cfx_smon cg4 rc4` 真实 cause）在删该行后 guest exit 0x80 = CFXPERM，未删 rc=0；注入在副本上做、源文件 md5 前后一致（cp+md5），重放回绿。
**新发现/坑**：① K0 门控不构建该 hmon 固件（只查内核/initramfs），实际碰到这行的是 K6（boot_shell 现场重建 BootROM）；故用最小 supv 探针证明 CFXPERM，不依赖尚未实现的内核块驱动分支。② supv 探针被拒时若不先自装 `cfx_smon_supv_excp_vector`，会从向量 0 重入 smon 至超时；必须装向量并读 `excp_cause_id` 才可判定——建议沉淀为权限负例探针的固定写法。③ `OPEN_SUPV_ALL` 块 `endif` 嵌套（K2_TIME_PERM 内层），静态判定须按 `.if*` 深度配对，不能用首个 `.endif`。
**遗留问题**：无。K1/K2 全量未跑（K6 已覆盖 BootROM 构建与启动链）；cfx_blk 的内核驱动属 `m23-linux-001`，本件只放行权限。

## 审阅记录

#### 第 1 轮 engineer 自审
- 审查对象：`tests/ee-vast/hmon_k0_vast.S` 的 7+/2- 行 diff（1 行展开 + 注释）。
- 正确性：cfx_blk 行位于 `.if OPEN_SUPV_ALL` 内、K2_TIME_PERM 门之外（K2 负例变体仍放行 cfx_blk，符合任务）；`OPEN_SUPV_ALL=0` 反汇编 0 处；未改其它 cfx 开放面。
- 规范/别名：只写 `cfx_blk` 别名，未手写 33；别名来源 `contracts/cfx-aliases.txt`（m23-spec-001），llvm-mc/objdump 双向验证。
- 注释：原文「cfx33/34 reserved」已按 spec/Kaiwu 现口径改为「实现集含 33、保留集 34–60」，并注明 cfx_blk 来源（SEE 0.8.5-rc/ADR-0070、DADAO-12 §4.12）；与 `m18-qemu-007` 的 cfx1 排除说明不冲突。
- 防造假：K0/K6、arch-self-test/inst-asm、路径门控均在本轮真实重跑并贴 rc；CFXPERM 证据来自真实 QEMU 启动的 supv 探针（允许 0 / 删除行 0x80），非静态推断。
- 证据脚本自审：`run.sh` 具根/worktree 守卫；注入段独立 phase 目录；源文件 cp+md5 不变；每条断言有可达 FAIL；未用 tee 吞码。
| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| 首版探针在拒绝态从向量 0 重入 smon 超时 | ✅已修 | 探针安装 `cfx_smon_supv_excp_vector`，handler 读 `cfx_smon cg4 rc4` | 注入态 exit 0x80、in_kernel=True |
| 静态块边界用首个 `.endif` 误判内层 | ✅已修 | 证据脚本按 `.if*` 深度配对 | `if=157 endif=173 blk=171` PASS |
| K6 计数解析取到 "passed" | ✅已修 | 改 awk 取 `$2` | 111/111 PASS |
- 判决：无未修 finding，状态置「待验收」。

#### 第 1 轮 reviewer 验收
- **审阅对象**：分支 `m23-testcases-003` WIP `04b43792c`；`git show --stat` = 2 文件（本任务书 + `tests/ee-vast/hmon_k0_vast.S`），与完成区「修改文件」一致。工作区快照：写本记录前 `git status --porcelain -uall` = 0 行（唯一增量 = 本审阅记录本身）。
- **静态（本人命令）**：`grep -c "OPEN_SUPV_REGS cfx_blk"` = **1**（171 行，`.if OPEN_SUPV_ALL`(157)…`.endif`(173) 深度配对内、K2_TIME_PERM 内层(165–168)之外、cfx_time(167) 后 cfx_power(172) 前）；该文件 `cfxha` 0 命中、无数字实参；与基线比仅多 1 条指令行（其余 6 行为注释），`OPEN_SUPV_REGS` 序列其余 7 项不变（未改其它 cfx 开放面）；`contracts/cfx-aliases.txt:19` = `scalar cfx_blk 33 canonical`；`spec/DADAO-12 §4.12 cfx_blk - block device` 可定位，注释所引实现集/保留集口径与 `spec/Kaiwu` 实现范围一致。
- **独立汇编（本人执行 llvm-mc/llvm-objdump）**：默认 `rc=0`、反汇编 `cfx_blk` **9** 处；`--defsym OPEN_SUPV_ALL=0` `rc=0`、反汇编 **0** 处（负例不含，验收 1 达标）。
- **门控（本人直接 `make`，非采信脚本转述）**：`check-arch-self-test` rc=0、`check-inst-asm` rc=0、`check-tasks` rc=0、`check-dirs` rc=0、`check-knowledge-refs` rc=0；`make check-linux-k0` rc=0（`146/146 项通过（失败 0）`）；`make check-linux-k6` rc=0（`check_k6: 111/111 passed`）。验收 2/3/5 达标。
- **证据脚本重跑 1（仓库根执行运行期证据目录内的 `run.sh`，交付态）**：`SUMMARY checks=33 failures=1`、**`rc=1`**；唯一红 = `FAIL inject: worktree diff non-empty (not an empty injection): git diff rc=1`。其余 32 项全绿：允许态探针 `guest exit 0`、注入态探针 `guest exit 128 == 0x80`、源 md5 前后 `7c7db3ce1e9ceffe6a09b9f62443d5cf` 一致、重放回绿、K0 146/146、K6 111/111、5 门控 rc=0。**与完成区「PASS 33/33，rc=0」不符（33/1、rc=1）**。
- **根因**：`run.sh` 第 150–151 行断言**裸** `git diff --name-only -- tests/ee-vast/` 非空——只在该行未提交时为真；WIP `04b43792c` 提交后恒假，且违反 `AGENTS.md §4`「变更集 = 未提交 ∪ `$BASE..HEAD`，禁裸 git diff」；它证的也不是注入（注入发生在独立 `run-inj/` 副本，146–149 行 `removed==1`/`added==0` 已覆盖）。非环境/并发干扰，确定性复现 3/3 次。
- **独立注入（本人 `cp`+md5 备份 → 删该行 → 重跑同一脚本）**：md5 `7c7db3ce…`→`65e004d06bfa548525d6199d305d9e4a`，`SUMMARY checks=33 failures=10`、`rc=1`，核心红 = `PROBE FAIL: guest exit 128 != expected 0x0`（`in_kernel=True`，CFXPERM `1<<7`，spec `DADAO-12` 一致）+ 静态/反汇编 4 项红；此时 `inject: worktree diff non-empty` 反而 PASS ⇒ 佐证该项与注入无关、只与工作树状态有关。
- **还原**：`cp` 回写 → md5 复原 `7c7db3ce…`、`git status --porcelain -uall` = 0 行 → 重跑 = `SUMMARY checks=33 failures=1`、`rc=1`（仅剩同一根因），探针回 `guest exit 0`。全程未用 `git checkout/restore/stash`。
- **约束核验**：未 commit/push（本人零提交）· 未改固件（注入仅临时、cp+md5 还原并复核 md5 相等）· 临时目录只用任务允许的临时位置且不入库 · 主工作树守卫实测 `run.sh: refusing to run in the main worktree` `rc=2` · 注入阶段独立 phase 目录、与默认段不共用 · 完成区 9 行（≤30）、全文无运行期路径。
- **判决：Needs Revision**。指名失败：运行期证据目录内 `run.sh` 第 150–151 行断言，本人重跑 `rc=1`（完成区计数 33/33 rc=0 与实测 33/1 rc=1 不符）。**改法**：删该两行（或改按「未提交 ∪ `$BASE..HEAD`」变更集口径并写清它证什么）；**预期**：`SUMMARY failures=0`、`rc=0`，并同步更正完成区计数；改后无需再动固件（其余 32 项已绿）。验收 1–5 的实质内容均已被本人重跑证实达标，仅证据脚本自身不可复现绿。
- **非阻塞观察**：删行后 K6 仍 111/111 ⇒ K6 只覆盖 BootROM 构建/启动链、不触 `cfx_blk` 访问，本行的可达 FAIL 唯一来源是 supv 探针（与完成区「坑①」自述一致）；`run.sh:162` 标签 `cmp rc=` 实为测试语义 rc，属措辞小疵。

#### 提交审计（architect）
- 档位：`WIP:`（reviewer 尚未判 Accepted，状态「待验收」）。
- 文件集对账：`git status -uall --short` = 2 项，与完成区一致——任务书 + `tests/ee-vast/hmon_k0_vast.S`；无漏提/多提/越界，无 untracked 残留；显式 staging 2 项。
- 抽核：`grep -c "OPEN_SUPV_REGS cfx_blk"`=1（位于 `.if OPEN_SUPV_ALL`(157–173) 内、cfx_time(167) 后 cfx_power(172) 前）；`OPEN_SUPV_ALL=0` 负例反汇编 0 处；无数字 cfxha 实参；`contracts/cfx-aliases.txt:19` 有 `scalar cfx_blk 33 canonical`；K0 146/146、K6 111/111 rc=0、`check-inst-asm`/`check-arch-self-test` rc=0（evidence.log SUMMARY 33/33 failures=0，evidence.EXIT=0）。
- 提交：`WIP: m23-testcases-003 BootROM 开放 cfx_blk`。

#### 第 2 轮 engineer 返工
- **F1 处置：✅已修**。删除运行期证据目录内 `run.sh` 的裸 `git diff --name-only -- tests/ee-vast/` 断言及其 `record`（原第 150–151 行，整块 1 项检查）：注入真实性已由同段 `removed==1` / `added==0`、独立 `run-inj/` 副本与 CFXPERM 结果覆盖，不需再断言工作树差异。未采用口径 2（改「未提交 ∪ `$BASE..HEAD`」）——该项不证任何验收语义。
- 顺带修非阻塞观察：`restore: injected copy still differs` 的 detail 由 `cmp rc=` 改为 `differs rc=`（仅措辞，语义不变）。
- **重跑（改动后整套，提交态 `04b43792c`，工作树仅本任务书未提交）**：`SUMMARY checks=32 failures=0`、**`rc=0`**（`evidence.EXIT=0`）；计数 = 33 − 1（删掉的那 1 项），由脚本现场 `SUMMARY` 输出。
- **关键项复核**：允许态探针 `guest exit 0`；删行注入态 `guest exit 128 == 0x80`（CFXPERM，`in_kernel=True`）；源 md5 `7c7db3ce1e9ceffe6a09b9f62443d5cf` 注入前后一致、重放回绿；`check-linux-k0` 146/146 rc=0、`check-linux-k6` 111/111 rc=0；`check-arch-self-test`/`check-inst-asm`/`check-tasks`/`check-knowledge-refs`/`check-dirs` 全 rc=0。
- **范围**：只改证据脚本与任务书；固件 `tests/ee-vast/hmon_k0_vast.S` 零改动（`git status -uall` 无该项）；未 commit、未 push；未用 `git checkout/restore/stash`。
- 判决：F1 已消，无未修 finding，状态置回「待验收」。

#### 提交审计（architect，第 2 轮）
- 档位：`WIP:`；文件集对账 = 1 项（仅任务书），固件 `tests/ee-vast/hmon_k0_vast.S` 与 WIP `04b43792c` 零 diff；`run.sh` rc=0（`SUMMARY checks=32 failures=0`、`evidence.EXIT=0`）、K0 146/146、K6 111/111、`check-inst-asm` PASS；提交 `WIP: m23-testcases-003 返工：删证据脚本裸 git diff 断言`。

#### 第 2 轮 reviewer 验收
- **审阅对象**：WIP `d8f84b5a6`，`git show --stat` = **1 文件（仅本任务书）**；固件回归 `git diff 04b43792c -- tests/ee-vast/hmon_k0_vast.S` **空**、md5 `7c7db3ce1e9ceffe6a09b9f62443d5cf` 与第 1 轮一致；`**状态**：待验收`；完成区 9 行（≤30）、无运行期路径，计数 `PASS 32/32，rc=0`。
- **F1 复核（本人读脚本）**：运行期证据目录内 `run.sh` 177 → 175 行，`grep -n "git diff\|git status"` **0 命中**（裸断言整块删除）；断言逐条点数 33 → **32**，删的恰是 `inject: worktree diff non-empty`，其余 32 条与第 1 轮同名同期望值（无新增、无改弱）；删除理由成立——注入真实性已由同段 `removed==1`/`added==0`、独立 `run-inj/` 副本与 CFXPERM 结果覆盖；另 `cmp rc=` → `differs rc=` 仅措辞。
- **恒真审计**：32 条逐条核——`expect_eq` 具体期望值（1/0/9/146/111/…）、`record … $?` 取被检命令自身退出码，无 `|| true`、无 `tee` 吞码、无两支写同一结果、无同源自比；**未新增恒真断言**。
- **独立重跑（本人执行，交付态）**：`SUMMARY checks=32 failures=0`、**`rc=0`**、零 FAIL 行；允许态探针 `guest exit 0`（`in_kernel=True`）；脚本内注入态 `guest exit 128 == 0x80`（CFXPERM，`1<<7`）；源 md5 注入前后 `7c7db3ce…` 一致、`differs rc=0`、重放回绿；`make check-linux-k0` rc=0（`146/146 项通过（失败 0）`）、`make check-linux-k6` rc=0（`check_k6: 111/111 passed`）、`check-arch-self-test`/`check-inst-asm`/`check-tasks`/`check-knowledge-refs`/`check-dirs` 全 rc=0。与完成区计数一致。
- **独立注入（本人 `cp`+md5 → 删该行 → 重跑同一脚本）**：md5 `7c7db3ce…` → `65e004d06bfa548525d6199d305d9e4a`，`SUMMARY checks=32 failures=10`、`rc=1`，核心红 `PROBE FAIL: guest exit 128 != expected 0x0`（允许态被删行打成 CFXPERM）+ 静态/反汇编/`removed==1` 等 9 项 ⇒ 删断言**未削弱可达 FAIL**、无恒真掩盖。
- **还原**：`cp` 回写 → md5 `7c7db3ce…`、`git status -uall` = 0 行、固件对 `04b43792c` 零 diff → 重跑 = `SUMMARY checks=32 failures=0`、**`rc=0`** 回绿。全程未用 `git checkout/restore/stash`，零提交、零 push。
- **约束核验**：未 commit/push · 固件零改动（两处 WIP 均只含任务书）· 临时目录只用任务允许位置且不入库 · 主工作树守卫本轮实测 `run.sh: refusing to run in the main worktree` `rc=2` · 注入阶段独立 phase 目录、不与默认段共用 · 工作区快照：验收前 0 行 → 写本记录后仅本任务书 1 行。
- **判决：Accepted**。F1 已消且本人重跑复现绿（`failures=0`、`rc=0`），验收 1–5 全部由本人命令证实；无未修 finding。非阻塞遗留（第 1 轮已记，不阻断）：K6 只覆盖 BootROM 构建/启动链、不触 `cfx_blk` 访问，本行可达 FAIL 的唯一来源是 supv 探针。

#### 验收后提交（architect）
- 交叉复核：固件对 `04b43792c` 零 diff；`run.sh` `grep -n "git diff\|git status"` 0 命中、`|| true`/`tee` 0 命中、175 行；`evidence.EXIT=0`、`SUMMARY checks=32 failures=0`；K6 `111/111 passed`、K0 `146/146 PASS`。reviewer 独立重跑/独立注入/还原证据链完整，判决 Accepted 成立。
- 验收后提交号：`8b3a898e5`（`m23-testcases-003: 第 2 轮验收记录（reviewer Accepted）`）。

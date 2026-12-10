# m23-testcases-005: 恢复 hmon_k0_vast.S 的 cfx_blk 权限 + 永久门控

**模块**：testcases
**项目里程碑**：M23
**依赖**：`m23-testcases-003`（最初补入该行）、`m22-testcases-001`（重写 BootROM，丢行）
**可并行分片**：否（单源 + 门控）
**预估**：1–2 h
**档位**：小改（复核 ≤20 min）
**状态**：待验收

## 背景

`m23-testcases-003` 在 `tests/ee-vast/hmon_k0_vast.S` 的 `OPEN_SUPV_ALL` 块加了 `OPEN_SUPV_REGS cfx_blk`（内核 `cfx_blk` 驱动的 BootROM 前置）。`m22-testcases-001`（BootROM 无表生成链与固件）重写该文件时**丢掉了这一行**（master 已确认 `grep` MISSING）；`m23-userland-003` 用 `boot.py --hmon-src` 启动时首次访问 `cfx_blk` 即 `CFXPERM`。

当前 K6 使用新生成的长 BootROM（`.hex`），仍 111/111；但 `hmon_k0_vast.S` 是 `--hmon-src`/测试路径的源，必须与实现范围一致，且需要门控防再次丢失。

## 目标

1. 在 `tests/ee-vast/hmon_k0_vast.S` 的 `OPEN_SUPV_ALL` 块恢复 `OPEN_SUPV_REGS cfx_blk`（位置与 `m23-testcases-003` 一致：cfx_time 之后、cfx_power 之前）；若 `m22-testcases-001` 的生成链有新源，改**生成链源**并同步生成物，保证最终固件含该行。
2. **永久门控**：在现有门控（`check-inst-asm` 或 K6 的固件断言）中加一条「`hmon_k0_vast.S`（或生成源）含 `OPEN_SUPV_REGS cfx_blk`，且 `OPEN_SUPV_ALL=0` 负例不含」；门控必须可达 FAIL（删行即红）。
3. 回归：`check-linux-k0` 146/146、`check-linux-k6` 111/111、`check-inst-asm`/`check-arch-self-test` rc=0。

## 验收标准（逐条贴真实 rc/输出）

1. `grep` 命中 `OPEN_SUPV_REGS cfx_blk`（位置正确；`OPEN_SUPV_ALL=0` 反汇编 0 处）。
2. 新增门控 rc=0；删该行 ⇒ 门控红并指名；`cp`+md5 还原后回绿。
3. K0/K6 rc=0（111/111）；`check-inst-asm`/`check-arch-self-test` rc=0。
4. 用 `boot.py --hmon-src` 跑 `m23-userland-003` 的最小启动路径（或等价权限探针）⇒ 不再 `CFXPERM`。
5. 完成区 ≤30 行、不写运行期路径。

## 约束

- 只改 `tests/ee-vast/**` 与门控脚本；不改内核/QEMU/gem5/userland/spec；不 commit/push；临时目录 `/tmp/opencode/m23-testcases-005/`。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` **PASS=28 FAIL=0 SKIP=0、rc=0**（计数取脚本 `SUMMARY` 现场输出）：新门控 8/8；`make check-inst-asm` rc=0（275/275 镜像、646 例，含新门控）、`check-arch-self-test` rc=0；`check-linux-k0` rc=0（146/146）、`check-linux-k6` rc=0（111/111）；`check-tasks`/`check-knowledge-refs`/`check-dirs` rc=0。
**修改文件**：`tests/ee-vast/hmon_k0_vast.S`（恢复 1 行 + 段落注释）；`tools/testcases/arch/check_hmon_cfx_perm.py`（新增门控）；`tools/testcases/arch/README.md`（表 1 行）；`Makefile`（`_locked-check-inst-asm` 调用新门控）；本任务书。
**验收结果**：
- 静态：`OPEN_SUPV_REGS cfx_blk` 恰 1 处，位于 `.if OPEN_SUPV_ALL` 块内、cfx_time 之后 cfx_power 之前（与 `m23-testcases-003` 合入 diff 逐行相同）；`OPEN_SUPV_ALL=0` 反汇编 0 处、默认 9 处（9 = 宏体 `\cfx` 引用行现场派生，未写死）。
- 生成链：`hmon_k0_vast.S` 非生成物；K0/K6 与 `boot.py --hmon-src` 的固件由 `build_step5_bootrom.py` 现场从该 `.S` 组装，无签入产物需同步；canonical `bootrom.vast.hex` 走 `hmon_vast.S`（另一阶段、无 supv 开放块），不在本权限链上。
- 门控：默认固件 hmon 段 == 重链 flat（尾部零填充），反汇编 cfx_blk 引用 9 = 宏展开；负例（`OPEN_SUPV_ALL=0`）段内 0 处、段与 flat 一致且与默认段不同；删行 ⇒ rc=1 并点名源行与固件两条断言；`cp`+md5 还原（`3708ae94…`）后 8/8、rc=0。
- CFXPERM：`m23-userland-003` 运行期证据 build 的 `boot.py --hmon-src` 实测——允许态 shell `exit 0`、`HELLO_BLK_PROBE`、块设备 6144 扇区、无 `CFXPERM(0x80)`；删行负例 guest rc=231（0xe7）、`cause=CFXPERM(0x80)`、`die mode=2 code=0xe7`、不到 shell。
**新发现/坑**：① guest 标记不能含 `CFXPERM` 字样（首版 `HELLO_CFXPERM_PROBE` 污染了正例的 `not_contains`，已改 `HELLO_BLK_PROBE`）；② K6 用 `k0.build_firmware` 现场构建且 111/111 只覆盖启动链、不访问 cfx_blk（同 `m23-003`）；③ 负例走 builder 的 `--hmon-defsym OPEN_SUPV_ALL=0` 才能得到与最终固件同布局的段（比改源复制更快、不漂移）。
**遗留问题**：无。K1/K2 未单独跑（K0/K6 已覆盖 BootROM 构建与启动链）；CFXPERM 段依赖 `m23-userland-003` 运行期 evidence build，缺失时 `run.sh` 显式 SKIP 该段，门控与 K0/K6 不受影响。

## 审阅记录

#### 第 1 轮 engineer 自审

审查对象：`tests/ee-vast/hmon_k0_vast.S`（+7/−2）、`tools/testcases/arch/check_hmon_cfx_perm.py`（新增）、`Makefile`（1 处调用）、`README.md`（1 行）、证据 `run.sh`。
- 定位：门控放 `check-inst-asm`（任务点名选项之一）⇒ K0/K6 计数保持 146/146、111/111；新门控在 L2 每次执行，删行即红。
- 语义：cfx_blk 行在 `OPEN_SUPV_ALL` 块内、`K2_TIME_PERM` 内层 `endif` 之外 ⇒ K2 负例仍放行；`OPEN_SUPV_ALL=0` 整行消失（反汇编 0 处），默认 9 处且等于宏体 `\cfx` 行数（现场派生）。
- 防造假：所有计数取自真实构建/反汇编与 `SUMMARY`；负例段与默认段**双侧 dump**（段/grep 计数/guest rc）；证据脚本先断注入确实改源（md5 变化）再断言红、`cp`+md5 还原后回绿。
- 边界：`open_supv_block` 按 `.if*` 深度配对（含 `.ifndef` 内层），不用首个 `.endif`；CFXPERM 段在 `m23-userland-003` 产物缺失时显式 SKIP（不静默通过）。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| 首版门控 `build_firmware` 前未 `load_contract` ⇒ `KeyError: boot_info_va` | ✅已修 | `build_firmware()` 内先 `k0.load_contract()` | 门控 8/8 rc=0 |
| 反汇编未与最终固件段对账（可能"源/固件"两侧脱节） | ✅已修 | 默认与负例均断言 hmon 段 == 重链 flat（尾部零填充） | 两侧 `(True, b'\\x00…')` PASS |
| run.sh 正例 `not_contains CFXPERM` 被 guest 标记 `HELLO_CFXPERM_PROBE` 污染 | ✅已修 | 标记改 `HELLO_BLK_PROBE`；断言改 `CFXPERM(0x80)` | run.sh 28/0 rc=0 |
| 块设备断言前缀写错（`dadao-blk0: /dev/…`） | ✅已修 | 改匹配 `dadao-blk0 ready` | 正例 PASS |
| 计数断言把 `8/8 passed` 当期望 | ✅已修 | `awk '{print $1}'` 取首字段 | `gate 检查数` PASS |

判决：finding 全部已修，无未修项；状态置「待验收」。

#### 第 1 轮 reviewer 验收

**重跑记录**（均为我在任务 worktree 仓库根亲自执行的真实输出/退出码）：
- 静态：`grep -c 'OPEN_SUPV_REGS cfx_blk' tests/ee-vast/hmon_k0_vast.S` = **1**（L186），位于 `.if OPEN_SUPV_ALL`（L172）内、`K2_TIME_PERM` 的 `.endif`（L183）**之外**、`cfx_time`（L182）后 / `cfx_power`（L187）前；截取的 `OPEN_SUPV_ALL` 块与 `f3a519d73` 版本 `diff` **rc=0（逐行相同）**；文件其余差异全部来自 m22 BootROM 重写，非本任务改动。`git ls-files 'tests/ee-vast/*.hex'` 输出为空 ⇒ 无签入 `.hex`。
- 独立注入（禁 git 还原）：`cp`+md5 备份后删该行 ⇒ `python3 tools/testcases/arch/check_hmon_cfx_perm.py` **rc=1**、5/8，3 条 FAIL 点名：`源：OPEN_SUPV_ALL 块内 OPEN_SUPV_REGS cfx_blk 恰 1 条 期望=1 实际=0`、`源：cfx_blk 在 cfx_time 之后、cfx_power 之前 期望=[True,True] 实际=[False]`、`默认固件 hmon 段反汇编的 cfx_blk 引用数 期望=9 实际=0`（源/位置/固件反汇编三类齐）；`cp` 回 + md5 `3708ae94cb67f777c3018d08b617522d` 相等 ⇒ **8/8 rc=0**。
- 主工作树拒绝：在主工作树执行运行期证据目录内的 `run.sh` ⇒ `run.sh: refusing to run in the main worktree`，**rc=2**。
- 重跑（仓库根执行运行期证据目录内的 `run.sh`，`DADAO_EVIDENCE_DIR` 指向 reviewer 临时目录）⇒ **`SUMMARY pass=28 fail=0 skip=0`、rc=0**：新门控 8/8；`check-inst-asm` rc=0（`run_asm_suite: 275/275 镜像通过（275 个 id；链例 + 故障链 646 例）`，日志含 `check_hmon_cfx_perm: 8/8 passed`）；`check-arch-self-test` rc=0；`check-linux-k0` rc=0（`146/146 项通过（失败 0）`）；`check-linux-k6` rc=0（`check_k6: 111/111 passed`）。
- CFXPERM 段**实跑非 SKIP**（userland-003 运行期 build 在位）：正例 guest rc=0、`HELLO_BLK_PROBE`、`dadao-blk0 ready`、`SECTORS=6144`、**无** `CFXPERM(0x80)`；删行负例 guest **rc=231（0xe7）**、`CFXPERM(0x80)`、`die mode=2 code=0xe7`、**未到 shell**。
- 其余门控：`check-tasks` rc=0（提示「①漏收尾 1」= 本任务待验收，报告型不阻断）、`check-knowledge-refs` rc=0（0 悬空、0 运行期目录引用）、`check-dirs` rc=0。

**约束核验**：WIP `f9156ee52` 文件集 5 项与完成区「修改文件」逐项一致（任务书 / Makefile / `tests/ee-vast/hmon_k0_vast.S` / `tools/testcases/arch/README.md` / `tools/testcases/arch/check_hmon_cfx_perm.py`），只动 `tests/ee-vast/**` + 门控，无内核/QEMU/gem5/userland/spec 改动；验收前后 `git status --porcelain -uall` 均为空、目标文件 md5 与注入前一致；完成区 11 行 ≤30 且无运行期路径；我未 commit/push、未改固件与门控语义。门控脚本审核：8 条断言均有可达 FAIL 路径（注入实测 3 条变红）、默认与负例双侧 dump、计数现场派生（宏体 `\cfx` 行数）、注入用独立 phase 目录、无恒真/同源自比。

**判决：Accepted**。finding（不阻断，交 architect 收尾处置）：① 证据脚本两处把 `8/8` 写死为期望值（日后增删门控检查项会误红，属稳健性提示，非假绿）；② `check-tasks` 报「完成区已填但状态仍为待验收」，随本任务 `/complete` 消除。

#### 提交审计（architect，WIP）

- 档位：`WIP:`（状态「待验收」，reviewer 未判 ⇒ 前缀 WIP，不 push）。
- 文件集对账：`git status -uall --short` = 5 项（任务书、Makefile、`tests/ee-vast/hmon_k0_vast.S`、`tools/testcases/arch/README.md`、新增 `check_hmon_cfx_perm.py`），与完成区「修改文件」逐项一致；无越界/漏提/多提；无隐藏 `.hex`/未跟踪生成物。
- 静态核：`OPEN_SUPV_REGS cfx_blk` 恰 1 处（L186），在 `OPEN_SUPV_ALL` 块内 `cfx_time` 后（L182）/`cfx_power` 前（L187）；与 `f3a519d73`（m23-testcases-003 合入）diff 逐行相同；`hmon_k0_vast.S` 为源非生成物，固件由 `k0_boot_probe::build_firmware`（`build_step5_bootrom.py`）现场组装。
- 门控：`check_hmon_cfx_perm.py` 8/8 rc=0；删行 ⇒ rc=1（3 FAIL，指名源行 + 固件反汇编断言）；`cp`+md5 还原（`3708ae94…`）⇒ 8/8 rc=0；挂在 `_locked-check-inst-asm`。
- 抽核：`check-arch-self-test` / `check-tasks` / `check-knowledge-refs` / `check-dirs` 均 rc=0。
- 未跑：`check-inst-asm`/`check-linux-k0`/`check-linux-k6`（L2、gate.lock 串行、reviewer 重跑职责）；门控已现场构建并反汇编固件，等价覆盖构建链。

#### 验收后提交（architect）

- 第 1 轮验收记录（reviewer Accepted）已提交 `46029e65a`；finding ①（run.sh 写死 8/8）、②（check-tasks 待验收）记录不修，随 `/complete` 处置。

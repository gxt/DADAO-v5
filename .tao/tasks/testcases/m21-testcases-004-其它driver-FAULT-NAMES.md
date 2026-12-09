# m21-testcases-004: 其它 3 个 driver 的 `FAULT_NAMES` 全域收缩

**模块**：testcases
**项目里程碑**：M21
**依赖**：`m21-testcases-003`（libc driver `FAULT_NAMES` 修正，验收后派）
**可并行分片**：否（3 个 driver 文件分属不同 suite，但同口径收缩、单写者）
**预估**：1–2 h（无同类、粗估）
**档位**：小改（复核 ≤20 min）
**状态**：已验证
**执行环境**：本地（私有 gem5 树 + 相关 suite 复跑）

## 背景

`m21-testcases-003` 修了 `tests/ee-user/run_libc_test_user.py` 的全域 `FAULT_NAMES`（`range(0x80,0xC0)` 覆盖 128–255、`elif rc > 128` 死分支，guest signal 死亡被误标 `CFX<..>`）。reviewer 确认全仓还有 3 处同模式：`tests/ee-tiny/run_embench_tiny.py`、`tests/ee-user/run_embench_user.py`、`tests/ee-user/run_llvm_ts_user.py`。

## 范围

1. 对上述 3 个 driver 收缩/修正 `FAULT_NAMES` 与 `rc > 128` 分支，与 `m21-testcases-003` 同口径。
2. 不改 gem5 / `spec/` / `contracts/`；只改这 3 个 driver 文件。

## 接口规范

- 输入：3 个 driver（`run_embench_tiny.py` / `run_embench_user.py` / `run_llvm_ts_user.py`）、`m21-testcases-003` 的口径。
- 输出：修正后的 3 个 driver + 相关 suite 分类复跑证据。
- 约束：不改 `spec/`、`contracts/`、`.tao/contracts/`、版本号；只改这 3 个 driver + 本任务书。

## 验收标准（含「注入 → FAIL → 还原 → 回绿」）

1. 3 个 driver 的 signal/CFX 分类探针：guest signal 死亡不再笼统标 `CFX<..>`；`rc > 128` 分支可达。
2. 现有 suite 分类对照：embench tiny / embench user / llvm-ts user 的 known-fail / 分类口径不变或按新口径正确记录。
3. **注入**：把某 driver 的 `FAULT_NAMES`/`rc>128` 分支改回（恢复死分支）⇒ 分类 FAIL；`cp`+md5 还原 ⇒ 回绿。

## 约束

只改这 3 个 driver（`tests/ee-tiny/run_embench_tiny.py`、`tests/ee-user/run_embench_user.py`、`tests/ee-user/run_llvm_ts_user.py`）（+ 本任务书）；私有 gem5 树复跑，共享树只读；`cp`+md5 还原；完成区 ≤30 行、无运行期路径；日志 `<TASK-ID>-<purpose>.log`。

## 待裁定

- **T1**：若修正会改变 3 个 suite 的 existing known-fail 集合（原 `CFX<..>` 归类项），需用户确认新口径；先验并登记，不改判据语义。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` 默认段 **6/6 PASS rc=0**（3 driver 编译、分类探针 69/69、记录 A/B 对照 15/15、死分支负控 21 项全 FAIL 即 rc=1）；`--inject` 段 **16/16 PASS rc=0**（注入后固定探针 69 项中 48 FAIL、死分支探针 21/21 PASS；`cp`+md5 还原后全绿）。活跑 A/B（旧 driver vs 新 driver，同一 qemu、同一代表集）：embench tiny **19/19 pass 两侧一致**；embench user **19/19 pass 两侧一致**；llvm-ts **9 例：8 pass + 1 blocked（lemon 双通道 hash oracle，两侧同因）**；三套件逐例 class 零差异、固定侧无 reserved-cfxha 的 `CFX<..>`、128–192 出口 0 例。
**修改文件**：`tests/ee-tiny/run_embench_tiny.py`、`tests/ee-user/run_embench_user.py`、`tests/ee-user/run_llvm_ts_user.py`（各：`_OTHER_CFX_HA` 收缩 + `guest_signal_death` + `rc>128` 精确化/说明）；本任务书。
**验收结果**：`FAULT_NAMES` 的 other-cfx 只含 DADAO-12 §1 实有 cfxHA（0-5,15,32,33,61-63），reserved 6-14/16-31/34-60 不再造名。三 driver 均：141 带 SE 日志/无日志→`signal 13` 非 `CFX13`；0x8F 带 signal15 日志→`signal 15`、无日志→`CFX15`；0x86→`signal 6`；0x81/0xC1/0xC8 保留 `CFX1/CFXMEM/ILLI`；0xC4→`unrecognised machine-fault`；sim_log 文本与路径两态均覆盖。
**新发现/坑**：① 三 driver 分类入口不同（tiny 的 `verdict`、user 的 `classify_exit`、llvm-ts 的 `exit_code_note`），llvm-ts 原先只在 fail 原因里追加 CFX 名、不改 class，需在 none-oracle/per-channel/md5 三处统一。② `run_embench_tiny.verdict` 的 `sim_log` 为新增可选参数，`--inject` 自测两参调用不受影响。③ 注入以「全域表 + 关闭 signal 判定」复现旧分类（141→CFX13、134→CFX6），非 git 还原。④ qemu 对 guest signal 返回负 rc（走 blocked），SE 才返回 128+N；故套件 A/B 的 128–192 窗口为 0，信号分类由探针直接覆盖。⑤ llvm-ts lemon 的 blocked 是两个通道皆有输出使 hash oracle 不可分，属既有 oracle 限制，与本次改动无关。
**遗留问题**：embench tiny/user 仅跑 O2（各 19 例，全部 benchmark）为代表集、llvm-ts 取 9/214 例，均已在日志声明；未跑 O0/全量 llvm-ts，判定无 pass 退化的依据是同 case 逐例 class 对照。T1 未触发（A/B 无 class 变化、无既有 `CFX<..>` 归类项）。

## 审阅记录

#### 第 1 轮 engineer 自审

**方式**：逐行审查 3 个 driver diff；用真实 SE popen/signal15 日志夹具、注入旧全域表、活跑 A/B（三套件代表集）交叉验证；确认探针 expected 侧来自 spec 字面量而非被测表。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 三 driver 分类入口不同，llvm-ts 原仅拼 reason 不改 class | ✅已修 | 各 driver 统一 `guest_signal_death`；llvm-ts 新增 `exit_code_note` 并接入 none-oracle/per-channel/md5 三处 fail 路径 | 探针 69/69；A/B 逐例 class 零差异 |
| F2 探针若用被测表作期望会同源自比 | ✅已修 | `SPEC_CFX_HA`/`SPEC_RESERVED_HA` 字面量（DADAO-12 §1），断言 0x80–0xBF 名集恰为实有 cfxHA | 三 driver `other-cfx-names-only-real-cfxha` PASS；注入全域表后该断言 FAIL |
| F3 `sim_log` 是路径还是文本因引擎而异 | ✅已修 | `guest_signal_death` 先判 `os.path.isfile` 再读，text/path 均接受 | 探针 text 与 path 两态 141→signal 13、0x8F→signal 15 |
| F4 `rc>128` 分支原不可达/缺失 | ✅已修 | 三 driver 加 `signal<=64` 判定，>64 归 `unrecognised machine-fault` | 141 无日志→signal 13；0xC4→unrecognised；旧代码对照全 CFX |
| F5 注入须可达 FAIL 且非空、还原须 cp+md5 | ✅已修 | `inject.py` 恢复全域表 + 关闭 signal 判定，md5 前后必变；`--restore` 用 cp 备份 | 注入后固定探针 48 FAIL、死分支 21/21；还原 md5 与基线相等 |
| F6 套件不能静默跳过 | ✅已修 | A/B 显式运行 tiny/user 各 19 例、llvm-ts 9 例，日志声明 filtered 与计数 | `suite_compare` 15/15；三套件逐例 class 一致 |
| F7 死分支探针 expected 文案写成 128 条 | ✅已修 | 改为 64 条（0x80–0xBF） | 死分支探针 21/21 PASS |

**判决**：全部 finding 已修，状态转「待验收」。

#### 第 1 轮 reviewer 验收

**方式**：只读复核（未改交付物、未提交）。逐条审运行期证据目录内 `run.sh`/`classify_probe.py`/`inject.py`/`compare_suites.py`/`suite_compare.sh` 的断言与 FAIL 路径；独立重跑证据脚本两段；独立注入一次反例；独立活跑三套件 fixed 侧 + embench tiny baseline 侧；对照 `spec/DADAO-12` §1 字面量。

**重跑记录（我自己的输出/退出码）**：
1. 任务 worktree 执行运行期证据目录内 `run.sh` → `SUMMARY phase=default checks=6 failed=0`、`RESULT: PASS`、rc=0（compile×3 rc=0；`classify-fixed checks=69 failed=0`；`suite-classification-ab checks=15 failed=0`；死分支负控 `checks=21 failed=21` rc=1）
2. 同脚本 `--inject` → `checks=16 failed=0` rc=0；注入后 `classify-fixed checks=69 failed=48` rc=1、`classify-dead checks=21 failed=0` rc=0、`restore-md5-equal` PASS、还原后 69/69 与 15/15 复绿
3. 主工作树执行同脚本 → `refusing to run in the main worktree` rc=2（仓库根判据有效）
4. **独立注入**：`cp` 备份 + md5 `dd1c0f46…`，自行把 `tests/ee-tiny/run_embench_tiny.py` 的表改回全域 → 重跑 `checks=6 failed=1`、`classify-fixed failed=6` rc=1；`cp` 还原 md5 相等 → 重跑 `checks=6 failed=0` rc=0
5. **活跑 fixed 侧（我自跑）**：embench tiny `19/19` rc=0、embench user `19/19` rc=0、llvm-ts `9 = 8 pass + 1 blocked` rc=1，与记录 fixed JSON 逐例 class 差集空；**baseline 侧** embench tiny（HEAD 版驱动 `cp` 注入/还原，md5 `e4e6ea47…`→`dd1c0f46…`）`19/19` rc=0；embuser/llvm baseline 采信记录件（A/B 日志 `swap` 行 md5 = 基线 `11a46dad8` 三文件），我方 JSON 解析逐例 class 差集空

**约束核验**：
- 改动集合 = 3 driver + 本任务书，`git status` 逐行对账一致；`components/`、`spec/`、`contracts/` 0 改动；`git diff --check` rc=0
- `_OTHER_CFX_HA` = 0-5,15,32,33,61-63，与 DADAO-12 §1 表逐行一致；0x80–0xBF 现场统计恰 12 项、reserved 0 项
- `guest_signal_death` text/path 两态、只取最后 signal 行、`128<rc≤192`；`rc>128` 先查表、`sig≤64` 判 signal、否则 unrecognised；llvm-ts `exit_code_note` 已接入 none-oracle/per-channel/md5 三处（逐处 grep 核对）
- 探针 141→`signal 13`、0x8F 带日志→`signal 15`/无日志→`CFX15`、0x86→`signal 6`、0x81/0xC1/0xC8→`CFX1/CFXMEM/ILLI`、0xC4→`unrecognised` 全部由我方重跑 PASS
- 完成区 5 行（≤30）、自审 11 行（≤40）、任务书无运行期路径；代表集声明在 llvm 日志（`--only pilot`、`222 = executed 214 + excluded 8`）与 tiny/user 日志（`19 benchmark(s) x 1 opt level ['O2'] 现场统计`）；128–192 出口 0 例、T1 未触发

**新发现（不阻断，交 architect 定夺）**：同模式站点未穷尽——`tests/ee-tiny/run_picolibc_tests_tiny.py`（`FAULT_CODES` 全域，733 行按 `machine fault CFX<..>` 判 blocked，注释还把 `0x86` 当作 monitor fault CFX6）、`tools/testcases/arch/run_m5_e2e.py`、`tools/testcases/unit/run_codegen_e2e.py`、`tools/testcases/unit/run_elf_e2e.py` 仍是全域 `range(0x80, 0xC0)`，与本件及 `m21-testcases-003` 口径不一致。按任务「只改这 3 个 driver」未动，建议另立任务。

**判决**：Accepted（验收命令在我方重跑下全部通过、约束无违反；上述范围遗漏属既有 follow-up，不构成本件缺陷）。

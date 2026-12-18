# m24-testcases-013: 测试环境权限保存区避开 Vast semihost 邮箱

**模块**：testcases
**项目里程碑**：M24
**依赖**：`m24-spec-001`
**可并行分片**：否（统一改 arch 测试环境公共宏与驱动 defsym）
**预估**：30–60 min
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地

## 背景

`m24-spec-001` 已按用户裁定把 Vast FPGA semihosting 内部邮箱登记入 `sdd/spec/Kaiwu-测试机运行环境.md`：邮箱占 Vast **hmon** SRAM `+0x1800–+0x1827`（5×64 位大端字，仅 hmon 侧，`smon`/`umon` 该区间仍保留）。核对时发现 arch 测试环境权限保存区 `ENV_PERM_SAVE` 在所有 monitor 模式固定取 `sram_base + 0x1800`（`tdd/arch/common/env/cfx_perm.inc` 默认 `ENV_SIG_BUF + 0x1000`，调用方 `check_hmon.py:139`、`check_smon.py:122`、`check_time.py:146`、`check_cache.py:154-156`、`check_mode_env.py:214-216` 传 `sram.base(mode) + 0x1800`），与 hmon 邮箱 40 B 区间同偏移重叠（9 cfx × 40 B + 保存槽 + 收窄项约 0x300 B）。当前板级 cfx runner 未启用 semihosting，未见实际红，但属潜在冲突；reviewer 在 `m24-spec-001` 建议另立任务跟进。

## 目标 / 范围

1. 盘点 `ENV_PERM_SAVE` 全部定义与调用点（含 `tdd/arch/**` 驱动/汇编/文档），确定实际占用范围（`ENV_PERM_VEC_SLOT = +0x170`、`ENV_PERM_NARROW_SAVE = +0x200` + 8×32 B ⇒ 约 `+0x300` B）与各 monitor SRAM 可用保留区（Vast 64 KiB mode SRAM `+0x1800–+0x1FFF` 2 KiB；Tiny hmon SRAM 8 KiB 布局需核）。
2. 迁移测试侧保存区到不与邮箱/签名/ENTRY/栈/其它探针区冲突的偏移（建议 `+0x1900` 起；按现场布局确认，不得改变语义/结构；同时保持 `U_SIG_BUF` umon 路径不变或按需统一）。
3. 同步所有调用方 defsym、默认宏、注释与 README/文档中的偏移说明；更新任何依赖该偏移的测试断言/生成器/检查脚本；不修改 `sdd/spec`/`sdd/contracts`（邮箱口径已由 `m24-spec-001` 定）。
4. 验证：
   - 独立脚本/断言证明新 `ENV_PERM_SAVE` 范围与 `hmon +0x1800–0x1827` 邮箱、`SIGNATURE`、`DUMP`、`ENTRY`、栈等均不重叠，且各模式保存区仍在各自 SRAM 容量内；
   - 跑受影响 arch 代表用例/环境探针（QEMU 及可用 chipyard RTL hmon/smon/umon 代表，如权限/缓存/时间/hmon/smon 测试；如 RTL 共享仿真器可用）全 PASS / 不回归；`tdd/arch` 相关 `--self-test`/`--selfcheck`；
   - 可达 FAIL 注入：把任一处偏移改回 `+0x1800`（或制造重叠/越界）⇒ 断言/探针红，`cp`+md5 还原回绿；
   - 门控：`check-knowledge-refs`、`check-dirs`、`check-manifests-guard`、`check_task_number_refs.py --check`、`check_milestone_residue.py --check`、`make check`（基线红逐行归因）；证据脚本落运行期证据目录 `run.sh` 默认+注入 rc=0、主工作树拒绝 rc=2、变更集 = 未提交 ∪ `$BASE..HEAD`。

## 验收标准

1. 测试侧 `ENV_PERM_SAVE` 不再与 Vast FPGA hmon semihost 邮箱 `0x1800–0x1827` 重叠；各模式保存区范围合法、注释/文档与代码一致。
2. 受影响测试/门控/注入全绿；仅改 arch 测试环境与任务书；无 spec/合约/RTL/门控语义改动。
3. 完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮自审写入任务书。

## 约束

- 允许改：`tdd/arch/**` 中 `ENV_PERM_SAVE` 相关宏/defsym/注释/文档/自检、本任务书；不改 `sdd/spec`/`sdd/contracts`/RTL/其它组件；不 commit/push；临时目录按 `AGENTS.md` §8。

## 完成区

**测试结果**：通过 16/16 QEMU 受影响用例（hmon-001/002、smon-001/002、time-001 三模式、time-002、cache-001 三模式、cache-003、umon-011 三模式、ptw-002）+ 3/3 chipyard RTL 代表（hmon-001、smon-001/smon、umon-011/umon）；`run_arch --self-test` 与 5 个驱动 `--selfcheck` 全 PASS；失败 0。
**修改文件**：`tdd/arch/common/sram.py`（新几何/`perm_save`/布局自检）、`tdd/arch/common/env/cfx_perm.inc`（默认 `ENV_SIG_BUF+0x900` 与注释）、`tdd/arch/hmon/check_hmon.py`、`tdd/arch/smon/check_smon.py`、`tdd/arch/time/check_time.py`、`tdd/arch/cache/check_cache.py`、`tdd/arch/common/check_mode_env.py`、`tdd/arch/ptw/ptw_carrier_tlb.py`（显式保持原保存区）、`tdd/arch/run_arch.py`（自检）、`tdd/arch/common/env-README.md`、本任务书。
**验收结果**：运行期证据目录内的 `run.sh` 默认+注入 rc=0（独立断言 + H1/H2/H3 注入红、`cp`+md5 还原回绿 + 主工作树拒绝 rc=2 + 变更集=未提交∪`$BASE..HEAD`）；H/S 保存区 = `base+0x1900..+0x1BFF`（0x300 B，避开 hmon 邮箱 `+0x1800..+0x1827`、SIGNATURE/DUMP/ENTRY/STACK，且在 64 KiB 与 Tiny 8 KiB 内），umon = `U_SIG_BUF+0x900`；全部 6 处 defsym 统一（5 处 `sram.perm_save` + ptw 显式 `SIG_BUF+0x1000`）；门控 `check-knowledge-refs`/`check-dirs`/`check-manifests-guard`/`check_task_number_refs --check`/`check_milestone_residue --check`/`make check` 全 rc=0。
**新发现/坑**：① `ENV_PERM_NARROW` 实际按 8 B/cfx 步进（写-only 良性），最大写偏移仅 `+0x258`，但按 8×32 B 的上界 `+0x300` 规划并校验更稳妥；② ptw 载体原先依赖 `cfx_perm.inc` 缺省值（`SIG_BUF+0x1000`），改缺省为 `+0x900` 须显式保留其落点；③ hmon/smon 的 `+0x1900` 同时落在 Tiny hmon SRAM 8 KiB 的 `+0x2000` 之前。
**遗留问题**：无。

## 审阅记录

### 第 1 轮 engineer 自审

- 逐行核对 `sram.py` 布局自检：hmon/smon 区间对 DUMP/SIGNATURE/ENTRY/STACK/Tiny 8 KiB，hmon 另对邮箱；umon 对代码/签名区、栈、MemRAS；子段 open/vec/narrow 均不越界。边界取半开区间，None 情况不静默跳过。
- 注释与文档按 `AGENTS.md §9` 只留契约指针/不变量/踩坑事实，无任务号/日期/辩解句；`check_task_number_refs --check` rc=0。
- 防造假：注入均验证 md5 变化、diff 内容变化与 `git diff --name-only` 非空，`cp`+md5 还原并比对整仓 diff 一致；未用 `git checkout/restore`；主工作树拒绝 rc=2。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 缺省宏改 `+0x900` 会让 ptw 隐式改址 | ✅已修 | `ptw_carrier_tlb.py` 增加 `PERM_SAVE=SIG_BUF+0x1000` 并显式传 defsym | 独立断言 + arch-ptw-002 PASS |
| F2 umon 保存区随统一宏从 `U_SIG_BUF+0x1000` 移到 `+0x900` | ✅已修 | umon 调用点统一 `sram.perm_save(mode)`，区间断言无重叠 | umon-011/time-001/cache-001 三模式 PASS |
| F3 仅常量断言无法覆盖驱动 defsym 改回 `+0x1800` | ✅已修 | 证据脚本独立解析 spec/`cfx_perm.inc`/驱动 defsym，并做 H1/H2/H3 注入 | 注入红 → `cp`+md5 还原回绿 |
| F4 旧文档写“`ENV_SIG_BUF + 0x1000` 起 `0x120` B”与结构不符 | ✅已修 | `env-README.md`/`cfx_perm.inc` 注释改为实际 0x300 B 布局 | check-knowledge-refs rc=0 |

判决：所有 finding 已修，无未修项；状态置 `待验收`。

### 第 1 轮 reviewer 验收

- 文件集：`git status --short -uall` 空；`git diff --name-only d5c99e8fb..HEAD` = 11 文件（sram.py、cfx_perm.inc、5 驱动、ptw_carrier_tlb.py、run_arch.py、env-README.md、任务书）；无 spec/contracts/RTL/越界；任务书无具体 `.work/**`/宿主路径。
- 布局事实：`sram.py` 的 `perm_save(mode)`/常量/`perm_save_problems()`：H/S=`base+0x1900`、U=`U_SIG_BUF+0x900`；保存区占用 `+0x1900..+0x1BFF`（0x300 B）与 Vast hmon 邮箱 `+0x1800..+0x1827`、SIGNATURE/DUMP/ENTRY/STACK 无重叠，且 Tiny 8 KiB hmon SRAM 内；`cfx_perm.inc` 默认 `ENV_SIG_BUF+0x900` 与驱动 defsym 一致；`env-README.md` 注释同步；ptw_carrier_tlb.py 保留旧常量 `SIG_BUF+0x1000`，与载体内存布局无冲突（签名缓冲 0x800 B 之后独立区间）。
- 独立运行：`run_arch.py --self-test` rc=0；`check_mode_env.py --selfcheck` 及 hmon/smon/time/cache 驱动 `--selfcheck` 全 rc=0；独立调用 `perm_save_problems()` 返回空，回退到旧 0x1800 的错误几何能被判出（不依赖同源自比）；抽跑代表用例：QEMU 16/16 PASS + chipyard RTL 3/3 PASS（hmon-001、smon-001/smon、umon-011/umon）。
- 门控与证据：`check-knowledge-refs`、`check-dirs`、`check-manifests-guard`、`check_task_number_refs --check`、`check_milestone_residue --check`、`check_run_artifacts.py` 全 rc=0；证据脚本 `run.sh` 默认段 rc=0（67 checks PASS）；注入 3 路（H1/H2/H3）均红，`cp`+md5 还原回绿，工作树无残留。
- 判决：Accepted。

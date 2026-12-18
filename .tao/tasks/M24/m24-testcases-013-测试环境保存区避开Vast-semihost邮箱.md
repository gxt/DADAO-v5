# m24-testcases-013: 测试环境权限保存区避开 Vast semihost 邮箱

**模块**：testcases
**项目里程碑**：M24
**依赖**：`m24-spec-001`
**可并行分片**：否（统一改 arch 测试环境公共宏与驱动 defsym）
**预估**：30–60 min
**档位**：中改（复核 ≤40 min）
**状态**：待开始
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

（待填写）

## 审阅记录

（待填写）

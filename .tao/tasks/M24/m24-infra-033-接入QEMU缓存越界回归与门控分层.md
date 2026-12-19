# m24-infra-033: 接入 QEMU 缓存越界回归并纳入自动门控

**模块**：infra
**项目里程碑**：M24
**依赖**：第三轮复审报告第 2 节第 2 项；`m24-qemu-006`（`check_sram_oob.py` 已加入 `sim/tests/unit/qemu/`）；`m24-infra-032`（QEMU regression 门控接线）
**可并行分片**：否（Makefile/门控接线共享）
**预估**：1–2 h
**档位**：中改（≤40 min）
**状态**：待开始
**执行环境**：本地

## 背景

第三轮复审发现（低）：
- `sim/tests/unit/qemu/check_sram_oob.py` 未列入 `Makefile` 的 `QEMU_UNIT_PROBES_SYS`，`#22` SRAM 越界回归回退不会被 `check-qemu-regressions` 发现；
- `check-qemu-regressions` 目前只在 qemu 模块门控按需运行，不在 L1/L2/L3 自动门控内。

## 目标 / 范围

1. 将 `check_sram_oob` 接入 `Makefile` 的 `QEMU_UNIT_PROBES_SYS`（并同步目标帮助文本/通过数等计数，不写死过时数字）。
2. 按 `sdd/process/Process-07` 门控分层评估并接入自动门控：使 QEMU unit regressions（含 6 个探针）在合适的 L1/L2/L3 或 engine module gate 自动执行；须兼顾 L2 时间预算（`check-modules` ≤300 s @48 jobs）与依赖（需已安装 `qemu-system-dadao`/`qemu-dadao`；不破坏无安装根环境的既有门控口径；如不能入 L1 需在 L2/L3 的自动入口明确接入并给出依据；若已有同类 engine gate 机制则复用，不新建门控命名）。
3. 验证：独立验证新接线——正常路径 `check-qemu-regressions` 通过（6 probes，含 `check_sram_oob`）；注入一路失败（如临时改坏 `check_sram_oob.py` 断言或传入错误 probe 期望→门控 FAIL→`cp`+md5 还原回绿；禁 git checkout/restore/stash）；确认真实自动入口（L1/L2/L3 对应目标）会运行该门控且失败会阻断；`make check`（L1）全绿（不因新增检查引入环境红）；记录运行时间与输出。
4. 更新相关文档（`Makefile` 帮助/Process-07 若需、任务书完成区）；不改 QEMU 源码/补丁语义/其它测试；完成区≤30 行、无运行期/宿主路径；第 1 轮自审写任务书；`**状态**` 改 `待验收`；不 commit/push；证据脚本落运行期证据目录内 `run.sh`（默认+注入、主树拒绝 rc=2、变更集口径）。

## 验收标准

1. `check_sram_oob` 列入 `QEMU_UNIT_PROBES_SYS`，`check-qemu-regressions` 实跑 6 probes 全过（含独立注入可达 FAIL→还原回绿）。
2. `check-qemu-regressions` 已接入明确的自动门控层（或按 Process-07 给出合规依据并接入 L2/L3/engine module gate，不得只留 on-demand）；自动入口验证通过且失败会阻断。
3. 门控/证据合规；不改 QEMU 语义/版本；完成区/自审格式合规。

## 约束

- 允许改：本任务书、`Makefile`、必要的门控/流程文档（`sdd/process/Process-07` 若需）、`sim/tests/unit/qemu/check_sram_oob.py`（仅当需修探针/元数据）、运行期证据目录。
- 不写共享源/安装根（可只读使用现有安装根验证；若重建须另立/说明）；不物理硬件操作；不 commit/push；临时目录按 `AGENTS.md §8`；勿用 `git add -A`/`git checkout/restore/stash`；不要用裸 flock 包 make；日志命名规则。

## 完成区

**测试结果**：待填。
**修改文件**：待填。
**验收结果**：待填。
**遗留问题**：待填。

## 审阅记录

（待填）

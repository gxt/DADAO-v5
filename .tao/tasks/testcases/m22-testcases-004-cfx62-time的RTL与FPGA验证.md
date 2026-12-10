# m22-testcases-004: cfx62 time 的 RTL/FPGA 验证（第三个 cfx）

**模块**：testcases
**项目里程碑**：M22
**依赖**：`m22-testcases-003`（`board_cfx_run.py` 注册表化已验证）、`m22-fpga-001`（Vast 平台）
**可并行分片**：否（板级单板 + 用例单写者）
**预估**：6–10 h
**档位**：中改（用例 + 注册表扩展 + 编号订正，复核 ≤40 min）
**状态**：待开始
**派发条件**：无

## 背景

按 M22「逐个 cfx、每个在 FPGA 上验证后再下一个」，cfx3 已闭环，下一个是 **cfx62 time**。

现状：
- RTL 已实现（`cfx_time` = cfxha **62**：`cg10 rc0 time_freq`、`rc1 time_value`，RO、无中断；`WumingCore` 注入全局 cycles 计数器）。
- `tests/arch/time/` 已有 `arch-time-001/002`（`time_oracle.py` 为唯一期望来源），但部分文档/自检常量仍写 **cfxha 34**（盘点 G7；功能路径已是 62：`run_arch.py DIR_CFX`、`time_oracle.py` 现场派生、`check_time.py --cfx-access 62`）。
- 板级未验证；`board_cfx_run.py` 注册表已支持 power/hmon，需加 time。

## 目标

1. **cfx62 对账**：按 `DADAO-12 §4.9` 与 `Kaiwu §1.1`（Vast 8 KiB time SRAM）核对 RTL 寄存器面、RO 语义、`time_freq`/`time_value`、保留 rc；缺口按 spec 修（不扩大语义）。
2. **编号订正（G7）**：清掉 `tests/arch/time/` 及文档/自检里仍写 cfxha 34 的残留（README/expected/modes/`check_time*` 注释），统一为 62；不改功能路径（已是 62）。
3. **RTL 验证**：`run_arch --cfx 62 --platforms qemu,chipyard` 逐槽一致；覆盖 `time_freq`/RO 再读、`time_value` 单调/严格递增/增量有界/epoch、与 `cfx_hart cycle` 同基准、保留 rc/RO 写 ⇒ `CFXREG`。
4. **板级验证**：在 `board_cfx_run.py` 注册表加 time case；探针读 `time_freq`、两次 `time_value`（间隔已知指令数）与 `cfx_hart cycle`，判「单调/严格递增/增量有界/同基准」，签名按**关系**而非绝对时间值；`fire` 真实烧录/装载/回传。
5. **可达 FAIL**：① 仿真里把 `time_value` 改成不递增 ⇒ 红；② `time_freq`/RO 写被接受 ⇒ 红；`cp`+md5 还原后绿。
6. **注册表**：time case 走 `REGISTRY`，power/hmon 回归 PASS；`--list`/`--selftest` 覆盖三 cfx。

## 验收（逐条贴真实 rc/输出）

1. RTL：`run_arch --cfx 62 --platforms qemu,chipyard` rc=0；两平台签名逐字节一致；关键槽 `time_freq`、RO、保留 rc、同基准。
2. 板上：`board_cfx_run.py --case arch-time-001`（新 attempt）rc=0；贴 `PROGRAM OK`、原始 `EXITBLOCK`、签名与关系判据（两次读数、cycle 对照）。
3. 编号订正：`grep -rn "cfxha 34\|cfx34" tests/arch/time tests/arch/README.md tests/arch/PLAN.md` 非历史命中 0（历史任务书/归档除外）；`check_time*` 自检能抓 62。
4. 可达 FAIL ≥2 路（见目标 5）；注入/还原用 `cp`+md5。
5. 门控：`check-arch-self-test`、`check-tests-index`、`check-dirs`、`check-no-residue`、`check-knowledge-refs`、`check-tasks` rc=0；`check-patch-tree` 分支落后红按主树 master 对照说明。
6. 不提交 git；完成区 ≤30 行；不写运行期路径。

## 约束

- 独立 `git worktree`（分支 = 任务号）；chipyard 用 `private_source.sh chipyard m22-testcases-004`；补丁只 `make_patch` 导出。
- 板级按 `Process-07 §5d`：`fire:~/fpga/m22-testcases-004-<n>-<日期>/`、最小载荷、`--max-reburn` ≤3；用户已授权无需在场。
- 不改 cfx5/D-cache、不改 spec/ADR；不依赖 PA RAM/DDR。
- 完成区不写具体运行期路径。

## 待裁定

- 板级 time 签名的「关系判据」具体槽集（两次读数/cycle 差/增量上界）；默认沿用 `time_oracle.py` 的判据，板级只放宽「绝对时间值」。
- `time_freq` 在 FPGA 配置下的取值（50 MHz 核时钟 vs 1 GHz 名义）若与仿真不同，按板级实测记录，不改 spec。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

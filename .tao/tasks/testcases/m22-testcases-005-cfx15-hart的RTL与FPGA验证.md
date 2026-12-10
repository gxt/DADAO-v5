# m22-testcases-005: cfx15 hart 的 RTL/FPGA 验证（第四个 cfx）

**模块**：testcases
**项目里程碑**：M22
**依赖**：`m22-testcases-004`（board_cfx_run 注册表支持 power/hmon/time；cfx62 已闭环）、`m22-fpga-001`（Vast 平台）
**可并行分片**：否（板级单板 + 用例单写者）
**预估**：8–16 h
**档位**：大改（板上异步中断 + 注册表扩展，复核 ≤60 min）
**状态**：待开始
**派发条件**：无

## 背景

按 M22「逐个 cfx、每个在 FPGA 上验证后再下一个」，cfx62 已闭环，下一个是 **cfx15 hart**。

现状：
- RTL 已实现（`cfx_hart` = 15）：`cg8` 管理寄存器、`cg15` 七槽捕获缓冲（`prev_run_mode`/`prev_cfx_code`/`cause_ip`/`src_frame`/`src_pending`/`excp_vector`/`switch_run_mode`）、`cg5 rc0–3` 出口意图、`cg16` 源侧 timer 接口、monitor `cg15 rc3` 掩码、运行模式上限、`jump` 目标不重放等（`ADR-0060`/`ADR-0061`）。
- `tests/arch/hart/` 已有 `arch-hart-001..004`（`cfx15.S`/`cfx15_xcut.S`/`cfx15_lrsc.S`）与 `check_hart_rtl.py`；RTL/QEMU/gem5 三方已跑过。
- 板级未验证；`board_cfx_run.py` 注册表已支持 power/hmon/time，需加 hart。

## 目标

1. **cfx15 对账**：按 `DADAO-12 §4.7` 与 `Kaiwu §1.1`（Vast 8 KiB hart SRAM）核对 RTL 寄存器面、七槽、`cg16` timer 源、monitor 掩码、运行模式上限、`escape` 返回、jump 目标精确点；缺口按 spec 修（不扩大语义）。
2. **RTL 验证**：`run_arch --cfx 15 --platforms qemu,chipyard` 逐槽一致（含 `arch-hart-001..004`）；重点覆盖定时器到期 → 异步进入 `cfx_hart` → ack → `escape` 返回、mask/上限、捕获缓冲覆盖、`lr`/`sc` 跨切面。
3. **板级验证**：`board_cfx_run.py` 注册表加 hart case；探针在板上配置 timer、等待异步进入、记录 `cg15`/`cg16`、ack、`escape` 返回，签名与仿真逐字节一致；`fire` 真实烧录/装载/回传。
4. **可达 FAIL ≥2 路**：① 仿真里把异步进入目标/捕获槽改错 ⇒ 红；② timer pending/ack 语义改错 ⇒ 红；`cp`+md5 还原后绿。
5. **注册表**：power/hmon/time 回归 PASS；`--list`/`--selftest` 覆盖四 cfx。

## 验收（逐条贴真实 rc/输出）

1. RTL：`run_arch --cfx 15 --platforms qemu,chipyard` rc=0；`arch-hart-001..004` 两平台签名逐字节一致；关键槽（进入目标、`prev_*`、`src_frame`、`src_pending`、mask/上限、`escape` 返回点）贴值。
2. 板上：`board_cfx_run.py --case arch-hart-001`（新 attempt）rc=0；贴 `PROGRAM OK`、原始 `EXITBLOCK`、签名与期望逐字节；异步进入/返回的原始 trace。
3. 注册表：power/hmon/time 回归 PASS；`--list`/`--selftest` 四 cfx。
4. 可达 FAIL ≥2 路（见目标 4）；注入/还原 `cp`+md5。
5. 门控：`check-arch-self-test`、`check-tests-index`、`check-dirs`、`check-no-residue`、`check-knowledge-refs`、`check-tasks` rc=0；`check-patch-tree` 分支落后/基线红按主树 master 对照说明。
6. 不提交 git；完成区 ≤30 行；不写运行期路径。

## 约束

- 独立 `git worktree`（分支 = 任务号）；chipyard 用 `private_source.sh chipyard m22-testcases-005`；补丁只 `make_patch` 导出。
- 板级按 `Process-07 §5d`：`fire:~/fpga/m22-testcases-005-<n>-<日期>/`、最小载荷、`--max-reburn` ≤3；用户已授权无需在场。
- 不改 cfx5/D-cache、不改 spec/ADR；不依赖 PA RAM/DDR。
- 完成区不写具体运行期路径。

## 待裁定

- 板上 timer 到期时间与 `swym`/忙等的配合（避免宿主超时）；默认用短到期 + 宿主管道等待。
- `arch-hart-004` 的 `lr`/`sc` 跨切面在板上是否可达（需要 `lr` 标记 + timer 进入）；若不可达，写待裁定，不硬造。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

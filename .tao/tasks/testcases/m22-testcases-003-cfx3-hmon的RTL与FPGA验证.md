# m22-testcases-003: cfx3 hmon 的 RTL/FPGA 验证（第二个 cfx）

**模块**：testcases
**项目里程碑**：M22
**依赖**：`m22-testcases-002`（`board_cfx_run.py` 通用入口已验证；cfx63 闭环）、`m22-fpga-001`（Vast 平台）
**可并行分片**：否（板级单板 + 用例单写者）
**预估**：8–16 h
**档位**：大改（板级注册表扩展 + 用例，复核 ≤60 min）
**状态**：待开始
**派发条件**：无

## 背景

按 M22「逐个 cfx、每个在 FPGA 上验证后再下一个」，cfx63 已闭环（`m22-testcases-002`），下一个是 **cfx3 hmon**。

现状与缺口：
- Vast cfx3 hmon 的 RTL 已实现（Gewu 寄存器面 + 64 KiB hmon SRAM + 同步向量/保存-跳转 + 4 个同步 mask + 模式行）。
- `tests/arch` 没有 `arch-hmon-*` 专属用例（盘点 G4：只有进入路径的间接覆盖）；Tiny 的 hmon 载体在 `tests/unit/gem5/tiny_hmon`（不适用 Vast）。
- `board_cfx_run.py` 目前 `ALL_CASES`/`GEN`/`LDS`/`expected_signature` 都绑定 power 五例（reviewer F4）——跨 cfx 必须改成注册表分派，不能硬编码。

## 目标

1. **cfx3 对账**：按 `DADAO-12 §4.4`（cfx_hmon）与 `Kaiwu §1.1`（Vast hmon 64 KiB SRAM 布局、`+0x2000` 入口、`0xC00` 槽、`+0xC18` 保存-跳转）核对 RTL 寄存器面、向量、保存/跳转、4 个同步 mask、`cg3 rc12`；缺口按 spec 修（不扩大语义）。
2. **RTL 用例**：新增 `arch-hmon-001`（寄存器面/向量/保存-跳转/mask，hmon 模式）与必要的 `arch-hmon-002`（拒绝面），登记 `tests/arch.yaml` 与 `rtl-coverage.yaml`；`run_arch --cfx 3 --platforms qemu,chipyard` 逐槽一致。
3. **板级注册表**：把 `board_cfx_run.py` 的用例来源从 power 硬编码改为**注册表分派**（每个 cfx 提供 case 列表/生成器/lds/期望签名），保持 power 五例回归；新增 hmon case 的装载/放核/签名回传。
4. **板上验证**：`board_cfx_run.py --case arch-hmon-001`（新 attempt）在 `fire` 上真实烧录/装载/回传，签名与仿真逐字节一致；注入（如 mask 位/向量错）可观测失败。
5. **F2/F3 改进（reviewer 对 cfx63 的 finding）**：halt 类用例补「核确实停住」的独立证据；板上原始 `EXITBLOCK` 回传行落盘。

## 验收（逐条贴真实 rc/输出）

1. RTL：`run_arch --cfx 3 --platforms qemu,chipyard` rc=0；`arch-hmon-*` 逐槽 PASS 且两平台签名一致；登记项可在 `--list` 看到。
2. 板上：`board_cfx_run.py --case arch-hmon-001`（或含 002）rc=0；贴 `PROGRAM OK`、`EXITBLOCK` 原文、SIGNATURE 与期望逐字节一致。
3. `board_cfx_run.py` 注册表：power 五例回归 PASS；hmon case 不靠硬编码；`--list`/`--selftest` 覆盖两 cfx。
4. **可达 FAIL ≥2 路**：① 仿真里把 hmon 保存-跳转槽/向量改错 ⇒ 对应槽红；② 板上/仿真 mask 位错 ⇒ 红；均 `cp`+md5 还原后回绿。
5. 门控：`check-arch-self-test`、`check-tests-index`、`check-dirs`、`check-no-residue`、`check-knowledge-refs`、`check-tasks` rc=0；`check-patch-tree` 的 gem5 段基线红按主树 master 对照说明（不得把分支落后当成本任务红）。
6. 不提交 git；完成区 ≤30 行；不写运行期路径。

## 约束

- 独立 `git worktree`（分支 = 任务号）；chipyard 用 `private_source.sh chipyard m22-testcases-003`；补丁只 `make_patch` 导出。
- 板级按 `Process-07 §5d`：`fire:~/fpga/m22-testcases-003-<n>-<日期>/`、最小载荷、`--max-reburn` ≤3；用户已授权无需在场。
- 不改 cfx5/D-cache、不改 spec/ADR；不依赖 PA RAM/DDR。
- 完成区不写具体运行期路径。

## 待裁定

- cfx3 的板级用例是否包含「从 hmon 返回 power/跳应用」路径（可能需要 power 放核状态）；默认只测 hmon 寄存器/向量/保存-跳转，返回路径写待裁定。
- 保存-跳转槽 `0xC18` 的板上可写性（Vast hmon SRAM）若与 VERSION/MAILBOX 冲突，先写待裁定。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

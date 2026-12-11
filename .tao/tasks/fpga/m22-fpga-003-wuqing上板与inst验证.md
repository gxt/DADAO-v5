# m22-fpga-003: wuqing 上板 + tests/inst

**模块**：fpga
**项目里程碑**：M22
**依赖**：`m21-chipyard-032`（`WuqingTinyFPGAConfig` + 50 MHz bit，已验证）、`m22-fpga-001`（Vast FPGA 平台铺路 + TSI/装载链）、`m22-testcases-002..005`（`board_cfx_run` 通用入口）
**可并行分片**：否（单板壳 + 串口批跑）
**预估**：8–16 h（粗估；烧录 + 串口批跑）
**档位**：大改（板级，复核 ≤60 min）
**状态**：待开始
**执行环境**：本地（Genesys2 烧录机 + 串口 + 装载脚本）

## 背景（现状）

`m21-chipyard-032` 已用 `WuqingTinyFPGAConfig` 在 Genesys2 走完 synth/impl/`write_bitstream`（50 MHz WNS +0.645、100 MHz −5.303），**但从未烧板**；板上跑过的是 Vast 平台（`m22-fpga-001`）与 cfx 系列（`m22-testcases-002..005`）。

## 目标（用户原话：先把 `tests/inst` 跑过再说）

1. 把 wuqing 的 50 MHz bit 烧到 Genesys2。
2. 用现有 UART/TSI 装载链跑 `tests/inst` 的 275 镜像（先 01-load-store + 代表集冒烟，再全量）。
3. 签名槽 + 退出码与 wuming RTL golden（或 031 的 275 基线）逐槽比对；失败可定位。

## 接口规范

- 输入：`m21-chipyard-032` 的 50 MHz bit、`tests/ee-tiny/run_inst_tiny.py`（chipyard 腿）、`tests/inst/**` 275 镜像、`m22-fpga-001` 的装载链。
- 输出：板上冒烟 + 275 逐槽比对报告 + 失败清单。
- 约束：烧录/复位属硬件操作，用户已授权、不需在场；每步留串口日志与 `*_EXIT`；不改 RTL 语义（只改必要 FPGA 顶层/约束/装载脚本，登记 series/changelog）。

## 验收标准（含「注入 → FAIL → 还原 → 回绿」）

1. 板上冒烟（至少 hello/签名）PASS。
2. 275（或明确分阶段）逐槽 PASS。
3. 失败清单与复现命令。
4. `run.sh` 固化（主工作树拒绝 rc=2、注入/还原至少对签名比对做一次）。
5. 不改 `spec/`、`contracts/`。

## 约束

只改必要 FPGA 顶层/约束/装载脚本（登记 `components/chipyard/series`/`changelog.md`）+ 运行期证据 + 本任务书；不改 RTL 语义；不提交/不 push（由 engineer 执行时遵守）；完成区 ≤30 行、无运行期路径；日志 `<TASK-ID>-<purpose>.log`。

## 待裁定

- **T1**：275 全量 vs 分阶段（01 册 + 代表集先跑、余量再全量）——按用户原话「先跑过再说」，建议先 01-load-store + 代表集冒烟达标，再全量；若全量超预算则分阶段并明确未跑清单。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

#### 第 1 轮 engineer 自审
（待工程师填写）

#### 第 1 轮 reviewer 验收
（待审查者填写）

# m20-integ-005: 三方探针随 Vast 新几何复核（载体地址 / 采样点 / ACCEPTED_DIFFS）

**模块**：integ
**项目里程碑**：M20
**依赖**：`m20-spec-003`（几何）+ `m20-chipyard-004`/`m20-qemu-004`/`m20-gem5-008`（三引擎新几何）+ `m20-testcases-028`（64 KiB BootROM，探针要能起）
**可并行分片**：否（同改 `run_probe.py` + `three-way-report.md`，单写者）
**预估**：3–5 h
**档位**：中改（探针几何 + 报告归因，复核 ≤40 min）
**状态**：待开始
**执行环境**：本地（主控机；`run_probe.py --engines qemu,gem5,chipyard --machines vast,tiny`）

## 背景

`tools/integ/cfx3/run_probe.py` 的 `LAYOUTS` 现写死三套探针载体地址：`vast-rtl` = 固定 `appEntry 0xffff_ff01_0100`（8 MiB 窗口，**已被删**）、`vast-qemu` = PA `0x6200_0000`（≈1.53 GiB，**越界新 1 GiB**）、`tiny` = `MAIN_SRAM_BASE+0x2000`。`ACCEPTED_DIFFS` 与 `three-way-report.md` 的三方差异归因随新几何需复核。

## 范围

`tools/integ/cfx3/run_probe.py` + `tests/data/cfx/three-way-report.md`（连带 `gen_probe.py` 若有几何常量）。

## 接口规范

- 探针载体地址/采样点随新几何复核：`vast-rtl` 由固定 appEntry 改为按运行模式落 umon/smon/hmon `base+0x2000`（与 `m20-chipyard-004` 多窗口语义一致）；`vast-qemu` 的 PA 落点迁入 1 GiB 内；`tiny` 不变。
- `ACCEPTED_DIFFS` 逐条复核：几何导致的差异记为 `expected-divergences`（或修引擎/载体）；未列出的差异仍 fatal。

## 验收标准

1. 重跑 `run_probe --engines qemu,gem5,chipyard --machines vast,tiny`，`fatal=0`；差异逐条归因（几何导致的记为 `expected-divergences` 或修掉）。
2. 报告 `--from-json` 产出 md5 **稳定**（同输入幂等；贴两次 md5 全等）。
3. **注入**（可达 FAIL + 还原回绿）：回退一处几何（如 `vast-rtl` 改回 `0xffff_ff01_0100` 或 `vast-qemu` 改回 `0x6200_0000`）⇒ 探针红；`cp` + md5 还原 ⇒ 回绿。
4. 门控 rc=0：`check_cfx_coverage.py`（现场确认入口名）。
5. **证据**：运行期证据目录内固定名 `run.sh`（不写运行期路径），逐条断言真实命令 + 退出码，禁转述；每条断言有可达 FAIL。

## 约束

独立 worktree（分支 = `m20-integ-005`）；不提交 git；只动 `tools/integ/cfx3/**` + `tests/data/cfx/**`；不改引擎/RTL/载体本身（几何归因若需修载体，登记回派到 `m20-testcases-029`，不在本件改）；还原一律 `cp`+md5。

## 待裁定

（无；几何数值均已冻结。若探针载体落点需跨引擎统一语义而 spec 未明，登记后由用户裁定。）

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

#### 第 1 轮 engineer 自审

#### 第 1 轮 reviewer 验收

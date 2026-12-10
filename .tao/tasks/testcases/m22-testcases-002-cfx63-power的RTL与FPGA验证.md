# m22-testcases-002: cfx63 power 的 RTL/FPGA 验证（逐个 cfx 的第一个）

**模块**：testcases
**项目里程碑**：M22
**依赖**：`m22-fpga-001`（Vast FPGA 平台已验证：50 MHz bit + 板上冒烟 PASS；`withDcache=false`）
**可并行分片**：否（板级单板 + 用例单写者）
**预估**：8–16 h
**档位**：大改（板级探针 + 用例，复核 ≤60 min）
**状态**：待开始
**派发条件**：无

## 背景

M22 的 cfx 逐个验证从 **cfx63 power** 开始（无内存依赖、平台已可上板）。现状：

- `tests/arch/power/` 已有 `arch-power-001/002`（Vast/QEMU/gem5/RTL 用例，`power_vast.py` + `check_power.py` + `check_power_rtl.py`），但它们是 **BootROM 镜像形态**（power→hmon→body），不是板级 TSI 装载的 hmon ELF。
- 板级平台（`m22-fpga-001`）已有 `board_vast_smoke.py` + 最小冒烟 ELF：TSI 写 hmon SRAM → 放核 → `EXIT_BLOCK`/`SIGNATURE` 回传。
- 本任务把 cfx63 的验证从 QEMU/gem5/RTL 扩展到**板上**，并为后续 cfx 建立可复用的板级探针模式。

## 目标

1. **cfx63 对账**：按 `spec/DADAO-12 §4.11`（cfx_power）与 `spec/Kaiwu §1.1/§3`（Vast 的 cfx63 SRAM/BootROM 块）核对 RTL 寄存器面（`cg0–cg8`、`power_ctrl`、`exist` 位、8 KiB SRAM）；缺口按 spec 修（不在本任务扩大语义）。
2. **RTL 验证**：`tests/arch/power` 的 Vast 用例在 chipyard 仿真跑通（`run_arch --cfx 63 --platforms chipyard`），与 QEMU 逐槽一致；RTL driver 已存在则复用。
3. **板级探针**：把 cfx63 的 body 编译成 hmon ELF（入口 `hmon+0x2000`），经现有 TSI runner 装载、放核、回传 `EXIT_BLOCK`/`SIGNATURE`；验证：
   - 只读面（`cg7` BootROM 块、`exist`）读回与 spec 一致；
   - `cg8 rc1 power_ctrl` 写 0 被接受、读 ⇒ `CFXREG`；
   - `POWEROFF/HARD_RESET/SOFT_RESET`（bit0/1/2）会结束/停核——**放在最后**，用重烧恢复，不要求 rearm；
   - 注入（如 `power_ctrl` 读不再 `CFXREG`、或 `exist` 位错）⇒ 板上/仿真可观测失败。
4. **可复用**：板级探针的装载/回传封装成通用入口（`board_cfx_run.py --case arch-power-00x`），供后续 cfx 复用；不重写 runner。

## 验收（逐条贴真实 rc/输出）

1. RTL：`run_arch --cfx 63 --platforms chipyard` 真实 rc=0；贴逐槽 PASS 与签名；QEMU 对照一致。
2. 板上：`board_cfx_run.py --case arch-power-001`（或等价）在 `fire` 上真实烧录/装载/回传；贴 `PROGRAM OK`、`EXIT_BLOCK`、`SIGNATURE` 与预期逐字节一致；board 证据落运行期证据目录。
3. `power_ctrl` 写 0 接受/读 `CFXREG` 的板上结果；`POWEROFF` 用例在最后，重烧后回绿（自动重烧 ≤3 次）。
4. **可达 FAIL ≥2 路**：① 仿真里把 `power_ctrl` 读改成可读 ⇒ 对应槽红；② 板上/仿真把 `exist` 位改错 ⇒ 红；均 `cp`+md5 还原后回绿。
5. 门控：`check-patch-tree`（如改组件补丁）、`check-tests-index`、`check-dirs`、`check-no-residue`、`check-knowledge-refs`、`check-tasks` 真实 rc=0。
6. 不提交 git；完成区 ≤30 行；不写运行期路径；数字现场派生。

## 约束

- 独立 `git worktree`（分支 = 任务号）；chipyard 用 `private_source.sh chipyard m22-testcases-002`；补丁只由私有树 `make_patch` 导出。
- 板级操作按 `Process-07 §5d`：载荷最小集、`fire:~/fpga/m22-testcases-002-<n>-<日期>/`、自动重烧 ≤3 次；用户已授权无需在场。
- 不改 D-cache/cfx5（`withDcache=false` 保持）；不改 spec/ADR。
- 探针不得依赖 PA RAM/DDR（本阶段 Vast 无 PA 后端）。
- 完成区不写具体运行期路径。

## 待裁定

- `POWEROFF/HARD_RESET` 板上用例是否允许（会让核停，只能重烧恢复）；默认允许，放在最后。
- 板级探针入口/结果槽沿用 `hmon+0x2000`、`+0x30`、`+0x1000`；若新布局改变，先写待裁定。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

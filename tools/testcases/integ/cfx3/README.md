# cfx 三方一致性探针（m20-integ-002；m20-integ-010 改分组/分箱/落点）

把 `tests/data/cfx/cfx-register-matrix.tsv`（`m20-integ-001`，753 行 /
每个非 reserved cfx 的 64×64 格）变成**同一份**探针，在 QEMU system、gem5 FS
（经 `tools/testcases/parity/qemu_gem5_shim.py`）与 chipyard Verilator RTL 上
逐行实测 Kaiwu-Vast 与 Kaiwu-Tiny。期望值只来自矩阵与 `.tao/contracts/`，
不改三方引擎源码。

主要逻辑（用户 2026-12-01 裁定，`ISS-m20-052`）：

- **按 cfx 分组**：每个 cfxha 一组（`cfx0`…`cfx63`），不再把多个 cfxha 合成
  一组；`unimpl-cfx` = reserved cfxha 代表（期望 `ILLI`），`reserved` =
  定义 cfx 内的未实现槽（期望 `CFXREG`，**不占签名槽**）。
- **槽位按 action 派生**：每采样点只记真正做的访问——`read` 2 槽、`write`
  2 槽、`readback` 2 槽（不做的访问不占槽）。
- **2 KiB 分箱**：组内按行序切子批（`cfx15a`/`cfx15b`/…），每子批 ≤ 240 槽
  （= 1920 B < `SIGNATURE` 2 KiB）；宿主按子批 `slot_base` 顺序拼接成整组槽流。
- **reserved 组**：不占槽，探针逐行读/写各一次并要求 cause == `CFXREG`；
  任一不符打印 `RESERVED FAIL row=… cause=…` 并以专用退出码
  `0xE1 | 行号低位` 结束；整批通过则打印 `RESERVED OK n=<行数>`，宿主按
  「退出码 + 该计数与 plan 行数对账」判定，**不参与字节对拍统计**。

## 文件

- `gen_probe.py`：矩阵 → `plan.json` + 每个子批的 `probe_<子批>.S` + 两台机器的
  `*.lds`。矩阵分区（每个非 reserved cfxha 4096 格恰好一行）在生成前自检；
  `--check` 打印每组/子批槽数、最大子批与确定性结论。
- `run_probe.py`：汇编/链接/运行/取签名流/逐行判定，写 `results.json` 与报告；
  `--check-layout` 用 spec 的 `SIGNATURE` 行校验三腿签名落点与容量。

## 采样与判定

- 每行取其 `cg` 端点 × `rc` 端点（区间取首尾，数组取首尾元素）；行级判定 =
  该行全部采样点一致。
- 存在性/访问属性来自矩阵平台列：
  - `implemented`：按 `access` 判读/写/回读；`RO` 写、`HW/RO` 写（`async-entry`
    除外，规格为“写忽略”）期望 `CFXREG`；`WO` 写、`HW` 读不再断言未定义结果；
  - `reserved`（定义 cfx 内未定义槽）与 `not-applicable`（Tiny 非适用 cfx）：
    读写均期望 `CFXREG`（实际执行，不跳过）；
  - reserved cfxha 代表（6/16/33/35/60）：读写均期望 `ILLI`。
- 复位值：仅对 `implemented`、`reset` 为数值、且不属于硬件动态类/平台固件
  移交集的寄存器断言；`gen_probe.HANDOFF_ROWS` 只列 BootROM 移交前写过的
  寄存器（不改期望，只标记“复位不可观测”）。
- 签名槽：`0` = 成功，否则为 `CFXREG`/`CFXPERM`/`ILLI` cause 编码（从
  `.tao/contracts/contract-see.md §6.1` 现场解析）。签名流按 semihosting
  `SYS_WRITE` 整段输出，句柄不可用时逐字节回退。

## 签名落点（三腿统一）

按 `spec/Kaiwu §1.1`：`SIGNATURE` = SRAM 基址 `+0x1000`、2 KiB。

- `vast-qemu`（QEMU/gem5 的 Vast）与 `vast-rtl`（chipyard Vast）：hmon SRAM
  `0x0FFF_0000_0000 + 0x1000`；
- `tiny`：主 SRAM `0xFFFF_FF00_0000 + 0x1000`。

`exit`/`land`/`scratch`/`msgbuf` **spec 未规定**，沿用本探针的运行期约定
（避开 `SIGNATURE`、代码窗口与栈），不影响任何语义期望值。

## 交付归一化与故障回落

探针入口先经 `trap cfx_hmon` 进入 **cfx_hmon/hypv**（QEMU/gem5 的 Vast 交付在
hmon、RTL 与 Tiny 的交付在 power），再 `escape` 回 body；任何同步异常都落在
`cfx_hmon cg4`，由探针自带的 `fault_entry` 记录 cause 后 `escape` 回该采样点。
因此三方不依赖各自平台的固件故障策略（Vast step5 的 fault-record 与 RTL/Tiny
的 save-and-jump 差异被归一化）。

reserved 组的 console 消息先在 `MSGBUF`（RAM/ SRAM 内的运行期缓冲）里物化再
输出——QEMU Vast 的 `SYS_WRITE(handle 1)` 不可用，故统一走 `SYS_WRITEC`
逐字节回落，且不从镜像地址读串（避免各引擎地址空间差异）。

## 用法

```sh
python3 tools/testcases/integ/cfx3/gen_probe.py --check
python3 tools/testcases/integ/cfx3/run_probe.py --work-dir <运行期证据目录> \
    --engines qemu,gem5,chipyard --machines vast,tiny [--groups cfx15,reserved]
```

`run_probe.py` 退出码：0 = 无未分类差异；1 = 有未分类差异/reserved 失败；
2 = 用法/缺件/构建失败。已登记的跨引擎不一致（引擎实现缺口）在
`ACCEPTED_DIFFS` 中逐条带 owner/ref（回派任务或待立册），报告单列“已登记差异”；
`m20-integ-005` 复核后 `ACCEPTED_DIFFS` 为空，任何差异都 fatal。

## 路径

`m20-integ-010` 起按 `docs/Process-09 §4` 迁到 `tools/testcases/integ/cfx3/`
（`tools/integ/` 已删除）；旧的 `--groups g0…g7` 合并组名仍作别名接受。

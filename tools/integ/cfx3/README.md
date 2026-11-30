# cfx 三方一致性探针（m20-integ-002）

把 `tests/data/cfx/cfx-register-matrix.tsv`（`m20-integ-001`，753 行 /
每个非 reserved cfx 的 64×64 格）变成**同一份**探针，在 QEMU system、gem5 FS
（经 `tools/testcases/parity/qemu_gem5_shim.py`）与 chipyard Verilator RTL 上
逐行实测 Kaiwu-Vast 与 Kaiwu-Tiny。期望值只来自矩阵与 `.tao/contracts/`，
不改三方引擎源码。

## 文件

- `gen_probe.py`：矩阵 → `plan.json` + 每个镜像分组的 `probe_gN.S` + 两台机器的
  `*.lds`。矩阵分区（每个非 reserved cfxha 4096 格恰好一行）在生成前自检。
- `run_probe.py`：汇编/链接/运行/取签名流/逐行判定，写 `results.json` 与报告。
- 探针分 8 组（按 cfxha；`g0` cfx0/1、`g1` cfx2/3、`g2` cfx4、`g3` cfx5、
  `g4` cfx15、`g5` cfx32/61、`g6` cfx62/63、`g7` reserved cfxha 代表），
  控制单镜像代码量并让 RTL 单次仿真保持在秒级。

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
- 探针固定每采样点 6 槽：读状态/读值、写状态/写值、回读状态/回读值；
  `0` = 成功，否则为 `CFXREG`/`CFXPERM`/`ILLI` cause 编码（从
  `.tao/contracts/contract-see.md §6.1` 现场解析）。签名流按 semihosting
  `SYS_WRITE` 整段输出，句柄不可用时逐字节回退。

## 交付归一化与故障回落

探针入口先经 `trap cfx_hmon` 进入 **cfx_hmon/hypv**（QEMU/gem5 的 Vast 交付在
hmon、RTL 与 Tiny 的交付在 power），再 `escape` 回 body；任何同步异常都落在
`cfx_hmon cg4`，由探针自带的 `fault_entry` 记录 cause 后 `escape` 回该采样点。
因此三方不依赖各自平台的固件故障策略（Vast step5 的 fault-record 与 RTL/Tiny
的 save-and-jump 差异被归一化）。

## 用法

```sh
python3 tools/integ/cfx3/gen_probe.py --self-check
python3 tools/integ/cfx3/run_probe.py --work-dir <运行期证据目录> \
    --engines qemu,gem5,chipyard --machines vast,tiny
```

`run_probe.py` 退出码：0 = 无未分类差异；1 = 有未分类差异；2 = 用法/缺件/构建失败。
已登记的跨引擎不一致（引擎实现缺口）在 `ACCEPTED_DIFFS` 中逐条带 owner/ref
（回派任务或待立册），报告单列“已登记差异”，不静默放宽矩阵；已关闭的条目
（cfx1 jmon 裁 `not-applicable`、gem5 Tiny 复位已修、RTL mode rows 已随
`m20-chipyard-003` 打开 `commonRows`）不再保留，以免新回归被归到已关闭
issue 下。`m20-integ-005` 复核后 `ACCEPTED_DIFFS` 为空，任何差异都 fatal。

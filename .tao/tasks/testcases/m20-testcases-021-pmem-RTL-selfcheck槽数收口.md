# m20-testcases-021: pmem RTL selfcheck 槽数收口

**模块**：testcases
**项目里程碑**：M20
**依赖**：无（同源常量已由 `m18-testcases-004` 在 QEMU/gem5 驱动侧收口；本件只补 RTL 驱动侧漏改）
**可并行分片**：否（改 `tests/arch/pmem/check_pmem_rtl.py` 单一 `SLOTS` 常量）
**预估**：≤2 h（改一行常量 + 自检/注入/门控；含必要时 `make install-host` 重建工具链）
**档位**：小改（复核 ≤20 min）
**状态**：待开始
**执行环境**：本地

## 背景（ISS-m20-022）

`python3 tests/arch/pmem/check_pmem_rtl.py --selfcheck` 在 master 上 rc=1，报
`arch-pmem-001/hmon: 期望 48 槽 ≠ 55`。该 selfcheck **不启动仿真器**：`build()` 里
`exp = oracle.expected(...)` 是**现场从 `spec/DADAO-12` + 用例源 `pmem_dma.S` 派生**
（非 RTL 实测），再把 `len(exp)` 与脚本内硬编码 `SLOTS` 常量比对。报错即
`len(exp)=48`（现场派生）≠ `SLOTS["arch-pmem-001"]=55`（陈旧常量）。

漂移根因：`m18-testcases-004`（异步 escape 出口向量 + R3 载体迁移）把签名槽数 55→48，
**只改了 QEMU/gem5 驱动 `check_pmem_dma.py` 的 `SLOTS`**（`git log -L 64,64` 可见 55→48），
漏改 RTL 驱动 `check_pmem_rtl.py`（仍 55）。与 `m20-infra-008` 临时目录治理无关
（writer 已复核，与基线逐行相同）。

## 目标与判方向（先判方向，再决定改不改期望）

本件**先独立派生应有槽数**，再据此判定方向；**禁把 RTL 实测签名槽数直接抄成期望**
（selfcheck 也不碰 RTL，故「RTL 实测值」本就不该进期望）。

独立派生依据（三条互相印证，均非 RTL 实测）：
1. 用例源 `tests/arch/pmem/pmem_dma.S` L60–64：`TMODE==3`（hmon）时 `SIG_SLOTS = 48`，
   否则（smon/umon）`SIG_SLOTS = 10`（= `REC` 写签名槽的次数）。
2. `tests/arch/pmem/pmem_oracle.py` `expected()`：mode=3（hmon）返回 **48** 槽、
   mode=2/0（smon/umon）返回 **10** 槽（可 `python3 tests/arch/pmem/pmem_oracle.py
   --expected --mode 3 --root .` 现场数，逐槽名 = DMA 往返/部分拍/状态/错误码/一致性/
   ILLI/捕获/异步返回/ack/多源/覆盖）。
3. 同源用例的 QEMU/gem5 驱动 `tests/arch/pmem/check_pmem_dma.py` L64 已是
   `SLOTS = {"arch-pmem-001": 48, "arch-pmem-002": 10}`（m18-testcases-004 已收口）。

预期判定：**期望常量陈旧** —— `check_pmem_rtl.py` 的 `SLOTS["arch-pmem-001"]` 应为 48；
`arch-pmem-002` 的 10 无需改。但工程师仍须**亲自跑上面三条派生核对**，不得仅凭本段结论改。

若核对发现派生值 ≠ 48，或发现「RTL 实际少产槽」的真缺口（如跑 `--sim` 真实仿真签名流短于 48）：
**不改期望**，把定位证据（命令/输出/退出码/日志路径）写进「待裁定」，由主会话登记 issue 交 RTL 侧。

## 范围（真源与落点）

- 改：`tests/arch/pmem/check_pmem_rtl.py` 的 `SLOTS`（`arch-pmem-001` 55→48）。
- 核对（不改）：`tests/arch/pmem/check_pmem_dma.py` 同源 `SLOTS` 已 48/10。
- **不改**：RTL、`spec/`、`.tao/contracts/`、`pmem_oracle.py`、`pmem_dma.S`。

## 约束

独立 `git worktree`（分支 = `m20-testcases-021`）；不提交 git；证据脚本 = 运行期证据目录内
`run.sh`；完成区 ≤30 行、无运行期路径；还原一律 `cp`+md5（禁 `git checkout`/`restore`）；
只改任务书列出的文件；本件不改 spec/契约，故不升版本号。

## 验收（逐条贴真实 rc）

1. `python3 tests/arch/pmem/check_pmem_rtl.py --selfcheck` **rc=0**（改前先贴 rc=1 原输出；
   改后贴 rc=0 输出；`arch-pmem-001/hmon`、`arch-pmem-002/smon`、`arch-pmem-002/umon` 三条均 PASS）。
2. **可达 FAIL**：注入「把 `SLOTS["arch-pmem-001"]` 改回 55」⇒ rc=1（报 `期望 48 槽 ≠ 55`）；
   `cp` 备份 + md5 对账还原 ⇒ rc=0。
3. `make check-knowledge-refs` rc=0（若基线红，须证明本件新增 0 条）；`make check-tests-index` rc=0。
4. 证据脚本（运行期证据目录内 `run.sh`）含改前 rc=1、改后 rc=0、注入 rc=1、还原 rc=0 四条真实输出与退出码。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

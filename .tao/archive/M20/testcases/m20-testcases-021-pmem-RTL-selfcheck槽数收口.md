# m20-testcases-021: pmem RTL selfcheck 槽数收口

**模块**：testcases
**项目里程碑**：M20
**依赖**：无（同源常量已由 `m18-testcases-004` 在 QEMU/gem5 驱动侧收口；本件只补 RTL 驱动侧漏改）
**可并行分片**：否（改 `tests/arch/pmem/check_pmem_rtl.py` 单一 `SLOTS` 常量）
**预估**：≤2 h（改一行常量 + 自检/注入/门控；含必要时 `make install-host` 重建工具链）
**档位**：小改（复核 ≤20 min）
**状态**：已验证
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

**测试结果**：证据 `run.sh` 25 项全通过 rc=0（日志在该证据目录：`after-selfcheck.log`、`injected-selfcheck.log`、`restored-selfcheck.log`、`gate-*.log`）。改前 `--selfcheck` rc=1，报 `[FAIL] arch-pmem-001/hmon: 期望 48 槽 ≠ 55`；改后 rc=0，`arch-pmem-001/hmon`、`arch-pmem-002/smon`、`arch-pmem-002/umon` 三条均 PASS；注入 55 ⇒ rc=1 且报同一条；`cp`+md5 还原 ⇒ rc=0。

**修改文件**：`tests/arch/pmem/check_pmem_rtl.py`（L48 一行：`SLOTS["arch-pmem-001"]` 55→48）；其余无改动。

**验收结果**：独立派生三源一致 —— ① `pmem_dma.S` `TMODE==3` ⇒ `SIG_SLOTS 48`、否则 10；② `pmem_oracle.py --expected --mode 3/2/0` 现场数 48/10/10 槽（mode3 逐槽 00–47，末槽 `overwrite: excp_async_num`）；③ 同源 `check_pmem_dma.py` `SLOTS` 已 48/10（`git log -L 64,64` 显示 `m18-testcases-004` 已 55→48）。另 `expected.yaml` 登记 48/10 互相印证。未发现 RTL 少产槽迹象（selfcheck 不碰 RTL，期望来自 spec+用例源+oracle）；本机无 RTL 仿真器二进制，未跑 `--sim`。

**新发现/坑**：① 注入「55」= HEAD 内容，工作树 diff 被抵消 ⇒ 此场景不能用 `git diff --name-only` 判「非空注入」，证据脚本改用 md5 差异 + 磁盘行内容双判（已在 `run.sh` 注释说明）。② `tests/arch.yaml:405` 注释仍写 `001 = hmon/hypv（55 槽…）`，属陈旧文档、非判据（门控不查），本件按范围未改。

**遗留问题**：`tests/arch.yaml:405` 注释 55 槽应为 48 槽（一行注释，建议随下件文档清理收口）；本件不改该文件。无其它未完成项。

## 审阅记录

### 第 1 轮 engineer 自审

审查范围：`tests/arch/pmem/check_pmem_rtl.py` 唯一改动行 + 证据脚本。
- 改动仅常量值，`SLOTS` 只被 `selfcheck()` 的 `want = SLOTS[case_id]` 读取（L177），不改签名/行为；`arch-pmem-002` 保持 10，与三源一致。
- 未改 RTL/spec/契约/oracle/用例源；未引入依赖；`git status` 仅该文件 1 行（`1 insertion(+), 1 deletion(-)`）。
- 证据脚本自审发现并修复 2 处自身缺陷（初跑 24 项中 2 项 FAIL，均脚本侧非源码侧）：① A7 用 `grep -c` 数行而非数签名槽 → 改为按签名行内 `1` 计数并加 002 对照；② D2 上述 `git diff` 空注入误判 → 改 md5+内容双判。修复后 25/25 PASS。
- 确认注入段有可达 FAIL（注入后 rc 期望 1，实测 1；报错文案精确匹配），还原段以备份 md5 对账，`trap` 保证异常路径也还原。
- 判决：无未修 finding，交 reviewer 独立验收。

### 第 1 轮 reviewer 验收

**重跑记录（我自己的输出，非采信 engineer 转述）**
- 独立派生三源（我现场跑，非抄）：`pmem_dma.S` L60–64 `TMODE==3 ⇒ SIG_SLOTS 48`、否则 10；`pmem_oracle.py --expected --mode 3/2/0` 实测 **48/10/10** 行（mode3 末槽 `47 overwrite: excp_async_num = 3 entries`）；`check_pmem_dma.py` L64 已 `48/10`。**三源一致 = 48**，方向判定「期望常量陈旧」成立。
- 基线（当前 48）：`python3 tests/arch/pmem/check_pmem_rtl.py --selfcheck` **rc=0**，001/hmon、002/smon、002/umon 三条均 PASS。
- **独立注入**（改回 55，非用 engineer 结果）：磁盘行确为 55、md5 `f0e8875…`→`255fef4…`（`git diff --name-only` 因注入值=HEAD 而不显示该文件，已按 md5+磁盘行双判）⇒ **rc=1**，报 `[FAIL] arch-pmem-001/hmon: 期望 48 槽 ≠ 55`。
- **cp 还原**：md5 回 `f0e8875…`（与备份相等）⇒ **rc=0** 回绿。
- 门控：`make check-knowledge-refs` **rc=0**（PASS，0 具体 `.work/**` 引用）；`make check-tests-index` **rc=0**（PASS，503 条）。
- 证据 `run.sh`（运行期证据目录内）重跑 **rc=0，25 项全 PASS**，自带改前/注入/还原/回绿真实 rc 与门控输出；D2/D3 用 md5 差异+磁盘行内容防空注入，断言有可达 FAIL 路径。

**约束核验**
- 改动范围：`git diff` 仅 `check_pmem_rtl.py` **1 行**（`SLOTS["arch-pmem-001"]` 55→48），`arch-pmem-002` 仍 10；`git status -uall` 仅该文件 + 本任务书。未动 RTL/`spec/`/契约/`pmem_oracle.py`/`pmem_dma.S`。
- 完成区 5 个非空行（≤30）；任务书全文无 `.work/`、`/tmp/`、家目录、宿主绝对路径。
- 未提交 git；证据落运行期证据目录。

**发现**：F1（文档级，不阻断）`tests/arch.yaml:405` 注释仍写「55 槽」应为 48 —— 工程师已按范围主动披露并列入遗留，非判据（门控不查），建议随下件文档清理收口，由 architect 收尾处理。

**判决：Accepted** —— 验收命令在我自己的重跑下全部通过（rc=0/1/0、两门控 rc=0、证据 25 项 rc=0），三源独立派生 48 一致，注入可达 FAIL 且还原回绿，约束无违反。

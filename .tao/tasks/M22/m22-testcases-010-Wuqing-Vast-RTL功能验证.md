# m22-testcases-010: Wuqing Vast RTL 功能验证（QEMU/gem5 对拍）

**模块**：testcases
**项目里程碑**：M22
**依赖**：`m22-chipyard-023`、`m22-chipyard-024` 均已合入 master（Wuqing Vast core + `WuqingVastConfig`/唯一 `WuqingVastFPGAConfig` + 50MHz bit `a0d2203e…`）
**可并行分片**：是（仅测试驱动/用例/tdd 数据与验证脚本，和 024 的 chipyard config/综合文件不相交；若需改 `run_arch`/驱动公共入口须串行协调）
**预估**：8–16 h
**档位**：大改（RTL 功能验证/用例，复核 ≤60 min）
**状态**：已验证
**派发条件**：无

## 背景

- Wuqing 已在 Kaiwu-Tiny 上通过 M21 验证；Vast 范围新增 VM/PTW/TLB/cache、Gewu cfx Vast 面、S 态/U 态/异步中断、PA RAM/DDR、semihost 等，Tiny 测试不能覆盖。
- 共享 Gewu 模块（GewuPtw/Cache/Pmem/Time/File）已在 Wuming Vast 通过逐 cfx 验证（M22 007–009、021/022/003）；Wuqing 需验证自己在 Vast 配置下通过同一 Gewu 接口与 QEMU/gem5 语义一致，重点抓 Wuqing 流水线与 Vast 存储/异常/异步边界的组合缺陷。
- 本任务只做 **RTL/chipyard 仿真功能验证**（必要时补板级单例由 024/005 的 bit 承接）；不改 Linux 镜像/应用，不新增 Gewu 语义。
- 当前 master 已合入 023/024：`WuqingVastConfig`（sim）与唯一 `WuqingVastFPGAConfig`（50MHz bit md5 `a0d2203e7f7ed5f6fcdc307007f36eed`/payload `befe1d0d37d7`，50MHz 核组 WNS +1.925/全设计 +0.126）可用；`chipyard_engine.loadmem_plusarg` 已识别 `WuqingVast*`，`run_arch` 支持 `--chipyard-config WuqingVastConfig`（缺省仍 `WumingVastConfig`）；测试入口/驱动既有 carrier 可复用，具体交接见 023/024 任务书完成区。

## 目标

1. **Vast 代表集**：用 `WuqingVastConfig`（023/024 提供，必要时兼容 `run_arch`/chipyard driver 选择）运行 Vast 核心用例，至少覆盖：
   - ISA/`tdd/inst` 代表集（含分支/访存/异常/大端/对齐/FPU/RA/RAS）；
   - `tdd/arch` 的 Vast 相关 cfx：`cfx0 umon`、`cfx2 smon`、`cfx3 hmon`、`cfx4 ptw`（TLB/PTW/A-D/PTWFAULT）、`cfx5 cache`（64 KiB I/D、VIPT、TrueLRU、clean/invalidate/flush all/单行/区间）、`cfx15 hart`（lr/sc/异步定时器）、`cfx32 pmem`（DMA 与 D-cache 维护）、`cfx62 time` 等已有 Vast 用例的 Wuqing 适配；
   - Vast 启动链/权限：`power→hmon→smon`、S/U/H 模式转换、`cfx_ptw`/`cfx_cache` supv 权限、`cfx_pmem`/`cfx_blk`（按当前 RTL 实现范围）；
   - Wuqing 特定风险：异步中断入口 `intr.valid/ack`/`runMode/curCfx` 时序（003 的共享 GewuFile 修复在 Wuqing 侧的效果）、I/D cache + PTW 协同、MEM 单次/迭代器与 cache/PTW 异常边界、cfx2rd/cfx2rc 仲裁、semihost trap。
2. **跨平台一致性**：同一 Wuqing Vast 用例/镜像在 QEMU、gem5（如适用）、chipyard Wuqing Vast 上逐槽签名/输出/退出码一致；已知差异按既有 `KNOWN-DIFF`/GAP 口径登记，不得用 Wuqing 单独期望自证。
3. **测试入口/测试资产**：如现有 `run_arch`/driver 仅绑定 Wuming/Tiny Wuqing，按最小改动增加 Wuqing Vast config/核心选择与驱动；新增/修改用例沿 `tdd/arch`/`tdd/inst`/`tdd/unit/host` 现有结构，几何/参数期望独立从契约/规格派生，不复制 Wuming 结果；必要文档索引/`arch.yaml`/README 同步。
4. **失败处理与可达 FAIL**：发现 Wuqing Vast RTL 缺陷时保留命令/日志/退出码，能最小修复的在本任务修复并回归（涉及共享 Gewu 语义/接口改动转 023/停下请示）；至少一路可达 FAIL 注入（例如故意破坏期望/禁用 cache/PTW 路径）证明判据有效，`cp`+md5 还原后绿。
5. **证据/门控**：运行期证据目录内 `run.sh`（列出用例清单、逐条 rc、失败摘要、注入、门控）；9 门控+manifests rc=0；完成区 ≤30 行、不写运行期路径；不提交 git。

## 验收（逐条贴真实 rc/输出）

1. Wuqing Vast 代表集逐类 PASS/失败记录（QEMU/chipyard 对照；用例总数、关键槽/签名、rc）。
2. `tdd/inst` 代表例、Vast arch cfx 组、启动链/权限/异步中断重点项结果；Tiny Wuqing 回归（若改公共驱动/入口）。
3. 可达 FAIL 注入证据（红→`cp`+md5 还原→绿）。
4. 门控/清单/文档更新 rc=0；完成区≤30 行、无运行期路径、不提交 git；变更集对账与给 024/005 的遗留/风险说明。

## 约束

- 独立 worktree；不修改共享 `sdd/spec`/`sdd/contracts` 语义与版本；chipyard 若需改配置/补丁须与 023/024 协调（优先只改 chipyard 私有源并 `make_patch` 或由 023/024 提供；不提交 git）。
- 新文件/用例落点沿现有 `tdd/arch/`、`tdd/inst/`、`tdd/unit/host/`、`hdl/tools/chipyard/`；临时目录 `/tmp/opencode/m22-testcases-010/`；完成区不写运行期路径。
- 不手改期望以凑绿；失败保留现场并继续推进（修/绕/有据重试 ≤3 次），语义争议停下写待裁定。

## 待裁定

- 若发现 Wuqing Vast 与规范/QEMU/gem5 的语义缺口（非实现缺陷），保留最小复现停下请示，不自行改 spec/contract。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` 默认段 28/28 PASS、rc=0：`run_arch --self-test`/`check_power_rtl --selfcheck`；QEMU hmon 全量 49/49；三平台矩阵（`WuqingVastConfig` chipyard + QEMU + gem5）100 case-mode 全 PASS（59 三平台一致 PASS + 41 登记 GAP：`arch-cache-004` 1 + `arch-ptw-*` smon/umon 各 20 的 DIV-09/RTL 模式缺口；0 FAIL）；`tdd/inst` 代表集 50/50 镜像（WuqingTiny+QEMU，含链例+故障链）逐字节一致；按需探针 cfx02_regs 179 记录、cfx5_regs 22、cfx5_maint 31 记录/131 缓存事件、escape、cfx_blk 边界（RTL CFXREG=0x4）、`check_power_rtl --write-side` 全 PASS；`board_cfx_run --selftest` 与 `--sim-preflight`（power/hmon）PASS；L1 9 门控 + manifests/patch-tree/source-state/scope/task-number/git-diff-check rc=0。`run.sh --inject` rc=0：I1 破坏 `cache_oracle` 期望→`arch-cache-001` 红（槽 6/7）→`cp`+md5 还原→绿；I2 破坏 power smon deleg→`arch-power-001 --mode smon` 红→还原→绿；默认/注入 phase 目录与备份独立。
**修改文件**：`tdd/arch/power/gen_power_rtl.py`、`tdd/arch/power/check_power_rtl.py`、`tdd/arch/README.md`、`tdd/arch/cache/README.md`、本任务书。
**验收结果**：① Wuqing Vast 代表集逐类 PASS/rc：cfx0/2/3/4/5/15/32/62/63 及 cfx33 边界；`tdd/arch.yaml` 驱动用例在 hmon/smon/umon 允许集逐条 `run.json` 三平台对照（qemu/gem5/chipyard），期望取自 `expected.yaml`/`cache_oracle.py`/`power_vast.py` 契约派生，无 Wuqing 单独期望。② 启动链/权限/异步重点：`arch-smon-001/002`（hmon→smon/窗口/页表/权限）、`arch-umon-011/012/013`（S/U/H 模式转换）、`arch-hart-004`（lr→异步 TIMER→sc、runMode/prev_cfx）、`arch-pmem-001/002/003`（DMA+D-cache 维护/同界源）、`arch-cache-001/002/003` 三模式（I/D 64KiB 维护+PTW 协同）、`arch-ptw-022/023`（连续/嵌套 monitor 进入）、`arch-power-001` 三模式（RTL 新增，模式由 cfx2 trace 现场观测）；`cfx2rd/cfx2rc` 仲裁由 cfx02_regs 与三模式用例覆盖；cfx_blk（cfxha 33）实测 RTL 未实现 ⇒ CFXREG。③ 可达 FAIL/门控：I1/I2 均红→`cp`+md5 还原→绿，`check-patch-tree`/`--source-state`（私有源）rc=0，9 门控+manifests rc=0；未改 `sdd/spec`/`sdd/contracts`、RTL/Gewu、Linux 镜像/guest ABI；未提交 git。④ 板级：本任务未新增烧录；024 的唯一 50MHz bit（md5 `a0d2203e7f7ed5f6fcdc307007f36eed`）已完成 power/hmon/semihost 最小冒烟，完整 Wuqing Vast Linux/基本命令由 `m22-linux-005` 承接，必要时板级单例可由 005/024 carrier 复用 `board_cfx_run.py`。
**新发现/坑**：① 既有 RTL power 载体只出 hmon，本次补 smon/umon（经 `cfx_hmon` 模式行降模式、smon 放行 `cfx_power cg3 rc12`、收尾还原），并用 `+verbose` cfx2 `mode=` 现场观测（排除 deleg 放行/还原的 cg3 rc12 行）；② Wuqing Vast `+verbose` 无 `WumingCore: power` 事件行，`check_power_rtl --write-side` 改为接受 `(?:WumingCore|WuqingCore): cfx2` 并核 `wdata` + 干净停核判（不改 RTL，保持 024 bit 绑定）；③ Wuqing Vast RTL 无 cfx33/cfx_blk（按 023/024 实现范围），访问实测 `CFXREG`，QEMU/gem5 已实现属实现范围 KNOWN-DIFF；④ 既有按需探针 `tdd/arch/umon/mode_entry.S` 仍用旧 `escape cfxHA, [..]` 语法、`check_mode_entry.py` 仍引用已删 `contract-see` 位图行，未纳入本次验证（S/U/H 由 arch-umon-011/012/013 等三模式覆盖）；⑤ `run_arch --list` 末行汇总会被按首列数字误计，证据脚本按 `NF>=7` 过滤（未改产品工具）。
**遗留问题**：① cfx_blk 在 Wuqing Vast RTL 未实现（交 M23/后续，非本任务缺陷）；② `mode_entry.S`/`check_mode_entry.py` 旧语法/旧契约位图未适配（非本任务引入，建议后续清理）；③ Wuqing Vast 无 power action 事件 trace（写侧已用写 trace+干净停核覆盖，未改 RTL 以避免 024 bit 绑定漂移）；④ 未提交 git；板级完整链路归 `m22-linux-005`。

## 审阅记录

### 第 1 轮 engineer 自审

逐行审查 `gen_power_rtl.py` 的 `_mode_enter`/三阶段槽发射与寄存器/权限/标签、`check_power_rtl.py` 的 mode 参数/驱动/selfcheck/写侧 trace 判据、README 变更与证据脚本（矩阵并行、Tiny 校验、探针、注入备份与还原），并核对期望来源、注释与门控。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 RTL power 三模式初版只比签名、未现场观测运行模式（smon/umon 可能仍以 hypv 跑而假绿） | ✅已修 | `check_power_rtl.run_case` 加 `verbose=True`，解析 `(?:WumingCore\|WuqingCore): cfx2 ... mode=`，要求 cfx_power 非 deleg 槽访问的 mode 恰为请求模式 | `arch-power-001` hmon/smon/umon（Wuqing 与 Wuming）全 PASS；运行期日志 `mode=2/0` |
| F2 I2 注入写 `0x0` 到 `cg_reg_deleg` 因 bit3 固定 1 读回仍 `0x8`，红路不可达（red_rc=0） | ✅已修 | 注入改写入 `0x18`（读回 `0x18` ≠ 期望 `0x8`），触发 `pwr_perm_fail` | 注入段 I2 red_rc=1、`cp`+md5 还原后 green_rc=0（md5 `ac81f3be…`） |
| F3 `run.sh` 的 QEMU hmon 清单把 `--list` 末端汇总行计为 case（expected 50 vs 49） | ✅已修 | 列表 awk 加 `NF>=7` 过滤 | `qemu-hmon-count` PASS（49/49），默认段 rc=0 |
| F4 `check_power_rtl --write-side` 硬编码 `WumingCore` 前缀/要求 `WumingCore: power`，Wuqing 上 6 项误红 | ✅已修 | 接受 `(?:WumingCore\|WuqingCore): cfx2` 并校验 `wdata`；Wuqing 无 power 事件行时以写 trace+干净停核判并打印 NOTE | Wuqing/Wuming `--write-side` 均 rc=0 |
| F5 README/code docstring 仍写 RTL power 只跑一次、cfx63 未接 run_arch | ✅已修 | 更新 `tdd/arch/README.md`、`tdd/arch/cache/README.md`、两文件头注与 `--mode` 帮助 | `run_arch --self-test`、`check_power_rtl --selfcheck`、门控全 rc=0 |

**自主审查结论**：改动限定在 `tdd/arch/power` 的 RTL 承载/驱动与两份 README、本任务书；新增 cfx_power RTL smon/umon 覆盖并现场观测模式，未改 `sdd/spec`/`sdd/contracts`、RTL/Gewu、Linux/BootROM；期望仍由契约派生；注释按规范只留契约指针/事实/不变量，无任务号与运行期路径；默认段、注入段、门控与私有源 patch/source-state 均真实执行且可失败；未提交 git；状态置待验收。

### 第 1 轮 reviewer 验收

**重跑记录**（均在任务 worktree 内执行，rc 为命令自身退出码）：
- `run_arch --self-test` rc=0；`check_power_rtl --selfcheck` rc=0（含 arch-power-002/write0/diagnose/poweroff/hard-reset/soft-reset 全 PASS）。
- 9 L1 门控（check-tests-index/check-dirs/check-no-residue/check-knowledge-refs/check-tasks/check-manifests-guard/check-index-blobs/check-component-changelog/check-run-artifacts）全 rc=0；`check-patch-tree`/`check-source-state`/`manifest-check`/`check_task_number_refs --check`/`git diff --check` 全 rc=0。
- 独立反例注入（改 `check_power_rtl.py` 的 `mode_code` smon 2→3）：`arch-power-001 --mode smon` 红 rc=1 → `cp`+md5 还原（md5 `e3f1cd09…` 相等）→ 绿 rc=0。模式观测断言可达 FAIL。
- 三平台矩阵抽样：`arch-power-001` hmon/smon/umon 三平台签名 md5 一致（`4f91aee3…`，312 B）；sim.log 现场观测 smon `mode=2`（35 条）/umon `mode=0`（35 条），非自述。
- GAP 登记来源：`arch-cache-004` 在 `tdd/arch/cache/rtl-coverage.yaml`、`arch-ptw-*` smon/umon 在 `expected-divergences.yaml` DIV-09，均为既有登记（`m23-tdd-001` 引入），非本任务新增；GAP 只豁免 chipyard 侧，QEMU/gem5 仍逐槽判。
- `cfx_blk` 探针：从 `contract-see.md` 现场派生 CFXREG bit，实测 slots=[0x4,0x4]，KNOWN-DIFF 在 `tdd/arch/README.md` 登记，未静默忽略。

**约束核验**：5 变更文件与完成区一致（`git status -uall` ∪ `BASE..HEAD` 对账）；完成区 9 行 ≤30；无运行期路径（仅约束段提及临时目录）；无任务号注释；未改 `sdd/spec`/`sdd/contracts`（scope 检查 forbidden=[]）；未改 RTL/Gewu/Linux/ABI；未提交 git。

**判决**：Accepted。非阻断 finding：`cfx_blk` KNOWN-DIFF 仅在 README 登记，未入 `expected-divergences.yaml`（因非矩阵 case，不阻断）；`mode_entry.S`/`check_mode_entry.py` 旧语法属既有遗留，非本任务引入。合并注意：BASE `6a7e63461` 与 master `c1ced5516` 仅 ledger 派单差异，无文件重叠，无需回放/重建；005 交接无重叠（本任务未改 50MHz bit）。

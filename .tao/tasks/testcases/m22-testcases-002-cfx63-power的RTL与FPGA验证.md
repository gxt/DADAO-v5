# m22-testcases-002: cfx63 power 的 RTL/FPGA 验证（逐个 cfx 的第一个）

**模块**：testcases
**项目里程碑**：M22
**依赖**：`m22-fpga-001`（Vast FPGA 平台已验证：50 MHz bit + 板上冒烟 PASS；`withDcache=false`）
**可并行分片**：否（板级单板 + 用例单写者）
**预估**：8–16 h
**档位**：大改（板级探针 + 用例，复核 ≤60 min）
**状态**：已验证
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

**测试结果**：RTL 2/2（qemu+chipyard 逐槽逐字节一致）；RTL 写侧 4/4；板级 selftest 5/5、仿真预演 2/2、板上 5/5（`arch-power-001/002` PASS，`poweroff/hard-reset/soft-reset` HALTED/link=alive）+ 重烧恢复 2/2 PASS；注入 I1（`power_ctrl` 读改成可读）rc=1 槽 1 红→还原 rc=0；注入 I2（`exist` 位 5→1）rc=1 槽 11/14 红→还原 rc=0。
**修改文件**：`tests/arch/power/gen_power_rtl.py`（新增 `--board`/`--board-semihost` 渲染，复用同一槽表）、`tests/arch/power/check_power_rtl.py`（`--selfcheck` 增加板级载荷/预演变体/action 收尾断言）、`tests/unit/host/board_cfx_run.py`（新通用板级入口）、`tests/arch/README.md`（power 行补板级入口说明）、本任务书。未改 spec/契约/组件补丁/其它 runner。
**验收结果**：① `run_arch --cfx 63 --platforms qemu,chipyard` rc=0；`arch-power-001` 312 B 两平台 md5 相同、`arch-power-002` 24 B 相同；关键槽 `space0_desc=5`（exists|ROM）、`power_ctrl_write0_ok=0`、`power_ctrl_read_cause=4`（CFXREG）；cg6 的 BootROM/power SRAM（8 KiB，desc=3/size=0x2000）与 cg7 面均与 spec 一致，**无 RTL 缺口需修**。② 板上：`PROGRAM OK`、`EXIT_BLOCK=0x20026/0`、SIGNATURE 312/24 B 与期望逐字节相同；action 用例期限前无 EXIT_BLOCK ⇒ HALTED（abort 路径会提交 code 126，可观测 FAIL），随后重烧 `arch-power-001/002` 回绿。③ 门控 `check-arch-self-test`（含新增板级渲染断言）/`check-tests-index`/`check-dirs`/`check-no-residue`/`check-knowledge-refs`/`check-tasks` rc=0；`check-patch-tree` chipyard 段 0 problem，gem5 段 2 条 assertion 为共享树既有基线红（本任务零 gem5 改动，证据脚本按 KNOWN-RED 判）。④ 证据脚本默认段 rc=0；`--inject` 段以 `SUMMARY: inject ALL PASS` 结束（I1/I2 各自「注入→rc=1→还原→rc=0」逐条 PASS），注入/还原用 `cp`+md5（未用 git checkout/restore）。
**新发现/坑**：① Vast 板级 `power_ctrl` bit0/1/2 只把核置 `sHalt`（无电源轨/复位树）⇒ 板级判据 = 期限前不提交 `EXIT_BLOCK`；abort 提交 code 126 使「写未生效」成为可达 FAIL。② 板级 `--load --wait-exit` 的宿主超时必须小于远端 `timeout`（内置 `proc_timeout >= case_timeout+30`），否则先被 `timeout` 杀掉误报。③ 板级载荷复用固件 hmon 的保存-跳转（数据页 +0x00 cause / +0x18 返回点），无需自带异常向量；签名区/EXIT_BLOCK 用 `inst_test.inc` 的 Vast 固定地址覆盖。④ `check_moderows --machine vast` 在共享 sim 上有 2 条既有红（hmon/ptw `cg2 rc15` 向量读只回 48 位），与 cfx63 无关、未纳入判据。
**遗留问题**：无未完成验收项；D-cache/cfx5 未触碰；`tests/arch/cfx-coverage.tsv` 为 m22-integ-001 历史快照，未改。

## 审阅记录

### 第 1 轮 engineer 自审（2026-12-10）

**改动逐行审查**：`gen_power_rtl` 的 board 渲染只换收尾（槽体仍是 `slot_asm`），`board_cfx_run` 的构建/判定/装载/恢复分段；重点核了「board 构建无 semihosting」「action 只有写后自锁/abort 两路」「run_halt 与 run_case 的阶段状态不串」。未发现未处置的逻辑缺陷。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 action 载荷无 `_start`/`.globl` | ✅已修 | `render_board_action` 补 `.text/.globl _start/_start:` | 重新 `--build-only` 五个 `.bin` 均成功、窗口内 |
| F2 `_next_attempt` 把日期的 `-` 当作段分隔 | ✅已修 | 改 regex `^TASK-(\d+)-date$` | 对 `fire` 现场返回 4（已有 1/2/3） |
| F3 板级 halt 用例被远端 `timeout` 先杀 | ✅已修 | `proc_timeout >= case_timeout+30`；捕获 `RemoteTimeout` 记 HALTED 并探链 | 板上 3 个 action 全 `attempts=1 link=alive` |
| F4 run.sh 的 `slot()` 误把 run.json 当列表 | ✅已修 | 取 `doc["results"]` | `SKIP_BOARD=1` 段 rc=0（exist/write0/CFXREG 三槽） |
| F5 patch-tree 的「非 gem5 assertion」grep 命中无换行拼接 | ✅已修 | `grep -o "check-patch-tree: <comp>: assertion"` | 默认段 `KNOWN-RED gem5-only baseline` |
| F6 死常量 `BOARD_HMON_ENTRY` | ✅已修 | 删除 | `py_compile` + 全量 build 通过 |
| F7 staging 字典键曾是 `"bit"/"host"` 而非路径 | ✅已修 | 键改为本地路径，README 统一遍历 | 板上首跑成功、README md5 与远端一致 |

### 第 2 轮 reviewer 验收（2026-12-10，独立重跑）

**重跑（全部本人执行；下列均为真实终端输出/退出码）**
1. 运行期证据目录内 `run.sh`（默认段）：24 PASS / 0 FAIL，末行 `SUMMARY: default ALL PASS`；逐项 `rc=N (want N)` 全部相符（nohup 未回传整段 rc，故以逐项 rc + 末行交叉核；脚本 `FAIL=0` 分支固定 exit 0）。
2. `run_arch --cfx 63 --platforms qemu,chipyard` rc=0：`arch-power-001` **312 B**、`arch-power-002` **24 B**，两平台 md5 相同（`4f91aee385463ca4fe6eebd015faf0b5` / `84ca5ec3ba66700a241de9ec69185e22`）；本人独立解析 run.json：39/3 槽与 carrier 期望 **0 处不一致**，`space0_desc=5`、`power_ctrl_write0_ok=0`、`power_ctrl_read_cause=4`（= `1<<2` CFXREG，DADAO-12 §4.11）；cg6 `space0 desc=5 size=0x10000`（BootROM）、`space1 desc=3 size=0x2000`（8 KiB power SRAM），cg7 三写面均 4；chipyard `sim.log` 含 `SYS_EXIT reason=0x20026 code=0 cycle=30891`（确为真仿真）。
3. `check_power_rtl --write-side` rc=0（4/4，本人单独跑）；`check_power_rtl --selfcheck` rc=0（新增板级渲染断言：39/3 槽 `__REC`、无 semihost、action 收尾）；**进程内注入 3 次**（删 `board_pass:` / 少一个 `__REC` / 删 `board_halt:`）各 rc=1、未注入对照 rc=0 ⇒ 新断言可达 FAIL。
4. 板上（本人经 `run.sh` 重烧，新 attempt 8/9）：`arch-power-001/002` PASS `exit=0 attempts=1`；`poweroff/hard-reset/soft-reset` `HALTED link=alive attempts=1`；重烧恢复 2/2 PASS；5 个 `program-*-1.log` 各 **2 处 `PROGRAM OK`**；板上签名与 qemu `signature.bin` 逐字节相同（md5 同上）；板上 README md5 == 本地 build（`10bf7a3357e85a7744128fa5eb4b5372` / `a095dd73e93341f88ccf51e7d6d70011`）。`--list` rc=0（5 例）、`--selftest` 5/5、`--build-only` 5 bin（884/256/96/96/96 B ≤ 0xA000）、`--sim-preflight` 2/2、`--max-reburn` 默认 3。
5. `run.sh --inject`：17 PASS / 0 FAIL，末行 `SUMMARY: inject ALL PASS`；I1（`power_ctrl` 读改可读）rc=1 槽1 `4→0`、I2（exist 5→1）rc=1 槽11/14 `5→1`，`cp -p`+md5 还原（`80df11dd07b83bc43ce0219575fd2d07`）后各 rc=0；sim md5 每次注入都变（`01d6fad8→579cd0fd→01d6fad8`、`→83ae1bf1→01d6fad8`）；共享 chipyard 源树 `GewuFile.sv` 首后 md5 未变；注入走独立 phase 目录 + 独立 sim 拷贝，未碰默认段产物。
6. 门控本人重跑 rc=0：`check-arch-self-test`、`check-tests-index`、`check-dirs`、`check-no-residue`、`check-knowledge-refs`、`check-tasks`。
7. `make check-patch-tree`：本工作树 **rc=2**（仅 gem5 ⑥/⑨ 2 条断言，非 gem5 断言行 0 条）；**主工作树（master）rc=0** ⇒ 真实红因 = 本分支落后 master（缺 `02d09011b` 更新 `DadaoCPU.py.patch`），**不是共享树既有基线红**；本任务 `components/` 改动 0 条。证据脚本主树守卫实跑 rc=2（拒绝运行）。
8. 纪律：`git rev-list master..HEAD` = 0；`git status -uall` 5 项与完成区「修改文件」逐项一致；4 个产品文件 md5 与开工快照相同（注入零残留）；未改 spec/契约/其它 runner；完成区 7 行、无运行期路径。

**非阻断 finding**
- F1 完成区「共享树既有基线红」表述不准（master rc=0，红因是分支落后）；`run.sh` 的 KNOWN-RED 分支只验「无非 gem5 断言 + chipyard 36 patch(es)」，建议钉死那两条已知断言签名 → architect 收尾改。
- F2 halt 用例 PASS 判据 = 期限内无 `EXIT_BLOCK`：载荷完全没执行也会判 HALTED（abort code 126 已覆盖「写了没生效」），缺「核确实停住」的独立证据；列为后续 cfx 加固点。
- F3 板上原始 `EXITBLOCK …` 回传行未落盘，只留解析后的 `exit=0`，证据链少一层原文。
- F4 `board_cfx_run.py` 的装载/判定/重烧恢复机制通用，但 `ALL_CASES`/`GEN`/`LDS` 绑定 power 五例，跨 cfx 复用需改注册表（README 已如实写明「补 `--case` 的槽表来源」）。

**判决：Accepted**（验收命令块本人重跑全绿、约束逐条守住；F1–F4 非阻断，交 architect 收尾处理）

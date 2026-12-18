# m24-fpga-002: Wuqing 候选 200 MHz bit 上板测试

**模块**：fpga
**项目里程碑**：M24
**依赖**：`m24-fpga-001`
**可并行分片**：否（占用 Genesys2 板 + Board 锁）
**预估**：1–2 h
**档位**：HDL/长跑（复核 ≤90 min）
**状态**：已验证
**执行环境**：主控机 + 烧录机 `fire`（远程 JTAG 烧录；不执行物理上下电/复位）

## 背景

用户 2026-12-18 要求「上板测试一下」：测试 `m24-fpga-001` 重跑得到的 Wuqing Vast 50 MHz 候选 bit（8,994,788 B，md5 `25f259b00939bd7d10b52095ff9b7586`，payload `1a60716d5837`；基于含 `m24-chipyard-003/004` 的 stacked RTL）。该 bit 时序报告全设计/200 MHz `clk_pll_i` +0.028/0 failing、50 MHz 核组 +0.294/0 failing；原 `m22-linux-005` 交付 bit（`de5bffeafec4608bb76693b4bf80e262`）的 pin 未变。本次只做**上板冒烟验证**，不替换交付 pin/任务书 pin，不改 RTL/代码（除本任务书）；若需替换 pin/新 bit 交付另报用户裁定。

## 目标 / 范围

1. 使用 `m24-fpga-001` 运行期证据目录内的候选 bit（md5 `25f259b0…`）与既有 Linux 镜像/initramfs（`vmlinux` md5 `61f85ccc…`、`initramfs.cpio` md5 `77b655f6…`；`board_linux_run` 预检已 PASS）、`dadao_tsi_host`、`program.tcl`、`linux_cmd_suite.txt`；按 `Process-07 §5d` 最小载荷落到烧录机 `~/fpga/<任务名>-<attempt>-<日期>/`（不覆盖旧目录，README 记 bit/脚本 md5），只经 `fire` 远程 JTAG 烧录（`max-reburn ≤3`；**不做物理上下电/拔插/复位**；若硬件异常需用户操作则记录并停）。
2. 板上测试：
   - Linux 固定脚本套件：`board_linux_run.py --mode script --core wuqing`（显式 `--bit <候选bit>`、`--expect-bit-md5 25f259…`、`--remote fire`、独立工作/输出目录）应全 PASS（含到 `/init → busybox sh`、固定命令、semihost console、退出码）；
   - CFX 基本用例：`board_cfx_run.py --case arch-power-001,arch-hmon-001`（候选 bit、`--remote fire`、`--task m24-fpga-002`）应全 PASS；如时间/板锁允许加 `arch-time-001`（cfx_time 核 cycle 口径）抽验；
   - 记录本机与烧录机 bit md5 一致、`PROGRAM OK` 日志、板端 tty/退出码、原始 JSON/日志；若失败捕获现象，允许自动重烧 ≤3 次，超限停并报主会话。
3. 证据与门控：运行期证据目录 `m24-fpga-002/` 保存板级日志/JSON/remote md5/PROGRAM 日志摘要与 `run.sh`（默认段校验 bit/镜像 md5、本机/板端 md5 一致、Linux 套件 PASS、CFX PASS、PROGRAM OK、主工作树拒绝 rc=2、变更集=未提交∪`$BASE..HEAD`=本任务书；注入段造 `bit md5` 或套件结果不一致 ⇒ 校验红，`cp`+md5 还原回绿，独立 phase）；门控 `check-knowledge-refs`、`check-dirs`、`check-manifests-guard`、`check_task_number_refs --check`、`check_milestone_residue --check`、`check_run_artifacts.py` rc=0。
4. **不改** `board_linux_run.py` 的 `PROFILES["wuqing"]["bit_md5"]` pin、`m22-linux-005` 交付 bit 记录或其它任务书；本次结果作为用户裁定是否采用候选 bit 的依据。若需改 pin，另立任务并按用户确认。

## 验收标准

1. 候选 bit 上板 Linux 固定脚本套件 PASS + 至少 `arch-power-001`/`arch-hmon-001` CFX 板上 PASS（或如实记录失败与诊断，不伪报）；本机/板端 bit md5 一致、`PROGRAM OK` 有证据；烧录目录符合 §5d。
2. 未改交付 pin/RTL/其它文件；仅本任务书入库；运行期证据完整。
3. 证据脚本默认+注入 rc=0；门控 rc=0；完成区 ≤30 行、无具体 `.work/**`/宿主/烧录机绝对路径；`**状态**` 改 `待验收`；第 1 轮自审写入任务书。

## 约束

- 只改本任务书；不上电/拔插/物理复位；远程 JTAG 烧录自动上限 3 次；只占用 Board 锁、不改 longrace run2/节点/pin；不 commit/push；临时目录按 `AGENTS.md` §8。

## 完成区

**测试结果**：板级 2/2 阶段 PASS。Linux 固定脚本套件 PASS：20/20 case、guest 退出码 7、attempts=1、无 desync/问题/panic；CFX `arch-power-001` 与 `arch-hmon-001` PASS（各 attempts=1、exit=0）。本机与两板端目录 bit md5 同为 `25f259b00939bd7d10b52095ff9b7586`；两板端 `program-*.log` 均含 `PROGRAM OK: top_genesys2_vast_50mhz.bit -> xc7k325t_0` 且无 `PROGRAM ERROR`；README 记 bit/host/program.tcl/payload md5。
**修改文件**：仅本任务书；未改交付 pin（`board_linux_run.py` wuqing `bit_md5` 仍 `de5bffeafec4608bb76693b4bf80e262`、交付 bit 原件不变）、RTL/代码、其它任务书；两次板测均首烧成功、未触发重烧。
**验收结果**：运行期证据目录内 `run.sh` 默认段 rc=0、`--inject` rc=0（linux verdict/bit md5、cfx status、remote bit md5、binding bit md5 五路注入红→`cp`+md5 还原→绿，独立 phase，默认证据 md5 不变）；主工作树拒绝 rc=2、非 git 目录拒绝 rc=2；变更集（未提交 ∪ `$BASE..HEAD`）仅本任务书；门控 `check-knowledge-refs`/`check-dirs`/`check-manifests-guard`/`check-task-number-refs --check`/`check-milestone-residue --check`/`check_run_artifacts.py` 全 rc=0。板测原始日志/JSON/remote md5/PROGRAM 摘要留在运行期证据目录；烧录机新建 `m24-fpga-002-linux-1-2026-12-18` 与 `m24-fpga-002-cfx-1-2026-12-18`（最小载荷+README，未覆盖旧目录），未做上下电/拔插/物理复位。
**新发现/坑**：含 m24-chipyard-003/004 的 stacked RTL 候选 bit 在实板 Linux 固定套件与 CFX 基本用例全绿，具备上板可用性；Vivado_Lab 在烧录机上仍先 SKIP 幽灵目标 `200300B18E35`、选中 `200300B18E35B`；Linux 加载写 DDR 935.44 s、墙钟 1783.77 s；板测占用 Board 锁期间未接触 longrace/节点。
**遗留问题**：未做可选 `arch-time-001` 抽验；交付 pin 是否切换为候选 bit 待用户裁定（候选 bit 已上板验证，交付不变）；其余无。

## 审阅记录

### 第 1 轮 engineer 自审

逐行审查运行期证据脚本与任务书改动（无仓库源码/RTL/pin 改动）：

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 `check.py` 的 ROOT 由脚本路径 resolve 会经共享软链落到主工作树 | ✅已修 | 改为 env 优先、按 cwd `git rev-parse --show-toplevel` 派生 | `run.sh` 默认段与注入段 rc=0；从主工作树执行仍 rc=2 |
| F2 `run.sh` 的 `check-run-artifacts` 经 make 包装而非任务要求的直调脚本 | ✅已修 | 改为 gate 直调 `python3 tdd/tools/check_run_artifacts.py` | 门控 rc=0 |
| F3 默认段变更集断言要求改动集仅本任务书，完成区未写前会红 | ✅已修 | 先写完成区/审阅记录再执行默认段与注入段 | `changeset` 组 PASS（仅本任务书） |
| F4 非 git 目录拒绝自检的期望串写成 refusing（实际输出为 git `not a git repository`） | ✅已修 | `check.py` 改用实际拒绝串判 non-git 自检 | `gates/self-non-git` PASS；自检 rc=2 且无产物 |
| F5 `pin-bind` 注入按后缀命中 md5 行与 stat 行两处致断言崩 | ✅已修 | 改为仅匹配 32 位 md5 行（锚定 `BIT_REL`） | `--inject` rc=0：pin-bind 红→还原→绿 |

自审判决：finding 全修，无未修项；两阶段板测 JSON/日志/remote md5/PROGRAM OK 与完成区数值逐项对齐（attempts=1、guest_exit=7、20/20 case、CFX 2/2 PASS）；完成区无运行期/宿主/绝对路径、≤30 行；状态置 `待验收`。

### 第 1 轮 reviewer 验收

**重跑记录**（workdir=任务 worktree，全部真实输出）：

- `git rev-parse HEAD` → `c6a2cf6b30c9ea77fc1d5d80a2181d98441c5343`；`git status --short -uall` 空；`git diff --name-only 49ea56d7f..HEAD` 仅 `.tao/tasks/M24/m24-fpga-002-Wuqing候选bit上板测试.md`（1 文件）；`git diff --check` rc=0。
- `bash 运行期证据目录内的 run.sh` → `SUMMARY fail=0 inject=0`，rc=0；`evidence-check` 48 checks / 0 fails（pin 9、linux 14、cfx 6、remote 8、gates 8、changeset 3）。
- `bash 运行期证据目录内的 run.sh --inject` → 5 路注入（linux-verdict / linux-bitmd5 / cfx-status / remote-md5 / pin-bind）均 `red_rc=1 green_rc=0 changed=True result=PASS`，`default-evidence-untouched=True`，rc=0。
- 主工作树拒绝：`bash 运行期证据目录内的 run.sh`（workdir=主工作树）→ `run.sh: refusing to run in the main worktree (/mnt/tao/DADAO-v5)`，rc=2。
- 门控独立重跑：`make check-knowledge-refs` rc=0（0 具体 `.work/**` 引用）；`make check-dirs` rc=0；`make check-manifests-guard` rc=0；`python3 sdd/flow/check_task_number_refs.py --root . --check` rc=0（0 hits）；`python3 sdd/flow/check_milestone_residue.py --check` rc=0；`python3 tdd/tools/check_run_artifacts.py` rc=0。
- 本机 md5：候选 bit `25f259b00939bd7d10b52095ff9b7586`（8,994,788 B）、交付 bit `de5bffeafec4608bb76693b4bf80e262`、vmlinux `61f85ccc…`、initramfs `77b655f6…`、host `e88fa359…`、program.tcl `04c36d3c…` 全与 binding.txt 一致。
- `ssh fire` 只读抽核：两目录 bit md5 均 `25f259b0…`；README 记 bit/host/program.tcl/payload md5 全符；`program-*.log` 均含 `PROGRAM TARGET: …200300B18E35B -> xc7k325t_0` + `PROGRAM OK: top_genesys2_vast_50mhz.bit -> xc7k325t_0`、无 `PROGRAM ERROR`；目录仅最小载荷（bit/program.tcl/host/payload/README/program 日志/stdout，`.Xil` 空目录），无仓库/报告/日志大件。
- `board_linux_run.py` wuqing `bit_md5` pin 仍 `de5bffeafec4608bb76693b4bf80e262`；`m22-linux-005` 交付记录（`.tao/archive/M22/linux/m22-linux-005-…md`）未改。
- `linux-host.out` 20/20 case 逐条与 `tdd/unit/host/linux_cmd_suite.txt` 期望一致（echo/ls/cat/grep/mkdir/cp/mv/ls-tmp/rm/tmpfs/mount/df/ps/busybox-list/busybox-count=425/false/child-exit/cleanup/exit 7）；`linux-host.err` 无 panic/desync；`m24-fpga-002-linux-script.rc`=0、`m24-fpga-002-cfx.rc`=0。

**约束核验**：仅改本任务书 ✅；不上电/拔插/物理复位 ✅（远程 JTAG 烧录，attempts=1 未触发重烧）；远程烧录 ≤3 次 ✅（实际 1 次）；不改 longrace/节点/pin ✅；不 commit/push ✅；临时目录按 §8 ✅；完成区 ≤30 行 ✅（8 行）；审阅记录 ≤40 行 ✅；无具体 `.work/**`/宿主/烧录机绝对路径 ✅（仅模板 `~/fpga/<任务名>-<attempt>-<日期>/`）；状态 `待验收` ✅。

**判决**：**Accepted**。板级证据（Linux 20/20 + CFX 2/2 PASS、bit/镜像/host md5 绑定、PROGRAM OK、烧录目录最小载荷）与门控全绿，证据脚本默认+注入 rc=0，主工作树拒绝 rc=2，变更集仅本任务书，约束无违反。

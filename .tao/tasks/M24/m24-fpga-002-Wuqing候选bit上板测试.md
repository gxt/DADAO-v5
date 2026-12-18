# m24-fpga-002: Wuqing 候选 200 MHz bit 上板测试

**模块**：fpga
**项目里程碑**：M24
**依赖**：`m24-fpga-001`
**可并行分片**：否（占用 Genesys2 板 + Board 锁）
**预估**：1–2 h
**档位**：HDL/长跑（复核 ≤90 min）
**状态**：待开始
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

（待填写）

## 审阅记录

（待填写）

# m22-chipyard-020: 最终 50 MHz bit（master 全量 RTL）与板上冒烟

**模块**：chipyard
**项目里程碑**：M22
**依赖**：`m22-chipyard-007`（dma 64 位修复）、`m22-chipyard-019`（Gewu 重整后时序）均已合入 master
**可并行分片**：否（综合/板级单写者）
**预估**：8–16 h
**档位**：大改（综合 + 板上，复核 ≤90 min）
**状态**：已验证
**派发条件**：无

## 背景

- 019 的 50 MHz bit（`8d4fa419…`，payload `e7a67c38f2e2`）构建于 007 合入之前，**缺少 `dma_src/dst` 64 位修复**；007 的 bit（`e6f8e1f7…`）又缺少 016–018 的 Gewu 重整。
- 当前 master 已同时包含 015–019（Gewu 重整）与 007（pmem dma 64 位 + ddr 测试维护），**尚无一份绑定这棵最终 RTL 的 50 MHz bit**；008/009 复用 019 bit 只是过渡证据。
- 用户 2026-12-14 口径：**FPGA 板上测试通过即接受 50 MHz，不纠结 WNS**。

## 目标

1. 对当前 master RTL 做一次 50 MHz 综合/实现（`WumingVastFPGAConfig`，含 DDR/MIG；`--node server208`、`--route-dir RuntimeOptimized`），产出一份**最终 bit**；记录 WNS/TNS/资源/关键路径（50 MHz 核组 + 200 MHz 组）与 bit md5/payload。
2. 板上（`fire`，新 attempt，Board 锁）：跑最终 RTL bit 的代表集：cfx5 探针、cfx32 pmem（`arch-pmem-vast-001`）、cfx4 ptw、cfx62/15、`arch-ddr-001`（修好的 clean/invalidate 测试）；若 008/009 已合入则加 `arch-smon-001/002`、`arch-umon-vast-001` 及现有 9 例回归。通过即接受 50 MHz。
3. 记录最终拍数/行为是否有相对 019 的变化（预期仅 dma 64 位，功能不变）；更新 `docs/core-gewu-machine-state.md` / `docs/core-wuming-latency-and-fmax.md` 若需标注最终 bit 来源。
4. **可达 FAIL ≥1 路**：bit 与 RTL 不绑定（旧 bit/缺 007 或 019 修改）⇒ 证据检查红；换最终 bit 后绿。
5. 门控：9 门控 + manifests + `docs/check_gewu_rocket_structure.py` rc=0；不提交 git。

## 验收（逐条贴真实 rc/输出）

1. 综合/时序：EXIT/FLOW_OK、50 MHz 核组与全设计 WNS/TNS/资源、bit 大小/md5/payload。
2. 板上：新 bit、新 attempt；代表集逐项 PASS/失败现场；EXITBLOCK/签名。
3. 与 019/007 bit 的差异说明（为何需要最终 bit）；文档回填位置。
4. 可达 FAIL（bit/RTL 绑定）证据。
5. 门控 rc=0；完成区 ≤30 行；不写运行期路径。

## 约束

- 独立 worktree；chipyard 用 `tools/infra/private_source.sh chipyard m22-chipyard-020`；补丁只 `make_patch`（本任务不改 RTL 时可不改补丁）。
- 板级按 `sdd/process/Process-07`：烧录/JTAG 可远程自动，上下电/拔插/复位须用户确认；板锁走 `Board`。
- 不加实现轮次；不改 ISA/ABI/sdd 语义；不提交 git。
- 完成区不写运行期路径。

## 待裁定

- 无（板上通过即接受 50 MHz）。

## 完成区

**测试结果**：运行期证据目录内的 `run.sh` 默认段 **rc=0**（synth 23 / board 12 / bind 7 / docs 6 / 结构对账 1 + 9 门控全 PASS）；`run.sh --inject` **rc=0**（旧 019 bit 对 bind 检查 rc=1 红 4 项，新 bit 还原 rc=0，全量再 rc=0、checks=48）。板上 cfx5 探针 + registry 14 例（含 smon/umon）全 PASS。
**修改文件**：`docs/core-gewu-machine-state.md`、`docs/core-wuming-latency-and-fmax.md`、本任务书；未改 RTL/`sdd/spec`/`sdd/contracts`/`series`；未提交 git。
**验收结果**：① 综合/实现（`WumingVastFPGAConfig` 50 MHz，server208，32 线程，synth runtimeoptimized / place AltSpreadLogic_high / route RuntimeOptimized，一次实现，FLOW_OK，EXIT=0，6875 s）：全设计 WNS **+0.134 ns** / TNS 0 / 0 failing（386569 endpoints；最差在 200 MHz `clk_pll_i` 组 WNS +0.134 / TNS 0 / 0 failing / 29161 endpoints）；50 MHz 核组 `mmcm_clkout0` WNS **+0.694** / TNS 0 / 0 failing（356125 endpoints），Fmax 折算 51.80 MHz（10% 余量 47.09）；核组 worst `core/div/aAbs_reg[62]→core/memData_reg[47]` 18.833 ns（logic 3.941/route 14.892，46 级）；资源 LUT 139873 / FF 126734 / BRAM 257 / DSP 38；bit `top_genesys2_vast_50mhz.bit` 8,969,704 B，md5 `6b712c8cefaec365e9280b78adf00557`，payload `4ea8c5f16f3d`（manifest 374 项，md5 `4ea8c5f16f3d505d9c57e916d887e21e`）；DRC 144 checks、0 Error/0 Critical Warning；8-2913/2914/5743 命中 0。② 板上（同一最终 bit，md5 `6b712c8cefaec365e9280b78adf00557`；cfx5 attempt 1，registry 11 例 attempt 2，008/009 合入后 registry 14 例 attempt 3，板端 bit md5 均一致）：cfx5 **PASS** 176 B 签名全等合约 oracle（22 槽），EXITBLOCK 0x20026/0、attempts=1；registry attempt 3 **14/14 PASS**：`arch-power-001/002`、`arch-hmon-001/002`、`arch-time-001/002`（attempt 3 的 001 原始读数 `t0=0x33a6604 t1=0x33a8234 t2=0x33a823c cycle=0x33a8244 delta=0x1c30`）、`arch-hart-001/004`、`arch-ddr-001`（修好的 clean/invalidate 版 **PASS**）、`arch-ptw-vast-001`、`arch-pmem-vast-001`、`arch-smon-001`（签名 272 B）、`arch-smon-002`（签名 88 B）、`arch-umon-vast-001`（签名 144 B），各 attempts=1、EXITBLOCK `00000000000200260000000000000000`（0x20026/0）、PROGRAM OK。③ 差异/回填：相对 019 bit 的 RTL 差异只有 007 的 `GewuFile` `dma_src`/`dma_dst` 56→64 位存储修复与 `ddr_vast.S` 探针补 D-cache clean/invalidate（008/009 只加测试与 registry，无 RTL 变更），拍数与 ISA 功能不变；机器状态册新增 2.14 节、latency/Fmax 册 §6 加最终 bit 来源口径，2.14 更新为 smon/umon 已用本 bit 补跑 14/14 PASS。④ 可达 FAIL：旧 019 bit（md5 `8d4fa419832b7e6ab10a428236313ae7`）经 bind 检查 **rc=1**（记录 md5/板端 md5/registry 端 md5/与旧 bit 不同 4 项 FAIL），最终 bit **rc=0** 绿，还原全量 checks=48 PASS。⑤ 9 门控 + `check-manifests-guard` rc=0，`docs/check_gewu_rocket_structure.py` rc=0。
**新发现/坑**：① 综合在 server208 于 09:47:45 FLOW_OK 完成后，控制器重启使本地 build.sh 未及取回；已从保留节点目录取回 out/logs 并补记恢复说明与 EXIT=0（证据目录内 build 日志有记录）。② 本次全设计时序收敛（WNS +0.134，0 failing；019 为 −0.090/4 failing 全在 200 MHz），核组 +0.694；资源 LUT 139873（较 019 −2195）/ FF 126734 / BRAM 257 / DSP 38。③ cfx5 板上探针由当前 22 槽 `cfx5_regs.S` 加板级收尾（EXIT_BLOCK+自锁）生成，期望由 `check_cfx5_regs.py` 现场派生（176 B），不引用旧 14 槽探针。④ 008/009 合入 master 后用本 bit 补跑 registry 14 例全 PASS；证据 `check.py` 将 smon/umon 列为必需项（缺项/失败/签名长度不符即红），docs 回填同步更新。
**遗留问题**：无；未加实现轮次；未提交 git。

## 审阅记录

### 第 1 轮 engineer 自审（自主逐行）

| finding | 处置 | 改了什么 | 复验证据 |
| --- | --- | --- | --- |
| F1 check.py 读 summary 的 worst_path 写错层级导致 synth 首跑 1 FAIL | ✅已修 | 改取 `timing_routed.worst_path` | synth 23/23 PASS |
| F2 控制器重启致本地 build.sh 未收尾，build.EXIT 缺失 | ✅已处置 | 从保留节点目录取回 out/logs，补记恢复说明与 EXIT=0 | `run.sh` synth 段 PASS，报告与远端一致 |
| F3 019 的 cfx5 探针仅 14 槽，不覆盖当前 22 槽合约面 | ✅已修 | 由当前 `cfx5_regs.S` + 板级收尾生成 22 槽探针；期望现场派生 | 板上 cfx5 176 B PASS（attempts=1） |
| F4 019 记录 `arch-ddr-001` FAIL（探针缺 D-cache 维护） | ✅已验 | 用 master 已合入 007 的 `ddr_vast.S` 复跑 | `arch-ddr-001` PASS；board 11/11 PASS |
| F5 smon/umon 条件检查与 docs 最终 bit 回填缺位 | ✅已修 | board 组条件校验；docs 增 2.14 与 latency 交叉引用 | board 11/11、docs 5/5、结构对账 rc=0 |
| F6 完成区/审阅记录禁写运行期路径 | ✅已核 | 仅写「运行期证据目录」 | `make check-knowledge-refs` rc=0 |

**判决**：全部 finding 已修/已验；默认段与 `--inject` 均 rc=0，9 门控 + 结构对账 rc=0，状态置 `待验收`。

### 第 2 轮 engineer 自审（补跑 smon/umon 后）

| finding | 处置 | 改了什么 | 复验证据 |
| --- | --- | --- | --- |
| G1 008/009 合入后完成区「未合入/待补跑」过时 | ✅已修 | 用最终 bit 在 fire 新 attempt 3 跑 master registry 14 例（含 smon/umon），更新完成区 | 14/14 PASS（各 attempts=1、EXITBLOCK 0x20026/0、PROGRAM OK）；板端 bit md5 一致 |
| G2 check.py 的 smon/umon 原为条件检查且依赖旧工作树 registry | ✅已修 | 改为必需 14 例 + smon/umon 显式 PASS 与签名长度（272/88/144 B）检查 | board 12/12 PASS；缺项/失败即红 |
| G3 docs 2.14 仍写 smon/umon 待补跑 | ✅已修 | 改为 14/14 PASS；docs 组加校验禁止旧表述 | docs 6/6 PASS |
| G4 补跑后证据需重跑默认段与注入 | ✅已验 | 重跑 `run.sh` 与 `run.sh --inject` | 默认 rc=0、注入 rc=0、还原 checks=48 PASS；9 门控 rc=0 |

**判决**：G1–G4 已修/已验；默认段与 `--inject` 均 rc=0，9 门控 + 结构对账 rc=0，状态保持 `待验收`。

### 第 1 轮 reviewer 验收

**重跑（全部仓库根、任务 worktree 内亲跑，非采信完成区）**
- 运行期证据目录内 `run.sh` → **rc=0**，`SUMMARY: PASS`；synth 23/23、board 12/12、bind 7/7、docs 6/6、结构对账 rc=0、`GATE …: rc=0` ×9。
- 同目录 `run.sh --inject` → **rc=0**；旧 019 bit 对 bind **rc=1（4 FAIL）**，最终 bit rc=0，还原全量 `PASS failures=0 checks=48`。
- 主工作树执行 `run.sh` → `refusing to run in the main worktree`，**rc=2**。
- 独立反例注入（临时树改 payload 的 `GewuFile.sv` 1 字节 → `--group bind`）→ **rc=1**，`payload differs from current tree: gen-collateral/GewuFile.sv`；去注入后 rc=0；被测树 md5 复原 `2ac6b73b5e4a…`（=manifest），未碰真实源树。
- `make -s check-milestones-fresh` → rc=2，唯一 VIOLATION 属 **`m21-chipyard-051`**（台账未移「进行中」），本任务 A1/R1 通过。
- 任务树裸 `make check` 在 `check-patch-tree` 红：8 problem 全为 `dadao-wuqing` 断言⑥⑨（分支落后 master：m21-050/057 已改 wuqing 补丁）；主树 master 基线同门控 **rc=0（547 patches OK）**，任务私有源树下 rc=0。

**独立核验**
- 综合：`EXIT=0`、`FLOW_OK freq=50`、`write_bitstream done`；bit 8,969,704 B / md5 `6b712c8cefaec365e9280b78adf00557`；报告现场行 = 设计 0.134/0.000/0/386569、`mmcm_clkout0` 0.694/0/356125、`clk_pll_i` 0.134/0/29161，`All user specified timing constraints are met`；LUT 139873/FF 126734/BRAM 257/DSP 38；DRC Error 0/Critical 0；8-2913/2914/5743 命中 0。
- 绑定：payload 374 项逐文件 md5 与源树 gen-collateral + `hdl/board-genesys2` 一致（id `4ea8c5f16f3d`）；**019 与 020 的 payload manifest 只差 1 个文件** `GewuFile.sv`，019 为 `reg [55:0] dmaSrc/dmaDst`、020 为 `reg [63:0]`（007 修复）；007/019 均为分支祖先；master 分支点后的 hdl 变更仅 wuqing 补丁，该 payload 中 wuqing 文件 0 个。
- 板上：板端 attempt 3 目录 bit md5 现场 `6b712c8c…` 与记录一致、README 14 例+host+tcl md5 齐；`PROGRAM OK … -> xc7k325t_0`；14/14 PASS/exit 0/attempts 1/EXITBLOCK `00000000000200260000000000000000`；**14 例签名用 master 侧 oracle 独立重算全部 MATCH**（272/88/144 B 等）；cfx5 22 槽 176 B 用 master `check_cfx5_regs.py` 独立重算相等；`arch-time-001` 原始读数过 `time_oracle.check_time_value` 返回空（通过）；attempt 2 的 11 例全 PASS 且 `registry_bit_md5-11` 同一 bit。
- 文档：2.14 与 latency §6 的 WNS/资源/bit/payload/14/14 与 summary、`board.json` 逐项一致；完成区 8 行、审阅记录两轮 13/10 行；无运行期路径；变更集仅 docs 2 篇 + 本任务书，未动 RTL/`sdd/spec`/`sdd/contracts`/series，未提交。

**判决：Accepted** —— 快检查全量亲跑（rc 见上）；综合/板上属长跑证据，已做输入绑定（私有源树门控 0 problem、`--source-state` OK、payload 374 条、EXIT/FLOW_OK 原文、板端 md5 现场）+ 独立抽样复算（14 例签名 + cfx5 + time）+ 独立注入红→还原绿 + 日志核对；全量复跑交 `longrace`。
非阻断 finding：① `check-milestones-fresh` 红属 `m21-chipyard-051` 台账，主会话处置；② 任务树裸 `make check` 因分支落后 master 在 wuqing 补丁上红，合并后消失；③ bind 的 md5 断言依赖 summary 记录值，RTL 侧由 payload 逐文件对账兜底；④ 证据 `run_board.sh` 的 registry 腿写的是 `run` 工作目录（11 例 attempt 2），而完成区的 14 例 attempt 3 落在另一目录，脚本原样重跑不复现该布局（板端 `board.json`/raw/板目录三者自洽，故不阻断），建议把 attempt 3 的实际命令并入该脚本。
合并注意：master 已前进（wuqing 050/057 + 008/009），本分支未提交改动只有 docs 2 篇 + 本任务书，由主会话落 master，合并前先 rebase（`merge-base --is-ancestor master <分支>`）。

# m21-fpga-002: wuqing 50 MHz bit 重建 + 板上 275/fuzz

**模块**：fpga
**项目里程碑**：M21
**依赖**：`m21-chipyard-050`–`058`（Rocket 结构重整链 + MEM 长锥修复）、`m21-chipyard-061`（058 新暴露 `mem/state→EX/MDU→fpSlow` 长锥修复）、`m21-chipyard-060`（收尾断言/文档清理；合入后用最终 master）、`m21-chipyard-055`/`056`（新结构周期与 50 MHz 综合记录）、`m21-fpga-001`（板锁/装载链）、`m21-testcases-016`（fuzz board 腿）
**可并行分片**：否（单板 + 同一 bit）
**预估**：4–8 h（含一次 50 MHz P&R/bit + 板测批跑）
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地 + Genesys2 板

## 背景（2026-12-15 用户裁定改为 50 MHz）

原任务为“wuqing 100 MHz bit 重建 + 板上 275/fuzz”，门槛 canonical ≥ +0.5 ns；用户 2026-12-14 重定 M21 目标后，**2026-12-15 裁定 `m21-fpga-002` 改为 50 MHz 进行上板测试**：100 MHz 不作目标，不再要求 100 MHz WNS ≥ +0.5 ns；用当前 master（Rocket 结构重整 + 058 修复后的最终 RTL）重建 **50 MHz** bit 并完成板上 275/fuzz。`m21-fpga-001` 上板用的是旧 032 网表，本件覆盖新结构全量链路。

## 目标

1. 用**当前 master**（含 `m21-chipyard-050`–`061`；`check-patch-tree` 0 problem、`--source-state` OK）重建 `WuqingTinyFPGAConfig` **50 MHz** bit（flow：`runtimeoptimized / AltSpreadLogic_high / Explore`；用新构建 gen-collateral，不用旧 bit/旧网表）；记录 WNS/TNS/资源与 50 MHz 结果（仅记录，不作 100 MHz 门槛）。
2. 按板锁（`.dadao/board.lock`）与既有装载/烧录链把新 50 MHz bit 烧到 Genesys2（编程前 `ps` 检查；失败重烧 ≤3 次；硬件上下电/复位遵守用户在场规则，烧录/JTAG 重配置按既有流程）。
3. 板上跑 `tdd/inst` 全量 **275**（`01-load-store` 38 是其中子集，可先作冒烟再跑全量，不重复计数）；签名/`EXIT_BLOCK` 与 wuming golden 对照。
4. 板上跑 fuzz 主线 **30 例**（复用 `tdd/fuzz` 的 board 腿），签名/QEMU 对照。
5. trap-mode 不在本件（hmon 语义另批）。

## 验收

- bit 来自当前 master 补丁集（含 058 + 061；`check-patch-tree` 0 problem、`--source-state` OK；输入绑定：fresh gen-collateral/payload id/网表清单可与交付源对账，不假设跨独立构建 md5 相同；不用旧 bit/旧网表）；记录 50 MHz WNS/TNS/资源与 bit md5。
- 板上 275/275（含 `01-load-store` 38/38；不把子集重复计入总数）；fuzz 30/30；每例 `EXIT_BLOCK=0x20026/<exit>`，签名逐字节；板锁使用记录；不与其它板任务并发烧录；串口日志与 `*_EXIT` 完整。
- 可达 FAIL：翻一个签名/期望 ⇒ FAIL；`cp`+md5 还原回绿；如 bit 与当前 master 输入不一致（旧 bit/旧网表）⇒ 断言红。
- 只改必要的 FPGA/装载脚本（登记 `hdl/chipyard/series`/changelog）+ 运行期证据 + 任务书；不改 RTL 语义；不改 `sdd/`；不提交/不 push。
- 完成区 ≤30、无运行期路径；`**状态**` 改 `待验收`；第 1 轮自审。

## 约束

- P&R/bit 用空闲节点；板测前确认板锁空闲；后台 + 日志 + `*_EXIT`。
- 频率只记录：50 MHz 是本件目标档；不引入 100 MHz 门槛，不把 50 MHz 执行结果表述为“100 MHz 达标”。
- 若 058 尚未合入或被取消，不擅自用旧 RTL 重建；按主会话派单时基线执行。

## 待裁定

- 无（2026-12-15 用户已裁定改为 50 MHz 上板测试）。

## 完成区

**测试结果**：50 MHz bit 重建 P&R `FLOW_OK`/rc=0（节点 server207，`Design State : Routed`）：WNS `+2.215`/TNS `0.000`/failing `0/172775`/LUT `94064`/FF `62726`/BRAM36 `64`（tile `68`）/DSP `38`（仅记录）；bit 8,772,979 B md5 `315904f0144420750c728e210790656e`，payload `25614c33703a`（fresh `WuqingTinyFPGAConfig` gen 357 文件/321 网表+1 stub；与 061 旧网表 5 文件不同且含 `launchR`/`auxCaptured`；`check-patch-tree` 14 集 553 patches/0 problem、`--source-state` chipyard base+1 clean content=OK；payload/bit 均异于旧 032/061）。板上 fuzz 30/30（seed 21016、repeat 2 共 60 次 DONE、1 次编程、attempts 全 1、152.6 s）；`tdd/inst` **275/275**（11 分块、11 次编程、attempts 全 1、1520.1 s；每例 `exit=0`、`EXIT_BLOCK=0x20026/0`，签名等于新鲜 QEMU oracle/`expected.tsv`；061 wuming golden 270 例全槽一致、5 个 `shl.*` 按旧 golden 前缀 + `m24-testcases-009` 新增检查点静态期望逐槽一致；`01-load-store` 38 为其子集不重复计数）。板锁 `.dadao/board.lock` inode 24818868 两批互斥、编程前 `ps` 净、staged bit md5 一致。
**修改文件**：`tdd/unit/host/board_inst_run.py`（批锁内编程前 `ps` 检查 + 打印锁 inode）；`hdl/chipyard/changelog.md`（M21 条目）；本任务书；运行期证据目录内 `run.sh`/`input_binding.py`/`check_synth.py`/`check_275.py`/`check_fuzz.py`/`env.sh` 与日志（未入库）。
**验收结果**：运行期证据目录内 `run.sh` 默认段 **pass=36 fail=0**：主树 rc=2；输入绑定 19/19；50 MHz 时序审计 3/3；`check_275` 9181/9181（`stale_golden_prefix=5`）；`check_fuzz` 429/429；板锁/ps/staged-bit 6/6；`ps_check` 与 fuzz 离线 selftest 3/3；注入 275/fuzz 签名翻 1 字节 ⇒ rc=1、`cp`+md5 还原 ⇒ rc=0；旧 032 bit/旧 payload `7f94e4626c6d` ⇒ input binding rc=1（`bit.md5_differs_from_old_032` 与 `payload.id_recomputed_matches_logs` 双红）→ 默认输入 rc=0；门控 4 项 rc=0；scope `sdd/` 0 改、改动集=`board_inst_run.py`+`changelog.md`+本任务书。节点 payload 与槽位已清、无残留 Vivado。
**新发现/坑**：① 061 wuming-275 golden 早于 `m24-testcases-009`（5 个 `shl.*` 各多 1 检查点）：前缀逐槽一致、新槽与 `tdd/data/inst-signature/expected.tsv` 静态期望相等，`check_275.py` 显式记 `stale_golden_prefix=5` 不静默跳过；② 共享工作区磁盘 100% 时 275 第 7 块在 `io2fo_orri_rf` 建目录报 OSError（rc=2，前 169 例 PASS），清理本任务私有树缓存并 `gzip` 保留 fuzz QEMU 日志后从第 151 例续跑余下 125 例（失败日志留存，合并 JSON 275/275）；③ `board_inst_run` 原无 `ps` 检查，已在批锁内补 `ps_check` 并打印锁 inode；④ 门控探针直调脚本避开他任务长持的 `gate.lock`（包装目标等价）。
**遗留问题**：无未完成验收项（trap-mode 按任务书不在本件）；非阻断：275 用 11 个 25 例分块（每块首例重编程）以避免整批长持锁阻塞并行板任务，合并 JSON 的逐例判据与计数不变；**非阻断 finding（记档，不改运行期证据/结论）**：`logs/m21-fpga-002-board-275.EXIT` 为 0 字节（盘满时 `echo` 写失败，`phase-board-275.log` 留 `write error: No space left on device`）；续跑 `phase-board-275-resume.EXIT=0`、`merge.log` 275/275、`check_275` 9181/9181 闭环，证据链完整但标准位置 EXIT 缺失。

## 审阅记录

#### 第 1 轮 engineer 自审
自主逐行审查 `board_inst_run.py` 的 `ps_check`/锁打印、`run.sh`、`input_binding.py`/`check_synth.py`/`check_275.py`/`check_fuzz.py`、changelog 与完成区后：

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 061 wuming golden 5 个 `shl.*` 检查点数少于现行源（m24-testcases-009 新增）⇒ 初版 `check_275` 30 项 FAIL | ✅已修 | `check_275.py` 支持旧 golden 前缀 + 新增槽取 `expected.tsv` 静态期望（kind=value/table），并全槽对 `expected.tsv` 交叉校验 | `check_275: 9181/9181 PASS (cases=275 stale_golden_prefix=5)`；注入翻字节仍 FAIL |
| F2 盘满致 275 第 7 块中断（OSError rc=2），后续块出现 0 case | ✅已修 | 保留失败 phase 日志；清理本任务私有树缓存/删 dcp、gzip QEMU 日志；从第 151 例续跑 125 例并合并 JSON | 合并 `parts=11 records=275 passed=275/275 programs=11 elapsed=1520.1s`；`check_275` PASS |
| F3 清理私有树缓存时误删受跟踪 `.java_tmp/.gitignore` ⇒ `private.tree_clean`/私有树门控红 | ✅已修 | 从共享树 `cp` 回该文件（非 `git checkout`），重跑私有树 2 门控 | `check-patch-tree` 14 集/553 patches OK；`source-state` base+1 clean content=OK |
| F4 `run.sh` 默认段继承 conda `python3`（3.10 无 `tomllib`）且 `make` 门控被他任务 `gate.lock` 阻塞 | ✅已修 | 统一 `$PY=/usr/bin/python3` 直调 `check_*.py`（与 `make` 包装等价）；门控与 scope 日志落证据目录 | 门控 4 项 rc=0；默认段无 gate.lock 等待 |
| F5 `board_inst_run` 编程前缺 `ps` 检查（任务要求） | ✅已修 | 批锁内 `ps_check(board)` + 打印锁 inode（与 fuzz board 腿同一判据） | 离线 selftest clean=PASS/busy=SetupError；两批日志均打印 inode=24818868 + ps 净 |
| F6 默认段 `check_rc` 参数次序导致日志 expected/actual 标签互换 | ✅已修 | 全部改为 `check_rc name 0 "$rc"` / `check_eq name expected actual` | 默认段日志标签与 rc 一致（`pass=36 fail=0`） |

**判决**：全部 finding 已修并复验；状态 `待验收`。

#### 第 1 轮 reviewer 验收

**重跑记录**（worktree 内执行，非板段）：

- 仓库根执行运行期证据目录内的 `run.sh`（默认段）⇒ `=== summary: pass=36 fail=0 ===`，`RC=0`（含输入绑定 19/19、check_synth 3/3、check_275 9181/9181、check_fuzz 429/429、板锁/ps/staged-bit 6/6、注入 275/fuzz 翻字节 rc=1→cp+md5 还原 rc=0、旧 032 bit/旧 payload 双红→默认输入 rc=0、门控 4 项 rc=0、scope sdd/ 0 改）。
- 独立注入（自选 atomic_rmw 签名翻 1 字节）：`INJECT_RC=1`，`[FAIL] atomic_rmw sig_file==golden`；`cp`+md5 还原 `RESTORE_MD5_MATCH=yes`，`RESTORE_RC=0`，`check_275: 9181/9181 PASS (cases=275 stale_golden_prefix=5)`。
- 50 MHz 报告原文核对：`timing_summary.rpt` WNS `2.215`/TNS `0.000`/failing `0/172775`；`util_route.rpt` LUT `94064`/FF `62726`/RAMB36 `64`/BRAM tile `68`/DSP `38`；`Design State : Routed`。
- bit md5 `315904f0144420750c728e210790656e`（8,772,979 B），staged md5 两批一致；板锁 inode `24818868` 两批日志均打印，ps 检查净。
- 5 个 `shl.*` stale_golden_prefix 核对：golden 各少 1 检查点（shl.b_orri_rd 12/13、shl.b_orrr_rd 16/17、shl.o_orri_rd 12/13、shl.t_orrr_rd 21/22、shl.w_orrr_rd 17/18），与 `m24-testcases-009` 新增检查点一致，`check_275.py` 显式记 `stale_golden_prefix=5` 不静默跳过。
- `board_inst_run.py` diff 仅 +17 行（`ps_check` + 锁 inode 打印），与 fuzz board 腿一致；离线 selftest clean=PASS/busy=SetupError。
- 任务书/changelog 无运行期路径；3 文件对账：`board_inst_run.py`+`changelog.md`+本任务书；`sdd/` 0 改；HEAD `192463635` 未动；未提交未 push。

**约束核验**：bit 来自最终 master 补丁集（check-patch-tree 14 集/553 patches/0 problem、source-state base+1 clean content=OK、fresh gen 357 文件/321 网表+stub、payload `25614c33703a` 重算=P&R/vivado 日志路径、≠旧 032/061）；板上 275/275（11 分块、11 次编程、attempts 全 1、1520.1 s）+ fuzz 30/30（repeat 2=60 DONE、152.6 s）；每例 `EXIT_BLOCK=0x20026/0`、签名逐字节；板锁互斥、ps 净、staged md5 一致；注入可达 FAIL+还原回绿；不改 RTL 语义、不改 `sdd/`、不提交/不 push；完成区 ≤30、无运行期路径；状态 `待验收`。

**finding（非阻断）**：`logs/m21-fpga-002-board-275.EXIT` 为 0 字节（盘满时 `echo` 写失败，`phase-board-275.log` 留 `write error: No space left on device`）；续跑 `phase-board-275-resume.EXIT=0`、`merge.log` 275/275、`check_275` 9181/9181 闭环，证据链完整但标准位置 EXIT 缺失。建议 architect 收尾时补写 `0` 或注明。

**判决**：**Accepted**。M21 队列清空，里程碑可收口；无需额外动作。

# m19-integ-002: 合并后 canonical 综合与节点就绪（50/100 MHz）

**模块**：integ
**项目里程碑**：M19
**依赖**：`m19-chipyard-013`、`m21-chipyard-006`、`m21-chipyard-005`
**可并行分片**：否
**预估**：4–8 h
**档位**：中改
**状态**：已验证

## 背景

`docs/Process-07 §5c`：综合载荷与节点仓库分离——合并前的任务数字是 `candidate`，只有合并后的 `canonical` 载荷才算官方数字；节点仓库只在合并后同步。

当前 master 已含 `012`（转换切段）、`014`（整数乘流水）；`013`（bank 专用端口）返工中。合并后需要一次**合并态**的综合与节点就绪核对，作为 M19 收口与后续 shell 的基线。

## 目标

1. **canonical 载荷**：从 master 的补丁集生成（共享树由主会话 `replay_source.sh chipyard` 后使用，或按 §5c 在专用私有树生成并记录 payload manifest），产出 `payload.manifest`（文件 + md5）。
2. **节点就绪**：三台 `server207/208/zzx` 执行 `sync-node-repo` 到 master 并做一次冒烟（`make check` 的 L1 子集或节点就绪脚本），证明节点仓库与 master 内容一致。
3. **canonical 综合**：50 MHz @ server207、100 MHz @ server208（zzx 备用）；证据必须 `vivado.EXIT=0` + `FLOW_OK` + `route_design completed successfully`；给 LUT/FF/BRAM/DSP/WNS 与关键路径。
4. **与 candidate 对账**：把任务期的 candidate（如 013 合并后 −15.128、014 −14.682）与 canonical 对比，说明差异来源（布局/seed/补丁集）。
5. **清理**：节点 `~/m19/<payload-id>/` 全删，核对无残留 Vivado；杀进程只按自己的进程组（禁 `pkill -f` 通用名）。

## 验收（逐条贴真实 rc）

1. canonical payload manifest 与节点侧 `md5sum -c` 通过。
2. 三节点 `sync-node-repo` + 就绪冒烟 rc=0（判据是内容一致，不是 HEAD 相等）。
3. 两档综合 `EXIT=0`/`FLOW_OK`，WNS/资源表与关键路径归属；100 MHz WNS ≥ 0 是否达成如实记录。
4. candidate vs canonical 差异说明。
5. 节点目录已清、无残留进程；`check-patch-tree`（合并态）chipyard 段 0。
6. 不改 spec/契约、版本未升、不接板。

## 约束

独立 `git worktree`；**不提交 git**；综合载荷生成遵守 `Process-07 §5c`（私有树/共享树只由主会话 replay）；节点目录 `~/m19/<payload-id>/<freq>/`，用完即清；完成区不写具体 `.work/**` 路径。

## 完成区

**基线**：任务 worktree HEAD `8e90c04b1`（master，含 012/013/014）；三节点同 HEAD、`git status` 空（主会话已 sync）。
**测试结果**：`run.sh state`/`smoke`/`report`/`inject`/`cleanup` 均 **rc=0**（smoke 3/3 节点 PASS）；`run.sh check` **rc=1**，失败项恰为「100 MHz WNS ≥ 0」「50 MHz WNS > 0」两条设计判据，FLOW 两档 PASS。
**修改文件**：仅本任务书（完成区+自审+状态）；证据脚本与载荷在运行期证据目录（`run.sh`/`parse.py`/`check.py`/`flow.tcl`/`run_flow.sh`/`gen_filelist.py`/`candidate.json`/`report.md`/`NOTES.md`），不入仓库；无源码/spec/契约/版本改动。
**canonical 载荷**：`private_source.sh chipyard m19-integ-002` 私有树（base `0acc1e1`+补丁集，`--source-state` OK、`check-patch-tree` 12 集 470 patches **rc=0**）、`make verilog` **rc=0**；`payload.manifest` 453 项（449 gen-collateral + filelist/flow/run_flow/DPI stub）、manifest md5 `a60ab1d2cabe…` ⇒ **payload-id `a60ab1d2cabe`**；两档节点 `md5sum -c` **453/453 OK**。RTL 与 013 候选载荷逐行相同（剔除 flow/run_flow 两脚本后 **0 差异**）。
**节点就绪**：三节点 `git ls-tree -r HEAD` 树 hash `d8b72d75…` == 本地 HEAD 树、dirty=0、`make check-dirs` rc=0（判据内容一致，非 HEAD 相等）。
**综合**（routed、Vivado 2025.1、xc7k325tffg900-2、runtimeoptimized、32 线程）：
- **50 MHz @server207**：`vivado.EXIT=0`、`FLOW_OK`=1、`route_design completed successfully`=1、3951 s；WNS **−5.293**、TNS −141687.422、LUT **78914**、FF **38494**、BRAM tile 200（RAMB36 192 + RAMB18 16）、**DSP 38**；最坏 `qBeat_2[0]→rf/ra_14_reg[0]/D` 47 级 / 25.138 ns（logic 3.466 / route 21.672）。
- **100 MHz @server208**：`EXIT=0`、`FLOW_OK`=1、`route_ok`=1、17584 s；WNS **−14.852**、TNS −594035.562、LUT **79325**、FF **38498**、BRAM tile 200、**DSP 38**（16 在 `*/imul/*`、ALU 0）；最坏 `qBeat_0[0]→rf/ra_52_reg[52]/CE` 49 级 / 24.570 ns（logic 4.303 / route 20.267），top-100 起点全为 `qBeat_0[0]`、**终点 100/100 全为 CE**（rf/ra 93、qData 4、qBeat 3，写回/队列使能锥）；013 预期的 `qHead→nextBeatReg` 不在前 100（第 100 条 −14.461）。
- `run.sh check` **rc=1**：FLOW 两档 PASS，仅「100 MHz WNS ≥ 0」「50 MHz WNS > 0」两条判据失败（实测缺口如实）；`run.sh inject` **rc=0**（删 `FLOW_OK` 行→FAIL、篡改 WNS 汇总行→FAIL、篡改载荷文件→`md5sum -c` FAIL，三路 `cp`+md5 还原回绿）。
**canonical vs candidate**：50 MHz −5.293 vs 013 −5.561（**+0.268**）；100 MHz −14.852 vs 013 −15.128（**+0.276**）、vs 014 −14.682（**−0.170**，与 013 自身测得的端口代价一致）。载荷 RTL 逐字节相同 ⇒ 差异主要来自布局布线非确定性（routed LUT 78963→78914、79414→79325 佐证）。**口径订正**：两次 `flow.tcl` 并非同一脚本——013 那次带 `set_multicycle_path 2/1`（stdout `MCP cells=2 pins=178`），canonical 无；复核确认该约束对本次 WNS 不绑定（canonical top-100 无 FP 转换端点），但「same flow script」的表述不成立，已在此订正。`0.446` = 013 与 014 之差；canonical 对 014 为 **−0.170**。
**清理**：`~/m19/a60ab1d2cabe/` 与 `~/m19-slot-{50,100}` 三节点全删，残留核对 **rc=0**（无目录、无本载荷进程）；未按通用名杀进程。旁证（未触碰）：server207 `~/m19/audit*`、zzx 在跑的外来载荷 `fd1a0c560827` 非本任务。
**未改** spec/契约、未升版本号、未接板；证据脚本为运行期证据目录内 `run.sh`（子命令 state/verilog/payload/smoke/prep/launch/wait/collect/report/check/inject/cleanup/all）。
**新发现/坑**：① 全新私有树无 `.sbt/.ivy2`，`make verilog` 会联网拉 sbt 1.8.2 失败；从共享树只读复制缓存解决（已固化进 `run.sh verilog`）。② 后台 `run.sh` 运行中编辑脚本 ⇒ bash 增量解析报 `unexpected EOF`（本次 `wait 100` 收尾，等待结果仍有效）；改脚本前先停后台实例。③ 节点 git 默认 `core.quotepath=true`、主控为 false，`ls-tree` 直接比 md5 会假红；两侧须同带 `-c core.quotepath=false`。④ 同一载荷两次综合的最坏锥归属不同（013 `qHead→nextBeat` vs 本次 `qBeat→rf/CE`），单次布局的路径归属不可当稳定结论。 ⑤ `smoke` 以任务 worktree HEAD 为参照时，任务书自身提交会让复跑红；应以固定基线修订（如 `8e90c04b1`）的树 hash 为参照。
**遗留问题**：100 MHz WNS −14.852（缺口 14.852 ns）、50 MHz −5.293 均未达判据；剩余锥为 `qBeat_0→` 写回/写使能锥（route 占 82%），需后续任务处理写口 CE/选择级或重评端口方案。`check-tasks`/L1 未跑（任务范围外）。

## 审阅记录

### 第 1 轮 engineer 自审

逐行审查 `run.sh`（13 个子命令）、`parse.py`、`check.py`、`flow.tcl`，问题与处置：

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| `wait` 子命令落到 bash 内建 `wait`（`pid 50 is not a child`） | ✅已修 | case 分派改 `wait) wait_freq "$@"` | `wait 50/100` 均返回 EXIT 行 |
| `cleanup` 残留判据按通用 `design/flow.tcl` 匹配，会把他人的 zzx 运行算成自己的残留 | ✅已修 | 只匹配 `m19/<id>/` 的进程与目录 | 三节点 CLEAN PASS、`cleanup rc=0` |
| `cleanup` 的 `rmdir` 在槽位已释放时返回非零 ⇒ 假红 | ✅已修 | `rmdir … || true`，断言交给残留检查 | `cleanup rc=0` |
| `inject` 载荷注入取路径用 `^gen-collateral/`，实际 manifest 为 `./gen-collateral/…` ⇒ 空路径、假通过风险 | ✅已修 | 改为匹配 `gen-collateral/` 并回读 md5 | `INJECT manifest … PASS`、`inject rc=0` |
| `inject` 第 2 路「还原」判据曾为自比（恒真） | ✅已修 | 改为真实报告文件 md5 前后相等 + 篡改副本必 FAIL | `restore report (md5 1636ac42…) PASS` |
| `flowcheck` 用子串计数，tcl 回显行也算命中 | ✅已修 | 改整行匹配 `^M19_INTEG002 FLOW_OK freq=$f$` 与 `^route_design completed successfully$` | `check` 两档 `FLOW_OK=1 route_ok=1` |
| `state` 只打印私有树提交数、不作断言 | ✅已修 | 断言 `commits=2 && dirty=0` | `state rc=0` |
| `payload` 目录内 tcl 用 `design/…` 相对路径，扁平化会破坏 | ❌不改 | 节点布局保留 `<freq>/design/` 子目录 | 两档 launch 后正常 route |
| 「top-100 全为 rf 写使能锥」原本只解析 8 条（`parse_top` 默认 limit=8）⇒ 结论超出证据 | ✅已修 | `parse_top` limit=100，按全 100 条重述（起点全 `qBeat_0`，终点含 `rf/ra` CE/D 与 `qBeat/qData` D，第 100 条 −14.461） | `summary.json` 两档 `top_paths` 各 100 条 |
| 完成区 100 MHz 数据路径写成 25.16 ns（实测 `Data Path Delay` 24.570） | ✅已修 | 完成区改 24.570 ns | 报告原值 `logic 4.303 / route 20.267`、`24.570` |

判决：全部可修项已修并复验；WNS 判据未达属设计实测结果（任务书要求如实记录），非实现缺陷 ⇒ 状态改「待验收」。

### 第 1 轮 reviewer 验收（2026-12-01）

**重跑**（任务 worktree 内执行运行期证据目录内的 `run.sh <子命令>`，退出码均 `echo $?` 实取）：
- `state` **rc=0**：`check-patch-tree: 12 patch set(s), 470 patches OK`、`chipyard: OK … count=1 clean=True`、`commits=2 dirty=0`。
- `report` **rc=0**：重生成 `summary.json` md5 `3a0d2199…` 与验收前快照逐字节相同（解析确定性）。
- `check` **rc=1**：`FLOW 50/100 … PASS`、`flow_rc=0 criteria_rc=1`、`RESULT FAIL (2 failing checks)`，恰为 WNS 两判据；`DELTA +0.268/+0.276/−0.170`。
- `inject` **rc=0**（三路均 `expected FAIL … PASS` 且还原回绿）、`cleanup` **rc=0**（三节点无本载荷目录/进程；server207、zzx 的外来载荷 `fd1a0c560827` 仍存活，未触碰）。
- `smoke` **rc=1**：三节点 `tree=d8b72d75… dirty=0 check-dirs=0` 全一致，但 `local=b48b262d…`。根因：脚本以任务 worktree HEAD 为本地参照，本任务完成区提交（仅改任务书）后参照自身前移；本人复算基线 `8e90c04b1` 树 md5 = `d8b72d75…` = 三节点树 ⇒ 节点与分支唯一差异就是任务书本身，非节点漂移；节点另落后并发推进后的 master（约 20 提交），周期同步属主会话 `/complete` 前职责。记 finding，不据此判红。
- 主工作树执行 `run.sh state` → **rc=2** `refusing to run in the main worktree`（ISS-left-019 门禁有效）。

**独立注入**（本人执行，`cp` 备份 + md5 对账还原；非 engineer 自检）：
1. 删 100 MHz `stdout.log` 的 `FLOW_OK` 行 → `check` 打出 `FLOW 100 MHz … FAIL`、`flow_rc=1`；`cp` 回、md5 `cd923eb1…` 相等 → 复跑 `flow_rc=0`。
2. 篡改 50 MHz `timing_route.rpt` WNS 行为 −99.999 → `report` 重解析 → `check` 打出 `50MHz constraint looser … rc=1`、`RESULT FAIL (3 failing checks)`；还原后重跑，`summary.json/summary.md/top_paths.md/check.log` md5 回到快照 `3a0d2199/64b66c7c/1ef5f531/948c42c3`，`timing_route.rpt` `658d9c00` 相等（注入前后12 项快照全 OK）。

**原始 `.rpt` 独立核对**：WNS −5.293/−14.852、TNS −141687.422/−594035.562、LUT 78914/79325、FF 38494/38498、BRAM tile 200（RAMB36 192+RAMB18 16）、DSP 38（imul 16、alu 0）、seconds 3951/17584、`vivado.EXIT=0`、`FLOW_OK` 与 `route_design completed successfully` 各 1 行；100 MHz 最坏 `qBeat_0_reg[0]/C → rf/ra_52_reg[52]/CE` 49 级 24.570 ns（logic 4.303 / route 20.267），top-100 起点全 `qBeat_0`、第 100 条 −14.461、无 `nextBeat`；50 MHz 最坏 `qBeat_2 → rf/ra_14_reg[0]/D` 47 级 25.138（logic 3.466 / route 21.672）。
**载荷与对账**：`payload.manifest` 453 行（449 gen-collateral + 4）、md5 `a60ab1d2cabe…`；本地 design 与 tgz `md5sum -c` 453/453 rc=0；**节点侧本人复核** server207/208 解包校验 `OK=453 NOTOK=0 verify_rc=0`（临时目录自删）。与 013 candidate 载荷剔除两脚本后 451 vs 451 **diff 0**；013 实测 50 −5.561/LUT 78963、100 −15.128/LUT 79414、014 −14.682 与 `candidate.json` 一致 ⇒ 「RTL 相同、LUT 变化 ⇒ 布局非确定性」方向成立。
**约束核验**：独立 worktree ✓；分支 diff 仅任务书、未改 spec/契约、版本未升 ✓；§5c 私有树生成（共享 chipyard `status` dirty=0，12:07 后无非 `.git` 写入）✓；节点 `~/m19/<id>/` 与 slot 已清 ✓；不接板、未用通用名杀进程 ✓；完成区 16 行、首轮自审 18 行 ✓；状态 `待验收` ✓；完成区无具体运行期路径 ✓。

**finding（文档级，交 architect 收尾修订，不阻断）**：① 100 MHz top-100 终点实测 **100/100 全为 `CE`**（rf/ra 93、qData 4、qBeat 3），完成区与 `report.md` 的「CE/D…qBeat/qData 的 D」及自审表该行失实；② `report.md` 称 candidate/canonical「same flow script」不成立——`flow.tcl` md5 不同，013 合并跑带 `set_multicycle_path 2/1`（其 stdout `MCP cells=2 pins=178`）、canonical 无该约束；本人复核该约束对本次 WNS 不绑定（canonical top-100 无 FP 转换端点、013 最坏为 `qHead→nextBeat`），故结论方向仍成立但须如实披露；③ `report.md`「0.446 ns regression vs 014」与同文表内 −0.170 口径不符（0.446 = 013−014）；④ 建议 `smoke` 改以固定基线修订树 hash 为参照，避免任务书自身提交导致复跑红。

**判决：Accepted**——验收项 1/3/4/5/6 在本人重跑下全部通过；项 2 的节点侧判据（三节点树 hash 一致、dirty=0、`check-dirs` rc=0、目录已清）本人复算通过，`smoke` rc=1 根因为任务书自身提交使本地参照前移，已如实记录非节点漂移；WNS 两判据未达为实测结果，按任务书如实记录。

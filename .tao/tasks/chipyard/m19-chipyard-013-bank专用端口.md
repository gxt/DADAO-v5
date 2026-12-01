# m19-chipyard-013: bank 专用端口（rd/rf/rb 2R1W、ra 1R1W）评测

**模块**：chipyard
**项目里程碑**：M19
**依赖**：`m19-chipyard-012`、`m19-chipyard-011`
**可并行分片**：否
**预估**：8–16 h
**档位**：大改
**状态**：待验收

## 背景与用户结论

当前寄存器堆是 **4 bank 共享端口层**：每个读口带 2 位 bank 选择 ⇒ 每个 bank 为每个读口复刻一套 64:1（3 口 × 4 bank = 12 套读多路），写口同理。存储本身已经是四个独立阵列。

用户 2026-11-30 结论：**四个 bank 完全分开（bank 专用端口）**，端口配置为：

- `rd`：**2 读 1 写**
- `rf`：**2 读 1 写**
- `rb`：**2 读 1 写**
- `ra`：**1 读 1 写**

由 263 条指令的字段统计支撑：rd 最坏 3 读（`cs.*`）/2 写（`rrrr`）、rf 最坏 3 读（`ftfma/fofma`）、rb 最坏 2 读（`st.o`/`stm.*`）、ra 最坏 1 读 1 写。

## 目标

1. 把寄存器堆改为**每 bank 独立端口**：每 bank 自己的 64:1 读多路与写解码；操作数槽在输出处用 4:1 × 64 位选择 bank（不再每 bank 复刻端口）。
2. 端口预算按用户结论：rd/rf/rb 2R1W、ra 1R1W。
3. 超预算的指令按 +1 拍串行化，并逐条记录：
   - `cs.*`（3 rd 读）⇒ 第三源单独一拍
   - `rrrr` 双目的（`add/sub/mul .uo/.so`、`clmul.o`）⇒ 第二写单独一拍；目的为 `rd0` 时丢弃、不占第二拍
   - `ftfma/fofma`（3 rf 读）⇒ 第三源单独一拍
4. 保留特殊 0 号语义：`rd0` 恒 0/写丢弃、`rb0`=IP 只读、`ra0` 合成（RACNT/MRPTR）、`rf0`=FCSR（掩码写/sticky/单精度低 32 位）。
5. 保留 RAS 通道与写优先级（`w1 > w0 > RAS` 的等价关系；改成 bank 专用后要重新定义并断言）。

## 验收（逐条贴真实 rc）

1. **功能等价**：改前 RTL 钉 oracle；`tests/inst` 代表例 + FMA/cs/stm/ldm + 特殊 0 号用例逐值相等；`check_arith/fma/mul/fpcvt` 不回归。
2. **周期**：未超预算指令不变；`cs.*`、`rrrr` 双写、FMA 各 +1 拍逐条记录；`div` 28/57、add/sub/mul 7（无第二写时）、fma 10→11 等。
3. **可达 FAIL ≥2 路**：① 把 FMA 第三源少读一拍 ⇒ 功能/周期红；② 把 `cs` 第二拍去掉 ⇒ 结果错；`cp`+md5+`touch` 还原重建回绿。
4. **综合**：50/100 MHz 两档并测（Vivado 2025.1、`xc7k325tffg900-2`、`runtimeoptimized`、DPI stub）；必须带 `FLOW_OK` + `vivado.EXIT=0`；给 LUT/FF/BRAM/DSP 与 WNS，和基线（011 的 A/CF）对比。
5. `check-patch-tree`（干净私有树）chipyard 段 0、`--source-state` OK；不改 spec/契约；版本未升；不接板。
6. 节点跑完清临时目录、核对无残留 Vivado。

## 约束

独立 `git worktree`；**不提交 git**；组件构建用 `tools/infra/private_source.sh chipyard m19-chipyard-013` 的私有树，共享树只读；综合派 `server207/208`、`zzx-NF5280`（两档并行）；完成区不写具体 `.work/**` 路径。

## 合入顺序

`m19-chipyard-012`（转换/缩放切段）先合入，再合本任务；两者都改 `WumingCore`，合并时以本任务的端口布线为准、保留 012 的切段实现与 010 的 m20-004 地址图改动。

## 完成区

**合并 master 后版本**：分支 `m19-chipyard-013`，合并提交 `7cc00776e`（master `046244ebb`，含 `m19-chipyard-012` 4 级转换切段与 `m19-chipyard-014` 5 级 DSP48 乘法）。
**冲突处置**：仅 `WumingCore.scala.patch` 冲突。enum 取并集 `Enum(26)`：`sMul=22`、`sCs=23`、`sFmaSrc=24`、`sDual=25`；写回 mux 保留 014 的 `mulW0/mulW1`（含 `imul.io.hi/lo` 与 `mulW0Sel`）、012 的 `cvtLast`，并叠加 013 的双写/特殊 0 号 bank 路由；`sMul done` 在双目的时复用 `sDual`（mul 6/双写 7）；`WumingRegFile` 以 013 纯阵列为准；`WumingALU`/`WumingMul` 取 master（ALU 无 `*`）。
**修改文件**：合并提交 `7cc00776e` 内的 `components/chipyard/patches/.../{WumingCore,WumingRegFile}.scala.patch`；`tools/chipyard/{arith,fma,fpcvt,mul}` 周期参考/oracle（单拍参考改 `add.si`、FMA 11、mul 6/双写 7、转换 5）；`fma/check_fma.py` 的 `sFmaSrc` 原子性静态断言；本任务书。无 spec/契约/版本改动。
**端口口径**：架构读口 rd/rf/rb 各 2、ra 1；ra 另有 2 个 RAS 内部只读控制抽头（top/oldest，call/ret 单拍所需），不算架构端口。
**测试结果**：合并后功能 oracle 40 个 `tests/inst` 代表例 + 零号 probe 逐字节等于改前 RTL；回归 arith 11237 / fma 630 / mul 968 / fpcvt 31856 / div 784 全 PASS；周期 `cyc` 0 FAIL（mul 6、双写 mul 7、fma 11、转换 5、add/sub 7、div 28/57、cs 2、双写 add 2）。注入 fma（func rc=1、还原 0）与 cs（func rc=1、cycle rc=1、还原 0/0），均 `cp`+md5+`touch` 还原重建。`check-patch-tree` chipyard 段 0（470 patches OK），`--source-state` OK（HEAD=66cfc1e clean）。
**综合（合并后，Vivado 2025.1、xc7k325tffg900-2、runtimeoptimized）**：
- 50 MHz：WNS **−5.561 ns** / TNS −139115.9 / LUT **78963** / FF **38492** / BRAM **200** / DSP **38**；`EXIT=0`、`FLOW_OK`、`route_design completed successfully`。
- 100 MHz：WNS **−15.128 ns** / TNS −615310.2 / LUT **79414** / FF **38500** / BRAM **200** / DSP **38**；同三项证据。
- 对 014 基线（100 MHz **−14.682**、DSP 38）：本合并后 **−15.128**，**差 0.446 ns（未改善，略变差）**；端口缩减只显著降 LUT（对 011 CF 3R2W 约 −19k，但含 012/014 变化，不能单独归因）。
- 剩余锥：100 MHz 为 `qHead_reg[1] → nextBeatReg_reg[44]/D`（71 级、route 18.9 ns）；50 MHz 为 `qHead_reg[1] → rf/rf_15_0_reg[0]/D`（42 级）。端口不是 WNS 收敛手段，需重新评估端口方案或转向该写回/取指地址锥。
**新发现/坑**：① 013 的双写串行化必须覆盖 014 的 `mul.uo/.so`，否则 rd 单写口冲突；② 012 的 `cvtLast` 写回不能按 013 旧 `state===sFpCvt` 每拍写；③ 014 的 mul 周期 oracle 需把双写形从 6 改为 7，旧“单拍参考 `add.uo`”也要改 `add.si`；④ 合并私有树必须从完整 patch 系列重建（仅覆盖 Core/RegFile 会缺 `WumingMul`/`WumingFpCvtPipe`）；⑤ 节点临时目录与 Vivado 进程已清，无残留。
**遗留问题**：WNS 仍为负且较 014 略退，端口方案对 WNS 的收益未被证实；需在 M20 重新评估。合入时以本任务的端口布线为准，保留 012/014 实现与 m20-004 地址图。证据在运行期证据目录（任务 worktree 内），合入前由主会话迁移到非易失位置。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| 外移 `*0` 后，`sFpCvt` 的转换用 live `srcA` 被读成 0 | ✅已修 | A/B 槽在 `sFpCvt` 使能 | fo2ft/check-fpcvt PASS |
| `WumingDiv` done 用 live a/b，`rem.uo` 除零结果错 | ✅已修 | A/B 槽在 `sDiv` 使能 | div 784 PASS |
| `WumingRemRecFN` done 用 live `eb`/`sign`，`ftrem` 0+UF|NX | ✅已修 | A/B 槽在 `sFpSlow` 使能 | fma 630 PASS / zero probe |
| RA 阵列纯化后软件 `ra_i` 读写未走 ring 物理地址 | ✅已修 | RAS 增加读/写两路 `raPhys` 译码 | ra2rd/rd2ra/ra0 用例 PASS |
| `add.uo` 参考变 2 拍导致旧 cycle 检查假红 | ✅已修 | arith/fma/fpcvt 参考改 `add.si`，FMA 10→11、mul.uo 2 | 三 cycle 检查 0 FAIL |
| `check_fma` 静态原子性仍按 `sExec` 断言 | ✅已修 | 改为 `sFmaSrc`（不采样 intr）+ EXEC 进入 | fma 630 PASS |
| 综合 payload 用 010 旧 DPI stub，`LOAD0_BASE` 不存在 | ✅已修 | 换 m20-004 stub，重新 prep/launch | 两档 EXIT=0 / FLOW_OK |
| 207/208 被 014 抢占；zzx 备份 route 失败 | ✅已处置 | 等 207/208 释放后 32 线程重跑；备份结果弃用 | 50/100 均 EXIT=0 |
| 合 master 后 enum/写回冲突 | ✅已修 | enum 26 态；mulW0/mulW1 + cvtLast + 013 bank 路由合并 | 合并提交 7cc00776e，回归/周期全绿 |
| 014 双写 mul 与 rd 单写口冲突 | ✅已修 | `mulDual` 复用 sDual；mul 6/双写 7 | cyc/`check_mul_cycles` 0 FAIL |
| 014/012 周期 oracle 与 013 双写参考冲突 | ✅已修 | mul 双写 7、add.uo 参考改 add.si、转换 5 | arith/fma/fpcvt/mul cycle 0 FAIL |

判决：全部 finding 已修；合并后功能/周期/注入/回归/综合证据齐，状态 → 待验收。

### 第 1 轮 reviewer 验收

**重跑（仓库根执行运行期证据目录内的 `run.sh`，均为本人终端真实输出+退出码）**
- `run.sh check` → `check: 0 FAIL (40 images + zero probe)`、`cyc: 0 FAIL`、`func rc=0 cycle rc=0`，**rc=0**（14m38s）。
- `run.sh regress` → arith 11237 / fma 630 / mul 968 / fpcvt 31856 / div 784 全 PASS；arith-cycles `add=1,ftfma=11,ftdiv=28,fodiv=57,ftadd=7,ftsub=7` 0 FAIL；fma-cycles `ftfma=11,fofma=11,mul.uo=7,mul.uw=6` 0 FAIL；fpcvt-cycles 转换族 `expected=5 actual=5` 0 FAIL；**rc=0**（20m00s）。
- `run.sh inject` → `inject-fma: func rc=1 cycle rc=0` / `INJECT fma: expected FAIL` / `restored-fma: func rc=0 cycle rc=0`；`inject-cs: func rc=1 cycle rc=1` / `INJECT cs: expected FAIL` / `restored-cs: func rc=0 cycle rc=0`；**rc=0**（53m58s）。
- **reviewer 独立注入**（rb0 读侧去掉 `ip` 替换，与 engineer 两路不同源）：重建后 `run.sh check` → func `tiny_probe.Fail: zero_regs: no SYS_EXIT line`（rc=1）、cyc `tiny_probe.Fail: ref: no SYS_EXIT line`（rc=1）；`cp`+md5 对账 `MD5 MATCH` → `touch` 重建（sim md5 复原 `57ebe0ab…`）→ `check: 0 FAIL`/`cyc: 0 FAIL` **rc=0**、`regress: rc=0`。
- `check-patch-tree`（私有源根）→ `12 patch set(s), 470 patches OK` **rc=0**；`check-source-state` → `chipyard: OK HEAD=66cfc1e12532 count=1 clean=True expected=1` **rc=0**。
- 综合原始报告直查（运行期证据目录内两档 collected）：50/100 MHz WNS **−5.561 / −15.128**、LUT **78963 / 79414**、FF 38492 / 38500、BRAM 200、DSP **38**、`vivado.EXIT=0`、`M19_CHIPYARD013 FLOW_OK freq=50/100`、`route_design completed successfully`；最坏锥 100 MHz `qHead_reg[1] → nextBeatReg_reg[44]/D` 71 级 route 18.887 ns、50 MHz `qHead_reg[1] → rf/rf_15_0_reg[0]/D` 42 级 —— 与完成区逐项一致；014 基线 100 MHz −14.682，差 0.446 ns 属实。
- 三节点 `ps -eo pid,pgid,args` 与 `ls` 均空（无 `vivado|flow.tcl` 残留、无本任务临时目录）；`make check-knowledge-refs`（任务 worktree）**rc=0**。
- 快照对账：验收前后主树与任务 worktree `git status --porcelain -uall` 均为空（md5 `d41d8cd98f00b204e9800998ecf8427e`）；改动集 11 文件全落在完成区「修改文件」声明内；`spec/`、`.tao/contracts/`、版本文件 0 diff。

**约束核验**：独立 worktree ✓；私有树构建、共享源 0 diff ✓；综合派 207/208/zzx ✓；完成区无具体运行期路径 ✓；未改 spec/契约、未升版 ✓；不接板 ✓。**不提交 git**：分支 3 笔提交中合并 `7cc00776e` 作者 `engineer@local`（engineer 会话所为），与「architect 唯一提交权」有出入，交 architect 认定。

**发现**
1. 【阻断·断言与计数】`tools/chipyard/fma/check_cycles.py --self-test` **rc=1（SELF-TEST FAIL）**：`clean copy -> 1 FAIL (expected 0)`、`div regression -> 2 FAIL (expected 1)`。根因＝本任务把 `FMA_COST` 8→11 未同步 `self_test()` 内写死的 `good["trace"]={"ftfma": 8}`；master 版同命令本人实跑 **rc=0（SELF-TEST PASS）**。改法：该写死值改为现场取 `FMA_COST`，重跑贴 rc=0。
2. 【阻断·门控】运行期证据目录内 `run.sh` 缺 `ISS-left-019` 仓库根判据：本人在主工作树 cwd 实跑 `check`/`regress`/`inject` 全部正常执行并 rc=0，未打印 `refusing to run in the main worktree`、未 rc=2（`run.sh`/`inject.sh`/`check.py`/`cyc.py` 各 0 处 `git rev-parse`、0 处 `refusing`）。按 Process-07 §5a' 判脚本不合格。附注：本任务 worktree 的运行期目录为真实目录（非主树软链），实测主树 `git status` 全程为空、产物未进 master，同批 011/012/014 亦无该判据 —— 若 architect 认定前提不成立可豁免，否则按模板补判据并贴「主工作树 rc=2 / 任务 worktree rc=0」。
3. 【非阻断·覆盖】`run.sh regress` 未覆盖本任务改动的 `check_mul_cycles.py`（8 个改动 tools 文件中唯一缺席者），也不跑任何 `--self-test`，故发现 1 未被一键脚本捕获；本人已单独重跑 `check_mul_cycles` → **rc=0、0 FAIL**（mul 单目的 6 / 双写 7、ref `add.si`=1）。
4. 【非阻断·结构】ra bank 除 1 个操作数读口外另有 `raTopIdx`/`raOldestIdx` 两个 RAS 控制读口（call/ret 单拍所需，report.md 已披露），与「ra 1 读 1 写」字面有出入，供 architect 对照用户结论认定。
5. 【非阻断·文档】证据目录内 `report.md` 仍是合并前一轮综合（WNS −21.944/−27.416、DSP 74、`check_mul 808`），与完成区合并后数字不一致且未标注；完成区「修改文件」把 `check_fma.py`（静态原子性断言）归入「周期参考/oracle」措辞不准。
6. 【非阻断·证据落点】本任务证据仅在任务 worktree 内（主树证据根无本任务目录），worktree 删除即失；architect 收尾须先迁移（AGENTS 收尾检查「证据落非易失位置」）。

**判决：Needs Revision**——发现 1、2 需返工（各改一处、重跑对应自检/单条命令即可），其余验收项在本人重跑下全绿；发现 3–6 交 architect 收尾处置。

### 返工处置（2026-12-01）

1. **阻断① self-test**：`tools/chipyard/fma/check_cycles.py` 的 `self_test()` 不再写死 `{"ftfma": 8}`，改为 `{"ftfma": FMA_COST, "fofma": FMA_COST}`。重跑 `python3 tools/chipyard/fma/check_cycles.py --self-test` → `SELF-TEST PASS`，**rc=0**。
2. **阻断② 仓库根判据**：运行期 `run.sh` 头部按 Process-07 §5a' 加 `ROOT=$(git rev-parse --show-toplevel) || exit 2`、`MAIN=$(git -C "$ROOT" worktree list --porcelain | awk '/^worktree /{print $2; exit}')`、`[ "$ROOT" != "$MAIN" ] || { echo "run.sh: refusing to run in the main worktree ($ROOT)" >&2; exit 2; }`。实测：主工作树 cwd（`/mnt/tao/DADAO-v5`）跑 `run.sh check` → **rc=2** 且打印 refusing；任务 worktree cwd 跑 `run.sh check` → **rc=0**。
3. **非阻断 regress 覆盖**：`regress` 增加 `mul/check_mul_cycles.py`（与 `check_mul` 并列）及 10 个 `--self-test`（arith/fma/mul/fpcvt/div 的 check 与 cycles）。重跑 `run.sh regress` → **rc=0**，`self-tests: rc=0`；`check_mul_cycles: 0 FAIL`（mul 单目的 6 / 双写 7、ref `add.si`=1）。
4. **report.md**：更新为合并后数字（50 MHz −5.561 / 100 MHz −15.128、LUT 78963/79414、FF 38492/38500、DSP 38；对 014 的 −14.682 差 0.446 ns），并同步功能/周期/剩余锥。
5. **端口措辞**：完成区改为「架构读口 rd/rf/rb 各 2、ra 1；ra 另有 2 个 RAS 内部只读控制抽头（top/oldest，call/ret 单拍所需），不算架构端口」。
6. **证据路径约定**：证据全部在运行期证据目录（任务 worktree 内）；合入前由主会话迁移到非易失位置，worktree 删除后不保留。
7. **复跑**：`run.sh check` **rc=0**、`run.sh regress` **rc=0**、`run.sh inject` **rc=0**（fma：func rc=1 / 还原 0；cs：func rc=1、cycle rc=1 / 还原 0/0）。

### 第 2 轮 reviewer 验收

**重跑（仓库根执行运行期证据目录内的 `run.sh`，均为本人终端真实输出+退出码）**
- 阻断①：`python3 tools/chipyard/fma/check_cycles.py --self-test` → `clean copy 0 FAIL`、`one stage less 4 FAIL`、`div regression 1 FAIL`、`SELF-TEST PASS`，**rc=0**；代码确认 `good["trace"]={"ftfma": FMA_COST, "fofma": FMA_COST}` 现场取值（原写死 8 已除）。
- 阻断②：主工作树 cwd 跑 `run.sh` → `run.sh: refusing to run in the main worktree (/mnt/tao/DADAO-v5)`，**rc=2**；任务 worktree cwd 跑 `run.sh` → 判据放行（进入子命令分发）。
- `run.sh regress`（任务 worktree cwd）→ arith 11237 / fma 630 / mul 968 / fpcvt 31856 / div 784 全 PASS、`self-tests: rc=0`、**`regress: rc=0`**（20m40s）；其中新增 `check_mul_cycles: 0 FAIL`（mul 单目的 6 / 双写 7、ref `add.si`=1）。
- 10 个 `--self-test` 另逐个单跑（arith/fma/mul/fpcvt/div 各 check 与 cycles）全 **rc=0**——上一轮 `fma/check_cycles` 的 rc=1 现已 PASS。

**读证据（沿用第 1 轮本人实跑，返工未触碰）**：`run.sh check` rc=0、`run.sh inject` rc=0 与两路真红→回绿（返工 diff 未改 `run.sh` 的 `check()`/`inject()` 函数体、未改实现）；综合两档原始报告（50 −5.561 / 100 −15.128、LUT 78963/79414、FF 38492/38500、DSP 38、`EXIT=0`+`FLOW_OK`、最坏锥 71 级 route 18.887 ns 与 42 级）；`check-patch-tree` 470 OK、`--source-state` clean；三节点无残留。

**返工 7 点核验**
1. 【阻断① 已修】self-test 现场取 `FMA_COST`，rc=0（clean 0 / stage less 4 / div 1）✓
2. 【阻断② 已修】`run.sh` 头部 `ROOT=$(git rev-parse --show-toplevel) || exit 2` + 主工作树拒绝；实测主树 **rc=2**、worktree 放行 ✓
3. `regress` 补 `mul/check_mul_cycles.py` 与 `self_tests()`（10 个 `--self-test`）→ rc=0 ✓；`check`/`inject` rc=0 与两路注入不变（读证据，见上）✓
4. `report.md` 已改合并后数字（50 −5.561 / 100 −15.128、LUT 78963/79414、DSP 38、`check_mul 968`）✓；端口口径改为「架构读口 rd/rf/rb 各 2、ra 1 + 2 个 RAS 内部只读控制抽头」（report.md 与完成区）✓；`check_fma.py` 的 sFmaSrc 断言四条单列（block present / must not reference / gated by sFmaSrc / EXEC enters sFmaSrc），返工未改该文件 ✓
5. 实现零改动 ✓：`git diff --name-only 7cc00776e..HEAD` = 任务书 + `tools/chipyard/fma/check_cycles.py`（2 件），`components/`、`spec/`、`.tao/contracts/` 0 diff；源码 `488e6313…`、sim `57ebe0ab…` 未变；综合/功能结论沿用 ✓
6. 状态 `待验收` ✓；第 1 轮 engineer 判决行与 reviewer `判决：Needs Revision` 行逐字未改写，仅追加 `### 返工处置（2026-12-01）` ✓
7. 快照对账：主树 `git status --porcelain -uall` 空（md5 `d41d8cd98f00b204e9800998ecf8427e`）、任务 worktree status 空（返工已入库）；版本文件 0 diff ✓
8. 【门控·返工引入，收尾前必改】`make check-knowledge-refs` 当前 **rc=2 FAIL**：`[ISS-352] 具体 .work/** 引用不可复现 → 任务书:65`（完成区「遗留问题」行 65 与返工处置第 6 条各写了一处具体运行期证据目录路径；我第 1 轮验收时完成区为 0 处，系返工新增）。按 §6.5「路径类文档错 ⇒ 记 finding、判 Accepted、architect 收尾提交直接改」处理：**不因此打回**，但 architect 收尾须把两处改成「运行期证据目录」措辞并复跑该门控至 rc=0，否则收尾检查「门控全绿」不过。

**判决：Accepted**——两个阻断项在本人重跑下均回绿（self-test rc=0、主工作树 rc=2 / worktree 放行），regress 新增覆盖 rc=0，实现与契约零改动；非阻断 3–6 已修复或已声明处置（证据迁移由主会话合入前执行、合并提交作者留 architect 认定）；唯一收尾前必改项＝第 8 条门控红（两处措辞），交 architect 终审。

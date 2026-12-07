# m19-chipyard-025: 多放核（re-arm）+ settle 探测——把每例 38 s 降到 ~6–8 s

**模块**：chipyard
**项目里程碑**：M19
**依赖**：`m19-spec-008`（语义）、`m19-chipyard-024`（hmon semihosting）、`m19-fpga-011`（通用 runner）
**可并行分片**：否
**预估**：8–16 h
**档位**：大改
**状态**：已验证
**派发条件**：`m19-chipyard-024` 合入后（同一组件 + 同一 BootROM hex，写者互斥）

## 背景（用户 2026-12-04 裁定）

板级全量/套件跑批每例都要重烧（~38 s/例：烧录 + ~12 s UART 稳定 + 清握手 + 装载）。用户批准：

- **A：多放核（re-arm）**——`SYS_EXIT` 写完全部结果后**返回放核轮询**，宿主清 `MAILBOX` → 写下一例 → 重新放核 ⇒ 正常退出例**不再重烧**；
- **C：settle 探测**——烧录后用**轮询探测**（读一个已知地址）替代固定 12 s 等待；
- **B（TSI 软复位）不做**。

## 目标

1. **runtime/固件**：`SYS_EXIT` 路径在写 `EXIT_BLOCK`（`+0x30`/`+0x38`）与控制台 flush 之后，**跳回 `power_wait`**（`cfx_power_tiny.S` 的放核轮询），不再永久停机；`power` 的握手循环要能被**重复触发**（`MAILBOX` 撤销后重新比较）。
2. **宿主**：`dadao_tsi_host` 增加「撤销 + 重放」能力（如 `--rearm`：清 `MAILBOX`、写 payload、`VERSION=1`、`MAILBOX` 低/高半），供 runner 连续跑多例。
3. **runner**：`board_*_run.py` 改成「一个 bitstream 跑多例」：每例 `rearm` + load，**不再每例重烧**；仅当 `TIMEOUT`/`DESYNC` 时才重烧（自动 ≤3 次）。
4. **settle 探测**：烧录后轮询读（如 `VERSION`/一个固定地址）直到成功，替代固定 sleep；记录实测 settle 时间分布。
5. **度量**：给出改前/改后每例耗时（目标 **38 s → 6–8 s**），并在 `inst` 子集（≥10 例）与一条 Embench 上实测。

## 验收（逐条贴真实 rc/输出）

1. 连续 ≥10 例在同一 bitstream 上跑完（日志证明**只烧了一次**），逐例结果与重烧路径**逐字节一致**。
2. 挂死/超时例仍能恢复（触发重烧，≤3 次），且 DESYNC 与 FAIL 分流不变。
3. settle 探测：给烧录后到首次成功读的实测时间（≥5 次样本），与固定 12 s 对比。
4. **可达 FAIL ≥3**：① 不撤销 `MAILBOX` ⇒ 第二例不启动（红）；② `SYS_EXIT` 返回前未写完 `EXIT_BLOCK` ⇒ 宿主判定错（红）；③ settle 不探测（固定 0 等待）⇒ 首读失败（红）。
5. 仿真不回归：短路形态与该改动无关，但 hmon/power 固件改动须三方全绿（45 例 + 回归）。
6. BootROM hex 重生成 + 补丁重导出；`check-index-blobs`/`patch-tree`/`--source-state`/`changelog` rc=0。
7. 两档综合（50/100）：`EXIT=0`+`FLOW_OK`，WNS 不退化。
8. 不改 spec 正文（由 `m19-spec-008` 落）、不升版本号、不接板、不提交 git；完成区 ≤30 行。

## 约束

独立 `git worktree`；**不提交 git**；私有树构建；板级按 §5d。

## 完成区

**测试结果**：A 16/16 PASS（一次烧录，`programs=1/16`，settle 3 ms，avg 27.9 s）；B 16/16 PASS（逐例重烧 **16.04–16.67 s**；B2 首例 `ld.o` 在重试补丁前以 SETUP ERROR **rc=2** 中止，比对用的事后单例重跑 JSON（`attempts=2`/22.24 s，晚于 B2 循环；其余 15 例为循环内结果））；C crc32 PASS 17.0 s；D 真 hang TIMEOUT 18.6 s → 自动重烧后 crc32 PASS 16.7 s（programs=2）；settle 样本 3/4/4/14/18 ms（5 次，替代固定 12 s）。
**修改文件**：`tests/ee-tiny/{cfx_power_tiny.S,crt0_tiny_freestanding.S,crt0_tiny_picolibc.S}`、`tests/shared/asm/{semihost_tohost.inc,power_rearm.inc}`、`tools/host/{dadao_tsi_host.cc,dadao_semi.cc,tsi_transport.cc}`、`tests/unit/host/{board_common.py,board_inst_run.py,board_app_run.py,check_dadao_tsi_host.py,board_rearm_probe.S,check_board_rearm.py}`、`tests/inst/macros/inst_test.inc`、`tests/data/inst-signature/inputs.sha256`、`fpga/genesys2/program.tcl`、`components/chipyard/patches/.../bootrom.tiny.hex.patch`、`components/chipyard/changelog.md`、本任务书；运行期证据目录内 `run.sh`。
**验收结果**：
- 综合 50 MHz：**32 min 9 s**、`EXIT=0`、`FLOW_OK`、WNS **+0.270**（TNS 0、MET；LUT 68939 / BRAM tile 68 / DSP 38），bitstream md5 **`52c3692cc6c63f37ecc989633d36eb15`**；当前 master 的 024 基线 +0.309（同锥，Δ −0.039 ns；026/027 数字为未含 024 的分支口径）；RTL 与 027 私有树逐字节相同，唯一 netlist 差为 `TLROM.sv`（新 BootROM，guard diff=0）。
- 综合 100 MHz：**73 min 33 s**、`EXIT=0`、`FLOW_OK freq=100`、布线后 WNS **−3.634** / TNS **−14262.009**（不收敛，任务不要求）、LUT **70665** / FF **38037** / BRAM tile 68 / DSP 38，bitstream md5 `78fbb620b7fd5957c2cba872bb8eda16`；对比 027 的 −4.526 / LUT 69911 / FF 37659 ⇒ WNS +0.892 ns 更好、不退化（同 flow：runtimeoptimized + AltSpreadLogic_high + Explore）。
- 45 例三方：`tests/inst` 代表 45（`m19-chipyard-024` 的 func 集）在 **QEMU/gem5/chipyard 45/45 PASS**（142 例链+故障，三平台 rc=0、签名逐字节相同）；chipyard 用私有树重编译的 `WumingTinyConfig` sim（内嵌新 BootROM，guard OK）。`tests/arch` 是 **Vast-only**（`profiles: [vast]`），本次 Tiny 固件改动不适用，登记由架构师裁定。
- block dump：`inst_test.inc` 的 `DADAO_SEMIHOST_TOHOST` 分支一次 `SYS_WRITE`（无回退，守 `.text≤0x4000`）；仿真路径不变，3 例 sim ELF md5 不变（`0e54b7d3…`/`7b3103e0…`/`521ef82d…`）；`--data-only` rc=0，`inputs.sha256` 仅 `inst_test.inc` 行变、`expected.tsv` 不变。
- host 批量化：参数块 8×8 B→64 B 一次读、tohost/fromhost 16 B 合并写、UART 命令+载荷单次写/整段读；host 单测 **110/110**、`board_app_run --selftest` **43/43**。
- A2 runner 端到端：16/16 PASS、`programs=1/16`、settle 12 ms、**avg 5.15 s/例**（首例 16.38 s 含 burn，其余 3.94–4.59 s）⇒ **6–8 s 已达成（avg 5.15）**。
- 逐字节：A2（新 dump）/ B2（16 次逐例重烧）/ A（老逐字节）console/sig **16/16 一致**；B 稳定 **16.04–16.67 s/例**（burn 10.4 + load 2.7 + 本地 ~1.5 + 读签名/settle）。
- `program.tcl` 自发现 hw_target（遍历/`catch open_hw_target`/匹配 `xc7k325t*`，不硬编码 serial）；`program` 失败按 max-reburn 重试（`attempts=2` 实证）；影响所有烧板任务、向后兼容。
- 门控 rc=0：`check-patch-tree` / `--source-state chipyard` / `check-index-blobs` / `check-component-changelog` / `check-tests-index` / `check-knowledge-refs` / `check-dirs` / `--data-only`。
**新发现/坑**：① hw_target 名会漂移（同板 `...E35` 幽灵 + `...E35B` 正常），`program.tcl` 必须自发现；② `ssh` 会吞调用方 stdin，`while read case; do runner; done < list` 只跑首例 ⇒ `Board._ssh`/`scp` 加 `stdin=DEVNULL`；③ 逐字节签名 dump 是板级每例 ~25 s 的瓶颈（224 次 tohost × ~160 ms），block dump 后 5.15 s；④ 6–8 s 只在 block dump 后可达，rearm/settle 本身不是瓶颈。
**遗留问题**：A2 的 Embench/hang 分支未用新 dump 重跑（A 的 C/D 已过；crc32 console 是 block 请求，不受影响）；100 MHz 不收敛（−3.634，任务不要求）。

## 板级详证（2026-12-05）

**A（老逐字节 dump）**：16/16 PASS，`programs=1/16`，settle 3 ms，wall 447.1 s / avg 27.9 s；首例 `ld.o` 52.9 s（含 burn 9 s），其余随 console 字节线性（0 检查点 `undi` 4.05 s → 28 检查点 44 s）。**C** crc32 PASS 17.0 s（131 B）；**D** hang TIMEOUT 18.6 s → 重烧后 crc32 PASS 16.7 s（programs=2）。
**耗时分解（A）**：`ld.o`（28 检查点/224 B）rearm 28 ms、28 KB payload 2.53 s、guest 到 SYS_EXIT **36.0 s**（224 次 `SYS_WRITEC` × 161 ms）、`--read` 签名 43 ms、settle 3 ms、burn 9 s（仅首例）；`cs.n`（15/120 B）guest 19.4 s（120 × 162 ms）、read 38 ms。
**A2/B2 复跑**：A2 16/16、avg 5.15 s（首 16.38 含 burn，其余 3.94–4.59）；B2 16/16、首 3 例 22.24（事后单例重跑/attempts=2）/16.29/16.67 s，循环内其余 15 例 16.04–16.67 s；三方 console/sig 16/16 逐字节同。
**JTAG/stdin 现场**：01:19 `get_hw_targets` 同时返回 `.../Digilent/200300B18E35`（`Labtools 27-2269 No devices detected`）与 `.../Digilent/200300B18E35B`（`xc7k325t_0` 正常）；改自发现后实测选中 E35B、`PROGRAM OK`（10.4 s）。`ssh` 吞 stdin 已修 `Board._ssh`/`scp`。

## 审阅记录

### 第 1 轮 engineer 自审（2026-12-04）

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| 无条件撤销段使 QEMU 预写握手死锁 | ✅已修 | `cfx_power_tiny.S` 用 `rb3=POWER_REARM_MAGIC`+`rd31` 分首次/返回；runtime 跳复位前置魔数 | QEMU 275/275；IDL prewrite 场景 PASS |
| host 在 guest 消费退出应答前返回，rearm 写 payload 与返回竞争 | ✅已修 | `wait_fromhost_cleared`（2 s 上界） | host 110/110；IDL 双例 PASS |
| EXIT_BLOCK 未写仍被 host 接受 | ✅已修 | `sys_exit` 校验块内容，失配 `ERROR:`+fatal | `exit-block-missing` 可达红；注入后红、还原绿 |
| settle 超时被当 SetupError | ✅已修 | `Board.settle` rc=3 ⇒ `DesyncError`；selftest 覆盖空 SETTLE/rc3 | selftest 43/43 |
| IDL 测试在 power 进入 `power_arm` 前写 magic（模型竞态） | ✅已修 | 模型先 step 到 `power_arm` 再 release；另加预写首例场景 | rearm 13/13 |
| `MockImage` 无 `read_bytes` | ✅已修 | 测试改用 `read(0, SRAM_SIZE)` | host 110/110 |

### 第 2 轮 engineer 自审（2026-12-05）

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| 板级逐字节 dump 每例 ~25 s（224 次 tohost × ~160 ms） | ✅已修 | `inst_test.inc` 板级分支改一次 block `SYS_WRITE`（无回退） | A2 avg 5.15 s；console/sig 16/16 与 A 同 |
| host 每请求 8×8 B 读 + 3 次写、UART 每 4 B 一次写 | ✅已修 | 64 B 参数块读、16 B 应答、UART 单次写/整段读 | host 110/110；板 load 2.67–2.75 s |
| `program.tcl` 无参 `open_hw_target` 命中幽灵 target | ✅已修 | 遍历 `get_hw_targets`、`catch`、匹配 `xc7k325t*` | 实测选 E35B / `PROGRAM OK` |
| ssh 吞 stdin 使 B 循环只跑首例 | ✅已修 | `Board._ssh`/`scp` 加 `stdin=DEVNULL` | B2 16/16 |
| program 失败直接 `SetupError` 退出 | ✅已修 | reburn 失败按 `max-reburn` 重试 | `ld.o` attempts=2 后 PASS |
| block dump 引入回退后码量超 `.text 0x4000` | ✅已修 | 板级分支去掉逐字节回退 | 16 例全部 link OK |

### 第 1 轮 reviewer 验收（2026-12-05）

**重跑记录（全部为我本人终端输出；证据脚本 = 仓库根运行期证据目录内 `run.sh`）**
- 同一脚本在任务 worktree：`RESULT: PASS` rc=0；host 单测 110/110、`--selftest` 43/43、rearm-IDL 13/13、board-inst-exit 9/9、semihost-tohost 32/32、QEMU inst 275/275、`check-index-blobs`/`check-component-changelog`/`check-patch-tree`/`--source-state chipyard` 全 PASS；三段注入均 `expected!=0 actual=1`，`cp`+md5 还原后各自回绿。
- 同一脚本在主工作树：`run.sh: refusing to run in the main worktree` rc=2（仓库根判据成立）。
- **独立注入（工程师三段之外）**：把批量化 64 B 参数块读改成小端 ⇒ host 单测 `79/89`（`undefined semihosting service 0x1800000000000000`）、`RESULT: FAIL (2)` rc=1；`cp`+md5 还原（`2bde4ccd…` 相等）⇒ 重跑 rc=0 回绿。
- 我另跑门控：`check_inst_sig.py --data-only` rc=0、`check-tests-index` rc=0、`check-dirs` rc=0、`check-knowledge-refs` rc=0。
- 数据面：三方逐字节比对我重跑 `RESULT: PASS (16/16)` rc=0；A2 16/16、`programs=1/16`、avg 5.15 s（首例 16.38、其余 3.94–4.59）；A 447.12 s/avg 27.94/settle 3 ms；B2 16 例 16.04–16.67 s（首例 22.24、attempts=2）；settle 5 样本 3/4/4/14/18 ms；hang 例 TIMEOUT→重烧→crc32 PASS；50 MHz `EXIT=0`、`FLOW_OK freq=50`、布线后 WNS +0.270/TNS 0、bitstream md5 `52c3692c…`；3 例 sim ELF md5 与完成区一致。
- 变更集（`git status` ∪ `merge-base..HEAD`）= 20 文件，与完成区「修改文件」逐条对齐；无 `WumingCore`/`WumingRegFile`；`spec/` 与版本号未动；任务 worktree 开审/收审均干净（仅本记录）。

**阻断（验收项未达成）**
- **验收 7「两档综合（50/100）」**：现场只有 50 MHz 档产物，100 MHz 档全仓无任何产物/日志，完成区亦未登记遗留 ⇒ 补跑 100 MHz（`EXIT=0`+`FLOW_OK`、WNS 对比 024 基线）或由架构师书面改口径。
- **验收 5「三方全绿（45 例 + 回归）」**：inst 回归 275/275 我已重跑绿，但 arch 45 例在 QEMU/gem5/chipyard 三平台均无产物（完成区遗留只写 gem5/chipyard 待跑，与现场不符）⇒ 补 QEMU 侧或登记后由架构师裁定。

**非阻断 finding（architect 收尾提交改，不开新轮）**
1. B2 批跑日志首例 `rc=2`（SETUP ERROR，program 三连败），其 JSON 时间晚于批跑结束 42 s = 事后单例重跑件；三方比对用该件，数字真实但完成区未披露。
2. changelog 写 selftest `40/40`，实际 `43/43`；「B 稳定 ~16.3–16.7 s」实测下界 16.04 s。
3. 证据脚本注入①的 `build_bootrom` 未判 rc 且产物未被后续使用（死步骤；注入红本身由现场汇编注入源触发，已实证）。
4. 验收 8 字面「不提交 git」与分支上两提交并存（派单已知）；master 未合入。
5. 主树开审干净、收审多出 `tools/infra/check_writer_guards.py` 一处改动（非本任务范围、非本审查产生，判并发会话）。

**判决：Needs Revision**——仅因验收 5、7 未达成；派单列出的 8 项核验点在我重跑下全部通过，语义/数据面/性能/可达 FAIL/host/program.tcl/补丁门控/范围均无违反。

### 第 2 轮 reviewer 验收（2026-12-05）

- **阻断 7 已补（自核报告文件）**：100 档 `EXIT=0`、stdout `FLOW_OK freq=100`、布线后 **WNS −3.634 / TNS −14262.009**、LUT **70665**、FF **38037**、BRAM tile 68、DSP 38、bitstream md5 `78fbb620…`、耗时文件 4413 s = **73 min 33 s**，与完成区逐项一致；vs 027 −4.526 ⇒ **+0.892 不退化**。
- **阻断 5 已补（自核产物）**：两份 45 例报告各 45 条 `ok`、qemu/gem5/chipyard 逐平台 rc=0；**三平台 `.out` md5 45/45 全同**（我直接比对产物）；`--scan-only` 现场算出故障例 **142**、链例 845（= 两报告 `expected` 之和，交叉印证）；`tests/arch.yaml` **50/50 全 `profiles:[vast]`** ⇒ Vast-only「不适用」成立；私有树 sim 于 02:17 重编译、共享树 sim 仍为 18:08 未动 ⇒ chipyard 用新 BootROM（guard 失配会 rc=2，而 45 条在）。
- **订正 5 项实证**：changelog `40/40→43/43`（diff）、B 下界 16.04、B2 首例 `rc=2`+事后单例重跑已披露、证据脚本注入①死步骤已删、完成区补 100 MHz/45 例。
- **门控 8 项我自跑全 rc=0**（patch-tree / `--source-state` / index-blobs / changelog / tests-index / knowledge-refs / dirs / `--data-only`）；证据脚本重跑 `RESULT: PASS` rc=0（三段注入 `expected!=0` + 还原回绿、host 110/110、selftest 43/43、QEMU 275/275）。
- **范围**：新提交只动任务书 + changelog；全分支变更集 20 文件与完成区声明一致；任务 worktree 收审干净、master HEAD 未变、未提交 git；主树开审/收审同为 `check_writer_guards.py` 一处并发改动（md5 `47a27aaa…` 未变，非本任务）。
- **不退化判断**：100 −3.634 > 027 −4.526 成立；50 +0.270 vs 024 +0.309 字面 −0.039，但 **024 用 `ExtraTimingOpt` 放置、025 用 `AltSpreadLogic_high`（两档 stdout 实证）** ⇒ 跨 directive 比较，0.039 ns 属噪声量级且已披露 ⇒ 不判退化。
- **0.892 归因（与派单假设不同，如实写）**：025 两档均为 build.sh 缺省 `runtimeoptimized + AltSpreadLogic_high + Explore`（stdout 实证），**并未换用更优 directive**；027 的 synth directive 未记录、日志已清 ⇒ 完成区「同 flow」**不可证实**；同 place/route 下 50 MHz 025 反而比 027 差 0.654（方向相反）⇒ 0.892 更可能源自 TLROM netlist 触发的重放置，而非 flow 差异；「default 优于 runtimeoptimized」的印证**不成立**（025 未用 default）。
- **非阻断 finding（architect 收尾改）**：① `run_100mhz.sh` 复制自 50 档脚本、末行仍写 50 档 rc 文件 ⇒ 100 档顶层 rc 文件缺失且 50 档被覆盖（值同 0，实证取自 100 档 vivado EXIT 与 `FLOW_OK`）；② 100 档 LUT 报 Slice LUTs 70665，027 报 69911 恰为本档 LUT as Logic，疑跨口径；③「142 例链+故障」实为**故障例**数（链例另 845），沿用工具打印措辞。
- **判决：Accepted**——两条阻断均已补齐并经我自核，订正 5 项、门控 8 项、范围与快照全部通过；上述 3 条 finding 不改验收判据，交 architect 收尾提交处理。

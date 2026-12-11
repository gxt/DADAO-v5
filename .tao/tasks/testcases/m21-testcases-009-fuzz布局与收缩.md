# m21-testcases-009: 随机差分——固定槽位布局 + `swym 0` 收缩

**模块**：testcases
**项目里程碑**：M21
**依赖**：`m21-testcases-008`
**可并行分片**：否（`layout.py`/`shrink.py` 单写者）
**预估**：6–8 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地

## 背景

调研 §5 的方案：一条随机程序 = 固定布局镜像（每条指令一个 4 B 槽，`ENTRY+4*i`），prologue 置寄存器/数据区，主体随机流，epilogue 写结果缓冲 + 退出码；收缩 = 槽替换为 `swym 0`（地址不变、无副作用），delta-debugging。生成物只落运行期证据，`tests/fuzz/` 只存代码/种子。

## 范围

1. `tests/fuzz/layout.py`：槽位、prologue/epilogue、数据区与结果缓冲布局；按 `tests/ee-tiny/runtime.yaml` 与 `contracts/machine.yaml` 计算**数据上界**（256 KiB RAM 窗口内），地址全绝对常量。
2. `tests/fuzz/manifest.py`：种子 → 镜像/清单/哈希（JSON）；落运行期证据目录。
3. `tests/fuzz/shrink.py`：`swym 0` 槽替换 + 标准 delta-debugging（按块/单条、自后向前），判据由调用方传入（trace 是否仍发散）。
4. 冒烟：生成 10 个镜像，QEMU 能跑完并给出退出码（不比对语义，先证明布局可执行）。

## 验收

1. 10/10 镜像在 QEMU 上正常退出（退出码 = 例号哈希，可复现）。
2. 收缩：对一个**人造发散**用例（改一条指令的期望 trace）能缩到最小槽；给出收缩前后长度与槽号。
3. 注入：关闭收缩/改 `swym` 槽号 ⇒ 断言 FAIL；`cp`+md5 还原回绿。
4. 不写 `.S`/`.yaml` 到 `tests/inst/`；生成物只落运行期目录；不改 `spec/`/`contracts/`；不提交/不 push。
5. 完成区 ≤30、无运行期路径。

## 完成区

**测试结果**：证据脚本 10/10 PASS（rc=0）；test_layout 5/5、test_shrink 5/5、既有 test_rules 30/30；smoke 10/10。失败原因：无。
**修改文件**：新增 `tests/fuzz/layout.py`、`manifest.py`、`shrink.py`、`smoke_tiny.py`、`test_layout.py`、`test_shrink.py`；证据脚本落运行期证据目录的 `run.sh`。
**验收结果**：
- 10/10 镜像 QEMU 正常退出，退出码 = 例号哈希（57/48/252/88/69/175/176/159/63/214），每例连跑 2 次一致；两次独立生成的清单逐字节相同；每例结果缓冲 24 B 且两次一致。
- 布局：槽位恒为 `ENTRY+4*i`（prologue 32 槽 + 主体 256 槽）；数据区 = 镜像窗口末..栈+guard 之下的 16 KiB（在 256 KiB RAM 内）；结果缓冲复用 signature 区、退出块复用 `+0x30`。
- 收缩：人造发散（槽 187 的期望 trace 改 1 位）256 槽 → 1 槽，kept=[187]（绝对槽 219，地址 0xffffff00236c），calls=16，1-minimal=True。
- 注入 A（关收缩）：报告 256→256、rc=1；cp+md5 还原（md5 前后一致）后 rc=0 回绿。
- 注入 B（swym 槽错位）：缩到 kept=[186]、rc=1；还原后 kept=[187]、rc=0；md5 前后一致。
- 未写 `tests/inst/`、未改 `spec/`+`contracts/`；未提交/未 push。
**新发现/坑**：
- `set.ow` 把其余 48 位置 1（`set.zw` 置 0），装常量必须 `set.zw + or.w`。
- rrii 偏移只有 12 位有符号（±2 KiB）：基址寄存器要先指到目标附近。
- `signature.inc` 的 `SIG_ARG_TAIL=0x7F8` 放 3×8 B 参数块会越过 0x800 区；本实现按结果区容量末尾放参数块。
- `swym N≠0` 仍无架构副作用（只加时延），故「改 swym 槽号」注入只能错位替换槽，不能改 N。
**遗留问题**：smoke 主体只开寄存器类指令；访存/控制流/异常流按调研 §5.3 由后续任务在同一布局上开启；真实 trace 判据（IDL/QEMU）由后续差分任务注入 `shrink(still_fails=…)`。

## 审阅记录

#### 第 1 轮 engineer 自审

审查范围：6 个新增文件的逻辑/边界/防造假；方式 = 逐行审查 + 现场跑证据脚本 + 注入/还原。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| `set.ow` 语义是「其余 48 位置 1」，初版用它拼地址 ⇒ 寄存器高位污染 | ✅已修 | `layout._imm64` 改 `set.zw` + 逐 wyde `or.w` | 11 字原型 QEMU rc 由 1 变 42 |
| rrii 偏移为 12 位有符号（±2 KiB），初版向数据区中心写 0x2000 偏移越界 | ✅已修 | 基址 rb2 指向数据区中心，偏移只用 0/8 | smoke 10/10（越界会 CFXMEM，拿不到期望退出码） |
| epilogue 末尾 `0x00000000` 无法解码回 opcode，manifest 闭环报错 | ✅已修 | 末字改 `swym 0` | manifest.verify 0 problem |
| `--repeat 0` 使 rcs/blobs 为空集，`all()` 恒真会假绿 | ✅已修 | argparse 拒绝 `--repeat < 1` | 现场 rc=2 且打印用法错误 |
| manifest.verify 未校验 exit_code 与例号哈希、body_offset 的一致性 | ✅已修 | 增两项校验 | verify 0 problem |
| 注入判定原用 `git diff --name-only`，新文件未跟踪 ⇒ 恒空 ⇒ 断言不可达 PASS | ✅已修 | 改用 md5 前后不等 + rc≠0 + 报告内容断言 | 注入 A/B 均 PASS，还原 md5 相等 |
| test_shrink 把首次 judge 调用（初始全量）误当首个删块候选 | ✅已修 | 取首个长度 < 全量的候选 | 「自后向前」断言通过 |
| 槽数上限检查写成「槽数 ≤ 0x4000」且文案是 64 KiB，语义错 | ✅已修 | 改「4×槽数 ≤ image_window」并集中 epilogue 常量 | layout.load 自检通过 |

无未修 finding；状态置「待验收」。

#### 第 1 轮 reviewer 验收

**重跑记录**（命令均在任务 worktree 仓库根执行；证据脚本 = 运行期证据目录内的 `run.sh`，无参数）：

1. `run.sh`：`run.sh: 10 PASS / 0 FAIL`，rc=0（94 s）；在主工作树执行按判据拒绝，rc=2。
2. `python3 tests/fuzz/test_rules.py` → `Ran 30 tests` `OK` rc=0；`test_layout.py` → `Ran 5` `OK`；`test_shrink.py` → `Ran 5` `OK`。
3. reviewer 独立跑 `smoke_tiny.py --seed 21000 --count 10` → 10/10，清单 md5 `1deb4663…` 与 `run.sh` 两次产物逐字节相同；`--seed 777` → 清单 md5 `0288f852…`（不同种子不同）。退出码 57/48/252/88/69/175/176/159/63/214，每例 2 次一致，结果缓冲均 24 B。
4. ELF entry = `0xffffff002000` = 派生 entry；raw 1272 B = 318 槽 = 32+256+30，镜像字节 == 清单字流（smoke 内建断言）。
5. 布局独立重算：entry+window = `0x34000`，sp−stack−guard = `0x38000`，size 0x4000（16 KiB）全在 RAM `0x00000..0x40000` 内；末槽 `0x247c`、epilogue 末 `0x2540` ≤ 窗口末；结果缓冲 `0x1000..0x1800`、退出块 `0x30..0x40` 与镜像/数据区/dump 互不重叠。解码 prologue：rb2 = `0xffffff036000`（数据区中心）、rb3 = result_base，store 目标 `0x36000`/`0x36008` 均在数据区内，prologue 恰 32 槽且逐字可解码。
6. 收缩：`shrink()` 终止时粒度=槽数（逐槽试删全失败才 break）且末尾对每个保留槽单删复核 ⇒ 1-minimal 由实现保证并实测；构造双因用例——合取（槽 3+40）64→2 保留 {3,40}，析取 64→1；随机判据 200 组独立复核 0 违例。`materialize` 只把非保留槽写 `swym 0`，长度/地址不变。
7. reviewer 独立注入（`cp` 备份 + md5）：A 改 `layout.data_end = guard_base - 0x1000` ⇒ `run.sh` rc=1（数据区 0x3000、`test_layout` FAILED）；B 改 `slot_addr = entry + 4*i + 4` ⇒ rc=1（`test_layout` FAILED）；还原 md5 `407e8578…` 相等，`run.sh` 回 `10 PASS / 0 FAIL` rc=0。
8. 范围：`git status -uall` 仅 6 个 `tests/fuzz/*.py` 新增 + 本任务书修改；`tests/inst/`、`spec/`、`contracts/` 0 变更；HEAD = 基线 `5ed799699`，远端无该分支（未提交/未 push）；完成区 18 行、全文无运行期路径；全部改动文件 md5 与审查开始时快照一致。

**判决：Accepted**（验收 1–5 与全部硬约束在 reviewer 自己的重跑下通过；无阻断项。「smoke 主体只开寄存器类指令」已在遗留问题登记，属后续任务范围。）

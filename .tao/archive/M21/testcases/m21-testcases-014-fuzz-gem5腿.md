# m21-testcases-014: 随机差分——gem5 腿

**模块**：testcases
**项目里程碑**：M21
**依赖**：`m21-testcases-011` + gem5 trace producer（`m21-gem5-003`）
**可并行分片**：是（`legs/gem5.py` 与 015 文件不交）
**预估**：3–4 h
**档位**：小改（复核 ≤20 min）
**状态**：已验证
**执行环境**：本地

## 背景

gem5 SE 已有逐指令 trace producer（`m21-gem5-003`）。本件把 fuzz 镜像接进去，做 IDL↔gem5 差分（L3 抽样）。

## 范围

1. `tests/fuzz/legs/gem5.py`：镜像 → gem5 SE 运行 + trace/签名/退出码（复用 003 的 producer 与 `tests/ee-tiny/run_inst_tiny.py` 的 gem5 腿）。
2. `driver.py` 支持 `--engine gem5`；失败定位 `seq`+字段。

## 验收

1. 50 例 IDL↔gem5 逐字段一致；差异按 `known-diff` 显式登记。
2. 注入：改 gem5 侧一条 trace ⇒ FAIL 且定位；`cp`+md5 还原回绿。
3. 只改 `tests/fuzz/`；不改 `spec/`/`contracts/`；不提交/不 push；完成区 ≤30、无运行期路径。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` **rc=0（35 检查全 PASS，墙钟 65 s）**：50/50 例 IDL↔gem5 逐字段一致（seed 21014，repeat=2，jobs=核数×3/4=48，批跑 18.9 s；每例 316 条记录、合计 15800；两次运行 trace/签名逐字节一致）。known-diff 共 **50 处且只有 1 种**：`semihost-syswrite-rd8`（45 处 `dst`、5 处 `val`），与 QEMU 腿同一条登记；无未登记差异。
**修改文件**：`tests/fuzz/legs/gem5.py`（新增）、`tests/fuzz/legs/__init__.py`（腿清单注释）、`tests/fuzz/run.py`（`--engine gem5` + 入口态/参数/报表）、`tests/fuzz/test_gem5_leg.py`（新增，7 用例 OK）、本任务书。任务书写 `driver.py`，实际驱动是既有 `run.py`（未另建文件）。
**验收结果**：
- 入口态：同机探针两次扫描（store 基址 `rb63`/`rb62`）合并 254 槽、公共 252 槽逐槽一致，观测到 SE 入口只有 `rb1`(SP)/`ra0`(MRPTR,RACNT=0)/`rf0`(FCSR) 非零（另 251 槽为 0）；`entry.json` 供 IDL 起跑（`trace-format §2.2/§5`）。
- 注入 A（独立注入段）：改 gem5 侧一条 `val`（`seq=12`）⇒ `--compare-trace` rc=1 且打印 `seq=12 field=val`（`0x…3210` vs `0x…3211`）；`cp`+md5 还原（现场与备份逐字节相等）⇒ rc=0；默认段 trace md5 未变。
- 注入 B（独立注入段）：改 gem5 基线 trace `seq=120` ⇒ 3 例批跑 rc=1、恰 1 例 FAIL、打印「基线差分: seq=120 field=val」；`cp`+md5 还原（现场与备份逐字节相等）⇒ rc=0。
- 形状：`--check-trace` 对真 trace rc=0；删一条必需字段 ⇒ rc=1 且报「字段顺序/集合」；cfx 寄存器指令/错退出码 ⇒ 显式 FAIL。
- 回归：`test_gem5_leg.py` 7/7、`test_qemu_leg.py` 14/14、`test_coverage.py` 14/14、`test_idl_leg.py` 14/14、`test_trap.py` 11/11、`test_layout.py` 5/5、`test_rules.py`/`test_shrink.py` rc=0；`--report` 覆盖报表在 gem5 腿可用。
**新发现/坑**：① gem5 SE 只映射 ELF 段与栈，fuzz 的数据区/结果缓冲/退出块在段外 ⇒ 同一 `.o` 重链接覆盖 `[ram_base, guard_base)` 的单 PT_LOAD（QEMU 平坦 RAM 等价物），否则 unmapped-page fault；② SE 的 semihosting 只在 timed 配置挂接，Minor 在 SE 下 trap 读不到本指令前 store 的参数块（组件侧 wait 只覆盖 FS）⇒ 用 `--cpu-type timing`；③ SE 入口 SP 随 `argv[0]`/AT_EXECFN 字符串长度漂移 ⇒ 统一 `./run.elf` + `cwd` 起跑，探针入口态才能跨例复用；④ 探针必须转储 `rf0`/`ra0`（`layout.store` 只收非零寄存器名，本地按同一编码表补 helper）；⑤ timing 的 `stats.txt` 约 48 MB/次，跑后删除（证据只留 config/日志/trace）。
**遗留问题**：① SE 无 BootROM/hmon 固件与 cfx 寄存器面 ⇒ 含异常/trap/cfx 指令的流不能逐字段比（`run_case` 对清单 `cfx2*` fail-closed；trap-mode 012 不能接本腿）；② 只覆盖 `timing`（Minor SE 的 store→semihosting 可见性属组件侧缺陷，未改 `components/gem5`）；③ `--shrink` 仅 qemu；④ 50 例固定种子，扩大规模与 RTL 腿不在本件；⑤ SP 一致性仅三次独立探针背书、无差分背书（探针记录 SP 但本批镜像不读栈）。

## 审阅记录

#### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| 初始用 Minor+flat RAM 原 ELF ⇒ unmapped-page fault（数据区/结果缓冲/退出块不在 ELF 段内） | ✅已修 | 重链接覆盖 RAM 窗口的 PT_LOAD；`.text` 地址不变并核对入口 | 50/50 PASS；入口/退出码/签名正确 |
| Minor 在 SE 下 semihosting 读到旧参数块（SYS_WRITE 无输出、SYS_EXIT 码 0） | ✅已修 | 改用 `--cpu-type timing` 并在模块注释写明组件侧原因 | 签名 24 B、rc==清单退出码 |
| 入口探针只转储 252 槽（误把 rf0/ra0 当零寄存器） | ✅已修 | 只跳过 `rd0`/`rb0`；本地 `_store_reg` 支持 rf0/ra0 | 探针 254 槽、非零恰 3 槽 |
| SE 入口 SP 随 `argv[0]` 变化，单次探针不可复用（50 例中 19 例差 0x10） | ✅已修 | 统一 `--binary ./run.elf` + `cwd=<例目录>` | 50/50 PASS，repeat=2 trace 一致 |
| 注入自检用 IDL↔gem5 严格比较 ⇒ 恒被登记的 `rd8` 挡住，无法区分注入 | ✅已修 | 注入 A 比 gem5 自身、注入 B 走 `--reference-dir` 批跑路径 | 注入 A/B 均 FAIL 定位、还原回绿 |
| 探针/证据目录 stats.txt 每跑约 48 MB（50 例 4.8 GB） | ✅已修 | 跑后删 `stats.txt`，只留 config/日志/trace | 证据目录 45 MB |
| 死代码：`_json_sha`、`observe` 的未消费字段、cfx 断言前建目录导致误报 | ✅已修 | 删除死字段；守卫移到 `mkdir` 前 | `test_gem5_leg.py` 7/7、pyflakes 式人工复查无未用导入 |

#### 第 1 轮 reviewer 验收

**重跑记录（命令与退出码均为本人实测；证据一律指「仓库根执行运行期证据目录内的 `run.sh`」及 `tests/fuzz/` 下命令）**

1. `run.sh` 共跑 3 次：首跑 `rc=0、PASS=35 FAIL=0、墙钟 68 s`（注入 `CPU_TYPE=minor` 后 `rc=1、PASS=13 FAIL=22`，见 3）；还原后复跑 `rc=0、35/35、墙钟 54 s`。首跑现场统计：`records min=316 max=316 sum=15800`、`known=50`、`known-kinds=['semihost-syswrite-rd8']`、`known-per-case 50`、`repeat-sha-stable 50`、`entry-slots 254 / 非零 3`、`idl-traces 50 / gem5-traces 100`；注入 A `seq=12`、注入 B `seq=120` 均 `rc=1` 且打印定位、还原 `rc=0`，与完成区数字逐项相符。**主工作树**里执行同一 `run.sh` ⇒ `rc=2 refusing to run in the main worktree`（ISS-left-019 判据成立）。
2. 单测：`test_gem5_leg.py` `rc=0、7/7 OK（26.7 s）`；`test_qemu_leg 14`、`test_coverage 14`、`test_idl_leg 14`、`test_trap 11`、`test_layout 5`、`test_rules 30`、`test_shrink 5` 全 `rc=0`，全部日志 `skip=0`。三引擎冒烟 `--engine idl|qemu|gem5 --count 3` 均 `rc=0`；gem5 另带 `--report` ⇒ 覆盖报表已生成（完成区该句属实）。
3. **独立注入（两层）**：① 换 `seq=20`（＝数据区读回 `rd7` 那条，非 engineer 的 12/120）改 `val` ⇒ `--compare-trace rc=1` 打印 `seq=20 field=val`，拷回后 `rc=0、records=316 逐条全等`；② 产品级：把 `tests/fuzz/legs/gem5.py` 的 `CPU_TYPE` 改 `minor` ⇒ 重跑同一 `run.sh` `rc=1`（`batch-rc actual=2`、探针「输出 0 B != 2024 B」），`cp`+md5 还原（与注入前 md5 逐字节相同）⇒ 复跑 `rc=0、35/35`。
4. **known-diff 窄口径**：判定直接复用 `legs.qemu.KNOWN_DIFFS`/`classify_known_diff`。构造差异实测——同 `SYS_WRITE` 陷阱但 `dst` 换 `rd16` ⇒ `None`；同记录改 `exc` ⇒ `None`；换 `seq` ⇒ `None`；均未被吃掉。真实差异仅 `seq=307 field=dst` 1 处/例，report 现场统计 `50 处 = 45 dst + 5 val`，与完成区一致。
5. **入口态**：`entry.json` 254 槽、非零恰 `rb1`(SP `0xfffffffefec0`)、`ra0`(MRPTR `0xfffffffffff8`)、`rf0`(FCSR `0x7ff800007fc00000`)；我另用**第三个基址 `rb61`** 跑独立探针 ⇒ 253 槽与 `entry.json` **逐槽 0 差异**，互校判据非空非恒真。`ip`+0x10 篡改 ⇒ `rc=1`（初态确被 IDL 消费，非装饰）；`rb1`+0x10 篡改 ⇒ `rc=0`（本批镜像不读栈，见 finding ③）。
6. **重链接**：原 ELF 单 PT_LOAD 只有 `.text`（`0xffffff002000`、`0x4f8 B`），数据区在段外；重链接后 `readelf -lW` 实测单 PT_LOAD `0xffffff000000 +0x38001 RWE` 覆盖 `[ram_base, guard_base)` 且入口不变；原 ELF 直跑 ⇒ `rc=139`。每例 prologue 把 `DATA_PATTERN` 写进数据区并读回 `rd7`，gem5 与 IDL 在 `seq=20` 同为 `0x0123456789abcdef`（写→读通路实证，不需另造例子）。
7. **timing vs Minor 实据**：`se.py` 仅在 `timed and --semihost on` 挂 semihosting；组件 `semihosting.cc` 补丁自述 overlay 只覆盖 FS、`atomic/timing and SE are untouched`。我用同一重链接 ELF 对照：timing ⇒ `rc=122`（＝清单）＋24 B 签名＋`GEM5_EXIT_CAUSE=semi:ADP_Stopped_ApplicationExit`；minor ⇒ `rc=0`＋0 B＋`semi:0x0`（即旧参数块）。**覆盖结论**：根因与 `ISS-m21-001`（P1，FS 读方向，已由 `m21-gem5-010` 修 FS）同源，而 `ISS-m21-016` 只记了 **SE 写方向**不可达未门控 ⇒ 本件实证的 **SE 读方向**目前无 issue 记录；建议 architect 扩 `ISS-m21-001` scope 或补一条 P2、**不必新立任务**；不阻断本件（组件侧已列遗留②）。本条只给结论，未改台账。
8. **边界**：`git status -uall` ＝ 5 个文件（`tests/fuzz/legs/gem5.py`、`tests/fuzz/test_gem5_leg.py` 新增；`tests/fuzz/run.py`、`tests/fuzz/legs/__init__.py`、本任务书修改），`components/`、`spec/`、`contracts/` 改动 **0**；`git diff --cached` 空、`HEAD == 75649a311 == 基线`（未提交、未 push）；完成区 13 行 ≤30 且无运行期路径；审查前后 5 个文件 md5 逐一相同（注入全部还原）。`pyflakes` 本机未安装（未换命令冒充），以 AST 解析＋7 用例代替。

**判决：Accepted**——验收命令块在本人重跑下全绿、硬约束逐条守住；写入本记录后复跑 `make check-knowledge-refs` 为 PASS。

Findings（不阻断，交 architect 收尾改）：① `build_entry_state` docstring 写「合并后覆盖全部 256 槽」，实为 **254**（`rd0`/`rb0` 不转储）；② 台账 `milestones-m21.md` 中本任务仍落在「待开始」区、未移「进行中」（派单侧动作，非工程师范围）；③ 探针记录了 SP，但本批镜像不读栈 ⇒ SP 一致性只有探针三次独立观测背书、无差分背书（记为本腿局限，可在遗留④后补一句）。

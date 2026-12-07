# m19-fpga-012: 19 个 Embench-IoT 基准上板

**模块**：fpga
**项目里程碑**：M19
**依赖**：`m19-fpga-011`（通用板级 app runner）、`m19-testcases-016`（tohost 客户端寄存器保护）
**可并行分片**：否（板子独占）
**预估**：4–6 h
**档位**：中改
**状态**：已验证
**派发条件**：`m19-fpga-011` 与 `m19-testcases-016` 合入后

## 背景

用户 2026-12-04：M19 除 `tests/inst` 指令向量外，**`tests/ee-tiny` 上能跑的程序都要上板**。本任务负责其中一套。

- 套件：Embench-IoT 19 个基准（`aha-mont64`/`crc32`/`depthconv`/`edn`/`huffbench` 等）在 chipyard 上已有端到端门控，板上未跑。
- 现有仿真驱动：`tests/ee-tiny/run_embench_tiny.py`（chipyard/QEMU 上已跑通）
- 板级 runner：`m19-fpga-011` 提供的通用 app runner

## 目标

1. 用通用 runner 把本套件**全部**程序跑上板：逐例记录退出码、控制台、签名（如该套件有）、耗时、重烧次数。
2. **期望值来自仿真**：同一镜像/同一构建参数在 chipyard（或 QEMU）上的输出作为期望；逐字节比对（不是只看退出码）。
3. 分类加总：通过 / 真差异 / 已知红（有则登记 issue）/ 环境（DESYNC 等）；**不得静默跳过**任何一例。
4. 汇总：通过率、总耗时、平均、重烧次数；对失败例给最小复现。

## 验收（逐条贴真实 rc/输出）

1. 该套件全部程序均有记录（逐例目录或清单），计数加总 = 套件总数。
2. 通过例：控制台/签名与 chipyard 逐字节一致（抽 ≥3 例贴 md5）。
3. 失败例：给「期望 vs 实测」与最小复现；真差异登记 issue。
4. **可达 FAIL ≥1**：改某一例期望一字节 ⇒ 判 FAIL；还原回绿。
5. 板级按 §5d（最小载荷、`md5sum -c`、用完即清）；每例前重烧；自动重烧 ≤3。
6. 不改 RTL/spec/契约、不升版本号、不提交 git；完成区 ≤30 行；门控在**写完完成区之后**重跑。

## 约束

独立 `git worktree`；**不提交 git**；板子独占（与其它板上任务串行）。

## 完成区

**测试结果**：板上 Embench 19/19：`SUMMARY: PASS=19/19 FAIL=0 DESYNC=0 TIMEOUT=0 wall=552.0s`；均 attempts=1、每例前重烧、19 次 `PROGRAM OK`、0 额外重烧；通过率 100%，均值 29.1 s/例（-O2）。判据不是固定标记：每例 console 追加一行由 benchmark 自身结果派生的观测 `[obs result=… correct=… bsslen=… bss=…]`（19 例 md5 全不同），与 QEMU oracle 逐字节一致。
**修改文件**：无源码/RTL/spec/契约改动；仅本任务书（完成区/状态）。运行期证据目录（未入库）：`build_cases.py`/`verify.py`/`run.sh`/`program_settle.tcl`/`cases/`/`board-run/`/`host-build/`。
**验收结果**：
1. 19 例均有逐例记录（`board.json` 19 条 + `board-run/work/<case>/console.bin`），计数 = 源树实时发现的 19（无跳过）。
2. 控制台逐字节一致（抽 3 例：crc32 `bb507214…`、huffbench `76bdd8d0…`、xgboost `04121c1d…`；全 19 md5 见 `verify.log`，QEMU 现场重跑同值）。
3. 失败例：无。
4. 可达 FAIL（真实板级）：① golden 变异 `crc32 11433→11434` ⇒ `[FAIL] crc32-mutant exit=1/0 … | exit 1 != 0; console differs at byte 79`、观测 `correct=0`（rc=1）；② 改期望 1 字节 ⇒ FAIL（rc=1，指名 byte 0），还原（期望文件 md5 `35f2fcdf…` 未变）⇒ PASS（rc=0）。
5. §5d：远端 `md5sum -c` 全 OK；19 个 program log 各恰 1 条 `PROGRAM OK`（=Σattempts=19）；收尾远端目录 `gone`；bit md5 `f81eb882…` = 008 证据 `README.md5` **记录值**（非同文件自比）。
6. 未改 RTL/spec/契约、未升版本号、未提交 git；门控在完成区写完后重跑（见下）。
**返工记录（第 1 轮 reviewer）**：bit 基线改为读 m19-fpga-008 证据 `README.md5` 的记录值（原 `BIT`/`BIT_BASE` 同文件自比、恒真）；可达 FAIL：`BIT=<损坏副本>` ⇒ `[FAIL] bitstream md5 == …`，还原 ⇒ PASS。
**新发现/坑**：
- Embench 默认不打印：`support/main.c` 无输出，仅 DADAO `boardsupport.c` 三个 SYS_WRITE0 标记；结果经 `return !verify_benchmark`。`embench_include/stdio.h` 声明所有 printf 都在未启用的调试宏内 ⇒ 旧「三标记」控制台对结果零区分力。
- 观测行含 BSS 指纹，必须做**整布局对齐**：picojpeg 的 `g_pNeedBytesCallback` 是函数指针，sim/board 代码地址差即令指纹不同；sim 端惰性前缀/后缀 pad 对齐 `verify_benchmark` 与 `__bss_start` 后 19 例全等（picojpeg 由红转绿实证）。
- 008/009 bitstream 无 024 的 hmon 转发，board 构建走 tohost 客户端；board ELF 中 `trap` 指令数 = 0。
**遗留问题**：仅 `-O2` 一级（套件计数 = 19 程序；`-O0` 未上板）。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 初版判据 console 恒为三个固定标记（19 例同 md5），对 benchmark 结果零区分力 | ✅已修 | 证据构建用 instrumented `main`（benchmark 源不改）追加 `[obs result/correct/bsslen/bss]`；verify 断言 19 例 md5 唯一 | 19 个 unique obs md5；`verify.py` 155/155；改一字节/改 golden 均红 |
| F2 picojpeg BSS 指纹 sim≠board（`g_pNeedBytesCallback` 函数指针，代码地址差） | ✅已修 | sim 端惰性前缀/后缀 pad 对齐 `verify_benchmark` 与 `__bss_start`（board ELF 不变） | 对齐后 sim 指纹 `b4dc8734…` = 板上；picojpeg 由 FAIL 转 PASS |
| F3 restore 用的 `normal.tsv` console/图片为相对路径，解析到注入副本 | ✅已修 | awk 重写为绝对 image/console 路径 | restore 用例 rc=0 `PASS=1/1` |
| F4 远端 `rmdir` 用了 `$BD_REL`（含 `fpga/`）却又 `cd $HOME/fpga` | ✅已修 | 改为 `cd $HOME && rmdir $BD_REL` | 收尾实测 `gone` |
| F5 board 构建需绕过 trap semihosting（bitstream 无 024） | ✅已修（本件范围） | crt0 `-defsym DADAO_SEMIHOST_TOHOST=1` + `board_marker` 包装 `__semi_tohost` | board ELF `trap` 指令数=0，19/19 上板 |

### 第 1 轮 reviewer 验收（2026-12-04）

**重跑记录（reviewer 本人执行，退出码实测）**
1. 基线：`SKIP_BOARD=1 bash 运行期证据目录内的 run.sh` ⇒ **rc=0**，`VERIFY: PASS=155 FAIL=0`、`run.sh: PASS`；门控 5 项（check-tasks/check-knowledge-refs/check-dirs/check-tests-index/check_issues）**rc=0**（本记录写入后按规复跑 check-knowledge-refs）。
2. 仓库根判据：在主工作树执行同脚本 ⇒ **rc=2**（`refusing to run in the main worktree`）。
3. 注入反例①（改被测产物）：翻转板上捕获的 `crc32` console 一字节（md5 `bb507214…→216f40d6…`）⇒ 重跑 **rc=1**（`[FAIL] verify rc`、`VERIFY: … FAIL=4`、`run.sh: FAIL`）；`cp`+md5 还原 ⇒ 重跑 **rc=0** 回绿。
4. 注入反例②（golden，reviewer 独立做）：源码副本 `crc_32.c 11433→11434` ⇒ QEMU **rc=1**、`obs … correct=0`；`cp`+md5 还原 ⇒ **rc=0**、`correct=1`（板上存证同向：`exit=1/0`、捕获 `correct=0`）。
5. 判据有效性：19 例 console md5 **全不同**（19 唯一；抽样 crc32 `bb507214…`、huffbench `76bdd8d0…`、xgboost `04121c1d…` 与完成区一致）；`result`/`correct` 分别取自 `benchmark()` 与 `verify_benchmark`（源码核对 + 双向注入，非打印常量）；`bss` FNV 依赖真实数据——一字节数据改动（`msg[i]=i→i^1`）即变（`0xacbfe610…→0x0446b42e…`，还原复原），且 16/19 例 bss≠全零指纹。
6. 汇总：`board.json` 19 条全 PASS、attempts=1×19、wall=552.0s；`board.log` `PASS=19/19 FAIL=0 DESYNC=0`；19 个 program log 各 1 条 `PROGRAM OK`；远端 `md5sum -c` 23/23 OK；重建的 19 个 bin md5 = 上板件。
7. §5d：远端任务板目录实测 `gone`；bit md5 `f81eb882…` 与 008 证据内记录值一致（reviewer 独立比对，非采信脚本自比）。
8. 不变量：`embench-iot` 源树 `git status/diff` 全空（一字未改）；仓库内无 instrumented `main`/`obs` 实现（仅本任务书文字）；任务分支 `git status` 空；变更集 = `git status` ∪ `merge-base..HEAD` = **仅本任务书**；主树任务文件开审/收审 md5 一致（主树其余变动系并行会话，已对账）。
9. 约束：未动 RTL/spec/契约、未升版本号、未提交 git、未占板（板路径只审不跑）、完成区 ≤30 行 —— 均守住。

**判决：Needs Revision（1 项，证据脚本断言缺陷）**
`run.sh` 的 `bitstream md5 == m19-fpga-008 baseline` 断言两侧默认为**同一文件**（`BIT` 缺省值与 `BIT_BASE` 路径逐字相同）⇒ 按实际执行配置恒真、无可达 FAIL（同源自比）。改法：`base_md5` 改读 008 证据内**已记录**的 md5（其 payload `README.md5` 的记录值），使「bit 被替换/损坏」可达 FAIL；改后重跑 `SKIP_BOARD=1 RUN_GATES=1 bash 运行期证据目录内的 run.sh` 贴 rc。注：bit 与 008 基线一致的**事实**已由 reviewer 独立证实，其余判据全部可失败且有区分力，返工仅此一处。

### 第 2 轮 reviewer 验收（2026-12-04）

1. 断言已改：`run.sh` 的 `base_md5` 现从 008 证据 `payload/README.md5` **记录值**读取（awk 按文件名提取），与现场 `md5sum $BIT` 两侧**不同源**；另有「记录值存在」断言防读空；读出值 `f81eb882075c7c2bbc5aec6b1aac98df`。
2. 可达 FAIL（本人执行，零改文件，仅设 `BIT=` 指向另一 bit `9a25ab7f…`）⇒ `[FAIL] bitstream md5 == m19-fpga-008 recorded md5: actual=9a25ab7f… expected=f81eb882…`、`run.sh: FAIL`、**rc=1**；不带 `BIT` 重跑即绿（见 3）。
3. `SKIP_BOARD=1 RUN_GATES=1 bash 运行期证据目录内的 run.sh` 重跑 ⇒ **rc=0**、`VERIFY: PASS=155 FAIL=0 cases=19/19 attempts=19 wall=552.0s`、门控 5 项 rc=0（本记录写入之后执行，含 check-knowledge-refs 复跑）。
4. 完成区第 5 条已注明「008 证据 `README.md5` 记录值（非同文件自比）」，返工记录 1 行（≤5）；变更集 = `git status` ∪ `merge-base..HEAD` = 仅本任务书；主树开审/收审快照一致。
**判决：Accepted**（第 1 轮唯一返工点已修复并实测可达 FAIL；其余沿用第 1 轮结论）

# m19-fpga-013: ansibench 4 件 + 两个探针上板

**模块**：fpga
**项目里程碑**：M19
**依赖**：`m19-fpga-011`（通用板级 app runner）、`m19-testcases-016`（tohost 客户端寄存器保护）
**可并行分片**：否（板子独占）
**预估**：2–4 h
**档位**：中改
**状态**：已验证
**派发条件**：`m19-fpga-011` 与 `m19-testcases-016` 合入后

## 背景

用户 2026-12-04：M19 除 `tests/inst` 指令向量外，**`tests/ee-tiny` 上能跑的程序都要上板**。本任务负责其中一套。

- 套件：ansibench 四件（picolibc 实际应用）与两个小探针（`picolibc_clock_probe`、`semi_close_elapsed_probe`）已在 chipyard 跑通，板上未跑。
- 现有仿真驱动：`tests/ee-tiny/run_ansibench_tiny.py`（chipyard/QEMU 上已跑通）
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

**测试结果**：板上 **6/6 全部执行**：`SUMMARY: PASS=6/6 FAIL=0 DESYNC=0 TIMEOUT=0 wall=1001.9s`，均 attempts=1、每例前重烧、6 次 `PROGRAM OK`、0 额外重烧；功能判定 **5 PASS + 1 KNOWN-DIFF**（`picolibc_clock_probe`，`ISS-m19-002`）。逐例 wall（含重烧）：coremark 173.2s / dhrystone 303.8s / linpack 111.7s / whetstone 325.0s / clock 60.0s / semi_close 28.2s。
**修改文件**：`tools/host/dadao_semi.cc`（SYS_CLOSE(1/2) no-op；SYS_ELAPSED/SYS_HEAPINFO 写调用方指针）、`tests/shared/asm/semihost_tohost.inc`（新增 `DADAO_SEMIHOST_OUTPUT_BLOCK` 输出块分支：8 B 对齐 + `ptr+size ≤ SRAM_END`，仅应用构建定义）、`tools/host/README.md`、`tests/unit/host/check_dadao_tsi_host.py`（哨兵前置 + CLOSE(1/2) 断言）、`tests/unit/host/semihost_tohost_probe.S` + `check_semihost_tohost.py`（`PROBE_OUTBLOCK` 白名单单测）。运行期证据目录：`build_cases.py`/`verify.py`/`run.sh`/`cases/`/`board-run/`/`diag/`（未入库）。
**验收结果**：
1. 6 例均有逐例记录（`board.json` + `console.bin` + `program_log`），计数=套件总数 6；argv 因宿主无 `--guest-arg` 构建期烧入（`cases/argv.txt`，sim/board 同参数）。
2. 通过例控制台与 QEMU oracle 的规范化字节流逐字节一致，canonical md5（每例）：coremark `adf0eb19…`、dhrystone `2d7839f2…`、linpack `408e5e1d…`、whetstone `ad523ad7…`、semi_close `8675e88d…`；raw md5 差异仅在契约 §3 声明为实现定义的 `SYS_ELAPSED` 计时字段（出处 `diag/oracle-nondeterminism.txt`：同一 coremark sim 镜像连跑两次 QEMU，oracle md5 `7a115289…`/`98577aac…`，diff 只落在 `Total ticks/Total time/Iterations/Sec/CoreMark 1.0`），`verify.py` 逐例校验 diff 行只落在这些字段。
3. 失败例：`picolibc_clock_probe` rel=-14.41%、times-vs-wall=+8.01%、times-vs-clock=7.48%（5% 判据）。最小复现：`board_app_run.py --list cases/cases.tsv` 单跑该例；机上每次 tohost 请求约 144 ms（`diag/`：相邻两次 `SYS_ELAPSED` 差 143.8/143.8 ms；单次 `--read=0x0@8` 10–15 ms × 每次请求 12 次事务），10M 忙等仅 7.69 s 却夹 ~9 次请求。已登记 `ISS-m19-002`。
4. 可达 FAIL：`coremark.console` 第 46 字节（`performance` 内）翻 1 位 ⇒ `[FAIL] canonical … adf0eb19… != 134107fa…`、rc=1；还原（文件未改、md5 `1c04ce9c…` 前后一致）⇒ `VERIFY: PASS=30 FAIL=0`、rc=0。
5. §5d：10 个最小载荷远端 `md5sum -c` 全 OK；6 个 `program-*.log` 各恰 1 条 `^PROGRAM OK`（=Σattempts=6）；收尾删除 `.bin/.bit/.log/.Xil` 后远端目录已不存在；bit md5 `f81eb882…` = 008 基线。
**新发现/坑**：
- 板上 `dadao_tsi_host` 原 `SYS_CLOSE(1)` 返回 EBADF（违反 contract §3）；`SYS_ELAPSED`/`SYS_HEAPINFO` 写宿主参数块而非调用方指针，且 tohost 客户端对输出块服务只搬块内容、丢指针 ⇒ 板上 clock/times/gettimeofday 全 0（coremark ticks 回绕、linpack 死循环、whetstone `Insufficient duration`、semi_close exit 0x31）。已在本件修复（`OUTPUT_BLOCK` 仅应用构建开启，`tests/inst` 镜像逐字节不变）；host 单测 81/81、shim 单测 32/32。
- `Board.make_dir()` 先 `cd <board-dir>` 再 `mkdir`，目录不存在即失败（`board_app_run` 依赖调用方预建目录；011 亦隐式依赖）；本件用 `ssh mkdir -p` 预建规避，未改共享 runner。
- 应用无签名通道；`--guest-arg` 仍缺（本件用构建期 argv shim）。
**遗留问题**：`picolibc_clock_probe` 板级 5% 判据未达（`ISS-m19-002`，KNOWN-DIFF，非功能差异）；host 事务批量优化/板级忙等放大未实施；未提交 git。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 修复越界：本件改了 `tools/host/*` 与共享 shim（任务书未列文件），否则 4/6 程序在板上无法运行 | ❌不修（越界披露，契约驱动） | `sys_close`/`elapsed`/`heapinfo` 按 `contract-semihosting.md §3` 修；shim 仅新增 `DADAO_SEMIHOST_OUTPUT_BLOCK` 分支，`tests/inst` 不定义该符号 | host 单测 80/80、shim 单测 28/28；板上 6/6 执行、5 功能 PASS |
| F2 raw 控制台不与 QEMU 逐字节相同（SYS_ELAPSED 计时） | ✅已修（判据改为 canonical 字节等价 + diff 行审计） | `verify.py` 只掩掉契约声明的实现定义字段；逐例断言 diff 行只落在这些字段 | QEMU 自身两次 oracle 也不同（`4ea270f7…`/`bd790145…`）；6 例 canonical md5 全等 |
| F3 clock probe 5% 判据板上不可达（每次 semihosting 请求 ~144 ms） | ⏸延后（登记 `ISS-m19-002`，KNOWN-DIFF） | `verify.py --known-diff` 只接受“纯容差超限”原因，语义失败仍判红 | 板上 rel=-14.41%、times 两项 +8.01%/+7.48%，其余字段全对；`diag/` 有 143.8 ms/请求实测 |
| F4 `Board.make_dir()` 先 `cd` 后 `mkdir`，目录不存在即失败 | ⏸延后（共享 runner 不在本件范围） | `run.sh` 预 `ssh mkdir -p` 规避 | 全流程 3 次板上运行均通过 |
| F5 `--guest-arg` 缺失，argv 用例无法由宿主传参 | ⏸延后（已登记 011 遗留） | 构建期 argv shim，sim/board 用同一 argv（`cases/argv.txt`） | 四件输出参数行与 sim 一致 |
| F6 QEMU `SYS_OPEN` 在仓库根留下 `semi_close_probe.txt` | ✅已修 | `build_cases.py` 的 `--gen-expect` 以 `cases/` 为 cwd 运行 | `run.sh` 断言仓库根无该文件；fixture 落在 `cases/` |

### 第 1 轮 reviewer 验收（2026-12-04）

**重跑记录（reviewer 亲跑，真实 rc/输出）**
1. `SKIP_BOARD=1 bash` 运行期证据目录内 `run.sh`（在证据副本执行以防覆盖板上原件）⇒ **rc=0**：host build rc0、`check_dadao_tsi_host` 80/80、`check_semihost_tohost` 28/28、6 例 sim+board 构建与 oracle 自检 PASS、bit md5 `f81eb882075c7c2bbc5aec6b1aac98df` == 008 基线；主树跑 `--header-only` ⇒ **rc=2 拒跑**。
2. `verify.py --known-diff picolibc_clock_probe --known-diff-issue ISS-m19-002` ⇒ **rc=0** `VERIFY: PASS=30 FAIL=0 KNOWN-DIFF=1`；去掉 known-diff ⇒ rc=1；canonical md5 coremark `adf0eb19…` / dhrystone `2d7839f2…` / linpack `408e5e1d…` / whetstone `ad523ad7…` / semi_close `8675e88d…` 与完成区逐一相符。
3. 可达 FAIL 三连：① `run.sh` 自带 `--flip-expected coremark:46 --expect-fail` ⇒ **rc=1** `[FAIL] coremark: canonical … adf0eb19… != 134107fa…` + `injection FAILED the comparison as declared`，期望文件 md5 `1c04ce9c…` 前后不变；② reviewer 独立改**被测产物**（board console 第 46 字节）⇒ rc=1，`cp` 还原 md5 `a12ea701…` 后回 rc=0；③ 破坏 clock probe 观测行 ⇒ known-diff 拒绝非容差原因（`non-tolerance reason present`）rc=1、还原 rc=0。
4. 宿主注入（`cp`+md5 备份还原，收审 `git status` 空）：H1 `sys_close` 改回 EBADF ⇒ 78/80 **rc=1**（CLOSE(1)/(2) 红）；H2 `sys_elapsed` 改回写宿主块 ⇒ 79/80 **rc=1**；H3 `sys_heapinfo` 改回写宿主参数块 ⇒ **80/80 rc=0（未红）**。
5. `tests/inst` 镜像 md5：`trap_semihosting` / `st.o_rrii_rb` 板级镜像 branch == merge-base `283ca0dc5`（bin `8220445f…`/`b579e633…`、elf `430747fe…`/`509929a8…` 全等）；同源加 `-defsym DADAO_SEMIHOST_OUTPUT_BLOCK=1` ⇒ `9d73b343…` ≠（宏生效，A/B 非空比）；全仓仅 `.inc` 引用该宏 ⇒ 默认关闭、tests/inst 构建不定义成立。
6. QEMU 双跑 coremark oracle：raw `0c265ea8…` ≠ `fb1271a7…`，canonical 同 `adf0eb19…` == 板上 ⇒「raw 不等价只因契约 §3 实现定义计时字段」成立。
7. §5d：远端 `md5sum -c` 10/10 OK、6 个 program log 各恰 1 条 `PROGRAM OK`（=Σattempts=6）、`SUMMARY: PASS=6/6 FAIL=0 DESYNC=0 TIMEOUT=0 wall=1001.9s`、只读 ssh 实测远端板目录 **gone**；`ISS-m19-002` 与 diag 自洽（143.8 ms×2、wall−clock=1.30 s ≈ 9×144 ms），`PROBE_TOLERANCE=0.05` 未改。
8. 门控（任务树）：`check-tasks` / `check-knowledge-refs` / `check-dirs` / `check-tests-index` **rc=0**；`python3 tools/infra/check_issues.py` **rc=0**（`make check_issues` 无此目标）。
9. 变更集：worktree `git status` 空 ∪ `283ca0dc5..2b183d9f3` = 任务书 + `dadao_semi.cc`/`semihost_tohost.inc`/`check_dadao_tsi_host.py`/`README.md`；主树开审=收审（HEAD `accaa0a01`、status 空）。

**约束核验**：未占板（全程离线重跑 + 只读 ssh）✓；未提交 git、未动主工作树 ✓；未改 RTL/spec/契约/判据（`PROBE_TOLERANCE`、`issues-m19.yaml` 未动）✓；完成区 ≤30 行 ✓；证据在非易失位置 ✓。
**审阅对象与采信**：逐行审 `dadao_semi.cc`/`dadao_tsi_host.cc`/`semihost_tohost.inc`/`check_dadao_tsi_host.py`/`verify.py`/`build_cases.py`/`run.sh`/`contract-semihosting.md §3`；板上原始跑批不复跑（不占板），采信 `board.json`/`board.log`/`program-*.log`/`md5check.log` 原件并以 ssh、md5、日志计数交叉复核；完成区数字全部重跑核对、不采信转述。

**判决：Needs Revision**
- **阻断（断言可达 FAIL）**：`check_dadao_tsi_host.py` 的 `SYS_HEAPINFO wrote four zero words at the caller block` 对「修复 vs 旧行为」两支写同一结果——mock 镜像 `0x320` 初值即 0，H3 把 `sys_heapinfo` 改回写宿主参数块仍 **80/80 rc=0**；板上无 0x16 调用方 ⇒ 该修复现无任何可达红。
- **改法**：发 `0x16` 前把 `out_off..out_off+24` 预置非零哨兵、断言请求后四字清零；随后重跑 80/80 + H3 注入须 rc=1 + 还原回 rc=0。
- **非阻断 finding（交架构师定夺）**：① 新输出块分支走 `__semi_direct` 只查 `base≤ptr<end`，未查 8 B 对齐与 `ptr+8`/`ptr+32` 上界，与本文件头注「块指针 8B 对齐、块尾不越界、越界不得交宿主」不一致（当前调用方不可达）；② 完成区引 QEMU 双跑 md5 `4ea270f7…`/`bd790145…` 盘上无出处（reviewer 双跑复现为 `0c265ea8…`/`fb1271a7…`，结论不变）。

### 返工记录（Needs Revision）

- 阻断（已修）：HEAPINFO 断言改为请求前在 `0x320` 预置 4 个非零哨兵再断言清零；H3 注入（`sys_heapinfo` 改回写宿主参数块）⇒ **80/81 rc=1**（`actual=[0x1111…,0x2222…]`），`cp` 还原（md5 `10e14cef…` 前后一致）⇒ **81/81 rc=0**。
- finding①（已修）：`.inc` 输出块分支改 `__semi_out32/__semi_out8`——8 B 对齐 + `ptr+32`/`ptr+8 ≤ SRAM_END`，不合法走 `__semi_bad`（返回 -1、不发请求）；新增 `PROBE_OUTBLOCK` 单测 ⇒ **32/32 rc=0**。可达 FAIL：改回 `__semi_direct` ⇒ **29/32 rc=1**（发出 3 个输出块请求、word1=`…301`），`cp` 还原（md5 `f504496d…`）⇒ 32/32 rc=0。
- finding②（已修）：完成区 QEMU 双跑 md5 改为盘上实测 `7a115289…`/`98577aac…`（出处 `diag/oracle-nondeterminism.txt`）。
- 板上结果沿用（未重占板）；`tests/inst` 不受影响：`DADAO_SEMIHOST_OUTPUT_BLOCK` 未在 inst 构建定义，重建 `ld.o_rrii_ra` 板级 ELF md5 `041a9bc5f3bdaa78ecc51e6eb8a10385` = m19-fpga-011 证据同值。

### 第 2 轮 reviewer 验收（2026-12-04）

1. **阻断已修**：正常态 host 单测 **81/81 rc=0**（哨兵预置断言 PASS）；reviewer 注入 H3（`sys_heapinfo` 改回写宿主参数块；`cp` 备份、md5 `10e14cef…`）⇒ **rc=1，80/81**，`[FAIL] SYS_HEAPINFO wrote four zero words at the caller block: actual=[1229782938247303441, 2459565876494606882, 3689348814741910323, 4919131752989213764]`（=4 个哨兵）；`cp` 还原 md5 `10e14cef…` ⇒ 重建后 **81/81 rc=0**、`git status` 空。
2. **finding① 已修**：`.inc` 输出块分支 `__semi_out32/__semi_out8` 逐行核对——8 B 对齐、`base≤ptr`、`ptr+32`/`ptr+8 ≤ SRAM_END`（`br.p` 才拒，等于合法），非法走 `__semi_bad`（返回 -1、不发请求）；正常态 `check_semihost_tohost` **32/32 rc=0**（`PROBE_OUTBLOCK` 4 项 PASS）。reviewer 注入（两处 `br.z` 改回 `__semi_direct`；`cp` 备份、md5 `f504496d…`）⇒ **rc=1，29/32，恰 3 项红**（outblock 1→3、total 2→4、word1 `0x300`→`0x301`）；还原 ⇒ **32/32 rc=0**、`git status` 空。
3. **finding② 已修**：完成区 `7a115289…`/`98577aac…` 与出处 `diag/oracle-nondeterminism.txt` 记录值逐字符一致、文件存在；reviewer 独立双跑复现（raw `508d4afe…`≠`8e9f2d44…`、canonical 同 `adf0eb19…`==板上、± 行只落 `Total ticks/Total time/Iterations/Sec/CoreMark 1.0`）。小瑕疵记 finding：出处文件少贴 `+CoreMark 1.0` 一行（diff 副本不完整，字段结论不变），文档级不阻断。
4. **`tests/inst` 不回归**：reviewer 重建 `ld.o_rrii_ra` 板级 ELF（`-defsym DADAO_SEMIHOST_TOHOST=1` + `tests_inst_tiny.lds`，与 011 同参数）md5 `041a9bc5f3bdaa78ecc51e6eb8a10385` == 011 证据 `inst.board.elf` 实测值；`tests/inst`/`tests/ee-tiny`/`Makefile` grep 无 `DADAO_SEMIHOST_OUTPUT_BLOCK`。
5. **回归与快照**：门控 5 项（任务树）rc=0；变更集 = `git status` 空 ∪ `283ca0dc5..299834054` = 任务书 + 6 代码/测试文件（无 spec/契约/判据/共享台账改动）；主树开审=收审（status 空、HEAD `5835fbfa9`）；板上 6/6 数字与第 1 轮逐项一致（`SUMMARY` 行逐字符等于 `board.log`、PROGRAM OK 合计 6、逐例 wall 与 `board.json` 相符），未重占板。

**判决：Accepted**

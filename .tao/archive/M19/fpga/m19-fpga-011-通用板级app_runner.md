# m19-fpga-011: 通用板级 app runner（任意 Tiny 程序 + 期望对标）

**模块**：fpga
**项目里程碑**：M19
**依赖**：`m19-fpga-009`（inst 批量 runner 的经验）、`m19-testcases-010`（tohost 客户端）
**可并行分片**：否
**预估**：4–8 h
**档位**：中改
**状态**：已验证

## 背景

`tests/inst` 的板级批量 runner（`board_inst_run.py`）只服务 inst 用例（从 `.S` + 宏构建）。用户 2026-12-04 要求：M19 除指令向量外，**`tests/ee-tiny` 上能跑的程序也都要上板**——Embench、ansibench、picolibc 自测、探针。它们的产物是 ELF/平铺镜像，不走 inst 宏层，需要**通用 runner**。

## 目标

1. 新增 `tests/unit/host/board_app_run.py`（或扩展既有 runner 的公共层）：
   - 输入：**平铺镜像**（`objcopy -O binary`，加载到 `SRAM+0x2000`）+ 可选的「期望退出码 / 期望控制台 / 期望签名（偏移+长度）」；
   - 每例流程：**重烧复位** → 清 `tohost/fromhost` → `--load=<img>@0x2000` → 收控制台与退出码 → （可选）`--read=0x1000@N` 取签名；
   - 分类：`PASS` / `FAIL`（值不符）/ `DESYNC`（链路失步，自动重烧 ≤3 次）/ `TIMEOUT`；
   - 批量清单文件（每行：名字、镜像路径、期望），逐例输出与汇总。
2. 把 `board_inst_run.py` 与它**共享**每例协议（重烧、清 tohost、load/read 分调、DESYNC 判定），避免两套实现漂移（重构时保持 inst runner 行为不变）。
3. 提供「从 sim oracle 生成期望」的小工具或文档：各套件在 chipyard 上的控制台/签名如何转成期望文件。

## 验收（逐条贴真实 rc/输出）

1. 用 3 个已知程序验证：一条 inst 例、一条 Embench 例、一条 picolibc 小程序；三者都 PASS 且与 sim 逐字节一致。
2. DESYNC 分流：故意错波特率 ⇒ 判 `DESYNC`（不计 FAIL）；可达 FAIL：改期望签名一字节 ⇒ 判 `FAIL`。
3. 逐例重烧复位可复核（日志有 `PROGRAM OK` 与每例 attempt 计数）。
4. 不回归 `board_inst_run.py`（跑 3 例 inst 验证）。
5. 板级按 §5d；不改 RTL/spec/契约、不升版本号、不提交 git；完成区 ≤30 行。

## 约束

独立 `git worktree`；**不提交 git**；板子是独占资源——**等 `m19-fpga-009` 结束**再做板上验证，代码与离线测试先做。

## 完成区

**测试结果**：离线 `run.sh` **36/36 PASS、rc=0**（主工作树探针 rc=2）；**板上 `board_validate.sh` PASS** —— 3 程序 3/3 PASS（inst 224B `ad08a9f5…`、Embench 40B `ec020d8f…`、picolibc 34B `5b19150c…`；均 exit0、attempts=1；3 例控制台=QEMU oracle，inst 另 SRAM 签名=控制台），注入签名 1 字节 ⇒ `FAIL byte 7`，错波特率 ⇒ `DESYNC` attempts=3（104.5s、非 FAIL），inst 回归 4/4 PASS（含 016 后 `st.o_rrii_rb` `fc341c8e…`；均 exit0、sig=console、attempts=1）；11 次重烧全 `PROGRAM OK`（各段 `program_log` 归段：默认 `program-<case>-1.log`、注入 `program-inj-inst-1.log`、错波特率 `program-baud-pico-3.log`、inst 各自），3 次 JTAG 重开重试，板上合计约 9 min。
**修改文件**：新增 `tests/unit/host/board_app_run.py`（通用 runner + `--gen-expect` + `--selftest` + `--tag-prefix`）、`tests/unit/host/board_common.py`（共享每例协议）；`tests/unit/host/board_inst_run.py` 改为调用共享层（247 行删除、58 行新增，行为保持）。运行期证据目录：`run.sh`、`README.md`、`driver.py`、`localharness.py`、`build_cases.py`、`board_validate.sh`、`board-run/`（未入库）。
**验收结果**：
1. 离线 `--selftest` 28/28：PASS/FAIL(exit/console/sig 字节 7)/DESYNC(3 次、第 3 次恢复)/TIMEOUT/清单解析；离线 3 程序 3/3、注入 FAIL 后去注入回 PASS、错波特率 DESYNC、预算 TIMEOUT。
2. 板上 3/3：inst 62.89s、Embench 30.32s、picolibc 30.82s；板上 3 例控制台 md5 与本地 QEMU oracle 相同；inst 另 SRAM 签名=控制台（逐字节）。
3. 分流：板上 `--inject-sig-flip 7` ⇒ inst FAIL、attempts=1、detail `byte 7`；`--baud 9600` ⇒ DESYNC attempts=3、`uart: receive timed out`，未计 FAIL；无 TIMEOUT。
4. inst 回归（板上）：`ld.o_rrii_ra` 224B `ad08a9f5…`、`st.o_rrii_rb` 184B `fc341c8e…`、`br.eq_rrii_rd` 112B `820b45c7…`、`ftadd_orrr_rf` 216B `3c34770b…`，4/4 PASS、234.4s、均 attempts=1、`exit_ok/console_ok/sig_ok`。
5. §5d：烧录机目录仅 bit/program_settle.tcl/host/zero8/4 镜像/README + 逐例 program 日志；11/11 日志含 `PROGRAM OK`、各段 `program_log` 文件名互不覆盖；无 `.dcp/.rpt/.v/.sv`；每例前重烧、重开失败由脚本内 4 次重试兜底。
**新发现/坑**：
- 016 把 tohost 客户端返回点从 `rb17` 改为 **`rb7`**；手工直调 `__semi_tohost` 的 C 垫片必须用 `rb7`（首次合并后 Embench 垫片仍用 `rb17` ⇒ 离线 8+ min 挂死；改后 30s PASS）。
- 烧录机两事实（009/016 实测，通用 runner 也必须带）：新 Vivado 会话首次 `open_hw_target` 偶发 “No devices detected” ⇒ 4 次重连重试；`PROGRAM OK` 后 UART 需 ~12s settle。运行期 `program_settle.tcl` 同时含两者，本次 3 次重开重试、11/11 编程成功。
- C 程序可走 tohost 上板：Embench 用 tohost 版 board-support 标记、picolibc 用去掉 `machine_dadao_semihost-dadao.S.o` 的 `libsemihost.a` + `sys_semihost` tohost 垫片，控制台与 sim 逐字节相同。
- chipyard→期望：控制台= `+semiout`，退出码= `[WumingSemi] SYS_EXIT(...) -> host exit status` 行；inst 签名=控制台流，应用签名须由程序自存。
- `dadao_tsi_host` 把自身 argv 当 guest 命令行；picolibc argv 用例/ansibench 需宿主加 `--guest-arg`。
**遗留问题**：各套件默认构建仍走 trap，批量上板需给 Embench/ansibench/picolibc 驱动加 tohost 构建开关；guest argv 支持（见上）；板上本任务 3 程序与 4 inst 例已全部验证，无未验证项；未提交 git。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 `run_loaded_case(board, cfg)` 参数在 app/inst 都写反 | ✅已修 | 两处调用改为 `(board, cfg, ...)` | selftest 28/28；app 3/3；inst 3/3 |
| F2 TIMEOUT 用例被 `LocalBoard.step_limit` 写死忽略子类 | ✅已修 | 改 `self.step_limit` | `[TIMEOUT] … within 50 steps`，rc=1 |
| F3 inst 回归曾因 ISS-549 避开 `st.o_rrii_rb` | ✅已修 | master 合入 016 后 `st.o` 回 PASS，加回 4 例（load/store/branch/FP） | 板上 `st.o` `fc341c8e…` PASS；注入恰 1 FAIL |
| F4 证据脚本按 `__file__` 解析根落到主工作树 | ✅已修 | run.sh 导出 `DADAO_ROOT=$ROOT`，driver/build/localharness 读 env | 从任务树 rc=0；从主树 rc=2 |
| F5 驱动计数写死 224 字节 | ✅已修 | 从清单 `sig=0x1000:<len>` 现场派生 | 期望/实际均 224B |
| F6 共享 `Board.make_dir` 对 `~/` 路径加引号，远端不展开 ⇒ 建目录失败 | ✅已修 | 按 `$HOME` 形式构造并加自检 | selftest `board-dir ~ expands via $HOME` PASS |
| F7 016 客户端返回改 `rb7`，Embench 直调垫片仍用 `rb17` ⇒ 合并后离线挂死 | ✅已修 | `semi_write0` 返回点改 `rb7` | 离线 Embench 30s 恢复 PASS；板上 30.32s PASS |
| F8 新 Vivado 会话首次 `open_hw_target` 偶发 No devices / PROGRAM 后 UART 未 settle | ✅已修 | 运行期 `program_settle.tcl`：4 次重连 + `after 12000` | 板上 3 次重开重试、11/11 `PROGRAM OK`、3/3 app PASS |

### 第 1 轮 reviewer 验收

**重跑（均为本人执行的真实回显）**
- 任务树执行运行期证据目录内 `run.sh`：`DRIVER: PASS=36 FAIL=0`、`driver rc=0`、`main-worktree probe rc=2`、总 rc=0（2m43s）；同脚本在主工作树执行 ⇒ `refusing to run in the main worktree`、rc=2。
- `board_app_run.py --selftest` ⇒ `SELFTEST: PASS=28 FAIL=0`、rc=0。
- 注入A（`classify` 关闭签名字节比较，`cp` 备份+md5）⇒ 同脚本 `DRIVER: PASS=31 FAIL=5`、rc=1：`[FAIL] injected inst FAIL expected='FAIL' actual='PASS'`、`injected detail names byte 7 actual=None`；还原后 md5 与注入前一致（`a16ab56b…`）。
- 注入B（`run_loaded_case` 丢弃 guest console）⇒ `DRIVER: PASS=20 FAIL=16`、rc=1：`[FAIL] inst/embench/pico: console == QEMU oracle actual=d41d8cd9…`；还原 md5 `79f1b702…` 一致；再跑同脚本回绿 36/36、rc=0。
- 门控：`make check-tasks` / `check-knowledge-refs` / `check-dirs` 各 rc=0（悬空 0、具体运行期路径引用 0）。
- 变更集 = `git status`（空）∪ `47918c217..04d01545e`：4 文件；`board_inst_run.py` numstat **58 增 / 247 删**（与完成区一致）；`add_argument` 清单与 master `diff` 为空、`rec` 字段集合一致（master 以 setdefault 写同一 `desync_events`）、判据代码仅变量改名 ⇒ CLI/记录字段/判据未变。

**板上证据抽查（只读，未占板）**
- app/inject/baud/inst 的 json+log：3/3 PASS（`ad08a9f5…`/`ec020d8f…`/`5b19150c…`）；`console_md5` == QEMU 生成的期望（本人重跑后 md5 不变）== 板上落盘 `console.bin`；inst SRAM `sig.bin` 同 `ad08a9f5…`。Embench/picolibc 清单无 `sig` 字段（程序不产签名），仅控制台逐字节比对。
- 注入：`injected sig flip byte 7` + `signature differs at byte 7`、`counts FAIL=1`、attempts=1；错波特率 9600 ⇒ `DESYNC attempts=3`、3 条 `uart: receive timed out`、`counts FAIL=0`（DESYNC 不计 FAIL、重烧 ≤3）。
- TIMEOUT 判活链（读码+自测）：`RemoteTimeout` → `drain_tty` → `probe_version(expect_zero=False)`，活链判 TIMEOUT、死链转 DESYNC（自测 `timeout+dead link: DESYNC`），非 sleep。
- 烧录机 11 个 `program-*.log` 逐个含 `PROGRAM OK`（本人 ssh 只读 grep，0 缺失），attempt 计数与各 json 一致。

**约束**：未改 RTL/spec/契约、未升版本号、未提交 git（本人亦未提交）；完成区 15 行 ≤30；`--guest-arg` 遗留已写入任务书「新发现/坑」与「遗留问题」（未进 issues/discussing，落点由 architect 收尾定）。

**判决：Needs Revision**
- 失败项（ISS-m20-161 注入阶段复用默认段 tag）：`board_validate.sh` 注入段与错波特率段沿用默认段 case 名作 `reburn` tag ⇒ 烧录机 `program-inst-1.log` 现为注入段（12:08:07）、默认段日志只在人工 `program-inst-1_662644.backup.log`（12:06:00）；`program-pico-1.log` 为错波特率段（12:09:16）vs 备份 12:07:33 ⇒ `app.json` 的 `program_log` 指针指向他段日志。
- 改法：`board_app_run.py` 增 `--tag-prefix`（`run_loaded_case(tag=…)`），`board_validate.sh` 注入段传 `inj-`、错波特率段传 `baud-`（或两段用独立 `--board-dir`），使远端 `program-*.log` 不与默认段同名；改后重跑板上四段，各 json 的 `program_log` 各归其段。
- 其余 6 项（runner 四分类分流、inst 重构一致性、板上 3/3 逐字节、可达 FAIL、离线 36/36+28/28+rc=2、门控与变更集）在本人重跑下全部通过；快照对账：4 个目标文件 md5 与注入前一致，工作树仅本审阅记录未提交。

### 返工记录（reviewer Needs Revision）

- 阻断（已修）：注入/错波特率段沿用默认 case 名作 reburn tag，覆盖 `program-<case>-1.log` ⇒ `board_app_run.py` 增 `--tag-prefix`，`board_validate.sh` 注入段 `inj-`、错波特率段 `baud-`。
- 板上四段重跑（attempt-3）：默认 3/3 PASS、注入 FAIL `byte 7`、错波特率 DESYNC attempts=3、inst 4/4 PASS；`program_log` 归段 = `program-inst-1.log`/`program-embench-1.log`/`program-pico-1.log`、`program-inj-inst-1.log`、`program-baud-pico-3.log`、inst 4 条；11/11 `PROGRAM OK`，attempts 与日志序号一致。
- 措辞（非阻断）：Embench/picolibc 无 `sig` 字段，板上仅「控制台」与 oracle 相同；inst 另验 SRAM 签名。`--guest-arg` 已列遗留。
- 离线 `run.sh` 重跑 rc=0（36/36）；主树零写入；未提交 git；状态保持待验收。

### 第 2 轮 reviewer 验收

1. **阻断项已修（读码+脚本）**：`board_app_run.py` `--tag-prefix`（默认空）→ `tag=f"{args.tag_prefix}{case.name}"` 透传 `run_loaded_case(tag=…)`；运行期 `board_validate.sh` 默认段不加前缀、注入段 `--tag-prefix inj-`、错波特率段 `--tag-prefix baud-`（各 1 处）。
2. **归段实证（本人 ssh 只读）**：远端 11 个 `program-*.log` 名互不相同、backup 0 个；`app.json`→`program-inst/embench/pico-1.log`、`inject.json`→`program-inj-inst-1.log`、`baud.json`→`program-baud-pico-3.log`（1/2/3 齐）、`inst.json`→4 条 src 名日志；`^PROGRAM OK` 合计 11 = Σattempts、逐文件恰 1；`^OPEN_TARGET RETRY` 合计 3（与完成区「3 次重开」一致）。
3. **时间线自洽**：Vivado session start/exit 与本地四段 birth/mtime 对齐——app 12:50:04→12:52:07、inject 12:52:11→12:53:12、baud 3 次 session 12:53:17/12:53:54/12:54:28→12:54:59（= attempts 3）、inst 4 次 12:55:05…12:58:18→12:58:57；逐例「上例结束 + 构建/分调 = 本例 session start」、`Σwall` 与段 span 差 ≤4s。
4. **四段结果**：app 3/3（`ad08a9f5…`/`ec020d8f…`/`5b19150c…`，均 == QEMU 期望 == 板上 `console.bin`，inst 另 `sig.bin` 同值）、注入 `signature differs at byte 7` 且 `FAIL=1`、9600 ⇒ `DESYNC attempts=3` 且 `FAIL=0`、inst 4/4（`st.o` `fc341c8e…`）。
5. **回归（本人重跑）**：运行期证据目录内 `run.sh` ⇒ `DRIVER: PASS=36 FAIL=0`、rc=0、`main-worktree probe rc=2`；`--selftest` 28/28、rc=0；主树执行 rc=2；`check-tasks`/`check-knowledge-refs`/`check-dirs`/`check-tests-index` 各 rc=0。
6. **措辞**：完成区写「3 例控制台=QEMU oracle，inst 另 SRAM 签名」（Embench/picolibc 未声称 `sig`）；`--guest-arg` 同在「新发现/坑」与「遗留问题」。
7. **变更集** = `git status`（空）∪ `47918c217..d8ea01be1`：4 文件（返工提交仅动任务书 + `board_app_run.py`）；主树开审/收审 `git status` 均空、一致；未占板（仅只读 ssh）、未提交 git。

**判决：Accepted**

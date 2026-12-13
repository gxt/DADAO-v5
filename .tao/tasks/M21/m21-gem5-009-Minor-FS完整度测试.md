# m21-gem5-009: gem5 Minor FS Tiny 完整度测试（≤4 h）

**模块**：gem5
**项目里程碑**：M21
**依赖**：`m21-gem5-002`（已验证；Minor Tiny FS 可用）
**可并行分片**：是（与 `m21-gem5-008` SE 测试并行；共享 gem5 二进制只读，suite 不同）
**预估**：4 h（用户 2026-12-09 给定上限；超时按已完成部分收口）
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地（共享 gem5 构建产物 + 运行期证据目录）

## 背景

`m21-gem5-002` 已验证 Minor Tiny FS 能跑单镜像；`m21-gem5-003` 只做了逐指令对拍。用户 2026-12-09 要求：**gem5 Minor 的 SE/FS 分别做比较完整的测试，规模控制在 4 小时内**。本件做 FS 侧；SE 侧见 `m21-gem5-008`。

## 范围

1. 使用主会话提供的**共享 gem5 二进制**（master 113 patch，已 build；不重建、不改 `components/**`）。
2. 主判据：`tests/ee-tiny/run_inst_tiny.py --platforms gem5 --gem5 <GEM5> --gem5-args '--cpu-type minor' --jobs 24 --json-out <EV>/inst-gem5-minor.json`，目标 **275 个 inst 镜像全量**。判据按脚本现场派生（签名槽 + 退出码）；不得只看 rc。
3. 若 4 h 有余：追加 `--platforms qemu,gem5` 的**代表集**（按册/指令族均匀抽 50–70 镜像）做双平台签名对照；全量三平台不在本件预算内。
4. 记录每个镜像的 pass/fail/timeout/blocked（签名不一致、退出码、超时、工具链/环境），失败保留镜像名、册、日志路径、首条差异。
5. 检查 gem5 FS 是否支持 `run_picolibc_tests_tiny.py`/`run_embench_tiny.py` 的 gem5 engine；不支持则明确记录「不适用 + 证据」（当前 argparse 只有 qemu/chipyard，预计不适用，但必须现场确认）。
6. 4 h 墙钟上限：证据目录记录 START/END；到点停止并按已完成部分收口，剩余镜像标「未跑」。

## 接口规范

- 输入：共享 gem5 二进制、`tests/ee-tiny/run_inst_tiny.py`、`tests/inst/**`、运行期证据目录。
- 输出：FS 测试报告（JSON + 摘要）、失败/超时清单、精确命令与墙钟；本任务书完成区。
- 约束：**不改** `components/**`、`tests/**`、`spec/`、`contracts/`、`.tao/contracts/`；不重建 gem5；不跑 `make check-modules`（gate lock）；只写运行期证据目录 + 本任务书。

## 验收标准

1. 275 个 inst 镜像在 **gem5 FS Tiny + Minor** 下全量跑完（或 4 h 到点后按已完成 N 收口，明确未跑清单），给出 pass/fail/timeout/blocked 计数。
2. 失败/超时逐条有镜像名/册/rc/日志/首条差异；不得把 timeout/blocked 计入 pass。
3. 报告含精确命令、`$GEM5` md5/commit、START/END 墙钟；至少一个已知失败/超时被如实分类（负控）。
4. 若发现真实 Minor FS 缺陷，登记为 issue/后续任务（本件不修代码）。
5. 若追加双平台代表集，给出抽样口径、N、逐槽/退出码对照结果。

## 约束

不改仓库代码/配置；共享 gem5 只读；运行期证据目录内的 `run.sh` 必须可在任务 worktree 根执行且拒绝在主工作树执行；完成区 ≤30 行、无具体运行期路径；日志 `<TASK-ID>-<purpose>.log`。

## 待裁定

- T1：双平台代表集是否在 4 h 内追加（优先全量 gem5 Minor；有余再双平台）。
- T2：`run_inst_tiny` 的 gem5 超时默认值是否需按 275 全量调大；以脚本默认 + 现场记录为准，不写死。

## 完成区

**测试结果**：275/275 镜像全部执行（0 未跑 / 0 timeout / 0 blocked）：**78 pass（有效签名通过 77 + 1 个 0 检查点 `undi_reserved`），197 fail**。fail 分两类：196 个 `rc=0` 但签名为 0 B（Minor semihosting 参数块 store 可见性缺陷）；1 个 `atomic_rmw` `rc=4`（点号 4，fetch_sub）。负控（注入错误期望值）在 atomic 下按预期 FAIL。
**修改文件**：仅运行期证据目录（`run.sh`、`sample.py`、`analyze.py`、JSON/日志/报告、env 文件）+ 本任务书；未改 `components/**`、`tests/**`、`spec/`、`contracts/`、`.tao/contracts/`。
**验收结果**：在任务 worktree 根执行运行期证据目录内的 `run.sh`：主判据 275 全量跑完、classifier selftest 6/6、注入自检 3/3（green→FAIL→green）、Minor 缺陷探针 4/4、picolibc/embench 拒绝 gem5 的 argparse 证据 2/2 全 PASS；`run.sh` 整体 rc=1 只因存在真实失败镜像（非 harness 失败），主工作树/非 git 目录下 rc=2 拒绝执行（已实测）。墙钟 START→END **首跑 54 s**（env 文件；reviewer 重跑后 env 文件已更新为 65 s，首跑事实保留），远低于 4 h。
**新发现/坑**：
1. **真实缺陷（Minor FS）**：semihosting 在 `DadaoInst::execute()` 内调用（`src/arch/dadao/inst.cc:1569`），参数块/缓冲区经 functional PortProxy 读取，看不到 Minor store buffer 中尚未提交的 store ⇒ `SYS_WRITE` 读到 `size=0`（签名流空）、`SYS_EXIT` 读到 `code=0`。同一 ELF 在 atomic/timing 下正确；在最后一条参数 store 与 trap 之间插 16 条 nop 即恢复、4 条不够（时序/提交竞态）。
2. 因此 `__EXIT` 的失败码也可能被读成 0（注入镜像在 minor 下 `rc=0` + 空签名），**判据必须用签名长度而非仅 rc**（本件已如此，单看 rc 会假绿）。
3. `atomic_rmw` 在 Minor 下 `__CHECK_RD 4` 失败（rc=4），atomic/timing 通过；与上面是否同源待定位。
4. 双平台代表集 60 个（按册最大余数配额、册内均匀抽）：qemu 侧 60/60 签名完整正确，gem5 Minor 侧仅 11/60 写出完整流，49 个为上述 0 B 缺陷；双平台逐槽对照因此 11/60 pass。
**遗留问题**：建议登记 issue + 后续任务：① gem5 Minor FS semihosting 参数块/缓冲区 store 可见性（含 `SYS_EXIT` code 掩 0 风险）→ 已立 **`m21-gem5-010`**（P1）+ `ISS-m21-001`；② `atomic_rmw` 点号 4 在 Minor 下失败 → 已立 **`m21-gem5-011`**（P2）+ `ISS-m21-002`。本件不修代码。

## 审阅记录

#### 第 1 轮 engineer 自审
自审方式：自主逐行审查 evidence 脚本 + 现场重跑。审查结论：主判据/分类/负控/拒绝主工作树均有可达 FAIL 路径；未改仓库源码（`git status` 空）。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 主判据原命令无 `--books-root tests/inst`，只会跑 01 册 38 个镜像，达不到 275 | ✅已修 | run.sh phase B 加 `--books-root tests/inst`；`--scan-only` 现场核出 275 `.S` | 主判据日志 `275 个 id / 275 个镜像`；classify total=275 |
| F2 双平台代表集 classify 把未抽样的 215 个镜像当 `missing` | ✅已修 | analyze.py：`missing` 仅在全量口径计算（`--expect-total == 册内总数`） | rep SUMMARY `missing=0`；主判据仍 `missing=0`（无未跑） |
| F3 注入负控放在 Minor 下：缺陷把 `SYS_EXIT` code 读成 0，负控等 `rc=1` 恒失败 | ✅已修 | phase F 自检改用 atomic（rc=1 真实暴露）；另加 phase G 证明 minor 下"rc=0 但签名空"仍判 FAIL | F 段 `ok=True rc=0 bytes=224`→`ok=False rc=1 bytes=0`→回绿；G 段 injected minor `ok=False rc=0 bytes=0` |
| F4 phase D 用 `check` 比较两个不同格式字符串，恒 FAIL/恒 PASS 无意义 | ✅已修 | 由 `rc!=0 && invalid-choice==1` 派生 `verdict=rejected` 再比较 | 两脚本均 `expected=rejected actual=rejected`，rc=2 |
| F5 只报"签名 0 B"无法支撑根因 | ✅已修 | phase G：同一 ELF atomic（176 B）vs minor（0 B）；minor 下插 16 nop 即 176 B、4 nop 不足 | G 段三条探针全 PASS（PASS/PASS/PASS） |
| F6 主工作树/非 git 目录可能误跑并写产物 | ✅已验 | run.sh 头部使用 `git rev-parse` + `git worktree list` 拒绝 | 主工作树 rc=2、非 git 目录 rc=2，均未产生新产物 |

自审补充：timeout(`rc=-2`)/blocked(无平台记录) 由 classifier selftest 的独立用例覆盖，均不计 pass；`run.sh` 全程重定向文件、逐条捕获 rc（无 `tee` 吞码）；注入/探针各用独立 phase 目录；整体 rc=1 是"真实失败镜像"的信号而非 harness 失败（已在完成区说明）。


#### 第 1 轮 reviewer 验收
独立重跑验收（不采信完成区转述）；命令均在任务 worktree 根执行，证据一律来自运行期证据目录内的 `run.sh` 与其产物。
1. **主判据重跑**：执行运行期证据目录内的 `run.sh` → rc=1，`failed_checks=2`；`run_asm_suite: 78/275 镜像通过（275 个 id；链例 + 故障链 646 例）`；`SUMMARY[gem5-minor] total=275 pass=78 fail=197 timeout=0 blocked=0 missing=0`、`fail subkinds: guest-rc=1 stream-empty=196 stream-short=0`；`SUMMARY[qemu,gem5] total=60 pass=11 fail=49 timeout=0 blocked=0 missing=0`；`== finished: elapsed=68s limit=14400s failed_checks=2 ==`。仅两条 `CHECK FAIL`：`full-suite verdict expected=0 actual=1`、`dual-platform rep (N=60, suite rc=1) expected=0 actual=1`（真实失败镜像所致），其余 15 条 CHECK 全 PASS。
2. **JSON 现场复算**（不看日志转述）：275 rows = 78 pass（rc 全 0、bytes 全 = expected_bytes）+ 196 fail_sig0（rc 全 0、bytes 全 0）+ 1 fail_guest（`atomic_rmw` rc=4）；timeout=0 / blocked=0 / missing=0；失败 197 行日志文件存在 197/197。代表集 60 rows：qemu `bytes==expected` **60/60**；非 pass 49 行 **gem5 bytes 全 0 且 qemu 全正确**，13 册全覆盖 ⇒ 49 例与 0 B 根因一致。
3. **抽样复现**：`ld.o_rrii_rd` minor `ok=False rc=0 bytes=0`（期望 176 B）、atomic `bytes=176`、我方另跑 timing `ok=True bytes=176`；`atomic_rmw` 我方在 atomic 下 `ok=True bytes=120`（通过），在 minor 下 rc=4 → `atomic_rmw.S:65 __CHECK_RD 4, rd7, 0x0`（点号 4 = fetch_sub 段）；nop 探针我方独立复现：插 16 条 → `ok=True bytes=176` PASS，插 4 条 → `ok=False bytes=0` FAIL。
4. **独立注入反例**（临时树 + 改证据目录内 `analyze.py`，注入前备份并记 md5 `242895910bb15b976059907eaee7d8d9`）：把 `classify()` 改为恒 `pass` → 重跑同一 `run.sh`：`SELFTEST ... FAIL` ×5、`CHECK FAIL classifier selftest expected=0 actual=1`、`failed_checks=1`、rc=1；`cp` 还原后 md5 相等（`242895910bb15b976059907eaee7d8d9`），再重跑回绿（selftest 6/6、注入自检 green→FAIL→green、探针 4/4 全 PASS，`failed_checks=2`，`elapsed=65s`）。
5. **拒绝执行**：非 git 目录 → `run.sh: not inside a git worktree` rc=2；新建 git 树（命中 `ROOT==MAIN` 同一代码分支）→ `run.sh: refusing to run in the main worktree (...)` rc=2；两次均无新产物。（真实主工作树执行受本次会话工具目录权限边界限制，未跑，如实记录。）
6. **不适用项**：现场 grep `run_picolibc_tests_tiny.py:773`、`run_embench_tiny.py:686` 均为 `choices=("qemu", "chipyard")`；实跑 `--engine gem5` → `error: argument --engine: invalid choice: 'gem5'`、rc=2（2/2）。抽样口径复算：`sample.py --target 60` 重跑输出与记录的 60 个 id 逐行相同（确定性可复现）。
7. **二进制/墙钟**：`$GEM5` md5 `6d869867dcdce56a54d26fdf5f874810`、commit `ed8ff42cd86ce090d4459683e5622e189c5cf8f1`，与完成区一致；我方三跑墙钟 68/65/65 s，≪4 h 上限。
**约束核验**：`git status --porcelain -uall` 与 `git diff 8f32ee8c1 --name-only` 均仅本任务书 1 个文件；`components/**`、`tests/**`、`spec/**`、`contracts/**`、`.tao/contracts/**` 0 改动；无新 commit；判据现场派生（`expected` 来自 `.S` 点号扫描，`signature.parse` 断言长度与未写槽，单看 rc 会假绿）；timeout/blocked 由 classifier selftest 独立用例覆盖且不计 pass；完成区 12 行、自审 15 行；任务书无运行期绝对路径；证据目录含 `run.sh`/`sample.py`/`analyze.py`/两份 JSON/报告/日志/env/commands，日志名 `m21-gem5-009-*.log`。
**发现（均非阻断）**：F-a 第 3 次重跑出现 1 例 `blocked`（`rem.ub_orrr_rd`，`llvm-mc` 瞬时失败），单镜像复跑正常、分类正确未计 pass（并发负载偶发；完成区「0 blocked」为首跑事实）；F-b 完成区「墙钟 54 s（env 文件）」经我方重跑后 env 文件已更新为 65 s，该数字指针失效，收尾时改写为「首跑 54 s」；F-c 78 pass 中 `undi_reserved` 为 0 检查点镜像（bytes=0 即 pass），有效签名通过实为 77；F-d 真实缺陷尚未落 issue/后续任务（知识册 issues 文件无本任务记录）——受「只写证据目录 + 本任务书」约束工程师不可写，须由 architect 收尾登记。
**判决：Accepted** —— 验收命令块在本人重跑下全部复现、硬约束无违反；F-a~F-d 为记录/流程项，不构成返工理由。
**follow-up 建议（非本件缺陷）**：P1 立 issue + 任务「gem5 Minor FS semihosting 参数块/缓冲区 store 可见性（含 `SYS_EXIT` code 被读 0 风险）」，证据充分（atomic/timing 176 B vs minor 0 B、nop16 恢复、nop4 不足、只看 rc 会假绿）；P2 立「`atomic_rmw` 点号 4 在 Minor 下失败」定位任务，与 P1 stacked、先验是否同源；P3 并入 P1：核 `SYS_EXIT` code 掩 0 对全部失败镜像 rc 分类的影响。

# m20-spec-004: semihosting `SYS_ELAPSED`/`TICKFREQ` 时基口径（ISS-545 选 A）

**模块**：spec
**项目里程碑**：M20
**依赖**：无
**可并行分片**：否
**预估**：2–4 h
**档位**：小改（复核 ≤20 min）
**状态**：已验证
**执行环境**：本地

## 背景（用户 2026-12-01 裁定 A）

`ISS-545`：`SYS_ELAPSED`/`SYS_TICKFREQ` 的时基三平台不可比——**QEMU 返回宿主单调时钟**（`semihosting/arm-compat-semi.c`：`get_clock() - clock_start`，`TICKFREQ = 1e9`），**gem5 返回仿真 tick**（`BaseSemihosting::callElapsed64` 走 `curTick()`；本仓 DADAO 同样 `elapsedTicks(curTick())`）。其它 ISA（ARM/RISC-V）也是这个格局，没有统一时基。

用户裁定 **A**：契约明确「tick 由实现定义、允许宿主时钟」，测试侧改用 `cfx_time`/指令数做判据。这与既有 `ADR-0058 D1` 一致。

## 目标

1. **契约措辞**（`.tao/contracts/contract-semihosting.md §3`）：
   - `SYS_ELAPSED` 的 tick **由实现定义**，允许返回宿主时钟；`SYS_TICKFREQ` 描述该 tick；
   - **不得**把 `SYS_ELAPSED`/`SYS_TICKFREQ` 用作性能或超时判据；性能判据用 guest 自有时基（`cfx_time`，1 count = 1 ns）或指令数；
   - 引用 `ADR-0058 D1`（原文已裁定），不重复立 ADR。
   - **版本号不升**（用户未认可；只记内容，若需升号另问）。
2. **测试侧清理**：
   - `tests/ee-tiny/run_ansibench_tiny.py`：确认无「按 semihosting 秒」的判定（注释里 coremark 语料的 `>=10 s` 自校验属**语料自身**，不改语料）；若驱动里有基于 `clock()` 的阈值，改为不判定或按 `cfx_time`；
   - 在脚本 docstring 写明「coremark 的 `>=10 s` 自校验依赖宿主时基 ⇒ 在 gem5/chipyard（仿真 tick）上可能报 invalid，属**预期分类**，不作为移植失败」。
3. **机械门控（可选但建议）**：`check-rule-refs` 或小脚本断言「测试代码不得把 `SYS_ELAPSED`/`TICKFREQ` 返回值与秒/超时阈值比较」；若实现成本高，至少加一条 grep 白名单式检查（列出已知合法用途：日志/时间戳）。

## 验收

1. 契约 diff 只改 §3 的两行 + 引用；`check-contract-spec-facts`、`check-spec-drift`、`check-rule-refs` rc=0。
2. 驱动侧：`run_ansibench_tiny.py` docstring 与判定口径一致；`python3 tests/ee-tiny/run_ansibench_tiny.py --self-test`（若有）或最小 filter 跑 rc=0。
3. 若加门控：注入「把 elapsed 当秒比较」的样例 ⇒ 必须红；还原回绿。
4. 不改 spec 正文（`spec/`）以外的语义；不改 `ADR-0058`（已是 Accepted）。

## 约束

独立 worktree（分支 = `m20-spec-004`）；不提交 git；不改组件/引擎；版本号不升；还原 `cp`+md5；完成区 ≤30 行、无运行期路径；新 issue 用 `ISS-m20-210`–`219`。

## 完成区

**测试结果**：证据脚本 19/19 PASS、rc=0；`check-contract-spec-facts`/`check-spec-drift`/`check-rule-refs` 各 rc=0；`--only dhrystone` rc=0（PASS，exit=0，size 68160/131072）；门控 `--self-test` 4 项 PASS（注入 2 命中 2；移除 1 命中 1；全清 rc=0；白名单前 1/登记后 0）。
**修改文件**：
- `.tao/contracts/contract-semihosting.md`：§3 `SYS_ELAPSED`/`SYS_TICKFREQ` 两行 + `[ADR-0058 D1]`（版本仍 0.8.1）
- `tests/ee-tiny/run_ansibench_tiny.py`：docstring 增「时基/预期分类」条（6 行）
- `tools/testcases/check_semihosting_timebase.py`：新增门控（注释/字符串剥离 + 括号配平合并 + 白名单 + 自检）
- `Makefile`：新目标 `check-semihosting-timebase`，接线 `_locked-check` + help + `.PHONY`
- 证据脚本（运行期证据目录内 `run.sh`，未入库）
**验收结果**：契约 `git diff` = +2/−2 且新增行都是 §3 服务表、版本头未变；注入 `elapsed_ticks / 1e9 > 5.0` ⇒ 门控 rc=1 且指向被改文件；`cp` 还原 md5 一致（`1496b387…`）⇒ rc=0；`make check-semihosting-timebase` rc=0。三个验收门控日志见运行期证据目录。
**新发现/坑**：
1. 门控首版按「物理行」扫描且把含注释/字符串的整行置空 ⇒ 跨行 `if (...)` 与尾注释写法漏报；改为字符区间掩码 + 括号配平合并（自检两支已钉住）。
2. coremark 的 `>=10 s` 自校验属语料自身，不得改语料；本驱动判定不涉时间（`judge()` 无 `wall`/`clock`），超时仅作宿主 liveness。
3. 建议沉淀：semihosting 时基三平台口径（QEMU 宿主时钟/gem5 chipyard 仿真 tick）+ 本门控的盲区（先存变量再比较抓不到）。
**遗留问题**：无。`ISS-545` 的 issue 状态关闭由主会话在 `/complete` 处理；契约附录 B 变更记录按本任务验收约束（只改 §3 两行+引用）未追加。
**附录 B 不补（reviewer 收尾定夺）**：`Process-02 §版本管理` 未要求变更记录，契约多次内容变更亦非系统性；§3 已引 `[ADR-0058 D1]`、任务书记「用户 2026-12-01 裁定 A」，可追溯性不缺。

## 审阅记录

### 第 1 轮 engineer 自审（2026-12-01）

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| Python 注释/字符串「整行置空」会吞掉同行代码（尾注释场景漏报） | ✅已修 | `strip_python` 改为按 token 字符区间打掩码 | self-test `bad.py` 带尾注释仍命中 2/2 |
| C 多行 `if (…)\n > timeout_s` 逐物理行扫描漏报 | ✅已修 | 新增 `logical_lines()` 括号配平合并 | self-test `bad.c` 跨行命中 |
| 括号不配平的病态文件会把整段并成一条 ⇒ 假阳性风险 | ✅已修 | `max_join=30` 截断 | 全树 587 文件 rc=0 |
| Py3.12 f-string 文本（`FSTRING_MIDDLE`）会被当源码 | ✅已修 | 加入丢弃 token 类型 | self-test + 全树 rc=0 |
| 白名单机制无自检（可能恒绿/恒红） | ✅已修 | 新增「白名单前 1 / 登记后 0」两支 | self-test 第 4 项 PASS |
| docstring 阈值口径与实现不一致（写死 `1000000000`、称「同一行」） | ✅已修 | 同步为「逻辑语句 / ≥9 位数字常数」 | 文档与 `TIME_RE` 一致 |
| 契约变更未记附录 B | ⏸延后 | — | 任务验收明确「diff 只改 §3 两行+引用」，由主会话按需裁定 |

### 第 1 轮 reviewer 验收（2026-12-01，本人重跑）

- **门控（本人输出）**：`check-contract-spec-facts` rc=0（PASS，C 类冲突 2 项为既有待裁定）、`check-spec-drift` rc=0（12 合约 0 错）、`check-rule-refs` rc=0（18 规则/367 引用）。
- **门控自跑**：`check_semihosting_timebase.py --self-test` 4/4 PASS rc=0；全树 587 文件 rc=0；`make check-semihosting-timebase` rc=0。
- **独立注入（reviewer 自做）**：向 `tests/ee-tiny/picolibc_clock_probe.c` 追加 `if (SYS_ELAPSED / sys_semihost_tickfreq() > timeout_s)` ⇒ rc=1、命中 `:54`；`cp` 还原后 md5 `45e5bdad…` 与审前相等 ⇒ rc=0（未用 git 还原）。
- **自检可达 FAIL（reviewer 注入）**：把匹配条件改成 `if False:` ⇒ self-test 3/4 项 FAIL、rc=1（「全清后 rc=0」项本就该 PASS）；`cp` 还原 md5 `a039d820…` 相等 ⇒ 4/4 PASS。白名单机制为「路径+行正则+理由」三元组，自检两支 1/0 可区分。
- **剥离/跨行实测**（`--root` 临时树）：尾注释、字符串、docstring、f-string、C 块注释均**不误报**；跨行 `if (…\n > timeout_s)` **命中**；`strip_c` 先判引号再判 `//`（串内 `http://` 不吞码）。盲区（先存变量再比较）已在 docstring 声明。
- **Makefile**：`check` ∈ `GATE_LOCKED_TARGETS` ⇒ 生成 `check:` → `_locked-check` 已含 `check-semihosting-timebase`；`make help` 第 89 行可渲染；`.PHONY` 命中；目标定义 1 处。
- **契约**：diff 恰 +2/−2 且全为 §3 两行、各带 `[ADR-0058 D1]`；版本头 `0.8.1`；`git status spec/ .tao/adr/` 空；`master..HEAD` 0 commit。
- **docstring ↔ 039**：一致——039 把 coremark（4 GiB 申请被拒→SIGSEGV，`ISS-m20-101`）与 hint（超预算）分别归因、**语料未改**；本 docstring 的 `>=10 s → invalid` 只限定 gem5/chipyard 仿真 tick，标签「预期分类」与 039「用例本身不适用/模型速度」不冲突（不同通道、不同成因）。
- **附录 B 待定项结论（不阻断）**：`docs/Process-02 §版本管理` 只要求版本随 spec/、**未要求**变更记录；本契约 m13-spec-009/m18-spec-007/m20-spec-002 等多次内容变更仅 1 条附录 B（记录非系统性）；无门控检查；§3 已引 `ADR-0058 D1`、本任务书已记用户裁定 ⇒ **本任务不必补**，记 finding 由 architect 收尾定夺（要补即 1 行、版本仍 0.8.1）。
- **判决：Accepted**（6 项核验本人重跑全过、约束无违反；唯一非阻断 finding = 上条）。


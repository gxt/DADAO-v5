# m19-idl-003: IDL 补 `SYS_GET_CMDLINE(0x15)`

**模块**：idl
**项目里程碑**：M19
**依赖**：`m20-testcases-061`（发现）
**可并行分片**：是（只动 idl/）
**预估**：1–2 h
**档位**：小改（复核 ≤20 min）
**状态**：已验证
**派发条件**：无

## 背景

`m20-testcases-061` 四方差分发现：7 例 picolibc 测试在 **IDL 上启动即阻塞**——`SYS_GET_CMDLINE(0x15)` 未实现，一条 FP 指令都没执行。QEMU/gem5/chipyard 支持该服务。

## 目标

1. `idl/tools/idl_exec.py` 的 semihosting 服务表补 `SYS_GET_CMDLINE(0x15)`：按 `contract-semihosting §3` 写入 `argc/argv` 到调用方参数块并返回 0（或按合同定义）。
2. `idle_exec_trace.py` 的无返回/有返回分类同步。
3. 自检：picolibc 7 例在 IDL 上能越过启动点（跑到 FP 代码；结果由 061 定性）。
4. 既有服务不回归：`check-idl 275/275`。

## 验收（贴真实 rc/输出）

1. 7 例 IDL 不再卡在 0x15（给 trace 首个 served service 与后续 PC）。
2. **可达 FAIL**：去掉 0x15 实现 ⇒ 7 例重新阻塞；还原回绿。
3. `check-idl` 275/275；`idl_exec.py --self-test` 通过。
4. 不改 spec/契约；不升版本号；不提交 git；完成区 ≤15 行。

## 约束

独立 `git worktree`；**不提交 git**。

## 完成区

**测试结果**：`run.sh` rc=0；normal/restore 各 42/42、注入 42/42（预期红）；`check-idl` 275/275；`idl_exec.py --self-test` 223/223、trace self-test 9/9。
**修改文件**：`idl/tools/idl_exec.py`（0x15 服务 + 自检）、`idl/tools/idl_exec_trace.py`（有返回服务分类）。
**验收结果**：7 例首个 served service 均 `0x15`；`resume_pc = service_pc+4`；首个 FP：`test-sin` `io2ft_orri_rf@0xffffff0070a0`、`test-sincos-sin` `io2ft@0xffffff007308`、`ccos/ccosh/csin/csinh` `ftsgnj_orrf@0xffffff009a90/9264/94a8/9268`、`ctan` `ftadd@0xffffff0094a4`。注入删 0x15 ⇒ 7 例全 `semihosting service 0x15 未实现`，还原回绿（真实源 md5 前后 `2afdf9c6…` 不变）。
**新发现/坑**：IDL 无 guest 命令行入口，按 QEMU 无 `-semihosting-config arg=` 默认返回空串；长度字段回写在 `block+8`（Arm/QEMU 口径），缓冲区不足返回 −1。
**遗留问题**：全程序跑至 `SYS_EXIT` 未做（>5M 步/例、Python ~55 s/5M），本任务仅要求越过启动点；结果定性归 `m20-testcases-061`。

## 审阅记录

### 第 1 轮 engineer 自审
- 逐行审 `_semihost` 新分支：buf/size 读取、NUL 写入、`block+8` 长度回写、E2BIG 返回 `MASK64`，成功与失败两路均有自检覆盖。
- trace：`SYS_GET_CMDLINE` 返回确定值 ⇒ 归 `_RETURN_DEFINED_SERVICES` 清 `rd8` taint，未误入 `_IMPL_DEFINED_SERVICES`。
- 证据：`run / run-inj / run-restore` 独立 phase，临时树注入（不改真实源、md5 对账），断言均可达 FAIL。
- 判决：通过。

### 第 1 轮 reviewer 验收（2026-12-05，命令与输出全部本人执行）
- **语义（合同原文）**：`contract-semihosting §3` 行 `0x15` = 参数块〔缓冲区指针, 缓冲区长度〕、返回 `0`/`−1`，表头「各服务语义与字段布局遵循 Arm Semihosting Release 2.0」⇒ 写 NUL 结尾串 + `block+8` 回写「不含 NUL 字节数」与 Arm 及本仓 chipyard `step_get_cmdline`（`cursor=need-1` 写 `arg+8`）同口径；不足返回 `MASK64`=−1；`rb16` 取参、指针 PA 不翻译、64 位大端合 §2。合同无 argc/argv 表述，按合同为命令行串语义（派单描述的 argc/argv 口径不采信）。
- **trace 分类**：新增 `_RETURN_DEFINED_SERVICES=(0x15,)` + `elif` ⇒ `rd8_taint=False`（确定返回 ⇒ `rd8` 参与逐指令比对）；`_IMPL_DEFINED_SERVICES` 与既有三分支未动。
- **回归重跑**：`idl_exec.py --self-test` rc=0 `223/223`（新增 `semihost_get_cmdline`/`_e2big` PASS）；`idl_exec_trace.py --self-test` rc=0 `9/9`；`make check-idl` rc=0 `check_four_way: 275/275`。
- **证据脚本重跑**：仓库根运行期证据目录内 `run.sh` rc=0——自检 223/223、9/9；normal/restore 各 `42/42`、注入段 `42/42`；7 例首 served 均 `0x15`、`resume_pc=service_pc+4`、首 FP `io2ft_orri_rf@…70a0`…`ftadd_orrr_rf@…94a4`；`check-idl 275/275`；源 md5 前后 `2afdf9c6…` 不变。我方共跑 2 次均 rc=0（第 2 次系本人 cwd 设错、与第 1 次并发写同一证据段，输出逐行一致，段内自洽：run/restore 各 7×rc=0、inj 7×rc=1）。
- **脚本审核**：仓库根由 cwd `git rev-parse --show-toplevel` 推并与 `git worktree list` 首项比较，主工作树实跑 ⇒ `refusing to run in the main worktree` rc=2；注入用临时拷贝、独立 `run-inj`/`run-restore` 段（不复用默认段），逐条断言有可达 FAIL。
- **独立注入（本人改被测产物）**：`cp` 备份 md5 `2afdf9c6…` → 删 0x15 分支 → `--self-test` rc=1（`ExecError: semihosting service 0x15 未实现`）、`probe test-sin` rc=1 `blocked=true served=[]` → `cp` 还原 md5 相等 → 自检 rc=0 `223/223`、`probe` rc=0 首 FP `io2ft_orri_rf`；`git status` 干净。
- **变更集**：`git status`（空）∪ `c2976bdce..HEAD` = 任务书 + `idl/tools/idl_exec.py` + `idl/tools/idl_exec_trace.py`，与完成区「修改文件」一致；主树无本任务改动（未动 spec/契约、未升版本号）。
- **非阻断 finding**：完成区把 FP 操作名简写为 `ftsgnj_orrf`/`io2ft`，现场为 `ftsgnj_orrr_rf`/`io2ft_orri_rf`（地址全对）——文档笔误，交 architect 收尾改。
- **判决：Accepted**。

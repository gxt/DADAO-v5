# m21-testcases-019: `api/main` ucontext ABI 冲突（mcontext_t*/sigcontext*，ISS-m21-007）

**模块**：testcases
**项目里程碑**：M21
**依赖**：`m21-testcases-018`（同模块 testcases 串行；018 合入后再派）
**可并行分片**：否（`tdd/` 与必要工具链补丁单写者）
**预估**：8–12 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地（testcases + 工具链/sysroot 现状）

## 背景（ISS-m21-007）

libc-test 的 `api/main` 编译失败：`signal.c:97` `incompatible pointer types initializing 'mcontext_t *'` / `struct sigcontext *`（`tdd/ee-user/run_libc_test_user.py:341-352` 记 musl 头 `uc_mcontext` 是 `struct sigcontext`（2080B）而 libc-test 期待 `mcontext_t`（2048B））。目前驱动把它当 blocked/ABI 诊断，非引擎缺陷但测试未解。

## 目标

1. 复现 `api/main` 编译诊断；查明三方口径：`sdd/spec/DADAO-21-ABI`（及反汇编/寄存器上下文布局）、musl/sysroot 头定义、libc-test `api/main` 的 `mcontext_t` 期待；确认是 sysroot 头过旧/补丁缺、libc-test 期待与 DADAO ABI 不符、还是驱动分类策略问题。
2. 按 spec 真源做最小正确处置：
   - 若 DADAO ABI 规定 `mcontext_t`/`ucontext` 布局，修复对应层（sysroot/musl 头补丁或测试适配器 / 驱动编译选项）；不得擅自改 `sdd/spec`/`sdd/contracts`；
   - 若 libc-test 用例本身与 DADAO ABI 不兼容，需从 spec/ABI 给出证据并做合规处置（如适配补丁/明确 known-fail 但不得再用无证据 blocked 兜底），由 reviewer 判定是否接受。
3. 回归：`run_libc_test_user.py` 代表集 / 331 pass 不回归；`api/main` 状态（pass 或明确的 ABI 合规处置）有可达 FAIL 注入；不改 ISA 语义；改动层如涉及工具链头文件/补丁，须给补丁来源/门控（私有树/重建）。

## 验收

1. 根因表（ABI/spec 条文、musl 头、libc-test 代码/行号）与处置说明；`api/main` 编译/运行结果或合规处置证据。
2. 回归：libc 337 代表结果不回归（列出基线 vs 修复），`m21-testcases-003/004/006` 等既有判据不回归。
3. 注入：改回错误头/驱动/判据 ⇒ 断言红；`cp`+md5 还原绿（真实输出/退出码）。
4. 门控：`check-knowledge-refs`、`check-index-blobs`、`check-manifests-guard`、`check-task-number-refs`、相关 `tdd/`/工具链门控 rc=0；`sdd/` 0 改；未提交/不 push；完成区 ≤30 无运行期路径；`**状态**` 改 `待验收`；第 1 轮自审。
5. 证据落运行期证据目录 `run.sh` + 日志/`*_EXIT`。

## 约束

- 主要改 `tdd/**`；若确需工具链/sysroot 头补丁，限定到对应组件补丁集并走组件补丁门控，在完成区披露；不改 `sdd/`；不提交/不 push。
- 不从实现反推 spec；ABI 期望以 `sdd/spec/`/`sdd/contracts/` 为准。

## 根因表与处置

| 层 | 现场证据 | 结论 |
|---|---|---|
| spec/契约 | `sdd/spec/DADAO-21-ABI-应用程序二进制接口.md` 0.9.5、`sdd/contracts/contract-abi.md` 搜索 `ucontext/sigcontext/mcontext` 均 0 命中 | 规范未定义 libc `ucontext_t` 成员类型；不改 `sdd/`。布局真源取既有内核 uapi：`kernel/linux/patches/arch/dadao/include/uapi/asm/{sigcontext,ucontext}.h.patch` 与 `kernel/signal.c.patch` 静态断言（`user_regs_struct` 2048 B，`rd/rb/ra/rf` 偏移 0/512/1024/1536；`sigcontext` 2080 B；`ucontext` 2248 B、`uc_mcontext@168`） |
| musl 头 | `toolchain/musl/patches/arch/dadao/bits/signal.h.patch` 生效后：`mcontext_t`=2048 B 寄存器文件；`struct sigcontext { mcontext_t regs; __unused[4]; }`；`ucontext_t.uc_mcontext` 类型为 `struct sigcontext` | `ucontext_t.uc_mcontext` 必须是 `mcontext_t`（POSIX 类型面；其他 musl arch 如 riscv64/aarch64/x86_64 均如此），否则 `mcontext_t *` 与成员地址类型不兼容 |
| libc-test | `src/api/signal.c:97` `F(mcontext_t,uc_mcontext)`（宏第 3 行展开为 `{mcontext_t *y = &x.uc_mcontext;}`） | 期望是 POSIX 合规检查，非语料与 ABI 固有不兼容；错误来自 musl 头的 C 类型选择 |
| driver | `tdd/ee-user/run_libc_test_user.py` 旧 `ABI_UCONTEXT_ID`/`abi_ucontext_evidence` 将 `api/main` 收为 known-fail 并称「documented ABI deviation」 | sdd 无此条文；该兜底把可修的 C 类型缺陷标成 known-fail，已删除 |

**处置**：仅改 musl 头补丁的 C 类型：2048 B 寄存器文件改名 `__dadao_user_regs`，`struct sigcontext`（寄存器文件 + 4 保留字，2080 B）别名 `mcontext_t`，`ucontext_t.uc_mcontext` 类型改 `mcontext_t`。线格式零变化（2080/168/2248 不变），`pthread_cancel.c` 的 `.regs.MC_PC` 不变；删除 driver 的 ucontext known-fail 兜底；组件 `series` 29 不变并登记 changelog。不改 ISA、`sdd/`、语料与测试期望。

## 待裁定

- 无（`api/main` 与 DADAO ABI 可兼容：只改类型别名，布局不变，不涉及用户语义裁定；若未来要把 `mcontext_t` 冻结为 2048 B 寄存器文件需另裁，本任务未走该路径）。

## 完成区

**测试结果**：默认段 33/33 PASS；注入段 19/19 PASS；`run.sh` 退出码 0；主工作树执行拒绝 rc=2。
**修改文件**：`tdd/ee-user/run_libc_test_user.py`；`toolchain/musl/patches/arch/dadao/bits/signal.h.patch`；`toolchain/musl/changelog.md`；本任务书。
**验收结果**：`api/main` static/dynamic 均 PASS（exit=0）；全量 337 static 基线（旧头+新 driver）`pass=334 fail=0 known-fail=2 blocked=1 rc=1`（`api/main` blocked，诊断 `incompatible pointer types`）→ 修复 `pass=335 fail=0 known-fail=2 blocked=0 rc=0`，基线 334 个 pass 无丢失、known-fail 集不变（`functional/strptime`、`regression/flockfile-list`）；几何探针 `ucontext=2248 uc_mcontext_off=168 uc_mcontext_size=2080 mcontext_t=2080 sigcontext=2080 user_regs=2048 rd=0 rb=512 ra=1024 rf=1536 type_compat=1`；`m21-testcases-003` classify/replay、shared-classifier 4 driver 探针、tset smoke 5 类全 PASS。
**验收结果（门控）**：`check-knowledge-refs`、`check-index-blobs`、`check-manifests-guard`、`check-task-number-refs`、`check-component-changelog`、`check-run-artifacts`、`check-musl-freshness` rc=0；私有 musl 源树 `configure --disable-shared + make` rc=0；`check-patch-tree --source-state musl`（私有源树）rc=0 / musl 0 problem；全量 `check-patch-tree` 的 10 条 gem5 问题为基线既有（私有与默认问题集逐行相同，KNOWN-RED 非本任务）。
**新发现/坑**：① sdd/契约无 ucontext 条文，驱动旧 known-fail 声明无规范依据；② 归档 `m20-infra-028` 的几何断言仍写 `sizeof(mcontext_t)==2048`，后继复跑需同步为 2080（`uc_mcontext=2080/ucontext=2248/off=168` 不变）；③ `tools/infra/musl_sigframe_probe_user.c` 使用 `uc_mcontext.ip` 顶层字段，自 D02 起已不成立，非本任务范围，建议另立任务；④ 合入后需主会话对共享源树执行 musl `apply-series` + `build-musl`/`build-musl-shared` 刷新 source stamp/安装根，之后默认 `check-patch-tree`/`check-tset-libc-smoke`/`check-musl-freshness` 才回到共享树绿灯。
**遗留问题**：无（合并后重建为组件补丁流程的合并动作，见新发现④）；运行期证据见运行期证据目录内的 `run.sh`；**非阻断发现处置（记档，不返工）**：① 归档 `m20-infra-028` 几何断言与 `tools/infra/musl_sigframe_probe{,_user}.*` 仍按 `mcontext_t==2048`、`uc_mcontext.ip` 顶层字段（D02 起已失效、无任何门控引用），合入后另立一件统一修；② `pthread_cancel.c` 的 `#ifdef CANCEL_GOT` 分支 `uc_mcontext.MC_GOT` 在 D02 后不可编译（dadao 未定义 `CANCEL_GOT`、未编译到，先于本任务存在）；③ 任务分支基线 `874400819` 落后 master `7a3ed4fd9`（+3），本次已 rebase。**ISS-m21-007 关闭**：根因（musl 头 C 类型）已修 + `api/main` static/dynamic PASS + 337 闭环，待共享 musl 树刷新、`check-musl-freshness`/`check-tset-libc-smoke` 回绿后由主会话把 `issues-m21.yaml` 该条 `open→closed` 并留一句结论。**合入后共享 musl 刷新清单**（主会话执行）：`replay_source.sh musl` → `build-musl` / `build-musl-shared` → 刷新 source stamp/安装根 → 默认 `check-patch-tree`/`check-tset-libc-smoke`/`check-musl-freshness` 回到共享树绿灯。

## 审阅记录

#### 第 1 轮 engineer 自审

逐行审查：musl 头只改类型别名（`__dadao_user_regs`/`struct sigcontext`/`mcontext_t`/`uc_mcontext`），布局 2080/168/2248 与内核 uapi 静止断言一致；`pthread_cancel.c` 的 `.regs.MC_PC` 访问路径不变；driver 仅删 `ABI_UCONTEXT_*` 常量、证据函数、admission 与审计分支，无残留引用；补丁 index hash 由 make_patch 导出，注释无任务号/日期/辩解句。发现与处置：

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 默认段 `make check-patch-tree` 失败返回 rc=2，不是 rc=1 | ✅已修 | run.sh 断言改期望 2 | 默认段 `patch-tree-private/default-rc` PASS |
| F2 注入段 grep 存在性断言真值写反 | ✅已修 | 改为 `grep -c` 计数比较 1/0 | 注入段 19/19 PASS |
| F3 driver docstring 残留空双反引号句 | ✅已修 | 改写 gem5 阻塞依据说明 | `py_compile` rc=0 |
| F4 私有 musl 副本缺 `src/time/strptime.c` 致基线全量 strptime 假 FAIL | ✅已修 | `make_musl_fixed` 复制该证据文件 | 基线/修复全量 JSON 断言 PASS |
| F5 归档 `m21-testcases-004` 探针仍指 `tests/` 且用 018 前的 `FAULT_NAMES`/`guest_signal_death` | ❌不修（归档证据未改；当前判据由 shared-signature 4 driver 探针覆盖） | 无 | `regress-shared-classifier-4-drivers` 19/19 PASS |
| F6 `check-patch-tree` 10 条 gem5 问题为基线既有 | ⏸延后（非本任务；按基线 problem 集逐行 diff 判等） | 无 | `patch-tree-problem-set-equals-baseline` PASS |

#### 第 1 轮 reviewer 验收

**重跑（本机实跑；命令 = 仓库根执行运行期证据目录内的 `run.sh` + 参数）**
- `run.sh` → `SUMMARY phase=default checks=33 fails=0`，`RC=0`（首跑与还原后回绿各一次，均 33/33）；`run.sh --inject` → `SUMMARY phase=inject checks=19 fails=0`，`RC=0`，`restore-driver-md5-equal` 实测 `ee02f47e69acefc714d8af7aac7d7a59`。
- 主工作树执行同一脚本 → `run.sh: refusing to run in the main worktree`，`MAIN_RC=2`。
- 独立反例注入①（改被测补丁：`mcontext_t uc_mcontext` 改回 `struct sigcontext`）→ `RC=1`，`gate-check-index-blobs expected_rc=0 actual_rc=2`（`index new-hash 86dfd2c does not match content blob 8ded2da`）。
- 独立反例注入②（`typedef struct sigcontext mcontext_t` → `typedef struct __dadao_user_regs mcontext_t`，即回到 2048 B 旧形态）→ `RC=1`，4 FAIL：`geometry-probe-build-run`/`geometry-values`/`check-index-blobs`/`musl-private-static-build`，编译实证 `error: no member named 'regs' in 'struct __dadao_user_regs'`。
- 还原 `cp` 备份回写 + `md5sum -c` 4/4 `OK`（`signal.h.patch=9df0504b6ed520be8cf888f69e82af75`）→ 回绿 `RC=0`、33/33。
- `make check-patch-tree`（主仓 master `7a3ed4fd97f07a8e0e0374cd536cdd1d9fa6f6af`，取自 `git rev-parse master`）→ `RC=2`、`check-patch-tree: 10 problem(s)`，全部 `gem5`、musl 0 ⇒ 完成区「10 条 gem5 基线既有」属实；本任务 worktree 默认树另有 2 条 musl（⑨/⑥ in-flight，合入后 apply-series 消除），私有树 musl 0 problem。
- `python3 tools/infra/check_task_number_refs.py --root .` → `PASS (0 hits)`，`rc=0`。

**约束核验**：ABI 逐项对齐内核 uapi 补丁（`user_regs_struct` 2048 @rd/rb/ra/rf 0/512/1024/1536、`sigcontext` 2080、`ucontext` 2248、`uc_mcontext@168`），重建头 175 行只改类型别名、线格式零变化；`pthread_cancel.c` 的 `uc_mcontext.regs.MC_PC`（`MC_PC=rb[0]`）路径不变，私有 musl `configure --disable-shared + make` rc=0 即编译实证；POSIX 类型面 `mcontext_t *y = &x.uc_mcontext` 成立（`type_compat=1`）。驱动 `ABI_UCONTEXT_*`/`abi_ucontext_evidence` 0 残留，known-fail 仅剩 ISS251/ISS255（`fixed-full.json` 内 `MALIGN SIGBUS alignment`、`musl %s parse-only` 各 1），未加任何 `-Wno-error` 类弱化；337 基线 `334/0/2/1` → 修复 `335/0/2/0`，gain=`api/main`、pass 无丢失。门控我自跑：knowledge-refs/index-blobs/manifests-guard/task-number-refs/component-changelog/run-artifacts/musl-freshness 全 rc=0，`--source-state musl` OK。边界：变更集恰 4 文件（driver + musl 补丁 + changelog + 本任务书）、`sdd/` 0 改、HEAD `87440081994d5b3afb595d028decaac556eca338` 未动、未提交未 push、完成区 9 行、任务书与本记录无运行期路径、状态 `待验收`；注入段独立 phase 目录不复用默认段；脚本变更集断言用 `merge-base` ∪ 未提交。

**判决：Accepted**（33/33、19/19、主树 rc=2、两次独立注入红 + `cp`/md5 还原回绿，全部为本人实跑输出与退出码）。

**发现（不阻断，交 architect）**：① 归档 `m20-infra-028` 几何断言与 `tools/infra/musl_sigframe_probe{,_user}.*` 仍按 `mcontext_t==2048`、`uc_mcontext.ip` 顶层字段（D02 起已失效、无任何门控引用）⇒ 建议合入后另立一件统一修；② `pthread_cancel.c` 的 `#ifdef CANCEL_GOT` 分支 `uc_mcontext.MC_GOT` 在 D02 后已不可编译（dadao 未定义 `CANCEL_GOT`，未编译到，先于本任务存在）；③ 任务分支基于 `87440081994d5b3afb595d028decaac556eca338`，master 已至 `7a3ed4fd97f07a8e0e0374cd536cdd1d9fa6f6af`（+3，均取自 `git rev-parse`）⇒ 合入前须 rebase。

**ISS-m21-007 关闭建议**：根因（musl 头 C 类型）已修 + `api/main` static/dynamic PASS + 337 闭环 ⇒ 待共享 musl 树刷新、`check-musl-freshness`/`check-tset-libc-smoke` 回绿后，把 `issues-m21.yaml` 该条 `status: open → closed` 并留一句结论。

**合入后共享 musl 树刷新清单**：① squash 合入前 `git merge-base --is-ancestor master <任务分支>`（不成立先 rebase）；② 主会话单写者跑 `tools/infra/replay_source.sh musl`（重置到 manifest base → 应用 master 补丁集 → `--source-state musl` 复核）；③ `make build-musl` + `make build-musl-shared` 刷新 source stamp/安装根；④ `make check-patch-tree`（musl 段 0 problem，gem5 10 条仍为基线）、`make check-musl-freshness`、`make check-tset-libc-smoke` 回绿；⑤ 再更新 issue 与台账终态。

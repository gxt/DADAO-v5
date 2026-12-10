# m23-llvm-002: DADAO 后端补 `log2` libcall

**模块**：llvm
**项目里程碑**：M23
**依赖**：`m23-userland-005`（证据：python3 `mathmodule.c` 报 `no libcall available for flog2`）
**可并行分片**：否（单点 libcall 注册）
**预估**：2–4 h
**档位**：小改（复核 ≤20 min）
**状态**：已验证

## 背景

`m23-userland-005` 交叉构建 python3 时，`mathmodule.c` 的 `log2()` 被 clang 变成 `llvm.log2.f64`，DADAO 后端报 `no libcall available for flog2`。当前用 `-fno-builtin-log2` 绕过（`userland/buildroot/patches/package/python3/python3.mk.patch`）。

事实：`DADAOSubtarget.cpp` 已注册 `LOG_F32`/`LOG_F64`/`LOG10_F64`（`m20` / `LLVM-080t` / `LLVM-103t` 历史条目），**没有 `LOG2_F32`/`LOG2_F64`**。这是覆盖缺口，不是设计限制。

## 目标

1. 在 `components/llvm-project/patches/llvm/lib/Target/DADAO/DADAOSubtarget.cpp.patch` 注册：
   - `RTLIB::LOG2_F32 -> RTLIB::impl_log2f`
   - `RTLIB::LOG2_F64 -> RTLIB::impl_log2`
   注释写清来源（`m23-userland-005` 的 python3 证据）与「只在此处注册、不扩到其它数学 libcall」的边界；补丁用私有树 + `make_patch` 导出，禁手改 `.patch`。
2. 回归证据：一个最小 C 文件调用 `log2()` 与 `log2f()`，编译 + QEMU user 运行，输出 `3.0`/`3.0f`。
3. 评估移除 workaround：在私有源树把 python3 补丁里的 `-fno-builtin-log2` 去掉，重建一次 python3；若仍有其它 `log2` 调用点失败，记录并保留 flag（不静默删）。

## 验收标准（逐条贴真实 rc/输出）

1. 修复前：最小 C 文件编译 rc≠0 且输出 `no libcall available for flog2`；修复后编译 rc=0，QEMU user 运行输出 `3`/`3`、rc=0。
2. 反证：删除 `LOG2_F64` 注册条目 ⇒ 同一文件回到 `no libcall available`（可达 FAIL）；`cp`+md5 还原后回绿。
3. `check-patch-tree`（私有源根）0 problem；`check-index-blobs`/`check-component-changelog`/`check-tasks`/`check-knowledge-refs`/`check-dirs` rc=0。
4. 若新增 lit/CodeGen 向量：`check-lit`（或对应门控）rc=0，且删条目后该用例红。
5. 不改 spec/契约/QEMU/gem5；组件 manifest 版本号不擅自升级；完成区 ≤30 行、不写运行期路径。

## 约束

- 只改 `components/llvm-project/**`、必要测试文件与本任务书；不改 `userland/`（移除 `-fno-builtin-log2` 若需落地，另立小任务或在完成区写明建议）。
- 不 commit、不 push；临时目录 `/tmp/opencode/m23-llvm-002/`。

## 完成区

**测试结果**：通过 33/33；失败原因：无（运行期证据目录内的 `run.sh`，默认段 + I1/I2 注入段 + 回绿段各自独立 phase 目录，无 SKIP）。
**修改文件**：`components/llvm-project/patches/llvm/lib/Target/DADAO/DADAOSubtarget.cpp.patch`、`components/llvm-project/changelog.md`、`tests/unit/llvm/lit/CodeGen/DADAO/p1-fp-libcall-log2.ll`（新增）、本任务书。
**验收结果**：
- 修复前（共享安装根 clang；`-fno-math-errno` 令 `log2()` 成 `llvm.log2.*`）：探针与 python3 `Modules/mathmodule.c` 均 `error: no libcall available for flog2`、rc=1。
- 修复后（私有源树构建的 clang）：两探针与 `mathmodule.c` 编译 rc=0（汇编 `call [rb0, log2]`/`call [rb0, log2f]`）；静态链接后 `qemu-dadao` 输出 `3 3`、rc=0。
- 反证：删 `LOG2_F64` 行→f64 探针与新 lit 用例红、f32 探针仍绿；删 `LOG2_F32` 行→对称；`cp`+md5（`120b465f…`）还原并重建后全绿。
- CodeGen lit（私有工具链）：73/73 rc=0（含新用例）；新用例断言 f64→`call [rb0, log2]`、f32→`call [rb0, log2f]`。
- `check-patch-tree`（私有源根）rc=0：13 套 523 patches OK；`check-index-blobs`/`check-component-changelog`/`check-tasks`/`check-knowledge-refs`/`check-dirs` 全 rc=0。
- `check-lit`（旧共享安装根）KNOWN-RED：失败集与基线**逐名相同**（4 个 MC：`cfx-codes`/`cfx2-escape-frame`/`e_flags`/`rela`，别名/机器名表陈旧）＋本新用例（安装根未重建），合入侧重装后应回绿。
**新发现/坑**：
- `-O2` 下 clang 对 `log2()` 仍发普通 `call log2`，不查 RTLIB 表；只有 `-fno-math-errno`（等价的 fast-math 语义）才成 `llvm.log2.*` 内在调用——复现/回归必须带该开关；python3 的 `mathmodule.c` 在其构建参数下正走这条路径。
- 私有最小构建（`LLVM_TARGETS_TO_BUILD=DADAO`、`LLVM_ENABLE_PROJECTS=clang`、`Release`）跑 CodeGen lit 时，`llc` 从 `<exe>/../share/dadao/cfx-aliases.txt` 解析 `cfx_*` 名（LLVM-135t 数据表），未拷贝该表会出现 3 个 atomics 假红。
- 静态链接 musl 程序须带 compiler-rt builtins（printf 的 `fmt_fp` 引 `__eqtf2`/`__multf3` 等），只给 `libc.a`+`libm.a` 会 undefined symbol。
**遗留问题**：
- 合入侧须 `replay_source.sh llvm-project` → 重建 `clang`/`llc` → `install-host`，再跑 `make check-lit`；在此之前新用例对旧安装根为红。
- `userland/buildroot/patches/package/python3/python3.mk.patch` 的 `-fno-builtin-log2` 现已可撤（本任务未越界改 `userland/`）：建议另立小任务，撤后重建 python3 并同步 `userland/buildroot/README.md` 说明。
- 任务目标 3 的「评估」以 `mathmodule.c` 单 TU 从红转绿完成，未做 python3 全量重建；未发现其它 `log2` 调用点。
- 组件 manifest 版本号未升级；未改 spec/契约/QEMU/gem5。

## 审阅记录

#### 第 1 轮 engineer 自审
| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| 证据脚本 restore 段目录未建，日志写失败、注入态 clang 未重建 | ✅已修 | `restore_and_verify` 内 `mkdir -p` | 重跑 33/33 PASS |
| 注入判据把 `f32` 与 `F32` 直接比较（大小写），注入目标被当作对照 | ✅已修 | 先派生 `lo=F32/F64` 再比较 | I1 红 f64/绿 f32、I2 对称 |
| 链接缺 compiler-rt builtins（`__eqtf2`/`__multf3` undefined） | ✅已修 | `BUILTINS` + 入 `--start-group` | `link rc=0`，`3 3` |
| `check-patch-tree` 断言 grep `0 problem`，工具成功时不打印该串 | ✅已修 | 改判 rc=0 且含 `patches OK` | `523 patches OK` rc=0 |
| 私有构建缺 `share/dadao/cfx-aliases.txt`，3 个 atomics 用例假红 | ✅已修 | 证据脚本按约定拷贝合约表 | CodeGen 套件 73/73 rc=0 |
| 边界注释举例写了 `floorf`，但 `FLOOR_F32` 已注册 | ✅已修 | 例子改 `exp2`/`pow`/`sin` | 补丁 grep；重建后证据全绿 |
| 新增注释行 81 列（含 2 空格缩进），疑超 LLVM 80 列 | ❌不修 | 未改 | 同文件既有注释同为 81 列（如 80/82/108 行），与既有风格一致 |


#### 第 1 轮 reviewer 验收

**重跑（reviewer 亲自执行，工作树内相对路径；证据在运行期证据目录内的 `run.sh` 及其 phase 日志）**
1. 执行该 `run.sh` → `run.sh: PASS`、`EXIT=0`，`CHECK …: OK` **33 条 / FAIL 0**（与完成区 33/33 一致）：pre-fix 共享安装根 clang rc=1 `no libcall available for flog2`（最小探针与 python3 `mathmodule.c` 各命中）；post-fix 私有树 clang 三探针 rc=0、`link rc=0`、`qemu-dadao` stdout `3 3` rc=0；`CodeGen lit suite Passed: 73 (100.00%)`；`check-patch-tree（私有源根）13 patch set(s), 523 patches OK`；I1 删 `LOG2_F64` ⇒ f64 红 / f32 绿 / lit 红，I2 对称；两次 `cp`+md5 还原（`456c912f…`）后回绿、私有源树 `git status` 0 行。
2. reviewer 独立抽核（不经 `run.sh`）：共享安装根 clang `-O2 -fno-math-errno` → rc=1 且 `error: no libcall available for flog2`（去掉该开关则 rc=0、不走 RTLIB 表）；私有树 clang `-S` rc=0 且汇编 `call [rb0, log2]` / `call [rb0, log2f]`；`ld.lld` 静态链接 rc=0；`qemu-dadao` 输出 `3 3`、rc=0。
3. reviewer 独立注入（改被测产物：私有源树删 `LOG2_F64` 行，md5 `456c912f…`→`31a06cfe…`）→ 重跑同一 `run.sh` **rc=1、`run.sh: FAIL`**（FAIL 8 条：`check-patch-tree … actual=rc=2`、`restore … log2_f64 green: FAIL … no libcall available for flog2`、`lit case green: FAIL`、`private source tree clean: FAIL actual=1`）→ `cp`+md5 还原（`456c912f…` 相等、`git status` 0 行）→ `ninja` 重建 rc=0 → 重跑 `run.sh` **rc=0、33 OK、FAIL 0**。
4. `run.sh` 仓库根判据：在主工作树执行 → **rc=2** `refusing to run in the main worktree`（拒跑可达）。
5. lit 收集与红绿：共享安装根 `llvm-lit …/CodeGen/DADAO` → `Total Discovered Tests: 73`、仅 `FAIL: p1-fp-libcall-log2.ll`（`.ll` 后缀被收集，其余 72 绿）；`make check-lit` **rc=2**、`194` 例 `Failed: 5` = 4 个 MC（`rela`/`cfx-codes`/`e_flags`/`cfx2-escape-frame`，与基线逐名相同；本任务 `git diff` 未碰 MC/契约/安装根，属基线红）＋本新用例（共享安装根未重装）⇒ **合入后 `replay_source`→重建→`install-host` 范围，不计缺陷**（与完成区 KNOWN-RED 声明一致）。
6. 门控（reviewer 自跑）：`check-index-blobs` rc=0（386 new-file OK）、`check-component-changelog` rc=0（PASS）、`check-tests-index` rc=0（PASS 517）、`check-tasks` rc=0（报告型）、`check-dirs` rc=0（PASS）、`check-patch-tree DADAO_SOURCE_ROOT=<私有源根>` rc=0（13 sets / 523 patches OK）。
7. 快照对账：验收前后 `git status --porcelain -uall` 均 0 行；4 个交付文件 md5 前后相等（补丁 `1ae91528…`、changelog `e2238f95…`、lit `ae05ee72…`、任务书 `2ff5ea78…`，写入本记录前测得）；私有源树 `DADAOSubtarget.cpp` md5 回到 `456c912f…` 且 `git status` 0 行。

**约束核验**：改动集 = 4 文件（补丁 / changelog / 新增 lit / 本任务书），无 Makefile·门控·manifest·`series`（100 行不变）·spec·契约·QEMU·gem5·`userland/` 改动；补丁两条注册 + 注释含来源（`m23-userland-005`）与边界（只补 log2，`exp2`/`pow`/`sin` 不扩）；新注释行内容 ≤79 列；lit 命名/风格与 `p1-fp-libcall-log{,f}.ll` 同族、无运行期路径；完成区 18 行 ≤30、其数字与我重跑逐项一致；验收期间 reviewer 未 commit/push，分支仅 architect 的 WIP `7f355a4c1`。

**非阻断 finding**：① 自审表「新增注释行 81 列」与实测不符——新增行最长 79 列（含 diff `+` 前缀 80），文档级笔误，交 architect 收尾改；② `run.sh` 默认段用既有 `clang`/`llc` 不先重建，源码注入未重建时默认段仍绿（我在注入轮实测到该窗口），红由其后注入/还原段承担——脚本健壮性备注，不改判。

**判决：Accepted**

#### 提交审计（architect · WIP 第 1 次）
| 项 | 结论 |
|---|---|
| 文件集对账 | 完成区 4 项 == `git status -uall --short` 逐项一致；无 Makefile/门控脚本改动、无越界文件 |
| 补丁风格 | `LOG2_F32->impl_log2f`/`LOG2_F64->impl_log2` 与既有 LOG/LOG10 同风格；注释注明来源(m23-userland-005)与边界(不扩其它 math libcall) |
| lit 用例 | `p1-fp-libcall-log2.ll` 与 sibling 命名/风格一致，`check-lit` 按 `.ll` 后缀发现可收集；`check-tests-index` 仅对 inst `.S` 双射、`.ll` 无需入 unit.yaml（与 m20-i128-pair.ll 等 ~10 个未索引用例同态）；无运行期路径 |
| changelog | 一条、列表式体例，`check-component-changelog` PASS |
| 门控 | `check-patch-tree`(私有源根) 523 patches OK rc=0；`check-index-blobs` 386 new-file OK；`check-tests-index` PASS(517) |
| 抽核 | 私有 clang 编译 `log2()`/`log2f()` 探针 rc=0，汇编 `call [rb0, log2]`/`call [rb0, log2f]`；lld 静态链接 rc=0；`qemu-dadao` 输出 `3 3` rc=0 |
| 提交 | `WIP: m23-llvm-002 补 LOG2_F32/F64 libcall` |

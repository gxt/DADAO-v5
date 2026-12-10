# m23-llvm-005: DADAO 后端补 f128 `LOG10`/`LOG2` libcall

**模块**：llvm
**项目里程碑**：M23
**依赖**：`m23-llvm-004`（f32/f64 已补）、`m23-userland-004`（stress-ng 需 `log10l`/`log2l` 的证据）
**可并行分片**：否（单点注册）
**预估**：1–2 h
**档位**：小改（复核 ≤20 min）
**状态**：已验证

## 背景

事实：`DADAOSubtarget.cpp` 已注册 `LOG_F128 -> impl_logl_f128`，但 **没有** `LOG10_F128` / `LOG2_F128`。`log10l()`/`log2l()`（`long double` = f128）直接报 `unsupported library call operation`，导致 `userland/buildroot` 的 stress-ng 补丁只能保留 `-fno-builtin-log10l/log2l`。

## 目标

1. 在 `components/llvm-project/patches/llvm/lib/Target/DADAO/DADAOSubtarget.cpp.patch` 注册：
   - `RTLIB::LOG10_F128 -> RTLIB::impl_log10l_f128`
   - `RTLIB::LOG2_F128 -> RTLIB::impl_log2l_f128`
   （以 `RuntimeLibcalls.def` 实际符号名为准；若某符号不存在，记录并只补存在的那个，禁止猜名。）注释写来源与边界。
2. 回归：最小 C 调用 `log10l(1000.0L)`、`log2l(8.0L)`，`--target=dadao-unknown-linux-musl`、`-O2 -fno-math-errno`，编译 rc=0，汇编含对应 `call [rb0, log10l]`/`log2l`；静态链接（musl + compiler-rt builtins）后 QEMU user 输出 `3`。
3. 反证：删任一条注册 ⇒ 对应探针回 `unsupported library call operation`；`cp`+md5 还原后回绿。
4. 新增/复用 CodeGen lit 用例，断言 f128 → 对应 libcall。

## 验收标准（逐条贴真实 rc/输出）

1. 修复前两条探针均 rc≠0（`unsupported library call operation`）；修复后 rc=0、汇编正确。
2. QEMU user 输出 `3`/`3`、rc=0。
3. 反证红绿（删条目 / `cp`+md5 还原）。
4. `check-patch-tree`（私有源根）0 problem；`check-index-blobs`/`check-component-changelog`/`check-tests-index`/`check-tasks`/`check-knowledge-refs`/`check-dirs` rc=0。
5. 不改 spec/契约/QEMU/gem5；组件 manifest 版本号不擅自升级；完成区 ≤30 行、不写运行期路径。

## 约束

- 只改 `components/llvm-project/**`、必要测试与本任务书；不改 `userland/`。
- 不 commit、不 push；临时目录 `/tmp/opencode/m23-llvm-005/`。

## 完成区

**测试结果**：通过 46/46；失败原因：无（运行期证据目录内的 `run.sh`，默认段 + I1/I2 注入段 + A1/A2 回绿段各自独立 phase 目录，启动自检「私有源树 clean」，无 SKIP）。
**修改文件**：`components/llvm-project/patches/llvm/lib/Target/DADAO/DADAOSubtarget.cpp.patch`、`components/llvm-project/changelog.md`、`tests/unit/llvm/lit/CodeGen/DADAO/p1-fp-libcall-log10l-log2l.ll`（新增）、`tests/unit/llvm/ir-lli/manifest.yaml`（新 lit 入 `exclude`）、本任务书。
**验收结果**：
- 真实 impl 符号名：本基线已无 `RuntimeLibcalls.def`，真源为 `llvm/include/llvm/IR/RuntimeLibcalls.td`；`defm log10`/`defm log2` 的多类生成 `impl_log10l_f128`/`impl_log2l_f128`，生成头 `RuntimeLibcalls.inc` 实测 `impl_log10l_f128 = 2698, // log10l`、`impl_log2l_f128 = 2704, // log2l`（另有发出 `log10f128` 的 `impl_log10f128`，未用）。
- 修复前（共享安装根 clang，`-O2 -fno-math-errno`）：`log10l(1000.0L)`、`log2l(8.0L)` 均 rc=1 `fatal error: error in backend: unsupported library call operation`；f128 `logl` 对照 rc=0、`call [rb0, logl]`。
- 修复后（私有源树 clang）：两条探针 rc=0，汇编含 `call [rb0, log10l]`/`call [rb0, log2l]`；静态链接（musl `libc.a` + compiler-rt builtins）rc=0；`qemu-dadao` 输出 `3`/`3`、rc=0。
- 反证：I1 删 `LOG10_F128`（md5 变）→ 重建（`Linking CXX executable bin/clang-23`）→ `log10l` 回 `unsupported library call operation`、`log2l` 对照仍绿、lit 红；I2 删 `LOG2_F128` → 对称红绿。两次 `cp`+md5（`ce1a0287…`）还原并重建后全绿。
- CodeGen lit（私有工具链）：75/75 rc=0（含新用例）；新增用例断言 f128→`call [rb0, log10l]`/`[rb0, log2l]`。
- ir-lli 结构闭包（L2 `check-unit` 第 4 项的入口 `tools/testcases/diff_ir_lli.py`）：rc=0、`structural: on-disk=108 include=20 exclude=88 unclassified=0 overlap=0 missing=0`、`hits 20/20`、`diff_ir_lli: PASS`（新 lit 已登记 `class: no-value-entry`）。
- `check-patch-tree`（私有源根）rc=0：13 套 535 patches OK；`check-index-blobs`/`check-component-changelog`/`check-tests-index`/`check-tasks`/`check-knowledge-refs`/`check-dirs` 全 rc=0。
- 不改 spec/契约/QEMU/gem5/userland；组件 manifest 版本号未升；`series` 100 不变。
**新发现/坑**：
- 该基线把 `RuntimeLibcalls.def` 换成了 `RuntimeLibcalls.td`（TableGen）；名字由 `LibmLibcallImpls` 多类生成，`impl_<rt>l_f128`（发出 `log10l`）与 `impl_<rt>f128`（发出 `log10f128`）两套并存，选错会链接到不存在的 `log10f128`。
- 报错串是 `unsupported library call operation`（类型合法化 `makeLibCall`），不是 f32/f64 那类 `no libcall available for flog*`；断言按实测串写。
- 探针必须带 `-fno-math-errno`，否则 clang 直接发 `call log10l` 不经 RTLIB 表，修复前后都「绿」。
**遗留问题**：
- 合入侧须 `replay_source.sh llvm-project` → 重建 → `install-host`，之后 `make check-lit` 才对新用例回绿（共享安装根现无这两条注册）。
- stress-ng 撤 `-fno-builtin-log10l`/`log2l` 属 `userland/` 范围（本任务未越界）。

## 审阅记录

#### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| 任务提示的 `RuntimeLibcalls.def` 在本基线不存在，符号名须另找 | ✅已修 | 查 `RuntimeLibcalls.td` 的多类 + 生成头 `RuntimeLibcalls.inc` 取真实名 | inc 行 `impl_log10l_f128 = 2698, // log10l`、`impl_log2l_f128 = 2704, // log2l` |
| `impl_log10l_f128`（→`log10l`）与 `impl_log10f128`（→`log10f128`）两套名并存，选错即链接错符号 | ✅已修 | 选 `l_f128` 两套名，并用汇编 + 运行期双重确认 | 汇编 `call [rb0, log10l]`；QEMU 输出 `3` |
| 「删任一条」须证明每条各自承重，而非只测删除整体 | ✅已修 | 注入拆 I1（删 LOG10）/I2（删 LOG2），各带另一条绿对照与 lit 红 | I1：log10l red / log2l green；I2：log2l red / log10l green |
| `cp -p` 还原保留旧 mtime，ninja 可能不重建 → 假绿 | ✅已修 | `restore_src` 内 `cp -p` 后 `touch`，并断言重建后探针回绿 | A1/A2 段 log10l/log2l 均 rc=0 |
| 上次运行若死在注入态，重跑会把注入态当基线 | ✅已修 | 默认段首断言「私有源树 clean at start」 | 首轮 rc=0、0 modified entries |
| lit 用例若用 f128 常量字面量可能语法不合法 | ✅已修 | 改用第二参数作 addend（同时防 tail call） | lit 新用例 PASS；suite 75/75 |
| 注释声称 stress-ng 带 `-fno-builtin-log10l/log2l`，须核实 | ✅已修 | grep `userland/buildroot` 确认两条都在（不改 userland） | `stress-ng.mk.patch` 14–15 行含两 flag |
| 新条目是否会顶掉既有 f128 `log` 注册 | ❌不修（无需改） | 条目追加在 `LOG_F128` 之后，未动旧行 | 补丁 grep 旧行仍在；`logl` 对照修复前后均 `call [rb0, logl]` |
| （架构师审计发现）新 lit 未登记 `tests/unit/llvm/ir-lli/manifest.yaml` 的结构闭包，`diff_ir_lli` 报 `unclassified=1` | ✅已修 | 在 `exclude` 按 `p1-fp-libcall-log10f.ll` 同格式追加 `p1-fp-libcall-log10l-log2l.ll`（`class: no-value-entry` + reason 含任务号）；顺带把该组注释的「these two」改为「these」（4 条后不再为真，仅动同一块注释） | `diff_ir_lli.py` rc=0：`on-disk=108 include=20 exclude=88 unclassified=0 overlap=0 missing=0`、`hits 20/20`、`PASS` |

#### 第 1 轮 reviewer 验收

**重跑记录（reviewer 自己执行；以下输出/退出码均为实跑原文）**
- 文件集：`git show --name-only 534d6d9fa` = 5 项（patch M / changelog M / 新 lit A / manifest M / 任务书 M），无 Makefile / `series` / manifest 版本 / spec / 契约 / QEMU / gem5 / userland 改动；patch `@@ -0,0 +1,289 @@` 与其 `+` 行数 289 相符。
- 符号名：生成头 `impl_log10l_f128 = 2698, // log10l`、`impl_log2l_f128 = 2704, // log2l`（并存的 `impl_log10f128 = 2697 // log10f128`、`impl_log2f128 = 2703 // log2f128` 未使用）。
- 修复前共享 clang（`-O2 -fno-math-errno`）：`log10l`、`log2l` 均 rc=1 `fatal error: error in backend: unsupported library call operation`。
- 修复后私有 clang：两探针 rc=0，汇编 `call [rb0, log10l]` / `call [rb0, log2l]`；静态链接 rc=0；`qemu-dadao` 输出 `3`/`3` rc=0。
- 证据脚本审核：每条断言均有可达 FAIL 路径（`bad()` 置 `fail=1`；重建失败 / 注入后 md5 不变 / lit 非红 / qemu 输出不符皆判红）；注入段用独立 phase 目录（`inj-log10`、`inj-log2`、`restore-*`，不与默认段共用）；主树执行被拒，实测 `run.sh: refusing to run in the main worktree` rc=2。
- 重跑运行期证据目录内 `run.sh`：`run.sh: PASS`、`RUN_EXIT=0`、46 CHECK / 0 FAIL（= 完成区 46/46）。
- reviewer 独立注入（改被测 patch，非 engineer 自检）：删 `LOG2_F128` 注册行 ⇒ md5 `53fae333…` → `a2d35640…` ⇒ 重跑同一脚本 `run.sh: FAIL`、`RUN_EXIT=1`，首条即 `CHECK patch LOG2_F128: FAIL expected=impl_log2l_f128 actual=line absent`（另 `check-patch-tree` rc=2）；`cp` 还原 md5 相等后重跑 `run.sh: PASS`、`RUN_EXIT=0`、46 CHECK / 0 FAIL。
- `diff_ir_lli.py --work-dir`（审查者自建目录）：rc=0，`structural: on-disk=108 include=20 exclude=88 unclassified=0 overlap=0 missing=0`、`hits 20/20`、`diff_ir_lli: PASS`。
- 门控实跑 rc：`check-patch-tree`（私有源根）rc=0、`13 patch set(s), 535 patches OK`；`check-index-blobs` rc=0（390 new-file OK）；`check-component-changelog` rc=0（12 文件 × 4 断言 PASS）；`check-tests-index` rc=0（517 条）；`check-tasks` rc=0（①=1 即本任务，报告型不阻断）；`check-knowledge-refs` rc=0（0 具体引用 / 0 悬空）；`check-dirs` rc=0。
- 快照对账：验收前后 `git status --porcelain -uall` 逐行相同（仅 ` M 本任务书`，为 architect 提交审计段，reviewer 未提交）；5 项文件 md5 前后逐项相同；私有源树 md5 `ce1a0287…` 前后相同且 `git status` 0 条；证据脚本 md5 `4ad24983…` 未变。

**约束核验**：不 commit / 不 push ✅（全程无 git 写操作）；未改实现 ✅（patch、changelog、manifest、lit 的 md5 前后一致）；只动本任务书 ✅（见快照）；完成区 18 行 ≤30、任务书无运行期路径 ✅；临时目录仅用审查者自建目录 ✅。

**判决：Accepted**

**finding（非阻断，交 architect 收尾处置）**
1. 新 lit 在共享安装根仍红：实测共享 `llc` 跑该用例 exit=134 `LLVM ERROR: unsupported library call operation`（对照 `p1-fp-libcall-log10f.ll` exit=0）。故合入后、执行 `replay_source.sh llvm-project` → 重建 → `install-host` 之前，`make check-lit`（`check-unit` 成员）对新用例必红；与完成区「遗留问题」一致，合入侧须按此顺序执行。
2. changelog 新条目插在 `m23-llvm-004` 之前（同为 2026-12-11，任务号逆序）；门控不判，建议收尾时调序。

#### 提交审计（architect）
- 档位：`WIP:`（状态 `待验收`，reviewer 未验收）。
- 提交号：`534d6d9fa`（分支 `m23-llvm-005`，只 commit 不 push）。
- 文件集对账：`git diff --cached --name-only` 5 项 = 完成区「修改文件」5 项，逐项一致（patch M / changelog M / 新 lit A / manifest M / 任务书 M）；无漏提、多提、越界。
- 抽核：`check-patch-tree`（私有源根）rc=0（13 套 535 patches OK）；私有 clang `log10l`/`log2l`（`--target=dadao-unknown-linux-musl -O2 -fno-math-errno`）编译 rc=0、汇编 `call [rb0, log10l]`/`call [rb0, log2l]`；静态链接（musl `crt1.o`+`libm.a`+`libc.a`+compiler-rt builtins）rc=0、`qemu-dadao` 输出 `3`/`3` rc=0；符号名核实 `impl_log10l_f128 = 2698, // log10l`/`impl_log2l_f128 = 2704, // log2l`（未误用 `impl_log10f128`/`impl_log2f128`）；`diff_ir_lli.py`（`--work-dir` 运行期证据目录）rc=0、`structural: on-disk=108 include=20 exclude=88 unclassified=0 overlap=0 missing=0`、`hits 20/20`、`PASS`；`check-tests-index`（517 条）/`check-tasks`/`check-knowledge-refs`/`check-dirs` 全 rc=0。
- 无 Makefile/门控/组件 manifest 版本改动；`series` 100 不变。

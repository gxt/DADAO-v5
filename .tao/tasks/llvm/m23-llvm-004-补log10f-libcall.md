# m23-llvm-004: DADAO 后端补 `LOG10_F32` libcall

**模块**：llvm
**项目里程碑**：M23
**依赖**：`m23-llvm-002`（LOG2 已补，模式可复用）、`m23-userland-004`（stress-ng 需 `log10f` 的证据）
**可并行分片**：否（单点注册）
**预估**：1–2 h
**档位**：小改（复核 ≤20 min）
**状态**：已验证

## 背景

事实（`DADAOSubtarget.cpp` 现状）：已注册 `LOG_F32`、`LOG_F64`、`LOG10_F64`、`LOG2_F32`、`LOG2_F64`、`LOG_F128`，**没有 `LOG10_F32`**。`m23-userland-004` 构建 stress-ng 时因缺少数学 libcall 只能加 `-fno-builtin-log*`；`m23-llvm-002` 只补了 LOG2。

## 目标

1. 在 `components/llvm-project/patches/llvm/lib/Target/DADAO/DADAOSubtarget.cpp.patch` 注册 `RTLIB::LOG10_F32 -> RTLIB::impl_log10f`，注释写清来源与边界（只补 f32 log10，不扩其它数学 libcall）；私有树 + `make_patch` 导出。
2. 回归：最小 C 文件调用 `log10f(1000.0f)`，带 `-fno-math-errno -O2` 编译，断言不再报 `no libcall available for flog10f`；QEMU user 运行输出 `3`（静态链接带 compiler-rt builtins）。
3. 反证：删该注册条目 ⇒ 同一文件回到 `no libcall available`；`cp`+md5 还原后回绿。
4. 评估 `userland/buildroot` stress-ng 补丁的 `-fno-builtin-log*` 是否可撤（只写结论，不改 `userland/`）。

## 验收标准（逐条贴真实 rc/输出）

1. 修复前编译 rc≠0 且 `no libcall available for flog10f`；修复后 rc=0，汇编含 `call [rb0, log10f]`。
2. QEMU user 运行输出 `3`、rc=0。
3. 反证红绿（删条目 / `cp`+md5 还原）。
4. `check-patch-tree`（私有源根）0 problem；`check-index-blobs`/`check-component-changelog`/`check-tasks`/`check-knowledge-refs`/`check-dirs` rc=0。
5. 不改 spec/契约/QEMU/gem5；组件 manifest 版本号不擅自升级；完成区 ≤30 行、不写运行期路径。

## 约束

- 只改 `components/llvm-project/**`、必要测试与本任务书；不改 `userland/`。
- 不 commit、不 push；临时目录 `/tmp/opencode/m23-llvm-004/`。

## 完成区

**测试结果**：通过 27/27；失败原因：无（运行期证据目录内的 `run.sh`，默认段 + I1 注入段 + 回绿段各自独立 phase 目录，启动自检「私有源树 clean」，无 SKIP）。
**修改文件**：`components/llvm-project/patches/llvm/lib/Target/DADAO/DADAOSubtarget.cpp.patch`、`components/llvm-project/changelog.md`、`tests/unit/llvm/lit/CodeGen/DADAO/p1-fp-libcall-log10f.ll`（新增）、本任务书。
**验收结果**：
- 修复前（共享安装根 clang，`-O2 -fno-math-errno`）：`log10f(1000.0f)` rc=1 `error: no libcall available for flog10`；f64 `log10()` 同参数 rc=0、汇编 `call [rb0, log10]`（对照）。
- 修复后（私有源树 clang）：`log10f` 编译 rc=0、汇编 `call [rb0, log10f]`；静态链接（musl `libc.a` + compiler-rt builtins）rc=0；`qemu-dadao` 输出 `3`、rc=0。
- 反证 I1：删 `LOG10_F32` 行（md5 变）→ 重建（`Linking CXX executable bin/clang-23`）→ `log10f` 回 `no libcall available for flog10`、新 lit 用例红，f64 对照仍绿；`cp`+md5 还原并重建后全绿。
- CodeGen lit（私有工具链）：74/74 rc=0（含新用例）；新增用例断言 f32→`call [rb0, log10f]`。
- `check-patch-tree`（私有源根）rc=0：13 套 523 patches OK；`check-index-blobs`（386 new-file）/`check-component-changelog`/`check-tasks`/`check-knowledge-refs`/`check-dirs` 全 rc=0。
- 不改 spec/契约/QEMU/gem5；`series` 100 不变、组件 manifest 版本号未升级。
**新发现/坑**：
- 真实报错串是 `no libcall available for flog10`（DAG 节点名不带类型后缀），不是任务书写的 `flog10f`；断言按实测串。
- stress-ng 的 6 个 `-fno-builtin-log*`（`package/stress-ng/stress-ng.mk`）：`-fno-builtin-log10/log10f/log2/log2f` 四项**可撤**（均已在 RTLIB 注册）；`-fno-builtin-log10l`/`log2l` **不可撤**——`long double`=f128 的 `LOG10_F128`/`LOG2_F128` 未注册，`log10l` 直接 backend fatal `unsupported library call operation`（rc=1）。仓库内 `userland/buildroot` 仅 python3 的 `-fno-builtin-log2`（LOG2 已注册，可撤，属 m23-llvm-002 遗留）。
- 探针必须带 `-fno-math-errno`，否则 clang 直接发 `call log10f` 不经 RTLIB 表，修复前后都"绿"，断言不可达 FAIL。
**遗留问题**：
- 合入侧须 `replay_source.sh llvm-project` → 重建 → `install-host`，之后 `make check-lit` 才对新用例回绿（共享安装根现无该注册）。
- stress-ng 撤 `-fno-builtin-log*` 属 `userland/` 范围（本任务未越界）；f128 `LOG10_F128`/`LOG2_F128` 若需，另立任务。

## 审阅记录

#### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| 任务书预期报错串 `no libcall available for flog10f` 与实测 `flog10` 不符 | ✅已修 | 证据脚本与完成区一律用实测串 `flog10` | 修复前 rc=1 输出 `no libcall available for flog10` |
| 任务提示 triple `dadao-unknown-linux-musl` 与同族任务用的 `dadao-unknown-elf` 不同 | ✅已修 | 全部探针改用 musl triple（不再需 `-D__linux__`） | 编译/链接/QEMU 三段全绿 |
| 边界注释举例 `expf`/`powf`/`sinf` 是否已注册（写错即成假陈述） | ✅已修 | 先 grep 再写：`EXP_F32`/`POW_F32`/`SIN_F32`/`COS_F32` 均无注册 | 私有源树 grep 0 命中 |
| `RTLIB::impl_log10f` 枚举是否真实存在 | ✅已修 | 核对生成头 `impl_log10f = 2696 // log10f` | 新 clang 编译探针 rc=0（否则编译期枚举报错） |
| 注入段是否真的重建/重链接（防「源码改了但二进制没变」假红） | ✅已修 | 注入后断言 `Linking CXX executable bin/clang-23` 出现 | 注入段 rebuild.log 含该行，red 由新 clang 产出 |
| run.sh 默认段的 f128 断言依赖「`LOG10_F128` 未注册」这一现状 | ❌不修 | 不改（本任务只补 f32，f128 属另一范围） | 缺口已在「遗留问题」登记；若后续注册 f128，该断言需同步改写 |
| 补丁注释里的报错串写成 `flog10f`，与实测 `flog10` 不符（注释即交付物） | ✅已修 | 私有源树改注释 → `commit --amend` → `make_patch` 重导 | 重导补丁含 `// flog10", which is why`；`check-index-blobs` 386 new-file OK；证据重跑 27/27 |
| run.sh 若被 kill 在注入态，重跑会把注入态当基线（静默假绿风险） | ✅已修 | 默认段首加「private source tree clean at start」断言 | 该断言 rc=0、0 modified entries；注入态重跑会在此 FAIL |

#### 第 1 轮 reviewer 验收

**判决：Accepted**（2026-12-11 03:45，全部结论基于 reviewer 自己重跑的命令与退出码）

- **文件核验**（`git diff dc413e290 09060f0b9 --name-only` 仅 4 项，无 Makefile/门控/manifest/`series` 改动）：补丁只新增 `Info.setLibcallImpl(RTLIB::LOG10_F32, RTLIB::impl_log10f);` 一行 + 注释，`LOG_F32/LOG_F64/LOG10_F64/LOG2_F32/LOG2_F64/LOG_F128` 各行逐条 grep 核对未动；changelog 恰 1 条（`2026-12-11 m23-llvm-004`）；新 lit `p1-fp-libcall-log10f.ll` 的 RUN 行 / `CHECK-LABEL` / addend 防 tail 写法与 `p1-fp-libcall-log.ll`、`-log2.ll` 一致；完成区 4 项「修改文件」= diff 文件集，逐项一致。
- **重跑 run.sh（仓库根执行运行期证据目录内的 `run.sh`，4 次）**：① 默认+I1+回绿段 `run.sh: PASS`、`RUN1_EXIT=0`、27/27 OK（含 `pre-fix rc=1 'no libcall available for flog10'`、`post-fix rc=0 'call [rb0, log10f]'`、`qemu rc=0 stdout='3'`、`CodeGen lit Passed: 74 (100.00%)`、`check-patch-tree: 13 patch set(s), 523 patches OK`、注入段 `inject … lit rc=1 flog10`、`restore … cp+md5 801e11a1…`）。② **reviewer 独立注入**：自己 `sed` 删 `LOG10_F32`（md5 `801e11a1… → 0bb687a4…`，与工程师注入值相同）→ `ninja` 重建（`Linking CXX executable bin/clang-23`）→ 重跑 `run.sh` `RUN2_INJECTED_EXIT=1`，红在「post-fix log10f compile rc=1 `no libcall available for flog10`」「lit 用例 FAIL」「suite Passed: 73 (98.65%) Failed: 1」。③ 自己 `cp` 还原 + md5 相等 + 重建后 `RUN4_FINAL_EXIT=0`、27/27 OK、私有源树 clean、md5 回 `801e11a1…`。（run3 我首次还原漏 `touch`，`cp -p` 旧 mtime 致 ninja 未重建、run3 rc=1 —— 属 reviewer 操作失误，已按脚本同款 `touch`+重建口径重跑 run4 回绿，非交付物缺陷。）
- **reviewer 自建探针（不经 run.sh）**：共享安装根 clang `-O2 -fno-math-errno` 编 `log10f(1000.0f)` `SHARED_PRE_RC=1`、`error: no libcall available for flog10`（实串无 `f` 后缀）；f64 `log10()` 对照 `rc=0`、`call [rb0, log10]`；私有 clang 同参数 `PRIV_POST_RC=0`、`call [rb0, log10f]`。
- **门控（reviewer 重跑）**：`check-index-blobs` rc=0（386 new-file）、`check-component-changelog` rc=0、`check-tests-index` rc=0（517 条）、`check-tasks` rc=0、`check-knowledge-refs` rc=0、`check-dirs` rc=0。
- **两处「可撤」结论核对（只读补丁与 RTLIB 注册，未改 `userland/`）**：stress-ng 6 个 `-fno-builtin-log*` 确在同族任务分支的 `stress-ng.mk.patch` L14–15；`LOG10_F64/LOG10_F32/LOG2_F64/LOG2_F32` 已注册（实测私有 clang `log10/log10f/log2/log2f` 编译 rc=0）⇒ `log10/log10f/log2/log2f` 可撤；`LOG10_F128/LOG2_F128` 未注册（补丁仅 `LOG_F128`），实测 `log10l`、`log2l` 均 rc=1 `fatal error: error in backend: unsupported library call operation` ⇒ `log10l/log2l` 不可撤；python3 `-fno-builtin-log2`（`python3.mk.patch` L23）`LOG2_F64` 已注册 ⇒ 可撤。结论与完成区一致。
- **约束核验**：未 commit/push（`git log -1` 仍 `09060f0b9`）；未改实现（4 交付文件 md5 前后相同：patch `1df1a5d8…`、changelog `dbe214e0…`、lit `7cb61b9d…`、任务书 `57f6351f…`）；`git status -uall` 验收前后快照逐行一致（仅任务书 M）；未动 spec/契约/QEMU/gem5。
- **finding（不阻断）**：① run.sh 默认段 (b) 含 SKIP 分支（共享 clang 若已带注册），本次未触发、实为 rc=1 真红；② 任务书原文 `flog10f` 与实测 `flog10` 不符，已由完成区/自审更正，属文档级、已闭环；③ 合入侧须 `replay_source.sh` → 重建 → `install-host` 后 `make check-lit` 才回绿（遗留已登记，需 architect 排入合入流程）。

#### 提交审计（architect）
- 档位：`WIP:`（状态 `待验收`，reviewer 未验收）。
- 提交号：`09060f0b9`（分支 `m23-llvm-004`，只 commit 不 push）。
- 文件集对账：`git diff --cached --name-only` 4 项 = 完成区「修改文件」4 项，逐项一致（patch M / changelog M / 新 lit A / 任务书 M）；无漏提、多提、越界。
- 抽核：`check-patch-tree`（私有源根）rc=0（13 套 523 patches OK）；私有 clang `log10f(1000.0f)` `-O2 -fno-math-errno` 编译 rc=0、汇编 `call [rb0, log10f]`；静态链接 rc=0、`qemu-dadao` 输出 `3` rc=0；`check-component-changelog`/`check-tests-index`（517 条）/`check-index-blobs`（386 new-file）全 rc=0。
- 无 Makefile/门控/manifest 版本改动；`series` 100 不变。

# m20-llvm-010: 128 位 va_arg（__float128/_Float128/__int128）+ __int128 参数/返回 + SigAtomicType 收口

**模块**：llvm
**项目里程碑**：M20
**依赖**：无（先例 `m20-llvm-008`（组件补丁私有树重建流程）、`ADR-0030`（binary128）、`ADR-0031`（变参 ABI）均已合入，非阻塞；`m20-spec-013`（0.9.5 契约放宽）为**后续**任务，非本件前置）
**可并行分片**：否（LLVM 组件单写者；与任何动 `components/llvm-project/` 或 `tests/unit/llvm/` 的任务串行）
**预估**：3–5 h（含私有树改源 → `make_patch.py` 重导出 → `replay_source.sh` → `build-mc` → `install-host` 一次；后端 i128 配对镜像 f128 一次 + clang va_arg 一次）
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地（build-mc / install-host；qemu-user 运行小 C 程序）

## 背景（2026-12-03 ABI 审计，用户已定「三 ISA 一致就跟」）

### ① `va_arg(ap, __float128/_Float128)` 断言崩溃（ISS-m20-670）

`clang/lib/CodeGen/Targets/DADAO.cpp` 的 `classifyVAArg` 只特判 `BuiltinType::LongDouble`（RF、2 槽、Is16），`__float128`/`_Float128`（均映射 `BuiltinType::Float128`）落到 `isFloatingType()` 分支 ⇒ `C.Bank=RF; C.Slots=1`（只占 1 槽）。随后 `EmitVAArg` 走 `scalarFromSlot`，对 fp128 执行 `CreateIntCast(i64→fp128)`（`va.int`），触发 `castIsValid` 断言崩溃（已实测）。真源：`DADAO.h` 已设 `HasFloat128 = true`、`Float128Format = IEEEquad`（ADR-0030 Context fact 2）⇒ `__float128`/`_Float128` 与 `long double` 同为 binary128，应同走 RF 双槽、16 字节值高半在偶号（ADR-0031 D6）。

### ② `__int128` 参数/返回未成对、`va_arg` 静默截断（ISS-m20-671）

现状（三段，均缺「16 字节值成对」规则）：
- **命名参数**：`classifyArgumentType` 对 `BuiltinType::Int128/UInt128` 落到 `DefaultABIInfo ⇒ Direct(i128)`；后端把 i128 拆成 2 个**独立** i64（无 f128 式配对标记），两个半字各自按 `CCIfType<[i64], CCAssignToReg<[rd16…]>>` 分配 RD 槽 —— **无「偶数槽起 + 16B 对齐」规则**，奇数起会与 callee/`va_arg` 错位。
- **返回值**：`classifyReturnType` 同落 `Direct(i128)`；返回侧无 rd8/rd9 成对约定，两个 i64 半字按 `CCIfType<[i64], CCAssignToReg<[rd8…]>>` 独立分配。
- **va_arg**：`classifyVAArg` 对 `Int128/UInt128` 落到 `else { C.Bank=RD; C.Slots=1; }`：只读 1 个 i64 并 `sext→i128`、游标只前进 1 槽 ⇒ 值静默截断、后续参数错位。

真源/模板：后端**已有 f128 的成对机制**（`DADAOISelLowering.cpp` 的 `markF128Halves`（按 `OrigTy->isFP128Ty()` 标记两半字为 f128 marker）+ `CC_DADAO_F128_Pair`（RF 偶数槽对 / 16B 对齐栈、整值不拆半）+ `RetCC_DADAO_F128`（rf8 高/ rf9 低、不足退 sret）+ `DADAOCallingConv.td` 的 `CCIfType<[f128], CCCustom<…>>` 路由），RD 侧缺 i128 对应。16 字节值高半在偶号、偶数槽起、16B 对齐与 16 字节聚合一致（`contract-abi §4.2/§4.3`、ADR-0031 D6/D7）。「三 ISA 一致就跟」⇒ x86_64/aarch64/rv64 均以两槽支持 `__int128` 参数/返回/va_arg。

### ③ `SigAtomicType = SignedLong`（64）应为 `SignedInt`（32）（ISS-m20-672）

`clang/lib/Basic/Targets/DADAO.h` 的 `SigAtomicType = SignedLong`（⇒ `__SIG_ATOMIC_TYPE__` = `long`），而 x86_64/aarch64/rv64 与 musl（`arch/dadao/bits/alltypes.h.in`）均为 `int`(32)。「三 ISA 一致就跟」⇒ 改 `SigAtomicType = SignedInt`。

## 目标

1. ① `classifyVAArg`：`LongDouble` 特判分支扩展为 `LongDouble || Float128`（覆盖 `__float128`/`_Float128` 两种拼写），RF、2 槽、Is16。
2. ②-va_arg `classifyVAArg`：新增 `Int128 || UInt128` 分支 ⇒ RD、2 槽、Is16（16 字节值、高半在偶号）；读满两槽正确组装。
3. ①② `EmitVAArg` 的 `IsScalar` 判定（现只排除 `LongDouble`）追加排除 `Float128`/`Int128`/`UInt128`：使这三个 16 字节标量走「16 字节内存镜像加载」路径（`else { InAddr/StackAddr = Src; }` → `emitMergePHI` → `EmitLoadOfAnyValue`），而非 `scalarFromSlot` 的 `CreateIntCast`（该路径对 fp128 非法、对 i128 只读 1 槽截断）。
4. ②-参数 后端 `DADAOISelLowering.cpp`：`markF128Halves` 泛化为同时标记 i128（`OrigTy->isIntegerTy(128)`，用独立 marker VT 区分 RD/RF，如 `MVT::i128`）；新增 `CC_DADAO_I128_Pair`（RD 偶数槽对 `rd16/rd17…`、高半在偶号、无完整对则 16B 对齐栈槽整值不拆半）；`DADAOCallingConv.td` 加 `CCIfType<[i128], CCCustom<"CC_DADAO_I128_Pair">>`（置于 `CCIfType<[i64],…>` 之前）。
5. ②-返回 后端：新增 `RetCC_DADAO_I128`（`rd8`=高半、`rd9`=低半，按 part order；`rd8..rd15` 不足 ⇒ 未分配，`CanLowerReturn` 退 sret）；td 加 `CCIfType<[i128], CCCustom<"RetCC_DADAO_I128">>`；unpaired-half 校验（`LowerFormalArguments` 内 `isFP128Ty()` 判据处）扩展 i128。
6. ③ `SigAtomicType = SignedInt`。
7. 测试/证据（参数、返回、va_arg 各至少一例，见「验收」）+ `components/llvm-project/changelog.md` 按 M20 追加（体例 `check-component-changelog`）+ 本任务书。

## 范围（真源与落点）

- `components/llvm-project/patches/clang/lib/CodeGen/Targets/DADAO.cpp.patch`（`classifyVAArg` LongDouble/Int128/UInt128 分支 + `IsScalar` 排除项；**参数/返回侧预计无需改** —— `classifyArgumentType`/`classifyReturnType` 已经 `DefaultABIInfo ⇒ Direct(i128)`，后端按 `OrigTy->isIntegerTy(128)` 标记即可；工程师须核验 `OrigTy` 透传，若不透传再考虑 coerce 为 `[2 x i64]`，默认不引入）。
- `components/llvm-project/patches/llvm/lib/Target/DADAO/DADAOISelLowering.cpp.patch`（`markF128Halves` 泛化/新增 i128 标记、`CC_DADAO_I128_Pair`、`RetCC_DADAO_I128`、unpaired 校验扩展；镜像现有 f128 三件套）。
- `components/llvm-project/patches/llvm/lib/Target/DADAO/DADAOCallingConv.td.patch`（`CCIfType<[i128], CCCustom<…>>` 参数/返回路由）。
- `components/llvm-project/patches/clang/lib/Basic/Targets/DADAO.h.patch`（`SigAtomicType = SignedInt`）。
- 测试与证据：`tests/unit/llvm/lit/CodeGen/DADAO/`（后端 i128 参数/返回配对可用 `.ll`+llc 断言槽位，如 `m8-varargs-stack-align.ll` 式 offset/寄存器断言）+ 运行期小 C 程序（参数、返回、va_arg 三用例值，qemu-user）+ `clang -dM -E`（`__SIG_ATOMIC_TYPE__`）；`tests/case-ledger.tsv`（生成器重生成）。
- `components/llvm-project/changelog.md`、本任务书。
- **不改** `spec/`、`.tao/contracts/`、`Makefile`、其它 target 的 CodeGen/Basic、其它任务书。**禁手改** `.patch`（由私有树 `make_patch.py` 重导出）。

## 约束

1. 独立 worktree（分支 `m20-llvm-010`）；不提交 git；证据脚本 = 运行期证据目录内 `run.sh`；完成区 ≤30 行、无运行期路径。
2. 组件补丁走私有树：`tools/infra/private_source.sh llvm-project m20-llvm-010` → 改源 → `tools/infra/make_patch.py` 重导出 → `tools/infra/replay_source.sh llvm-project` → `make build-mc` → `make install-host`；判据 `check-patch-tree` 该组件段 0 problem。
3. 期望值以 **0.9.5 语义**为准：`contract-abi §4.2/§4.3` + `ADR-0031（D6/D7）` + `ADR-0030` + `DADAO.h`（`HasFloat128`/`Float128Format`）；i128 参数/返回/va_arg = 「16 字节值、高半在偶号、偶数槽起、16B 对齐、不足整值退栈/退 sret、不拆半」，不从实现反推。
4. 还原一律 `cp`+md5；禁 `git checkout`/`restore`/`stash`；源码还原后重建。**不升版本号**；不改 `spec/`/`.tao/contracts/`/`Makefile`。

## 验收（逐条贴真实 rc）

1. 修复前复现：`va_arg(ap, __float128)`/`_Float128` ⇒ clang 断言崩溃（`castIsValid`）；`va_arg(ap, __int128)` ⇒ 值静默截断（低位错、后续参数错位）；`__int128` 命名参数在奇数槽起时与 callee 错位；`__SIG_ATOMIC_TYPE__` = `long` —— 留真实输出对照。
2. 修复后：**参数、返回、va_arg 三用例**（各至少一例，含寄存器路径与栈溢出/sret 路径）`__float128`/`_Float128`/`__int128` **编译不崩、运行值正确**（本地 `make install-host` 后的 clang 编译小 C 程序，在 qemu-user/dadao 上跑）；`clang -dM -E` 的 `__SIG_ATOMIC_TYPE__` = `int`。
3. `make check-lit` 全绿（或红集与基线逐行相同并登记 KNOWN-RED）；`make check-patch-tree` llvm-project 段 0 problem；`check-component-changelog` rc=0。
4. **可达 FAIL ≥2 路**（对真实产物注入，非脚本自测）：注入① 回退 fp128 分支（`LongDouble` 不再含 `Float128`）⇒ clang 崩溃/测试红；注入② 回退 i128 参数/返回配对（删 `CC_DADAO_I128_Pair`/`RetCC_DADAO_I128` 路由或关掉 `mark` 泛化）⇒ 参数/返回用例红；注入③ 回退 `__int128` va_arg 为 1 槽 ⇒ 值错/红；注入④ `SigAtomicType` 回退 `SignedLong` ⇒ `__SIG_ATOMIC_TYPE__` 回 `long`；均 `cp`+md5 还原 → 重建 → 回绿。
5. 说明 `make install-host` 重编 clang/llc 后对已安装工具链的影响（clang/llc 二进制更新、共享安装根 md5 变化），并确认**未动其它 target**。

> **口径注记（已定，2026-12-03 用户裁定）**：`__int128` **支持**（不只 va_arg）按三家 ISA 一致对齐；本任务以 **0.9.5 语义**为准实现（参数 = RD 偶/奇对、返回 = rd8/rd9、va_arg = 读满两槽）。`contract-abi §6.3`（「i128 传参/返回不支持」）与 ADR-0031 D6（「`__int128` 传参/返回仍不支持」）的「不支持」将由 **`m20-spec-013` 在 0.9.5 中放宽**；本任务**不改契约本身**，契约同步由 `m20-spec-013` 完成。

## 完成区

**测试结果**：证据 `run.sh` 默认 **9/9 PASS**（SigAtomic `-dM`、CodeGen lit、clang 形状、qemu-system 19 项运行、qemu-user 同程序、patch-tree/changelog/builtins、新 lit 2 例）；`run.sh --inject` **4/4** 注入均红（fp128 rc=134、i128-cc rc=134、i128-vaarg rc=7、sigatomic rc=1），`cp`+md5 还原后重建均回绿。`check-module COMPONENT=llvm` rc=2 唯一红 = **既有基线** `DADAO-MC :: symdiff-imm-err.s`（共享 master 工具链同红，FAIL 集归一化 diff 为空）；同批 `build-bootrom`/`test-codegen`/`check-instrinfo`/`check-cfx-alias-table` rc=0。`check-patch-tree`（私有源）0 problem；`check-component-changelog` rc=0；`check-builtins-freshness` PASS；全量 lit 191/192（唯一红同上）。
**修改文件**：`components/llvm-project/patches/{clang/lib/Basic/Targets/DADAO.h,clang/lib/CodeGen/Targets/DADAO.cpp,llvm/lib/Target/DADAO/DADAOCallingConv.td,llvm/lib/Target/DADAO/DADAOISelLowering.cpp}.patch`；`components/llvm-project/changelog.md`；新增 `tests/unit/llvm/lit/CodeGen/DADAO/m20-i128-pair.ll`、`tests/unit/llvm/e2e/m20_i128_f128_varargs.c`、`tests/unit/llvm/e2e/lit/m20_i128_f128_varargs.test`；本任务书。`series` 99 行未变。
**验收结果**：`__SIG_ATOMIC_TYPE__=int`、`__SIG_ATOMIC_WIDTH__=32`、`__SIG_ATOMIC_MAX__=2147483647`；llc：`rd2rd {rd9},{rd17}` / `rd2rd {rd8},{rd16}`，栈 pad→i128 载入 `[rbX,16]/[rbX,24]`、后续 `[rbX,32]` 且无 `[rbX,8]`；qemu-system 与 qemu-user 运行同一 19 项检查程序均 rc=0（i128 偶号对/奇数槽跳过/16B 栈对齐/寄存器与溢出栈 va_arg/有符号与无符号 128 位/__float128 位型）。注入还原 md5：DADAO.cpp `3c52258c…`、DADAOCallingConv.td `0f3567c3…`、DADAO.h `e7e7f4fc…`，重建后回绿。证据：运行期证据目录内的 `run.sh` / `inject.log` / `check_module.log`。安装方式为 `install-host-private`（私有根重装 clang/llc/lld/llvm-mc）：`check-module` 现场核对的共享安装根 7 个 md5 before==after 全 PASS，未动其它 target（补丁只涉 DADAO/clang DADAO 目标）。
**新发现/坑**：① `_Float128` 在 llvmorg-23.1.1 的 clang 里**不是关键字**（`unknown type name`），本基线只有 `__float128` 落到 `BuiltinType::Float128`；修的是该真源分支，未擅自加前端关键字（超范围），测试与注释已如实记录。② 基线红 `symdiff-imm-err.s` 由 `m20-testcases-047`（提交 `6ce5bcd5a`）把期望 `rb1, . - _start` 改成 `rb1,. - _start` 引入，汇编器实际打印 `rb1, .`，与 ABI 改动无关。③ 注入须重建到私有构建树（`ninja clang llc`），不能只改安装根副本；还原用 `cp`（非 `-p`）保证 ninja 触发重编。
**遗留问题**：① **KNOWN-RED**：`check-module`/`check-lit` 唯一红 = `DADAO-MC :: symdiff-imm-err.s`，与 master 基线逐行相同（normalized FAIL diff 为空），建议主会话登记 issue 并由 testcases 侧一行修复。② `_Float128` 拼写支持属前端关键字缺口（先于本任务存在），如需支持另立任务。
**返工处置（第 1 轮）**：唯一阻断 = 完成区证据语句写了具体运行期目录前缀（HEAD 版 0 处）；已改为「运行期证据目录内的 `run.sh` / `inject.log` / `check_module.log`」，全文无具体运行期/临时/家目录路径；`make check-knowledge-refs` **rc=0**（0 具体引用）、`check_issues` **rc=0**（58 open/129 closed）。
**复核**：第 1 轮 Needs Revision（.work 路径）→ 第 2 轮 Accepted（2026-12-04；9/9、注入 4/4、check-module 191/192 基线）

## 审阅记录

### 第 1 轮 engineer 自审

判决：**可交付**（无未修的实现 finding；基线红为范围外既有问题并已登记）。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| `classifyVAArg` 注释称 `_Float128` 也映射 `BuiltinType::Float128`，但本基线 clang 不认该关键字 | ✅已修 | 注释改为「`__float128` 映射 Float128；其它解析到该类型的前端拼写同走此分支」，测试显式说明 `_Float128` 不可用 | 重新导出补丁+重建；`run.sh` 默认 PASS、`--inject` 4/4 |
| `run.sh` 用 `-bootrom-image` 分立选项，qemu 报 invalid option | ✅已修 | 改为 lit 同款 `-machine kaiwu-tiny,bootrom-image=…` | 默认 9/9 PASS（此前误报 exit 1 的现场已复现并消除） |
| 删除 i128 CC 路由后，期望「值错」还是「编译崩」不确定 | ✅已修（确认） | 注入实测 rc=134（断言），属可达 FAIL | `--inject` i128-cc red rc=134 → 还原绿 |
| i128 标记可能误伤聚合字段（`OrigTy` 透传风险） | ❌不修（已核验） | 聚合参数被 clang coerce 成 `[N x i64]`，部件 `OrigTy=i64` 不触发；16B 聚合返回的 i128 字段走同一偶号规则，寄存器分配不变 | 全量 lit 191/192、test-codegen rc=0 |
| 基线 lit 红 `symdiff-imm-err.s` | ❌不修（范围外） | 未改该测试/汇编器；仅记录并做基线对比 | 共享 master 工具链同红；`fails-{baseline,final}.norm` diff rc=0 |

### 第 1 轮 reviewer 验收

判决：**Needs Revision** —— 唯一阻断：`make check-knowledge-refs` rc=2（完成区含具体运行期目录引用，ISS-352 判据）；其余核验项在我方重跑下全部通过、与完成区数字一致。

**重跑记录（全部 reviewer 实跑，仓库根）**
- 仓库根执行运行期证据目录内 `run.sh`（默认）：9/9 PASS rc=0；`run.sh --inject`：4/4 红（fp128 rc=134 `castIsValid` 断言、i128-cc rc=134 `unhandled type i128`、i128-vaarg 客户机 rc=7、sigatomic rc=1），`cp` 还原 md5 `3c52258c…`/`0f3567c3…`/`e7e7f4fc…` 相等、重建回绿 rc=0。
- 审查者独立注入（私有源 `DADAORetRDRegs` rd8/rd9 互换 → 重建 llc → 同一脚本）：rc=2（`CodeGen i128 pair/stack alignment` FileCheck rc=1 + `check-patch-tree` rc=1）；`cp` 还原 md5 `fd874ee1…` 相等、私有源 status 0 行、重建后同脚本 9/9 rc=0（注入→FAIL→还原→回绿均真实输出）。
- `make check-module COMPONENT=llvm TASK_ID=m20-llvm-010`：rc=2（make）；`build-bootrom`/`test-codegen`/`check-instrinfo`/`check-cfx-alias-table` rc=0；check-lit **191/192**，唯一红 `DADAO-MC :: symdiff-imm-err.s`；共享安装根 7 md5 before==after 全 PASS。
- 基线核验：`git diff master -- tests/unit/llvm/lit/MC/DADAO/symdiff-imm-err.s` rc=0；共享与私有 llvm-mc/clang 对该例 stderr `diff` rc=0；共享输出跑 FileCheck（`--check-prefix=ERR`）rc=1，失败点即 `6ce5bcd5a`（m20-testcases-047）把期望改 `rb1,.` 而汇编器打印 `rb1, .`；`fails-{baseline,final}` 归一化 `diff` rc=0 ⇒ 确为基线、与本改动无关。
- `check-patch-tree`（私有源）rc=0（479 patches OK、0 problem）；`check-component-changelog`、`check-builtins-freshness`、`check-case-ledger` 均 rc=0。
- `make check-knowledge-refs`：**rc=2** —— 唯一违规点 = 本任务书完成区第 72 行（HEAD 版 0 处，本任务引入）。

**约束核验**：分支未提交（`git status` 前后对账 diff rc=0、9 交付文件 md5 不变）；共享源树 status 0 行、共享安装根 7 md5 前后 `diff` rc=0、共享构建树 mtime 早于任务窗口 ⇒ 未写共享面；`series` 99 行未变；未改 `spec/`/`.tao/contracts/`/`Makefile`，契约仍 0.9.5 且 §6.3 口径与实现一致（RD 偶/奇对、高半偶号、返回 rd8/rd9、va_arg 读满两槽、16B 对齐不拆半）；`SigAtomicType=SignedInt`；`run.sh` 在主工作树执行 rc=2 拒绝（ISS-left-019）；注入阶段独立目录；新证据 3 文件真实（`m20-i128-pair.ll`、`m20_i128_f128_varargs.c` 含 19 项 return 1–19、对应 `.test`），覆盖值参/返回/va_arg/边界。

**待修（指名）**：完成区第 72 行证据措辞含具体运行期目录路径 ⇒ 改为「运行期证据目录内的 `run.sh`/`inject.log`/`check_module.log`」（去具体前缀），重跑 `make check-knowledge-refs` 至 rc=0 后回审。

**非阻断记录**：① i128 标量返回的 sret 退路在单返回值下不可达（rd8/rd9 恒空闲），与 f128 先例同构、仅代码路径存在无直接用例；② `_Float128` 关键字缺口系基线既有，完成区已如实记录。

### 第 1 轮返工（engineer）

- 唯一阻断：完成区证据语句含具体运行期目录前缀（HEAD 版 0 处，本任务引入）。
- 修法：改为「运行期证据目录内的 `run.sh` / `inject.log` / `check_module.log`」；全文再扫，具体运行期目录、临时目录、家目录路径均 0 处。
- 真实 rc：`make check-knowledge-refs` **rc=0**（0 具体引用）；`python3 tools/infra/check_issues.py` **rc=0**（58 open / 129 closed）。
- 状态保持 `待验收`；未提交 git。

### 第 2 轮 reviewer 验收

判决：**Accepted**（唯一阻断已消，返工只动任务书、交付物零变化）。
- `make check-knowledge-refs` 我方重跑 **rc=0**（PASS、0 具体运行期引用）；任务书全文具体运行期目录、临时目录、家目录路径扫描 **0 处**（grep rc=1）。
- 返工只改任务书：`git diff --name-only` 仍为第 1 轮同一批 6 M + 3 ??、无增删；4 份组件补丁、changelog、3 个新测试 md5 与第 1 轮逐一相同（`diff` rc=0）；任务书删除行仅 7 行 HEAD 占位，验收/约束段未动。
- 仓库根执行运行期证据目录内 `run.sh`（默认）重跑 **9/9 PASS rc=0**，未退化；第 1 轮其余核验（check-module 191/192 唯一红基线、4/4 注入、独立注入回绿、共享面 md5 对账）所依产物 md5 未变，结论沿用。

# m20-llvm-010: 128 位 va_arg（__float128/_Float128/__int128）+ __int128 参数/返回 + SigAtomicType 收口

**模块**：llvm
**项目里程碑**：M20
**依赖**：无（先例 `m20-llvm-008`（组件补丁私有树重建流程）、`ADR-0030`（binary128）、`ADR-0031`（变参 ABI）均已合入，非阻塞；`m20-spec-013`（0.9.5 契约放宽）为**后续**任务，非本件前置）
**可并行分片**：否（LLVM 组件单写者；与任何动 `components/llvm-project/` 或 `tests/unit/llvm/` 的任务串行）
**预估**：3–5 h（含私有树改源 → `make_patch.py` 重导出 → `replay_source.sh` → `build-mc` → `install-host` 一次；后端 i128 配对镜像 f128 一次 + clang va_arg 一次）
**档位**：中改（复核 ≤40 min）
**状态**：待开始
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

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

（待工程师自审 / 审查者验收后追加）

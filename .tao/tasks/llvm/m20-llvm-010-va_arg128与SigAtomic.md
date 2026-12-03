# m20-llvm-010: va_arg 128 位（__float128/_Float128/__int128）+ SigAtomicType 收口

**模块**：llvm
**项目里程碑**：M20
**依赖**：无（先例 `m20-llvm-008`（组件补丁私有树重建流程）、`ADR-0030`（binary128）、`ADR-0031`（变参 ABI）均已合入，非阻塞）
**可并行分片**：否（LLVM 组件单写者；与任何动 `components/llvm-project/` 或 `tests/unit/llvm/` 的任务串行）
**预估**：2–4 h（含私有树改源 → `make_patch.py` 重导出 → `replay_source.sh` → `build-mc` → `install-host` 一次）
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地（build-mc / install-host；qemu-user 运行小 C 程序）

## 背景（2026-12-03 ABI 审计，用户已定「三 ISA 一致就跟」）

三个 ABI 缺陷，逐条现状 + 真源：

### ① `va_arg(ap, __float128/_Float128)` 断言崩溃（ISS-m20-670）

`clang/lib/CodeGen/Targets/DADAO.cpp` 的 `classifyVAArg` 只特判 `BuiltinType::LongDouble`（RF、2 槽、Is16），`__float128`/`_Float128`（均映射 `BuiltinType::Float128`）落到 `isFloatingType()` 分支 ⇒ `C.Bank=RF; C.Slots=1`（只占 1 槽）。随后 `EmitVAArg` 走 `scalarFromSlot`，对 fp128 执行 `CreateIntCast(i64→fp128)`（`va.int`），触发 `castIsValid` 断言崩溃（已实测）。真源：`DADAO.h` 已设 `HasFloat128 = true`、`Float128Format = IEEEquad`（ADR-0030 Context fact 2）⇒ `__float128`/`_Float128` 与 `long double` 同为 binary128，应同走 RF 双槽、16 字节值高半在偶号（ADR-0031 D6）。

### ② `va_arg(ap, __int128)` 静默截断（ISS-m20-671）

`classifyVAArg` 对 `__int128`/`unsigned __int128`（`BuiltinType::Int128`/`UInt128`）落到 `else { C.Bank=RD; C.Slots=1; }`：只读 1 个 i64 并 `sext→i128`、游标只前进 1 槽 ⇒ 值静默截断、后续参数错位。真源：16 字节值占两连续槽、高半在偶号槽（`contract-abi §4.2`/`§4.3`、ADR-0031 D6）；「三 ISA 一致就跟」⇒ x86_64/aarch64/rv64 均以两槽支持 `__int128` va_arg。

### ③ `SigAtomicType = SignedLong`（64）应为 `SignedInt`（32）（ISS-m20-672）

`clang/lib/Basic/Targets/DADAO.h` 的 `SigAtomicType = SignedLong`（⇒ `__SIG_ATOMIC_TYPE__` = `long`），而 x86_64/aarch64/rv64 与 musl（`arch/dadao/bits/alltypes.h.in`）均为 `int`(32)。「三 ISA 一致就跟」⇒ 改 `SigAtomicType = SignedInt`。

## 目标

1. ① `classifyVAArg`：`LongDouble` 特判分支扩展为 `LongDouble || Float128`（覆盖 `__float128`/`_Float128` 两种拼写），RF、2 槽、Is16。
2. ② `classifyVAArg`：新增 `Int128 || UInt128` 分支 ⇒ RD、2 槽、Is16（16 字节值、高半在偶号）。
3. ①② `EmitVAArg` 的 `IsScalar` 判定（现只排除 `LongDouble`）追加排除 `Float128`/`Int128`/`UInt128`：使这三个 16 字节标量走「16 字节内存镜像加载」路径（`else { InAddr/StackAddr = Src; }` → `emitMergePHI` → `EmitLoadOfAnyValue`），而非 `scalarFromSlot` 的 `CreateIntCast`（该路径对 fp128 非法、对 i128 只读 1 槽截断）。
4. ③ `SigAtomicType = SignedInt`。
5. 加 lit / 证据测试（见「验收」），`components/llvm-project/changelog.md` 按 M20 追加（体例 `check-component-changelog`），本任务书。

## 范围（真源与落点）

- `components/llvm-project/patches/clang/lib/CodeGen/Targets/DADAO.cpp.patch`（`classifyVAArg` LongDouble 分支 + `Int128/UInt128` 分支 + `IsScalar` 排除项）。
- `components/llvm-project/patches/clang/lib/Basic/Targets/DADAO.h.patch`（`SigAtomicType = SignedInt`）。
- 测试与证据：`tests/unit/llvm/lit/CodeGen/DADAO/`（后端可观察部分，如有）+ 运行期小 C 程序（va_arg 值）+ `clang -dM -E`（`__SIG_ATOMIC_TYPE__`）；`tests/case-ledger.tsv`（生成器重生成）。
- `components/llvm-project/changelog.md`、本任务书。
- **不改** `spec/`、`.tao/contracts/`、`Makefile`、其它 target 的 CodeGen/Basic（如 `DADAO` 之外 target）、其它任务书。**禁手改** `.patch`（由私有树 `make_patch.py` 重导出）。

## 约束

1. 独立 worktree（分支 `m20-llvm-010`）；不提交 git；证据脚本 = 运行期证据目录内 `run.sh`；完成区 ≤30 行、无运行期路径。
2. 组件补丁走私有树：`tools/infra/private_source.sh llvm-project m20-llvm-010` → 改源 → `tools/infra/make_patch.py` 重导出 → `tools/infra/replay_source.sh llvm-project` → `make build-mc` → `make install-host`；判据 `check-patch-tree` 该组件段 0 problem。
3. 期望值以 `contract-abi §4.2/§4.3` + `ADR-0031（D6/D7）` + `ADR-0030` + `DADAO.h`（`HasFloat128`/`Float128Format`）为准，不从实现反推。
4. 还原一律 `cp`+md5；禁 `git checkout`/`restore`/`stash`；源码还原后重建。**不升版本号**；不改 `spec/`/`.tao/contracts/`/`Makefile`。

## 验收（逐条贴真实 rc）

1. 修复前复现：`va_arg(ap, __float128)`/`_Float128` ⇒ clang 断言崩溃（`castIsValid`）；`va_arg(ap, __int128)` ⇒ 值静默截断（低位错、后续参数错位）；`__SIG_ATOMIC_TYPE__` = `long` —— 留真实输出对照。
2. 修复后：三个类型的 va_arg **编译不崩**、**运行值正确**（本地 `make install-host` 后的 clang 编译小 C 程序，在 qemu-user/dadao 上跑，含寄存器路径与栈溢出路径各一例）；`clang -dM -E` 的 `__SIG_ATOMIC_TYPE__` = `int`。
3. `make check-lit` 全绿（或红集与基线逐行相同并登记 KNOWN-RED）；`make check-patch-tree` llvm-project 段 0 problem；`check-component-changelog` rc=0。
4. **可达 FAIL ≥2 路**（对真实产物注入，非脚本自测）：注入① 回退 fp128 分支（`LongDouble` 不再含 `Float128`）⇒ clang 崩溃/测试红；注入② 回退 `__int128` 为 1 槽 ⇒ 值错/红；注入③ `SigAtomicType` 回退 `SignedLong` ⇒ `__SIG_ATOMIC_TYPE__` 回 `long`；均 `cp`+md5 还原 → 重建 → 回绿。
5. 说明 `make install-host` 重编 clang 后对已安装工具链的影响（clang 二进制更新、共享安装根 md5 变化），并确认**未动其它 target**。

> **口径注记（交主会话裁定，不阻断实现）**：② 的 `__int128` va_arg 支持是对 `contract-abi §6.3`（「i128 传参/返回不支持，遇 i128 应显式失败」）与 ADR-0031 D6（「`__int128` 传参/返回仍不支持」）的**事实性放宽**——本任务按用户 2026-12-03「三 ISA 一致就跟」裁定，令 `va_arg(ap, __int128)` 读满两槽返回正确值（不再显式失败/静默截断）。是否需同步修订 `contract-abi §6.3`/ADR-0031 口径，由主会话在收尾时向用户确认；本任务书**不擅自改契约**。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

（待工程师自审 / 审查者验收后追加）

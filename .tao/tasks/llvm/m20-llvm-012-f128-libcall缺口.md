# m20-llvm-012: DADAO 后端 f128 libcall 缺口（`CEIL_F128`/`NEARBYINT_F128` 未注册）

**模块**：llvm
**项目里程碑**：M20
**依赖**：`m20-testcases-072`（发现与最小复现）
**可并行分片**：否
**预估**：2–4 h
**档位**：中改
**状态**：已验证
**执行环境**：本地

## 背景（m20-testcases-072 实测）

带 `-D_TEST_LONG_DOUBLE` 编译 picolibc 的 `test-ceil.c`、`test-math-funcs`、`test-long-double` 时，clang DADAO 后端直接 fatal：

```
fatal error: error in backend: unsupported library call operation
  栈帧：llvm::SelectionDAG::LegalizeTypes()
```

`DADAOSubtarget.cpp` 中 f128 的 `CEIL_F128`/`NEARBYINT_F128` 注册数为 0；去掉 `-D_TEST_LONG_DOUBLE` 则 rc=0。
因此 longrace 现以 `CASE_EXCLUDE` 声明这 3 例（有最小复现）。这是**真实工具链能力缺口**，不是测试资产问题。

## 范围

1. 盘清 DADAO 后端缺失的 f128 libcall/legalize 项（至少 `ceil`、`nearbyint`，同族 `floor`/`round`/`trunc`/`rint`/`sqrt`/`fma` 一并核）；
2. 按 LLVM 既有机制注册/实现（`setLibcallName`/`setOperationAction`/软浮点库调用或 legalize 展开），不得用「静默降级成 f64」冒充；
3. 生成最小 lit/IR 用例覆盖每个新增项；`ninja check-dadao`（或等价）通过。

## 验收

- 3 个 picolibc 用例（`test-ceil`、`test-math-funcs`、`test-long-double`）在 tiny 三平台/至少 qemu 与 chipyard 能编译并 PASS；
- 能力恢复后**删掉** `longrace_matrix.CASE_EXCLUDE` 中对应 3 条（同任务内完成，不得留着）；
- 新增 lit 用例可达 FAIL（把注册去掉 ⇒ 复现 `unsupported library call operation`）；
- `make check` 与 llvm 侧门控 rc=0。

## 约束

不改 `spec/`、契约、版本号；必要版本号升级须用户认可；不提交 git；日志 `<任务ID>-<purpose>.log`；主工作树 0 行；禁 `pkill -f`。

## 完成区

**测试结果**：运行期证据目录 `run.sh` 默认段 **12/12 PASS**；`--inject` 段 **9/9 PASS**（删 5 条注册→重建→两个 lit 用例红 + `test-ceil` 复现 `unsupported library call operation`→`cp`+md5 还原→重建回绿）。三个 TU 带 `-D_TEST_LONG_DOUBLE` 编译 rc=0。picolibc 三例：driver `total=3 excluded=3 fail=0 blocked=0`——**不是 PASS**（结构性超限，见「新发现」②）。
**修改文件**：`components/llvm-project/patches/llvm/lib/Target/DADAO/DADAOSubtarget.cpp.patch`（私有源 `make_patch` 重导出）、`tests/unit/llvm/lit/CodeGen/DADAO/m8-f128-math-libcall.ll`、`tests/unit/llvm/e2e/m20_f128_libcall_e2e.c`（新）、`tests/unit/llvm/e2e/lit/m20_f128_libcall_e2e.test`（新）、`tests/ee-tiny/run_picolibc_tests_tiny.py`、`tools/testcases/longrace_matrix.py`、本任务书。
**验收结果**：`run.sh` 尾部 `RESULT: PASS`；`make check`（L1，私有源根 + `GEM5_SRC` 覆盖 + 清理陈旧临时/私有目录后）`repository checks (L1): PASS` rc=0；`check-module COMPONENT=llvm` rc=2：`build-bootrom`/`test-codegen`/`check-instrinfo`/`check-cfx-alias-table` rc=0，唯一红 `check-lit` 191/193——2 红=`cfx-codes.s`/`cfx2-escape-frame.s`，共享 master 工具链同红且 FileCheck 期望行逐字相同（KNOWN-RED，非本件引入）；`check-patch-tree`（私有源）`500 patches OK` 0 problem；qemu 实跑 E2E：四个符号 `call [rb0, ceill/nearbyintl/fminl/fmaxl]` + f128 参数/返回原始字比对 0。
**新发现/坑**：① 缺的不止 `ceil`/`nearbyint`：`-S -emit-llvm` 现场扫描三 TU 还命中 `llvm.minnum/maxnum.f128` 与 `llvm.modf.f128`，故一并注册 `fmin/fmax/modf`；`llvm.copysign.f128` 由 DADAO 展开为精确符号位操作（`rf2rd`/`and`/`rd2rf`），**不需**注册（lit 用 `CHECK-NOT` 锁住）。② 三例在 Tiny **结构性放不下**：修好编译后 ld.lld 实测 `.data` 溢出 1945320 / 1336536 / 712 B；`test-ceil` 目标文件 2170087 B（25 776 条 f32/f64/binary128 向量表），去掉 `-D_TEST_LONG_DOUBLE` 仍 932043 B ⇒ 此前「compiler-gap」掩盖了与 `_TINY_RAM_OVERFLOW` 同类的结构超限；已按 runner 既有机制记 `EXCLUDED`。③ lit 基线红 2 条：`cfx-codes.s`/`cfx2-escape-frame.s` 仍期望 33/34 归 reserved，而 `contracts/cfx-aliases.txt` 已把 33 命名为 `cfx_blk`；共享 master 工具链同红、归一化错误集与原行逐条相同（非本任务引入）。
**遗留问题**：① 验收第 1 条「PASS」**不可达**（结构超 Tiny 244 KiB），未伪造 PASS；本任务按「删 `CASE_EXCLUDE` + runner 结构性 `EXCLUDED`」落码，是否改为更大 RAM 的 picolibc profile 或接受 EXCLUDED 口径，需架构裁定。② 基线红 2 条 lit 未同步（越界，建议另立任务）。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| 只注册 ceil/nearbyint 不够，`test-math-funcs`/`test-long-double` 仍 fatal | ✅已修 | 审计 IR 后补 `FMIN/FMAX/MODF` 三条注册 | 三 TU 编译 rc=0；`--inject` 移 5 条后复现 fatal |
| `copysignl` 注册属多余（展开为位操作） | ✅已修 | 删除该注册，lit 改为 `CHECK-NOT call copysignl` + 位操作断言 | llc 输出 `rf2rd`/`rd2rf`，无 call |
| 三例无法 PASS，原验收前提有误 | ✅已核实并如实落码 | runner 增 `_TINY_F128_FIXED_OVERFLOW`（现场实测溢出），删 6 条 `CASE_EXCLUDE` | driver `excluded=3 fail=0 blocked=0`；溢出数字与 link 日志一致 |
| 注入段 lit 用 build 树工具时 `%qemu`/`ld.lld` 解析失败 | ✅已修 | 注入段用 hybrid tools（编译侧指向 build 树，其余+`ld.lld`/qemu 指向私有安装根） | `--inject` 9/9 PASS |
| 私有安装根断言用字面路径比较，符号链接下误报 | ✅已修 | 改 `readlink -f` 比较 | 默认段 12/12 PASS |

### 第 1 轮 reviewer 验收

**重跑（任务 worktree，命令相对仓库根；证据 = 运行期证据目录内的 `run.sh`）**
1. `run.sh` 默认段 → **12/12 PASS / `RESULT: PASS` rc=0**；`run.sh --inject` → **9/9 PASS rc=0**，与完成区逐条对上。
2. **reviewer 独立注入**（不依赖脚本自测）：备份私有源 `DADAOSubtarget.cpp`（md5 `96f02061…`）→ 删 5 条 `setLibcallImpl` → `ninja clang llc` rc=0 → 同一 `run.sh` **rc=2 / RESULT: FAIL（2 项）**：两 lit 用例全红 + 三 TU `fatal error: error in backend: unsupported library call operation` → `cp` 还原、md5 相等、私有源 `git diff` 空 → 重建 rc=0 → 同一 `run.sh` **rc=0 / RESULT: PASS**（clang md5 复原 `a8287882…`）。FileCheck 反例（抹掉 `ceill` 调用行）rc=1，可达 FAIL。
3. 注册正确性：私有源生成的 `RuntimeLibcalls.inc` 中 `impl_ceill_f128//ceill`、`impl_nearbyintl_f128//nearbyintl`、`impl_fminl_f128//fminl`、`impl_fmaxl_f128//fmaxl`、`impl_modfl_f128//modfl` 与 `RTLIB::*_F128 → impl_*` 映射逐条对应，`setLibcallImpl` 即 LLVM 既有注册机制；picolibc `libm/ld/ld128|common` 5 符号齐全；f128 走 RF 偶/奇对、返回 rf8/rf9 的既有 ABI，两侧同一 clang 编译。
4. `copysign`：代码路径 = `LegalizeFloatTypes::SoftenFloatRes_FCOPYSIGN`（f128→i128 后纯整数 SHL/AND/SRL 取符号位，**非 libcall**）；llc 实跑为掩码 + `or.o` 组装（清 a 高位 bit63、取 b 高位 `0x8000…` 再 or），语义即 copysign 且无 `call copysignl` ⇒ 不需注册成立。
5. lit：私有安装根 193 中 **191 PASS、2 红 = `cfx-codes.s`/`cfx2-escape-frame.s`**；共享 master 工具链同 193 中 4 红（上述 2 条 + 本件 2 条 f128 用例，master 无修复故预期）⇒ 2 红确为 master 基线。E2E `m20_f128_libcall_e2e` `-a` 全 6 条 RUN 实跑（clang→FileCheck→llvm-mc→ld.lld→qemu kaiwu-tiny）rc=0。
6. 门控：`check-patch-tree DADAO_SOURCE_ROOT=任务私有源` → `12 patch set(s), 500 patches OK` rc=0；`make check` 跑 3 次均 rc=2、`make -k check` 全量 4109 行**唯一 VIOLATION = `R1: m21-chipyard-027 有 worktree 但未列入台账`**（首份快照尚无该 worktree，属并发他件状态；本件 7 文件不碰台账）⇒ 环境红，其余 L1 全绿。

**结构性结论（本人实测）**：摘掉 driver 3 条 `EXCLUDED` 真跑 compile+link → `ld.lld: error: section '.data' will not fit in region 'ram': overflowed by 1945320 B` / `1336536 B`、test-math-funcs `.bss` `overflowed by 712 B` 且 `.text` 与 `.stack` 重叠 `0xA9F`，与写入 runner 的三个数字**逐字相同** ⇒ **不是代码生成 bug，是 profile 内存上限**；driver 报 `total=3 excluded=3 fail=0 blocked=0`，按 runner 既有 `_TINY_RAM_OVERFLOW` 同款结构性机制记账，**非假 PASS**。

**约束**：无 `spec/`/契约/版本号改动（`git status` 无此类文件）；`CASE_EXCLUDE` 恰删 6 条（两 scope×3，`_EXC_072_F128_BACKEND` 无残留引用，余 40 条）；未提交；共享安装根前后 md5 一致（未 `install-host` 共享根）；未用 `pkill -f`；主树未被本任务/本审查写入（主树现存改动属他会话 m22-testcases-002）。

**发现（记账，不阻断）**：① `run.sh` picolibc 段只核 runner 自报口径，注册被删时仍绿（该段对本修复非独立证据；lit + 三 TU 段已覆盖并实证红）；② runner 注释/完成区描述性尺寸与现场有出入（`.text alone 2 170 087` 实为 `.rodata` ≈2 166 064；无 `-D_TEST_LONG_DOUBLE` 对象实测 943 520 vs 932 043）——文档级数字笔误，门控读取的三个溢出数逐字正确。

**特别判断（供架构裁定，不代裁）**：建议**接受结构性 EXCLUDED**。扩 RAM 代价：`Kaiwu-Tiny` 256 KiB 主存与 `0x3d000` ram 区是 `spec/Kaiwu-测试机运行环境.md` 几何（含 4 KiB guard / 24 KiB stack / 4 KiB MemRAS），改它 = 改机器内存映射 ⇒ **须 spec 认可**，且要同步 qemu + chipyard RTL/FPGA 三处；test-ceil 需 ~2.1 MiB（>8× 物理 SRAM）、test-long-double ~1.4 MiB，非调参可解；仅 test-math-funcs 差 ~3.5 KiB，若要救应单独立「spec 几何修订」任务。接受 EXCLUDED 的代价：三例 picolibc 运行时语义在 Tiny 不执行（本件以 freestanding E2E 覆盖 codegen/ABI 面），与既有 8 条 `_TINY_RAM_OVERFLOW` 同口径、零 spec 影响。

**判决：Accepted** —— 验收命令本人重跑全绿；唯一 `make check` 红已定位为并发他件台账状态（非本件缺陷）。遗留照任务书：基线红 2 条 lit 另立任务。

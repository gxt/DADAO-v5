# m20-llvm-008: LLVM 小修批（fence immu18[17:12] SBZ 反汇编检查 / swym 符号操作数干净诊断）

**模块**：llvm
**项目里程碑**：M20
**依赖**：无（先例 `m20-llvm-005`（swym SBZ 双方向）、`m18-spec-007`（escape SBZ）、`ADR-0044`（fence SBZ）均已合入，非阻塞）
**可并行分片**：否（LLVM 组件单写者；与任何动 `components/llvm-project/` 或 `tests/unit/llvm/lit/` 的任务串行）
**预估**：2–4 h（含删源树→fetch→apply_series→rebuild→install-host 一次）
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地（build-mc / install-host；lit）

## 背景（2 个 issue，逐条现状 + 真源）

### ① ISS-m20-007：fence 的 `immu18[17:12]` SBZ 反汇编器缺检查

`fence` 的 `immu18[17:12]`（`hb`）为 SBZ、非 0 ⇒ ILLI。当前**只汇编器有检查**：
`components/llvm-project/patches/llvm/lib/Target/DADAO/AsmParser/DADAOAsmParser.cpp.patch`（`matchAndEmitInstruction`
内 `Mnemonic == "fence"` 分支，`m20-llvm-005` 已引用，约 L2417–2430）报 `fence: reserved encoding (hb = immu18[17:12] must be zero)`。
**反汇编器无对应检查**：`Disassembler/DADAODisassembler.cpp.patch` 全文无 fence/SBZ 分支，手工构造 `hb != 0` 的字会被反汇编成合法 `fence`（应为 ILLI 字）。
先例：`escape` 有 `hasInvalidEscapeImm`、`swym` 有 `hasInvalidSwymImm`（`m20-llvm-005`，约 L353–362）。处置：加 `hasInvalidFenceImm` + lit 负例。

### ② ISS-m20-008：swym 符号操作数崩溃（rc=134 LLVM ERROR）

`swym` 用符号操作数（前/后向标签、外部符号）时汇编器**崩溃**：`rc=134`、`LLVM ERROR: no PC-relative fixup kind`
（`m20-llvm-005` 复核实测，改动前后同 rc；`swym L`、`swym extsym` 均复现）。oiii 格式本不支持符号/重定位操作数，
正确行为应是**干净诊断**（不可编码，rc≠0、非 ICCrash）而非断言退出。处置：AsmParser 对 oiii 立即数拒绝非 Absolute 符号并给诊断；补 lit 负例（断言 rc≠0 且非 ICCrash）。

## 目标

1. ① 反汇编器：新增 `hasInvalidFenceImm`（`MI.getOpcode()==DADAO::fence_*` 且 operand 的 `immu18[17:12] != 0` ⇒ Fail），在 `getInstruction` 中 `hasInvalidSwymImm`/`hasInvalidEscapeImm` 之后调用，返回 `MCDisassembler::Fail` 使上层打印 `<unknown>`；合法 `fence`（`hb=0`）正常解码。
2. ① lit：负例 `.dd.t32 0x47Axxxxx`（`hb != 0`）反汇编 `<unknown>`；正例合法 `fence` 往返。
3. ② AsmParser：`swym` 符号/可重定位操作数拒绝并给诊断（rc≠0、非 rc=134 崩溃）；`swym 0`/`swym 4095` 等立即数行为不变。
4. ② lit：负例 `swym L`（前/后向标签）、`swym extsym` 断言 rc≠0 且非 ICCrash。

## 范围（真源与落点）

- `components/llvm-project/patches/llvm/lib/Target/DADAO/{Disassembler/DADAODisassembler.cpp,AsmParser/DADAOAsmParser.cpp}.patch`（改 patch 源，不直接改工作源码树）。
- `tests/unit/llvm/lit/MC/DADAO/`（负例建议新建 `fence-sbz.s`、`swym-sym.s`；正例并入 `oiii.s`/`fence.s`）；**禁手改** `DADAO-gen/gen-*.s`（生成物）。
- `components/llvm-project/changelog.md`（按 M20 追加，体例 `check-component-changelog`）；本任务书。

## 约束

1. 独立 worktree（分支 = `m20-llvm-008`）；不提交 git；证据脚本 = 运行期证据目录内 `run.sh`；完成区 ≤30 行、无运行期路径。
2. 组件补丁走私有树：`tools/infra/private_source.sh llvm-project m20-llvm-008` → 删源树 → `make fetch` → `apply_series.py --component llvm-project` → `make build-mc` → `make install-host`；判据 `check-patch-tree` 该组件段 0 problem、`check-module COMPONENT=llvm-project` 验证。
3. 期望值以 `spec/SimRISC-12 §2` + `contracts/opcodes.yaml`（`fence` 的 `legality` / `swym_oiii_imm` / `encode_sbz`）为准，不从实现反推。
4. 还原一律 `cp`+md5；禁 `git checkout`/`restore`/`stash`；源码还原后重建。**不升版本号**；不改 `spec/`/`.tao/contracts/`/`Makefile`/其它任务书/其它引擎。

## 验收（逐条贴真实 rc）

1. 修复前复现：`echo 'fence'` 构造 `hb != 0` 字（如 `0x47Axxxxx`）被反汇编成合法 `fence`；`swym L`/`swym extsym` rc=134 —— 留真实输出对照。
2. 修复后：`hb != 0` 字反汇编 `<unknown>`；合法 `fence` 正常解码；`swym L`/`swym extsym` rc≠0 且诊断明确（非 rc=134 崩溃）；`swym 0`/`swym 4095` 行为不变（`m20-llvm-005` 语义不回归）。
3. `make check-lit` 全绿（或红集与基线逐行相同并登记 KNOWN-RED）；`make test-codegen` rc=0；`make check-patch-tree` llvm-project 段 0 problem；`check-component-changelog` rc=0。
4. **可达 FAIL ≥2 路**：注入①删 `hasInvalidFenceImm` 调用 ⇒ `hb != 0` 字反汇编非 `<unknown>` 红；注入②关掉符号拒绝 ⇒ `swym L` 回 rc=134 崩溃；均 `cp`+md5 还原重建后回绿。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

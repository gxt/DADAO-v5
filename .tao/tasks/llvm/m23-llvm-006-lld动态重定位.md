# m23-llvm-006: lld DADAO 动态重定位（PIE 本地 label / 非 PIE copy reloc）

**模块**：llvm
**项目里程碑**：M23
**依赖**：`m23-llvm-003`（lld DADAO 扫描/修复）、`m23-userland-004`（stress-ng `branch` 桩的证据）
**可并行分片**：否（lld + clang 语义联动，单点）
**预估**：16–24 h
**档位**：大改/组件（复核 ≤60 min）
**状态**：待开始

## 背景

`m23-userland-004` 为让 stress-ng 在 DADAO 上构建，把 `stress-branch.c` 的 `HAVE_LABEL_AS_VALUE` 关掉（`stress_branch_unimplemented` 桩）。原因（现场）：

- **PIE**：把本地 label 地址装进数据 ⇒ clang 发 `R_DADAO_ABS48`，lld 在动态重定位上下文未识别/未发射对应 `RELATIVE` 动态重定位；
- **非 PIE**：数据引用外部符号 ⇒ lld 走 copy relocation（`R_DADAO_COPY`），而 `contract-elf` 规定 COPY「不发射（linker 遇即报错）」。

## 规范依据（Spec-first，先读再改）

- `.tao/contracts/contract-elf.md` §3：`R_DADAO_ABS48` 两种编码（指令 3×`immu16` / 数据 8 字节大端、高 16 位 0）；`SHT_RELA` 显式 addend；**本期禁 relaxation**。
- 同表：`R_DADAO_COPY`（9）「运行期副本——**不发射**（linker 遇即报错）」。
- `ADR-0019` §D2/D3/D10/D12；动态链接语义见 `contract-dynlink.md`。
- **禁止**从实现反推：若规范与现场冲突，先写清冲突点并请主会话裁定，不得擅自扩类型/改语义。

## 目标

1. **先取证**：用最小 C 复现 PIE 与 `-no-pie` 两条路径，抓 lld 的精确报错/产物缺陷（缺动态重定位、COPY 拒绝），并与 `contract-elf`/`contract-dynlink` 对齐，判定：
   - PIE 的 `ABS48` 数据/指令形态应生成哪种动态重定位（`RELATIVE`/`GLOB_DAT`/其它）；
   - 非 PIE 的 COPY 按规范应「报错」还是应改由编译器/链接器采用 `ABS48` 数据形态（若属 clang 侧，写明并只做链接器能做的部分）。
2. 在 `components/llvm-project/patches/lld/ELF/Arch/DADAO.cpp.patch`（必要时含 `lld/ELF/*` 的 DADAO 分支）实现规范允许的部分；若需 clang 侧改动，同组件内一并做，并在完成区写清边界。
3. 让 `userland/buildroot` 的 stress-ng `branch` 桩可撤：在私有树重建 stress-ng，`stress-ng --branch 1 --timeout 1` rc=0（或明确记录仍需保留桩的原因）。
4. 回归：`ninja check-lld` rc=0；新增/更新 DADAO lit 用例覆盖两条路径；PIE 与非 PIE 产物 QEMU user 运行 rc=0。

## 验收标准（逐条贴真实 rc/输出）

1. 修复前最小用例：PIE 链接失败/缺动态重定位、非 PIE COPY 报错（贴原文）；修复后两者 rc=0，`readelf -r` 显示正确动态重定位类型。
2. QEMU user 运行 PIE/非 PIE 产物输出预期（贴 stdout/rc）。
3. stress-ng 无 branch 桩构建 + `--branch` rc=0（若仍不可，写清规范/实现缺口并保留桩）。
4. `ninja check-lld` rc=0；`check-patch-tree`（私有源根）0 problem；`check-index-blobs`/`check-component-changelog`/`check-tests-index`/`check-tasks`/`check-knowledge-refs`/`check-dirs` rc=0。
5. 注入：撤修复 ⇒ 复现红；`cp`+md5 还原后回绿。
6. 不改 spec/契约/QEMU/gem5；组件 manifest 版本号不擅自升级；完成区 ≤30 行、不写运行期路径。

## 约束

- 只改 `components/llvm-project/**`、必要测试与本任务书；不改 `userland/`（撤桩另立/由 `m23-userland-008` 处理，若本任务证明可行，写进遗留）。
- 规范冲突时停下写「待裁定」，不猜语义。
- 不 commit、不 push；临时目录 `/tmp/opencode/m23-llvm-006/`。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

#### 第 1 轮 engineer 自审
（待填）

#### 第 1 轮 reviewer 验收
（待填）

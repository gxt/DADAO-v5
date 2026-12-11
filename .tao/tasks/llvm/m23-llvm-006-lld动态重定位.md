# m23-llvm-006: lld DADAO 动态重定位（PIE 本地 label / 非 PIE copy reloc）

**模块**：llvm
**项目里程碑**：M23
**依赖**：`m23-llvm-003`（lld DADAO 扫描/修复）、`m23-userland-004`（stress-ng `branch` 桩的证据）
**可并行分片**：否（lld + clang 语义联动，单点）
**预估**：16–24 h
**档位**：大改/组件（复核 ≤60 min）
**状态**：已验证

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

**测试结果**：修复前（既有安装工具链）：`&&label` 作**代码操作数**在 `-fPIE` 下仍发 3 条 `.rela.text` 的 `R_DADAO_ABS48`（`.Ltmp0`），`ld.lld -pie` 报 `cannot be used against symbol '.Ltmp0'; recompile with -fPIC`；未打桩的真实 `stress-branch.c` 同（text ABS48=3）。修复后：text ABS48=0、PIE 链接 rc=0 且 `.rela.dyn` 为 `R_DADAO_RELATIVE`（局部槽无 ABS48）；QEMU user `walk=1111` / `pick=9,7` rc=0；非 PIE（`-fPIC -no-pie`）无动态 RELATIVE、运行 rc=0。COPY：`-fno-pic` 引用 DSO 数据 ⇒ 链接 rc≠0 且诊断命中 `R_DADAO_COPY is not emitted…`（contract-elf §2.2 要求），`-fPIC` 替代路径 rc=0 且 `.rela.dyn` 有 `R_DADAO_ABS48 environ`。`ninja check-lld` rc=0（3223 例：Passed 2064 / Unsupported 1159 / Failed 0）；DADAO lit 199/199（新增 3 例）。注入（撤 4 个后端文件→重建）：PIE 红 + 2 例新 lit 红；`cp`+md5 还原→重建→全绿（`--inject` rc=0）。证据脚本**自身可失败**（reviewer F1 已修）：`main` 返回 `FAILED`、执行器取 `PIPESTATUS[0]` ⇒ 绿跑 rc=0（28 PASS/0 FAIL）、撤后端注入后同脚本默认段 **rc=8**（8 条 FAIL，含 `pie-artifact-present`）、还原重建后 rc=0。
**修改文件**：`components/llvm-project/patches/llvm/lib/Target/DADAO/{DADAOISelDAGToDAG,DADAOMCInstLower,DADAOAsmPrinter}.cpp.patch`、`…/DADAOAsmPrinter.h.patch`、`components/llvm-project/changelog.md`；新增 `tests/unit/llvm/lit/CodeGen/DADAO/blockaddress-pic.ll`、`tests/unit/llvm/e2e/{dynreloc_label.c,dynreloc_copy.c,dynreloc_stub_dso.s}`、`tests/unit/llvm/e2e/lit/{dynreloc_label_pie.test,dynreloc_copy_rejected.test}`；改 `tests/unit/llvm/e2e/lit/lit.cfg.py`（`%llvm_readelf`）、`tests/unit/llvm/ir-lli/manifest.yaml`（新 `.ll` 入 `exclude`，`class: no-value-entry`）；本任务书。
**验收结果**：运行期证据目录内 `run.sh`（默认段）rc=0、`run.sh --inject` rc=0；`check-patch-tree`（私有源根）13 套 534 patch 0 problem；`check-component-changelog`/`check-index-blobs`/`check-tests-index`/`check-tasks`/`check-knowledge-refs`/`check-dirs` 全 rc=0。
**新发现/坑**：① PIE 的「本地 label」缺口不在表槽（表里的地址早已是 `RELATIVE`），而在 **`&&label` 作代码操作数**——DADAO 后端 `ISD::BlockAddress` 无视 `Reloc::PIC_`，仍发指令内绝对 3 片序列；`contract-dynlink.md §2.3` 禁止代码含链期绝对地址、§4.3 动态类型落点是 8 字节槽（补不了 16 位指令字段）⇒ 只能由后端改走 `.got` 槽 + PCREL 配对；② 非 PIE 侧属**构建口径**：`-fno-pic` 才需要 COPY（本表禁发），`-fPIC -no-pie` 根本不产生 COPY（旧工具链亦可链）；③ `llvm-objdump -r` 对 `EM_DADAO` 不打印动态重定位表，断言须用 `llvm-readelf -r`；④ 私有构建树缺 `share/dadao/cfx-aliases.txt` 会让 MC lit 假红（拷 `contracts/cfx-aliases.txt` 即可）；⑤ `make_patch.py` 要求私有源树 HEAD = base+1 且干净 ⇒ 改动须 `reset --soft` 折进 `apply_series` 的那一个提交。
**遗留问题**：① stress-ng `branch` 打桩本可撤（未打桩 `stress-branch.c` 在 `-fPIC` 下 text ABS48 由 3→0，`-fPIE -pie` 与 `-fPIC -no-pie` 均链接 rc=0），但撤桩改 `userland/buildroot` 且须重建 rootfs，按约束留给 userland 后续任务；② 未跑完整 rootfs 与 `stress-ng --branch 1`（同上）；③ 新增 lit 用例依赖重建后的工具链，合入侧须 `replay_source.sh llvm-project`→`build-*`→`install-host` 后再跑 `make check-lit`（当前安装根仍是旧后端）。

## 审阅记录

#### 第 1 轮 engineer 自审

**范围**：4 份后端补丁（`ISD::BlockAddress` 的 PIC 分支、`MO_BlockAddress` 的 `MO_GOT_ADDR`、`.got` 槽新增/清空、前向声明与 include）+ 3 个新 lit 用例 + `lit.cfg.py` + changelog。逐行核对：与既有 `GlobalAddress`/jump-table 的 GOT 路径同构（同一个 `createGOTSlot`/`emitValue(…, 8)`，只是被引符号换成块标签）；`Reloc::Static` 分支逐字未动（静态 codegen 不回归，173 MC+CodeGen、26 e2e 全绿）；槽表按模块清空，多 TU/LTO 下不串号；`PCREL_LOAD` 的两个半段共用同一 `rbX`、`%pcrel_lo(site)` 配对未变；无静默回退（所有失败面仍是显式报错）。

| finding | 处置 | 改了什么 | 复验证据 |
| --- | --- | --- | --- |
| 首版 `blockaddress-pic.ll` 的散文注释以 `PIC:` 开头，被 lit 当检查行 | ✅已修 | 注释改写为非前缀形式 | 该例 PASS，且旧工具链下 FAIL |
| `run.sh` 首版断言 PIE 的 `.rela.dyn`「无 ABS48」过强：crt 的可抢占 `_init`/`_fini` 合法走符号式 ABS48 | ✅已修 | 改为只断言局部槽（`.Ltmp`/`labels`/`sink`）非 ABS48 | `pie-local-slots-not-ABS48` expected=0 actual=0 |
| `label_value.c` 运行期望写反（`i ? &&l0 : &&l1` ⇒ pick(0)=9） | ✅已修 | 期望改 `pick=9,7` | `value-run` PASS |
| 注入段还原后仍复用「被撤销编译器」编的 `.o` | ✅已修 | 还原+重建后重新编译再断言 | `restored-text-ABS48`=0、`restored-pie-link` rc=0 |
| `run.sh` 首版 lit 只软链了手工挑选的工具，缺 `llvm-dwarfdump`/`llvm-readobj` 致 2 例 MC 假红 | ✅已修 | 改为整目录软链私有 `bin/` | lit 199/199，rc=0 |
| 首版 include 了不存在的 `llvm/IR/BlockAddress.h`（该类在 `Constants.h`） | ✅已修 | 改 include，编译期发现 | `build-mc` PASS |
| `-shared` 用例被优化成空（无重定位），断言会恒真 | ❌不修 | 不入证据/lit，只保留 `-fPIE` 与 `-fPIC -no-pie` 两条可判路径 | 证据脚本 6 段断言均有可达 FAIL（注入段已证） |
| 架构师审计：新 `.ll` 未入 `ir-lli/manifest.yaml` 结构闭包（`unclassified=1`） | ✅已修 | `exclude` 追加 `blockaddress-pic.ll`（`class: no-value-entry` + reason 引 m23-llvm-006） | `diff_ir_lli.py`：`on-disk=109 include=20 exclude=89 unclassified=0 overlap=0 missing=0`、PASS rc=0 |
| 架构师审计块内写有具体运行期路径，`check-knowledge-refs` rc=2（L1 红，非本任务改动引入） | ✅已修 | 该块两处具体路径改为「运行期私有源根/私有构建树」措辞（语义不变，已在此披露） | `check-knowledge-refs` rc=0、`具体路径 0` |
| reviewer F1：`FAILED` 只自增不返回，末行 `rc=${PIPESTATUS[0]}` 恒 0（证据脚本不能失败） | ✅已修 | 默认段/inject 段均 `return "$FAILED"`，执行器保留 `PIPESTATUS[0]`；顺带 F2：PIE 产物存在前置断言、`inject-lit-must-fail` 期望由磁盘用例数现场派生并逐例断言 FAIL 行；F3 指纹注释标「仅当次」 | 绿跑 rc=0（28 PASS）；撤后端重建后 rc=8（8 FAIL）；`cp`+md5 还原重建后 rc=0；`--inject` rc=0 |

**判决**：所有 finding 已处置，任务状态置 `待验收`；未修项（`-shared` 弱断言）已用「不入判据」处置，无残留。

#### 第 1 轮 reviewer 验收

**重跑（全部本人执行；仓库根、相对路径；命令 + 真实输出/退出码）**
- 运行期证据目录内 `run.sh`（在**主工作树**执行）⇒ **rc=2**、`refusing to run in the main worktree`；证据目录未被清空 ⇒ `ISS-left-019` 仓库根判据实测生效。
- 运行期证据目录内 `run.sh`（任务 worktree）⇒ **rc=0**，28/28 `[PASS]`；`lit: passed=199 failed=0 rc=0`；`Total Discovered Tests: 3223 / Unsupported: 1159 / Passed: 2064`（无 `Failed` 行）。
- 运行期证据目录内 `run.sh --inject` ⇒ **rc=0**，13/13 `[PASS]`（`inject-pie-link-must-fail=nonzero`、`inject-lit-must-fail=2`、`restore-md5 OK`）；事后私有源树 `git status --porcelain` count=0、`md5sum -c` 4/4 OK。
- 门控实跑：`DADAO_SOURCE_ROOT=<运行期私有源根> make check-patch-tree` ⇒ `13 patch set(s), 534 patches OK` rc=0；`check-index-blobs`（390 new-file OK / 144 skip）、`check-component-changelog`（12 文件 × 4 = 48 项）、`check-tests-index`（517 条）、`check-tasks`、`check-knowledge-refs`（`0 具体 .work/** 引用`）、`check-dirs`、`check-manifests-guard` 全 rc=0；`diff_ir_lli.py --work-dir <运行期临时目录>` ⇒ `structural: on-disk=109 include=20 exclude=89 unclassified=0 overlap=0 missing=0`、`hits 20/20 matched 20/20` PASS rc=0。
- **独立反例注入（我自行改被测产物，非复用脚本注入）**：私有源树 `DADAOISelDAGToDAG.cpp` 的 `ISD::BlockAddress` PIC 分支改 `if (false && …)`（`git diff --name-only` = 1 项）⇒ `ninja llc clang lld` rc=0 ⇒ 重跑**同一** `run.sh` ⇒ 日志 **6 条 `[FAIL]`**（`pie-link-rc`、`pie-rela.dyn-has-RELATIVE`、`pie-run`、`value-text-ABS48 actual=3`、`value-pie-link-rc`、`value-run`、`lit-failed actual=2`；`passed=197 failed=2`）；`cp` + `md5sum -c` 还原（4/4 OK、树干净）⇒ `ninja` rc=0 ⇒ 重跑 ⇒ 28/28 PASS、rc=0（回绿）。
- 完成区数字独立复算（非采信转述）：修复前**安装根** clang `-fPIE` ⇒ `.rela.text` `R_DADAO_ABS48 .Ltmp0` **3 条**、`ld.lld -pie` **rc=1**、`cannot be used against symbol '.Ltmp0'; recompile with -fPIC` **3 条**；修复后 ⇒ text ABS48=**0**、`-pie` rc=0、`.rela.dyn` 4×`R_DADAO_RELATIVE`（`_init`/`_fini` 保留 ABS48，与披露一致）、QEMU user `pick=9,7` rc=0 / `walk=1111` rc=0、`-fPIC`+`crt1` rc=0 且无 `.rela.dyn`；COPY 负例（我自行编译）`-fno-pic` **rc=1** 且 `R_DADAO_COPY is not emitted by this implementation` 3 处、`-fPIC` rc=0 且 `.rela.dyn` `R_DADAO_ABS48 environ`；3 个新 lit 例独立跑 3/3 PASS。
- 文件正确性：14 项改动 ↔ 完成区「修改文件」逐项一致；补丁还原后逐行 diff ⇒ 仅 `ISD::BlockAddress` 新增 `Reloc::PIC_` 分支 + 注释改写，`Reloc::Static` 落点（`getTargetBlockAddress(…, 0)` → `BLOCK_ADDR`）为**未变上下文**；`MCInstLower` 只加 `MO_GOT_ADDR` 判定；`AsmPrinter` 新增槽函数并入清空表；注释所引 `contract-dynlink §2.3/§4.3`、`contract-elf §2.2` 与正文逐字核对相符；私有源树 4 文件 md5 == 补丁内容（构建物即提交物）；`git diff --name-only` 无 `Makefile`/`series`/`manifests/`/`spec`/`contracts`。
- 规范结论（第 5 项）：**同意，不立 finding**。`contract-elf.md §2.2` 编号 9 `R_DADAO_COPY`「运行期副本——**不发射**（linker 遇即报错）」、`contract-dynlink.md §4.3`「首版 `COPY` 不发射——lld 遇即报错」+ `§10②`「显式报错，不静默」⇒ 非 PIE COPY **必须保持报错**；`-fPIC`（GOT 槽 + `ABS48` 数据形态 → `RELATIVE`/符号式 `ABS48`）是规范给定的唯一合规通路。

**阻断 finding**
1. **证据脚本退出码恒真 ⇒ 验收判据「`run.sh` rc=0」不可失败**（门控/退出码类）。`FAILED` 只在 L48 赋初值、L54 自增，**从不被读**；默认段 `main` 末句是 `echo`、inject 段是 `return 0`，故末行 `rc=${PIPESTATUS[0]}` 恒 0。实测：我注入后日志 **6 条 `[FAIL]` 而末行仍是 `== exit rc=0`**；脚本头 L6 声称 “any failure makes the script exit non-zero” 与实现不符 ⇒ 违 `AGENTS.md §4`「验证脚本必须能失败 / 禁恒真」。**具体改法**：默认段 `main` 末尾加 `return "$FAILED"`；inject 段 `return 0` → `return "$FAILED"`；改后须补三条真实 rc 自证（绿跑=0、撤后端注入≠0、还原重建=0）。
2. 次要（不阻断）：`pie-local-slots-not-ABS48` 在 `walk.pie` 缺失时 `readelf` 报错、`grep -c` 记 0 ⇒ **假绿**（我注入时该项 `actual=0 rc=0`，而 `pie-link-rc` 已红）；建议加产物存在性前置。另 `inject-lit-must-fail` 期望值 `2` 为写死计数，建议现场派生。
3. 观察（不阻断）：`run.sh` 打印的 `clang=<sha>` 每次重链都会变（同源内容两次 `ninja` 实测 `69679b0c` → `cd8b512a`），只能作当次指纹、不可作跨轮溯源。

**快照对账**：验收前后各记 `git status --porcelain -uall`（均 0 行、diff 空）+ 14 文件 md5（`pre-md5` 与 `post-md5` 逐行 diff 空）；与完成区「修改文件」14 项逐项一致，无越界改动。本审阅记录写入后已重跑 `check-knowledge-refs`。

**判决**：**Needs Revision** —— 仅因 finding 1（证据脚本退出码恒真，门控类阻断）；14 项文件、全部门控、独立注入红→绿、规范结论在我自己的重跑下**均通过**。修 `run.sh` 退出码并补三条真实 rc 后即可复验放行。

#### 第 2 轮 reviewer 验收

**重跑（全部本人执行；仓库根、相对路径；命令 + 真实输出/退出码）**
- **三条 rc（同一脚本、同一命令）**：绿跑 ⇒ **rc=0**、`28 [PASS] / 0 [FAIL]`、`lit: passed=199 failed=0`、`check-lld` `Passed: 2064 / Unsupported: 1159`（无 `Failed` 行）；我自行注入（私有源树 `ISD::BlockAddress` PIC 分支改 `if (false && …)`，`git diff --name-only`=1 项，`ninja llc clang lld` rc=0）⇒ 同一脚本默认段 **rc=8**、`8 [FAIL] / 20 [PASS]`；`cp`+`md5sum -c` 还原（4/4 OK、私有树 `git diff --name-only`=0）+ 重建 ⇒ **rc=0**、28/0。与完成区所记 rc 逐个一致。
- **F1 静态核实**：默认段 L257 `return "$FAILED"`、inject 段 L154 `return "$FAILED"`、执行器 L261 `rc=${PIPESTATUS[0]}` / L263 `exit "$rc"`；`FAILED` 现被读取（L56 自增 → L154/L257 返回）；脚本头 L5–L8「any failed check ⇒ non-zero」与实现相符。
- **F2 实测**：注入后 `pie-artifact-present: expected=yes actual=no` **FAIL**（`walk.pie` 因链接失败不存在），整体 **rc=8**；另独立做一次「产物缺失」注入（临时移走该用例源文件，md5 `b67cd22a…`）⇒ `pie-artifact-present` **FAIL**、整体 **rc=8**，移回后 md5 逐字相等、绿跑 rc=0。注：脚本每次 `rm -rf <phase>` 并重新链接，无法预先删产物，故改为移走其源文件制造同一缺失态。
- **F2 计数现场派生**：`INJECT_LIT_TESTS` 清单 → `n_want` 循环累加 → `chk "inject-lit-must-fail" "$n_want" …`；另加 `inject-lit-case-present-*`（文件存在）与 `inject-lit-red-*`（逐例 `grep -F "FAIL:"` 命中）。**全脚本 `chk` 期望值无裸数字**（`grep -n 'chk "' \| grep '"[0-9]+"'` 空），无写死 `2`。
- **F3**：指纹行已标 `(this-run fingerprint only)`。
- **`run.sh --inject`** ⇒ **rc=0**、17/17 `[PASS]`（含 `inject-lit-must-fail: expected=2 actual=2`、`inject-lit-red-*`×2）；事后私有源树 `git diff --name-only`=0、`md5sum -c` 4/4 OK。
- **门控实跑**：`check-patch-tree`（私有源根）`13 patch set(s), 534 patches OK` rc=0；`diff_ir_lli` `on-disk=109 include=20 exclude=89 unclassified=0 overlap=0 missing=0`、`hits 20/20 matched 20/20` PASS rc=0；`check-index-blobs`/`check-component-changelog`/`check-tests-index`/`check-tasks`/`check-knowledge-refs`/`check-dirs` 全 rc=0。
- **范围核验**：HEAD 仍 `0492e647a`、分支 `m23-llvm-006`；14 文件 md5 与第 1 轮快照逐行相等（仅本任务书因两轮审阅记录而异）；证据源 4 文件 md5 复原相等；无 `Makefile`/`series`/`manifests/`/`spec`/`contracts` 改动；完成区仅**追加**、未改写既有结论。
- **环境（有据重试 第1/3）**：首轮快照写入遇 `/tmp` 满（并行会话占用，**其目录未动**）⇒ 我的临时目录改放运行期临时目录，只清理本任务自己的两个 `/tmp` 目录后继续；后续各轮一次通过。

**新 finding**：无阻断。非阻断观察：`inject-changed-files` 期望 `4` 仍为字面量（`DADAO_FILES` 增项会假红、不会假绿）；`pie-local-slots-not-ABS48` 在产物缺失时仍单项通过，但已由 `pie-artifact-present` 兜底、整体必红。

**判决**：**Accepted** —— F1/F2/F3 全部在我自己的重跑下复现（绿 0 / 注入 8 / 还原 0；F2 断言可达 FAIL 且整体 rc 非零；计数无写死），门控全绿、范围未越界、实现补丁未动。architect 仍需终审。

#### 提交审计（architect）

**档位**：`WIP:`（**未提交**——门控红）
**对账**：完成区「修改文件」13 项 ↔ `git status -uall --short` 13 项逐一对上（4 后端补丁 + changelog + 3 e2e 源 + 2 e2e test + lit.cfg.py + blockaddress-pic.ll + 任务书），无漏提/多提/越界。
**抽核**：`check-patch-tree`（运行期私有源根）rc=0（13 套 534 patch OK）；`ninja check-lld`（运行期私有构建树）rc=0（`.EXIT`=0，Passed 2064 / Unsupported 1159 / Failed 0）；`check-component-changelog`/`check-index-blobs`/`check-tests-index`/`check-tasks`/`check-knowledge-refs`/`check-dirs`/`check-manifests-guard` 全 rc=0。
**门控红**：`diff_ir_lli.py` 结构闭包 `unclassified=1` —— `tests/unit/llvm/lit/CodeGen/DADAO/blockaddress-pic.ll`（corpus_root 下）未登记 `tests/unit/llvm/ir-lli/manifest.yaml`（须加 `exclude` + class `no-value-entry` + reason 引 m23-llvm-006；FileCheck 模块无 `i64 @main` 值通道）。完成区「修改文件」漏列该 manifest。e2e `.test` 由 lit 自动发现、`check-tests-index` 仅覆盖 `tests/inst/**/*.S`，均无需登记；`%llvm_readelf` 为纯新增替换，不影响既有用例。
**结论**：未提交；待补 manifest 登记并重跑 `diff_ir_lli.py` 至 `unclassified=0` 后再提交。

#### 提交审计（architect）第 2 轮

**档位**：`WIP:`（正常提交）
**对账**：`git status -uall --short` 14 项 ↔ 完成区「修改文件」14 项逐一对上（第 1 轮 13 项 + `tests/unit/llvm/ir-lli/manifest.yaml`），无漏提/多提/越界。
**复核**：manifest `exclude` 追加 `blockaddress-pic.ll`（`class: no-value-entry`，reason 引 m23-llvm-006）；`diff_ir_lli.py`（`--work-dir` 运行期临时目录）`structural: on-disk=109 include=20 exclude=89 unclassified=0 overlap=0 missing=0`、`hits 20/20 matched 20/20` PASS rc=0；`check-patch-tree`（运行期私有源根）13 套 534 OK rc=0；`check-knowledge-refs`（0 具体 `.work/**` 引用）/`check-index-blobs`/`check-component-changelog`/`check-tests-index`/`check-tasks`/`check-dirs` 全 rc=0。任务书无具体 `.work/**`/绝对路径（ISS-352 已消）。
**结论**：已提交（WIP）。

# m24-spec-011: 边界 ADR 内容迁移与 Toolchain-02 工具链约定

**模块**：spec
**项目里程碑**：M24
**依赖**：`m24-spec-010`（已归档 36 份 ADR，5 份边界 ADR 留待用户裁定）；`m24-spec-009`、`m24-spec-007` 等既有 spec/contract 改动已合入
**可并行分片**：否（共享 `sdd/spec/`、`sdd/contracts/`、`.tao/adr/` 与清单）
**预估**：3–5 h
**档位**：大改/组件（复核 ≤60 min）
**状态**：已验证
**执行环境**：本地

## 背景

`m24-spec-010` 将 36 份失效或已被 spec 覆盖的 ADR 归档到 `.tao/archive/adr/`，5 份边界 ADR（`0004/0025/0030/0031/0055`）按保守原则保留在 `.tao/adr/` 并登记待裁。用户 2026-12-19 对 5 份边界 ADR 逐份裁定如下：

1. **ADR-0004**：D2.1 上电复位状态（完整复位值）迁入 `Kaiwu`；其余旧几何/exit-port/测试模板等历史内容随 ADR 归档。
2. **ADR-0025**：修正 `contract-syscall` / `contract-dynlink` 中与 2026-10-18 裁定冲突的过时 RISC-V+musl golden 对照判据；D4「musl 与 picolibc 并存」迁入 `.tao/knowledge/MEMORY.md`；其余已覆盖/历史内容随 ADR 归档。
3. **ADR-0030**：将 D1 `long double` = IEEE binary128（类型表、尺寸/对齐、预定义宏、常量）迁入 `DADAO-21` §2.1，并同步 `contract-abi`；D3/D5 实现细节留工具链 changelog；ADR 归档。
4. **ADR-0031**：新增 `sdd/spec/Toolchain-02-工具链约定.md`（册名《DADAO 工具链约定规范》），记录 LLVM 各工具默认选项/约定（至少包含 D8b：clang 默认 `-Werror=varargs`、`-Wno-error=varargs` 退出、门控/自有代码零容忍；以及现行已实现且有明确口径的工具默认选项）；D3 `align > 8` 的通用聚合偶号槽规则补入 ABI 规范/契约（避免归档丢语义）；D9/历史确认记录随 ADR 归档。
5. **ADR-0055**：四层命名边界（项目/ISA=`DADAO`、核=`Wuming`、cfx=`Gewu`、整机=`Kaiwu`）、标识小写/机型名/版本不进名等命名约定迁入 `Toolchain-02-工具链约定.md`；改名迁移历史随 ADR 归档。

用户 2026-12-19 已确定新册文件名：`Toolchain-02-工具链约定.md`。

## 目标 / 范围

1. **`sdd/spec/Kaiwu-测试机运行环境.md`**：在 §1 合理位置补「上电复位状态」（或等效小节），逐项迁入 ADR-0004 D2.1：
   - `rb0` 复位 = `cfx_power_hypv_excp_vector`（与现行 spec 一致）；
   - `rd1`–`rd63`=0、`rb1`–`rb63`=0、`ra0`–`ra63`=0（`RACNT=0`/`MRPTR=0`）、`rf1`–`rf63`=0；
   - `rf0` 复位值 `0x7FF8_0000_7FC0_0000`（只读 canonical qNaN 位 + 可写位清零）；
   - 不迁入已作废的旧地址图/旧 exit-port/旧 trampoline 地址内容；不写 ADR 号、任务号、日期等工程痕迹（`check_spec_purity`）。
2. **`sdd/spec/DADAO-21-ABI-应用程序二进制接口.md`**：
   - §2.1 基本类型表增加 `long double` 行（`16 B / 16 B / IEEE binary128`），并补充规范化条款：`LDBL_MANT_DIG=113`、`LDBL_MAX_EXP=16384`、`DECIMAL_DIG=36`、目标预定义 `__SIZEOF_LONG_DOUBLE__=16` / `__LDBL_MANT_DIG__=113` / `__LDBL_MAX_EXP__=16384`（取 ADR-0030 D1 已确认值，不凭空造数）；如涉及 `LDBL_*` 常量值按 ADR-0030 与 musl binary128 常量块核对；
   - §3.2.3/§3.2.4 补 ADR-0031 D3 的 `align > 8` 通用聚合在 RD/RB 参数槽自偶号槽起（跳过奇号槽）规则（仅当核实确未在现行 spec 覆盖；保持与 16 B 值偶号配对一致）；
   - 更新本册「附录：版本与变更记录」（内容改、版本号保持 0.9.5，不升号；不写 ADR 号/任务号）。
3. **`sdd/contracts/contract-abi.md`**：同步 §2.1/§4.2/§6.x 的 `long double` 类型/宏与 `align > 8` 聚合偶号槽规则（指针 spec 来源，不复制大段正文）；版本号保持 0.9.5，按既有格式记变更记录。
4. **修正 `ADR-0025` 过时判据**：
   - `sdd/contracts/contract-syscall.md` §4/§5/§7/附录等处的 RISC-V+musl golden 对照引用，按 2026-10-18 用户裁定（RISC-V 交叉对照不作，P4 不作；oracle 由三套大型测试自带/上游参考输出/用例退出码承担）改写；不再把 golden 对照列为判据②；删除/改写过时 `[ADR-0025 D7]` 依据标注；保留 errno 等其他有效内容；
   - `sdd/contracts/contract-dynlink.md` §8 同样删去/改写 RISC-V+musl golden 判据；
   - `.tao/knowledge/MEMORY.md` 新增/补全「musl 与 picolibc 并存」约定（picolibc 服务 freestanding/小 libc，musl 承载 Linux 用户态栈）；
   - 全面 grep 确认其他 `sdd/spec/`/`sdd/contracts/` 无残留失效 golden 判据引用。
5. **新增 `sdd/spec/Toolchain-02-工具链约定.md`**（册名《DADAO 工具链约定规范》）：
   - 按 `sdd/spec/README.md` 维护约定建册：标题/章节编号（`## 1...`，`### 1.1`，最深 `####`，无单包装层）、**附录：版本与变更记录**（初始版本 `0.1.0`，日期 2026-12-19；不用表格、不写依据/任务号/ADR 号）、纯净化（无 ADR/任务号/决策记录用语/项目侧痕迹）、版本头格式符合 `check_spec_drift`/`check_spec_changelog`；
   - 记录 **LLVM 工具默认选项/约定**：至少覆盖 `clang` 默认 `-Werror=varargs` + `-Wno-error=varargs` 退出 + 门控/自有代码零容忍；并核实/记录现行已落地且明确的默认行为（例如默认 runtime=`compiler-rt` builtins 与 `-rtlib=libgcc` 退出及抑制矩阵、默认非 PIC/`-fPIC`/`-fPIE` 行为、非 PIC 默认 `-ftls-model=local-exec`、`-g` 默认 `-gdwarf64` 与 `-gdwarf32` 拒绝、lld 默认 `--hash-style=gnu`/eager `-z now`/默认 `max-page-size=64 KiB`/RELA、llvm-mc/cc1as 默认 DWARF64、`llvm-mc -multiple-to-single` 默认关等；以仓库现行实现与既有契约/已定口径为准，不发明未落地的默认值；若某项尚未定论不要写死）；
   - 记录 **命名约定**（ADR-0055）：四层命名边界 DADAO（项目/ISA/三元组 `dadao-unknown-elf`）/ Wuming（核/generator `dadao-wuming`）/ Gewu（cfx 寄存器堆/generator `dadao-gewu`）/ Kaiwu（整机；机型 `tiny`/`vast`；QEMU 机器串 `kaiwu-tiny`/`kaiwu-vast`，无旧名别名）；标识小写；版本号不进机器名；四者不互换。可引用 `Kaiwu` 中机型约定，不复制整段。
   - 同步 `sdd/spec/README.md`（分册清单与定位说明中的 v5 自定册名）、`sdd/spec/.manifests.toml`（新增文件与改动文件 sha256，双向一致）、如需 `README.md` 根索引/版本表最小同步（不升级既有版本）；更新 `sdd/tools/check_spec_refs.py` / `sdd/tools/check_spec_drift.py` 的 spec 前缀/文件映射（若新增引用需要）与 README 版本表映射，保持工具自测/门控全绿。
6. **归档 5 份边界 ADR**：将 `adr-0004-test-machine.md`、`adr-0025-m8-scope-linux-compat.md`、`adr-0030-long-double-binary128.md`、`adr-0031-varargs-abi.md`、`adr-0055-machine-name-kaiwu.md` 从 `.tao/adr/` 移到 `.tao/archive/adr/`（内容不改，仅位置迁移；用 `git mv` 或等价）；更新 `.tao/archive/adr/README.md`：已归档 36→41 份、保留 35→30 份，逐项注明迁移依据（指向新 spec/契约/knowledge 落点，删去 5 份保留行并加入已归档表）；更新 `.tao/knowledge/discussing.md` 移除已裁定的 `m24-spec-010` 边界 ADR 待裁项（或注明已解决并注明本次任务落点）；更新 `MEMORY.md` 中指向 `ADR-0055` 的命名指针为 `Toolchain-02` 规范（保留命名内容）；
   - 检查全仓引用（文档/工具/契约/testbook）仍能解析归档后 ADR（`check_knowledge_refs`/`check_spec_drift`/`check_archive` 等）；不删改归档正文。
7. **验证与证据**：运行期证据脚本置于运行期证据目录内 `run.sh`（不得在任务书写具体 `.work` 路径）；默认段至少覆盖：文件/gates 检查（`check_spec_drift`、`check_spec_refs`、`check_numbering`、`check_spec_purity`、`check_spec_changelog`、`check_manifests_guard`、`check_archive`、`check_knowledge_refs`、`check_dirs`、`check_task_number_refs --check`、`check_milestone_residue --check`、`make check`（L1））、ADR 守恒/索引双向一致、5 份归档/blob 不变、变更集口径（`BASE..HEAD` + 未提交）、主工作树拒绝 rc=2；注入段至少 2 路（如临时改动 `Toolchain-02` 文件/删除归档注记/篡改 `contract-syscall` golden 判据或新增 spec 文件缺失/改坏清单 sha），每路须真实 FAIL→`cp`+md5 还原→回绿（禁 `git checkout/restore/stash`）。
8. 完成区≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮自审写入任务书；只改任务书、spec/contracts/受管清单、`.tao` 知识/归档与必要工具映射；不改代码/补丁/组件/测试/版本号（既有 spec/contracts 版本号保持 0.4.11/0.9.5/0.9.5，新 Toolchain-02 初始 0.1.0）；不 commit/push（提交权归 architect）。

## 验收标准

1. 5 份 ADR 均已归档且正文 blob 与迁移前逐字节相同；`.tao/archive/adr/README.md` 集合/计数双向一致（41 归档 + 30 保留）；`discussing.md` 待裁项已清零；`MEMORY.md` 含 musl/picolibc 并存约定并更新命名指针。
2. `Kaiwu` 含完整上电复位状态（D2.1）；`DADAO-21` 含 `long double`=binary128 与 `align>8` 偶号槽规则；`contract-abi` 同步；无版本号升级（既有册保持原版本），变更记录合规。
3. `contract-syscall`/`contract-dynlink` 无过时 RISC-V+musl golden 判据残留，与 2026-10-18 裁定一致。
4. 新册 `sdd/spec/Toolchain-02-工具链约定.md` 含工具默认选项与四层命名约定，格式/编号/纯粹性/变更记录全通过；`sdd/spec/README.md`、`.manifests.toml`、工具映射与根 README 必要处同步；`make check` 全绿。
5. 证据脚本默认+注入（≥2 路）真实可达 FAIL→还原回绿、主工作树拒绝 rc=2；完成区/自审格式合规，无运行期/宿主路径与越界改动。

## 约束

- 允许改：本任务书、`sdd/spec/Kaiwu-测试机运行环境.md`、`sdd/spec/DADAO-21-ABI-应用程序二进制接口.md`、`sdd/spec/Toolchain-02-工具链约定.md`（新增）、`sdd/spec/README.md`、`sdd/spec/.manifests.toml`、`sdd/contracts/contract-syscall.md`、`sdd/contracts/contract-dynlink.md`、`sdd/contracts/contract-abi.md`、`.tao/adr/`（5 份移出）、`.tao/archive/adr/`（5 份移入 + README）、`.tao/knowledge/MEMORY.md`、`.tao/knowledge/discussing.md`、必要的 `sdd/tools/check_spec_refs.py`/`check_spec_drift.py` 映射与根 `README.md` 最小索引同步、运行期证据目录。
- 不改源码/补丁/组件/测试/版本号（既有 spec/contracts 不升号；新册初始 0.1.0）；不改其它 30 份现役 ADR 正文；不 commit/push；不物理硬件操作；临时目录按 `AGENTS.md §8` 的 `<任务ID>` 规则使用，日志遵循 `AGENTS.md`。

## 完成区

**测试结果**：通过 39/39（默认段 23 + 注入段 16，另 1 项 KNOWN-RED）；失败原因：无（`make check` 唯一红为外部陈旧临时目录，见验收结果）。
**修改文件**：`sdd/spec/Kaiwu-测试机运行环境.md`、`sdd/spec/DADAO-21-ABI-应用程序二进制接口.md`、`sdd/spec/Toolchain-02-工具链约定.md`（新增）、`sdd/spec/README.md`、`sdd/spec/.manifests.toml`、`sdd/contracts/contract-{abi,syscall,dynlink}.md`、`sdd/tools/check_spec_{refs,drift}.py`、`.tao/knowledge/{MEMORY,discussing}.md`、`.tao/archive/adr/README.md`、根 `README.md`；`git mv` 5 份 `.tao/adr/adr-{0004,0025,0030,0031,0055}-*.md` → `.tao/archive/adr/`（内容不变）；本任务书。
**验收结果**：运行期证据目录内的 `run.sh` → `RUN_DEFAULT_RC=0`，`pass=39 fail=0 known_red=1`（默认 23 项 + 注入 16 项；主工作树拒绝 rc=2；3 路注入→真实 FAIL→`cp`+md5 还原→回绿）。门控均 rc=0：`check_spec_drift`、`test_spec_drift_fixtures` 4/4、`check_spec_refs` 及 `--self-test`、`check_numbering`、`check_spec_purity`、`check_spec_changelog`、`check_manifests_guard`（24 文件 sha 全符）、`check_archive` 及 `--self-test`、`check_knowledge_refs`、`check_dirs`、`check_task_number_refs --check`、`check_milestone_residue --check`。`make check` 止于 `check-temp-dirs`（外部陈旧临时目录，非活动 worktree/非本任务），该门控错误集与 `$BASE` 基线一致（KNOWN-RED），其前所有 L1 门控均 rc=0；本任务临时目录按 §8 清理。
**新发现/坑**：① `contract-asm.md` §8/§11 仍写 `-multiple-to-single`「未实现」，但 LLVM 补丁/changelog/lit 已实现且默认关（本任务未改该契约，因不在允许清单）；② `contract-see.md`/`contract-elf.md`/`contract-linux-boot.md` 等仍有 `.tao/adr/adr-0004...` 直链（门控按 `ADR-NNNN` 两目录解析，不阻断；未越界修改）。
**遗留问题**：无本任务遗留；上述非允许清单文件的陈旧文字与 `make check` 的外部陈旧临时目录待主会话/收尾处理。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
| --- | --- | --- | --- |
| F1 证据脚本 ADR 守恒按原路径比对，5 份移动被判 set mismatch | ✅已修 | 预期路径按移动映射归一化后再比 blob | `run.sh` ADR 守恒 71 份、problems=0 |
| F2 注入 2 预期 `check_spec_drift` 必红，但被删归档 ADR 不被有版本头合约引用 | ✅已修 | 注入对象改为 `adr-0025`（被无版本头来源行引用的归档 ADR） | `run.sh` 注入 2 drift/knowledge refs 均 FAIL 并还原回绿 |
| F3 `contract-syscall` Check2 命中（「保留」/「不得」无决策标记） | ✅已修 | 用户裁定行补 `[spec-decision]`、变更记录改「沿用」、dynlink 细项补决策标记 | `check_spec_refs` PASS（Check2 0） |
| F4 `Toolchain-02` 未含 `--hash-style=gnu` 字面、映射未验证 | ✅已修 | 补字面并加 refs/drift 映射自检夹具 | `run.sh` mapping actual=0/1/0/1 通过 |
| F5 归档 README 判据说明仍写「边界项保守保留」 | ✅已修 | 删除过期尾句 | `check_archive_index` 41+30 PASS |
| F6 证据脚本 `make check` 基线红处理 | ✅已修 | 以 `$BASE` 基线任务树复跑 `check_temp_dirs` 对比错误集一致才记 KNOWN-RED | `run.sh` known_red=1；其余 L1 门控全绿 |

判决：全部 finding 已修；迁移内容/版本纪律/归档守恒/门控与注入还原均可达 FAIL 并回绿；可标「待验收」。

### 第 1 轮 architect 提交与文件集审核

**档位**：WIP（任务状态 `待验收`，reviewer 尚未验收）。

**文件集对账**：显式 staging（未用 `git add -A`）。提交 1 共 19 项 = 5 份 ADR 纯 rename（`R100`，blob 与 `$BASE` 逐字节相同）+ 14 修改 + 1 新增（`sdd/spec/Toolchain-02-工具链约定.md`），与完成区「修改文件」逐项一致，无漏提/多提/越界；任务书另行单独提交（本提交不含）。

**关键核验**：
- `check_manifests_guard` / `check_archive` / `check_spec_refs` / `check_spec_drift` / `check_numbering` / `check_spec_changelog` / `check_spec_purity` / `check_knowledge_refs` / `check_task_number_refs --check` / `check_milestone_residue --check` 全 PASS；
- 归档索引 41 归档 + 30 保留与目录双向一致；`Kaiwu` §1.3 复位值与 ADR-0004 D2.1 逐项一致；`DADAO-21` `long double`=binary128 与 `align>8` 偶号槽规则与 ADR-0030 D1 / ADR-0031 D3 一致；
- `Toolchain-02` 默认选项逐项核对现行 clang/lld/llvm-mc 补丁与既有契约（`-Werror=varargs` + `-Wno-error=varargs` 退出、compiler-rt builtins 默认 + `-rtlib=libgcc` 退出及抑制矩阵、非 PIC 默认 `-ftls-model=local-exec`、`-gdwarf64` 默认 + `-gdwarf32` 拒绝、`--hash-style=gnu` 默认、eager `-z now`、`max-page-size=64 KiB`、`SHT_RELA`、`llvm-mc` DWARF64、`-multiple-to-single` 默认关及其四条拒绝规则），均落地无发明；四层命名约定符合 ADR-0055；
- contracts 无残留 RISC-V+musl golden 判据（grep 仅余「交叉对照不作」与「号表沿用 RISC-V 编号」等正确新口径）；版本号未升级（Kaiwu 0.4.11、DADAO-21 / contract-{abi,syscall,dynlink} 0.9.5、Toolchain-02 初始 0.1.0）。

**finding 处置**（均非阻断，越界未改）：
- F-A：`contract-see.md` / `contract-elf.md` / `contract-linux-boot.md` 及 `Process-03` 仍含 `.tao/adr/adr-0004-test-machine.md` 直链（文件已移 `.tao/archive/adr/`）；不在允许清单，完成区已披露（新发现/坑②）；门控按 `ADR-NNNN` 两目录解析不阻断，留主会话/收尾处理。
- F-B：`contract-asm.md` §8/§11 仍写 `-multiple-to-single`「未实现」，实际补丁已实现且默认关（完成区新发现/坑①）；不在允许清单，留主会话/收尾处理。
- 注：完成区记录的 `check-temp-dirs` KNOWN-RED（外部陈旧临时目录）本次复核已回绿（0 陈旧目录），属环境性瞬时红，非本任务引入。

**提交号（提交 1，原样）**：`171ec976df9ad3b42c0bcdc25ec2867d1064d6eb`

### 第 1 轮 reviewer 验收

**判决：Accepted**（F-A/F-B 为非阻断 finding；`make check` 唯一 KNOWN-RED 为外部陈旧临时目录）。

**重跑记录（仓库根；证据脚本 = 运行期证据目录内的 `run.sh`）**：
- `git rev-parse HEAD` = `37ba3256689a6c657de42a4499a217e5b2ad07aa`；`git merge-base HEAD master` = `b2deb5de701ced38b81a5f30327f724483032221`；`git status --porcelain -uall` 空；`$BASE..HEAD` 20 路径（含任务书）与完成区「修改文件」逐项一致；提交 1 `171ec976df9ad3b42c0bcdc25ec2867d1064d6eb`（19 路径：5 rename + 13 修改 + 1 新增），提交 2 `37ba3256689a6c657de42a4499a217e5b2ad07aa`（任务书）。
- 仓库根执行运行期证据目录内的 `run.sh`（默认+注入）：`RUN_RC=0`，`pass=39 fail=0 known_red=1`；主工作树执行同一脚本 → `rc=2`（拒绝）。门控逐项 rc=0：`check_spec_drift`、`check_spec_refs`（含 `--self-test`）、`test_spec_drift_fixtures` 4/4、`check_numbering`、`check_spec_purity`、`check_spec_changelog`、`check_manifests_guard`、`check_archive`（含 `--self-test` 15/15）、`check_knowledge_refs`、`check_dirs`、`check_task_number_refs --check`、`check_milestone_residue --check`、`check_private_dirs`。
- 内容核验：5 份 ADR `git hash-object` 与 `$BASE` 逐字节相同；现役 30 / 归档 41，归档索引 41+30 双向一致；`Kaiwu` §1.3 与 ADR-0004 D2.1 逐项一致；`DADAO-21` `long double` 行/宏/常量与 ADR-0030 D1 一致、`align>8` 偶号槽与 ADR-0031 D3 一致；`contract-abi` 同步、版本 0.9.5；`contract-syscall`/`contract-dynlink` 无 golden/RISC-V+musl 判据残留；`MEMORY` musl/picolibc 并存+命名指针、`discussing` 清零；`Toolchain-02` 0.1.0/2026-12-19 与 clang/lld/llvm-mc 补丁一致（smoke：`-gdwarf32` rc=1、`-gdwarf32 -gdwarf64` rc=0、`-gdwarf64 -gdwarf32` rc=1；`-multiple-to-single` 四条拒绝 rc=1，默认无 flag rc=0）。
- 独立注入（非 engineer 3 路）：备份+md5 后删除 `DADAO-21` `long double` 行；重跑默认段 `pass=20 fail=4`（内容标记缺 1、sha 不符、`check_manifests_guard`、`make check`）→ `cp` 还原 md5 一致 → 重跑默认段 `pass=24 fail=0`；未用 git checkout/restore/stash。
- 环境归因：`check_temp_dirs` 唯一红 = 外部陈旧目录 `check-install-tools` 2.1h（非活动 worktree/非本任务）；`run.sh` 与 `$BASE` 基线错误集一致，判 KNOWN-RED；其前所有 L1 门控 rc=0。此前一次重跑（该目录未到 2h）曾 `pass=40 fail=0`，差异为环境时间窗。

**约束核验**：变更集/提交号/ADR 守恒/归档 41+30/MEMORY·discussing/版本（Kaiwu 0.4.11、DADAO-21 与 contracts 0.9.5、Toolchain-02 0.1.0）/无源码补丁测试改动/完成区≤30 行/无运行期路径/新增正文无 ADR·任务号·日期工程痕迹均符合。

**非阻断 finding**：
- F-A：`contract-see`/`contract-elf`/`contract-linux-boot`/`Process-03` 及 `tdd/inst/{schema,README}.md`、`tdd/tools/arch/min_rom_probe_042t.py` 仍写 `.tao/adr/adr-0004-test-machine.md` 直链（文件已移归档）；门控按 ADR id 两目录解析不红。建议后续任务统一改指归档路径或 ADR id；历史 `.tao/archive/M5/M6` 记录不改。
- F-B：`contract-asm.md` §8/§11 仍写 `-multiple-to-single`「未实现」，实际补丁/lit 已实现且默认关（`Toolchain-02` §4.2 已按实现记录）。建议后续任务同步 §8/§11 为「已实现、默认关、四条拒绝规则」并补补丁/lit 指针；不在本任务允许清单，不阻断本任务。

### 第 1 轮 交叉复核（/complete 步骤 2.5）

**判决：确认 Accepted**（复核未发现遗漏关键验收项、约束违反或过严/过松）。

**关键复核核验**（快核，未重跑全量）：
- 变更集 `git diff master...HEAD --name-status` 共 20 路径 = 5 rename（R100）+ 13 修改 + 1 新增（`Toolchain-02`）+ 本任务书，与完成区「修改文件」逐项一致；无非允许路径（无源码/补丁/组件/测试改动）。
- 5 份 ADR 归档 blob 与 `$BASE` 逐字节相同（`git rev-parse` 逐一比对 SAME）；`.tao/adr/` 30 份、`.tao/archive/adr/` 41 份 ADR + 1 README（`ls` 42 = 41+1），41/30 双向一致。
- 版本未升：`Kaiwu` 0.4.11、`DADAO-21` 0.9.5、`contract-{abi,syscall,dynlink}` 0.9.5、`Toolchain-02` 初始 0.1.0。
- `Toolchain-02` 内容准确、命名约定（§2 clang 变参/runtime/PIC-TLS/DWARF、§3 lld RELA/hash/now/64 KiB、§4 汇编 DWARF64/`-multiple-to-single`、§5 四层命名 DADAO/Wuming/Gewu/Kaiwu）齐全；正文无 ADR/任务号/日期工程痕迹，版本头合规。
- `contract-syscall`/`contract-dynlink` 无 golden/RISC-V+musl 判据残留（仅余正确新口径「跨 ISA 对照不作」）；`DADAO-21` `long double`=binary128 + `align>8` 偶号槽规则、`contract-abi` 同步；`Kaiwu` §1.3 复位值（rd/rb/ra/rf）与 ADR-0004 D2.1 一致。
- 工具映射改动最小（`check_spec_refs.py`/`check_spec_drift.py` 仅增 `Toolchain-02` 前缀映射）；`.manifests.toml` 4 处 sha256 与现场文件逐字节一致。
- 提交号真实：提交 1 `171ec976df9ad3b42c0bcdc25ec2867d1064d6eb`（19 路径）、提交 2 `37ba3256689a6c657de42a4499a217e5b2ad07aa`（任务书）均 `git cat-file -t` = commit。

**F-A/F-B 处置**：均非阻断 finding，位于非允许清单文件（`contract-see`/`contract-elf`/`contract-linux-boot`/`Process-03`/`tdd/inst/*`/`tdd/tools/arch/min_rom_probe_042t.py` 的 ADR-0004 旧直链；`contract-asm` §8/§11 的 `-multiple-to-single`「未实现」文字），本任务不越界修改，留后续任务统一处理，不阻断本任务 Accepted。

**提交**：本任务书（含交叉复核记录）显式 staging 提交至分支 `m24-spec-011`。

# m24-chipyard-012: RTL 页表物理访问失败按 PTWFAULT+PTWACCERR

**模块**：chipyard
**项目里程碑**：M24
**依赖**：`m24-chipyard-011`（同组件 RTL 单写者；串行）
**可并行分片**：否（同组件 RTL 单写者）
**预估**：2–3 h
**档位**：大改/组件（复核 ≤60 min）
**状态**：已验证
**执行环境**：本地

## 背景

用户 2026-12-19 裁定复审 #24：**按现行 spec（DADAO-12）修 RTL**（不改 QEMU/gem5），并且**不要在 RTL 中保留此类论证/ADR 决策注释**。

- RTL `hdl/chipyard/patches/generators/dadao-gewu/src/main/scala/gewu/GewuWalker.scala.patch`：
  - L1/L2 页表地址 `addrReg` 不在 `inPtwMemory` 窗口（patch 行 345–348、390–391）或读 PTE 返回 `memRespError`（362–363、405–406）时调用 `respond(0.U, true.B, 0.U(16.W), walkCtx.va)` → 当前 `detail=0` 被 `WumingCore` 特例映射为普通 `CFXMEM`（`cause_info=VA`），注释 33–34/347 引用 `ADR-0062 D3` 论证「非 PTW core-internal fault」。
- 现行 `DADAO-12`（§2.2/§3.5/§4.5/§5.2）与 QEMU/gem5 已有实现：PTW 步进/读取页表项失败（含 PTE PA 越出允许物理窗口/物理访问失败）统一同步 cause `PTWFAULT`（`1<<15`）+ `cfx_ptw cg8 rc4` bit15 `PTWACCERR`，`cause_info` = **失败的 PTE 物理地址**（L1/L2 各自失败 PTE PA），不是 `CFXMEM`，不是 VA。
- 需同步检查 `WumingCore.scala.patch` 对 walker `r.detail === 0` 的特例分支（约 2770–2780）：改后 walker 的 PTW 故障不应再有 detail 0→CFXMEM 的路径；`enterMemFault` 仅用于真正非 PTW 路径（核内/路由拒绝/`ptw_enable=0`/翻译后物理地址不被 backing 等）。
- 注释清理：删除 GewuWalker/WumingCore 涉及本路径的论证型注释/`ADR-0062 D3` 决策引用（如「A page-table page outside ... plain CFXMEM (detail 0, ADR-0062 D3)」「A walker fault with detail 0 is the non-PTW class ... plain CFXMEM」）；注释只保留规范/契约事实、不变量与硬件约束，不写辩解/论证/§数字或 ADR 决策点。更大范围 RTL 注释清理见 `m24-chipyard-013`。

## 目标 / 范围

1. 等 `m24-chipyard-011` 合入后，用 `sdd/flow/private_source.sh chipyard m24-chipyard-012` 私有源/构建（不写共享源/构建/安装根）；先写失败复现（构造 PTBR/PTE 页 PA 落在允许窗口外、PTE 读总线错误场景，旧 RTL 产 `CFXMEM`/detail0/info=VA），确认失败。
2. 修改 RTL：`GewuWalker` 的 L1/L2 越窗与 `memRespError` 分支输出 `fault=true`、`detail=GewuPtwDetail.bit(PTWACCERR)`、`info=对应失败 PTE 物理地址`（L1 用 `addrReg`/对应 PA，L2 用 `addrReg`；注意 `addrReg` 在 `sL1Decide`/`sL2Decide`/wait 状态值稳定性），并核对 `GewuPtw`/`WumingCore` 处理把 `PTWFAULT`/`PTWACCERR`/cause_info=PTE PA/`excp_cause_ip`=指令地址正确写入；移除 `WumingCore` walker detail0→CFXMEM 特例（若其他路径仍可能 detail0 则明确防御/断言并披露）。`make_patch.py` 重导出补丁（禁手改），更新 `hdl/chipyard/changelog.md`；`series` 不变。
3. 更新/新增 RTL/arch 测试探针（复用/扩展 `hdl/tools` 或 `tdd/arch/ptw`）：PTE 页 PA 越窗（L1/L2）与读错误均断言 `PTWFAULT`+`PTWACCERR`+`cause_info=PTE PA`；既有 PTW 缺失/权限/A-D 回写路径/`CFXMEM` 非 PTW 路径不回归；私有 RTL 构建/单元仿真验证（日志/EXIT 真实，不只读代码）；注入红→`cp`+md5 还原重建回绿（禁 git checkout/restore/stash）。
4. 证据脚本落运行期证据目录内 `run.sh`（默认+注入、主工作树拒绝 rc=2、变更集口径）；门控 `check-chipyard-decode`/`check-component-changelog`/`check-index-blobs`/`check-knowledge-refs`/`check-dirs`/`check-manifests-guard`/`check_task_number_refs.py --check`/`check_milestone_residue.py --check`/`make check`（共享源未 replay/并发基线红逐行归因；勿用裸 flock 包 make）。
5. 完成区≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮自审写入任务书；不 commit/push；临时目录 `AGENTS.md §8`；日志命名规则；不干扰 longrace/其它任务。

## 验收标准

1. RTL 页表物理访问失败（L1/L2 越窗与 memRespError）按现行 DADAO-12 输出 `PTWFAULT`+`cfx_ptw cg8 rc4` bit15 `PTWACCERR`，`cause_info`=对应 PTE PA；非 PTW 的 `CFXMEM` 路径不回归；相关注释已删除/改为仅事实/契约指针。
2. 新测试覆盖双向不对称（旧 RTL 红→新绿），注入红→还原回绿；补丁非手改、`series`/版本未升、无 spec/contracts 越界；证据脚本与门控合规。

## 约束

- 允许改：`hdl/chipyard/patches/**`（私有树导出）、`hdl/chipyard/changelog.md`、必要 RTL/arch 测试资产、本任务书；不改 spec/contracts/QEMU/gem5/LLVM/内核；不升版本号；不 commit/push；不写共享源/构建/安装根。

## 完成区

**测试结果**：运行期证据目录内的 `run.sh` 默认段 `rc=0`（`SUMMARY phase=default pass=43 fail=0`：生成器/探针 selfcheck、`make_patch` 幂等 `0 written`、GewuPtw 单元台 `RESULT ptw_fault PASS l1_oob=1 l2_oob=1 l1_err=1 l2_err=1 miss=1 valid=1`、私有 Vast 重建 `VERILOG_RC=0`/`MAKE_RC=0`/`%Error` 0、全片 `ptw-acc-026/027` `guest_exit=0`、`arch-ptw-002/006/007/009/010/011/013` 全 rc=0、各 L1 门控与变更集）；`--inject` 段 `rc=0`（`SUMMARY phase=inject pass=14 fail=0`）：注入旧 `detail=0`+`info=VA` 行为重建后单元台 `RESULT ptw_fault FAIL count=4`、全片 026/027 均 `guest_exit=1` 红，`cp`+md5 还原重建后单元台与全片回绿；`run.sh` 在主工作树直接运行 `rc=2`。
**修改文件**：
- `hdl/chipyard/patches/generators/dadao-gewu/src/main/scala/gewu/GewuFile.scala.patch`
- `hdl/chipyard/patches/generators/dadao-gewu/src/main/scala/gewu/GewuPtw.scala.patch`
- `hdl/chipyard/patches/generators/dadao-gewu/src/main/scala/gewu/GewuWalker.scala.patch`
- `hdl/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingCore.scala.patch`
- `hdl/chipyard/changelog.md`
- `hdl/tools/chipyard/gewu_ptw/GewuPtwUnitHarness.scala`
- `hdl/tools/chipyard/gewu_ptw/tb_gewu_ptw.cpp`
- `tdd/arch/ptw/gen_ptw_sig_tables.py`
- `tdd/arch/ptw/ptw_sig.S`
- `tdd/arch/ptw/check_ptw_acc_rtl.py`
- 本任务书
**验收结果**：`GewuWalker` L1/L2 PTE 越窗与 PTE 读 `memRespError` 四处均输出 `detail=GewuPtwDetail.bit(PTWACCERR)`、`cause_info=addrReg`（失败 PTE PA）；`WumingCore` 移除 walker `detail===0→CFXMEM` 特例，PTW 故障统一 `enterPtwFault` 并加 detail=0 断言；`GewuPtw`/`GewuFile`/`GewuWalker`/`WumingCore` 本路径 `ADR-0062 D3`/plain CFXMEM 论证注释删除或改为契约事实；补丁由私有源树 `make_patch` 重导出（`0 written` 幂等），`series` 不变、版本未升、无 spec/contracts 越界。全片探针 026/027 断言 `PTWFAULT`+`cg8 rc4` bit15+`cause_info`=L1/L2 失败 PTE PA+`cause_ip`；单元台另覆盖 L1/L2 `memRespError`（全片 PA RAM/BootROM 窗口全 backing，总线读错误机器级不可达，与既有 ADWBFAIL 注入口径一致）及有效叶/缺页对照。
**新发现/坑**：① `GewuWalker` 越窗/读错分支的 `addrReg` 在 `sL1Decide`/`sL1Wait`/`sL2Decide`/`sL2Wait` 全程稳定（L1 由 `sL1Addr`、L2 由 `sLeafL1` 写入，wait 期间不改写），可直接作为 `cause_info`；② 单元台须用 `io_*` 端口名且 harness 里 `GewuPtwParams.ptbr` 传 `base>>16`（寄存器存 `PPN[55:16]`）；③ `make_patch` E1 要求私有源树 `HEAD=base+1`，导出前需把本地改动 amend 进既有补丁集提交。
**遗留问题**：`make -k check` rc=2，逐行归因：① `check-patch-tree` 14 problem = 本任务 4 个补丁文件各 ⑥/⑨ 共 8 项（共享源树未 replay 本任务补丁，按约束不写共享源树，合并后重放消除；私有源根 `check-patch-tree` 14 集 555 补丁 OK、`--source-state chipyard` OK）+ musl 3 文件各 ⑥/⑨ 共 6 项（master 前进带出 `m24-toolchain-005`，非本任务 11 文件）；② `check-musl-freshness` 4 check（并行工具链基线红，非本任务 11 文件）；③ `check-temp-dirs` 5 项（他任务陈旧 reviewer 临时目录，非本任务）。其余 L1 门控全 rc=0。全片 `memRespError` 为机器级不可达路径，由 GewuPtw 单元台覆盖（已披露）；其余 RTL ADR/论证型注释清理归 `m24-chipyard-013`；无功能遗留。

## 审阅记录

### 第 1 轮 engineer 自审

**审查范围**：`GewuWalker`/`GewuPtw`/`GewuFile`/`WumingCore` 补丁改动与注释、新增 GewuPtw 单元台与 C++ bench、`gen_ptw_sig_tables.py`/`ptw_sig.S`/`check_ptw_acc_rtl.py`、changelog、证据脚本默认/注入段；逐行自审。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 `check_ptw_acc_rtl.py` 捕获 `check_ptw_rtl.SetupError` 类型不符且用了 `__import__("subprocess")` | ✅已修 | `import subprocess` 正常化；`run_case` 捕获 build 异常转本模块 `SetupError` | 探针 `--selfcheck` rc=0；默认段/注入段全片运行均正常返回 |
| F2 `tb_gewu_ptw.cpp` 初版 `PPN_MASK` 少写 F 且端口名缺 `io_` 前缀，Verilator 编译失败 | ✅已修 | 改为 `0x00FFFFFFFFFF0000ULL`；端口全改 `io_*`；`run.sh` 静态核对 `1u << contract-see bit` | 单元台默认 PASS、注入 red `FAIL ... count=4`、还原 green PASS |
| F3 移除 `WumingCore` walker `detail=0` 特例后是否仍有 detail0 路径 | ✅已核对并加防御 | 核对 TLB 命中/缺失/权限/回退写、walker、A/D 全部 fault 路径均 one-hot；walker fault 处加 `assert(detail =/= 0)` | 默认编译/仿真全绿；注入旧 detail0+CFXMEM 分支后单元台与全片均红；`arch-ptw` 缺页/权限/A-D 回归绿 |
| F4 `memRespError` 在全片机不可达（PA RAM/BootROM 全 backing） | ⏸已披露（非阻断） | 全片 OOB 探针覆盖 WumingCore `PTWFAULT`/`cg8 rc4`/`cause_info` 映射；GewuPtw 单元台覆盖 L1/L2 读错 | 单元台 `l1_err=1 l2_err=1`；注入旧行为 4 项（含 2 项读错）全 FAIL |
| F5 本路径注释是否残留 ADR-0062 D3/plain CFXMEM 论证 | ✅已修 | 删/改 `GewuWalker` 顶部与越窗注释、`GewuPtw`/`GewuFile` 响应与参数注释、`WumingCore` `enterMemFault`/walker 响应注释；无关路径的 D3 留 `m24-chipyard-013` | 补丁静态断言、`check_task_number_refs --check` 与 `check-knowledge-refs` rc=0 |
| F6 全片越窗探针期望值与窗口来源 | ✅已核对 | `gen_ptw_sig_tables.py` 从 `machine.yaml` 校验 OOB PTE PA 在 Vast PA RAM/BootROM 外且 `!= VA`，PTWACCERR 位来自 `check_ptw_regs.bit_table` | 生成器/`check_ptw_rtl`/`check_ptw_acc_rtl` selfcheck rc=0；任务书补丁静态 rc=0 |
| F7 注入阶段目录/还原纪律与双向不对称 | ✅已核对 | 独立 `phase-default`/`phase-inject` 与日志前缀；`cp` 备份 + md5 对账，禁 git 还原 | 默认 `pass=43 fail=0`；注入 `pass=14 fail=0`，red 后还原 green |

**判决**：F1/F2/F5 已修并复验，F3/F6/F7 核对无缺陷，F4 非阻断已披露；无未修阻断 finding；状态置 `待验收`。

### 第 1 轮 architect 提交审核

**档位**：WIP（reviewer 未验收，状态 `待验收`）

**文件集对账**：变更集（未提交 ∪ `$BASE..HEAD`，`$BASE=16d2ac937` 即 HEAD 分叉点）共 11 文件，与完成区「修改文件」逐项一致——10 engineer 文件（4 补丁 + `hdl/chipyard/changelog.md` + 新增 `hdl/tools/chipyard/gewu_ptw/{GewuPtwUnitHarness.scala,tb_gewu_ptw.cpp}` + `tdd/arch/ptw/{gen_ptw_sig_tables.py,ptw_sig.S,check_ptw_acc_rtl.py}`）+ 本任务书；无漏提/多提/越界。

**用户裁定核对**：现行 DADAO-12 落实——`GewuWalker` L1/L2 越窗与 `memRespError` 四处改 `respond(0.U, true.B, GewuPtwDetail.bit(PTWACCERR), addrReg)`（`cause_info`=失败 PTE PA）；`WumingCore` 删 walker `detail===0→enterMemFault` 特例、改 `assert(detail =/= 0)` + `enterPtwFault`；`GewuPtw`/`GewuFile` 仅注释；不改 QEMU/gem5/spec/contracts、不升版本号。

**补丁/清单核验**：4 补丁 `index 0000000..<blob>` 逐字重算 sha 一致（GewuFile=`b4c8c61`、GewuPtw=`6b5e1d5`、GewuWalker=`c232d01`、WumingCore=`586a2ae`）、hunk 行数与内容相符（make_patch 重导出非手改）；`series` 不变；`check_manifests_guard.py` RC=0（新文件均在 `hdl/tools`/`tdd` 子目录，无游离清单）。

**注释/测试核验**：本路径 `ADR-0062 D3`/plain CFXMEM 论证已删或改契约事实；残留 `ADR-0062` 仅为无关路径（CFXPERM/CFXREG/异常进入，归 `m24-chipyard-013`）；新增测试（`ptw_sig.S` 026/027 断言 PTWFAULT+PTWACCERR+PTE PA+IP、GewuPtw 单元台 5 场景、生成器 selfcheck ②c 读 `machine.yaml` 验越窗+`!=VA`）均双侧断言非恒真。

**首个提交号**：`0ebfd4f87edbe17266db6b3033c167e28195b697`

### 第 1 轮 reviewer 验收

**判决：Accepted**（2 条文档级 finding，不阻断）

**变更集/补丁对账**（仓库根执行）：
- `git status --porcelain -uall`（工作树/主树/私有源树）均空 rc=0；`HEAD=d2f91bca544bddead0836a81da297292b6204bcc`，`git cat-file -t 0ebfd4f87…` = commit。
- 变更集（未提交 ∪ `$BASE..HEAD`，`$BASE=16d2ac937`）11 文件，与完成区「修改文件」逐项一致；`git diff $BASE..HEAD -- hdl/chipyard/series` 空；manifests/musl/spec/contracts/QEMU/gem5 无改动。
- 4 补丁 `index 0000000..<sha>` 由 hunk 重建内容逐字重算一致（GewuFile b4c8c61 / GewuPtw 6b5e1d5 / GewuWalker c232d01 / WumingCore 586a2ae；+行数 2671/511/437/3180 与 hunk 头相符）；`check-index-blobs` rc=0。

**独立重跑**（运行期证据目录内的 `run.sh`）：
- 默认段 `SUMMARY phase=default pass=43 fail=0`，exit 0：单元台 `RESULT ptw_fault PASS l1_oob=1 l2_oob=1 l1_err=1 l2_err=1 miss=1 valid=1`；私有 Vast 重建 `VERILOG_RC=0`/`MAKE_RC=0`、`%Error` 0；全片 `ptw-acc-026/027` 均 `guest_exit=0`；`arch-ptw-002/006/007/009/010/011/013` 全 `rc=0`；`make_patch` `0 written`；私有源 `check-patch-tree` 14 集 555 补丁 OK、`--source-state chipyard` OK。
- 注入段 `SUMMARY phase=inject pass=14 fail=0`，exit 0：注入旧行为后单元台 `RESULT ptw_fault FAIL count=4`（l1-oob/l2-oob/l1-read-error/l2-read-error）、全片 `026/027` `guest_exit=1`；`cp`+md5 还原（md5 相等、私有树干净）重建后回绿（单元台 PASS、全片 `guest_exit=0`）。
- 主工作树直跑同一脚本：`run.sh: refusing to run in the main worktree`，rc=2。
- 门控单项：`check-chipyard-decode`/`check-component-changelog`/`check-index-blobs`/`check-dirs`/`check-manifests-guard` 均 rc=0；`check_task_number_refs --check`/`check_milestone_residue --check`/`check_knowledge_refs` 均 rc=0。

**独立反例注入（reviewer 自选，非 engineer 注入）**：把 walker 四处 PTWACCERR 分支 `cause_info` 由 `addrReg` 改为 `walkCtx.va`（detail 仍 bit15）→ 重建后单元台 `FAIL count=4`（info=VA 0x60000000/0x20000，want 0x40000018/0x50000010/…）、全片 `026/027` `guest_exit=3`（READ_INFO 槽）；`cp`+md5 还原重建后单元台 PASS、全片 `guest_exit=0`，私有树 `git status` 空。

**`make -k check`**（rc=2）逐行归因：`check-patch-tree` 14 problem = 本任务 4 补丁各⑥/⑨ 8 项（共享 chipyard 源未重放本任务补丁，约束禁写共享源；私有源根 OK）+ musl 3 文件各⑥/⑨ 6 项（master 于 14:45–14:49 前进，`m24-toolchain-005` 改这 3 个 musl 补丁且共享 musl 源已重放；本任务 11 文件未动 musl；主树 master 上 `check_patch_tree.py` 0 problem）；`check-musl-freshness` 4 check（并行工具链基线红）；`check-temp-dirs` 5 项（`m24-infra-031` 他任务陈旧 reviewer 目录）。其余 L1 全 rc=0。

**技术核对**：L1/L2 越窗与 `memRespError` 四处均 `respond(..., bit(PTWACCERR), addrReg)`；`WumingCore` `r.detail===0→enterMemFault` 特例已删、`assert(detail=/=0)`+`enterPtwFault`；缺页/权限（010/011）、A-D 回写（006/007）、非 PTW CFXMEM（009/013）回归绿；`__VERIFY_RD`/`g_fail` 断言可达 FAIL，注入双侧红→绿，测试非恒真。F4（全片 `memRespError` 机器级不可达，由单元台覆盖）披露可接受。

**finding（文档级，不阻断）**：① 完成区「check-patch-tree 8 problem」与本轮实测 14 不符（差额为 master 前进带出的 musl 6 项），请 architect 收尾改口径；② 目标 3 写「A-D 回写失败不回归」，但 ADWBFAIL 用例 014 已按用户裁定删除，现有回归只覆盖 A-D 回写成功（006/007），建议措辞改「A-D 回写路径」。合并前注意：master 已前进 3 个提交（含 `m24-toolchain-005` musl 补丁），squash 合并前须 rebase 并让共享源重放本任务补丁。

### 交叉复核（/complete 步骤 2.5）

**判决：复核确认 Accepted**（2 条 doc finding 已处置，无阻断）

**关键核验**（快核，不重跑 RTL 全量）：`git diff master...HEAD` 11 文件与完成区「修改文件」逐项一致，`series` 与 manifests/musl/spec/contracts/QEMU/gem5 均无改动；4 补丁 `index 0000000..<sha>` 与 reviewer 记录一致（GewuFile b4c8c61 / GewuPtw 6b5e1d5 / GewuWalker c232d01 / WumingCore 586a2ae）；`check-index-blobs` rc=0（403 new-file OK）、`check-manifests-guard` rc=0（PASS）。用户裁定落实：`GewuWalker` L1/L2 越窗与 `memRespError` 四处均 `respond(0.U, true.B, GewuPtwDetail.bit(PTWACCERR), addrReg)`（`cause_info`=失败 PTE PA）；`WumingCore` 删 walker `detail===0→enterMemFault` 特例、改 `assert(r.detail =/= 0.U)`+`enterPtwFault`，残留 `enterMemFault` 均为非 PTW 路径（翻译后 PA 不被 backing 等）；本路径 `ADR-0062` 注释已删，残留仅无关路径（CFXPERM/CFXREG/异常进入，归 m24-chipyard-013）。

**doc finding 处置**：① 完成区「check-patch-tree」口径已由 8 改为 14 并注明 musl 6 项来自 master 前进（`m24-toolchain-005`）；② 目标 3「A-D 回写失败不回归」已改「A-D 回写路径」。均仅文档事实，不改实现/测试/既有结论。

**master 前进/rebase 注意**：master 已前进 3 个提交（含 `m24-toolchain-005` 改 3 个 musl 补丁且共享 musl 源已重放）。本任务 11 文件未触碰 musl，无冲突预期；squash 合并前主会话须 `git merge-base --is-ancestor master <分支>` 核基线、必要时 rebase，并让共享 chipyard 源重放本任务 4 补丁后跑受影响门控（本任务约束禁写共享源，`check-patch-tree` 的 8 项 ⑥/⑨ 在合并重放后消除）。

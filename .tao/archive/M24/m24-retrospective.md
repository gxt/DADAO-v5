# M24 里程碑回顾

> **达成日**：2026-12-21 ｜ **范围**：M24「仓库整理」 ｜ **任务**：136 册全部「已验证」，`closed_in: M24` issue 0 条，open issue 0

## 1 目标与结果

M24 的定位（用户 2026-12-11 指定）：**仓库整理**——按用户逐件安排的清单，补齐/收敛仓库中已发现的用例与口径缺口；不预留任务号、不预先拆全链。M24 最终以 **136 册任务全部「已验证」**收敛（12 模块：chipyard 15 / fpga 2 / gem5 13 / hdl 1 / infra 38 / linux 9 / llvm 10 / qemu 6 / spec 18 / testcases 18 / toolchain 5 / userland 1）。

- **第三轮复审修复与规范归位**：LLVM 聚合返回 padding/位域/union ABI（`m24-llvm-009`）及 ABI 规范同步；QEMU `check_sram_oob` 接入 6 探针并纳入 L2 自动 smoke（`m24-infra-033`）；gem5 prctl DUMPABLE/fork/execve/CLONE_VM 语义（`m24-gem5-012/013`）；宿主 clang target 对照与 missing clang 报错（`m24-linux-008`）；RTL 仿真与模块级综合回归（`m24-chipyard-014`，不含上板）；内核多线程 MemRAS/块设备对齐实测（`m24-linux-009`）；48 份归档 ADR 逐份审计确认无误归档（`m24-spec-013`），边界 ADR 内容迁入 `Kaiwu`/`DADAO-21`/contracts/`Toolchain-02` 后归档（`m24-spec-011/012`）；新增 `sdd/spec/Toolchain-02-工具链约定.md`（LLVM 默认选项与四层命名 DADAO/Wuming/Gewu/Kaiwu）；陈旧契约/旧 `escape`/`cg9`/DDLN 口径清理（`m24-spec-014/015/016`）；`Toolchain-01 §3.1/§8` 用户授权改册与 `contract-asm §3.1` 同步（`m24-spec-017`）；`DD-F003` 旧 `-multiple-to-single` 状态同步（`m24-spec-018`）。
- **FPGA 验证（用户 2026-12-20 要求，限时 4 小时内）**：`m24-infra-036` 在 4h 限时内完成 L1/L2/L3 复跑、longrace 代表子集与 wuming/wuqing FPGA 验证——**Wuqing 当前 RTL** Tiny/Vast 时序通过（WNS +0.593 / +0.042，bit `2c7092ac…` / `cf9d0d9f…`），上板 `tdd/inst` 16/16、`tdd/fuzz` 10/10×2、Linux shell 4/4（guest_exit=7）全 PASS；**Wuming 当前 RTL** 当时 50MHz 时序失败（Tiny −5.634 / Vast −4.031），限时内用旧 RTL bit 完成三测试并明确标注 `fallback-old-rtl`（不冒充当前 RTL），当日立 `m24-chipyard-015`。`m24-chipyard-015` 修复 `WumingRas` 在 `ra0` 软件写同拍组合刷新读导致的长路径（新增 `readPortFree`/`swRefreshPending`，将 oldest shadow 刷新延后到 RA 读口空闲拍），重建**当前 RTL** Wuming Tiny/Vast 50MHz bit（WNS **+0.373 / +0.054**，0 failing；bit `6af1259a…` / `b7f3d3ea…`），用新 bit 重跑 Tiny inst 16/16、fuzz 10/10×2、Linux shell 4/4 全 PASS，`board_linux_run.py` Wuming pin 同步；全程远程 JTAG、板锁串行、无上下电/物理拔插/物理复位。
- **门控与收尾修复**：L3 `make check-full` 首次复跑暴露 `CODE_PATHS` 含已删根 `tools/`、ir-lli manifest 13 个未归类 `.ll`、`install-host` 副作用与内核恢复问题，已由 `m24-infra-035` 修复（阈值未放宽、自测/证据通过）；longrace 成员状态规则与 prebuild 软链问题由 `m24-testcases-019` 修复（报告 `2026-12-20-01` 离线复算 FAIL=0，无重跑全量）；L3 balance 实测 ratio 16.56 失衡由 `m24-infra-037` 通过四类主机串行全量重测与投影公式修正修复（阈值 1.2/2.0 未放宽，自测 64 项；新报告 ratio 1.0397→终局 1.1973 ok）；`l3_run.py --self-test` 主工作树路径误判由 `m24-infra-038` 修复；check-lit 长期唯一基线红 `data-directive-unique-set.s`（225/226）由 `m24-llvm-010` 修正 LLVM 诊断路径 `sdd/spec/Toolchain-01` 后消除（226/226 全绿）。

## 2 关键决策、缺陷与修复（代表性）

- **第三轮复审（4 项“没有覆盖”）**：补齐 LLVM 聚合 ABI、QEMU SRAM OOB 回归、gem5 prctl 语义、内核多线程 MemRAS/块设备；并完成 RTL 仿真+综合（`m24-chipyard-014`）与 48 份 ADR 审计（`m24-spec-013`）；无 doc/新红被静默忽略。
- **ADR 处置与真源收敛**：边界项 ADR-0004/0025/0030/0031/0055 内容迁入 spec/contracts/`Toolchain-02`/MEMORY 并归档；baseline/upstream 重复记录 ADR-0006/0008/0022/0023/0024/0033/0047 归档（48 归档/23 保留）；`.manifests.toml` 为组件基线唯一真源。
- **Wuming 50MHz 时序回归根因**：`m19-chipyard-027` 引入的同周期 RAS 影子刷新读 + `m24-chipyard-003` 合入的单拍整数乘（实现时 50MHz 综合标 KNOWN-GAP、沿用旧核 what-if +1.917 未实测）叠加成超长组合路径；`m24-chipyard-015` 改为 `swRefreshPending` 寄存 + `readPortFree` 空闲拍刷新，语义不变（`call_iiii_ra` 检查点 18、Tiny 全册 275/275、Vast `arch-hart-001` PASS）。
- **L3 门控/成本模型**：补 ssh64/ssh16 host class 与 11 个新 arch 例、缺类罚因子 ×1.41、inst 类因子与并发批开销/波次公式；四类主机串行全量重测生成 node YAML（qemu 56/gem5 46/vast 46 无缺）；阈值 1.2/2.0 字面未放宽，旧 16.56 仍 fail。
- **规范与工具链基线**：用户 2026-12-20 裁定授权 `Toolchain-01 §3.1/§8` 改册（§3.1 收窄 `基址 ::= rb寄存器`、§8 `-multiple-to-single` 已实现/默认关/四条拒绝、附录 0.5.4-rc `escape` 订正；版本未升 0.5.4-rc / contract-asm 0.5.3）；`m24-llvm-010` 仅改诊断字符串使 check-lit 226/226；共享源依次 `replay_source.sh chipyard`/`llvm-project` + `install-host` + `build-builtins`/`build-musl`/`build-musl-shared` + chipyard Tiny/Vast 仿真器重建 + K0 报告刷新，节点 repo/artifacts 同步后 L3 全绿。

## 3 终局证据

- **收尾门控**：136 册 `已验证`；`make check`（L1）rc=0；`check-archive` rc=0；`check-patch-tree` 14 sets / 555 patches OK（chipyard/llvm-project `--source-state` 均 OK）。
- **L2**：`make check-modules` rc=0（报告 `20261220T171120Z`，wall 47.1s ≤ 300s，`paths_red=0 smoke_red=0`）。
- **L3**：`make check-full` rc=0（报告 `20261220T172326Z`，wall 665.9s；21/21 成员全绿，8 主机 415 用例全 PASS（各主机 29–79 例，wall 53.1–63.5s）；`balance_ratio=1.1973` status ok；`coverage_status=complete`；`unit/full` 含 `check-lit` 226/226）。
- **check-lit/FPGA/节点**：check-lit 226/226（compat CodeGen+E2E 129/129）；Wuqing 当前 RTL bit `2c7092ac…`/`cf9d0d9f…`、Wuming 当前 RTL bit `6af1259a…`/`b7f3d3ea…`（WNS +0.373/+0.054），inst/fuzz/Linux shell 全 PASS；7 节点同步最终 master 且 chipyard 仿真器/工具链/sysroot md5 PASS。
- **issue 台账**：无活 `issues-*.yaml`；本里程碑 0 条 `closed_in: M24`；未裁方向保留在 `.tao/knowledge/discussing.md`。

## 4 遗留与待裁

- **跨里程碑方向（待用户安排）**：`.tao/knowledge/discussing.md`（cfx_blk SD 物理通道、cfx_llc + coherence manager、PTE cache 合并 L2 TLB/MMU cache + 接 L2 + A 位直接置 1、代码瘦身、架构符合性测试套件、乱序处理器核、向量支持、SBI 设计与开发）。
- **文档级注记（非阻断，留后续统一）**：
  - `sdd/contracts/contract-asm.md` 第 5 行仍写 spec 版本「0.5.3」（spec 现 0.5.4-rc），版本指针待统一；
  - `sdd/spec/Toolchain-01-汇编语言.md` 第 3 行「实现待安排/当前汇编器实现的是旧语法」在 §8 改为已实现后易误导；
  - LLVM 补丁 `DADAOAsmParser.cpp.patch` 3 处内部注释仍写旧 `spec/Toolchain-01` 路径（非诊断/非用户可见）；
  - `docs/DDLN/Z-发展历程/DD-Z003-发展历程--用AI编程-v5.md` L57 旧清单列 `-multiple-to-single` 属历史发展历程叙事；
  - 归档保留的旧 `docs/TestReports/M14-K0-toolchain-gaps.md` 已随工具链重建刷新（生成物）。
- **历史遗留（不阻断归档）**：`m24-spec-015` 记录的越界口径残留（如 `docs/core-wuming-cycle-model.md`/`docs/gem5-minor-cycle-layering.md` 旧编码形 `escape` 实测行属历史测量）；`m24-spec-014` 记录的 `tdd/inst/inventory.md:182` 等既有历史说明未在本轮改写，均不影响现行 spec/门控。

## 5 指针

- 归档目录：`.tao/archive/M24/`（`README.md` / `m24-retrospective.md` / `issues-closed.md` / 12 个模块子目录共 136 册）
- 关闭 issue 快照：`.tao/archive/M24/issues-closed.md`（0 条）
- 遗留/待裁：`.tao/knowledge/discussing.md`
- 归档规范与门控：`sdd/process/Process-04-里程碑归档规范.md`、`sdd/flow/check_archive.py`

## 附录 A 归档残留扫描（Process-04 §8，MUST）

- **扫描命令（非白名单文件；排除 `.tao/**`、`**/changelog.md`、根 `README.md`、`docs/TestReports/**`、`docs/DDLN/**`、`tdd/data/**`、`AGENTS.md`、`.opencode/**`、`sdd/process/**`、`*.patch`）**：
  - 文件名/目录名：`git ls-files -co --exclude-standard | grep -E '(^|/)(M[0-9]{1,2}|m[0-9]{2}-|milestones-m[0-9]{2}|issues-m[0-9]{2})' | grep -vE '^(\.tao/|docs/TestReports/|docs/DDLN/|tdd/data/)'`
  - 内容（任务名/里程碑号）：`grep -rnE '\bm24-[a-z0-9]+-[0-9]{3,4}\b|\bmilestones-m24\b|\btasks/M24\b|\bM24\b'`（按封闭白名单过滤后人工核对）
- **失效引用检查（已删活册/任务目录）**：`grep -rn 'milestones-m24\|\.tao/tasks/M24' --exclude-dir=.git --exclude-dir=.work --exclude-dir=.dadao --exclude-dir=.cache --exclude-dir=archive .` ⇒ **0 命中**（无失效引用）；Makefile `check-milestones-fresh` 已改为 `MILESTONES_ACTIVE`（当前为空，无活册时跳过）。
- **文件名/目录名命中**：`git ls-files -co --exclude-standard | grep -E '(^|/)(M[0-9]{1,2}|m[0-9]{2}-|milestones-m[0-9]{2}|issues-m[0-9]{2})'` 仅命中 `.tao/archive/M*` 自身归档册与 `docs/DDLN/`、`docs/TestReports/`、`tdd/data/` 白名单；非白名单文件名/目录名 **0 命中**。
- **非白名单内容命中**：`Makefile:1815` 原注释中的 `M1–M24` 已改为「已全部归档」；`sdd/flow/check_milestone_residue.py` 的注释/自检夹具含 `M24` 字样（门控自检示例，属既有测试夹具，保留并登记）；`kernel/linux/changelog.md`、`toolchain/*/changelog.md` 等 `m24-*` 任务号为封闭白名单（`**/changelog.md`）内的审计链，保留。
- **判定**：M24 归档自身无新增非白名单残留、无失效引用；`M24`/`m24-*` 仅保留在 `.tao/**`、归档白名单与既有白名单（changelog/DDLN/TestReports/门控夹具），符合本规范；如需全仓清理既有历史残留（如旧任务名注释）另立任务，不静默忽略。

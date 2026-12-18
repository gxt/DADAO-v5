# m24-testcases-017: 添加普通页小页片段预热后缺失跨平台 arch-ptw 用例

**模块**：testcases
**项目里程碑**：M24
**依赖**：`m24-qemu-004`（QEMU 修复与单元探针合入后对齐；跨平台用例须在修复后的 QEMU 上通过）
**可并行分片**：否（同一 `tdd/arch/ptw` 用例与 RTL 承载）
**预估**：2–4 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地

## 背景

`m24-qemu-004` 修复了 QEMU 软 TLB 按 64 KiB 整页填充导致普通页内缺失 8 KiB GPF 片段被同页已存在片段缓存掩盖的问题，并新增 QEMU 专用单元探针 `sim/tests/unit/qemu/check_gpf_fragment.py`（warm→missing 序列）。

现有跨平台 `tdd/arch/ptw` 用例 `arch-ptw-018`（数据）与 `arch-ptw-021`（取指）验证的是：普通页 L2 `P=1`、GPF 选中位 = 0 时直接访问缺失片段 ⇒ `PTWFAULT` + `cfx_ptw cg8 rc4` 的 `MISSDGPF`/`MISSIGPF`、`cause_info` = 访问 VA；它们在 `invalidate` TLB 后直接访问缺失片段（冷路径），**没有覆盖“先访问同页已存在片段填好翻译缓存，再访问同页缺失片段仍必须触发同样异常，且已存在片段仍可访问”的 warm→missing 序列**。该行为属 `sdd/spec/DADAO-12` 普通页地址转换与 GPF 按 `VA[15:13]` 逐次检查的规范级语义，对 QEMU/gem5/RTL 三方都适用，不能只靠 QEMU 单元探针守。

本任务按用户要求把该序列补为 `tdd/arch/ptw` 跨平台 arch 用例，三方共用同一规范期望（独立派生自 spec，不复用 QEMU 单元探针的常量/实现作为 oracle）。

## 目标 / 范围

1. 在 `tdd/arch/ptw` 新增普通页 GPF 片段 warm→missing 跨平台用例（数据 + 取指两条；建议新增独立 case 号，取当前全仓 `arch-ptw-*` 最大编号 +1，例如 `arch-ptw-024`/`025`；名称/标签清晰区分于冷路径 018/021）：
   - 数据：同一 64 KiB 普通页 `P=1`、GPF 仅某片段缺失（建议选非最低位，验证 `VA[15:13]` 选位）；先读已存在片段成功（填充翻译缓存/页 TLB），再读同页缺失片段必须触发同步 cause `PTWFAULT`、细节 `MISSDGPF`、`cause_info` = 访问 VA、`cause_ip` = 触发 `ld`；再次访问缺失片段仍须触发；已存在片段随后仍可正常读取。
   - 取指：同样先取已存在片段成功，再跳转/取指同页缺失片段必须触发 `PTWFAULT` + `MISSIGPF`、`cause_info` = 缺失 VA、`cause_ip` = 缺失 VA（按现有 `_fault_fetch`/`arch-ptw-021` 口径），已存在片段继续可用。
   - 判据几何（页大小、片段号、缺位 bit、PTE 值）必须由 `tdd/arch/ptw/ptw_geometry.py` 从 `sdd/spec/DADAO-12` 现场派生/互校，不写死魔数、不从 QEMU 实现反推；注入的缺失位建议取非最低位以验证选位。
2. 更新跨平台清单与承载：
   - `tdd/arch/ptw/ptw_carrier_tlb.py`（QEMU/gem5 载体）新增两条 case（冷路径 018/021 保留）；
   - `tdd/arch/ptw/expected.yaml` 与 `tdd/arch.yaml` 登记 case（cause/子原因/info/来源 §）；
   - RTL 侧：`tdd/arch/ptw/ptw_sig.S` + `gen_ptw_sig_tables.py` 增加对应 `PTW_CASE` 承载（先访问已存在片段再访问/跳入缺失片段，guest 内断言 `PTWFAULT`/细节位/`cause_info`/`cause_ip`/已存在片段可用），并更新 `tdd/arch/ptw/rtl-coverage.yaml`（登记 `guest` 或按既有口径）；
   - 同步 `tdd/arch/ptw/README.md` 的 case 计数/说明；若新增/修改受管目录文件，按目录 `.manifests.toml` 同批登记；检查 `tdd/arch/ptw/expected.yaml` 与 `rtl-coverage.yaml`/`tdd/arch.yaml` 双向核对。
3. 验证（三方一致，独立 oracle）：
   - 运行新 case：QEMU、gem5、chipyard RTL 三方均 PASS（真实命令/退出码/日志；RTL 单例仿真遵守长任务规范，记录日志与 EXIT；不得伪报/跳过）。
   - 若 gem5 或 RTL 在新用例上失败：保留现场、确认是否为真实实现缺陷（对照 spec 与既有 PTW 代码/探针），本任务不改其它组件实现，按任务书「待裁定/后续」登记并如实报告，不弱化断言凑绿。
   - 回归既有 `arch-ptw-018`/`021`、`check_ptw_rtl.py --selfcheck` 与相关 arch 门控，确认原有冷路径与覆盖计数不回归。
4. 可达 FAIL 注入与证据脚本：运行期证据目录内 `run.sh` 含默认段与独立 phase 注入段（如注入把 expected 子原因/细节位改错或让 warm 访问跳过，使新用例判 FAIL；`cp`+md5 还原后重建/重跑回绿；禁 `git checkout/restore/stash`）；主工作树执行拒绝 rc=2；变更集 = 未提交 ∪ `$BASE..HEAD` 仅声明文件。门控：`check_tests_index`/`check-arch-*` 相关既有门控、`check-manifests-guard`、`check-knowledge-refs`、`check-dirs`、`check_task_number_refs.py --check`、`check_milestone_residue.py --check`、`make check`（既有基线红逐行归因）。
5. 完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮 engineer 自审写入任务书；口径不明写「待裁定」。

## 验收标准

1. 新增数据/取指两条跨平台 `arch-ptw-*` warm→missing 用例：先访问存在片段成功、随后同页缺失片段触发 `PTWFAULT` + `MISSDGPF`/`MISSIGPF`（细节位非最低位以验选位）、`cause_info`=VA、`cause_ip` 符合语义、存在片段仍可用；QEMU/gem5/RTL 三方均 PASS（或如实登记实现缺陷待裁定，不伪造通过）。
2. 期望值独立派生自 `DADAO-12`（`ptw_geometry` 现场派生/互校），不复制 QEMU 探针或实现常量；既有 018/021 冷路径与 RTL 覆盖清单双向一致。
3. 证据脚本默认+注入 rc=0、主工作树拒绝 rc=2、变更集仅声明文件；相关门控 rc=0；完成区/审阅记录格式合规。

## 约束

- 允许改：`tdd/arch/ptw/**`（含 carrier/expected/RTL 承载/生成器/README/rtl-coverage）、`tdd/arch.yaml`、必要的 `tdd/arch/expected-divergences.yaml` 及测试索引/清单登记、本任务书；不改实现组件（QEMU/gem5/RTL/LLVM/内核/musl）、不改 spec/contracts、不升版本号；不 commit/push；临时目录按 `AGENTS.md` §8；注释/文档遵循 `AGENTS.md` §9；不写运行期/宿主路径；证据脚本落运行期证据目录内 `run.sh`。
- 运行 RTL/chipyard 长仿真按 `AGENTS.md` §3 资源与并行规则，记录日志/EXIT；不干扰其它任务共享构建。

## 完成区

**测试结果**：通过；新增 `arch-ptw-024/025` 在 QEMU（hmon/smon/umon）、gem5（hmon）、chipyard RTL（hmon）全部 PASS（真实退出码 0，日志在运行期日志目录）；回归 `arch-ptw-018/021` 在 QEMU/gem5/RTL 亦全部 PASS。`ptw_geometry`/`gen_ptw_sig_tables`/`ptw_carrier_tlb`/`check_ptw_rtl`/`run_arch --self-test` 自检均 rc=0。
**修改文件**：`tdd/arch/ptw/ptw_carrier_tlb.py`、`tdd/arch/ptw/expected.yaml`、`tdd/arch/ptw/gen_ptw_sig_tables.py`、`tdd/arch/ptw/ptw_sig.S`、`tdd/arch/ptw/ptw_sig.lds`、`tdd/arch/ptw/rtl-coverage.yaml`、`tdd/arch/ptw/README.md`、`tdd/arch/ptw/check_tlb.py`、`tdd/arch/ptw/check_ptw_rtl.py`、`tdd/arch.yaml`、`tdd/arch/modes.yaml`、本任务书。
**验收结果**：运行期证据目录内的 `run.sh` 默认段与注入段均 rc=0（默认：自检 + QEMU/gem5/RTL 新用例与 018/021 回归 + 静态门控 + 变更集 + 主工作树拒绝 rc=2；注入：`cp`+md5 备份后把 warm/missing 片段几何改错 ⇒ carrier 自检与 QEMU 024/025 均 FAIL，`cp` 还原+md5 一致后回绿）。门控 `check_tests_index`/`check_manifests_guard`/`check_knowledge_refs`/`check_dirs`/`check_task_number_refs --check`/`check_milestone_residue --check` 均 rc=0；`make check` 结果见遗留问题。
**新发现/坑**：共享安装根的 QEMU 二进制仍是 m24-qemu-004 修复前（GPF 小页探针 data/fetch 红），而共享源树已含修复；本次用同一共享源树的私有构建验证 QEMU 腿，证据脚本会自动探测安装二进制并在探针红时改走私有构建（只读共享源、不写共享构建/安装根）。普通页部分 GPF 的取指路径必须在同页存在片段内准备 stub 并跳入缺失片段，才能观察 TLB 命中快路径的缺失位检查。
**遗留问题**：共享安装根的 QEMU 需在主会话合并后重建并 `install-host`（本任务不改共享构建/安装根）；`make check` rc=2 停在 `check-patch-tree`（20 problem = chipyard 10 文件 × 断言 ⑥/⑨；`git diff BASE -- hdl/chipyard` 空、属合并基线既有红；qemu 0 problem），其后静态门控由独立执行覆盖；无其它未完成项。

## 审阅记录

### 第 1 轮 engineer 自审

- 逻辑/边界：`arch-ptw-024`（数据）先读存在片段 1（填翻译缓存）再两读同页缺失片段 2（非最低位，验证 `VA[15:13]` 选位），断言 `PTWFAULT`/`MISSDGPF`/`cause_info`/`cause_ip` 两次及存在片段事后仍可读；`arch-ptw-025`（取指）用同页存在片段内 stub 预热并跳入缺失片段，断言 `PTWFAULT`/`MISSIGPF`/`cause_info`/`cause_ip`（缺失 VA），故障后第二个存在片段 stub 经 rb6 返回证明仍可执行；缺失片段放 guard（`__EXIT 0x41`/`exit_seq(0x41)`）使缓存假命中可达 FAIL。几何全部由 `ptw_geometry.py` 从 `DADAO-12` 现场派生，carrier 与 RTL 生成器自检互校片段号/非最低位/存在位/PTE 位域及 `.ptda`/`.ptda_m` 链接地址、`.org` 偏移。
- 设计/风格：复用现有 carrier 故障 handler/stub 写法，新增取指 resume handler 不改已有函数签名；RTL 沿用 `.ptstub` 的链接段手法；注释只留契约名与非显然约束，无任务号/日期/辩解句。
- 自审发现与处置：① 初版 `arch-ptw-025` 试图在运行期替换 handler，但 `c.handlers` 在镜像构建期一次定稿，导致首个缺失取指故障误入失败 handler（QEMU 退出 0x08）；已删替换、保持同一 fetch handler 并由其 info/ip 断言与 `a_fault_count(0)` 兜底，QEMU 三模式转绿。② 注释笔误「缺失片段 1（PF_WARM_VA）存在」已改为「存在片段 1」。③ 补充 `resume2 == body end` 不变量、`.org` 偏移自检与 `check_tlb.py` 文档计数。
- 防造假：三方运行均真实命令+退出码+日志；注入用独立 `phase-inject` 目录/tag、`cp`+md5 还原（未用 `git checkout/restore/stash`），注入后 `git` 变更集仍仅声明文件；变更集 = 未提交 ∪ `$BASE..HEAD`；主工作树执行 `run.sh` 实测 rc=2。
- 判决：所有 finding 已修，无遗留未修项，状态改「待验收」。

### 第 1 轮 architect 提交与文件集审核（WIP）

- 档位：`WIP`（reviewer 尚未验收，状态 `待验收`）。
- 文件集对账：变更集 = 未提交 ∪ `$BASE..HEAD`（`$BASE`==`HEAD`==`d36226fe6`，分支尚无已提交改动）共 **12 文件**，与完成区「修改文件」12 项逐项一致，无漏提/多提/越界。
  - 9 文件属 `tdd/arch/ptw/**`、`tdd/arch.yaml`、本任务书 → 均在任务范围。
  - `tdd/arch/modes.yaml` 未逐字列入「允许改」，但属「测试索引/清单登记」（登记 `arch-ptw-024/025` 三模式 + cfx_access），判范围内。
  - 无新增/删除/改名文件（porcelain `-uall` 仅 12 条 ` M`）；`tdd/.manifests.toml` 为 metadata-only（无 `files`/`subdirs`，仅 `[[component]]`/`[[subtree]]`），`tdd/arch/**` 不受管、无需登记；`check-manifests-guard` rc=0 PASS。
  - RTL 生成物/索引一致性：`check_ptw_rtl.py --selfcheck` rc=0（gen 自检 PASS；覆盖清单 24 条 = guest20 + signature4，与 `expected.yaml`/`rtl-coverage.yaml` 一致）。
- 首个提交（engineer 文件，11 文件）：`53b308a4451408d4cfd84d95789cb228f0f65c3b`。
- 本任务书审核记录单独第二次提交（见下）。

### 第 1 轮 reviewer 验收

- 范围/变更集：变更集 = 未提交 ∪ `$BASE..HEAD`（BASE `d36226fe6e469d68aaf494d761414f689364434c`）共 12 文件，与完成区「修改文件」逐项一致；HEAD `9673faf56d9cc137f554561717de691cdca6cbc7`、WIP `53b308a4451408d4cfd84d95789cb228f0f65c3b` 经 `git cat-file -t` 均为 commit；porcelain `-uall` 空；`git diff BASE..HEAD -- hdl/ toolchain/ sim/ kernel/ userland/ sdd/` 空（未改组件/spec/契约/版本号）；`tdd/arch/modes.yaml` 属测试索引登记，判范围内。
- 快检查（本人重跑，均 rc=0）：`ptw_geometry.py --selfcheck`、`gen_ptw_sig_tables.py --selfcheck`、`ptw_carrier_tlb.py --selfcheck`（24 case×3 模式）、`check_ptw_rtl.py --selfcheck`（覆盖 24 = guest20 + signature4）、`run_arch.py --self-test`；`check_tests_index`/`check_manifests_guard`/`check_knowledge_refs`/`check_dirs`/`check_task_number_refs --check`/`check_milestone_residue --check` 均 rc=0。
- 证据脚本：运行期证据目录内 `run.sh --default` rc=0（共享 QEMU 探针 rc=1 → 私有构建；GPF 探针 2/2；QEMU 024/025 hmon/smon/umon + 018/021 回归 8 项 PASS；gem5 4 项 PASS；chipyard RTL 4 项 PASS；静态门控 6 项 PASS；变更集 12 项 PASS）；`run.sh --inject` rc=0（几何注入 ⇒ carrier 自检 rc=1、QEMU 024/025 rc=1，`cp`+md5 还原 ⇒ 自检/用例回绿）；主工作树执行 `run.sh --default` rc=2（拒绝）。
- 输入绑定：共享安装 QEMU 二进制 2026-12-18 21:37 构建、GPF 探针 data rc=1（缺修复）；共享 qemu 源 `check-patch-tree --source-state qemu` E1 OK（HEAD `ca2e0af1cb7e7c64403997b1de745db55ca19102`）；QEMU 腿用该源私有构建（探针 2/2），未写共享构建/安装根；共享 gem5/chipyard 二进制 md5 在各次运行间一致，`check_ptw_rtl` 前后 md5 校验 PASS。
- 独立注入（不同注入点，`cp`+md5 备份/还原、未用 git 还原）：① `ptw_carrier_tlb.py` `_c024` 细节位期望 `MISSDGPF→MISSDGP` ⇒ `selfcheck: FAIL [hmon] arch-ptw-024: checks differ (driver {'data_page_frag_warm_to_miss': ('PTWFAULT', 'MISSDGP')} vs yaml {'data_page_frag_warm_to_miss': ('PTWFAULT', 'MISSDGPF')})` rc=1、QEMU 024 rc=1（`FAIL arch-ptw-024/data_page_frag_warm_to_miss rc=assertion 3: cfx_ptw cg8 rc4 == MISSDGP alone`）；还原 md5 一致 ⇒ 自检/024 rc=0。② `ptw_sig.S` case24 细节断言 `MISSDGPF→MISSDGP` ⇒ RTL 024 `rc=4`（`FAIL rtl arch-ptw-024 rc=4 slots=None`）；还原 ⇒ RTL 024 rc=0、gen 自检 rc=0。
- 技术核对：024/025 缺失片段 2（非最低位）、存在片段 1 与 PTE 位域由 `ptw_geometry` 派生并互校；warm 成功 → 缺失触发 `PTWFAULT`+`MISSDGPF`/`MISSIGPF`、`cause_info`=VA、`cause_ip`=触发 ld/缺失 VA，存在片段事后仍可读/可执行（缺失片段 guard `__EXIT 0x41` 使假命中可达 FAIL）；018/021 冷路径代码未改、三方回归 PASS；`ptw_sig.S` `PTW_CASE=24/25`、`.ptda`/`.ptda_m`、`.org 0x100`、lds 地址由 gen 自检互校；`expected.yaml`/`rtl-coverage.yaml`/`arch.yaml` 24 条双向一致。
- 约束：未改 spec/contracts/版本号/实现组件；未 commit/push；新增注释无任务号/日期/辩解句（既有裁定文本所在行的日期非本次新增）；证据脚本注入段用独立 phase 目录。
- `make check`：gate.lock 被并发任务持有（spec-006 `check`、infra-020 `check-linux-k6`、qemu-005 `build-qemu`），`GATE_LOCK_WAIT=60 make check` 60s 后 BUSY（gate_lock rc=75、make rc=2），非门控结果；直接跑 `check-patch-tree` rc=1（4 problem：chipyard GewuFile ⑥/⑨×2、gem5 se_workload ⑥/⑨×2），与本任务无关（组件 diff 空）；完成区记录的 20 problem 为当时共享源树状态。
- 文档小错（不阻断，architect 收尾修）：`ptw_sig.S` 头注释「14 条与 6 条」计数过时（实际 24 条）；`ptw_sig.S` 头注释 `PT_L1 0x7FF0_0000` 与生成器 `PT_L1 0x3FF0_0000` 不符（实际运行用后者）。
- 判决：**Accepted**。

### 第 1 轮 architect 交叉复核（/complete 步骤 2.5）

- 结论：确认 reviewer 判决 **Accepted**，未发现遗漏关键验收项、约束违反或判决偏松/偏紧。
- 关键核验：变更集 = `master...HEAD` 共 12 文件，与完成区「修改文件」12 项逐项一致；`git diff --name-only master...HEAD -- hdl/ toolchain/ sim/ kernel/ userland/ sdd/ spec/ contracts/` 空（无越界/未改组件/spec/契约/版本号）；`expected.yaml` 24 条（001–013、015、016–025），024=`MISSDGPF`/025=`MISSIGPF`、`info=address`、source 指向 `sdd/spec/DADAO-12`（独立派生）；重跑 `gen_ptw_sig_tables.py --selfcheck` 与 `ptw_geometry.py --selfcheck` 均 rc=0；commit `9673faf56…`/`53b308a44…`/BASE `d36226fe6…` 经 `git cat-file -t` 均 commit（`ca2e0af1c…` 为共享 qemu 源 HEAD，非本仓对象，不校验）；完成区 5 行 ≤30、无运行期/宿主路径；新增代码无任务号/日期/辩解句（「2026-11-25 裁定」为既有裁定行，本次仅改「16..21→16..25」，日期非新增）。
- doc finding 处置：两处均为头注释小错，已修正（仅注释、无行为/断言/地址常量改动）：① `ptw_sig.S` 头注释「把 14 条与 6 条」→「把 24 条」；② 头注释布局块 `PT_L1/PT_L2/PT_L1B` 的 `0x7FF0_0000/0x7FF2_0000/0x7FF4_0000` → `0x3FF0_0000/0x3FF2_0000/0x3FF4_0000`，与 `gen_ptw_sig_tables.py` 常量、`ptw_sig.lds` 段地址对齐；改后 `gen_ptw_sig_tables.py --selfcheck` rc=0。

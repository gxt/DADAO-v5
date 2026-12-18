# m24-testcases-017: 添加普通页小页片段预热后缺失跨平台 arch-ptw 用例

**模块**：testcases
**项目里程碑**：M24
**依赖**：`m24-qemu-004`（QEMU 修复与单元探针合入后对齐；跨平台用例须在修复后的 QEMU 上通过）
**可并行分片**：否（同一 `tdd/arch/ptw` 用例与 RTL 承载）
**预估**：2–4 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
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

（待填写）

## 审阅记录

（待填写）

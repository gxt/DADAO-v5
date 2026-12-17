# 项目里程碑

> **项目里程碑 = M24**（M24 台账的唯一断言；`check-milestones-fresh` 按本断言把任务号路由到本页）

> **本页只维护 M24 任务台账**：历史任务见 `.tao/archive/`；当前讨论/规划见 `.tao/knowledge/discussing.md`。

> **M24 定位（用户 2026-12-11 指定）**：**仓库整理**——按用户逐件安排的清单，补齐/收敛仓库中已发现的用例与口径缺口；不预留任务号，不预先拆全链。

本页分三张**任务表**，**表位置 = 任务状态**（不另设状态列）：

| 表 | 收录 | 列 |
| --- | --- | --- |
| 待开始（未开工） | 尚未派单的 `待开始` | `编号` / `预估时间` / `一句改动` |
| 进行中（已派单） | 已派单未合并：`待开始`（实现中）、`待验收`、`待返工` | `编号` / `派单时间` / `预估时间` / `一句改动` |
| 已验证 | `已验证` | `编号` / `完成时间` / `一句改动` |

## 待开始（未开工）

| 编号 | 预估时间 | 一句改动 |
| --- | --- | --- |

## 进行中（已派单：待开始 / 待验收 / 待返工）

| 编号 | 派单时间 | 预估时间 | 一句改动 |
| --- | --- | --- | --- |
| m24-infra-011 | 2026-12-17 20:03 | 4–8 h | 全历史任务用时补全 + 台账/归档列扩展 + 门控更新 |
| m24-testcases-012 | 2026-12-17 19:23 | 20 min | 修正 aip.si 注释两处偏移（0x320→0x220） |

## 已验证

| 编号 | 完成时间 | 一句改动 |
| --- | --- | --- |
| m24-gem5-006 | 2026-12-16 18:14 | 退役 wuming-cycle 工具与文档/ADR 收尾；Minor 周期报告去表；文档口径同步 |
| m24-gem5-007 | 2026-12-16 17:11 | 分层文档 wuqing 生成块文案指向 core-wuqing-cycle-model；--check 不再依赖 gem5 C++ 生成表 |
| m24-chipyard-002 | 2026-12-16 16:32 | WuqingMdu FP 加减乘等待改独立参数 fpAddMulLatency=9；275 重标 span 3503093/CPI 6.515；文档同步 |
| m24-gem5-005 | 2026-12-16 16:12 | 删 gem5 TimingSimpleCPU 与 wuming-cycle（补丁 124→118、调用点去 cycle-table、重建+冒烟） |
| m24-gem5-003 | 2026-12-16 14:21 | 非 longrace 工具调用点切 Minor（Makefile/L2/L3/fuzz/s1/cost-model 等 14 文件） |
| m24-gem5-004 | 2026-12-16 12:54 | longrace 成员/预检组切 Minor；gem5 timeout 21600→32400 同 RTL；CASE_EXCLUDE 不变 |
| m24-gem5-002 | 2026-12-16 12:29 | Minor 验证原 timing 测试面（FS inst/arch/smoke/fuzz）全一致，无补丁改动 |
| m24-testcases-011 | 2026-12-15 20:55 | 修正移位测试「分散位型/同位型」注释 3 行 + inputs.sha256 重生成 |
| m24-testcases-010 | 2026-12-15 19:01 | 修正 shr.uo 两处注释（0x4000..0 / 分散位型）+ inputs.sha256 重生成 |
| m24-testcases-009 | 2026-12-14 20:06 | shl 5 文件补全1最大移位用例 + inputs.sha256 迁移后重生成 |
| m24-infra-005 | 2026-12-13 12:58 | 清余量 36 处；`check-task-number-refs` 并入 L1；L1/L2 全绿 |
| m24-chipyard-001 | 2026-12-13 12:14 | hdl/chipyard 任务号 640→0 + 注释瘦身（50 顶层 + 1 testchipip 补丁重导出） |
| m24-infra-004 | 2026-12-13 10:20 | toolchain 其余任务号 652→0 + 注释瘦身（musl/picolibc 21 补丁重导出） |
| m24-llvm-001 | 2026-12-13 09:25 | LLVM 任务号 524→0 + 注释瘦身（49 补丁重导出 + ISA 矩阵行号重生成） |
| m24-linux-001 | 2026-12-13 08:50 | kernel/ 任务号 777→0 + 注释瘦身（75 linux/1 ltp/2 suite 补丁重导出） |
| m24-infra-010 | 2026-12-12 23:48 | manifests 数据迁移：根/9 个一级 .manifests.toml，删 manifests 与二层清单 |
| m24-infra-009 | 2026-12-12 22:24 | .manifests.toml schema v2（component/reference/gate/subtree）+ 统一 loader |
| m24-infra-008 | 2026-12-12 22:22 | 删 containers/ 与 docker-image/docker-shell/DOCKER_TAG（用户裁定） |
| m24-gem5-001 | 2026-12-12 20:59 | sim/gem5+tools 任务号 461→0 + 注释瘦身（58 补丁重导出） |
| m24-testcases-007 | 2026-12-12 20:40 | tdd/ 任务号 1973→0 + 注释瘦身；签名数据重生成 |
| m24-qemu-001 | 2026-12-12 20:25 | sim/qemu+tools 任务号 254→0 + 注释瘦身（25 补丁重导出） |
| m24-infra-007 | 2026-12-12 19:22 | 删 5 组过拟合门控（issues 计数锁/hmon/se 20 行/pte/wuming/arch），保留 manifests-guard |
| m24-infra-003 | 2026-12-12 18:52 | docs/fpga/sdd/data/idl/spec 任务号 572→0 + 文档瘦身 |
| m24-infra-002 | 2026-12-12 18:43 | tools/ 任务号全清（1386→0/全仓 5932）+ 注释瘦身；修复机械删号损坏 |
| m24-infra-006 | 2026-12-12 18:05 | 删 k5/k6 的 §4a 文档锚与 retirement 表；审计 A/B/C，C 类 8 项待裁 |
| m24-testcases-008 | 2026-12-12 17:50 | embench-iot 4 份补丁任务号 2→0 + 注释瘦身（私有树重导出） |
| m24-userland-001 | 2026-12-12 17:22 | userland+firmware 任务号 161→17（changelog 豁免）/ 非 changelog 0，注释瘦身 |
| m24-infra-001 | 2026-12-12 16:09 | 瘦身规则/注释判据/任务号门控（report-only）+ 子代理规则修订 |
| m24-testcases-006 | 2026-12-11 22:30 | cs.*（rd）比较 B / 赋值源 D 补 rd0（5 文件） |
| m24-testcases-005 | 2026-12-11 22:10 | FP 整数→浮点 8 文件 + rd2rf 补 rd0 源 |
| m24-testcases-004 | 2026-12-11 21:36 | 09/10 册 18 文件补二进制 D 位孤立 rd0 |
| m24-testcases-003 | 2026-12-11 20:56 | 08 册 12 文件补二进制 D 位孤立 rd0 |
| m24-testcases-002 | 2026-12-11 20:31 | 04 册 13 文件补孤立 rd0（12 个 D 位 + shr.so_orri） |
| m24-testcases-001 | 2026-12-11 19:29 | or.o 补 rd0 作源 D、rem.so 补 rd0 作除数用例 |

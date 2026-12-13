# m21-chipyard-047: wuqing MEM 窄 load 旧值合并 + `cur_blkAddr` 族

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`m21-chipyard-046`（数据来源）
**可并行分片**：否（`WuqingMemory` 单写者）
**预估**：8–12 h（含一次 100 MHz P&R）
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地（私有 chipyard 树 + 节点 P&R）

## 背景（046 后实测）

046 把 `wbq→pushEntry` 主锥切掉（8→0）后，100 MHz 改后 **−1.188**（candidate；046 合并后的 canonical 为 **−0.405**，master `e2aeb4d7e`），剩余两组：

1. **窄 load 旧值合并锥**：`wbq→pushEntry` **11.054/21**、`cur_*→pushEntry` **11.131/19**；成因是响应拍组合取 `io.auxData`（RMW 旧值）——要改采样点或再 +1 拍。
2. **`cur_blkAddr→dData` 族**：top-100 里 **40 条**，是改后 WNS 的实际限制族（`id2ex_ctrl_opWidth→pushEntry_data` 33、`id2ex_ctrl_mem→mask_*` 25 也在同域）。

## 目标

先分解两组，按“对 WNS 的贡献”选一个最小切法先做；另一组在完成区登记顺延：

- A（RMW 旧值）：把窄 load 的旧值采样点提前一拍（或显式 +1 拍），切掉 11.054/11.131；
- B（`cur_blkAddr` 族）：`blkAddr`/`opWidth`/`mem` 控制在上游寄存或降扇出，先 probe 确认是否门级深度还是放置。

## 验收

- 两组各给 20–30 级分解与贡献（top-100 条数、WNS 限制者）。
- 选定组的实现与理由；未选组写清顺延原因。
- 功能：275/275 + trace 40/40；窄 load/`ldm`/`stm`、块复制/分类、`cs.*` 不回归（三态）。
- 周期：同镜像 A/B 逐镜像相等；若选 A 的 +1 拍，显式重标 S12–S18。
- 100 MHz P&R（同 flow），g1–g8 + 新键；与 canonical **−0.405** 比较；族换源统计。
- 注入：回退改动 ⇒ 锥回来/断言红；`cp`+md5 还原回绿。
- 门控：私有树 `check-patch-tree` 0 problem、`--source-state` base+1 clean、changelog/index-blobs/knowledge/manifests rc=0；只改 `hdl/chipyard/{patches/**,series,changelog.md}` + `docs/core-wuqing-microarch.md` + 任务书；不改 `sdd/spec/`/`sdd/contracts/`；不提交/不 push。
- 完成区 ≤30、无运行期路径；`**状态**` 改 `待验收`。
- P&R/仿真后台 + 日志 + `*_EXIT`；一次收不了口写「进度/待续」。

## 参考（只读）

- `m21-chipyard-046` 的完成区、probe 与 `segments.py`；
- `m21-chipyard-037` 的 A/B 与 `m21-chipyard-010` 的负结论。

## 完成区

**测试结果**：未执行（暂停）
**修改文件**：无（仓库工作树无改动）
**验收结果**：未执行（暂停）
**新发现/坑**：无
**遗留问题**：暂停（用户 2026-12-13），未完成；**恢复条件：`m23-sdd-001` → `m23-infra-005` → `m23-tdd-001` 依次完成后重派**（用户 2026-12-13 更新；此前记为 m23-hdl-001/m24-chipyard-001，按新裁定替换）；重派前先按迁移后的新路径（`sdd/`/`tdd/`/`hdl/`）核对任务书引用；恢复时从当前现场继续——已完成 046 报告的两组逐段分解与选型（B 组 42/100 条、含 WNS 限制者，A 组 2 条），RTL 改动未落；私有树 base+master 补丁集已就绪、Verilog 展开 rc=0，Verilator 仿真构建因 `sims/verilator` 无 `sim` 目标 rc=2（正确目标为 `default`）。

## 审阅记录

#### 第 1 轮 engineer 自审
（待工程师填写）

#### 第 1 轮 reviewer 验收
（待审查者填写）

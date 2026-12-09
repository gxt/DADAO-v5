# m21-testcases-002: MemRAS 故障基址初始化（ldm 部分写回值四侧可比）

**模块**：testcases
**项目里程碑**：M21
**依赖**：`m21-chipyard-026`（ldm/stm CFXMEM RTL 修复；026 验收后再派本件）
**可并行分片**：否（单用例镜像改动 + 复跑比较器）
**预估**：2–3 h（无同类、粗估）
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地（测试镜像 + 私有 gem5/chipyard 树复跑比较器）

## 背景（026 F1 证据）

`m21-gem5-003`/`m21-gem5-005` 的 `ldm.o_rrri_rd` 部分生效故障例，故障基址 `0xffffff03fff8` 落在 Kaiwu **MemRAS 区** `[+0x3f000,+0x40000)`（`contracts/machine.yaml` 的 `memras` 窗口），该测试镜像**未初始化**该字：

- RTL（Verilator）读到**未初始化 SRAM 的确定性伪值**（实测 `0xd203b62dd50d6906`）；
- IDL / gem5 / QEMU 读 **0**；
- ⇒ `ldm` 部分写回的元素 0 **值**（`val`）两侧不同，**不是架构定义量**，003 逐字段对拍与 005 比较器 `RTL aligned` 分支的 `val` 比对无法对 `ldm` 例成立（`stm` 例只差 `info`，已由 026 修好）。

`m21-chipyard-026` 已把 RTL 语义修对（`info`=首个失败元素地址、逐元素预检、部分写回集合），但**值比较**因上游镜像未初始化基址而无法闭环（026 F1，reviewer 已裁「另立 testcases follow-up」）。

## 范围

1. 改测试镜像/用例：使 `ldm` 部分生效故障例在**触发故障前先写已知值**到故障基址字（`0xffffff03fff8` 所在 8 B），或把故障基址**移出 MemRAS 区**（到 SRAM 数据区）；确保四侧（IDL/QEMU/gem5/RTL）读同一值。
2. 复跑 003/005 比较器：`ldm` 例的 `dst/val/exc.info` 四侧全等，`val` 可比。
3. **不改 RTL/gem5 语义**（026 已修 RTL，本件只修测试载体）。

## 接口规范

- 输入：`contracts/machine.yaml`（`memras` 窗口 `[+0x3f000,+0x40000)`）、`m21-gem5-003`/`-005` 的故障例（`ldm.o_rrri_rd` EA=`0xffffff03fff8`）、`tests/ee-tiny` 镜像生成。
- 输出：改后的测试镜像/用例 + 四侧 `ldm` 故障 `dst/val/exc.info` 全等证据。
- 约束：不改 `spec/`、`contracts/`、`.tao/contracts/`、版本号；不改 RTL/gem5 实现语义；只改测试载体。

## 验收标准（含「注入 → FAIL → 还原 → 回绿」）

1. 四侧（IDL/QEMU/gem5/wuming RTL）同一 ELF 的 `ldm` 故障记录 `dst/val/exc.info` **全等**（`dst=['rd5']`、`rd6` 未写、`val`=已知值、`info=0x…40000`）。
2. 复跑 `m21-gem5-003`/`-005` 比较器：`ldm` 例 `RTL aligned`（含 `val` 比对），不再因未初始化 SRAM 产生 `val` 差。
3. **注入**：把「故障前初始化已知值」去掉（还原成未初始化）⇒ 比较器 `val` FAIL（两侧值不同）；`cp`+md5 还原 ⇒ 回绿。
4. 不改 RTL/gem5 语义：`components/chipyard/**`、`components/gem5/patches/**` 0 改动（`git status` 对账）。

## 约束

只改测试镜像/用例（`tests/**`）（+ 本任务书）；私有 gem5/chipyard 树复跑比较器，共享树只读；`cp`+md5 还原，禁 git 还原；完成区 ≤30 行、无运行期路径；日志 `<TASK-ID>-<purpose>.log`。

## 待裁定

- **T1**：初始化方案二选一（① 故障前写已知值到基址字；② 把故障基址移出 MemRAS 到 SRAM 数据区）——推荐 ①（最小改动，保持现有 EA/向量几何），最终由实现按最小改动原则定。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

#### 第 1 轮 engineer 自审
（待工程师填写）

#### 第 1 轮 reviewer 验收
（待审查者填写）

# m21-chipyard-054: wuqing Gewu MCP 接入与异步中断边界（架构写迁 WB）

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`m21-chipyard-049`（规格 T1）、`053`（WB 提交边界）；M22 `m22-chipyard-015`/`018`（Gewu 结构重整/核侧接口）；同组件串行
**可并行分片**：否（`WuqingCore`/`WuqingWriteback`/`WuqingMemory` 与 Gewu 接口）
**预估**：16–24 h
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**执行环境**：本地（私有 chipyard 树）

## 背景与口径

用户 2026-12-14 裁定 3A 与异步中断/Gewu 口径：

- **3A**：照 Rocket 将**所有 Gewu 架构写（`trap`/`escape` 帧、`cfx2rc`）与异常提交统一到 WB**；MEM 只检测与传递；`cfx2rd` 读保留在 ID/EX；端口仲裁规则重写。
- **Gewu MCP**：Gewu 代码在 M22（`m22-chipyard-015`–`018`）按 Rocket 重整，长路径改寄存/MCP；wuqing 不重复改 Gewu，核侧所有 Gewu 交互走 request/response（Decoupled/Valid 或 MCP）握手，不假设单拍组合返回；等待期按 MCP stall；不出现跨模块长组合路径。
- **异步中断**：只在指令边界进入；**不打断/不 flush/不 abort wbq**（老条目 FIFO 排空不丢不乱）；边界前老指令全部提交（含多目的写排空、MDU 退休、store 完成）；只按 `seq` 杀年轻状态；`swym` 期间不取中断；源 pending 仅软件 ack 清除（`DADAO-12 §5.3/§5.4`）；Tiny 目前 `gewu.io.intr` 绑死 0，但结构与规格须支持。

## 目标

1. 核侧 Gewu 接口统一为寄存/MCP 请求-响应：`cfx2rd`（ID/EX 发起，等待响应）、`cfx2rc`、`trap`/`escape` 帧、异常入口、异步进入、中断 pending/ack 采样；按 M22 015–018 的接口口径对齐（若接口未定，按规格定义核侧侧契约并标待对齐点）。
2. Gewu 架构写与异常提交统一到 WB：MEM 只产出检测/请求信息并随流水传到 WB；WB 在提交拍发出握手；提交/退休顺序与 wbq/写口一致；不出现 MEM 直接写 Gewu 的路径。
3. 异步中断边界实现：不变量（上述）落为 RTL 机制与断言；实现“停发射→老指令全部提交/排空→杀年轻→Gewu MCP 进入→重定向 handler”；`swym` 原子；pending/ack 语义；与同步异常/`escape` 共用提交边界。
4. 验证无跨模块组合直通（Gewu 边界全寄存/MCP）；记录 LUT/FF 与路径统计（不作频率目标）。

## 验收

1. 275/275 签名 + 40/40 trace 零差；专项：`trap`/`escape`/`cfx2rd`/`cfx2rc`/`cfxreg`/`cfxperm`、同步异常、MCP 等待多拍、异步源 timer/UART/DMA/BLK（若平台源可用；至少 bench/定向注入 pending）、每拍相位来中断、多目的 wbq 排空中来中断、`swym` 期间中断、pending ack、MDU 在飞时中断/异常。
2. 断言：tag ≤ 提交界 wbq 条目永不丢/乱序；中断不 flush wbq；handler 进入前老指令已提交；年老/年轻 kill 正确；FCSR 不被年轻写；注入（中断 flush wbq、未排空进 handler、逃漏 Gewu 组合直连、MEM 写帧）逐条红；`cp`+md5 还原回绿。
3. 周期：逐镜像拍数记录（T7 重标）；功能零差硬判据；MCP 等待拍数按实测记录。
4. 门控：私有树 `check-patch-tree` 0 problem、`--source-state` base+1 clean、changelog/index-blobs/knowledge/manifests rc=0；不改 `sdd/`；不提交/不 push。
5. 完成区 ≤30、无运行期路径；`**状态**` 改 `待验收`；第 1 轮自审。

## 约束

- 只改 chipyard wuqing 补丁（+ Gewu 补丁仅在 M22 已合入接口需要的最小适配，且不越 M22 范围）+ `docs/core-wuqing-microarch.md` + `changelog.md` + 任务书；不复制 Rocket 代码。
- 组件补丁私有树 `make_patch`；证据脚本运行期证据目录 `run.sh`；后台/日志/`*_EXIT`。

## 待裁定

- 依赖 M22 `m22-chipyard-015` 最终 Gewu 核侧接口形态；若接口与 T1 规格冲突，写「待裁定」由主会话协调，不擅自改 Gewu。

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

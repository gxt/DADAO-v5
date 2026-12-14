# m21-chipyard-050: wuqing 前端按 Rocket 重整（Frontend s0/s1/s2 + fq + IBuf）

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`m21-chipyard-049`（Rocket 规格重整，T1，须已验收）；同组件写者互斥（本链串行）
**可并行分片**：否（`WuqingFrontend`/`WuqingBuses`/`WuqingCore`）
**预估**：12–20 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地（私有 chipyard 树）

## 背景与口径

M21 目标已改为“清晰的流水线划分”（用户 2026-12-14 裁定），本任务实现 T2：wuqing 前端按 Rocket `Frontend.scala`/`IBuf.scala` 的结构重整，规格以 `docs/core-wuqing-microarch.md`（T1 重写后）为准。拍数按新结构实测重判，不以旧值为约束；100 MHz 不作目标、50 MHz 不作退化目标；跨模块/长组合锥一律寄存或 MCP。

本件只改前端与取指接口，不动 ID/EX/MEM/WB 的功能语义。

## 目标

1. 按 Rocket 前端结构整理：`s0`（请求/流控）→ `s1`（地址/请求寄存）→ `s2`（响应/重排）+ `fq`（切字/大端重排）+ `IBuf`（解耦 FIFO）；`F2` 不再兼做切字职责；明确每个寄存器边界与 stall/flush/redirect 规则。
2. 适配 Tiny 无 ICache/TLB、SRAM 4 拍响应：请求/响应用寄存/队列/MCP 吸收，不假设单拍组合返回；保持 `fetchBeats=8`/`beatBytes=8` 等已有契约参数。
3. 保持 IBuf 到后端的指令/ip/异常候选语义与冲刷语义正确；支持新的 WB 提交边界重定向（接口可先保持现有端口，待 051 接入）。
4. 不改 `spec/`/`contracts/`；不改后端 RTL 语义。

## 验收

1. 功能：275/275 签名（golden = wuming RTL）+ 40/40 逐字段 trace 零差；取指/冲刷/跨 beat/重定向/异常候选专项（含 `ip[1:0]≠0` IALIGN、总线错）；新结构拍数按实测记录（不要求保持旧值，T7 统一重标）。
2. 结构：给出 Rocket 对照表与每个寄存边界；证明无 `F2` 旧切字职责、无组合跨级直通；reachable FAIL 注入（如删 s1/s2 寄存或恢复旧切字）⇒ 断言红；`cp`+md5 还原回绿。
3. 门控：私有树 `check-patch-tree` 0 problem、`--source-state` base+1 clean、changelog/index-blobs/knowledge/manifests rc=0；只改 chipyard wuqing 补丁 + `changelog.md` + `docs/core-wuqing-microarch.md`（如需要）+ 任务书；不改 `sdd/`；不提交/不 push。
4. 完成区 ≤30、无运行期路径；`**状态**` 改 `待验收`；第 1 轮自审。

## 约束

- 最小修改；一次只做一件事；不改后端模块；Rocket 只作结构参考，不复制代码。
- 组件补丁走私有树 `make_patch` 重导；运行期证据目录内 `run.sh` + 日志 + `*_EXIT`；后台长跑有 PID/日志。
- 若发现规格与实现冲突，写任务书「待裁定」交主会话，不自行改口径。

## 待裁定

- 无。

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

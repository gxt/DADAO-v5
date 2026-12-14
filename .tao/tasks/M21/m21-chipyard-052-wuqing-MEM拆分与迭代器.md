# m21-chipyard-052: wuqing MEM 拆分（单次访存 / 迭代器 / 异常传递）

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`m21-chipyard-049`（规格 T1）、`051`（主干 T3）；同组件串行
**可并行分片**：否（`WuqingMemory`/`WuqingCore`）
**预估**：16–24 h
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**执行环境**：本地（私有 chipyard 树）

## 背景与口径

当前 `WuqingMemory` 是 7 态单 FSM，混了单次访存、多元素/块传送/块复制/分类、fence、spill/MemRAS、帧写/escape、wbq 生产者等职责（见 `docs/core-wuqing-microarch.md` 与 RTL 源码）。T1 规格按 Rocket 重整：MEM 为单次访存级 + 独立迭代器子块 + 异常检测/向 WB 传递；Gewu 架构写在后续 T6（054）迁 WB。

本件实现 T4：按规格拆分 MEM，退出 046 的 `auxCaptured` 时序切段；允许改拍数（按实测重标）。窄元素打包（S18）在本件顺带修。

## 目标

1. **单次访存级**：Rocket 式单次 `ld/st`/`lr`/`sc` 请求-响应接口（寄存/MCP 边界，不组合跨级）；大端车道、对齐/MALIGN、`fence` 语义不变。
2. **迭代器子块**：`ldm/stm`、块复制、分类独立子模块/清晰状态边界，每拍 1 元素/beat；修窄元素打包使 `ldm.ub/uw/sb/sw`、`stm.b/w` 不再 >2× 模型（按新规格模型实测记录）；保留部分生效语义。
3. **异常/帧传递**：MEM 只检测/汇总（访存 fault/CFXMEM、MemRAS、spill 等），输出到 WB 提交接口；不在 MEM 写 Gewu（T6 接管）；`ret` MemRAS 目标处理保持 DADAO 语义。
4. **退出 046**：移除 `auxCaptured` 切段寄存器（它原为 100 MHz 切段），按新结构恢复/重写辅助读口；功能零差。
5. 不改语义、不改 `sdd/`。

## 验收

1. 275/275 签名 + 40/40 trace 零差；访存/块传送/块复制/分类/lr-sc/fence/部分生效/MemRAS 专项；S18 块模型新实测记录（不要求旧值）；窄元素打包修复有可达 FAIL（恢复逐元素往返 ⇒ 断言红）。
2. 周期：逐镜像拍数记录（T7 重标）；功能零差硬判据。
3. 结构：单次访存与迭代器边界清晰；`auxCaptured` 删除；无跨级组合直通；注入“恢复旧 FSM/去掉窄打包/坏部分生效” ⇒ 红；`cp`+md5 还原回绿。
4. 门控：私有树 `check-patch-tree` 0 problem、`--source-state` base+1 clean、changelog/index-blobs/knowledge/manifests rc=0；不改 `sdd/`；不提交/不 push。
5. 完成区 ≤30、无运行期路径；`**状态**` 改 `待验收`；第 1 轮自审。

## 约束

- 只改 chipyard wuqing 补丁 + `docs/core-wuqing-microarch.md`（回填）+ `changelog.md` + 任务书；Rocket 只结构参考。
- 组件补丁私有树 `make_patch`；证据脚本运行期证据目录 `run.sh`；后台/日志/`*_EXIT`。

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

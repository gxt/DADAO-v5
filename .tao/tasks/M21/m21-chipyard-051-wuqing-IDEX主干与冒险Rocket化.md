# m21-chipyard-051: wuqing ID/EX/MEM 主干与冒险按 Rocket 重整

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`m21-chipyard-049`（规格，T1）、`057`（Gewu 复用接口规格）、`050`（前端，T2）；同组件串行
**可并行分片**：否（`WuqingId`/`WuqingCore`/`WuqingExecute`）
**预估**：24–40 h
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**执行环境**：本地（私有 chipyard 树）

## 背景与口径

用户 2026-12-14 裁定：按 Rocket 结构重整 wuqing，拍数按实测重判；与 Rocket 不冲突的直接照做。本件实现 T3：

- 取消 ID 第二拍（退出 036 `idSecondCycle`/ID1→ID2），ID 恢复单拍：译码 + 读口 + 冒险；
- 立即数生成在 EX；ILLI 合法性仍在 ID 用指令位判定；
- 三档前推 EX/MEM/WB→ID，ID 显式 `id_ex`/`id_mem`/`id_wb`/`id_sboard`/`id_load_use` 冒险；scoreboard 置位边界移到 WB；
- 控制转移在 EX 算、**MEM 重定向**；所有指令经 EX→MEM→WB 寄存边界；EX 单级组合；
- 第三源（`cs.*`/FMA）用 **ID 显式第三源读拍**（stall 1 拍），删除 `second` 重放（如与 050 接口变化需同步）；
- 保留 040/042 的写口按 bank/槽结构、041 的 RegFile 写口按 bank 结构与 WB 入口预译码（适配新的 ID 单拍/scoreboard 置位 WB 位置）；
- 046 的 `auxCaptured` 在 MEM 本件不动，由 T5（052）退出。
- 重定向接入沿用前端现有 `redirectValid`/`flushAll` 接口；Gewu 交互按 057 规格复用现有接口（组合读捕获、寄存提交/等待，不造 wrapper）。

## 目标

1. `WuqingParams`/`WuqingConfigs` 去除/废弃 `idSecondCycle` 与 `wbSecondCycle` 现行机制；ID 单级。
2. 读口/前推选择：EX/MEM/WB 三档（仅单结果普通写；多目的/MDU 走 WB 排空，见后续 T6）；写回前推端口与 bank 写口一致。
3. 冒险判定：显式三档 + scoreboard（置位在 WB；清位/属主 tag 规则写清）；WAR/RAW/WAW/load-use 专项。
4. 控制转移：EX 计算比较/目标并寄存，MEM 统一重定向；冲刷惩罚按实测重标（不要求保持旧值）。
5. 异常检测分布：ID（ILLI）、EX（MALIGN/RASOF/RASUF 等）、MEM（访存/帧相关检测）；仅 WB 提交（Gewu 写点在 T6/054 迁移；本件保持异常汇总到 WB 的接口清晰可替换）。
6. 结构证据：无跨级组合直通（列出现有直通并逐个消除或说明）；保留 040/041/042 收益，量化 LUT/FF 与旧基线对比（仅记录）。

## 验收

1. 275/275 签名 + 40/40 trace 零差；冒险专项（背靠背 RAW/WAW/WAR、EX/MEM/WB 前推、load-use、第三源、`cs.*`/FMA、分支/跳转/返回、异常边界、冲刷）。
2. 周期：新结构逐镜像拍数记录（T7 重标，不以旧值作判据）；语义零差是硬判定。
3. 结构：`idSecondCycle`/`second` 重放不再作为现行机制；无 ID1/ID2；冒险/前推/scoreboard 边界与规格逐条一致；注入“去掉一档前推/恢复 ID 第二拍/漏 hazard 判定/scoreboard 仍 ID 置位”⇒ 对应断言红；`cp`+md5 还原回绿。
4. 门控：私有树 `check-patch-tree` 0 problem、`--source-state` base+1 clean、changelog/index-blobs/knowledge/manifests rc=0；不改 `sdd/`；不提交/不 push。
5. 完成区 ≤30、无运行期路径；`**状态**` 改 `待验收`；第 1 轮自审。

## 约束

- 只改 chipyard wuqing 补丁 + `docs/core-wuqing-microarch.md`（回填实现偏差）+ `changelog.md` + 任务书；Rocket 只结构参考。
- 组件补丁私有树 `make_patch`；证据脚本运行期证据目录 `run.sh`；后台/日志/`*_EXIT`。
- 若与 T1 规格有未覆盖冲突，写「待裁定」，不擅自选。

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

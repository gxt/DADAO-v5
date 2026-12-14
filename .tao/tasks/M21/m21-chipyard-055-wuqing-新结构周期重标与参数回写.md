# m21-chipyard-055: wuqing 新结构周期重标与参数回写（T7）

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`m21-chipyard-050`–`054`（RTL 重整链全部合入）；同组件串行
**可并行分片**：否（重标全链）
**预估**：8–12 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地（私有 chipyard 树 + Verilator/trace）

## 背景与口径

用户 2026-12-14 裁定：**拍数/周期按新结构实测重新判定**，旧 S12–S18/S5–S7 数值仅作历史，不作通过依据。所有 RTL 重整完成后，用 `WuqingTinyTraceConfig` + trace producer 对 275 镜像重跑，重标新结构周期并回写文档参数与同源表。`sdd/spec`、`sdd/contracts`、`sdd/data` 经核对不含 wuqing 微架构/周期参数（语义不变）⇒ 不改、不升版本号；具体周期数值与参数写回 `docs/core-wuqing-microarch.md` + `WuqingParams` 初值。

## 目标

1. 用 trace producer 实测新结构：275 镜像逐镜像周期、40/40 逐字段 trace，标定 S5 重定向惩罚、S6/S7 前推、S12 `ld`、S13–S17 MDU/FP/cfx、S18 block model（含窄元素打包修复后的新模型）；旧值不作判据。
2. 参数与文档回写：`WuqingParams` 初值（结构/周期可配置项）、`docs/core-wuqing-microarch.md` §1.3/§6.3/§7（新实测值、偏置说明、S 表状态）；ADR-0069 D1/D4 状态说明如需要同步（不改语义、不改 sdd）。
3. 重标脚本落运行期证据目录 `run.sh`，判据可重复（现场派生，不写死期望值）；验证脚本有可达 FAIL（参数改错/某族延迟改错 ⇒ FAIL）。

## 验收

1. 全量 275/275 签名（golden = wuming RTL）+ 40/40 trace 零差；新 S 表全项有实测值与来源，旧值标历史。
2. 参数一致性：`WuqingParams` 初值 = elaboration 打印 = 新实测（偏置可解释）；275 逐镜像周期报告与文档一致。
3. 可达 FAIL：注入（改 `mulLatency` 或某族模型/删一项重标）⇒ 断言红；`cp`+md5 还原回绿。
4. 门控：私有树 `check-patch-tree` 0 problem、`--source-state` base+1 clean、changelog/index-blobs/knowledge/manifests rc=0；`sdd/` 零改动（变更集核对）；不提交/不 push。
5. 完成区 ≤30、无运行期路径；`**状态**` 改 `待验收`；第 1 轮自审。

## 约束

- 只改 `WuqingParams`/`WuqingConfigs`（如需）、`docs/core-wuqing-microarch.md`、`changelog.md`、任务书；不改语义、不改 `sdd/`。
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

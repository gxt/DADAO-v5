# m21-chipyard-048: MEM 例外杀停改 wbq tag 丢弃（杀停锥）

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`m21-chipyard-039`/`040`/`044`（数据与同族结论）
**可并行分片**：否（`WuqingCore`/`WuqingMemory`/`WuqingWriteback` 单写者；与 041 同改 `WuqingWriteback`/`WuqingCore` ⇒ **048 先，041 后**）
**预估**：12–16 h（含一次 100 MHz P&R + 功能/周期回归）
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**执行环境**：本地（私有 chipyard 树 + 节点 P&R）

## 背景

039/040/042/044 已切掉 ID 合法性锥、写口锥（nbusy/ntag/RAS entries）与 `ipPlus4`/kill 边界的一部分。042 之后写口族已从两 flow 的 top-100 消失，当前限制族是**scoreboard 写/杀停链**：

- M19 flow（canonical）：**−0.245**，worst `id2ex_ipPlus4 → nbusy` 96 条、9.960 ns；
- 032/044 flow：**−0.586**，worst `mdu/fpDone → ntag CE` 97 条。

与 032 §6.3 的切段点②同源：**MEM 例外 → 忙位/结果杀停**仍是一条同拍组合链。开工前先按当前网表确认以哪条 flow 为主（上板判据用 M19/canonical flow）。

## 目标

按 032 切段点②实现「**MEM 例外杀停改到 wbq 按 tag 丢弃**」：

1. MEM 例外只标记/排队该指令（带 `seq`），由 WB 提交点统一发 `redirect`；
2. wbq 增加按 `seq/tag` 丢弃的入队门（替代 MEM 直接清 `nbusy`/压 `*Killed` 的同拍路径）；
3. 忙位释放统一在 WB 提交/丢弃点，重定向整清只作为兜底；
4. 保持精确异常语义（fault 指向该指令、年轻指令不写回）与 RAS/`cs.*` 行为。

## 验收

- 先给杀停链的逐段分解（重定向整清、`escapeIp`、`res_redirectTarget`、`nbusy`）与切点。
- 功能：275/275 + trace 40/40 + 96 例（ldm/stm/块复制/分类/RAS）+ `trap/escape/cfx2*` 专项；三态。
- 周期：同镜像 A/B 逐镜像相等；若改拍数必须显式重标 S12–S18。
- 100 MHz P&R（同 flow）：记录 WNS/TNS/failing；与 canonical 最新数比较；族换源统计；目标是**杀停族从 top-100 消失**，WNS 是否改善按 candidate 记录。
- 注入：回退改动 ⇒ 杀停族回来/断言红；`cp`+md5 还原回绿。
- 门控：私有树 `check-patch-tree` 0 problem、`--source-state` base+1 clean、changelog/index-blobs/knowledge/manifests rc=0；只改 `hdl/chipyard/{patches/**,series,changelog.md}` + `docs/core-wuqing-microarch.md` + 任务书；不改 `sdd/`；不提交/不 push。
- 完成区 ≤30、无运行期路径；`**状态**` 改 `待验收`。
- P&R/仿真后台 + 日志 + `*_EXIT`；一次收不了口写「进度/待续」。

## 参考（只读）

- `docs/core-wuqing-microarch.md §6.3` 切段点②；
- `m21-chipyard-038/039/040/044` 的 probe 与遗留；
- `m21-chipyard-037` 的 A/B 口径。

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

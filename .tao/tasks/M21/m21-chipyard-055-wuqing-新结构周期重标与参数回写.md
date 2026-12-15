# m21-chipyard-055: wuqing 新结构周期重标与参数回写（T7）

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`m21-chipyard-050`–`054`（前端/主干/MEM/WB/Gewu 全部合入）、`057`（Gewu 接口规格）；同组件串行
**可并行分片**：否（重标全链）
**预估**：8–12 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地（私有 chipyard 树 + Verilator/trace）

## 背景与口径

用户 2026-12-14 裁定：**拍数/周期按新结构实测重新判定**，旧 S12–S18/S5–S7 数值仅作历史，不作通过依据。所有 RTL 重整完成后，用 `WuqingTinyTraceConfig` + trace producer 对 275 镜像重跑，重标新结构周期并回写文档参数与同源表。`sdd/spec`、`sdd/contracts`、`sdd/data` 经核对不含 wuqing 微架构/周期参数（语义不变）⇒ 不改、不升版本号；具体周期数值与参数写回 `docs/core-wuqing-microarch.md` + `WuqingParams` 初值。

## 054/新结构重标口径（来自 054 验收）

1. **只用 `WuqingTinyTraceConfig` 的 record 重标生产参数**：`WuqingTinyAsyncConfig` 多 `cfx_hart` + 核内 `archTime` 每拍自增，其拍数不得回写生产；若覆盖异步剖面须显式标 `asyncIntrProfile` 为测试专用。
2. S12–S18 按新结构重定：同步异常/`escape` = `sCheck(1)+sEvent(1)+holding(≥2)+wbq 排空+单拍 redirect`，旧 MEM 口径作废；`cfx2rd` gap 12 是当前新结构中位实测（生产 Tiny 无异步源），须标实测值并注明口径；前端 s0/s1/s2+fq/IBuf、ID 单拍+第三源读拍、MEM 三子块、WB/wbq、Gewu holding、MDU 单在途等新结构偏置均按新实测值记录。
3. 输入绑定：改 `WuqingParams`/文档后仍须从交付源重建 verilog+sim，证据 SV 与私有树新构建逐 md5 对账（禁同源自比），新建 sim 实跑全部证据。
4. 重标判据红线：旧 S12–S18/S5–S7 数值仅历史，不作通过依据；功能零差（275/275 签名 + 40/40 trace）是硬判据；参数值=新实测（偏置可解释）；`sdd/` 零改动、不升版本号（7 裁定）。
5. 交付：更新 `WuqingParams` 初值（如需）与 `docs/core-wuqing-microarch.md` §1.3/§6.3/§7/§9（新值、口径、S 表；§7 S9/S11 不同源维持）；`changelog.md`；任务书。注入（改 `mulLatency`/某族模型/删一项重标）⇒ 断言红；`cp`+md5 还原绿。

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

**测试结果**：运行期证据目录内的 `run.sh` 默认段 **pass=29 fail=0**：从交付源重建 `WuqingTinyTraceConfig` verilog+Verilator（rc=0）；input-binding 8 项 PASS（`patch-source-match checked=64 bad=0`、证据源=交付源、fresh SV 351/evidence SV 351 逐 md5 mismatch=0、fresh/evidence elab md5 一致、trace-id=0、fresh sim 实跑全部证据）；275/275 签名零差（golden=wuming RTL）+ 40/40 逐字段 trace 零差；S5–S18 现场重算全过（S5 12/同步 trap20 escape25、S6 1、S7 1、S12 10、S13 13/S14 71 窄 15/23/39、S15 34/63、S16 15、S17 12、S18 `(1,6,2)` 残差 0/+2 最大 N 比 1.10×）；275 总 span 3501073、指令 537623；定向 trap/escape `+trace-gewu` 33/30 次 redirect、pulse hold=2；门控 changelog/index-blobs/knowledge/manifests rc=0，私有树 check-patch-tree 13 集 547 patches OK、source-state `HEAD=a92b809… count=1 clean=True content=OK`。`run.sh --inject` **pass=22 fail=0**：旧参数写回/`mulLatency 9→8`/旧 `blockModel (1,5,2)`/删 §6.3 S15 行四路断言红，均 `cp`+md5 还原回绿。
**修改文件**：`hdl/chipyard/patches/generators/dadao-wuqing/src/main/scala/wuqing/WuqingParams.scala.patch`；`docs/core-wuqing-microarch.md`；`hdl/chipyard/changelog.md`；本任务书。
**验收结果**：交付源私有树重建 rc=0；参数初值=elaboration 打印=文档：`cfxLatency=12`/`ldLatency=10`/`blockModel=(1,6,2)`/`redirectPenalty=12`，MDU/FP 单元内部延迟 `9/67/32,61/13` 不变（实测=参数+偏置 +4/+4/+2/+2）；`sdd/` 零改动、不升版本号；变更集恰 4 文件、未提交（HEAD 仍 `8a94f502e`）/未 push；完成区无运行期路径。
**新发现/坑**：① `WuqingParams` 的 `cfxLatency/ldLatency/blockModel/redirectPenalty` 只用于参数 dump/标定面（RTL 未用），改初值不改变 SV/拍数；② `cfx2rd` gap 中位 12 受单 `addr` 端口仲裁、在途写 stall 与测试上下文构成（first_write min 4/中位 11），生产 Tiny 无异步源；③ 新 MEM 迭代器每 beat 增加 `itReq` 拍，S18 修正为 `1×N+6×beats+2`（`ldm` 另加 2 拍结果 push 偏置，窄元素按 8 B beat 打包）；④ 私有树重建须先软链共享 `.conda-env/.ivy2/.sbt`，否则 sbt boot 损坏 rc=2；建议沉淀新结构 S 表与偏置口径。
**遗留问题**：无未完成项。本件按口径只用生产 `WuqingTinyTraceConfig` 重标，未重建 `WuqingTinyAsyncConfig`（异步测试剖面 `asyncIntrProfile` 默认 false，拍数不回写生产参数；其既有异步证据由前序任务保留）；非阻断 finding F1/F2（运行期 `relabel.py`：F1 滤 `exc=1` 样本、F2 删空转循环，reviewer 已验不影响任何交付/门控数值）交后续重标类任务处理，不在本件改交付。

## 审阅记录

#### 第 1 轮 engineer 自审
审查 `WuqingParams.scala.patch`、`docs/core-wuqing-microarch.md`、`hdl/chipyard/changelog.md`、证据脚本（`relabel.py`/`doc_checks.py`/`gewu_hold_check.py`/`run.sh`）与任务书后的 finding 与处置：

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 §1.3/§5.4/§7 初稿把 `jump` 写成与 `call` 同为 13，实测 275 trace 合并 `jump` 中位为 14（n=5381） | ✅已修 | 文档与 changelog 改为 `jump` 14、`call` 13、`ret` 14.5，与 relabel 输出一致 | relabel `MEASURE S5` 输出与文档/§7 行逐项一致 |
| F2 §6.3 初稿仍留 W9/历史条的「待重标」，且 §1.3/§6.3 文档值与 live 实测未对齐 | ✅已修 | 改写 §1.3/§6.3/§7/§7.1/§7.2/§9/附录 C/D/E；新增 §6.3 实测表与 275 总计数，历史仅留 §6.4 | `relabel.py` rc=0（0 check failed）；`doc_checks.py` PASS（无待重标/无旧模型/历史保留） |
| F3 `relabel.py` 首版解析 §6.3 表时会被 §7 表覆盖、S18 打印元组格式化报错；注入段未打印失败 `CHECK rc=1` 行 | ✅已修 | 解析限定 §6.3 区间；修 S18 打印；run.sh 注入段改抓 `^CHECK .*rc=1` | `run.sh` 默认 29/0、`--inject` 22/0 并打印红项期望/实际/rc |
| F4 S7 实测口径初稿写「单结果依赖对」但 dataflow 统计覆盖全部相邻依赖前推对 | ✅已修 | 文档/§7/relabel 注释统一为「相邻依赖对（早于产者写口排空的前推路径）」 | relabel S7 live min gap=1；doc_checks PASS |
| F5 证据目录快照/构建：私有树缺共享 `.conda-env/.ivy2/.sbt` 导致 sbt rc=2；fresh SV 与证据 SV 需独立重建对账 | ✅已修 | 补齐私有树共享软链；`run.sh` 删 generated-src 重建后逐 md5 对账 351/351 并实跑新 sim | input-binding 8 项 PASS；`sv-compare(main): fresh=351 evidence=351 mismatch=0` |

自审判决：全部 finding 已修，无未修项；任务状态 `待验收`。

#### 第 1 轮 reviewer 验收
**重跑（均在仓库根执行运行期证据目录内的 `run.sh`，输出/退出码为 reviewer 现场取得）**
- 默认段：`rc=0`、`=== summary: pass=29 fail=0 ===`；含 `patch-source-match: checked=64 bad=0`、`sv-compare(main): fresh=351 evidence=351 mismatch=0`、9 项 `trace-id=0`、`compare_signatures: 275 images, 0 failing`、`trace_report: 40 cases, 0 failing`、`relabel: 0 check(s) failed`、定向 gewu `redirects=33/30 pulses=33/30 pulse hold=2`、changelog/index-blobs/knowledge-refs/manifests/patch-tree(`13 patch set(s), 547 patches OK`)/source-state(`chipyard: OK … clean=True … content=OK`) 与 3 条范围断言全 PASS。
- `run.sh --inject`：`rc=0`、`pass=22 fail=0`；四路红项真实行：`source.cfxLatency expected=3 actual=12 rc=1`、`source.mulLatency expected=8 actual=9 rc=1`、`source.blockModel expected=(1, 5, 2) actual=(1, 6, 2) rc=1`、删 S15 行 `doc §6.3 relabel rows present actual=['S15'] rc=1`；各路 `cp` 还原后 md5 与注入前一致并回绿。
- **reviewer 独立注入（自选，不走 engineer 四路）**：改 §6.3 `S12` 实测 `10→11` ⇒ `relabel.py rc=1`（`CHECK S12 measured == live ld median expected=10 actual=11 rc=1`）；`cp` 还原后 md5 与注入前一致、`relabel: 0 check(s) failed rc=0`。
- 主工作树执行同脚本 ⇒ `run.sh: refusing to run in the main worktree`、`rc=2`（仓库根判据成立）。

**输入绑定 / 数值抽核（reviewer 独立）**：交付补丁重建成源码与私有树源、证据源三者逐字节同；elab `WuqingCore: params` = 源码默认值 = §1.3（`cfxLatency=12`/`ldLatency=10`/`blockModel=1/6/2`/`redirectPenalty=12`，`mul 9`/`div 67`/`fp 32,61`/`fma 13` 未变，`asyncIntrProfile=false`）；`MEASURE` 现场派生与 §6.3 逐项相符（S5 `br`65707/`jump`5381/`call`21/`ret`20 ⇒ 12/14/13/14.5、`trap`20(n=847)/`escape`25(n=1228)、S6 `n(delta=1)=40025`、S7 `n(gap=1)=16037`、S12 n=46593 min9 中位10、S14 15/23/39/71、S17 gap 中位12 first_write 4/11/11、S18 fit=(1,6,2) stm0 ldm+2 最大比1.10）；逐镜像周期独立求和 = 3501073/537623 = 文档；golden 与前序任务 wuming RTL 签名逐字节同（独立 oracle）；`WuqingParams` 四项仅出现在参数 dump/`require`，不进 RTL 判据 ⇒ 不改行为、单元内部延迟不变。

**约束核验**：变更集恰 4 文件（`BASE=HEAD=8a94f502e`，`$BASE..HEAD` 空）、`sdd/` 0 改、未提交/未 push；完成区 7 行、无运行期路径、状态=`待验收`；docs/任务书无任务号（`check_task_number_refs rc=0`）、无 `.work`/绝对路径；`--source-state base+1`、`check-patch-tree 0 problem` 均在我方重跑中复现。

**finding（均非阻断，不改本件交付）**：F1 `relabel.py` 的块传送占用样本未滤 `exc=1` 提交（129/703 样本、46/147 组），使 `ldm.st` 最大 N 比出现 0.119 单样本；reviewer 按 `exc==0` 过滤重算 ⇒ fit 仍 `(1,6,2)`、stm 残差 0、ldm 残差 +2、其余 18 族最大比逐项相同，**不影响任何交付/门控数值**，建议后续滤样本并重出该行。F2 `relabel.py` 第 385–387 行空转循环属孤儿代码，建议删除。

**判决：Accepted**（快检查全量自跑；长跑证据按「输入绑定 + 自选重跑 + 独立注入」核过，全量复跑交 `longrace`）

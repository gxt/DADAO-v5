# m21-chipyard-053: wuqing WB 提交边界 / wbq 写口缓冲 / MDU 统一写回

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`m21-chipyard-049`（规格 T1）、`051`（主干 T3）、`052`（MEM 拆分 T4）；同组件串行
**可并行分片**：否（`WuqingWriteback`/`WuqingWbQueue`/`WuqingMdu`/`WuqingCore`）
**预估**：16–24 h
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**执行环境**：本地（私有 chipyard 树）

## 背景与口径

用户 2026-12-14 裁定 2A/4A/5A：

- **2A**：保留 wbq（`rrrr`/`ldm`/块复制多目的必然），wbq 只作 **WB 写口缓冲**，不作为提交点；唯一提交/退休点在 WB；前推三档覆盖单结果指令，多目的/MDU 经 WB 写口排空/WB→ID 前推，其余由 scoreboard 挡；不变量：写序=程序序、精确重定向只按 `seq` 杀年轻（老写不丢）、`rf0`/lane 读改写合并、RA 块写与 RAS 提交显式 stall、每拍每 bank 一写。
- **4A**：MDU 完成 → 统一写回队列（wbq/WB 仲裁），WB 写口只从队列取；MDU 指令的架构退休/FCSR sticky 统一在 WB commit（不得完成即架构写/发射即退休）；单元延迟结构不变。
- **5A**：RAS 保持 DADAO 架构状态（ID 读、EX 判定、WB 提交更新），读改写与提交顺序显式。
- 保留 041/042/048 已落地的 RegFile/RAS 写口与 tag 丢弃机制，但把 `pushYoung`/`rasConflict` 等隐式兜底改成显式接口；拍数按实测重标。

## 052/051 接口约束（必须保持；来自 051/052 验收）

1. `io.in.ready = state===IDLE && !mem2wbValid && !io.hold` 的「WB 空才接受」不可破（三档前推 `memValid`/`wbStageValid` 分层依赖）。
2. `curValid/curDstInfo` 覆盖全部在途子状态（`SINGLE/ITER/(PUSH && pushAfter != IDLE)`）；本件若让 `PUSH` 回流其他子状态，须同步扩 `curValid` 并更新 `struct_check` 的 `memory-cur-valid`；`mcOlderBusy := ex2memValid || mem2wbValid || curValid` 保持。
3. `ctrlRedirectValid` 保持接受拍/`ret MemRAS` 响应拍组合脉冲且被 `wbRedirect` 屏蔽。
4. Gewu 单口 `cfxAddrEn`/`cfxWEn`/`excp*`/`escape*` 仲裁时序本件不动（架构写迁 WB 归 054）。
5. `struct_check` 四条 `memory-*` 断言与 `WuqingMemory` 三子块边界断言继续成立/同步更新。
6. **输入绑定**：改 `WuqingMemory`/`WuqingCore`/`WuqingWriteback` 后必须从交付源重建 SoC sim 并同步证据生成 SV/elaboration 日志；`run.sh` 必须做**私有树新构建 SV vs 证据 SV 逐 md5 对账**（右端不得是证据快照自身，禁同源自比）与新建 sim 实跑全部证据。
7. 允许 `WuqingPipeHarness` 维持保编译（历史 bench 未接新链，已在 051 遗留登记），但 SoC 证据须完整。

## 目标

1. WB 为唯一提交/退休点（指令顺序提交：ip/异常/中断边界/RAS/写口）；wbq 明确为写口缓冲，`mem2wb` 提交与 wbq 排空关系写清。
2. 多目的与 MDU 写：所有架构写只经 WB/wbq 写口；按 `seq` tag 的 kill/drop 显式接口；RA 写与 RAS 操作显式 stall；lane/`rf0` 读改写在同一写口合并；每拍每 bank 最多 1 写。
3. MDU 统一写回：单元完成入队，WB 按程序序提交（退休/FCSR/fflags/异常抑制）；`mul/div/fp/fpSlow/FMA` 语义与单元延迟结构不变；年轻 kill/老指令完成语义。
4. scoreboard 置位/清位与 WB 写口一致；多目的全部目的受忙位保护，tag 防误清。

## 验收

1. 275/275 签名 + 40/40 trace 零差；专项：多目的写回、背靠背同目的、`ldm`/块复制/`rrrr` 排空中来 redirect/trap、`rf0`/lane/`set.w`、RAS 连续移动、MDU 五类单元与 ordinary 混排、FCSR sticky、年轻 MDU 被 kill、老 MDU 完成后退休、trap 句柄立即读老目的。
2. 结构不变量（RTL assert/监视器，每次仿真开）：wbq FIFO 顺序、忙位只由属主清、无早清、redirect 只杀 young、写口 bank 唯一、每拍不丢老写；注入（跳 tag 比较、redirect flush 老项、早清忙位、完成即写 FCSR、MDU 绕过 WB 旁路）逐条必须红；`cp`+md5 还原回绿。
3. 周期：逐镜像拍数记录（T7 重标）；功能零差硬判据。
4. 门控：私有树 `check-patch-tree` 0 problem、`--source-state` base+1 clean、changelog/index-blobs/knowledge/manifests rc=0；不改 `sdd/`；不提交/不 push。
5. 完成区 ≤30、无运行期路径；`**状态**` 改 `待验收`；第 1 轮自审。

## 约束

- 只改 chipyard wuqing 补丁 + `docs/core-wuqing-microarch.md`（回填）+ `changelog.md` + 任务书；不改 Gewu；不复制 Rocket 代码。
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

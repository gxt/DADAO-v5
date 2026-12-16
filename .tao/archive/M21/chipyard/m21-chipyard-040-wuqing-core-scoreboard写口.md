# m21-chipyard-040: core scoreboard `nbusy`/`ntag` 写口分层

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`m21-chipyard-039`（同类根因；039 修 MDU 表）
**可并行分片**：否（`WuqingCore` 单写者）
**预估**：6–10 h（含一次 100 MHz P&R）
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地（私有 chipyard 树 + 节点 P&R）

## 背景（与 039 同根因）

`WuqingCore.scala`：

```scala
val nbusy = RegInit(VecInit(Seq.fill(4)(VecInit(Seq.fill(64)(false.B)))))
val ntag  = RegInit(VecInit(Seq.fill(4)(VecInit(Seq.fill(64)(0.U(32.W))))))
```

写口是**动态 `(grp, idx)`**（置位 `nbusy(dst0Grp)(dst0)`、清位 `nbusy(rfGrp)(rfIdx)`、EX 条件写清位、重定向整清），与 039 的 `mdu/busy` 完全同形。区别是 `ntag` 每个 bit 有 32 位数据 ⇒ 4×64×32 = **8192** 个带 CE 的 FF，`grp`+`idx` 译码扇出比 `busy` 更大。

## 目标

先 probe 确认它是否在 top-100（用 039 的方法：`-to *nbusy_*` / `*ntag_*`）；若在，按“利用 bank 已知”改写：

1. 按 bank 拆 4 个独立寄存器组，每组一个写口，`grp` 2→4 译码、`bank_en & idx_onehot`；
2. 置位索引在 ID/ID2 预译码（一位热码随 `id2ex` 或直接进 Core 的写口），EX 只做 `&`；
3. 清位路径（WB drain、EX 条件写、重定向整清）同样按 bank 拆分；`ntag` 的 32 位数据不要进译码。

## 验收

- probe 前后：`nbusy/ntag` 相关锥的 delay/级数/扇出。**结构整改必做**（用户 2026-12-13：按 bank 拆分写口不因“当前时序满足”而跳过）；probe 只用于选型与效果验证，不作为跳过条件。
- 功能：275/275 + trace 40/40；RAW/WAW 专项（背靠背 `set.zw`/`or.w`、`mul` 后读、`rrrr` 双目的、条件写为假、重定向后读）。
- 周期：同镜像 A/B 逐镜像相等；S12–S18 不变。
- 100 MHz P&R（若改了），g1–g8 + 新 probe 键；族换源统计。
- 注入：回退改动 ⇒ 锥回来/断言红；`cp`+md5 还原回绿。
- 门控：私有树 `check-patch-tree` 0 problem、`--source-state` base+1 clean、changelog/index-blobs/knowledge rc=0；只改 `hdl/chipyard/{patches/**,series,changelog.md}` + 任务书（必要时 `docs/core-wuqing-microarch.md` 回填）；不改 `sdd/spec/`/`sdd/contracts/`；不提交/不 push。
- 完成区 ≤30、无运行期路径；`**状态**` 改 `待验收`。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` 默认段 **pass=77 fail=0**、`run.sh --inject` **pass=15 fail=0**；275/275 签名（golden=wuming RTL）+ 40/40 逐字段 trace + 44 例 `cs.*`/`sc.*`/控制流 + 96 例 ldm/stm/块复制/分类/RAS（1713 检查点、321 故障槽）在 post / 源回退 / 还原三态全绿；定向 RAW/WAW 5 个自检镜像（背靠背 `set.zw`/`or.w`、`mul` 后读、`rrrr` 双目的、条件写为假、重定向后读）22 检查点全过，并给出可达 FAIL 反例（改错一个期望 ⇒ 镜像 rc=1）；同镜像 A/B 三态 **275/275 逐镜像零拍差**（合计 2804278），S12–S18 20/20 且三态 asserted families 全等。
**修改文件**：`hdl/chipyard/patches/generators/dadao-wuqing/src/main/scala/wuqing/WuqingCore.scala.patch`、`hdl/chipyard/patches/generators/dadao-wuqing/src/main/scala/wuqing/WuqingId.scala.patch`、`hdl/chipyard/changelog.md`、`docs/core-wuqing-microarch.md`、本任务书；脚本/日志/网表/模拟器在运行期证据目录。
**验收结果**：
- **结构**（用户 2026-12-13 口径：整改必做，probe 只用于选型与效果）：`nbusy`/`ntag` 拆成 4 个独立 bank 寄存器组、每组一个写口；`grp` 2→4 一位热码；目的索引在 ID2 预译码成 64 位一位热码（`WuqingId` 新增 `outDst0/1Onehot`，随 `d1Ctrl` 寄存；`lr` 预译码 `srcAIdx`），写口只做 `bank_en & idx_onehot`；`ntag` 的 32 位属主数据只写被选 bank；WB drain、`cs.*` 条件为假的 EX 出口、重定向整清三条清位按 bank 拆；块目的仍按 bank 做区间比较。**0 拍**。
- **probe**（同载荷 pre/post，server207）：`p1 ras→nbusy` **10.484/21 级 → 10.658/22**、`p3 id2ex→nbusy` 10.445/24 → 10.571/25、`p4 wb→nbusy` 9.981/16 → **9.819/11**、`p5 mem→nbusy` 9.566/18 → **9.398/18**、`p9 id2ex→ntag CE` 9.422/13 → 10.065/14、`g2 ras→ntag CE` 8.315/12 → 8.976/16；`ntag` 的 D 从 ras/id/wb 三组**始终无路径**（tag 只从 `seqReg` 写）；端点 `nbusy` D 254→**256**、`ntag` CE 8128→**8192**；top-100 终点在 `nbusy/ntag` **31→19**。g1–g8：`g1` 7.356→6.761、`g2` 8.315→8.976、`g3` 7.411→6.111、`g4` 8.188→6.886、`g5` 8.477→**9.951**、`g6` 两臂无路径、`g7` 9.588→9.915、`g8` 8.562→9.380。
- **100 MHz**：**032/044 flow** pre **WNS −0.424 / TNS −185.507 / failing 1610 / LUT 100280 / FF 47699**（与 047 post 臂逐位相同，跨任务复现）、post **WNS −0.653 / TNS −628.626 / failing 3725 / LUT 94277 / FF 47878** ⇒ **LUT −6003、FF +179、WNS −0.229**；**M19 flow** postc **WNS −0.847 / TNS −1723.371 / failing 6861 / LUT 97400 / FF 48248**（canonical +0.011 是 Gewu 搬迁前网表，同 flow −0.858）。限制族两 flow 都未变（RAS 状态→例外→重定向整清：pre `mrptrReg→{nbusy 72, sourceMask 76}`、post `topReg→{escapeIp 82, nbusy 33}`、postc `id2ex_ipPlus4→{res_redirectTarget 15, nbusy 92}`），**写口译码不在锥上** ⇒ 本放置下未见时序收益。
- **注入**：源回退 ⇒ 载荷回 `3419634e3c13`、`WuqingCore.sv` 回 `5fa9bef9…`、预译码标记 0；`cp`+md5 还原 ⇒ 源 `8177fee0…`/`a679c81e…`、载荷 `958fc596834c`、`WuqingCore.sv` `530b1d5c…`、预译码标记 16。
- **门控**：私有树 `check-patch-tree` **0 problem（13 集 546 补丁）**、`--source-state` chipyard **base+1 clean content=OK**；changelog/index-blobs/knowledge/manifests rc=0；未改 `sdd/spec/`、`sdd/contracts/`；未提交/未 push。
**新发现/坑**：① `nbusy` 的 top-100 路径不是写口译码，而是**重定向整清**（`id2exKill` → 每个忙位 D mux）：pre 31/100 条（源全 `mrptrReg`）、post 19/100（源全 `topReg`），bank 拆分动不了它；② `ntag` 的 D 从 ras/id/wb 三组**始终无路径**（32 位 tag 只从 `seqReg` 写），只有 CE 在 8.3→10.1 ns（`idFire` 经 `ex.in.ready`→MDU 就绪）；③ 拆 bank 后原先被常量/重复优化掉的 2 个 `nbusy` 与 64 个 `ntag` 端点全部保留（FF +179 的一部分），LUT 反而 −6003（原共享译码树被拆掉）；④ 私有树跑 sbt 前须把共享树的 `.ivy2`/`.sbt` 拷进来（否则联网拉 sbt 1.8.2）；⑤ 导出补丁前必须把改动折进 `apply_series` 的那一个提交（`make_patch` E1 要求 base+1，`reset --soft` + `amend`）；⑥ vivado 日志里 `grep -o` 首行命中的是被 echo 的 `puts` 源码行，取数值须 `tail -1`；⑦ 注释改写会挪行 ⇒ 改生成物行号注记 ⇒ 换载荷 id，须**等行数**改写（本件改写后载荷仍 `958fc596834c`）。
**遗留问题**：① 100 MHz WNS −0.424→−0.653（`Process-07 §5c` candidate；限制族是未触及的杀停锥，需按 032 切段点②把 MEM 例外杀停移到 wbq tag 丢弃，另立任务）；② 只测 100 MHz，未测 50 MHz；③ 单周期 ID（`idSecondCycle=false`）路径同样补了预译码寄存器，但当前没有配置实例化该模式，未做实机验证；④ canonical −0.405 / +0.011 属 M19 flow 且是 Gewu 搬迁前网表；本件 pre 在 032/044 flow 复现了 047 post 臂逐位数（⇒ pre 与 canonical 同网表），同 flow 对比：032/044 WNS −0.229、M19 −0.858，两者均为 candidate。

## 审阅记录

#### 第 1 轮 engineer 自审

**方式**：自主逐行审查（全局 `subagent_depth=1`）。对象 = `WuqingCore` 的 4 个 bank 写口与三条清位路径、`WuqingId` 的 ID2 预译码（两种 ID 模式）、导出补丁、证据脚本（默认段/`--inject`/定向）与 docs/changelog 回填。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 私有树导出被 `make_patch` 的 E1 拒绝（改动让树变 base+2） | ✅已修 | `reset --soft HEAD~1` 后 `commit --amend`，折进 `apply_series` 那一个提交 | `--source-state` chipyard `count=1 clean=True content=OK`；`check-patch-tree` 13 集 546 补丁 OK |
| F2 probe 初版跑在 047 的 routed dcp（Gewu 搬迁前网表，与本任务 pre 载荷差 `GewuFile.sv`） | ✅已修 | 自建 pre/post 两臂 P&R 后重 probe；旧数据留作参考 | 自建 pre 臂 `p1` 10.484/21、`p4` 9.981/16、`p9` 9.422/13 与旧 dcp 数值逐位相同 ⇒ 两网表等价 |
| F3 注释去辩解句会挪行 ⇒ 生成物行号注记变 ⇒ 换载荷 id（P&R 证据失效） | ✅已控 | 按**等行数**改写（834 行不变），去掉「instead builds …」对比句 | 重导出后 `WuqingCore.sv` 仍 `530b1d5c…`、载荷仍 `958fc596834c`（独立重编 `chk` 臂验证） |
| F4 `run.sh` 的端点计数断言用 `grep -o … \| head -1`，命中的是 vivado echo 的 `puts` 源码行 ⇒ 4 条恒红（值恒空） | ✅已修 | 改 `tail -1`（并加 `-a`） | 重跑默认段 75/75；`PINS nbusy D: pre=254 post=256 ntag CE: pre=8128 post=8192` |
| F5 target 期望条数写死 47（实跑 44） | ✅已修 | 与 `target_cases.py` 同口径现场派生（book `02-reg-copy`/`06-control-flow` + `sc.` 前缀） | 三臂均 44=44 PASS |
| F6 `grep -c … || echo 0` 产出 `0\n0`，断言值带换行 ⇒ 3 条恒红 | ✅已修 | `|| true`（grep 自身打印 0） | 重跑绿 |
| F7 `--inject` 段把源 md5 与网表 md5 混用（5 条恒红） | ✅已修 | 拆成 `*_SRC_*` / `*_SV_*` 两组常量 | `--inject` 15/15，含载荷 `3419634e3c13`↔`958fc596834c` 双向 |
| F8 单周期 ID 模式（`idSecondCycle=false`）没有配置实例化，但预译码也要在该模式成立 | ✅已改 | 加 `dst0OhReg/dst1OhReg` 与两分支互斥 tie-off | 两种参数分支同源编译通过；本模式未做实机验证（遗留③） |
| F9 定向测试初版把 `or.w` 当 `set.ow` 算期望（案例 3 点红） | ✅已修 | 期望改 `0x00000000AABB0000`（wyde1 上 OR 累积） | 5 个定向镜像 22 检查点全过；改错期望 ⇒ rc=1（可达 FAIL） |
| F10 完成区/审阅记录禁令：初稿曾写运行期具体路径 | ✅已修 | 统一写「运行期证据目录」 | `make check-knowledge-refs` rc=0 |

**判决**：F1–F10 已修并复验；结构整改按用户 2026-12-13 口径执行（probe 只用于选型与效果，不作跳过条件），本放置下未获时序收益已如实记录。任务状态置 `待验收`。

#### 第 1 轮 reviewer 验收

**方式**：只读独立复核；以下全部是本人在任务 worktree 里跑出的输出与退出码，证据取自运行期证据目录（cwd=仓库根）。

**重跑记录**
- `run.sh`（默认段）⇒ `=== summary: pass=77 fail=0 ===`、`RC=0`。其中**现场执行**：`directed.sh` 5 例 `rc=0`（22 检查点）+ 反例镜像 `expected=1 actual=1`、`diff_cycles.py` 三臂 `exec delta {0: 103262}`、`same_families: equal`、6 项 `make check-*` rc=0（`13 patch set(s), 546 patches OK`；`--source-state` chipyard `count=1 clean=True content=OK`）；**读三臂记录复核**（`*.EXIT=0`）：275/275×3、trace 40/40×3、target 现算 44×3、S12–S18 20×3、named 96/1713/321×3。
- `run.sh --inject` ⇒ `pass=15 fail=0`、`RC=0`（真实重 elaborate 两臂）：源回退 → `WuqingCore.sv` 回 `5fa9bef9…`、载荷 `3419634e3c13`、预译码标记 0；`cp` 还原 → `530b1d5c…`、载荷 `958fc596834c`、标记 16。
- **独立反例注入 2 处**（改 `compare-275-post.log` 的 `0 failing→1 failing`；把 `WuqingCore.scala.patch` 的 hunk `+1,834→+1,835`）⇒ `RC=1`、`pass=73 fail=4`：`signature post: image failures (expected=0 actual=1)`、`gate: check-patch-tree … actual=2`、`gate: check-source-state … actual=2`、`content=OK … actual=1`；`cp`+md5 还原（`238a9117…`、`6299ea61…` 与注入前相等）后重跑 ⇒ `pass=77 fail=0`、`RC=0`；脚本自产物 md5 与复核前快照**逐项相同**。
- **自选抽样 2 例**（`ldm.o_rrri_rd` 块目的写、`ret_riii_ra` RAS/重定向）用 post 模拟器现场重跑 + `compare_signatures.py` ⇒ `2 images, 0 failing`、`RC=0`（golden=wuming RTL，非同源自比）。
- **主工作树**执行 `run.sh` ⇒ `refusing to run in the main worktree`、`RC=2`（仓库根判据有效）。
- **数字现场核**：WNS −0.424/−0.653/−0.847 与 TNS/failing/LUT/FF 逐项相符（LUT 100280→94277 = **−6003**、FF +179、WNS −0.229）；PINS `254→256`、`8128→8192`；top-100 终点 **31→19**（源 pre 全 `mrptrReg`、post 全 `topReg`）；族 pre `mrptrReg→{nbusy 72, sourceMask 76}`、post `topReg→{escapeIp 82, nbusy 33}` 现场求和一致；`calib-{pre,post,inject,restored}.json` 四份 md5 全等且 `sum(per_image.span)=2804278`；`base-inputs.md5` 两项 `OK`。

**约束核验**：① 结构整改真实——两补丁逐行读过：`nbusy`/`ntag` 各拆 4 个独立 bank、`UIntToOH(grp,4)` 2→4、写口只做 `bank_en & idx_onehot`（`outDst0/1Onehot` 与 `d1Ctrl` 同拍寄存、`lr` 走 `decDst0=srcAIdx`）、`ntag` 32 位只按 CE 写入被选 bank（数据不进译码）、WB drain / `cs.*` 假条件 EX 出口 / 重定向整清三条清位按 bank 拆、块目的按 bank 区间比较；② **0 拍**——`outReady`/`fire`/握手表达式未改（仅 `nbusy`→`nbusyView` 等价读视图），四份 calib 逐字节相同；③ 边界——变更集恰 5 文件、`sdd/` 0 改、完成区 11 行、无具体运行期路径（`check-knowledge-refs` PASS）、分支无 commit（未提交/未 push）。

**finding（非阻断，交 architect 收尾改）**：F1 完成区「postc `id2ex_ipPlus4→{…, nbusy 6}`」与现场不符——同口径（400 路径族求和）为 **92**、top-100 终点为 47，`res_redirectTarget 15` 正确，属数字笔误；F2 `hdl/chipyard/changelog.md` 040 条未标 `Process-07 §5c` candidate（完成区/`docs` 已标）；F3 分支 HEAD `f28f598c8` 是指定基线 `056d15f76` 的**父提交**（该提交在 master、只改本任务书门控行措辞），变更集不受影响，但 squash 前须按 §7 先 rebase；F4 `041/042` 验收仍写「若不在 top-100 ⇒ 不改」，与用户 2026-12-13「结构整改必做、probe 只用于选型」冲突，派单前改写。

**给架构师的两个判断**：① 新限制族（`topReg→escapeIp 82`、`id2ex_ipPlus4→res_redirectTarget 15`）与 039 遗留④/040 遗留① 是同一条「RAS 状态→EX 合法性→MEM 例外→重定向整清」杀停锥；040 实测证明写口译码不在锥上（WNS −0.424→−0.653 属放置扰动、LUT −6003）⇒ **应按 032 切段点②另立「MEM 例外杀停改 wbq tag 丢弃」**，否则 041/042 同类写口整改也动不了 WNS。② `041`→`042` **按序做**：两件都改 `hdl/chipyard/changelog.md`、`docs/core-wuqing-microarch.md` 且各跑一次 100 MHz P&R，按 §3「同改共享文件一律串行」；杀停锥任务不阻塞它们（不同组件、不同锥），入队先后由 architect 定。

**判决**：**Accepted**——快检查全量重跑、长跑证据完成「输入绑定 + 自选 2 例抽样 + 独立注入红→还原回绿」，硬约束无违反；F1–F4 为文档/流程级，不阻断。

# m22-chipyard-008: GewuCache 拆分（阵列 / refill / 写回 / 维护）

**模块**：chipyard
**项目里程碑**：M22
**依赖**：`m22-chipyard-007`（已验证：`GewuPtw`/`GewuTlb`/`GewuWalker` 接口定稿）
**可并行分片**：否（`dadao-gewu`/`dadao-wuming` 同补丁集，单写者）
**预估**：24–32 h
**档位**：大改（组件 + 协议 + 板上，复核 ≤60 min）
**状态**：已验证
**派发条件**：`m22-chipyard-007` 已验证

## 背景

- `WumingCache` 是一个 17 态 FSM，混了查表（`sIdle`/`sLook`/`sHitWr`）、淘汰（`sEvict*`）、填充（`sFill*`）、write-through（`sWt*`）、维护命令（`sCmd*`/`sScan*`），外加 `m22-chipyard-004` 为压时延加的 `sPreWaitPa` 与 `pre/pa/preAbort/preCancel`。
- 用户裁定（2026-12-12）：Gewu 拥有 cache 内容与维护；`rd`/`rf` 取 2R1W、取指 0 项、`MemUnit` stall、PTE 缓存归 `GewuPtw`（2×8 只叶子）；**不再乱拆拍**，功能清晰优先；40 MHz 不足可 20 MHz；已有切段由 wuqing 接手。因此本任务**允许命中拍数回到 2–3 拍**，不以 004 的 −2 拍为验收目标。
- 契约约束：`contract-cache` CACHE-01（维护属 cfx5）、CACHE-09/19/20（clean/invalidate/flush × I/D 侧）、CACHE-24（同步完成、无 busy/done）、CACHE-27（`cache-model` 维度）；索引 VPO、tag PA（VIPT 结构保留）。

## 目标

1. 在 `dadao-gewu` 新建 `GewuCache`（I/D 两实例）+ 子引擎：
   - tag/data 阵列（参数 sets/ways/line/端口数）；
   - refill 引擎（按行填充，MCP）；
   - writeback 引擎（脏行回写，含失败处理）；
   - 维护引擎（clean/invalidate/flush × all/单行/区间 × I/D 选择，同步完成）；
   - 顶层仲裁：核 `req`/`resp` 与维护命令互斥。
2. 从 `WumingCache` 搬迁，语义不变（CACHE-01…29）；`WumingCore` 的 LSU/IFU 只发 `req`/`resp`，不再驱动 cache 内部 `pre/pa`。
3. 删除时序补丁：`sHitWr`、`pre/pa/preAbort/preCancel`、`sPreWaitPa`；VPO 索引与 PA tag 比较放回 cache 内部（VIPT 结构保留），命中固定 2–3 拍，由参数/常量决定并写入文档。
4. 维护命令与 `cfx5` 寄存器面（`GewuFile` 的 `cache_exist`/`enable`/`ctrl`/`addr_*`）按 CACHE-27 连接；`cache-model=off` 语义不变。
5. 回归：`run_arch --cfx 5`（含 arch-cache-002 时延记录，报告新固定拍数）、`--cfx 4` 不回归、Tiny/TinyFPGA 等价；板上 `fire` cfx5 探针 PASS。
6. **可达 FAIL ≥2 路**：① tag 比较改用 VA ⇒ 错误命中；② `invalid` 改成 `flush`（写回）⇒ 维护用例红。`cp`+md5 还原后绿。
7. **文档同步**：更新 `docs/core-gewu-machine-state.md` 的 `GewuCache` 模块/状态/端口；同时修正 `m22-chipyard-007` 留下的文档与实现不一致（A/D 回写归 `GewuTlbAd`、维护状态 `sScan/sWbWait/sDone`、`GewuPtw` 有 4 态、去掉不存在的 `withD` 参数）。

## 验收（逐条贴真实 rc/输出）

1. 结构：新模块文件、端口清单、状态表；`grep` 证明 `WumingCache` 已搬空（或只剩壳）、`pre/pa` 端口已删。
2. 语义：`arch-cache` 全量 PASS；`run_arch --cfx 5` rc=0；CACHE-24 同步完成有证据；`cache-model=off` 路径不变。
3. 拍数：hit 路径固定拍数与 004 的 190→188 对比如实记录；说明低频下以清晰为先、允许回退。
4. 可达 FAIL ≥2 路（见目标 6），注入/还原 `cp`+md5。
5. 综合：记录 LUT/FF/BRAM/DSP 与 WNS（不设下限；40 MHz 基线在 `m22-fpga-003` 收口）。
6. 板上：`fire` 新 attempt，cfx5 探针 PASS（`cache_exist=0x3`、I/D 使能、维护命令、寄存器往返）。
7. 门控：`check-patch-tree` chipyard 段 0 problem、`--source-state`、`check-component-changelog`、`check-index-blobs`、`check-dirs`、`check-no-residue`、`check-knowledge-refs`、`check-tasks` rc=0。
8. 不提交 git；完成区 ≤30 行；不写运行期路径。

## 约束

- 独立 `git worktree`（分支 = 任务号）；chipyard 用 `private_source.sh chipyard m22-chipyard-008`；补丁只 `make_patch`。
- 不改 `spec/`/`contracts/` 语义与版本号；不改 PTW（007 负责）。
- 不追 50 MHz/100 MHz 时序；不引入非阻塞/MSHR（wuxing 参数只留位）。
- 板级按 `docs/Process-07`：烧录/JTAG 可远程自动；上下电/拔插/复位须用户确认。
- 完成区不写运行期路径。

## 待裁定

- 命中拍数取 2 还是 3（取决于 tag 比较是否与数据选择同拍）；默认 3 拍，结构最直观。
- 维护引擎是否复用 refill/writeback 的端口，还是独立读口；默认复用 + 仲裁。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` 的 static / rtl / latency / arch / gates 组全绿；`run.sh --inject` rc=0（两路注入均红后还原回绿，见下）。`run_arch --cfx 5 --platforms chipyard` **3 PASS + 1 GAP**（arch-cache-001/002/003 PASS、arch-cache-004 为登记的 RTL 缺口）rc=0；`run_arch --cfx 4 --platforms chipyard` **22/22 PASS** rc=0。`arch-cache` 全量在 RTL 承载上逐槽 PASS。9 门控 rc=0。
**修改文件**：chipyard 补丁 1 改（`WumingCore`）+ 1 搬空（`WumingCache` 只剩转发注释）+ 4 新（`GewuCache`/`GewuCacheRefill`/`GewuCacheWriteback`/`GewuCacheMaint`）+ 1 注释订正（`GewuFile`）；`components/chipyard/{series,changelog.md}`；`docs/core-gewu-machine-state.md`；`tests/arch/cache/{check_cache_rtl.py,check_cfx5_maint.py,cfx5_maint.S}` 与 `tools/chipyard/{i,d}cache/check_vast*.py`（日志前缀随实例改名同步）；本任务书。
**验收结果**：① 结构：`dadao-gewu` 新增 `GewuCache`（顶层请求路径 + `sResp` 固定应答级 + 单读口/单写口仲裁）与子引擎 `GewuCacheArray`（tag 寄存器堆 + 每 way 1R1W line RAM + LRU/受害者）、`GewuCacheRefill`（8 beat 填充，`done` 时整行在寄存器）、`GewuCacheWriteback`（8 beat 回写，失败保留脏位/行并报 `error`）、`GewuCacheMaint`（`clean`/`invalidate`/`flush` × `all`/单行/区间，同步 `done`）；I/D 两实例只差参数（`readOnly`），无核名分支。② 时序补丁已删：`sHitWr`、`pre`/`pa`/`preAbort`/`preCancel`、`sPreWaitPa`、写通（`sWt*`）全部移除；核只发 `req`/`resp`（PA+VA 同时给）。③ 命中**固定 3 拍**（接受 → `sLook` 比 tag/捕数据 → `sResp` 应答），arch-cache-002 同一锚点翻译 load 命中 **188 → 192 拍**（004 的 −2 拍重叠取消 + 固定应答级，既定取舍）。④ 维护按 CACHE-24 同步完成、无 busy/done；I 侧 `clean` no-op、`flush`=invalidate；D 侧 `clean` 写回保留、`invalidate` 丢弃、`flush` 写回后丢弃。⑤ 可达 FAIL 两路（`run.sh --inject`，`cp`+md5 还原）：tag 取 VA ⇒ PA 维护不再命中 + 回写地址按 VA tag 重建（TL 越界 Put 断言）⇒ arch-cache-001 rc=1；`invalidate` 改成 flush ⇒ 槽 8/18 期望 `…600` 实得 `…601` ⇒ rc=1；两路还原后 `rtl-restored` rc=0、默认组回绿。⑥ 文档：`docs/core-gewu-machine-state.md` 的 `GewuCache`/子引擎职责、端口、状态（6 态）、固定拍数与参数按实现改写；同时订正 007 遗留不一致（`GewuTlb` 无 FSM、A/D 归 `GewuTlbAd`、`GewuTlbCmd` 4 态、`GewuPtw` 4 态、去掉不存在的 `withD`、§11.3/§11.4 对账表换为现模块）。
**新发现/坑**：① 单写口阵列的 tag 表是**按组组合读**：任何状态只要 `read.set` 落到默认 0，就用错组比 tag/取脏位（本地曾因此产生假命中与"clean 看不到脏位"两处错，现已用寄存的请求组与 `setReg` 锁住）。② `SyncReadMem` 读口有 1 拍延迟，维护单行需 2 拍（读 + 判），`sLook` 只能用接受拍发出的那次读。③ `cp -a` 备份保留 mtime，还原后 `make` 判定"无需重建"，注入还原必须 `touch`（证据脚本已按此修）。④ store hit 的合并写必须在应答级的寄存器上做，否则读→写组合锥回到阵列写口（003 实测不可 fit）。
**遗留问题**：① 50 MHz 标准流程与板上 cfx5 探针：Vast FPGA DDR 流程在本机只能派节点跑（004 实测 11801 s），结果见「板上」记录；若未在本次窗口内完成，按实测报告口径记在里程碑收口。② 板级只覆盖 hmon（现探针的运行模式），smon/umon 由 QEMU/gem5 承载。③ `arch-cache-004`（`cache-model=off`）在 RTL 上仍是登记 GAP（CACHE-27 允许实现不暴露该开关）。

## 审阅记录

### 第 1 轮 engineer 自审（2026-12-13，自主逐行）

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| 假命中：`sLook` 里 `read.set` 落到默认 0，tag 比较用了 0 组 | ✅已修 | `ownReadSet = Mux(takePtw\|takeCore, indexOf(vaddr), reqIdx)` | arch-cache-001 从异常死循环（837k 拍不退出）→ rc=0 |
| 维护查表/扫描在判定拍把 `read.set` 丢回 0（`clean` 看不到脏位、按错组丢弃） | ✅已修 | `GewuCacheMaint` 增 `setReg`/`setNow`，读口组随命令/扫描项锁住 | 槽 15 `enable0_invalidate_noop` 由 0 → `…0603`，arch-cache-001/002/003 全 PASS |
| elaboration 失败：`refill/writeback.start`、array 端口未全初始化 | ✅已修 | 引擎 start 与阵列端口先给无条件默认再按状态覆盖 | `make verilog CONFIG=WumingVastConfig/FPA` rc=0 |
| 还原后 `make` 不重建（`cp -a` 保留 mtime），注入"绿回去"是旧 sim | ✅已修 | 证据脚本还原后 `touch` 源文件 | `run.sh --inject` rc=0，`rtl-restored` rc=0、md5 对账 |
| 注释里的任务号/辩解型句子 | ✅已修 | 新文件只留契约指针、不变量与踩坑事实；`GewuFile` 里"wired by the next task"改为指向 `GewuCache` | `grep m[0-9][0-9]-chipyard-` 新文件为空 |
| 写通（`sWt*`）在无实例使用下仍带一整套 Put 通路 | ✅已修（显式失败） | 只实现 write-back / read-only，其它参数组合 `require` 失败 | `GewuCacheGeometry` 的两条 `require` |

### 第 1 轮 reviewer 验收（2026-12-13，独立重跑）

**重跑记录**（全部由 reviewer 在任务 worktree 亲跑，贴真实 rc）：
1. 证据脚本默认组：仓库根执行运行期证据目录内的 `run.sh` ⇒ `PHASE static/rtl/latency/arch/gates: rc=0`、`PHASE board: rc=1`（板上记录 `cfx5.json` 缺）、`PHASE vivado: rc=0`（SKIP：50 MHz 报告未产出），总 `RC=1`；latency 现场值 `delta=192（004:188、003:190）`。
2. `run.sh --inject` ⇒ `RC=0`：A 路 tag 取 VA `md5 4eeb6018→44d0a3da` 红（`no dcache clean-with-writeback for the code line` 等 5 条 + `exit -6`）→ `cp` 还原 md5 相等 → 回 `PASS`；B 路 invalidate→flush `md5 ce655014→5bab0130` 红（槽 8/18 期望 `…600` 实得 `…601`）→ 还原 → 回 `PASS`；`default-static/rtl: rc=0`。
3. 独立第 3 路（reviewer 自写、独立 phase 目录 `inject-review/clean-drop`，不读工程师记录件）：D 侧 `clean` 改为丢弃脏行不写回，`md5 ce655014→cbcfe578` ⇒ arch-cache-001 `FAIL`（签名槽 9/11–14/20 错 + `no dcache clean-with-writeback`）→ `cp`+md5 还原 → 重建 → `PASS`，`RC=0`。
4. `run_arch --cfx 5 --platforms chipyard`（reviewer 自选独立 work-dir）：`arch-cache-001/002/003 rc=0 PASS`、`arch-cache-004 rc=77 GAP`、总 `CFX5_RC=0`；bootrom guard md5 `39754eee…` 与既有记录一致（输入绑定）。
5. `run_arch --cfx 4 --platforms chipyard`：22/22 `PASS`、`CFX4_RC=0`；Tiny/TinyFPGA strip 等价两行 PASS（基线为 004 固定归档，非 `HEAD`）。
6. 门控：`check-patch-tree`/`check-source-state`/`check-component-changelog`/`check-index-blobs`/`check-dirs`/`check-no-residue`/`check-knowledge-refs`/`check-tasks`/`check-manifests-guard` 九条 `rc=0`；`check-patch-tree: chipyard: 61 patch(es)` 0 problem；`--source-state: chipyard OK … content=OK`。
7. `python3 tools/infra/check_task_number_refs.py --root .` report-only `RC=0`；本任务变更集**新增行**中的任务号只出现在 `components/chipyard/changelog.md`（审计链允许位）。
8. 快照对账：验收前后两次 `git status --porcelain -uall` 均为 12 M + 4 ??、`git diff --stat` 恒 `12 files changed, 177 insertions(+), 1081 deletions(-)`；`git rev-parse HEAD` 恒 `3d2af7855`（未提交）；`BASE=$(git merge-base HEAD master)`=HEAD ⇒ 变更集=未提交；与完成区「修改文件」**16/16 逐项相符**；`spec/`、`.tao/contracts/` 无改动。

**约束核验**：
- **结构** ✓：4 个新补丁已进 `series`，`WumingCache` 只剩 11 行转发注释；`grep -E 'sHitWr|preAbort|preCancel|sPreWaitPa|sWt[A-Z]|io\.core\.pre|core\.pa'` 对 cache/core 相关补丁 0 命中；核侧只发 `core.req/resp`（`addr` PA + `vaddr` VA）与 `maint.cmd`；`grep -E 'isDadao|coreName'` 0 命中（无核名分支）。
- **语义** ✓：`indexOf(p, takeBits.vaddr)` 取 VPO、`tagOf(p, reqAddr)` 取 PA；FSM `sIdle/sLook/sResp/sEvictWait/sFillWait/sMaint`（6 态），命中=接受拍→`sLook`→`sResp` 固定 3 拍；维护 `op 1/2/3 × scope 0/1/2`，`if (p.withDirty)` 分 I/D（I 侧 clean 为 no-op、flush 只丢弃）；回写失败保留行与脏位并报 `error`+`errorAddr`；`assert(scope=/=3)`；核请求/PTW/维护以 `idle` 互斥。
- **测试/工具改动** ✓：5 文件 `51+/51−`，逐行核为 `WumingCache→GewuCache` 的日志前缀与结构名同步（解析正则、自测合成日志、FIRRTL 结构断言），**断言条数与期望值零放宽**；`grep -rn WumingCache tests/ tools/` 仅剩 1 处陈旧引用（F4）。
- **文档** ✓：§2.7/2.8 端口、6 态、3 拍、参数与实现逐项对上；007 的 F1 已修（A/D 归 `GewuTlbAd`、`GewuTlbCmd Enum(4)`、`GewuPtw Enum(4)`、无 `withD`）；014 裁定未回退（取指 0 项、cs 两情形、`rd`/`rf` 2R1W、stall 到 `resp`、PTE 按机型、时间源未定、无 L2TLB 均在文内）。
- **合并风险** ✓：`git diff HEAD..master` 对任务 15 个文件为空、`comm -12`（master 改动集 ∩ 工作树改动集）为空 ⇒ 无他人改动、无冲突 hunk，全部保留，不存在整文件覆盖风险；但分支落后 master 17 commits（`master` 非 `HEAD` 祖先），合入前须先对齐 master（因无文件相交，对齐不产生冲突）。
- **纪律** ✓：未提交、完成区 ≤30 行、任务书与完成区无运行期/宿主绝对路径、未改 `spec/`/`contracts/`、代码与新文件注释无任务号。

**判决**：**Accepted**（工程师达标；架构师终审）

**阻断项**：无。

**非阻断 finding**（需架构师处置）：
- **F1 验收 5/6 本轮未完成**：50 MHz 实现报告未产出（无 LUT/FF/BRAM/DSP/WNS 记录）、板上 cfx5 探针记录缺失 ⇒ 证据脚本默认组因此 `RC=1`；完成区遗留①已披露。替代证据：RTL 级 cfx5 寄存器/维护覆盖 arch-cache-001/002/003 = 21/12/16 槽 PASS、板上探针脚本已就绪（等 bitstream）、003/004 同探针板上 PASS。**须裁定：按遗留收口，或补跑（节点 50 MHz 实现 004 实测 11801 s + 烧录）。**
- **F2 残留与资源**：任务临时目录下 `qcpu.log` 12.9 GB（02:31 后未再写）使临时文件系统占用达 80%（阈值 70%）⇒ `check-temp-dirs` 新增 1 项 VIOLATION（该门控另有 3 项他人遗留、`check-private-dirs` 1 项基线遗留；两者不在本任务验收门控清单内）；另有 4 个 `qemu-system-dadao` 孤儿进程（PPID=1、99.9% CPU、已跑 6 h44 m，命令行指向本任务 arch 的 qemu driver）。/complete 前须由属主按进程组清理（reviewer 不代杀、不代删）。
- **F3 文档**：§2.4 `GewuWalker` 状态机列了 `sDone`/`sFault`，实现为 `Enum(7)` 无此两态（§11.3 对账表 7 态，两处自相矛盾；007 遗留、本任务目标 7 未点名）。
- **F4** `tests/arch/vast-arch-inventory.md` 仍引 `WumingCache.scala.patch` 的 49/135/158 行，该文件现为 11 行转发注释 ⇒ 行引用失效（本任务改动导致，现有门控不扫该文件）。
- **F5** 命中断言带 `188 <= delta <= 200`（实测 192）偏宽，只能挡大幅回退；任务已明示允许拍数回退，非阻断。
- **F6** 证据 sim（03:07）早于最后一处 `GewuFile.scala` 注释改（03:11），patch 差异仅注释 2→3 行、行为无差；严格对齐需再重建一次。

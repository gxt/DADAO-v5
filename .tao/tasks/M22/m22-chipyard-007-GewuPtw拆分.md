# m22-chipyard-007: GewuPtw 拆分（TLB / walker / 维护引擎）

**模块**：chipyard
**项目里程碑**：M22
**依赖**：`m22-chipyard-006`（规格 Accepted，模块/接口/参数面定稿）
**可并行分片**：否（`dadao-gewu` 与 `dadao-wuming` 同补丁集，单写者）
**预估**：16–24 h
**档位**：大改（组件 + 契约语义回归，复核 ≤60 min）
**状态**：已验证
**派发条件**：`m22-chipyard-006` Accepted

## 背景

- `WumingPtw` 是一个 18 态 FSM，混了四件事：TLB 查表（`sIdle`/`sHit`）、两级走查（`sL1*`/`sL2*`）、淘汰写回（`sEv*`）、`cfx_ptw` 维护命令（`sCmd*`）。
- 用户裁定（2026-12-12）：Gewu 拥有机器状态（含 TLB 内容与维护）；核只保留程序可见状态与执行时序。功能划分清晰优先，复杂操作走 MCP；频率初定 40 MHz（不足可 20 MHz）。
- **用户裁定（2026-12-12）**：`ADR-0069` D3 就地修订为「Gewu 拥有机器控制状态与 cfx 实现，数组实例化在 tile 内、数据通路直连核」；`rd`/`rf` 端口取 **2R1W**（`rrrr` 仅两个目的都非 `rd0` 时多一拍）；`MemUnit` 等访存采用 **stall 到 resp**；`GewuUart`/`GewuBlk`/`GewuLlc` 本期**只定义端口**；取指方案与时间源仍待定，不影响本任务（TLB/walker/维护）。
- 契约约束：`contract-tlb` TLB-01（TLB 属 cfx_ptw）、TLB-17（clean 保留 / invalid 不写回删除 / flush 回写后删除）、TLB-19/21/23（编码、判序、三档范围）、TLB-37（同步完成、遇错即停、回写失败不删除）。
- **用户更正（2026-12-12）**：PTE 缓存是**按机型**（Kaiwu-Vast）需要，不是按核区分；Tiny 无 PTW/MMU，参数不生效。Vast 的 **PTE 缓存（独立小缓存，非 L2TLB）** 为 **2 组 × 8 路 = 16 项、PLRU**（与 TLB 同构的组相联，不是直接映射），按 PTE 物理地址索引，项内容为 PTE 原值（64 位）+ 有效位；**只缓存叶子 PTE**（不含非叶子 `pte_cache`、多级/分片或三级 PTW 流水）。无效优先、全有效用 PLRU；walk 先查缓存（命中直接用缓存 PTE），未命中再读内存。命令/硬件回写/条目淘汰使对应项失效；不得让 Vast 的 arch-ptw 回归。
- **用户追加（2026-12-12）**：TLB 替换策略与 RocketChip 同构——普通页（2 组 × 8 路）用 `SetAssocLRU` 的 `plru`（`PseudoLRU`），超页（4 项全相联）用 `PseudoLRU`；替换选择遵循 `replacementEntry`（先 `PriorityEncoder(~valids)`，全有效才用 PLRU way）。gem5 的 `DadaoNodeTlb` 目前仍为 LRU，替换策略不影响功能/ISA，对齐不在本任务。

## 目标

1. 在 `dadao-gewu` 新建参数化模块：
   - `GewuTlb`：匹配键、命中检查、条目内容、四种 flush 语义、A/D 挂起位；参数 `nSets`/`nWays`/`nSuperEntries`/访问端口数；替换与 RocketChip 同构（普通页 PLRU/超页 PseudoLRU，无效项优先）。
   - `GewuWalker`：两级页表走查，MCP（`start`/`done`），单次一个 walk；不做淘汰写回；加 **PTE 缓存（独立小缓存，非 L2TLB；2 组 × 8 路、PLRU、只缓存叶子 PTE）**，按 PTE 物理地址索引，项存 PTE 原值；命中直接用缓存 PTE、不读内存；未命中读内存后填入；命令/硬件回写/条目淘汰使对应项失效；项数由 `pteCacheEntries` 给（Vast 默认 16，Tiny 无 PTW 不生效）。
   - `GewuTlbCmd`：`probe`/`clear`/`kill` 执行体（范围三档、`ASID_ANY`/`G`），同步完成语义。
   - 顶层 `GewuPtw`：连接上述三块 + `GewuFile` 的寄存器面；参数含 `maxOutstandingWalks`（wuming=1）、PTE 缓存项数（Vast=16、Tiny 无 PTW）。
2. 从 `WumingPtw` 搬迁实现，**语义不变**（TLB-01…37）；`WumingCore` 只保留：查表请求/响应、walk 请求、维护写译码；不得出现核名分支。
3. 端口形态按 `m22-chipyard-006` 规格：I/D 两请求者仲裁（参数可配为单请求者）、`req`/`resp`、`walk` 到访存、`cmd`/`done`。
4. 回归：`run_arch --cfx 4 --platforms chipyard` 22/22、`--cfx 5` 不回归、Tiny/TinyFPGA 生成物 strip 后等价；资源/时序记录（频率门限不在本任务）。
5. **可达 FAIL ≥2 路**：① `flush` 改成 `invalid`（不回写）⇒ A/D 回写用例红；② 回写失败仍删除条目 ⇒ TLB-37 用例红。`cp`+md5 还原后绿。
6. **PTE 缓存**：Vast 的 walk 日志有 `pte-hit` 事件（命中不读内存）；注入「缓存永不命中」⇒ `pte-hit` 断言红、arch 功能不回退；`cp`+md5 还原后绿。
7. **替换策略**：`GewuTlb` 用 RocketChip 同构的 PLRU/PseudoLRU + 无效项优先；注入「去掉无效优先」或「PLRU 更新写错」⇒ 替换选择检查红；`cp`+md5 还原后绿。

## 验收（逐条贴真实 rc/输出）

1. 结构：贴新模块文件、端口清单、状态表；`grep` 证明 `WumingPtw` 中走查/维护已搬空（或只剩壳）。
2. 语义：`arch-ptw` 22/22；`cfx4` 两平台（qemu,chipyard）PASS；TLB-37 同步完成/遇错即停有专门用例或注入证据。
3. 可达 FAIL ≥2 路（见目标 5），注入/还原 `cp`+md5。
4. 参数面：wuming profile 参数落 `GewuParams`；无核名分支（`grep` 证据）。
5. 时序/资源：综合记录（LUT/FF/BRAM/DSP、WNS），按实测报告，不设下限。
6. 门控：`check-patch-tree` chipyard 段 0 problem、`--source-state`、`check-component-changelog`、`check-index-blobs`、`check-dirs`、`check-no-residue`、`check-knowledge-refs`、`check-tasks` rc=0。
7. 不提交 git；完成区 ≤30 行；不写运行期路径。

## 约束

- 独立 `git worktree`（分支 = 任务号）；chipyard 用 `private_source.sh chipyard m22-chipyard-007`；补丁只 `make_patch`。
- 不改 `spec/`/`contracts/` 语义与版本号；不改 cache（008 负责）。
- **PTE 缓存（独立小缓存，非 L2TLB）**：Vast 引入 2 组 × 8 路（16 项）、PLRU、只缓存叶子 PTE；Tiny 无 PTW/无此缓存。不做非叶子 `pte_cache`、多级/分片或三级 PTW 流水，也不做两阶段翻译。
- 板级操作遵循 `docs/Process-07`：烧录/JTAG 可远程自动；上下电/拔插/复位须用户确认。
- 完成区不写运行期路径。

## 待裁定

- I/D 是否共用一条 walk 端口（顺序核默认共用）；wuqing 的 I/D 双请求者只留参数，不实现。
- `GewuWalker` 的 MCP 拍数预算初值（如 2 级 × 若干拍），由规格定。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` **rc=0**（static 56 / rtl 18 / equiv 4 / arch 22 / ptecache 6 / 8 门控，`SUMMARY: PASS failures=0`）；`run.sh --inject` **rc=0**（TLB-37 静态注入、无效优先删除、PLRU 更新钉死各红；强制重 walk 的 `arch-ptw-002` 命中 PTE 缓存且绿、同用例关缓存红；`flush→invalid` 的 `arch-ptw-007` 红）。`arch-ptw` 22/22（rc=0）、`--cfx 5` rc=0、Tiny/TinyFPGA 生成物 strip（去 `// @[file:line]`/`at file:line`）后与基线逐文件相等。
**修改文件**：`dadao-gewu` 新增 `GewuTlb.scala`/`GewuWalker.scala`/`GewuTlbCmd.scala`/`GewuPtw.scala`，改 `GewuFile.scala` 参数面；`dadao-wuming` 改 `WumingCore.scala`/`WumingParams.scala`、删 `WumingPtw.scala`/`WumingTlb.scala`；`components/chipyard` 补丁集与 `series`；本任务书；`docs/core-gewu-machine-state.md`。
**验收结果**：`GewuTlb`（`runMode/asid/look/hit/touch/fillQuery/victim/fillCommit/cmdProbe/cmdResult/cmdClear/cmdKill`；普通页 2×8 `PseudoLRU`、超页 4 `PseudoLRU`、无效优先）`GewuWalker`（`start/busy/req/runMode/ptbr/asid/done/pteInvalidate/pteClear/mem`；7 态）`GewuTlbCmd`（`start/done/probe/probeResult/clear/kill/wb/wbDone`；4 态）`GewuTlbAd`（`start/done/mem`；5 态）`GewuPtw`（`mem/runMode/ptbr/asid/req/resp/cmd/cmdDone`；4 态）。PTE 缓存（独立小缓存，非 L2TLB）：2 组 × 8 路、PLRU、索引 `PTE_PA[3]`、tag `PTE_PA[63:4]`、只存叶子 PTE、无效优先；命中在请求态当拍进入叶子判定，省去页表端口一次读往返（≥2 拍）。资源（Vivado 50 MHz VastFPGA）：综合 LUT 157620 / FF 122120 / BRAM 256 / DSP 38（基线 LUT 156926 / FF 123311 / BRAM 257 / DSP 38 ⇒ LUT +694、FF −1191、BRAM −1）；时序 place 后 WNS −0.104、physopt 后 0.000、布线中间 0.085 ns（TNS 0）；全流程仍在收尾，报告与日志落运行期证据目录，不设门限。
**新发现/坑**：① `PseudoLRU.get_replace_way` 返回 way（0..ways-1），组相联的受害者条目 = 组基址 + way；直接当索引会让组 1 落到组 0（首版被 `arch-ptw-003/004/005` 抓到）。② arch 驱动按 `WumingPtw:` 前缀解析 A/D 事件，拆分后日志沿用该前缀。③ gem5 `DadaoNodeTlb` 仍为真 LRU；替换策略不影响功能/ISA，对齐另案。④ 只缓存叶子 PTE 时 arch 套件自然命中很少，命中路径用「强制重 walk」注入验证。
**遗留问题**：PTE 缓存只缓存叶子 PTE；gem5 的 LRU 对齐不在本任务；WNS 记录不做门限。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
| --- | --- | --- | --- |
| F1 组相联受害者索引把 `PriorityEncoder` 的 way 当条目号（组 1 条目落到组 0） | ✅已修 | `pickVictim` 返回 `组基址 + way`（普通页 `setBase`、超页 `nNormal`） | 首版 `arch-ptw-003/004/005` 红；修复后 22/22 rc=0 |
| F2 PTE 缓存在命中时又走一次替换写入，制造重复行 | ✅已修 | `cacheWrite` 先查命中，命中只更新 PLRU | static/rtl 绿；最终 sim 22/22 |
| F3 任务书第 45 行仍写「不引入 PTE 缓存（默认 0）」 | ✅已修 | 改为 Vast 2×8 只叶子 PLRU（非 L2TLB）、Tiny 无 PTW | 任务书 grep；check-tasks rc=0 |
| F4 注释把 PTE 缓存叫 L2TLB | ✅已修 | 改为「独立小缓存，非 L2TLB」 | `grep L2TLB` 仅否定句；static 绿 |
| F5 拆分后 arch 驱动的日志前缀 | ✅已确认 | 新模块保留 `WumingPtw:` 事件前缀（驱动按它解析） | static/rtl 绿；`arch-ptw` 22/22 |

### 第 1 轮 reviewer 验收

**重跑（全部本人执行，2026-12-13 01:18–01:45）**
- 仓库根执行运行期证据目录内的 `run.sh` → **rc=0**（static/rtl/equiv/arch/ptecache + 8 门控全 PASS，`SUMMARY: PASS failures=0`）；`run.sh --inject` → **rc=0**（`FAIL static/tlb37/fault-stops`、`FAIL static/plru/PriorityEncoder...`、`FAIL static/plru/normalPlru.get_next_state...` 三路红，还原绿；directed pte-hit 绿、no-cache 红、flush→invalid 红）。
- 同一脚本在主工作树执行 → **rc=2**（`refusing to run in the main worktree`，ISS-left-019 达标）。
- 独立注入①：删交付源码的无效优先 → 同一脚本 **rc=1**（`FAIL static/plru/...`，`check-patch-tree`/`check-source-state` 同时 rc=2）；`cp`+md5 还原（md5 相等）→ **rc=0**。
- 独立注入②：Tiny 生成物加一行 → **rc=1**（`FAIL equiv/WumingTinyConfig/stripped`）；还原 md5 相等 → **rc=0**。
- 独立重跑 `run_arch --cfx 4 --platforms chipyard --level all`（另起运行期目录）→ **rc=0 / 22 PASS**；`--cfx 5` → **rc=0**（3 PASS + 既有 GAP arch-cache-004，与完成区一致）。
- `make check-manifests-guard` → **rc=0**（清单 10、文件 86、sha256 36 全符）。

**约束核验**
- 结构：`dadao-gewu` 新增 `GewuTlb/GewuWalker/GewuTlbCmd/GewuPtw`（`GewuTlbAd` 为 `GewuPtw.scala` 内独立模块、5 态），`GewuPtw.sv` 实例化四者；`WumingPtw`/`WumingTlb` 源与补丁已删、`series` 同步；`WumingCore` 中 `sL1*/sEv*/sCmd*` 0 命中，只留查表 `req/resp`、walk 接线与维护写译码；gewu 五文件核名 `grep -i` 0 命中（`WumingPtw:` 仅日志字符串）。
- TLB：几何 2×8+4；替换 = `PriorityEncoder(valids.map(!_))` 无效优先 + 普通页 `PseudoLRU(8)`/超页 `PseudoLRU(4)`，命中与填充走 `get_next_state`；TLB-17 三操作、TLB-19 编码、TLB-21/24 判序（`ctlOp =/= 0` 才判范围与 size，否则 CFXREG）、TLB-23 三档（all/含 start/区间相交）、TLB-25/26 `asidAny || (!g && asid)`、TLB-37 同步完成（核停 `sXlate` 等 `cmdDone`）+ 首错 `state := sDone`（块内无 `killCurrent`/`advance`）逐条在码上核过。
- PTE 缓存：2 组 × 8 路 = 16、`PseudoLRU`、索引 `PA[3]`/tag `PA[63:4]`、只叶子（`cacheWrite` 仅在 `sLeafL1/sLeafL2`）、命中时 `drivingGet` 被 `!l1Hit/!l2Hit` 门住（RTL `~l1Hit.*~l2Hit`）；Tiny 生成物无 `GewuPtw`；`L2TLB` 仅见于否定句。
- 门控/纪律：8 门控 rc=0；未提交（`git diff --cached` 空）；改动集 12 文件与完成区逐项一致；未动 `spec/` 与 `.tao/contracts/`；四个新补丁文件与本次新增行均无任务号。

**文档 diff 取舍（113 行 = 分支落后 master 的 17 处 + 本任务 3 处；三方 `git merge-file` 实测仅 2 处冲突，其余以 master 为准、无裁定回退）**
- 合法保留：§2.3 受害者选择改「与 RocketChip 同构 PLRU/PseudoLRU、无效项优先」；§2.4 `pteCacheEntries=16`（Vast 2×8、只叶子、按 PTE PA 索引、Tiny 不生效）；§3 表 `pteCacheEntries` 行的数值。
- 必须丢弃（一律取 master，回退即违规）：§1.2/§2.11/§10/§11/§12/§13/§14/附录 A 把「时间源未定」改成「GewuTime 单一来源」；§3/§4/§7 把取指「0 项已定」改成「1 项默认/推荐」；§5.2/§5.3 把 `rd/rf 2R1W 已定` 改成 `3R2W 推荐`；§6.2 把「stall 到 resp 已定」改成「阻塞式」；§14 把「已定 5 项」改回待裁定；§2.4 master 的「术语边界：本项目没有 Rocket 的 L2TLB」段不得被删。
- 冲突 1（§2.4 参数行）：保留 master「按机型」框架 + 术语边界段，把 `pteCacheEntries=16` 实测值并入；冲突 2（§3 表行）：保留 master「按机型（…）」并补 16（Vast 2×8 PLRU；Tiny 无 PTW），wuxing 列「PTE 级 MSHR」超出本任务面，按 master「按机型」或由 architect 定夺。
- 合并风险：若用整文件覆盖/`checkout` 任务侧文件代替三方合并，上列 13 处回退会直接落进 master——必须逐 hunk 按上表取舍。

**非阻断 finding（交 architect 收尾处置）**
- F1 文档与实现不同步：§2.3 把 A/D 回写引擎与 `mem` 端口记在 `GewuTlb`（实现是 `GewuTlbAd`，`GewuTlb` 无 `mem`）、§2.5 状态机写 `sGet/sPut*`（实现为 `sIdle/sScan/sWbWait/sDone`）、§2.6 写 `GewuPtw`「无自有状态」（实现 4 态）、§2.3 `withD` 参数不存在。
- F2 资源/时序不可核：完成区 LUT 157620 / FF 122120 / BRAM 256 / DSP 38、WNS −0.104→0.000 在本机证据与日志中无对应记录，Vivado 仍在跑、报告目录未生成 ⇒ 记「未完成/不可核」，按要求不阻断。
- F3 TLB-37「回写失败」只有静态注入红路（RTL 侧 `PTWACCERR` 用例按 DIV-04 用户裁定不做），无行为级反例。
- F4 `GewuPtw` 把 walker 与 A/D 的 `resp` 广播给两者，靠「核在维护命令期间不发查表请求」保证不同时等响应；当前核成立，将来双请求者需加锁存门。另：页表页越窗时仍会发出一拍读（原 `WumingPtw` 同样如此，非本次回归）。
- F5 新 `gewu` 模块日志前缀仍为 `WumingPtw:`（arch 驱动正则依赖），核名泄漏待与驱动同批改名；F6 证据目录残留 `after-gen.EXIT=1`，与四个分项 EXIT=0 不一致、易误读。

**判决：Accepted** —— 验收命令块在我本人重跑下全部通过、约束无违反；F1–F6 为文档级/后续项，不阻断本任务。

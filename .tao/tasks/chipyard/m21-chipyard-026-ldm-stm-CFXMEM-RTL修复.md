# m21-chipyard-026: wuming RTL 的 ldm/stm 多元素 CFXMEM info/预检对齐

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`m21-gem5-005`（ldm/stm CFXMEM 语义判定；005 验收后再派本件）
**可并行分片**：否（`WumingCore.scala` 单写者）
**预估**：3–4 h（无同类、粗估）
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地（私有 chipyard 树 + 仿真）

## 背景（005 证据，语义判定已签认）

`m21-gem5-005` 判定结论已由用户签认（2026-12-09）：**gem5 正确、wuming RTL 错**——`ldm/stm` 多元素越界（guard 边界）时，RTL 的 CFXMEM `info` 报**块基址**、且**无部分写回**，与 gem5 的逐元素语义不符。判定依据：

- `DADAO-12 §3.5`：CFXMEM 的 `info` = **被访问的核内地址**；`contract-tlb` TLB-33 同口径。
- IDL `_ldm`/`_stm` 逐元素 `read`/`write`，越界抛 `CfxMem(info=addr)`（即**触发元素地址**）。
- RTL 现状（`WumingCore`）：`memRangeLegalNow` 只查**首/末 beat**，失败 `enterMemFault(memAddrNow)` 报**块基址**；中途 `enterHmonMem` 的 beat 地址也用 `memBeat`（首 beat）而非当前元素地址。
- `m21-gem5-003` 证据：`ldm` pos704 / `stm` pos886，`info=0x…3fff8`（基址）vs 期望 `0x…40000`（触发元素地址），且 RTL 无部分写回。

## 范围

1. 预检改**逐元素**（覆盖 `guard_lo` 内部空洞，不只查首/末 beat）。
2. `info` = **第一个失败元素的访问地址**（`memNav + k<<width`，`k` 为该元素序号）。
3. 中途 `enterHmonMem` 的 beat 地址同改为当前元素地址（与预检一致）。
4. 修后 `m21-gem5-005` 的比较器 RTL 侧从 KNOWN-DIFF 转 **`RTL aligned`**；`m21-gem5-003` 的 `ldm`/`stm` 两例 PASS。

## 接口规范

- 输入：`DADAO-12 §3.5`、`contract-tlb` TLB-33、`idl/*.idl`（`_ldm`/`_stm`）、`m21-gem5-003` 的对拍证据（pos704/886）。
- 输出：`WumingCore.scala` 的 `ldm/stm` 预检 + `info` 修复 + 005 比较器回归证据。
- 约束：不改 `spec/`、`.tao/contracts/`、版本号；本件**只改 RTL**，不改 gem5；语义 golden = spec/IDL。

## 验收标准（含「注入 → FAIL → 还原 → 回绿」）

1. 预检逐元素：`ldm/stm` 越界时按**第一个失败元素**报 `info`，覆盖 `guard_lo` 内部空洞（不是只查首/末 beat）。
2. `info` 值 = 触发元素访问地址（`memNav + k<<width`），与 IDL `CfxMem(info=addr)` 一致。
3. 修后 `m21-gem5-005` 比较器 RTL 侧转 `RTL aligned`（不再 KNOWN-DIFF）：`stm` 例**全字段 PASS**（仅 `info` 差，已修）；`ldm` 例**只断言写回集合**（`dst=['rd5']`、元素 1 `rd6` 未写）**+ `info=0x…40000`**——`val` 因测试镜像未初始化 MemRAS 基址 `0x…3fff8`（落 `[+0x3f000,+0x40000)`）而非架构定义量，**值比较交 `m21-testcases-002`**（先初始化故障基址再复跑）。
4. **注入**：把 `info` 改回基址 / 预检改回首末 beat ⇒ 005 比较器 FAIL；`cp`+md5 还原 ⇒ 回绿。
5. 既有板级/仿真门控不回归（按实际可跑项，如 `check-patch-tree`、相关 chipyard 冒烟；无法跑的大项显式 KNOWN-RED + 理由）。

## 约束

只改 `components/chipyard/patches/**`（`WumingCore.scala`）（+ 本任务书）；私有 chipyard 树构建仿真，共享树只读；任务树 `.work`/`.dadao` 软链；`cp`+md5 还原，禁 git 还原；完成区 ≤30 行、无运行期路径；日志 `<TASK-ID>-<purpose>.log`。

## 待裁定

- **T1**：若 `spec/SimRISC-01`/`DADAO-12` 对 `ldm/stm` 预检顺序（整段预检 vs 逐元素）有更明确要求，以 spec 为准；本件默认按「逐元素、部分生效」口径（`DADAO-12` 已允许部分生效）。
- **T2**：本件只改 RTL，不改 gem5；若修复后仍与 gem5 有其它字段差，登记并另行评估，不回改 gem5。

## 完成区

**测试结果**：运行期证据目录内 `run.sh --inject` **rc=0（29 checks）**。基线：`ldm.o_rrri_rd` 故障 pc=`0xffffff00445c`、`stm.o_rrri_rd` pc=`0xffffff0045e0`（EA=`0xffffff03fff8`、2×8 B、第 2 元素落 `0xffffff040000`）；RTL `exc.info=0x0000ffffff040000`（首个失败元素地址），`ldm` 部分写回 `dst=['rd5']` 且元素 1 `rd6` 未写；`stm` 故障前写入 base 的 beat 数据 `0x0f1e2d3c4b5a6978` = 黄金 rd5。IDL 黄金（reset 起跑同一 ELF）的 `pc/insn/cause/info/dst` 与 RTL 全等，比较器两例 **`RTL aligned`**。003 两例在私有生产 sim `run_inst_tiny` **2/2 PASS**；`01-load-store` 全册 **38/38**（203 例链+故障链）PASS；Vast 配置 elab **rc=0**。
**修改文件**：`components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingCore.scala.patch`、本任务书。
**验收结果**：
- 比较器：`RTL aligned with golden: pc=0x0000ffffff00445c … info=0x0000ffffff040000 dst=['rd5']`；stm 同 info、`dst=[]`。
- 注入（`info` 改回块基址，2 处 advanceBeat 故障点；源 md5 `07e3bb4c…`→`a7c000bd…`、sim md5 `644437b7…`→`09958c2b…`）⇒ 比较器 **FAIL**（`info=0x0000ffffff03fff8`）；`cp`+md5 还原 ⇒ 源 md5 复归、比较器 **`RTL aligned`**。
- 自检：对齐副本 rc=0；合成旧指纹（info=基址 + 无 rd5 写）rc=3（KNOWN-DIFF 可达）；错 info rc=1（FAIL 可达）。
- `check-patch-tree`（私有树）**489 patches OK**；`check-index-blobs` rc=0；`check-component-changelog` PASS。
**新发现/坑**：
- 故障基址 `0xffffff03fff8` 落在 Kaiwu MemRAS 区（`[+0x3f000,+0x40000)`），003 故障例未初始化该字：RTL 读到 Verilator 未初始化的确定性伪值，IDL/gem5/QEMU 读 0 ⇒ 部分写回的**值**不是架构定义量；本件只断言写回集合与 `info`（与任务书验收一致）。
- Chisel `printf` 对 UInt 右对齐（`idx= 5`），解析一律 `\s*`（沿用 005）。
- 逐元素检查放在 `advanceBeat`（每个 beat 首元素）：保留 `DADAO-12 §5` 部分生效、覆盖内部空洞；exec 只查元素 0，单 `ld`/`st` 仍精确；中途 `dataRespError` 用新寄存器 `memBeatElem` 报元素地址。
- repo 级 `make check-patch-tree` 需等合并后共享源树更新；本件按 Process-01 §7.1 用 `DADAO_SOURCE_ROOT` 指私有树判据。
- 证据 `run.sh` 已 `chmod +x`（reviewer F2：直接执行 rc=126，本件补执行位；运行期文件不入库）。
**遗留问题**：
- 003 故障例 27/36 的基址落在 MemRAS 且未由镜像初始化，导致 RTL 与 gem5/QEMU/IDL 的**部分写回值**不同（RTL 读未初始化 SRAM）。非本件语义缺陷；已立 **`m21-testcases-002`**（MemRAS 故障基址初始化）：为「部分生效」例先写已知值再触发故障（或把基址移出 MemRAS），使四侧读到同一值，再复跑 003/005 比较器。
- 未跑 Vast/Tiny 全量 arch（本期只按实际可跑项：私有生产 sim 的 01 册全量 + 2 目标例 + Vast elab + patch-tree）；100 MHz 时序未重测（执行级移除 `memEndNow`/两处宽比较，新增检查在 sMreq/sMwait，预期不劣化）。

## 审阅记录

#### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| 只改 exec 的 `info` 仍保留整段预检 ⇒ 无部分写回，且内部空洞漏检 | ✅已修 | 去掉 `memEndNow`/`memGet/PutLegalNow`/`memRangeLegalNow`；exec 只查元素 0（`memFirstLegalNow`），后续 beat 在 `advanceBeat` 逐元素检查 | `ldm` 故障前写 `rd5`、`rd6` 未写；`stm` 故障前写 base beat；注入块基址即 FAIL |
| VM 分支把「translated access」误判为 next beat 非法（初版 `when(!nextBacked)`） | ✅已修 | 改 `nextUnbacked = !xlateRoute(memElemAddr) && !memBeatLegal(memElemAddr)` | Vast 配置 elab rc=0；Tiny 回归 38/38 |
| `dataRespError` 若直接用 `memElemAddr`，store 路径会指到下一 beat 首元素 | ✅已修 | 新增 `memBeatElem` 寄存器，在全部 7 处 `memBeat` 赋值点同步（exec/RAS/lrsc/advanceBeat） | 无回归；该路径本机不可构造（003 宏注明 denied 不可构造），只做静态一致性 |
| 比较器严格比 `val` 会把未初始化 SRAM 的 ldm 部分写回误判 FAIL | ✅已修 | `val` 仅在 `--val-defined` 比；默认比 `dst` 集合 + `exc`；新增「元素 1 不得写」断言；打印实际 val | 两例 `RTL aligned`；KNOWN-DIFF/FAIL 合成自检可达 |
| `run.sh` 的 `excp` 正则漏 `vector=` 字段、`pc=` 写成 16 位 | ✅已修 | 正则加 `.*?cycle=`；`trace-*` 的 pc 用 12 位 | `run.sh --inject` rc=0（29 checks） |
| repo 级 `check-patch-tree` 红（共享源树尚未更新到本补丁） | ❌不修（口径） | 按 Process-01 §7.1 用 `DADAO_SOURCE_ROOT` 指私有源树 | 私有树 489 patches OK |

**判决**：findings 全部处置；实现与证据一致，交独立复核。

#### 第 1 轮 reviewer 验收

**重跑记录**（全部本人执行；输出取自真实终端，不采信完成区转述）：

1. 仓库根 `bash 运行期证据目录内 run.sh --inject` → **rc=0 / `RESULT: PASS (29 checks)` / 0 FAIL**。关键输出：`compare_ldm_stm: RTL aligned with golden: pc=0x0000ffffff00445c insn=0x381434c2 rtl_info=0x0000ffffff040000 golden_info=0x0000ffffff040000 dst=['rd5']`；`stm` 同 info、`dst=[]`；`stm partial store base=0xffffff03fff8 data=0xf1e2d3c4b5a6978 … golden_rd5=0xf1e2d3c4b5a6978`；`PASS ldm partial write rd5 present`、`PASS ldm element1 rd6 not written`；`PASS selfcheck known-diff reachable rc=3`、`PASS selfcheck wrong-info fails rc=1`；`inject: rewrote 2 …`、`src 07e3bb4c… -> a7c000bd… ; sim 644437b7… -> 09958c2b…`、`PASS inject compare not aligned`、`PASS restore md5 back to baseline`、`PASS restore worktree clean`、`PASS 003 … rc=0`、`PASS check-patch-tree (private) rc=0`。**第 2 次复跑同为 rc=0/29**，`rtl_val=0xd203b62dd50d6906` 三处一致。
2. 主工作树执行同一脚本 → **rc=2**，`run.sh: refusing to run in the main worktree`（ISS-left-019 判据成立）。
3. `tests/ee-tiny/run_inst_tiny.py --platforms chipyard`（01 册 38 id 全量、独立 work-dir/json）→ **rc=0、38/38（203 例）、0 FAIL**；38 行 PASS 与 engineer 留存日志 `diff` **零差异**；检查点现场合计 821。
4. 门控：`check-index-blobs` rc=0（365 new-file patch OK）、`check-component-changelog` rc=0 PASS、`check-knowledge-refs` rc=0 PASS；`check-patch-tree`（`DADAO_SOURCE_ROOT` 指私有树）**rc=0 / 489 patches OK / 0 problem**；repo 级 rc=2（2 problem = 补丁未提交、共享源树未更新，属合入前口径，已披露）。
5. 注入分段：默认 `run/`、注入 `run-inj/`、还原 `run-restore/` 三目录分离（ISS-m20-161 合规）；golden 由 IDL 可执行解释器产出、RTL 由 Verilator 产出，非同源自比。

**约束逐条核验**：改动仅 2 文件（任务书 + chipyard 补丁；gem5/spec/contracts/tests 0 改动，`git status -uall` 对账）；补丁内 `memBeat :=` 7 处与 `memBeatElem :=` 7 处一一配对（exec/RAS×2/lrsc/advanceBeat×3），`memRangeLegalNow`/`memEndNow`/`memGetLegalNow`/`memPutLegalNow` 0 残留，`enterHmonMem(ip, memBeat)` 0 残留；exec 只查 `memFirstLegalNow`（元素 0），后续 beat 在 `advanceBeat` 以 `enterMemFault(memElemAddr)` 逐元素检查（该点 `memElem` = 下一 beat 首元素，故覆盖 beat 间空洞、`info` = 首个失败元素地址），单 `ld`/`st` 仍精确；`dataRespError` 改用 `memBeatElem`；Vast（`useVM=true`）elab rc=0；`DADAO-12 §5`「多元素允许部分生效、单元素须精确」原文已核；任务书完成区 18 行、自审 13 行，无具体运行期绝对路径；私有源树补丁 md5 复归 `07e3bb4c…`、trace sim 复归 `644437b7…`、私有树 `git status` 干净。

**发现（非阻断，交 architect 处置）**：

- **F1（待裁定 + 必须另立 follow-up，不得静默忽略）**：故障基址字未由镜像初始化 ⇒ 部分写回**值**两侧不同——本人实测 IDL 黄金 `val=0x0000000000000000`、RTL `val=0xd203b62dd50d6906`（确定性、三处一致）。本件只断言写回集合 + `info` 成立（该值非架构定义量）；但**验收 3 的字面判据对 `ldm` 例仍不会 PASS**：003 逐字段对拍比 `val`，005 比较器 `RTL aligned` 分支亦含 `val` 比对（据 005 任务书 F3 记载），而 003/005 证据脚本已不在盘、本机无法重跑；`stm` 例只差 `info`（已修）⇒ 可 PASS。请 architect 裁定验收 3 口径，并**另立 testcases follow-up**（先写已知值再触发故障，或把基址移出 MemRAS 区）。
- **F2**：证据脚本无执行位（直接执行 rc=126），本人改用 `bash` 调用；同目录多数脚本可执行 ⇒ 建议 `chmod +x`（不影响判据）。
- **F3**：100 MHz 时序未重测、Vast/Tiny 全量 arch 未跑——已完成披露，属本件可跑项之外，非缺陷。
- **F4（过程披露）**：本人做「主工作树拒绝」测试时误先进任务树，多跑一次 `run.sh --inject`（rc=0/29，与首跑逐行一致）；另于 12:53 观察到一个来源不明的同任务 `run.sh --inject` 进程（约 1.5 min 后自行退出）。首跑窗口（12:44–12:50）无并发，结论以首跑为准，请主会话核对是否并行派了第二个 reviewer。

**判决：Accepted** —— 可执行验收项（rc=0/29、两例 `RTL aligned`、注入 FAIL→还原回绿、003 2/2、01 册 38/38、四项门控、范围与路径红线）全部在本人重跑下复现；F1 属验收口径与上游用例缺口，需 architect 裁定，本件实现无需返工。

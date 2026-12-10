# m21-chipyard-028: wuqing 前端 F1/F2/IBuf + ID（译码/操作数读/冒险）

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`m21-chipyard-027`（generator 骨架 + 参数面）
**可并行分片**：否（`WuqingCore` 单写者，前端是 029 的前置）
**预估**：24–40 h（粗估；译码 + 立即数 + 四组读口是规格认定最重级）
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**执行环境**：本地（私有 chipyard 树）

## 背景

`docs/core-wuqing-microarch.md` §2.1–2.4 定义 F1/F2/IBuf/ID 四级；§3 差异清单 W1（四组 2R1W/1R1W 读口）、W5（IP=当前指令）、W6（大端取指）、W7（立即数分片拼装）、W8（RAS 架构状态，`ra0` 合成读出）、W12（`cfx2rd` Gewu 组合读）。本件实现取指到译码 + 操作数读 + 冒险检查，是整条流水线的**最重组合锥**（§6.2 的 ID 切段点）。

## 范围

1. **F1（fetch1）**：持 `ip`，每拍向 SRAM 主存发 1 个 `beatBytes=8` 取指请求，填 `fetchBeats=8` 深取指缓冲；`f1_exc`（总线错 / `ip[1:0]≠0` ⇒ IALIGN）；`flush_all` 清 FIFO。
2. **F2（fetch2）**：从取指缓冲取队头 beat，按 `f1_ip[2:0]` 选 32 位指令字并**大端重排**（`bits[31:24]` 在最低地址）；4 字节对齐检查。
3. **IBuf**：吸收取指抖动，向 ID 每拍供 1 条（`issueWidth=1`）。
4. **ID（decode）**：
   - 译码：`opc` + `opx` → 控制包 `ctrl`（ALU 操作码/位宽/符号/条件码/目的组与目的数/写使能/访存尺寸/控制转移/cfx 类别）；
   - 立即数拼装：`imms12`/`imms18`/`immu18`/`imms24`/`immu6`/`immu16`（6 位分片重组 + 左移 2）；
   - 四组寄存器读：`rd`/`rb`/`rf` 2R1W、`ra` 1R1W + 特殊 0 号旁路（`rd0`=0、`rb0`=**`id_ip`**、`rf0`=FCSR、`ra0`=`RACNT‖MRPTR` 合成）；
   - Gewu 组合读（`cfx2rd`，`ADR-0053` D3）；
   - 冒险检测：**scoreboard 查询端口 + busy 恒 0 的桩**（030 替换为真 scoreboard，端口签名不变）+ WB→ID 前推（§5.1）。

## 接口规范

- 输入：`docs/core-wuqing-microarch.md` §2.1–2.4/§3 W1/W5–W8/W12/§5.1、`contracts/opcodes.yaml`（263 id 译码）、`spec/SimRISC-00`（立即数/寄存器组/`rb0`）、`ADR-0053`（Gewu IO）。
- 输出：`generators/dadao-wuqing/src/main/scala/wuqing/{Frontend.scala,Decode.scala,RegFile.scala}.patch`（或等价拆分）。
- 约束：只结构参考 Rocket/wuming，不复制代码；不改 `spec/`、`contracts/`、`.tao/contracts/`。

## 验收标准（含「注入 → FAIL → 还原 → 回绿」）

1. 取指能从 SRAM 读到指令字且**大端**正确（定向镜像 `pc`/`insn` 对照）；`ip[1:0]≠0` 触发 IALIGN。断言固化在运行期证据目录 `run.sh`（现场计数、主工作树执行拒绝 rc=2、注入段）。
2. 译码 263 id 全对——**新建 wuqing 译码断言**（对照 `contracts/opcodes.yaml`，形态参考 `tools/chipyard/check_decode_bitmap.py`，不依赖 `check_decode.py`）。
3. 立即数拼装正确（各分片 + 左移 2，定向例）。
4. 四组读口 + 特殊 0 号正确（`rd0`=0、`rb0`=`id_ip` 随流水携带、`rf0`=FCSR、`ra0` 合成）。
5. Gewu 组合读（`cfx2rd`）能读回 cfx 寄存器。
6. 验收引用 `m21-chipyard-027` 已建的 **`WuqingTinyConfig` Verilator harness**（不重复归件）；§7 参数（`Stages`/`earlyMemIssue` 等）按 027 参数面取值、**不硬编码**。
7. **注入**：译码错一 id / 立即数拼装错一位 ⇒ 断言 FAIL；`cp`+md5 还原 ⇒ 回绿。

## 约束

只改 `components/chipyard/{patches/**,series,changelog.md}`（+ 本任务书）；新增/修改补丁必须登记 `components/chipyard/series`、追加 `components/chipyard/changelog.md`；私有 chipyard 树构建，共享树只读；任务树 `.work`/`.dadao` 软链；`cp`+md5 还原；完成区 ≤30 行、无运行期路径；日志 `<TASK-ID>-<purpose>.log`。

## 待裁定

- **T1**：ID 是否现在就按 §6.2 预留 `idSecondCycle`（第二拍读第三源 / 译码切段），还是先单拍实现、超预算再切——建议先单拍、032 时序收敛时按 WNS 决定。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` rc=0（`pass=17613 fail=0`；两段注入的预期 FAIL 由「注入指令被报出」断言核对，不计入计数）；主工作树拒绝：在「首个 worktree 即仓库根」的等价树上调用 ⇒ rc=2 并打印 `refusing to run in the main worktree`。
**修改文件**：`components/chipyard/patches/generators/chipyard/src/main/scala/config/DadaoConfigs.scala.patch`、`components/chipyard/patches/generators/dadao-wuqing/src/main/scala/wuqing/{WuqingCore,WuqingTile,WuqingBench,WuqingDecode,WuqingDecodeTable,WuqingFrontend,WuqingId,WuqingRegFile}.scala.patch`（8 份，其中 6 份新增）、`components/chipyard/series`、`components/chipyard/changelog.md`、本任务书。
**验收结果**：
- 取指/大端：SoC 上 027 的 `WuqingTinyConfig` harness 取 BootROM 全 8 KiB，**8 KiB 窗口 2048 条 trace；前 662 条（2648 B）对固件 hex，后续零填充按 `dec=511`/`ill=1` 断言**、ip 连续 +4，窗口外 `fetch-exc kind=2 ip=…2000` 后收敛，仿真 rc=0；front bench 另测定向镜像前 32 条、重定向后从新目标重启、IALIGN（`ip[1:0]≠0`）与总线错各一、`fetchBeats=8` 个在飞请求、IBuf 反压 20 拍后按序不丢。
- 263 译码：表 263 行与 `contracts/opcodes.yaml` 的 id/mask/value 逐条一致且每个契约字唯一命中；ID bench 逐条发 263 字，`dec`/`ill`/ALU/位宽/符号/条件码/目的与目的数/写使能/访存/控制转移/cfx/immk/wp/imm/ra 索引与独立 oracle 全等，`srcA/B/C` 读值 = 预装图案与 0 号特殊值。
- 立即数：6 类（另含契约的 `immu12`）分片重组 + 符号/零扩展 + 分支类 `<<2`（`ret`/`add.si`/`aip.si`/`escape` 不移位），由 263 条扫掠与注入共同验证。
- 四组读口/特殊 0：`rd0=0`、`rb0=id_ip`、`rf0=FCSR`、`ra0=RACNT‖MRPTR` 定向例；WB→ID 同拍前推（同拍写 `rd3` ⇒ 读出 0xBEEF）；`sbBusy` 置位不发射、清零后发射；`cs.eq` 三源走第二拍且 `srcC` 正确。
- Gewu：写 cfx3 `cg7 rc62` = 0xCAFEBABE，`cfx2rd` 读同一行 `rdata=0xcafebabe`、`readOk=1`，落在 `srcA`。
- 注入/还原：`add.uo_rrrr_rd` ALU 9→10 ⇒ 该指令 alu 断言 FAIL；`br.z_riii_rd` `immShift` 2→1 ⇒ imm 断言 FAIL；`cp`+md5 还原后 6607/0 回绿。
**新发现/坑**：① `WuqingTinyConfig` 未给 `WithBootROM` 传 `contentFileName`，ROM 里是 chipyard 的 RISC-V bootrom（027 无取指未暴露）；② 互连对未映射地址无错误响应，核必须自做取指窗口校验，否则 tile 级 TLMonitor 直接 `$fatal`；③ 冲刷后不能立刻复用源 id（响应只带 source、不带地址），须等 `drain` 回收全部在飞响应；④ Chisel `printf` 数字左补空格，日志解析须用正则；⑤ 单模块 bench 的 SV 末尾带黑盒资源清单，Verilator 需截断并补 `plusarg_reader.v`。
**遗留问题**：`UNDI`/`ILLI` 细分（保留槽位位图）、译码级合法性（`dst_rd0`/`rb0` 作目的/`escape` imms18≠0 等）与 `ILLI` 的 `excPre` 编码、EX/MEM/WB、真 scoreboard、FCSR/RAS 状态、`cfx2rc` 写 Gewu、多发射扩容均不在本件；`idSecondCycle` 仍 0（T1，待 032 时序实测）。front bench 按请求序 FIFO 响应；乱序回收路径仅代码审阅（`drain` 防 id 复用），029 可补仿真覆盖（F2 观察）。`check-patch-tree` 在共享树上 ⑥⑨ 红属任务分支常态（HEAD 未提交 + 共享树未重放），私有树根下 510 patches OK；`check-milestones-fresh` 红为本任务未入台账三表（台账不在本任务改动面，须主会话补行，同 027）。

## 审阅记录

#### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| 窗口外取指打到互连 ⇒ TLMonitor `$fatal` | ✅已修 | 核内取指窗口校验 + 核内 denied 响应（同拍 race 用 `denyPend` 寄存一拍） | SoC 2048 条 trace + `fetch-exc` 在 `…2000`；rc=0 |
| 冲刷后在飞响应回填复用槽位 ⇒ 数据错配 | ✅已修 | `drain` 计数，回收完在飞响应前不发射 | front[redirect] 4 条 insn 逐字、`ialign-recover` 4 条 |
| 刷新拍仍发旧游标请求 ⇒ 永久占槽死锁 | ✅已修 | `reload` 拍禁发 | front[fill]/[backpressure] 全绿 |
| 立即数符号扩展用动态位宽移位，生成逻辑错（0x0e7d 未扩展） | ✅已修 | 按 immKind 静态扩展到 64 位，仅 `<<2` 动态 | id 扫掠 `imm` 逐条、注入 immShift ⇒ FAIL |
| 缺席目的/源索引应为 4 而非 0 | ✅已修 | `half(sel==4)=4` | id 扫掠 `d1`/`srcC` 全等 |
| 无目的指令 `wbCnt` 应为 0 | ✅已修 | 生成器 `wbCnt=0`（wbEn 假时） | id 扫掠 `n`/`wb` 全等 |
| `WuqingTinyConfig` 漏传 BootROM `contentFileName` | ✅已修 | 补 `Some(WumingTinyAddressMap.bootROMImage)` | SoC 首条 insn = 0x4c7c0000（固件 hex 第 1 字） |
| bench 里 Gewu 读写共用地址端口 | ✅已修 | bench 内按 `gewuWen` 选写地址 | `cfx2rd` 读回 0xcafebabe、ok=1 |
| 前端 debug 抽头/printf 污染 RTL | ✅已修 | 删除 `dbgValids/dbgTags` 与调试 printf | sbt emit rc=0、bench 全绿（无 dbg 端口） |
| 证据脚本 hex 无 `0x` 前缀 ⇒ `strtoull` 按十进制解析（多处假红） | ✅已修 | 证据脚本所有 hex 值带 `0x`；`L` 数据按 16 进制解析 | front 122/122、id 6607/6607 |
| `soc` 解析 Chisel printf 对齐空格失败 | ✅已修 | 改正则解析 `ip=/insn=/dec=/ill=` | soc 1333/1333 |
| 注入字段索引错（21 = cfx，应为 immShift = 23） | ✅已修 | 注入索引改 23 | 注入段报 `FAIL: id[br.z_riii_rd] imm` |

判决：12 条 finding 全部 ✅已修，无未修项；状态与「待验收」对账一致。

#### 第 1 轮 reviewer 验收

**重跑记录**（均在任务 worktree 仓库根执行，真实输出/退出码）：

1. 仓库根执行运行期证据目录内的 `run.sh`（单写者干净重跑，248 s）⇒ `rc=0`、`=== summary: pass=17613 fail=0 ===`；分段 `check.py`：static 2894 / front 122 / id 6607 / struct 19 / soc 1333 / restore-id 6607，加顶层 31 条 PASS = 17613；仅有的 2 行 `FAIL:` 是注入段预期输出（`id[add.uo_rrrr_rd] alu`、`id[br.z_riii_rd] imm`）。注：审查首跑因我误把同一脚本重复派发成双写者，两份均在默认段被我 kill，不采信，上列为随后单进程重跑。
2. 主工作树等价执行 ⇒ `run.sh: refusing to run in the main worktree (<仓库根>)`、`rc=2`。
3. **独立注入**（改被测产物：私有 chipyard 树 `WuqingFrontend.scala` 大端重排 `Cat` 操作数取反）后重跑**同一** `run.sh` ⇒ `rc=1`、`FAIL: front[seq][0] insn (expected=4c7c0000 actual=00007c4c)`、`FAIL: soc: insn[0] …`、`summary: pass=17344 fail=269`；`cp`+md5 还原（双侧 `341fc24a…` 相等）⇒ 重跑 `rc=0`、`pass=17613 fail=0` 回绿，临时 `.preinject` 已删、无残留。
4. **独立对照**（审查者自写脚本，不复用 `gen_decode_table.py`/`check.py`）：契约 263 条 vs 表 263 行 ⇒ id 顺序/mask/value 全等、契约 `(mask,value)` 零重复、每条契约字对全表唯一命中，`RESULT: PASS`、`rc=0`；oracle 为 `check.py` 手写 mnemonic→类别映射 + 契约字段推导，非读表自比。
5. `make check-patch-tree`（共享树）⇒ `19 problem(s)`：chipyard ⑥⑨（HEAD 未提交 + 共享树未重放，与完成区披露一致）、buildroot ⑧ 与本件无关；`DADAO_SOURCE_ROOT=<私有树>` 跑同一脚本 ⇒ `13 patch set(s), 510 patches OK`、`rc=0`。
6. 10 份补丁抽 `+` 行 vs 私有树文件 ⇒ `ok=10 bad=0`；`git status -uall` 审前/审后各 12 行**逐行相同**，13 个交付文件 `md5sum -c` 全 OK（审阅记录写入后另跑门控）。

**约束核验**：改动面 = 12 文件（6 新增 + 3 修改补丁、series、changelog、本任务书）与完成区逐项对账一致；`spec/`、`contracts/`、`.tao/contracts/`、`tools/` 零改动；完成区 14 行 ≤30、自审 21 行 ≤40、任务书无运行期路径；参数经 `param_default` 现场读取（`fetchBeats=8`、front 在飞数），`WuqingTile` sourceId 取 `fetchBeats`；`contentFileName` 只落 `WuqingTinyConfig`；第三源第二拍是 §2.5/§5.1 明文（`idSecondCycle` 仍 0，T1 口径未破）；`sbQ*/sbBusy` 桩端口签名保留给 030；`cfx2rd` 组合读落 `srcA`；分支 `<<2` 与 `spec/SimRISC-06`/`§3.1` 一致、`escape`/`ret` 不移位与 `escape imms18∈{0,1}` 一致；未决项（UNDI/ILLI、译码级合法性、EX/MEM/WB、真 scoreboard、FCSR/RAS、`cfx2rc`、多发射）留 029/030 属合理切分。

**发现**：
- F1（文档级数字，不阻断）：完成区/changelog「2048 条 `(ip,insn)` 与固件 hex 逐字一致」与实际不符——固件 hex 仅 2648 B = 662 字，`run.log` 的 2048 条是 8 KiB 窗口全量 trace（前 662 条对 hex，其后 1386 条零填充按 `dec=511/ill=1` 断言，窗口外 `fetch-exc kind=2 ip=…2000`）。断言本身现场派生、未写死，判据不受影响 ⇒ 请 architect 收尾改措辞。
- F2（观察，不阻断）：front bench 的响应该 harness 按请求序 FIFO 供出，**乱序回收路径只有代码审阅**（按 source 回槽 + tag 匹配 + `drain` 防 id 复用，结构上与顺序无关），无仿真覆盖；验收标准未要求，记为 029 可补的覆盖点。

**判决：Accepted**——验收命令块在我自己的重跑下全部通过（`run.sh` rc=0 / 17613:0、主工作树 rc=2、独立注入 FAIL→`cp`+md5 还原回绿），硬约束无违反；F1 由 architect 收尾改字、F2 记观察。

# m24-chipyard-013: 清理 RTL 论证型注释与 ADR 决策引用

**模块**：chipyard
**项目里程碑**：M24
**依赖**：`m24-chipyard-011`、`m24-chipyard-012`（同组件 RTL 单写者；串行）
**可并行分片**：否（同组件 RTL 补丁单写者）
**预估**：2–3 h
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**执行环境**：本地

## 背景

用户 2026-12-19 指出：RTL 中不要保留类似 `// A page-table page outside ... plain CFXMEM (detail 0, ADR-0062 D3)` 这种「论证/为什么这样实现/绑定 ADR 决策点」的注释；此前 `m24-chipyard-001` 做过注释瘦身但保留了大量 spec/ADR/contract 引用与论证型段落，当前 `hdl/chipyard/patches/generators/**` 中仍有约 671 处 `ADR-/§/spec/DADAO-12/contract-` 等引用/说明（含论证型长注释）。需要立任务系统清理 RTL 源码注释（只改注释，不改逻辑）。

## 目标 / 范围

1. 在 `m24-chipyard-012` 合入后，用 `sdd/flow/private_source.sh chipyard m24-chipyard-013` 私有源（不写共享源/构建/安装根）；范围聚焦 RTL 模块源码补丁（`hdl/chipyard/patches/generators/dadao-gewu/src/main/scala/gewu/**`、`dadao-wuming/src/main/scala/wuming/**`，以及 `chipyard/src/main/scala/config/DadaoConfigs.scala` 等硬件配置中与 RTL 相关部分；具体清单在完成区列全）。
2. 逐文件审查注释，按 `AGENTS.md §9` 清理：
   - 删除「为什么这样实现/与某实现一致/此前如何/为了…」等论证型/历史型/辩解型长注释；
   - 删除 `ADR-xxxx Dn` 决策点引用与 `§` 数字章节指针（规范名是否保留按 §9「写名称，不写数字章节」；若保留必须只留名称且与当前实现一致，不得保留旧/冲突决策论证）；删除与实现无关的说明；
   - 保留必要五类：外部契约/规范指针（仅名称，如需）、不变量与前置/后置条件、非显然硬件/ABI/端序/对齐约束、踩坑事实（一句带触发条件）、安全/许可约束；避免删掉真正的硬件约束/坑事实（逐条判断并记录）。
   - 不改任何 Scala 逻辑/常量/位宽/地址/参数/信号/注释外的代码；不改测试/文档（除任务书）；不改 spec/contracts。
3. `make_patch.py` 重导出全部改动补丁（禁手改），更新 `hdl/chipyard/changelog.md`（如组件变更需要）；`series` 不变、版本未升；用去注释后代码流比对证明逻辑零变化（逐文件核对，不靠肉眼）。
4. 构建/冒烟验证：私有 Chipyard 至少 WumingVast/Tiny `/hmon` 或既有轻量编译/单元测试证明源码仍可 elaborate/编译（真实日志/EXIT，不只读代码）；注入红：临时把一处约束注释改为代码或破坏注释不影响逻辑（至少证明门控/证据可达 FAIL 与还原回绿，`cp`+md5 还原，禁 git checkout/restore/stash）。
5. 证据脚本落运行期证据目录内 `run.sh`（默认+注入、主工作树拒绝 rc=2、变更集口径）；门控 `check-chipyard-decode`/`check-component-changelog`/`check-index-blobs`/`check-knowledge-refs`/`check-dirs`/`check-manifests-guard`/`check_task_number_refs.py --check`/`check_milestone_residue.py --check`/`make check`（共享源未 replay/并发基线红逐行归因；勿用裸 flock 包 make）。
6. 完成区≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮自审写入任务书；不 commit/push；临时目录 `AGENTS.md §8`；日志命名规则；不干扰 longrace/其它任务。

## 验收标准

1. RTL 源码补丁内论证型/ADR 决策引用/§数字章节注释清零或按 §9 仅保留必要规范名称/不变量/硬件约束/坑事实；逐文件清单与保留理由在任务书说明。
2. 去注释后 Scala 代码流与基线逐文件相同（逻辑零变化）；私有源构建/冒烟通过；补丁非手改、`series` 不变、版本未升；证据脚本默认+注入+主工作树拒绝 rc=2 合规；门控通过或基线红逐行归因。

## 约束

- 允许改：`hdl/chipyard/patches/generators/**`（仅注释；私有树导出）、`hdl/chipyard/changelog.md`、本任务书；不改 spec/contracts/QEMU/gem5/LLVM/内核；不升版本号；不 commit/push；不写共享源/构建/安装根。

## 清理清单与保留理由

改动 48 个 Scala 源文件（由私有源重导出 48 份 `.scala.patch`；`series` 不变）：
- `dadao-gewu`（12）：GewuCache、GewuCacheMaint、GewuCacheRefill、GewuCacheWriteback、GewuFile、GewuPeripherals、GewuPmem、GewuPtw、GewuTime、GewuTlb、GewuTlbCmd、GewuWalker。
- `dadao-wuming`（15）：DadaoSparseBootROM、WumingALU、WumingCore、WumingDecoder、WumingDiv、WumingFP、WumingFPTimingHarness、WumingFPUnitHarness、WumingLoadMem、WumingMemUnit、WumingMul、WumingParams、WumingRegFile、WumingSemi、WumingTile。
- `dadao-wuqing`（18）：WuqingBench、WuqingBuses、WuqingCore、WuqingDecode、WuqingDecodeTable、WuqingExecute、WuqingFrontend、WuqingId、WuqingMdu、WuqingMemory、WuqingParams、WuqingRas、WuqingRegFile、WuqingTile、WuqingVastFetch、WuqingVastMem、WuqingWbQueue、WuqingWriteback。
- chipyard 硬件配置（3）：DadaoConfigs、WumingConfigs、WuqingConfigs。

- 删除：论证/历史/辩解/「为什么这样实现」长注（如旧状态计数、旧路径、100 MHz/ns 实测、用户裁定/日期）、`ADR-xxxx Dn` 决策点、`§` 数字章节、issue/任务编号、实测性能叙述与已退役路径说明。
- 保留与理由：外部契约/规范指针只留名称（`DADAO-12`「cg4 - 同步异常现场寄存器」、`spec/SimRISC-00`、`contract-cache`/`contract-tlb` 等）；不变量/前后置/优先级（`GewuFile` 异常/escape/异步进入定序、`WumingCore` 状态机与提交边界、访存窗口判定、`Wuqing` 前递/scoreboard/RAS 影子寄存器刷新）；非显然硬件/ABI/端序/对齐约束（64 KiB 页、42-bit VA/56-bit PA、大端字节序、`lr` 窄写不改高位、`ext` 6-bit 溢出边界、cfx 位宽/rc 编码、FP recoded 格式与 canonical qNaN、FCSR 位域）；踩坑事实一句（`ext` `hd+1` 溢出 6-bit 字段需 `+&`、除法运算数按 `width` 位锁存、`PriorityEncoder` 全零输入、RA 环形槽位映射、FP 管线边界；以上均按泛化约束保留，历史指令例证如 `ext.uo rd63`/`div.ub` 已随论证注释删除、约束未丢）；安全/许可（`// See LICENSE ...` 头）。
- 仅 3 处断言消息字面量内含 `§`（属 Scala 常量而非注释），按「仅改注释、代码流零变化」保留。

## 完成区

**测试结果**：`run.sh` 默认段 pass=23 fail=0（注释审计 forbidden_hits=0、raw § 仅 3 处代码字符串、去注释代码流 48 文件 code_diff=0、私有源 Tiny/Vast `make verilog` rc=0 且 `%Error` 0、`make_patch` 幂等 0 written、`check-patch-tree`/`--source-state` 与 8 项 L1 门控 rc=0、主工作树/非 git 拒绝 rc=2）；注入段 pass=11 fail=0（注释引 ADR/§ 反例 FAIL→`cp`+md5 还原绿；代码常量反例 code_diff FAIL→还原绿→Tiny 重建 rc=0）。`make -k check` rc=2，仅两项既有基线红：`check-patch-tree`（108 problem：chipyard 96[本任务 48 文件 ⑨/⑥ 因共享源未 replay] + gem5 12 + embench 0；私有源口径 0 problem）与 `check-musl-freshness`（4 项，无关并发/基线源树戳）。
**修改文件**：`hdl/chipyard/patches/generators/dadao-gewu/**` 12 份、`dadao-wuming/**` 15 份、`dadao-wuqing/**` 18 份、`chipyard/.../config/{DadaoConfigs,WumingConfigs,WuqingConfigs}.scala.patch` 3 份（共 48 份 `.scala.patch`，由私有源树 `make_patch` 重导出；`series` 未变）、`hdl/chipyard/changelog.md`、本任务书。
**验收结果**：`code_equiv files=48 code_diff=0`；`comment_audit files=48 forbidden_hits=0`；`VERILOG_RC=0`（Tiny/Vast）；`SUMMARY phase=default pass=23 fail=0`；`SUMMARY phase=inject pass=11 fail=0`；分立 L1 门控均 rc=0；`make -k check` 的红项按上述逐项归因为共享源未 replay / 无关既有基线。
**遗留问题**：仅 3 处断言消息字符串内含 `§`（Scala 字面量，非注释，按「仅改注释、代码流零变化」保留）；`make check` 共享源树未重放补丁属既有基线红；无其他。

## 审阅记录

### 第 1 轮 engineer 自审

改动范围：48 个 Scala 源码的注释，逐条按 `AGENTS.md`「注释与出处」判断；去注释代码流由证据脚本机械核对（非肉眼）。

| finding | 处置 | 改了什么 | 复验证据 |
| --- | --- | --- | --- |
| 1. 清理过程误触上游非补丁文件（`AbstractConfig` 等 7 个）并改了缩进 | ✅已修 | 以基线归档临时树 `cp` 还原并逐文件 md5 对账；任务补丁仅含 48 个目标 `.scala` | 私有源 `git status` 48 文件、`make_patch` `48 written, 19 unchanged`；代码流 48/48 一致 |
| 2. 注释残留 `ADR-xxxx Dn`/`§`、日期/用户裁定/旧性能实测/已退役路径与论证段落 | ✅已修 | 逐文件重写头注释与行内注，删除决策/章节/历史类引用，保留规范名称、不变量、硬件/端序/对齐约束、坑事实与许可 | `comment_audit files=48 forbidden_hits=0`；`raw_week=0 raw_sect=3`（仅代码字符串） |
| 3. 需证明注释与代码流检查均可达 FAIL、且还原后重建回绿 | ✅已修 | `run.sh --inject` 注入注释 ADR/§ 与改坏代码常量两路；`cp`+md5 还原，Tiny 重建 | `SUMMARY phase=inject pass=11 fail=0`；`VERILOG_RC=0` |
| 4. 保留注释是否误删真实硬件约束 | ✅已修（逐条复核） | 保留 64 KiB 页/42-bit VA/56-bit PA、大端重排、`lr` 窄写不改高位、`ext` 6-bit 溢出、cfx 位宽/rc、FP canonical NaN、FCSR 位域、RAS 环形映射与状态机提交边界；删实验性解释与非契约历史 | 注释审计与构建通过，任务书「清理清单与保留理由」逐类列出 |

状态：所有 finding 已修；实现完成，转 `待验收`。

### 第 1 轮 architect 提交 + 文件集审核

**档位**：`WIP`（reviewer 尚未验收，任务书状态 `待验收`；只 commit 不 push、不合并）。
**提交号**：`4cf145239bdf0fb9d97d0f7fb72239c346c6bcc1`（engineer 文件 49 份：48 `.scala.patch` + `hdl/chipyard/changelog.md`）。

**文件集对账**（`git status --porcelain -uall` 现场 50 文件 = 完成区「修改文件」逐项一致，无漏提/多提/越界）：
- 范围合规：仅 `hdl/chipyard/patches/generators/**` 48 份 `.scala.patch`、`hdl/chipyard/changelog.md`、本任务书；未触 spec/contracts/测试/文档；`series` 无 diff、版本未升。
- 逻辑零变化：独立脚本去注释后代码流比对（shared vs private 源树逐文件）`files=48 code_diff=0`。
- 残留扫描：`ADR-` 0 处（48 文件全查）；`§` 仅 3 处且均为断言消息字符串字面量（GewuFile:508、WuqingParams:158/162），非注释，`raw_sect=3` 属「仅改注释、代码流零变化」口径，可接受（改动它们会破坏代码流）；无任务号/issue/日期残留。
- 补丁自洽：`make_patch` 幂等 `0 written, 67 unchanged`（私有源重导出非手改）；`check-patch-tree --source-state` chipyard `clean=True content=OK`。
- 门控：`check_manifests_guard` PASS（双向一致、sha256 全符）；`check_task_number_refs` PASS（0 hits）；`check-knowledge-refs`/`check-dirs`/`check-milestone-residue`/`check-index-blobs`/`check-component-changelog`/`check-chipyard-decode` 均 PASS。
- 证据留痕一致：Tiny/Vast `VERILOG_RC=0`；默认 `code_diff=0`/`forbidden_hits=0`/`raw_sect=3`；注入注释红 `forbidden_hits=3` 与代码红 `code_diff=1` 均 FAIL 后 `cp`+md5 还原回绿；主工作树拒绝 rc=2。
- 无 doc finding 6.5（全仓未检索到与本任务相关的「6.5」文档 finding，无需最小修正）。

### 第 1 轮 reviewer 验收

**判决：Accepted**（工程师达标；架构师终审另计）。

**输入绑定与变更集**
- `git merge-base HEAD master`=`0522e8df32fb0b370fae9ab283c7ccf017eb42be`；HEAD=`9b2bf241532236b92cd479749f98430e8e4fb951`；WIP `4cf145239bdf0fb9d97d0f7fb72239c346c6bcc1`、审核记录提交均 `git cat-file -t`=commit。
- 写审阅记录前 `git status --porcelain -uall` 为空；`git diff --name-only 0522e8df3..HEAD`=50（48 `.scala.patch`+`hdl/chipyard/changelog.md`+本任务书），与完成区一致；`series`/manifest/spec/contracts/测试 0 改动；写记录后仅本任务书 `M`，变更集仍为 50。

**独立复核（自写脚本，不采信完成区）**
- 自写 Scala 词法/去注释器比对 master 补丁 post-image vs 任务补丁 post-image：`token_equal=48`、`codeline_equal=48`（含缩进/换行）、`blob_ok=48`（index blob=实际内容）、`newfile_ok=48`、`priv_head=48`、`priv_wt=48`、`base_old=48`（私有源 BASE=18a918 与 master 补丁逐字节同）。
- 48 补丁与私有源 `git diff 0acc1e1 HEAD` 逐字节 `cmp` 48/48；`check-patch-tree`（私有源根）rc=0：`chipyard: OK HEAD=33500b6c19e8 count=1 clean=True content=OK`；`make_patch` 幂等 `0 written, 67 unchanged`。
- 注释扫描（ADR/§/任务号/ISS/日期/legacy/user-ruling/TODO）：注释内 `forbidden=0`；`ADR-` 全文件 0；`§` 仅 3 处且均在断言消息字符串。抽查保留：64 KiB 页、42/56-bit VA/PA、大端、`lr` 窄写、`ext` 6-bit 溢出、cfx 位宽、FP qNaN/recoded、FCSR、RAS 环形、提交边界、PriorityEncoder 全零、许可头均在新注释保留；被删为 ADR/§/历史实测/论证段，未见关键硬件约束丢失。
- 文档级 finding（不阻断）：① 完成区红项归因写「chipyard 95 + gem5 12 + embench 1」，实测 96+12+0（总数 108 同）；② 保留清单以 `ext.uo rd63`、`div.ub` 指令命名，实际保留为泛化约束（历史例证已按任务删除）；③ GewuCache:85 注释多一个 `(`。

**亲自重跑**
- 运行期证据目录 `run.sh`（默认）：`SUMMARY phase=default pass=23 fail=0`、rc=0；Tiny/Vast `VERILOG_RC=0`、`%Error=0`；`check-patch-tree` 私有源 rc=0、`--source-state` rc=0、8 项门控 rc=0；主工作树拒绝 rc=2、非 git rc=2。
- 运行期证据目录 `run.sh --inject`：`SUMMARY phase=inject pass=11 fail=0`、rc=0；注释注入 `forbidden_hits=3` FAIL→cp+md5→PASS，代码注入 `code_diff=1` FAIL→cp+md5→PASS，还原后 Tiny `VERILOG_RC=0`。
- 独立反例（不沿用 ADR/§/改常量）：私有源 `WuqingRas.scala` 注入日期+user-ruling 注释→审计 `forbidden_hits=2` FAIL→cp+md5 还原 md5 一致→PASS；`WuqingExecute.scala` 信号改名 `extBit`→`extBitX`→`code_diff=1` FAIL→cp+md5 还原→PASS；Tiny 重建 rc=0、`%Error=0`；私有源最终 `git status` 空。
- 清 4 个目标目录与 classpath jar 后强制重建 Tiny：日志 `compiling 12/16/18/91 Scala sources`、rc=0、`%Error=0`，证明含注释最终源码可编译（排除增量缓存假象）。

**门控**
- `check-knowledge-refs`/`check-dirs`/`check-manifests-guard`/`check-chipyard-decode`/`check-component-changelog`/`check-index-blobs`/`check_task_number_refs --check`/`check_milestone_residue --check`：均 rc=0。
- `check-patch-tree`（共享源）rc=2、108 problem = chipyard 96（本任务 48 文件 ⑥/⑨，共享源未 replay）+ gem5 12（既有）+ embench 0；私有源口径 0 problem。
- `make check` rc=2（首个红 `check-patch-tree`）；`make -k check` rc=2，红项 4：`check-patch-tree`（共享源未 replay）、`check-musl-freshness`（4 项，基线源树戳）、`check-temp-dirs`（并发残留 2 目录）、`check-private-dirs`（上一任务私有目录陈旧 1.0GiB，已验证任务非在用）；后两项为并发/时间越阈，非本任务缺陷。
- **结论**：满足验收标准 1/2 与全部硬约束（只改注释、series/版本未动、不 commit/push、不写共享源）；文档级 finding 交架构师收尾修正。

### 第 1 轮 architect 交叉复核（/complete 步骤 2.5）

**判决：Accepted 维持**（reviewer 判定无过松/过严；验收标准 1/2 与硬约束逐项复核无遗漏——RTL 无论证/ADR/§ 数字、只改注释逻辑零变化、规范名/不变量/硬件约束/坑事实保留、series/版本未动、无越界、受管清单/注释/任务号/提交号真实）。

**关键复核核验（快核，未重跑全量构建）**
- 变更集：`git merge-base HEAD master`=0522e8df3、`git diff --name-only master...HEAD`=50 文件（48 `.scala.patch`+changelog+本任务书），与完成区一致；series/manifest/spec/contracts/测试 0 改动。
- 用户裁定落实：RTL 论证/ADR 决策点/§ 数字已清、只改注释、规范名/不变量/约束/坑事实保留、series 未变、版本未升、无越界、无任务号/提交号残留。
- finding ③ 复核时发现**同缺陷类共 14 处**（非 reviewer 记的 1 处）：清理 `CACHE-xx`/`ADR`/`ISS-xx`/`TLB-xx` 引用后残留悬垂 `(`/`)`/`/`/`;`——GewuCache（3：`PA (`)/`cfx5`; `)/`cfx5` (`/`/`)）、GewuFile（2：`contract-cache` /)、`contract-cache`// /)）、GewuPtw（2：`contract-tlb` /)）、WumingALU（1：`(spec/SimRISC-04`//);）、WumingCore（4：`; `)/`(spec/SimRISC-12`//),/`(`)/`(`);）、WumingDecoder（1：`(spec/SimRISC-07`//):）、WuqingCore（1：`contract-cache` //).）；另发现 1 处**既有（非本任务引入）**同类 `WumingFPUnitHarness:406「signaling 比较」/)`（diff 中为上下文行），按最小改动不处理。

**finding 处置**
- ① 完成区红项归因：chipyard 95→96、embench 1→0（总数 108 不变），已修。
- ② 保留清单 `ext.uo rd63`/`div.ub` 指令命名 → 泛化约束措辞（`ext` `hd+1` 溢出 6-bit 需 `+&`、除法按 `width` 位锁存）并注明历史例证已删、约束未丢，已修。
- ③ 悬垂标点：私有源 7 文件 14 处修正后 `make_patch` 重导出 7 份 `.scala.patch`（`series` 不变、幂等 0 written/67 unchanged）；`check-patch-tree`（私有源根）rc=0、`--source-state chipyard` OK（HEAD=caea27434406 count=1 clean=True content=OK）；去注释代码流与基线零变化（diff 仅注释行+index hash）；forbidden 扫描 0 命中；变更集仍 50 文件。

**提交**：见下方 architect 提交记录。

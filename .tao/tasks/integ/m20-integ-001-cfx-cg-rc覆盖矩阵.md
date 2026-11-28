# m20-integ-001: 三方 cfx/cg/rc 覆盖矩阵与预期

**模块**：integ
**项目里程碑**：M20
**依赖**：`m20-spec-001`（已决口径）；W1
**可并行分片**：否（矩阵/预期单写者）
**预估**：2–4 h
**档位**：中改（矩阵/检查器）
**状态**：已验证

## 背景

`m20-spec-001` 决定重排 cfx 的 cg/rc、删除/迁移部分 cfx，并统一每 cfx 五种原因。三方实现（QEMU/gem5/RTL）容易出现“某一方实现了某 cfx/cg/rc，另外两方没有”的静默缺口。本任务在 W1 **只从 spec/契约派生预期矩阵**，先定义“什么叫覆盖一致”，不运行引擎。

## 目标

1. 产出 cfx/cg/rc **覆盖矩阵**（数据文件 + 人类可读索引）：
   - cfxha / cfx 名 / cg / rc / 寄存器名 / 访问属性 / 复位/语义类别；
   - 平台适用性：Tiny / Vast（以及是否需要 QEMU user）；
   - 预期状态：`implemented` / `reserved` / `not applicable`。
2. 规则：
   - 某平台有实现时，其它适用平台必须实现；否则必须有 spec/契约的显式 `not applicable` 依据；
   - reserved 访问应一致报 `CFXREG`；
   - 平台专属（如 Tiny 无 PTW/cache）必须写适用性，不当作缺口。
3. 提供静态检查器骨架：矩阵覆盖所有非 reserved cfx 的 cg/rc；注入“某平台缺一行”⇒ 可判红；不依赖引擎。

## 验收

1. 矩阵行数/覆盖现场派生（不用写死）；每个 cfx/cg/rc 有唯一归属；reserved/not applicable 有依据。
2. 静态检查器 rc=0；注入“缺平台行/错状态”⇒ rc=1，`cp`+md5 还原后回绿。
3. 不改 `spec/`/契约正文、引擎源码；矩阵/检查器落点写入任务书，不写具体构建/临时路径。
4. 证据落运行期证据目录内 `run.sh`。

## 约束

独立 worktree（分支 = `m20-integ-001`）；不提交 git；只改矩阵/检查器/本任务书；术语 bank = 寄存器组。

## 产出落点

- `tests/data/cfx/cfx-register-matrix.tsv`：寄存器行矩阵（cfxha/cfx/cg/rc/regname/access/class/reset/arch/tiny/vast/qemu_user/basis/source/anchor）。
- `tests/data/cfx/cfx-platform-applicability.tsv`：cfx 级平台适用性 + reserved cfxha 段 + 依据。
- `tests/data/cfx/README.md`：人类可读索引（字段、规则、平台期望、用法）。
- `tools/integ/check_cfx_coverage.py`：静态检查器（只读矩阵 + spec/契约，rc 0/1/2）。

## 待裁定

1. **`cfx61 uart` 的 Vast 适用性**：`contract-see §3` 的 Vast 实现范围未列 `cfx_uart`，但 `DADAO-12 §4.10` 定义该 cfx、`contract-see §3/§6.3` 把 UART 列为异步源（cfxha 61），M20 引擎任务也按异步源实现。矩阵暂按 Vast `implemented` 标注并在适用性表 `note` 记录；若裁定不实现，需同步改矩阵与契约。
2. **QEMU user 的 cfx 寄存器面**：矩阵按 `exec-envs#user`/`machine#user` 标全部 `not-applicable`（user 机型仅 `trap cfx0,0` 系统调用路径，无 monitor/cfx 寄存器面）。若后续要求 user 引擎实现只读 cfx（如 `cfx_time`），需改本列与依据。
3. **`contracts/machine.yaml` 陈旧能力位**：`vast.capabilities.cache=false` 与 `Kaiwu §3.2`/`contract-see §3`（Vast 实现 `cfx5`）冲突；本任务不改契约，检查器的 capability 交叉核对暂不纳入 `cache`。

## 完成区

**测试结果**：静态检查器 10/10 PASS（新增 `scratch-window`：cg7 窗口冻结为缺省 N=2；现场派生：矩阵 753 行、45056 格、reserved 183 行、别名 1533 寄存器 1:1；implemented 行 Tiny 95 / Vast 570 / QEMU user 0）；4 路注入均 rc=1（缺行→partition+alias-bijection；错状态→platform-derive+consistency；scratch 分界→scratch-window；错锚点→sources），`cp -p`+md5 还原后回 rc=0；`check-knowledge-refs`/`check-contracts-dir`/`check-spec-refs`/`check-dirs`/`check-tasks` rc=0。
**修改文件**：`tests/data/cfx/cfx-register-matrix.tsv`、`tests/data/cfx/cfx-platform-applicability.tsv`、`tests/data/cfx/README.md`、`tools/integ/check_cfx_coverage.py`、本任务书。
**验收结果**：运行期证据目录内 `run.sh` 重跑 `SCRIPT_RC=0`、`EVIDENCE: PASS`；矩阵基线 md5 `5c4b0a88…`（本轮内容未变），四路注入 md5 变为 `54e1c976…`/`6551f385…`/`8b1a8f7d…`/`a80bbaaa…`，还原后均回 `5c4b0a88…`；未提交 git。
**新发现/坑**：① `contracts/cfx-aliases.txt` 头 `regs=1218` 是别名声明数（stride 数组按元素展开；`rc` 为区间的 `reg` 行按 1 条计），按 (cfxha,cg,rc) 展开为 1533 格，矩阵按“格”对齐；`cfx_ptw cg8 rc4`（无 regname）与 `cg7` scratch（无符号别名）是两处显式免比对。② `cg1`/`cg2` 的 `rc4–rc13` 保留规则只在 `§3.1` 陈述，`§3.2`/`§3.3` 无重复段 ⇒ 锚点必须落在被引节内。③ `machine.yaml` 的 `vast.capabilities.cache=false` 与 `Kaiwu §3.2`/`contract-see §3` 冲突（见待裁定 3）。④ `check-case-ledger` 基线红（缺 7/多 7，干净 HEAD 逐行相同，属 `m20-spec-002` 的 lit 向量变更遗留；本任务未改测试清单/向量）。⑤ `cg7` scratch 分界依赖 `scratch_regs_num N`（2..16，缺省 2）：矩阵固定 N=2 视图（rc62–63 scratch、rc48–61 reserved），N>2 时分界下移，`m20-integ-002` 须按实测 N 放宽窗口。
**遗留问题**：`cfx61 uart` 适用性待裁定；建议 L1 目标 `check-cfx-coverage` 接入 `_locked-check` 与 help（本任务未改 `Makefile`，避免与 `m20-infra-002` 冲突）；矩阵由一次性本地脚本生成（未入库），后续手改 TSV 由检查器兜底；基线红 `check-case-ledger` 归 `m20-spec-002` 链。
**Accepted 后订正**：cg7 scratch 按缺省 N=2 显式化（README + 适用性表注释 + `scratch-window` 断言）；注入 md5 改用当前基线；`regs=1218` 口径改为「`reg` 行按 1 条计」。

## 审阅记录

#### 第 1 轮 engineer 自审

逐行审查矩阵/检查器（9 项检查逐条找可达 FAIL），finding 与处置：

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| R1 初版分区缺 `cg0–3 rc16–63`、hart `cg8 rc8–63`、`cg15 rc16–63` | ✅已修 | 生成模型补 reserved 区间行 | partition 45056 格 0 缺格 |
| R2 cg4 rc2 名字生成成 `excp_excp_cause_ip` | ✅已修 | tail 改 `cause_ip` | alias-bijection 1533 1:1 |
| R3 scratch 无别名导致 bijection 误报 22 行 | ✅已修 | 显式免比对 `class=scratch`（引 §3.8） | alias-bijection PASS |
| R4 初版把 `—` 当有效 basis，平台例外可无依据 | ✅已修 | `has_basis`/`basis_error`，例外须可解析引用 | 错状态注入 FAIL、回绿 |
| R5 cg1/cg2 reserved 行引 §3.2/§3.3 但锚点不存在 | ✅已修 | 改引 §3.1 并注明规则统一陈述 | sources 753 行全过 |
| R6 平台一致性对 arch=reserved 行误判“无依据” | ✅已修 | 仅对 arch=implemented 行跨平台比对 | consistency PASS |
| R7 machine.yaml 交叉核对暴露 `vast.cache=false` 陈旧位 | ✅处置 | cache 不纳入 capability 映射，登记待裁定 3 | machine-caps 4 位一致 |

判决：finding 全部处置；状态置 `待验收`。

#### 第 1 轮 reviewer 验收

**重跑（均本人在仓库根执行）**
- `python3 tools/integ/check_cfx_coverage.py` ⇒ **rc=0**，9 项 PASS + `PASS all checks`；`INFO 753 行`、`{'tiny': 95, 'vast': 570, 'qemu_user': 0}`。
- 运行期证据目录内 `run.sh` 首跑 ⇒ **rc=0 / `EVIDENCE: PASS`**（三路注入 `54e1c976…`/`6551f385…`/`8b1a8f7d…` → 还原回 `5c4b0a88…`、post-restore rc=0）。
- **独立注入**：删 `15 hart cg16 rc16` 行（`5c4b0a88…`→`63a8230c…`）后重跑同一 `run.sh` ⇒ **rc=1 / `EVIDENCE: FAIL`**（`FAIL partition cfx15 cg16 rc16`、`FAIL alias-bijection cfx_hart_timer_mask`）；`cp -p`+md5（含 mtime/size）还原 ⇒ 同一 `run.sh` rc=0 / `EVIDENCE: PASS`。
- 另独立注入 4 处、每次还原 md5 全等后回绿：reserved 行 access→RW ⇒ `FAIL reserved`；access=`XX` ⇒ `FAIL matrix-fields`；适用性 basis 置 `—` ⇒ `FAIL applicability`+`consistency`；`machine.yaml tiny.hmon=false` ⇒ `FAIL machine-caps`。**9/9 检查均有可达 FAIL 路径，无恒真**。
- 门控：`check-knowledge-refs`/`check-contracts-dir`/`check-spec-refs`/`check-dirs`/`check-tasks` **rc=0**；`check-case-ledger` rc=2（缺 7/多 7），在 `a30688825` 干净树复跑输出**逐行相同** ⇒ 基线红属 `m20-spec-002`，非本任务。

**派生与自洽（本人现场算，不采信完成区）**
- 753 行展开 **45056** 格、唯一 45056、重复 0 = 11×64×64；reserved **183** 行全 `CFXREG`、`arch⇔class` 一致、无 implemented 行用 `CFXREG`。
- `cfx-aliases.txt` 现场：`reg` 展开 829 + `array` 展开 704 = **1533** = `alias-bijection`。
- 抽查 ≥10 行逐条对到真实节：§3.5 cg4 rc0–5/rc6+、§3.6 cg5 rc0–3（rc4+ 保留，旧 rc6/rc7/rc8–rc11 已废）、§3.7 cg6 16×stride4、§3.8 cg7、§4.5 `cfx_ptw cg8 rc4`（regname `—`/HW，bit15=PTWACCERR 在节内）+ rc8/rc9/rc12、§4.10 uart cg32/33 RW、§4.11 `cfx_power_ctrl` WO、§4.6 cache cg8、§4.7 hart cg8/15/16、§4.9 time cg10、§1 cfxha 表 6-14/16-31/**33-34**/35-60 reserved、Kaiwu §3 Tiny 范围与 `cfx_power_ctrl` 未实现。
- 旧编号扫描 `cfx_llc`/`UART0`/`UART1`/cg5 rc8–rc11/`cg8 rc1 async_intr_mask` 全 **0 命中**；`async_intr_mask` 落在现行 `cg15 rc3`（§4.1）。
- 平台计数（本人 awk 重算）：tiny **95/32/626**、vast **570/183**、qemu_user 全 753 `not-applicable`；与完成区一致。

**约束核验**
- 范围：`git status -uall` 仅 4 个新文件 + 本任务书；`Makefile`/`spec/`/`contracts/`/`.tao/contracts/`/引擎 **0 改动**；未提交 git。
- 完成区 7 行 ≤30、无运行期路径；落点与「产出落点」逐项一致。
- `machine.yaml vast.cache=false` 与 `Kaiwu §3.2`/`contract-see §3`（Vast 实现 `cfx5`）**确为冲突**；契约改动须用户确认且超本任务范围 ⇒ **不改、记入待裁定 3 正确**，建议收尾立 issue。
- `cfx61 uart` 待裁定描述与 `contract-see §3`（Vast 范围未列 uart）、§3/§6.3（UART 异步源 cfxha61）、`DADAO-12 §4.10` 一致，披露充分。

**Finding（文档级，不阻断，交 architect 收尾改）**
1. 完成区「三路注入 md5 `476bdfee…`/`37f49e6c…`/`163e5ba3…`」取自旧一轮（基线 `e39761d1…`），与同句「基线/还原 `5c4b0a88…`」不同源；末轮真实值 `54e1c976…`/`6551f385…`/`8b1a8f7d…`。
2. 「1218 条（数组按 1 条计）」口径不准：1218 = 514 条 `reg` 行（含 5 条 cnt=64 各计 1）+ 44 条 `array` 展开 704 ⇒ 应写「`reg` 行按 1 条计」。
3. `cg7 rc48–61` 无条件标 `reserved`，而 §3.8 scratch 窗口 N=2..16 可变（仅复位 N=2 成立）⇒ 建议 README 注明「按复位 N=2 建模」。

**判决：Accepted** —— 验收命令块在本人重跑下全绿、硬约束无违反；finding 1–3 为文档级，按裁定不阻断。

# m20-testcases-075: 同源寄存器用例补齐（册 07-floating-point）

**模块**：testcases
**项目里程碑**：M20
**依赖**：`m20-testcases-073`
**可并行分片**：是（与 074/076 文件不相交）
**预估**：2–3 h
**档位**：中改
**状态**：已验证
**执行环境**：本地

## 背景

`check_inst_same_source` 的 `reg` 缺口里，浮点册占 10 个：

- `07-floating-point/fofma_rrrr_rf.S`、`ftfma_rrrr_rf.S`（TEST_FP4：源 a,b,c —— 需 a==b 或 a==c 等「两个源相同」）
- `fomax_orrr_rf.S`、`fomin_orrr_rf.S`、`forem_orrr_rf.S`、`fosub_orrr_rf.S`、`ftmax_orrr_rf.S`、`ftmin_orrr_rf.S`、`ftrem_orrr_rf.S`、`ftsub_orrr_rf.S`（TEST_FP3：源 a,b）
- （`fosclb_orrr_rf.S`、`ftsclb_orrr_rf.S` 是 `note`（跨 bank），**不在本片**）

## 范围

1. 每个文件补 **1 条**「两源同寄存器、同值」用例（点数 ≤127，点号顺延、fault 段可顺延，保持 1..N 连续唯一）；
2. 期望值按 spec 手算并写注释（浮点特殊值规则须核：`max/min(x,x)=x`；`sub(x,x)=+0`（舍入模式相关须按用例 rm 写）；`rem(x,x)` 的符号/边界；`fma(a,a,c)` = `a*a+c` 按当前 rm 精确舍入；NaN/Inf 不在本例用）；
3. 只改这 10 个 `.S`；**不要**改 `tests/case-ledger.tsv`、`tests/data/inst-signature/*`。

## 验收

- `check_inst_same_source --check` 对本片 10 组不再报 `reg` 缺口；
- 每个改动文件 `run_inst_tiny.py --platforms qemu,gem5,chipyard --only <id>` 实跑 PASS；
- 注入（改错期望）⇒ 该点 FAIL ⇒ `cp`+md5 还原回绿；证据 `run.sh` 正例 PASS；
- 变更集只含 10 个 `.S` + 任务书。

## 约束

不改 spec/契约/版本号；不改驱动/宏；不提交 git；日志 `<任务ID>-<purpose>.log`；主工作树 0 行；禁 `pkill -f`。

## 审阅记录

### 第 1 轮 engineer 自审

**范围**：10 个 `.S` 新增点的逐行期望值/位型/点号/宏语义核对，及证据脚本。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| 证据脚本哨兵正则 `ft?sclb` 匹配不到 `fosclb`（期望 2 实际 1） | ✅已修 | 改为 `(fosclb|ftsclb)_orrr_rf\.S TEST_FPSCLB` | 哨兵 2/2 PASS |
| 注入脚本按行首匹配失败（`.S` 行前有制表符缩进）⇒ 空注入假绿 | ✅已修 | 改为子串匹配 `"TEST_FP3\t22, fo, fomax" in l`，并断言替换行数 == 1 | 注入后 md5 变化、fomax `rc=22` |
| 变更集断言在完成区落盘前必 FAIL（任务书尚未修改） | ✅已修（按序复跑） | 完成区落盘后重跑 | 变更集 10 `.S` + 任务书 PASS |
| fma 取 a==b 同源，宏对 `b==a` 走 `.ifnc` 跳过二次装载 | ❌不修（语义正确） | — | 三平台 PASS，1.5×1.5±c 期望精确 |

**判决**：全部 finding 已处置，转 `待验收`。

### 第 1 轮 reviewer 验收

**重跑记录**（我本人执行，输出/退出码为我自己的终端）：
- 仓库根执行运行期证据目录内的 `run.sh`（默认 qemu）⇒ **rc=0，`ALL CHECKS PASS`**（14 条 check 全 PASS：本片缺口 0、哨兵 2、点号 10、正例 10/10、注入 `rc=22`、还原 md5 `55f8154b…` 相等、变更集 11 文件逐行相等）。
- 在**主工作树**执行同一脚本 ⇒ **rc=2** `refusing to run in the main worktree`（仓库根护栏有效）。
- `run_inst_tiny.py --vectors tests/inst/07-floating-point --platforms qemu,gem5,chipyard` 逐 id 实跑：**我本人 10/10 全跑**（两批 `rc=0`），检查点 34/32/22/22/20/19/21/21/20/19，三平台 rc 全 0、字节数逐槽相等；另核运行期证据目录 `all3.EXIT=0` 与 `all3.log` 10/10（与我自跑一致）。
- `check_inst_same_source --report` ⇒ rc=0，07 册 `26 / 24 / 2 / 482`；`--check` ⇒ rc=1（20 缺口），逐条 grep 本片 10 文件 **0 命中**；`--tsv` 显示 10 组 `both_same=1`（点号 34/22/22/20/19/32/21/21/20/19），07 册仅剩 `fosclb/ftsclb` note 2 条。
- 点号：10 文件 `1..N` 连续唯一、最大 35 ≤127、fault 段顺延（`--scan-only` 逐行 + 我自行抽点号复核）。
- **独立注入（换文件）**：`forem` 第 20 点期望 `0x8000…`→`0x0000…`，`cp` 备份 md5 `884184f0…`、注入后 `6e7f0959…`、跑得 **`[FAIL] 检查点 20 / rc=20`** ⇒ `cp` 还原 md5 `884184f0…` 相等、三平台回绿 rc=0；全片 11 文件 md5 与开跑前快照 `diff` 无差异、`git status` 逐行相同。
- 静态门控：`check-inst-headers` rc=0、`check-inst-macro-scope` rc=0、`check-tests-index` rc=0。

**逐点手算 vs `spec/SimRISC-07`（全一致）**：`fofma` 1.5×1.5+(−1.0)=1.25=`0x3FF4000000000000`、`ftfma` 2.75=`0x40300000`（§2.5 单次舍入、精确⇒不置标志）；`fomax/fomin/ftmax/ftmin` 相等且同号⇒原位型、不置标志（§2.4 第 3/6 条）；`forem/ftrem` 商 n=1 精确零、零余数取被除数符号⇒`−0`、结果恒精确不置 NX（§2.1）；`fosub/ftsub` x−x 精确零、用例 `rm=0`=RNE⇒`+0`（§2.5 零符号：仅 RDN 取 −0）。位型逐个复算：`0x4004…/0xC004…/0x40200000/0xC0200000/0xC014…/0xC0800000/0x400E…/0x3FF4…/0x40300000` 均正确；宏 `TEST_FP3/FP4` 对 `b==a` 走 `.ifnc` 跳过二次装载，同寄存器+同字面值语义成立。

**约束核验**：范围只 10 个 `.S` + 任务书（`git status -uall` 恰 11 行）；`tests/case-ledger.tsv`、`tests/data/inst-signature/` 0 行；主工作树 `tests/` 0 行（主树现有改动均属 m21-gem5-014 / m22-fpga-001 会话）；未提交、未改 spec/契约/驱动宏；未用 `pkill`；证据三相位目录（正例/注入/还原）互不覆盖。

**阻断（供 architect 定夺，非工程师可修）**：L1 `make check-case-ledger` 基线 PASS ⇒ **本分支 FAIL（make rc=2，现场 5939 vs 入库 5929，缺 20 / 多 10 行）**；`check_inst_sig.py --data-only` ⇒ **rc=1**（本片 10 文件槽数 + 输入 sha 漂移）。任务书第 24 行明令 engineer 不得改 ledger/signature，074 任务书已写「主会话合并后统一重生成」⇒ **合入前必须由主会话重生成两处生成物并让 `--data-only` 回绿，否则 L1 常红**。

**次要 finding（不阻断）**：① `run.sh` 注入段只断言 rc≠0，未断言「红在第 22 点」（日志实为 rc=22，我另以 forem 验点号）；② `run.sh` 计数 `10`/`2` 写死（可达 FAIL、非恒真，建议改 `${#IDS[@]}`）；③ 任务书验收写 `--only <id>`，工具实为 `--id <id>`（完成区已披露）。

**判决：Accepted**（验收命令在我重跑下全绿、约束无违反；上述阻断收口项交 architect 终审处置）。

## 完成区

**测试结果**：通过 10/10（qemu、gem5、chipyard 三平台各 10 镜像）；`check_inst_same_source --check` 本片 10 组 reg 缺口 0（全仓仍有 20 个其它册/note 类缺口，不在本片）。
**修改文件**：`tests/inst/07-floating-point/{fofma_rrrr_rf,ftfma_rrrr_rf,fomax_orrr_rf,fomin_orrr_rf,forem_orrr_rf,fosub_orrr_rf,ftmax_orrr_rf,ftmin_orrr_rf,ftrem_orrr_rf,ftsub_orrr_rf}.S`；本任务书。
**验收结果**：
- `check_inst_same_source --check`：本片 0 命中；哨兵 `fosclb/ftsclb` 的 note 缺口 2 条可见，证明检测器已扫本册。
- 10 文件点号 `1..N` 连续且 ≤127（链例 34/32/22/22/20/19/21/21/20/19，另各 1 故障例）。
- `run_inst_tiny.py --vectors tests/inst/07-floating-point --platforms qemu,gem5,chipyard --id <id>`：10/10 PASS（链例 + 故障链，三方签名流逐槽一致）。
- 注入（fomax 第 22 点期望 2.5→3.5）⇒ fomax `rc=22` FAIL ⇒ `cp` 备份还原、md5 对账一致 ⇒ 回绿 PASS。
- 运行期证据目录内的 `run.sh`：正例 PASS + 注入 FAIL；变更集 == 10 个 `.S` + 任务书。
**新发现/坑**：
- `run_inst_tiny.py` 无 `--only`；逐 id 用 `--id <id>`，且必须给 `--vectors tests/inst/07-floating-point`（缺省为 01 册，会报 0 载体 rc=2）。
- 同源判据同时要求「寄存器相同 + 数值实参相同」；`TEST_FP3`/`TEST_FP4` 宏对 `b==a` 用 `.ifnc` 跳过二次装载，故必须写同一寄存器、同一字面值。
- 注入/自检段使用独立 `--work-dir`/`--log-dir` 相位目录，默认段失败现场不被覆盖。
**遗留问题**：无（`fosclb`/`ftsclb` 属 `note` 跨 bank 类，任务书明确不在本片）。

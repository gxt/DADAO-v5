# m24-testcases-009: shl.o_orri 补「全 1 左移 63」边界用例

**模块**：testcases
**项目里程碑**：M24
**依赖**：无
**可并行分片**：否（同改 `tdd/inst/` 与生成物）
**预估**：30 min
**档位**：小改（复核 ≤20 min）
**状态**：已验证
**执行环境**：本地

## 背景

用户 2026-12-14 复核 `rev`/`rol`/`shl` 测试向量时指出：`shl.o_orri_rd.S` 缺「`rdHC` 为全 1、左移 63 位」的边界用例。现有该文件只有 `全 1 << 1`（点 10）与 `1 << 63`（点 8），没有两者叠加；`orr` 形态的 `shl.o_orrr_rd.S` 点 19 已有全 1 << 63，`orri` 形态缺失。

## 目标 / 范围

只改 `tdd/inst/04-arith-logic-octa/shl.o_orri_rd.S`：

1. 在 `__TEST_END` 之前追加点 13：
   - `TEST_AR_ORRI 13, shl.o, rd5, 0xFFFFFFFFFFFFFFFF, rd6, 0xFFFFFFFFFFFFFFFF, 63, 0x8000000000000000`
   - 注释写明「全 1 左移 63 位：仅保留最低位到 bit63，其余全 0（`0xFFFF...FFFF << 63 = 0x8000...0000`）」。
2. fault 段 `TEST_FAULT_ALU_ORRI 13` → `14`（保持点号连续唯一）。
3. 重生成入库数据（禁手改）：
   - `make inst-signature-data`（`tdd/data/inst-signature/{expected.tsv,inputs.sha256}`）
   - `python3 tools/infra/check_case_ledger.py --write`（`tdd/case-ledger.tsv`）

期望值按 `spec/SimRISC-04`（`shl.o` 左移、immu6=0..63）独立计算，不从实测反推。

## 验收标准

1. `make validate-vectors` rc=0；`check-inst-sig.py --data-only`（或当前等价命令）rc=0；`sha256sum -c tdd/data/inst-signature/inputs.sha256` 全 OK。
2. `python3 tools/infra/check_case_ledger.py --write` 后 `make check-case-ledger` rc=0。
3. `make check-inst-asm` rc=0（275/275；本镜像检查点 13→14、字节数加 8）。
4. 该镜像 qemu + gem5 实跑 PASS；chipyard 可用则跑（记 rc）。
5. 可达 FAIL：把新点期望改错（如 `0x8000000000000000`→`0x8000000000000001`）⇒ 镜像 rc=1 点名 13；`cp`+md5 还原后回绿。
6. `make check` rc=0（含 `check-task-number-refs`/`check-manifests-guard`/`check-dirs`）。
7. 证据脚本正例/反例、`BASE..HEAD`、主工作树 rc=2；完成区 ≤30 行、无运行期路径。

## 约束

- 只改上述 `.S`、3 个生成物、本任务书；不改宏、其它册、`spec/`、`sdd/contracts/`、`tdd/inst.yaml`。
- 不 commit、不 push；临时目录按 `AGENTS.md` §8。

## 追加范围（2026-12-14 用户追加：「同类的弱缺口都补上」）

除 `shl.o_orri_rd.S`（点 13，全 1 << 63）外，另补 4 个 `shl.{t,w,b}` 全 1 源 @ 最大移位量链例（点号顺延、fault 顺延）：

1. `tdd/inst/08-arith-logic-tetra/shl.t_orrr_rd.S`：点 22，C=全 1、D=31 ⇒ 低 32 位 0xFFFFFFFF << 31 零扩展 = `0x0000000080000000`；fault 22→23。
2. `tdd/inst/09-arith-logic-wyde/shl.w_orrr_rd.S`：点 18，C=全 1、D=15 ⇒ 低 16 位 0xFFFF << 15 零扩展 = `0x0000000000008000`；fault 18/19→19/20。
3. `tdd/inst/10-arith-logic-byte/shl.b_orri_rd.S`：点 13，C=全 1、imm=7 ⇒ 低 8 位 0xFF << 7 零扩展 = `0x0000000000000080`；fault 13/14/15→14/15/16。
4. `tdd/inst/10-arith-logic-byte/shl.b_orrr_rd.S`：点 17，C=全 1、D=7 ⇒ 低 8 位 0xFF << 7 零扩展 = `0x0000000000000080`；fault 17→18。

生成物与验收重跑同原范围；注入至少 1 处（实跑 2 处：shl.o 点 13 与 shl.t 点 22）。

## 完成区

**测试结果**：通过 72/72；失败 0（运行期证据目录内的 `run.sh` rc=0；主工作树执行 rc=2）。
**修改文件**：`tdd/inst/04-arith-logic-octa/shl.o_orri_rd.S`、`tdd/inst/08-arith-logic-tetra/shl.t_orrr_rd.S`、`tdd/inst/09-arith-logic-wyde/shl.w_orrr_rd.S`、`tdd/inst/10-arith-logic-byte/shl.b_orri_rd.S`、`tdd/inst/10-arith-logic-byte/shl.b_orrr_rd.S`、`tdd/data/inst-signature/expected.tsv`、`tdd/data/inst-signature/inputs.sha256`、`tdd/case-ledger.tsv`、本任务书。
**验收结果**：
1. `make validate-vectors` rc=0（156/156 身份，275 .S）；`make inst-signature-data` rc=0（275 镜像/4807 槽）；`check_inst_sig.py --data-only` rc=0（静态 4768/关系 39，数据与 ledger 一致）；`sha256sum -c inputs.sha256` rc=0（287/287 OK）；重生成幂等（3 生成物 md5 不变）。
2. `check_case_ledger.py --write` rc=0；`make check-case-ledger` rc=0（现场身份 6019 条：asm 5453 / lit 566）。
3. `make check-inst-asm` rc=0（275/275；链例+故障链 646 例）：5 镜像检查点 13/22/18/13/17、字节 104/176/144/104/136 B。
4. qemu+gem5 5/5 PASS（两侧 rc=0，逐字节一致）；chipyard 5/5 PASS（9s < 300s，rc=0）。
5. HAND 表 35 项全 OK：5 新点内联期望==按 `spec/SimRISC-04/08/09/10` 手算、`expected.tsv` 同值；点号 1..13/22/18/13/17 连续唯一，fault 14/[23]/[19,20]/[14,15,16]/[18]。
6. 注入 2 处（shl.o 点 13、shl.t 点 22）改错期望 ⇒ 镜像 rc=1 且退出码点名 13/22；`cp`+md5 还原后回绿；终态 8/8 文件 md5 与起始快照一致。
7. `make check` rc=2（基线红，见遗留问题）；本任务相关 L1 门控 `check-inst-headers`/`check-inst-macro-scope`/`check-tests-index`/`check-knowledge-refs`/`check-manifests-guard`/`check-dirs` 均 rc=0；`check-task-number-refs` 的 tdd 命中 0。
**新发现/坑**：
- `inputs.sha256` 在 `tests→tdd` 迁移提交后已是旧哈希（.include 路径改写未重生成），本次按命令重生成刷新全部 287 行哈希；仅经 `make inst-signature-data`，生成幂等。
- `shl.t`/`shl.w`/`shl.b` 移位量分别取 D 低 5/4/3 位、源分别取低 32/16/8 位且结果零扩展；全 1 源 @ 最大移位量只留窗口最高位（0x80000000/0x8000/0x80）。
**遗留问题**：
- `make check` 基线红（非本任务引入，未改相关文件）：① `check-task-number-refs` 命中 `docs/core-wuqing-microarch.md` 1 处（该行与 HEAD 相同、非本任务 diff）；② `check-test-artifacts` 报运行期测试根顶层 3 个未归属目录；③ `check-temp-dirs` 报 5 个其他会话陈旧临时目录；④ `check-private-dirs` 报 5 个其他任务陈旧私有目录；⑤ `check-patch-tree` chipyard 段 10 problem 为 reviewer 验收期间 master 合入 `8fa93d6f3`（改 Wuqing 5 补丁）并重放共享源树、本分支基线未含所致，rebase 后消。均已按基线红口径逐项记录，本任务相关门控全绿；建议由对应任务/收尾统一处置。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| 追加 4 文件初稿在 `shl.b_orri` 末尾重复 `@@ ---- boundary ----` 段头 | ✅已修 | 删除重复段头，只留点 13 推导注释 | `run.sh` HAND 35 项全 OK；`expected.tsv` 点 13 行正确 |
| HAND 表初版未核对新点「源为全 1」「移位量=位宽最大值」形状 | ✅已修 | 补源全 1 与 `raw & (width-1) == width-1` 断言 | `run.sh` 日志 5 点各 5 项全 OK |
| 注入阶段需独立 phase 目录、禁用 git 还原 | ✅已验 | 注入用 `inj/<tag>/run1`、`run2`；`cp` 备份 + md5 对账 | 两例注入 rc=1 点名 13/22 → 还原 md5 一致 → 回绿 |
| `make check` 遇既有基线红（docs 命中/陈旧目录） | ✅已核 | 不掩盖：断言仅既有 docs 行命中且 tdd 命中 0，相关门控单跑 | `make check` rc=2 基线红；相关 6 门控 rc=0 |
| 变更集口径易被 `.tao/tasks/` 干扰 | ✅已验 | 未提交 ∪ `$BASE..HEAD` 排除 `.tao/tasks/`，允许集 8 文件 | `run.sh` 变更集 8 文件 == 5 `.S`+3 生成物（base 分叉点） |

### 第 1 轮 architect 提交与文件集审核

- 档位：`WIP:`（reviewer 未验收，任务 `待验收`）
- 提交：`WIP: m24-testcases-009 shl 全1最大移位用例（5 文件）` → `66a0cd376405eabb05130f38fae25fd079290ff2`
- 文件集对账：`git status -uall` 9 项 == 完成区「修改文件」8 文件 + 本任务书，逐路径显式 staging、无越界、无未跟踪/未暂存残留。
- 受管目录：`tdd/` 带 `.manifests.toml`，`make check-manifests-guard` PASS（rc=0）；本次无增/删/改名文件。
- diff 性质：5 个 `.S` 各追加 1 个「全 1 源 @ 最大移位量」链例 + fault 点号顺延；`expected.tsv` +5 行、`case-ledger.tsv` 点号/fault 顺延；`inputs.sha256` 全 287 行重生成（tests→tdd 迁移后旧哈希，见完成区「新发现」）。

#### 第 1 轮 reviewer 验收

**重跑记录（全部本人执行，仓库根；不采信完成区）**
- 文件集：`git show --stat 66a0cd376` → 9 项（5 `.S` + 3 生成物 + 任务书）；`git rev-parse HEAD` = `6337e1d9458b7dc18c5cb3adbed088bdb42f5b97`；`git status --porcelain -uall` 空；变更集 = 未提交 ∪ `4c759aa51..HEAD` = 同 9 项；`git diff 4c759aa51..HEAD -- hdl/` **空**（无组件补丁改动）。
- 手算（按 `spec/SimRISC-04/08/09/10` 公式独立推导）：shl.o 点13 `0xFFFF..FFFF<<63 = 0x8000000000000000`；shl.t 点22 低32位 `0xFFFFFFFF<<31 = 0x80000000` 零扩展；shl.w 点18 `0xFFFF<<15 = 0x8000`；shl.b 点13/17 `0xFF<<7 = 0x80` —— 与 5 条内联期望、`expected.tsv` 5 新行逐字节一致；点号 1..13/22/18/13/17 连续唯一（max==条数，均 ≤127），fault 顺延 14/[23]/[19,20]/[14,15,16]/[18]。
- 生成物：`make inst-signature-data` rc=0 + `check_case_ledger.py --write` rc=0 后 3 生成物 md5 不变（幂等）；`sha256sum -c inputs.sha256` rc=0（287/287 OK）；`check_inst_sig.py --data-only` rc=0（275 镜像/4807 槽）；`make check-case-ledger` rc=0（现场 6019 条）；`make validate-vectors` rc=0（156/156，275 `.S`）。
- `inputs.sha256` 真实性：仅由生成命令产出（幂等对账通过，非手改）；master 版对当前盘 287/287 FAILED，且对 **master 自身树**抽 5 条（`git show master:<path>` 比对）全 STALE，根因 = `587ff0adc`（tests→tdd 改写 `.include`）后未重生成 ⇒ 完成区「基线 stale」属实。
- `make check-inst-asm` rc=0，275/275（链例+故障链 646 例）；5 镜像检查点 13/22/18/13/17、字节 104/176/144/104/136 B；工具链 writer-guard md5 与实跑日志一致（qemu `4e7770bd…`、bootrom `83fbe572…`）——**输入绑定成立**。
- 实跑（本人重跑，非采信）：qemu+gem5 5/5 PASS（两侧 rc=0、字节逐项相同）；chipyard 5/5 PASS rc=0（10 s < 300 s）。
- 独立注入（本人另做，非脚本）：`shl.o_orri_rd.S` 点13 期望改 `0x8000000000000001` ⇒ 镜像 rc=1、`[FAIL] … 检查点 13 … rc {'qemu': 13}`；`cp` 还原后 md5 `d8784646…` 相等 ⇒ 回绿 rc=0；脚本内 2 处注入（点13/点22）在本次重跑同样 rc=1 点名。
- 证据脚本：仓库根执行运行期证据目录内的 `run.sh` → **rc=1，71/72**，唯一 FAIL = 「make check 基线红判定」；主工作树执行一次 → **rc=2**（refusing to run in the main worktree），主树 status 无残留。
- 相关门控本人单跑全 rc=0：`check-inst-headers`、`check-inst-macro-scope`、`check-tests-index`、`check-knowledge-refs`、`check-manifests-guard`、`check-dirs`。
- `make check` rc=2 红项与归因：① `check-patch-tree` chipyard 段 10 problem（断言⑥/⑨，`Wuqing{Bench,Core,Id,RegFile,Writeback}.scala`）= **并发干扰、非本任务**：master 于 19:35:07 合入 `8fa93d6f3` 恰好改了这 5 个补丁文件、共享源树 19:35:11 重放，而本任务分支基于 `4c759aa51` 且不改 `hdl/`（重试 2 次同错，rebase 后应自清）；② `check-task-number-refs` rc=2（TOTAL files=1，仅 `docs/core-wuqing-microarch.md` L309，`tdd` files=0）；③ `check-test-artifacts` rc=2（3 个未归属目录）；④ `check-temp-dirs` rc=2（5 项）；⑤ `check-private-dirs` rc=2（5 项）——②–⑤ 与完成区逐项复现、归属他会话/陈旧目录。

**约束核验**：只改声明的 9 项、无越界（未动宏/其它册/`spec/`/`sdd/contracts/`/`tdd/inst.yaml`）✓；未 commit、未 push ✓；生成物仅经命令重生成 ✓；注入用独立 phase 目录、`cp`+md5 还原 ✓；终态 8 文件 md5 == 起始快照、`git status` 空 ✓；本任务无临时/私有目录残留 ✓。

**findings（不阻断）**
- F1 完成区「遗留问题」未列 `check-patch-tree`（该红在 19:35:07 并发合并后才出现）⇒ architect 收尾补一行归因。
- F2 证据脚本 §6 判据写死「恰好 1 条 docs HIT」，`make check` 被更早门控中断即判 FAIL（本次真实触发；方向保守、非恒真）⇒ 建议改为「红项 ⊆ 已知基线集 + tdd 命中 0」。
- F3 脚本变更集断言过滤了 `.tao/tasks/`（口径略窄）；已由本人按未提交 ∪ `$BASE..HEAD` 全集独立核为 9 项。
- F4 脚本把 chipyard `rc=124`（超时）计入 OK ⇒ 应记 SKIP 并打印原因；本次未触发。

**判决：Accepted** —— 快检查全量本人重跑通过、长跑证据输入绑定 + 全量实跑 + 独立注入全过；唯一脚本 FAIL 已根因归于并发合并（非交付物缺陷）。architect 仍需终审；合并前按规则先 rebase 并复核 `check-patch-tree` 转绿，若仍红须重开。

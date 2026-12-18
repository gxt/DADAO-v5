# m24-testcases-014: 补齐 br.* 分支测试边界与注释

**模块**：testcases
**项目里程碑**：M24
**依赖**：无
**可并行分片**：否（同改 `tdd/inst/06-control-flow/` 与签名/台账生成物）
**预估**：30–60 min
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地

## 背景

用户 2026-12-18 复核 `br.eq`、`br.n`、`br.ne`、`br.nn`、`br.np` 测试向量时指出：

1. `tdd/inst/06-control-flow/br.eq_rrii_rd.S` 第 86 行注释写 `imms12 = ±2048` 错误，`imms12` 为 12 位有符号数，应为 `-2048 ~ +2047`（字节偏移 `-0x2000 / +0x1FFC`，即 `-8192 / +8188`；现有代码已用这两个边界值，仅注释错）。
2. `tdd/inst/06-control-flow/br.ne_rrii_rd.S` 只有 `imms12` 最大负偏移边界（`-2048` ⇒ `-0x2000`），缺最大正偏移边界（`+2047` ⇒ `+0x1FFC`）。
3. `tdd/inst/06-control-flow/br.n_riii_rd.S`、`br.nn_riii_rd.S`、`br.np_riii_rd.S` 只有 `imms18` 最大负边界（原始编码故障例 `imms18 = -0x20000` ⇒ `rb0 - 0x80000` 取指 `CFXMEM`），缺 `imms18` 最大正边界（`+0x1FFFF` ⇒ `+0x7FFFC`）。
4. 用户 2026-12-18 确认「同类缺口一并补齐」：枚举全部 `br.*` 后发现 `br.z_riii_rd.S`、`br.nz_riii_rd.S`、`br.p_riii_rd.S`、`br.z_riii_rb.S`、`br.nz_riii_rb.S` 同样只有 `imms18` 最大负边界、缺最大正边界，一并补齐。

真源：`sdd/spec/SimRISC-06-控制流.md`（`Addr = rb0 + (SX(imms) << 2)`；`imms12` 12 位有符号、`imms18` 18 位有符号）与 `sdd/data/opcodes.yaml`（格式 `riii`：opc[31:24] / rdHA 或 rbHA[23:18] / imms18[17:0]，signed）。小机器主 SRAM 256 KiB（`MAIN_SRAM_BASE + 0x40000`），`imms18` 最大正字节偏移 `+0x7FFFC` 从 `ENTRY` 附近起跳必越过 SRAM 上界 ⇒ 取指 `CFXMEM`，故与现有最大负边界同型用 `TEST_FAULT_CF1` 故障例验证。

## 目标 / 范围

只改以下 10 个 `.S` 与生成物，不改宏、`inst.yaml`、`inventory.md`、spec/contracts：

1. `br.eq_rrii_rd.S`：第 86 行注释改为准确的有符号范围表述（`imms12 = -2048 ~ +2047`，字节 `+8188 / -8192` 或 `+0x1FFC / -0x2000`）；数据行/用例/点号不变。核对同册无其它 `±2048` 等错误范围注释（只改本任务涉及的 `br.eq` 行）。
2. `br.ne_rrii_rd.S`：按 `br.eq_rrii_rd.S` 的边界槽位布局补 `imms12` 最大正偏移边界（`+2047` ⇒ `+0x1FFC`），分支落在钉住槽位并用 `__PREP_LAND_JUMP`/`__CHECK_RD` 核对落点 `ENTRY + 0x3BFC`（例如分支槽 0x1C00、落点 0x3BFC；与现有最大负偏移 `-0x2000` 双向覆盖）。链例点号连续唯一（1..14，承接原 1..12 并将原负边界/新增正边界定为 13/14，或等价连续编号）；原 fault 点号顺延为 15，不得与链例重号。`.text` 仍 ≤0x4000。
3. 以下 8 个 `riii` 分支 `.S` 各补 1 个 `imms18` 最大正边界故障例（在现有最大负边界故障例之后，`TEST_FAULT_CF1`，条件寄存器 `rd1`/`rb1` 取本指令「条件成立」侧值，编码 `opc | (1<<18) | 0x1FFFF`，期望 `CFXMEM`；注释写明 `imms18 = +0x1FFFF ⇒ +0x7FFFC` 越过 256 KiB SRAM 上界）：
   - `br.n_riii_rd.S`：opc `0x68` ⇒ 编码 `0x6805FFFF`；条件 `rd1 = 0xFFFFFFFFFFFFFFFF`（负）。
   - `br.nn_riii_rd.S`：opc `0x69` ⇒ 编码 `0x6905FFFF`；条件 `rd1 = 0x0000000000000001`（非负）。
   - `br.z_riii_rd.S`：opc `0x6A` ⇒ 编码 `0x6A05FFFF`；条件 `rd1 = 0x0000000000000000`（零）。
   - `br.nz_riii_rd.S`：opc `0x6B` ⇒ 编码 `0x6B05FFFF`；条件 `rd1 = 0x0000000000000001`（非零）。
   - `br.p_riii_rd.S`：opc `0x6C` ⇒ 编码 `0x6C05FFFF`；条件 `rd1 = 0x0000000000000001`（正）。
   - `br.np_riii_rd.S`：opc `0x6D` ⇒ 编码 `0x6D05FFFF`；条件 `rd1 = 0x0000000000000000`（非正）。
   - `br.z_riii_rb.S`：opc `0x72` ⇒ 编码 `0x7205FFFF`；条件 `rb1 = 0x0000000000000000`（零）。
   - `br.nz_riii_rb.S`：opc `0x73` ⇒ 编码 `0x7305FFFF`；条件 `rb1 = 0x0000000000000001`（非零）。
   每文件故障例点号保持 1..N 连续唯一、原负边界点号不动或仅按末尾追加顺延，新正边界点号 = 原负边界点号 + 1；全部 ≤127。
4. 重生成入库数据（禁手改）：
   - `make inst-signature-data`（更新 `tdd/data/inst-signature/{expected.tsv,inputs.sha256}`）
   - `python3 tdd/tools/check_case_ledger.py --write`（必要时更新 `tdd/case-ledger.tsv`）；若现场派生无变化则记录未变。
   期望值按 `sdd/spec/SimRISC-06` 独立推导（不从模拟器实测反推）。

## 验收标准

1. 10 个 `.S` 的改动均为用户点名项 + 已确认的同类 `riii` 最大正边界补齐；点号连续唯一、fault 链可走通；无任务号/运行期路径/辩解型注释（遵循 `AGENTS.md` §9）。
2. `make inst-signature-data` 幂等（重跑后生成物 md5 不变）；`python3 tdd/tools/inst/check_inst_sig.py --data-only` rc=0；`sha256sum -c tdd/data/inst-signature/inputs.sha256` 全 OK；`make validate-vectors` rc=0；`make check-case-ledger` rc=0。
3. `make check-inst-asm` rc=0（全部 275/275 镜像，QEMU；受影响 10 镜像的新检查点/故障链全绿，记录检查点数与字节数）。
4. 受影响 10 个镜像在 `qemu`、`gem5`、`chipyard` 三平台实跑 PASS（`tdd/ee-tiny/run_inst_tiny.py --vectors tdd/inst/06-control-flow --id <受影响 id> --platforms chipyard,qemu,gem5`；若某平台环境不可用，保留现场并如实记录原因与替代证据，不得伪报 PASS）。
5. 可达 FAIL 注入（独立 phase 目录；`cp`+md5 还原、`git diff --name-only` 非空确认）：
   - `br.ne` 最大正偏移落点期望改错 ⇒ 对应镜像失败并点名该检查点；
   - 至少一个 `riii` 最大正边界故障例把条件寄存器初值改为「不成立」侧（或改错原编码使异常不符）⇒ 镜像失败并点名该故障点；
   - 还原后回绿，md5 对账一致。
6. 一键证据脚本落运行期证据目录内的 `run.sh`：默认段与注入段均 rc=0；主工作树执行拒绝 rc=2；变更集 = 未提交 ∪ `$BASE..HEAD`（`BASE=$(git merge-base HEAD master)`）仅含本任务声明文件。
7. 门控 rc=0：`check-inst-headers`、`check-inst-macro-scope`、`check-tests-index`、`check-knowledge-refs`、`check-dirs`、`check-manifests-guard`、`check_task_number_refs.py --check`、`check_milestone_residue.py --check`、`make check`（既有基线红按逐行 diff 归因，非本任务引入须写明）。完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮 engineer 自审写入本任务书。

## 约束

- 允许改：上述 10 个 `.S`、`tdd/data/inst-signature/{expected.tsv,inputs.sha256}`、`tdd/case-ledger.tsv`（若现场派生变化）、本任务书；不改宏/其它册/`tdd/inst.yaml`/`inventory.md`/`sdd/spec`/`sdd/contracts`/RTL。
- 不 commit、不 push；临时目录按 `AGENTS.md` §8；注入还原禁 `git checkout/restore/stash`。
- 若 `br.ne` 新增边界后 `.text` 布局冲突或点号超限，先按 `tests_inst_tiny.lds` 断言定位并调整槽位，不放松断言。

## 完成区

**测试结果**：通过 69/69（运行期证据目录内的 `run.sh` 默认段+注入段 rc=0）；失败 0。
**修改文件**：`tdd/inst/06-control-flow/br.eq_rrii_rd.S`（范围注释）、`tdd/inst/06-control-flow/br.ne_rrii_rd.S`（补 imms12 最大正偏移边界与点号顺延）、`br.n_riii_rd.S`/`br.nn_riii_rd.S`/`br.z_riii_rd.S`/`br.nz_riii_rd.S`/`br.p_riii_rd.S`/`br.np_riii_rd.S`/`br.z_riii_rb.S`/`br.nz_riii_rb.S`（各补 imms18 最大正边界故障例）；重生成 `tdd/data/inst-signature/{expected.tsv,inputs.sha256}`、`tdd/case-ledger.tsv`；本任务书。
**验收结果**：运行期证据目录内的 `run.sh` 默认段+注入段 rc=0；静态 oracle 独立派生 PASS；受影响 10 镜像 `chipyard,qemu,gem5` 10/10 PASS（检查点/字节：br.eq 14/112B、br.ne 14/112B、br.n/br.nn 13/104B、其余 6 镜像 12/96B）；`make check-inst-asm` 275/275 PASS；`check_inst_sig --data-only`、`sha256sum -c inputs.sha256`、`validate-vectors`、`check-case-ledger` 与指定 L1 门控全 rc=0；`make check` 唯一既有基线红为 `check-patch-tree`（chipyard 20 problems，与 `$BASE` 快照逐行 diff 为空，非本任务引入）；注入 H1（br.ne 落点期望改错 ⇒ rc=14 点名检查点 14）、H2（br.n 最大正边界故障初值改不成立侧 ⇒ rc=15 点名故障点 15）、H3（错编码 ⇒ 静态 oracle 红）均 `cp`+md5 还原回绿；主工作树拒绝 rc=2；变更集=未提交∪`$BASE..HEAD` 仅含声明文件。
**新发现/坑**：① `make inst-signature-data` 同步刷新基线已漂移的两项输入哈希（`inst_test.inc`、`cfx2rd_crrr_cfx.S`，前序注释清理后未重生成），`expected.tsv` 对应无变化；② br.ne 负边界分支槽改为 0x3C10/落点 0x1C10，避让正向落点 0x3BFC 起 12 B 落点代码；③ `make -k check` 另报 `check-temp-dirs`/`check-private-dirs` 其他任务陈旧目录（非本任务目录）。
**遗留问题**：无。

## 审阅记录

### 第 1 轮 engineer 自审

- 逐行核对 10 个 `.S`：br.eq 仅改范围注释；br.ne 正/负边界槽位落点互不重叠、点号 1..15 连续、fault 顺延 15；8 个 riii 故障例新点=旧点+1、条件寄存器取 SimRISC-06 成立侧值、编码 `opc|(1<<18)|0x1FFFF`；注释仅写契约/边界事实，无任务号/日期/辩解句。
- 生成物按 `make inst-signature-data` / `check_case_ledger.py --write` 重生成并验证幂等；`expected.tsv` 仅 br.ne 槽 13/14 变化，`inputs.sha256` 含 10 个 `.S` 与 2 项基线漂移输入，`sha256sum -c` 全 OK。
- 防造假：证据脚本静态 oracle 从 spec/opcodes 独立派生（非 `.S` 自比）；注入均验证 md5/diff/`git diff --name-only` 非空，`cp`+md5 还原并比对整仓 diff 一致；主工作树拒绝 rc=2；指定 L1 门控全 rc=0，`make check` 仅 `check-patch-tree` 既有基线红且与 `$BASE` 快照逐行 diff 为空。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 br.ne 正向落点代码占 0x3BFC..0x3C08，与旧负向分支槽 0x3C00 冲突 | ✅已修 | 负向分支槽改 0x3C10、落点 0x1C10（同 br.eq 布局），check 13/14 对应 | 三平台 10/10 PASS；H1 注入 rc=14 |
| F2 br.ne 原 fault 点 14 与新增检查点 14 重号 | ✅已修 | fault 顺延 15、标签 `__rsvd15` | `--scan-only` 点号 1..15 连续；`check-inst-asm` 275/275 PASS |
| F3 riii 正边界故障例需保持点号连续且条件成立侧/编码正确 | ✅已修 | 新点=旧点+1，按 SimRISC-06 取成立侧值，编码 `opc|(1<<18)|0x1FFFF` | 静态 oracle 全 PASS；H2/H3 注入红→还原绿 |
| F4 `inputs.sha256` 基线两项输入哈希漂移 | ✅已修 | 重生成刷新 `inst_test.inc`/`cfx2rd_crrr_cfx.S` 哈希 | `sha256sum -c` 全 OK；`--data-only` rc=0 |

判决：所有 finding 已修，无未修项；状态置 `待验收`。

### 第 1 轮 architect 提交与文件集审核

- 档位：WIP（reviewer 尚未验收）。
- 提交号 H1：`99ca7dd06e4756ba2538b2caa31f4d856ecb6a32`。
- 文件集对账：`git status --short -uall` / `git diff --stat 4f8aeae27` 变更集 = 14 文件，与完成区「修改文件」声明逐项一致（10 个 `tdd/inst/06-control-flow/br.*.S` + `tdd/data/inst-signature/expected.tsv` + `tdd/data/inst-signature/inputs.sha256` + `tdd/case-ledger.tsv` + 本任务书），无漏提/多提/越界（未触及宏/spec/contracts/其它册/`inst.yaml`/`inventory.md`）。
- 门控：`make check-manifests-guard` rc=0（该目录无增删改名）；`make check-knowledge-refs` rc=0（追加后实跑确认）。

### 第 1 轮 reviewer 验收

**重跑记录**（均在任务 worktree 根执行，真实退出码）：

- `make inst-signature-data` rc=0，重跑前后 `expected.tsv`/`inputs.sha256`/`case-ledger.tsv` md5 不变（幂等）。
- `python3 tdd/tools/inst/check_inst_sig.py --data-only` rc=0（275 镜像 / 4808 槽，数据与 case-ledger 对账一致）。
- `sha256sum -c tdd/data/inst-signature/inputs.sha256` rc=0，287 行全 OK。
- `make validate-vectors` rc=0（156/156 m1 identities covered）。
- `make check-case-ledger` rc=0（现场身份 6028 条，清单 == 现场派生）。
- `make check-inst-asm` rc=0（275/275 镜像通过；受影响 10 镜像 PASS 行 10 条：br.eq 14/112B、br.ne 14/112B、br.n 13/104B、br.nn 13/104B、其余 6 镜像 12/96B）。
- 受影响 10 镜像三平台 `run_inst_tiny.py --vectors tdd/inst/06-control-flow --id ... --platforms chipyard,qemu,gem5` rc=0，10/10 PASS（三平台字节数一致）。
- L1 门控：`check-inst-headers`/`check-inst-macro-scope`/`check-tests-index`/`check-knowledge-refs`/`check-dirs`/`check-manifests-guard` 全 rc=0；`check_task_number_refs.py --check` rc=0（0 hits）；`check_milestone_residue.py --check` rc=0（0 hits）。
- `make check` rc=2，唯一红为 `check-patch-tree: 20 problem(s)`；基线归因：`git archive $BASE` 建基线树跑 `check_patch_tree.py` rc=1，与当前树 stderr 逐行 diff 为空（0 行），非本任务引入。
- 运行期证据目录内的 `run.sh` 默认段+注入段 rc=0（69 checks PASS）；主工作树执行拒绝 rc=2（"refusing to run in the main worktree"）。
- 独立注入（reviewer 自选）：改 `br.z_riii_rb.S` 点 14 条件初值 `0x0000000000000000`→`0x0000000000000001`（br.z 成立侧改不成立侧），重跑 `run.sh` rc=1（static assertions FAIL、三平台 9/10、check-inst-asm 274/275）；`cp`+md5 还原（md5 `acd0611af7c78486da0b09611c0b6a71` 一致），重跑 `run.sh` rc=0（69 checks PASS）。
- 快照对账：验收前后 `git status --porcelain -uall` 空、`git diff --name-only` 空；变更集 = `$BASE..HEAD` = 14 文件，与完成区「修改文件」声明逐项一致（10 个 `br.*.S` + `expected.tsv` + `inputs.sha256` + `case-ledger.tsv` + 本任务书），无越界。
- 提交号核对：H1 `99ca7dd06e4756ba2538b2caa31f4d856ecb6a32` 存在且为任务改动提交；BASE `4f8aeae27509e7ae1e175380e7ef58cff4594260` 正确。

**约束核验**：

- 10 个 `.S` 改动均为用户点名项 + 已确认同类 `riii` 最大正边界补齐：br.eq 仅改范围注释（`-2048 ~ +2047`）；br.ne 补 `imms12` 最大正偏移边界（`+2047`⇒`+0x1FFC`，槽 0x1C00→落点 0x3BFC）并顺延 fault 点号 15；8 个 `riii` 各补 `imms18` 最大正边界故障例（编码 `opc|(1<<18)|0x1FFFF`、条件成立侧初值、期望 CFXMEM）。点号连续唯一（br.ne 1..15、riii 1..N），全部 ≤127。
- 生成物按 `make inst-signature-data` / `check_case_ledger.py --write` 重生成，幂等；期望值按 `sdd/spec/SimRISC-06` 独立推导（`Addr = rb0 + (imms << 2)`），非模拟器实测反推。
- 无任务号/运行期路径/辩解型注释（`check_task_number_refs.py --root .` 0 hits；diff 新增行无任务号）。
- 未改宏/其它册/`inst.yaml`/`inventory.md`/`sdd/spec`/`sdd/contracts`/RTL；未 commit/push。

**findings**：

- F1（环境干扰，非交付物缺陷）：注入还原后首次重跑 `run.sh` 因并发 writer-guard 拒绝（另一 qemu 构建进程活跃）与 busybox 源树瞬时未跟踪文件导致 14 项 FAIL；确认进程已退出、源树已清后重试（第 2 次）rc=0（69 checks PASS）。已记录重试次数，未以重试掩盖根因。
- F2（既有基线红）：`make check` 的 `check-patch-tree` 20 problems 为基线红，逐行 diff 为空，非本任务引入。

**判决：Accepted**。快检查全量重跑通过；长跑证据（三平台 10 镜像）输入绑定一致、抽样重跑 PASS、独立注入红→还原绿；约束无违反。

### 第 1 轮 architect 交叉复核

- 变更集核对：`git diff --name-only $BASE..HEAD`（`$BASE=4f8aeae27509e7ae1e175380e7ef58cff4594260`）＝ 14 文件，与完成区「修改文件」声明逐项一致（10 个 `tdd/inst/06-control-flow/br.*.S` + `tdd/data/inst-signature/expected.tsv` + `inputs.sha256` + `tdd/case-ledger.tsv` + 本任务书），无漏提/多提/越界。
- 关键改动抽查：br.eq 仅改范围注释（`imms12 = -2048 ~ +2047`）；br.ne 补 imms12 最大正边界（槽 0x1C00→落点 0x3BFC）并负向槽改 0x3C10/落点 0x1C10、fault 顺延 15；br.n/br.z_riii_rb 各补 imms18 最大正边界故障例（编码 `0x6805FFFF`/`0x7205FFFF`、条件成立侧、期望 CFXMEM），编码 `opc<<24 | 1<<18 | 0x1FFFF` 与 `sdd/spec/SimRISC-06` 真源一致。
- 门控抽查（均 rc=0）：`make check-knowledge-refs`（0 具体 `.work/**` 引用、0 悬空小节级互指）、`python3 sdd/flow/check_task_number_refs.py --check`（0 hits）、`python3 sdd/flow/check_milestone_residue.py --check`（0 hits）、`make check-manifests-guard`（10 清单双向集合 + sha256 全符）。
- 非阻断 findings 已披露：F1 并发环境干扰（writer-guard 拒绝重跑已记录重试次数）、F2 `make check` 的 `check-patch-tree` 20 problems 既有基线红（逐行 diff 为空）。交叉复核期间另观察到 gate-lock 曾被并发 `make check`（stale）短暂持有，复核命令均正常获取后 rc=0。
- 验收标准 1–7 逐条有 reviewer 真实退出码/三平台字节数/注入红→还原绿/快照对账支撑，无遗漏、无过松。

**判决：Accepted**。

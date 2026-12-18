# m24-testcases-014: 补齐 br.* 分支测试边界与注释

**模块**：testcases
**项目里程碑**：M24
**依赖**：无
**可并行分片**：否（同改 `tdd/inst/06-control-flow/` 与签名/台账生成物）
**预估**：30–60 min
**档位**：中改（复核 ≤40 min）
**状态**：待开始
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

（待填写）

## 审阅记录

（待填写）

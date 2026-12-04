# m20-testcases-057: platforms 迁 profiles

**模块**：testcases
**项目里程碑**：M20
**依赖**：无
**可并行分片**：否（单点：`tests/inst.yaml` + `tests/arch.yaml` + `check_tests_index.py` + `run_arch.py` + 三处文档，单一写者强串行；同改 `check_tests_index.py` 与两份清单，无法按册/按用例切片）
**预估**：6–8 h
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**执行环境**：本地

## 背景

`discussing.md` N15（用户 2026-12-04 裁定 B）：

- `m15-infra-001` 已把机型/引擎/套件真源迁到 `contracts/{machine,exec-envs,tests-matrix}.yaml`，但 `tests/inst.yaml` / `tests/arch.yaml` 仍各自保留 `platforms:` 字段，与 `exec-envs.yaml` 的 `engines` 语义重叠。
- 裁定：废弃 `platforms:`，改 per-case `profiles:`（取值 `tiny` / `vast` / `user`），**逐条重判 `system`，不做批量映射**。

## 目标 / 口径（N15 裁定 B）

`profiles:` 语义（真源 = `contracts/exec-envs.yaml`，**只读**）：

- `tiny`：Kaiwu-Tiny FS，**只能裸机/内核**，不得与 `user` 组合。
- `vast`（单独）：Kaiwu-Vast 上**裸机**跑，不需要内核。
- `vast` + `user`：需要在 Vast 上启动内核后再跑用户态程序（也覆盖 qemu-user / gem5-se 的用户态执行）。
- `user` 隐含 `vast` ⇒ 校验器拒绝「只有 `user` 没有 `vast`」；`tiny` + `user` 非法。
- 引擎/模式不再写在用例上，由 `exec-envs.yaml` 决定。

合法 `profiles` 集（非空、无重复、取值 ⊆ {tiny,vast,user}）：`[tiny]`、`[vast]`、`[tiny,vast]`、`[vast,user]`；非法：`[user]`（无 vast）、`[tiny,user]`（含 tiny 与 user）、空列表、重复、未知值。

## 范围

1. **字段替换**：`tests/inst.yaml` 与 `tests/arch.yaml` 的 `platforms:` → `profiles:`；`tests/arch.yaml` **删除 `machine:`**（其唯一语义「arch 固定 vast」由 `profiles: [vast]` 表达，引擎/模式不再写用例上）；更新两份清单的头部字段文档。**`tests/unit.yaml` / `tests/tset.yaml` 的 `platforms:` 不动**（本件只涉及 inst/arch）。
2. **逐条重判**：全部 inst（现场派生，当前 **274** 条；head 注释旧口径 273 已过期）与 arch（50 条）条目，由 `platforms: [system]`（arch 另含 `machine: vast`）逐条判定新 `profiles`。判据：inst 载体是 `.S` 指令语义测试，现由 `run_inst_tiny.py`（Kaiwu-Tiny FS）承载 ⇒ 绝大多数判 `[tiny]`；仅当语义依赖 Vast 独有能力才判 `[vast]`；仅用户态程序（需内核先启动）判 `[vast,user]`。arch 全部判 `[vast]`。**禁批量 sed/映射**，每条须给「原值 → 新值 → 依据」。
3. **校验器**：
   - `tools/testcases/check_tests_index.py`：字段白名单按 scope 拆——inst/arch 必填 `id/file/profiles/level/requires`（`platforms` 不再对 inst/arch 生效），unit/tset 仍 `platforms`；`machine` 从可选字段移除；`kind` 保留（arch 必填 asm|driver）。新增 `profiles` 校验：非空、无重复、取值合法、`user⟹vast`、`¬(tiny∧user)`；arch 的 `profiles` 必须 == `[vast]`（原「arch 条目 `machine` 只能 vast」按新语义改写）。同步更新 `--self-test` 的模板（inst→`profiles: [tiny]`、arch→`profiles: [vast]` 且去 `machine`、unit→`platforms: [system]` 不变）与注入用例（新增「`[user]`」「`[tiny,user]`」非法组合注入 ⇒ 红）。
   - `tests/arch/run_arch.py`：`load_index` 的 `--self-test` 校验去掉对 `machine:` 的必填/值断言，改由 `profiles: [vast]` 表达（保留「arch 只能 vast」语义）；`cases` 条目里的 `machine` 键同步处理（不再读 `entry.get("machine")`）。注意：其 CLI `--platforms qemu[,gem5,chipyard]` 是**引擎平台**，与 YAML 字段无关，**不动**。
   - `tools/testcases/validate_vectors.py`、`tools/testcases/lib/machine_profile.py`：**已核对现不消费 `platforms:`/`machine:` 字段**（validate_vectors 只读 `contracts/opcodes.yaml` + `tests/inst/inventory.md`；machine_profile 的 `--profile` 是机器几何 profile {tiny,vast}，与 case 字段无关）。若存在隐式依赖则同步改，否则确认不受影响并在完成区记录。`profiles` 取值集/组合规则的语义真源引用 `exec-envs.yaml`（只读），**不得改契约**。
4. **其它消费点处置**：全仓 grep `platforms:` / `machine:` 消费点。已核对：YAML 字段消费点仅 `check_tests_index.py`（platforms+machine）与 `run_arch.py`（machine）；`run_inst_tiny.py` / `check_arch_union.py` / `parity/*` / `integ/*` 的 `platforms`/`machine` 是 CLI `--platforms`、结果字典或 cfx3 probe 数据，与 YAML 字段无关，不动。若发现遗漏消费点，一并处置并记录。
5. **文档同步**：`docs/Process-09-测试组织规范.md`（inst/arch 字段表、`platforms`/`machine: vast`/`system` 口径，约 L17/L193/L206/L213/L293）、`tests/README.md`（`platforms` 语义表 L35/L45/L49）、`tests/arch/README.md`（arch 字段示例 L250）三处按新语义改写；其余文档 grep `platforms`/`machine: vast` 确认无 stale 口径。

## 验收标准

1. `make check-tests-index` 与 `make validate-vectors` rc=0（贴真实命令输出与退出码）。
2. 非法组合注入 ⇒ 红：在副本索引注入 `profiles: [user]`、`profiles: [tiny,user]`，`check-tests-index` 各自 rc=1；正例 `profiles: [vast,user]` 保持绿（可达 FAIL + 回绿，`cp`+md5 还原，禁 git 还原）。
3. 逐条重判清单：全部 inst（当前 274）+ arch（50）条目「原值 → 新值 → 依据」全量对照，可分批落运行期证据（TSV/表）；完成区给摘要 + 证据路径。
4. `make check-patch-tree` rc=0、`python3 tools/infra/check_issues.py` rc=0（Makefile 无 `check-issues` 目标，按脚本跑）。
5. 证据 `run.sh`（主工作树拒绝执行 rc=2）；不提交 git；完成区 ≤30 行；日志命名 `<TASK-ID>-<purpose>.log`（如 `m20-testcases-057-rejudge-inst.log`）。

## 约束

独立 worktree（分支 `m20-testcases-057`）；只改 `tests/inst.yaml` + `tests/arch.yaml` + `tools/testcases/check_tests_index.py` + `tools/testcases/validate_vectors.py`（如需要）+ `tools/testcases/lib/machine_profile.py`（如需要）+ `tests/arch/run_arch.py` + `docs/Process-09-测试组织规范.md` + `tests/README.md` + `tests/arch/README.md` + 本任务书；**不改** `spec/`、`contracts/`（`exec-envs.yaml` 只读）、`components/` 语义与期望值；`cp`+md5 还原，禁 git 还原；不提交 git；任务树 `.work`/`.dadao` 必须主工作树软链；完成区 ≤30 行、无运行期路径。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

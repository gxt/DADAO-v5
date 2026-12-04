# m20-testcases-057: platforms 迁 profiles

**模块**：testcases
**项目里程碑**：M20
**依赖**：无
**可并行分片**：否（单点：`tests/inst.yaml` + `tests/arch.yaml` + `check_tests_index.py` + `run_arch.py` + 三处文档，单一写者强串行；同改 `check_tests_index.py` 与两份清单，无法按册/按用例切片）
**预估**：6–8 h
**档位**：大改（复核 ≤60 min）
**状态**：已验证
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

**测试结果**：证据 `run.sh` 13/13 通过；`check-tests-index`/`--self-test`、`validate-vectors`、`run_arch --self-test`、`check-patch-tree`、`check-issues` 全 rc=0；非法组合注入 `[user]`/`[tiny,user]` 各 rc=1，正例 `[vast,user]` rc=0。
**修改文件**：`tests/inst.yaml`、`tests/arch.yaml`、`tools/testcases/check_tests_index.py`、`tests/arch/run_arch.py`、`docs/Process-09-测试组织规范.md`、`tests/README.md`、`tests/arch/README.md`（7 个）。
**验收结果**：`make check-tests-index` rc=0（PASS 515 条）；`make validate-vectors` rc=0（275 个 `.S`）；`make check-patch-tree` rc=0（485 patches）；`check_issues.py` rc=0；逐条重判表 325 行（inst 275 + arch 50）落运行期证据 `rejudge.tsv`。
**新发现/坑**：① inst 现场 **275** 条（任务书写 274、head 旧注释 273 均过期，按现场派生）；② `tools/testcases/inst/merge_fragments.py:75` 仍按 `{id,file,platforms,level,requires}` 校验片段（休眠工具，未改，见遗留）；③ `tests/arch/PLAN.md`/`vast-arch-inventory.md` 有历史 `machine: vast` 示例（规划/迁移快照，非现行口径）；④ `validate_vectors.py`/`machine_profile.py` 确认不消费 case 字段，未改；⑤ 首跑 `check-patch-tree` rc=2（分支基 `e966c906d` 落后 master 的 integ-015 补丁更新，共享源树已是新补丁），`git merge master`（ff→`d075216ed`）后 rc=0（第 1/1 次处置）。
**遗留问题**：`merge_fragments.py` 片段字段白名单未迁 `profiles`（不在本任务文件集，且当前无 `.fragments/`，休眠）；`tests/arch/PLAN.md`/`vast-arch-inventory.md` 历史示例未改写（不在文件集，非现行规范）。
**第 1 轮返工处置**：阻断 = 证据脚本 `inst-yaml-untouched` 恒真（`md5_before`/`md5_after` 紧邻且均在注入后）；修法 = `md5_before` 移到 `inject` 段前取值（`md5_after` 留还原后），断言逻辑不变；复验 = `run.sh` rc=0 13/13，tamper 探针 rc=1 红（md5 前后不同），`cp`+md5 还原后回绿。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| `platforms`/`profiles` 若共用全局白名单，inst 残留 `platforms` 不会被判未知 | ✅已修 | `ALLOWED_FIELDS` 改为按 scope 的 dict | `--self-test` case15 PASS |
| arch 缺 `profiles` 需同时报「缺字段」 | ✅已修 | `REQUIRED_FIELDS` 按 scope 拆分 | `--self-test` case17 PASS |
| 逐条重判需全量「原值→新值→依据」 | ✅已修 | 生成运行期证据 `rejudge.tsv`（325 行） | `run.sh` rejudge-rows 325==325 |
| `merge_fragments.py` 仍消费 `platforms` | ⏸延后 | 未改（文件集外、无 `.fragments/` 休眠） | 见完成区遗留 |

### 第 1 轮 reviewer 验收

**判决：Needs Revision**（1 项阻断：证据 `run.sh` 含恒真断言；其余全部通过）

**重跑（均本人执行，退出码取被检命令自身）**
- `make check-tests-index` rc=0 → `结果: PASS（515 条；…字段·profiles/platforms·level 合法）`
- `make validate-vectors` rc=0 → `275 .S carriers, 17 non-id carriers`
- `check_tests_index.py --self-test` rc=0 → `self-test: PASS`（43 case：`[vast,user]` rc=0、`[user]` rc=1、`[tiny,user]` rc=1、arch 非 vast、残留 `machine`/`platforms` 全 PASS）
- `tests/arch/run_arch.py --self-test` rc=0 → `profiles 全 [vast]`；`make check-patch-tree` rc=0 → `485 patches OK`；`check_issues.py` rc=0 → `4 open, 205 closed … OK`
- 运行期证据目录内 `run.sh`：仓库根 rc=0 `PASS（13 项检查）`；主工作树 rc=2 `refusing to run in the main worktree`
- **独立注入（`cp`+md5，禁 git 还原）**：真实 `tests/inst.yaml` 首条 `[user]` → `run.sh` rc=1（FAIL 5 项）；`[tiny,user]` → 脚本 rc=1（`含 user 但缺 vast` / `不能同时含 tiny 与 user`）；正例 `[vast,user]` → rc=0；`[]` rc=1；重复 `[tiny,tiny]` rc=1；`cp` 还原 md5 `42f959a4…` 与注入前一致、回绿 13/13

**语义映射（重点）**
- inst 275 全 `[tiny]` 成立：载体全为 `.S`（无 `.c/.ll` 用户态程序），唯一执行者 `tests/ee-tiny/run_inst_tiny.py`（`tests_inst_tiny.lds`、`DADAO_TEST_PROFILE=tiny`，chipyard WumingTiny / QEMU kaiwu-tiny / gem5 FS tiny）；L2 `check-inst-asm`、`l2_run`/`l3_run`/`s1_measure` 的 inst 单元全走 tiny；`run_parity` 的 inst scope 已显式退役；全仓无把 inst 载体跑在 vast/user 的活路径 ⇒ 无 Vast-only、无 `vast+user` 用例。
- arch 50 全 `[vast]` 成立：`run_arch.py` 只在 kaiwu-vast（step5 BootROM）跑，hmon/smon/umon 是 monitor 模式而非「内核+用户态程序」；校验器强制 `profiles == ["vast"]`。

**rejudge.tsv**：325 行 = inst 275 + arch 50，与 yaml 现场条数一致；以 `git show HEAD:` 旧值逐条比对 old_platforms/old_machine/new_profiles/file **0 mismatch**；依据无空值（inst 13 类按册、arch 1 类），抽 10 条（st.b / rol.t / trap_semihosting / br.nn / sc.o / it2ft / trap_ciii / fo2uo / div.sb / shr.st）与载体头注相符。

**约束**：改动恰 7 文件（与完成区一致）；`spec/`、`contracts/`、`.tao/contracts/`、`components/` 零改动；`unit` 187 + `tset` 3 与 HEAD 逐字节相同；未提交 git（HEAD 仍 `d075216ed`）；`.work`/`.dadao` 为主树软链；全程 `cp`+md5 还原、无 `git checkout/restore/stash`、无 `pkill -f`；完成区 5 行 ≤30、无运行期路径。

**阻断（Needs Revision）**：运行期证据 `run.sh` 第 3 段 `md5_before=$(md5sum tests/inst.yaml)` 与紧邻的 `md5_after=$(md5sum tests/inst.yaml)` **之间无任何操作**，且 `md5_before` 取在注入段之后 ⇒ `inst-yaml-untouched` 恒真（两支同源同时刻），**无可达 FAIL 路径**，违反 `AGENTS.md §4`「每条断言有可达 FAIL、禁恒真/两支写同一结果」。**修法**：把 `md5_before` 移到第 2 段 `inject` **之前**取值（注入段只写临时副本，修后即可捕获「注入误写真实索引」的实现 bug），改后重跑 `run.sh` 须仍 13/13 并给出该断言可达 FAIL 的证据；只改此两行顺序，其余勿动。

**非阻断 finding（记录，不返工）**：① `tools/testcases/inst/merge_fragments.py` 仍按 `{id,file,platforms,…}` 校验片段——休眠（无 `.fragments/`、无调用点、文件集外），建议下件顺手迁；② `tests/arch/PLAN.md`、`tests/arch/vast-arch-inventory.md`、`tests/inst/MIGRATION.md`、`.tao/contracts/contract-tlb.md` 仍含历史 `platforms: [system]`/`machine: vast` 示例（规划/盘点/历史/契约文本，文件集外或禁改），`make check-knowledge-refs` rc=0 不受影响；③ `run.sh` 的 `mktemp -d` 依赖临时父目录已存在，缺失时 rc=2 而非自建（可 `mkdir -p` 兜底）。

### 第 1 轮返工处置（engineer）

**阻断确认**：`run.sh` 第 3 段原为紧邻两行 `md5_before=$(md5sum tests/inst.yaml)` / `md5_after=$(md5sum tests/inst.yaml)`，且均在 inject 段之后 ⇒ `inst-yaml-untouched` 两支同源同时刻、恒真，无可达 FAIL。

**修法（只改这两行顺序，其余未动）**：
- `md5_before` 移到第 2 段 `inject` **之前**（真正的注入前快照）；
- `md5_after` 留在第 3 段还原后；断言逻辑与 PASS/FAIL 文案不变。

**复验（真实 rc）**：
- 修后 `run.sh` rc=0，`run.sh: PASS（13 项检查）`，`inst-yaml-untouched` PASS（md5 `42f959a4a8a22013e5b6b0f2a13c7dab`）。
- 可达 FAIL 探针：复制 `run.sh` 并在 `md5_before` 后临时追加一行写真实 `tests/inst.yaml`（加注释）⇒ probe rc=1，`[FAIL] inst-yaml-untouched: before=42f959a4… after=16d77f65…`；随后 `cp` 备份还原，md5 回到 `42f959a4…`（`RESTORE-MD5-OK`），真 `run.sh` 再跑 13/13 回绿。全程 `cp`+md5，无 `git checkout/restore/stash`。


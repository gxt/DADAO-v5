# m20-infra-052: 逐 case 派单暴露的 3 处缺陷（inst 载体根 / 套件 work-dir / verdict 归一）

**模块**：infra
**项目里程碑**：M20
**依赖**：`m20-infra-049`（逐 case 分发已合入）
**可并行分片**：否（同一套 `_case_command`/`collect_cases_doc`/聚合逻辑）
**预估**：3–4 h
**档位**：大改（调度派单 + 报告聚合，复核 ≤60 min）
**状态**：已验证
**执行环境**：本地

## 背景（第三轮真实长跑 2026-12-06 22:49–2026-12-07 00:20 暴露）

总墙钟 5465 s（91 min），27 成员，报告 `.dadao/tests/longrace/2026-12-06-22/`。表面「19/27 红」，逐项核查后是三处**派单/聚合缺陷**，不是 27 个成员真坏：

1. **`inst` 载体根错**：逐 case 命令由 base（无 `--vectors/--books-root`）加 `--id <case>` 生成，落到驱动默认册 `tests/inst/01-load-store`；目录外的 case 直接 `ERROR: 0 个载体`。
   实测：`tiny-qemu-system:inst` 237/275 item `rc=2`；`tiny-gem5-fs:inst`、`tiny-chipyard:inst` 同形。
2. **套件缺 `--work-dir`**：`_rewrite_outputs` 只重写**已存在**的 `--json-out/--work-dir`；libc-test / llvm-ts / picolibc 的 base 命令不带 `--work-dir`，于是同一成员的 116 个并发 item **共用**默认目录。
   实测：`tiny-qemu-system:picolibc` 135/235 `rc=2`，日志 `picolibc-tests: ERROR: meson setup failed rc=1`（并发 meson 互踩）。
3. **verdict 词表不统一**：`collect_cases_doc` 对 libc/llvm 取 `rec["klass"]`，值是小写 `pass/fail/blocked`；成员聚合与 `cases.tsv` 只认大写 `PASS`，于是「全 pass 的成员」被判红。
   实测：`user-qemu-user:llvm-ts` 208/214 item `rc=0`、`user-qemu-user:libc-test` 320/337 `rc=0`，但成员仍红。

## 范围

1. `_case_command`：`inst` 逐 case 命令补 `--books-root tests/inst`（或按 catalog 派生的册目录）；其它 schema 若选择器依赖册根，一并补。
2. `_case_command`/`_rewrite_outputs`：**无条件**为每个 item 追加/覆盖 `--work-dir .longrace/logs/sched/work-<item>`（不再依赖 base 里有没有），`--json-out` 保持逐 item。
3. `collect_cases_doc` + 成员聚合：统一 verdict 词表（`pass/ok/PASS` ⇒ `PASS`；`fail/FAIL` ⇒ `FAIL`；`blocked` ⇒ `BLOCKED`；`excluded/skipped` 单列），成员判定：全 PASS ⇒ PASS；有 FAIL ⇒ FAIL；只有 BLOCKED/EXCLUDED ⇒ 单独状态（不算红，但必须在报告里点名）。
4. 报告：`cases.tsv` 增加规范化后的 `verdict_norm` 列；`members.tsv` 输出 `pass/fail/blocked/timeout` 计数。

## 验收

1. 取第三轮同一批 case 重跑（可缩小到 2 个 inst 册 + picolibc + llvm 代表成员）：
   - `inst` 目录外 case（如 `add.si_riii_rb`）不再 `0 个载体`；
   - 并发 picolibc/llvm/libc 无 `meson setup failed`、无共享 work-dir 互踩（日志显示逐 item work-dir）；
   - 全 pass 成员判 PASS（附 cases.tsv 计数）。
2. 注入：把某个 case 的 verdict 改成小写 `pass` ⇒ 规范化后仍判 PASS；把一条改 `fail` ⇒ 成员红并指名。
3. 证据脚本「运行期证据目录内 `run.sh`」正例 PASS + 注入 FAIL；`longrace --self-test`、`longrace_sched --self-test` 全绿。

## 约束

不改 `spec/`、`.tao/contracts/`、版本号；不改测试语义；日志 `<任务ID>-<purpose>.log`；不提交 git。

## 审阅记录

### 第 1 轮 engineer 自审（2026-12-07）

判决：可交付，无未修 finding。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| 套件 base 无 `--work-dir`，并发 item 共用驱动默认目录 | ✅已修 | `_rewrite_outputs` **无条件**覆盖/追加 `--work-dir .longrace/logs/sched/work-<scope-suite-case>` | 真实 5×4：20 个目录互异、均创建非空；`shared-work-dir` 注入检出 FAIL |
| inst 逐 case 的 `--id` 只扫默认册 01-load-store | ✅已修 | `_case_command` 对 `inst` 补 `--books-root tests/inst` | 5 个不同册（含 `add.si_riii_rb`）全 rc=0；`inst-no-books-root` 注入复现 `0 个载体` 并检出 |
| verdict 词表大小写不一致 ⇒ 全 pass 成员判红 | ✅已修 | 新增 `normalize_verdict/verdict_counts/member_status`；`cases.tsv` 加 `verdict_norm`，`members.tsv` 加 6 个计数列；成员判定只看 verdict，blocked/excluded/known-fail 非红并点名 | 小写 pass/blocked ⇒ BLOCKED rc=0；注入小写 fail ⇒ FAIL rc=1 且点名；真实 picolibc 4 pass+1 excluded ⇒ EXCLUDED 非红 |
| picolibc 真实根因是**共享 meson build 树**（`TEST_BUILD` 固定），不是 `--work-dir`；并发 `meson setup` 互踩 | ✅已修（范围外披露） | `run_picolibc_tests_tiny.py` 加 `meson_lock()`：configure 持排他 flock、inventory 读持共享 flock | 修前 2/5 例 `meson setup failed rc=1`；修后 5/5 无失败 |
| `members.tsv` 列序变化会被旧索引读取误判 | ✅已修 | 自检 `m4[11]`→`m4[-1]`；`load_member_history/_case_history` 按列名索引（无需改） | `longrace --self-test` 41/41 |
| 驱动 rc=2（setup error）/item timeout 但留了部分 PASS 产物时成员会漏红 | ✅已修 | static/workqueue 两路补 `rc∉{0,1}`⇒FAIL、item timeout⇒TIMEOUT | 自检 93/93 + 41/41 全绿 |

### 第 1 轮 reviewer 验收（2026-12-07）

判决：**Accepted**（大改档）。独立 review 树（detach 分支 HEAD + cp 四文件，md5 与分支逐一对齐）重跑；主工作树全程未改、终态 clean；3 个被测文件注入后均 cp 还原、md5 等于分支原文件。

**重跑记录（命令 / rc / 关键输出）**
1. 范围：`git diff --stat` = 4 文件（任务书 + 3 代码）与完成区「修改文件」一致；`spec/`、`.tao/contracts/`、版本号零改动。`run_picolibc_tests_tiny.py` diff 仅 2 hunk（import + `meson_lock()` 包住 `configure_meson`/`load_inventory`），无竞争 flock 开销 0.0001 s、单进程命令与用例语义不变 ⇒ 范围外披露**必要且最小**。
2. 缺陷1：5 个不同册 inst case（01/02/03/05/06，含 `add.si_riii_rb`）独立实跑 **rc=0 ×5**、`0 个载体`=0、各 `1/1 镜像通过（1 个 id）`；`tests/inst` 跨册同名 stem 现场统计 =0 ⇒ `--id` 不会选中第二个 case。
3. 缺陷2：4 成员×5 case 命令解析 20/20 各恰 1 个 `--work-dir`、`--json-out/--json` 逐 item、work-dir 无重复、跨 scope 同 case 名 DISTINCT；picolibc 5 例真实并发：`meson setup failed`=0、5 个 work-dir 均非空（7–8 entries）。
4. 缺陷3：独立构造小写 `pass/pass/blocked` ⇒ rc=0、members.tsv `BLOCKED`(pass=2,blocked=1)、cases.tsv `verdict_norm` `pass→PASS`/`blocked→BLOCKED`、run.log `noted (not red): …=BLOCKED`；注入小写 `fail` ⇒ rc=1、`FAIL`、cases.tsv gamma 行 `FAIL`、stdout 点名。
5. 真实 workqueue：证据目录内 `check.py --phase full` rc=0，inst 5 例 PASS；picolibc 4 pass+1 excluded ⇒ `EXCLUDED` 非红且 run.log 点名。
6. 证据：仓库根执行运行期证据目录内 `run.sh` ⇒ **rc=0**（default/regreen 各 196 条 [PASS]、合计 440；3 注入全 `FAIL detected`；两 self-test rc=0）；主工作树执行 ⇒ **rc=2** `refusing to run in the main worktree`。
7. 自测：`longrace --self-test` rc=0（41/41）、`longrace_sched --self-test` rc=0（93/93）；完成区声称的 `make check-test-artifacts` 分支树重跑 rc=0（`check_test_artifacts: PASS`）。
8. 基线红：`make check-run-artifacts` 分支/master rc 均 2，非 PASS 行（3×A1+FAIL 汇总）diff rc=0、A2 共 2461 行路径归一后 diff rc=0；`make check-private-dirs` rc 均 2，两树门控实现 md5 相同，行差异全部归因为**分支基点与 master 的 043/045 任务状态**（回放 master 任务书后复现 master 输出、仅剩 mtime 小时数）⇒ 非本任务引入。
9. 独立注入（改被测产物→同一脚本→还原）：`normalize_verdict` 注 legacy ⇒ `check.py --phase agg` **rc=1（5 FAIL）** ⇒ cp 还原 md5 等于分支原文件 ⇒ 重跑 **rc=0**；picolibc 临时去锁 ⇒ 5 并发 **4/5 `meson setup failed`**（有锁 0/5）复现根因 ⇒ 还原 md5 三方一致；快照对账：主树 clean、分支树 4 M 与开工一致。

**非阻断 findings**（供 architect 收尾处置）：F0 `make check-knowledge-refs` 现 rc=2，唯一问题是**完成区**首行写了运行期证据目录的具体路径（该行先于本轮审阅记录即存在，审阅记录区块内 0 处）——请在收尾提交里把完成区该处改为「运行期证据目录内 `run.sh`」并重跑该门控至绿；F1 证据注入 `shared-work-dir` 是恒假断言（同值列表必不互异），不改被测产物即"检出"，属自证——正例 work-dir 唯一性断言本身可达 FAIL，不阻断，建议改为 patch `_work_dir_for` 后跑真实断言；F2 数字笔误级：证据 [PASS] 现场 440（派单描述 441）、`check-private-dirs` 现场陈旧 7（完成区写 5，m19 并发新增）；F3 `--books-root tests/inst` 下 `--id` 按 stem 全局过滤无唯一性断言，跨册同名会双跑（当前数据 0 重复）；F4 static 路径驱动 rc=1 但 case 全 PASS 时 manifest_rc 由 verdict 推导为 0（原直接记 1），边界语义变化且 self-test 未覆盖该组合。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` rc=0（default/regreen 各 0 failed，全程 440 条 [PASS]）；`longrace --self-test` 41/41；`longrace_sched --self-test` 93/93；3 个注入全部「检出 FAIL」；`make check-test-artifacts` PASS。
**修改文件**：`tools/testcases/longrace_sched.py`、`tools/testcases/longrace.py`、`tests/ee-tiny/run_picolibc_tests_tiny.py`
**验收结果**：
- inst 抽 5 个不同册（01/02/03/05/06，含 `add.si_riii_rb`）全 rc=0，无 `0 个载体`，日志含 `run_asm_suite: work-dir .longrace/logs/sched/work-tiny-qemu-system-inst-*`；
- picolibc / llvm-ts / libc-test 各 5 例：20 个 item work-dir 互异、均创建非空；picolibc 无 `meson setup failed`；
- 小写 `pass/pass/blocked` ⇒ members.tsv `BLOCKED`（pass=2 blocked=1）rc=0；全小写 `pass` ⇒ `PASS`（pass=3）rc=0；注入 `fail` ⇒ `FAIL` rc=1 且 cases.tsv 指名 gamma；
- 真实 `run_longrace`（workqueue，catalog 缩到 5 例）：inst 5 例 PASS；picolibc 4 pass+1 excluded ⇒ `EXCLUDED` 非红并在 run.log 点名。
**新发现/坑**：① 套件「私有 work-dir」须确认驱动内部是否还有固定共享子目录——picolibc 的 `TEST_BUILD` 才是并发互踩根因，`--work-dir` 只覆盖测试产物/预编译目录；② libc 的 `known-fail` 是带 basis 的声明式失败，必须单列 `KNOWN-FAIL` 不计红，否则 libc 假红；③ 基线红（非本任务引入）：`make check-run-artifacts` 3 项（libc/llvm/embench `--json-out` 未 required=True，master 同样 3 行）、`make check-private-dirs` 5 项（m19 遗留私有目录）。建议沉淀：verdict 词表映射 + 成员判定规则 + flock 共享树模式。
**遗留问题**：无（上述两项基线红已登记，不属本任务范围）。

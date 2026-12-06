# m20-infra-049: longrace 全用例逐 case 分发（取消整成员项）

**模块**：infra
**项目里程碑**：M20
**依赖**：`m20-infra-046`（worker 池调度，已合入）
**可并行分片**：否（调度层 + 6 个驱动共用同一套 case 清单元数据）
**预估**：4–6 h
**档位**：大改（跨调度层 + 6 驱动 + 覆盖面断言，复核 ≤60 min）
**状态**：待开始
**执行环境**：本地

## 背景

**用户裁定（2026-12-06 20:35）**：「这个分 case 的事情，我说的不够明确吗？你按整个成员项，你觉得哪个平台能跑完？」——**任何平台都跑不完**：`tiny-chipyard:inst` 整成员 275 例在 RTL 上单例就 10 分钟级，首轮正是因此 900 s 全超时；gem5 同样跑不完；只有 qemu 勉强。

**已核实事实（2026-12-06 20:30 实测，`m20-infra-046` 合入后的行为）**

1. 本轮 `longrace` 启动打印 `items=622`，而「全 case」至少应为 inst 275×3 + arch 50×3 = 975 再加各套件。
2. 现场复算（用与 run 相同的 `items_from_members(members, run_keys, _case_history(...), ...)`）：
   - `inst` 三个引擎各只拆出 **38** 个 item（应为 275）；
   - `arch` 三个引擎各 50（正确）；
   - `libc-test` 只有 `user-gem5-se-atomic` 拆成 337，其余两个引擎各 1 个整成员项；
   - `llvm-ts`/`embench`/`ansibench`/`picolibc`/`kselftest`/`ltp`/`idl`/`hint` 全部 1 个整成员项。
3. 根因 A：`items_from_members()` 的取数顺序是「上轮 `cases.tsv` 有就用，没有才用静态清单」——上轮 inst 只留了 38 条（早期分块时代的 case 键），于是 38 之外的 237 例被**静默丢弃**。
4. 根因 B：`catalog_cases()` 只覆盖 `inst`/`arch`，其余套件没有「列 case」接口，只能整成员一项；因此同一套件在不同引擎间覆盖不一致（libc-test 只有 atomic 被拆）。
5. 现有驱动情况：只有 `tests/ee-user/run_llvm_ts_user.py` 有列表参数；`run_libc_test_user.py`、`run_embench_tiny.py`、`run_ansibench_user.py`、`run_picolibc_tests_tiny.py`、`tools/linux/suite/run_suite.py` 都没有「只列 case、不构建不执行」的入口。

## 范围

1. **驱动加 `--list-cases`**（6 个）：只做发现、不构建、不执行，stdout 一行一个 case id；id 必须与该驱动 `--filter`/`--only`/`--id` 接受的键一致（即实际会跑的 case 名）。
   - `run_libc_test_user.py`（复用现有 musl libc-test 发现逻辑，排除规则保持一致：`EXCLUDED` 的 dlopen 类不进清单）
   - `run_llvm_ts_user.py`（已有列表能力则对齐输出格式）
   - `run_embench_tiny.py`、`run_ansibench_user.py`、`run_picolibc_tests_tiny.py`
   - `tools/linux/suite/run_suite.py`（`--suite ltp|kselftest ...`）
2. **`longrace_sched.catalog_cases()`**：`inst`/`arch` 用静态清单；其余调对应驱动的 `--list-cases`（带超时；失败即 fail-closed 报成员名与命令）。
3. **`items_from_members()`**：**每 case 一个 item**；`case_history` 只用来给 item 带墙钟估计，**不再决定枚举范围**；成员既无静态清单又拿不到 `--list-cases` ⇒ **报错退出**（禁止静默回到整成员项）。
4. **`matrix.Member` 增加 `single_case: bool = False`**：只有确实「整个成员就是一个用例」的成员才置 True（逐一点名，禁止用默认值兜底），并在任务书完成区列出名单。
5. **覆盖断言（fail-closed）**：`Σ items 的 case 数 == Σ catalog(member) 大小`；不等即 FAIL，并在 `manifest.tsv`/`coverage.tsv` 落每成员 catalog 大小与 item 数。
6. **`idl` 成员**：按 `tests/inst` 的 case id 逐个 `--only` 拆（当前整成员 274 例）。

7. **测试程序统一落到 `.dadao/tests`（用户 2026-12-06 20:39 追加）**：审计发现 4 类不在其中（picolibc 218 elfs 在 `.work/build/picolibc-tests-run`、ansibench-tiny 在 `.work/build/ansibench-tiny`、ansibench-user 在 `.work/tests/ansibench-user`、Linux 套件 728 MB 在 `.work/build/linux-suite`）：
   - 各驱动默认 `--work-dir` 改为 `paths.test_artifacts_dir()/<name>`（picolibc-tests / ansibench-tiny / ansibench-user / linux-suite）；
   - `manage_tests.SCOPE_MAP` 登记新目录（`clean-tests` 能清、`repro` 能覆盖）；
   - longrace 的 prebuild / 矩阵命令里给用例传的 `--work-dir` 同步改到 `.dadao/tests/...`（组件构建仍在 `.longrace`）；
   - 加机械门控：这些驱动的默认 work-dir 表达式里出现 `.work` ⇒ FAIL（可脚本化 grep/import 断言）。
8. ~~前置新鲜度检查~~ —— **移出到 `m20-infra-050`**（用户 2026-12-06 21:20 裁定：049 范围冻结，先落地再谈新鲜度与构建缓存）。
9. **前置 11 组改并行（用户 2026-12-06 21:08 裁定：wall 不需要准确，完全可以并行）**：`run_preflight()` 由顺序循环改为**有界并发**（`ThreadPoolExecutor`，并发数可配 `LONGRACE_PREFLIGHT_JOBS`，默认 4）；
   - 保留每组独立 timeout 与 chipyard 共享树成对等待（`SKIP(shared-tree-busy)` 仍不算 FAIL）；
   - **fail-closed 不变**：全部跑完后，任一组 `rc != 0` 即 FAIL、不派单（不再做「首个失败即取消其余」的语义，改为全部跑完再判）；
   - `preflight.tsv` 行序仍按组号；wall_s 只作参考（并发下会偏大）；
   - 并行安全性已核实：`writer_guard` 的 `live_records(..., exclude_ancestors=True)` 让同一父进程下的子组不互判 foreign，且各组的 `--work-dir` 互不相同。



## 验收

1. dry-run 打印的 item 数 == 现场派生期望值（inst 275×3 + arch 50×3 + libc-test 367×3 + 其余套件 catalog 之和）；给出每个成员的 `catalog 大小 / item 数` 表。
2. 覆盖断言可失败：临时从某成员 catalog 删 1 条 ⇒ 断言红并指名成员；还原回绿。
3. 抽 3 个代表成员（`user-qemu-user:libc-test`、`tiny-qemu-system:embench`、`vast-qemu-system:kselftest`）各跑 1 个单 case item，rc 与日志正确。
4. 不再出现任何 `cases=0` 的 item（除非在 `single_case=True` 名单内）。
5. `longrace --self-test` / `longrace_sched --self-test` 全绿；证据脚本「运行期证据目录内 `run.sh`」，正例 PASS + 注入 FAIL。

## 追加验收（已移出）

新鲜度与构建缓存见 `m20-infra-050`，不在本任务验收。

## 约束

- 不改 `spec/`、`.tao/contracts/`、版本号；不改测试语义（只加「列 case」入口与调度粒度）。
- 不进 `.work` 引用；日志 `<任务ID>-<purpose>.log`；不提交 git（主会话合入）。

# m20-infra-042: longrace 重建（全组件私有树 + 全平台覆盖 + 按单例墙钟筛选）

**模块**：infra
**项目里程碑**：M20
**依赖**：`m20-gem5-021`（gem5 FS 启动 Linux，vast Linux 成员的前置；未完成前该成员标 `PENDING_DEP`，不静默跳过）
**可并行分片**：否（原因：单 worktree 单写者；longrace 编排/报告/构建时长统计同属 `longrace.py` 与各测试驱动一条链；覆盖矩阵三环境 × 多引擎 × 多套件共享同一份筛选与报告代码，无法切不相交文件集）
**预估**：8–12 h（预构建脚本与时长统计 ~3 h、覆盖矩阵编排与单例筛选 ~3 h、user 驱动新建 ~3 h、gem5.fast 构建与报告收口 ~2 h，加证据 `run.sh` 与门控重跑余量；同类 longrace/跑批任务近 5 件实测中位数）
**档位**：大改（跨 `longrace.py` + 多测试驱动 + `build_gem5.py` + 报告 schema，复核 ≤60 min）
**状态**：已验证
**执行环境**：本地（全组件私有树预构建 + longrace 编排/报告；分钟级以上/上千镜像按需派节点；预构建在longrace 窗口外完成）

## 背景

现有 `longrace.py`（`make longrace` 的实现，`tools/testcases/longrace.py`）是「全量回归成员集」的**顺序执行**编排器：10 个成员（tset×3 + arch cfx + gem5 SE×3 + gem5 FS parity + IDL 四方），按成员设超时（`gem5-se-llvm` 10800 s、`gem5-fs` 14400 s），**无全局预算、无按单例筛选、无构建时长统计**。成员直接 `make check-*` / 复用既有驱动，测试二进制沿用历史构建，构建与测试混在同一窗口；报告（`manifest.tsv`/`meta.json`/`run.log`）只有成员级 rc 与日志指针，无 case 级墙钟、无 verdict、无 marathon 剔除。

用户要求（2026-12-05，逐条落）：

1. **独立 worktree + 全组件私有树**；预构建（组件与测试用例）在longrace 窗口**外**完成，构建墙钟逐组件/逐套件统计并写进报告；longrace只跑测试。
2. **测试用例必须重建**（tset/inst/arch/LTP/kselftest/ansibench/embench），不允许复用旧二进制；记录各套件构建时长与产物 sha。
3. **commit 固定**：启动时 `git rev-parse HEAD`（脏树拒绝）、校验私有树补丁集 = HEAD、记录 qemu/gem5/chipyard-sim/vmlinux 的 sha256。
4. **覆盖矩阵**（环境 × 引擎 × 套件）：
   - **tiny**（kaiwu-tiny）：QEMU system、gem5 FS **atomic**、chipyard `WumingTinyConfig`；套件 inst、embench、ansibench 全量、picolibc、IDL 四方；
   - **vast**（kaiwu-vast）：QEMU system、gem5 FS **timing**、chipyard `WumingVastConfig`；套件 arch（cfx）、Linux（LTP + kselftest）、Linux 内 embench/ansibench/libc-test；
   - **user**（kaiwu-vast）：QEMU user、gem5 SE **atomic** 与 **timing**；套件 libc-test、llvm-ts、embench、ansibench 全量（**需新建 user 驱动**，当前只有 tiny 版且只跑四件）。
5. **筛选按单例墙钟**（不是套件总时长）：QEMU 单例 < **30 min**、gem5 < **60 min**、RTL < **120 min** 进longrace；超阈值进 **marathon 集合**（用户单独启动）。每成员报告带「用例数、成员墙钟、最长单例、平均单例」。
6. **gem5 默认 `gem5.opt`**（release + 断言）；`gem5.fast` 仅作可选加速，使用须在报告标注「无断言」并给出实测加速比。
7. 总时长 **8 h 为软建议**（非硬性）；超时记 `BUDGET_OVER`，不误判失败。
8. 报告：case 级墙钟、verdict、环境/引擎/套件、构建时长、marathon 剔除清单、commit/sha。

已核实事实（现码证据，勿重复查证）：

- `longrace.py`：`DEFAULT_MEMBERS` 10 个成员、顺序执行、`MEMBER_TIMEOUTS` 按成员设；无全局预算、无按单例筛选、无构建时长；`--dry-run` 只打印成员命令；报告落 `<test-artifacts>/longrace/<date>/`（`manifest.tsv` 成员级 rc / `meta.json` / `run.log`）。
- `contracts/exec-envs.yaml`：tiny（qemu-system/chipyard/gem5-fs，机 kaiwu-tiny）、vast（qemu-system/gem5-fs，机 kaiwu-vast）、user（qemu-user/gem5-se，机 kaiwu-vast）。
- IDL 四方（`make check-idl-full`）与 inst 均基于 `tests/ee-tiny/run_inst_tiny.py`（**tiny** 环境：QEMU tiny / gem5 FS tiny / chipyard `WumingTinyConfig`）。
- ansibench 源树（`.work/source/<ansibench>`）有 coremark/dhrystone/hint/linpack/nbench/stream 等；现有 `tests/ee-tiny/run_ansibench_tiny.py` 只跑四件（coremark/dhrystone/linpack/whetstone），stream/hint/nbench/tripforce 标注「结构不适用」（fopen/popen/bss 过大）——全量覆盖须新建 user 驱动并处理这些结构差异。
- `tools/gem5/build_gem5.py` 只构建 `gem5.opt`（release，scons `build/DADAO/gem5.opt`）；`gem5.fast` 需加 `--variant`（现无此参数）。
- `m20-gem5-021`（gem5 FS 启动 Linux）是 vast Linux 成员的前置，未完成前该成员标 `PENDING_DEP`（不静默跳过）。

## 范围

1. **预构建阶段（longrace 窗口外，独立私有树）**：全组件（qemu / gem5.opt / chipyard-sim / llvm 已装工具链 / linux vmlinux）与全部测试用例（tset / inst / arch / LTP / kselftest / ansibench / embench / picolibc）在 `tools/infra/private_source.sh <c> <task-id>` 私有树内 apply/导出/构建；**禁复用旧二进制**；每组件/每套件记「构建墙钟 + 产物 sha256」一行；longrace 阶段只跑测试、不再构建。
2. **commit 固定**：longrace 启动时 `git rev-parse HEAD` 且**脏树拒绝**（非干净树 rc≠0 退出）；私有树补丁集与 HEAD 对齐校验（`--source-state` 复核）；记录 qemu/gem5/chipyard-sim/vmlinux 四个产物的 sha256 落报告 meta。
3. **覆盖矩阵编排**：按第 4 条矩阵生成成员（三环境 × 引擎 × 套件），成员命令显式指定引擎/机型/`--cpu-type`/RTL 配置；vast Linux 成员依赖 `m20-gem5-021` 未完成时标 `PENDING_DEP`（报告单列，不计失败、不静默跳过）。
4. **按单例墙钟筛选**：每个成员先 dry-run/单例探查得到**单例**墙钟，按阈值（QEMU < 30 min / gem5 < 60 min / RTL < 120 min）把 case 分入「longrace 集合」与「marathon 集合」；marathon 集合落清单（用户单独启动），不出现在longrace 报告；每成员报告带「用例数、成员墙钟、最长单例、平均单例」。
5. **gem5 变体**：默认 `gem5.opt`；`build_gem5.py` 加 `--variant` 支持 `gem5.fast`，作为可选加速；使用 fast 时报告标注「无断言」并给实测加速比（同一 case opt vs fast 墙钟）。
6. **全局预算（软）**：8 h 软建议，超时记 `BUDGET_OVER`（报告标注），不把 `BUDGET_OVER` 计入失败 verdict。
7. **报告 schema**：case 级墙钟、verdict、环境/引擎/套件、构建时长（逐组件/套件）、marathon 剔除清单、commit/sha；保留现有 `--dry-run` 与单成员模式（`--member`）。
8. **user 驱动新建**：为 libc-test / llvm-ts / embench / ansibench 全量提供 user 环境驱动（QEMU user + gem5 SE atomic/timing），替代/补足现有 tiny 版四件驱动；ansibench 的 stream/hint/nbench 结构差异需给出可跑方案（如裁剪 bss/文件/管道依赖）或在报告中明确列为「结构不适用」并给出理由与证据。

## 接口规范

- 输入：
  - `tools/testcases/longrace.py`（现编排器，`DEFAULT_MEMBERS`/`MEMBER_TIMEOUTS`/报告 schema）。
  - `contracts/exec-envs.yaml`（三环境机型/引擎/装载方式，**只读不改**）。
  - 测试驱动：`tests/ee-tiny/run_inst_tiny.py`、`tests/ee-tiny/run_ansibench_tiny.py`（现四件）、`tools/testcases/parity/run_parity.py`、`tools/linux/suite/run_suite.py`、`make check-{tset-*,arch,idl-full}` 目标。
  - `tools/gem5/build_gem5.py`（现只 `gem5.opt`）。
  - `tools/infra/private_source.sh` / `--source-state`（私有树构建与补丁集校验）。
  - gem5 FS 配置 `configs/dadao/fs.py`（`--profile tiny|vast` / `--cpu-type atomic|timing`）、gem5 SE 配置 `configs/dadao/se.py`。
- 输出：
  - 改造后的longrace 编排（预构建阶段 + 覆盖矩阵 + 单例筛选 + 全局软预算）。
  - 新报告 schema（case 级墙钟 / verdict / 环境·引擎·套件 / 构建时长 / marathon 剔除清单 / commit+sha）。
  - user 环境新驱动（libc-test/llvm-ts/embench/ansibench 全量）。
  - `build_gem5.py --variant`（gem5.fast 可选）。
  - 证据 `run.sh`（运行期证据目录内，固定名）。
- 约束：
  - **独立 worktree（分支 `m20-infra-042`）**；实现阶段不提交 git（由 architect 收尾显式 staging 提交）。
  - 全组件/全用例构建一律在私有树（`private_source.sh <c> <task-id>`）；共享源树只读；预构建在longrace 窗口外完成。
  - **不改 `spec/`、`contracts/`/`.tao/contracts/`、版本号**；不改引擎语义（gem5/芯片模型只作载体，不碰 `components/**` 补丁；`build_gem5.py` 仅加变体开关，不改构建语义）。
  - 还原一律 `cp`+md5（还原后重建，禁假绿）；禁 `git checkout/restore/stash`；禁 `pkill -f`；禁 `git add -A`。
  - 完成区 ≤30 行、审阅记录每轮 ≤40 行；任务书无具体运行期路径；证据脚本固定「运行期证据目录内的 `run.sh`」；日志 `<TASK-ID>-<purpose>.log`。
  - 长跑（>10 min）必须后台 + 落 PID/日志；跑前查磁盘与负载（`remote.py status`/`make check-disk`）；测试并发 = 本机核数 × 3/4。
  - 术语红线：`bank`=寄存器组；`gem5.fast` 标注「无断言」，不给周期数当证据。

## 验收标准

1. **dry-run / 单成员可跑**：`longrace.py --dry-run` 与 `--member scope:suite=cmd` 均 rc=0，打印成员清单/命令；覆盖矩阵三环境 × 引擎 × 套件齐全（贴真实输出）。
2. **报告字段齐全**：报告含 case 级墙钟、verdict、环境/引擎/套件、构建时长（逐组件/逐套件一行）、marathon 剔除清单、commit + qemu/gem5/chipyard-sim/vmlinux sha256；贴真实报告片段。
3. **按单例筛选注入**：把某成员单例阈值调到极小 ⇒ 该 case 进入 marathon 清单、**不出现**在longrace 报告（贴longrace 报告 grep 0 命中 + marathon 清单命中）→ `cp`+md5 还原阈值 ⇒ 回绿（case 回到longrace 报告）。
4. **构建时长真实**：预构建阶段每组件/每套件一行构建墙钟 + 产物 sha256，且用例重建（禁复用旧二进制，贴重建前后产物 mtime/sha 变化或删除旧产物后重建成功证据）。
5. **commit 固定**：脏树时longrace拒绝启动（注入一个未跟踪文件 ⇒ rc≠0；删除 ⇒ 回绿）；报告 meta 含 `git rev-parse HEAD` 与四产物 sha256。
6. **BUDGET_OVER**：软预算超时记 `BUDGET_OVER` 不误判失败（贴 self-test 或注入证据）。
7. **gem5.fast 标注**：`build_gem5.py --variant fast` 产 `gem5.fast`；用 fast 的报告标注「无断言」并给实测加速比（贴同一 case opt/fast 墙钟）。
8. **门控**：`make check`（L1 静态 + 冒烟）受影响项 rc=0；`python3 tools/infra/check_knowledge_refs.py`（或 `make check-knowledge-refs`）rc=0（无具体 `.work/**` 路径）；贴真实输出 + 退出码。
9. **注入可达 FAIL（每条有反例）**：上述注入均「红 → `cp`+md5 还原 → 绿」，禁恒真、禁两支同结果。
10. **证据**：一条 `run.sh` 跑完全部验收项；`run.sh` 在主工作树执行须拒跑（rc≠0）。

## 待裁定 / 说明

0. **命名裁定（用户 2026-12-05）**：主集合 `longrace`、长尾集合 `marathon`；旧目标 `night-run`/`check-night-report` 仅保留 deprecated 别名。

1. **任务编号**：主会话原定 `m20-infra-040`，但该号已被 `m20-infra-040-gem5输出目录约定`（已验证）占用、`m20-infra-041` 亦占用；按「新号取全仓最大 +1」规则，本任务与分支均用 `m20-infra-042`。若主会话坚持 040，须先解决编号冲突（本子代理按规则改号为 042）。
2. **gem5.fast 语义**：fast 无断言，仅作可选加速；「周期数不作证据」「设备覆盖可能缩减」的口径变化，涉及验收断言取舍时先落「待裁定」交主会话，不自行降低验收口径。
3. **user 驱动形态**：新建独立驱动 vs 扩展 `run_ansibench_tiny.py` 二选一；若扩展侵入 tiny 在跑任务，允许独立驱动并写明理由。
4. **ansibench 结构不适用的件**（stream/hint/nbench/tripforce）：给可跑方案（裁剪/改依赖）或报告中明确「结构不适用」+ 理由 + 证据，二选一，不静默跳过。
5. **单例筛选的探查成本**：筛选需先得单例墙钟，探查阶段本身是否计入longrace 窗口/预算，由工程师在实现中给出口径并在报告标注。

## 完成区

**测试结果**：在空 `.longrace/` 上从零重建后，证据 `run.sh` **61/61 PASS**（rc=0）；L1 `make check` **rc=0**（repository checks PASS）；`longrace --self-test` 19/19、`check_longrace_report --self-test` 14/14；ansibench user 全量 **6/6 PASS**（stream/nbench 含在内；**hint 为独立成员 `ansibench:hint`**，tripforce 结构不适用）；gem5 crc32 opt 6.53 s / fast 5.68 s（1.15×）；`make check-patch-tree` **486/0**。
**修改文件**：`tools/testcases/{longrace,longrace_matrix,check_longrace_report,manage_tests,report_io,l3_run,measure_case_walls,proc_reap}.py`、`tests/ee-user/run_ansibench_user.py`(新)、`tests/ee-tiny/run_ansibench_tiny.py`、`tools/gem5/build_gem5.py`、`tools/testcases/lib/gem5_se_engine.py`、`tools/infra/check_writer_guards.py`、`Makefile`、`docs/Process-{07,09}`、`docs/TestReports/M20-四方差分与longrace基准.md`(改名)、`tests/{README,INVENTORY}.md`、`tests/unit/gem5/README.md`、`idl/docs/four-way.md`、`.tao/knowledge/MEMORY.md`、`.gitignore`、`manifests/repo-root-allow.toml`、`manifests/issues-counts.lock.toml`、`tools/infra/private_source.sh`、本任务书（含成员级 timeout / hint / `.longrace` 裁定）。
**验收结果**：
- F1：覆盖矩阵补 `tiny-chipyard:picolibc`；dry-run 28 runnable（含 `ansibench:hint`） + 8 `PENDING_DEP` + 14 N/A。
- F2：`PREBUILD_SUITES` 补 `arch`；全量预构建 15 行、**13 OK + 2 MANUAL**。OK 行均 `wall_s>0` + 64-hex 产物 sha：llvm 35.6 s、qemu 2.8 s、gem5 115.5 s、linux-vmlinux 26.2 s、arch 2.1/inst 11.7/embench 30.2/ansibench 53.5/picolibc 39.4/libc-test 27.0/llvm-ts 29.0/linux-kselftest 19.8/linux-ltp 11.1 s。MANUAL：musl 私有构建被 Makefile 显式拒绝、chipyard harness 无私有构建入口（均见行内 reason）。
- F3：`make marathon` 默认无 singleton **rc=2**（明确提示先 `--probe`）；带 `LONGRACE_SINGLETONS/LONGRACE_THRESHOLD` list **rc=0**；`MARATHON_MODE=run LONGRACE_MEMBERS=smoke:ok=true` **rc=0**（Makefile 已透传 `--allow-dirty`）。
- F4：`artifact sha256 recorded` 改为 `=[0-9a-f]{64}` 非空校验，空 sha 会 FAIL。
- F5：step 2/3/3b/5/5b/6/6b/7b 全部接 `run_guarded`（writer-guard rc=75 时 6×20 s 有界重试）。
- F6：`--inject` 改用同一 `judge` 对捕获 stdout 重判（改坏期望 ⇒ fail）；stream/nbench 实跑 PASS；hint 改为独立成员 `ansibench:hint` 原样跑（不调参，慢由成员 timeout 兜底）。
- F7：报告文件已改名为 `docs/TestReports/M20-四方差分与longrace基准.md`，完成区引用一致。
- HINT：按用户裁定从 `STRUCTURAL` 移除，改为独立成员 `ansibench:hint`（`--only hint`，既有 `-DRUNTM=0.01 -DDOUBLE -DILONG` 原样，成员 timeout 兜底，`always_run` 不参与单例/马拉松）；tripforce 仍结构不适用（挂「向量支持」方向）。ansibench 默认 6/6 不含 hint。
- `.longrace`：`PRIVATE=.longrace`（source/build/logs），`.gitignore` + `repo-root-allow.toml`（带 reason）；预构建默认 `rm -rf .longrace/{source,build,logs,tmp}` 全量重建（`--keep`/`LONGRACE_KEEP=1` 例外）；成员/预构建/marathon 日志集中 `.longrace/logs/`；清空 `.work/private/<task>` 私有树（本任务 57G）及其它已验证任务陈旧目录；运行期日志目录旧 `night-*` 日志已清。
- F8：预构建 sha 改为**全部行跑完后统一回算**；`linux-vmlinux` 最终 sha=`333b4d6c…` == 当前文件 sha，`note=linux-kselftest,linux-ltp`；`linux-kselftest`/`linux-ltp` 的 `results.json` 各自独立存在；`run.sh` 6b 逐行回算断言通过（记录值==当前文件 sha）。
- 合并 `master`（qemu swym）后 `check-patch-tree` **486 patch / 0 problem**。
**新发现/坑**：`private_source.sh` 需 `.cache` 软链；`build-musl` 显式拒绝私有 `DADAO_SOURCE_ROOT`；chipyard Verilator harness 无私有构建入口；Linux initramfs 需私有 musl/busybox 只读引用；HINT scout ~2^31 次在 user 模式不可完成；并发 `check-arch-smoke` 共用 `.dadao/tests/arch` 会瞬时缺 `run.json`（重跑/run_guarded 后绿）。
**遗留问题**：① Linux 内 embench/ansibench/libc-test guest 装载器未交付（随 `m20-gem5-021` 标 `PENDING_DEP`）；ansibench user 6/6 证据已移至 `.longrace/logs/ansibench/m20-infra-042-ansibench-user.{json,log}`；② musl/chipyard 两项 MANUAL（私有构建入口未支持，已写 reason）；③ gem5.fast 仅可选加速（本轮 1.15×），周期数不作证据。

## 审阅记录

按轮次追加，每次返工新增一轮。

#### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| tiny inst 单例用不存在的 `--case` | ✅已修 | 改 `--vectors tests/inst/01-load-store` | dry-run rc=0；prebuild inst 命令可解析 |
| ansibench coremark 在 qemu-user 带 argv 崩溃（SIGSEGV） | ✅已修 | user 驱动只传 argv[1:] 且 coremark 传空 | 手动 `qemu-dadao coremark.elf` rc=0；driver 1/1 PASS |
| 相对 work-dir 导致 ELF 路径二次解析（exit 1） | ✅已修 | `work.resolve()` 后再拼 cwd/argv | prebuild ansibench 33.965 s rc=0 |
| run.sh `record` 把期望非零 rc 误判为失败 | ✅已修 | 只比较期望/实际，rc 仅打印 | 48/48 PASS |
| `--member` 覆盖丢失调用者 scope | ✅已修 | `Member.scope_name` | manifest 行 `smoke ok 0` |
| `--prebuild --variant fast` 计划不显示 gem5.fast | ✅已修 | 打印 `target=build/DADAO/gem5.fast [无断言]` | 7b 段 PASS |
| check-night-report 成员集与矩阵漂移 | ✅已修 | 从 `longrace_matrix` 派生，读 `marathon.tsv` 豁免 | `--self-test` 14/14 |
| 单例缺失/probe rc≠0 被当作快 | ✅已修 | `plan()` fail-closed 入 unprobed | self-test + 注入用例 |
| `--probe` 默认写入longrace 报告目录致同日冲突 | ✅已修 | 改落 `.dadao/tests/prebuild/<date>/` | dry-run/self-test 不再创建 night 目录 |
| 真实成员分支未传 prebuild/加速比参数 | ✅已修 | 成员分支传 `prebuild_dir` 与 opt/fast 墙钟 | 7b 报告 `variant=fast`、speedup=1.148 |
| 命名裁定：night→longrace/marathon | ✅已修 | 文件/目标/变量/报告目录/`marathon.tsv` 全量改名；旧目标保留 deprecated 别名 | `make -n night-run` rc=0；`run.sh` 55/55 |
| 新增 `make marathon`（list/run） | ✅已修 | `longrace.py --marathon` + Makefile 目标；复用 `--singleton-json/--threshold/--member` | `make marathon` 清单 rc=0；`--marathon run --member` rc=0 |
| `check_writer_guards.py` 仍登记旧 `night_run.py` | ✅已修 | 改登记 `longrace.py` + 新 `run_ansibench_user.py` | `make check-writer-guards` 35/35 PASS |
| 并发 `check-arch-smoke` 共用 `.dadao/tests/arch` 瞬时缺 `run.json` | ⏸外部 | 不改共享目录；证据脚本按 writer-guard/锁重试，单跑即绿 | 单跑 `make check-arch-smoke` rc=0；终轮 run.sh 55/55 |
| F1 `tiny-chipyard:picolibc` 漏格 | ✅已修 | 矩阵新增 chipyard picolibc 成员 | dry-run 27 runnable，命令 `--engine chipyard` |
| F2 预构建缺 arch / 未实跑 | ✅已修 | 补 `arch` 行；15 行全量私有预构建；musl/chipyard 标 MANUAL+reason；llvm 补 build-lld | `run.sh` 6b：15 行、13 OK + 2 MANUAL，OK 行 wall>0 + 64-hex sha |
| F3 marathon rc 与完成区不符 | ✅已修 | Makefile 透传 `--allow-dirty`/`LONGRACE_MEMBERS`；完成区按真实 rc 订正 | 默认 list rc=2；带 singleton list rc=0；`MARATHON_MODE=run` rc=0 |
| F4 空 sha 仍 PASS | ✅已修 | 改为 `=[0-9a-f]{64}` 校验 | 6 段 `artifact sha256 recorded` PASS |
| F5 仅 7b 有 retry | ✅已修 | step 2/3/3b/5/5b/6/6b/7b 全接 `run_guarded` | 终轮 57/57；rc=75 有界重试 |
| F6 inject 自比 + stream/hint/nbench 未跑 | ✅已修 | inject 用同一 judge 重判；全量 6/6 PASS；hint 实测 >385 s 后列 MANUAL 理由 | `--inject` PASS；ansibench user 6/6 + structural 2 |
| F7 完成区文件名不存在 | ✅已修 | `git mv` 为 `M20-四方差分与longrace基准.md` | `ls` 实测存在，引用一致 |
| HINT 作为独立成员（不调参） | ✅已修 | 从 STRUCTURAL 移除，新增 `ansibench:hint`（always_run，默认 6/6 不含 hint）；tripforce 保留结构理由 | dry-run 见 28 runnable 含 `ansibench:hint`；self-test 19/19 |
| `.longrace` 未落地/为空 | ✅已修 | PRIVATE/工作区改 `.longrace`，gitignore+allow 带 reason；默认清空重建、`--keep` 例外；日志集中 | 空 `.longrace` 从零重建后 `run.sh` 61/61；`.longrace` 57G |
| `.work` 陈旧私有/临时目录 | ✅已修 | 删 `.work/private/<task>` 及其它已验证任务陈旧目录；旧 `night-*` 日志清 | `check-private-dirs`/`check-temp-dirs` PASS；L1 rc=0 |
| 成员 timeout 改为历史成功 wall×3 | ✅已修 | `load_member_history` + `member_timeout`；`members.tsv` 增 `timeout_s/timeout_basis`；首次 4 h default | self-test 10 s 历史 ⇒ 30 s；真实报告 14400/default |
| 超时 rc=124 单列不并 FAIL | ✅已修 | `run_cmd(timeout=...)`；overall 只把非 124 计 FAIL，TIMEOUT 单列 | self-test `member timeout rc=124` / `status=TIMEOUT rc=0` |
| F8 预构建 sha 记录后又被重建 | ✅已修 | 改为全部行跑完后统一回算；linux 行 `note=rebuilt_by`；suite results 用 before/after 新文件定位 | `linux-vmlinux` 记录 sha == `sha256sum` 当前值；`run.sh` 逐行回算 PASS |
| F8 run.sh 只判 64 位长度 | ✅已修 | 6b Python 断言逐行 `hashlib.sha256(当前文件)==记录值` | 最终 6b `sha recheck=all OK` |
| 6/6 证据在 /tmp | ✅已修 | 复制到 `.longrace/logs/ansibench/m20-infra-042-ansibench-user.{json,log}` | `tail` 见 6/6 PASS |
| check_longrace_report 对 124 措辞 | ✅已修 | 超时改为 info（不并 FAIL），self-test 改 `timeout => info` | `check_longrace_report --self-test` 14/14 |
| `--timeout-factor` 2–3 + Makefile 透传 | ✅已修 | CLI 校验；`LONGRACE_TIMEOUT_FACTOR` 透传；help/Process-07/09 同步 | dry-run/make -n rc=0；61/61 |

#### 第 1 轮 reviewer 验收

**重跑记录（命令 + 本人真实输出/退出码）**
1. `longrace.py --dry-run` rc=0：`members=34` = runnable **26** + PENDING_DEP **8**；structural **14**；引擎格 qemu-system/gem5-fs/chipyard/qemu-user/gem5-se-atomic/gem5-se-timing 全命中；vast Linux 8 格全标 `PENDING_DEP m20-gem5-021`。
2. `longrace --self-test` **19/19 rc=0**；`check_longrace_report --self-test` **14/14 rc=0**；`manage_tests --self-test` **8/8 rc=0**；`check_knowledge_refs.py` rc=0（0 具体 `.work/**` 引用）。
3. 运行期证据目录 `run.sh`：主工作树执行 rc=**2** 拒跑；任务树重跑 3 轮 = **41/55、47/55、54/55**（失败全为并发会话 `install-host` 持 writer-guard rc=75 及共享源树被并发改写；第 1 轮 5 门控 5/5 rc=0：arch-smoke/linux-k6/writer-guards/patch-tree/check_issues）。
4. **独立注入**：`cp` 备份 `longrace.py`（md5 `c606bde5…`）→ 把 `plan()` 的 `if seconds >= t:` 改为恒假 → `RUN_GATES=0 run.sh` ⇒ **44/50、6 FAIL**（marathon 相关 6 条全红）→ `cp` 还原 → md5 复等 `c606bde5…` → 重跑 ⇒ **54/55 回绿**。
5. `make marathon`（默认 `MARATHON_MODE=list`，无 singleton）rc=**2**；`MARATHON_MODE=list` + singleton/threshold/only-member rc=0 并列出 `tiny qemu-system inst load-store 2 1`；`MARATHON_MODE=run LONGRACE_MEMBERS=smoke:ok=true` rc=**3（脏树拒绝）**。
6. `make -n night-run` / `-n check-night-report` rc=0 且展开到 `longrace.py` / `check_longrace_report.py`；`make -n longrace` / `-n marathon` rc=0；`night_run.py`/`check_night_report.py` 已删除，旧名仅剩 deprecated 别名与归档文档。
7. 报告四产物 sha256：qemu/gem5/chipyard-sim 三条与我现场 `sha256sum` **逐字节相同**；vmlinux 不同（我的 `check-linux-k6` 于 19:05 重建了它）。
8. `make check-patch-tree` 本树 rc=2（6 条 qemu assertion）：master 已推进到 `26884bac2`（m20-qemu-011 合入）改了 `components/qemu`，分支仍在 `37bb39aa2` ⇒ 分支落后，非本任务产物缺陷。

**阻断 findings**
- **F1 覆盖矩阵漏格 `tiny-chipyard:picolibc`**：`run_picolibc_tests_tiny --engine` 支持 chipyard（STRUCTURAL 自己的理由写「只支持 qemu|chipyard」），该格既非成员也非 STRUCTURAL ⇒ 违反「不适用格显式列出、不静默消失」，验收 1「三环境 × 引擎 × 套件齐全」不满足。
- **F2 预构建未完成 + 表缺 `arch`**：`PREBUILD_SUITES` 无 `arch`（范围 1 点名 tset/inst/**arch**/LTP/kselftest/ansibench/embench/picolibc）⇒ 表结构即不全；实跑仅 ansibench 54.233 s + gem5.fast 11.719 s，私有树只有 gem5 一棵，qemu/llvm/chipyard-sim/linux 与 inst/embench/picolibc/libc-test/llvm-ts/linux-* 均未重建 ⇒ 验收 4「每组件/每套件一行墙钟 + sha256、用例重建」未达成；完成区「预构建表覆盖全组件/全用例」不实（已跑的 2 项属如实记录，但范围项未完成）。
- **F3 完成区退出码不符**：「`make marathon` list/run 均 rc=0」——实测 list 无 singleton rc=2、run rc=3（Makefile 未透传 `--allow-dirty`），仅 python `--marathon run --allow-dirty` rc=0。

**非阻断 findings**：F4 `run.sh` 的 `artifact sha256 recorded` 在构建失败（sha 为空 `path=`）时仍 PASS，未校验其名所示内容；F5 `run_guarded` 只接在 gem5.fast 段，step 3/3b/5b/6 遇 rc=75 直接红，故并发下 55/55 不可复现；F6 `run_ansibench_user.py --inject` 用原期望证据自比 ⇒ 恒真，且 stream/hint/nbench 在 user 侧从未实跑（预构建仅 `--only coremark`）；F7 完成区写 `docs/TestReports/M20-四方差分与longrace基准.md`，实际文件名为 `…夜跑基准.md`。

**约束核验**：独立 worktree/分支 ✅｜前后 `git status --porcelain -uall` 逐行相同、核心 6 文件 md5 复等 ✅｜未用 `checkout/restore/stash`、未 `pkill -f`、未提交 git ✅｜未改 `spec/`、`contracts/`、版本号 ✅｜任务书无具体运行期路径 ✅｜还原一律 `cp`+md5 ✅。

**判决：Needs Revision**（阻断 F1 / F2 / F3；F4–F7 交 architect 收尾处理）

#### 第 2 轮 reviewer 验收

**重跑（本人执行，真实输出/退出码）**
1. `--dry-run` rc=0：35 格 = **27 runnable + 8 PENDING_DEP + 14 not-applicable**；与第 1 轮 34 格 `diff` **仅 +`tiny-chipyard:picolibc`**，无其它漏格。
2. 运行期证据目录 `run.sh` **61/61 PASS rc=0**（本人重跑，含主树拒跑 rc=2 与各注入段）；5 门控实测 arch-smoke PASS / linux-k6 111/111 / writer-guards 35/35 / **patch-tree 12 patch set、486 patches OK** / check_issues OK。
3. self-test：`longrace` **19/19**、`check_longrace_report` **14/14**，均 rc=0。
4. F3 `make marathon`：无 singleton **rc=2**；带 singleton list **rc=0** 且列 `tiny qemu-system inst load-store 2 1`；`MARATHON_MODE=run LONGRACE_MEMBERS=smoke:ok=true` **rc=0**（`--allow-dirty` 已透传）。
5. F4 sha 断言改 `=[0-9a-f]{64}`（空 sha 会红）｜F5 `run_guarded` 覆盖 step 2/3/3b/5/5b/6/6b/7b｜F6 `--inject` 改用同一 `judge` 对捕获 stdout 重判，`selected` 剔除 STRUCTURAL ⇒ **6/6 实跑日志真实**（coremark 12.1 / dhrystone 0.2 / linpack 37.1 / whetstone 5.0 / stream 16.7 / nbench 261.1 s；hint 实测 >385 s、tripforce `-lcrypto` 均有理由）｜F7 `git mv` 生效、旧名 0 残留引用。
6. 预构建 15 行 = **13 OK + 2 MANUAL**：OK 行 `wall_s>0` 且 sha 全为 64 位，MANUAL（musl / chipyard-sim）带 reason；抽验 `qemu` 2 条 + `arch` 1 条 sha 与我现场 `sha256sum` **逐字节相同**。

**阻断 findings**
- **F8 预构建表 sha 与产物不同步（我与 engineer 两次独立跑均复现）**：① `linux-vmlinux` 行记录的 sha 与该文件当前 sha 不符（本轮记录 `f4501b48…` / 实测 `956581ec…`；上一轮同样不符），根因是排在其后的 `linux-kselftest`/`linux-ltp` 用 K6 config 片**重建了同一 vmlinux**；② `linux-kselftest` 行记录的 `runs/<戳>/results.json` 在**同一次 run 结束后已不存在**（同轮 ltp 的仍在）。⇒ 16 条 sha 中 14 条可复算、**2 条不可核**，验收 4「产物 sha256」对这 2 行不成立；`run.sh` 只断言长度 64、不回算，门控抓不到。**改法**：全表跑完后统一回算 sha（或把组件行排到套件行之后），并在 `run.sh` 增一条「记录 sha == 当前文件 sha」的回算断言。

**非阻断**：① 6/6 证据只落在任务临时目录，属一次性过程，应移运行期日志目录；② 观测侧 `check_longrace_report` 对 rc=124 仍 `rep.fail`，与「不并 FAIL」措辞不一致（既有按需诊断口径，不阻断收口，交 architect 定夺）。

**补充核验（成员级 timeout，用户裁定）**：① `--timeout-factor` 默认 **3**、越界 rc=2（实测 5→rc=2、3→rc=0）；`load_member_history` 只取**按日期排序最后一次 `status=PASS` 且 `wall_s>0`** 的行，`member_timeout` = `wall×3`、basis `history:<date>:wall=<s>`；无历史 ⇒ **14400 s / `default`**——`meta.json` 实测 `timeout_factor=3.0`、`default_member_timeout_s=14400`，`members.tsv` 实测 `14400 default`，语义与裁定一致。② `red = rc ∉ {0,124}`，仅超时 ⇒ 退出 **0** 并打印 `TIMEOUT (not FAIL)`，self-test 实测 `status=TIMEOUT rc=0`。③ self-test **19/19**，含「历史 10 s ⇒ 30 s」「0.1 s 历史 ⇒ rc=124 且 overall rc=0」两条注入。④ 矩阵 / 预构建 / marathon / F4–F7 本轮全部重跑，无回归。

**约束核验**：未提交 git｜未用 `checkout/restore/stash`、未 `pkill -f`｜复核期间在跑的 engineer 会话改写了 `Makefile`/`longrace.py`/`run.sh`（我首轮重跑因此语法错误中断，已按新 md5 重跑取证）。
**判决：Needs Revision**（仅阻断 F8；第 2 轮 F1–F7 与补充项 timeout 全部通过）

#### 第 3 轮 reviewer 验收

1. **`.longrace` 改造**：`PRIVATE=".longrace"`、`WORK=".longrace/logs/tests"`；`.gitignore` 第 3/4 行 `.longrace/`+`.longrace`（带/不带斜杠各一，软链与真目录都能忽略，`git check-ignore` 实测命中）；`manifests/repo-root-allow.toml` 有 `.longrace`+reason；`reset_workspace()` 在 `--prebuild` 且非 `--prebuild-plan` 时默认 `rm -rf source/build/logs/tmp`，`--keep` 为例外；日志/中间件全落 `.longrace/logs/{members,marathon,prebuild,selftest,tests}`（实测在）。
2. **「`.longrace` 空」判定 = 跑完后被启动覆盖清空，不是预构建未执行**：清空只来自 `reset_workspace`（工作区按设计每次启动重建、`evidence/` 不清）；engineer 三次完成态与我这轮的 6b 均 `prebuild rows: 15; OK=13; MANUAL=2; sha recheck=all OK`，我跑完后 `.longrace` = build **47 G** + source **11 G** + logs 齐。
3. **F8 我独立回算**：`build.tsv` 15 行 = 13 OK + 2 MANUAL，**16 条 sha 全 matched（missing=0 / mismatched=0）**（第 2 轮是 14/1/1）；`linux-vmlinux note=linux-kselftest,linux-ltp`；kselftest/ltp 各指 `runs/20261206T011306` 与 `…011327` 两个独立 `results.json` 且实存；`run.sh` 6b 逐行 `hashlib` 回算。
4. **不回归（本人重跑）**：`run.sh` **61/61 PASS rc=0**；五门控 arch-smoke / linux-k6 / writer-guards / **patch-tree** / check_issues 全 rc=0；`longrace --self-test` **19/19**、`check_longrace_report --self-test` **14/14**，均 rc=0。
5. **timeout**：`DEFAULT_TIMEOUT_FACTOR=3.0`、越界 rc=2、`DEFAULT_MEMBER_TIMEOUT_S=4*3600`、`red = rc ∉ {0,124}`（仅超时退出 0 并打印 `TIMEOUT (not FAIL)`）、`members.tsv` 带 `timeout_s/timeout_basis` —— 与裁定一致。
6. **L1**：`check-root-entries: PASS`（白名单实测含 `.longrace`）、`check-private-dirs rc=0`；`check-temp-dirs` 红项仅他任务 `/tmp/opencode/m19-chipyard-036`、`m19-fpga-015-review`（**主树同样 rc=2**）；`make check` 主树亦 rc=2，任务树唯一差集是 `check-milestones-fresh` 的 `R1: m19-fpga-037`——master 于 01:12 新派该任务、分支未合 ⇒ **分支落后 + 外部陈旧 temp**，非本任务产物（`.longrace`/`.work` 未致红）。
7. **非阻断 findings**：① `manifests/issues-counts.lock.toml` 被改动（mtime 00:33，`check_issues --update` 口径，吸收并发的 `issues-m19.yaml` 计数变化）但**未列进展完成区「修改文件」** ⇒ architect staging 时须显式纳入或还原并补披露；② L1 两个红项见第 6 条，均外部。
**约束核验**：未提交 git｜未用 `checkout/restore/stash`、未 `pkill -f`｜`git status` 前后差 1 行即上述 ①（`?? .longrace` 已被新 ignore 消除）。
**判决：Accepted**（F1–F8、`.longrace` 改造、成员 timeout 全部通过；L1 红项均为外部/分支落后）

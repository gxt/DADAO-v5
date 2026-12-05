# m20-infra-042: 夜跑重建（全组件私有树 + 全平台覆盖 + 按单例墙钟筛选）

**模块**：infra
**项目里程碑**：M20
**依赖**：`m20-gem5-021`（gem5 FS 启动 Linux，vast Linux 成员的前置；未完成前该成员标 `PENDING_DEP`，不静默跳过）
**可并行分片**：否（原因：单 worktree 单写者；夜跑编排/报告/构建时长统计同属 `night_run.py` 与各测试驱动一条链；覆盖矩阵三环境 × 多引擎 × 多套件共享同一份筛选与报告代码，无法切不相交文件集）
**预估**：8–12 h（预构建脚本与时长统计 ~3 h、覆盖矩阵编排与单例筛选 ~3 h、user 驱动新建 ~3 h、gem5.fast 构建与报告收口 ~2 h，加证据 `run.sh` 与门控重跑余量；同类夜跑/跑批任务近 5 件实测中位数）
**档位**：大改（跨 `night_run.py` + 多测试驱动 + `build_gem5.py` + 报告 schema，复核 ≤60 min）
**状态**：待开始
**执行环境**：本地（全组件私有树预构建 + 夜跑编排/报告；分钟级以上/上千镜像按需派节点；预构建在夜跑窗口外完成）

## 背景

现有 `night_run.py`（`make night-run` 的实现，`tools/testcases/night_run.py`）是「全量回归成员集」的**顺序执行**编排器：10 个成员（tset×3 + arch cfx + gem5 SE×3 + gem5 FS parity + IDL 四方），按成员设超时（`gem5-se-llvm` 10800 s、`gem5-fs` 14400 s），**无全局预算、无按单例筛选、无构建时长统计**。成员直接 `make check-*` / 复用既有驱动，测试二进制沿用历史构建，构建与测试混在同一窗口；报告（`manifest.tsv`/`meta.json`/`run.log`）只有成员级 rc 与日志指针，无 case 级墙钟、无 verdict、无 long run 剔除。

用户要求（2026-12-05，逐条落）：

1. **独立 worktree + 全组件私有树**；预构建（组件与测试用例）在夜跑窗口**外**完成，构建墙钟逐组件/逐套件统计并写进报告；夜跑只跑测试。
2. **测试用例必须重建**（tset/inst/arch/LTP/kselftest/ansibench/embench），不允许复用旧二进制；记录各套件构建时长与产物 sha。
3. **commit 固定**：启动时 `git rev-parse HEAD`（脏树拒绝）、校验私有树补丁集 = HEAD、记录 qemu/gem5/chipyard-sim/vmlinux 的 sha256。
4. **覆盖矩阵**（环境 × 引擎 × 套件）：
   - **tiny**（kaiwu-tiny）：QEMU system、gem5 FS **atomic**、chipyard `WumingTinyConfig`；套件 inst、embench、ansibench 全量、picolibc、IDL 四方；
   - **vast**（kaiwu-vast）：QEMU system、gem5 FS **timing**、chipyard `WumingVastConfig`；套件 arch（cfx）、Linux（LTP + kselftest）、Linux 内 embench/ansibench/libc-test；
   - **user**（kaiwu-vast）：QEMU user、gem5 SE **atomic** 与 **timing**；套件 libc-test、llvm-ts、embench、ansibench 全量（**需新建 user 驱动**，当前只有 tiny 版且只跑四件）。
5. **筛选按单例墙钟**（不是套件总时长）：QEMU 单例 < **30 min**、gem5 < **60 min**、RTL < **120 min** 进夜跑；超阈值进 **long run 集合**（用户单独启动）。每成员报告带「用例数、成员墙钟、最长单例、平均单例」。
6. **gem5 默认 `gem5.opt`**（release + 断言）；`gem5.fast` 仅作可选加速，使用须在报告标注「无断言」并给出实测加速比。
7. 总时长 **8 h 为软建议**（非硬性）；超时记 `BUDGET_OVER`，不误判失败。
8. 报告：case 级墙钟、verdict、环境/引擎/套件、构建时长、long run 剔除清单、commit/sha。

已核实事实（现码证据，勿重复查证）：

- `night_run.py`：`DEFAULT_MEMBERS` 10 个成员、顺序执行、`MEMBER_TIMEOUTS` 按成员设；无全局预算、无按单例筛选、无构建时长；`--dry-run` 只打印成员命令；报告落 `<test-artifacts>/night/<date>/`（`manifest.tsv` 成员级 rc / `meta.json` / `run.log`）。
- `contracts/exec-envs.yaml`：tiny（qemu-system/chipyard/gem5-fs，机 kaiwu-tiny）、vast（qemu-system/gem5-fs，机 kaiwu-vast）、user（qemu-user/gem5-se，机 kaiwu-vast）。
- IDL 四方（`make check-idl-full`）与 inst 均基于 `tests/ee-tiny/run_inst_tiny.py`（**tiny** 环境：QEMU tiny / gem5 FS tiny / chipyard `WumingTinyConfig`）。
- ansibench 源树（`.work/source/<ansibench>`）有 coremark/dhrystone/hint/linpack/nbench/stream 等；现有 `tests/ee-tiny/run_ansibench_tiny.py` 只跑四件（coremark/dhrystone/linpack/whetstone），stream/hint/nbench/tripforce 标注「结构不适用」（fopen/popen/bss 过大）——全量覆盖须新建 user 驱动并处理这些结构差异。
- `tools/gem5/build_gem5.py` 只构建 `gem5.opt`（release，scons `build/DADAO/gem5.opt`）；`gem5.fast` 需加 `--variant`（现无此参数）。
- `m20-gem5-021`（gem5 FS 启动 Linux）是 vast Linux 成员的前置，未完成前该成员标 `PENDING_DEP`（不静默跳过）。

## 范围

1. **预构建阶段（夜跑窗口外，独立私有树）**：全组件（qemu / gem5.opt / chipyard-sim / llvm 已装工具链 / linux vmlinux）与全部测试用例（tset / inst / arch / LTP / kselftest / ansibench / embench / picolibc）在 `tools/infra/private_source.sh <c> <task-id>` 私有树内 apply/导出/构建；**禁复用旧二进制**；每组件/每套件记「构建墙钟 + 产物 sha256」一行；夜跑阶段只跑测试、不再构建。
2. **commit 固定**：夜跑启动时 `git rev-parse HEAD` 且**脏树拒绝**（非干净树 rc≠0 退出）；私有树补丁集与 HEAD 对齐校验（`--source-state` 复核）；记录 qemu/gem5/chipyard-sim/vmlinux 四个产物的 sha256 落报告 meta。
3. **覆盖矩阵编排**：按第 4 条矩阵生成成员（三环境 × 引擎 × 套件），成员命令显式指定引擎/机型/`--cpu-type`/RTL 配置；vast Linux 成员依赖 `m20-gem5-021` 未完成时标 `PENDING_DEP`（报告单列，不计失败、不静默跳过）。
4. **按单例墙钟筛选**：每个成员先 dry-run/单例探查得到**单例**墙钟，按阈值（QEMU < 30 min / gem5 < 60 min / RTL < 120 min）把 case 分入「夜跑集合」与「long run 集合」；long run 集合落清单（用户单独启动），不出现在夜跑报告；每成员报告带「用例数、成员墙钟、最长单例、平均单例」。
5. **gem5 变体**：默认 `gem5.opt`；`build_gem5.py` 加 `--variant` 支持 `gem5.fast`，作为可选加速；使用 fast 时报告标注「无断言」并给实测加速比（同一 case opt vs fast 墙钟）。
6. **全局预算（软）**：8 h 软建议，超时记 `BUDGET_OVER`（报告标注），不把 `BUDGET_OVER` 计入失败 verdict。
7. **报告 schema**：case 级墙钟、verdict、环境/引擎/套件、构建时长（逐组件/套件）、long run 剔除清单、commit/sha；保留现有 `--dry-run` 与单成员模式（`--member`）。
8. **user 驱动新建**：为 libc-test / llvm-ts / embench / ansibench 全量提供 user 环境驱动（QEMU user + gem5 SE atomic/timing），替代/补足现有 tiny 版四件驱动；ansibench 的 stream/hint/nbench 结构差异需给出可跑方案（如裁剪 bss/文件/管道依赖）或在报告中明确列为「结构不适用」并给出理由与证据。

## 接口规范

- 输入：
  - `tools/testcases/night_run.py`（现编排器，`DEFAULT_MEMBERS`/`MEMBER_TIMEOUTS`/报告 schema）。
  - `contracts/exec-envs.yaml`（三环境机型/引擎/装载方式，**只读不改**）。
  - 测试驱动：`tests/ee-tiny/run_inst_tiny.py`、`tests/ee-tiny/run_ansibench_tiny.py`（现四件）、`tools/testcases/parity/run_parity.py`、`tools/linux/suite/run_suite.py`、`make check-{tset-*,arch,idl-full}` 目标。
  - `tools/gem5/build_gem5.py`（现只 `gem5.opt`）。
  - `tools/infra/private_source.sh` / `--source-state`（私有树构建与补丁集校验）。
  - gem5 FS 配置 `configs/dadao/fs.py`（`--profile tiny|vast` / `--cpu-type atomic|timing`）、gem5 SE 配置 `configs/dadao/se.py`。
- 输出：
  - 改造后的夜跑编排（预构建阶段 + 覆盖矩阵 + 单例筛选 + 全局软预算）。
  - 新报告 schema（case 级墙钟 / verdict / 环境·引擎·套件 / 构建时长 / long run 剔除清单 / commit+sha）。
  - user 环境新驱动（libc-test/llvm-ts/embench/ansibench 全量）。
  - `build_gem5.py --variant`（gem5.fast 可选）。
  - 证据 `run.sh`（运行期证据目录内，固定名）。
- 约束：
  - **独立 worktree（分支 `m20-infra-042`）**；实现阶段不提交 git（由 architect 收尾显式 staging 提交）。
  - 全组件/全用例构建一律在私有树（`private_source.sh <c> <task-id>`）；共享源树只读；预构建在夜跑窗口外完成。
  - **不改 `spec/`、`contracts/`/`.tao/contracts/`、版本号**；不改引擎语义（gem5/芯片模型只作载体，不碰 `components/**` 补丁；`build_gem5.py` 仅加变体开关，不改构建语义）。
  - 还原一律 `cp`+md5（还原后重建，禁假绿）；禁 `git checkout/restore/stash`；禁 `pkill -f`；禁 `git add -A`。
  - 完成区 ≤30 行、审阅记录每轮 ≤40 行；任务书无具体运行期路径；证据脚本固定「运行期证据目录内的 `run.sh`」；日志 `<TASK-ID>-<purpose>.log`。
  - 长跑（>10 min）必须后台 + 落 PID/日志；跑前查磁盘与负载（`remote.py status`/`make check-disk`）；测试并发 = 本机核数 × 3/4。
  - 术语红线：`bank`=寄存器组；`gem5.fast` 标注「无断言」，不给周期数当证据。

## 验收标准

1. **dry-run / 单成员可跑**：`night_run.py --dry-run` 与 `--member scope:suite=cmd` 均 rc=0，打印成员清单/命令；覆盖矩阵三环境 × 引擎 × 套件齐全（贴真实输出）。
2. **报告字段齐全**：报告含 case 级墙钟、verdict、环境/引擎/套件、构建时长（逐组件/逐套件一行）、long run 剔除清单、commit + qemu/gem5/chipyard-sim/vmlinux sha256；贴真实报告片段。
3. **按单例筛选注入**：把某成员单例阈值调到极小 ⇒ 该 case 进入 long run 清单、**不出现**在夜跑报告（贴夜跑报告 grep 0 命中 + long run 清单命中）→ `cp`+md5 还原阈值 ⇒ 回绿（case 回到夜跑报告）。
4. **构建时长真实**：预构建阶段每组件/每套件一行构建墙钟 + 产物 sha256，且用例重建（禁复用旧二进制，贴重建前后产物 mtime/sha 变化或删除旧产物后重建成功证据）。
5. **commit 固定**：脏树时夜跑拒绝启动（注入一个未跟踪文件 ⇒ rc≠0；删除 ⇒ 回绿）；报告 meta 含 `git rev-parse HEAD` 与四产物 sha256。
6. **BUDGET_OVER**：软预算超时记 `BUDGET_OVER` 不误判失败（贴 self-test 或注入证据）。
7. **gem5.fast 标注**：`build_gem5.py --variant fast` 产 `gem5.fast`；用 fast 的报告标注「无断言」并给实测加速比（贴同一 case opt/fast 墙钟）。
8. **门控**：`make check`（L1 静态 + 冒烟）受影响项 rc=0；`python3 tools/infra/check_knowledge_refs.py`（或 `make check-knowledge-refs`）rc=0（无具体 `.work/**` 路径）；贴真实输出 + 退出码。
9. **注入可达 FAIL（每条有反例）**：上述注入均「红 → `cp`+md5 还原 → 绿」，禁恒真、禁两支同结果。
10. **证据**：一条 `run.sh` 跑完全部验收项；`run.sh` 在主工作树执行须拒跑（rc≠0）。

## 待裁定 / 说明

1. **任务编号**：主会话原定 `m20-infra-040`，但该号已被 `m20-infra-040-gem5输出目录约定`（已验证）占用、`m20-infra-041` 亦占用；按「新号取全仓最大 +1」规则，本任务与分支均用 `m20-infra-042`。若主会话坚持 040，须先解决编号冲突（本子代理按规则改号为 042）。
2. **gem5.fast 语义**：fast 无断言，仅作可选加速；「周期数不作证据」「设备覆盖可能缩减」的口径变化，涉及验收断言取舍时先落「待裁定」交主会话，不自行降低验收口径。
3. **user 驱动形态**：新建独立驱动 vs 扩展 `run_ansibench_tiny.py` 二选一；若扩展侵入 tiny 在跑任务，允许独立驱动并写明理由。
4. **ansibench 结构不适用的件**（stream/hint/nbench/tripforce）：给可跑方案（裁剪/改依赖）或报告中明确「结构不适用」+ 理由 + 证据，二选一，不静默跳过。
5. **单例筛选的探查成本**：筛选需先得单例墙钟，探查阶段本身是否计入夜跑窗口/预算，由工程师在实现中给出口径并在报告标注。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

按轮次追加，每次返工新增一轮。

#### 第 1 轮 engineer 自审

#### 第 1 轮 reviewer 验收

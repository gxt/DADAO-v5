# m24-linux-006: 修复内核剩余审查问题

**模块**：linux
**项目里程碑**：M24
**依赖**：无（与其它 linux 组件任务串行）
**可并行分片**：否（内核组件单写者/同一内核构建）
**预估**：2–4 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地

## 背景

审查基线 `ea800173b` 清单剩余明确应修项（第 6/7 节）：

1. **#33**：PID 1 被信号杀死时退出码为 0（`kernel/linux/patches/arch/dadao/kernel/early_console.c.patch:246-248`）：`dadao_init_exit(int status)` 只取 `(status >> 8) & 0xff`，未编码信号值；按 Linux/现有 semihosting 退出码约定编码信号值，使信号终止不伪装成成功 0（若规范/契约未定义编码方式，先写待裁定，不自行发明）。
2. **#34**：内核测试套件跳过重建时不看源码和配置变化（`kernel/tools/linux/suite/run_suite.py:214-230`）：加输入指纹（源码/配置/构建输入），输入变化必须重建，不得复用旧产物。
3. **#50**：终端收到 ^D 后持续 EOF（`kernel/linux/patches/arch/dadao/kernel/semihost_tty.c.patch:302,409`）：核对 canonical/read 语义，修复 EOF 状态（如 `semihost_eof` 清除/正确重读），符合终端 EOF 语义且不影响已有交互/退出用例。

## 目标 / 范围

1. 用 `sdd/flow/private_source.sh linux m24-linux-006` 建私有源树；#33/#50 修改对应内核源码并用 `make_patch.py` 重导出补丁（禁手改 `.patch`），#34 直接修改 `kernel/tools/linux/suite/run_suite.py`；更新 `kernel/linux/changelog.md`（只写事实）。先为每项写可失败测试/复现确认（#33 构造 PID1 被信号杀死；#34 改输入后验证跳过/重建；#50 交互/脚本 ^D 后再次读取验证）。
2. 私有构建 K6 内核（不写共享源/构建树，按 `DADAO_LINUX_SOURCE`/`DADAO_LINUX_BUILD`），验证三项修复并跑相关 K5/K6/套件回归；不回归已有 shell/tty/退出路径。
3. 可达 FAIL 注入（独立 phase；`cp`+md5 还原；禁 `git checkout/restore/stash`）：每项至少 1 路（共 ≥3 路）撤修复使对应测试红，还原重建回绿。
4. 门控：私有源根 `check-patch-tree` 0 problem、E1 clean/base+1、`series` 一致；`check-component-changelog`/`check-index-blobs`/`check-knowledge-refs`/`check-dirs`/`check-manifests-guard`/`check_task_number_refs.py --check`/`check_milestone_residue.py --check`/`make check`（既有基线红逐行归因）；证据脚本落运行期证据目录内的 `run.sh`：默认+注入 rc=0、主工作树拒绝 rc=2、变更集 = 未提交 ∪ `$BASE..HEAD` 仅声明文件。
5. 完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮 engineer 自审写入任务书；口径不明写「待裁定」交主会话。

## 约束

- 允许改：`kernel/linux/patches/**`（私有树导出）、`kernel/linux/changelog.md`、`kernel/tools/linux/suite/run_suite.py`、必要测试/本任务书；不改 spec/contracts/QEMU/gem5/LLVM/RTL/userland；不升版本号；不 commit/push；临时目录按 `AGENTS.md` §8。
- 不写共享源/构建树；注释遵循 `AGENTS.md` §9。

## 完成区

**测试结果**：运行期证据目录内的 `run.sh --default` 79/79 rc=0；`run.sh --inject` 75/75 rc=0；主工作树拒绝 rc=2。探针：`pid1_signal_exit_probe.py` 6/6（`_exit(7)`→7、无 VMA 读 SIGSEGV→139）；`suite_rebuild_probe.py` 44/44；`console_termios_probe.py` 15/15（`ab^D` 后重读新行、空 VEOF 后重读新行）。修复前红：PID1 信号段 2/3（segv 退码 0）、suite 35/44、console 11/15（`P1 eof-reread ok=0`）。回归：`check_k6.py --no-build` 90/90、`check_k6_interactive.py --no-build` 28/28、`check_k5.py --only SR` 60/60、单用例 `run_suite.py --only mm-map-fixed-noreplace` rc=0 且 verdict PASS、`kernel-image.json` 含输入指纹。门控：`check-component-changelog`/`check-index-blobs`/`check-knowledge-refs`/`check-dirs`/`check-manifests-guard`/`check_task_number_refs.py --check`/`check_milestone_residue.py --check`/`check-config-pins`/`check_tests_index.py` rc=0；私有源根 `check-patch-tree` 14 patch set/553 patches OK、`--source-state linux` `count=1 clean=True content=OK`、`make_patch` 0 written/112 unchanged、`series` 双向一致；`make check` rc=2，既有基线红 `check-cfx-aliases`/`check-isa-coverage`/`check-run-artifacts`/`check-temp-dirs` 与分叉点基线逐行 diff 为空、本任务 0 命中。
**修改文件**：`kernel/linux/patches/arch/dadao/kernel/early_console.c.patch`、`kernel/linux/patches/arch/dadao/kernel/semihost_tty.c.patch`（私有源树 `make_patch.py` 重导出）、`kernel/linux/changelog.md`、`kernel/tools/linux/suite/run_suite.py`、`kernel/tests/unit/linux/console_termios_probe.c`、`kernel/tests/unit/linux/console_termios_probe.py`、`kernel/tests/unit/linux/pid1_signal_exit_probe.py`（新）、`kernel/tests/unit/linux/suite_rebuild_probe.py`（新）、本任务书。
**验收结果**：
- #33：`dadao_init_exit()` 以 `status & 0x7f` 判信号终止并输出 `128 + signal`（与既有 shell/`suite_init.c`/gem5 SE 约定同口径，`contract-semihosting` 只要求忠实传播至宿主），正常退出仍取 `(status>>8)&0xff`；信号终止不再返回 0。
- #34：`build_kernel()` 记录 `input_fingerprint`（源码 git HEAD+跟踪/未跟踪内容、`.config` sha256、构建脚本与工具链状态/路径/ccache/target），任一变化或旧记录无指纹均重建；未变时仍跳过。
- #50：canonical `read()` 返回 VEOF 行数据或零长度 EOF 后清除 `semihost_eof`，后续读取等待新输入。
- 注入（独立 phase，`cp`+md5 还原，禁 git checkout/restore/stash）：撤 #33（恢复右移 8 位）→ pid1 红（sig 退码 0）→ 还原重建绿；撤 #50（去清除）→ console 红（`P1 eof-reread ok=0`）→ 还原重建绿；撤 #34（指纹比较恒真）→ rebuild 探针红（config change 未重建）→ 还原绿；私有源与仓库文件 md5 对账恢复。
- 变更集 = 未提交 ∪ `$BASE..HEAD` 恰 9 文件、与「修改文件」逐项一致；无共享源/构建树写入。
**新发现/坑**：① Linux 致命信号退出时 `do_exit` 的 `group_exit_code` 为纯信号号（低 7 位），不是 `signal<<8`；PID 1 默认忽略非 SIGKILL 信号，但用户态缺页经 `force_sig_fault()` 会清 `SIGNAL_UNKILLABLE` 并以默认动作杀死 PID 1，可作端到端负例。② `run_suite` 旧记录缺指纹必须视为不匹配重建，否则升级后仍假绿。③ K6 门控在私有构建树需把 busybox 构建产物只读链接到私有构建父目录（`make_initramfs` 与 `check_k6` 按 `linux_build_dir().parent/busybox` 解析），`--no-build` 可避免写共享 busybox 源/构建树。④ 内部信号/终端测试的期望输出需兼容 `/dev/console` 的 OPOST/ONLCR（`\n`→`\r\n`）。
**遗留问题**：无未完成项。

## 审阅记录

### 第 1 轮 engineer 自审

**审查范围**：`dadao_init_exit()` 的 wait 状态信号判定与正常退出分支；`semihost_tty.c` canonical `read()` 的 `semihost_eof` 消耗路径与 `copy_to_user` 失败顺序；`run_suite.py` 的源码/配置/构建输入指纹与记录兼容性；三个探针/证据脚本的断言可达 FAIL、注入与还原、变更集口径；注释与出处遵循 `AGENTS.md §9`。

- 逻辑正确性：信号退出 `status & 0x7f` 判信号（含 coredump 位时仍得信号号）、正常退出取高 8 位；`EOF` 清除覆盖「有数据」「空行零长度」两条返回路径，`copy_to_user` 失败时不清以保留输入状态；指纹覆盖工作树跟踪改动、未跟踪文件内容、HEAD、`.config`、构建脚本、工具链 stat/路径、ccache 与 target，旧记录无指纹判不匹配。
- 设计与惯例：不新增外部依赖；指纹隔离在 `run_suite.py` 内部函数，记录格式升 2 但旧记录安全触发重建；探针复用既有 musl/K6 切片构建与 `k0.build_firmware`；未改函数签名。
- 注释/出处：新增注释只述契约/事实（Linux wait 状态编码、EOF 非粘滞），无任务号/日期/人名/辩解句；`check_task_number_refs.py --check` rc=0。
- 防造假：修复前后红/绿、三路注入（源码 diff 非空、md5 变化→`cp`+md5 还原→私有源 clean→重建绿）、门控与 `make check` 归因均真实执行；默认/注入 phase 目录与 tag 独立；证据脚本无 `tee` 吞退出码。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 PID1 探针标记匹配失败：`/dev/console` OPOST/ONLCR 把 `\n` 转成 `\r\n` | ✅已修 | 探针断言改为不含换行的标记前缀 | pid1 探针 6/6；红日志 segv 退码 0 |
| F2 `suite_rebuild_probe` 绝对调用次数在首个失败后级联假 FAIL（18 项） | ✅已修 | 改为每步 `len(calls)` 差值断言 | 修复前精确 9 项红、修复后 44/44 |
| F3 `suite_rebuild_probe` 内联 `__import__("json")` 可读性差 | ✅已修 | 顶部 `import json` | `py_compile` rc=0、44/44 |
| F4 工具链指纹仅 stat size/mtime_ns，同大小同 mtime 替换可能漏检 | ✅已修 | 指纹增 `ctime_ns` | 44/44 与默认/注入复跑 |

**判决**：finding 全部已修；无未修 finding，状态置「待验收」。

### 第 1 轮 architect 提交审核（WIP）

**档位**：WIP（状态待验收，reviewer 尚未验收）→ 前缀 `WIP:`。

**文件集对账**：`git status --porcelain -uall` 变更集 = 未提交 9 文件（7 改 + 2 新），与完成区「修改文件」逐项一致、无越界：
- 补丁 `early_console.c.patch`/`semihost_tty.c.patch` 为私有源树 `make_patch.py` 重导出（blob hash 与行数变更、非手改）。
- `series`（`kernel/linux/series`）112 行，`git diff HEAD -- kernel/linux/series` 为空 ⇒ 112 不变。
- 受管清单 `kernel/.manifests.toml` 为 metadata-only（`[[component]]` 2 项、files 0/subdirs 0），新增测试文件无需登记；`check-manifests-guard` 绿（PASS，EXIT=0）。
- 无 spec/contracts/QEMU/gem5/LLVM/RTL/userland 越界；运行期 run.sh/私有源/构建不入提交（gitignored）。

**提交 1**（engineer 文件 8 个，`WIP: m24-linux-006 修复内核剩余审查问题`）：`61a4361a347adfeae674078bc713935fb6201928`。

**finding 处置**：engineer 自审 F1–F4 均已修并附复验证据，无未修 finding。

### 第 1 轮 reviewer 验收（2026-12-19 06:00）

**对象**：BASE `895a357cb7efa0fad54c997a2aa006c73e2e5dcd`，HEAD `4c3a54bebb8a505fd16adcb7917379093e053c7a`；提交审核与完成区所引提交逐个 `git cat-file -t` 为 `commit`。变更集（未提交 ∪ `$BASE..HEAD`）恰 9 文件，与「修改文件」一致；写本记录前 `git status --porcelain -uall` 为空，写后仅本任务书 ` M`。复核前后 8 个交付文件 md5 与复核前快照一致；`.work`/`.dadao` 为软链主工作树。

**证据脚本**：运行期证据目录内的 `run.sh`（md5 `d55c3af002199ed5cbbb81a12fc0d524`）逐段审核：default 与 inject 用独立 phase 目录，注入均为「改→红→cp+md5 还原→回绿」，变更集取 BASE 并集，主工作树以 `git worktree list` 首项判。

**重跑记录**（本任务 worktree 亲自执行）：

```
$ bash <运行期证据目录>/run.sh --default   → rc=0  (79 [OK] / 0 [FAIL]，SUMMARY: PASS=79 FAIL=0)
$ bash <运行期证据目录>/run.sh --inject    → rc=0  (75 [OK] / 0 [FAIL]，SUMMARY: PASS=75 FAIL=0)
$ bash <运行期证据目录>/run.sh --default   → run.sh: refusing to run in the main worktree   rc=2
$ SUITERB_TMP=<运行期复核目录> python3 kernel/tests/unit/linux/suite_rebuild_probe.py → rc=0  suite_rebuild_probe: PASS (44/44)
$ K6G_TMP=<运行期复核目录>/k6g python3 kernel/tests/unit/linux/check_k6.py --no-build → rc=0  check_k6: 90/90 passed
$ K6G_TMP=<…>/k6g K6I_TMP=<…>/k6i python3 kernel/tests/unit/linux/check_k6_interactive.py --no-build → rc=0  check_k6_interactive: 28/28 passed
```

- default 段内：private-source 0；`make-patch: 0 written, 112 unchanged`；patch-tree `linux: 112 patch(es)` 且 stderr 0 字节；`--source-state linux: OK HEAD=63036a9fbc98 count=1 clean=True content=OK`；`series` 双向 diff rc=0；rebuild 44/44、pid1 6/6、console 15/15；k6、k6-interactive、k5-SR 全过；单用例 suite PASS 且 `kernel-image.json` 含指纹；`make -k check` rc=2，红项 `[check-cfx-aliases check-isa-coverage check-run-artifacts check-temp-dirs]` 全部归入基线，unexpected 与 known-red diff 为空、本任务 0 命中；基线临时 worktree 已移除。
- 门控：`check-component-changelog`（12 文件×4 断言）rc=0；`check-index-blobs` rc=0；`check-knowledge-refs` PASS（0 具体 `.work` 引用、0 悬空）rc=0；`check-dirs` rc=0；`check_manifests_guard.py` rc=0；`check_task_number_refs.py --check` rc=0；`check_milestone_residue.py --check` rc=0；`check-config-pins` rc=0；`check_tests_index.py` PASS（521 条）rc=0；写本记录后重跑 `check-knowledge-refs` rc=0。

**独立注入**（不复用 engineer 三路注入点；`cp`+md5 还原，未用 git checkout/restore/stash）：

- ① #50 私有源 `semihost_tty.c`：仅在 `n < semihost_in_len` 时清 `semihost_eof`（VEOF 后有数据的清除路径）。md5 `5aa63112f2f18bf25002d8211b04129a` → `f9d256ea…` → `console_termios_probe.py` rc=1 `FAIL: P1 eof-reread reported ok=0` → 还原 md5 相等、私有源 status 空 → inject 段 `console:inj-rest` rc=0（15/15 回绿）。
- ② #34 仓库 `run_suite.py`：`saved.get("input_fingerprint", fingerprint)`（旧记录视为无变化）。md5 `aaa9d280…` → `21535ba2…` → probe rc=1 `[FAIL] legacy record rebuilds | expected=1 actual=0` → 还原 md5 相等、status 空 → 重跑 rc=0 `PASS (44/44)`。
- 两次注入均重建 K6 内核；`run.sh --inject` 亦在独立 phase 目录下重建内核并三次红→绿。

**约束核验**：9 文件均在允许范围，未触 spec/contracts/QEMU/gem5/LLVM/RTL/userland；未写共享源/构建树；未升版本号；未 commit/push。`series` 112 不变；补丁为 `make_patch.py` 幂等导出、非手改。新增注释只写 wait 状态编码与 EOF 非粘滞事实，无任务号/人名/日期/辩解句；探针与代码正文 grep 任务号/日期命中 0；本任务书 grep 运行期与宿主路径命中 0；完成区 13 行、本记录 41 行。

**技术核对**：

- #33：`dadao_init_exit()` 以 `status & 0x7f` 判信号终止并返回 `128 + sig`，正常退出取 `(status >> 8) & 0xff`，与 `kernel/exit.c` `group_exit_code ?: code` 口径一致；QEMU `SYS_EXIT`（`ret = arg1` 后 `exit(ret)`）忠实传递该值，探针 `exit7`→7、`segv`→139（信号号取自 uapi 头）。任务书要求「规范未定义编码方式则先写待裁定」，本实现沿用既有 shell 约定、未新增编码。
- #34：指纹覆盖 HEAD、跟踪改动、未跟踪文件内容、`.config` sha256、构建脚本 sha256、工具链 resolved/size/mtime/ctime、ccache、target、source/build 路径；旧记录无指纹判不匹配；相同输入跳过。记录 `format` 1→2，旧记录读入后必重建。
- #50：canonical `read()` 的有数据与空行两条返回路径均清 `semihost_eof`，`copy_to_user` 失败时不清；`TCSETSF`、切非规范、`TCFLSH` 的既有清除保持。
- 探针非恒真：每步断言 `len(calls)` 差值；覆盖源码/配置/构建输入变化与未变化、旧记录、vmlinux 变化与缺失。

**finding**：

- R1（非阻断，探针覆盖缺口）：`suite_rebuild_probe.py` 对指纹中的路径字段 `source_dir`/`build_dir` 无断言。以「删除 `build_inputs_fingerprint()` 的 `source_dir`/`build_dir`」注入后 probe 仍 rc=0 `PASS (44/44)`；指纹实现含这两字段且逻辑正确，仅探针缺覆盖，交 `longrace` 或后续任务补齐。
- R2（非阻断，语义选择供终审确认）：PID 1 被信号杀死时退出码从 `0` 变为 `128+signal`，属任务要求的行为变化；`check_k6_interactive` 的 `exit 0` 路径仍 28/28，其它套件以退出码 0/1 判定，未受影响。

**判决**：**Accepted**。R1、R2 为非阻断；longrace 夜间全量不在单任务复核内，未复跑全量 274。

### 交叉复核（第 1 轮，/complete 步骤 2.5，2026-12-19）

**对象**：BASE `895a357cb7efa0fad54c997a2aa006c73e2e5dcd`、HEAD `4c3a54bebb8a505fd16adcb7917379093e053c7a`；未提交仅本任务书 reviewer 验收记录（41 行）。

**关键核验**：
- 变更集 `git diff master...HEAD --name-only` 恰 9 文件，与完成区「修改文件」逐项一致（8 交付 + 本任务书）；三处引提交 `git cat-file -t` 均 `commit`。
- #33：`dadao_init_exit()` 以 `status & 0x7f` 判信号、`sig ? 128 + sig : (status>>8)&0xff`，与既有 `suite_init.c:313` `128 + WTERMSIG` 及 `contract-semihosting §5`「退出码忠实传播」同口径，未发明新编码；补丁 `early_console` `285→291`、`semihost_tty` `657→663` 行幂等导出、非手改。
- #34：`input_fingerprint` 覆盖源码 git HEAD+跟踪/未跟踪、`.config` sha256、构建脚本、工具链 size/mtime/ctime、ccache、target、source/build 路径；旧记录无指纹判不匹配；记录格式 1→2。
- #50：canonical `read()` 有数据与空行两条返回路径均清 `semihost_eof`，`copy_to_user` 失败不清；既有 TCSETSF/切非规范/TCFLSH 清除保持。
- `series` 112 不变；`kernel/.manifests.toml` 无 files/subdirs 清单，新测试文件无需登记；任务书无运行期/宿主路径；完成区 12 行（≤30）；交付文件 grep 任务号/日期命中 0；新增注释只写契约/事实。

**R1/R2 处置**：R1（探针对 `source_dir`/`build_dir` 路径字段缺断言）确认非阻断——实现含两字段且逻辑正确，仅探针覆盖缺口，登记交 `longrace`/后续补齐。R2（PID1 信号退出 0→128+signal）确认符合任务书 #33——正常退出 `sig=0` 仍走 `(status>>8)&0xff`，未影响既有套件 0/1 判定口径，非阻断。

**判决**：复核确认 reviewer **Accepted** 成立，无遗漏关键验收项、无约束违反、判决无过严或过松。仅一处格式微瑕（reviewer 记录 41 行，略超每轮 ≤40 行软限），非阻断。

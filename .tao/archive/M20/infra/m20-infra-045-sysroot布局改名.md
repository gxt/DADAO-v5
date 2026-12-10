# m20-infra-045: sysroot 布局改名（musl → dadao-linux-musl，picolibc → dadao-unknown-elf）

**模块**：infra
**项目里程碑**：M20
**依赖**：无（注：`m20-infra-044` 已落 `.dadao/picolibc` 与 `.longrace` 软链布局，本任务在其产物上改名，不改 longrace 语义）
**可并行分片**：否（原因：单一真源 `manifests/install-dirs.lock.toml` + `tools/infra/paths.py` + `Makefile` + `tools/infra/sync_node_artifacts.sh` + 全部消费方共享同一套 sysroot 路径与门控清单，无法切不相交文件集；单 worktree 单写者）
**预估**：3–5 h（改名 + 布局 ~0.5 h、paths/manifest/门控 ~1 h、消费方按 libc 归位 ~1 h、确定性 picolibc 安装 + musl/picolibc 各 1 例编译链接 ~0.5 h、节点同步清单 + 门控/证据收口 ~1 h，加余量）
**档位**：大改（跨 manifest + paths + Makefile + 消费方 + 节点同步脚本，复核 ≤60 min）
**状态**：已验证
**执行环境**：本地

## 背景

**用户裁定（2026-12-06）**

- picolibc → `dadao-unknown-elf`（裸机/金属，`none-elf` 语义）；
- musl → `dadao-linux-musl`（Linux + musl）；
- 立 infra 任务完成改名与布局。

**已核实事实（现码证据；工程师不必重复查证，但须按「待裁定/说明 §1」复核盘上现状）**

1. 单一真源 `manifests/install-dirs.lock.toml:6`：`target_sysroot_dir = ".dadao/dadao-unknown-elf"`（注释 `# D5：target sysroot`）；`tools/infra/paths.py` 经 `_resolve_key("target_sysroot_dir", …)` 解析（`_REQUIRED_KEYS` 含该键），返回绝对 realpath。**无环境变量覆盖**（`DADAO_INSTALL_ROOT` 只整体重定位 sdk_dir，不改键名）。
2. 现行 `.dadao/dadao-unknown-elf` 是 **musl** sysroot（`lib/` 含 `libc.a`、`libc.so`、`ld-musl-dadao.so.1 -> libc.so`、`libc_pic.a`；`include/` 是 `include/`）。**但盘上已混入 picolibc 产物**（`lib/` 里有 `crt0*.o`/`libcrt0*.a`/`picolibc*.ld`/`libsemihost.a`/`libdummyhost.a`/`libg.a`/`libnosys.a`/`libm.a`，`include/` 有 `picolibc.h`/`newlib.h`/`picotls.h`/`semihost.h`）——根因是 `tools/infra/build_picolibc.py:55` 的 `SYSROOT = paths.target_sysroot_dir()`，把 picolibc 装进了 musl 目录（**同名冲突**：两套都有 `libc.a`/`crt0*`/头文件，不能同目录）。
3. **picolibc 目前已在 `.dadao/picolibc`**（由 `m20-infra-044` 的 longrace prebuild 分区落盘，含 `include/` + `lib/libc.a`；`.longrace/source/picolibc -> .dadao/picolibc`、`.longrace/source/musl -> .dadao/dadao-unknown-elf` 软链，见 `m20-infra-044` 证据 run.sh 的 `want` 字典）。**这是用户"picolibc 不在 `.dadao`"事实之后的新变化**——本任务的实际动作是「`.dadao/dadao-unknown-elf`(musl) → `.dadao/dadao-linux-musl`」+「`.dadao/picolibc`(picolibc) → `.dadao/dadao-unknown-elf`」两个改名，并让 `build_picolibc.py` 确定性安装到新名。
4. 主流惯例（用户引用）：`arm-none-eabi`/`riscv64-unknown-elf` = 裸机（newlib/picolibc），`*-linux-musl` = Linux+musl；裸机 triple 不塞 libc 名。落地为 **sysroot 目录名**按 libc 语义区分，**不是**新增 LLVM triple。
5. `target_sysroot_dir()` 消费方（`grep -rn target_sysroot_dir`，22 处）按 libc 分类：
   - **musl（保持 `target_sysroot_dir()`，语义 = musl）**：`tools/infra/build_musl.py:1226`（安装 libdir）、`tools/infra/check_musl_freshness.py:484`（核已装 libc.so）、`tests/ee-user/run_ansibench_user.py:49`（SYSROOT 链接）、`tools/testcases/l3_run.py:226`（`lib/libc.so` 入口）。其余 ee-user/ee-system 用 `musl_include_flags()`/`musl_src()` 直接指 `.work/source/musl`（源树，非 sysroot），不受本次改名影响。
   - **picolibc（改用新 `picolibc_sysroot_dir()`）**：`tools/infra/build_picolibc.py:55`、`tools/infra/test_picolibc_smoke.py:76`、`tests/ee-tiny/run_picolibc_clock_probe.py:76`、`tests/ee-tiny/run_picolibc_tests_tiny.py:116`、`tests/ee-tiny/run_ansibench_tiny.py:102`（用 `crt0_tiny_picolibc.S` + `picolibc_noflash.ld`）、`tests/ee-tiny/run_semi_close_elapsed_probe.py:56`（同）。
6. `tools/infra/writer_guard.py:130` "sysroot" 组件路径 = `(".dadao/dadao-unknown-elf", ".work/source/musl", ".work/source/picolibc")`，须同步新目录名（含 picolibc sysroot）。
7. `tools/infra/sync_node_artifacts.sh` 的 `FILES` 目前**只同步 `.dadao/cross-toolchain`**（`TOOLCHAIN=1` 时），**不同步 sysroot**；范围 §4 要求把两套 sysroot 纳入清单/校验。
8. `tools/infra/check_dirs.py` 的 `REQUIRED_KEYS`/`CHILD_KEYS` 与 `paths.py` 的 `_REQUIRED_KEYS`/`_GETTERS`/`_print_make_vars` 都硬列了 `target_sysroot_dir` 键；新增 `picolibc_sysroot_dir` 键须同步这三处 + manifest。
9. `Makefile:19/23` 用 `paths.py target_sysroot_dir` 得 `TARGET_SYSROOT_DIR`；`Makefile:854-855` 的 `install-host` 段写 sysroot `README.md`（正文硬写 `dadao-unknown-elf`），须同步新名与 picolibc sysroot。

**关键边界（红线，违规即 FAIL）**

- **LLVM target triple `dadao-unknown-elf` 不变**：全仓 `-target dadao-unknown-elf` / `--triple=dadao-unknown-elf` 是 ISA/项目 triple（ADR-0055），与本次 sysroot **目录**改名无关，**一律不动**。本任务只改 sysroot **目录名** + manifest/paths 定位，不引入 `dadao-linux-musl` 这个新 triple（那属 LLVM 后端注册，另行立项）。若主会话意图含 triple 变更，先停报主会话（见「待裁定/说明 §2」）。
- **不改 `spec/`、`contracts/`/`.tao/contracts/`、版本号**；musl/picolibc 的编译产物语义、ABI、编码不变，只换目录名与定位。
- `.dadao/` 是 gitignored 文件系统产物，改名是**文件系统操作**（`mv` + 重建），不是 git 操作；唯一 git 落盘改动是 `manifests/install-dirs.lock.toml` + `paths.py` 等**定位代码**。

## 范围

1. **改名 musl**：`.dadao/dadao-unknown-elf` → `.dadao/dadao-linux-musl`（musl sysroot）；`manifests/install-dirs.lock.toml` 的 `target_sysroot_dir` 指向新名。盘上该目录现混入的 picolibc 产物（`crt0*`/`libcrt0*`/`picolibc*.ld`/`libsemihost.a`/`libdummyhost.a`/`libg.a`/`libnosys.a`/`libm.a` + picolibc 头）**清出**到 picolibc sysroot，使 musl sysroot 只含 musl 产物（可 `mv` 后重跑 `build-musl`/`build-musl-shared` 得到一个干净 musl sysroot）。
2. **新增 picolibc sysroot `.dadao/dadao-unknown-elf`**：把现有 `.dadao/picolibc`（`include/` + `lib/`：`libc.a`、`crt0*.o`/`libcrt0*.a`、`picolibc*.ld`、`libsemihost.a` 等）改名/安装到 `.dadao/dadao-unknown-elf`；`build_picolibc.py` 改从 `.work/build/picolibc` **确定性安装**（`-Dprefix=<picolibc sysroot>`，sha 记录 `include/`+`lib/` 内容，工具链戳记守卫沿用 ISS-248）。
3. **paths**：`target_sysroot_dir()` 语义明确为 **musl**（指向 `.dadao/dadao-linux-musl`）；新增 `picolibc_sysroot_dir()`（指向 `.dadao/dadao-unknown-elf`），并在 `_REQUIRED_KEYS`/`_GETTERS`/`_print_make_vars`/`check_dirs.py` 的 `REQUIRED_KEYS`+`CHILD_KEYS`/`Makefile` 的 install-dir 变量集同步。所有消费方按 libc 选正确 sysroot（musl→`target_sysroot_dir()`，picolibc→`picolibc_sysroot_dir()`）；工具链选项/测试驱动/qemu/gem5 链接/Linux 构建逐一归位，`grep -rn target_sysroot_dir` 与 `grep -rn '\.dadao/dadao-unknown-elf\|\.dadao/picolibc'` 双扫零残留（除历史/归档）。
4. **节点同步**：两套 sysroot 都纳入 `sync_node_artifacts.sh` 的同步清单（`FILES`/`DIRS`）与校验（md5 逐件）；`DRY_RUN=1` 自检通过；实际同步（若节点无窗口则写明命令+判据，保留后续步骤）。
5. **文档/ADR**：`ADR-0016 D5` 布局说明需更新（D5 由单一 `dadao-unknown-elf` 改为 musl+`dadao-linux-musl` 与 picolibc+`dadao-unknown-elf` 双 sysroot）。**若 ADR 决策正文需语义变更，先报主会话，不自行改语义**；`manifests`/`README`/`docs`（含 `MEMORY.md` 反套用清单里若有 sysroot 布局引用）同步。`Makefile:854-855` 的 README 生成正文同步新名 + 补 picolibc sysroot。
6. **验收**：musl 与 picolibc 各抽 1 个用例编译链接成功（互不污染：musl 用例不链 picolibc `crt0*`/`libsemihost`，picolibc 用例不链 musl `libc.so`/`ld-musl`）；`check-dirs`/`check-manifests-guard`/`check-knowledge-refs`/`make check`（L1）绿；grep 旧名残留为零（除历史/归档）；证据 `run.sh`。

## 接口规范

- 输入：
  - `manifests/install-dirs.lock.toml`（单一真源）、`tools/infra/paths.py`、`tools/infra/check_dirs.py`。
  - `tools/infra/build_picolibc.py`（当前装到 `target_sysroot_dir()`，须改）、`tools/infra/build_musl.py`、`tools/infra/check_musl_freshness.py`。
  - 消费方：`tools/infra/test_picolibc_smoke.py`、`tests/ee-tiny/{run_picolibc_clock_probe,run_picolibc_tests_tiny,run_ansibench_tiny,run_semi_close_elapsed_probe}.py`（picolibc→改）；`tests/ee-user/run_ansibench_user.py`、`tools/testcases/l3_run.py`（musl→保持）；`tools/infra/writer_guard.py`、`tools/infra/sync_node_artifacts.sh`、`Makefile`。
  - 盘上现状：`.dadao/dadao-unknown-elf`（musl+混入 picolibc）、`.dadao/picolibc`（picolibc）、`.work/build/picolibc`、`.work/source/musl`、`.longrace/source/{musl,picolibc}` 软链。
  - `.tao/adr/adr-0016-dadao-install-layout.md`（D5 段）、`.tao/knowledge/MEMORY.md`（如含 sysroot 布局引用）。
- 输出：
  - 改后的 `manifests/install-dirs.lock.toml`（`target_sysroot_dir` 改名 + 新增 `picolibc_sysroot_dir`）、`tools/infra/paths.py`（新 `picolibc_sysroot_dir()` + 键/CLI 同步）、`tools/infra/check_dirs.py`、`tools/infra/build_picolibc.py`（装到 picolibc sysroot + sha 记录）、`tools/infra/writer_guard.py`、`tools/infra/sync_node_artifacts.sh`、`Makefile`、上述 picolibc 消费方 4+1 文件。
  - 盘上双 sysroot：`.dadao/dadao-linux-musl`（musl）、`.dadao/dadao-unknown-elf`（picolibc），各自 `include/`+`lib/` 干净、互不污染。
  - 证据 `run.sh`（运行期证据目录内，固定名）。
- 约束：
  - **独立 worktree（分支 `m20-infra-045`）**；实现阶段不提交 git（由 architect 收尾显式 staging 提交）。
  - **不改 `spec/`、`contracts/`/`.tao/contracts/`、版本号**；**LLVM triple `dadao-unknown-elf` 不变**（见「背景·关键边界」）。
  - 改动最小、不新增抽象；新增 `picolibc_sysroot_dir()` 沿用 `_resolve_key` 机制，不另造解析器；`DADAO_INSTALL_ROOT` 覆盖语义（`_manifest_relative` 要求子键在 sdk_dir 下）对 `picolibc_sysroot_dir` 同样成立。
  - 还原一律 `cp`+md5（还原后重建，禁假绿）；禁 `git checkout/restore/stash`；禁 `git add -A`；`.dadao` 改名前先记录两侧 md5 对账。
  - 完成区 ≤30 行、审阅记录每轮 ≤40 行；任务书无具体运行期路径；证据脚本固定「运行期证据目录内的 `run.sh`」；日志 `<TASK-ID>-<purpose>.log`。
  - 重建成本：改 `paths.py`/`manifest` 后必须重跑受影响构建/门控（`build-picolibc`/`build-musl`/`check-musl-freshness`），禁只改定位不验证。

## 验收标准

1. **musl sysroot 归位**：`.dadao/dadao-linux-musl/lib` 含 `libc.a`/`libc.so`/`ld-musl-dadao.so.1 -> libc.so`/`libc_pic.a`，**不含** picolibc 的 `picolibc*.ld`/`libsemihost.a`/`libcrt0*.a`/`crt0-*.o`（贴 `ls` + 断言输出）。
2. **picolibc sysroot 归位**：`.dadao/dadao-unknown-elf/include` + `lib`（`libc.a`、`crt0*.o`/`libcrt0*.a`、`picolibc*.ld`、`libsemihost.a`）就位；`build_picolibc.py` 装到此目录且 **sha 记录** `include/`+`lib/`（重跑 `--jobs` 幂等，sha 不变；贴 sha 前后一致）。**不含** musl 的 `libc.so`/`ld-musl-dadao.so.1`。
3. **paths 与消费方归位**：`paths.py target_sysroot_dir` 打印 `.dadao/dadao-linux-musl`（musl）、新增 `paths.py picolibc_sysroot_dir` 打印 `.dadao/dadao-unknown-elf`（picolibc）；`grep -rn target_sysroot_dir` 全部分类正确（musl 消费方保持、picolibc 消费方改用 `picolibc_sysroot_dir()`），`grep -rn '\.dadao/dadao-unknown-elf\|\.dadao/picolibc'`（非归档/历史）**零残留**。贴两条 grep 输出。
4. **编译链接互不污染**：musl 抽 1 用例（如 `build-musl` 后动态链接冒烟，`PT_INTERP`/`DT_NEEDED` = `ld-musl-dadao.so.1`）+ picolibc 抽 1 用例（如 `test-picolibc-smoke`，用 `crt0*`/`picolibc_noflash.ld`/`libc.a`）各自编译链接成功，且各自 sysroot 内无对方 libc 产物（贴真实命令 + 退出码 + 关键符号/`readelf` 证据）。
5. **门控**：`make check-dirs`（注：本仓门控名为 `check-dirs`，非 `check-install-dirs`）、`make check-manifests-guard`、`make check-knowledge-refs` rc=0；`make check`（L1 静态 + 冒烟）受影响项 rc=0（若 `tests/ee-tiny/.manifests.toml` 覆盖了被改的 ee-tiny 消费方，须同步其 sha）。基线红判据按 AGENTS §4（逐行相同才算 KNOWN-RED）。
6. **节点同步**：`sync_node_artifacts.sh` 清单含两套 sysroot，`DRY_RUN=1` 自检通过；至少 1 节点实同步 `md5 逐件 OK`（无窗口则写明命令+判据，保留后续步骤，不假绿）。
7. **注入可达 FAIL（每条有反例）**：改名/归位/门控各有「红 → `cp`+md5 还原 → 绿」，禁恒真、禁两支同结果（如把 `picolibc_sysroot_dir` 误指向 musl 目录须被门控/编译链接抓住）。
8. **证据**：一条 `run.sh` 跑完全部验收项；`run.sh` 在主工作树执行须拒跑（rc≠0）。

## 待裁定 / 说明

1. **现状与用户事实差异（须工程师现场复核确认后据实处置）**：用户"picolibc 目前不在 `.dadao`"是 `m20-infra-044` 合入**之前**的事实；现在 `.dadao/picolibc` 已存在（`m20-infra-044` longrace prebuild 分区落盘），且 `.dadao/dadao-unknown-elf/lib` 已混入 picolibc 产物。因此本任务实际是两个改名（musl 目录改名 + picolibc 目录改名）而非"picolibc 从零安装"。若工程师发现盘上现状与本节描述不符，以盘上事实为准并记进完成区。
2. **triple vs 目录名**：本任务按「sysroot 目录名按 libc 语义区分，LLVM triple `dadao-unknown-elf` 不变」执行。若主会话意图是**引入 `dadao-linux-musl` 新 LLVM triple**（musl 改 `-target dadao-linux-musl`），那是 LLVM 后端注册级别的另一任务，本任务**不做**，须先停报主会话裁定。
3. **ADR 变更口径**：`ADR-0016 D5` 由"单一 `dadao-unknown-elf` sysroot"改为"双 sysroot（musl+`dadao-linux-musl`、picolibc+`dadao-unknown-elf`）"属**布局语义变更**，按 AGENTS「ADR 决策变更须用户授权」——工程师改文档前先把拟改 D5 文案报主会话认可，不自行改写 Accepted 决策；正文改动走「标 Superseded 或经授权就地修订」。
4. **`.longrace` 软链一致性**：`m20-infra-044` 证据 run.sh 的 `want` 字典断言 `.longrace/source/musl -> .dadao/dadao-unknown-elf`、`.longrace/source/picolibc -> .dadao/picolibc`。改名后这些软链目标失效，须同步重指新目录名（`.longrace` 是运行期工作区，`reset_workspace` 会重建，但改名当轮须保证不残留指向旧名的软链）。
5. **门控命名修正**：范围 §6 用户写 `check-install-dirs`，本仓实际门控为 `check-dirs`（`tools/infra/check_dirs.py`，Makefile `check-dirs:`）；无 `check-install-dirs` 目标。任务按 `check-dirs` 执行。

## 完成区

**测试结果**：证据 `run.sh` 35/35 PASS（sysroot 归位 + paths/消费方分类 + 双 libc 编译链接 + 3 门控 + L1 + 注入）；`make check`（L1）rc=0；`check-dirs`/`check-manifests-guard`/`check-knowledge-refs` rc=0。
**复核**：第 1 轮 Accepted（2026-12-06；run.sh 35/35、注入搬 libsemihost.a 红→还原绿、两库 libc.a md5 不同、sync DRY_RUN+ics150 OK）。
**修改文件**：`manifests/install-dirs.lock.toml`、`tools/infra/paths.py`、`tools/infra/check_dirs.py`、`tools/infra/build_picolibc.py`、`tools/infra/writer_guard.py`、`tools/infra/sync_node_artifacts.sh`、`Makefile`、`tools/infra/test_picolibc_smoke.py`、`tests/ee-tiny/{run_picolibc_clock_probe,run_picolibc_tests_tiny,run_ansibench_tiny,run_semi_close_elapsed_probe}.py`。
**验收结果**：
- 盘上：`.dadao/dadao-linux-musl`（musl：`libc.a`/`libc.so`/`ld-musl-dadao.so.1->libc.so`/`libc_pic.a`+crt，无 picolibc 标记）；`.dadao/dadao-unknown-elf`（picolibc：`libc.a`/`crt0*`/`libsemihost.a`/`picolibc*.ld`，无 musl `libc.so`/`ld-musl`）；`.dadao/picolibc` 曾删除（156/156 文件与 picolibc sysroot 逐内容相同、冗余），但被并行 m20-infra-044 longrace 重建（见遗留）。
- `build-picolibc` 重跑 sha256 前后一致（`cbb90d89…` unchanged）；确定性安装进 picolibc sysroot。
- 编译链接：musl 动态冒烟 rc=0（PT_INTERP=`/lib/ld-musl-dadao.so.1`、DT_NEEDED=`libc.so`）；picolibc smoke rc=0（PASS，QEMU 输出 `42`）。
- paths：`target_sysroot_dir`→`.dadao/dadao-linux-musl`、`picolibc_sysroot_dir`→`.dadao/dadao-unknown-elf`；6 个 picolibc 消费方改用 `picolibc_sysroot_dir()`，musl 消费方保持 `target_sysroot_dir()`。
- 节点：`sync_node_artifacts.sh` `DRY_RUN=1` PASS；`ics150` 实同步 `synced+md5 OK`/`verify: OK`，两套 sysroot 与主控机一致。
- 注入：搬走 musl/picolibc `libc.a`、篡改 manifest 均真红，`cp`+md5 还原后回绿；主工作树拒跑 rc=2。
**新发现/坑**：
- 盘上 `.dadao/dadao-unknown-elf/lib/libc.a` 确为 picolibc（md5 `89241228…` == `.work/build/picolibc/libc.a`）；真 musl `libc.a`（`1f5c68b1…`，2,824,090 B）从未进 `.dadao`；musl sysroot 的 `libc.a`/`crt*` 由 build tree 镜像（`build_musl.py` 只装 shared 产物）。
- 任务书 §验收3「grep `.dadao/dadao-unknown-elf` 零残留」与新目录名复用同名冲突：该名现为 picolibc sysroot，合法出现在 manifest/writer_guard/sync/README/picolibc 组件文档；代码消费方无硬编码（全经 paths）。证据按「无 `.dadao/picolibc` 残留 + 消费方按 libc 正确分类」判定。
- `.longrace/source/{musl,picolibc}` 已重指新目录名；但**并行会话 m20-infra-044 正在跑 longrace（PID 3768419，`--only-member user-qemu-user:*`）**，其 `reset_workspace` 在 09:11 把 `.longrace` 重置回旧映射、并在 09:12 重建 `.dadao/picolibc`；本任务已于 09:20 再次重指 `.longrace`，`.dadao/picolibc` 暂留（见遗留）。
**遗留问题**：
- **并发冲突（需主会话排序）**：m20-infra-044 正在跑 longrace（PID 3768419，`--only-member user-qemu-user:*` + sync-artifacts 成员），其 `reset_workspace` 在 09:11 重置 `.longrace`、并于 09:12 重建 `.dadao/picolibc`；其 `sync-artifacts` 成员日志（`.longrace/logs/members/m20-infra-044-sync-artifacts.log`）仍把 `.dadao/picolibc` 当 picolibc sysroot 同步 ⇒ **与本职改名口径（picolibc → `.dadao/dadao-unknown-elf`）冲突**。本任务不删 `.dadao/picolibc`（删会打断其 in-flight 且被下次 reset 再建）；`.longrace` 已重指新名（09:20）。建议主会话待该 longrace 结束后清理 `.dadao/picolibc`、复核 `.longrace` 指向，并让其 sync 清单改用 `dadao-unknown-elf`（picolibc）/`dadao-linux-musl`（musl）。代码侧 `.dadao/picolibc` 引用为 0（见证据）。
- **ADR-0016 D5 拟改稿（报主会话，未自行改 Accepted 决策）**：「D5：target sysroot 双套——musl → `.dadao/dadao-linux-musl`（Linux+musl）；picolibc → `.dadao/dadao-unknown-elf`（裸机/金属）；LLVM triple `dadao-unknown-elf` 不变」。
- `build_musl.py` 只把 shared 产物装进 sysroot，静态 `libc.a`/`crt*.o` 仍只在 `.work/source/musl/lib`；已从 build tree 镜像到 musl sysroot，但 rebuild 后不会自动刷新（建议后续给 `build-musl` 加静态装 sysroot，防 ISS-left-023 类陈旧）。

**待主会话**：
① ADR-0016 D5 拟改稿待裁定：「D5：target sysroot 双套——musl → `.dadao/dadao-linux-musl`（Linux+musl）；picolibc → `.dadao/dadao-unknown-elf`（裸机/金属）；LLVM triple `dadao-unknown-elf` 不变」。
② `.dadao/picolibc` 待 044 结束后清理（044 longrace `reset_workspace` 会重建它，且其 sync 清单仍把 `.dadao/picolibc` 当 picolibc sysroot，须随 044 收口统一到 `dadao-unknown-elf`）。
③ `build_musl.py` 静态产物不自动刷新（遗留）：静态 `libc.a`/`crt*.o` 只在 `.work/source/musl/lib`，rebuild 后不自动装 sysroot。

## 审阅记录

按轮次追加，每次返工新增一轮，避免多轮记录混杂。

#### 第 1 轮 engineer 自审

自主逐行审查了 12 个改动文件，判决：可交付。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| paths `_print_make_vars` 按 `_REQUIRED_KEYS` 生成变量名，新增键需大写导出 | ✅已修 | `_REQUIRED_KEYS` 末尾加 `picolibc_sysroot_dir` | `paths.py --make` 打印 `PICOLIBC_SYSROOT_DIR := …` |
| build_picolibc sha 需内容基（非 mtime）才可判幂等 | ✅已修 | 新增 `sysroot_digest`/`record_sysroot_digest`，sidecar `.dadao-sysroot-sha256` | 两次重跑 sha 均 `cbb90d89…`（unchanged） |
| 记录 sha 前需确保 `include/`+`lib/` 都已装 | ✅已修 | 在 `meson install` 后调用 | build-picolibc rc=0，PASS 行 |
| sync 只列目录无法「md5 逐件」 | ✅已修 | 关键库加进 `FILES`，整 dir 进 `DIRS` | ics150 `synced+md5 OK`×5 + `verify: OK` |
| Makefile 旧 README 文案称「Placeholder 无消费方」已失真 | ✅已修 | 改双 sysroot README 生成正文 | `make check` rc=0 |
| `.dadao/picolibc` 删除前须证不丢内容 | ✅已修 | 全量 compare 156/156 md5 相同再删 | `before-dadao-picolibc.txt` + compare diff=0 |
| run.sh 首跑 paths 断言用 worktree 路径 vs realpath 不符 | ✅已修 | 比较 `realpath "$MUSL"` | 重跑 31/31 PASS |
| ADR-0016 D5 属 Accepted 决策语义变更，不得自改 | ⏸延后 | 未改 ADR，完成区报拟改稿 | 待主会话授权 |
| build_musl 静态产物不自动装 sysroot（范围外） | ❌不修（记录） | 未改 build_musl.py（任务输出文件清单不含） | 完成区「遗留问题」登记 |


#### 第 1 轮 reviewer 验收

**重跑记录（全部本人执行，退出码取 `echo $?`；证据一律指「仓库根执行运行期证据目录内的 `run.sh`」）**

1. 证据脚本首跑：`pass=35 fail=0 / RESULT: PASS / RC=0`（含 `make check`(L1)、`check-dirs`、`check-manifests-guard`、`check-knowledge-refs` 四项 `rc=0`、musl 动态冒烟 `PT_INTERP=ld-musl` 计数 2、picolibc smoke `PASS`）。
2. 主工作树拒跑：同脚本在主工作树执行 → `run.sh: refusing to run in the main worktree`，`rc=2`。
3. **独立注入**（非工程师自检）：`cp -p` 备份后移除 picolibc sysroot `lib/libsemihost.a`（md5 `7f6b5649…`）→ 同脚本重跑 `pass=30 fail=5 / RESULT: FAIL / RC=1`，FAIL 含 `picolibc sysroot layout`、`picolibc has libsemihost.a`、`picolibc smoke rc=1`（`ld.lld: cannot open …/lib/libsemihost.a`）；`cp -p` 还原后 md5 与备份一致，再跑同脚本 → `pass=35 fail=0 / RC=0`。
4. `DRY_RUN=1 tools/infra/sync_node_artifacts.sh ics150` → `RC=0 / sync_node_artifacts: PASS`，计划含两套 sysroot 整目录 + 5 件关键库逐件 `same`（即远端 md5 已相同）；工程师 `ics150` 实同步日志 `synced+md5 OK`×5 + `verify: OK` + 节点两侧 `ls` 清单逐项一致（采信日志，DRY_RUN 已独立复核远端 md5）。
5. `paths.py target_sysroot_dir` → `.dadao/dadao-linux-musl`；`paths.py picolibc_sysroot_dir` → `.dadao/dadao-unknown-elf`；`paths.py --make` 导出 `PICOLIBC_SYSROOT_DIR`。`grep -rn '\.dadao/picolibc' tools tests manifests Makefile` → `rc=1`（零残留）；triple 计数工作树 663 == HEAD 663，`git diff` 无任何新增的非 `dadao-unknown-elf` `-target/--triple` 行。

**盘上核验**：musl `.dadao/dadao-linux-musl/lib` = `libc.a`(1f5c68b1…)/`libc.so`/`libc_pic.a`/`ld-musl-dadao.so.1 -> libc.so`+crt*，`find` 无 `crt0*/libcrt0*/picolibc*/libsemihost/picolibc.h`；picolibc `.dadao/dadao-unknown-elf/lib` = `libc.a`(89241228…)/`crt0*.o`/`libcrt0*.a`/`picolibc*.ld`/`libsemihost.a`，`find` 无 `libc.so`/`libc_pic.a`/`ld-musl*`/`crt1.o`。**两库 `libc.a` md5 不同** ✓；消费方分类：6 个 picolibc 消费方（`build_picolibc`+smoke+4×ee-tiny）全用 `picolibc_sysroot_dir()` 且不含 `target_sysroot_dir`，musl 4 处（`build_musl`/`check_musl_freshness`/`run_ansibench_user`/`l3_run`）保持 `target_sysroot_dir()` ✓。

**约束核验**：验收项 1–4、6、7、8 通过（上列证据）；`tests/ee-tiny/.manifests.toml` 条目仅 `owner` 无 `sha256`，无需同步；`git status` 无 `spec/`、`contracts/`、`.tao/adr/` 条目，ADR-0016 仍 `状态：Accepted`、D5 正文未动，拟改稿只在完成区「待主会话裁定」✓；改动 = 12 代码文件 + 本任务书，与完成区「修改文件」逐项一致（`git diff --stat` 13 文件）；`git status` 快照与注入前逐行相同、关键文件 md5 不变（注入已彻底还原）；无 `git checkout/restore/stash`、无 `pkill -f`。

**发现（均不阻断）**：① 完成区「测试结果」写 `run.sh 31/31`，本人重跑实测 **35/35**（脚本自身计数，非门控读取值）⇒ 文档数字笔误，architect 收尾时改。② `tools/infra/sync_node_artifacts.sh` 同时被 m20-infra-044（未提交）改动 `DIRS/FILES`（044 侧已用新名，仅注释留旧名）⇒ 合并需人工解冲突。③ 并发：044 longrace（PID 3768419）在跑，`.longrace/source/{musl,picolibc}` 已于 09:20 重指新名（本人 `ls -l` 核实）；盘上 `.dadao/picolibc`（044 于 09:12 重建）**不影响本验收**（脚本只扫 `tools/tests/manifests/Makefile`、`check-dirs` 不枚举 `.dadao` 子目录、无消费方解析该路径）。**处置建议（待 044 结束后清理）**：① 复核 `.longrace` 软链仍指新名，若被 044 `reset_workspace` 重指旧名则再指一次；② 比对 `.dadao/picolibc` 与新 picolibc sysroot 内容一致后再 `rm -rf .dadao/picolibc`；③ 让 044 的 sync 清单/成员日志口径统一到 `dadao-unknown-elf`（picolibc）/`dadao-linux-musl`（musl）。④ ADR-0016 D5 正文仍写「单一 `.dadao/dadao-unknown-elf`」，与 manifest 已不一致，待主会话按拟改稿裁定后修订（本任务未自改，符合要求）。⑤ `musl … == build product` 属同源比对（sysroot 即 build tree 镜像），仅作镜像完整性检查，不作独立判据。

**判决：Accepted**（验收命令块在我本人重跑下全部通过，硬约束无违反）

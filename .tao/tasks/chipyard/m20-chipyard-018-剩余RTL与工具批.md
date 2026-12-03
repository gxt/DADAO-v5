# m20-chipyard-018: 剩余 RTL 与工具批（24 条 open issue 承接）

**模块**：chipyard
**项目里程碑**：M20
**依赖**：`m20-chipyard-013`（cfx0 无 SRAM，进行中）、`m20-chipyard-014`（签名 dump flush，进行中）——chipyard 补丁树单写者，本批的 RTL 子项须等二者合入 master 后开工；qemu/gem5/tools 子项树不相交，可先行。
**可并行分片**：否（单任务书跨组件混合，一个 engineer 顺序做；**内部按组件分组**，qemu / gem5 / chipyard / tools·testcases / infra 五组树不相交，主会话可视并发上限拆 shard 派发，见「分组」）
**预估**：28–35 h（24 条按条累计，见逐条）
**档位**：大改（跨组件多子目录 + 引擎侧定位，复核 ≤60 min）
**状态**：待开始
**执行环境**：本地（主控机私有 chipyard/qemu/gem5 树 + 私有 sim；`RISCV`/`firtool`/`openjdk-20` 环境见 `.tao/knowledge/nodes.md` §11）

## 背景

本批承接 `issues-m20.yaml` 中**仍 open 且属 chipyard / 工具 / 长尾**的一批 issue，防上下文压缩丢失。**统一口径**：不改 `spec/`、`.tao/contracts/` 语义，不改 qemu/gem5 生产语义（除明确标注的 RTL/工具面修复）；每条独立验收、每条有可达 FAIL（改坏 → 红 → `cp`+md5 还原 → 绿）。

## 分组与覆盖 issue（逐条）

## 归属裁定（主会话 2026-12-04，跨书去重后生效）

本批**只做**：`ISS-m20-113/201/270/271/450/420/300/474/260/056/061/053/057/059/060` + `ISS-433/448`（RTL 面）。`ISS-m20-200`（Vast ROM 漂移 / hex 同步）归 `m20-chipyard-015`，勿重复。
**阶段 2 必含**：`ISS-m20-060`（S/U 故障处理程序取指）——按 ADR/现状修 RTL 或改载体，验收含「同步异常进入 smon/umon 后故障处理程序可取指」的探针；本件阶段 1 已由 reviewer 指出该条未被承接（2026-12-04）。

**不承接**（已归他书，勿重复实现）：`ISS-389/449/left-017/left-018/left-019` → `m20-infra-033`；`ISS-462` → `m20-infra-032`（已派单）。
若正文对应小节仍在，按本节裁定跳过并在完成区记一行「归属他书」。

### 组 1 · chipyard 补丁树 / 仿真（`components/chipyard/**`，单写者）

#### ISS-m20-200 · Vast ROM 窗口内 80 B 漂移
- **范围**：`components/chipyard/patches/**`（回灌 hmon/smon ELF 元数据 hex）+ 重建 Vast/Tiny 两个 sim。
- **现码**：仿器内嵌 ROM 与 canonical `bootrom_vast.bin` 在有效窗口 `[0,0xE048)` 差 80 B（hmon/smon ELF 元数据；两 ELF 的 PT_LOAD 段逐字节相同 ⇒ 行为等价、字节不等）；窗口外 7105 B 是 firtool 稀疏填充、硬件不读。
- **要做**：只处理窗口内 80 B 漂移——回灌 hex 到补丁树、重建两个 sim；窗口外不处理。
- **验收**：重建后窗口内与 canonical 逐字节相等；`check-patch-tree` chipyard 段 0 problem。
- **可达 FAIL**：注入「不回灌（保留旧 hex）」⇒ 窗口内仍差 80 B，TLROM 守卫红；回灌还原 ⇒ 绿。

#### ISS-m20-201 · 节点 submodule cache 缺 ca4f585
- **范围**：`tools/infra/sync_cache.py`（把 `generators__testchipip.git` 子模块镜像补到补丁集记录 commit `ca4f585`）。
- **现码**：节点 `.cache/submodules/generators__testchipip.git` 缺 `ca4f585`（主控镜像也缺），`private_source.sh` 只能 checkout 旧提交 ⇒ 私有树 tree 差 1 个 gitlink（其余 632 项相同）。
- **验收**：`sync_cache.py` 后，节点/主控镜像可 `cat-file`/`checkout` 到 `ca4f585`；`private_source.sh` 私有树 tree 与共享树 0 差 gitlink。
- **可达 FAIL**：注入「镜像仍指向旧提交」⇒ 私有树 tree 差 1 gitlink（复现）；补齐 ⇒ 0 差。

#### ISS-m20-270 · 子模块补丁 commit 可复现（**需用户裁定后实施**）
- **范围**：`tools/infra/apply_series.py`（固化 author/committer 身份与日期，或让 apply 复用已存在的同 tree 提交）。
- **现码**：本机 git 身份 + 当前时间 commit ⇒ 同一 tree 在不同时刻得到不同 gitlink 哈希（`ca4f585` vs `d445193`），节点 `private_source.sh` 新建不同哈希提交，「0 差 gitlink」不成立。
- **要做**：属**口径变更**，先停「待裁定」（固化身份/日期的具体值需用户认可）；裁定后实施并随文档合入。
- **验收**：同一 tree 两次 apply 得到相同 gitlink 哈希；节点私有树 0 差 gitlink。
- **可达 FAIL**：注入「去掉固化身份」⇒ 两次 apply 哈希不同（复现）；固化 ⇒ 相同。

#### ISS-m20-271 · `docs/Process-01` §14 文档口径
- **范围**：`docs/Process-01.md` §14（第 242 行）。
- **现码**：仍写「子模块补丁集的本地 commit 不进镜像……节点由 `make apply-series` 自行生成」，与 `m20-chipyard-007` 新增的 `sync_cache.py` 口径（导出并校验 `refs/dadao/patched/<mirror>/<commit>`）冲突。
- **要做**：给 §14 补一条 rev 条目并改写该句（语义变更属用户已授范围，随本件合入一并更新）。
- **验收**：§14 无「不进镜像/自行生成」旧句，新增 rev 与 `sync_cache.py` 口径一致。
- **可达 FAIL**：注入「保留旧句」⇒ `grep` 命中旧口径；改写 ⇒ 无命中。

### 组 2 · qemu（`components/qemu/**` 或私有树，独立写者）

#### ISS-m20-450 · async `src_pending` bit32（PMEM_DMA）残留
- **范围**：qemu 模型（`dadao_async_pending_summary` / `src_pending` ack 语义）+ 定位 bootrom 遗留 pending。
- **现码**：`cfx_hart cg15 rc5`（`src_pending`）bit32（PMEM_DMA）在 ack / 进入后仍有残留，疑似 bootrom 遗留；当前被「进入后 mask 全 1」封住、不触发重入。
- **要做**：定位 bootrom 为何遗留 PMEM_DMA pending，并在 `dadao_async_pending_summary`/`src_pending` 明确 ack 语义后收口（不自行改契约，需语义裁定则留「待裁定」）。
- **验收**：ack 后 `src_pending` bit32 清 0（或按裁定口径登记 KNOWN-RED）；探针 async 段不再读到残留 bit32。
- **可达 FAIL**：注入「不清 ack」⇒ 探针读到 bit32 残留；修复 ⇒ 清 0。

### 组 3 · gem5（`components/gem5/**` 或私有树，独立写者）

#### ISS-m20-420 · timing+caches 下 `writePteOr` 绕过 D-cache
- **范围**：gem5 `src/arch/dadao/`（`node_tlb.cc` 的 `writePteOr` 写回路径）。
- **现码**：`writePteOr` 写回走 `physProxy` 绕过 D-cache，与 cache-aware PTE 读不对称；PTW 更新 A/D 位可能被同一脏行 write-back 覆盖。当前用例不可观测（自愈），暂登记遗留。
- **要做**：`writePteOr` 与 `readPte` 对称走 CPU data port，或写后 invalidate 对应行；随本次 gem5 cache 一致性收口。
- **验收**：PTW A/D 更新后不再被后续 write-back 覆盖（加一条可达 FAIL 的 cache 一致性探针或复用现有 arch 腿）。
- **可达 FAIL**：注入「写回仍走 physProxy（不改）」⇒ 复现 A/D 被覆盖或登记 KNOWN-RED 依据；对称 ⇒ 不覆盖。

### 组 4 · testcases / tools 探针（`tests/**`、`tools/**`，独立写者）

#### ISS-m20-113 · verilator 孤儿进程（runner 组杀覆盖所有终止路径）
- **范围**：`tests/arch/power/check_power_rtl.py` + 042 同类 runner（`tests/arch/**`）——确认组杀 guard 覆盖所有 driver 终止路径（含外部 SIGTERM），给 runner 补组杀。
- **现码**：`m20-testcases-042` 的 power 载体在 2026-12-01 留下两个 verilator 孤儿（`simulator-chipyard.harness-WumingVastConfig +permissive +loadmem=…`，PPID=1、pcpu=99.9、约 30.7 h；cwd 指向已删除 worktree）。
- **要做**：确认组杀 guard 覆盖所有 driver 终止路径（包括外部 SIGTERM/中断），并给 042 同类 runner 补组杀；否则超时/中断仍会留孤儿。
- **验收**：超时/中断/SIGTERM 后无 verilator 孤儿残留；组杀 guard 覆盖到位。
- **可达 FAIL**：注入「去掉组杀/SIGTERM 处理」⇒ 超时/中断后留 verilator 孤儿（复现）；组杀 ⇒ 无孤儿。

#### ISS-m20-300 · `check_node_escape_intr.py` 旧寄存器图
- **范围**：`tools/gem5/check_node_escape_intr.py:101`。
- **现码**：`cfx2rc(3, 3, 10, 22)`（`cfx_hmon cg3 rc10` 向量）——`DADAO-12 §3.4` R3 重排把 `<mode>_excp_vector` 从 `rc10` 迁到 `rc15`，`rc10` 归 reserved（访问 ⇒ CFXREG）。
- **要做**：改 `cfx2rc(3, 3, RC_VECTOR=15, 22)`，按需同步 `cg4` cause / `escape imms18=0` 口径。
- **验收**：`check_node_escape_intr` 不再按 rc10 读向量，自测可达绿。
- **可达 FAIL**：注入「改回 rc10」⇒ 探针自陷 CFXREG；还原 rc15 ⇒ 绿。

#### ISS-m20-474 · `cfx-register-matrix.tsv` 其余行 / coverage
- **范围**：`tests/data/cfx/cfx-register-matrix.tsv` + `check_cfx_coverage`（门控）。
- **现码**：除阶段 B 迁移的 4 个 monitor `cg15 rc2` 与 reserved 8 行外，仍有 cg4/cg5/hart cg8/cg15 旧行与 applicability reserved 区间未核对；`check_cfx_coverage` 因此红。
- **要做**：按 ADR-0065 全量重派生 matrix，让 `check_cfx_coverage` 可达绿。
- **验收**：`check_cfx_coverage` rc=0；matrix 无旧寄存器图行。
- **可达 FAIL**：注入「保留旧 cg4/cg5 行」⇒ coverage 红；重派生 ⇒ 绿。

#### ISS-m20-260 · `cache-model=on`（cfx5）不进 L2 门控
- **范围**：`tests/arch/run_arch.py`（`--self-test` 加静态核对）+ L2 `check-arch-smoke` 纳入 cfx5 代表例（至少 003/004）。
- **现码**：`arch-cache-001..004` 全登记 `level: full`，不进 L2，无定期门控；`cache.body.S` 仍读旧编号 `rc2`/`rc4`（`DADAO-12 §3.5` 后应为 `rc4`/`rc5`），长期无兜底。
- **要做**：cfx5 hmon 代表例（≥003/004）纳入 L2 smoke 或定期检查；`run_arch.py --self-test` 加静态核对——`cache.body.S` 读 `cg4` 必须是 `rc4`/`rc5`（读 `rc2` = 把 prev ip 当 cause id）。
- **验收**：L2 含 cfx5 代表例；`--self-test` 核对命中旧编号时报错。
- **可达 FAIL**：注入「`cache.body.S` 读回 rc2」⇒ `--self-test` 红；还原 rc4/rc5 ⇒ 绿。

#### ISS-m20-056 · `check_m20cfx` `time_space0_desc`
- **范围**：`tools/chipyard/cfx/check_m20cfx.py`（核对/收尾，主体已在 `m20-testcases-034` 派生）。
- **现码**：`time_space0 = 0x3 if "time" in sram else 0`（按 `spec/Kaiwu §1.1`+`contract-see §3` 派生，非抄 RTL）已合入；但 issue 仍 open。
- **要做**：核对同族其它 `*_desc` 槽（`time_space1_desc` 等）是否也按 spec 派生正确；`check_m20cfx` 27/27 复验；关闭本 issue。
- **验收**：`check_m20cfx` 27/27 rc=0；同族 `*_desc` 槽无旧几何残留。
- **可达 FAIL**：注入「`time_space0` 改回 0」⇒ judge 红；还原派生 ⇒ 绿。

#### ISS-m20-061 · power qemu 腿 dump 超 128 MiB
- **范围**：`tests/arch/power/**`（收窄 dfilter 窗口或登记 KNOWN-RED）。
- **现码**：`-d cpu` dump 134,916,594 B > `DEFAULT_MAX_DUMP=128<<20`（`runlimit.py:51`）⇒ `RC_DUMP_CAPPED`；`power_vast.py:708` 已用 `-dfilter 0x…+body_len` 仍超限。
- **要做**：定位 power 腿 body/ROM 为何产生 ~135 MB `-d cpu` 日志（dfilter 窗口/指令数爆炸），收窄窗口或登记 KNOWN-RED。
- **验收**：power qemu 腿 dump ≤128 MiB 且签名完成，或登记 KNOWN-RED（贴 run.log + 根因）。
- **可达 FAIL**：注入「回退收窄」⇒ dump 再超限 `RC_DUMP_CAPPED`；收窄 ⇒ 完成。

#### ISS-m20-060 · S/U 故障处理程序取指同类隐患
- **范围**：`tests/arch/common/env-{smon,umon}/env.S`（下沉统一清源位）。
- **现码**：ptw 的 body + 故障处理程序都住 `cfx_hmon` SRAM，同步异常进入 `cfx_smon`/`cfx_umon` 后当前 cfx 变 2/0，取指/写签名区按 `cfx_hmon` 模式行判权 ⇒ CFXPERM 死循环。`m20-testcases-034` 已修 ptw，但 `tests/arch/cache/`、`tests/arch/time/` 等其它 S/U 载体仍有同类隐患。
- **要做**：下沉到 `common/env-{smon,umon}/env.S`，统一清源位/放宽失败处理程序取指与签名区权限。
- **验收**：cache/time 等 S/U 载体 smon/umon 腿跑通，失败处理程序可取指。
- **可达 FAIL**：注入「不清源位」⇒ S/U 载体 CFXPERM 死循环；修复 ⇒ 通过。

### 组 5 · infra / 文档（独立写者）

#### ISS-m20-053 · chipyard README 缺 nohup 说明
- **范围**：`components/chipyard/README.md` sim 重建段（:358）。
- **要做**：补一行「`nohup … &` 起的构建会随工具壳层退出被回收（日志停在 `[info] done compiling`、进程已无），须用 harness 后台任务」。
- **验收**：README sim 重建段含该 nohup 说明。
- **可达 FAIL**：注入「删除该行」⇒ grep 无命中；补回 ⇒ 命中。

#### ISS-m20-057 · `m19-chipyard-013` worktree `.work` 实目录清理
- **范围**：清理该已结束任务 worktree 的真实 `.work`（2.3 GB，含 `evidence/`/`private/`/`source/`），并把「收尾删任务 worktree」落实为 `/complete` 检查项；`check-dirs --strict-worktrees` 回绿后把 strict 开关接进 L1。
- **要做**：确认无在用进程后删该 worktree 的真实 `.work`（或整棵 worktree）；落实检查项；strict 接 L1。
- **验收**：`check-dirs --strict-worktrees` 回绿；`/complete` 检查项含「删任务 worktree」。
- **可达 FAIL**：注入「保留实目录」⇒ `check-dirs --strict-worktrees` 命中；清理 ⇒ 绿。

#### ISS-m20-059 · `run_qemu_test.py` YAML 载体退役
- **范围**：`tools/testcases/lib/run_qemu_test.py`（连同其测试面）。
- **现码（注意：有引用，非完全死）**：`tools/qemu/semantics_gate.py:72`、`tools/testcases/parity/run_parity.py:77`、`tools/testcases/lib/test_harness_exit_path.py:33`、`tools/testcases/lib/verify_harness_dump.py:359/447` 仍 `import run_qemu_test`；真正跑 qemu 的是 `tests/shared/signature.py`。
- **要做**：**逐个确认上述引用是活调用还是死引用**；确认无活引用后删除 `run_qemu_test.py`（连同测试面），活引用则先迁移到 `signature.py` 口径再删。
- **验收**：`run_qemu_test.py` 删除后全仓无 import；相关门控不回归。
- **可达 FAIL**：注入「保留一个活引用不迁」⇒ 删除后 import 失败 rc≠0；迁移 ⇒ 绿。

## 关闭 issue 的时机

- 每条 issue：**修完 + reviewer 复核 Accepted 后**由主会话关闭（`resolved_by: m20-chipyard-018` + `python3 tools/infra/check_issues.py --update` 刷新 `manifests/issues-counts.lock.toml`）。
- **ISS-m20-270** 需用户裁定身份/日期口径后方可实施，裁定前只落「待裁定」方案、不置 closed。

## 追加条目（覆盖自检 2026-12-03，8 条）

覆盖自检发现以下 open issue 无既有任务书承接、属本批范围，追加如下。

### ISS-433 · `trap cfx_power` chipyard 报 ILLI（RTL 缺实现）
- **范围**：`components/chipyard/patches/**`（`WumingCore.scala.patch` Tiny(!useVM) 分支对 implemented cfx 走 `enterTrapTo`）。
- **现码**：`WumingCore.scala.patch:2141-2151` Tiny 分支只放 monitorHa、其余一律 ILLI；`spec/Kaiwu:207` 规定 `cfx_power`（cfx63）按 `DADAO-12 §5.2` 通用 trap。
- **要做**：Tiny 分支对 implemented cfx 走 `enterTrapTo`（同文件 :2159 已有）。
- **验收**：Tiny 上 `trap cfx_power` 进 power 向量而非 ILLI；`check-patch-tree` chipyard 段 0 problem。
- **可达 FAIL**：注入「Tiny 分支仍 ILLI」⇒ `trap cfx_power` ILLI；改 `enterTrapTo` ⇒ 进向量。

### ISS-448 · `WumingDecoder` `rfRows[2]/[3]` 位图与契约不一致
- **范围**：`components/chipyard/patches/**`（`WumingDecoder.scala.patch:828` `rfRows[2]/[3]` 0x7F → 0xFF）+ 加 RTL 位图↔`opcodes.yaml` 机械对账。
- **现码**：`opc 0x44` 的 `ftsgnj`/`fosgnj`（ha 0x17/0x1F）在 `contracts/opcodes.yaml` 行 2/3 全有定义（0xFF），RTL 位图却 0x7F；行为无差异（独立 switch 分支）。
- **要做**：按「契约为唯一真源」改 `0xFF` + 加 RTL 位图↔opcodes 机械对账（仿 `check-gem5-decode`）。
- **验收**：位图两格 = 0xFF；机械对账可达绿。
- **可达 FAIL**：注入「位图仍 0x7F」⇒ 对账红；改 0xFF ⇒ 绿。

### ISS-389 · 任务 worktree 的 `.work` 未软链到主工作树（从零编 LLVM 撑爆 tmpfs）
- **范围**：`.opencode/commands/dispatch.md` 建 worktree 步骤加 `.work`/`.dadao` 软链 + `tools/infra/check_dirs.py` 增「任务树内 `.work` 非软链」告警。
- **要做**：建树步骤软链；check-dirs 检测任务树内 `.work` 非软链。
- **验收**：新建 worktree 后 `.work` 指向主树；`check-dirs` 对非软链告警。
- **可达 FAIL**：注入「不建软链」⇒ check-dirs 命中非软链；建软链 ⇒ 绿。

### ISS-449 · L1 门控自建 `/tmp/opencode/<门控ID>/` 空 scratch 不清
- **范围**：各门控（`check-width-sizes.py`、`check_code_range`、`check_qemu_trans` 等）收尾 `rmdir` 自己 scratch，或 `check_temp_dirs.py` 白名单登记门控自有目录。
- **要做**：门控收尾 rmdir 或 `check_temp_dirs.py` 白名单；命名区分「门控 scratch」与「任务临时目录」。
- **验收**：门控跑完无空 scratch 目录残留；`check-temp-dirs` 不误判门控目录。
- **可达 FAIL**：注入「门控不留 rmdir/白名单」⇒ `check-temp-dirs` 把门控目录判红；修复 ⇒ 绿。

### ISS-462 · 「单写者」粒度按组件不够、实际冲突在共享构建树
- **范围**：`Makefile`（写者护栏）+ `tools/linux/make_defconfig`/`make_vmlinux.py` 入口自身登记写者（`tests/unit/linux/k2_irq_probe.py:256,264` 等直调路径）。
- **要做**：把单写者粒度从「组件」改为「构建树」——凡会 `make_defconfig`/`build-linux` 的入口自身登记写者（或按 build-root 分目录）。
- **验收**：非 linux 组件任务与 linux 任务并行不再互相打红（`make_defconfig … did not survive olddefconfig` 消失）。
- **可达 FAIL**：注入「入口不登记写者」⇒ 并行复现打红；登记 ⇒ 不红。

### ISS-left-017 · 节点组件树 patch series 随补丁演进无法重放
- **范围**：`tools/infra/sync_node_repo.sh` 加 `--reset-components` 选项（按 `components.lock.toml` base 重置），或把手工处置固化进 `nodes.md`。
- **要做**：加 `--reset-components`（或文档固化 `fetch origin && checkout -f <base>` → `apply_series --component <name>`）。
- **验收**：节点组件树可重放到 manifest base；`apply_series` 不再 `refusing`。
- **可达 FAIL**：注入「不重置组件树」⇒ `apply_series` 报 `HEAD is neither base nor base+1`；重置 ⇒ 重放成功。

### ISS-left-018 · 节点 k0_boot_probe 复跑失败（主控机同源 101/101 绿）
- **范围**：节点窗口重跑 `k0_boot_probe` 正例并保留 stderr，定位节点侧差异（bootrom-image/-kernel 路径 loader 拒绝或 semihosting 退出未接管）。
- **要做**：节点上重跑正例 + 保留 stderr + 抓 QEMU 退出路径；绿则关，红则定位。
- **验收**：节点重跑正例 rc=0 且 stderr 归档，或定位到节点侧根因并登记。
- **可达 FAIL**：注入「丢弃 stderr」⇒ 无法定位（复现不可诊断）；保留 stderr ⇒ 可定位。
- **注**：需节点窗口，预估 1 h。

### ISS-left-019 · 证据脚本按脚本自身路径推根、误写主工作树
- **范围**：`.opencode/agents/engineer.md`、`.opencode/agents/reviewer.md` 各加一条「证据脚本按 `git rev-parse --show-toplevel` 推根、等于主工作树则拒绝运行」+ 证据脚本模板自带自检。
- **要做**：规范加一条 + 模板自检。
- **验收**：证据脚本在主工作树执行时拒绝运行；规范落档。
- **可达 FAIL**：注入「按脚本路径推根」⇒ 误写 master（复现）；按 cwd 推根 + 拒绝 ⇒ 不误写。

## 验收标准

1. 逐条按上面「验收」跑通，贴真实 rc；每条有可达 FAIL 自证（改坏 → 红 → `cp`+md5 还原 → 绿），证据 `run.sh`。
2. 组 1 的 RTL 补丁导出后 `check-patch-tree` chipyard 段 0 problem。
3. 不改 `spec/`、`.tao/contracts/` 语义；不改 qemu/gem5 生产语义（除 `ISS-m20-450`/`ISS-m20-420` 的模型缺陷修复本身）。
4. 范围对账：`git status -uall` 只含各组受控文件 + 任务书 + `issues-m20.yaml` + `issues-counts.lock.toml`；无越界。
5. 收尾跑受影响门控（`check_cfx_coverage`、`run_arch --self-test`、`check_node_escape_intr`、`check_m20cfx`、`check-dirs` 等）rc=0（基线红按 AGENTS §4 记 KNOWN-RED）。

## 约束

- 独立 worktree（分支 = `m20-chipyard-018`）；不提交 git（工程师）；还原一律 `cp`+md5；完成区 ≤30 行、无运行期路径、无 `.work/**` 具体路径；证据脚本 = 运行期证据目录内 `run.sh`。
- chipyard/qemu/gem5 子项分别在各自私有树 apply/导出/重建（`tools/infra/private_source.sh`），共享源树只读；组件补丁重建按 `replay_source.sh`（自证单写者 token）→ rebuild → `check-patch-tree`。
- 禁 `pkill -f`、禁 `git add -A`；术语 `bank` = 寄存器组。
- **新发现只能用预留号段 `ISS-m20-720`–`739`（本件专用，按出现顺序取用；不得越段、不得与其它任务撞号）**。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

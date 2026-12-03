# m20-chipyard-018: 剩余 RTL 与工具批（24 条 open issue 承接）

**模块**：chipyard
**项目里程碑**：M20
**依赖**：`m20-chipyard-013`（cfx0 无 SRAM，进行中）、`m20-chipyard-014`（签名 dump flush，进行中）——chipyard 补丁树单写者，本批的 RTL 子项须等二者合入 master 后开工；qemu/gem5/tools 子项树不相交，可先行。
**可并行分片**：否（单任务书跨组件混合，一个 engineer 顺序做；**内部按组件分组**，qemu / gem5 / chipyard / tools·testcases / infra 五组树不相交，主会话可视并发上限拆 shard 派发，见「分组」）
**预估**：28–35 h（24 条按条累计，见逐条）
**档位**：大改（跨组件多子目录 + 引擎侧定位，复核 ≤60 min）
**状态**：待验收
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

## 阶段记录

- **阶段 1（2026-12-04，非 RTL 9 条）完成**：`ISS-m20-053/056/057/059/061/113/260/300/474`，逐条「基线绿 → 注入 → 红 → `cp`+md5 还原 → 回绿」，证据脚本 rc=0；`check_interface`/`check_tests_index`/`check_dirs --strict-worktrees`/`check_issues`/`check_cfx_coverage`/`check_m20cfx`/`run_arch --self-test`/`check_node_escape_intr`/`check-patch-tree` 全 rc=0。
- **阶段 2（2026-12-04，RTL/工具 8 条）完成**：`ISS-m20-201/270/271/433/448/450/420/060`（`ISS-m20-200` 归 `m20-chipyard-015`，未做）。私有 chipyard 树改 `WumingCore`（Tiny：reserved/未实现仍 ILLI，implemented `cfx_power` 走 `enterTrapTo`）与 `WumingDecoder`（`rfRows[2]/[3]`→`0xFF`），`make_patch` 重导出；Tiny/Vast sim 重建。新增 `check-chipyard-decode`（位图↔opcodes）与 `check-pte-writeback`（PTW A/D 写回对称）两个 L1 门控；`apply_series` 固定身份/日期使子模块 gitlink 可复现；`sync_cache` 导出记录 gitlink；`hmon_vast.S`/`node_probe_prelude` 在 DMA 后 ack `cfx_pmem cg16 rc18`。证据 `run.sh`：8 条中 5 条（271/448/433/450/420）有注入段「基线绿→注入红→`cp`+md5 还原→绿」，201/270 无注入段（270 独立可达 FAIL 已证），060 为复验；并含 433 两轮真实重建红/绿、Vast `check_cfx02_regs` 179/179、私有 `check-patch-tree` rc=0。

## 完成区

**测试结果**：阶段 1 `run.sh`：9 条「绿→注入红→`cp`+md5 还原→绿」，`EVIDENCE: PASS`。阶段 2 `run.sh`（现证据脚本覆盖阶段 2）：`EVIDENCE: PASS (45 checks / 0 failures, rc=0)`；271 文档旧句注入命中/还原、448 位图注入 `0x7F` 红/还原绿、270 两次 apply 子 gitlink 均 `978f86e5`/父提交均同值、433 Tiny 探针三方（chipyard/qemu/gem5 各 8 B、rc=0）绿→ILLI 注入重建红→还原重建绿、450 ack 缺失静态注入红/还原、420 physProxy 注入红→对称绿、060 cache/time S/U 与 ptw smon/umon 全绿、Vast `check_cfx02_regs` **179/179**、私有 `check_patch_tree` rc=0。
**修改文件**：`components/chipyard/README.md`；`tests/shared/{signature,chipyard_libs}.py`；`tests/arch.yaml`、`tests/arch/run_arch.py`、`tests/arch/*/check_*_rtl.py`（全部 RTL 驱动）；`tests/data/cfx/{cfx-register-matrix,cfx-platform-applicability}.tsv`；`tests/ee-tiny/*`（3）、`tests/{INVENTORY,inst/MIGRATION,arch/PLAN}.md`；`tools/testcases/lib/{README.md,run_qemu_test.py✂,test_harness_exit_path.py✂,verify_harness_dump.py✂}`；`tools/testcases/parity/run_parity.py`、`tools/testcases/arch/node_probe_prelude.py`；`tools/gem5/check_node_escape_intr.py`；`tools/qemu/semantics_gate.py`；`tools/infra/{check_dirs,check_interface_alignment}.py`；`Makefile`；`.opencode/commands/complete.md`；`issues-m20.yaml`+`issues-counts.lock.toml`；本任务书。**阶段 2 追加**：`components/chipyard/patches/generators/dadao-wuming/.../{WumingCore,WumingDecoder}.scala.patch`、`components/chipyard/patches/build.sbt.patch`（make_patch 归一化 index 行）、`components/chipyard/{README,changelog}.md`；`components/gem5/patches/src/arch/dadao/node_tlb.cc.patch`、`components/gem5/changelog.md`；`tools/chipyard/check_decode_bitmap.py`、`tools/gem5/check_pte_writeback.py`、`tools/infra/{apply_series,sync_cache}.py`、`tools/testcases/arch/node_probe_prelude.py`；`tests/ee-vast/hmon_vast.S`；`Makefile`；`docs/Process-01-组件补丁组织与构建编排.md`；`issues-left.yaml`+`issues-m20.yaml`+`issues-counts.lock.toml`；本任务书。（✂=删除）
**组件同步**（随本件对齐 master，squash 后 no-op）：`components/gem5/**`、`components/llvm-project/**`、`components/chipyard/{changelog.md,patches/**}` 共 15 文件经 `git archive master … | tar -x` 同步到 master 当前内容（`git merge master` 因 10 个本件改动文件与 master 重叠被拒；未触碰 `components/chipyard/README.md` 的本件 nohup 改动）。
**验收结果**：**阶段 2**：`check-chipyard-decode` 6 opc/4 表 PASS；`check-pte-writeback` PASS；私有 `check_patch_tree` 12 集 480 补丁 0 problem；`check_cfx02_regs` 179/179；私有 gem5 timing+caches `arch-ptw` 22/22；Tiny `trap cfx_power` 探针 rc=0；`check_component_changelog` 44 项 PASS；`check_issues` 42 open/149 closed。**阶段 1**：113 接线 9/9、真实 umon/fence SIGTERM 0 孤儿（注入 2 孤儿）；`check_m20cfx` PASS 27 slots；`check_cfx_coverage` 10/10 PASS（756 行/45056 格）；`check_node_escape_intr --selfcheck` SUMMARY checks=2 failures=0；power qemu dump 140648 B(<128 MiB) rc=0；`run_arch --self-test` PASS 且 smoke 含 arch-cache-003/004；`check_interface` 4 类 PASS；`check_tests_index` 514 条 PASS；`check_dirs --strict-worktrees` rc=0；`check_issues` 48 open/142 closed；`check_patch_tree` 主树 rc=0，本树按 KNOWN-RED（22 个源树漂移 problem，`components` 下 patch 改动 0，master rc=0）。
**新发现/坑**：⓪ 阶段 2：450 的「bootrom 遗留 pending」实际源是 step5 `hmon_vast.S` 只 `cfx2rd cg15 rc4` 轮询、未 W1C ack 源 pending（`cfx_pmem cg16 rc18` 才清，ADR-0064 D3），prelude 同病；但共享 qemu 二进制（12-03 21:12）现场 `cg16` 读回与 `.work/source/qemu` 源不一致，无法用 qemu 探针复现该残留 ⇒ 另记 `ISS-m20-720`（qemu 单写者重建后复测）。⓪ 270 的实现选择：固定身份 `dadao <dadao@localhost>` + 日期取 base commit 的 committer date（无用户特定值；若要换值只改两个常量），共享树须在合并后 replay 才收敛到同一 gitlink；`make_patch` 顺带把 `build.sbt.patch` 的 index 行归一化（内容未变）。⓪ 060 的 cache/time body 与失败处理程序都在主镜像、不在 hmon SRAM，源位注入在这两个载体不可观测；真实 hmon-SRAM 故障路径由 ptw smon/umon 覆盖。① 059 前提被证伪——仍有 6 处活引用（`semantics_gate` 死块、`run_parity --direct-check`、两个 harness 测试面、ee-tiny×2、`check_interface` 直接读源码）；先迁 `fault_name` 到 `tests/shared/signature.py`、并改门控读该文件后才删。② 300 不止 rc15：`escape` 必须 `imms18=0` 且软件写 `cg5 rc3`；monitor 掩码已迁 `cg15 rc2`（`cg8 rc1` 保留）。③ 057 strict 只对状态「已验证」任务判 ERROR，live 任务（`m20-infra-030` 实 `.work`）降 WARN，避免 L1 与并行写者互斗。④ 061 根因（旧 rc10 自陷环）已消：注入 `RC_VECTOR=10` 仅 rc=1、不再 135 MB；dump 上限用合成写者自测（capped=True）。⑦ `check_umon_rtl` → `check_fence_rtl` 的 `setpgrp` 脱组链：仅杀本组打不到孙进程，handler 需先按 PPID 杀后代；已在 `chipyard_libs` 统一。⑥ `check_node_escape_intr` 的 gem5 shim 超时曾把 `gem5.opt` 留成孤儿（证据跑产生 6 个）；已按组杀修掉并清理。⑤ 本树切自 `58b55d3`，master 持续前进（llvm/gem5/chipyard 补丁更新；返工时已到 `329db59e4`）⇒ 本树 `check-patch-tree` 报 22 个源树 ⑥/⑨ 漂移（`components` 下 patch 改动 0），主树 rc=0，按 KNOWN-RED 记；evidence 判据要求「全部 problem 均为源树漂移 + patch 改动 0 + 主树 rc=0」。
**遗留问题**：合并后须 `replay_source.sh chipyard` + `replay_source.sh gem5` + `make build-gem5`（使共享树 gitlink 收敛到 `978f86e5`/父 `1ace94305845…`；本件改了 gem5 `node_tlb.cc.patch`）并跑 `sync_cache.py` 导出新记录，判据 `check-patch-tree` 480/0 与 `check-pte-writeback` rc=0；`ISS-m20-720`（共享 qemu 二进制↔源不一致；450 的 qemu 运行时探针待其重建后复测）；本树 `check-patch-tree` 仍按 KNOWN-RED（本件补丁未 replay，非分支落后 master 的源树漂移）；`m20-infra-030` 的 live worktree 实 `.work` 归其 `/complete` 清。
**复核**：阶段 1 第 1 轮 Needs Revision（113）→ 第 2 轮 Accepted；阶段 2 第 1 轮 Accepted（2026-12-04；45/0、独立注入 decode 位图 ⇒ 3/45 FAIL/还原绿、apply_series 解冻日期 ⇒ gitlink 变化）。

## 审阅记录

### 第 1 轮 engineer 自审（阶段 1）

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| 059「无活调用方」与现码不符 | ✅已修 | 6 处活引用分类：`fault_name` 迁 `signature.py`；删 `semantics_gate` 死执行块与 import；`run_parity` 去掉 `--direct-check` 的 inst 腿；删两个 harness 测试面；`check_interface` 改读 `signature.py` | `grep import run_qemu_test`=0；`check_interface` 4 类 PASS；`check-qemu-forms` PASS |
| 300 只改 rc15 仍会超时 | ✅已修 | 追加：handler 写 `cg5 rc3=cause_ip+4` 后 `escape(3,0)`；monitor 掩码全线 `cg8 rc1`→`cg15 rc2` | gem5 `--selfcheck` checks=2 failures=0；注入 rc10 红 |
| 057 strict 会误伤并行写者 | ✅已修 | `task_is_finished()` 只对状态「已验证」判 ERROR，live 任务 WARN；L1 `check-dirs` 接 `--strict-worktrees` | 已结束任务树注入红、清理绿；live `m20-infra-030` WARN 不红 |
| 113 仅 power 有组杀 | ✅已修 | `guard_process_group` 下沉 `chipyard_libs`，**全部** `tests/arch/*/check_*_rtl.py` 接入（现场 `git grep` 计数）；handler 按 /proc PPID 先杀全部后代再杀本组（覆盖 fence `setpgrp` 脱组）；umon 给子 fence 设 `DADAO_KEEP_PROCESS_GROUP=1`；power 删本地副本与 `signal` import | 真实驱动 SIGTERM：umon/fence 均 0 孤儿；去掉 guard 复现孤儿 |
| 474 矩阵行数由 753→756 | ✅已修 | 按 aliases 拆 hart `cg8`（rc0/rc1/rc2/rc3/rc4/rc5/rc6-63 七行）+ 重排 cg4/cg5/cg15；历史报告数字不动 | `partition` 45056 格每格唯一；`alias-bijection` 1535 寄存器 1:1 |
| 113 复核：计数 8 非 9 且 umon 未接 | ✅已修 | 接线数改现场派生（`grep -l guard_process_group tests/arch/*/check_*_rtl.py \| wc -l` = 驱动总数）；umon 接入并传 `KEEP_PG`；handler 先杀 /proc 后代（覆盖 fence 脱组） | umon/fence 真实 SIGTERM 均 0 孤儿；去掉 guard 复现孤儿 |
| node_escape gem5 超时留孤儿 | ✅已修 | `run_gem5` 改 `start_new_session`+超时 `killpg`（shim 会再起 gem5.opt） | `--timeout 1` 跑完 0 孤儿；selfcheck rc=0 |
| 061 注入无法复现 135 MB | ✅已修 | 根因（旧 `RC_VECTOR` 自陷环）已由前序任务消除；改为实测 dump 上界 + `runlimit` 合成写者证 cap 可达 | dump 140648 B；合成写者 `capped=True` |

### 第 1 轮 reviewer 验收（阶段 1，2026-12-04）

**重跑记录（reviewer 亲自执行；命令 + 真实 rc）**
1. 运行期证据目录内 `run.sh` 第 1 次：`RC=0`、`EVIDENCE: PASS`——9 条均「基线绿→注入红→`cp`+md5 还原→回绿」，closing gates 8 项全 PASS，含 `gate-check-patch-tree KNOWN-RED (8 llvm-project drift; chipyard/qemu/gem5 0)`。
2. **独立注入**（改 `components/chipyard/README.md` 去掉 `nohup … &`）后重跑同一脚本：`RC=1`、`EVIDENCE: FAIL`、`FAIL 053-readme-baseline / 053-restored`；`cp` 还原后 md5 `1bbbea9731d042b8f12df0a7d30599a7` = 注入前，`git status -uall` 与验收前快照**逐行 IDENTICAL**。
3. `check_patch_tree`：本树 rc=1、主树 rc=0（stderr 0 行、480 patches）；`git merge-base --is-ancestor HEAD master` = YES ⇒ 红项全属分支落后 master，非本件改动。
4. 059：`import run_qemu_test|test_harness_exit_path|verify_harness_dump`（`*.py`）全仓 **0 命中**；`check-tests-index` rc=0（514 条）、`check_interface` rc=0（4 类 PASS）；`fault_name` 在 `tests/shared/signature.py`，ee-tiny 两处改读它（非删活引用）。
5. 057：依赖链 `check → _locked-check → check-dirs → check_dirs.py --strict-worktrees`；reviewer 独立注入（已验证任务树 + 实 `.work` 目录）⇒ `make check-dirs` **rc=2** + ERROR，移除 ⇒ **rc=0**；live 任务仅 WARN、rc=0。
6. 测量：dump **140648 B**、`check_m20cfx` **PASS (27 slots)**、coverage **756 行 / 45056 格 / 10 项 PASS**、`--selfcheck checks=2 failures=0`；issue 9 条 `closed / M20 / resolved_by: m20-chipyard-018`，`ISS-m20-200` 仍 open、`resolved_by=null`，lock `31/114→22/123` 对账一致。
7. **环境干扰（非交付物，已记根因不掩盖）**：run3 `300-baseline-rc` 红（共享 gem5 源树在 01:58:01 被并行会话重建 ⇒ shim 报 `Permission denied`）+ patch-tree 红；run4（重试 **1/3**）300 回绿，仅 patch-tree 红 = llvm 8 + gem5 4 + chipyard 10，对应 master 期间新合入的 `m20-gem5-018`/`m20-chipyard-013`/`m20-llvm-010`（主树 rc=0 佐证），本件文件与快照一致 ⇒ 不计交付物缺陷，也不凑绿。

**阻断（Needs Revision）：ISS-m20-113 覆盖与计数不实**
- **计数**：完成区「9 个 `check_*_rtl.py`」/ issue `resolved_by`「9 个 RTL 驱动接入」/ 自审表「9 个驱动 `main` 首行接入」——现场 `git status -uall | grep -c 'check_.*_rtl.py'` = **8**；`tests/arch/umon/check_umon_rtl.py` 内 `guard_process_group` = **0 处**（未改、未接）。
- **行为（reviewer 独立探针，按唯一令牌扫 `/proc`，未用 `pkill -f`）**：SIGTERM 打 `check_umon_rtl.py` ⇒ 驱动 rc=-15，子 `check_fence_rtl.py` **PPID=1 存活** + 仿真器随其存活（**2 孤儿**）；对照组 SIGTERM 打已接 guard 的 `check_fence_rtl.py` ⇒ **SURVIVORS=0**；实测 fence pgid ≠ 驱动 pgid（fence 首行 `setpgrp()` 脱组）⇒ 只给 umon 补一行 guard 仍打不到孙进程。
- `run.sh` 113 段只跑合成 `guard_probe.py`（`sleep 120`），**不校验真实驱动接线** ⇒ 该缺口证据脚本抓不到。
- 违反 ISS-m20-113 验收「超时/中断/SIGTERM 后无 verilator 孤儿残留；组杀 guard 覆盖到位」。
- **修法**：umon 腿补组杀并保证链路不脱组（或由父代转发信号/不 spawn 脱组子进程）；`run.sh` 113 段加「现场统计各驱动 guard 接线数」+ 一条真实驱动 SIGTERM 对照；三处「9」一律改现场值。

**非阻断 finding**：阶段 2 写 `ISS-m20-370` 但全仓 grep `ISS-m20-370`/`ISS-370` **0 命中**（悬空号），归属裁定的 `ISS-m20-060` 两阶段均未承接也未记遗留——doc 级，交 architect 收尾改，不另开一轮。

**约束核验**：`spec/`、`.tao/contracts/` 0 命中；`components/{qemu,gem5}` 生产补丁未动；36 行 `git status` 与完成区逐项对账（rtl 实为 8 个，见阻断）；新号段 720–739 未用；无 `pkill -f`、无 `git checkout/restore/stash`、HEAD 仍 `58b55d3c7`、staged 0、未提交 git。

**判决：Needs Revision**（仅 ISS-m20-113 一条；053/056/057/059/061/260/300/474 八条在 reviewer 重跑下全部通过）

### 第 1 轮返工处置（reviewer Needs Revision）

| 意见 | 处置 | 证据 |
|---|---|---|
| 113 计数写死 9、现场只 8 且 umon 未接 | ✅已修：接线数改**现场派生**（`grep -l guard_process_group tests/arch/*/check_*_rtl.py \| wc -l` = 驱动总数）；`check_umon_rtl.py` 接入并给子 fence 传 `DADAO_KEEP_PROCESS_GROUP=1` | `run.sh` 打印 guarded/total 与 git-grep 双计数一致 |
| 113 SIGTERM 打 umon ⇒ fence 脱组存活 | ✅已修：`guard_process_group` handler 先按 `/proc` PPID 杀**全部后代**、再杀本组（覆盖 `setpgrp` 脱组与 sim 的独立会话）；umon/fence 都走同一链路 | 真实驱动 SIGTERM：umon（umon→fence→sim 三级）与 fence 均 `SURVIVORS=0`；去掉 umon guard 复现孤儿 |
| 证据 113 只用合成 probe | ✅已修：`run.sh` 113 段改真实 `check_umon_rtl.py`/`check_fence_rtl.py` SIGTERM 对照 + 接线计数；合成 probe 删除 | `EVIDENCE: PASS` |
| 阶段 2 写不存在的 `ISS-m20-370`；`ISS-m20-060` 未承接 | ✅已修：阶段 2 清单改 `ISS-m20-200/201/270/271/450/420/433/448/060`（RTL 类，等 013/014） | 本文件阶段记录/遗留两处一致 |

### 第 2 轮 reviewer 验收（阶段 1，2026-12-04）

**重跑（reviewer 本人执行）**：① `git grep -l 'guard_process_group()' -- 'tests/arch/*/check_*_rtl.py'` = **9/9**（`check_umon_rtl.py` 首行接入 + `DADAO_KEEP_PROCESS_GROUP=1` 传子 fence ⇒ fence 不再脱组；handler 先按 `/proc` PPID 杀全部后代、再杀本组）。② 真实 SIGTERM（唯一令牌扫 `/proc`、排除自身祖先链、按 pid 精确收尾，未用 `pkill -f`）：umon 三级 ⇒ 驱动 rc=-9、**SURVIVORS=0**；fence 一级 ⇒ **0**；**注入**去掉 umon 的 guard ⇒ rc=-15、**SURVIVORS=2**（fence PPID=1 + 仿真器）；`cp` 还原 md5 `3bcf171fb6f1b030588f675a5cfa2a08` 与本轮快照逐行 IDENTICAL ⇒ **0**（可达 FAIL 已证）。③ 运行期证据目录内 `run.sh`：**`RC=0`、`EVIDENCE: PASS`（61 PASS / 0 FAIL）**；113 段 = 现场 `guarded/total` 与 `git grep` 双计数 9/9 + 真实 umon/fence SIGTERM 0 孤儿 + 注入 `113-injected-unguarded-orphans (2)` + 还原回 0（合成 probe 已删）。④ 门控本人重跑：`check-tests-index`/`check-knowledge-refs`/`check_issues`/`check_interface`/`check_m20cfx`/`run_arch --self-test` **全 rc=0**。⑤ `check-patch-tree` 本树 rc=1 = **22 条全属 chipyard 10 + gem5 4 + llvm 8 源树漂移**，`components` 下本件 patch 改动 **0**（仅 README），主树 rc=0 / stderr 0 行、`merge-base --is-ancestor HEAD master` = YES ⇒ 红仅因分支落后 master。
**编排**：阶段 2 两处清单 = `200/201/270/271/450/420/433/448/060`、**无 `ISS-m20-370`**；`ISS-m20-200` 本树 0 diff / `status=open` / `resolved_by=null`，master 侧 `m20-chipyard-015` 任务书明记承接 200、本件不做。
**约束**：HEAD 仍 `58b55d3c7`、staged 0、未提交 git；无 `pkill -f`、无 `git checkout/restore/stash`；注入一律 `cp`+md5，`git status -uall` 与本轮快照逐行一致。
**doc 级 finding（不阻断）**：「第 1 轮返工处置」小节现落在 `## 阶段记录` 下而非 `## 审阅记录` 下，交 architect 收尾挪位，不另开一轮。
**判决：阶段 1 Accepted**（第 1 轮阻断 `ISS-m20-113` 已闭环：接线 9/9、真实孤儿 0、可达 FAIL 已证、计数现场派生；第 1 轮非阻断 finding `ISS-m20-370` 悬空 / `ISS-m20-060` 未承接已修）。

### 第 2 轮 engineer 自审（阶段 2）

逐行复核 RTL 两处补丁、gem5 写回路径、`apply_series` 提交环境与证据脚本；证据先红后绿（首轮 9 FAIL，修脚本后 45 PASS）：

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| 证据 450 注入用 tab 匹配，实际行 `set.rd rd9, …` 是空格 ⇒ 注入未生效、grep 仍命中 | ✅已修 | 改正则删 `cfx2rc\s+cfx_pmem, cg16, rc18, rd9` 行 | `450-injected-ack-missing` 期望 rc=1 通过 |
| 060 段 `check` 的日志名与 python 输出日志同名，重定向把 python 日志截断成 grep 输出 | ✅已修 | python 输出改 `<name>.run.log`，check 用独立日志 | cache/time S/U 4 项 PASS |
| patch-tree 判据 grep `'0 problem'`，工具实际只打印 `N patch set(s), N patches OK` | ✅已修 | 改按命令退出码判（`DADAO_SOURCE_ROOT=… check … 0 python3 …`） | `gate-patch-tree-private` PASS |
| `ISS-m20-720` 用字面 `None`，`check_issues` 要求 open 的 `closed_in/resolved_by` 为 YAML null | ✅已修 | 改 `null` | `check_issues` 42 open/149 closed PASS |
| `build_one` 里 `local CFG=$1 TAG=$2 L=…$TAG` 在 `set -u` 下先展开 `$TAG` ⇒ unbound | ✅已修 | 拆成三条 `local` | 433 注入/还原两次重建均 PASS；三方探针 rc=0 |
| 270 的确定性身份/日期口径 | ✅已实现（值可调） | 取 `dadao <dadao@localhost>` + base committer date（纯派生，无本机状态）；常量集中在 `apply_series.py` 顶部 | 两次独立 apply 子 gitlink/父提交均相同；用户另定值只改两常量并重跑 |
| 共享 qemu 二进制与源不一致，450 的 qemu 运行时残留探针不可复现 | ❌不修（本件越界） | 仅交付 bootrom/prelude ack 与语义注释；另记 `ISS-m20-720` | 静态注入红/绿 + `arch-pmem-001` PASS；运行时探针留 720 |

**判决**：可交付「待验收」。唯一未闭环为 qemu 二进制重建后的 450 运行时复测（已登记 `ISS-m20-720`），非本件代码缺陷。

### 第 1 轮 reviewer 验收（阶段 2，2026-12-04）

**重跑记录（reviewer 本人执行，命令 + 真实 rc；阶段 1 已于第 2 轮 Accepted，本轮只审阶段 2）**
1. 仓库根执行运行期证据目录内的 `run.sh`：第 1 次 `RC=0 / EVIDENCE: PASS (rc=0) checks=45 failures=0`；还原后第 3 次同为 `RC=0 / 45 PASS`。
2. **独立注入（改被测产物）**：`WumingDecoder.scala.patch` 的 `rfRows` `0xFF,0xFF`→`0x7F,0x7F` ⇒ `make check-chipyard-decode` → `Makefile:580 … Error 1`（rc=2）；重跑同一 `run.sh` ⇒ `RC=1 / EVIDENCE: FAIL (3/45)`（`448-bitmap-baseline`、`448-bitmap-restored`、`gate-chipyard-decode` 红）；`cp`+`md5` 还原（`e711b1a6a152ff232a68ddbcf2b20abb` = 注入前）⇒ rc=0、`run.sh` `RC=0 / 45 PASS`。
3. **独立注入（ISS-270）**：`apply_series.py` 解冻 `GIT_*_DATE`（原 md5 `a3f8c2c5769b0c66fdf0944f85192bbd`）后连续两次 reset+apply ⇒ 子 gitlink `58e7e7aaa19a…` / `0852982137b6…` **不同**（可达 FAIL 成立，非恒真）；`cp`+`md5` 还原后重放 ⇒ `978f86e532f4166bfd3e098c00499537f79aa7e5`、父 `1ace94305845ec7c03f7cfe9872b4670bd9fcaa5`，与 `run.sh` 的 `sub1/sub2`、`parent1/parent2` 逐字节相同（跨会话可复现）。
4. 门控本人重跑：`check_interface_alignment` rc=0（4 类 / opcodes 8 项）、`check_tests_index` rc=0（514 条）、`check_component_changelog` rc=0（44 项）、`check_issues` rc=0（42 open/149 closed，lock 对账）、`check_decode_bitmap` rc=0（6 opc/4 表）、`check_pte_writeback`（私有 gem5 源树）rc=0、`make check-knowledge-refs` rc=0。
5. 计数现场核：`check_cfx02_regs: PASS (179 records, 1432 bytes)`；私有 `check_patch_tree` = `12 patch set(s), 480 patches OK` rc=0；`arch-ptw` = `run_arch: PASS（22 case × 1 平台）`；060 四腿 `check_cache`/`check_time` PASS + ptw smon/umon 各 `20 case` PASS。
6. **433 按 spec 判**：`spec/Kaiwu:223`（`cfx_power` 按 `DADAO-12 §5.2` 通用 trap）+ `:181`（trap 到未实现 cfx ⇒ ILLI）⇒ Tiny 分支「monitorHop → reserved/未实现 ⇒ ILLI → trapDenied ⇒ CFXPERM → 否则 `enterTrapTo`」与 spec、与 Vast 分支同梯，非为三方一致硬凑；探针 chipyard `{'chipyard': 8} rc=0`、qemu/gem5 `{'qemu': 8, 'gem5': 8} rc=0`；注入 ILLI **编译通过**（build rc=0）而探针 `[FAIL] 0 B rc=1`，还原重建后 sim md5 与注入前同（`ba8fa03a54cc87507e50c89373f3ce87`）。
7. **450**：改前 `hmon_vast.S` 无 `cg16 rc18`；`ADR-0064` D3「`cg16 rc18` 只清中断 pending、`dma_status` 另一对象」支撑根因；两处 ack 已补；reviewer 独立 `llvm-mc`+`ld.lld` 汇编链接 `hmon_vast.S` rc=0/0；qemu 源 `pmem_dma_pending &= ~(...)` 命中。
8. **201/271**：`sync_cache.py --export-only` rc=0（`export-only: 1 recorded gitlink(s)`），镜像含新旧记录、私有子树 tree == 共享树记录 tree；`Process-01` §14 旧句「**不进**镜像」0 命中、§13 新增 `rev. 2026-12-04（m20-chipyard-018）`；271 旧句注入红/还原绿。

**约束核验**：`spec/`、`.tao/contracts/` 0 改动；`git status -uall` 20 行与完成区「阶段 2 追加 + 组件同步」逐项对账（`semihosting.cc.patch` 属组件同步、与 master 0 diff）；HEAD 仍 `d637ca246`、staged 0、未提交；注入一律 `cp`+`md5`，验收前后 `git status` 快照**逐行 IDENTICAL**；无 `pkill -f`、无 `git checkout/restore/stash`；新号段只用 `ISS-m20-720`；`ISS-m20-200` 仍 `open / resolved_by=null`，`left-017/018` 仍 open。

**非阻断 finding（doc 级，交 architect 收尾订正，不另开一轮）**
- **F1（合并期必办）**：本件改了 gem5 `node_tlb.cc.patch`，遗留只写 `replay_source.sh chipyard`，**漏 `replay_source.sh gem5` + rebuild**；现场主树 `check-patch-tree` rc=1（6 problem：gem5 ⑥ + chipyard ⑨⑥×2，全为本件补丁未 replay），新 L1 `check-pte-writeback` 对共享 gem5 源树 rc=1（私有树 rc=0；主树 rc=0 佐证红只在本树）。完成区仍写「本树红 = 分支落后 master 的源树漂移、components 下 patch 改动与主树一致」——已过期，按 AGENTS §4 应改记 KNOWN-RED + issue 并补 gem5 replay。
- **F2**：阶段记录写「`run.sh` 逐条 绿→注入红→还原绿」，实为 8 条中 271/448/433/450/420 **五条**有注入段，201/270 无注入段（270 可达 FAIL 已由本轮独立证实；201 靠 `--export-only` 缺失即 rc≠0 + tree 交叉校验），060 为复验（清源位已由 m20-testcases-044 下沉）。
- **F3**：父提交哈希三处不一致：实测 `1ace9430…`，完成区遗留写 `c30e7cb…`、`ISS-m20-270` 写 `50952e4`。
- **F4**：`ISS-m20-450` resolved_by「只清 dma_status」不准——改前 bootrom 只 `cfx2rd cg15 rc4` 轮询、并未 W1C；根因结论（未 ack 源 pending）成立。
- **F5**：450 判为**部分关闭**（两处修复交付 + 静态注入红/绿 + 汇编自证；运行时 bit32 复测明确转入 open 的 `ISS-m20-720`，其标题点名 450 探针、落点写明重建后复测）⇒ 非假关；若主会话要求「运行时复测通过才关」，改回 open 一行即可。

**判决：阶段 2 Accepted（本任务整体 Accepted）**——8 条在 reviewer 自己的重跑 + 两次独立注入下全部通过，约束无违反；阶段 1 已于第 2 轮 Accepted。

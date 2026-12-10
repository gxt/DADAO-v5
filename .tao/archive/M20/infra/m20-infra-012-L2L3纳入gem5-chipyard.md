# m20-infra-012: L2/L3 纳入 gem5 + chipyard（实测先行 → 4 路轮转 → 分布式 L3 扇出）

**模块**：infra
**项目里程碑**：M20
**依赖**：`m20-infra-013`（节点就绪：sync + 二进制等价性验证）；无其它硬前置（gem5/chipyard 已构建；参考 `m20-infra-006`）
**可并行分片**：否（Makefile + `l3_run.py` + `Process-07` 单一写者；实测→设计→实现→扇出强串行）
**预估**：4–6 天
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**执行环境**：本地主控机（实测/门控/调度/聚合在本地；L3 全量扇出到 7 节点）

## 背景

用户 2026-11-30 裁定：L2/L3 必须包含 gem5 + chipyard（QEMU-only 是遗留 issues 重要根源）；L2 ≤5 min（48 并发）；平台/模式/CPU 多轴且可随机轮转；L3 并集 + 全平台，且**在主控机 30 min 内拿到结果、扇出到节点**（8 台 = 主控机 tao-clab + 7 节点，核×3/4 共 276 slots）。

现状：L2 = `check-modules` 仅 QEMU（inst-asm/idl 两方/arch-smoke/unit/tset-smoke×3/linux-k0/1/2/5/6，646 s≈10.8 min@62 并发）；L3 = `check-full`（`check-arch` 空壳 + `check-unit-full` + `test-m6`，6 min，无 gem5/chipyard）。gem5 SE 相对 qemu ≈66–140×；chipyard 单例分钟级；gem5 `--cpu-type {atomic,timing}`、chipyard Tiny/Vast 两 config。

**`check-arch` 空壳成因**：现码 `_locked-check-arch: check-arch-smoke` + 一行 `echo PASS`，不做额外工作；缘由 = 用户 2026-11-22 裁定「L3 与 smoke 同一代表集」。但 `tests/arch.yaml` 现 45 例（smoke 10/full 35），smoke 只跑 `--level smoke`（10 例 + 25-service 探针 + ptw/tlb 20 载体），未覆盖全部。

## 目标

1. **实测先行**：对 8 轴（qemu-user、qemu-system、gem5-SE{atomic,timing}、gem5-FS{atomic,timing}、chipyard{Tiny,Vast}）各抽 3–5 例测单例墙钟，corpus 覆盖 inst（1 册）/arch（1–2 例）/lit（1–2 条）/linux（1 个 K 门控）；产出单例成本表并按 4 路（qemu + gem5-SE + gem5-FS + chipyard）给每路配额。
2. **抽样框架（L2 四路 + L3 的 gem5/chipyard）**：seed 落盘、抽中 id 全打印、给定 seed 可复现；超长例排除名单由实测派生（写明阈值+依据），禁手写豁免；L3 的 QEMU 侧不抽样。
3. **L2**：4 路全上（qemu + gem5-SE + gem5-FS + chipyard，用例按 seed 抽）；预算不够优先压每路条数、不减路数；gem5 `atomic/timing`、chipyard Tiny/Vast 是路内轮转轴；总量 ≤5 min（48 并发），跑完自报墙钟，超 5 min rc≠0。
4. **L3 覆盖口径（用户 2026-11-30 终裁）**：
   - **QEMU 全量**：`tests/inst`（274 镜像 / 14 册）与 `tests/arch`（45 例）在 qemu-user / qemu-system 上跑全量；
   - **gem5 / chipyard 不做全量**：gem5-SE{atomic,timing}、gem5-FS{atomic,timing}、chipyard{Tiny,Vast} **每个型号按 seed 随机抽一部分**（配额按 S1 实测成本表定，缺省每型号 inst 20 例、arch 8 例；不得为 0）；
   - 抽中的 id 全打印、seed 落盘、给定 seed 可复现；QEMU 侧**不抽样**；
   - 适用矩阵现场派生并写清（不适用组合逐格列理由，不得静默少跑）；30 min 是目标，覆盖与墙钟冲突时先保证上述口径、再靠加并发/加节点压时间。
5. **L3 全平台成员**：并集（L2 全部 + `check-lit-full` + `test-m6` + gem5 SE/FS、chipyard + arch `--level all`）；`check-arch` 改真全量（或 L3 直跑 `run_arch --level all`），不留 echo-only 壳。
6. **覆盖矩阵产物**：平台 × 型号 × corpus（适用/不适用+理由、例数），报告逐格打印实际跑例数。
7. **负载均衡**：加权 LPT（成员/用例按实测耗时从大到小派给当前负载率最低节点，权重 = 3/4 核数）；支持用例级分片（不能只按成员分片）；报告打印每台实际例数与墙钟；最慢/最快 >20% 告警、>50% FAIL（异构机型单核差 1.41×，见验收 5）；节点失联/缺产物 ⇒ rc≠0（fail-closed，不许静默少跑）。
8. **口径**：L3 只在合并后 master 上跑（同步后的 commit，不验未提交工作树）；主控机负责分片/派发/收集/聚合报告（`.dadao/tests/l3/<UTC>/`，兼容 `check-l3-report` 三件套）+ 失败归因；节点不写主控机仓库，日志/产物走节点仓库内 + 运行期证据目录（禁 /tmp）。
9. **覆盖账本**：报告回答「本轮跑了哪些平台/模式/CPU、各多少例、排除了什么及理由」。
10. **文档**：`Process-07` §1/§2 改写（L2/L3 定义、触发点、5 min 护栏、30 min 扇出口径、覆盖矩阵）。

## 步骤

- **S1 实测**：测量驱动按轴抽 3–5 例跑单例墙钟，落单例成本表 + 4 路配额表 + 适用矩阵（逐格 3–5 例探能力/成本）；超长例进排除名单（阈值+依据入账本）。
- **S2 设计**：据成本表 + 适用矩阵定 L2 四路轮转配额（≤5 min）、L3 覆盖矩阵与成员（≤30 min 目标，超出加并发/节点/分片不删覆盖）、加权 LPT 分片规则、seed 规则。
- **S3 实现**：改 Makefile（`_locked-check-modules`/`_locked-check-full`/`check-arch`）、`l3_run.py`（分布式分片/派发/聚合 + `DEFAULT_MEMBERS`）、抽样/轮转脚本、覆盖矩阵生成/对账、覆盖账本；改 `Process-07` §1/§2。
- **S4 验收**：见下。

## 验收标准（逐条贴真实 rc）

1. L2 实测墙钟 ≤300 s（48 并发）且自报；注入配额调超 ⇒ rc≠0（5 min 护栏可达 FAIL）。
2. seed 复现：同 seed 两次跑抽中 id 一致（全打印）；换 seed 变化。
3. L3 覆盖口径：覆盖矩阵每格数字与现场枚举对账（多/少都算错）；「不适用」格须有理由与依据（spec/驱动能力），不许写「太慢」；QEMU（user/system）inst 274 + arch 45 **全量**，gem5/chipyard 每型号 **seed 抽样**（缺省 inst 20 / arch 8、不得为 0），抽中 id 全打印（贴逐格实际例数）。
4. L3 扇出墙钟 ≤30 min（目标，非裁剪依据）且聚合报告落 `.dadao/tests/l3/<UTC>/`（`check-l3-report` 过）；超出部分已加并发/节点/分片或划归夜跑并写明理由，未删覆盖。
5. 负载均衡：报告打印每台例数 + 墙钟；**最慢/最快 >20% 告警、>50%（1.50×）FAIL**（异构机型单核实测差 1.41×，仅按核数×3/4 加权无法满足 20%，经复核裁定采用该口径）。注入「去掉用例级分片」或「少跑一节点」⇒ FAIL（rc≠0）。
6. 排除名单仅由实测阈值派生（grep 无手写豁免）；`check-arch` 不再 echo-only（跑真全量 45 例）。
7. 回归：L1 `make check`、L2 `make check-modules`、L3 `make check-full` 合并态 rc=0。
8. 证据 `run.sh`（主工作树拒绝执行 rc=2）。

## 约束

独立 worktree（分支 `m20-infra-012`）；不提交；不改 spec/契约/RTL（`contracts/` 零改动）；还原 `cp`+md5；完成区 ≤30 行、无运行期路径；新 issue 号段 `ISS-m20-130`–`139`。

## 完成区

**测试结果**：`run.sh --all` **21/21 PASS，rc=0**（主工作树执行 rc=2）；`make check-modules` **rc=0，wall 100.4 s**（四路：qemu 25.0 / gem5-SE 7.3 / gem5-FS 23.8 / chipyard 100.3 s，均 rc=0；run.sh 内 L2=103.8 s）；L3 单机证据 8/8 格 green（139.4 s）；full-QEMU `inst 274/274`、`arch 45/45`（39 pass + 6 已知红，rc=1）；`check-arch` 三模式并集 45/45（6 红）；2 台子集实测 `inst qemu` 169+105 例、墙钟 25.1/16.7 s、ratio **1.50 告警**；`coverage.tsv` 三态（1 ran / 7 skipped-subset / 8 not-applicable），subset 覆盖结论不绿（rc=1，非均衡失败）；monolithic 抽跑：`check-linux-k5` rc=0（81.3 s）、`check-linux-k6` rc=0（19.4 s）、`check-idl` rc=0（46.2 s）。
**修改文件**：`Makefile`；`docs/Process-07-门控分层规范.md`；`tools/testcases/{l3_run,l2_run,sampling,s1_measure,check_arch_union,l3_fail_compare}.py`；`tests/data/cost-model.yaml`；`tools/infra/writer_guard.py`；`tools/testcases/manage_tests.py`；`tests/unit/linux/check_k5.py`、`tests/unit/linux/check_k6.py`（L3 断言）；`.tao/knowledge/issues-m20.yaml`（+ISS-m20-130/133）；`manifests/issues-counts.lock.toml`（计数锁同步）。
**验收结果**：
- **L2**：四路全上，**每路每 corpus ≥1 例**（gem5-FS arch 2 例：atomic `arch-ptw-001` + timing `arch-ptw-003`；chipyard Vast 1 例 `arch-ptw-001`）；seed 落盘 + 抽中 id 全打印；同/异 seed 与 `--budget-s 0` 注入均可达；无额外 scope smoke（idl/tset/linux/unit 在 L3）。
- **L3 成员（L2 并集）**：inst/arch 的 qemu 全量 + gem5/chipyard 抽样 cell + `check-unit-full` + `check-idl` + `check-tset-{libc,llvm,embench}-smoke` + `test-m6` + `check-linux-k0/k1/k2/k5/k6` + `check-arch-smoke`。
- **覆盖/分片**：`coverage.tsv` 逐格 `assigned==ran`；N/A 带结构性理由；节点失联/去分片 rc=1，保留分片 rc=0；2 台子集实测 ratio 1.50 告警（异构单核差 1.41×，按复核口径 >20% 告警、>50% FAIL）；subset 覆盖不绿另行 rc=1。
- **check-arch**：真全量 `--level all` × hmon/smon/umon，并集 45/45；full-QEMU 失败集与 check-arch 基线逐 id 相等（`l3_fail_compare`），注入额外失败 id ⇒ compare FAIL。
- **S1 复测**（1 例/格）：inst qemu 9.13 / gem5 11.09·10.99 / chipyard 28.19 s；arch 0.41 / 0.82·0.92 / 73.49 s，与 `m20-infra-014` 中位一致。
**第 1 轮复核修复**：① `_abs/@REPO@` 使 qemu/gem5/bootrom/config 全绝对路径（`arch-umon-011` 现 PASS，full-QEMU 红 7→6）；② L3 补 `check-idl`+tset smoke×3（并集）；③ L2 每路每 corpus ≥1（arch driver）；④ 均衡实测并改为 >20% 告警/>50% FAIL（单主 n/a）；⑤ `full-qemu-run` 改为与 check-arch 失败集现场对账 + 注入可达 FAIL；⑥ ISS 改为「建议登记」（主会话统一落库，无代码豁免）；⑦ 删除空残留报告目录。**第 2 轮**：⑧ k5/k6 断言改为「L3 `DEFAULT_MEMBERS` 含该成员 + 不在 L2」，Process-07 行 L2→L3；⑨ 覆盖矩阵改三态（`ran` / `skipped-subset` / `not-applicable`），subset 运行顶部打印未覆盖格并在 rc 上拒绝出绿结论，`meta.command/args/subset/coverage_status` 记真实调用。
**新发现/坑**：`run_arch --level all` 单模式仅 43/45（`modes.yaml` 过滤），须并按集；他会话 `pkill -f qemu-system-dadao` 曾杀首轮 L3（重跑 green，S1 未受影响）；节点 tiny bootrom 为 64 KiB 已按 `cp`+md5 对齐（server207/ics150），gem5 源树仍缺 `--cpu-type` 补丁（建议 ISS-m20-133）。
**遗留问题**：真 8 台 L3 与 `make check-full` 全绿须合并后 master + 节点重同步后跑（本件为单机 `--allow-nonmaster` EVIDENCE MODE）。基线红非本件：`check-isa-coverage`（已登记 ISS-m20-130，master `81967bdd` 已修，本分支 rebase 后已绿）；`check-linux-k2` 嵌套 k0 `143/146` **归入 `ISS-m20-046`**（k2 的 R 组以子进程直跑 `check_k0.py`、未带 `DADAO_SHARED_SOURCE_OWNER`，命中 K12 apply-series 单写者「三条必红」，同因不新立号）。**k5/k6 本轮红是层级归属改动后断言未跟改，已修并复跑 rc=0**，不是 k0 并发。`make check-l3-report` **rc=2**：空残留目录已删；现有最新完整报告早于新成员表（缺 inst/linux/tset 等新行），待合并后真 L3 补齐。**证据盲区**：`run.sh` 全程 `--skip-monolithic`，`check-unit-full`/`test-m6`/`check-tset-*-smoke`/`check-arch-smoke` 未在证据里真跑（只抽跑 k5/k6/idl），合并后由真 L3 补齐。issue 落册：已登记 **ISS-m20-130**（closed，`81967bdd`）与 **ISS-m20-133**（open，节点 gem5 源缺 `fs.py --cpu-type` 补丁，P2）；132 不立（6 缺口已有 061/150/151/152，`l3_fail_compare` 现场派生）；`issues-m20.yaml` + 计数锁已同步（`check_issues` rc=0）。

**合并后必须（本工作树未完成、交主会话）**：
- 节点重同步：`sync_node_repo --reset-components`（gem5 源）+ `sync_node_artifacts.sh`（chipyard 运行库/Vast）+ 逐节点单例冒烟；
- 真 L3 一轮：8 台、只在合并后 master 上跑（`make check-full`），生成新报告让 `check-l3-report` 转绿；
- 合并后复跑 L1（`make check`，本分支 rebase 后 `check-isa-coverage` 已绿）/ L2（`make check-modules`）。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| `--level all` 默认 hmon 只跑 43/45，缺 hart-002/pmem-002 | ✅已修 | L3/L2/S1 按 `modes.yaml` 传 `--mode`；`check-arch` 三模式并集 + `check_arch_union.py` | 并集 45/45；L3 arch 抽样 45 枚举对账 |
| unit/tset 在 aggregate 先写 rc=0 占位，monolithic 红会被假绿 | ✅已修 | aggregate 只处理 cell 成员，unit/tset/linux/arch-carrier 全由 `run_monolithic` 出唯一行 | `check_l3_report --self-test` 13/13 |
| 实测排除键为 `cell:case`，与 `select_ids` 的裸 id 不匹配 | ✅已修 | `s1_measure` 按裸 id 取 max；self-test 加阈值正/负例 | l3 self-test 15/15 |
| L2 arch 抽样含 full known-red / gem5·chipyard asm 载体 | ✅已修 | L2 arch 池 = `level: smoke`；gem5/chipyard arch 配额 0（L3 抽 driver） | L2 四路 green，91 s |
| `--cap-cases` 把 QEMU 全域也裁掉，full-QEMU 证据失真 | ✅已修 | `--full-qemu` 只豁免 qemu cell；`build_cells` 去尾部误裁 | full-QEMU 274/274、45/45 |
| `--plan-only` 仍启动 writer guard，被并发 writer 拒 | ✅已修 | plan-only 在 guard 之前返回 | shard/节点失联注入均可达 |
| manifest 日志写成 report 相对路径，`check-l3-report` 按仓库根解析失败 | ✅已修 | 改用 `_manifest_log_path`（绝对/仓库相对） | 报告结构自检通过 |
| reader 守护未覆盖 chipyard Vast 与两个 bootrom | ✅已修 | `writer_guard.default_reader_paths` 补 3 条 | L2/L3 起止 md5 对账一致 |
| 新 `.dadao/tests/l2/` 未登记，`clean-tests` 会判未归属 | ✅已修 | `manage_tests.SCOPE_MAP` 加 `l2` | compile/自检 |
| 首轮 L3 因他会话 `pkill -f qemu-system-dadao` 被杀（`arch:qemu` rc=-9） | ✅已处置 | 丢弃该轮、重跑；S1 在窗口后重测 | 第二轮 8/8 green；S1 与 014 中位一致 |

### 第 1 轮 reviewer 验收

> 全部结论来自 reviewer 亲自重跑；输出为真实终端结果，宿主/临时路径按「任务书不写运行期路径」裁剪为 `<主工作树>`、`<仓库根>`。
> **重跑记录**（命令 → 真实 rc/输出）
- `make check-modules` ⇒ `rc=0`，`real 1m34.981s`，`l2_run: wall=91.1s (budget 300s) paths_red=0 smoke_red=0`，四路 `gem5-se/gem5-fs/qemu/chipyard rc=0/0/0/0`；报告 logs 现场核：qemu inst `20/20 镜像通过`、qemu arch 8 例逐条 `PASS`、gem5-FS `atomic 4/4 + timing 4/4`、chipyard Tiny `4/4`、gem5-SE `20/20 checks passed`（m5 `stats.txt` 在）⇒ 四路**真跑用例**，非「配置里 0 例」；与完成区 91 s 一致。
- seed：`sampling.py --corpus inst --n 10 --seed S1/S1/S2` rc=0/0/0；`cmp` 同 seed `IDENTICAL`、异 seed `DIFFER`，抽中 id 全打印。
- 预算护栏：`l2_run.py --budget-s 0` ⇒ `rc=1`（`FAIL budget exceeded: 0.0s > 0s`）；`--budget-s 300` ⇒ `rc=0`（注入路径可达 FAIL）。
- `make check-arch` ⇒ `rc=2`、`check_arch_union: union=45 enumerated=45 missing=- extra=-`（去壳属实）；hmon 红 6 = umon-012/013、power-001/002、cache-003/004，smon/umon 各红 2。防漏注入：只留 hmon 的 `run.json` ⇒ `union=43 missing=[arch-hart-002, arch-pmem-002]`、`rc=1`；三模式齐全 ⇒ `rc=0`（防「单模式 43/45」成立）。
- 运行期证据目录内 `run.sh --all` ⇒ `summary: PASS=18 FAIL=0`、`RC=0`；在主工作树执行 ⇒ `rc=2`（`refusing to run in the main worktree`）。**独立反例注入**：`cp` 备份 + md5 → 注释 `over = elapsed > args.budget_s` → `run.sh --fast` ⇒ `[FAIL] l2-budget-inject`、`rc=1`；`cp` 还原 md5 一致 → 重跑 ⇒ `PASS=7 FAIL=0`、`rc=0`。
- L1 `make check` ⇒ `rc=2`，红在 `gen_isa_coverage --check: FAIL（2 项）`；master（`864bd185d`）单跑 `make check-isa-coverage` 同样 `rc=2` + `FAIL（2 项）` ⇒ **基线红成立**。`check-linux-k2` 复跑 `rc=2`（嵌套 `check-linux-k0: 143/146`），且本件 `git diff Makefile` 未触碰 `check-linux-*` ⇒ 非本件引入。
- 范围：`git status -uall` 11 项 = 任务书、`Makefile`、`docs/Process-07`、`writer_guard.py`、`l3_run.py`、`manage_tests.py` + 新增 `cost-model.yaml`/`check_arch_union.py`/`l2_run.py`/`s1_measure.py`/`sampling.py`，与完成区「修改文件」逐项对齐；`spec/`、`contracts/`、`components/` 零改动；注入前后快照逐行相同。
- 事故轮：full-QEMU 覆盖 `arch qemu assigned=45 ran=45 pass=38 fail=7 rc=1`、`inst 274/274 rc=0` ⇒ 重跑数据**无「少跑还判绿」**。
> **阻断项（判 Needs Revision 的依据）**
1. **L3 arch 格假红（代码行为 + 计数）**：`l3_run._arch_cmd`/`l2_run._arch_cmd` 传**相对** `--qemu`，而 `arch-umon-011` 的唯一载体 `check_mode_env` 以 work-dir 为 cwd 起 qemu ⇒ `FileNotFoundError: .dadao/cross-toolchain/bin/qemu-system-dadao`。同一 `run_arch` 入口 A/B：相对 ⇒ `rc=1 FAIL`，绝对 ⇒ `rc=0 PASS`（`make check-arch` 传绝对故该例绿）。后果：full-QEMU 实跑 arch **7 红**，完成区只声明 **6**（漏 `arch-umon-011`）⇒ 6 条已知红修完后 `check-full` 仍会因本件缺陷常红。改法：`_bin()`/`_arch_cmd`/`_inst_cmd` 输出绝对路径，重跑 L3 arch 格并按现场计数更新已知红清单。
2. **L3 不是 L2 的并集（语义）**：目标 5 要求「并集（L2 全部 + …）」，`l3_run.DEFAULT_MEMBERS` 无 `check-idl`、无 `check-tset-{libc,llvm,embench}-smoke`；tset smoke 现**任何门控层都不跑**（L2 已删、L3 无、night-run 只有 tset full 观测），`docs/Process-07` §4 第 127–130 行仍写「`check-tset-*-smoke` 只在 L2」⇒ 文档与实现矛盾。须归层并同笔改 §4。
3. **Process-07 L2 行与实现不符（语义）**：文档写 `gem5-FS（inst/arch 抽样）+ chipyard（inst Tiny / arch Vast 抽样）`，但 `cost-model.yaml` 配额 `gem5-fs.arch: 0`、`chipyard.arch: 0`，实跑 plan 打印 `gem5-fs/arch n=0`、`chipyard/arch n=0` ⇒ L2 从不跑 gem5 arch 与 chipyard Vast，目标 3「Tiny/Vast 路内轮转轴」未实现。改配额或改文档（不得以「太慢」为由）。
4. **负载均衡门控弱于验收（门控/语义）**：验收写「最慢/最快 ≤20% 否则 FAIL」，代码 `BALANCE_WARN=1.20`（仅告警）、`BALANCE_FAIL=1.50` 才红单，且全部证据 run `balance_ratio=None`（单主机，20% 从未实测）。须 1.20 即 FAIL 或取得架构师书面口径。
5. **证据脚本有恒真断言（脚本不合格）**：`run.sh` 第 165 行 `rec full-qemu-run 0 …` 无条件记 PASS、rc 不参与判定（无可达 FAIL 路径）；须按「已知红 id 现场计数」判 rc。另 `run.sh` 无执行位（须 `bash run.sh`）。
6. **ISS-m20-130..133 未真正登记（数据文件）**：完成区称「登记」，但 `issues-m20.yaml` 全仓 grep 无此 4 个 id、`manifests/issues-counts.lock.toml` 未动；known-red 豁免口径只存在于任务书正文（好处：**无代码级豁免**，`check-full` 不会被写成永远绿）。须按 `m20-infra-014` 先例落台账 + 计数锁。
7. **残留打断里程碑门控（门控/退出码）**：`.dadao/tests/l3/20261130T182937Z/`（本件会话窗口创建，仅 `seed.json` + 空 `logs/`）是最新报告目录 ⇒ `make check-l3-report` 现 `rc=2`（缺 `manifest.tsv`/`meta.json`/`run.log`）。须清理或补齐。
> **非阻断（记录）**：8 台真 L3 未跑——单机 + server207 cap=1 远端 8/8 格已收集（`rc=1`：gem5×4 红 = 节点源漂移 ISS-m20-133，arch:qemu 红 = 阻断项 1）；ssh/预检/分发/回传/聚合在真节点已走通，完成区遗留已写明须节点同步 + 重建后才跑 ⇒ 按「框架交付 + 已披露」不单独阻断，收尾须保留该披露。
> **判决：Needs Revision**（阻断项 1–7，分别命中代码行为、语义、门控/退出码、脚本恒真、数据文件完整性）。以上 7 项修复并重跑后进入第 2 轮。

### 第 2 轮 reviewer 验收

> 全部由 reviewer 亲自重跑；输出为真实终端结果，宿主路径裁剪为 `<仓库根>`/`<证据目录>`。
**第 1 轮 7 条的复验**
- **① 已修**：full-QEMU arch 现场失败集 = `arch-cache-003/004`、`arch-power-001/002`、`arch-umon-012/013` **恰 6 条**，`arch-umon-011` 不在内（覆盖行 `arch qemu … 45/45 pass39 fail6 rc=1`）。`l3_fail_compare` 我自跑 `expected=6 actual=6 missing=- extra=-` `rc=0`；对**修复前**旧结果跑 ⇒ `actual=7 extra=['arch-umon-011']` `rc=1`；注入 `--extra-fail INJECTED-MINE` ⇒ `rc=1`。
- **② 已修**：`DEFAULT_MEMBERS` 含 `inst:idl` + `tset:{libc,llvm,embench}-smoke`；`L2_SMOKE_TARGETS ?=` 空、`plan.json smoke=[]`（L2 只四引擎）；`Process-07` §1 L2/L3 行与 §4 unit/tset 归层段已与实现一致；成员可读（L3 `meta.members` 19 条 + `manifest.tsv` 逐行、L2 `plan.json.paths` 四路）。**锚定注入**：删 `inst:idl` ⇒ `l3_run --self-test` `[FAIL] L3 is the L2 union … ([('inst', 'idl')])` `rc=1`；`cp` 还原 md5 一致 ⇒ 16/16 `rc=0`。
- **③ 已修**：`make check-modules` ⇒ `rc=0`、`real 1m45.236s`、`wall=101.4s (budget 300s)`，四路 `gem5-se 7.7 / gem5-fs 24.0 / qemu 26.1 / chipyard 101.4 s` 均 rc=0；**三例 arch 真跑且 PASS**（gem5-FS atomic `arch-ptw-001`、timing `arch-ptw-003`、chipyard Vast `arch-ptw-001`，各 `run_arch: PASS（1 case × 1 平台）`）。`chipyard 101.0 ≈ 总墙钟 101.4` 是**并行重叠非笔误**：四路并发 + `smoke=[]` ⇒ 总墙钟 = 最慢路。
- **④ 已修**：代码 `BALANCE_WARN=1.20`/`BALANCE_FAIL=1.50` 与 `Process-07` §1/§2 文字一致；本件 2 台实测链 `1.91→FAIL rc=1`、`1.50→FAIL rc=1`、`1.49→WARNING rc=0`（`tao-clab 169 例 24.7s` / `ics150 105 例 16.6s`）⇒ 红线可达、边界与文档一致；单主机打印 `load balance n/a (single active host)`、`meta.balance_ratio=null` ⇒ 不假装通过。
- **⑤ 已修**：`run.sh` 权限 `775`；我重跑 `run.sh --all` ⇒ `summary: PASS=20 FAIL=0`、`RC=0`（含 `full-qemu-run`、`full-qemu-fail-inject`）。
- **⑥ 部分**：完成区已改「建议登记」，且**无代码级豁免**（见下 ISS 判定）。
- **⑦ 已修**：残留 `20261130T182937Z` 已删（`ls` 无此目录）；现存最新 `20261130T050152Z` **三件套齐全非空**（11-30 13:08，早于本件）；`make check-l3-report` `rc=2`，理由确为 `manifest 缺 scope 行：inst, linux` + `缺 L3 成员行 18 条` ⇒ 只能等合并后真 L3 补齐。
**仍阻断（判 Needs Revision）**
1. **k5/k6 被本件改红、且完成区归因错误（代码行为 + 断言与计数 + 门控退出码）**：我自跑 `make check-linux-k6` ⇒ `RC=2`、唯一 FAIL `R Makefile：check-linux-k6 入 L2 _locked-check-modules 期望=True 实际=False`；`make check-linux-k5` ⇒ `RC=2`、同一行 FAIL；`git show HEAD:Makefile` 旧 `_locked-check-modules` **确含** `check-linux-k5 check-linux-k6` ⇒ 该断言本件前为真、现恒假（`check_k5.py:1274`、`check_k6.py:936`），而二者又是 `DEFAULT_MEMBERS` 的 `linux:k5/k6` ⇒ **`check-full` 永远红**（超出已声明的 arch 6 缺口）。完成区称 k5/k6「嵌套 k0 受并发 source writer 影响（建议 ISS-m20-131）」与实测不符：k6 无嵌套 k0 失败行；只有 k2 是嵌套 `check-linux-k0: rc=1 143/146`（我自跑 `make check-linux-k2` `RC=2` 复现）。改法：两条断言改指 L3 成员表（或恢复 L2 归属）+ 更正完成区归因。
2. **`--qemu-only`/`--corpus` 把适用格谎报为不适用（语义 + 静默少跑）**：我跑 `--qemu-only --skip-monolithic` ⇒ `coverage.tsv` 14 行 `applies=False`，其中 6 行本是适用格（`inst gem5 fs-atomic/fs-timing`、`inst chipyard tiny`、`arch gem5 fs-atomic/fs-timing`、`arch chipyard vast`）却被写 `False` 并**引用「适用」理由**（`inst gem5 fs-atomic False "gem5 FS configs/dadao/fs.py with --cpu-type atomic"`），`enumerated/assigned/ran` 全 0；stdout 无过滤提示、`meta` 不记该参数（`command` 还硬编码 `make check-full`）⇒ 覆盖账本静默少跑，`coverage-na-reasons`/`coverage-reconciled` 对这种跑法恒绿；本件 2 台均衡证据报告用的正是这份失真台账。改法：被过滤格保留 `cost-model` 的 `applies`、reason 写「本轮被 `--qemu-only` 过滤」（或拒绝出报告），过滤参数写入 `meta`，门控对「过滤即 N/A」判红。
**非阻断（记录）**：`run.sh` 全程 `--skip-monolithic`，新并集成员（idl/tset/unit/linux）只被 self-test 结构锚定、证据不执行——k5/k6 恒红因此未被证据发现；建议证据里至少抽跑一个 monolithic 成员，或在完成区写明该盲区。
**ISS 判定（第 6 条，供主会话落册）**：`130` **真**（我在 master `864bd185d` 单跑 `check-isa-coverage` 同 `rc=2`/`FAIL（2 项）`）→《【P1】L1 `check-isa-coverage` 基线红：`tools/llvm/llvm-isa-backend-matrix.{tsv,md}` 与真源重派生不一致（2 项，patch 行号漂移），master `864bd185d` 复现，非 m20-infra-012 引入》；`131` **须拆**：k2（嵌套 k0 `143/146`）与既有 `ISS-m20-046`（K12 三条、无单写者 token）同数量 ⇒ **先查重再定是否新立**，k5/k6 不是环境问题、由本件修；`132` **不建议单独立**（豁免已由 `l3_fail_compare` 现场派生，6 缺口已由 `ISS-m20-061/150/151/152` 覆盖，132 只会重复 rollup）；`133` **真** →《【P2】节点 gem5 源树缺 `fs.py --cpu-type` 补丁致 L3 gem5 格 rc=2（server207 实测），须 `sync_node_repo --reset-components` + `replay_source gem5` 后才能跑 L3 gem5 格》。**无代码级豁免确认**：`grep -rniE "exempt|allowlist|known_red|豁免" tools/testcases/*.py` 无 id 白名单；`aggregate` 任一 case 红 ⇒ member rc=1 ⇒ `check-full` rc≠0 ⇒ **未被写成永远绿**。
**判决：Needs Revision**（阻断 1、2；第 1 轮 7 条中 ①②③④⑤⑦ 复验通过、⑥ 部分通过）。修复后进第 3 轮。

### 第 3 轮 reviewer 验收

> 全部由 reviewer 亲自重跑；输出为真实终端结果，宿主/临时路径裁剪为 `<仓库根>`/`<证据目录>`。
1. **k5/k6 断言改向**：`make check-linux-k5` ⇒ `rc=0`、`82 s`、286 条 `[PASS]`（含 `R L3 DEFAULT_MEMBERS 含 linux:k5 期望=True 实际=True`、`R check-linux-k5 不在 L2 _locked-check-modules 期望=False 实际=False`）；`make check-linux-k6` ⇒ `rc=0`、`21 s`、两条新断言 PASS。**注入**（`cp` 备份+md5 → 删 `DEFAULT_MEMBERS` 的 `("linux", "k6"…)`）⇒ `make check-linux-k6` `rc=2`、`[FAIL] R L3 DEFAULT_MEMBERS 含 linux:k6 期望=True 实际=False`；`cp` 还原 md5 一致 ⇒ `rc=0`、0 条 FAIL。`Process-07` §1 的 `check-linux-k5/k6` 行已标 **L3**（L2→L3 同步）。
2. **覆盖三态**：我自跑 subset（`--qemu-only --corpus inst`）⇒ `rc=1`，顶部 `check-full: SUBSET RUN (--qemu-only --corpus inst) -- 7 applicable cell(s) NOT covered: inst.gem5.fs-atomic; …; arch.chipyard.vast`，尾部 `ERROR coverage incomplete: 7 applicable cell(s) skipped … coverage conclusion is not green`；台账 `1 ran / 7 skipped-subset / 8 not-applicable`；原被误标的 6 格（`inst gem5 fs-atomic/fs-timing`、`inst chipyard tiny`、`arch gem5 fs-atomic/fs-timing`、`arch chipyard vast`）现为 **`skipped-subset`**，`reason = "not run in this subset (…); applicable reason: <适用理由>"`（不再是「不适用」）；`meta.argv/args/subset/coverage_status=incomplete-subset` 与 `run.log command=` 记真实调用。**常规 run 可达性**：run.sh 内普通跑（无 subset）台账 `8 ran / 8 not-applicable` ⇒ `coverage-complete` PASS；用 run.sh **原样 awk** 对该文件注入一行 `skipped-subset` ⇒ **FAIL**；`cp` 还原 md5 一致。
3. **均衡**：我自跑 2 台（tao-clab + ics150，`--qemu-only --corpus inst --seed 20261203`）⇒ `tao-clab 169 例 24.8s` / `ics150 105 例 16.6s`、`WARNING load balance slowest/fastest = 1.50 > 1.20 (… FAIL > 1.50)`、**无 balance FAIL 行**、唯一 `ERROR coverage incomplete: 7 …`、`[exit marker] rc=1` ⇒ **rc=1 仅由子集不全导致，不是均衡失败**；台账 `1 ran / 7 skipped-subset / 8 not-applicable`。
4. **monolithic 抽跑（真跑核验）**：`check-linux-k5` `rc=0 / 82 s`（286 条 PASS，含内核 S/C/F/T/G/P/R 各组）、`check-linux-k6` `rc=0 / 21 s`、`check-idl` `rc=0 / 47 s`（`check_four_way: 274/274 例四方一致（parties=idl,qemu）`、`check-idl: PASS`）⇒ 三条确为执行非只写 rc，与完成区 81.3/19.4/46.2 s 一致。
5. **回归**：`run.sh --all` ⇒ `summary: PASS=21 FAIL=0`、`RC=0`；`make check-modules` ⇒ `rc=0`、`wall=100.7 s`（四路 `gem5-se 7.6 / gem5-fs 23.5 / qemu 26.3 / chipyard 100.7`）；`make check-arch`（本轮由 run.sh 执行）⇒ `check_arch_union: union=45 enumerated=45 missing=- extra=-`、hmon `FAIL（6 项）`= `cache-003/004`、`power-001/002`、`umon-012/013`、smon/umon 各 2、`rc=2`；full-QEMU 失败集**恰同 6 条**（`arch-umon-011` 不在内）、`l3_fail_compare expected=6 actual=6 missing=- extra=-` `rc=0`；`make check-l3-report` `rc=2`，理由 = `manifest 缺 scope 行：inst, linux` + `缺 L3 成员行 18 条`（最新报告三件套齐全、早于新成员表）。
6. **ISS**：完成区只写「建议登记仅 **ISS-m20-130** / **ISS-m20-133**；131 先与 `ISS-m20-046` 查重；132 不立」，`issues-m20.yaml` 全仓 0 命中 `ISS-m20-130..133`（与「建议」一致，**未声称已登记**）；`grep -rniE "exempt|allowlist|known_red|豁免" tools/testcases/*.py` 无 id 白名单 ⇒ **无代码级豁免**，`aggregate` 任一 case 红 ⇒ `check-full` rc≠0。另：我在 master（`159b2b27d`，含 `81967bddb` 重派生）单跑 `check-isa-coverage` **`rc=0 PASS`**，本分支 `rc=2` ⇒ 完成区「master 已修、本分支待 rebase 后复核」属实。
7. **范围**：`git status -uall` 13 项 = 任务书、`Makefile`、`docs/Process-07`、`tests/unit/linux/check_k{5,6}.py`、`writer_guard.py`、`l3_run.py`、`manage_tests.py` + 新增 `cost-model.yaml`/`check_arch_union.py`/`l2_run.py`/`l3_fail_compare.py`/`s1_measure.py`/`sampling.py`，与完成区「修改文件」逐项对齐；`spec/`、`contracts/`、`components/` 零改动；两处注入前后 md5 一致、工作区快照与开工逐行相同。
> **非阻断 finding（按规则 6.5 记录，交 architect 收尾改）**
- F1 完成区三态计数笔误：写 `2 ran / 7 skipped-subset / 7 not-applicable`，实测（其自身 l3-sub 日志 + 我两次重跑）均为 **`1 ran / 7 skipped-subset / 8 not-applicable`**。
- F2 完成区未写明剩余证据盲区：`run.sh` 全程 `--skip-monolithic`，`check-unit-full`/`test-m6`/`check-tset-*-smoke`/`check-arch-smoke` 未在证据里真跑（只抽跑 k5/k6/idl）——建议在遗留问题补一句。
- F3 派单要求 `basis` 列承载「适用理由 + not run in this subset」，实现把该文本放在 `reason`、`basis` 随 cost-model 为空（语义已达成、列名不同）；如需严格对齐可并入 basis。
**判决：Accepted**（第 2 轮 2 条阻断已复验通过，第 1 轮 7 条保持通过；F1–F3 为文档级/列名级 finding，按规则不阻断，由 architect 收尾一并改）。主会话终审。


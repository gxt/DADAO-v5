# m20-infra-020: 节点 chipyard 零槽缺陷 + 节点侧单例成本标定

**模块**：infra
**项目里程碑**：M20
**依赖**：`m20-infra-018/019`
**可并行分片**：是（按节点）
**预估**：1–2 天
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：主控机 + ics

## 背景（`m20-infra-019` 实测暴露，两个问题）

1. **节点产 0 槽（正确性问题）**：`arch-hart-001`（chipyard hmon）在 `ics150` 上 **4.3 s 且 `stream truncated: got 0 slots`**；主控机同例 **82.4 s / 124 槽**。⇒ 节点上的 chipyard 跑 arch 时**签名流为空**，L3 在节点上会得到假结果（这是比 balance 更严重的问题）。
2. **成本表偏差（平衡问题）**：`cost-model-cases.yaml` 在主控 8 并发测得，节点实测偏差 **ptw +34% / cache −87% / hart-002 −99%**；用本轮实测成本做 oracle 重排 ⇒ ratio **1.16**（可均衡）。即「表=主控、执行=节点」才是 2/3 seed 超 2.0 的根因。

## 目标

1. **修 0 槽**：定位节点与主控的差异（sim 二进制？`generated-src`？`+loadmem` 输入？`semiout` 路径？`LD_LIBRARY_PATH`？），修复后用 `arch-hart-001` 在 ics150/160 复现「非 0 槽且与主控逐槽一致」。
2. **节点侧成本标定**：在 ics（40 核）与主控（64 核）各测一遍 arch 单例，生成 `cost-model-cases.node.yaml`（按 host class：`local64` / `ssh40`），L3 按 host class 选表；同 seed 仍可复现。
3. **复验**：3 个 seed（含 `20261201T081649Z`、`20261201T120000Z`、`20261201T140000Z`）的 L3 ratio **≤2.0**；节点侧 chipyard arch 不再 0 槽。
4. 若 0 槽根因在节点 sim 构建/产物（非代码），修 `sync_node_artifacts.sh`/重建流程并写清判据；**不许**用「节点不跑 chipyard」绕过。

## 验收

- ics150/160 `arch-hart-001` 槽数 == 主控（逐槽 md5 一致）；
- 3 seed ratio ≤2.0，最长单例 ≤120 s；`timeouts=0`；
- `run.sh` 证据；`check-dirs`/`check-knowledge-refs` rc=0；不改 `components/**`（若必须改 chipyard sim，走组件补丁并声明）。

## 约束

独立 worktree（分支 = `m20-infra-020`）；不提交 git；还原 `cp`+md5；完成区 ≤30 行、无运行期路径；新 issue `ISS-m20-340`–`349`。

## 完成区

**测试结果**：证据脚本 **51/51 PASS**（含 4 处注入→FAIL→还原自检）。3 seed 真 L3（5 台，seed = `20261201T081649Z`/`T120000Z`/`T140000Z`，stamp = `20261201T111911Z`/`T114227Z`/`T120409Z`）：ratio **1.050 / 1.057 / 1.028**，最长单例 **99.9 / 96.85 / 98.7 s**，`timeouts=0`，chipyard 无 `got 0 slots`/`rc=127`。node 表自测：两 class 各 35/35 driver 例有价、无「慢例变快」；同 seed 两次 plan 逐字相同。
**修改文件**：`tests/shared/chipyard_libs.py`(新)、`tests/arch/{hart/check_hart_rtl,hart/check_escape_rtl,pmem/check_pmem_rtl,cache/check_cache_rtl,time/check_time_rtl}.py`、`tools/testcases/lib/chipyard_engine.py`、`tools/testcases/{l3_run,sampling,measure_case_walls}.py`、`tools/infra/sync_node_artifacts.sh`、`tests/data/cost-model-cases.node.yaml`(新)、`.tao/knowledge/issues-m20.yaml`(+ISS-m20-340)、`manifests/issues-counts.lock.toml`、本任务书。
**验收结果**：`arch-hart-001` 原始签名流（124×8 B）md5 **`631e3eb74fbdf85acdf057eacc561869`** 在 tao-clab / ics150 / ics160 三者相同，driver `signature_slots` 逐槽相等，problems 同为已知 2 槽（`0x3f` vs `0x3`）；修复前节点为 `RTL 退出码 127` + 0 槽。
**新发现/坑**：① 根因 = 仿真器内嵌**构建机绝对 RPATH**（指向构建机的 chipyard conda env，运行期目录）；节点库在自身 `.conda-env` 下 ⇒ 不设 `LD_LIBRARY_PATH` 时 ld.so 退出 127、`+semiout` 为空。md5 相同的二进制 ≠ 能跑。② `check_hart_rtl`/`check_escape_rtl` 未 `resolve(--work-dir)`，相对路径使 `+loadmem` 再拼一层、秒退 rc=1（串行标定曾把 hart 测成 2–7 s）。③ 运行期控制器 qemu 被并行会话装了两次（见 ISS-m20-340），3 seed 前已用 md5 对齐 4 台 ics 并做 4 例功能冒烟；节点文件与标定完后已 `cp` 还原到 HEAD（dirty=0）。
**遗留问题**：无本任务缺口（`arch-power-001/002` chipyard 仍 120 s 截断属既有 `ISS-m20-303`，三次 seed 未抽中）。`make -k check` 非全绿，红项均非本任务：`check-patch-tree`（qemu/chipyard 源树被并行会话构建，本任务未改 `components/**`）、`check-milestones-fresh`（M19 台账 `m19-chipyard-015` 行）、`check-run-artifacts`（`m20-spec-005` 的 2 个 md5 文件）、`check-temp-dirs`（`m20-infra-019` 的 `/tmp` 目录）；本任务自身 `check-dirs`/`check-knowledge-refs`/`check_issues.py` rc=0。另：ics150 有 1 个 `m20-infra-019` 遗留 orphan 仿真器（PGID 3319407，非本任务进程组，按纪律未按名清理）。
**非阻断 finding（reviewer Accepted 时登记）**：F1 `ISS-m20-340` 已补 `ISS-373` 交叉引用（互补不重复，见 issues 册）。F2 `sync_node_artifacts.sh` 的 ldd 步 `|| true` 会吞 ssh 失败——同轮前置 md5 verify 对同一 transport 先 FAIL，故不构成假绿，留待后续需要时收紧。F3 `tools/chipyard/cfx/check_m20cfx.py` 同缺 `LD_LIBRARY_PATH`，但全仓无门控引用、不在 L1/L2/L3 路径，暂不影响；若未来接入门控须同步补 env。

### 审阅记录 → 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
| --- | --- | --- | --- |
| 节点 0 槽要让所有 RTL 驱动都生效，不能只修 hart | ✅已修 | 新增 `chipyard_libs.py`（两种 env 布局、只导存在目录），5 个直启驱动的 sim 调用统一 `env=chipyard_libs.env(_REPO)`，`chipyard_engine.default_env` 委托同一实现 | ics150/160 hart-001 流 md5 == 主控；`arch-hart-002` ics 独立复跑 92.9 s / 38 槽 PASS；evidence §1/§2 |
| 相对 `--work-dir` 会让 ELF 路径再拼一层、秒退 rc=1 | ✅已修 | `check_hart_rtl`/`check_escape_rtl` 对 work-dir `.resolve()`（pmem/cache/time 已有） | 修复前标定 hart 2–7 s，修复后 83.2 s / 108.3 s |
| 「按 host class 选表」必须真正影响定价与超时，不能只换文件 | ✅已修 | `sampling.load_case_costs_by_class`（schema2/legacy 兼容）；`l3_run.host_class()`、`_place/assign_*` 逐 host 定价（全局排序取最坏 class）、`build_jobs` 按 host class 算单例硬超时、`meta.case_costs` 记录 classes/missing | 自测 32/32（含 host-class 定价两例）；plan `host classes=['local64','ssh40']`；evidence §3/§4 |
| 同 seed 仍可复现 | ✅已核 | 分配只依赖 seed + 两表 + host 表 | 两次 `--plan-only --seed EVID` 逐行 diff 为空 |
| md5 相同 ≠ 节点能跑：同步脚本须有运行时判据 | ✅已修 | `sync_node_artifacts.sh` 末尾对 Tiny/Vast 仿真器用节点 env 的 `LD_LIBRARY_PATH` 跑 `ldd`，仍有 `not found` ⇒ FAIL | ics160 实跑输出 `runtime libs OK`（Tiny/Vast 两行） |
| 并发会话改写共享安装根导致跨机 qemu 漂移 | ⏸登记 | 新 issue `ISS-m20-340`（安装与批次互斥 + preflight 校验节点 md5） | 控制器 qemu 序号 34ce3010→53ee49ac→28cd90eb；已对齐 ics 并冒烟 |

自审判决：全部 finding ✅已修或已登记；node 表与 3 seed 实测均达标，状态 `待验收`。

### 审阅记录 → 第 1 轮 reviewer 验收（2026-12-01 20:35–20:57）

**判决：Accepted**（下列每项均为 reviewer 亲自执行的命令/输出，非采信完成区）

| 核项 | 手段 | 实测结果 |
| --- | --- | --- |
| ① 0 槽根因 | ics150 `readelf -d` / `ldd` / 直接启动仿真器 | sim md5 `3e80e4b5…` 与主控相同；**RPATH = 主控仓库根下的 chipyard conda env 绝对路径**（`/mnt/tao/DADAO-v5/` + 运行期 `riscv-tools/lib`、`lib`，即构建机路径）；无 LD_LIBRARY_PATH ⇒ `libriscv.so`/`libdramsim.so => not found`，直接启动 `rc=127` + `error while loading shared libraries`；补节点 `.conda-env` libdir 后两库+`libatomic` 全解析；ics150 留存的修复前 run.log 首行 `RTL 退出码 127` ⇒ 根因成立，非其它原因 |
| ② 修复实现 | 读 `chipyard_libs.py`/5 驱动/`chipyard_engine`/`sync_node_artifacts.sh` | 两种布局并列、**只导存在目录**、继承 LD_LIBRARY_PATH 追加在末；驱动 wired **6/6**；`ldd` 判据位于非 dry 分支（同轮前置 md5 verify 兜底 ssh 断链）；`measure_case_walls --from-json --out` 仍产 schema1，向后兼容 |
| ③ 逐槽一致 | **自己在 tao-clab / ics150 / ics160 各跑一次** `arch-hart-001`（节点先 `cp`+md5 注入修复，跑完还原） | 三处 md5 均 **`631e3eb74fbdf85acdf057eacc561869`**、992 B = 124 槽、`got 0 slots` = 0、`[FAIL]` = 2（已知 `0x3f` vs `0x3`）；耗时 81.1 / 108.5 / 108.4 s |
| ④ 节点成本表 | `--class-json` 从原始 JSON **重新生成并 diff**；逐值比对 | 再生成**逐字节相同**（`737626b9…`）；两 class 各 qemu45+gem535+chipyard35 = 110 值 **0 差异**；`jobs: 1` 串行入档；两 class 均 35/35 driver 覆盖、无「慢例变快」 |
| ⑤ host class 选表 | 单元注入（合成表） | `host_class = transport+cores`；同 case local64=30 s / ssh40=10 s ⇒ 落点取便宜侧；**硬超时读落地 host 的 class 列**（30→90，对照默认列 10→60，证明非恒定值）；全局排序取最坏 class（LPT 优先级口径，合理） |
| ⑥ 同 seed 复现 | `--plan-only --seed REVIEW` ×2 后 diff | 逐行相同；ratio=1.00；`host classes=['local64','ssh40']`、`MISSING=[]`（无回退） |
| ⑦ 3 seed 真 L3 | 从 meta **与原始 `results.jsonl` 独立重算** | seed 三者正确；ratio **1.0504 / 1.0574 / 1.0275**（与 meta 逐位相符）；longest 99.9 / 96.8 / 98.7 s；`timeouts=0` 现场统计；**60 个成员日志 0 处** `got 0 slots`/`退出码 127`；5 台各跑 chipyard-vast；manifest 20 行 = 全量 L3（含 monolithic）；`case_costs.source = 节点表` |
| ⑧ 证据脚本 | 重跑 + **独立注入** | `run.sh` rc=0 **51/51**；把 rounds/A 的 `meta.json` ratio 改成 9.9 ⇒ rc=1 且恰 `round A ratio` FAIL ⇒ `cp`+md5 还原（`84db2704…`）⇒ rc=0 51/51；主工作树守卫按同一逻辑推演判 `ROOT==MAIN` ⇒ rc=2 拒跑；脚本无 `tee` 吞码 |
| ⑨ 门控与范围 | `make check-dirs` / `check-knowledge-refs` / `check_issues.py` / `check-arch-self-test` / `run_arch --self-test` / `l3_run --self-test` | 全 rc=0（self-test 32/32、PASS）；`components|spec|contracts` 改动 **0**；实际改动 **15 文件**与完成区声明**逐项相符** |
| ⑩ ISS-m20-340 | 查台账 + 现场 md5 | **属实**：控制器 `28cd90eb`，server207/208/zzx 仍 `34ce3010`；中间值 `53ee49ac` 见 `.work/log/*`；round-A writer-guard 行记 `28cd90eb`。**`ISS-m20-070` 不存在**（仅是 m20-testcases-035 的预留号段）；近亲为已关的 **ISS-373**（单机安装根互撞，已由 writer_guard/private_install 收口）⇒ 340 讲「跨机漂移 + L3 meta 不记节点 md5」，互补不重复，**应立** |

findings（均不阻断）：F1（文档级）ISS-m20-340 未交叉引用 ISS-373，易被读作重复 ⇒ 收尾补一行「同族 ISS-373（已关，单机面）；本条=跨机面 + meta 审计」。F2 `sync_node_artifacts.sh` 的 ldd 步 `|| true` 会吞 ssh 失败（同轮 md5 verify 先 FAIL，不构成假绿）。F3（范围外）`tools/chipyard/cfx/check_m20cfx.py` 同样直启仿真器且未设 LD_LIBRARY_PATH，但全仓无门控引用，暂不影响 L1/L2/L3。`make -k check` 余 4 项红，归属已核为他会话（qemu/chipyard 源树 18:26 构建、M19 台账 `m19-chipyard-015` 行、`m20-spec-005` 文件、`m20-infra-019` 的 `/tmp`），非本任务引入。

节点状态：ics150/160 为本轮复现临时注入，已 `cp`+md5 还原（`dirty=0`、hart `34be9c96…` == HEAD、`chipyard_libs.py` 已删）；ics170/180 全程未动；reviewer 未提交 git。

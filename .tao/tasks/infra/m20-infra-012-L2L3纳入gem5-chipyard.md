# m20-infra-012: L2/L3 纳入 gem5 + chipyard（实测先行 → 4 路轮转 → 分布式 L3 扇出）

**模块**：infra
**项目里程碑**：M20
**依赖**：`m20-infra-013`（节点就绪与二进制等价性验证——L3 扇出的硬前置）。
**可并行分片**：否（Makefile + `l3_run.py` + `Process-07` 单一写者；实测→设计→实现→扇出强串行）
**预估**：5–7 天
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**执行环境**：本地主控机（实测/门控/调度/聚合在本地；L3 全量扇出到 7 节点）

## 背景

用户 2026-11-30 裁定：L2/L3 必须包含 gem5 + chipyard（QEMU-only 是遗留 issues 重要根源）；L2 ≤5 min（48 并发）；平台/模式/CPU 多轴且可随机轮转；L3 并集 + 全平台，且**在主控机 30 min 内拿到结果、扇出到节点**。

机器（已实测，直接采用）：**8 台 = 主控机 `tao-clab` + 7 节点**（server207/208 各 64、ics150–180 各 40、zzx-NF5280 16；loadavg <1、可用内存 61–123 G）；并发权重 = 核×3/4（64→48、40→30、16→12）⇒ **总容量 276 slots（含主控机 48）**。

现状：L2 = `check-modules` 仅 QEMU（inst-asm/idl 两方/arch-smoke/unit/tset-smoke×3/linux-k0/1/2/5/6，646 s≈10.8 min@62 并发）；L3 = `check-full`（`check-arch` 空壳 + `check-unit-full` + `test-m6`，6 min，无 gem5/chipyard）。gem5 SE 相对 qemu ≈66–140×；chipyard 单例分钟级；gem5 `--cpu-type {atomic,timing}`、chipyard Tiny/Vast 两 config。

**`check-arch` 空壳成因**：现码 `_locked-check-arch: check-arch-smoke` + 一行 `echo PASS`，不做额外工作；缘由 = 用户 2026-11-22 裁定「L3 与 smoke 同一代表集」。但 `tests/arch.yaml` 现 45 例（smoke 10/full 35），smoke 只跑 `--level smoke`（10 例 + 25-service 探针 + ptw/tlb 20 载体），未覆盖全部。

## 目标

1. **节点就绪（第一步/硬前置）**：7 节点（现停在旧 commit `913ec827`、chipyard 仅 Tiny 旧构建无 Vast、zzx-NF5280 连 Tiny 都没有、ics* 无外网）`sync-node-repo` 到 master + `install-host`；**同步到 master 是硬前置**，节点落后/不可达 ⇒ rc≠0。**二进制等价性验证（先验证后使用，AGENTS.md §3）**：主控机 chipyard `WumingTinyConfig`/`WumingVastConfig`（约 11.6/12.9 MB）与 `gem5.opt`/qemu 按 md5 拷到各节点（节点无 JDK 不重建）；判据 = ① `md5sum` 与主控机一致；② 节点跑 1 例 chipyard Tiny + 1 例 Vast + 1 例 gem5-SE 最小冒烟，与主控机同例**逐字节/逐行一致**；③ 全过才复用，任一不过 ⇒ 该节点重建或重同步后重测，不得假定可用。定期同步，不等到用时才同步。
2. **实测先行**：对 8 轴（qemu-user、qemu-system、gem5-SE{atomic,timing}、gem5-FS{atomic,timing}、chipyard{Tiny,Vast}）各抽 3–5 例测单例墙钟，corpus 覆盖 inst（1 册）/arch（1–2 例）/lit（1–2 条）/linux（1 个 K 门控）；产出单例成本表并按 4 路（qemu + gem5-SE + gem5-FS + chipyard）给每路配额。
3. **抽样框架**：seed 落盘、抽中 id 全打印、给定 seed 可复现；超长例排除名单由实测派生（写明阈值+依据），禁手写豁免。
4. **L2**：4 路全上（qemu + gem5-SE + gem5-FS + chipyard，用例按 seed 抽）；预算不够优先压每路条数、不减路数；gem5 `atomic/timing`、chipyard Tiny/Vast 是路内轮转轴；总量 ≤5 min（48 并发），跑完自报墙钟，超 5 min rc≠0。
5. **L3**：并集 + 全平台（L2 全部 + `check-lit-full` + `test-m6` + gem5 SE/FS、chipyard 全量或最大可行集 + arch `--level all` 45 例实测入预算）；**≤30 min 墙钟（8 机 276 slots 扇出）**，超出划归夜跑并写明理由；`check-arch` 改真全量（或 L3 直跑 `run_arch --level all`），不留 echo-only 壳。
6. **负载均衡**：加权 LPT（成员/用例按实测耗时从大到小派给当前负载率最低节点，权重 = 3/4 核数）；支持用例级分片（不能只按成员分片）；报告打印每台实际例数与墙钟，证明「最慢/最快 ≤ 20%」否则 FAIL；节点失联/缺产物 ⇒ rc≠0（fail-closed，不许静默少跑）。
7. **口径**：L3 只在合并后 master 上跑（同步后的 commit，不验未提交工作树）；主控机负责分片/派发/收集/聚合报告（`.dadao/tests/l3/<UTC>/`，兼容 `check-l3-report` 三件套）+ 失败归因；节点不写主控机仓库，日志/产物走节点仓库内 + 运行期证据目录（禁 /tmp）。
8. **覆盖账本**：报告回答「本轮跑了哪些平台/模式/CPU、各多少例、排除了什么及理由」。
9. **文档**：`Process-07` §1/§2 改写（L2/L3 定义、触发点、5 min 护栏、30 min 扇出口径）。

## 步骤

- **S0 节点就绪**：7 节点 sync-node-repo 到 master（硬前置）+ install-host + 二进制 md5 同步 + 等价性冒烟（Tiny/Vast/gem5-SE 各 1 例逐字节一致）；任一不过 ⇒ 重建/重同步后重测。定期同步（AGENTS.md §3）。
- **S1 实测**：测量驱动按轴抽 3–5 例跑单例墙钟，落单例成本表 + 4 路配额表；超长例进排除名单（阈值+依据入账本）。
- **S2 设计**：据成本表定 L2 四路轮转配额（≤5 min）、L3 成员（并集 + 全平台 + arch all，≤30 min 分布式）、加权 LPT 分片规则、seed 规则、排除名单机制。
- **S3 实现**：改 Makefile（`_locked-check-modules`/`_locked-check-full`/`check-arch`）、`l3_run.py`（分布式分片/派发/聚合 + `DEFAULT_MEMBERS`）、抽样/轮转脚本、覆盖账本；改 `Process-07` §1/§2。
- **S4 验收**：见下。

## 验收标准（逐条贴真实 rc）

1. L2 实测墙钟 ≤300 s（48 并发）且自报；注入配额调超 ⇒ rc≠0（5 min 护栏可达 FAIL）。
2. seed 复现：同 seed 两次跑抽中 id 一致（全打印）；换 seed 变化。
3. L3 扇出墙钟 ≤30 min 且聚合报告落 `.dadao/tests/l3/<UTC>/`（`check-l3-report` 过）；超出部分已划归夜跑并写明理由。
4. 负载均衡：报告打印每台例数 + 墙钟，最慢/最快 ≤20%；注入「去掉用例级分片」或「少跑一节点」⇒ FAIL（rc≠0）。
5. 节点就绪：7 节点 md5 全对齐 + 逐节点 Tiny/Vast/gem5-SE 冒烟与主控机同例逐字节一致（贴 md5sum + 三例冒烟 diff）；验证失败给「须重建二进制清单 + 单台耗时」实测值。
6. 覆盖账本：每轮列出「平台/模式/CPU × 例数 × 排除项+理由」，现场派生、不写死。
7. 排除名单仅由实测阈值派生（grep 无手写豁免）；`check-arch` 不再 echo-only（跑真全量 45 例）。
8. 回归：L1 `make check`、L2 `make check-modules`、L3 `make check-full` 合并态 rc=0。
9. 证据 `run.sh`（主工作树拒绝执行 rc=2）。

## 约束

独立 worktree（分支 `m20-infra-012`）；不提交；不改 spec/契约/RTL（`contracts/` 零改动）；还原 `cp`+md5；完成区 ≤30 行、无运行期路径；新 issue 号段 `ISS-m20-130`–`139`。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

（待 engineer 自审 / reviewer 验收后追加）

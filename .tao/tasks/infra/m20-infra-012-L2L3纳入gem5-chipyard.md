# m20-infra-012: L2/L3 纳入 gem5 + chipyard（实测先行 → 4 路轮转 → 分布式 L3 扇出）

**模块**：infra
**项目里程碑**：M20
**依赖**：`m20-infra-013`（节点就绪：sync + 二进制等价性验证）；无其它硬前置（gem5/chipyard 已构建；参考 `m20-infra-006`）
**可并行分片**：否（Makefile + `l3_run.py` + `Process-07` 单一写者；实测→设计→实现→扇出强串行）
**预估**：4–6 天
**档位**：大改（复核 ≤60 min）
**状态**：待开始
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
7. **负载均衡**：加权 LPT（成员/用例按实测耗时从大到小派给当前负载率最低节点，权重 = 3/4 核数）；支持用例级分片（不能只按成员分片）；报告打印每台实际例数与墙钟，证明「最慢/最快 ≤ 20%」否则 FAIL；节点失联/缺产物 ⇒ rc≠0（fail-closed，不许静默少跑）。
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
3. L3 覆盖口径：覆盖矩阵每格数字与现场枚举对账（多/少都算错）；「不适用」格须有理由与依据（spec/驱动能力），不许写「太慢」；QEMU（user/system）inst 509 + arch 45 **全量**，gem5/chipyard 每型号 **seed 抽样**（缺省 inst 20 / arch 8、不得为 0），抽中 id 全打印（贴逐格实际例数）。
4. L3 扇出墙钟 ≤30 min（目标，非裁剪依据）且聚合报告落 `.dadao/tests/l3/<UTC>/`（`check-l3-report` 过）；超出部分已加并发/节点/分片或划归夜跑并写明理由，未删覆盖。
5. 负载均衡：报告打印每台例数 + 墙钟，最慢/最快 ≤20%；注入「去掉用例级分片」或「少跑一节点」⇒ FAIL（rc≠0）。
6. 排除名单仅由实测阈值派生（grep 无手写豁免）；`check-arch` 不再 echo-only（跑真全量 45 例）。
7. 回归：L1 `make check`、L2 `make check-modules`、L3 `make check-full` 合并态 rc=0。
8. 证据 `run.sh`（主工作树拒绝执行 rc=2）。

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

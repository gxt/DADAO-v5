# m20-integ-015: cfx_pmem 条件寄存器（cg12/13/14 仅 exist 置位可访问，未置位 ⇒ CFXREG）

**模块**：integ
**项目里程碑**：M20
**依赖**：`m20-spec-015`（pmem_exist 位图与条件寄存器 spec 正文，已定稿/待验收；本任务只改三引擎实现面，不改 spec）
**可并行分片**：否（qemu/gem5/chipyard 三引擎同改一处语义、共用同一期望值，且 `tests/arch/pmem` 探针为共享资产，须串行收口）
**预估**：3–4 h
**档位**：中改（复核 ≤40 min；三引擎同语义 + 私有树构建 + 跨引擎探针一致性）
**状态**：待验收
**执行环境**：本地（组件补丁在私有树 apply/导出/构建，共享树只读；多平台冒烟按需派节点）

## 背景（用户 2026-12-04 裁定 + `m20-spec-015` 已定稿，来源 `.tao/knowledge/discussing.md` N10）

`cfx_pmem` 的 PM 区域存在性与 `cg12/13/14` 访问规则已定稿：

1. `cfx_pmem_exist`（`cg8 rc0`，RO，64 位）是**位图**：bit i = 第 i 个 PM 区域存在，上电由硬件设置；
2. `cg12/13/14`（`pmem_start/size/attr`）**只对 exist 置位的 rc 可访问**；访问不存在（exist=0）区域 ⇒ **CFXREG**；
3. 删除「最多支持 64 个不连续 PM 区域」表述。

`m20-spec-015` 已把 spec 正文（`DADAO-12 §4.8`、`DADAO-22 §8`）+ 派生别名表落地。本任务把**三引擎实现面**同步到该口径。

**关键现实（用户明确）**：测试机 `exist=~0`（64 区域全存在），因此 CFXREG 分支在现有测试上**不可达**。用户明确**不构造稀疏 exist 的特殊测试用例**；须如实记录为「已知未覆盖」，**不得假称已验证**（不得声称 CFXREG 分支已被端到端验证）。

## 范围

① **qemu**（`target/dadao/helper.c` 的 `dadao_pmem_reg_read()` / `dadao_pmem_reg_write()`，约 L2619/L2643；另有非 cfx 构建 stub 约 L2823/L2830，保持 CFXREG 不变）：
   - 现状：`pmem_exist` 读侧内联回 `~0ULL`（`DADAO_PMEM_REGIONS==64` 时），无独立 `env->pmem_exist` 字段；`cg12/13/14 rc0..63` 无条件读/写 `env->pmem_start/size/attr[rc]`，仅 `rc >= DADAO_PMEM_REGIONS` 或写 `cg8` 返回 false（CFXREG）。
   - 改：对 `cg12/13/14` 增加 exist 位判断——`!(pmem_exist & (1ULL << rc))` ⇒ 返回 false（走既有 CFXREG 路径，异常目标按 `inner_run_mode` 落当前运行模式 monitor，与既有 10 处口径一致）。`pmem_exist` 落地为可判位图（新增 `env->pmem_exist` 复位 `~0`，或等价派生掩码）；`cg8 rc0` 读仍回 `~0`、写仍 CFXREG 不变。

② **gem5**（`src/arch/dadao/node_cfx.cc` 寄存器分发，约 L754–780）：
   - 现状：`s.pmemExist = ~0ULL`（字段已存在）；`cg8 rc0` 已 `write ? nullptr : &s.pmemExist`（RO）；`cg12 → rc<64 ? &s.pmemStart[rc] : nullptr`、`cg13 → &s.pmemSize[rc]`、`cg14 → &s.pmemAttr[rc]`（均无 exist 判断）。
   - 改：`cg12/13/14` 加 `!(s.pmemExist & (1ULL << rc))` ⇒ `nullptr`（CFXREG）；`cg8 rc0` RO 不变。

③ **chipyard RTL**（`GewuFile.scala` 的 `pmemRows` 构造约 L1334 与 `pmemRdata` 约 L1658）：
   - 现状：`isStart = isCfx && cg===12`、`isPmSize = cg===13`、`isAttr = cg===14`（无条件）；`pmem_exist` 读侧硬编码 `Fill(gp.dataBits, 1.U(1.W))`；`pmemRdata` 无条件读 `regs.start/size/attr(io.addr.rc)`。`anyRead`/`anyWrite` 由这些 row 派生，未命中 row 自然 fall through ⇒ CFXREG。
   - 改：按 `pmem_exist` 掩码 gate `isStart/isPmSize/isAttr`（读/写两路随之 fall through ⇒ CFXREG）；`pmem_exist` 掩码落地为 `UInt(64.W)`（测试机恒 all-ones；可 `params` 注入或常量，不得只留 `Fill(...,1)` 而缺真实位图参与解码）。

④ **现有 pmem 探针**（`tests/arch/pmem/pmem.S` + `check_pmem*.py`，`exist=~0`）**保持通过**，**不改期望**（`expected.yaml` / `check_pmem{,_dma,_rtl}.py` 的断言不动）。

⑤ **完成区必须写明**：「CFXREG 分支在测试机不可达（exist=~0），无专门用例」——作为已知未覆盖如实记录，不得假称已验证。

## 验收

1. **三引擎各自现有 pmem 用例 rc=0**：qemu-system、qemu-user、gem5 SE、chipyard RTL 至少覆盖实现面（`tests/arch/pmem` 探针在可达路径上全部通过，期望不变）。
2. **门控 rc=0**：`check-patch-tree`（私有树 **0 problem**）、`check-arch-smoke`、`check-qemu-forms`（贴真实输出 + 退出码）。
3. **注入反例（负向对照，不构造稀疏 exist 用例）**：去掉 exist 判断后，现有 pmem 用例结果**不得改变**（因为测试机 exist=~0，判断恒真，去掉它行为不变）——这证明该分支在测试机上确为不可达，作为「未覆盖」的实证。
4. **证明「分支存在且正确」靠两层**：
   - **代码 review**：三引擎各自出现 exist 位判断（`!(pmem_exist & (1ULL << rc))` / `s.pmemExist` / `pmem_exist(io.addr.rc)` mask），且未置位 ⇒ CFXREG 的静态断言（`grep` 定位到三处判据 + 上下文核对）；
   - **单元级断言**：在私有树内以**非 ~0 掩码**直接调用内部读/写函数（qemu `dadao_pmem_reg_read/write`、gem5 寄存器分发、chipyard row decode），断言「exist=0 的 rc 返回 false / nullptr / 不命中 row（即 CFXREG 分支可达）」。此为证明 CFXREG 分支可达的**唯一**端到端缺失下的替代证据。
5. **证据 = 运行期证据目录内固定名 `run.sh`**：包含三引擎 pmem 用例 rc=0、门控 rc=0、注入→结果不变→`cp`+md5 还原→回绿、单元级 CFXREG 分支可达断言；日志命名 `<TASK-ID>-<purpose>.log`。

## 约束

- **跨组件（qemu/gem5/chipyard 三引擎）**：改 `components/**` 补丁在私有树 apply/导出/构建（`tools/infra/private_source.sh`），共享树只读；每个引擎改动导出补丁后 `check-patch-tree` 该组件段 0 problem。
- **独立 worktree（分支 `m20-integ-015`）、不提交 git**（由 architect 收尾显式 staging 提交）；还原一律 `cp`+md5（还原后重建，禁假绿）；禁 `git checkout/restore/stash`、禁 `pkill -f`。
- **不改 spec**（spec-015 已改）；**不改版本号**；**不构造稀疏 exist 特殊测试用例**（用户明确）。
- 完成区 ≤30 行、审阅记录每轮 ≤40 行；任务书无运行期路径；证据脚本固定「运行期证据目录内的 `run.sh`」。
- 术语红线：`pmem_exist` 用「位图」；`bank` 仍指寄存器组（禁「银行」）。

## 说明（边界）

1. **「已知未覆盖」是定稿结论，不是缺口遗留**：CFXREG 分支端到端不可达由测试机几何（exist=~0）决定，用户明确不为此造稀疏 exist 用例；验收以「代码 review + 单元级断言」证明分支存在且语义正确，任务书完成区如实记录「无专门用例」。
2. **qemu 现状无独立 `env->pmem_exist` 字段**：读侧内联 `~0ULL`，故加 exist 判断需先落地位图（新增字段或派生掩码）；实现不得用「读回 `~0` 即恒真」偷懒跳过判断（那样 `grep` 找不到判据，验收第 4 项不成立）。
3. **chipyard `pmem_exist` 现状硬编码 `Fill(...,1)`**：须落地为参与 `pmemRows` 解码的真实 `UInt(64.W)` 位图（哪怕测试机注入恒 all-ones），使 `isStart/isPmSize/isAttr` 的解码路径真正含 exist 掩码。
4. **qemu-user / gem5 SE / chipyard RTL 的「覆盖实现面」**：只要求各自现有 pmem 用例 rc=0 且实现面（cfx 寄存器读路径 / node_cfx 分发 / GewuFile row decode）确实经过改动；不要求稀疏 exist 端到端行为（不可达）。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` 全绿（rc=0，同目录 `m20-integ-015-run.EXIT=0`）。三引擎 pmem 既有用例 `arch-pmem-001/002/003` 的 hmon/smon/umon 共 9 组（qemu-system / gem5 FS / chipyard Vast RTL）全部 rc=0、期望未改；负向对照（去掉 exist 判据、exist=~0）9 组仍 rc=0，且 baseline vs 去判据的 signature.bin 逐字节相同。
**修改文件**：`components/qemu/patches/target/dadao/{cpu.c,cpu.h,helper.c}.patch`、`components/gem5/patches/src/arch/dadao/node_cfx.cc.patch`、`components/chipyard/patches/generators/dadao-gewu/src/main/scala/gewu/GewuFile.scala.patch`；本任务书（状态/完成区）。运行期证据（不入库）：证据目录内 `run.sh`、`logs/`、`inj/`。
**验收结果**：① 单元级 CFXREG 分支可达（稀疏 exist=0x5 注入）：qemu/gem5/chipyard 探针均 rc=0（cg12 rc1 读、cg13/cg14 rc1 写 ⇒ CFXREG，cause=1<<2）；同一探针在 exist=~0 的正式构建上 rc=1（无故障），证明断言非恒真。② `check-patch-tree`（对私有源树运行）rc=0：`12 patch set(s), 483 patches OK`、三组件 0 problem；`check-qemu-forms` rc=0（PASS）；`check-arch-smoke QEMU_BIN=<私有qemu>` rc=0（36/36）。③ 静态判据：qemu `!(env->pmem_exist & (1ULL << rc))` ×2、gem5 `s.pmemExist & (1ULL << rc)` ×3、chipyard `isStart/isPmSize/isAttr && exist` ×3。
**新发现/坑**：① 判据 ⑥/⑨ 必须对**私有源树**跑（`DADAO_SOURCE_ROOT`），对共享树跑会因未合并而红；② 运行期 canonical Vast 固件在 12:06 被并发任务重建为窗口 md5 `726eedad…`，而 chipyard 私有树签入 hex（`8663921a…`，`make build-bootrom` 现产 `08148fa8…`）已滞后 ⇒ RTL guard 红；证据脚本在 `build_chipyard` 内用 canonical hex 做**构建期 cp+md5 同步并在构建后还原**（不改补丁、不提交），guard 终态 `ok=True`。③ 既有 pmem 用例全部 `platforms: system`：qemu-user 的 cfx_pmem 是 `CONFIG_USER_ONLY` 固定 CFXREG stub（未改）、gem5 SE 无 cfx_pmem 承载，故二者无 pmem 用例可跑，仅构建 rc=0；`pmem.S`/`check_pmem.py` 未改且可编译，其运行期为已知长仿真、不进索引（m18-chipyard-003 口径）。
**遗留问题**：
1. **CFXREG 分支在测试机不可达（exist=~0），无专门用例** —— 用户明确不造稀疏 exist 用例，按定稿口径以「代码 review + 单元级注入断言」替代，属已知未覆盖非缺口；qemu-user / gem5 SE 无 pmem 承载（见上）。
2. **F-a（reviewer）**：`run.sh` 的 `build_chipyard` 只同步 canonical 的 `.hex`、不同步 elaboration 实用的 `.img`，canonical 固件被并发重建时基线 chipyard 用例会撞 guard（本轮实测一次）。
3. **F-b（reviewer）**：`inject_nogate_* && build_*` 注入失败会静默跳过，负向对照可能空转；建议补「判据确已消失」断言。
4. **F-c（reviewer）**：dense 探针日志被后续 sparse 同名覆盖，dense 方向只留 stdout。

**复核**：第 1 轮 Accepted（2026-12-04；72/0、注入删 exist 判据 ⇒ 3 FAIL/还原绿、exist=~0 现有 9 组不回归）。

## 审阅记录

### 第 1 轮 engineer 自审（自主逐行）

**审查范围**：5 个补丁 + 证据脚本。逐行核对三引擎判据位置/位宽/复位值与 spec-015 口径；确认 qemu 读写路径均在 `rc<64` 后取位、gem5 三 case 均带 `rc<64 && bit`、chipyard 行解码与 `pmemRdata` 均引用真实 64 位位图；确认未改函数签名、未引入依赖、未动 spec/测试期望。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 证据脚本 `backup()` 在 `set -u` 下 `local f=$1 tag=$2 b=...$tag...` 先展开后赋值，首跑 `tag: unbound variable` | ✅已修 | 拆成 3 条 `local` 赋值 | 重跑 `run.sh` rc=0 |
| F2 chipyard 私有树签入 bootrom hex 与 canonical 漂移，guard 令 RTL 用例 SKIP | ✅已修（环境同步） | `build_chipyard` 构建前 cp canonical hex、构建后 cp 还原 + md5 对账（不改补丁/不提交） | guard `ok=True`、chipyard 9 组 rc=0 |
| F3 chipyard 稀疏注入需改 `WumingParams`（补丁外临时改） | ⏸不修 | 仅证据期注入、`cp`+md5 还原；正式补丁只加 `GewuPmemParams.exist` 默认参数 | 私有树 `git status` 0 项、probe rc=0 |
| F4 qemu-user / gem5 SE 无 pmem 用例 | ❌不修（口径） | 既有 arch 用例 `platforms: system`；user stub 固定 CFXREG 未改 | 构建 rc=0、代码 review |
| F5 chipyard `exist` 用 `RegInit` 且无写口，综合后会常量化 | ❌不修 | spec 为「上电由硬件设置」RO 位图；常量化不改变解码语义 | 稀疏注入重建后 probe rc=0 可区分 |

### 第 1 轮 reviewer 验收

**重跑记录**（均在仓库根执行；证据＝运行期证据目录内的 `run.sh`，输出重定向到审查期日志）
1. **反例注入 → 报 FAIL**：私有源树 `qemu/target/dadao/helper.c` 删两处 exist 判据（`cp` 备份 md5 `0b9830300fea48c59d0f5e9b4625ec1f` → 注入后 `ede0da9915f032014f77843d8c29af15`）后重跑同一脚本 → `m20-integ-015 evidence: FAIL`、退出码 **1**、`[PASS]` 68 / `[FAIL]` 3，真实 FAIL 三条：`qemu-exist-gate grep count=0 (<2)`、`probe-qemu-sparse rc=1 (CFXREG not taken)`、`gate-check-patch-tree rc=1`。⇒ 静态判据、单元探针、补丁一致性三类断言均有可达 FAIL，非恒真、非两支同结果。
2. **还原**：`cp` 回 + `md5sum -c` → `0b9830300fea48c59d0f5e9b4625ec1f: OK`；判据 grep 回 2；私有三源树 `git status` 各 0 项；`grep -rn "REVIEWER INJECTION"` 退出码 1（无残留）。
3. **回绿重跑**：`m20-integ-015 evidence: PASS`、退出码 **0**、`[PASS]` 72 / `[FAIL]` 0；证据目录内 `logs/EXITS` 38 项全 `=0`；chipyard guard 真实输出 `guard OK（仿真器内嵌窗口 md5 5acbbc64… == canonical 固件）`。
4. **中途一次环境红（如实记录，非交付物缺陷）**：还原后首次回绿重跑退出码 **1**，仅 `pmem-chipyard-base-{hmon,smon,umon}` rc=1，红因＝`BootROM 一致性校验失败（ISS-429）：仿真器内嵌窗口 md5 726eedad… ≠ canonical 固件 5acbbc64…`，报错原文「固件变更后未重跑 elab/Verilator」；同轮 chipyard nogate 3/3、qemu/gem5 6/6、探针 6/6、负向对照 9/9、signature 16/16、门控 3/3 全绿 ⇒ 判为并发固件漂移（完成区②同一类），按「有据重试 第 1/3」处置。
5. **门控独立重跑**：`check-patch-tree`（`DADAO_SOURCE_ROOT` 指私有源树）退出码 0、`12 patch set(s), 483 patches OK`、`problem` 命中 0；`check-qemu-forms` 退出码 0 `PASS`；`check-arch-smoke QEMU_BIN=<私有qemu>` 退出码 0 `36/36 checks passed`；`check-knowledge-refs` 退出码 0 `PASS`。
6. **ISS-left-019**：在主工作树执行 `run.sh` → 退出码 2、`run.sh: refusing to run in the main worktree`。

**约束核验**：① 三引擎语义一致——qemu `false → cfx_raise(CFXREG, inner_run_mode,…)`、gem5 `nullptr → nodeCfxRaise(CauseCfxReg, runMode,…)`、chipyard 行不命中 ⇒ `readOk/writeOk=false`（`rc` 为 `UInt(6.W)`，位选不越界），`CONFIG_USER_ONLY` stub 未改、`cg8 rc0` 三处仍 RO；② 未构造稀疏用例——`tests/` 零改动（`git status` 仅任务书＋5 补丁），`exist=0x5` 注入只存在于运行期证据目录，完成区已如实写「CFXREG 分支在测试机不可达（exist=~0），无专门用例」；③ `arch-pmem-001/002/003` × hmon/smon/umon 9 组退出码 0、`expected.yaml` 未改；④ 负向对照 9 组退出码 0、16 个 `signature.bin` 逐对 md5 相同；⑤ 改动范围＝5 补丁＋任务书（82+/39−），未动 spec/版本号/测试，`run.sh` 无 `pkill`/`git checkout|restore|stash`；⑥ 快照对账：验收前后 `git status --porcelain -uall` md5 均 `365640b9a689f2df97b749c1ded0f921`，6 项与完成区「修改文件」逐条一致。

**发现（不阻断，交 architect 收尾处置）**：F-a `run.sh` 的 `build_chipyard` 只同步 canonical 的 `.hex`、不同步 elaboration 实用的 `.img`，canonical 固件被并发重建时基线 chipyard 用例会撞 guard（本轮实测一次）；F-b `inject_nogate_* && build_*` 注入失败会静默跳过，负向对照可能空转（本轮靠 nogate 构建日志中 helper.c 重新编译佐证其真实发生）；F-c dense 探针日志被后续 sparse 同名覆盖，dense 方向只留 stdout。

**判决：Accepted** —— 验收命令块在本人重跑下全部通过（回绿轮 72/0、`logs/EXITS` 38 项全 0）、约束无违反；唯一一次红为并发固件漂移，已记录根因与第 1/3 次重试，未以重试掩盖问题。

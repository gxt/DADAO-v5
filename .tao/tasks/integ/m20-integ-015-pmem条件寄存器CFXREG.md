# m20-integ-015: cfx_pmem 条件寄存器（cg12/13/14 仅 exist 置位可访问，未置位 ⇒ CFXREG）

**模块**：integ
**项目里程碑**：M20
**依赖**：`m20-spec-015`（pmem_exist 位图与条件寄存器 spec 正文，已定稿/待验收；本任务只改三引擎实现面，不改 spec）
**可并行分片**：否（qemu/gem5/chipyard 三引擎同改一处语义、共用同一期望值，且 `tests/arch/pmem` 探针为共享资产，须串行收口）
**预估**：3–4 h
**档位**：中改（复核 ≤40 min；三引擎同语义 + 私有树构建 + 跨引擎探针一致性）
**状态**：待开始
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

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

（待填）

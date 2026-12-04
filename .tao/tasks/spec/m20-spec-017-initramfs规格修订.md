# m20-spec-017: initramfs 规格修订（PA base / 取消 32 MiB 上限 / 保留语义）

**模块**：spec
**项目里程碑**：M20
**依赖**：无（与 `m20-integ-016` 口径对齐，仅引用任务号、不改其代码/任务书；`m20-integ-016` 实现时按本 spec 修订后的口径现场取值）
**可并行分片**：否（同一 spec 册 + 同一 `contract-linux-boot.md` + 同一 `linux-boot.yaml` 三方一致性，须单写者串行）
**预估**：2–3 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地

## 用户裁定（2026-12-04；spec/ 改动须留授权原话，`docs/Process-06` §2）

> 1. initramfs **PA base = `0x400_0000`**（VA `0x0200_0400_0000`，VA = PA + 2 TiB）；在 `spec/Kaiwu` §5/§6.3 明确写 PA；
> 2. **取消 32 MiB 上限**；尺寸不作硬性语义，但如实现需要合理性上限，取 **64 MiB**；
> 3. 现有 `spec/Kaiwu §6.3` 的「initramfs 区在内核接管后须保留、不得被页分配器回收」与通用 `free_initrd_mem()` 冲突——按用户口径保留该语义（内核不得释放该区），在 spec 中写清；
> 4. **不改版本号**（内容改，版本仍现行；用户未批升号），同步 `.manifests.toml` sha 与变更记录。

> 注：裁定里「§5/§6.3」的 initramfs 装载口径实际全部位于 **§6.3**（「`Kaiwu-Vast` 内核装载与启动 ABI」：§6.3.1 内存窗口分区 / §6.3.2 INITRAMFS-BASE·LIMIT·FAIL-HOST / §6.3.3 boot info 表）；`§5` 是 semihosting，不含 initramfs。本任务按 §6.3 落点执行。

## 现状（已核，逐条溯源）

- `spec/Kaiwu-测试机运行环境.md`：
  - §6.3.1 内存窗口表 L496：`[0x0200_0400_0000, 0x0200_0600_0000)` | `32 MiB` | `initramfs 区（上限 32 MiB，VA）`
  - §6.3.2 L530 `INITRAMFS-BASE`：装入 VA `0x0200_0400_0000`（= `initramfs_base`）——**只写 VA、未写 PA**
  - §6.3.2 L531 `INITRAMFS-LIMIT`：长度 ≤ 32 MiB；实际字节数写入 boot info 的 `initramfs_size`
  - §6.3.2 L535 `FAIL-HOST`：枚举含「initramfs 超限」
  - §6.3.1 L500：启动保留区与 initramfs 区在内核接管后**须保留**，不得被页分配器回收或复用
  - §6.3.3 boot info 表 L551：`initramfs_base` 字段（`kind: va`，语义列**不得写 PA**）
- `.tao/contracts/contract-linux-boot.md`：§2 表 L38（32 MiB）、§3.2 L73–74（BASE/LIMIT）、§2 L42（保留语义）、§7 L148（上限 32 MiB）
- `contracts/linux-boot.yaml`：`memory_map.initramfs` L165–169（`end: 0x20006000000`、`use` 上限 32 MiB）、`rules.INITRAMFS-BASE` L237–239、`rules.INITRAMFS-LIMIT` L240–242
- 三方一致性由 `tests/unit/linux/check_boot_contract.py`（`make check-linux-boot-contract`）机械校验：内存分区表「大小」列由 YAML `end - start` **现场格式化**，`use`/`rule` 文本逐字（归一化）相等。

## 范围

### ① `spec/Kaiwu-测试机运行环境.md`

1. **§6.3.1 内存窗口表（initramfs 行）**：区间 `[0x0200_0400_0000, 0x0200_0600_0000)` → `[0x0200_0400_0000, 0x0200_0800_0000)`；大小 `32 MiB` → `64 MiB`；用途改为「initramfs 区（实际大小 = `initramfs_size`；合理性上限 64 MiB，VA；PA 起点 `0x400_0000`）」（建议措辞，须与 contract §2 表、yaml `use` 三处逐字一致）。
2. **§6.3.2 `INITRAMFS-BASE`**：增 PA —— 建议「装入 VA `0x0200_0400_0000`（= `initramfs_base`；PA = `0x400_0000`，VA = PA + 2 TiB）」。PA 属于地址术语允许的第三处「loader 写内存的那一刻」，不违反 §6.3 开头「PA 只出现在三处」。
3. **§6.3.2 `INITRAMFS-LIMIT`**：「长度 ≤ 32 MiB」→「尺寸不作硬性语义；实现如需合理性上限取 64 MiB」（保留「实际字节数写入 `initramfs_size`（`0` ⇒ 无 initramfs）」）。
4. **§6.3.2 `FAIL-HOST`**：枚举中「initramfs 超限」→「initramfs 超过 64 MiB 合理性上限」（fail-closed 仍适用：超合理性上限 ⇒ loader 非零退出，不得截断/改址）。
5. **§6.3.1 保留语义 bullet（L500）**：在「须保留，不得被页分配器回收或复用」后写清**内核不得释放该区**——通用 initrd 解包后的 `free_initrd_mem()` 释放**不适用**于 DADAO，内核须以 memblock 预留（或等价方式）把该区标记为保留，使页分配器不回收。
6. **§6.3.3 boot info 表 `initramfs_base` 字段**：**不改**（`kind: va`，语义列须含 VA、不得写 PA——PA base 已落在 §6.3.1 表与 §6.3.2 `INITRAMFS-BASE` 规则，不再重复进 boot info 字段）。
7. **附录 0.4.11 变更记录**：新增一条（**内容改、版本仍 0.4.11**，不升号），覆盖三条裁定；**不引用 `§`、不写「章节同步/一致」措辞**（`check-spec-changelog` 规则）。

### ② `.tao/contracts/contract-linux-boot.md`（与 ① 同步，逐字一致）

- §2 表 initramfs 行（区间/大小/用途）同步；§3.2 `INITRAMFS-BASE`（增 PA）/`INITRAMFS-LIMIT`（64 MiB 不硬性）同步；§2 保留语义 bullet 同步 free_initrd_mem 澄清；§7 冻结值 L148「上限 32 MiB（末端 `0x0200_0600_0000`）」→「合理性上限 64 MiB（末端 `0x0200_0800_0000`）」。
- 契约版本 **不改**（仍 `0.2.2`；用户未批升号）。

### ③ `contracts/linux-boot.yaml`（与 ①② 逐字一致）

- `memory_map.initramfs`：`end: 0x20006000000` → `0x20008000000`；`use` 同步（PA 起点 `0x400_0000`）；`pa_start: 0x4000000` 不变。
- `rules.INITRAMFS-BASE`/`rules.INITRAMFS-LIMIT`：`rule` 文本与 contract §3.2 逐字一致。
- `version: "0.2.0"` **不改**。

### ④ `spec/.manifests.toml`

- 重算并更新 `[files."Kaiwu-测试机运行环境.md"].sha256`（仅此一册改动）。

### ⑤ 检查「32 MiB」/「initramfs 上限」引用（同步或列不改理由）

- **须同步**（initramfs 区语义，三处同源）：spec §6.3（①）、`contract-linux-boot.md`（②）、`linux-boot.yaml`（③）。
- **不改 + 理由**：
  - `.tao/adr/adr-0051-linux-boot-abi.md`（ADR 历史决策记录，不追溯改）；
  - `.tao/archive/M14/**`（已归档历史）；
  - `.tao/tasks/integ/m20-integ-016-外部initramfs装载.md`（任务书；其「≤ 32 MiB」为旧口径，届时实现按本 spec 修订后的现场取值，本任务不改其代码/任务书）；
  - `tools/linux/make_initramfs.py`（`INITRAMFS_MAX_BYTES = 4 MiB`，K0 **内建** initramfs 生成器上限，独立于外部 initramfs 区，不改）；
  - `Makefile` L336 / `tools/linux/toolchain_matrix.json` L100 / `docs/DDLN/**`（REL26 跳转 ±32 MiB / 指令编码，非 initramfs，不改）；
  - `tests/unit/linux/check_k0.py`（`initramfs_limit` 现场读 yaml，随 64 MiB 自动调整，不改代码）；
  - `docs/Process-07` K9「initramfs ≤ 区上限」（泛化表述、现场派生，不改）。

### ⑥ 与 `m20-integ-016` 口径一致（仅引用，不改代码）

- 本任务把 spec 的 initramfs 装载口径修订为 PA `0x400_0000` + 64 MiB 合理性上限 + 内核不得释放；`m20-integ-016`（外部 initramfs 装载实现）届时按此口径执行（其「校验 ≤ 32 MiB」改为「≤ 64 MiB 合理性上限」）。本任务**只引用任务号**，不改 integ-016 任务书/代码。

## 约束

- 独立 worktree（分支 `m20-spec-017`）；不提交 git（由 architect 收尾显式 staging 提交）；还原一律 `cp`+md5 对账（禁 `git checkout`/`restore`/`stash`/`git show <c>:<f>`）；禁 `pkill -f`。
- **只动**：`spec/Kaiwu-测试机运行环境.md`、`.tao/contracts/contract-linux-boot.md`、`contracts/linux-boot.yaml`、`spec/.manifests.toml`、本任务书。
- 完成区 ≤30 行、审阅记录每轮 ≤40 行；任务书/证据无运行期路径；证据脚本固定「运行期证据目录内的 `run.sh`」。
- 术语红线：`bank` 仍指寄存器组（禁「银行」）；initramfs 区按 spec 称「initramfs 区 / `initramfs_base`」，不新造术语。

## 验收标准

1. **三方一致**：`make check-linux-boot-contract`（`tests/unit/linux/check_boot_contract.py`）rc=0，且 `--self-test` 通过。
2. **门控 rc=0（用户点名 5 项）**：`make check-spec-drift` / `check-spec-changelog` / `check-spec-numbering` / `check-manifests-guard` / `check-knowledge-refs`。
3. **门控 rc=0（契约/引用一致性，本任务动契约须补）**：`make check-contract-spec-facts` / `check-spec-refs`。
4. **`grep '32 MiB'` 收口**：spec §6.3 正文、`contract-linux-boot.md`、`linux-boot.yaml` 中 initramfs 相关「32 MiB」= 0；仓库内剩余命中逐条列出并归类（仅历史/ADR/归档/任务书/无关 REL26·4 MiB 内建上限）。
5. **旧末端地址收口**：`grep '0x0200_0600_0000'` 在 spec §6.3 正文 / contract / yaml = 0（仅历史附录/ADR/归档可留，列出）。
6. **PA base 明写**：`0x400_0000` 出现在 spec §6.3（`INITRAMFS-BASE` 规则 + 内存分区 `use`），且**不出现在** boot info 表 `initramfs_base` 字段语义列（`kind: va`）。
7. **变更记录**：附录 0.4.11 新增一条（内容改、版本仍 0.4.11），不含 `§`/「章节同步」；版本号未升（0.4.11 / 0.2.2 / 0.2.0 均不变）。
8. **manifest**：`spec/.manifests.toml` 的 Kaiwu sha256 与现场重算逐字节相等。
9. **注入反例**：把 `INITRAMFS-LIMIT` 或内存分区改回 32 MiB（`end` 改回 `0x20006000000` / 文本改回「32 MiB」）⇒ `check-linux-boot-contract` 红 → `cp`+md5 还原 → 回绿（真实输出，禁恒真/同源自比）。
10. **证据** = 运行期证据目录内固定名 `run.sh`，覆盖 1–9 各步 + 注入/还原，日志 `<TASK-ID>-<purpose>.log`。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

#### 第 1 轮 engineer 自审
（工程师自审 subagent 的意见、问题、判决及 finding 处置）

#### 第 1 轮 reviewer 验收
（审查者独立验证的重跑记录、约束核验、判决）

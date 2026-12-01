# m19-spec-005: 冻结 tohost/fromhost 与 semihosting 协议（含 MAILBOX 迁移）

**模块**：spec
**项目里程碑**：M19
**依赖**：`m19-spec-004`
**可并行分片**：否
**预估**：2–4 h
**档位**：小改
**状态**：已验证

## 背景（用户 2026-12-01 已定）

`spec-004` 冻结了放核握手（MAILBOX@`0x20`）。随后用户把 HTIF 风格的结果通道定在主 SRAM，并把 **MAILBOX 迁到 `0x100`**。需要一次 spec 更新把两者统一，并写死 semihosting-over-tohost 协议。

**最终布局（主 SRAM 偏移；Vast 在 hmon/smon/umon 各自的 SRAM，偏移相同）**

- `0x0000`：`VERSION`（8 B）
- `0x0008–0x000F`：保留（全 0）
- `0x0010–0x001F`：保留（全 0；原 tohost 候选位作废）
- `0x0020–0x002F`：**保留（全 0；MAILBOX 已迁走）**
- `0x0030`：`EXIT_BLOCK`（16 B；`+0x30` 原因码、`+0x38` 退出码）
- `0x0040–0x00FF`：保留（全 0）
- `0x0100`：**`MAILBOX`（= magic，8 B，值 `0xDADA_0000_0000_ADAD`）**
- `0x0108–0x010F`：保留（全 0）
- `0x0110`：`tohost`（8 B）
- `0x0118`：`fromhost`（8 B）
- `0x0120–0x013F`：保留（全 0）
- `0x0140–0x017F`：**参数块（8 × 64 位）**
- `0x0180–0x07FF`：保留（全 0）；其后 DUMP `0x800`、SIGNATURE `0x1000`、ENTRY `0x2000` 不变

## 目标

1. 改 `spec/Kaiwu` §1.1 表与 §6.2.1：
   - `MAILBOX` 地址 `0x0020 → 0x0100`；`VERSION@0x00` 不变；`power` 检查 `VERSION==1 && MAILBOX==magic` 的地址同步
   - 新增 `tohost@0x110`、`fromhost@0x118`、参数块 `0x140`（8×64）与各保留空洞（全 0）
2. 写死协议（沿用 fesvr 方式，**大端**）：
   - 命令字 64 位：`device = bits[63:56]`、`cmd = bits[55:48]`、`payload = bits[47:0]`
   - **`device = 0xFF`**（semihosting，先实现；其它 device 待定）；**`cmd = 0` 请求**
   - 请求：`payload = 参数块地址（SRAM 绝对地址）`；参数块 word0 = semihosting 服务号（`SYS_OPEN`…`SYS_EXIT` 等，见本册服务表），word1–7 = 参数
   - 宿主：轮询 `tohost != 0` → 执行 → 把返回值写回参数块 word0 → 清 `tohost` → 写 `fromhost`（原样回显 `device/cmd`，`payload = 1`）
   - guest：写 `tohost` 后轮询 `fromhost != 0` 判断完成
   - **退出只走 `SYS_EXIT(0x18)` / `SYS_EXIT_EXTENDED(0x20)`**（写 `EXIT_BLOCK` 后停机）；**不使用** HTIF 的 `payload&1` 带标志退出码
3. **Vast**：明确 hmon/smon/umon 三个 SRAM **各一份**同偏移布局（基址 `0x0fff_0000_0000` / `0x0bff_0000_0000` / `0x03ff_0000_0000`）。
4. 与现有 `EXIT_BLOCK`/`SIGNATURE` **并存**（测试结果仍可走 EXIT/signature；tohost 服务 semihosting/将来 fesvr）。
5. 更新 `spec/.manifests.toml` 哈希；**不升版本号**（用户未认可）。
6. 与 `contracts/machine.yaml`、`docs/` 引用核对一致；`discussing.md` N44/N45 已同步，无需改。

## 验收（逐条贴真实 rc）

1. spec 中 magic 值、地址、位段、device/cmd、退出路径、Vast 三份布局逐项可 grep 命中；`[OPEN]`/「推定」/旧 `0x0020` MAILBOX 表述已除（保留区说明除外）。
2. `check-spec-refs/numbering/changelog/purity/codeblocks`、`check-contracts-dir/pending`、`check-knowledge-refs`、`check-manifests-guard` 全 rc=0。
3. 证据 `run.sh` 含可达 FAIL（把 magic 改回旧值/把 device 改成 0 ⇒ 断言红 → `cp`+md5 还原回绿）。
4. 不改实现/RTL/工具；不升版本；不接板；不提交 git。

## 约束

独立 `git worktree`；**不提交 git**；只动 `spec/` 与本任务书；完成区不写具体 `.work/**` 路径。

## 完成区

**测试结果**：门控 11/11 rc=0（`check-spec-refs`/`numbering`/`changelog`/`purity`/`codeblocks`、`check-contracts-dir`/`pending`、`check-knowledge-refs`、`check-manifests-guard`、`check-contract-spec-facts`、`check-spec-cite-targets`）；证据脚本 rc=0（32 项基线断言 + 2 组注入反例 + 11 项门控）。
**修改文件**：`spec/Kaiwu-测试机运行环境.md`（§1.1 两表、§6.2 步骤 2、§6.2.1、新增 §6.4、0.4.7 变更记录）；`spec/.manifests.toml`（Kaiwu 册 sha256 → `74d5f7…`）；本任务书。
**验收结果**（真实输出）：
- `git status --short`：仅 `M spec/.manifests.toml`、`M spec/Kaiwu-测试机运行环境.md`（+ 本任务书）；无实现/RTL/工具改动。
- 版本号未升：册头仍 `0.4.7，2026-11-29 定稿`，无 `0.4.8`；新变更条目注明「版本仍 0.4.7」。
- 布局（Tiny 表）：`VERSION@0x0000` / `0x0008–0x002F` 保留 / `EXIT_BLOCK@0x0030` / `0x0040–0x00FF` 保留 / `MAILBOX@0x0100` / `0x0108–0x010F` 保留 / `tohost@0x0110` / `fromhost@0x0118` / `0x0120–0x013F` 保留 / 参数块 `0x0140–0x017F`（8×64 位）/ `0x0180–0x07FF` 保留；逐段求和 = 0x800。
- Vast：`umon`/`smon`/`hmon` 三个 SRAM 各一份同偏移（`0x03ff_…` / `0x0bff_…` / `0x0fff_…`），与 Tiny 并存。
- 协议：`device[63:56]`/`cmd[55:48]`/`payload[47:0]`；`device = 0xFF`、`cmd = 0`、payload = 参数块 SRAM 绝对地址；word0 = 服务号、word1–7 = 参数；宿主 tohost≠0 → 执行 → 回写 word0 → 清 `tohost` → `fromhost`（回显 device/cmd，`payload = 1`）；退出仅 `SYS_EXIT`/`SYS_EXIT_EXTENDED` 写 `EXIT_BLOCK`，不用 payload 最低位退出标志。
- 注入证据：magic 改 `…AAAD` ⇒ `magic_value`/`power_check_addr` 红；`device = 0xFF` 改 `0x00` ⇒ `device_0xFF` 红；两次均 `cp`+md5 还原一致后回绿（脚本 rc=0）。
**新发现/坑**：旧 `MAILBOX@0x0020` 同时出现在 §1.1 两表、§6.2.1 与 0.4.7 历史布局条目；只改正文会残留 grep 命中，历史布局列举需一并迁至 `0x0100`（`0x0020–0x002F` 仅作保留区说明保留）。
**遗留问题**：无（无待裁定项）。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| §6.4 曾写入「guest 读到 fromhost 后清 0」，用户口径未定义清除方 | ✅已修 | 删去清除步骤，只保留「`fromhost != 0` 即完成」 | 重跑证据脚本 rc=0 |
| 变更记录原写「由 `0x0020` 迁至」，残留旧 MAILBOX 地址表述 | ✅已修 | 改为「迁至 `0x0100`」，旧址仅作保留区说明 | `no_old_mailbox_bullet` 断言 rc=0 |
| Tiny/Vast 保留段与各区间字节数须恰好铺满 `0x800` | ✅已核 | 8+40+16+192+8+8+8+8+32+64+1664 = 2048 | 表内边界 `0x180`/`0x7FF` 相邻无洞 |

### 第 1 轮 reviewer 验收（2026-12-01，全部由 reviewer 独立重跑）

**重跑记录（命令 + 真实输出/退出码）**

1. 11 项门控逐一 `make -s <target>`（仓库根 = 任务 worktree）：`check-spec-refs`/`numbering`/`changelog`/`purity`/`codeblocks`、`check-contracts-dir`/`pending`、`check-knowledge-refs`、`check-manifests-guard`、`check-contract-spec-facts`、`check-spec-cite-targets` ⇒ 全部 **rc=0**。
2. 仓库根执行运行期证据目录内的 `run.sh` ⇒ 基线 32 项全绿；注入 A（magic → `…AAAD`，6 处）红 2 项、注入 B（`device` → `0x00`，3 处）红 1 项；两次 `cp`+md5 均还原一致后回绿；11 门控 rc=0 ⇒ `RESULT: PASS`，**exit=0**。
3. 主工作树执行同一脚本 ⇒ `run.sh: refusing to run in the main worktree (/mnt/tao/DADAO-v5)`，**exit=2**（仓库根判据生效，未改动任何文件）。
4. reviewer 独立注入（脚本未覆盖的点）`0x0110` → `0x0112`（5 处）⇒ `FAIL: tiny_table_tohost`、`FAIL: vast_table_tohost`、`基线断言失败（2 项）`，**exit=1**；`cp` 还原后 md5 `9efea35bf3d680690c862d917997a4a8` 与注入前一致，复跑 ⇒ `RESULT: PASS`，**exit=0**。
5. reviewer 独立注入 2：`1664 B` → `1665 B`（2 处）⇒ 断言层仍绿，但 `check-manifests-guard rc=2`（`sha256 不符`）⇒ 整体 **exit=1**；还原后回绿。
6. 版本/哈希：册头 `0.4.7，2026-11-29 定稿`；`grep -rnE '0\.4\.8' spec/` **rc=1（0 命中）**；`sha256sum` 实测 `74d5f7094597732ba230eb23e70e248ba8b200b23af9ae7a296e3e306f1b6af5` = `spec/.manifests.toml` 该册值。
7. `[OPEN]`/`推定`：`grep -rnF '[OPEN]' spec/`、`grep -rn '推定' spec/` 均 **rc=1（0 命中）**；旧 `MAILBOX@0x0020` 全 spec 仅 2 处，均为「原 … 改保留」的已迁移/保留表述（§6.2.1 保留区、0.4.7 变更记录）。
8. 布局独立复算：`0x0000` 起 11 段（8+40+16+192+8+8+8+8+32+64+1664）连续、无洞无重叠，合计 **0x800**；其后 DUMP `0x800`–`0xFFF`、SIGNATURE `0x1000`–`0x17FF`、保留 `0x1800`–`0x1FFF`、ENTRY `0x2000` 互不冲突；Vast 表 `0x0000`–`0xFFFF` 铺满 64 KiB。
9. 协议逐项比对 §1.1 / §6.2 步骤 2 / §6.2.1 / §6.4 与用户裁定一致：大端 `device[63:56]`/`cmd[55:48]`/`payload[47:0]`、`device = 0xFF`、`cmd = 0`、payload = 参数块 SRAM 绝对地址、word0 = 服务号 word1–7 = 参数、宿主回写 word0 → 清 `tohost` → `fromhost`（回显 device/cmd、`payload = 1`）、guest 轮询 `fromhost != 0`、退出仅 `SYS_EXIT(0x18)`/`SYS_EXIT_EXTENDED(0x20)` 写 `EXIT_BLOCK`，无 `payload&1` 带标志退出码；Vast umon/smon/hmon 三份同偏移布局（`0x03ff_…`/`0x0bff_…`/`0x0fff_…`）。
10. 变更集 `8def284c5..HEAD` = 3 文件（本任务书 / `spec/.manifests.toml` / `spec/Kaiwu-测试机运行环境.md`）；无实现/RTL/工具改动。验收前 `git status --porcelain -uall` 任务树与主树**均为空**；本轮唯一改动 = 本审阅记录段（`spec/` 两文件 md5 仍为快照值 `9efea35b…` / `e190e35f…`，`git diff HEAD -- spec/` 为空）。

**约束核验**：状态 `待验收` ✓；版本未升 ✓；不接板、不改实现 ✓；只动 `spec/` 与本任务书 ✓；完成区无运行期路径 ✓；完成区 23 行、本记录 ≤40 行 ✓。

**判决：Needs Revision（仅证据脚本；spec 正文 / 哈希 / 11 门控全部通过）**

- 失败项：运行期证据目录内 `run.sh` 的 `tiny_table_tohost` 与 `vast_table_tohost` 是**同一条命令**（`grep -qF -- '| `0x0110` | 8 B | `tohost` |'`），32 行断言只有 **31 条不同命令**；`vast_table_tohost` 没有独立可达的 FAIL 路径（两支写同一结果）。
- 实测：该 pattern 命中 **2 行**（Tiny/Vast 各一）⇒ 只破坏 Vast 表该行，两断言仍 `rc=0`；只删 Tiny 行，`tiny_table_tohost` 仍 `rc=0`；`tiny_table_fromhost` 同病（pattern 亦命中 2 行，删 Tiny 行仍 `rc=0`）。`tiny_table_mailbox`、`tiny_table_param_block` 各命中 1 行，具备独立 FAIL ✓。
- 修改建议（改运行期证据目录内的 `run.sh`，由 engineer 执行）：Tiny 侧 pattern 追加角色列（`guest → 宿主命令字（§6.4）` / `宿主 → guest 完成回显（§6.4）`）；Vast 侧改整行精确匹配 `grep -qxF -- '| `0x0110` | 8 B | `tohost` |'`；改后重跑：基线绿 →「只改 Vast 行」注入红 → `cp`+md5 还原 → 回绿，真实输出贴完成区。
- 其余验收点均已在 reviewer 自己的重跑下通过；`spec/Kaiwu-测试机运行环境.md`、`spec/.manifests.toml` 与任务书正文无需改动。

### 第 1 轮 reviewer 验收返工（2026-12-01）

- **问题**：`tiny_table_tohost`/`vast_table_tohost` 共用同一 pattern（命中 2 行），`tiny_table_fromhost` 同病；只改一行时两支断言仍 rc=0，违反可失败要求。
- **处置**：Tiny 断言改整行精确 `grep -qxF`（含角色列），Vast 断言改 `grep -qxF` 整行；补 `vast_table_fromhost` 断言；`run.sh` 增「仅改 Vast tohost 行」「仅改 Tiny fromhost 行」两组整行注入。
- **复验**：基线全绿 → 仅改 Vast tohost 行 ⇒ `vast_table_tohost` rc=1（tiny 仍 rc=0）→ md5 还原回绿；仅改 Tiny fromhost 行 ⇒ `tiny_table_fromhost` rc=1（vast 仍 rc=0）→ 还原回绿；脚本 rc=0。
- **门控**：11/11 rc=0。**spec 正文与 `.manifests.toml` 哈希未动**（sha256 仍 `74d5f7…`）。

### 第 2 轮 reviewer 验收（2026-12-02，全部由 reviewer 独立重跑）

1. 返工版 `run.sh` ⇒ 基线 **33 项全绿、FAIL 0**；4 组注入（magic / `device` / 只改 Vast tohost 行 / 只改 Tiny fromhost 行）各红后 `cp`+md5 还原回绿；11 门控 rc=0 ⇒ `RESULT: PASS`，**exit=0**。
2. 唯一性（静态核）：33 行断言 = **33 条不同命令**（无重复）；`tiny_table_tohost`/`vast_table_tohost`、`tiny_table_fromhost`/`vast_table_fromhost` 均为 `grep -qxF` 整行精确匹配（Tiny 侧含角色列），4 个 pattern 各**命中 1 行**。
3. 脚本自带注入（我的重跑输出）：只改 Vast tohost 行 ⇒ `vast_table_tohost rc=1`、`tiny_table_tohost rc=0`；只改 Tiny fromhost 行 ⇒ `tiny_table_fromhost rc=1`、其余三条 rc=0；均只红 1 项，还原后回绿。
4. reviewer 独立注入 ①（脚本未覆盖点）：改 **Tiny tohost 整行** ⇒ 仅 `tiny_table_tohost rc=1`、`vast_table_tohost rc=0`，`基线断言失败（1 项）`，**exit=1**；`cp` 还原 md5 `9efea35bf3d680690c862d917997a4a8` 一致。
5. reviewer 独立注入 ②（脚本未覆盖点）：改 **Vast fromhost 整行** ⇒ 仅 `vast_table_fromhost rc=1`、`tiny_table_fromhost rc=0`，**exit=1**；还原后复跑 ⇒ `RESULT: PASS`，**exit=0**。
6. 主工作树执行同脚本 ⇒ `run.sh: refusing to run in the main worktree (/mnt/tao/DADAO-v5)`，**exit=2**。
7. spec 未动：`md5 9efea35b…`、`sha256 74d5f7094597732ba230eb23e70e248ba8b200b23af9ae7a296e3e306f1b6af5` 与第 1 轮一致且等于 `spec/.manifests.toml`；11 项门控逐一 **rc=0**。
8. 变更集：HEAD 仍 `3807c0a1a`，工作树仅本任务书（第 1 轮记录 + 返工记录 + 本轮记录），`spec/` 与 `.manifests.toml` 零改动；主树 `git status` 空；未提交 git。

**判决：Accepted** —— 打回项（断言不可失败 / 两支写同一结果）已修并经我独立注入双向验证；其余验收点第 1 轮已逐项通过，本轮全部复验通过。

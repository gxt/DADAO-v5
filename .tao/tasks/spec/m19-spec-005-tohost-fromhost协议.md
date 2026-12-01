# m19-spec-005: 冻结 tohost/fromhost 与 semihosting 协议（含 MAILBOX 迁移）

**模块**：spec
**项目里程碑**：M19
**依赖**：`m19-spec-004`
**可并行分片**：否
**预估**：2–4 h
**档位**：小改
**状态**：待开始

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

# m20-spec-013: ABI 0.9.5（stat64 与类型口径修订）

**模块**：spec
**项目里程碑**：M20
**依赖**：用户 2026-12-03 裁定（0.9.5，不升 1.0）；`ADR-0067`（`Proposed`，待用户逐条确认后 `Accepted`）
**可并行分片**：否（单一 spec/契约版本线与类型口径，集中改、互锁组一致）
**预估**：2–4 h
**档位**：小改（复核 ≤20 min）
**状态**：已验证
**执行环境**：本地

## 背景

用户 2026-12-03 裁定发布 **0.9.5**（不升 1.0），把两类内容一次性落 spec/契约：

1. **三 ISA 一致项**（与主流 LP64 对齐）：`struct stat` 家族 64 位、`size_t` 文字口径、聚合对齐、enum 默认宽度。
2. **DADAO 限制放宽**：`__int128` 由「不支持」改「支持」。

本任务只改 spec/契约/任务书，不写实现代码；stat64 的实现落地另立 `m20-infra-026`（依赖本任务 0.9.5 语义先落）。

## 范围（逐条）

1. **`struct stat` 家族 64 位**：`nlink_t` / `blksize_t` / `blkcnt_t` / `ino_t` / `dev_t` / `off_t` 统一 64 位（三家 LP64 一致），相应结构大小/偏移口径更新。
2. **`size_t` 文字口径**：明确为 `unsigned long`（8B，LP64）；`unsigned long long` 作兼容说法保留（同为 8B）。
3. **聚合对齐**：由「至少 8 字节对齐」改为「按成员自然对齐；ABI 结构单独规定 8B」（即「聚合自然对齐」口径）。
4. **enum**：默认 4B；值域需要时（超出 32 位可表示范围）8B（即「enum 4/8B」口径）。
5. **`__int128` 支持**：参数 / 返回 / `va_arg` 读满两槽（高半偶号槽、低半奇号槽）、16B 对齐 / 偶数槽起——放宽 `contract-abi §6.3` 与 `ADR-0031 D6` 的「不支持」。
6. **版本号 0.9.4 → 0.9.5（互锁版本组一起升）**：`spec/DADAO-11`（AEE）、`spec/DADAO-21`（ABI）、`.tao/contracts/contract-abi`、`.tao/contracts/contract-syscall` 与根 `README.md` 版本表**五处一起升 0.9.5**（AEE↔ABI 互锁组内版本必须一致；contract-syscall 随 ABI 册版本线）。

## 落点（建议）

- `spec/DADAO-21`：§2.1（Fundamental Types 表 + `size_t` 文字）→ 项 1/2/4；§2.2（聚合对齐）→ 项 3；§2 / §3.2.3 / §返回值（`__int128` 传参 / 返回 / `va_arg`）→ 项 5；文末「附录：版本与变更记录」新增 `### 0.9.5（2026-12-03）` 段 → 项 6。
- `.tao/contracts/contract-abi.md`：§1.7（`size_t` 文字）→ 项 2；§6.3（`i128`）→ 项 5；版本行 0.9.4 → 0.9.5 → 项 6。
- `spec/DADAO-11`：版本行 + 变更记录（AEE↔ABI 互锁，组内版本必须一致）→ 项 6。
- `.tao/contracts/contract-syscall.md`：仅版本行 0.9.4 → 0.9.5（随 ABI 册版本线）→ 项 6。
- 根 `README.md`：版本表 `AEE / ABI` 行 0.9.4 → 0.9.5 → 项 6。
- `spec/.manifests.toml`：改动 spec 册 sha256 重算。

## 验收

1. 六条语义逐条有 spec/契约落点（可 grep 溯源到具体册/节）。
2. 版本号一致：AEE/ABI 均 0.9.5，contract-abi / contract-syscall 版本行 0.9.5，根 README 表 0.9.5；无 0.9.4 残留（0.9.4 只留 changelog 历史段）。
3. `check-spec-numbering` / `check-spec-changelog` / `check-contract-spec-facts` rc=0（仓库根 `make <target>`，贴各尾行）。
4. 不写实现代码（不改组件 / 内核 / libc / LLVM / QEMU / gem5）。
5. **注入可达 FAIL**：任一处回退旧口径（如 `size_t` 文字改回 `unsigned long long`、聚合对齐改回「至少 8 字节」、`i128` 改回「不支持」）⇒ 对应门控 / 文本核对红；`cp`+md5 还原 ⇒ 回绿（贴真实 rc）。

## 约束

- 只改 spec/契约/任务书；版本升级已获用户批准（2026-12-03，0.9.5）。
- 证据脚本 = 运行期证据目录内固定名 `run.sh`；完成区 ≤30 行、无运行期具体路径。
- 不提交 git（由主会话 / architect 收尾）。
- 决策依据 = `ADR-0067`（`Proposed`，见 `.tao/adr/adr-0067-abi-0.9.5-stat64与int128.md`）：D1 stat64 / D2 size_t 文字 / D3 聚合对齐 / D4 enum / D5 `__int128` 支持 / D6 版本组升 0.9.5。**不就地改 `ADR-0031`**（其 `D6`「i128 不支持」由 ADR-0067 反转，待 `Accepted` 后由主会话加反转注记）。ADR-0067 须用户逐条确认后才可 `Accepted`。

## 完成区

**测试结果**：运行期证据 `run.sh` 全部 PASS（版本/字段宽度/契约落点断言 + 8 项门控 rc=0 + 注入红/绿）。
**修改文件**：`spec/DADAO-21-ABI-应用程序二进制接口.md`、`spec/DADAO-11-AEE-应用程序运行环境.md`、`.tao/contracts/contract-abi.md`、`.tao/contracts/contract-syscall.md`、`README.md`、`.tao/adr/adr-0067-abi-0.9.5-stat64与int128.md`、`spec/.manifests.toml`；证据 `run.sh`（运行期证据目录，未入库）。
**验收结果**：
- 版本现场：DADAO-21 / DADAO-11 / contract-abi / contract-syscall / 根 README 表五处均 0.9.5；0.9.4 仅存 changelog 历史段。
- 门控真实 rc：check-spec-numbering=0、check-spec-changelog=0、check-spec-purity=0、check-contract-spec-facts=0、check-contract-relocs=0、check-knowledge-refs=0；附加 check-spec-drift=0、check-manifests-guard=0。
- 注入：stat 家族段 `8 字节（64 位）`→`4 字节（32 位）` 后 stat64 断言 rc=1；`cp` 还原后 md5 一致、断言 rc=0。
**新发现/坑**：按整册文本替换 `8 字节（64 位）` 会命中 changelog 第二处（2 次），注入须锚定 `POSIX 类型 ...` 段内唯一位置；`run.sh` 已改为段内计数=1 才注入，防空注入/误改。
**遗留问题**：无（`contracts/abi.yaml` 为 0.9.2 历史机械投影，不在本任务落点，未改）。
**复核**：第 1 轮 Accepted（2026-12-03；五处 0.9.5、8 门控 0、注入红/还原绿）

## 审阅记录

#### 第 1 轮 engineer 自审

审查范围：7 个改动文件逐文件核对；重点 = 版本互锁、六条语义落点、spec↔合约一致、证据可达 FAIL。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 证据注入锚点 `8 字节（64 位）` 全册出现 2 次（stat 段 + changelog 历史段），整册替换会误改或空注入 | ✅已修 | `run.sh` 改为只匹配 `POSIX 类型 ...` 行，行内计数=1 才注入 | 注入有效性 md5 变化 + 注入反例 rc=1 + 还原 md5 一致 |
| F2 聚合自然对齐句与「16 字节成员」「ABI 结构 8B」可能读成冲突 | ✅已修 | 补「除非该结构定义显式要求更大对齐」 | 文本断言 PASS；numbering/purity rc=0 |
| F3 contract-abi §6.3 旧「不支持」残留会破坏 spec↔合约一致 | ✅已修 | 整节改写为支持 + 反转注记 + §5/§6 表同步 | `check_not_has` 无残留；check-spec-drift rc=0 |
| F4 版本升级后 README/contract/spec 锁可能失配 | ✅已修 | 五处版本同升 0.9.5；两册 sha256 重算 | check-manifests-guard / check-spec-drift / check-spec-changelog rc=0 |

判决：全部 finding 已修，任务标「待验收」。

#### 第 1 轮 reviewer 验收

审查范围：7 个改动文件 + 证据脚本；判决基于本人重跑，不采信完成区转述。

**重跑记录（本人执行，仓库根，相对路径）**
- 证据脚本 `bash <运行期证据目录>/run.sh`：rc=0，`m20-spec-013 evidence: PASS`；A–E 段 40+ 条断言全 PASS，D 段自注入 `md5 339d…→8d4c…`、反例 rc=1、还原 md5 相等、回绿 rc=0。
- 门控逐条独立跑：`check-spec-numbering=0`（files=22）、`check-spec-changelog=0`（segments=66）、`check-spec-purity=0`（hits=0）、`check-spec-drift=0`（错误 0）、`check-contract-spec-facts=0`（PASS）、`check-contract-relocs=0`（PASS）、`check-manifests-guard=0`（sha256 36 全符）、`check-knowledge-refs=0`（悬空 0）。
- manifest 独立实算：DADAO-11 `ec856ecf…`、DADAO-21 `718645a9…` 与 `.manifests.toml` 逐字节一致。
- **独立注入（非脚本自检）**：把 `POSIX 类型 …` 段 `8 字节（64 位）`→`4 字节（32 位）` ⇒ 同一脚本 rc=1（`spec stat 家族 FAIL`、注入锚点计数 0、`check-manifests-guard rc=2`）；`cp` 备份还原 ⇒ md5 回 `339d2a86…`、脚本 rc=0。
- 主工作树执行 run.sh ⇒ rc=2 拒绝（`refusing to run in the main worktree`），仓库根判据有效。
- 快照对账：验收前后 `git status --porcelain -uall` 与 7 文件 md5 逐行/逐值相同（`SNAP_IDENTICAL`、`MD5_IDENTICAL`）。

**约束核验**
- 版本：DADAO-21 / DADAO-11 册头、contract-abi / contract-syscall 版本行、根 README 表五处 0.9.5 ✓；全仓 `0.9.4` 仅存两册 changelog `### 0.9.4（2026-12-02）` 段与 ADR/任务书「0.9.4→0.9.5」叙述，无版本号残留 ✓。
- 语义：stat 6 类型 8B（spec §2.1 + contract §1.7 同文）✓；`size_t=unsigned long` 且兼容说法不冲突（spec §2.1 / contract §1.7）✓；聚合自然对齐 + ABI 结构 8B（spec §2.2）✓；enum 4B 默认 / 值域需要时 8B（spec §2.1 表 + 正文）✓；`__int128` 参数 §3.2.3 / 栈 §3.2.4 / `va_arg` §3.3 步 4 / 返回 rd8·rd9 §3.4.1，契约 §4.2、§4.4、§5 表、§6.3 同口径，附录 A 补 §6.3 行 ✓；`i128 不支持` 在 spec/契约零残留（grep rc=1）。
- ADR-0067：状态仍 `Proposed` ✓；D1–D6 与「实施落点」逐条对应 ✓；`git status` 无 `adr-0031`，ADR-0031 正文未动，反转注记按约定待 Accepted 后由主会话加 ✓。
- 越界：改动 8 文件全在任务书范围，无组件/内核/LLVM/QEMU 实现代码 ✓；不提交 git ✓；未用 `pkill`/`git checkout`/`restore`/`stash` ✓。

**判决：Accepted**（8 项门控真实 rc=0、注入可达 FAIL 且还原回绿、约束无违反；ADR-0067 内容自洽，`Accepted` 仍待用户逐条确认）。

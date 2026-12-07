# m19-spec-009: `guard_lo` 改为「保留区、不做地址解码」

**模块**：spec
**项目里程碑**：M19
**依赖**：`ISS-m19-005`（用户 2026-12-05 裁定 ①）
**可并行分片**：是（只动 `spec/`）
**预估**：1 h
**档位**：小改（复核 ≤20 min）
**状态**：已验证
**派发条件**：无

## 背景（用户裁定）

主 SRAM 是**连续 256 KiB、无地址翻译**；spec 现写 `guard_lo`（`+0x38000`，4 KiB）「不映射 ⇒ CFXMEM」与机器模型矛盾——没有地址解码就没有「不映射」。`m21-chipyard-012/027` 的 RTL 按连续窗口实现（写入正常落 SRAM）；QEMU 按 spec 字面用 `ram_guard_*` 人工挖洞，导致 `0x38FF8` 在 QEMU 挂、RTL 不挂（`ISS-m19-004/005`）。

用户 2026-12-05 选 **①**：`guard_lo` 改为**保留区（软件不得使用）**，不做地址解码、访问不报 CFXMEM。

## 目标

1. `spec/Kaiwu` 地址表与 §6.2.1：`guard_lo` 一行改为「保留区（4 KiB），软件不得读写/取指；**不做地址解码，访问按普通 SRAM 行为**」；删除「不映射 ⇒ CFXMEM」表述。
2. 同步 §6.2 相关句子（若有「洞」「不映射」联动）。
3. **不升版本号**（用户未批准升号）；在变更记录追加一条（版本仍 0.4.11）。
4. 不改 `.tao/contracts/`（若 `contract-memory` 等引用该洞，同步文字但不升号）。

## 验收（贴真实 rc/输出）

1. `grep` 证明 `Kaiwu` 中 `guard_lo` 不再有「CFXMEM/不映射」表述；新表述可 grep。
2. 门控：`check-spec-refs/numbering/changelog/purity/codeblocks`、`check-contracts-dir/pending`、`check-manifests-guard`、`check-knowledge-refs` rc=0；`spec/.manifests.toml` sha256 更新。
3. **可达 FAIL**：把「不做地址解码」删掉 ⇒ 断言红；还原回绿。
4. 不改实现/RTL；不提交 git；完成区 ≤15 行。

## 约束

独立 `git worktree`；**不提交 git**。

## 审阅记录

### 第 1 轮 engineer 自审

- 逐行审查：两处正文均删净「不映射/CFXMEM」，新表述含「保留区/不做地址解码/普通 SRAM 行为」；`§6.2` 其余「不映射」句（BootROM 边界、Vast 系统态不设 guard）与本洞无关，未改。
- 版本未升；变更记录不写章节号/任务号（门控规则），旧口径以「访问该区间触发访存异常」描述。
- `.tao/contracts/` 全仓无 `guard_lo`/`0x38000` 引用（grep 计数 0），无需同步。
- 证据脚本默认段 23 项全过 rc=0；两处注入均实测 RED、还原 GREEN；无 `tee` 吞码。
- 判决：Accepted（自审），无未修 finding。

### 第 1 轮 reviewer 验收

- **重跑**：9 门控（`check-spec-refs/numbering/changelog/purity/codeblocks`、`check-contracts-dir/pending`、`check-manifests-guard`、`check-knowledge-refs`）自跑全 rc=0；证据脚本（仓库根执行运行期证据目录内的 `run.sh`）23/23 PASS、rc=0；在主工作树执行同脚本 rc=2 拒绝（仓库根判据有效）。
- **独立注入**：cp 备份（md5 `18494ff6…b82ec`）后删地址表行「不做地址解码，」→ 同一脚本 rc=1（normative 红 deviations=1、还原后仍红、`check-manifests-guard` rc=2）；cp 还原 md5 相等、重跑 23/23 rc=0、sha256 实测 `7b1e455a…7b82ec` 与 `spec/.manifests.toml` 一致。
- **语义**：全文 grep `guard_lo` 行无「CFXMEM/不映射」残留（rc=1）；BootROM/hmon 尾部等其它「不映射」句保留未动；地址表与 §6.2.1 均为「保留区、软件不得读写/取指、不做地址解码、按普通 SRAM 行为」，「洞」计数 0。
- **不升号**：正文 `0.4.12` 计数 0、头部仍 0.4.11；变更记录 0.4.11 节新增条目；`.tao/contracts/` 中 `guard_lo/0x38000` 计数 0，无需改。
- **变更集**：`git status` ∪ `merge-base..HEAD` 恰为 spec 2 文件 + 任务书；主树开审/收审 `git status --porcelain -uall` 均为空，一致。
- **判决**：Accepted。

## 完成区

**测试结果**：`run.sh` 23/23 PASS（9 门控 rc=0；注入①删「不做地址解码」→ deviations=2 红，cp+md5 还原回绿；注入②换 CFXMEM → deviations=5 红，真实文件 md5 不变）
**修改文件**：`spec/Kaiwu-测试机运行环境.md`（地址表 L56、§6.2.1 L466、变更记录 L663）、`spec/.manifests.toml`（sha256）
**验收结果**：check-spec-refs/numbering/changelog/purity/codeblocks、check-contracts-dir/pending、check-manifests-guard、check-knowledge-refs 均 rc=0；`guard_lo` 行 grep 无 CFXMEM/不映射；版本仍 0.4.11
**新发现/坑**：`check-spec-changelog` 禁附录内 `§`、任务号与「章节+同步/一致」措辞，旧口径改用「触发访存异常」描述；changelog 若含 `CFXMEM` 会让朴素整册 grep 误红，断言限定为正文两处 + 附录前全文
**遗留问题**：无（QEMU 删 `ram_guard` 属 `m19-qemu-004`）

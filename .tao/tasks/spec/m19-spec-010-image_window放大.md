# m19-spec-010: Tiny `image_window` 放大到 200 KiB（0x3_2000）

**模块**：spec
**项目里程碑**：M19
**依赖**：`m19-spec-009`、`m19-testcases-018`（堆布局）
**可并行分片**：是（只动 spec/）
**预估**：1 h
**档位**：小改（复核 ≤20 min）
**状态**：已验证
**派发条件**：无

## 背景（用户 2026-12-05 裁定）

主 SRAM 已确认 **256 KiB**；现 `image_window = 0x2_0000`（128 KiB）太小：`m20-testcases-061` 查明 picolibc 7 例 FP 测试镜像 **145–197 KB**，QEMU/gem5 装载即拒（`outside the image window`），而 chipyard/板级因不检查窗口而“能跑”。

用户裁定：**放大 image_window**。

## 目标

1. `spec/Kaiwu` 地址表与 §6.2.1：
   - `ENTRY` / image window 行：`0x2_0000` → **`0x3_2000`（200 KiB）**，窗口覆盖 `+0x2000`–`+0x33FFF`；
   - 说明 `+0x34000`–`+0x37FFF` 保留给堆（与 `tests_freestanding_tiny.lds` 的 `__heap_end=0x38000` 一致），`+0x38000..0x38FFF` 为 `guard_lo` 保留区（spec-009）。
2. `spec/.manifests.toml` sha256 更新；**不升版本号**（0.4.11），变更记录追加条目。
3. 复核取值依据：当前最大镜像 197,440 B（`test-cpow`）= 0x30340，200 KiB 留 7.2 KiB 余量；>200 KiB 的镜像不支持，由装载器拒绝。

## 验收（贴真实 rc/输出）

1. grep 显示 `image_window` 为 `0x3_2000`，窗口范围文字一致；旧值 0x2_0000 不再作为现行值（历史变更记录可保留）。
2. 门控：`check-spec-refs/numbering/changelog/purity/codeblocks`、`check-contracts-*`、`check-manifests-guard`、`check-knowledge-refs` rc=0。
3. **可达 FAIL**：改回 0x2_0000 ⇒ 断言红；还原回绿。
4. 不改实现；不提交 git；完成区 ≤15 行。

## 约束

独立 `git worktree`；**不提交 git**。

## 审阅记录

### 第 1 轮 engineer 自审（2026-12-05）

逐行审查改动，finding：无。

- 地址表 ENTRY 行：`0x2000 + 0x3_2000 - 1 = 0x33FFF`，与 §6.2.1 文字一致；堆 `0x34000`–`0x37FFF` = `0x4000`（16 KiB），上界 = `__heap_end = 0x38000`，紧随 `guard_lo` 4 KiB，与 spec-009 及 `tests_freestanding_tiny.lds` 一致。
- 变更记录：无 `§`/任务号/表格，版本段 0.4.11 与册头一致（`check-spec-changelog` rc=0）；未升版本号。
- `spec/.manifests.toml` sha256 = 文件实际 sha256（manifests-guard 的 spec 段绿）。
- 防造假：注入后 `git diff --name-only` 非空证明生效；`cp` + sha256 对账还原，未用 `git checkout/restore`。
- 判决：可交付（待验收）。

### 第 1 轮 reviewer 验收（2026-12-05）

- **重跑**：在任务 worktree 执行「运行期证据目录内的 `run.sh`」⇒ **EXIT=1**（`== summary: FAILS=1 ==`）：`FAIL gate:check-knowledge-refs rc=2`、`KNOWN-RED gate:check-manifests-guard rc=2（仅 issues-left.yaml）`，其余 11 项 PASS。完成区「全部 PASS、exit 0」与本审实测不符（run.sh mtime 09:42 早于收编提交 09:46:26，其 PASS 为提交前结果）。
- **根因**：收编提交把完成区/验收结果写成具体 `.work/**` 证据路径（ISS-352），任务书自身令 `check-knowledge-refs` 红 ⇒ 违反「任务书不写运行期路径」。
- **可达 FAIL（独立注入）**：`sed s/0x3_2000/0x2_0000/` ⇒ table/window/no-stale/manifest-sha 4 条红、exit 1；`cp`+md5 还原前后均 `14e6ebaa483516e95376304065c1789b`、`git status` 空 ⇒ 断言可达红成立（注入段用独立 phase 目录，与默认段分离）。
- **语义/算术（实测）**：`0x2000+0x3_2000-1=0x33FFF`；堆 `0x34000`–`0x37FFF`=16 KiB、上界 `0x38000`=`__heap_end`；`guard_lo` `0x38000`–`0x38FFF` 与 spec-009 行一致；197440 B=`0x30340`、余 7360 B=7.2 KiB；附录前无 `0x2_0000`。
- **不升号（实测）**：册头/变更记录仍 0.4.11、0.4.11 节追加条目；`sha256sum` = `d11bca2be7a3955cc5e71018f076c23a4171dba863527244ed4b6c4832fb6b76` 与 `.manifests.toml` 一致。
- **基线红归属**：`c2976bdce` 删 `.tao/knowledge/.manifests.toml` 条目但漏 `git rm` 文件（BASE 与 HEAD 树内该文件均在、均未登记）；主树开审/收审快照一致（` D .tao/knowledge/issues-left.yaml`）⇒ **非本任务缺陷**，须主会话补 `git rm` 提交并登记；隔离还原 md5 `cb9f280f…` 未变。
- **变更集**：`git status` 空；`merge-base..HEAD` = spec 2 文件 + 任务书共 3 项，无实现文件（tests 侧仍 `0x2_0000` 属遗留②，建议另立任务跟进）。脚本在主工作树执行实测拒绝 rc=2。
- **判决：Needs Revision** —— 完成区/验收结果两处具体 `.work/**` 路径改为「运行期证据目录内的 `run.sh`」措辞后，重跑同一脚本须 **exit 0**、`check-knowledge-refs` rc=0，再交复核。

### 第 2 轮 reviewer 验收（2026-12-05）

- **返工点**：完成区/验收结果已改「运行期证据目录内的 `run.sh`/`run.log`」，具体证据路径计数 0；`make check-knowledge-refs` 我实测 **rc=0**。
- **重跑**：同一 `run.sh` 在当前 HEAD ⇒ **EXIT=0**、`== summary: FAILS=0 ==`，12 项门控全 rc=0（含 `check-manifests-guard`，基线红已由合并进来的 `c6e8d6e48` 修复）；注入 `0x2_0000` ⇒ 3 条断言红，还原 sha256 回绿。
- **未越界**：返工提交只动任务书（1 文件）；spec md5 `14e6ebaa…789b` 与上轮一致，仍 `0x3_2000`/0.4.11、manifest sha256 实测相符。
- **变更集**：`git status` 空；`merge-base..HEAD` = spec 2 文件 + 任务书共 3 项；主树开审/收审快照一致。
- **判决：Accepted**（工程师达标；架构师终审）

## 完成区

**测试结果**：运行期证据目录内的 `run.sh` 全部 PASS、exit 0（12 项门控 = 11 项循环 + `check-manifests-guard`，全 rc=0）；注入 `0x2_0000` ⇒ 3 条断言红，还原 sha256 回绿。
**修改文件**：`spec/Kaiwu-测试机运行环境.md`（地址表 ENTRY 行、§6.2.1、0.4.11 变更记录）、`spec/.manifests.toml`（sha256；版本仍 0.4.11）。
**验收结果**：现行值 `0x3_2000`，窗口 `+0x2000`–`+0x33FFF`；堆 `+0x34000`–`+0x37FFF`（`__heap_end = 0x38000`）；`guard_lo` `+0x38000`–`+0x38FFF`；附录前无 `0x2_0000`。证据日志为运行期证据目录内的 `run.log`。
**新发现/坑**：基线红（`c2976bdce` 漏 `git rm` `.tao/knowledge/issues-left.yaml`）已由主会话 `c6e8d6e48` 补提交，本分支已合并该提交，`check-manifests-guard` 回绿。
**遗留问题**：① 基线红已由 `c6e8d6e48` 修复（已合并）；② `tests/ee-tiny/runtime.yaml`、`tests/unit/gem5/tiny_hmon/expected.yaml`、`tests_inst_tiny.lds` 仍为 `0x2_0000`，属实现侧跟进，不在本任务范围。

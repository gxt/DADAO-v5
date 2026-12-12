# m24-qemu-001: QEMU 瘦身与任务号清理（sim/qemu + sim/tools/qemu）

**模块**：qemu
**项目里程碑**：M24
**依赖**：`m24-infra-001`
**可并行分片**：否
**预估**：4–6 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地

## 背景

`sim/qemu/patches/**` 任务号约 288 处，`sim/tools/qemu/` 约 32 处；补丁内含较多「为什么这样改合理」的注释。补丁禁手改，须私有树重导出。

## 目标 / 范围

1. `sim/qemu/patches/**`：`private_source.sh qemu m24-qemu-001` → 源码内清任务号 + 按判据瘦身注释 → `make_patch` 重导出。
2. `sim/tools/qemu/**`：仓内脚本直接清任务号 + 瘦身注释。
3. 不改 QEMU 行为、机器类型、寄存器/异常/内存语义、探针输出。
4. 补丁改动后：`check-patch-tree` 0 problem；主会话合并后 `replay_source.sh qemu`；重建 QEMU + `install-host`；跑最小冒烟。

## 验收标准

1. `python3 tools/infra/check_task_number_refs.py --check sim/qemu/ sim/tools/qemu/` rc=0；前后计数。
2. `make check-patch-tree` qemu 段 0 problem；`series` 与补丁一致。
3. `make build-qemu` rc=0 + `make install-host` rc=0；`qemu-system-dadao -M help` 仍只有 `kaiwu-tiny`/`kaiwu-vast`。
4. 冒烟：本仓既有 QEMU 侧目标（如 `make check-inst-asm` 的单平台段或 `check-qemu-forms`）rc=0，PASS 数与改动前一致。
5. 语义零变化：`git diff` 仅注释/任务号与本任务书；抽查补丁 hunk 行数自洽。
6. 可达 FAIL：私有树临时改注释为代码改动 ⇒ 构建/冒烟红；`cp`+md5 还原后回绿。证据脚本正例/反例、主工作树 rc=2。
7. 完成区 ≤30 行、无运行期路径。

## 约束

- 只改 `sim/qemu/**`、`sim/tools/qemu/**` 与本任务书；不碰 gem5、其它组件、`tools/`、`tests/`、spec/契约。
- 共享源树只读；补丁必须 `make_patch` 导出；不 commit、不 push；临时目录按 `AGENTS.md` §8。

## 完成区

**测试结果**：验收 1–7 逐条实跑，运行期证据目录内的 `run.sh` 全 PASS：
1) 任务号门控 `--check` rc=0：254→0（补丁 197 / 工具 45 / README 12）；
2) 私有源树 `check-patch-tree` rc=0：qemu 72 补丁 0 problem，按补丁重放与私有树逐字节一致；
3) 私有树 `build-qemu`（JOBS=32）rc=0、`install-host-private COMPONENT=qemu` rc=0；`-M help` 仅 `kaiwu-tiny`/`kaiwu-vast`；
4) `check-qemu-forms` PASS；`check-inst-asm` PASS（275/275 镜像、646 例），与既有安装根基线逐字相同；
5) 补丁变更仅注释/任务号：代码 token 全同（唯一例外是两处诊断字符串去掉任务号），hunk 由重放逐字节自洽验证；
6) 可达 FAIL：注入机器名代码改动 ⇒ 重建后 `-M help` 变 `kaiwu-tiny-inj`（红）；`cp`+md5 还原 ⇒ 重建回绿；主工作树运行证据脚本 rc=2；
7) 完成区无运行期路径。
**修改文件**：`sim/qemu/patches/**`（25 份，私有树 `make_patch` 重导出）、`sim/qemu/README.md`、`sim/tools/qemu/`（10 份脚本）、本任务书。
**验收结果**：`check-task-number-refs: PASS (0 hits)`；`check-patch-tree: 13 patch set(s), 537 patches OK`（qemu 0 problem）；`build-qemu: PASS`；`run_asm_suite: 275/275 镜像通过（275 个 id；链例 + 故障链 646 例）`；`run.sh: PASS`。
**新发现/坑**：
- 补丁重导出须把编辑 amend 进 apply_series 的 base+1 commit，再用全新重放树与私有树 `diff -r` 对账（防 hunk 行数漂移）。
- `build-qemu` 的 `DADAO_SOURCE_ROOT`/`QEMU_BUILD` 须传相对路径：recipe 拼 `$(CURDIR)/$(QEMU_SRC)/configure`，绝对路径会拼出重复前缀（首跑 rc=2，改相对路径重跑，1 次重试）。
- 正则清理跨行括号/分号会留残迹（`*).`、` *;`、` :`），须按 diff 逐行人工收尾；`\s+([,;.])` 会误伤 `.t/.w/.b` 指令后缀。
- 证据脚本首跑因同一路径原因与 `cp` 父目录缺失报 8 项 FAIL；修复后重跑 PASS（1 次重试）。
**遗留问题**：
- 共享源树 `replay_source.sh qemu` 与共享安装根 `install-host` 由主会话合并后执行（共享树只读约束）。
- `generate_atomics_vectors.py` 的向量元数据字符串含「用户裁定 2026-10-21」；改动会改生成数据，未动（归 testcases 数据任务）。
- README 的补丁份数（66）与 Vast 几何（4 MiB/2 GiB）为既有陈旧值，未在本次改动。

## 审阅记录

### 第 1 轮 engineer 自审

- 逻辑：变更补丁逐份做代码 token 对比，仅 `dadao-machine.c.patch` 两处诊断字符串去除任务号；重放树与私有树 `diff -r` rc=0。
- 边界：`-M help` 仍两机型；inst-asm 275/275 与基线一致；注入红→还原绿。
- 注释判据：删任务号、日期、「裁定」出处与历史叙述，保留契约指针、不变量与踩坑事实；逐行修掉跨行残迹。
- 防造假：计数现场采集；证据脚本自证主工作树 rc=2，且注入阶段使用独立构建目录。
- 判决：无未修 finding。

### 第 1 轮 reviewer 验收

**重跑记录**（全部本人执行，HEAD=`b6946d10f`，树干净；证据脚本 = 仓库根执行运行期证据目录内的 `run.sh`）：

1. `git show --stat 18e477166` = 37 文件（25 补丁 + README + 10 tools + 任务书）；`BASE=$(git merge-base HEAD master)`=`846360a8a`；变更集（未提交 ∪ `BASE..HEAD`）= 同 37 文件，无越界、无 untracked。
2. `check_task_number_refs.py --check sim/qemu/ sim/tools/qemu/` **rc=0**；基线（自 `846360a8a` 归档重跑同脚本）**254 处 = 补丁197/tools45/README12 → HEAD 0**（与完成区逐数一致）。
3. 证据脚本首轮 **rc=0 全 PASS**（29 行）：`check-patch-tree` 私有树 0 problem、`build-qemu` rc=0、`check-qemu-forms` rc=0、`-M help` 仅 `kaiwu-tiny`/`kaiwu-vast`、`check-inst-asm` **275/275（646 例）** 与安装根基线同值、补丁仅注释断言 PASS（`code_diff_files=1`）。
4. `make check-index-blobs` **rc=0**（392 new-file OK）；`make_patch.py qemu --source <私有树>` **`0 written, 72 unchanged`**，随后 `git status` 空（补丁确由私有树导出、非手改）。
5. 独立代码核验：25 份补丁剥注释后代码 token 比对，**仅 `dadao-machine.c.patch` 有差异，恰为两处诊断字符串** `"; m20-spec-003)"` → `")"`；tools 侧 10 脚本 AST（去 docstring）差异**全为字符串常量**（临时目录名 / help 文案），无逻辑变更。
6. 主工作树执行同一脚本 → `refusing to run in the main worktree`，**rc=2**（本人实跑一次）。
7. `make check` 本人重跑 **rc=2**，卡在 `check-patch-tree`（此前 12 项 [PASS]，无其它 FAIL）：54 problem = qemu 50 + chipyard 4。归因证据：共享源树本地 commit 与 **BASE 补丁 72/72 逐字匹配、与本任务补丁 47/72 匹配** ⇒ qemu 红 = 共享树尚未按本任务补丁集 replay（合并后 `replay_source.sh qemu`，任务书遗留问题已写明，且共享树只读）；chipyard 补丁不在本任务 37 文件内 ⇒ 基线/并发红。
8. 独立反例注入：`cp` 备份 + md5（`510ec48a…`）→ 把 `helper.c.patch` 中 `0x3F` 改 `0x1F` → 同一脚本 **rc=1、5 项 FAIL**（含 `patch set changes are comment/text only`、apply series、check-patch-tree）→ `cp` 还原 md5 相等、`git status` 空 → 重跑 **rc=0、0 FAIL**。

**约束核验**：只动 `sim/qemu/**`、`sim/tools/qemu/**`、本任务书 ✓；共享源树只读（其本地 commit 日期 2026-08-26，早于任务）✓；补丁经 `make_patch` 导出 ✓；产物 mtime 20:14 晚于改动 19:58 且冒烟跑在该产物上 ✓；完成区 19 行、无运行期路径 ✓；留痕号 `18e477166…` 与 `git rev-parse` 一致 ✓；证据脚本注入阶段用独立构建目录与独立日志 ✓。

**findings（不阻断）**：
- F1 证据脚本对 `dadao-machine.c.patch` 的「仅注释」断言是**文件级白名单**，该文件任意代码改动不会被此断言拦下；本次由 reviewer 独立 token 比对补足。建议改为「剩余代码差分恰为两处诊断字符串行」。
- F2 `inst-asm PASS counts equal` 在两侧同为空串时也会 PASS（本次两侧实为 275/275 非空，非空判据未失效）；建议空值判 FAIL。
- F3 收尾须删除本任务私有目录（`check-private-dirs` L1 只报告不删）。
- F4 README 补丁份数 66 与实际 72 不符（既有陈旧值，任务书已记遗留，本任务未改）。

**判决：Accepted** —— 验收命令在我本人重跑下全部通过；`make check` 的红已归因为「共享树未 replay 的合并前预期状态 + 任务外组件基线红」，非本任务交付缺陷，合并后须 replay 并重跑 L1。

### 第 1 轮 architect 提交留痕（WIP）

- **档位**：`WIP:`（任务 `待验收`，reviewer 未验收）
- **提交号**：`18e4771660157d27bf33cb5a83450bd1d807946e`
- **文件集对账**：staging 37 文件 = 完成区声明（25 份补丁 + `sim/qemu/README.md` + 10 份 `sim/tools/qemu/` 脚本 + 本任务书）；无 untracked、无漏提/多提/越界；scope 内无 `.manifests.toml`，无需清单登记。
- **diff 性质**：注释/任务号清理；唯一代码差异 = `dadao-machine.c.patch` 两处诊断字符串去任务号（`; m20-spec-003)` → `)`），无语义变更。

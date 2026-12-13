# m23-hdl-002: `tools/host/` 迁入 `hdl/host/`

**模块**：hdl
**项目里程碑**：M23
**依赖**：无（`m23-tdd-001` 已合入，测试目录现为 `tdd/`）
**可并行分片**：否
**预估**：1–2 h
**档位**：小改（复核 ≤20 min）
**状态**：已验证

## 背景

`tools/host/` 是 Kaiwu-Tiny 的**宿主侧仿真/上板胶水**：`dadao_memif.{cc,h}`（Verilator DPI 内存口）、`dadao_semi.{cc,h}`（semihosting over tohost 服务）、`dadao_tsi_host.cc` / `tsi_transport.{cc,h}`（TSI 装载/放核）、`build.sh`、`README.md`。它依赖 chipyard/riscv-tools 的 `libfesvr.a`，与 `hdl/fesvr/`（同为 RTL 仿真 host 前端）职责同层，不属于仓库通用工具。

## 目标

1. `git mv tools/host hdl/host`（保留 `README.md`/`build.sh`/源码；`tools/` 下不再有 `host/`）。
2. 更新活引用：
   - `hdl/board-genesys2/uart_bringup.sh`（`host tool ... run tools/host/build.sh` 提示与任何路径）；
   - `hdl/chipyard/README.md`、`hdl/README.md`（`tools/host/...` 路径）；
   - `tdd/unit/host/check_semihost_tohost.py`（注释中的 `tools/host/dadao_tsi_host`）；
   - `hdl/host/build.sh` 自指路径与 README；
   - `Makefile`/`docs`/`.opencode`/`sdd/process` 若有 `tools/host` 引用。
3. **补丁内注释不改**：`hdl/chipyard/patches/**` 里的 `tools/host/...` 属补丁正文（需重新导出才能改），按历史/provenance 豁免，逐条登记；若用户要求同步，另立补丁重导出任务。
4. 不改 `dadao_tsi_host`/memif/semi 行为。

## 验收标准（逐条贴真实 rc/输出）

1. `git diff -M --summary <BASE>` 显示 `tools/host → hdl/host` 为 rename（源码逐字节）；`tools/host` 不存在。
2. 活文件旧路径 `tools/host` 0 命中（补丁正文/历史任务/ADR 除外，逐条豁免）；`hdl/host/build.sh` 可执行、`bash -n` 通过。
3. 消费者验证：`hdl/board-genesys2/uart_bringup.sh` 的提示路径正确；`python3 tdd/unit/host/check_semihost_tohost.py --help` rc=0（若需构建 host tool，至少 `--help`/静态导入通过）。
4. `check-dirs`/`check-manifests-guard`/`check-knowledge-refs`/`check-comment-refs`/`check-task-number-refs` rc=0。
5. 注入：把某消费者路径改回 `tools/host` ⇒ 断言红；`cp`+md5 还原回绿。
6. 完成区 ≤30 行、不写运行期路径。

## 约束

- 只改路径相关文件 + `hdl/host/**` + 本任务书；不改 host tool 逻辑、不改补丁、不改测试判据。
- 不 commit、不 push；临时目录 `/tmp/opencode/m23-hdl-002/`。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` 默认段 39 项全 PASS（rc=0），注入段 34 项全 PASS（rc=0）；`make check` rc=0（尾行 `repository checks (L1): PASS`）。
**修改文件**：`hdl/host/**` 9 文件（`git mv tools/host hdl/host`）、`hdl/.manifests.toml`、`hdl/README.md`、`hdl/chipyard/README.md`、`hdl/board-genesys2/uart_bringup.sh`、`tdd/unit/host/check_semihost_tohost.py`、`tdd/unit/host/check_dadao_tsi_host.py`、本任务书。
**验收结果**：
1. `git diff -M --summary e4f524b321406ccbe23e1ba79adcaf9f4f08fde2`：9/9 rename；7 个 `.cc/.h` 100%（md5 与基线 `tools/host/*` 相等），`build.sh`/`README.md` 把 `hdl/host` 归一化回 `tools/host` 后 md5 与基线相等（仅路径替换）；`tools/host` 不存在；`hdl/host/build.sh` 仍 0755。
2. 旧路径 grep：全仓 57 命中、非豁免 **0**（53 为「提交审计」段写入前值，+4 为该段自身新增 `tools/host` 行）。豁免逐条：`hdl/chipyard/patches/**` 3（`WumingSemi.{cc,v,scala}.patch` 补丁正文）、`.tao/archive/**`（历史）、`.tao/tasks/M22/**` 与 `m23-hdl-001`/本件（历史/自述）、`.tao/knowledge/milestones-m23.md`（台账口径行）。
3. 消费者：`bash -n hdl/host/build.sh` rc=0；`hdl/host/build.sh` 真构建 rc=0（产物仍落 `$HOST_BUILD_DIR`）且产物 `--help` rc=0；`check_semihost_tohost.py --help`、`check_dadao_tsi_host.py --help`、`uart_bringup.sh --help` 各 rc=0。
4. 门控 rc：check-dirs / check-manifests-guard / check-knowledge-refs / check-comment-refs / check-task-number-refs 全 0；`make check` 0。
5. 注入：`hdl/README.md` 的 `hdl/host/build.sh` 改回 `tools/host` ⇒ 旧路径断言红（非豁免命中 1、rc=1）；`cp`+md5 还原 ⇒ 回绿（md5 与注入前一致）。
**新发现/坑**：
- 注入「未 staged」文件时 `git diff --name-only` 会变空（内容回到 index 版本）⇒「注入是否生效」用内容 md5 前后比对，不用 git diff（首轮注入自检因此假红）。
- `check_dadao_tsi_host.py` 用 `ROOT / "tools" / "host" / "build.sh"` 拼接路径，纯文本 grep 漏 ⇒ 迁目录须同时查路径拼接口。
- 目标落在受管目录 `hdl/` ⇒ `hdl/.manifests.toml` 的 `subdirs`/`subdir_owners` 必须同批加 `host`，否则 check-manifests-guard 双向集合红。
**遗留问题**：`.tao/tasks/M24/m24-infra-002-*.md` 已「已验证」，其两处 `tools/host` 引用为历史记录/背景计数（非活引用），按历史豁免、无需修改。

## 审阅记录

#### 第 1 轮 engineer 自审
**范围**：逐行审查本件改动的 6 个活文件、迁入目录的 `build.sh`/`README.md` 差异、`hdl/.manifests.toml`；`.cc/.h` 与基线 md5 逐一相等（未改逻辑）。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 注入自检用 `git diff --name-only` 判「注入是否生效」，注入未 staged 文件时内容回到 index 版本 ⇒ 假红 | ✅已修 | 改判内容 md5 前后比对，并加「注入后非豁免命中 = 1」断言 | 注入段 34/34 PASS（含 `injection changed the file`、`1 non-exempt hit`、`assertion FAIL`） |
| F2 旧路径断言的 actual 字段用失效命令替换生成，输出不可信 | ✅已修 | `check_no_old_paths` 落全局 `TOTAL_HITS`/`NONEXEMPT_HITS`，chk 直接引用 | 默认段 `live consumers: 0 old-path hits actual=0`、`old-path grep not vacuous actual=53` |
| F3 `tdd/unit/host/check_dadao_tsi_host.py` 以路径拼接引用 `tools/host/build.sh`（任务书未列、文本 grep 漏） | ✅已修（越界披露） | 改为 `ROOT / "hdl" / "host" / "build.sh"` | 该文件 `--help` rc=0；证据脚本断言该行新路径存在；`hdl/host/build.sh` 真构建 rc=0 |
| F4 `.tao/tasks/M24/m24-infra-002` 两处 `tools/host/**` | ❌不修（另一任务书，约束限本任务书与路径文件） | 无 | 已登记完成区「遗留问题」 |

**注释与出处复查**：本件无新增注释；只替换既有字符串中的路径，未引入任务号/日期/辩解型措辞。
**判决**：findings 全部处置（3 修 1 不修并登记），状态改 `待验收`。

#### 第 1 轮 reviewer 验收

**重跑记录**（仓库根相对路径，rc 为被检命令自身退出码）：

1. `git diff -M --summary e4f524b32…` → 9 rename（7×R100、`build.sh` R093、`README.md` R099）；`tools/host` ABSENT；`hdl/host` 9 文件；`git ls-files -s hdl/host/build.sh` = `100755`；`git status --porcelain -uall` 验收前/后各一次均空（HEAD=`2fb8f8930…` 未变，无 reviewer 提交）。
2. 逐字节：7 个 `.cc/.h` md5 与 `$BASE:tools/host/*` 全等；`build.sh`/`README.md` 把 `hdl/host` 归一化回 `tools/host` 后 md5 与基线相等 ⇒ 仅路径替换，未改行为。
3. 消费者 5 文件逐 hunk 只改路径（含 `check_dadao_tsi_host.py` 的 `ROOT / "hdl" / "host" / "build.sh"` 拼接）；`hdl/.manifests.toml` `subdirs`+`subdir_owners` 同批含 `host`（键属 `subdirs`、值非空，A8 过）。
4. 独立门控：`make check` rc=0（尾行 `repository checks (L1): PASS`）；`check-dirs`/`check-manifests-guard`/`check-knowledge-refs`/`check-comment-refs`/`check-task-number-refs`/`check-run-artifacts` 各 rc=0；`bash -n hdl/host/build.sh`、两份 `--help`、`uart_bringup.sh --help` 各 rc=0。
5. 证据脚本（运行期证据目录内的 `run.sh`）：默认段 39/39 PASS rc=0、`--inject` 段 34/34 PASS rc=0（与完成区数字一致）；**主工作树执行 rc=2 拒跑**（`refusing to run in the main worktree`）；脚本断言有可达 FAIL、注入段用独立 `inject-*` 日志段、计数现场派生、变更集按 `merge-base`。
6. **独立注入（reviewer 自做，非脚本内置段）**：`cp` 备份 `hdl/README.md`（md5 `514225432a3d8bf2948c1c17aa39c893`）→ 改回 `tools/host/build.sh`（md5 `375067ae9a06f346ab908fd34e9ddbd4`）→ 重跑 `run.sh` **rc=1**：`old-path hits total=58 non-exempt=1`、`FAIL live consumers: 0 old-path hits actual=1 rc=1` → `cp` 还原（md5 复回 `514225432a…`）→ 重跑 **rc=0**、`non-exempt=0`。全程 `cp`+md5，未用 git 还原。
7. 旧路径全仓复算：命中 **57**、**非豁免 0**；豁免逐条成立 —— patch 正文 3、`.tao/archive/` 24、`m22-fpga-001`+`m23-hdl-001` 6、`m24-infra-002` 2、本件 21、台账 1。
8. 「遗留问题」核：`m24-infra-002` 任务书 `**状态**：已验证`、台账有对应行，其两处引用为背景计数与 file:line 记录 ⇒ 描述与事实相符（已更正）。提交号 `799bbf6f8dfb54cf0564ae0d9abd909e02abec05` = `git cat-file -t` → `commit` ✓。

**约束核验**：未 commit/push、未改 host tool 逻辑（源码 md5 全等）、未动补丁与测试判据；工作树 `.work`/`.dadao` 为主工作树软链；变更集 16 项与完成区「修改文件」逐项对账闭合，无越界文件。

**findings**：

- F1（文档级，不阻断）：完成区「全仓 53 命中」已过期——现场 57，差 4 全为本件审阅记录里提交审计段自身新增的 `tools/host` 行；非豁免仍 0，判据不受影响 ⇒ 收尾提交时把数字改为 57。
- F2（收尾项，不阻断）：任务临时目录 `/tmp/opencode/<任务ID>/` 仍留 20 项（日志、`t.bak`、`host-build`），`/complete` 收尾检查前须删（非本任务验收标准项，仅登记提醒）。

**判决：Accepted** —— 快检查项全部由 reviewer 独立重跑且 rc/输出一致；构建类证据按输入绑定（基线 rename/md5 全等）+ 独立注入证伪通过；无阻断性 finding。

#### 提交审计（architect，WIP）

- **档位**：`WIP:`（engineer 返回、reviewer 未验收，状态「待验收」）。
- **文件集对账**：完成区「修改文件」16 项（9 rename `tools/host`→`hdl/host` + `hdl/.manifests.toml` + 5 消费者 + 本任务书）与 `git status -uall --short` 16 项逐项闭合，无漏提/多提/越界。
- **rename/md5**：`git diff -M --summary $BASE` 9/9 rename；7 个 `.cc/.h` md5 与 `$BASE:tools/host/*` 全等；`build.sh`（93%）/`README.md`（99%）diff 仅路径替换；`build.sh` index 模式 `100755` 保留；`tools/host` 不存在、`hdl/host` 9 文件就位。
- **manifest**：`hdl/.manifests.toml` `subdirs`+`subdir_owners` 同批加 `host`（双向集合一致）。
- **消费者**：5 文件逐 hunk 仅改路径（`hdl/README.md`、`hdl/chipyard/README.md`、`uart_bringup.sh` 提示串、`check_semihost_tohost.py`、`check_dadao_tsi_host.py` 拼接）。
- **门控抽核**（独立重跑）：`make check` rc=0（`repository checks (L1): PASS`）；`check-dirs`/`check-manifests-guard`/`check-knowledge-refs`/`check-task-number-refs` rc=0；`check-comment-refs` report rc=0；`bash -n hdl/host/build.sh` rc=0。
- **旧路径豁免**：全仓 `tools/host` 53 命中、非豁免 0（3 patch + archive 24 + m22-fpga-001/m23-hdl-001 6 + m24-infra-002 2 + 本件 17 + 台账 1）。
- **M24 顺带处理未执行（待主会话裁定）**：`m24-infra-002` 实为 `已验证`（台账完成 2026-12-12 18:43），非「未开工」；两处 `tools/host` 为历史背景（line 14 `tools/` 子目录计数）与 reviewer 审阅记录（line 85 file:line），按 AGENTS.md「收尾不改写审阅记录」+ m23-hdl-002 验收标准「历史任务豁免」不改；且 line 14 若改会把 `hdl/host` 混入 `tools/` 子目录列表（语义错误）。
- **提交号**：`799bbf6f8dfb54cf0564ae0d9abd909e02abec05`

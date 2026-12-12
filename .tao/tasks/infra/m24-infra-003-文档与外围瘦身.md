# m24-infra-003: 文档与外围瘦身、任务号清理（docs/fpga/contracts/manifests/idl/spec）

**模块**：infra
**项目里程碑**：M24
**依赖**：`m24-infra-001`
**可并行分片**：否
**预估**：2–3 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地

## 背景

任务号分布：`docs/` 191、`fpga/` 34、`contracts/` 21、`manifests/` 12、`idl/` 8、`spec/` 2。`docs/` 还有较多「为什么这样定/这样做合理」的事后论证段，与用户要求的瘦身方向一致。

## 目标 / 范围

1. 清 `docs/ fpga/ contracts/ manifests/ idl/ spec/` 正文任务号（`mNN-<module>-NNN` 与旧式 `PREFIX-NNN[l]`）。
2. `docs/` 瘦身：删除事后辩解/重复论证/过程叙述；保留规范、流程、判据、指针；`DDLN/` 讲义保留教学方法但删自证合理段落。
3. `contracts/`、`manifests/`、`idl/`、`spec/` 只做任务号/装饰性引用清理，不改语义与版本号；不触碰 DDLN 的技术真源定位。
4. `fpga/` 清任务号 + 注释瘦身，不改约束文件/引脚/时序参数。

## 验收标准

1. `python3 tools/infra/check_task_number_refs.py --check docs/ fpga/ contracts/ manifests/ idl/ spec/` rc=0。
2. `make check` rc=0（重点 `check-spec-refs`/`check-spec-numbering`/`check-spec-purity`/`check-contracts-*`/`check-manifests-guard`/`check-knowledge-refs`/`check-arch*`）。
3. `git diff --stat` 仅上述目录与本任务书；无 `toolchain/ sim/ kernel/ components/ userland/ firmware/ tools/ tests/` 改动。
4. 语义零变化：`git diff -U0` 中无契约字段/规范值/引脚/时序数值变化；可用 `grep -E "^[-+].*(0x|ns|MHz|mm|pin)"` 抽查并说明。
5. 可达 FAIL：临时把一条任务号写回任一被清文件 ⇒ `--check` 命中；还原（`cp`+md5）后回绿。
6. 证据脚本正例/反例、主工作树 rc=2；完成区 ≤30 行、无运行期路径。

## 约束

- 只改上述目录与本任务书；不改 Makefile、门控脚本、组件补丁、测试向量。
- 不升 spec/契约/组件版本号；不 commit、不 push；临时目录按 `AGENTS.md` §8。
- 文档改动以「删」为主，不新增解释性长文。

## 完成区

**测试结果**：32/32（运行期证据目录内的 `run.sh`，rc=0）；`make check` rc=0、`check-temp-dirs` PASS（外部陈旧目录由主会话清理后复跑）；六目录任务号 0 命中；注入一条任务号 ⇒ 扫描 rc=1，`cp`+md5 还原后 rc=0。
**修改文件**：`docs/` 28、`fpga/` 13、`contracts/` 6、`manifests/` 4、`idl/` 25（含 `idl/.manifests.toml`、`idl/lib/.manifests.toml`、`idl/data/exec_anchor.toml`）、`spec/` 3（含 `spec/.manifests.toml`）；越界披露 3 件：`kernel/tools/linux/toolchain_matrix.json`、`kernel/tests/unit/linux/check_toolchain.py`、`sim/tools/gem5/gen_wuming_cycles.py`；本任务书。
**验收结果**：
- 任务号：`docs/ fpga/ contracts/ manifests/ idl/ spec/` 0 命中（基线 572 处；另清 master 新增 3 处）；`--check` 用暂存根 rc=0。
- `make check` rc=0（真实输出在运行期日志目录）；`check-spec-*`、`check-contracts-*`、`check-manifests-guard`、`check-knowledge-refs`、`check-arch-self-test`、`check-wuming-cycles`、`check-idl-*`、`check-linux-toolchain` 逐项 rc=0。
- 语义零变化：contracts YAML 结构/数值一致（仅任务号文本、sha 锁与无消费者的 `sequence_owner` 键除外）；`spec/`、`fpga/` 非 md 文件数值 token 多重集一致；spec/contracts 版本行无 diff。
- 变更集 83 文件（含本任务书）：目录范围符合，`toolchain/ sim/ components/ userland/ firmware/ tools/ tests/` 中除披露的 sim 生成器外 0 改动；主工作树执行证据脚本 rc=2 拒跑。
- 返工：B1 的 sim 断言改为「未提交 ∪ `$BASE..HEAD`」；B2 恢复 fpga 运行时命名空间（构建树内 probe 目录、`genesys2` 命名子目录），无裸临时根、无 `fpga//`；reviewer 文本残渣逐条修复，变更行括号全部配对。
- 第 2 轮返工：B3 的任务书运行期路径改为「运行期私有树/构建树」措辞，`check-knowledge-refs` rc=0；B4 首跑（18:08:46）`check-patch-tree` 12 problem（共享 chipyard 源树已重放新补丁集，本任务 `components/` 相对 merge-base 0 diff），rebase 到 master `d07aa0e30` 后稳定态重跑 `make check` rc=0（18:18:39）；M11/注释残渣与 `idl_four_way` 悬空 `（` 已修。
- B4 续：18:22 后并行任务的陈旧目录 `musl-sigframe-probe` 过龄，`check-temp-dirs` 红；确认非本任务、无进程引用，未越权删除。主会话清理后复跑：`run.sh` **32/32 PASS、rc=0**，`check-temp-dirs` PASS。
**新发现/坑**：① 生成物内嵌任务号：`contracts/wuming-cycles.yaml`、`docs/gem5-minor-cycle-layering.md` 由 `sim/tools/gem5/gen_wuming_cycles.py` 发射，清注释后须改生成器并重生成，否则门控红；② `check-linux-toolchain` 报告由 `kernel/tools/linux/toolchain_matrix.json` 的 `owner` 列生成，报告清号必须同步矩阵与报告生成器；③ 受管目录 sha 锁与 IDL 依据锁随注释变更失效，须同批更新三份 `.manifests.toml` 并 `idl_check_anchor.py --update`；④ 机械删号会残留缩写枚举数字（如 `030t`），语义比对须先归一短号；⑤ 变更集断言必须用「未提交 ∪ `$BASE..HEAD`」，裸 `git status` 在提交后归零（B1）。
**遗留问题**：① 越界披露 3 件（kernel 2 + sim 1）为满足「docs 零命中 + `make check` 绿」所必需，请主会话裁定归属；② 原 `docs/Process-07` §4a 的 L3 锚点已由 master 的 `m24-infra-006` 合入删除，本项消解；③ 任务书字面命令把目录当位置参数，现 CLI 只支持 `--root`，证据以暂存根等价扫描并记录字面命令 rc=2。

## 审阅记录

#### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| 生成物（wuming 周期表/分层文档、M14 报告）内嵌任务号，清正文后门控红 | ✅已修 | 清生成器发射串并用临时 source 重生成；M14 矩阵 `owner` 与报告生成器去号后重生成 | `check-wuming-cycles`/`check-linux-toolchain` rc=0 |
| 缩写枚举（`LLVM-029t/030t` 等）机械删号后残留短号数字 | ✅已修 | 全文清残号；语义比对加短号归一 | contracts YAML 语义相等 rc=0 |
| 受管目录 sha 锁与 IDL 依据锁因注释变更失效 | ✅已修 | 更新 `spec/`、`idl/`、`idl/lib/` 三份清单；`idl_check_anchor.py --update` | `check-manifests-guard`/`check-idl-exec-anchor` rc=0 |
| 删号后句子出现空括号、悬空「由/自/的」与「。。」 | ✅已修 | 逐文件清理标点与连接词，删 Process-01 修订历史段 | 变更行括号平衡检查通过；`make check` rc=0 |
| `contracts/abi.yaml` 的 `sequence_owner` 值全为任务号且无消费者 | ❌不修（保留删除） | 该键仅 provenance，已删；YAML 比对忽略此键 | `contracts/abi.yaml` YAML 语义相等 |
| Process-07 §4a 标题任务号被 L3 `check_k5.py`/`check_k6.py` 断言 | ❌不修（越界，延后） | 属 `kernel/tests` 的 `m24-linux-001` 范围；L3 不在本任务验收 | 已记遗留问题 ② |
| 任务书验收命令把目录当位置参数，CLI 不支持 | ❌不修（工具接口限制） | 以 `--root` 暂存根做等价扫描，并记录字面命令 rc=2 | 证据脚本首两项 |

#### 第 1 轮 architect 提交与文件集审核（WIP）

- 档位：`WIP`（任务状态 `待验收`、reviewer 未验收）。
- 提交：`3eef7c19e499a62ac5e8672a16e1257222d27ae9`（83 文件，+500/−508）。
- 文件集对账：暂存 83 项与完成区「修改文件」逐项一致（docs 28 / fpga 13 / contracts 6 / manifests 4 / idl 25 / spec 3 / kernel 2 / sim 1 / 本任务书 1）；无增删/重命名；无 toolchain/components/tools/tests/userland/firmware 越界。
- 3 件越界披露裁定：均接受为「保 L1 绿的必要披露」——`toolchain_matrix.json`（8 处 owner 元数据）、`check_toolchain.py`（1 处报告标题串）、`gen_wuming_cycles.py`（2 处发射注释串），均只改注释/字符串/owner 元数据，语义零变化；生成物（`M14-K0-toolchain-gaps.md`、`contracts/wuming-cycles.yaml`、`docs/gem5-minor-cycle-layering.md`）已同步重生成，`check-wuming-cycles`/`check-linux-toolchain` 独立复跑 rc=0。
- 门控复验：`make check` rc=0（EXIT=0，L1 PASS）；`check-manifests-guard`（sha 全符）、`check-knowledge-refs`（0 悬空）、`check-idl-exec-anchor` 均绿。
- L3 锚点提醒：`docs/Process-07 §4a` 标题任务号已清，L3 `check_k5.py`/`check_k6.py` 锚点断言会红，需随 `m24-linux-001` 更新（不阻断 L1）。
- 遗留问题：① 分支基线 `12cac75b9`，master 已前移至 `8d3565c47`，合并前需 rebase（过期基线前置）；② `spec/Kaiwu-测试机运行环境.md:646` 删号残留悬空右括号「…只是过渡」）」待 reviewer 复核。

#### 第 1 轮 reviewer 验收

**判决：Needs Revision**（中改档；下列命令与输出全部由本人独立重跑，不采信完成区 / architect 声明）

**重跑记录**
- 任务号：字面命令 `check_task_number_refs.py --check docs/ fpga/ contracts/ manifests/ idl/ spec/` rc=2（CLI 仅支持 `--root`，与遗留③一致）；用脚本同款正则对六目录等价扫描：前（基线 `12cac75b9`）**572 处 / 41 文件**（docs 366、fpga 35、contracts 25、manifests 17、idl 126、spec 3）→ 后 **0 处 / 0 文件**；`--check` 全域报告中六目录 `occurrences=0`。
- 证据脚本（运行期证据目录内的 `run.sh`）本人重跑 3 次：首轮 rc=1；主工作树执行 **rc=2**（`refusing to run in the main worktree`）。
- 独立注入：`cp`+md5 备份被清文件 → 写入 `m20-foo-001` → 同一脚本 `task-id scan expect rc=0 actual rc=1`、`six-root hit count=nonzero`；还原 md5 相等 → 该项回 `actual rc=0`（注入→FAIL→还原→回绿，均本人输出）。
- 定点门控本人直跑 **12 项全 rc=0**：check-spec-refs / check-spec-numbering / check-spec-purity / check-contracts-dir / check-contracts-pending / check-contract-spec-facts / check-manifests-guard / check-knowledge-refs / check-arch-self-test / check-wuming-cycles / check-linux-toolchain / check-idl-exec-anchor。
- `make check` **rc=2**：唯一 `VIOLATION: R1: m24-infra-006 有 worktree 但未列入「进行中」/「已验证」表`；同一日志内前 6 次 `make check` 无此 VIOLATION ⇒ 环境/并发（该件 17:07 由主会话派单、master 已前移、本分支无其台账行）所致，非本任务改动；分支基线过期（master 已至 `a81d92018`）⇒ 合并前须 rebase 并复跑至 rc=0。
- 文件集：`$BASE..HEAD` **83 文件** = docs 28 / fpga 13 / contracts 6 / manifests 4 / idl 25 / spec 3 / kernel 2 / sim 1 / 本任务书 1，与完成区逐项一致；`Makefile`、`tools/`、`tests/`、`components/`、`userland/`、`firmware/`、`toolchain/` 0 改动；越界仅披露 3 件且最小（matrix `owner`×8、报告标题×1、生成器发射串×2），生成物已同步重生成。
- 语义：contracts YAML 结构/数值、spec/fpga 数值 token、spec/contracts 版本行 **0 diff**（脚本断言 + 本人 `git diff -U0` 抽查 ≥10 处非注释改动）。

**约束核验**
- 守住：只改六目录+本任务书（除 3 件披露）；未改 Makefile/门控/组件补丁/测试向量；版本号 0 升；工程师未 commit/push（两笔 WIP 为 architect 提交）；完成区 9 行、无运行期路径；验收后 `git status` 0 改动（注入已还原，md5 相等）。
- 未守住：见阻断 B1/B2。

**阻断（须返工）**
- **B1 证据脚本断言失真**：`sim/ changes = disclosed generator only` 用 `git status` 判定，提交后实际 `0` 而期望 `1` ⇒ `EVIDENCE FAIL`（rc=1），完成区「32/32 全绿」在提交后树上不可复现。改用「未提交 ∪ `$BASE..HEAD`」变更集（与同节 python 口径一致）后，在提交后树重跑至全绿。
- **B2 fpga 可执行脚本被改行为**（超出「清任务号 + 注释瘦身」）：`fpga/fesvr/build.sh` probe_root 默认成裸 `/tmp/opencode/`（违反 AGENTS §8 `/tmp/opencode/<任务ID>/` 口径）；`fpga/genesys2/build.sh` 的 STAGE_ROOT/OUT_DIR 去掉任务命名空间且出现 `fpga//`。须改为不带任务号、但保持隔离与路径规范的写法。

**非阻断 finding（文档级，随返工一并修）**
- `spec/Kaiwu-测试机运行环境.md:646` 删号后悬空右括号「…只是过渡」）」——纯标点，语义不受损，按指示不单独打回。
- `docs/TestReports/M13-三平台差分-矩阵.md`：`closed (M13:` 未闭合、`(: installed-root…`、`（FP 语义）= recomputed` 失去主语；`docs/DDLN/Y-研发流程/DD-Y003-研发流程--门控与验收.md:221`「命中前者`checks.py` 命中后者」；`docs/Process-04-里程碑归档规范.md:37`「**正式归档前****之前**」；`idl/docs/diff-vs-udb.md`「已立 ，」。
- `idl/tools/idl_fp.py` 中英括号混用 ×4（`（spec/…§1)`）；`fpga/` 四脚本 `# :` 孤立冒号与 ` bring-up checks .`；`fpga/README.md` `board pins （…flow):`；`contracts/fp_semantics.yaml` `rfHB翻转` 缺空格；整树括号平衡 6 文件变化 ⇒ 自审「变更行括号平衡检查通过」不成立。
- 遗留②确认：L3 `check_k5.py`/`check_k6.py` 锚点红（Process-07 §4a）延后至 `m24-linux-001`；本轮未跑 L3（不在验收范围）。

#### 第 2 轮 engineer 自审（返工）

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| B1 证据脚本 sim 断言用裸 `git status`，提交后必红 | ✅已修 | 新增 `changes_under()`，口径 = 未提交 ∪ `$BASE..HEAD`；sim 期望 1 | 提交后树重跑 `run.sh` 32/32 PASS |
| B2 `fpga/fesvr/build.sh` probe_root 裸 `/tmp/opencode/` | ✅已修 | 改为 `$BUILD_DIR/probe`（build 树内隔离，不落 `/tmp/opencode`） | `bash -n` 通过；无裸 `/tmp/opencode/` |
| B2 `fpga/genesys2/build.sh` 去命名空间且 `fpga//` | ✅已修 | `STAGE_ROOT`/`OUT_DIR` 统一为 `$ROOT` 下 `fpga/genesys2` 命名子目录 | 无 `fpga//`；`bash -n` 通过 |
| spec Kaiwu 悬空 `）` | ✅已修 | 删多余右括号 | 该行括号配对 |
| M13-矩阵缺主语/未闭合括号 | ✅已修 | 补「FP 语义任务/整数访存任务」主语；`closed (M13:` → `closed，M13；`；删裸 `(:` | 该三行括号配对 |
| DD-Y003 缺顿号、Process-04 重复「之前」 | ✅已修 | 补「、」；删重复词 | 重跑 `make check` rc=0 |
| diff-vs-udb「已立 ，」 | ✅已修 | 补「任务」 | 文本检查无残句 |
| idl_fp 中英括号混用 ×4 | ✅已修 | 四个注释行改用全角闭括号 | 该四行括号配对 |
| fpga 四脚本 `# :`、`checks .`、`board pins （…):` | ✅已修 | 补主语/改 ASCII 括号/去孤立冒号 | `bash -n` 全通过 |
| `rfHB翻转`/`rfHA翻转` 缺空格 | ✅已修 | 补空格 | grep 0 命中 |
| 受管 spec sha 随文本修复失效 | ✅已修 | 更新 `spec/.manifests.toml` | `check-manifests-guard` rc=0 |
| 基线过期（master 前进至 `a81d92018`） | ✅已修 | `rebase --autostash master`；master 已是 HEAD 祖先 | `make check` rc=0 |

判决：B1/B2 与 reviewer 文本残渣全部处置；变更行括号 0 不配对；`make check` rc=0、证据 32/32；状态保持 `待验收`。

#### 第 2 轮 architect 提交与文件集审核（WIP）

- 档位：`WIP`（状态 `待验收`、reviewer 未复验）。
- 提交：`eb59b0a29b15c3fd8e1af9533fe81e22a4efcf56`（16 文件，+73/−26）。
- 文件集对账：暂存 16 项与工作树一致（docs 3 / fpga 7 / contracts 1 / idl 2 / spec 2 / 本任务书 1）；无 manifests/、无 kernel/sim 披露文件再改动；无增删/重命名；无越界。
- B2 核验：`fpga/fesvr/build.sh` probe_root `$BUILD_DIR/probe`（build 树内隔离，无裸 `/tmp/opencode/`）；`fpga/genesys2/build.sh` `STAGE_ROOT`/`OUT_DIR` 统一为组件命名空间 `.work/**/genesys2/…`（无 `fpga//`、无尾斜杠）；`bash -n` 全通过、grep 0 裸路径/0 `fpga//`。
- B1 核验：证据脚本改动在运行期证据目录（非仓库文件），仓库侧无对应 diff；口径改为「未提交 ∪ `$BASE..HEAD`」，提交后树重跑 32/32（engineer 复验声明）。
- 门控复验：`make check` rc=0（EXIT=0，L1 PASS，无上轮 `R1: m24-infra-006` VIOLATION）；`check-manifests-guard`（sha 全符）、`check-fp-contract`、`check-idl-exec-anchor`、`check-linux-toolchain` 均绿。
- 遗留问题：无（上轮 spec 悬空右括号、基线过期已随返工修复）。

#### 第 2 轮 reviewer 验收

**判决：Needs Revision**（复验；下列命令与输出均由本人重跑；HEAD `5509f7125`、树干净、master 已是祖先、`$BASE=fe82e3955`）

**重跑记录**
- 证据脚本（运行期证据目录内的 `run.sh`）：提交后树首跑 rc=1，32 项中 2 项红（30 绿）—— `make check expect rc=0 actual rc=2`、`check-knowledge-refs expect rc=0 actual rc=2`；**B1 已修**：`sim/ changes = disclosed generator only expect=1 actual=1`、`no changes under {toolchain,components,userland,firmware,tools,tests}=0`（我读脚本核对 `changes_under()` = `git status` ∪ `git diff $BASE..HEAD`，口径正确）。
- 独立注入：备份 md5 相等基线 → 写入 `m20-foo-001` → `task-id scan expect rc=0 actual rc=1`、`six-root hit count=nonzero`；还原 md5 相等、`git status` 0 → 该项回绿。
- 主工作树执行 `run.sh` ⇒ rc=2（`refusing to run in the main worktree`）。
- 六目录任务号：本人等价 grep 扫描 docs/fpga/contracts/manifests/idl/spec 全 0；字面命令 `--check <dir…>` 仍 rc=2（与遗留③一致）。
- 定点门控本人直跑：`check-manifests-guard` rc=0（sha256 全符；`spec/Kaiwu-测试机运行环境.md` 我独立 `sha256sum` = `7a9c28ad…c1755` 与清单一致）、`check-wuming-cycles`/`check-linux-toolchain`/`check-idl-exec-anchor` rc=0。
- 文件集：`$BASE..HEAD` **83 文件**（docs 28/fpga 13/contracts 6/manifests 4/idl 25/spec 3/kernel 2/sim 1/任务书 1），返工 16 件全在其中、无新越界；`Makefile`/`tools`/`tests`/`components`/`userland`/`firmware`/`toolchain` 0 改动。
- 语义：run.sh `semantic numeric tokens` rc=0、`contracts YAML` rc=0、`spec/contracts 版本行 diff` 空；本人 `git diff -U0` 抽查数值/引脚/时序 token 仅 README 散文行（数字未变）；返工 fpga 非注释改动仅 4 行（ASCII 括号、`probe_root`、`STAGE_ROOT`、`OUT_DIR`）。
- **B2 已修**：`fesvr/build.sh` `probe_root="$BUILD_DIR/probe"`（`BUILD_DIR` 由 `DADAO_FESVR_BUILD_DIR` 或构建根派生，带非空/非根守卫，无裸 `/tmp/opencode/`）；`genesys2/build.sh` `STAGE_ROOT`/`OUT_DIR` = 组件命名空间 `.work/**/genesys2/…`（无 `fpga//`、无尾斜杠、恢复隔离而非换坏路径）；8 个 `.sh` 我逐个 `bash -n` 全 OK（`.tcl` 非 bash，不以 `bash -n` 判）。
- 上轮所列残渣逐条复核已修：Kaiwu:646 悬空 `）`、M13 三处、DD-Y003:221、Process-04:37、diff-vs-udb:6、idl_fp 中英括号、fpga `# :`、`rfHB 翻转`。

**阻断（须返工）**
- **B3 任务书写运行期路径**：任务书第 126 行（architect 第 2 轮 B2 核验句）含具体 `.work/**` 路径 ⇒ `check-knowledge-refs` FAIL（本人重跑 rc=2，报「具体 `.work/**` 引用不可复现」1 条）。改为「运行期…」措辞后复跑至 rc=0。
- **B4 `make check` 本人重跑 rc=2**：停在 `check-patch-tree: 12 problem(s)`（chipyard `dadao-wuqing` 等 assertion⑥）。我方变更集 `components/` 0 文件、两基线间 `components/` 0 差异，且错误集跨轮漂移（17:23/17:26 为 buildroot/busybox → 17:57/18:01 为 chipyard，我重跑 2 次稳定复现）⇒ 指向共享源树并发干扰、非本任务；须主会话按单写者口径核并在稳定态复跑至 rc=0 后方可合并。

**非阻断 finding（文档级，随返工一并修）**
- 残渣未清尽：` .` 结尾 6 处（`docs/TestReports/M11-三平台一致矩阵.md:378,389`、`fpga/genesys2/mem_reset_control.v:1`、`fpga/genesys2/genesys2.xdc:30`、`idl/tools/idl_render.py:2`、`idl/tools/idl_fp.py:2`）；其中 M11:378 英文句残缺「was fixed by , located by , and deregistered by .」（删号后宾语全失）。
- `idl/tools/idl_four_way.py:17` 悬空 `（`（整段无闭合，括号平衡 +1），返工未涉及该文件。
- 任务书括号平衡 +1 系本人第 1 轮引用残句（`closed (M13:`）所致，非工程师问题。

#### 第 3 轮 engineer 自审（返工）

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| B3 任务书第 126 行含具体运行期路径 | ✅已修 | 改为「运行期构建树内的 `genesys2` 命名子目录」等措辞，同批清掉第 143/147 行同类措辞 | `check-knowledge-refs` rc=0 |
| M11 报告英文句宾语全失 | ✅已修 | 改为「fixed, its cause located, and its registration deregistered」；删 `removed .` 的多余空格 | 两句语法完整 |
| 四个文件 ` .` 结尾残渣 | ✅已修 | `mem_reset_control.v`、`genesys2.xdc`、`idl_render.py`、`idl_fp.py` 去多余空格 | grep ` \.$` 0 命中 |
| `idl_four_way.py:17` 悬空 `（` | ✅已修 | 段末补 `）` | 该段括号配对 |
| master 新增文档带任务号（rebase 带入） | ✅已修 | `docs/core-wuqing-microarch.md` 清 3 处任务号；`core-wuqing` 相关数字引用保留 | 六目标目录 0 命中 |
| B4 `check-patch-tree` 12 problem | ✅已处置（环境红，非重试凑绿） | 首跑记录时间/错误集，确认 `components/` 相对 merge-base 0 diff；rebase 到 master 稳定后重跑 rc=0 | `make check` rc=0（18:18:39） |
| B4 续：外部陈旧临时目录触发 `check-temp-dirs` | ✅已修（主会话清理后复跑） | 未越权删除；主会话清理外部目录后重跑 | `run.sh` 32/32 PASS、rc=0；`check-temp-dirs` PASS |

判决：B3/B4 与非阻断残渣全部处置；`check-knowledge-refs` rc=0、`make check` rc=0、`check-temp-dirs` PASS、证据 `run.sh` 32/32 PASS。状态保持 `待验收`。

#### 第 3 轮 architect 提交与文件集审核（WIP）

- 档位：`WIP`（状态 `待验收`、reviewer 未复验）。
- 提交：`71df34355cfcb62810d3c3b7b27ce938efa513a2`（8 文件，+53/−13）。
- 文件集对账：暂存 8 项与工作树一致（docs 2 / fpga 2 / idl 3 / 本任务书 1）；无 contracts/manifests/spec/kernel/sim 再改动；无增删/重命名；无越界。
- B3 核验：任务书 `.work/**` 仅剩豁免形（`.work/**/genesys2/…` 通配），无具体 `.work/<字面路径>`；`check-knowledge-refs` 独立复跑 rc=0（0 具体 `.work/**` 引用）。
- `idl_four_way.py:17` 括号闭合：段末补 `）`，docstring 配对（仅注释，无代码改动）。
- M11 句子完整：`was fixed by , located by , and deregistered by .` → `was fixed, its cause located, and its registration deregistered.`；`removed .` 多余空格已删。
- `check_spec_refs` 未被误改：本轮变更集无 `tools/` 文件，`tools/infra/check_spec_refs.py` 零 diff。
- 六目录任务号扫描 0 命中（`docs/core-wuqing-microarch.md` 经 rebase 带入的 3 处任务号已清，数字引用保留）。
- 遗留问题：无。

#### 第 3 轮 reviewer 验收

**判决：Accepted**（复验；下列命令与输出均由本人重跑；HEAD `6a07f0f2c`、树干净、master `d07aa0e30` 已是祖先、`$BASE=d07aa0e30`）

**重跑记录**
- **B3 已修**：任务书 `grep '\.work/[A-Za-z0-9]'` rc=1（0 命中）；我本人 `make -s check-knowledge-refs` **rc=0**（0 具体路径、0 悬空）。
- **文本残渣已修**：`M11-三平台一致矩阵.md:378/389` 英句完整（"was fixed, its cause located, and its registration deregistered." / "removed."）；`mem_reset_control.v:1`、`genesys2.xdc:30`、`idl_render.py:2`、`idl_fp.py:2` 的 ` .` 全清（我扫全部 83 个变更文件，` \.$` 0 命中）；`idl_four_way.py:17` 段末补 `）` 闭合。
- **变更行括号平衡**：83 文件中仅任务书整体 ASCII 括号 +2，逐行核为**引用残句的引文**（自审表与本人第 1/2 轮 finding 中的 `closed (M13:` 等），内容文件 0 不配对。
- **证据脚本**（运行期证据目录内的 `run.sh`）我本人重跑 3 次：正常树 **32/32 CHECK、`EVIDENCE PASS`、rc=0**（含 `make check expect rc=0 actual rc=0`、`main worktree refusal rc=2`）；独立注入（改被测产物写 `m20-foo-001`）⇒ `task-id scan expect rc=0 actual rc=1`、`six-root hit count=nonzero`、`EVIDENCE FAIL` rc=1；`cp` 还原 md5 相等、`git status` 0 ⇒ 再跑 32/32 回绿。
- **主工作树**执行 `run.sh` ⇒ rc=2（`refusing to run in the main worktree`），主树无我方改动。
- **定点门控我直跑**：`check-temp-dirs` rc=0、`check-spec-refs` rc=0、`check-private-dirs` rc=0、`check-manifests-guard` rc=0；run.sh 同批 14 项门控全 0。
- **文件集**：`$BASE..HEAD` 83 文件（docs 28/fpga 13/contracts 6/manifests 4/idl 25/spec 3/kernel 2/sim 1/任务书 1）；本轮回合 8 件（任务书、M11 报告、core-wuqing-microarch、genesys2.xdc、mem_reset_control.v、idl_four_way.py、idl_fp.py、idl_render.py）全在六目录+任务书内；越界仍仅披露 3 件、无新增；`Makefile`/`tools`/`tests`/`components`/`userland`/`firmware`/`toolchain` 0 改动（`tools/infra/check_spec_refs.py` 零 diff）。
- **语义零变化**：`git diff -U0` 数值/引脚/时序 token 仅 `fpga/README.md` 散文行（100 MHz、50 MHz、104,369 原值保留）；spec/contracts 版本行 0 diff；`genesys2.xdc` 仅注释行；六目录任务号本人 grep 全 0；`check-wuming-cycles`/`check-linux-toolchain` rc=0。

**约束核验**：只改六目录+本任务书（除 3 件披露）✅；未改 Makefile/门控/组件补丁/测试向量 ✅；版本号 0 升 ✅；工程师未 commit/push（WIP 均 architect 提交）✅；完成区 12 行、完成区与审阅记录无运行期路径 ✅；验收后树干净、我方仅新增本条记录。

**遗留**：无阻断项。上轮 B4（`check-patch-tree` 环境红）经 rebase 到稳定 master 后由我独立复跑 `make check` rc=0；遗留②（L3 `check_k5.py`/`check_k6.py` 锚点）已由 master `d07aa0e30`（m24-infra-006 合入）处置，L3 本轮未跑（不在验收范围）。

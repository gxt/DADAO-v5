# m24-chipyard-001: chipyard 瘦身与任务号清理（hdl/chipyard）

**模块**：chipyard
**项目里程碑**：M24
**依赖**：`m24-infra-001`、`m23-hdl-001`；**派单时机**：`m23-hdl-001` 验收后**立刻派**（用户 2026-12-13 裁定）；届时若仍有其它会话在改 chipyard，先与其错开共享源树/补丁集，必要时 stacked 等待，不得双写
**可并行分片**：否（同一组件补丁集）
**预估**：6–10 h
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**执行环境**：本地

## 背景

`hdl/chipyard/patches/**` 任务号约 477 处（RTL、generator、decode、配置与测试 harness），部分注释是「为什么这样实现/与 wuming 一致」的论证。补丁禁手改，须私有树重导出。

## 目标 / 范围

1. `private_source.sh chipyard m24-chipyard-001` → 源码内清任务号 + 按判据瘦身注释 → `make_patch` 重导出。
2. 覆盖 `patches/**` 与 `series`；不改 RTL 逻辑、参数、配置类名、decode 表、内存映射、时序约束。
3. 补丁改动后：`check-patch-tree` 0 problem；主会话合并后 `replay_source.sh chipyard`；重建 WumingTiny/Vast（elaborate + Verilator 所需目标）；跑代表集冒烟（`tests/inst` 代表镜像或既有 chipyard 回归最小集）。

## 验收标准

1. `python3 tools/infra/check_task_number_refs.py --check hdl/chipyard/` rc=0；前后计数。
2. `make check-patch-tree` chipyard 段 0 problem；`series` 与补丁一一对应。
3. 重建：`make build-chipyard`（或本仓等价的 elaborate/Verilator 目标）rc=0；产物 mtime 新于改动。
4. 冒烟：代表集/最小回归 rc=0，PASS 数与改动前一致（记录命令与计数；慢例可抽代表集并说明）。
5. 语义零变化：`git diff` 仅注释/任务号与本任务书；`git diff -U0` 无 Scala/RTL 逻辑行变化（或逐条说明）。
6. 可达 FAIL：私有树临时改注释为代码改动 ⇒ 构建/冒烟红；`cp`+md5 还原后回绿。证据脚本正例/反例、主工作树 rc=2。
7. 完成区 ≤30 行、无运行期路径。

## 约束

- 只改 `hdl/chipyard/**` 与本任务书；不碰 `tools/`、`tests/`、其它组件、spec/契约。
- 共享源树只读；补丁必须 `make_patch` 导出；不 commit、不 push；临时目录按 `AGENTS.md` §8。
- RTL 改动只允许注释；任何逻辑变更立即停下返回主会话裁定。

## 完成区

**测试结果**：7 条验收逐条实跑（证据脚本默认段与 `--inject` 段均 rc=0）：① `check_task_number_refs --check hdl/chipyard/` rc=0，改动前 640 处 → 0（`changelog.md` 按规则豁免）；② 私有树源下 `check-patch-tree` = 13 个补丁集 544 份、0 problem（顶层 61 + testchipip 3）；③ Tiny/Vast 私有树 `make -C sims/verilator CONFIG=… -j32` rc=0、elaboration `%Error`=0；④ Tiny 代表集 6/6、Vast `arch-ptw-006`（3 槽）/`arch-hart-004`（25 槽）PASS；⑤ 语义零变化：私有树与改动前共享树逐文件比较 64 个文件 / 753 对改动行，代码部分零变化；⑥ 注入 `WumingALU` 的 `ADD128_U` 低半 `+0`→`+1` ⇒ 重建 rc=0 后 `add.uo_rrrr_rd` FAIL（0 B、rc=1），`cp`+md5（`24f35a4c…` 前后一致）还原重建后回绿；⑦ 完成区不超过 20 行、无运行期路径。
**修改文件**：`hdl/chipyard/patches/**`（顶层 61 份中 50 份重写 + testchipip `uart.cc.patch`）、`hdl/chipyard/README.md`、`hdl/chipyard/chipyard-diff-vs-rocket.md`、`hdl/chipyard/changelog.md`（M24 条目）、本任务书。`series`（两级）与 `hdl/.manifests.toml` 不变。
**验收结果**：`check-index-blobs` rc=0；`check_component_changelog` rc=0；变更集 55 项全部落在 `hdl/chipyard/**` 与本任务书内；`make_patch.py` 首轮 50 written / 11 unchanged（顶层）+ 1 / 2（子模块）；订正第二处旧路径后复跑 1 written / 60 unchanged。
**新发现/坑**：
- 本版 chipyard 无 `make verilog`；构建入口是 `sims/verilator` 下的 `make CONFIG=…`。私有树首次构建需复用共享树的 `.sbt`/`.ivy2`，`.conda-env` 是到共享 conda 环境的软链；克隆的 `.git/info/exclude` 需自行补 `.conda-env` 行，否则 E1 判脏。
- `check-milestones-fresh` 当前只红在 `m23-sdd-001`（异地任务有 worktree 未进台账），与本任务无关。
- 三个 BootROM 文本 hex 的头部注释由 `tools/testcases/arch/build_*.py` 生成；只改入库 hex 是治标，重生成会把任务号带回来（生成器不在本任务范围）。
- 注释校对用「共享树 vs 私有树逐对比较、去掉 `//`/`#` 后代码部分相等」，比直接看补丁 diff 稳（补丁带 `index` 行与 hunk 头，逐行配对会错位）。
**遗留问题**：
- README 仍残留 1 处不带 `m` 前缀的 `019`（`hdl/chipyard/README.md:522`），扫描器不命中；彻底清需按文意重写。
- `hdl/tools/chipyard/**`、`firmware/`、`tools/testcases/` 侧同批注释未改（不在本任务范围）。
- 未发现 `m23-hdl-001` 迁移遗留的旧路径；`DadaoConfigs.scala` 注释里一处 `components/chipyard/README.md` 已改为 `hdl/chipyard/README.md`。

## 审阅记录

### 第 1 轮 engineer 自审

- 逐行复查 50 份重写补丁的源码差异：改动的 753 对行全部是注释（脚本 `code` 部分零差异），唯一带代码的行是 `WumingCore.atDemand` 的行尾注释，代码文本未动。
- 复查 §9：删去「为什么这样实现/此前如何」的历史叙述与任务号；保留 spec/contract 指针、不变量、硬件/ABI 约束与踩坑事实。未新增辩解型注释。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| 首轮批量替换的正则未分组，`(id` 后随文字时吞掉左括号与 id、留下 `)`（WumingCore 首段） | ✅已修 | 用 `git archive` 导出基线副本覆盖回该文件，改用非捕获分组的规则重做 | 重做后逐行核对 0 处异常；注释校对 753 对 0 非注释差异 |
| `WumingRegFile` 一处 4 空格缩进的 `(m19-chipyard-027)` 首轮漏改 | ✅已修 | 单独替换该行 | `check_task_number_refs --check hdl/chipyard/` rc=0 |
| 首轮 README 机械替换出现「由 负责 / 归 」断句 | ✅已修 | 恢复备份后改为逐条精确替换，再复查断句 | 全文复查无 `（ ）`/「由 ，」类残留 |
| 注入首版改 `ADD_U` 未命中 `add.uo_rrrr_rd`（该例走 128 位路径），冒烟仍绿 | ✅已修 | 改注入 `ADD128_U` 低半 | 注入段 `INJECT build rc=0 smoke rc=1`、还原后 rc=0 |
| `DadaoConfigs.scala` 注释引用迁移前的 `components/chipyard/README.md` | ✅已修 | 改为 `hdl/chipyard/README.md` | 全仓 grep `components/chipyard` 在补丁内 0 命中 |
| BootROM hex 头注释由生成器产出 | ⏸延后 | 只改入库 hex | 记入「遗留问题」，交 tools 模块批 |

### 提交记录（architect，WIP 档）

- 档位：`WIP:`（状态 `待验收`、reviewer 未验收）。
- commit：`2c42a154bcaa9ef9b01014ff458f4fe75ae68f3c`（`WIP: m24-chipyard-001 chipyard 瘦身与任务号清理`）。
- 文件集对账：55 项全部落在 `hdl/chipyard/**` 与本任务书内，与完成区「修改文件」逐项一致；无 `hdl/tools/**`、`hdl/.manifests.toml`、`tools/`、`tests/`、`spec/`、`Makefile` 越界；无新增/删除/改名（全为 M）；变更目录无 `.manifests.toml`，`make check-manifests-guard` PASS。
- diff 性质：doc 三件为去任务号/修失效路径的改写；补丁 51 份为注释瘦身与任务号清除（抽样核对 WumingALU 等，代码逻辑行零变化；补丁内 grep 残留任务号 0 命中）。
- 遗留判断：接受并登记（README 裸三位号 `012`–`015` 等、BootROM hex 头由 `hdl/tools` 生成器产出），不阻断；交后续批。

### 第 1 轮 reviewer 验收（HDL 档，独立重跑，不采信完成区）

- **文件集**：`git show --stat 2c42a154b` = 55 files（51 patch + 3 md + 本任务书）；`BASE=fcbf410a2`，`git diff --name-only $BASE..HEAD` = 55，越界 0（`grep -v -E '^(hdl/chipyard/|\.tao/tasks/chipyard/m24-chipyard-001)'` 空）；`git cat-file -t 2c42a154bcaa9ef9b01014ff458f4fe75ae68f3c` = commit。
- **任务号**：`check_task_number_refs --check hdl/chipyard/` rc=0；对 BASE 快照跑同命令 = `hdl files=52 occurrences=640` rc=1 ⇒ **640→0 属实**。README 裸三位号实测仅 `README.md:522`「承接 019 遗留①」1 处（见 finding ①）。
- **输入绑定**：`DADAO_SOURCE_ROOT=<运行期私有源树根> make check-patch-tree` rc=0（`13 patch set(s), 544 patches OK`，chipyard 61 + testchipip 3 全过 apply ⑦⑧⑨）；`make check-index-blobs` rc=0（399 new-file OK / 145 skipped）；`make check-source-state` rc=0（`chipyard: OK HEAD=df796baa9238 count=1 clean=True expected=1 content=OK` = manifest base `0acc1e1d` + 1）；工具链与 BootROM md5 与证据日志逐项相同（`qemu 4e7770bd…`、`llvm-mc f44a0b21…`、`ld.lld 923d1ad8…`、`bootrom 83fbe572…`）。
- **证据脚本**：主工作树执行运行期证据目录内的 `run.sh` ⇒ `refusing to run in the main worktree` rc=2（仅跑这一次）；任务树重跑默认段 ⇒ rc=0，9/9 RESULT PASS。
- **抽样（reviewer 自选，非 engineer 指定）**：Tiny `div.uo_orrr_rd`、`clmul.o_rrrr_rd`、`sub.so_rrrr_rd`，Vast `arch-time-001 umon` —— 私有 sim 全 rc=0/PASS，与改前共享 sim 输出 `cmp` 逐字节同（md5 `c4de4482…`、`928b8199…`、`cea877ab…`、`6b5b04fd…`）。
- **语义**：51 份改动补丁（50 顶层 + 1 testchipip）去 `//`/`#` 后代码流比对 `compared pairs=15339, non_comment=0`；`@@` 头计数自洽 `hunk-header mismatches=0`；`README.md`/`chipyard-diff-vs-rocket.md` 中 `components/chipyard` 0 命中，`DadaoConfigs.scala.patch` 两处旧路径已改 `hdl/chipyard/README.md`；新增行无任务号、无辩解型句子（`ISS-*` 引用集合与 BASE 完全相同，未新增）。
- **反例注入（reviewer 独立，改被测产物后重跑同一脚本）**：私有树 `WumingALU.scala` 的 `SUB128_S` 低半 `subS(63,0)`→`subS(63,1)`（注入前 `cp` 备份 + md5 `24f35a4c…`）⇒ `make CONFIG=WumingTinyConfig -j32` rc=0 后 `sub.so_rrrr_rd` `[FAIL] … 0 B rc=1`；同一 `run.sh` 在注入态 rc=1（`patch-tree problems=1`、`comment-only FAIL`）；`cp` 还原 md5 相等 ⇒ 重建 rc=0、`[PASS]`、`run.sh` rc=0（9/9 PASS），私有树 `git status` 回 0 行、`--source-state` 回 E1。
- **`make check`** rc=2，仅红 `check-patch-tree`：51 条 `assertion ⑨` 全为 chipyard（共享源树仍是改前补丁集，合并后 `replay_source.sh chipyard` 消解），前序 `manifest-check`/`validate-vectors`/`check-spec-drift` 均 PASS；同命令指私有树 0 problem ⇒ 归因共享树未 replay，非本交付缺陷。`make check-component-changelog`、`make check-manifests-guard` rc=0。
- **约束核验**：只改 `hdl/chipyard/**` 与本任务书 ✓；共享源树全程只读（注入只落私有树）✓；RTL 仅注释（代码流 0 差异）✓；验收前后 `git status --porcelain -uall` 均 0 行、变更集 55 项与完成区「修改文件」逐项一致 ✓；任务书无运行期路径、完成区 16 行 ✓；未 commit、未 push ✓。
- **finding（文档级，不阻断）**：① 遗留条称 README 残留 `012`–`015`/`016/017`/`019`/`020`，实测仅 1 处 `019`；② 完成区未登记 51 份补丁 md5，无法按 md5 对账，等价性改由 index-blobs + apply ⑦⑧⑨ + `content=OK` 绑定；③ `run.sh` 的 `TINY_IDS` 无减法例——注入 64 位 `SUB_S` 时冒烟仍绿（脚本靠 patch-tree/comment-only 抓红，FAIL 路径可达），建议补 `sub.o_orrr_bbd`；④ 分支 `HEAD..master`=5，合并前须 rebase；⑤ 同源重建 sim 二进制 md5 与证据日志值不同（`abd4255f…` vs `2092555dee…`），按「独立构建不保证逐字节相同」以测试输出逐字节判等价。
- **判决：Accepted** —— 快检查全量重跑 + 长跑证据「输入绑定 / 随机抽样 / 独立反例注入」三条全过；全量复跑按 `AGENTS §4` 交 `longrace`。

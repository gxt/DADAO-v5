# m20-infra-013: 节点就绪与二进制等价性验证（L3 扇出前置）

**模块**：infra
**项目里程碑**：M20
**依赖**：无（只读主控机 master 产物；不改组件）
**可并行分片**：否（同改各节点仓库）
**预估**：0.5–1 天
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：主控机 + 7 台节点

## 背景（用户 2026-11-30 裁定）

`m20-infra-012`（L2/L3 纳入 gem5/chipyard、L3 扇出到节点、主控机 30 min 内出结果）需要一个**可复用的节点底座**。用户要求：节点仓库**定期同步**（里程碑 / `/complete` 前必做），并且「8 台机器软件平台一致 ⇒ 允许直接拷贝现成二进制，但**必须先用 md5 + 单例冒烟证明等价**」。

现码实测（2026-11-30，勿重复查证）：

- 8 台 = 主控机 + 7 节点：`tao-clab` 64 核、`server207`/`server208` 64 核、`ics150/160/170/180` 各 40 核、`zzx-NF5280` 16 核；均 `loadavg < 1`、可用内存 61–123 G；
- 7 台仓库都停在 `913ec827`（落后 master）；**都已有 `gem5.opt`**；
- chipyard 只有 `simulator-chipyard.harness-WumingTinyConfig`（11-09/11-14 旧构建），**没有 Vast**；`zzx-NF5280` 连 Tiny 都没有；
- 节点**无 JDK**、`ics*` 无外网；主控机有 JDK 且已产出 Tiny/Vast 两个二进制（约 11.6 MB / 12.9 MB）。

## 目标

1. **逐节点同步仓库到 master**（`make sync-node-repo` 或等价脚本），判据是「任务所需文件内容一致」，不是 HEAD 相等；节点落后/不可达 ⇒ rc≠0。
2. **工具链与产物对齐**：`install-host`（或同步安装根）+ `sync_node_artifacts.sh`，对齐 qemu / gem5 / chipyard / llvm 的 md5。
3. **二进制等价性验证**（本件的核心，三步缺一不可）：
   - ① 每个目标二进制 `md5sum` 与主控机一致；
   - ② 该节点跑 **3 例最小冒烟**：chipyard Tiny 一例、chipyard Vast 一例、gem5 SE 一例；与主控机**同例逐行/逐字节**一致；
   - ③ 全过 ⇒ 判该二进制可复用；任一不过 ⇒ **该节点重建或重新同步后重测**，不得假定可用。
4. **产出复用结论**：逐节点 × 逐二进制给出「可复用 / 须重建」，失败的给出「须重建清单 + 单台实测耗时」。

## 验收（逐条贴真实 rc/输出）

1. 7 节点 `git rev-parse HEAD` 与目标一致、`git status` 干净；`install-host`（或同步安装根）rc=0。
2. 7 节点 × {qemu, gem5, chipyard Tiny, chipyard Vast, llvm} 的 `md5sum` 表，与主控机逐项比对（贴表）。
3. 每节点 3 例冒烟：贴「节点输出 vs 主控机输出」的 `diff`（应为空）与 rc；三类平台各至少一例。
4. 复用结论表：逐节点逐二进制「可复用 / 须重建 + 理由」；若须重建，给单台耗时实测。
5. **注入**：故意把某节点的一个二进制换成本地旧构建（或改一个字节）⇒ ① 的 md5 判据或 ② 的冒烟 diff 必须变红；`cp`+md5 还原 ⇒ 回绿。
6. 全流程**不改主控机仓库**（`git status` 干净）、不动 `components/**`、spec/契约零改动；日志与中转文件落 `.work/`（主控机）与节点仓库内，禁 `/tmp`。
7. 证据 `run.sh`（在主控机执行；节点操作经脚本封装，可重跑）。

## 约束

独立 worktree（分支 = `m20-infra-013`）；不提交 git；不改组件/引擎/spec；节点只读主控机产物、不向主控机写；还原一律 `cp`+md5；完成区 ≤30 行、无运行期路径；新 issue 用 `ISS-m20-140`–`149`；`JOBS` 按 3/4 规则。

## 完成区

**测试结果**：`run.sh --all` **rc=0**（22/22 checks 为 `--all` 中 verify 阶段累计数，全程终值 26）；md5 **77/77**；7 节点 × 4 冒烟 **全部逐字节/逐行一致**；注入 **4/4**（红→回绿）。
**修改文件**：除本任务书外无 tracked 改动（主工作树 `git status` 空）；新增运行期证据目录（`run.sh`/`sync_artifacts.sh`/`node_smoke.sh` 及 `reports/`、`logs/`、`nodes/`、`ref/`、`old-binaries/`）；节点侧仅备份目录（旧 chipyard 二进制+md5）与 `<repo>/.work/source/chipyard/.conda-env/{riscv-tools/lib,lib}`（harness 运行库）。
**验收结果**：
- ① 7 节点 `HEAD=6be6b216`（本次 sync 时的 master）且 `dirty=0`；安装根经 rsync 对齐（`sync_artifacts: PASS`，等价 `install-host`）；抽验 `clang/llvm-mc --version` 与主控机逐字一致（clang 23.1.3 / `d25ea118…`）。
- ② md5：qemu `34ce3010…`、gem5 `620924a4…`、Tiny `cc197a0d…`、Vast `3e80e4b5…`、llvm（clang `c8822c4d…`/lld/llc/objdump/mc/nm/readelf）7 节点逐项与主控机相同（表见 `reports/md5.tsv`）。
- ③ 冒烟（每节点 4 例，覆盖 qemu/gem5/chipyard 三类平台）：Tiny `ld.o_rrii_ra`（semiout `ad08a9f5…`、SYS_EXIT cycle=72280）、Vast `arch-time-001/TMODE=3`（semiout `6b5b04fd…`、cycle=126289）、gem5-SE `musl_smoke.elf`（`hi`）、QEMU-system Tiny 同 Tiny 输入；`diff` 全为空（`reports/`、`nodes/<host>/`）。
- ④ 复用表：11 类 × 7 节点 **全部「可复用」、须重建 0**（`reports/reuse.md`）。
- ⑤ 注入（`server207`）：Vast 追加 1 字节 ⇒ md5 变红（`3e80…≠4846…`），`cp` 还原 ⇒ 回绿；截断节点 Tiny 输入 ⇒ 冒烟 diff 变红，还原 ⇒ 回绿。
- ⑥ 主控机仓库/`components/**`/spec/契约零改动；日志与中转均落 `.work/` 与节点仓库内。
- ⑦ 证据：`run.sh --sync|--prepare|--verify|--inject|--all`（主工作树执行 rc=2）。
- 计时（单台 14 G 安装根+产物）：`ics150–180` 约 **8–9 min**；`server207/208` 约 **61 min**；`zzx-NF5280` 约 **65 min**（含 1 次 libatomic 符号链接顺序重试）；整体 22:25→23:33。
**新发现/坑**：① chipyard harness 的 RPATH 烧死主控机绝对路径，节点缺 `libriscv.so`/`libdramsim.so` 会 rc=127（`libatomic.so.1` 实测 server207/zzx/ics150 系统库均可解析，为一致性仍随 `.conda-env` 一并同步）——须把三库放 `<repo>/.work/source/chipyard/.conda-env/{riscv-tools/lib,lib}` 并由驱动设 `LD_LIBRARY_PATH`（现有 `chipyard_engine.default_env` 正读该路径，属**绕过**非修复），而 `sync_node_artifacts.sh` 不同步这三库、也不同步 Vast 二进制（已立 `ISS-m20-140`）；② 仿真器会读 stdin，`ssh 'bash -s' < 脚本` 时须给每条仿真命令 `</dev/null`，否则吞掉脚本后半段；③ `rsync` 逐件同步 `libatomic.so.1` 符号链接须在目标文件之后（已修）；④ 反向隧道节点约 4 MB/s、ics 内网约 27–70 MB/s，L3 同步窗口按此估；⑤ 任务期间 master 连续前进（4adbd7c7→ba4f807c→c064d752→6be6b216），已按「sync 时刻 master」钉住并在报告记录。
**遗留问题**：① 复核期间（12-01 00:41/00:45）主控机 gem5/llvm 被并发会话重建（m20-linux-007 `build-mc` 与 llvm 重放），节点仍是 11-30 产物 ⇒ md5 表退化为 **21/77**、「77/77 可复用」结论已过期；**主会话合并后须重跑 `run.sh --all` 同步再刷新复用表**（不凑绿、不代同步）。② node 侧 `LD_LIBRARY_PATH` 与「把 3 个运行库（含 Vast）纳入 `sync_node_artifacts.sh`」交 `m20-infra-012`/后续 infra 任务，已立 `ISS-m20-140`。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| `ssh 'bash -s' < node_smoke.sh` 时 chipyard 仿真器读走 stdin，脚本后半段被吞（bogus EOF line 36） | ✅已修 | 4 条仿真命令加 `</dev/null` | 7 节点 4 例全跑完并 `SAME` |
| `sync_artifacts.sh` 备份段 `<<EOS </dev/null` 覆盖 heredoc ⇒ 备份静默空转 | ✅已修 | 去掉多余的 `</dev/null`；备份改为只复制旧 chipyard 二进制、工具链只记 md5 | 节点备份目录有旧 Tiny+md5；主控运行期证据目录 `old-binaries/` 另存 3 份旧构建 |
| `libatomic.so.1` 符号链接先于目标文件同步 ⇒ `zzx` md5 MISMATCH | ✅已修 | 目标文件 `.1.2.0` 排到 `.1` 之前 | `zzx` 重试 `sync_artifacts: PASS` |
| 任务期间 master 快进，若按实时 master 判会误红 | ✅已修 | sync 后把本次 master 写入 `target-commit`，verify 以之为准 | `target-commit=6be6b216`，7 节点一致 |
| 旧 chipyard 二进制备份风险（ics160/170/180 已被覆盖前未备份） | ✅已处置 | 从仍持有旧构建的 server207 备份取回并另存主控运行期证据目录 `old-binaries/`；记录原 md5 | `TinyConfig-*` 三份 md5 = `079ae015…`/`ac35dffb…` |
| 探针曾用 `/tmp/opencode` 中转（任务禁 `/tmp`） | ✅已清理 | 删除临时探针文件；后续全部落 `.work/` | 证据目录无 `/tmp` 引用 |

判决：全部 finding 已修，状态 `待验收`。

### 第 1 轮 reviewer 验收（2026-12-01 00:29–01:14，中改档）

**重跑记录（全部为本人执行的命令与真实输出，不采信完成区）**
1. 主工作树执行运行期证据 `run.sh --verify` ⇒ `run.sh: refusing to run in the main worktree`（报主工作树仓库根路径），`EXIT=2`（仓库根判据可达）。
2. 任务 worktree `run.sh --verify`（00:32–00:41）⇒ `md5 aligned 77/77`、7 节点 `HEAD=6be6b216ac… dirty=0`、7×4 冒烟全 `SAME`、`VERIFY: PASS (18 checks)`、`EXIT=0`（real 9m10s）——完成区「77/77 + 逐节点 4 例一致」独立复现。
3. 抽 3 台 ssh（server207 / ics150 / zzx-NF5280）：`git rev-parse HEAD` 全 `6be6b216accd70…`、`git status --porcelain -uall | wc -l` = 0；抽 2 台（server207 / ics160）× 5 件（qemu、gem5、Tiny、Vast、clang）md5 与主控机逐项相同（`34ce3010…`/`620924a4…`/`cc197a0d…`/`3e80e4b5…`/`c8822c4d…`）。
4. 注入①（本人）：server207 Vast 追加 1 字节（`3e80e4b5…`→`48465574…`）⇒ 重跑同一 `run.sh --verify` ⇒ `MISMATCH vast …48465574…`、`[FAIL] md5 aligned 50/77`、`VERIFY: FAIL (1/18 checks)`、`EXIT=1`；`cp -a` 还原后 md5 回 `3e80e4b5…`，末轮重跑无 `MISMATCH vast` ⇒ 回绿（本人重跑 3 次：绿 → 注入红 → 还原，计数 1 次环境重试见第 6 条）。
5. 注入②（本人，独立于脚本）：截断节点 Tiny 输入（`1a4535d5…`）⇒ `node_smoke.sh tiny` 打 `tiny rc=1`、`tiny.log` md5 `a26238b0…` ≠ 主控 `9eeb54b2…`（`run.sh` 的 `cmp` + `rc=[1-9]` 断言可达红）；`cp` 还原（`373a518e…`）后 `tiny rc=0`、`tiny.log` md5 = 主控 ⇒ 回绿。
6. 环境干扰（并发、非交付物缺陷，记录不掩盖）：末轮 01:01–01:10 `EXIT=1`，唯一红是 `md5 aligned 21/77`——主控 `gem5.opt`（mtime 00:41:05）与工具链 8 件（mtime 00:45:47）被并发会话重建（主工作树 `git status` 仍 0 行，为未跟踪构建产物），节点仍是 11-30 12:45 的产物 ⇒ gem5×7 + llvm×7 = 56 格红；同轮 7 节点 4 例冒烟仍全 `SAME`、17/18 checks PASS。须主会话重跑同步后复用表才有效（不凑绿、不代同步）。

**约束核验**
- 主工作树 `git status --porcelain -uall` = 0 行，`components|spec|.tao/contracts` 变更 0；任务 worktree 仅任务书 1 行改动 ⇒ 主控机未被污染、组件/spec/契约零改动 ✓
- 证据脚本（`run.sh`/`sync_artifacts.sh`/`node_smoke.sh`）`/tmp` 引用 grep = 0；抽 2 台节点 `/tmp` 无本任务残留；中转与产物均落运行期证据目录与节点仓库 ✓
- 脚本审核：仓库根判据（主树 rc=2 实测）✓；md5 / 冒烟 / 注入三条断言均有可达 FAIL（本人注入实测红）✓；77 = 7×11 现场比对、无写死计数 ✓；未改 spec / 测试 / 断言凑绿 ✓
- 备份核验：节点侧备份旧 Tiny md5 = `079ae015…`（server207、ics160 实测）、Vast 标注 `no-old-vast-build`；主控 `old-binaries/` 三份 = `079ae015…`/`079ae015…`/`ac35dffb…`，与文件名及完成区记录一致 ✓
- RPATH 缺口属实：`readelf -d` 显示 harness `RPATH` 烧死主控机仓库绝对路径（指向主控机 conda 库目录），节点无该路径；无 `LD_LIBRARY_PATH` 时 `ldd` 报 `libriscv.so => not found`、`libdramsim.so => not found`；`chipyard_engine.default_env` 确读 `.conda-env/{riscv-tools/lib,lib}` ⇒ 现状是**绕过**非修复；`tools/infra/sync_node_artifacts.sh` 同步清单对三库 0 命中（也不同步 Vast 二进制）⇒ 新节点会再踩

**发现（不阻断，交 architect 收尾）**
- F1（文档口径）完成区坑①「节点缺 `libatomic.so.1`」不准确：server207/zzx/ics150 的 `ldd` 均解析到系统 `/lib/x86_64-linux-gnu/libatomic.so.1`；真正 not found 的只有 libriscv/libdramsim。
- F2（建议立 `ISS-m20-140`）标题：**`sync_node_artifacts.sh` 未同步 chipyard harness 运行库与 Vast，harness RPATH 烧死主控机绝对路径 ⇒ 新节点 rc=127**；证据 = `readelf -d` RPATH + 节点 `ldd` not found + 同步清单 grep 0 命中。
- F3（环境）主控 gem5/llvm 重放后未回同步节点，「77/77 可复用」结论已过期，须重跑同步再刷新复用表。
- F4（笔误级）完成区「22/22 checks」是 `--all` 中 verify 阶段累计数（终值 26）；本人单跑 `--verify` 为 18 checks。

**判决：Accepted**——验收命令在本人重跑下通过（77/77、7 节点就绪、冒烟逐字节一致、注入红→回绿），硬约束无违反；F1–F4 不构成阻断，终审与同步回补由 architect / 主会话处置。

# m20-infra-015: 节点 gem5 源重同步与重建（ISS-m20-133；Vivado 节点让路）

**模块**：infra
**项目里程碑**：M20
**依赖**：`m20-infra-013`（节点就绪基座）
**可并行分片**：是（按节点）
**预估**：1–2 h（4 台并行；Vivado 节点按空闲窗口）
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：主控机发起，节点执行

## 背景（用户 2026-12-01 授权）

`m20-infra-012` 的 L3 扇出在 server207 上实测 gem5 格 `rc=2`：节点 gem5 源树缺 `fs.py --cpu-type` 补丁（`ISS-m20-133`）。用户已授权「node sync/rebuild 该做就做」，但明确：**三台带 Vivado 的节点（`server207`、`server208`、`zzx-NF5280`）应优先满足 M19 需求**。

## 目标

1. **优先 4 台非 Vivado 节点**（`ics150/160/170/180`）：`sync_node_repo --reset-components`（gem5）→ `replay_source.sh gem5` → `build-gem5` → `sync_node_artifacts.sh`；判据：`gem5.opt` md5 与主控一致 + 1 例 gem5 FS / 1 例 gem5 SE 冒烟与主控逐行一致。
2. **Vivado 节点（207/208/zzx）**：**只在 `loadavg < 4`、无 `vivado`/`xsim` 进程且 M19 无在跑任务时**才做同步；一旦发现 M19 负载或 Vivado 进程，**立刻让路并记录跳过原因**，不得抢占。
3. 产出逐节点表：同步/重建是否完成、md5、冒烟 diff、跳过原因（Vivado 节点）。

## 验收

1. `ics150–180` 全部：md5 一致、两例冒烟一致、`git -C .work/source/gem5 status --porcelain` 为空。
2. Vivado 3 台：给出「已同步 / 因 M19 或 Vivado 让路（附 `loadavg` 与进程证据）」的逐台结论。
3. 注入：把某节点 gem5.opt 换旧版 ⇒ md5 或冒烟必须红；`cp`+md5 还原回绿。
4. 不改主控仓库、不改 `components/**`；节点只读主控产物；日志走 `.work/`；禁 `/tmp`。
5. 清理只按自己的 PID/进程组，**禁 `pkill -f` / `pgrep -f | xargs kill`**。

## 约束

独立 worktree（分支 = `m20-infra-015`）；不提交 git；还原 `cp`+md5；完成区 ≤30 行、无运行期路径；新 issue 用 `ISS-m20-180`–`189`。

## 审阅记录

### 第 1 轮 engineer 自审

- 逐文件审查范围：本任务只改任务书；`git status` 仅任务书一项，`components/`、`spec/`、`manifests/`、根仓库源码零改动。
- 逻辑核对：核心判据均取自「节点实跑」而非推断——`fs.py` 的 `--cpu-type` 命中数（10）、`git -C .work/source/gem5 status --porcelain` 为空、`gem5.opt` md5、FS result.json + 结果行、SE 日志逐字节；7/7 节点全绿。
- 证据脚本审查：`run.sh --verify` 逐项打印期望/实际/rc，任一失败非零退出；`--inject` 有两条可达 FAIL（md5 追加字节、截断 SE 输入）且 `cp`+md5 还原回绿；主工作树执行 rc=2；脚本自检 `bash -n` 通过。
- 并发/纪律核对：Vivado 三台仅 `replay_source.sh gem5` + `build-gem5`，未跑 `--reset-components`；chipyard 用 sync 前/后快照（HEAD/dirty/sims-verilator mtime）证明未动；清理按自身 PID，无 `pkill -f`；未用 `/tmp`。
- 发现并已修：① `verify_host` 漏 `local host` 致 unbound variable；② `check_smokes` 未先跑 node_smoke；③ 证据脚本并发写同名 artifacts 日志（zzx 覆盖 208 日志，已改按 host 命名）；④ Vivado 节点未预置冒烟输入（已补 rsync 入 `--sync`）。
- 判决：全部 finding 已修；无未处置项，状态转 `待验收`。

### 第 1 轮 reviewer 验收

- **重跑（全部本机实跑，仓库根相对路径，rc 取被检命令自身）**：
  - 运行期证据目录内 `run.sh --verify` → `VERIFY: PASS (38 checks)` rc=0（wall 3 m 09 s；日志计 38 个 `[PASS]`、0 个 `[FAIL]`，逐台 HEAD=`4fdcf139…`、md5 `765491eb…`、FS/SE 一致、chipyard 快照相同）。
  - 在主工作树执行同一脚本 → rc=2 `refusing to run in the main worktree`（ISS-left-019 判据成立）；`bash -n run.sh` rc=0。
- **抽 3 台 ssh 实测**（`ics150`/`server207`/`zzx-NF5280`）：`gem5.opt` md5 均 `765491ebdd3303bac2fb5dd4bff5adca`；`git -C .work/source/gem5 status --porcelain` 均 0 行；`fs.py` `--cpu-type` 均 10 处。
- **chipyard 未改**：`server207=497e6d0`、`server208=ded3f4d`、`zzx-NF5280=c8b5f1e`，`status --porcelain` 均 0 行（与完成区所报逐台一致）；ics150=`128c5da`、ics160=`b6539ce`（最后提交 2026-11-11，本件未碰）。主控 `.work/source/gem5` 亦 0 行。
- **冒烟等价（独立复现，不采信其 ref）**：我自跑主控 FS+SE → fs result 行 `add.uw_orrr_rd.S … 检查点 14 / 112 B`、`fs-result.json` md5 `33c02bbf…`、`se.log` md5 `189a23d3…`，与它 ref 的 `cmp` 完全相同；自跑 ics150 同两例 → `fs-result.json`/`se.log`/FS 结果行与我的主控输出 `cmp` 全部相同（`rc=0`/`rc=0`）。
- **注入（我自做，server207，`cp` 备份 + md5）**：gem5.opt 追加 1 字节 ⇒ md5 `f77ed7f4…` ≠ `765491eb…` ⇒ `run.sh --verify server207` → `VERIFY: FAIL (1/6 checks)` rc=1（`md5 MISMATCH` 行真实）；`cp` 还原 md5 回 `765491eb…`、备份已删 ⇒ 复跑 rc=0。截断 `se_smoke.elf` 至 512 B ⇒ `se rc!=0` + `SE log DIFF` → FAIL rc=1；还原后 rc=0。我的两处备份均已删除。
- **主控未污染**：主工作树 `git status --porcelain -uall` = 0 行；本件分支仅任务书 1 个文件改动（审阅记录前后 `git status` 均为该 1 项）；`components/`、`spec/` 自派单起零改动（`4fdcf139`→HEAD 的非文档改动只有主会话自己的 `sync_node_artifacts` 补丁与 issues 计数）。证据脚本内无 `/tmp`、无 `pkill`/`pgrep|xargs`。
- **ISS-m20-180 核对**：残留 `clang.tmp.2851671` 实存（本会话早前 `ls -lS` 见 2525798400 B、mtime 11-22），现 `bin/` 内 `*tmp*` = 0；issue 已 `closed`、`resolved_by` 主会话，`a1c5373` 同时加 `--exclude='*.tmp.*'` ⇒ 描述与事实一致（2.4 vs 完成区 2.5 GB 仅单位口径，同一文件），不重开。
- **findings（不阻断，收尾处置）**：① `run.sh --inject` 还原后不删备份，ics150 残留 `gem5.opt.inj-bak` 737 MB + `se_smoke.elf.inj-bak` 14 KB（已实查存在）——收尾前 `rm`；② 节点 HEAD 停 `4fdcf139`，master 已到 `9f7378b4d`（本件完成后前进，含主会话两笔非文档改动），下一件真 L3 派单前须先重同步；③ 完成区「2.5 GB」与 issue「2.4 GB」单位口径不一（文档级）。
- **判决**：**Accepted**——验收命令在我自己的重跑下全绿（38/38、rc=0），抽 3 台 md5/源树/补丁与 7 台报告一致，冒烟由我独立重跑逐字节复现，两条注入均「红→`cp`+md5→绿」由我复核，主控与组件零污染，Vivado 三台「只做 gem5、chipyard 未动」有前后快照与探测证据支撑；findings ①–③ 交 architect 收尾处置。

## 完成区

**测试结果**：7/7 节点 replay+build PASS；`run.sh --verify` 38/38 检查 PASS（HEAD 全部 `4fdcf139…`、gem5 源树 clean、fs.py 补丁命中、md5 `765491eb…`、FS/SE 冒烟一致）；`--inject` 4/4 PASS；主工作树执行 rc=2。
**修改文件**：仅本任务书（状态 + 审阅记录 + 完成区）。未改 `components/**`、`spec/`、契约、`manifests/`；证据脚本与逐节点表在运行期证据目录。
**验收结果**：`VERIFY: PASS (38 checks)` rc=0（7 台逐台输出 HEAD/md5/FS/SE）；`run.sh --inject` rc=0；`sync_node_artifacts: PASS`；节点自建 md5 与主控不同（构建路径差异），同步后统一。
**新发现/坑**：① 期间 master 两次前移（`985650fbe→e4af65dc→4fdcf139`，均只动 `.tao/`），收尾统一重同步到 `4fdcf139` 再验；之后又到 `12cb98787`（仅 `.tao/`+`docs/`，非文档改动 0）。② 主控工具链 04:19 重建，节点 00:45 的 clang/lld/llc 已旧，`sync_node_artifacts` 每台传约 14 GB。③ 主控 `cross-toolchain/bin` 残留 `2525798400 B`（约 2.35 GiB）的 `clang.tmp.<pid>`（11-22 安装中断遗留），被一并同步，Vivado 节点每台多约 7 min——建议登记 `ISS-m20-180`（清理并给 sync 加临时文件排除）。④ Vivado 三台仅 `replay_source.sh gem5`+`build-gem5`，未 reset/写 chipyard；源树 HEAD/dirty 前后相同（zzx 的 `generated-src` 目录 mtime 在 09:49 CST 变动但内部 0 文件更新，非本件命令所致）。⑤ 节点 `build-gem5` 产物 md5 必与主控不同，md5 判据只能由产物同步满足。
**收尾清理清单**：`run.sh --inject` 后须删 `*.inj-bak`（reviewer 注入备份残留 ics150 的 `gem5.opt.inj-bak` 737 MB + `se_smoke.elf.inj-bak` 14 KB 已由主会话清理）。
**遗留问题**：无本件未完成项；节点 HEAD 停在 `4fdcf139`、master 已前进，下一件真 L3 派单前须重同步（handoff）；`ISS-m20-180` 仅建议登记，不在本件修复范围。


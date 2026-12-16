# m24-chipyard-002: WuqingMdu FP 加减乘等待误用 fpDivLatency（待裁定）

**模块**：chipyard
**项目里程碑**：M24
**依赖**：无
**可并行分片**：否（`hdl/chipyard/patches/**` 单写者）
**预估**：待裁（A 方案含 RTL 改动/重建/275 镜像重标，预估 6–12 h；B 方案仅文档口径，预估 1–2 h）
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**执行环境**：本地（chipyard 私有源树）

## 背景

来源：`m21-chipyard-062` 归档任务书「待裁定」与「遗留问题」；证据与代码位置如下：

- `hdl/chipyard/patches/generators/dadao-wuqing/src/main/scala/wuqing/WuqingMdu.scala.patch` 的 `fpWait`：非浅层、非 FMA 的 FP 操作取 `fpLat = Mux(ib.isFo, fpDivFo, fpDivFt)`；`fpAddMulLatency = 9` 仅声明、未参与等待计数（各 FP 加减乘与 `ftdiv`/`fodiv` 同等待）。
- 实测证据（最终 275 镜像 `WuqingTinyTraceConfig`，见 `docs/core-wuqing-cycle-model.md` §2.5）：`ftadd`/`ftsub`/`ftmul` `first_write` 最小 34（中位 36，n=25/18/15）；`foadd`/`fosub`/`fomul` 最小 63（中位 65，n=26/18/15）；与 `ftdiv`/`fodiv` 同值；wuming 模型 B4 的 FP 加减乘为 7。

## 用户裁定（2026-12-16）

**选 A：修 RTL。** `WuqingMdu` 的 FP 加减乘 `fpWait` 改走独立加法/乘法等待参数 `fpAddMulLatency`（不再误用 `fpDivLatency`；FMA 保持 `fmaLatency`，DIV/ROOT/REM 保持 `fpDivLatency`，浅层 FP 操作保持 `fpShallowLat`）；不改功能数据通路/运算本身。

`fpAddMulLatency` 的预期值需核定：当前源码声明 `9`，`docs/core-wuming-cycle-model.md` §3 B4 的 wuming 参考值为 7，且 wuqing WB 结果队列实测偏置为 +2；由实现按 RTL 结构/重标实测核定最终取值并在完成区记录依据（不得从 gem5/QEMU 反填）。

改后重跑 `WuqingTinyTraceConfig` 275 镜像重标，同步 `docs/core-wuqing-cycle-model.md` §2/§2.5/§3/附录 与 `docs/core-wuqing-microarch.md` §1.3/§7（含删除「FP 加减乘等待走 fpDivLatency」旧偏差说明），chipyard 补丁走私有树 `private_source.sh` → `make_patch` 重导出、重建，补 275 镜像功能签名不变（只改等待拍数）与注入/还原证据。

## 目标 / 范围（按用户裁定分支执行）

1. 按选定分支改 RTL 或文档/口径；不得从 gem5/QEMU 反填周期。
2. 不改 `sdd/spec/`、`sdd/contracts/` 语义/版本号。
3. 若改 RTL：补丁经私有树修改 + `make_patch` 重导出；`check-patch-tree` chipyard 段 0 problem；重建 `WuqingTinyTraceConfig` 与 275 镜像重标（记录样本/中位/最小）；同步周期模型册与微架构册；注入反例 + `cp`+md5 还原回绿。
4. 若选 B：仅更新 `docs/core-wuqing-cycle-model.md` §2.5/相关偏差说明与 `docs/core-wuqing-microarch.md` 口径（不含新数字/不造事实），跑文档/知识门控。
5. 证据脚本落运行期证据目录 `run.sh`：正例 rc=0、反例可达 FAIL、`cp`+md5 还原、变更集 = 未提交 ∪ `$BASE..HEAD`、主工作树 rc=2。

## 验收标准（按选定分支）

- A：RTL 补丁重导出、`check-patch-tree` 0 problem、重建与 275 镜像重标完成、文档同步、注入/还原绿、相关门控 rc=0。
- B：文档修改与实测证据一致、`check-knowledge-refs`/`check-task-number-refs`/`check-dirs`/`check-manifests-guard` rc=0、`make check` 记录基线红归因。
- 均：完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮自审。

## 约束

- 只改 `hdl/chipyard/**` 与/或 `docs/core-wuqing-*.md` + 本任务书；不改 `sdd/spec/`、`sdd/contracts/`；不 commit、不 push；临时目录按 `AGENTS.md` §8。
- 共享源树只读；chipyard 补丁必须 `make_patch` 导出，不手改。

## 完成区

**测试结果**：运行期证据目录内的 `run.sh` 默认段 `RESULT: pass=26 fail=0` rc=0；注入段 `INJECT RESULT: pass=16 fail=0` rc=0（注入恢复 `fpDivLatency` 误用→重建→275 镜像重标红：S16b `first_write` 34/63/65、总 span 3507716、解码 537679、25 项检查 FAIL；`cp`+md5 `159eeb29…` 还原重建后回绿：11/13/13、3503093、537680、0 fail）。275/275 功能签名对旧 wuqing 基线与 wuming golden 在默认/注入/还原三段均 0 failing。`make check` rc=2 基线红仅 `check-patch-tree` assertions ⑥⑨（共享源树未 replay 新补丁，私有树 0 problem），其余门控 rc=0。
**修改文件**：`hdl/chipyard/patches/generators/dadao-wuqing/src/main/scala/wuqing/WuqingMdu.scala.patch`、`hdl/chipyard/changelog.md`（M24 条目）、`docs/core-wuqing-cycle-model.md`、`docs/core-wuqing-microarch.md`、本任务书。
**验收结果**：`fpWait` 对 FP 加减乘走 `fpAddMulLatency=9`（= wuming B4 7 + wuqing 发射到结果寄存偏置 2，与 `WuqingParams` 及其余 FP 常量同口径），FMA 保持 `fmaLatency`、DIV/ROOT/REM 保持 `fpDivLatency`、浅层保持 `fpShallowLat`，数据通路未改。275 镜像重标：`ftadd`/`ftsub`/`ftmul`/`foadd`/`fosub`/`fomul` 的 `latency` 均 13/11–13，n=25/18/15/26/18/15，`first_write` 最小 11、中位 13（n=117）；`gap` 依次 13/8–13/28、13/8–13/20、13/9–13/17、13/9–13/28、13/9–13/20、13/8–13/17；旧值 `ft*` 36/34–36、`fo*` 65/63–65。总 span 3507716→3503093（仅 6 镜像 span 变化：−620/−420/−359/−1404/−988/−832，其余 269 不变），解码 537679→537680（`ftsub` `SYS_EXIT` 后 1 条未退休 EX，退休数不变），平均 CPI 6.524→6.515；CPI 分布 min 6.327/p25 6.408/中位 6.457/p75 6.512/max 12.756/均值 6.515（旧中位 6.459/p75 6.524/均值 6.523）。文档 §2/§2.5/§3/附录 与 §1.3/§6.3/§7（S16b 9/11/+2）同步、旧偏差说明删除。私有树 `check-patch-tree` 14 补丁集 553 patches OK 0 problem、source-state chipyard base+1 clean content=OK、`make_patch` 0 written（3 集合）、changelog/index-blobs/manifests-guard/knowledge-refs/dirs/task-number-refs 全 rc=0；`sdd/` 0 改。
**新发现/坑**：① `fpAddMulLatency=9` 依据：wuming B4 7 + wuqing 发射到结果寄存偏置 2（与 `mulLatency`/`divLatency`/`fpDivLatency`/`fmaLatency`/`fpCvtLatency`/`fpClassLatency`/`fpShortLatency` 全部同 +2 口径），新结构实测 `first_write=参数+WB 结果队列偏置 2=11`。② `ftsub_orrr_rf` 多 1 条未退休 `trace-ex`（`SYS_EXIT` 后主机退出竞态），故解码总数 +1，功能签名未变（§1.1/§4 已注明）。③ `make check` 基线红仅共享树未 replay，合并后需 `replay_source.sh chipyard`。④ 证据脚本用纯 Python 线性插值分位数（conda python 无 numpy）。
**遗留问题**：无功能/数据遗留；私有源树保留供复核与门控重跑（合并后清理）；`make check` 基线红按上归因；`check-temp-dirs` 另报非本任务 `m24-gem5-004-review` 临时目录（本任务临时目录已清，未删他人物）。

## 审阅记录

### 第 1 轮 engineer 自审

**方式**：自主逐行审查（`WuqingMdu` patch 2 处改动、4 份文档同步、证据脚本与注入/还原）。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| 初版 `run.sh` 默认段构建 tag `build-trace` 与 relabel 读取的 elab 日志名不一致，relabel 报文件缺失 | ✅已修 | 默认构建 tag 改 `default`，日志与检查路径同步 | 默认段 `RESULT: pass=26 fail=0`、rc=0 |
| 初版 scope 正则 `hdl/chipyard/` 未带 `.*`，合法 hdl 文件被判越界 | ✅已修 | 正则改 `hdl/chipyard/.*` | 默认段 scope PASS；变更集全在任务范围 |
| 初版 relabel baseline 回归块在 `per_id_out` 构造前引用，脚本崩溃 | ✅已修 | 该块移到输出构造之后 | 默认/注入 relabel 正常落 JSON，默认 0 fail |
| 注入段 conda python 无 numpy 致 `p25` 为 None 崩溃 | ✅已修 | 分位数改纯 Python 线性插值（与 numpy percentile 同式） | 注入段 relabel 输出 25 项 FAIL、还原段 0 fail |
| 文档 §2.5 初版仍保留「旧误用…已作废」句，可能被读作旧偏差残留 | ✅已修 | 删除旧值/旧误用句，仅保留现行参数口径 | `cycle §2.5 no old deviation` 全 PASS；附录 263 行 0 diff |
| `fpAddMulLatency` 取值需按 RTL 结构核定（7 或 9） | ✅已修（核定=9） | 核对 `WuqingParams`/`WuqingMdu` 全部常量相对 wuming B4/B5 均 +2：9=7+2；实测 `first_write`=11 | 275 重标 S16b 11/13；§2.2/§1.3/§7 同步，relabel PASS |
| `ftsub_orrr_rf` 解码 n 由 1932→1933 疑似功能变化 | ❌不修（非缺陷） | 核对为 `SYS_EXIT` 后 1 条未退休 EX（`trace-ex` 尾记录），退休数、签名、退出码全同 | 275/275 签名 vs 旧 wuqing/wuming 各 0 failing；§1.1/§4 注明 |

#### 提交审计（architect，2026-12-16）

档位：**WIP**（状态「待验收」，reviewer 未验收）。提交 `a8242c71e`（`WIP: m24-chipyard-002 WuqingMdu FP 等待参数修复与 275 镜像重标`），5 文件、+62/−38。

文件集对账：`git status -uall --short` 恰 5 项 = 完成区「修改文件」5 项，逐项一致——本任务书 + `hdl/chipyard/patches/generators/dadao-wuqing/src/main/scala/wuqing/WuqingMdu.scala.patch` + `hdl/chipyard/changelog.md` + `docs/core-wuqing-cycle-model.md` + `docs/core-wuqing-microarch.md`。无漏提/多提/越界；无 `sdd/**` 改动；`hdl/chipyard/series` 未变；受管目录（`hdl/`、`.tao/` 有 `.manifests.toml`，均 `recursive=false` 且无逐文件清单覆盖这 5 路径）无新增/删除/改名，无需清单更新。

diff 性质：RTL 补丁仅 `fpWait` 对 FP 加减乘改走 `fpAddMulLatency`（原误用 `fpDivLatency`）+ 注释，`fpAddMulLatency=9` 值不变、数据通路未改；`docs`/`changelog`/任务书为新实测同步（ft/ft 11/13、span 3503093、解码 537680、CPI 6.515）。

#### 第 1 轮 reviewer 验收

**判决：Accepted**（2026-12-16，reviewer 独立重跑，不采信完成区）

**文件集**：`git show --stat a8242c71e` = 5 项（WuqingMdu.scala.patch、changelog.md、cycle-model、microarch、任务书），+62/−38；`git diff 589a1e54..HEAD --stat` 同 5 项；`git status -uall` 仅任务书未提交（architect 审计追加行）；无 `sdd/**`、无越界；`hdl/chipyard/series` 未变。

**RTL 补丁**：`check-patch-tree` 14 补丁集 553 patches OK rc=0；`--source-state` chipyard OK HEAD=9e20b02cbebf count=1 clean=True content=OK rc=0；`make_patch` 0 written（65+3+1 unchanged）rc=0；patch 提取 793 行与私有树 `WuqingMdu.scala` 逐字节一致；`fpWait` 仅 ADD/SUB/MUL 走 `fpAddMulLatency`，FMA/DIV/ROOT/REM/浅层保持原参数，数据通路未改。`fpAddMulLatency=9` = wuming B4 7 + 2，与 `fpCvtLatency=7`/`fpClassLatency=4`/`fpShortLatency=3` 同 +2 口径，实测 `first_write` min=11=9+2 自洽。

**275 重标**：`default-relabel.log` 全 rc=0；`cycle-record.json` 现场求和 span=3503093/instr=537680 与记录一致；S16b n=117 min=11 median=13 max=13；逐 id ftadd/ftsub/ftmul/foadd/fosub/fomul latency 13/11–13、gap 13/8–13/28 等与文档附录逐项一致；CPI 分布 min 6.327/p25 6.408/中位 6.457/p75 6.512/max 12.756/均值 6.515 现场重算一致；仅 6 镜像 span 变化（−620/−420/−359/−1404/−988/−832，合计 −4623），仅 `ftsub_orrr_rf` n 1932→1933（+1 未退休 trace-ex，§1.1/§4 已注明）。

**功能签名**：`compare_signatures.py` 对 wuqing 基线与 wuming golden 各 275 images 0 failing rc=0。

**注入/还原**：注入恢复 `fpDivLatency` 误用→重建→重标 26 项 FAIL（S16b 34/63/65、span 3507716、instr 537679）；`cp`+md5 `159eeb29…` 还原重建后回绿（11/13/13、3503093、537680、0 fail）；私有树 diff 空。

**门控**：check-component-changelog/index-blobs/manifests-guard/knowledge-refs/dirs/task-number-refs 全 rc=0；`make check` rc=2 基线红仅 check-patch-tree assertions ⑥⑨（共享源树未 replay，私有树 0 problem），其余全 PASS。

**主工作树拒跑**：`bash run.sh` 在 `/mnt/tao/DADAO-v5` 执行 rc=2（refusing to run in the main worktree）。

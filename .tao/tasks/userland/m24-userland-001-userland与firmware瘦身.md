# m24-userland-001: userland 与 firmware 瘦身、任务号清理

**模块**：userland
**项目里程碑**：M24
**依赖**：`m24-infra-001`
**可并行分片**：否
**预估**：2–4 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地

## 背景

`userland/` 任务号约 99 处（含 Buildroot external、busybox 补丁、镜像配方），`firmware/` 约 31 处（BootROM/hmon 源与构建脚本）。补丁（buildroot/busybox）禁手改，须私有树重导出；firmware 为仓内源码直接改。

## 目标 / 范围

1. `userland/**`：脚本/配方/文档清任务号 + 按判据瘦身注释；`userland/buildroot/patches`、`userland/busybox/patches` 走 `private_source.sh <comp> m24-userland-001` + `make_patch` 重导出。
2. `firmware/**`：清任务号 + 瘦身注释；不改 BootROM 布局、地址、权限、启动 ABI。
3. 不改包清单、镜像配方语义、`defconfig`、SD 布局。
4. 补丁改动后：`check-patch-tree` 0 problem；重建受影响组件/镜像；跑最小冒烟（minifs 启动或既有 userland 检查目标）。

## 验收标准

1. `python3 tools/infra/check_task_number_refs.py --check userland/ firmware/` rc=0；前后计数。
2. `make check-patch-tree` buildroot/busybox 段 0 problem；`series` 与补丁一致。
3. 重建：受影响镜像/固件构建目标 rc=0；`firmware` 构建产物与改动前一致（布局/大小在既有约束内）。
4. 冒烟：既有 minifs/userland 最小目标 rc=0，PASS 数与改动前一致。
5. 语义零变化：`git diff` 仅注释/任务号与本任务书；`git diff -U0` 无配方/地址/权限行变化（或逐条说明）。
6. 可达 FAIL：临时改错 1 处期望/地址 ⇒ 冒烟红；`cp`+md5 还原后回绿。证据脚本正例/反例、主工作树 rc=2。
7. 完成区 ≤30 行、无运行期路径。

## 约束

- 只改 `userland/**`、`firmware/**` 与本任务书；不碰 `toolchain/ sim/ kernel/ components/ tools/ tests/ docs/`、spec/契约。
- 共享源树只读；补丁必须 `make_patch` 导出；不 commit、不 push；临时目录按 `AGENTS.md` §8。

## 完成区

**测试结果**：通过 27/27（运行期证据目录内的 `run.sh`，默认段 + 独立注入段）；userland/firmware 任务号 161→17（17 处均在 `changelog.md`、按规则豁免；非 changelog 可比口径 144→0）；busybox/bootrom/minifs/rootfs 重建全 rc=0；`check-userland` 冒烟 PASS=22 FAIL=0。
**修改文件**：`firmware/**` 13 文件；`userland/**` 33 文件（含 8 个补丁经私有源树 `make_patch` 重导出）；本任务书。
**验收结果**：
- 任务号门控：任务书写的 `--check userland/ firmware/` 当前 CLI 不接受位置参数（工具归 `tools/`，由 infra-002 补），本任务用等价 `--root` 扫描根校验；rc=0；BASE 现场统计 161 处 → 现 17（全在 `changelog.md`，豁免）/ 非 changelog 144→0；全仓 `--all` 中两目录（豁免后）occurrences=0。
- 补丁：私有源根 `check-patch-tree` rc=0（buildroot 18 / busybox 3 patch，0 problem）；`make_patch` 复导出 0 written（补丁==私有源）。
- 重建：busybox 产物 sha256 与改动前全等；bootrom 三镜像 payload 与 chipyard 入库 hex 解码逐字节相同（8 KiB/64 KiB/64 KiB）；minifs cpio 仅 `/init` 注释行不同；rootfs 全量重建 rc=0，manifest 仅 4 个 overlay 文件（`init`、`etc/init.d/rcS`、`etc/fstab`、`etc/profile`）的注释行变化。
- 冒烟/反例：`check-userland`（user-qemu，2 负载）PASS=22 FAIL=0；APPLETS 注入不存在 applet ⇒ 构建 rc=1、`cp`+md5 还原 ⇒ rc=0；门控注入任务号 ⇒ rc=1、删除 ⇒ rc=0；主工作树执行 `run.sh` ⇒ rc=2。
- 语义/变更集：`{git status -uall}` ∪ `{git diff --name-only $BASE..HEAD}` 排序去重后与 47 文件期望集全等（含本任务书），非注释 diff 仅枚举的字符串/导入/补丁 index 行；临时放一个范围外未跟踪文件 ⇒ rc=1 且点名，删除后回绿。
- 默认共享源根 `check-patch-tree` rc=2（12 problem，均为本任务 8 补丁与未合并共享树的漂移），合并期 `replay_source.sh` 后复跑。
**新发现/坑**：① `userland/busybox/build.py` 在基线即坏（`from tools.infra import build_musl` 指向已迁走的模块，`make build-busybox` ImportError），改为 `toolchain.tools.infra` 后重建成功且二进制不变（必要修复，已披露）；② busybox 的 `libbb/Kbuild.src`、`libbb/const_hack.c` 补丁 index 新哈希库内陈旧，`make_patch` 按实际内容重算（仅 index 行变化）；③ 生成 hex 头部含任务号，清号只改 hex 注释文本、payload 不变（以 chipyard 入库 hex 解码作独立对照）；④ `check_userland.py` 的 `--image-dir` 不带动 `--sd`，私有重建冒烟须显式传 `--sd`；⑤ 默认 `check-patch-tree` 红是「补丁已改、共享树未 replay」，非本任务缺陷。
**遗留问题**：① 合并时需 `replay_source.sh buildroot`、`busybox` 更新共享源树，默认 `check-patch-tree` 才回绿；② `components/chipyard/**/bootrom*.hex` 头部仍留旧任务号与旧路径（范围外；payload 与新固件一致，下次重出资源时随之更新）；③ 私有源树与构建树暂留供复核重跑 `run.sh`，验收后由主会话清理。

## 审阅记录

#### 第 1 轮 engineer 自审

审查范围：46 个改动文件的逐行 diff、证据脚本全文件、补丁重导出产物、本任务书。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| `build.py` 基线即 ImportError（`tools.infra.build_musl` 已迁至 `toolchain/tools/infra`），重建不可达 | ✅已修 | import 改 `toolchain.tools.infra` | 私有树重建 rc=0；产物 sha256 与改动前全等 |
| `cfx_power_tiny.lds` 指向已迁走的 `tools/testcases/arch/build_tiny_bootrom.py` | ✅已修 | 指针改 `firmware/build/` | `build-bootrom` rc=0；payload 与入库 hex 一致 |
| busybox 两份补丁 index 新哈希库内陈旧 | ✅已修（重导出） | `make_patch` 按实际内容重算 index 行 | `make_patch` 0 written；`check-patch-tree` 0 problem |
| 证据脚本自身 4 处缺陷：hex 解码误吃补丁 `+++` 行、冒烟未传 `--sd`、注入回绿空扫描根、`grep FAIL` 误命中 `FAIL=0` | ✅已修 | 脚本逐项修正 | `run.sh` 27/27 PASS |
| 默认共享源根 `check-patch-tree` 红（12 problem） | ⏸延后（合并期） | 无代码改动 | 私有源根 0 problem；合并时 `replay_source.sh` 后复跑（遗留①） |
| 注释判据复查：辩解型/复述语义/出处装饰 | ✅已核 | 清任务号、日期、人名、任务书指针与「为什么…」式理由；保留硬件约束/契约指针/踩坑事实 | userland/firmware 内 `任务书|本任务|用户 20xx|为什么` 0 命中（changelog.md 豁免） |
| 变更集边界 | ✅已核 | 只改 userland/**、firmware/**、本任务书 | 脚本逐路径断言（返工后为全集相等断言），47 文件全在范围内 |

判决：可修项全部处置；`run.sh` 全绿，状态置 `待验收`。

#### 第 1 轮 architect 提交审核（WIP）

- 档位：`待验收`（reviewer 未验收）⇒ `WIP:` 前缀提交。
- 文件集对账：`git status -uall` 47 项（13 firmware + 33 userland + 本任务书）与完成区「修改文件」逐项一致，无越界、无未跟踪残留；无 `.manifests.toml` 受管目录，无需清单登记。
- diff 性质：非注释改动仅 ① `build.py` 导入 `tools.infra`→`toolchain.tools.infra`（基线 ImportError 必要修复，`tools/infra/build_musl.py` 确已不存在，`toolchain/tools/infra/build_musl.py` 存在，userland/ 内无其它旧引用）；② `check_userland.py` `DEFAULT_WORK` 默认临时路径去任务号（字符串字面量）；③ busybox/buildroot 补丁 index 行 + 补丁内注释文字；④ hex 头部/INIT_SCRIPT 内嵌注释字符串。无配方/地址/权限/defconfig/SD 布局语义变化。
- 补丁：hunk 自洽，`series`（busybox 3 / buildroot 18）未改仍对应；默认共享源根 `check-patch-tree` 红属预期（补丁已改、共享树未 replay）。
- 提交：`ecd1e98643841efe8d082e8219f126e0d87195e1`

#### 第 1 轮 reviewer 验收

**重跑记录**（HEAD `acac6b849`；`git status -uall` 空；BASE `65c90d3455e8e536995c35126ff551ba4f2d5495`；下列均为本人执行，取被检命令自身 rc）

- 运行期证据目录内 `run.sh` 独立重跑 3 次：**正例 rc=0 / 27 PASS**（16:42:52–16:47:30、16:53:50–16:58:57）：私有源根 `check-patch-tree` rc=0（buildroot 18 / busybox 3、0 problem）、`make_patch` 两侧 0 written、busybox 重建 rc=0 且 sha256 == 改动前共享产物 `fc09021a…`、`build-bootrom` rc=0 且三镜像 payload == chipyard 入库 hex、minifs 仅 `/init` 注释差、`check-userland` PASS=22 FAIL=0、语义 diff rc=0、两组注入还原回绿。
- 主工作树执行同脚本 ⇒ `run.sh: refusing to run in the main worktree`，**rc=2**（按约定只跑 1 次）。
- 我方独立注入（README 追加任务号 + 删 rootfs marker）⇒ **rc=1**、26 PASS 且仅 `[FAIL] task-id gate (rc=1)`；`cp`+md5 还原（`4bec3352…`）后复跑 ⇒ rc=0。删 marker 那轮 **rootfs 真重建 rc=0**、manifest 仍只 4 个 overlay 注释变化。47 文件 md5 注入前后逐项相同、`git status -uall` 空。
- 门控：`--check userland/ firmware/` ⇒ **rc=2（unrecognized arguments；工具只收 `--root`）**；等价实测全仓 report `userland files=0/0`、`firmware files=0/0`；`git grep` BASE **161** → HEAD 非 changelog **0**（HEAD 残留 17 处全在 `changelog.md`、规则豁免；可比口径 144→0）。
- 文件集：`git diff --name-only $BASE` = **47 项全 M**（13 firmware + 33 userland + 本任务书），无 A/D、无越界（toolchain/sim/kernel/components/tools/tests/docs 命中 0）。
- 补丁：`series` 18/3 与 patches 目录一一对应；8 份被改补丁逐 hunk 解析 `-/+` 行数 == `@@` 声明，全自洽；共享源根 `make check-patch-tree` ⇒ **rc=2、12 problem**（属预期，合并后须 `replay_source.sh buildroot/busybox`）。
- `build.py`：`tools/infra/build_musl.py` 不存在 / `toolchain/tools/infra/build_musl.py` 存在；diff 仅 1 行导入路径；`ast.parse` rc=0。
- 语义零变化：18 个 `.S/.lds/.mk/.sh/.c/.cpp` 剥注释后仅 `cfx_hmon_tiny.S` 1 行行内 `@@` 注释、代码全同；抽查 defconfig/lds×2/fstab/rcS/profile/init/config.min/post-build/cc-wrapper 10 件纯注释；`check_userland.py` checks 55→55、行 778→778；APPlets 锚点两侧同在；变更文件任务号与 `任务书|本任务|用户 20xx|为什么` 均 0 命中。

**阻断（Needs Revision）**

1. **证据脚本变更集断言用裸 `git status`**（`run.sh` §9 `changed = git status --porcelain -uall`），未按「未提交 ∪ `$BASE..HEAD`」。当前树已提交 ⇒ `changed` 为空、越界断言**空转**（脚本内 0 vs 现场 47）。返工：改成「`git status -uall` ∪ `git diff --name-only $BASE`」后重跑至 27/27。

**非阻断 finding（交 architect 收尾）**

2. 任务书验收命令 `--check userland/ firmware/` 无效（rc=2）；同批另有 9 本 m24 瘦身任务书同写法，属任务书口径，engineer 不得改门控工具。
3. 完成区「161→0」口径不齐（161 含 changelog 17 处、0 已豁免 changelog；可比值 144→0 或 161→17）。
4. rootfs 断言读缓存 marker、常规重跑不重建（本轮已删 marker 强制重建证真）。
5. `check_userland.py` 默认 `--work` 由带任务号路径改为无任务号名；裸跑残留超 2 h 会被 `check-temp-dirs` 判红（改前同样判红），非回归。

**判决：Needs Revision**（仅第 1 条阻断；其余为 finding）

#### 第 2 轮 engineer 返工（阻断项处置）

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| §9 变更集用裸 `git status`，已提交树 `changed` 为空、越界断言空转 | ✅已修 | 改为 `{git status -uall} ∪ {git diff --name-only $BASE..HEAD}` 排序去重，与脚本内嵌 47 文件期望集全等；缺失/多出逐条打印 | 干净 HEAD 上 `run.sh` 27/27 PASS；`change set (worktree ∪ $BASE..HEAD) == 47 expected files` |
| 可达 FAIL 复验 | ✅已核 | 临时放范围外未跟踪文件（`docs/` 探针） | `run.sh` rc=1，日志点名 `outside the expected task file set`；删除后复跑 rc=0、27/27 |
| 完成区「161→0」口径不齐 | ✅已修 | 改为「161→17（均在 changelog.md，豁免）/ 非 changelog 144→0」 | 现场 `buildroot/changelog.md` 10 + `busybox/changelog.md` 7 = 17；非 changelog 0 |
| 验收命令 `--check userland/ firmware/` 不被 CLI 接受 | ✅已修（口径） | 完成区注明用 `--root`/等价扫描，不改 `tools/`（归 infra-002） | 本任务书已注明 |

#### 第 2 轮 reviewer 验收

**重跑记录**（HEAD 仍 `acac6b849`；`git status -uall` 仅本任务书未提交；BASE `65c90d3455e8e536995c35126ff551ba4f2d5495`；下列均本人执行、取被检命令自身 rc）

- §9 变更集已改为 `{ git status --porcelain -uall | awk '{print $2}'; git diff --name-only "$BASE..HEAD"; } | sed '/^$/d' | sort -u`，`BASE="$(git merge-base HEAD master)"`；全脚本 `git status` 仅此一处且必与 `$BASE..HEAD` 求并集，无裸 `git status` 单独判据；断言双向：`missing = expected - changed`、`extra = changed - expected`，另加路径前缀检查。
- **正例**：运行期证据目录内 `run.sh` ⇒ **rc=0、27 PASS / 0 FAIL**（17:10:19–17:11:18），语义日志 `[PASS] change set (worktree ∪ $BASE..HEAD) == 47 expected files`。
- **独立反例**（我方放置 `docs/m24-userland-001-probe.md`）⇒ **rc=1、26 PASS / 1 FAIL**，语义日志点名两次：`('docs/m24-userland-001-probe.md', 0, 'outside the expected task file set')` 与 `... 'outside the task file set'`；删除探针复跑 ⇒ **rc=0、27 PASS / 0 FAIL**、同上 47 行 PASS。
- 主工作树执行同脚本 ⇒ `run.sh: refusing to run in the main worktree`，**rc=2**（本轮仅 1 次）。
- 返工范围：`git diff` 只有本任务书（41+/4−，含第 1 轮记录与本轮返工表）；`git diff --name-only $BASE..HEAD` = **47**；7 个 md5 抽查（`userland/README.md`、`minifs/make_initramfs.py`、`busybox/build.py`、`firmware/README.md`、`check_userland.py`、`perl.mk.patch`、`smon_vast.S`）与第 1 轮打印值逐字相同 ⇒ 实现/补丁/生成物未动。
- 完成区口径已现场复核：BASE `git grep` **161**、其中 `changelog.md` **17**、非 changelog **144**；HEAD **17**（全在 changelog）、非 changelog **0** ⇒ 与「161→17 / 144→0」一致。
- `--check userland/ firmware/` 位置参数问题按 finding 2 转 **infra-002**，本任务仅注明、未改 `tools/`；第 1 轮 finding 4（rootfs 读缓存 marker）、finding 5（默认 `--work` 无任务号名）沿用未改。

**判决：Accepted** —— 唯一阻断项已闭环（变更集断言改「未提交 ∪ `$BASE..HEAD`」并与 47 期望集全等），正例 27/27、反例 rc=1 且点名、还原回绿，全部本人实跑。

判决：阻断项已修，`run.sh` 27/27 PASS；状态保持 `待验收`。

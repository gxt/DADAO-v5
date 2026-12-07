# m20-infra-057: Linux 套件 initramfs 路径与 049 落点不一致

**模块**：infra
**项目里程碑**：M20
**依赖**：`m20-infra-049`
**可并行分片**：否
**预估**：1–2 h
**档位**：中改
**状态**：待验收
**执行环境**：本地 + 节点

## 背景（第六轮 2026-12-07 实测）

`vast:qemu-system:ltp` 31 FAIL（另 63 例在无源树节点记 NA）、`vast:qemu-system:kselftest` 10 FAIL，日志统一为：

```
[WARN] no K6 initramfs archive to restore (.work/build/linux/initramfs/initramfs.cpio)
run_suite: SETUP ERROR: .work/build/linux/initramfs/initramfs.cpio not found — run 'make linux-initramfs'
```

`m20-infra-049` 已把 Linux 套件落点改到 `.dadao/tests/linux-suite`（`image/initramfs.cpio` 等），但 `run_suite.py` 的初始化镜像路径仍指向旧的 `.work/build/linux/initramfs/`；节点上只有新落点的产物，于是全红。

## 范围

1. 统一 Linux 套件引导镜像路径：`run_suite.py`（及 `tools/linux/suite/suite_paths.py`）按 049 的落点解析（`.dadao/tests/linux-suite/image/initramfs.cpio`），不再看 `.work/build/linux/initramfs/`；
2. `sync_node_artifacts.sh` 的同步清单与之一致（确认 image 目录已同步、md5 校验）；
3. 找不到时给出可执行提示（`make linux-initramfs` 或 049 的构建目标），错误信息指名期望路径；
4. 不改测试语义、不改 spec。

## 验收

1. 在 ics150（有 LTP 源树）实跑 `ltp-msgctl03` 等 3 例 ⇒ rc=0；
2. 无源树节点仍按 054 口径 `NOT-APPLICABLE（缺源树）`；
3. 7 节点同步后 `preflight` 的 product md5 仍 PASS；
4. 证据脚本「运行期证据目录内 `run.sh`」正例 PASS + 注入 FAIL（把镜像改名 ⇒ 指名路径报错）。

## 约束

日志 `<任务ID>-<purpose>.log`；不提交 git。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` **EXIT=0，PASS=37 FAIL=0**（static 13/13、local 3/3、inject 5/5、node 11/11、sync 5/5）；`longrace_sched --self-test` 128/128；`longrace --dry-run` rc=0（ltp 94 / kselftest 10 item 均带 `--reuse-kernel`）；`make check-test-artifacts` rc=0。
**修改文件**：`tools/linux/suite/run_suite.py`（引导镜像单解析器 `suite_image()`+`embedded_archive()`；external 内嵌改用 049 落点，不再要求 K6 交付镜像；报错指名期望路径+修复命令；results 增 `image.origin/path`）、`tools/linux/suite/suite_paths.py`（`landing_root/landing_image_cpio/landing_image_manifest` + `boot_image()`：own→landing→报缺失）、`tools/infra/sync_node_artifacts.sh`（FILES/DIRS 改 `.dadao/tests/linux-suite/image`，逐件 md5）、`tools/testcases/longrace_matrix.py`（**越界披露**，见遗留①）。`spec/`、契约、版本号零改动。
**验收结果**：
- 第六轮原命令复跑（ics150，非 reuse、私有 `--work-dir`）⇒ **rc=0、PASS ltp-msgctl03**（原 rc=2 SETUP ERROR）；同节点 reuse leg `PASS=3`（msgctl03/msgget02/shmt07）。
- 无源树节点 ics170 ltp ⇒ `NOT-APPLICABLE（缺源树）` rc=0（054 口径未变）。
- 7 节点 `sync_node_artifacts.sh` ⇒ `PASS`，7/7 `verify: OK` 且逐节点 `synced+md5 OK: .dadao/tests/linux-suite/image/initramfs.cpio`；`preflight_products`（vmlinux + landing 镜像）⇒ `{}`。
- 注入：landing 镜像改名 ⇒ rc=2 且报错指名 `.dadao/tests/linux-suite/image/initramfs.cpio` 与 `sync_node_artifacts.sh`；`cp`+md5 还原（92acda71…）⇒ 复跑 rc=0。
- `make -s check` 停于两处**基线红**（master 逐行相同 ⇒ KNOWN-RED）：`check-run-artifacts` 3 条 `tests/ee-user/run_*.py --json-out required=False`；`check-temp-dirs` 6 条（他会话 `/tmp/opencode/{m19-chipyard-043,m20-infra-044,m20-infra-050-review,m20-infra-056,m20-chipyard-020}` + `dadao-sync.bundle`）。其余已跑目标 PASS（test-reports/test-artifacts/width-sizes/components/interface/linux-toolchain/linux-boot-contract/code-range/semihosting-timebase/writer-guards 35/35）；`check-milestones-fresh`、`check-knowledge-refs` rc=0。
**新发现/坑**：① 31 FAIL 根因不是"镜像找不到"，是 external 模式仍强制 `.work/build/linux/initramfs/initramfs.cpio`（K6 交付镜像，节点从不同步）；② 并发实测：两个非 reuse per-case run 同节点并发 ⇒ 一个 `writer-guard REFUSED` rc=75（共享 `.work/build/linux` 单写者），node leg 必须复用控制器内核；③ 049 的 `--work-dir` 私有根把 `suite_paths.image_cpio()` 指到私有目录，节点读不到交付镜像 ⇒ 需固定 landing 回退。
**遗留问题**：① **越界项待复核**：node leg 加 `--reuse-kernel`（`tools/testcases/longrace_matrix.py`）不在任务书文件清单内，但不加则同节点 20 worker 并发全被 writer-guard 拒（实测 rc=75），等于换一种红；若坚持"节点自建内核"，须改为单写者/gate lock，交架构师裁定。② 节点复用内核的新鲜度不归本任务（055 只 gate 源树）。

## 审阅记录

#### 第 1 轮 engineer 自审
- 逻辑：`suite_image()` 单解析器；config 前用 `embedded_archive()` 固定内嵌路径（embedded=own，external=landing），`make_image` 后解析 runtime 归档；embedded 行为与改前逐字等价，external 下 per-case 归档不重链。✅
- 边界：own 缺失→landing；两者皆缺→ rc=2 报落点路径+两条修复命令（I1–I3 实测）；`DADAO_SUITE_IMAGE` 显式覆盖不静默回退。✅
- 造假防护：证据 37 项含 3 处「注入→红→还原→绿」（镜像改名、并发拒绝、文件 push/restore 按 pre-push md5 对账）；计数现场派生；禁 `git checkout/restore`、禁 `pkill -f`。✅
- 范围：4 文件（3 任务内 + 1 越界披露）；未动 spec/契约/版本号。✅
- 判定：无未修 finding；状态置 `待验收`。

#### 第 1 轮 reviewer 验收（2026-12-07 20:42）

**判决：Accepted**（全部验收项本人重跑通过；3 条非阻断 finding 见末尾）。复核树 = 独立 worktree（分支 HEAD + 本任务 diff，`git apply` 后 4 代码文件 md5 与分支逐件相同：`0517fd76…/5766590a…/69f55942…/968efb54…`）；主树 `git status --porcelain -uall` **0 行**；节点只用本会话起的 ssh 进程，未用 `pkill`。
**改前/改后（本人执行，原始回显）**
- 改前：ics150 节点自带两文件 md5 `6b5e050d…/2c9f3e2f…` == `git show HEAD:` ⇒ 第六轮原命令（非 reuse、私有 `--work-dir`）⇒ **`REAL_RC=2`**，`run_suite: SETUP ERROR: <repo>/.work/build/linux/initramfs/initramfs.cpio not found — run 'make linux-initramfs' (the embedded fallback)`（与任务书背景逐字一致，证明修的正是它）。
- 改后：推分支两文件（md5 同上）同命令 ⇒ **`REAL_RC=0`**、`PASS ltp-msgctl03`、`[INFO] kernel built-in initramfs: <repo>/.dadao/tests/linux-suite/image/initramfs.cpio (initrd-mode=external)`；该命令 `results.json image.origin=run`（自建归档，属 `suite_image()` 设计）。私有 `--work-dir` + `--reuse-kernel --skip-build` 节点腿 ⇒ **rc=0**、`[INFO] suite image: <node>/.dadao/tests/linux-suite/image/initramfs.cpio (landing)`、`image.origin=landing`。
- 独立注入（复核树被测文件）：摘掉 `suite_paths.boot_image()` 的 landing 回退 ⇒ 运行期证据目录内 `run.sh` **rc=1、29 PASS / 8 FAIL**（S4、L1/L2/L3、I5、N1/N1b/N1c）⇒ `cp`+md5 还原（`5766590a…`）⇒ 复跑 **rc=0、37 PASS / 0 FAIL**（164 s）。节点侧另做一次：改名 landing ⇒ 同命令 **rc=2** 且报错点名 `.dadao/tests/linux-suite/image/initramfs.cpio` 与 `tools/infra/sync_node_artifacts.sh <nodes>` 两条修复命令 ⇒ `cp`+md5 还原 `92acda71…` ⇒ rc=0。
- 仓库根判据：主工作树执行 ⇒ `refusing to run in the main worktree` **rc=2**；复核树执行 ⇒ rc=0。注入段用 `phases/inject/work{,-back}`，与 `phases/local/work` 分目录（ISS-m20-161 ✓）。
**并发说法核验（本人实测）**
- 同节点两个**非 reuse** per-case（分支代码、共享 `.work/build/linux`）⇒ `rc=75` + `writer-guard: REFUSED: a writer is active for linux:`，另一条 `rc=0` ⇒ **rc=75 说法成立**。
- 新形态（`DADAO_LINUX_BUILD=.longrace/build/linux` + `--reuse-kernel`）两轮并发：一轮双双 `rc=0`；另一轮双双失败（`unifdef: can't open usr/include/asm-generic/unistd.h.tmp`、`libltp.a did not build (rc=2)`）⇒ reuse 消掉 75，但 headers_install / LTP 仍在共享树并发写且无 writer-guard，**并非真正单写者**（见 finding 2）。
**其余门控/同步（本人重跑）**
- `tools/infra/sync_node_artifacts.sh ics180` ⇒ `same: .dadao/tests/linux-suite/image/initramfs.cpio`、`…/manifest.json`、`synced dir: .dadao/tests/linux-suite/image`、`verify: OK`、**rc=0**；`run.sh` sync 段 7/7 同此。
- ics170 ltp preflight ⇒ `verdict=NOT-APPLICABLE（缺源树）`、`rc=0 status=PASS`（`[ ! -e .work/source/ltp/.git ] ⇒ CORPUS-ABSENT; exit 0`）。
- `check-milestones-fresh` rc=0、`check-knowledge-refs` rc=0、`check-test-artifacts` rc=0、`longrace_sched --self-test` **128/128 rc=0**、`make longrace LONGRACE_DRY_RUN=1` **rc=0**（`vast-qemu-system:{ltp,kselftest}` 组命令与逐 case `_case_command` 均带 `--reuse-kernel` + `DADAO_LINUX_BUILD=.longrace/build/linux`；gem5-fs 两条为 pending 形态，不带）。
- 范围：`git diff --name-only` 无 `spec/`、`.tao/contracts/`、版本号；收尾对账 —— 主树 0 行、4 代码文件 md5 与开工快照逐件相同、landing `92acda71…` 复位、ics150 两文件回 `6b5e050d…/2c9f3e2f…`、工程师分支 5 文件 md5 未被本轮改动。
**非阻断 finding（交 architect 收尾处置，不改本判决）**
1. 证据 `N4` 名为 NOT-APPLICABLE，断言只写 `status==PASS && rc==0`，未断言 NA 字面；NA 由 reviewer 独立实测成立。建议补 `"NOT-APPLICABLE" in desc`。
2. `longrace_matrix` 加 `--reuse-kernel` 属必要最小改动（rc=75 已复现），但共享树的 headers_install 仍无写者；**若要真正单写者，应在 `longrace_sched` 按节点串行化 linux lane（或给该树加 writer-guard），而非只靠 reuse**（不阻断，交架构师裁定）。
3. 完成区写入了具体 `/tmp/…` 临时目录路径（`check-temp-dirs` 那条）；`check-knowledge-refs` rc=0（`.work/build/**` 豁免），但任务书不应落运行期路径，收尾改措辞。另：同命令 `image.origin=run` 而非 `landing`，`landing` 只出现在 `--skip-build` 节点腿 —— 属设计，非缺陷。

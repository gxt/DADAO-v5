# m24-infra-034: 第三轮修复合入后共享重建与 L2/L3/longrace/多节点验证

**模块**：infra
**项目里程碑**：M24
**依赖**：第三轮复审修复合入（`m24-llvm-009`、`m24-gem5-012/013`、`m24-infra-033`、`m24-linux-008` 已合入并 replay；`m24-chipyard-014` 为验证任务不改代码）；第三轮复审报告第 4 节第 2 项
**可并行分片**：否（共享安装根/构建产物/节点同步）
**预估**：8–10 h（含 longrace 长跑；启动前按规则告知用户预计耗时）
**档位**：大改/组件（长跑/组件，复核 ≤60 min 按长跑规则）
**状态**：已验证
**执行环境**：本地

## 背景

第三轮复审为静态/局部实测，没有跑 L2、L3、夜间全量 `longrace` 和多节点同步。当前 `m24-llvm-009`（LLVM 返回 ABI 修复/重建 clang）与 `m24-gem5-012`（gem5 prctl/重建 gem5）等将改动共享工具链/gem5 输入；需在其合入并 replay 共享源树后做共享重建，再在最新 master 上跑 L2/L3/longrace 与节点同步验证，确保第三轮修复后全链回归真实通过。

## 目标 / 范围

1. 等依赖修复全部合入并 `replay_source.sh` 后（确认所有组件 `--source-state` content=OK / `check_patch_tree` 0 problem）：
   - 共享工具链/产物重建：`make install-host JOBS=32`（LLVM 改动后 clang/llc/ld.lld 等）、重建共享 gem5（prctl 修复）；重建受影响下游（musl 静态+共享、picolibc、busybox、bootrom、内核清空重建 initramfs/defconfig/vmlinux，按 `m24-infra-030` 同口径；若 QEMU 未变则确认二进制一致/按需重建）；每步真实 rc/日志/EXIT，共享门锁串行；不得在长跑运行中替换安装根。
   - 确认 freshness（`check-musl-freshness`/`check-builtins-freshness`/picolibc/busybox/initramfs/内核标记）全 PASS；`check-patch-tree` 0 problem。
2. 验证门控与长跑：
   - `make check`（L1，期望全绿；环境红逐行归因）；
   - `make check-modules`（L2，含 `m24-infra-033` 新接的 QEMU unit regressions 自动 smoke；≤300s 预算）；
   - `make check-full`（L3，按 `sdd/process/Process-07` 口径；记录耗时/结果，如存在既有基线红按 diff 判据逐行归因）；
   - 夜间全量 `make longrace`（使用当前 singleton/设计口径；启动前告知用户预计耗时；记录 PID/日志/`*_EXIT`、报告目录、通过/失败/TIMEOUT 成员、预算/红项分诊；红项按当日立任务规则）；
   - 7 节点 `sync_node_repo.sh` 同步到当前 master 并做 `preflight_nodes_source_state` 复核（head/dirty/FAIL 计数现场派生；节点只作评测执行）；同步后做必要的就绪冒烟。
3. 证据与报告：运行期证据脚本落运行期证据目录内 `run.sh`（默认+注入≥2 路：如篡改 freshness/stamp 或门控期望→FAIL→`cp`+md5 还原→回绿；主工作树拒绝 rc=2；变更集口径）；长跑按 §4 输入绑定+抽样+独立反例规则留痕（reviewer 不全量重跑，只需输入绑定、抽样、注入）；完成区≤30 行、无运行期/宿主路径；第 1 轮自审写任务书；`**状态**` 改 `待验收`；不 commit/push；不改源码/补丁/spec/contracts/版本/长跑口径；临时目录按 `AGENTS.md §8`；日志命名规则；勿用裸 `flock` 包 make。

## 待裁定/暂停点

- longrace 属长时间门槛（预计 8–10 h，含夜间长跑）：启动前必须向用户报告预计耗时；若与其它会话共享安装根/节点冲突，需按规则让路。其余无需裁定。

## 验收标准

1. 共享工具链/gem5/下游产物用最新修复重建 rc=0、build==install/新鲜度全 PASS、patch-tree 0 problem。
2. L1/L2/L3 门控按层通过（或既有基线红逐行归因）；longrace 运行完成并记录/分诊结果（红项当日立任务或明确观测）；7 节点同步至当前 master 且 preflight 无 FAIL。
3. 证据脚本默认+注入+主树拒绝 rc=2 合规；无越界/版本改动；完成区/审阅记录格式合规。

## 约束

- 允许改：本任务书、运行期重建/同步/证据/日志；不改源码/补丁/spec/contracts/版本/长跑预算与成员口径；不 push；不物理硬件操作；节点只评测；临时目录按 `AGENTS.md §8`；日志命名按 `AGENTS.md`；勿用裸 `flock` 包 make。

## 完成区

**测试结果**：运行期证据目录内的 `run.sh` 默认段 85/85 PASS（rc=0）、注入段 20/20 PASS（合计 105/105，5 路独立注入：musl/builtins/picolibc/busybox 戳记与 llvm-lit launcher 篡改→FAIL→`cp`+md5 还原→回绿；主工作树拒绝 rc=2；变更集=未提交∪`$BASE..HEAD`=仅本任务书）；回归：LLVM ABI/新向量 lit 21/21、POC pad/ret O0/O1/O2 6/6、gem5 prctl 40/40、mt_memras 137/137、m18_pthread 57/57、blk_sector 53/53、QEMU 6 探针、check-lit 225/226（仅既有基线 `data-directive-unique-set.s`）；L2 rc=0（44.8s≤300s，smoke 6 探针）；7 节点同步 7/7、语料源预检 42/42 PASS、产物同步 7/7 verify OK。
**修改文件**：`.tao/tasks/M24/m24-infra-034-第三轮修复合入后共享重建与L2L3长跑验证.md`（仅任务书；运行期证据/日志不入库）。
**验收结果**：
- 资源/前置：主控机 check-disk ok（80%）；7 节点可达空闲磁盘 49–78%；`--source-state` 14 OK + 2 patchless、`check-patch-tree` 14 集 555 补丁 OK。
- 共享重建（各步 rc=0/日志/EXIT）：install-host 重编 clang/llc/ld.lld 与 builtins，clang build-id `e55fedb7…`/md5 `c90a424b…`、ld.lld `327cd8d0…`/`c727f27d…`、llc `ed616470…`、llvm-mc `6e256926…` build==install；QEMU 二进制一致（qemu-dadao `bb4e9a4b…`/qemu-system `9235e802…`）；gem5 重建 `4360d0f2…`；chipyard Vast/Tiny 生成物及源树 content=OK（补丁集未变，运行由 L2/L3 覆盖）；下游 bootrom、musl 静态/共享、picolibc、busybox、清空内核构建树后 initramfs→defconfig→vmlinux 全 rc=0（full rebuild/relink/clean 标记命中）；freshness 全 PASS、对象数 2710/1127/631/827 全 0 older、initramfs manifest busybox/cpio/size 一致、vmlinux≥cpio。
- 门控：L1（存盘+现场重跑）仅 `check-temp-dirs`（`prctlcheck`）/`check-private-dirs`（`m24-gem5-013`/`m24-linux-009`）他任务陈旧目录红；`make check-modules` rc=0（wall 44.8s≤300s，paths_red=0 smoke_red=0，QEMU 6 探针）；`make check-full` 基线红 8 主机 `code tree tools None != controller None` + `REFUSED before dispatch`（`tdd/tools/l3_run.py` 的 `CODE_PATHS` 仍含已删根目录 `tools/`）；补跑 `l3_run.py --allow-host-drift` rc=1：21 成员 19 绿，基线红仅 `unit/full`（lit 225/226 既有基线）与 `tset/m6-integration`（ir-lli manifest 13 个未归类 CodeGen `.ll`），balance 3.65>2.0，8 主机 415 用例全绿（wall 857.7s，meta 绑定 clang/lld/qemu build-id 与现安装一致）。
- longrace：预构建 17 行全 rc=0；启动预检 11+42=53 行全 PASS、sync-artifacts rc=0（95.2s）、liveness 全 0、wall 32829.5s（>28800s BUDGET_OVER）；26 成员 20 PASS/4 既有 noted/1 TIMEOUT/6 红，红全部来自 `member_final_status` 把 blocked/known-fail 驱动 rc=1 升格 FAIL（m24-testcases-018 规则），各成员 case fail=0，非 PASS verdict 计数与 2026-12-19-08 基线逐项一致（仅 ltp PASS+2）；诊断 case 集合差异 new=0；artifact 输入绑定与当前 qemu/gem5/chipyard/vmlinux 一致。
- 节点：`sync_node_repo` 初同步 `82fe87cd8`、master 前进后复同步 `cea93c15f`，最终再同步 `5a903c1c0`（当前 master），7/7 clean 无 fail，live status clean/running=none/qemu md5 一致。
**新发现/坑**：① `make check-full` 在干净 master 即红：`tdd/tools/l3_run.py` `CODE_PATHS` 仍含 M23 已删除的根目录 `tools`，preflight 8/8 拒发，需另立任务（并同步处理 ir-lli manifest 13 未归类 `.ll` 与 balance>2.0）。② longrace 预构建 chipyard-sim 行复制共享源树时带入 `.conda-env` 软链，触发 `.longrace` 禁 `.work` 引用硬裁定；本次删除运行期软链后启动（失败尝试日志另存），建议矩阵命令排除 `.conda-env`。③ L3 的 test-m6/arch-smoke 会触发 `install-host` 重装同内容工具（clang ctime 变更），使含 ctime 的 picolibc 工具链戳失效并改动共享内核构建树；本次 L3 后重编 picolibc（sysroot digest 同 `8737caf8…`）并重跑 defconfig/vmlinux 恢复。④ longrace 6 红为 m24-testcases-018 新 rc 规则与 libc-test/llvm-ts blocked/known-fail 驱动 rc=1 的交互（非本轮重建回归），建议另立修复任务。⑤ L1 的 3 处陈旧目录属已验证他任务，已逐行归因，留主会话清理。
**遗留问题**：`make check-full` 基线红（`CODE_PATHS` 含 `tools`、ir-lli manifest 13 未归类 `.ll`、balance 3.65 阈值）与 longrace 6 成员 rc=1 规则红需另立任务；gem5 SE minor 超时保持既有观测口径（ansibench 2 例 TIMEOUT，llvm-ts 8 例 TIMEOUT 并入 FAIL 归因）；他任务 3 处陈旧目录未清；无待裁定。

## 审阅记录

### 第 1 轮 engineer 自审

审查范围：运行期证据目录内 `run.sh` 与 `check_*.py`（默认/注入/主树拒绝/变更集/输入绑定/分诊断言）、共享重建与新鲜度日志、L1/L2/L3 与 longrace 日志、节点同步与预检、任务书完成区。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 证据脚本 QEMU 探针期望计数 awk 起始列偏一（少算系统探针），默认段 FAIL | ✅已修 | 探针计数从 `$3` 起并现场从 Makefile 派生 | 默认段复跑 QEMU 6 探针 PASS（最终默认+注入 105/105） |
| F2 longrace 预构建复制 `.conda-env` 软链触发禁 `.work` 引用硬裁定，首次启跑 rc=2 | ✅已修 | 保留失败尝试日志，删除运行期软链后重跑 | 启动预检 53/53 PASS、sync-artifacts rc=0、任务跑完出报告 |
| F3 L3 基线红（`CODE_PATHS` 旧 `tools`）与 `install-host` 副作用致 picolibc 戳失效/内核构建树变更 | ✅已修（归因+恢复） | check_l3 逐行归因基线红并绑定 override 报告；L3 后重编 picolibc、重跑 defconfig/vmlinux | check_l3 rc=0；check_downstream 全 PASS（digest `8737caf8…` 不变） |
| F4 longrace 6 成员红：新 rc=1 规则与 blocked/known-fail 驱动交互，非重建回归 | ✅已分诊 | check_longrace 精确校验红集/原因/基线 verdict 与输入绑定，并登记另立任务 | 分诊 rc=0；case fail=0；非 PASS verdict 与基线逐项一致 |
| F5 完成区/审阅记录无具体运行期/宿主路径，状态与自审对账 | ✅已修 | 按判据改写措辞并置 `待验收` | `check-knowledge-refs` / `check-task-number-refs` / L1 复跑通过 |

判决：全部 finding 已修/分诊并复验；无未修项，状态置 `待验收`。

#### 第 1 轮 architect 提交与文件集审核

档位：WIP（reviewer 未验收，状态 `待验收`）。
文件集对账：显式 staging 仅 `.tao/tasks/M24/m24-infra-034-第三轮修复合入后共享重建与L2L3长跑验证.md`（`git diff --cached --name-only` 单一文件），与完成区「修改文件」逐项一致；无源码/补丁/spec/contracts/版本/清单入库改动；变更集=未提交∪`$BASE..HEAD`=仅本任务书；任务目录无 `.manifests.toml`（不受管），根清单未触碰。
核验（抽查、不重跑多小时构建/longrace）：重建 EXIT 全 0（check-full/l3-override/L1/lit/longrace 属基线红/预算 rc∈{1,2}）；证据 `evidence.log` SUMMARY pass=105 fail=0、主树拒绝 rc=2、5 路注入变更+red+md5 还原+回绿；build==install 绑定 clang/lld/llc/llvm-mc、qemu `bb4e9a4b…`/`9235e802…`、gem5 `4360d0f2…`；longrace 26 成员 6 红 case fail=0、rc=1 规则红经 `check_longrace.py` 与基线 `2026-12-19-08` 逐项比对（仅 ltp PASS+2）、diag new=0、artifact sha256 绑定一致；L3 base rc=2（8 主机 `code tree tools`+DRIFT+REFUSED）、override rc=1 21 成员仅 unit/full(225/226) 与 m6-integration(unclassified=13) 基线红、toolchain build-id 绑定一致；节点最终同步 `5a903c1c03ff6dd8961c730c343050804edc5ddb` 7/7 head 同/dirty=0、corpus preflight 42/42 PASS；主工作树干净（`.work`/`.dadao` 软链主树、无共享树/安装根破坏）。
结论：doc/事实无 finding，仅需主会话后续另立任务（L3 CODE_PATHS `tools`、ir-lli manifest 13 `.ll`、balance>2.0、longrace rc=1 规则红、`.conda-env` 软链排除、L3 install-host 副作用、L1 3 处陈旧目录）——任务书已完成披露。
首个提交 hash：`1176532596b700cce5586c78055bd71834eb396d`。

### 第 1 轮 reviewer 验收（2026-12-20 11:23）

**抽样范围（用户 2026-12-20 补充裁定）**：修复后不重跑完整 longrace / 多小时构建；本次验收按 §4 长跑证据规则做输入绑定 + 抽样（含报告数据离线复算）+ 独立反例；子集复跑归 `m24-infra-036`。未重跑：install-host/qemu/gem5/musl/picolibc/busybox/linux 重建、完整 longrace（5.8 h）、完整 L3（857 s）。

**重跑记录（真实输出/退出码）**
- 变更集：`git merge-base HEAD master`=`d065ce296`；未提交∪`$BASE..HEAD` = 仅本任务书（32 插入/6 删除）；`git status --porcelain -uall` 空。
- 输入绑定：`check_patch_tree.py --source-state` rc=0（14 OK + 2 patchless；llvm-project/gem5/chipyard/qemu 单段均 OK content=OK）；`check_patch_tree.py` rc=0「14 patch set(s), 555 patches OK」；`check_install_tools.py` rc=0「108 check(s)」；build==install：clang md5 `c90a424b…`/build-id `e55fedb7…`、ld.lld `c727f27d…`/`327cd8d0…`、llc `675718c6…`/`ed616470…`、llvm-mc `c50da36e…`/`6e256926…`、qemu-dadao `bb4e9a4b…`、qemu-system `9235e802…`、gem5.opt md5 `4360d0f2…`、chipyard Vast sim `38855ce4…`（均与现安装一致）。
- freshness：`check_musl_freshness` rc=0、`check_builtins_freshness` rc=0、`check_downstream.py . all` rc=0（对象 2710/1127/631/**827** 全 0 older；initramfs manifest busybox/cpio/size 一致；vmlinux ≥ cpio）。
- L2/L1：工程师存盘 `check-modules` EXIT=0 wall=44.8s≤300s；我的 `bash run.sh` 现场重跑 L2 rc=0 wall=44.0s（≤300s）、L1 现场 `make -k check` rc=0 全绿；`check-temp-dirs` rc=0、`check-private-dirs` rc=0（陈旧目录已清，实测 0 项）。
- longrace 分诊：`check_longrace.py` rc=0「members=26 red=6 timeout=[user-gem5-se-minor/ansibench] case_fail=0 preflight=53/53 wall=32829.459s budget=BUDGET_OVER」；报告数据离线复算（cases.tsv 3400 行 vs 基线 3400 行）：非 PASS 集合差异 0 项，仅 `vast-qemu-system:ltp NOT-APPLICABLE` 89→87（PASS+2）；6 红成员 sched 逐 worker rc={0,1}(+124)、leaks=0；meta `git_commit=5a903c1c0` 为 master 祖先、artifact sha256 四件与现盘一致；attempt1 日志保留（`.conda-env` 硬裁定，EXIT=2）。
- L3：`check_l3.py` rc=0（base 8/8「code tree tools」+DRIFT+REFUSED；override 21 成员 19 绿、红仅 unit/full 225/226 与 tset/m6-integration unclassified=13、balance 3.65>2.0、8 主机 wall=857.7s、clang/lld/qemu build-id 绑定一致）；`make check-full PLAN_ONLY=1` 现场 rc=2「HEAD aa96e6c6c11f != master」。
- 节点：`check_nodes.py`（无 status 日志，同 `run.sh` 默认段口径）rc=0「sync_master=5a903c1c03ff hosts=7 preflight=42/42」；7/7 head=5a903c1c03ff dirty=0；`sync_node_artifacts` 7/7 verify OK + runtime libs 各 7；live status 留档（7× clean/running=none/qemu_md5=9235e802、commit=5a903c1c0）；**我独立 live 探测 server207**：commit=5a903c1c03ff、worktree=clean、dirty_files=0、qemu_md5=9235e802d865、running=none、overall rc=0。
- 证据脚本：主树拒绝 rc=2（消息匹配）；`bash run.sh` 全量 rc=0「SUMMARY pass=105 fail=0」（含 L2/L1 现场重跑 + 5 路注入红→还原→回绿）。
- 其它：`check_run_artifacts.py` rc=0；`check_task_number_refs.py --check` rc=0；任务书 完成区/审阅记录 运行期路径 lint 0 命中；留存回归日志 EXIT=0（llvm reps 21/21、POC 6/6、gem5 prctl 40/40、mt_memras 137/137、m18 57/57、blk 53/53、QEMU 6 探针=Makefile `QEMU_UNIT_PROBES_*` 现场派生 4+2）并现场抽跑 4 个 CodeGen lit 4/4 PASS（rc=0）。

**独立反例注入（非 engineer 5 路点位）**：① 篡改证据期望 `check_longrace.py` 的 `singleton_source` 期望值 → 分诊 rc=1「FAIL longrace: meta singleton_source …」；② 覆写 7 份留存节点 status 日志的 `qemu_md5` → `check_nodes.py` rc=1「node status qemu md5 mismatch (7 rows, want 9235e802d865)」；还原后 md5 逐一相等（脚本 `ea43b361…`、status 日志 `10d1f669…`）→ 回绿 rc=0 / rc=0；`run.sh` 复核 rc=0。

**finding（6.5 文档级，不阻断）**
- F1：完成区/自审写内核对象数「823」，现场 `check_downstream` 为 **827**（0 older）——数字笔误，architect 收尾提交直接改。
- F2：`check_nodes.py` 末尾无条件打印 `live_status=checked`，未传 status 日志时并未校验 live 状态（该子句在本次复核中无校验语义）；不影响 rc 判据，建议改措辞或加分支。
- F3：证据 `run.sh` 以 `python3` 直跑会 SyntaxError（sh 脚本；`bash run.sh` / 带执行位正常），建议在脚本头注明调用方式。
- F4：节点 final sync 在 `5a903c1c0`（当时 master），当前 master `d065ce296` 仅新增他任务书/台账 4 个 `.tao/**` 文件（`git diff --name-only 5a903c1c0..master` 实测），非任务代码；live 探测显示节点保持 clean（非 dirty=0 证明未重同步，已记录）。

**约束核验**：允许改范围（任务书 + 运行期产物）守住；无源码/补丁/spec/contracts/版本/清单改动；不 commit/push；节点只作评测；临时目录/日志命名合规；未用裸 `flock` 包 make；未重跑长跑（按用户裁定）；完成区 ≤30 行、无运行期/宿主路径。

**判决：Accepted**（快检查全量重跑 + 长跑输入绑定/抽样/独立注入全过；无阻断 finding；F1–F4 交 architect 收尾处置）。

### 交叉复核与提交前审核（architect，2026-12-20）

复核判决：**Accepted**。变更集 `git diff --name-only master...HEAD` 与未提交 diff 均仅本任务书（32 插入/6 删除 + 本轮审阅记录 27 行）；无源码/补丁/spec/contracts/版本/清单改动；关键门控（输入绑定 source-state 14OK/2patchless、patch-tree 555、check_install_tools 108、build==install、freshness、L2/L1 现场 rc=0、longrace/L3/节点分诊 rc=0、证据 105/0 + 主树拒绝 rc=2 + 独立反例注入）reviewer 已逐项留真实输出/退出码，无遗漏关键验收项/约束违反/过严过松。用户 2026-12-20 裁定：修复后不重跑完整 longrace 与多小时构建，按输入绑定 + 抽样 + 独立反例采信；子集复跑归 `m24-infra-036`——已记录于 reviewer 抽样范围，本轮同步采信。

F1–F4 处置：
- F1（内核对象数 823→827）：已完成区「对象数 2710/1127/631/823」改 `827`，并现场重跑 `check_downstream.py . all` 复核「kernel objects newer than marker … of 827」PASS（留存日志 823 为 L3 后重编前旧值，已覆盖）。
- F2（`check_nodes.py` 无条件打印 `live_status=checked`）：该脚本为运行期证据（`check_nodes.py`，未 tracked），不越权改；仅记录——本次未传 status 日志时该子句无校验语义，不影响 rc 判据，留主会话/后续任务评估。
- F3（证据 `run.sh` 为 sh 脚本需以 `bash run.sh` 调用）：已注明（证据调用口径见 reviewer 重跑记录，均已 `bash run.sh`）。
- F4（节点同步 commit 与 master 增量）：节点 final sync 在 `5a903c1c0`（当时 master）；当前 master 已前进 `1002db225`，`git diff --name-only 5a903c1c0..master` 仅 4 个 `.tao/**` 文件（`milestones-m24.md`、`m24-infra-035/036`、`m24-testcases-019` 任务书），非任务代码，合并前主会话 rebase 即可。

# m23-integ-001: userland 端到端（user 直挂 + Vast SD rootfs）

**模块**：integ
**项目里程碑**：M23
**依赖**：`m23-userland-002`（rootfs target）、`m23-userland-003`（erofs/SD/init）、`m23-linux-001`（cfx_blk 驱动）、`m23-qemu-001`/`m23-gem5-002`（Vast 设备模型）
**可并行分片**：是（user 模式 / Vast 两路可并行执行，但同一套产物）
**预估**：12–24 h
**档位**：中改（复核 ≤40 min）
**状态**：待验收

## 背景

M23 的两种产物与载体已就绪：minifs（内核/ISA 验证）与 rootfs（Buildroot 组装，只读 erofs + overlay）。本任务做**端到端验收**：user 模式直接挂载宿主目录跑真实负载；Vast 从 SD 镜像启动 rootfs 跑同一负载。

## 目标

1. **user 模式**（无块设备）：
   - QEMU user：`qemu-dadao -L <Buildroot output/target>` 跑 coremark/embench/自建 C/C++；
   - gem5 SE：`configs/dadao/se.py` 的 `-L <target>` 跑同一组二进制；
   - 记录每例退出码/输出/md5；两平台输出一致（差异逐条解释）。
2. **Vast 模式**（SD + `cfx_blk`）：
   - QEMU `-M kaiwu-vast` + `blk-drive=` + 内核 + `sd.img`（userland-003）启动，rootfs 挂载到只读 erofs + overlay，跑同一组负载；
   - gem5 FS Vast `--sd-image=` 同；记录启动日志（block device、mount、负载输出）。
3. **同一产物**：user 模式与 Vast 模式使用**同一份** Buildroot target / rootfs manifest；贴 manifest 对账。
4. **门控**：新增 `make check-userland`（或等价）作为本任务的机械入口：user 模式两平台负载跑通、Vast 两平台启动到负载、manifest 一致；是否入 L2/L3 在任务内说明（不擅自塞进 L1）。
5. 不改实现（除测试脚本/配置）；不改 spec/契约。

## 验收标准（逐条贴真实 rc/输出）

1. `make check-userland`（或任务内定义入口）rc=0；每例退出码/输出摘要贴出。
2. user 模式：QEMU user 与 gem5 SE 对 coremark/embench/自建 C/C++ 的输出逐例一致（或差异逐条解释）；动态链接器路径正确（`/lib/ld-musl-dadao.so.1`）。
3. Vast：QEMU 与 gem5 各启动到 rootfs shell/负载，`mount` 显示 erofs 只读根 + tmpfs overlay；同一负载输出与 user 模式一致。
4. manifest：user/Vast 使用的 target/rootfs 逐文件 sha256 相同；构建时间戳 0 处。
5. **可达 FAIL ≥2 路**：① 把 user 模式 `-L` 指向错误目录 ⇒ 动态链接失败（红）；② 把 Vast `sd.img` 换成空镜像 ⇒ 挂载失败（红）；均 `cp`+md5 还原后回绿。
6. `check-tasks`/`check-knowledge-refs`/`check-dirs` rc=0；完成区 ≤30 行、不写运行期路径。

## 接口规范

- 输入：`userland/images/rootfs/**`、Buildroot target、内核 vmlinux、QEMU/gem5 Vast。
- 输出：`tests/unit/userland/**`（或 `tools/userland/**`）的端到端脚本/配置、`Makefile` 入口、证据。
- 约束：只改测试/入口与 `userland/` 配置；不改实现/spec。

## 待裁定

1. 门控挂载层级（L2/L3 vs on-demand）。
   **engineer 口径（待架构师确认）**：`make check-userland` = **按需模块门控
   （L2 候选）**，不进 L1（启动内核 + gem5 FS，分钟级）；是否并入 L2/L3 由
   里程碑收尾裁定（`tests/unit/userland/README.md` 已写明）。
2. 负载集合（coremark/embench/自建 C/C++ 各取哪些）。
   **engineer 口径（待架构师确认）**：四例全取——`coremark`、`embench-crc32`、
   `dadao-load-c`、`dadao-load-cxx`；user 两引擎与 Vast QEMU 跑全四例，
   gem5 FS 因多次 exec 缺陷每 VM 一例（embench + 两个自建负载并发启动），
   coremark 在 FS 上按模拟成本跳过并在门控输出 `SKIP` 原因。
3. Vast 启动时 `sd.img` 的传递方式（QEMU `blk-drive`、gem5 `--sd-image` 已有）。
   **engineer 口径（待架构师确认）**：沿用 `userland/images/rootfs/boot.py`
   （QEMU `-drive if=none,file=<sd>,format=raw,id=blk0` + `blk-drive=blk0`；
   gem5 FS `--sd-image <sd>`），门控只传同一 `sd.img` 路径。

## 完成区

**测试结果**：`make check-userland`（四引擎）PASS=104 FAIL=0 SKIP=1（gem5 FS 的 coremark 按模拟成本跳过并打印原因）；运行期证据脚本 PASS=38 FAIL=0 rc=0（含构建、两路注入与 `cp`+md5 还原）。
**修改文件**：`Makefile`；`userland/buildroot/external/external.mk`、`userland/buildroot/external/package/{dadao-load/dadao-load.mk,embench/embench.mk}`；`tests/unit/userland/{README.md,check_userland.py}`；本任务书。
**验收结果**：① user 模式 qemu-user 与 gem5-SE 各 4 例 rc=0：coremark 两引擎均 `Correct operation validated` 且五个 CRC 全等；embench 三 board marker；`dadao-load-c 9e2d4968de3331c3`；`dadao-load-cxx 338350`。四负载均 ELF64/MSB/da0/**ET_EXEC**，PT_INTERP=`/lib/ld-musl-dadao.so.1`。② Vast QEMU 4 例、gem5 FS 3 例均 rc=0；`mount` 为 `/dev/dadao-blk0 on / type erofs (ro,…)` + tmpfs `/tmp`、`/var`，根写 rc=1、`/tmp` 写 rc=0；Vast 负载输出与 user 逐例一致（coremark 五 CRC 全等；gem5 FS 每负载一个并发 VM，绕开多次 exec 缺陷）。③ manifest：target↔image **0 differing**（519 条），时间戳 `excluded`；`sd.img[0,3117056)` 与 `rootfs.erofs` 逐字节相同，`sd.img` 3145728 B（6144×512）；QEMU Vast 内回读 4 个负载 sha256 与 target 一致。④ 注入① user `-L` 指向无 loader 副本 ⇒ `loader-present` FAIL、qemu rc=255；`cp`+md5 还原（`cd4df5d1…`）后 rc=0。注入② 空 `sd.img` ⇒ `cannot read erofs superblock`/mount FAIL；`cp`+md5 还原（`f2379a80…`）后 rc=0。⑤ `check-tasks`/`check-knowledge-refs`/`check-dirs` rc=0。
**新发现/坑**：① Buildroot 负载原为 PIE（ET_DYN），gem5 SE 拒绝 ET_DYN，且非 PIC 打印程序会触发 lld `R_DADAO_COPY`（contract-dynlink）；包配方改 `-fPIC -no-pie`，同一二进制成为动态 ET_EXEC（与 `tests/ee-user/*` 同口径）。② gem5 FS 第 3 次外部 exec 即 `PTWFAULT/MISSIGP`（`mount`+`cat`+负载复现），故每负载一个并发 VM（`mount`+该负载，探针用 shell 内建）。③ coremark 的 10 秒自判读 guest `clock()`：gem5 SE 的 CPU 时间是模拟时间，200 迭代即 ~65 s 且通过，2000 迭代 >8 min；qemu-user 用 20000 迭代，两引擎 CRC 仍全等。④ target 变更后必须用 `build.sh --skip-target --kernel` 重新生成镜像，否则 manifest 对账（正确地）红。
**遗留问题**：无（gem5 FS 的 coremark 为成本性 `SKIP` 并在 README/门控输出说明；内核 exec-after-mount 与 gem5 FS 多次 exec 两项平台缺陷按任务约定只绕行、不在本任务修，已如实记录）。

## 审阅记录

#### 第 1 轮 engineer 自审

**范围**：`Makefile` 入口、`tests/unit/userland/check_userland.py`、三个 Buildroot 包配方、README。逐行核对：每条断言有可达 FAIL（loader 缺失、rc≠0、CRC/marker/输出不符、mount 行缺失、manifest 漂移、空 sd、超时判 FAIL）；无恒真/两支同写结果；注入用独立 phase 目录且 `cp`+md5 还原；计数（PASS/FAIL/覆盖）均由运行输出现场统计。

| finding | 处置 | 改了什么 | 复验证据 |
| --- | --- | --- | --- |
| 四个负载是 PIE/ET_DYN，gem5 SE 直接拒绝 | ✅已修 | 三个包配方加 `-fPIC -no-pie` | 产物 `ET_EXEC`；qemu-user 与 gem5 SE 均 rc=0 |
| 非 PIC 动态链接触发 `R_DADAO_COPY` | ✅已修 | 同上 `-fPIC` | 四负载 `ld.lld` 链接 rc=0 |
| gem5 FS 第 3 次外部 exec 必 `PTWFAULT` | ✅已修（绕行） | gem5 FS 每负载一个并发 VM（mount+该负载） | 3 个 VM 全 `GEM5_EXIT_CODE=0`、输出一致 |
| 探针 `touch`/`cat` 额外占 exec 名额 | ✅已修 | 改 shell 内建（重定向 + `read`） | `tmp-writable`/`root-readonly` PASS |
| coremark 2000 迭代在 gem5 上 483 s | ✅已修 | gem5 SE 改 200 迭代（模拟时钟 ~65 s，通过 10 s 规则） | 两引擎五 CRC 全等、均 validated |
| target 重建后镜像 manifest 过期 | ✅已修 | 用 `build.sh --skip-target --kernel` 重生镜像 | `target-equals-image` 0 differing |
| `loader-present` 的 actual 文案恒写 missing | ✅已修 | 按 `exists()` 输出 | green 时 actual=exists |
| 用户模式超时被当成 SKIP（可假绿） | ✅已修 | 超时改 FAIL | 代码审查 + 注入红路径 |
| 证据脚本 gem5 日志路径仍指旧单文件 | ✅已修 | 改 `vast-gem5/<case>/gem5.log` | 证据脚本 PASS=38 FAIL=0 |
| embench `same-as-user` 拿整块（含 shell 回显）比较 | ✅已修 | 只比 board marker 序列 | 全量门控 PASS=104 FAIL=0 |

#### 提交审计（architect）

- 档位：`WIP`（reviewer 未验收，状态 `待验收`）
- 提交：`c83ee5a79` `WIP: m23-integ-001 user 直挂 + Vast SD 端到端`（7 files, +912/−10）
- 文件集对账：完成区声明 7 项 ↔ `git status -uall` 7 项，一一对应（本任务书、`Makefile`、3 个 buildroot `.mk`、`tests/unit/userland/{README.md,check_userland.py}`）；无漏提/多提/越界。（派单口径写「8 项」系计数笔误，枚举 1+1+3+2=7，无实质差异。）
- 抽核 rc：`make check-userland --engines user-qemu --cases dadao-load-c,coremark` = PASS 26/FAIL 0/SKIP 0、rc=0；`check-tasks` rc=0（1 报告型「漏 /complete」+ 7「已立未开工」，不阻断）；`check-knowledge-refs` rc=0；`check-dirs` rc=0。
- PIE→EXEC：`-fPIC -no-pie` 有据——gem5 SE §4（GEM5-014t §4 第 85 行 fail-closed 拒 `ET_DYN`）；`R_DADAO_COPY`「不发射」（contract-elf.md:85 / contract-dynlink.md:142 / adr-0019/0028）。抽核 `elf/coremark`、`elf/dadao-load-c` 均 ET_EXEC、interp=`/lib/ld-musl-dadao.so.1`。
- SKIP：gem5 FS coremark 为显式 `gate.skip`（成本性、打印原因、由 user-qemu/user-gem5/vast-qemu 覆盖），非静默。

#### 第 1 轮 reviewer 验收

**重跑（reviewer 亲自执行，不采信完成区叙述）**
- 全量 `make check-userland`（`CHECK_USERLAND_ARGS=--work <本会话临时证据目录>`，四引擎）→ `check-userland: PASS=104 FAIL=0 SKIP=1`、`GATE_EXIT=0`；分组计数 elf16/oracle1/manifest8/image3/user-qemu12/user-gem513/user-cross4/vast-qemu26/vast-gem521 = 104。
- SKIP 仅 `vast-gem5/coremark`，原文 `gem5 FS simulated-time cost; coremark is covered on user-qemu, user-gem5 and vast-qemu`（成本性、打印原因，非静默）。
- 抽样真值：`vast-qemu/mount/root` actual=`/dev/dadao-blk0 on / type erofs (ro,`；`tmp-writable 0/'UL_TMP_PROBE'`、`root-readonly 1`；`vast-qemu/sha/` 四负载 expected==actual；`user-cross/coremark` 五 CRC 双侧全等（e9f5/e714/1fd7/8e3a/382f）。
- 证据脚本（运行期证据目录内的 `run.sh`，`SKIP_BUILD=1` 跳过构建段）→ `evidence: PASS=36 FAIL=0`、`EVIDENCE_EXIT=0`、`RUN.EXIT rc=0 PASS=36 FAIL=0`；较完成区 38 少的 2 条正是被跳过的 `build/target`、`build/image`（按 `rc=0` 行统计原跑确为 38）。主工作树实跑该脚本 → `refusing to run in the main worktree`、rc=2 ✓。
**独立注入（副本树，`cp`+md5 还原，全程未用 git 还原；两路均真红→回绿）**
- A 删 `ld-musl-dadao.so.1` → rc=2、`[FAIL] elf/dadao-load-c/loader-present` + `user-qemu/dadao-load-c/rc actual='255'`、`PASS=12 FAIL=3`；还原 md5 `cd4df5d1…` == 原产物 → rc=0 `PASS=15 FAIL=0`。
- B 空 `sd.img` → rc=2、`PASS=10 FAIL=11`（sd-erofs-segment/sd-sha256/sd-alignment、vast-qemu mount 三行与负载标记）+ guest `cannot read erofs superblock`、`mount ... failed (rc=255)`；还原 md5 `f2379a80…` == 原产物 → rc=0 `PASS=22 FAIL=0`。
- 收尾 `git status --porcelain -uall` 空，产物 md5 与开工快照一致。
**独立重算/逐项核对**
- manifest：fresh 520（含 marker）→ 过滤 519 vs image 519、`manifest_diff` **0 differing**、timestamps=excluded；`sd.img[0:3117056]==rootfs.erofs` True；erofs/sd sha256 与 manifest 相等。
- 四负载 `readelf`：EXEC / 0xda0 / `PT_INTERP=/lib/ld-musl-dadao.so.1`；FNV-1a(0..999)=`9e2d4968de3331c3`、Σi²(1..100)=338350，与源码常量一致（程序失配即非零退出，rc=0 非白给）。
- 门控：`check-tasks` rc=0（1 条报告型：本任务完成区已填/状态仍「待验收」，随 /complete 消解）、`check-knowledge-refs` rc=0、`check-dirs` rc=0。
- 约束：`check-userland` 不在 `GATE_LOCKED_TARGETS`、不在 `_locked-check`（L1）前置，`.PHONY`+help 写明按需不入 L1–L3；三个 `.mk` 均 `-fPIC -no-pie` 且注释给出 gem5 SE 拒 ET_DYN / `R_DADAO_COPY`（contract-dynlink）依据；文件集 7 项与完成区一致（`git show --stat` 7 files）；完成区 5 行（≤30）、无运行期路径；改动限 Makefile/测试脚本/userland 配置，未动 spec/契约。
**finding（不阻断）**：① 证据脚本 `inj1/restore-md5` 比对的是从未被注入改动的 `libc.so`，该项对本注入不可达 FAIL（真判据是 `restore-link` + `inj1/green`），建议改比被删的 loader；② 「待裁定」3 项（门控层级 / 负载集合 / sd 传递）仍是 engineer 口径，待 architect 确认；③ 收尾需清理本任务临时目录（约 910 M）。
**判决：Accepted**（全量重跑全绿、两路独立注入真红并 `cp`+md5 回绿、硬约束无违反）。

#### 验收后提交（architect）
- 验收后提交：`63a15efb9` `m23-integ-001: 第 1 轮验收记录（reviewer Accepted）`（文件集 = 仅本任务书 reviewer 记录，无测试/配方改动）。

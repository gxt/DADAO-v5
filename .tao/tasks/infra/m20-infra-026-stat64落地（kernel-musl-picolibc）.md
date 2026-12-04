# m20-infra-026: stat64 落地（kernel/musl/picolibc）

**模块**：infra
**项目里程碑**：M20
**依赖**：m20-spec-013（0.9.5 语义先落）
**可并行分片**：否（跨 kernel/musl/picolibc 三组件，共享 sysroot 与源树）
**预估**：1–1.5 天（参照 `m20-infra-024` 同类跨组件 ABI 对齐的派单→合入实测）
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**执行环境**：本地

## 背景

`m20-spec-013`（0.9.5）已把 `struct stat` 家族 64 位（`nlink_t`/`blksize_t`/`blkcnt_t`/`ino_t`/`dev_t`/`off_t` = 64 位，三家 LP64 一致）落成 spec/契约口径。本任务在三处 ABI 真源实现该口径，使 `sizeof(struct stat)` 与字段偏移在 kernel / musl / picolibc 三方一致，并让 `stat`/`fstat`/`lstat` 用例在 qemu-system / qemu-user 通过。

> 前置参考：`m20-infra-025`（ABI 类型宽度审计）的 stat 家族盘点结论供参照；本任务按 0.9.5 口径直接落地，不依赖其完成状态。

## 范围（逐个组件）

1. **kernel UAPI**：`arch/dadao` 的 `stat` 族 64 位——必要时新增 `arch/dadao/include/uapi/asm/stat.h` 覆盖 asm-generic（专用 `struct stat` 或 `__ARCH_WANT_STAT64`），字段宽度/偏移以内核 asm-generic 64 位布局为基准（三家 LP64 一致）。
2. **musl**：`arch/dadao/bits/stat.h` 对齐 64 位布局（`struct stat`/`stat64` 字段偏移、`dev_t`/`ino_t`/`off_t`/`blksize_t`/`blkcnt_t`/`nlink_t` 宽度）。
3. **picolibc**：`struct stat` 对齐 64 位布局（`machine/_types.h` / `sys/stat.h` 的 stat 结构字段宽度/偏移）。
4. **门控/测试**：`check-config-pins` / ABI 一致性测试（三组件 `sizeof(struct stat)` + 字段偏移比对）。
5. **重建**：可能需要重建工具链/sysroot（musl/picolibc 与内核 UAPI 头变更 ⇒ 私有 build，禁写共享源/共享安装根）。

## 验收

1. 三组件 `sizeof(struct stat)` 与各字段偏移一致，给出现场数字（`sizeof`/`offsetof` 输出）。
2. `stat` / `fstat` / `lstat` 用例在 qemu-system 与 qemu-user 均 PASS（贴真实 rc）。
3. **注入可达 FAIL**：任一侧回退 32 位（如 `off_t` 改 32 位）⇒ 对应用例红；`cp`+md5 还原 ⇒ 回绿（贴真实 rc）。
4. 不改 `spec/`/契约（0.9.5 口径已由 `m20-spec-013` 锁定）。

## 约束

- 私有树 / 私有 build：`tools/infra/private_source.sh <c> <task-id>` + 私有 build；不写共享源树 / 共享安装根；不提交 git。
- 证据脚本 = 运行期证据目录内固定名 `run.sh`；完成区 ≤30 行、无运行期具体路径。
- 号段 `ISS-m20-680`–`689`。
- 独立 worktree（分支 `m20-infra-026`）。

## 完成区

**测试结果**：运行期证据 `run.sh` 66/66 PASS（日志 `m20-infra-026-*.log`）。
**修改文件**：`components/linux/{series,changelog.md,patches/arch/dadao/include/uapi/asm/stat.h.patch}`；`components/musl/{changelog.md,patches/arch/dadao/{bits/alltypes.h.in,kstat.h}.patch}`；`components/picolibc/{series,changelog.md,patches/{libc/include/sys/stat.h,libc/machine/dadao/machine/{_types.h,meson.build}}.patch}`；`components/qemu/{changelog.md,patches/linux-user/{syscall_defs.h,dadao/target_structs.h}.patch}`（qemu-user 验收必需的镜像）；本任务书。
**验收结果**：三组件现场数字一致：`sizeof=144 align=8`；`dev=0 ino=8 mode=16 nlink=24 uid=32 gid=36 rdev=40 size=56 blksize=64 blocks=80 atim=88 mtim=104 ctim=120`；`nlink=8 blksize=8`。qemu-user libc-test `functional/stat` rc=0；qemu-system `functional/stat` + 自建 `stat/fstat/lstat` 用例 rc=0。四路注入均红、`cp`+md5 还原回绿：musl `blksize_t`→32（`sizeof=136`，family rc=1）、kernel `st_nlink`→32（`st.st_size==5 failed: 65536 vs 5`，probe rc=1）、picolibc `__blksize_t`→32（static assert rc=1）、qemu `target_stat.st_nlink`→32（`QEMU_BUILD_BUG_ON`，build rc=2）。门控 rc=0：`check-config-pins`（84 项）、`check-patch-tree`（私有源根，483 patches）、`check-index-blobs`（365 new-file）、`check-component-changelog`、`check-no-residue`。共享安装根未写：安装根 `qemu-dadao` `b8d7d1fb…`、安装根 `libc.a` `8957f63e…`；共享源树 `libc.a` 产物为 `c922abd4…`（均任务前，`shared-roots.txt`）。
**新发现/坑**：目标布局为 **144 B**（`nlink@24`、`blksize@64`；审计「仅 blksize→128B」不成立）；picolibc `<sys/cdefs.h>` 有 `__unused` 宏，成员改用 `__unused4/5`，且其 `sys/stat.h` 无 machine 覆盖机制、只能改组件共享头（本组件仅构建 `dadao-unknown-elf`）；`functional/stat` 不调 `lstat` 且对 32 位 blksize 偏移不敏感 ⇒ 自建 `stat/fstat/lstat` 用例作注入判据（注入选本轮实际加宽的 nlink/blksize，而非本已 64 位的 off_t）；qemu-user 的 `target_stat` 必须同步，否则 guest 字段整体错位（已实现并由 `QEMU_BUILD_BUG_ON` 钉住）。
**遗留问题**：无（`signal.h`/`ucontext`/`rusage` 及 `m20-infra-027/028` 的 D01/D02/D06/D16–D20 未触碰）。
**复核**：第 1 轮 Accepted（2026-12-04；66/66、独立注入 3 路红/还原绿、sizeof=144/偏移一致）。

## 审阅记录

#### 第 1 轮 engineer 自审

**审查范围**：四组件补丁集 + 证据脚本（逻辑、布局、注入、路径）。
**逐行结论**：
- kernel：`struct stat` 字段顺序与 asm-generic 一致，仅加宽 nlink/blksize；`cp_new_stat` 按成员赋值、`INIT_STRUCT_STAT_PADDING` 清零 pad；`headers_install` 实测 144 与全部偏移。
- musl：删两行窄化 typedef，generic `bits/stat.h` + `arch/dadao/kstat.h` 自动得 144；`fstatat_kstat()` 逐字段赋值无截断；qemu-user `functional/stat` 绿。
- picolibc：`_types.h` 覆盖 `__blksize_t`、`sys/stat.h` 补 pad；`install_headers` 排除 generic `_types.h`；target static assert 与 target 运行报告一致。
- qemu：DADAO 专用 `target_stat`，guest 直接读该缓冲区；编译期钉 144/24/56/64/80/128。
**findings / 处置**：
| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 qemu `target_stat` 不在任务书三组件范围，但 qemu-user 验收必须同步 | ✅已修（完成区披露） | `syscall_defs.h` DADAO 分支 + `target_structs.h` 编译期钉 | qemu-user `functional/stat` 绿；qemu 注入 build rc=2 |
| F2 picolibc `__unused` 是宏，成员名冲突导致全库编译失败 | ✅已修 | `sys/stat.h` 改 `__unused4/__unused5` | picolibc 构建 rc=0、smoke PASS |
| F3 `make_patch` 刷新了 11 处无关补丁的旧 index 行（新增 churn） | ✅已修 | 4 份 linux + 4 份 picolibc + 3 份 qemu 恢复为 HEAD 内容 | 最终 `git status` 组件侧 11 改 + 3 新，均在任务范围 |
| F4 `run.sh` `local tag=$1 out=$RUN/$tag` 在 `set -u` 下 unbound；`cd` 后相对 QEMU 路径失效；headers 路径双前缀 | ✅已修 | 拆分 local、QEMU 用绝对路径、INSTALL_HDR_PATH 用绝对 `$RUN` | run.sh 66/66 PASS |
| F5 `functional/stat` 不调 `lstat`，且对 blksize 加宽不敏感（注入后仍绿） | ✅已修 | 新增 `stat_family.c` 覆盖 stat/fstat/lstat + blocks/width 检查 | musl 注入 family rc=1、还原 rc=0 |
| F6 审计「仅 blksize 64 → 128B」与实测不符 | ✅按实测记录 | 144B（nlink/blksize 都加宽） | headers_install/guest/picolibc 三方 144 |

**判决**：全部 finding 已修，状态标「待验收」。

#### 第 1 轮 reviewer 验收

**重跑记录**（判决只基于本审自己执行的命令与退出码；证据脚本 = 仓库根执行运行期证据目录内的 `run.sh`）
- `run.sh`（本审第 1 次）：`m20-infra-026 evidence: PASS (66 checks)`、`EXIT=0`、`[FAIL]` 0 条。
- 独立注入①（**补丁级**：改 `components/qemu/patches/linux-user/syscall_defs.h.patch` 的 `st_nlink`→`abi_uint`）：重跑同一 `run.sh` ⇒ `EXIT=1`、`evidence: FAIL (1/66)`，`check-patch-tree` 报 `2 problem(s)`（⑥ patched-index blob differs / ⑨ HEAD diff differs，均指该文件）；`cp`+md5 还原（`fba43c16…` 与验收前一致）后重跑 ⇒ `PASS (66 checks)`、`EXIT=0`。
- 独立注入②（**产物级**：私有 qemu `target_stat.st_nlink`→`abi_uint`）：重建 ⇒ `RC=2`、78 处 `static assertion failed`（`sizeof != 144`、`offsetof st_nlink != 24`…）；`cp`+md5 还原（`ff81626b…`）⇒ 重建 `RC=0`、私有树 `dirty=0`。
- 独立注入③（**产物级**：私有 musl `alltypes.h.in` 加 `TYPEDEF int blksize_t;`）：guest `RC=1`、`sizeof=136 align=8`、`widths: blksize=4`、`stat-family fails=2`；`cp`+md5 还原（`511dfaad…`）⇒ guest `RC=0`、`sizeof=144`、`fails=0`。
- 在主工作树执行 `run.sh` ⇒ `refusing to run in the main worktree`、`RC=2`（ISS-left-019 拒跑实测）。
- 门控（本人重跑，全 rc=0）：`check-config-pins`（检查 84 项、失败 0）、私有源根 `check-patch-tree`（`12 patch set(s), 483 patches OK`、0 problem）、`check-index-blobs`（`365 new-file patch(es) OK`）、`check-component-changelog`（`11 文件 × 4 断言 = 44 项` PASS）、`check-no-residue` PASS。
- 三组件现场数字（重跑所得，与完成区逐字一致）：`sizeof=144 align=8`；`nlink=24 size=56 blksize=64 blocks=80 atim/mtim/ctim=88/104/120`；`widths: nlink=8 blksize=8` —— kernel `headers_install` 生成头 / musl guest / picolibc target 三处同值；qemu-user `functional/stat` rc=0、qemu-system `functional/stat` + 自建 `stat/fstat/lstat` rc=0。
- 快照对账：验收前后 `git status --porcelain -uall` 15 行逐行相同、15 个变更文件 md5 逐个相同；4 个私有树 `dirty=0`。
- 共享树：`find` 实测 engineer 跑批窗口（10:46–10:53:30）与本审 `run.sh` 窗口（11:05:48–11:08:06）内 `.dadao/**`、共享源树**无内容写入**（仅门控 `git apply` 临时索引落的 `.git/objects`）；共享 `qemu-dadao` `b8d7d1fb…`、共享 musl `libc.a` `c922abd4…` 与 `shared-roots.txt` 一致且均为任务前产物。

**约束核验**：① 三组件 144 B 与 `nlink@24/size@56/blksize@64/blocks@80`、时间 `88/104/120` 一致 ✅；② qemu 专用 `target_stat` + `QEMU_BUILD_BUG_ON` **属本任务必需**（musl 加宽后通用 `target_stat` 的 `st_nlink` 在 @20，不同步则 qemu-user 字段整体错位、验收第 2 条无法达成），且已列入完成区「修改文件」并注明理由 ⇒ 判定合理越界且已披露 ✅；③ 四路注入均可达 FAIL、`cp`+md5 回绿（本审独立复现 3 路，含脚本未覆盖的补丁级一路）✅；④ `spec/`、`.tao/contracts/` 零改动、0.9.5 未升版，`signal.h`/`ucontext`/`rusage` 未动 ✅；⑤ 私有树/私有 build、未写共享安装根 ✅；⑥ 任务书无运行期路径、完成区 9 行、自审 21 行、注入各用独立 tag/目录（ISS-m20-161）✅；⑦ 默认共享源根 `check-patch-tree` `RC=1`、`16 problem(s)`，**全部落在本任务 4 个组件**且形态均为「补丁集尚未进共享源树/HEAD」⇒ 合入前 in-flight 预期红，与私有源根 483/0 互证（私有树承载本任务补丁，其余组件两侧同绿）✅。
**发现（不阻断）**：a) 共享源根门控合入前保持红，architect 合入后须复跑确认转绿；b) 完成区「共享 `libc.a c922abd4…`」实为共享源树产物，共享安装根的 `libc.a` 是另一 md5（`shared-roots.txt` 两者都记了，均任务前）；c) 运行期临时目录留有注入 `.bak` 与中间产物，`/complete` 收尾时清理。
**判决**：**Accepted** —— 验收命令块在本审重跑下全部通过、约束无违反、输出与完成区逐字一致；架构师仍需终审。

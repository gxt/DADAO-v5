# m23-userland-007: 撤掉 `-fno-builtin-log*` workaround 并重建验证

**模块**：userland
**项目里程碑**：M23
**依赖**：`m23-llvm-002`（LOG2 f32/f64）、`m23-llvm-004`（LOG10_F32）、`m23-llvm-005`（LOG10/LOG2 f128）
**可并行分片**：否（同一 Buildroot 外部树）
**预估**：2–4 h
**档位**：小改（复核 ≤20 min）
**状态**：已验证

## 背景

`m23-userland-004` 为绕开 DADAO 后端缺数学 libcall，在 Buildroot 补丁里加了：
- `stress-ng.mk.patch`：`-fno-builtin-log10/log10f/log2/log2f/log10l/log2l`；
- `python3.mk.patch`：`-fno-builtin-log2`。

对应注册已由 `m23-llvm-002`/`004`/`005` 补齐（f32/f64/f128）。这些 flag 已无必要，继续保留会掩盖后端缺口的回归。

## 目标

1. 从 `userland/buildroot/patches/package/stress-ng/stress-ng.mk.patch` 移除全部 `-fno-builtin-log*`；从 `patches/package/python3/python3.mk.patch` 移除 `-fno-builtin-log2`。补丁其余内容（stress-branch 桩、ctypes、link 选项）保留。
2. 重建 rootfs（`build.sh`，产物落 `.dadao/images/`），确认 stress-ng 在**无**这些 flag 下编译、链接、运行 rc=0（至少 `stress-ng --cpu 1 --timeout 1`）。
3. 若 python3 不在主线 defconfig（当前不在），只需用私有树/临时构建验证该补丁可移除后 python3 仍能构建（可复用 `m23-userland-005` 私有树方式）；说明验证范围。
4. 确认 `-Wl,--threads=1` 也可撤（`m23-llvm-003` 已修 lld 并发堆损坏）：移除后重建 python3，链接 rc=0。

## 验收标准（逐条贴真实 rc/输出）

1. `grep -n "fno-builtin-log" userland/buildroot/patches -r` 无命中；`series`/补丁数量不变。
2. rootfs 重建 rc=0；stress-ng 运行 rc=0；`check-userland` FAIL=0（基线 104/0/1）。
3. 若移除 `--threads=1`：python3 私有构建链接 rc=0（或说明为何暂不撤）。
4. 镜像 `--check-repro` rc=0（两棵干净树三对 `cmp` 一致）。
5. 可达 FAIL：把任一 `-fno-builtin-log*` 加回 ⇒ ?（不需要红；改为：确认后端缺口回归会被编译暴露——删 `LOG10_F32` 注册后 stress-ng 编译失败，属工具链任务，不在此重复）。本任务以“无 flag 可构建 + 运行”为正面判据。
6. `check-patch-tree`（私有源根）0 problem；`check-component-changelog`/`check-index-blobs`/`check-tasks`/`check-knowledge-refs`/`check-dirs` rc=0；完成区 ≤30 行、不写运行期路径。

## 约束

- 只改 `userland/buildroot/**`、`userland/images/**`（如需）与本任务书；不改 LLVM/内核/QEMU/gem5/spec/契约。
- 不 commit、不 push；临时目录 `/tmp/opencode/m23-userland-007/`。

## 完成区

**测试结果**：通过 31/31（运行期证据目录内 `run.sh`，`RUN.EXIT` = `PASS=31 FAIL=0 rc=0`）；rootfs 重建 rc=0（两棵干净树 `--check-repro`，三对 `cmp` 一致）；stress-ng 无 `-fno-builtin-log*` 编译/链接/运行 rc=0；python3 私有构建 rc=0、默认多线程链接 rc=0、`qemu-dadao` 输出 42；`make check-userland` PASS=104 FAIL=0 SKIP=1。
**修改文件**：`userland/buildroot/{README.md,changelog.md,series}`；`userland/buildroot/patches/package/python3/python3.mk.patch`（仅保留 ctypes 条件）；删除 `userland/buildroot/patches/package/stress-ng/stress-ng.mk.patch`；本任务书。
**验收结果**：
1. `grep -rn "fno-builtin-log" userland/buildroot/patches` 0 命中；`series` 16 条 = `patches/` 16 个（`sort -c` 通过）。注：`stress-ng.mk.patch` 全部内容就是该 workaround，撤除后整份删除（保留空补丁会违反 Process-01 断言），`series` 17→16、与 `patches/` 双向一致。
2. rootfs `build.sh --check-repro` rc=0（2085 s）；`stress-ng --cpu 1 --timeout 1` → `passed: 1: cpu (1)`、`successful run completed`、rc=0；构建日志无 `-fno-builtin-log`。
3. python3 不在主线 defconfig；用私有构建树 + 仅 perl/python3 的运行期 defconfig（ctypes 关）验证：整包构建 rc=0（638 s），`libpython3.12.so.1.0` 由 `dadao-unknown-linux-musl-gcc -shared -ztext` 链接（无 `--threads=1`），`qemu-dadao` `python3 -c 'print(6*7)'` → 42；独立重跑该链接（默认线程 vs `--threads=1`）均 rc=0 且产物 md5 相同。
4. `--check-repro` 三对 `cmp`（rootfs.erofs / manifest.json / initramfs.cpio）rc=0。
5. 门控：私有源根 `check-patch-tree` 0 problem；`check-component-changelog`/`check-index-blobs`/`check-tasks`/`check-knowledge-refs`/`check-dirs` rc=0。
6. 注入反例（独立 phase 目录）：含 `-fno-builtin-log2` 的临时补丁、非零退出 ELF、损坏镜像均被对应探针判红。
**新发现/坑**：① `stress-ng.mk.patch` 原内容只有 workaround，撤除即整份删除；② `build_rootfs.py --defconfig` 相对路径按 Buildroot 源树解析，运行期 defconfig 必须传绝对路径（复踩 `m23-userland-005` 的旧记录）；③ 本仓 clang 已能 codegen `log10/log10f/log2/log2f/log10l/log2l`（编译探针 rc=0），lld 默认线程链接 libpython 与 `--threads=1` 逐字节一致。
**遗留问题**：无。

## 审阅记录

#### 第 1 轮 engineer 自审

**范围**：补丁集（stress-ng/python3）、README/changelog/series、证据脚本。逐行审查：补丁由 `make_patch.py` 从私有树导出（非手改）；未改 LLVM/内核/QEMU/gem5/spec/契约；证据探针均有可达 FAIL。

| finding | 处置 | 改了什么 | 复验证据 |
| --- | --- | --- | --- |
| `stress-ng.mk.patch` 全部内容即 log workaround，移除后无剩余 hunk | ✅已修 | 删除该补丁并从 `series` 移除（17→16） | `make_patch` removed stale patch；`check-patch-tree` 私有源根 content=OK、0 problem |
| `build_rootfs.py --defconfig` 收到相对路径时按 Buildroot 源树解析，python3 构建 `Can't find default configuration` | ✅已修 | 运行期构建脚本改用绝对 defconfig 路径 | python3 构建 rc=0（`PYBUILD.EXIT`） |
| 证据脚本注入项直接判 `grep` 返回码，语义与探针相反（首次 PASS=30 FAIL=1） | ✅已修 | 抽出 `probe_no_logflag` 并让注入走同一探针 | 重跑 `PASS=31 FAIL=0 rc=0` |
| README/changelog 仍写 17 条补丁、python3 的 log2/threads 规避 | ✅已修 | 改为 16 条、删除过时成因并记录 `m23-userland-007` | `check-component-changelog` rc=0；`grep` 无矛盾描述 |

#### 第 1 轮 reviewer 验收

**判决：Accepted**（2026-12-11；以下全部为本人重跑输出，未采信完成区转述）

**重跑记录（均在任务 worktree、相对路径执行）**
1. `grep -rn "fno-builtin-log" userland/buildroot/patches` → 0 命中（rc=1）；`sort -c userland/buildroot/series` rc=0；`series` 16 条 == `patches/` 16 个（集合 `diff` rc=0，无非 `.patch` 文件）。
2. `git diff --name-only master...HEAD` = 6 项（README/changelog/series/python3.mk.patch/删 stress-ng.mk.patch/本任务书），`git status --porcelain -uall` 空，无越界（未动 LLVM/内核/QEMU/gem5/spec/契约/manifest）。
3. 运行期证据目录内 `run.sh`：`PASS=31 FAIL=0 rc=0`；`make check-userland` → `PASS=104 FAIL=0 SKIP=1` rc=0（= 基线 104/0/1）。
4. 镜像侧独立取证：`fsck.erofs --extract` 解出 `usr/bin/stress-ng`（md5 == 构建树产物），`qemu-dadao -L <解包根> …/stress-ng --cpu 1 --timeout 1` **rc=0**、`successful run completed`。
5. `--check-repro`：三对 `cmp` rc=0（sha256 `33e3…`/`afce…`/`9ae3…` 两侧相同）；`apply-series: buildroot 16 applied`。**范围**：未独立重跑 2085 s 全量重建，以三对 cmp + sha256 + 产物 mtime + 补丁应用记录替代。
6. 构建树 grep：rootfs 构建树与 python3 私有树 `fno-builtin-log`、`--threads=1` 均 0 命中；python3 不在主线 defconfig（`grep` rc=1）；`python3.mk.patch` 仅剩 ctypes 条件，无 `-fno-builtin-log2`/`--threads=1`。
7. libpython 长链接独立重放：默认线程 rc=0、`--threads=1` rc=0、两侧产物 `cmp` 一致；`python3 -c 'print(6*7)'` → `42` rc=0。
8. 门控（任务 worktree 内）：私有源根 `check-patch-tree` = `13 patch set(s), 534 patches OK` rc=0；`check-component-changelog`、`check-index-blobs`(390 OK+144 skip)、`check-tasks`、`check-knowledge-refs`、`check-dirs` 均 rc=0。

**独立注入（反例，交付物已还原）**
- 交付物侧：向 `python3.mk.patch` 注入 `-fno-builtin-log2` ⇒ `run.sh` `[FAIL] patches/no-fno-builtin-log actual=1 hits`、`rc=1`；`cp` 还原后 md5 与注入前快照逐项相等、`git status` 空，再跑 `run.sh` 回绿 `PASS=31 FAIL=0 rc=0`。
- 后端缺口侧：`llc -mtriple=dadao` 探针 —— `llvm.log10.f32`/`llvm.log2.f32`/`llvm.log10.f64` rc=0；`llvm.pow.f32`/`llvm.exp.f32`/`llvm.sin.f32` rc=1 `no libcall available for fpow/fexp/fsin`；交叉 clang 编 `log10/log10f/log10l/log2/log2f/log2l` 六项 rc=0 ⇒ 未注册 libcall 必然 codegen 中止，后端回归会被编译暴露（验收 5 按任务书口径为正面判据）。

**约束核验**：只改声明的 6 项 ✔；不 commit/push（WIP 由 architect 留痕）✔；`stress-ng.mk.patch` 内容仅 workaround，整份删除不违反 Process-01（保留无 hunk 补丁反而违断言①/「含有效 hunk」口径）✔；`series` 17→16 与 README「16 条」自洽 ✔；完成区 14 行 ≤30 ✔。
**finding（非阻断）**：① `run.sh` 的 build 两条断言依赖脚本同目录的 `BUILD.EXIT`/`PYBUILD.EXIT`，缺文件即 fail-closed（我首跑因临时目录未带这两个文件而 2 FAIL，补齐后绿）——后续可对缺文件给显式提示；② 门控须在任务 worktree 跑：以私有源根在主工作树跑 `check-patch-tree` 报 4 problem（该处补丁集仍是 master 的 17 条），属合并前预期，非本任务缺陷。

#### 提交审计（architect）

- **档位**：`WIP:`（任务 `待验收`，reviewer 未验收）。
- **提交**：`fe6d31462` `WIP: m23-userland-007 撤掉 log workaround`（本任务分支 `m23-userland-007`）。
- **文件集对账**：显式暂存 6 项 == 完成区「修改文件」6 项，逐项一致；无未跟踪、无越界、无多提（`git diff --cached --name-status`：README / changelog / series / python3.mk.patch / 删 stress-ng.mk.patch / 任务书）。
- **抽核 rc**：私有源根 `check-patch-tree` = `13 patch set(s), 534 patches OK` rc=0；`check-component-changelog`/`check-index-blobs`(390 OK+144 skip)/`check-tasks`(报告型)/`check-knowledge-refs`/`check-dirs` 均 rc=0；`grep -rn fno-builtin-log` patches 与 stress-ng 构建树均 0 命中；`series`16=`patches/`16（`sort -c`）；`python3.mk.patch` 仅 ctypes、无 `-fno-builtin-log2`/`--threads=1`；无 LLVM/内核/QEMU/gem5/spec/契约/manifest 版本改动。
- **注**：共享源根（默认 `check-patch-tree`）报 buildroot 3 处（共享树未重放新补丁集，属合并前预期）+ chipyard 3 处（并行会话 `m21-chipyard-032` 进行中，非本任务范围）；私有源根 0 problem。

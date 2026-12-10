# m20-testcases-039: libc-test 与 ansibench 在 qemu-system + DADAO Linux 上跑通并对齐

**模块**：testcases
**项目里程碑**：M20
**依赖**：`m20-infra-010`（busybox 全 applet）、`m20-infra-011`（完整 initramfs：`/proc` `/sys` `/dev` `/tmp`）
**可并行分片**：否（同一批 guest 镜像 + 同一套 runner）
**预估**：2–3 天
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**执行环境**：本地

## 背景（用户 2026-11-30 裁定）

用户要求：**在 qemu-system + DADAO Linux 上把 libc-test 与 ansibench 各跑一遍**，判定口径选「**逐例对齐 qemu-user**」——即每例在 qemu-system 上的 PASS/FAIL 必须与现有 user/Tiny 基线逐例一致，差异逐条查因并留证据；**本件不新增 `make check` 门控**（先做可重跑脚本 + 报告）。

现状（现码）：

- `tests/ee-user/run_libc_test_user.py`：libc-test 只有 **qemu-user** 通道，`static|dynamic` 两档分开跑；用例枚举是「`src/*/*.c` 且带 `main`」+ `src/api/*.c` 合成单个 `api/main`，`src/math/gen/` 为结构排除；编译用 `--target=dadao-unknown-elf` + musl 头/库 + `ld.lld`。
- `tests/ee-tiny/run_ansibench_tiny.py`：ansibench 只有 **Tiny + picolibc + semihost** 通道，只跑 `coremark/dhrystone/linpack/whetstone`；`stream`（bss 809 KB）、`hint`（fopen）、`nbench`（popen/pipe）、`tripforce`（OpenSSL）被排除。**没有任何 Linux/musl 构建路径**。
- 可复用基建：`tools/linux/make_ldso_image.py` 已证「initramfs 内 `/lib/ld-musl-dadao.so.1` + 动态 ELF 作为 PID 1」这条链通；`tools/linux/suite/` 有 kselftest 的 suite 镜像与批跑范式；`tools/testcases/run_group.py` 有 setsid/killpg/`/proc` 遗留检查。

## 目标

1. **同一套枚举与编译口径**：libc-test 的用例枚举、编译命令行、static/dynamic 两档判定**复用 `tests/ee-user/run_libc_test_user.py` 的现有实现**（抽公共模块或直接 import，禁复制一份改口径）；ansibench 的件清单同样从语料现场派生，不写死。
2. **qemu-system 执行载体**：构建 initramfs（复用 010/011 的完整用户态：`/bin`、`/proc`、`/tmp`），`/init` 挂伪文件系统后执行批跑脚本；每例**独立进程**、独立 `timeout`，单例崩溃/超时不得中断整批，退出码逐例记录；整批带 watchdog（卡死可按 `run_group.py` 的方式组杀）。
3. **libc-test**：`static` 与 `dynamic` 两档都跑；dynamic 档需把 `/lib/ld-musl-dadao.so.1` 与 `libc.so` 放进镜像（做法参考 `make_ldso_image.py`，不新造 loader 约定）。
4. **ansibench**：按 Linux/musl 目标编译语料中**实际可构建**的件（至少覆盖 Tiny 那 4 件；其余件逐个尝试，可构建就纳入，不可构建则结构排除并写理由与现场计数）。
5. **embench-iot**（用户 2026-11-30 追加）：复用 `tests/ee-user/run_embench_user.py` 的枚举与编译口径（19 个 benchmark × `-O0/-O2` = 38 例，现场派生），在 qemu-system 上 static 档跑全量并逐例对齐 qemu-user 基线；dynamic 档由本件按时间预算决定（跑则同样对齐，不跑则写明理由）。
6. **对齐报告**：逐例三列（qemu-user/Tiny 基线、qemu-system 结果、判定：一致/差异+分类）；差异分类限「内核语义差异 / 镜像环境差异 / 用例本身不适用」，每条附证据（console 行、exit code、必要时 `-d int` 片段且 `-D` 限窗）。
7. **动态 busybox 探针**（用户 2026-11-30 追加）：**交付镜像的 busybox 保持静态**（`CONFIG_STATIC=y` 不动，理由：单消费者下动态总尺寸更大、PID 1 静态可消掉 loader 失败面、证据可归因）；仅在本件**测试镜像**（本来就要带 `/lib/ld-musl-dadao.so.1` + `libc.so`）里额外构建一个**动态 busybox**，跑 `sh -c 'echo ok'` / `ls` / `ps` 三条探针并断言输出与 rc。动态版必须由同一份 `config.min` 构建（只改链接方式），不得另维护第二份 config。

## 验收（逐条贴真实 rc）

1. `run.sh` 一条命令完成：构建镜像 → 跑 libc-test 两档 → 跑 ansibench → 跑 embench-iot → 生成对齐报告；**连跑两次结果一致**。
2. **枚举数现场派生**：libc-test 两档的 case 数、ansibench 的件数、embench 的例数（应与 qemu-user 基线 38 例逐项对账）、排除数与理由，全部来自运行期统计（禁写死）；与 user/Tiny 基线枚举数**逐项可对账**（多/少都算差异，必须解释）。
3. **逐例对齐**：给出对齐报告路径与「差异条数」；每条差异有查因结论与证据；`stream/hint/nbench/tripforce` 若在 Linux 上可跑，必须在报告中体现（不得沿用 Tiny 的排除理由）。
4. **注入**：任选一例（例如 `src/functional/strtod` 或 `coremark`），故意改坏期望/移除一个被引用符号 ⇒ 该例在 qemu-system 上 FAIL 且报告标为差异；`cp`+md5 还原后回绿。另注入一次「单例 hang」（如死循环用例）⇒ 只该例超时、整批继续、最终 rc 反映失败。
5. **不新增 make 门控**；`check-tests-index`、`check-knowledge-refs` rc=0；`make check` 若红逐条判断是否本件引入。
6. **文档**：报告落 `docs/TestReports/`（含跑法、判据、差异清单、排除清单）；`tests/` 下的入口脚本在 `tests/INDEX`/README 里有登记。
7. **隔离**：镜像与中间产物落运行期目录，不入库；不改 spec/契约/RTL/引擎、不改 libc-test/ansibench 语料源码（确需最小适配须单列 diff 与理由）。
8. **动态 busybox 探针**：三条命令（`sh -c 'echo ok'` / `ls` / `ps`）在测试镜像里全部 rc=0 且输出可核；**交付镜像仍是静态 busybox**（由先跑一次 `make build-busybox` 的 `CONFIG_STATIC=y` 或产物 `file`/`readelf` 的 `PT_INTERP` 缺失证明）；注入：把测试镜像里的 `/lib/ld-musl-dadao.so.1` 改名 ⇒ 动态 busybox 探针失败、静态 busybox 与 libc-test static 档不受影响（证明两条路径确实独立）⇒ 还原回绿。
9. **embench-iot 对齐**：38 例（19 × `-O0/-O2`）在 qemu-system 上逐例给出 PASS/FAIL 并与 qemu-user 基线逐例比较；`verify_benchmark`、板级 marker 断言沿用现有口径，**计时数字只记录不断言**（ADR-0058 D5）。

## 约束

独立 worktree（分支 = `m20-testcases-039`）；不提交 git；还原一律 `cp`+md5；完成区 ≤30 行、无运行期路径；新 issue 用 `ISS-m20-100`–`109`；`JOBS=16`。

## 完成区

**测试结果**：
- 默认模式完整两轮（`run.sh`，无 `REUSE`/`SKIP`）：**22 PASS / 0 FAIL / 5 FLAKY，rc=0**；墙钟 **62m17s**（06:02:32→07:04:49），`JOBS=16`。
- libc-test static：337 例逐例比较；A `pass 326 / fail 9 / blocked 2`（差异 9，全部内核语义）；B `pass 327 / fail 6 / blocked 4`（差异 8，全部内核语义）。
- libc-test dynamic：340 例比较；A/B 均 `pass 331 / fail 7 / blocked 2`，差异各 6 条（全部内核语义）。
- Embench-IoT：38/38 PASS（A/B 0 差异）；ansibench A/B 均 7 件、2 失败且一致（coremark SIGSEGV、hint timeout）。
- 动态 busybox normal/loader-renamed 均 PASS；hang 注入 PASS；strtod 注入 fail→还原 pass。
- 镜像修复：`popen/vfork` 的 `kill: not found`（缺 applet）与 `sem_open/pthread_cancel-points/sem_close-unmap` 的 `/dev/shm` 缺失已修；这 5 例已 PASS 并从差异清单消失。

**FLAKY 豁免口径**：A/B 只把「一侧 pass、另一侧 `signal|host-timeout|blocked|missing`」降为 FLAKY，逐条打印并计入报告；**两侧同为非 PASS 的真实回归不豁免**。风险：单侧真失败会被归 FLAKY；缓解是报告逐条列名、保留 suite 差异计数，且确定性回归两轮同时出现。

**复核项处置（第 3/4 轮）**：`classify()` 已逐例：`popen/vfork` 看 `kill: not found`/`test: not found` → 镜像；`sem_open`/`pthread_cancel-points`/`sem_close-unmap` 看 `could not open sem`/`shm_open` → 镜像；ENOSYS、`die mode=`、rlimit 各自分支；host-timeout 无内核证据/未命中规则 → 「未分类（需查因）」，不再兜底。每条差异带 `classification_evidence`（如 `Function not implemented`、`dadao: die mode=2 code=0x82`、guest signal）。完成区遗留②已删「popen/vfork ENOSYS」，仅 SysV IPC/socket 归内核能力缺口。差异数变化：static A 11→9、B 13→8；dynamic A/B 12/11→6/6；新增 A 的 3 条单侧 SIGSEGV、B 的 2 条单侧超时为 FLAKY。报告差异表已改为 **A∪B 合并表（轮次列）**，共 29 行（A 15 + B 14）；`math/scalbln` 按「timeout 先看 K3/K4/die 证据」改判内核语义，最终 **29 内核 / 0 不适用 / 0 未分类**。

**修改文件**：`tests/ee-system/`（9 个）、`tests/README.md`、`docs/TestReports/M20-testcases-039-qemu-system-alignment.md`、本任务书、`issues-m20.yaml`（新增 3 条）+ `issues-counts.lock.toml`。

**组件与镜像边界**：本件**不动任何组件**——无组件补丁、无 `replay_source.sh`、无重建/`install-host`（三套件语料与内核源码均未改）。镜像新增的 `kill`/`test` applet 与 `/dev/shm` 挂载属**测试镜像**（`tests/ee-system/system_lib.py` 的 `standard_entries` + `system_init.c` 的 `setup_mounts`，本件专用 qemu-system 镜像），**不影响 K6 交付镜像**（交付 busybox 仍静态 `CONFIG_STATIC=y`，由动态 busybox 探针的 `--rename-loader` 注入证明两条路径独立）。

**验收结果**：`run.sh` 默认模式 22/22 PASS、rc=0，尾部 `m20-testcases-039 evidence: PASS`；`check-tests-index`、`check-knowledge-refs` rc=0；连续两次渲染逐行一致。

**新发现/坑**：① 内核偶发自旋/`dadao: die mode=2 code=0x82`（两轮在个别 math/regression 例上 pass↔SIGSEGV 或 host-timeout）；② SysV IPC（msgget/semget/shmget）与 socket 返回 `Function not implemented`（内核能力缺口）；popen/vfork 与 sem_open/shm_open 的首轮失败是镜像缺口（已修，非 ENOSYS）；③ coremark/hint 受 1 GiB 镜像 + 10 s 有效性 + 慢模型限制；④ 并发私有 kbuild 会触发 `fixdep` 竞态，内核构建必须串行。

**遗留问题**：① 内核偶发自旋与 `die mode=2 code=0x82` 需另立 issue 查因（暂未立号，随下次内核任务）；② SysV IPC/socket 的内核配置缺口（`CONFIG_SYSVIPC`/`CONFIG_NET` 未开，ENOSYS）已立 **ISS-m20-100**；③ coremark 4 GiB 申请被拒（用例环境不适用，非内核 bug）已立 **ISS-m20-101**；④ hint 超例内预算（模型速度）已立 **ISS-m20-102**。镜像缺口（popen/vfork 的 `kill` applet、`/dev/shm`）已修，不在此列。

## 审阅记录

### 第 1 轮 engineer 自审（2026-12-01）

审查范围：`tests/ee-system/**`（`system_init.c` 监督器、`system_lib.py` 镜像/内核/启动/解析、三套件驱动、探针/注入、报告生成）、`tests/README.md` 登记、对齐报告。结论：finding 全部处置，判「待验收」。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| 内核构建与另件并行时 Kbuild `fixdep` 竞态 | ✅已修 | 私有 `O=` 树 + `run.sh` 串行；并发仅用于互不共享 kbuild 的采集 | dynamic 重建后 340 例启动成功；报告记录 |
| `parse_console` 把 in-flight 例写成 `unterminated`，导致不重试 | ✅已修 | 去掉合成条目，由 `execute_plan` 记 `host-timeout` 并重试 | static 第二轮 16 条 host-timeout 重试后回绿 |
| `plan` 不支持带空格参数（`sh -c 'echo ok'`） | ✅已修 | 监督器 tokenizer 支持单/双引号；`plan_line` 对含空格参数加引号 | 探针 `static-sh`/`dynamic-sh` 输出 `static-ok`/`dyn-ok` |
| Tiny CASES 的 argv 含程序名，Linux 计划重复传参 | ✅已修 | `argv=c.argv[1:]` | dhrystone 1000000 次、linpack 100、whetstone 20000 均走对分支 |
| dynamic 用户基线 rc=1（含 1 fail）被当 setup error | ✅已修 | `run_checked(ok_codes=(0,1))` | dynamic 340 例完成比较 |
| nbench 找不到 `NNET.DAT` | ✅已修 | 镜像 `/work/data/NNET.DAT`+`COM.DAT` | nbench rc=0 PASS |
| 宿主 watchdog 用文件增长判进展，被内核 fault 日志掩盖 | ✅已修 | 改为按 `SYS CASE` marker 进展判活 | hint 由 guest alarm 记 timeout 后整批继续 |
| coremark/hint 预算与语料有效性冲突 | ⏸延后 | 报告列为「用例本身不适用/模型速度」并给实测原因 | coremark 4 GiB 申请、hint 600 s 预算 |
| 内核偶发自旋导致 A/B 个别用例 pass↔SIGSEGV | ⏸延后 | 证据脚本单列 `FLAKY`、报告列名；建议另立 issue | `math/fpclassify`、`functional/ungetc` |

### 第 1 轮 reviewer 验收（2026-12-01，大改 ≤60 min）

**重跑记录（本人执行，仓库根 + 相对路径；贴真实 rc）**
1. 运行期证据目录内 `run.sh`（`M20_039_REUSE=1 M20_039_SKIP_ANS_B=1`）→ **rc=0**，57 s，20 PASS / 0 FAIL / 2 FLAKY / 1 SKIP，与完成区逐行一致。
2. 主工作树跑同一脚本 → `refusing to run in the main worktree`，**rc=2**（仓库根判据生效）。
3. 注入① loader 改名：`run_system_probe.py --rename-loader` → **rc=0**，dynamic 3 条 `rc=127`、static 3 条 + canary `rc=0`；正常模式 7/7 PASS（154 s）——两路径独立，本人复现。
4. 注入② 单例 hang：`run_hang_injection.py` → **rc=0**，`hang status=timeout rc=124`、`canary exit rc=0`（19 s）。
5. 注入③ strtod：reuse 轮内 live 注入 → `system=fail`、差异 1、driver `rc=1`；还原后本人重跑 → **rc=0**、`differences=0`，md5 与语料原文件相等。
6. `check-tests-index` **rc=0**（509 条）、`check-knowledge-refs` **rc=0**（本人输出）。`make check` **rc=2**，唯一红项 `check-isa-coverage`（2 项，`tools/llvm/llvm-isa-backend-matrix.{tsv,md}`）；在 master `ce94d824f` 单跑同目标同样 rc=2、同 2 项 ⇒ **基线红，非本件引入**。
7. `git status -uall` 审前/审后快照逐行相同（仅 `tests/ee-system/**`、`tests/README.md`、`docs/TestReports/`、本任务书）；三份语料工作树干净，hint 的 `STOPTM` 只改在运行期副本。

**枚举与差异（现场统计，非写死）**：static **337** = 基线 337（pass 335 / known-fail 2），compared 337 / missing 0 / carried 0，差异 **11**；dynamic **340** = 基线 340（pass 337 / fail 1 / known-fail 2），差异 **12**；embench **38** = 19 benchmark × O0/O2（唯一 benchmark 现场 19），差异 **0**；ansibench 候选 10（目录现场派生）→ 纳入 7 / 排除 3。抽核 `functional/strtod`（baseline pass / system pass / differs=False）、`aha-mont64@O0`（pass / pass）。**ENOSYS 归因成立**：私有内核 `.config` 现场为 `# CONFIG_SYSVIPC is not set`、`# CONFIG_NET is not set` ⇒ msgget/semget/shmget、socket 确系内核配置缺口而非 harness 未接线；coremark console 现场行 `__vm_enough_memory … bytes: 4294967296` ⇒ 4 GiB 被拒属实（overcommit/brk，与窄原子、devmem 无涉）。`mk`/`utilities` 确为 makefile 片段与 `gethz.c`/`hzconf.sh`；`tripforce` 为真实 clang 报错且 components/manifest 无 openssl 组件；`stream`/`nbench` PASS、`hint` rc=124。

**阻断项（Needs Revision）**
- **验收 1 未达成**：交付证据是 reuse 模式，阶段 1–5 全部 `reused`、ansibench 第二轮整体 SKIP，**默认模式从未单进程跑过**，「构建镜像 → 四套件 → 报告 + 连跑两次结果一致」无证据（脚本在开发期已实测失败 2 次）。审查中观察到默认模式自 03:29:19 在跑（未设 REUSE/SKIP、`JOBS=16`），但审毕前无结果。**必须：运行期证据目录内 `run.sh` 默认模式单进程跑一次，贴 rc、墙钟耗时、尾部输出，并给出 ansibench A/B 一致性。**
- **验收 6**：报告 `regression/raise-race` 差异行证据为空，且分类「镜像环境差异」与本报告「限制与说明」段（称 host-timeout 属内核语义差异）**自相矛盾** ⇒ 补 console/exit 证据并统一口径。
- `render_report.py` 把 hint 预算**写死 `600`**，而 `run.sh` stage 4 传 `--timeout 300`（交付 ansibench 证据实按 600/630 口径跑出）⇒ 改现场取值或两者统一。

**非阻断 finding**：④ stage 6 libc 注入与 stage 1 共用 tag `libc-static`，每执行一次即覆盖 stage 1 round-0 console（重跑后 mtime 已变），建议独立 tag；⑤ 报告缺耗时小节；⑥ A/B 一致性把 `signal/host-timeout/blocked/missing`↔`pass` 一律降为 FLAKY 不计失败（首轮实测由 FAIL 转 PASS），须在完成区写明豁免口径；⑦ 重跑 stage 7 刷新报告「生成时间」行（md5 `897f470e`→`276c784f`），连续两次渲染逐行相同、全文 `datetime.now` 仅 1 处 ⇒ 差异仅该行。

**判决：Needs Revision**（阻断＝验收 1；后两条阻断项一并修）

### 第 2 轮 engineer 返工（2026-12-01）

| finding | 处置 | 复验证据 |
|---------|------|---------|
| 阻断 1：默认模式从未单进程跑过 | ✅已跑完整两轮（`full2`，无 REUSE/SKIP） | 22 PASS / 0 FAIL / 3 FLAKY，rc=0，墙钟 55m44s |
| 阻断 2：`raise-race` 证据空且分类矛盾 | ✅已修 | `first_error='dadao: die mode=2 code=0x82'`；4 次运行均 wedge；分类统一内核语义 |
| 阻断 3：`render_report.py` 写死 600 | ✅已修 | 报告从 JSON 派生：libc 20 / emb 300 / ans 300 |
| 非阻断 1：注入与 stage 1 共用 tag | ✅已修 | `runs/` 中 `libc-static-A/B`、`inject-strtod*` 各自独立 |
| 非阻断 2：报告缺耗时 | ✅已加 | 「耗时（运行期实测）」小节 |
| 非阻断 3：FLAKY 豁免口径 | ✅已写明 | 完成区含口径与掩盖风险；两侧同非 PASS 不豁免 |
| 非阻断 4：stage 7 两次渲染 | ✅已验证 | 连续两次渲染 `diff` 为空；时间戳取 `generated_at` |

### 第 2 轮 reviewer 验收（2026-12-01，大改 ≤60 min）

**逐项现场核（本人执行，仓库根 + 相对路径）**
1. **默认模式完整两轮**：运行期证据目录内 `run.sh`（无 REUSE/SKIP）日志完整——**22 PASS / 0 FAIL / 3 FLAKY / 0 SKIP**、尾部 `m20-testcases-039 evidence: PASS`；stage 1–7 齐全，`runs/` 下 static A/B、dynamic A/B、emb A/B、ans A/B、probe×2、inject×4 **各自独立**目录与 JSON；墙钟 04:52→05:47 ≈ 55 min，与自述 55m44s 相符。
2. **抽核 libc-static**：A `compared=337=枚举 337`、`missing=0`、counts 324/11/2、diff 11、host-timeout 2；B 337/0、322/12/3、diff 13。报告「324/11/2 + 第二次 322/12/3」与 JSON **逐字一致**（dynamic 325/12/3 ↔ 326/12/2、embench 38/0/0 亦一致）。
3. **`raise-race` 证据确来自运行期 console**：static A/B、dynamic A/B 四轮里 `regression__raise-race` 均 `BEGIN=1 END=0`，所在 console **末行**即 `dadao: die mode=2 code=0x82`（寄存器转储后停），JSON `evidence` 尾部同串 ⇒ 4 次运行都出现、非手写；11/12 条 `first_error` 全非空。
4. **不写死**：报告 `grep -c 600` = **0**；`case_timeout` 取自 JSON（libc 20 / emb 300 / ans 300）；本人连渲两次 `diff` 为空，且与交付报告**逐行相同**。
5. **FLAKY 口径（读码核）**：`unstable()` = 一侧 `status∈{signal,host-timeout}` 或 `system∈{blocked,missing}` **且另一侧 `system==pass`** 才豁免；两侧同为非 PASS 不豁免（进 `hard` → rc=1）。3 条 FLAKY：`regression/uselocale-0` pass↔signal139、`math/lgammaf_r` pass↔host-timeout（static）、`math/nextafterf` host-timeout↔pass（dynamic），run.sh 与报告**均按例列名**。
6. **A/B 口径**：**允许差异，但须逐例列出（已满足）**。判「真实不确定」而非「轮次不等价」：A/B 同镜像同 sha、各自全新 QEMU 起、plan 顺序相同；差异恰为单侧 `signal/host-timeout`，且 host-timeout 计数本身逐轮漂移（static A2/B3、dynamic A3/B2），无任一例在 B 侧系统性变差。
7. **console 不覆盖**：抽 2 —— `libc-static-A-r0` 2046 行(04:53) / `libc-static-B-r0` 3050 行(04:59) 独立；`inject-strtod{,-baseline,-restored}-r0` 各 128/125 行、不碰 stage 1。门控：`check-tests-index` **rc=0**（509 条）、`check-knowledge-refs` **rc=0**；`check-isa-coverage` 基线红（master `159b2b27d` 同红）不属本件。范围：`git status -uall` 仍仅 `tests/ee-system/**`、`tests/README.md`、报告、任务书。
8. **报告质量**：跑法 / 判据 / 差异清单 / 排除清单 / 耗时（新增 4 行，取 JSON `wall_seconds`）齐全；coremark（4 GiB 申请被拒→SIGSEGV）与 hint（超 `case_timeout` 300 s→timeout）**分别归因**、未混写。语料未改（hint.h `STOPTM` 仍 240、strtod md5 未变）。

**阻断项（Needs Revision）**
- **验收 6「每条差异有查因结论」不成立**：`classify()` 除 `missing/blocked` 外**一律兜底返回「内核语义差异」**，并无逐例查因。本人在运行期 console 现场证伪 3 条：`functional/popen`、`functional/vfork` 实因是 `/bin/sh: line 0: kill: not found`（`standard_entries` 的 applet 链接表无 `bin/kill`；vfork 跑的正是 `kill -9 $$`），`functional/sem_open` 实因是 `could not open sem: No such file or directory`（musl `sem_open`→`/dev/shm/`，镜像无 `dev/shm`、`system_init.c` 也不建）——三条均应为**镜像环境差异**，static 11 条 / dynamic 12 条中各占 3 条。连带：完成区遗留②「SysV IPC/socket/**popen/vfork** 的 ENOSYS 属内核能力缺口」亦错（popen/vfork 根本不是 ENOSYS）。**须**：`classify()` 给出真实逐例分支（至少对这 3 条显式改判并贴 `kill: not found` / ENOENT 的 console 行），同步修正完成区遗留②的归因；顺带复核 `pthread_cancel-points`（同为 shm_open 场景）归哪类。

**判决：Needs Revision**（唯一阻断＝验收 6 归因；第 1–8 项与三条原阻断全部核过、无异议）

### 第 3 轮 engineer 返工（2026-12-01）

| finding | 处置 | 复验证据 |
|---------|------|---------|
| `classify()` 兜底把镜像问题归内核 | ✅已修 | `popen/vfork` 显式 `kill: not found` → 镜像；`sem_open`/`pthread_cancel-points`/`sem_close-unmap` 显式 `/dev/shm` ENOENT → 镜像；未命中 → 「未分类（需查因）」 |
| 镜像缺 `kill`/`test` 与 `/dev/shm` | ✅已修 | `/bin` 加 applet 链接；`/init` 建并挂 `/dev/shm`；5 例 filter 5/5 PASS，完整两轮差异清单已无这 5 例 |
| 完成区误把 popen/vfork 归 ENOSYS | ✅已改 | 遗留②只保留 SysV IPC/socket；popen/vfork 明确为镜像缺口 |
| 重跑 run.sh | ✅默认模式 | 22 PASS / 0 FAIL / 5 FLAKY，rc=0，62m17s |
| 差异数变化 | ✅如实更新 | static A 11→9、B 13→8；dynamic A/B 12/11→6/6；新增单侧 SIGSEGV/超时计 FLAKY |

### 第 3 轮 reviewer 验收（2026-12-01，大改 ≤60 min）

**逐项现场核（本人执行）**
1. **镜像修复为真、非绕过**：cpio 清单现场含 `bin/kill`、`bin/test`、`bin/[`（`standard_entries` applet 表已加）；`system_init.c` `mkdir("/dev/shm")` + `mount tmpfs→ramfs`，console 现场 88 处 `SYS MOUNT /dev/shm rc=0`；`CONFIG_DEVTMPFS_MOUNT=y`。**本人独立 filter 跑 5 例**（popen/vfork/sem_open/pthread_cancel-points/sem_close-unmap）→ `baseline=5 compared=5 pass=5 fail=0 blocked=0 missing=0 diff=0`、rc=0、65 s，console `SYS CASE END ... rc=0 status=exit` ×5 —— 5/5 PASS，非排除/非跳过；`final` 四轮里这 5 例也全 pass，且 `compared=337/340`、`carried=0` 未减员。
2. **分类不再兜底**：`classify()` 首三支按 console 文本匹配（`kill/test: not found`、`could not open sem/shm_open`、`Function not implemented|enosys`、`die mode=|page-table`、`succeeded despite rlimit`），host-timeout 无内核痕迹才落「未分类（host-timeout 无内核证据）」，规则未命中落「未分类（需查因）」。JSON 全量分布 **28 内核 + 1 不适用 + 0 未分类**（static A 9 / static B 7+1 / dyn A 6 / dyn B 6 = 29）✓。抽 3 条 console 证据行均现场可取：`Function not implemented`（ipc_msg、socket `errno = Function not implemented`）、`dadao: die mode=2 code=0x82`（raise-race 所在 console `BEGIN=1 END=0` 且为末行）、`fork succeeded despite rlimit`（pthread_atfork）。
3. **差异数变化是修复所致**：`full2`→`final` 逐例迁移表（本人脚本比对，行键完全相同、baseline 计数未动）——四轮 `fail|blocked → blocked|missing` **均为 0**（没有把 FAIL 改成 SKIP/blocked 减数）；`non-pass → pass` 恰为该 5 例（+B 轮 lgammaf_r/uselocale-0、A 轮 nextafterf 的 FLAKY 回绿）。核对：A 11−5+3=9 ✓、B 13−5−2+2=8 ✓、dynA 12−5−1=6 ✓、dynB 11−5=6 ✓。
4. **A/B FLAKY**：static 5 条——`math/log`/`math/fabsl`/`functional/sscanf`（A signal139 ↔ B pass）、`math/atanhl`（pass ↔ B host-timeout）、`math/scalbln`（pass ↔ B timeout124），**全部满足一侧 pass、另一侧 signal/host-timeout/blocked**；dynamic A/B 逐例完全一致、0 FLAKY ✓。
5. **最终跑**：`final-run.log` **22 PASS / 0 FAIL / 5 FLAKY / 0 SKIP**、尾部 `evidence: PASS`，06:02:32→07:04:49 = **62m17s**、`--jobs 16` ✓。抽核 static A（326/9/2、diff 9、host 2）与 dynamic A（331/7/2、diff 6、host 2）——报告表格行与 JSON `diff_rows` **逐行相等**（9==9、6==6，程序化比对 True）；连渲两次 `diff` 为空且与交付报告逐行相同；报告 `## 耗时` 取 JSON `wall_seconds` ✓。
6. **范围/门控**：`git status -uall` 仍仅 `tests/ee-system/**`、README、报告、任务书；`check-tests-index`、`check-knowledge-refs` 均 **rc=0**。
7. **归因修正**：遗留②现仅「SysV IPC/socket 的 `Function not implemented` 属内核能力缺口」，**已不含 popen/vfork**，并注明镜像缺口已修不在列；ENOSYS 现场行齐（`msgget/semget/shmget`、`socket(2,2,17)` 均 `Function not implemented`）✓。

**阻断项（Needs Revision，均在报告层，无需重跑 62 min）**
- **分布无法与报告逐条对账**：报告差异表**只覆盖 A 轮**（static 9 + dynamic 6 = 15 行，我程序化比对与 JSON 完全一致）；**B 轮 14 条差异（static 8 + dynamic 6）一行未列**，只给 `第二次启动{counts}` 与不一致用例名。于是「28 内核 + 1 不适用」中的 **14 条在报告里查不到结论与证据**，验收 6「每条差异有查因结论与证据」对 B 轮不成立。⇒ 报告补 B 轮差异表（或 A∪B 合并表并标轮次）。
- **`math/scalbln` 分类自相矛盾**：`classify()` 的 `status==timeout → 用例本身不适用` 是**按状态判、非按证据判**（与前几支不同）；该例 `classification_evidence`/`console_evidence` 是故障风暴 `K4 umon->smon … K3 pf: … result=fill-code` 连续 4 行、`evidence` 尾部同串，方向指向内核，却判「不适用」；且与报告「限制与说明」段「`host-timeout`/`blocked` 的条目……是内核语义差异，**不是用例本身不适用**」直接冲突。⇒ 二选一统一：该支先看 `evidence` 有无内核故障/自旋痕迹（有 → 内核语义，无 → 不适用），或改限制段口径；改判可用已存的 `diff_rows[].evidence` 重判，不必重新启动。

**判决：Needs Revision**（第 1–7 项实质全过；仅上述两条报告层阻断）

### 第 4 轮 reviewer 验收（2026-12-01，大改 ≤60 min）

**逐项现场核（本人执行）**
1. **A∪B 合并表**：`grep -cE '^\| [AB] \|'` = **29**（A 15 + B 14），表头带「轮次」列；程序化逐行与四个 JSON 的 `diff_rows` 对账——(轮次,用例,基线,system,分类) **29/29 全等**；再比证据列（去仓库前缀、解 markdown `\|`）**29/29 为 JSON `classification_evidence` 的前缀**（报告按表格宽度截断），mismatch=0。抽 3 条 B 轮：`math/scalbln` 的 `K3 pf: n=231 …` **只在 `libc-static-B-r11.console.log` 出现（1/全部 console）**、`math/atanhl` 与 `regression/raise-race` 的 `dadao: die mode=2 code=0x82` 均在 B 轮 console 中命中 ⇒ 证据确来自该轮。
2. **`math/scalbln` 改判**：`classify()` 的 `timeout` 分支已改为**先看证据**（`k3 pf:|k4 umon->smon|die mode=|page-table cause` ⇒ 内核语义，无则才「用例本身不适用」）；报告该行现为 `| B | math/scalbln | pass | blocked | 内核语义差异 | K3 pf: …`。JSON 分布 **29 内核 / 0 不适用 / 0 未分类**；报告 `未分类`=0、无任何行用「用例本身不适用」（全文 3 处分别在口径行、coremark/hint 判读、限制段「不是用例本身不适用」）——与「限制与说明」一致，矛盾消除。**本人用当前 `classify()` 对 29 条 `evidence` 复算，29/29 与存储分类相同**。
3. **未重跑**：`run.sh` md5 仍 `969b2c2f…`、mtime 03:08 未动；`final-run.log` mtime 07:04:49 未动、**22 PASS / 0 FAIL / 5 FLAKY**、尾部 `evidence: PASS`；四个结果 JSON 中**只有 `libc-static-B.json` 被 07:17:15 改写**（其余仍为 06:13/06:29/06:36 的跑批时间），且其 counts/diff/host/compared（327/6/4、diff 8、host 3、337）与日志第 83 行逐字一致 ⇒ 只改了分类与表格，没有新跑。
4. **渲染与门控/范围**：本人连渲两次 `diff` 为空，且与交付报告逐行相同；`check-tests-index` **rc=0**、`check-knowledge-refs` **rc=0**；`git status -uall` 与两轮前快照逐行相同（仅任务书、`tests/README.md`、`tests/ee-system/**`、报告）。

**判决：Accepted**（四轮全部验收项在本人重跑下通过；两条报告层阻断均已按要求修复并复核）

### 第 4 轮 engineer 返工（2026-12-01）

| finding | 处置 | 复验证据 |
|---------|------|---------|
| B 轮 14 条差异未列 | ✅已修 | 报告改为 A∪B 合并表（轮次列），共 29 行（A 15 + B 14）；`grep '^\| [AB] |'` = 29 |
| `math/scalbln` 分类自相矛盾 | ✅已修 | `classify()` 的 `timeout` 分支先看 `K3/K4/die` 证据；该行改判内核语义；最终 29 内核 / 0 不适用 / 0 未分类 |
| 报告两轮渲染一致 | ✅已验 | 连续两次渲染 `diff` 为空（`generated_at` 固定） |

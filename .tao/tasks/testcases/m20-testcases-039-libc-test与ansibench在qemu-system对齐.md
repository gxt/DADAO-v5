# m20-testcases-039: libc-test 与 ansibench 在 qemu-system + DADAO Linux 上跑通并对齐

**模块**：testcases
**项目里程碑**：M20
**依赖**：`m20-infra-010`（busybox 全 applet）、`m20-infra-011`（完整 initramfs：`/proc` `/sys` `/dev` `/tmp`）
**可并行分片**：否（同一批 guest 镜像 + 同一套 runner）
**预估**：2–3 天
**档位**：大改（复核 ≤60 min）
**状态**：待开始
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

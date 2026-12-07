# m20-infra-050: longrace 前置新鲜度 + 套件构建缓存

**模块**：infra
**项目里程碑**：M20
**依赖**：`m20-infra-049`（逐 case 分发与测试产物落点必须先落地）
**可并行分片**：否（`longrace.py` 前置 + 各驱动构建入口）
**预估**：4–6 h
**档位**：大改（跨前置 + 6 驱动构建路径，复核 ≤60 min）
**状态**：待开始
**执行环境**：本地

## 背景

从 `m20-infra-049` 移出（用户 2026-12-06 21:20 裁定：先把逐 case 分发落地，再谈新鲜度与缓存）。两件事同源，都靠「内容指纹 + 构建戳记」：

1. **新鲜度没人保证**：longrace 前置只查「产物存在 + md5」，不判断「是否对应今天的源码」。改了组件源或补丁却未重建时，前置照样绿、长跑用旧二进制。
2. **每次运行都从头重建**：`run_libc_test_user.build_common_lib()` 无条件 `rmtree(common/)` + `unlink(libtest.a)` 再 `ar`；`build_and_run()` 也逐用例 `rmtree` 重编。因此并发组不能共享同一 `--work-dir`（会互删），只能每组各建一份——磁盘与时间双重浪费。

## 范围

1. **指纹**：工具链 = `clang`/`lld` 版本行 + sha256；库 = musl/picolibc 的 sysroot digest（复用 `build_musl.py` / `build_picolibc.py` 既有戳记）；组件源 = 源树 HEAD + 补丁集 md5；组件产物 = qemu / `gem5.opt` / chipyard sim / vmlinux 的 sha256；套件产物 = 源清单 md5 + 编译选项 + 编译器 md5 + 关键产物 sha256。
2. **stamp**：`--prebuild` 成功后写 `<.dadao/tests>/longrace-prebuild/stamp.json`（每单元 `fingerprint / artifact_sha256 / built_at / git_commit`）。
3. **前置 `freshness` 步骤**：现场重算指纹比对 ⇒ `PASS` / `STALE <unit>` / `UNSTAMPED <unit>`；`STALE`/`UNSTAMPED` 默认 fail-closed，可 `--allow-stale` / `--allow-unstamped` 显式降级为 WARN。
4. **套件构建缓存**：驱动在 work-dir 里写 `stamp.json`；指纹命中 ⇒ **跳过重建、只读复用**；未命中才重建，并用文件锁避免并发重复构建。目标是让前置/长跑里的并发组可以**共享同一份套件产物（只读）**。


## 范围收紧（用户 2026-12-07 12:02 裁定）

**本任务只做「套件构建缓存」**（原范围第 4 条），新鲜度（第 1–3 条）**暂缓**，另行立项。

动因（2026-12-07 实测）：`m20-infra-049` 的「一 case 一 item」让每个 item 的驱动都**重建一遍套件 harness/api**——ics150 上 20 个并发 driver 各建一份 `libtest.a`+`api` 可执行，20 核被重复编译占满；worker 本身 0% CPU 在等。节点吞吐被这项重复构建吃掉。

要求：

1. 同节点同 `(suite, 编译器指纹, 编译选项)` 的套件构建产物（harness/api/公共库）**只建一次**，其余 item 只读复用；
2. 并发安全：构建用文件锁串行，命中缓存则跳过（不得回退到「每 item rmtree 重建」）；
3. 缓存键 = 内容指纹（源清单 md5 + 编译器 md5 + 选项），不得用 mtime；
4. `--jobs 1` 前提下，节点并发度 = worker 数，构建期也不得放大。

验收：

- ics150 上并发跑 20 个 libc-test 单例 item ⇒ 只发生 **1 次** harness/api 构建（日志与时间戳证明），其余 19 个直接复用；
- 失败注入（删缓存目录）⇒ 重新构建 1 次后继续，不影响结果；
- 端到端：同批 20 个 item 的总墙钟/CPU 用量相比现状显著下降（贴数据）；
- 结果与未缓存时**逐 green 一致**（verdict 不变）。

## 验收

1. 改组件源不重建 ⇒ `STALE <unit>` 且 FAIL；重建后 PASS。
2. 改 `tests/inst` 任一 `.S` ⇒ `STALE inst`；重建后 PASS。
3. 删 `stamp.json` ⇒ `UNSTAMPED` 红；`--allow-unstamped` 降级 WARN。
4. 干净树连跑两次都 PASS（防假阳性）。
5. 构建缓存：同一 work-dir 连跑两次，第二次**不重建**（日志与产物 mtime 证明），且结果一致；指纹变化后必须重建。
6. 并发共享：两个进程用同一 work-dir 同时跑，靠锁串行化后都 PASS，无互删（`rmtree` 只在持锁时发生）。
7. 注入 fingerprint 错误 ⇒ 红且指名单元；`cp` 还原回绿。

## 约束

不改 `spec/`、`.tao/contracts/`、版本号；测试语义不变（只加指纹/缓存）；日志 `<任务ID>-<purpose>.log`；不提交 git（主会话合入）。

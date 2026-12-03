# m20-gem5-016: gem5 FS semihosting 服务指针当 VA 走页表翻译（ISS-m20-120）

**模块**：gem5
**项目里程碑**：M20
**依赖**：无（`components/gem5` 单写者；016 先行，017/018 串行 stacked）
**可并行分片**：否（`components/gem5` 单写者，与 `m20-gem5-017`/`m20-gem5-018` 串行）
**预估**：1–2 h
**档位**：中改（复核 ≤40 min；组件 semihosting 改动 + 三路径回归）
**状态**：待开始
**执行环境**：本地（私有 gem5 树 + qemu/RTL 对照 oracle）

## 背景（ISS-m20-120，P2）

gem5 FS semihosting 把服务指针当 **VA** 走 `TranslatingPortProxy`，违反 `contract-semihosting §2`「指针一律为物理地址（PA）、实现不得经页表翻译」。

- 现码：`src/arch/dadao/semihosting.hh` `portProxyImpl` 固定 `new TranslatingPortProxy(tc)`；`semihosting.cc` `callConsoleWriteC` 等经 `portProxy(tc).read<...>(arg.addr)` 读参数块（issue 引 `semihosting.cc:106`）。
- 证据：guest `arch/dadao/kernel/early_console.c` 按契约传 `DADAO_SEMIHOST_PA`；faithful PA 镜像 + `--k0-bootinfo` 首条 `SYS_WRITEC` 即 `src/mem/port_proxy.hh` 报 `fatal readBlob(...) failed`、console 0 B；同 vmlinux+BootROM 在 qemu 跑到 shell（oracle）⇒ 偏差在 gem5 侧。

## 范围

1. FS workload（Kaiwu-Vast/Tiny）下 `portProxyImpl` 返回 `system->physProxy`（PA 直通、不经页表）；SE 保留 `TranslatingPortProxy`（guest 传 VA）。即 `portProxyImpl` 内先判 `dynamic_cast<FsWorkload *>(tc->getSystemPtr()->workload)`，命中则返回 `tc->getSystemPtr()->physProxy`，否则走现有 `TranslatingPortProxy`（需补 `sim/system.hh` include）。
2. `SYS_READC` 的 scratch 槽、`SYS_EXIT` 参数块、`SYS_WRITEC`/`SYS_WRITE0`/`SYS_WRITE` 等**全部**经 `portProxy` 的服务一并回归（均改走 PA）。
3. 不改 `contract-semihosting`、不改 qemu/RTL；SE 语义不变。

## 验收

1. gem5 FS（vast/tiny）首条 `SYS_WRITEC` 不再 `fatal readBlob`，console 非 0 B；与 qemu 同镜像输出一致（oracle）。
2. SE 路径仍走 `TranslatingPortProxy`（不回归）。
3. `check-patch-tree`（私有树）gem5 段 0 problem；私有树 base+1、`make_patch` 导出（如需）；不提交 git；证据 `run.sh`；完成区 ≤30 行。
4. 注入：回退 `portProxyImpl` 到 VA 翻译（`TranslatingPortProxy`）⇒ FS 首条 `SYS_WRITEC` 复现 `fatal readBlob`（红）；`cp`+md5 还原 ⇒ 绿（贴真实 rc）。

## 约束

独立 worktree（分支 `m20-gem5-016`，从本批 master 起；与 017/018 串行 stacked）；私有 gem5 树（`tools/infra/private_source.sh gem5 <task-id>`）；`cp`+md5 还原；不写共享源树；不提交 git；证据脚本固定名 `run.sh` 于运行期证据目录；新 issue 号段 `ISS-m20-620`–`629`（派单口径）。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

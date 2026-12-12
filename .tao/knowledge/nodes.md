# nodes — 构建 / 测试节点台账

> **维护规则**：只记**可复用的口径与事实**（机型、角色、组网、软件包、就绪判据、已知坑），不写节点地址与登录凭据（用户 2026-11-07 裁定：只写主机名 + 角色，地址现场 `tailscale status` 查）。
> **新增节点**：先用 `tools/infra/bootstrap_node.sh` 引导，验收通过后在「清单」与「新增流程」补一行；不手工散跑命令（见「已知坑」）。

## 1. 当前清单

| 主机名 | 核数 | 内存 | 测试 `--jobs` | 角色 | 状态 |
| --- | --- | --- | --- | --- | --- |
| `tao-clab` | 64 | 125 G | 48 | **主控机**：唯一装 OpenCode 的机器，会话 / 派单 / 合并都在这里 | 在用 |
| `server207` | 64 | 125 G | 48 | 评测节点（纯执行；**反向隧道访问**，用户 `ubuntu`；2026-11-13 重装并引导，仓库+自制工具链就绪；**Vivado 2025.1 已装**，见 §11.7） | **就绪** |
| `server208` | 64 | 125 G | 48 | 评测节点（纯执行；**反向隧道访问**，用户 `ubuntu`；2026-11-13 重装并引导，仓库+自制工具链就绪；**Vivado 2025.1 已装**，见 §11.7） | **就绪** |
| `ics150` | 40 | 125 G | 30 | 构建 / 测试节点（纯执行；经端口转发访问） | 就绪 |
| `ics160` | 40 | 125 G | 30 | 构建 / 测试节点（纯执行；经端口转发访问） | 就绪 |
| `ics170` | 40 | 125 G | 30 | 构建 / 测试节点（纯执行；经端口转发访问） | 就绪 |
| `ics180` | 40 | 125 G | 30 | 构建 / 测试节点（纯执行；经端口转发访问） | 就绪 |
| `zzx202`（2026-12-03 由 `zzx-NF5280` 改名） | 16 | 62 G | 12 | 评测节点（纯执行；**反向隧道**访问，用户 `ubuntu`；2026-11-22 `m16-infra-001` 引导：仓库+自制工具链就绪，L1 红集与主控机相同；**未建** chipyard conda 环境） | **就绪** |

- **看板**：`python3 tools/infra/nodetop.py`（**2×3 分屏**、默认 5 s 刷新；每栏 = 单行指标 + **按窗格高度自适应**的最热进程（每行：`CPU% ｜ 虚存(VSZ) ｜ 已运行 ｜ 进程名`，**不造缩写**；名字超宽只保留**尾段**（如 `…WumingTinyConfig`），窗口够宽时整名+ELF 都显示；`--procs N` 可显式限流）；`server207`/`server208` 固定同一列）。字段：`L`=1 分钟负载（括号内为占核数 %）、`M`=**可用**内存、`D`=磁盘使用率、`T`=测试进程数、`ssh`=采样往返延迟。`q` 退出、`p` 暂停、`+/-` 调刷新；`--once`/`--procs`/`--hosts`/`--layout list` 可调。
- **并行度（用户 2026-11-30 修订，取代 2026-11-14 的「全量核 − 2」）**：构建一律 **32**；测试 = **核数 × 3/4**（64⇒48、40⇒30、16⇒12；本表「测试 `--jobs`」列）。工具默认已按此实现（`Makefile` 的 `JOBS`/`TEST_JOBS`、`run_asm_suite.py`、`picolibc_tests.py`），**不要手写** 8/16/20/32 之类经验值。
- 核数/内存为 2026-11-14 现场实测（`nproc` + `/proc/meminfo`）；新增或重装节点须重新核并更新本表。
- **2026-12-03 起这台机器统一叫 `zzx202`**：机器 hostname（`hostnamectl` + `/etc/hosts` 的 `127.0.1.1`）、ssh 别名（`Host zzx202`，端口 22202）、`remote.py --hosts` 的取值、`tools/testcases/l3_run.py` 的 host 标签、`nodetop.py` 的别名映射**全部改为 `zzx202`**；旧名 `zzx-NF5280` 已不可解析（`.tao/archive/` 内的历史记录保留旧名，不改写）。节点 `reverse-tunnel.service` 仍在运行。

- 节点**不跑 AI 会话**，只跑 `make` 目标与测试驱动；派单与结果汇总回主控机。
- 节点数量会继续增加；判据是「同一 commit 的 `make check` + `make check-inst` 结果与主控机一致」，不是「机器装好了」。

### 网络（2026-11-12 实测，用户提醒后核）

- **`ics150`–`ics180` 无外网**：`https://github.com`、`https://pypi.org` 均不可达（curl 无响应）；**apt 有内部镜像**（`archive.ubuntu.com` 返回 302，装包正常）。
- 因此引导链**只能**走：主控机 `git bundle` → 节点 `git clone`；`.cache/<name>.git` 由 `tools/infra/sync_cache.py` 推送后 `make fetch` 走本地镜像。
- **禁**：节点上 `make fetch` 直连 GitHub、`pip install` 从 PyPI、任何 `git clone https://…`。仓库侧已无此类调用（`Makefile`/`bootstrap_node.sh` 实测无 `pip install`/`clone https`）。
- 已实测通过：四台 `[step 4] make fetch` 与 `[step 5] apply-series` 均 **rc=0**（全程未触网）。
- **已踩坑：QEMU 的 meson subproject 不走 `.cache`**。`make install-host` 在无外网节点上失败于
  `meson` 抓 `https://gitlab.com/qemu-project/keycodemapdb.git`（`ERROR: Subproject keycodemapdb is buildable: NO`）。
  修法：从主控机 `rsync` **整个** `.work/source/qemu/subprojects/`（约 6.5 MB：`keycodemapdb` / `berkeley-softfloat-3` / `berkeley-testfloat-3` / `libvduse` / `libvhost-user` / `packagefiles`）到节点同路径，再重跑 `install-host`。
  实测是**逐个子项目**报错（先 `keycodemapdb`、再 `berkeley-softfloat-3`），所以不要只拷一个。
  ⇒ **新建节点时，除 `.cache` 外还要带 QEMU 的整个 `subprojects/` 目录**。


## 1.1 `ics150`–`ics180`（2026-11-12 新增，已就绪）

- 登录：SSH 别名 `ics150` / `ics160` / `ics170` / `ics180`（**地址与端口只在本地 `~/.ssh/config`**，按本文件维护规则不入库）；账号 `ubuntu`，`sudo` 免密。
- 与 207/208 的差异（实测，决定能不能照搬既有口径）：
  - CPU **40 vCPU**（207/208 是 64）⇒ `JOBS` 取 **16–20**，不要沿用 32。
  - 内存 **125 GiB**（同量级，够）。
  - 磁盘（2026-11-12 实测，用户口径核对）：`/` = 98 GB（可用 83 GB）、**`/home` = 338 GB（可用 320 GB）**，同一 VG ⇒ 合计可用 **约 403 GB**。构建主体在 `/home`（仓库 `~/DADAO-v5`），`/` 只放系统与 `/tmp`；单机两套组件树仍宽裕。
  - **未装构建包**：`gcc`/`make`/`cc`/`ld` 均缺（207/208 的 `build-essential` 等见 §4.2）⇒ 引导前必须先装 §4.2 那批包。
  - 仓库不存在（`~/DADAO-v5` 缺失）⇒ 需 `bootstrap_node.sh --bundle` 从主控机同步。
- 就绪判据同 §5；未过判据前不得派构建/长跑任务。


## 1.2 硬件实测对比（`server207`/`208` vs `ics150`–`ics180`，2026-11-12 各取一台实测）

| 项 | `server207`/`208`（旧） | `ics150`–`ics180`（新） |
|---|---|---|
| CPU | Xeon **E7-4820** @2.00GHz（4 socket × 8 核 × 2 线程 = **64 vCPU**） | Xeon **E5-2630 v4** @2.20GHz（2 socket × 10 核 × 2 线程 = **40 vCPU**，turbo 3.1GHz） |
| L3 / NUMA | 72 MiB（4 实例）/ **4 NUMA** | 50 MiB（2 实例）/ **2 NUMA** |
| 内存 | 125 GiB | 125 GiB |
| 磁盘可用 | **675 GiB**（`/dev/sda2`） | `/` 82 GiB + `/home` **252 GiB** |
| 顺序写 1 GiB（fdatasync） | **39 MB/s** | **295 MB/s** |
| 顺序读 1 GiB（`iflag=direct`） | 399 MB/s | 293 MB/s |
| 单核 CPU 基准（300M 次整数乘加，3 次取中） | **1.06 s** | **0.75 s**（快 **1.41×**） |
| 全核并发同负载（wall） | 64 任务 1.17 s | 40 任务 0.81 s |
| 节点吞吐（任务×迭代/秒） | **16.4 G** | **14.9 G**（约 0.91×） |

**结论与用法**

- **单例更快、总吞吐略低**：新机单核快 1.41×（主频/turbo 高），但核数少 24 ⇒ 全核吞吐约为旧机的 **0.91×**。
- **长跑应按「单核」选机**：gem5/qemu 每个用例是单线程 ⇒ 同一用例在新机上约 **快 1.4×**（A-long 的 172800 s 上限在新机上可等效约 12 万秒量级，不是硬换算，只是量级参考）。
- **构建按「磁盘 + 核数」选机**：旧机**顺序写仅 39 MB/s**（新建大文件、`git bundle` 解包、`sbt`/CMake 产物写盘会明显拖慢）；新机写 295 MB/s 更均衡，但 `/home` 只有 252 GiB 可用 ⇒ 大构建前须 `make check-disk`。
- **NUMA 更少**：新机 2 NUMA（旧机 4）⇒ 跨节点访存惩罚面更小，但对单线程无影响。
- 上述比值为**本机对照**，不外推到 gem5/qemu 的「引擎比值」（那是 gem5÷qemu，同机测量，与机型无关）。

## 2. 硬件与系统（207/208 两台同构）

- **CPU**：4 路 Intel Xeon E7-4820，8 核 / 16 线程 × 4 = **64 vCPU**（2.0 GHz；NUMA 4 节点，每节点 16 个逻辑 CPU）
- **内存**：**128 GiB**（`free` 可见 125 GiB），日常可用 > 120 GiB
- **磁盘**：根分区 823 GiB，构建前可用约 **700 GiB**；两台都是单盘 `/dev/sda2`，无独立数据盘
- **OS**：Ubuntu **24.04.5 LTS**；内核 6.8.0-149 / 6.8.0-139（两台小版本不同，未影响构建）
- **权限**：`gxt` 账号，`sudo` 免密
- **时区**：**`Asia/Shanghai`（CST, UTC+8）**，与主控机一致（2026-11-09 统一；两台原为 `Etc/UTC`，跨机比对日志时间曾因此误判）
- **没有 GPU**：本仓库当前构建/测试链路不依赖 GPU
- **磁盘控制器（2026-11-23 实测）**：`megaraid_sas` 报 **`controller type: iMR(0MB)`**（无缓存模块）⇒ `/sys/block/sda/queue/write_cache = write through`；`max_hw_sectors_kb = 128`（试改 1024 被内核拒 `EINVAL`，硬件限死）。盘阵 = 4×`ST3300657SS`（300 GB 15k SAS）RAID5、卷 898 GB，4 盘 SMART 全 OK（`grown defect` 59/37/0/0）。
- **顺序写 ~35 MB/s 的正常性**：`dd oflag=direct conv=fdatasync` 实测 208 = **35.1 MB/s**、207 = **31.4 MB/s**；`iostat -x` 272 次写/秒 × 128 KB、`%util 97–98 %`、`w_await 18.6 ms` ⇒ 瓶颈是「写通 RAID5 的 IOPS 上限」，**不是坏盘**（同机顺序读 451/353 MB/s）。要实质提升只能加控制器 cache/BBU 或改 RAID10（重建阵列属破坏性操作，须用户确认）；OS 层调参无效（`max_sectors_kb` 已试）。

判据含义：64 vCPU 支持 `JOBS=32`（单机一半核）稳定跑；128 GiB 内存使 LLVM/gem5 并行链接不触发 swap。

## 3. 组网（2026-11-13 起：反向隧道；Tailscale 已弃用）

- **现状**：`server207`/`server208` 重装为 `ubuntu` 账号 + **反向隧道**，与 `ics150`–`ics180` 同一方式（本地端口转发，别名与端口只写本地 `~/.ssh/config`，不入库）。**Tailscale 弃用**（旧 tailnet 解析与应用仍可能残留，不要依赖）。
- **实测（2026-11-13）**：两端口均可 `ubuntu@` 免密登录、`sudo -n` 可用；带宽 **≈6–7 MiB/s**（上传 500 MiB 实测）⇒ 大文件仍走本地缓存/盘内 `mv`，不要靠网络搬几十 GB。
- 历史（Tailscale 时代，2026-11-12 及以前）：三台（`tao-clab` + 两节点）**同属一个 tailnet**，`tailscale` 版本 **1.104.5**，服务 `tailscaled` 常驻。
- 节点的可达性由 tailnet 保证；**主控机与节点之间不要求直连**：`server207` 曾观测到 direct，`server208` 走 DERP 中继（当前中继点在 `nue`，即德国纽伦堡）。
- 含义：**DERP 走公网中继，延迟高、带宽有限** ⇒
  - 适合：小文件、日志、结果回传；
  - 不适合：大仓库 clone、组件 tarball 传输。故仓库用 **bundle + 内网 rsync**，组件用**本地裸仓库 cache**，不依赖公网直连。
- 免密登录：`ics150`–`ics180` 与 `server207`/`server208` 均为 `ubuntu`；所有跨机脚本一律 `ssh -o BatchMode=yes`（缺 key 时就地失败，不静默降级）。

### 3.1 `server207`/`server208` 现状（2026-11-13 重装后实测）

- 硬件不变：64 vCPU / 125 GiB / `/` 可用 **675 GiB**。
- **空用户**：`/home/ubuntu` 下无仓库、无 `.cache`、无 `.dadao`、无 `.work`。
- **旧数据仍在**：`/home/gxt/DADAO-v5`（`.cache` 1.5 G、`.work` 74 G、`.dadao` 11 G），目录 `750 gxt:gxt` ⇒ 需 `sudo`；同盘可 `mv` 后 `chown` 复用（秒级）。
- **已装**：`git` `make` `gcc` `python3`(3.12, 带 `yaml`) `ninja` `cmake` `bison` `flex` `pkg-config` `rsync` `tar`。
- **缺**：`verilator`（apt 有 5.020，与主控机同版）、`conda`/`sbt`/`java`（chipyard 依赖）。
- **外网通**（`github.com` / `archive.ubuntu.com` 均 200）——与 `ics150`–`ics180` 不同，可直接 `make fetch`。
- `remote.py status --hosts server207,server208` 现可用（`rc=0`）。

### 3.2 引导结果（2026-11-13，两台 ac 全新引导）

- `bootstrap_node.sh --bundle` 全 8 步 **rc=0**；`make check`（L1）**rc=0**、工作树 clean。
- 就绪态：`clang 23.1.3`、`qemu-dadao 11.1.1`（安装根 `.dadao/cross-toolchain`），`.cache` 1.7 G / `.work` 约 44–47 G / `.dadao` 11 G。
- **内容一致性判据**（不比较 commit 号，因为 `apply-series` 的 base+1 提交含本机时间戳）：`llvm-project`/`qemu` 的 `HEAD^{tree}` 两台相等；`chipyard` 的非 gitlink 文件集 md5 相等、55 个 gitlink 与 `generators/testchipip` 子树相等。
- **踩到的三个坑**（下次引导直接照做）：
  1. **`apply-series` 在补丁集更新后拒绝应用**（chipyard HEAD 既非 base 也不等于新补丁的 base+1）⇒ 按 `apply_series.py` 文档的 E5 恢复：`git -C .work/source/chipyard reset --hard <base>` 再 `make apply-series`（这是**组件源树**的既定恢复动作，不是任务工作树）。
  2. **gate lock 超时**：208 首次 step 6 因 `build-lld` 等 `gate.lock` 3600 s 超时（`Error 75`）⇒ 重跑 `bootstrap_node.sh`（幂等）即补齐 step 6/7/8。
  3. **`/tmp/opencode` 归属**：旧 `gxt` 账号留下的 `/tmp/opencode` 为 `gxt:gxt 775`，`ubuntu` 不可写 ⇒ `check-decodetree-repro` `PermissionError`；清空重建为 `ubuntu:ubuntu` 即可。
- **尚未建**：chipyard 的 conda 评测环境（`§11`：环境 6.1 G + firtool 759 MB + fesvr + 子模块镜像），**不能**跑 chipyard 评测；等派评测任务前再建。

### 3.4 组件源树重置与 k0 探针复跑（ISS-left-017 / ISS-left-018，待节点窗口）

- **组件树重置（left-017）**：`tools/infra/sync_node_repo.sh --reset-components <host>`。**前置**：节点上每个 enabled 且非 patchless 组件的 `.work/source/<c>` 都必须已存在——缺任一即整体失败并报 `missing shared source … run 'make fetch' first`；先 `make fetch`（`.cache` 镜像由 `sync_cache.py --hosts <node> --repo '~/DADAO-v5'` 同步），再重置；`apply_series`/`--source-state` 同样依赖已 fetch 的源树。仓库同步后对每个组件跑 `replay_source.sh <c>`（按 `components.lock.toml` base 重置 + 重放 master 补丁集 + 自检）。判据：远端打印 `[reset] <c>` 且整体 rc=0，随后 `apply_series --component <c>` 不再报 `HEAD is neither base nor base+1`。**内容一致性（`ISS-m20-762`，2026-12-04 起）**：`check_patch_tree.py --source-state <c>` 直接判定——验「worktree clean + `base+expected` 提交 + 补丁集应用到 base 后逐路径 blob 与源树一致」；缺失/内容不符点名路径且 rc≠0（旧版只验 clean+count，ics160 上缺 6 个 k0 退出文件仍打印 OK）。需重建时加 `REBUILD=1`（chipyard Verilator 只提示手工跑）。
- **并发同步（`ISS-m20-763`）**：`sync_node_repo.sh` 的 bundle 名带 PID+纳秒时间戳（本地与节点侧同名，退出即删），节点侧 fetch/reset/replay 用 `flock` 串行化；两会话同跑同一节点均 rc=0，不靠重试。
- **k0 探针复跑（left-018）**：`ssh <node> 'cd ~/DADAO-v5 && python3 sim/tools/qemu/k0_boot_probe.py'`，判据 = `result: <N> passed, 0 failed` 且非绿时打印的 `*.stderr.log`（正例已保留 QEMU stderr）。主控机同探针当前 **99 passed / 0 failed**（2026-12-04 实跑 49 s）。节点若仍失败，抓 `*.stderr.log` 与 `-d cpu` dump 的首末行，对比 `bootrom-image` / `-kernel` 路径与 semihosting 退出。

## 4. 软件包安装情况

### 4.1 基础镜像已带（未动）

`apt-mark showmanual` 显示 **69** 个手动包，构建相关的主要有：`build-essential`、`clang`（系统版，备用）、`gcc-riscv64-*`、`bison`、`flex`、`cmake`、`bc`、`gdb`、`git`、`gh`、`catch2`、`cloc`、`docker.io`（**已装但未启用**，`systemctl is-active docker` = inactive）、`openjdk-17-jdk`、`r-base`、`texlive-*`、`gtkwave`、`srecord`、`ninja-build`、`scons`、`python3-*` 等。

即：**基础系统镜像已具备大部分依赖**，本轮只补了缺的几项。

### 4.2 本轮补装（一次性，两台相同）

`build-essential cmake ninja-build scons ccache git rsync curl wget ca-certificates bison flex gperf bc m4 pkg-config python3 python3-dev python3-pip python3-venv python3-yaml python-is-python3 zlib1g-dev libssl-dev libelf-dev libglib2.0-dev libpixman-1-dev libncurses-dev libfdt-dev libprotobuf-dev protobuf-compiler libfmt-dev liblz4-dev libmpc-dev device-tree-compiler unzip zip file jq tmux htop iotop sysstat ripgrep tree meson`

- 安装方式：`apt-get update` + `apt-get install -y`（两机并行），两台均 rc=0；`dpkg -s` 抽查关键包（`build-essential`/`cmake`/`ninja-build`/`scons`/`ccache`/`bison`/`flex`/`libglib2.0-dev`/`libpixman-1-dev`）全部 `install ok installed`。
- **未装**：OpenCode、任何 AI 会话运行时（节点纯执行）。
- 这些包名与版本判据已固化进 `tools/infra/bootstrap_node.sh` 的 step 1 预检；缺包时脚本只**报告待安装清单**并退出非零，不擅自 `apt install`。

### 4.2.1 ccache

- 节点装了 `ccache 4.9.1`，且构建**确实在用**（`Makefile` 把 `ccache` 接到 LLVM 的 CMake launcher 与 QEMU 的 `CC/CXX` 前缀）。
- **不要整份复制主控机的 `~/.config/ccache/ccache.conf`**：其中的 `cache_dir = /mnt/tao/ccache` 是主控机大磁盘路径，节点不存在。
- 节点口径：`cache_dir` 保持默认本地路径；`max_size = 50G`（默认 5G 在首次 LLVM 构建后就到 4.0G，会开始淘汰）；其余项保持默认（不设 `sloppiness`、不设 `base_dir`）。
- **不做跨机共享缓存**：主控机构建路径 `/mnt/tao/...` 与节点 `/home/gxt/...` 不同，ccache 命中键含路径，要共享就得改 `base_dir`/哈希语义，正确性风险大于收益。


### 4.3 工具链（仓库内自建，不是系统包）

- 节点上的 `clang` / `qemu-dadao` 来自**仓库内构建并安装**的 `.dadao/cross-toolchain/`，不是 apt 包。
- 就绪时版本：`clang 23.1.3`（指向各自 `.cache/llvm-project.git` 的补丁后 commit）、`qemu-dadao 11.1.1`。
- 安装入口只有 `make install-host`；手工 `cp` 属例外手法（须记理由 + md5 核对）。
- 磁盘占用（就绪态）：`.work` 约 **53 GiB** / 台，`.cache` 约 **1.3 GiB** / 台。

## 5. 就绪判据（两台实测）

| 项目 | 结果 |
| --- | --- |
| `make check`（L1） | 两机 rc=0，约 **64 s**（63.9 / 64.6） |
| `make check-inst` | 两机 rc=0，`44 total / 44 passed`、`skipped_profile=985`，**结果行逐字相同** |
| `make install-host` | 两机 PASS（含 `check-cfx-alias-install` 6 项） |
| 工作树 | 干净（`dirty=0`），同一 commit |

- **`make check-inst` 已退役**（`m13-testcases-043`，YAML 载体全退役）：现行 inst 执行门控是 L2 的 `make check-inst-asm`（`.S` 载体全量、单平台 QEMU）与 `make check-idl`（签名槽 + 四方差分；`check-inst-sig` 已于 `m17-testcases-003` 退役）；本表上面那行是 207/208 引导当时的历史判据，**新节点不要再照抄目标名**。
- `zzx202`（2026-11-22，`m16-infra-001`；节点 commit `69d248ed`，主控机同期 `21c9d7e0`，差集只有 `.tao` 两册）：
  - `make install-host` **PASS**；`clang 23.1.3`、`qemu-dadao 11.1.1`。
  - `make -k -j14 check`（L1）**rc=2，节点 L1 用时 37 s**（主控机同命令 28 s）；红集与主控机**逐项相同**的 5 项：`check-cfx-aliases`、`check-cfx-alias-table`（`ISS-511`，主控机同红）、`check-knowledge-refs`（`milestones-m18.md:39` 引用了尚不存在的 ADR 文件）、`check-manifests-guard`、`check-milestones-fresh`（含 `m16-qemu-001` 台账行的 `\|` 转义被计成 5 格）。主控机多出的 4 项（`check-patch-tree`、`check-musl-freshness`、`check-run-artifacts`、`check-temp-dirs`）是本机源树/日志/临时目录的历史残留（`ISS-507` 等，`check-temp-dirs` 随他人会话清理而变），节点**不复现**。
  - `make build-bootrom` PASS；`make check-inst-asm` **PASS**、`make check-idl` **PASS**。
  - 工作树 `dirty=0`；`.work` 59 G / `.cache` 4.6 G / `.dadao` 13 G；`/home` 用 74 %。
  - **未建**：chipyard conda 环境与 `simulator-*`（与 207/208 首日一致，派 chipyard 任务前按 §11.6 建）。
  - **环境前提**：本机自带的 `verilator 4.226` 不是 chipyard 口径（§11.1 用 conda 的 5.022）；系统 `clang 18.1.3` 必须装，否则 `check-linux-toolchain` 因报告里「宿主 x86 对照」行而红（`ISS-512`）。

判据口径：**「同 commit + 同门控 + 结果一致」才算就绪**；只跑通构建不算。

## 6. 已知坑（四类，均已固化进脚本）

1. **缺 git 身份**：新机没有 `user.name/user.email` ⇒ `apply-series` 末尾 `git commit` 退出 128。
   - **口径（2026-11-07 起）**：直接**复制主控机的 `~/.gitconfig`** 到节点（身份 + 别名全量一致），而不是逐项 `git config`；该文件只含身份与别名（无签名、无凭据、无机器相关路径），可整份复制。`bootstrap_node.sh` 的「缺身份则设置」仅作兜底。
2. **`install-host` 不会自动 `apply-series`**：跳过时 CMake 报 `The target 'DADAO' is not a core tier target`（源树是未打补丁的上游 commit）。顺序必须 `fetch → apply-series → install-host`。
3. **compiler-rt builtins 需一次性手工 configure**：`COMPILER_RT_DEFAULT_TARGET_ONLY=ON` 时缺 `CMAKE_C_COMPILER_TARGET` / `CMAKE_CXX_COMPILER_TARGET` 会直接报错；两值都须为 `dadao-unknown-elf`。
4. **公网不可达**：GitHub 大传输会 `curl 28` / `GnuTLS recv error` ⇒ 仓库走 bundle、组件走本地 `.cache/*.git`，不把「直连公网」当唯一路径。
5. **`make -jN` 把两个 `GATE_LOCKED_TARGETS` 一起传会互等**（2026-11-22 `zzx202` 实测）：`build-mc`/`build-lld` 都是锁内目标，`-j` 下并发起跑，先拿到锁的那个建多久，另一个就等多久；超过 `GATE_LOCK_WAIT=3600` 即以 `Error 75` 退出（`§3.2` 第 2 条的根因）。`bootstrap_node.sh` step 6 已改为**顺序调用**两个目标；手跑时同样不要一行写「`build-mc build-lld`」。

## 7. 用途与并发约定

- 单机构建 `JOBS=32`（≥ 一半核），**禁** `-j$(nproc)`；一次只跑一个重任务。
- **gem5 补丁类任务必须串行**：任务 worktree 与主工作树共享 `.work/source/gem5`，多个未提交补丁集并发会互相污染（`check-patch-tree` 会红，且红得「有理」）。
- tset 全量（static / dynamic 分档）可拆到多节点并行，但需保证 **同 commit、同工具链**；结果汇总后逐字比对。
- 主控机负责会话与合并；节点只回报 rc 与日志，不改共享台账。
- **派单日志命名**：`<任务号>-<子命令>-<主机>.log`，落在主控机的运行期日志目录（按任务号分子目录），由 `remote.py --log-prefix <任务号>` 指定（默认沿用引入工具的 `INFRA-130t`）。前缀**必须是任务号**：`check-run-artifacts` 只接受 `check-<name>.log` 或 `<TASK-ID>-<purpose>.log`，用工具名作前缀会让 L1 直接红。
- **`--repo` 必须是仓库根**：节点进入后比对 `git rev-parse --show-toplevel` 与 `--repo` 的物理路径；指向子目录 / 非仓库 / 裸仓库 ⇒ 该节点 rc=2（`--repo is not a repository root`），不再拿父仓库的 commit 冒充目标仓库。

## 8. 新增节点流程

1. 装 `tailscale` 并加入同一 tailnet；确认 `tailscaled` 常驻、`gxt` 免密 `sudo` 可用。
   - **时区必须设为 `Asia/Shanghai`**：`bootstrap_node.sh` 的 **step 0** 会自动 `sudo timedatectl set-timezone Asia/Shanghai` 并校验（幂等：已是 CST 则跳过）；手工引导时同样执行该命令，并 `date` 与主控机比对（差异 ≤ 1 s）。节点原厂多为 `Etc/UTC`；不统一会让跨机日志时间戳差 8 h，导致「任务到底在哪台做」判断错误（2026-11-09 实际发生过）。
2. 装 4.2 的包（或让 `bootstrap_node.sh` step 1 报清单后照单安装）。
3. 同步仓库（bundle 或内网 rsync）+ 本地 `.cache/*.git`。
   - **无外网节点还要带 QEMU 的 meson subprojects**：从主控机 `rsync` 整个 `.work/source/qemu/subprojects/`（约 6.5 MB）到节点同路径，否则 `install-host` 会逐个去 gitlab 拉（先 `keycodemapdb`、再 `berkeley-softfloat-3`），在无网环境必然失败。详见 §1.1「网络」末条。
4. `tools/infra/bootstrap_node.sh`：`fetch → apply-series → compiler-rt configure → install-host → make check`。
   - **单写者凭据（m20-infra-003）**：节点整机只有它一个写者，引导即为单写者、可写本机共享源树；`bootstrap_node.sh` 的 step 5 已自动带 `DADAO_SHARED_SOURCE_OWNER=node-single-writer`（token 只表示「本机共享树无第二个写者」，不是账号/权限语义）。手工 `make apply-series` 时同样先 `export DADAO_SHARED_SOURCE_OWNER=node-single-writer`。节点**不建**任务私有树；主控机上的**任务**不得写共享树。
   - **补丁集变更后必须先 reset**：`apply-series` 只接受「base」或「base+1 且内容等于补丁集」；上游 v5 的补丁集更新后，节点源树仍是旧的 base+1 ⇒ 它会拒绝并退出非零。做法：`git -C .work/source/<组件> reset --hard <manifests 里的 commit>`，再 `make apply-series`（主控机侧同一动作已封装为 `tools/infra/replay_source.sh <组件>`）。
5. 验收：`make -k -j14 check`（L1）与主控机**同 commit 同红集**（基线红按逐行同集判，不要求 rc=0）、`make check-inst-asm`/`check-idl` PASS（`check-inst`/`check-inst-sig` 已退役）；用 `tools/infra/remote.py status/preflight` 确认。
   - **先装系统 `clang`**：`check-linux-toolchain` 的报告含「宿主 x86 对照」一行，宿主没有 `clang` 时该行变成「不可用」而与仓内报告不符 ⇒ 门控红（`ISS-512`）。
   - 首次引导若 step 6 报 `Error 75`：是 `build-mc`/`build-lld` 并发抢 `gate.lock`（§6 第 5 条），重跑即补齐；脚本已改为顺序调用。
6. 在本文件「1. 当前清单」与「5. 就绪判据」补一行实测值。

## 9. 缓存维护（主控机 → 节点 `.cache`）

- **同步 + 校验一条命令**：`python3 tools/infra/sync_cache.py --hosts 'gxt@<node>,gxt@<node2>' --repo '~/DADAO-v5'`（节点清单也可从 `DADAO_NODES` 取；**无内置清单**）。`--dry-run` 只打印计划、不写远端；`--jobs` 控制并发。
- **增量**：`rsync -a` 推送 `.cache/`（裸仓库对象 append-only，第二次运行应近似 0 字节）。**不用 `--delete`**：节点可能持有主控机没有的对象，静默删除比留残留更危险。
- **校验判据**：对 `manifests/components.lock.toml` 每个 enabled 组件，在节点执行 `git -C <repo>/.cache/<name>.git cat-file -e <commit>^{commit}`；缺任一 commit（或整个裸仓库缺失）即该节点 FAIL，提示「缓存过期，请重新同步」。组件的 `submodule_lock` 所列必需子模块（`lite or dadao_extra`，与 `fetch.py` 同一并集）镜像同样逐个校验（§11.5）。逐节点汇总 `host -> rc`，任一非零整体非零。
- **前提**：同步期间主控机与节点都不要跑 `make fetch`（rsync 读的是活仓库，正在写的 pack 可能被复制半截；partial transfer rc 23/24 会保留为非零，不做兜底）。
- **不做 NFS/sshfs 挂载**（用户 2026-11-07 裁定）：跨 Tailscale（含 DERP 中继）挂载在断链时**挂起**而非报错；只读挂载与 `fetch.py` 写 `.cache` 的路径冲突；运行期还会引入主控机单点依赖。
- **主控机缓存须先齐全**：新节点上线前先 `make fetch`；主控机缺某个 bare repo 时校验会明确报 `missing bare repository`（与「缺 commit」同为 FAIL），不得跳过校验掩盖。

## 10. 任务分配规则（哪类活上哪台）

**分工主轴：实现留主控机，执行上节点。**

- **只在主控机做**：改 `components/**` 补丁集（单写者，避免多台各持一份未提交补丁）、改 `Makefile`/`contracts/`/`tests/inst/` 等共享文件、文档与台账、门控脚本。
- **优先给节点**：纯执行类 — tset 各档全量、门控复跑（L1/L2/L3）、夜跑、timeout 预算实验、矩阵重生成、RTL 构建与仿真回归。
- **一段活只在一台跑**：同一次对照里，QEMU 腿与 gem5 腿分到不同机器，结果回主控机汇总，不来回搬产物。
- **节点不空转**：节点任务结束（`*_EXIT` 落盘或任务书不再实现中）后，若「待开始任务书存在 + 依赖满足 + 目标节点无负载」三条成立，**立即派单**；「等主控机收口」不是延期理由（2026-11-09 曾因此让 `server207` 空转 1h36m）。
- **一致性判据（用户 2026-11-09 澄清，取代此前的「同一二进制」口径）**：
  - **功能结果**（pass/fail/exit/架构状态）：判据 = **源码 tree hash + 补丁集一致**；二进制可以不同（gem5 内嵌编译时间，md5 每次重建都变，不能作身份）。
  - **时间/性能**：只承诺**同一次运行内的比值**（gem5 ÷ QEMU）可比；跨机绝对值不承诺，同款硬件 + 同源码 + 同编译器下可作参考量，须标注机器指纹。
  - **二进制 md5** 只作诊断，不作可比性判据。
- **多节点分开评测**（用户 2026-11-09）：每台节点独立跑完整套件、产出「本机数据」；汇总按**机器指纹**（CPU 型号 / 源码 tree hash / 编译器版本）分组——同组内可直接比，跨组只比比值与相对量。
- **单任务单机、不迁移**（用户 2026-11-09）：一个 chipyard 构建/仿真任务固定在一台节点上做完，中途不换机器（当时选 207 只是就近，非技术限制；任务可整体派给 208）。
- **旧口径（保留作历史）**：基线分片必须用同一二进制（2026-11-09 修订）：`remote.py status` 现输出 `qemu_md5` 与 `musl_head`；分片前逐节点与主控机比对，**任一不同即不得直接对比**。原因实测：两台节点的 `qemu-system-dadao` md5 各异（`988304f2…` / `7b630d98…`），`musl` 源树 HEAD 也不同（`f4c2beb1…` / `0fbef28c…` vs 主控机 `24c1fd2…`）——「同源码 + 各自构建」不保证行为一致（ldso 捐赠堆布局差异足以让 `malloc-brk-fail` 在两台得出相反结果）。
  - 修法：基线分片时把**主控机构建的安装根**同步到节点（或节点重跑 `fetch`+`apply-series`+`build-musl` 并核 md5/HEAD）；核不上就不并数据。
- **基线 md5 须在干净树取**（`ISS-451`）：QEMU `scripts/qemu-version.sh` 用 `git describe --dirty`，源树脏时版本串带 `-dirty` ⇒ 同一源码重编得到不同 md5；用 md5 作基线/还原证据前须确认源树干净，否则会出现假差异。
- **基线运行窗口内同机不得有构建负载**：判据是「构建/编译/Verilator/sbt/大拷贝等 CPU 或 IO 密集进程的生命周期，不得与基线运行时段重叠」；构建进程已退出后再跑基线**不受限**。原因：用例 runtime 贴预算边界（`Quicksort` 128.9 s / `Queens` 135.4 s 对 120 s 预算），负载把「通过」推成 `timeout`，进而被误记为能力缺口。

**派单前必须过三条**（缺一不派）：

1. 同 commit：`git rev-parse HEAD` 一致（节点用 bundle/`remote.py` 同步）；
2. 同源码树：比 **tree hash**，不比 commit id（各机 `apply-series` 的本地 commit SHA 天然不同）；
3. 二进制可比：gem5/QEMU 由同一补丁集构建；要判确定性时比对二进制 md5 或 `build-id`。

**动作与留痕**：

- 派单命令：`python3 tools/infra/remote.py run --hosts 'gxt@<node>,…' --repo '~/DADAO-v5' --log-prefix <任务号> -- <命令>`；日志落 `<运行期日志目录>/<任务号>/remote/<任务号>-run-<主机>.log`。
- 结果核对**不看单一 rc**：rc + 计数 + 失败集合逐条对齐；`gem5_only_fail` / `qemu_only_fail` 要列名归因。
- 长任务（>10 min）：主控机后台启动、落 PID/日志/`*_EXIT`，主会话监督；子代理不得在会话内等长跑。

**停止点（需先问用户，不自行决定）**：新增/减少节点、破坏性或硬件操作（烧录/复位）、装 license 工具、改动 SPEC/契约语义、跨模块修改、push。

### 10.1 调试边界

- **节点只执行**：构建、测试、仿真、`gdb` 等都在节点跑；节点**不改被跟踪文件、不产生补丁**。
- **节点用途（用户 2026-11-13 裁定，见 `discussing.md`）**：节点**只作评测执行机**；**6 台同构、不区分测试内容**（QEMU/gem5/chipyard 任一套件可派任一台），**可为评测自建组件**（主控机改仓库 → 导出补丁 → 同步 → `apply-series` → 节点重建）。节点**不做**：仓库修改、台账/文档、补丁导出、调试迭代、L1 静态门控。
- **测试时长分档（用户 2026-11-13）**：整体 < 15 min ⇒ 不分解；> 15 min ⇒ 分片到节点并行；单个 15 min–6 h ⇒ 自行安排节点；单个 > 6 h ⇒ 先汇报用户；单个 > 24 h 且非 bug ⇒ 单独归类、默认不跑。分片粒度按用例/镜像即可，**不要求同一 testcase 留在同一台**（仅时间对比分析时才要求同机）。
- **主控机职责**：唯一仓库写者、构建调试、L1 静态门控、文档/台账。
- **chipyard 分配（用户 2026-11-09 修订，2026-11-13 校准）**：
  - **调试/快速迭代**（改 RTL、`sbt compile`、elab、小规模仿真）⇒ **主控机**。理由：sbt/elab 是单核敏感（JVM 单进程），EPYC 7773X 单核比节点的 E7-4820 快 4–6 倍；且 sbt/elab 只用 1–2 核，**可与门控并行**。
  - **Verilator 长仿真**（inst 全量、T0/T1 冒烟、多例并行）⇒ **节点**。理由：单次几十分钟到几小时，不占主控机的门控资源。
  - **Verilator 构建并行度**：主控机 `JOBS=32`（留一半给门控/系统），节点 `JOBS=48`。
  - **单任务单机、不迁移**：一个任务内的「构建+仿真」固定在一台；已开工的任务不中途换机（如已在节点构建完的，就地收口）。
  - 一致性：功能结果按**源码 tree hash + 补丁集**；**不跨机复制 `simulator-*`**（Verilator 产物与机器相关）。
  - **所有对仓库的修改一律在主控机**（worktree + 补丁 + 台账），节点只接收同步后的代码。
- **冲突必须串行**：任何会改同一份文件/同一组件源树的任务不得并行。
- **节点交互不走 `/tmp`**：bundle、rsync 暂存、回传产物等中转文件放 `.work/`（主控机）与仓库内/家目录（节点）；`/tmp` 是 tmpfs，耗光会断任务链。
- **改代码只在主控机**：源码改动、补丁导出、台账与判断都在主控机；「在节点手改再拷回来」禁止（补丁会无法复现）。
- **重建用主控机的补丁**：需要节点复现时，走「主控机改 → 导出补丁 → 同步节点 → `apply-series` → 重建」；调试时可以在节点上读 gdb/日志，但**结论带回主控机**再决定改什么。

## 11. RTL / 综合环境（chipyard + Verilator + RISC-V 工具链）

**用户裁定（2026-11-07）**：用 chipyard 官方 conda 依赖；含一次真实构建冒烟；综合工具**只要 Verilator**（Yosys/OpenROAD/商业工具不装）。

### 11.1 装了什么、在哪

- `conda`（Miniforge）在 `~/miniforge3`；conda-forge 走清华镜像，`ucb-bar`/`litex-hub` 走官方。
- 环境在**源码树外**的运行期目录 `<repo>/.work/conda/<env>`（本例 env 名 = `chipyard`；用户 2026-11-28 裁定迁出，避免 3.5–6 GiB 运行期目录落在组件源树里、被 `git add -A`/`clean` 误伤）：**3.5 GiB**（含 riscv-tools）。激活：`source <repo>/.work/conda/<env>/bin/activate`（会同时导出 `RISCV`）。
  - chipyard 默认是 `build-setup.sh` 的 `CONDA_ENV_PATH=$CYDIR/.conda-env`（树内）；迁出后**不要**再建树内软链：`.gitignore` 的 `.conda-env/`（带尾斜杠）**不匹配符号链接** ⇒ 会被 `git status` 当未跟踪，进而被 `git add -A` 带入补丁提交。
- 版本：`verilator 5.022`、`openjdk 20.0.2`、`sbt`（conda 包）、`riscv64-unknown-elf-gcc 13.2.0`、`riscv64-unknown-linux-gnu-gcc 13.2.0`、`firtool`（CIRCT 1.75.0 / LLVM 19.0.0git）。
- riscv 工具在 `<env>/riscv-tools/bin`，由 `activate.d/activate-riscv-tools.sh` 注入 PATH；`sims/` 的构建还需要 `RISCV=<env>/riscv-tools`。
- chipyard 源码 + 最小子模块约 **2.9 GiB**。最小子模块集由 `scripts/init-submodules-no-riscv-tools.sh` 决定（两台实测 **30/55**，其余 25 个均在脚本 blocklist 内：可选加速器/核 + `riscv-pk`/`riscv-tests`/`libgloss`/`riscv-spike-devices`）。**现行口径**以 `manifests/chipyard-submodules.lock.toml` 的 `lite = true`（29 条）∪ `dadao_extra = true`（1 条）为准（共 30 条，见 §11.5）。

### 11.2 建环境时必须补的三处（官方 `build-setup.sh` 之外）

1. **`firtool` 不在 conda 依赖里**：需装 CIRCT 静态包（`firtool-1.75.0`，**759 MB**）。直连 GitHub release 会截断（`Unexpected EOF`）⇒ 用 `wget -c` 断点续传循环，校验字节数后再解包到 `<env>`。
2. **conda `riscv-tools` 不含 fesvr**：`sims/` 的 C++ 测试驱动需要 `fesvr/*.h` 与 `libfesvr.a` ⇒ 用 chipyard 自带 `toolchains/riscv-tools/riscv-isa-sim` 源码 `configure --prefix=<env>/riscv-tools && make && make install`。
3. **GitHub 时通时不通**：子模块 clone 会 135 s 超时。**优先从主控机已有检出 rsync**（工作树 + `.git/modules` 元数据，按相同绝对路径），不要反复重试 clone。

### 11.3 冒烟判据（实测）

- `sims/verilator`（默认 `RocketConfig`，`-j32`）构建成功，产物 `simulator-chipyard.harness-RocketConfig` 约 **11 MB**；单次 clean 构建为 **20–30 分钟量级**。
- **`--help` 的退出码是 255（上游行为）**：chipyard 仿真器打印 help 后会 `terminate called ... User queried htif_t help text`。判据应看「输出含 `Usage:` / `EMULATOR OPTIONS`」，**不能**用 rc=0。
- 两台的 `conda list` 逐包比对 **190 项、0 差异**（环境可复现）。

### 11.4 已知限制

- conda 版 riscv 工具链**没有 `htif_nano.specs`**（只有 `nano.specs`）⇒ chipyard 自带 `tests/` 裸机测试暂时编不了；要用需补 riscv-pk / newlib 的 htif 支持，属后续任务。
- 两台目前**不共享** conda 环境：各自本地建（包清单一致）；chipyard 源码树走主控机中继。节点间尚未配置 SSH 免密（如需 P2P 传输要先经用户同意再分发密钥）。

### 11.5 子模块来源与镜像

- 必需子模块集 = `manifests/chipyard-submodules.lock.toml` 中 **`lite = true`（上游最小集，29 条）∪ `dadao_extra = true`（本仓库额外需要，1 条：`toolchains/riscv-tools/riscv-isa-sim`，因 conda `riscv-tools` 不含 fesvr）**，共 **30** 条（`tomllib` 现场统计；`grep -c 'lite = true'` 报 30 是文件头注释里也有该字样）。`lite` 语义保持上游原义，不再被本仓库的额外需求改写。
- 主控机把它镜像成 `.cache/submodules/<path 派生名>.git`（`generators/testchipip` → `generators__testchipip.git`）：主控机联网用 `fetch.py --populate-submodules` 建镜像；节点只从主控机 `sync_cache.py` 同步，缺镜像时 `make fetch` 明确失败并指向该脚本（节点不向 GitHub 拉子模块）。
- 约定正文（镜像布局 / 命名 / 失败语义）见 `docs/Process-01 §14「子模块（submodule）的获取与镜像」`。

### 11.6 离线节点建 chipyard 环境（2026-11-13 实测，四台无国际网）

- **conda env 用 `conda-pack` 搬运**：主控机 `conda-pack -p <env> -o <tgz> --ignore-missing-files`（3.5 GiB → 1.3 GiB），节点解包到自己的 `<repo>/.work/conda/<env>` 后跑 `<env>/bin/conda-unpack` 修正前缀（该脚本**通常**执行后自删，缺失不等于失败）。
- **sbt 必须带缓存**：离线节点上 `make CONFIG=...` 会先重建 `chipyard.jar`，sbt 去 maven 拉 `sbt 1.8.2` 超时 ⇒ 需从主控机同步 `~/.sbt`、`~/.cache/coursier`、`~/.ivy2` **和** `<repo>/.work/source/chipyard/.sbt`（约 430 + 61 MB）；缺一项即 `unresolved dependency: org.scala-sbt#sbt;1.8.2`。
- **`generated-src/**/sim_files*.f` 含绝对路径**：直接 rsync 主控机的 gen-collateral 会带上 `/mnt/tao/DADAO-v5/...` ⇒ Verilator 报 `Cannot find file containing module .../TestDriver.v`；须在节点 `sed -i "s|/mnt/tao/DADAO-v5|$HOME/DADAO-v5|g"` 后再构建。
- **`conda-unpack` 未完成会暴露 conda 构建占位路径**：verilator 报 `Cannot find ... /home/conda/feedstock_root/build_artifacts/verilator-packages_..._h_env_placehold.../share/verilator/include/verilated_std.sv` ⇒ 说明 `conda-unpack` 没跑完（或 env 是半残解包），须整包重解并确认 `UNPACK_OK` 后再构建。
- **同一节点不要并发起两轮解包**：`rm -rf` 与 `tar` 竞态会留下半残 env（实测缺 `verilator`），只能整包重解。
- **`conda-unpack` 不修「编译期烧进二进制」的前缀**（2026-11-28 实测，跨机搬环境时最容易踩）：env 搬到新路径、`conda-unpack` rc=0 之后，`bin/verilator_bin` 里仍烧着旧前缀 ⇒ `verilator -V` 打印旧 `VERILATOR_ROOT`，chipyard 构建把 include 拼成 `<gen-dir>//home/ubuntu/.../verilated_std.sv` 并报 `%Error`。
  - **判据**：搬完必须 `verilator -V | grep VERILATOR_ROOT` 复核（不能只看 `conda-unpack` 的 rc）。
  - **修法**：① 文本文件批量替换旧前缀（`grep -rlI <旧前缀> <env> | xargs sed -i 's|<旧>|<新>|g'`，本次 1280 个文件）；② 二进制内嵌串用**等长 NUL 填充**替换（`verilator_bin` 70→54 字节 + 16 个 `\0`），改后 `verilator -V` 应显示新根。
- **六台环境就绪（2026-11-13 实测）**：`gem5`（`.work/source/gem5/build/DADAO/gem5.opt`）、`musl`（`.work/source/musl/lib/libc.a`）、chipyard conda env + `simulator-chipyard.harness-WumingTinyConfig` 六台齐全；`+loadmem` 冒烟六台输出与主控机逐字一致；`server207` 上 `tests/inst/02-reg-copy` 三平台 **58/58** 与主控机相同 ⇒ 节点可承担 chipyard/qemu/gem5 评测。

### 11.7 Vivado 2025.1（源：`zzx202`；`server207`/`server208` 已复制安装）

- **装在哪**：`/tools/Xilinx/2025.1/`（`Vivado`/`Vitis`/`Model_Composer`/`DocNav`/`xic` + `.xinstall`），`root:root`，整棵 **133 G**（`140,641,898,105` B / **455,198** 个文件）；许可放 `/tools/Xilinx_lic/`。
- **版本**：`source /tools/Xilinx/2025.1/Vivado/settings64.sh && vivado -version` ⇒ `vivado v2025.1 (64-bit)`，SW Build 2025-05-21；`vivado` 不在 PATH。
- **许可**：4 份 `.lic`；`Vivado_System_Edition`/`VIVADO_HLS` = `permanent`、`HOSTID=ANY`（2037.05）⇒ 不绑机器、可复制。
  - **变量名认 `XILINXD_LICENSE_FILE`（带 `D`，FlexNet 的 `xilinxd` 守护进程名）**；不带 D 的 `XILINX_LICENSE_FILE` **不被采纳**。用干净 `HOME` 做的三路对照（2026-11-23，207，同一 blinky）：带 D ⇒ `rc=0`/`SYNTH_OK`；只设不带 D ⇒ `rc=1` + `ERROR: [Common 17-345] A valid license was not found`；两者都不设 ⇒ `rc=1` + 同一错误。
  - **坑：成功跑过一次后 Vivado 会把许可目录写进 `$HOME/.flexlmrc`（内容 `XILINXD_LICENSE_FILE=/tools/Xilinx_lic`）**，此后**即使不设任何变量也 rc=0** ⇒ 复测「不带 D 也通过」是缓存假象；把 `HOME` 指到空目录即复现失败。新节点的确定性做法：设带 D 的变量，或把 `.lic` 放进 `~/.Xilinx/`，或先带 D 跑一次让它生成 `.flexlmrc`。
- **综合验证（2026-11-23，`m19-infra-001`）**：`synth_design -top blinky -part xc7k325tffg900-2` **rc=0 / `SYNTH_OK`**，综合 34 s、峰值内存 2.5 GB；`report_utilization` 报 `Device: xc7k325tffg900-2`、`Design State: Synthesized`。
- **复制方式与实测**：主控机中继 `ssh zzx 'tar -cf -' | zstd -3 -T8 | ssh <node> 'zstd -d | tar -xf -'`，两段隧道各约 10 MB/s、压缩比约 2.0×；`server207` 落地后与源端**逐字节一致**（体积与文件数完全相同），装完 `/` 剩 452 G。
- **踩坑**：`zzx` 上只有装好的树、**没有安装包**；那里的许可放在 `/root/.Xilinx/*.lic`（默认搜索位置）且 `/root/.flexlmrc` 记着目录 ⇒ 原机不设变量也能综合，照搬到新机却不成立（见上条）。
- 用途：M19（Genesys2 shell + Vivado 流程）综合优先用 `server207`/`server208`，`zzx202` 保留为源副本。

### 11.8 节点 JDK 与 chipyard 自建（`m20-infra-016`，2026-12-01）

- **口径（用户 2026-12-01 裁定 `ISS-429` A+B 都要）**：**优先 A** —— 同步主控机已验证的 chipyard 仿真器/运行库（`tools/infra/sync_node_artifacts.sh`，逐件 md5 判据）；**只有 A 不可用**（要改 RTL、调试迭代、主控机产物与固件不符）时才走 **B 自建**。节点仍不做仓库修改（§10.1）。
- **A 的同步清单**：`sims/verilator/simulator-chipyard.harness-{WumingTinyConfig,WumingVastConfig}`、`generated-src/chipyard.harness.TestHarness.<Config>/gen-collateral/{TLROM.sv,SparseTLROM.sv}`、`.dadao/tests/bootrom/{tiny/bootrom_tiny.bin,step5/bootrom_vast.bin}`、运行库 `libriscv.so`/`libdramsim.so`/`libatomic.so.1*`（`ISS-m20-140`）。节点 chipyard env 根可能是**树内** `.conda-env`（ics150–180/207/208/zzx 现状）或 `<repo>/.work/conda/<env>`（主控机，`<env>` = `chipyard`），脚本逐节点探测后落到该节点实际用的根。
- **TLROM 守卫（`ISS-429`）**：`tests/ee-tiny/run_inst_tiny.py` 与 `tests/ee-tiny` 的 chipyard 驱动的共用入口 `chipyard_engine.evaluate()` 在开跑前解析 `gen-collateral` 内嵌镜像，**按 ROM 有效窗口**（`assign auto_in_d_bits_data` 的地址上下界；无上界 = 全长，如 Tiny）与 canonical `bootrom_*.bin` 比；窗口内不等即 rc=2 / 判 `FAIL` 并打印两侧窗口内 md5 与路径，仅窗口外不等（`SparseTLROM` 的稀疏填充，硬件不读）通过但打印差字节数。固件变更后必须重建仿真器（`rm -rf generated-src/<cfg> .classpath_cache/chipyard.jar` → `make verilog` → `make`）或重跑 A 同步。`chipyard_engine.run()` 保持原始观测，不自动守卫（Vast 的 RTL 探针走它）。
- **Vast arch 跑批也校验（`m20-testcases-054`）**：`tests/arch/common/platform.py` 的 chipyard 分支在逐 case 前调一次 `bootrom_guard.verify()`；canonical 固件用 `default_bootrom`（Vast → `bootrom_vast.bin`），**不是** `run_arch.py` 默认的 `bootrom_step5.bin`；不一致 ⇒ `PlatformError`、rc≠0 并点名配置/文件。**节点只同步主控机已验证的 chipyard Verilator 二进制（含成对 `generated-src/.../gen-collateral/`），跑批前校验 TLROM；不为跑批装 JDK、不自建/不 elab sim**，不一致重新 `tools/infra/sync_node_artifacts.sh <host>`；qemu/gem5 不受此约束。
- **JDK**：7 台均可用（`java -version` / `javac -version` 同为 **17.0.21.1**）。`ics150`–`ics180` 与 `server207`/`server208` 用 apt 装 `openjdk-17-jdk-headless`（ics 走内网镜像，207/208 走官方源；`dpkg -s` = `install ok installed`）；`zzx202` 原已装（`/usr/bin/java → /usr/lib/jvm/java-17-openjdk-amd64`），未重装。
- **构建必须用 chipyard conda env 的 JDK/sbt，不是系统 JDK**：`sbt 1.8.2` 在 JDK 21 下报 `bad constant pool index`（§11 既有口径）；env 自带 `openjdk 20.0.2` + `sbt`，系统 17 只提供通用 `java/javac` 能力。
- **B 自建流程**（节点单写者，**不碰共享树**）：
  1. `tools/infra/private_source.sh chipyard <task-id>` 建出 `<repo>/.work/private/<task>/source/chipyard`（从 `.cache/chipyard.git` 的 base + manifest 补丁集）。
  2. **把共享树的 `.sbt`（含 `boot/scala-*`、`sbt.boot.lock`）整份拷进私有树**：私有树是新目录，sbt 启动器要的 boot 目录不在，会去 maven 解析（无外网节点就此挂起）；`.ivy2` 近空即可，依赖走 `~/.cache/coursier`。
  3. `export PATH=<共享树>/.conda-env/bin:$PATH; export RISCV=<共享树>/.conda-env/riscv-tools`，然后 `make -C sims/verilator verilog CONFIG=WumingTinyConfig -j32` + `make -C sims/verilator CONFIG=WumingTinyConfig -j32`（`JOBS=32`）。
  4. 自建产物先用 TLROM 守卫核内嵌固件，再与主控机预构建做**行为**等价（同一 ELF 比 `+semiout` 字节 + 退出码；`ISS-453`：md5 只作记录）。
- **坑（2026-12-01 实测）**：私有树的 `generators/testchipip` gitlink 与主控机差一版 —— 本机 `.cache/submodules/generators__testchipip.git` 没有补丁集记录的 `ca4f585`，`private_source.sh` 只能 checkout 到 `b7b2b72` ⇒ 构建前把主控机 checkout 该子模块 `rsync` 进私有树（构建读文件、不看 git），否则 RTL 不等价。
- **耗时（ics150，40 核，私有树从零，2026-12-01 实测）**：`sbt assembly`（Scala 编译 chipyard.jar）**143 s** + elab（`make verilog`，含 firtool）**45 s** + Verilator（`make`，`-j32`）**35 s** ⇒ 合计约 **3.7 min**；构建机改用 `JOBS=32`、>30 min 的场景一律 `setsid nohup` 后台 + PID/日志（§2）。
- **必须离线解析**：无外网节点首次 `sbt` 会卡在 maven 的 `SYN-SENT`（`repo1.maven.org:443`，实测 >15 min 零进展、CPU 近似空闲）；导出 `COURSIER_MODE=offline`（并带 `-Dsbt.offline=true`）后同一命令 **143 s 成功**。前提是 `~/.cache/coursier` / `~/.sbt` 与主控机一致（从主控机 `rsync` 一次即可）。

## 12. 主控机 `/tmp`（待切回磁盘，用户自理）

- 现状：主控机 `/tmp` 由 `/etc/fstab` 配成 16G tmpfs；节点 `/tmp` 已在 ext4 磁盘上（无需改）。
- 用户 2026-11-08 决定改回磁盘，**推迟到用户自行选时间执行**（`sudo` 由用户操作）。
- **不再主动提醒重启**；切换前置 = `/tmp/opencode` 下无活动 worktree（由主会话在切换前清理/迁移）。

### 3.3 门控/套件在节点上的实测（2026-11-13，server207）

- **L2（`make check-modules`）**：605 s，但**该轮无效**——新引导节点缺 `.work/source/musl/lib/libc.a`，3 个 tset smoke 早退（`ERROR: run 'make build-musl'`）。**引导清单须补 `build-musl`**。
- **L3（`make check-full`）**：在节点上跑到 `tset:m6-integration` 仍未结束（**> 50 min**，手动终止）；**对照主控机 6.9–8.0 min（4 次实测）** ⇒ 节点单核慢是主因（`server207` 是 E7-4820 @2.0 GHz，主控机 EPYC 7773X 单核快 4–6×）。
- **含义（对「15 min 分档」很关键）**：单线程重的套件搬节点**不会变快、反而慢数倍**；6 台的收益只在**用例级可并行**时才成立（节点 vCPU 总量 ≈ 300 vs 主控机 64）。
- **`check-arch`（L3 成员 `arch:cfx`）在节点上 rc=2**，原因未查（待办：可能依赖 chipyard 模拟器或某环境）。在查清前，节点不能算「L3 就绪」。

## 13. 烧录机 `fire`（2026-12-03 接入，用户提供）

- **接入**：反向隧道端口 **22001**；`~/.ssh/config` 有 `Host fire`（`HostName localhost` / `Port 22001` / `User ubuntu`），`ssh fire` 实测 rc=0。隧道是 ssh `-R`，**没有保活** ⇒ 烧录机重启或断网后需重连，否则表现为「端口不监听」。
- **系统**：Ubuntu **24.04.5**（2026-12-03 由 24.04.4 `apt-get update && upgrade` 升上来，rc=0，用时 23 min）、内核 `6.8.0-151-generic`、**6 核 / 7 GiB**、`/` 116 G；装完 Vivado Lab 后 `/` 用 **68 %**（剩 36 G）。升级后 `/var/run/reboot-required` 仍在，重启由用户安排（`sudo` 已免密）。
- **用途**：只做**烧录与板上验证**，不装仓库、不跑评测。载荷最小集与目录约定见 `docs/Process-07 §5d`（`~/fpga/<任务名>-<第几次尝试>-<日期>/`，不覆盖历史 attempt）。
- **Vivado Lab Edition 2025.1.1**：`/tools/Xilinx/2025.1.1`（**4.8 G**）；安装包 `Vivado_Lab_Lin_2025.1.1_0912_0129.tar` 的 sha256/sha512 与同目录 `.digests`（PGP 签名）**逐位一致**；`vivado_lab -version` = `Vivado Lab Edition v2025.1.1 (64-bit)`。
  - `settings64.sh` 已写入 `~/.bashrc`，但 **Ubuntu 的 `.bashrc` 对非交互 shell 提前 `return`** ⇒ 只在交互 shell 生效；非交互入口用包装脚本 `~/.local/bin/vivado_lab`（source settings 后 exec 真身），`bash -lc` 与直接调用均实测通过。
  - 安装包已删（`~/vivado` 4.3 G 回收）；重装需重新获取 Lab Edition。
- **cable 驱动与权限**：`.../2025.1.1/data/xicom/cable_drivers/lin64/install_script/install_drivers/install_drivers` 装好 `52-xilinx-{digilent-usb,ftdi-usb,pcusb}.rules`（Digilent / Xilinx / Xilinx-FTDI 三段 rc=0）；**装完必须拔插电缆**规则才生效。`ubuntu` 已加入 `dialout`（串口）+ `plugdev`（USB 编程器）。
- **hw_server**：`connect_hw_server -url localhost:3121` 成功（`HW_SERVER_OK`）。
- **JTAG 链路（2026-12-03 15:46 实测，已通）**：板子上电后 `lsusb` 出现 `0403:6010`（FT2232H，Digilent Adept，S/N `200300B18E35`），`get_hw_targets` = `localhost:3121/xilinx_tcf/Digilent/200300B18E35B`，`open_hw_target` 后读出 **`xc7k325t_0` / `PART=xc7k325t` / `IDCODE=0x43651093`**，与 Genesys2 的 XC7K325T 一致。
- **坑（会误判成线缆/驱动故障）**：这根 Digilent 电缆的 JTAG 侧依赖**板子供电**。板子断电时表现为「枚举成功后约 1 s 自行 `USB disconnect`，且重插在 `dmesg` 里没有任何事件」；上电后会自行恢复，**无需重装驱动或换口**。排查顺序应为「先看板子是否上电」再看 USB。
- **隧道保活**：`autossh` 已配置（用户 2026-12-03），断线自动重连；人工重连仍可用 `ssh -N -R 22001:localhost:22`。
- **烧录职责**：烧录/复位/上下电归 **M19**（`m19-fpga-006` 上板联调），本机只提供环境与通道；本条不承担派单。
- **`m19-fpga-006` 的派发条件②（烧录机 Lab Edition 就绪）已满足**，但需等上述电缆问题解决、且用户在场才可烧录。

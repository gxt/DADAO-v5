# LTP 阶段 3（其余子集）可行性盘点（m20-linux-020）

> 机械数据来自锁定树 `.work/source/ltp` 与本次实测运行；分类判据与逐子集依据在
> 下文。条目数 = runtest 文件里非注释行；唯一程序 = 命令行第二个字段去重。

## 1. 口径

- `runtest/` = 65 个子集文件 + `Makefile`；排除阶段 1/2 已占的 `mm`/`fs`/`syscalls-ipc`/`sched`/`syscalls` 后 = **60 个子集**。
- 60 个子集合计 **2459 条** runtest 条目；另有 3 个用户点名的独立 harness（§5），不计入 60。
- 程序→目录映射：在 `testcases/` 下按 `<prog>.c` / `<prog>.sh` / `<prog>` 建索引；未解析即记为“陈旧/无法构建”条目（见 §4 列“未解析”）。

## 2. 三分类判据

- **可跑**：当前镜像（ramfs + 静态 musl，只挂 `/proc`、`/tmp`）与当前 defconfig 内核即可真实执行，verdict 由被测语义决定；无需改内核 config 或镜像设施。
- **需配置**：需要补内核 CONFIG、镜像挂载/设备节点，或补 guest 侧工具/参数转发后才有意义；本阶段只对其中代表性子集做“验证跑”，用实测 TCONF/TBROK 证实缺口。
- **明确不适用**：需要本移植没有的硬件/外部服务/网络拓扑/guest 工具链，或runtest 自带停机警告（crashme）；本阶段不跑。

## 3. 汇总

- 三分类：**可跑 3 / 需配置 28 / 明确不适用 29**（合计 60）。
- 本阶段实际执行 13 个子集（`can`、`uevent`、`crypto`、`dio`、`hugetlb`、`thermal`、`input`、`pty`、`smoketest`、`math`、`nptl`、`sysfs`、`tracing`），共 128 条用例；结果计数见 §6。
- 节点队列（zzx202，**slot=10**）：批 1 = 13 个 shard / 128 条，墙钟 130 s、峰值 load 3.37；批 2 只重排 PASS/不稳定项 11 条（2 个 shard，墙钟 132 s），重排逐例 0 差异；整轮计数 `PASS 11 / TBROK 19 / TCONF 98`，与主控机两轮 **0 差异**（`round-node.json`）。
- 关键制约：内核是 UP、无 modules；`CONFIG_NAMESPACES`/`CGROUPS`/`KEYS`/`HUGETLBFS`/`AF_ALG`/`BLK_DEV_LOOP`/`INPUT_EVDEV`/`FTRACE` 等全部未启用；镜像只挂 `/proc`、`/tmp`，`/dev` 仅 console/null/zero。

## 4. 60 子集盘点表

`条目` = runtest 行数；`目录` = 解析出的 testcases 目录数；`未解析` = 在锁定树中找不到源码的命令名数；`实测` = 本轮 verdict 计数（未跑的子集为 —）。

| 子集 | 组 | 条目 | 唯一程序 | shell | 目录 | 未解析 | 三分类 | 本阶段 | 实测 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **网络/设备** | | | | | | | | | |
| `net.features` | 网络/设备 | 62 | 36 | 35 | 9 | 0 | 不适用 | — | — |
| `net.ipv6` | 网络/设备 | 11 | 11 | 11 | 8 | 0 | 不适用 | — | — |
| `net.ipv6_lib` | 网络/设备 | 6 | 6 | 0 | 1 | 0 | 不适用 | — | — |
| `net.multicast` | 网络/设备 | 4 | 4 | 4 | 4 | 0 | 不适用 | — | — |
| `net.nfs` | 网络/设备 | 124 | 14 | 14 | 4 | 0 | 不适用 | — | — |
| `net.rpc_tests` | 网络/设备 | 51 | 3 | 3 | 3 | 0 | 不适用 | — | — |
| `net.sctp` | 网络/设备 | 41 | 41 | 0 | 0 | 41 | 需配置 | — | — |
| `net.tcp_cmds` | 网络/设备 | 16 | 15 | 15 | 12 | 0 | 不适用 | — | — |
| `net.tirpc_tests` | 网络/设备 | 41 | 1 | 1 | 1 | 0 | 不适用 | — | — |
| `net_stress.appl` | 网络/设备 | 8 | 4 | 4 | 3 | 0 | 不适用 | — | — |
| `net_stress.broken_ip` | 网络/设备 | 11 | 8 | 8 | 1 | 0 | 不适用 | — | — |
| `net_stress.interface` | 网络/设备 | 25 | 7 | 7 | 1 | 0 | 不适用 | — | — |
| `net_stress.ipsec_dccp` | 网络/设备 | 104 | 2 | 2 | 1 | 0 | 不适用 | — | — |
| `net_stress.ipsec_icmp` | 网络/设备 | 86 | 2 | 2 | 1 | 0 | 不适用 | — | — |
| `net_stress.ipsec_sctp` | 网络/设备 | 104 | 2 | 2 | 1 | 0 | 不适用 | — | — |
| `net_stress.ipsec_tcp` | 网络/设备 | 104 | 2 | 2 | 1 | 0 | 不适用 | — | — |
| `net_stress.ipsec_udp` | 网络/设备 | 106 | 2 | 2 | 1 | 0 | 不适用 | — | — |
| `net_stress.multicast` | 网络/设备 | 24 | 12 | 12 | 3 | 0 | 不适用 | — | — |
| `net_stress.route` | 网络/设备 | 14 | 7 | 7 | 1 | 0 | 不适用 | — | — |
| `can` | 网络/设备 | 3 | 3 | 0 | 2 | 0 | 需配置 | 验证跑 | TCONF 3 |
| `uevent` | 网络/设备 | 3 | 3 | 0 | 1 | 0 | 需配置 | 验证跑 | TBROK 3 |
| `watchqueue` | 网络/设备 | 9 | 9 | 0 | 1 | 0 | 需配置 | — | — |
| **容器/隔离/安全** | | | | | | | | | |
| `containers` | 容器/隔离/安全 | 84 | 52 | 3 | 12 | 0 | 需配置 | — | — |
| `controllers` | 容器/隔离/安全 | 347 | 42 | 32 | 23 | 0 | 需配置 | — | — |
| `capability` | 容器/隔离/安全 | 5 | 3 | 2 | 3 | 0 | 不适用 | — | — |
| `cve` | 容器/隔离/安全 | 104 | 103 | 1 | 47 | 0 | 需配置 | — | — |
| `smack` | 容器/隔离/安全 | 10 | 10 | 9 | 1 | 0 | 需配置 | — | — |
| `ima` | 容器/隔离/安全 | 12 | 9 | 9 | 1 | 0 | 需配置 | — | — |
| `tpm_tools` | 容器/隔离/安全 | 12 | 12 | 12 | 12 | 0 | 不适用 | — | — |
| `fs_bind` | 容器/隔离/安全 | 95 | 95 | 95 | 5 | 0 | 需配置 | — | — |
| `fs_perms_simple` | 容器/隔离/安全 | 18 | 1 | 0 | 1 | 0 | 不适用 | — | — |
| `fs_readonly` | 容器/隔离/安全 | 54 | 1 | 1 | 1 | 0 | 需配置 | — | — |
| **crypto** | | | | | | | | | |
| `crypto` | crypto | 11 | 11 | 0 | 1 | 0 | 需配置 | 验证跑 | TCONF 8 |
| **块/IO/内存/文件** | | | | | | | | | |
| `dio` | 块/IO/内存/文件 | 30 | 6 | 0 | 1 | 0 | 需配置 | 验证跑 | TCONF 6 |
| `dma_thread_diotest` | 块/IO/内存/文件 | 7 | 1 | 0 | 1 | 0 | 需配置 | — | — |
| `fcntl-locktests` | 块/IO/内存/文件 | 1 | 1 | 0 | 1 | 0 | 不适用 | — | — |
| `ltp-aio-stress` | 块/IO/内存/文件 | 54 | 1 | 0 | 1 | 0 | 需配置 | — | — |
| `ltp-aiodio.part1` | 块/IO/内存/文件 | 140 | 1 | 0 | 1 | 0 | 需配置 | — | — |
| `ltp-aiodio.part2` | 块/IO/内存/文件 | 83 | 2 | 0 | 1 | 0 | 需配置 | — | — |
| `ltp-aiodio.part3` | 块/IO/内存/文件 | 21 | 1 | 0 | 1 | 0 | 需配置 | — | — |
| `ltp-aiodio.part4` | 块/IO/内存/文件 | 29 | 6 | 0 | 2 | 0 | 需配置 | — | — |
| `scsi_debug.part1` | 块/IO/内存/文件 | 140 | 3 | 0 | 1 | 2 | 不适用 | — | — |
| `hugetlb` | 块/IO/内存/文件 | 58 | 55 | 0 | 7 | 0 | 需配置 | 验证跑 | TCONF 41 |
| **CPU/热插拔/电源** | | | | | | | | | |
| `cpuhotplug` | CPU/热插拔/电源 | 6 | 6 | 6 | 1 | 0 | 需配置 | — | — |
| `hyperthreading` | CPU/热插拔/电源 | 2 | 2 | 2 | 2 | 0 | 不适用 | — | — |
| `power_management_tests` | CPU/热插拔/电源 | 6 | 6 | 3 | 1 | 0 | 需配置 | — | — |
| `numa` | CPU/热插拔/电源 | 20 | 20 | 1 | 4 | 0 | 需配置 | — | — |
| `thermal` | CPU/热插拔/电源 | 1 | 1 | 0 | 1 | 0 | 需配置 | 验证跑 | TCONF 1 |
| **内核 misc** | | | | | | | | | |
| `kernel_misc` | 内核 misc | 22 | 22 | 5 | 17 | 0 | 不适用 | — | — |
| `commands` | 内核 misc | 36 | 27 | 25 | 24 | 2 | 不适用 | — | — |
| `crashme` | 内核 misc | 3 | 3 | 0 | 2 | 0 | 不适用 | — | — |
| `input` | 内核 misc | 6 | 6 | 0 | 1 | 0 | 需配置 | 验证跑 | TCONF 6 |
| `pty` | 内核 misc | 16 | 16 | 0 | 1 | 0 | 需配置 | 验证跑 | TBROK 4, TCONF 12 |
| `smoketest` | 内核 misc | 12 | 12 | 3 | 11 | 1 | 可跑 | 跑 | PASS 5, TBROK 2 |
| **其它** | | | | | | | | | |
| `kvm` | 其它 | 7 | 7 | 0 | 1 | 0 | 不适用 | — | — |
| `math` | 其它 | 10 | 10 | 0 | 5 | 0 | 可跑 | 跑 | PASS 5 |
| `nptl` | 其它 | 1 | 1 | 0 | 1 | 0 | 可跑 | 跑 | PASS 1 |
| `staging` | 其它 | 0 | 0 | 0 | 0 | 0 | 不适用 | — | — |
| `sysfs` | 其它 | 29 | 29 | 0 | 19 | 0 | 需配置 | 验证跑 | TBROK 10, TCONF 19 |
| `tracing` | 其它 | 10 | 6 | 4 | 4 | 0 | 需配置 | 验证跑 | TCONF 2 |

### 4.1 依赖依据（逐子集一句话）

- **`net.features`**（不适用）：需真实网卡/对端与 iproute2/ping 等 guest 工具；镜像只有 lo 级内核配置，无网络工具。
- **`net.ipv6`**（不适用）：需要 IPv6 路由器/对端 + dhcp/iptables/ping/tcpdump 工具。
- **`net.ipv6_lib`**（不适用）：libc resolver/NSS 测试（musl 静态、无 /etc/resolv.conf）。
- **`net.multicast`**（不适用）：需要组播网络拓扑与 mc_* 工具。
- **`net.nfs`**（不适用）：CONFIG_NFS_FS/SUNRPC/NFSD 均未启用，且需 NFS 服务端。
- **`net.rpc_tests`**（不适用）：CONFIG_SUNRPC 未启用，需 portmap/rpcbind 服务端。
- **`net.sctp`**（需配置）：CONFIG_SCTP off；且 41 条 runtest 条目在本 LTP 树已无对应源码（陈旧条目）。
- **`net.tcp_cmds`**（不适用）：需要 guest 侧 ip/arping/netstat/tcpdump 等外部命令与对端。
- **`net.tirpc_tests`**（不适用）：RPC/TIRPC 需要 SUNRPC + 服务端。
- **`net_stress.appl`**（不适用）：需要 FTP/HTTP/SSH 服务端与网络拓扑。
- **`net_stress.broken_ip`**（不适用）：需要网络对端与 iproute2 构造坏包。
- **`net_stress.interface`**（不适用）：需要多网卡/netns 与 iproute2。
- **`net_stress.ipsec_dccp`**（不适用）：需要 IPsec/DCCP + 网络拓扑（CONFIG_DCCP/NETFILTER off）。
- **`net_stress.ipsec_icmp`**（不适用）：需要 IPsec + 网络拓扑（CONFIG_NETFILTER off）。
- **`net_stress.ipsec_sctp`**（不适用）：需要 IPsec + SCTP + 网络拓扑。
- **`net_stress.ipsec_tcp`**（不适用）：需要 IPsec + 网络拓扑（CONFIG_NETFILTER off）。
- **`net_stress.ipsec_udp`**（不适用）：需要 IPsec + 网络拓扑（CONFIG_NETFILTER off）。
- **`net_stress.multicast`**（不适用）：需要组播拓扑与 igmp 工具。
- **`net_stress.route`**（不适用）：需要多路由拓扑与 iproute2。
- **`can`**（需配置）：CONFIG_CAN off；且 LTP 构建期无 linux/can.h（见 §7）。
- **`uevent`**（需配置）：CONFIG_BLK_DEV_LOOP off（uevent 由 loop 挂/卸产生）；镜像无 /proc/config.gz。
- **`watchqueue`**（需配置）：CONFIG_KEYS off；LTP lapi/keyctl.h 与 musl uapi 头不兼容（构建缺口）。
- **`containers`**（需配置）：CONFIG_NAMESPACES/USER_NS/PID_NS/... 全 off。
- **`controllers`**（需配置）：CONFIG_CGROUPS off（347 条里 32 个 shell 还需 cgroup 工具）。
- **`capability`**（不适用）：需 guest 侧 setcap/getcap（libcap 工具），且 2/5 为 shell。
- **`cve`**（需配置）：104 条横跨 bpf/fanotify/cgroup/keys/namespace（均 off）；运行会产生大量环境性 TBROK，不具分诊价值。
- **`smack`**（需配置）：CONFIG_SECURITY_SMACK off；9/10 为 shell。
- **`ima`**（需配置）：CONFIG_IMA/INTEGRITY off；9/12 为 shell。
- **`tpm_tools`**（不适用）：需 TPM 设备 + guest 侧 tpm-tools（12/12 shell）。
- **`fs_bind`**（需配置）：95/95 为 bind/mount-namespace shell，CONFIG_NAMESPACES off。
- **`fs_perms_simple`**（不适用）：1 个程序 ×18 组参数；supervisor 不转发 argv（见 §9）。
- **`fs_readonly`**（需配置）：需要只读挂载源；镜像只有 ramfs/tmpfs。
- **`crypto`**（需配置）：CONFIG_AF_ALG/CRYPTO_USER off（实测 AF_ALG socket EPROTONOSUPPORT）。
- **`dio`**（需配置）：O_DIRECT 需块设备或支持 O_DIRECT 的文件系统；镜像只有 ramfs/tmpfs。
- **`dma_thread_diotest`**（需配置）：O_DIRECT + 多线程，同一块设备依赖。
- **`fcntl-locktests`**（不适用）：唯一入口是 `locktests -n 100 -f <file>`（argv 不转发）；目录属 nfsv4 locks。
- **`ltp-aio-stress`**（需配置）：aio 压测需要可写块设备；54 条为同一脚本的多参数。
- **`ltp-aiodio.part1`**（需配置）：需要块设备/loop；140 条为同一驱动的参数组合。
- **`ltp-aiodio.part2`**（需配置）：同上（83 条）。
- **`ltp-aiodio.part3`**（需配置）：fsx 需要可写块设备。
- **`ltp-aiodio.part4`**（需配置）：aio/aiodio 需要块设备。
- **`scsi_debug.part1`**（不适用）：CONFIG_SCSI_DEBUG off，需 scsi_debug 伪设备；条目混入 shell export/mkfifo。
- **`hugetlb`**（需配置）：CONFIG_HUGETLBFS/HUGETLB_PAGE off（实测 hugetlbfs is not supported）。
- **`cpuhotplug`**（需配置）：CONFIG_HOTPLUG_CPU off、CONFIG_SMP off；6/6 shell 写 /sys。
- **`hyperthreading`**（不适用）：CONFIG_SMP off、无 SMT，且需 /sys 与 cpupower。
- **`power_management_tests`**（需配置）：CONFIG_PM/ACPI off；3/6 shell。
- **`numa`**（需配置）：CONFIG_NUMA off，且需 ACPI SRAT 拓扑。
- **`thermal`**（需配置）：CONFIG_THERMAL off（实测 LTP arch 表亦不支持：见 §6）。
- **`kernel_misc`**（不适用）：22 条横跨 acpi/pci/rtc/zram/tbio/锁压测；对应 CONFIG_ACPI/PCI/RTC/ZRAM 全 off。
- **`commands`**（不适用）：guest 侧需 binutils/coreutils/gdb（镜像只有测试程序与 /bin 空目录），25/36 为 shell。
- **`crashme`**（不适用）：runtest 自带警告：f00f/随机指令/crash02 叉弹，可能锁死整机；不在受控 harness 运行。
- **`input`**（需配置）：CONFIG_INPUT_EVDEV/UINPUT off（实测 Virtual device is not available）。
- **`pty`**（需配置）：CONFIG_DEVPTS_FS off、镜像无 /dev/ptmx（实测 ENOENT）。
- **`smoketest`**（可跑）：8 个 C 用例 + 3 个 shell/管道用例 + splice02（带参）；shell 用例需 LTP 安装树。
- **`kvm`**（不适用）：CONFIG_KVM off，无 /dev/kvm；需嵌套虚拟化。
- **`math`**（可跑）：userspace libm 一致性；5 条无参可跑，5 条需 -v（argv 不转发）。
- **`nptl`**（可跑）：pthread create/join（musl + futex），无参；100000 轮在 qemu 上需 >60 s。
- **`staging`**（不适用）：上游 runtest/staging 为空占位（0 条）。
- **`sysfs`**（需配置）：CONFIG_SYSFS=y 但镜像只挂 /proc、/tmp（实测 /sys/* 不存在）；另需 /proc/config.gz。
- **`tracing`**（需配置）：CONFIG_FTRACE/DEBUG_FS/PERF_EVENTS off；4/10 为需 tracefs 的 shell。

## 5. 用户点名的独立 harness（不属 runtest 60 子集）

| harness | 机械规模 | 判定 | 理由 |
| --- | --- | --- | --- |
| `open_posix_testsuite` | 1943 个 `.c` / 自带 autotools 构建 | 需单独 harness（本阶段不跑） | `configure` + 各 posix 子目录 Makefile；构建/运行路径不经 `build_ltp.py`，且多数用例依赖 pthread/shm/信号实时语义。是否立项由后续任务定。 |
| `realtime` | 35 个 `.c` + `run.sh`/`run_auto.sh` | 需单独 harness（本阶段不跑） | 自有 profiles/run_auto 脚本；需 cyclictest 式负载与 root 定时器权限。 |
| `network`（`testcases/network/`） | 23 个一级目录 | 明确不适用（本阶段不跑） | server/client 对 + shell 库；上面 22 个 `net*` 子集已覆盖其 runtest 面，剩余为独立脚本集合。需真实网络与 guest 工具。 |

## 6. 本阶段实测（可跑 + 验证跑）

总计 **128** 条：**PASS 11 / TBROK 19 / TCONF 98**。

两轮跑法：同一 shard 定义各跑一轮（§9 的 MAX_CASES 上限决定分 3 个 shard），两轮逐例 verdict 一致才判“稳定 PASS”。

### 6.1 稳定 PASS 候选（两轮一致，见 `suite-stage3.yaml`）

- `ltp-s3-math-abs01`（math）
- `ltp-s3-math-atof01`（math）
- `ltp-s3-math-fptest01`（math）
- `ltp-s3-math-fptest02`（math）
- `ltp-s3-math-nextafter01`（math）
- `ltp-s3-nptl-nptl01`（nptl）
- `ltp-s3-smoketest-access01`（smoketest）
- `ltp-s3-smoketest-fork01`（smoketest）
- `ltp-s3-smoketest-time01`（smoketest）
- `ltp-s3-smoketest-wait02`（smoketest）
- `ltp-s3-smoketest-write01`（smoketest）

### 6.2 非 PASS 逐条（verdict / 分诊类 / 原因）

**`can`**

- `can_bcm01`: TCONF / TEST_ADAPT — The test was built without <linux/can.h>
- `can_filter`: TCONF / TEST_ADAPT — The linux/can.h was missing upon compilation
- `can_rcv_own_msgs`: TCONF / TEST_ADAPT — The linux/can.h was missing upon compilation

**`uevent`**

- `uevent01`: TBROK / UNSUPPORTED — Cannot parse kernel .config
- `uevent02`: TBROK / UNSUPPORTED — Cannot parse kernel .config
- `uevent03`: TBROK / UNSUPPORTED — Cannot parse kernel .config

**`crypto`**

- `af_alg02`: TCONF / UNSUPPORTED — kernel doesn't support AF_ALG
- `af_alg03`: TCONF / UNSUPPORTED — kernel doesn't support AF_ALG
- `af_alg04`: TCONF / UNSUPPORTED — kernel doesn't support AF_ALG
- `af_alg05`: TCONF / UNSUPPORTED — kernel doesn't support AF_ALG
- `af_alg07`: TCONF / SUITE_ENV — Test needs at least 2 CPUs online
- `crypto_user01`: TCONF / UNSUPPORTED — socket(16, 524290, 21) failed: EPROTONOSUPPORT (93)
- `crypto_user02`: TCONF / UNSUPPORTED — socket(16, 524290, 21) failed: EPROTONOSUPPORT (93)
- `pcrypt_aead01`: TCONF / UNSUPPORTED — socket(16, 524290, 21) failed: EPROTONOSUPPORT (93)

**`dio`**

- `dio01`: TCONF / SUITE_ENV — O_DIRECT not supported by FS
- `dio02`: TCONF / SUITE_ENV — open(testdata-2.143, O_DIRECT, ..) failed: errno=EINVAL(22): Invalid argument
- `dio03`: TCONF / SUITE_ENV — open(testdata-3.144, O_DIRECT, ..) failed
- `dio04`: TCONF / SUITE_ENV — O_DIRECT is not supported by this filesystem. Invalid argument
- `dio05`: TCONF / SUITE_ENV — O_DIRECT is not supported by this filesystem. Invalid argument
- `dio06`: TCONF / SUITE_ENV — O_DIRECT is not supported by this filesystem. Invalid argument

**`hugetlb`**

- `hugefallocate01`: TCONF / UNSUPPORTED — hugetlbfs is not supported
- `hugefallocate02`: TCONF / UNSUPPORTED — hugetlbfs is not supported
- `hugefork01`: TCONF / UNSUPPORTED — hugetlbfs is not supported
- `hugefork02`: TCONF / UNSUPPORTED — hugetlbfs is not supported
- `hugemmap01`: TCONF / UNSUPPORTED — Not enough hugepages for testing.
- `hugemmap02`: TCONF / UNSUPPORTED — Not enough hugepages for testing.
- `hugemmap04`: TCONF / UNSUPPORTED — Not enough hugepages for testing!
- `hugemmap05`: TCONF / UNSUPPORTED — hugetlbfs is not supported
- `hugemmap06`: TCONF / UNSUPPORTED — hugetlbfs is not supported
- `hugemmap07`: TCONF / UNSUPPORTED — hugetlbfs is not supported
- `hugemmap08`: TCONF / UNSUPPORTED — hugetlbfs is not supported
- `hugemmap09`: TCONF / UNSUPPORTED — hugetlbfs is not supported
- `hugemmap10`: TCONF / UNSUPPORTED — hugetlbfs is not supported
- `hugemmap11`: TCONF / UNSUPPORTED — hugetlbfs is not supported
- `hugemmap12`: TCONF / UNSUPPORTED — hugetlbfs is not supported
- `hugemmap13`: TCONF / UNSUPPORTED — hugetlbfs is not supported
- `hugemmap14`: TCONF / UNSUPPORTED — hugetlbfs is not supported
- `hugemmap15`: TCONF / TEST_ADAPT — Signal handler for this architecture hasn't been written
- `hugemmap16`: TCONF / UNSUPPORTED — hugetlbfs is not supported
- `hugemmap17`: TCONF / UNSUPPORTED — hugetlbfs is not supported
- `hugemmap18`: TCONF / UNSUPPORTED — hugetlbfs is not supported
- `hugemmap19`: TCONF / UNSUPPORTED — hugetlbfs is not supported
- `hugemmap20`: TCONF / UNSUPPORTED — hugetlbfs is not supported
- `hugemmap21`: TCONF / UNSUPPORTED — hugetlbfs is not supported
- `hugemmap22`: TCONF / UNSUPPORTED — hugetlbfs is not supported
- `hugemmap23`: TCONF / UNSUPPORTED — hugetlbfs is not supported
- `hugemmap24`: TCONF / UNSUPPORTED — hugetlbfs is not supported
- `hugemmap25`: TCONF / UNSUPPORTED — hugetlbfs is not supported
- `hugemmap26`: TCONF / UNSUPPORTED — hugetlbfs is not supported
- `hugemmap27`: TCONF / UNSUPPORTED — hugetlbfs is not supported
- `hugemmap28`: TCONF / UNSUPPORTED — hugetlbfs is not supported
- `hugemmap29`: TCONF / UNSUPPORTED — hugetlbfs is not supported
- `hugemmap30`: TCONF / UNSUPPORTED — hugetlbfs is not supported
- `hugemmap31`: TCONF / UNSUPPORTED — hugetlbfs is not supported
- `hugemmap32`: TCONF / UNSUPPORTED — hugetlbfs is not supported
- `hugemmap34`: TCONF / TEST_ADAPT — This arch 'unknown' is not supported for test!
- `hugemmap35`: TCONF / TEST_ADAPT — This arch 'unknown' is not supported for test!
- `hugemmap36`: TCONF / UNSUPPORTED — hugetlbfs is not supported
- `hugemmap37`: TCONF / UNSUPPORTED — hugetlbfs is not supported
- `hugemmap38`: TCONF / UNSUPPORTED — hugetlbfs is not supported
- `hugemmap41`: TCONF / UNSUPPORTED — hugetlbfs is not supported

**`thermal`**

- `thermal_interrupt_events`: TCONF / TEST_ADAPT — This arch 'unknown' is not supported for test!

**`input`**

- `input01`: TCONF / UNSUPPORTED — Virtual device is not available
- `input02`: TCONF / UNSUPPORTED — Virtual device is not available
- `input03`: TCONF / UNSUPPORTED — Virtual device is not available
- `input04`: TCONF / UNSUPPORTED — Virtual device is not available
- `input05`: TCONF / UNSUPPORTED — Virtual device is not available
- `input06`: TCONF / UNSUPPORTED — Virtual device is not available

**`pty`**

- `hangup01`: TBROK / UNSUPPORTED — open(/dev/ptmx,2,0000) failed: errno=ENOENT(2): No such file or directory
- `ptem01`: TCONF / UNSUPPORTED — /dev/ptmx device doesn't exist
- `ptem02`: TCONF / UNSUPPORTED — /dev/ptmx device doesn't exist
- `ptem03`: TCONF / UNSUPPORTED — /dev/ptmx device doesn't exist
- `ptem04`: TCONF / UNSUPPORTED — /dev/ptmx device doesn't exist
- `ptem05`: TCONF / UNSUPPORTED — /dev/ptmx device doesn't exist
- `ptem06`: TCONF / UNSUPPORTED — /dev/ptmx device doesn't exist
- `pty01`: TCONF / UNSUPPORTED — /dev/ptmx device doesn't exist
- `pty02`: TBROK / UNSUPPORTED — open(/dev/ptmx,1,0000) failed: ENOENT (2)
- `pty03`: TBROK / SUITE_ENV — Cannot parse kernel .config
- `pty04`: TCONF / TEST_ADAPT — Need <linux/if_packet.h> and <linux/if_ether.h>
- `pty05`: TBROK / UNSUPPORTED — open(/dev/ptmx,2,0000) failed: ENOENT (2)
- `pty06`: TCONF / SUITE_ENV — TTY(s) under test not available in system
- `pty07`: TCONF / SUITE_ENV — TTY (/dev/tty8) under test not available in system
- `pty08`: TCONF / UNSUPPORTED — /dev/ptmx device doesn't exist
- `pty09`: TCONF / UNSUPPORTED — /dev/ptmx device doesn't exist

**`smoketest`**

- `chdir01`: TBROK / SUITE_ENV — Failed to acquire device
- `stat04`: TBROK / SUITE_ENV — Failed to acquire device

**`sysfs`**

- `sys_ata01`: TCONF / SUITE_ENV — /sys/class/ata_device: not present
- `sys_bdi01`: TCONF / SUITE_ENV — /sys/class/bdi: not present
- `sys_block_loop01`: TBROK / UNSUPPORTED — Cannot parse kernel .config
- `sys_block_queue01`: TCONF / SUITE_ENV — /sys/block does not exist
- `sys_block_size01`: TCONF / SUITE_ENV — /sys/block does not exist
- `sys_clockevents01`: TCONF / SUITE_ENV — /sys/devices/system/clockevents does not exist
- `sys_clocksource01`: TCONF / SUITE_ENV — /sys/devices/system/clocksource does not exist
- `sys_cpu_cache01`: TCONF / SUITE_ENV — /sys/devices/system/cpu/online does not exist
- `sys_cpu_smt01`: TCONF / SUITE_ENV — /sys/devices/system/cpu/smt is not available
- `sys_cpu_topology01`: TCONF / SUITE_ENV — /sys/devices/system/cpu/online does not exist
- `sys_cpu_topology02`: TCONF / SUITE_ENV — /sys/devices/system/cpu/online does not exist
- `sys_cpu_vulnerabilities01`: TCONF / SUITE_ENV — /sys/devices/system/cpu/vulnerabilities is not available
- `sys_hugepages01`: TBROK / UNSUPPORTED — Cannot parse kernel .config
- `sys_hugepages02`: TBROK / UNSUPPORTED — Cannot parse kernel .config
- `sys_hwmon01`: TCONF / SUITE_ENV — /sys/class/hwmon: not present
- `sys_kernel01`: TCONF / SUITE_ENV — /sys/kernel/address_bits does not exist
- `sys_ksm01`: TBROK / SUITE_ENV — Cannot parse kernel .config
- `sys_leds01`: TCONF / SUITE_ENV — /sys/class/leds: not present
- `sys_mm_swap01`: TBROK / SUITE_ENV — Cannot parse kernel .config
- `sys_net01`: TCONF / SUITE_ENV — /sys/class/net does not exist
- `sys_net02`: TBROK / SUITE_ENV — Cannot parse kernel .config
- `sys_net03`: TBROK / SUITE_ENV — Cannot parse kernel .config
- `sys_net04`: TBROK / SUITE_ENV — Cannot parse kernel .config
- `sys_node01`: TCONF / SUITE_ENV — /sys/devices/system/node is not available
- `sys_power01`: TCONF / SUITE_ENV — /sys/power/pm_async does not exist
- `sys_rtc01`: TCONF / SUITE_ENV — /sys/class/rtc: not present
- `sys_thermal01`: TCONF / SUITE_ENV — /sys/class/thermal: not present
- `sys_thp01`: TBROK / SUITE_ENV — Cannot parse kernel .config
- `sys_wakeup01`: TBROK / SUITE_ENV — Cannot parse kernel .config

**`tracing`**

- `fanotify25`: TCONF / UNSUPPORTED — system doesn't have required fanotify support
- `pt_full_trace_basic`: TCONF / TEST_ADAPT — Missing aux_* fields in struct perf_event_mmap_page

### 6.3 节点确认（zzx202）

用户 2026-12-04 要求阶段 3 的 qemu 跑在节点：ics150–180 由 `m20-linux-018` 占用、server208 由 M19 Vivado 占用、server207 留给 `m20-linux-019`；唯一空闲的 `zzx202`（16 核，测试并发上限 12）承接本轮。主控机串行准备镜像/内核（不跑 qemu），节点按 13 片 shard、slot=10 并发 10 路 qemu 队列式执行（每片 ≤10 例、按 timeout 和降序，无轮次屏障）；结果与主控机两轮完全一致（0 差异）。

## 7. 构建缺口（候选被剔除，未进本轮）

编译器错误原文见本轮构建日志（`build_probe.py`）；根因：

- `ltp-s3-crypto-af_alg01`: `lapi/socket.h:70` 重定义 `struct mmsghdr`，与 musl `sys/socket.h:63` 冲突
- `ltp-s3-crypto-af_alg06`: `lapi/socket.h:70` 重定义 `struct mmsghdr`，与 musl `sys/socket.h:63` 冲突
- `ltp-s3-crypto-af_alg08`: `lapi/socket.h:70` 重定义 `struct mmsghdr`，与 musl `sys/socket.h:63` 冲突
- `ltp-s3-watchqueue-wqueue01`: `lapi/keyctl.h:56` 使用未声明的 `KEYCTL_JOIN_SESSION_KEYRING`（本目标 uapi 头缺该宏）
- `ltp-s3-watchqueue-wqueue02`: `lapi/keyctl.h:56` 使用未声明的 `KEYCTL_JOIN_SESSION_KEYRING`（本目标 uapi 头缺该宏）
- `ltp-s3-watchqueue-wqueue03`: `lapi/keyctl.h:56` 使用未声明的 `KEYCTL_JOIN_SESSION_KEYRING`（本目标 uapi 头缺该宏）
- `ltp-s3-watchqueue-wqueue04`: `lapi/keyctl.h:56` 使用未声明的 `KEYCTL_JOIN_SESSION_KEYRING`（本目标 uapi 头缺该宏）
- `ltp-s3-watchqueue-wqueue05`: `lapi/keyctl.h:56` 使用未声明的 `KEYCTL_JOIN_SESSION_KEYRING`（本目标 uapi 头缺该宏）
- `ltp-s3-watchqueue-wqueue06`: `lapi/keyctl.h:56` 使用未声明的 `KEYCTL_JOIN_SESSION_KEYRING`（本目标 uapi 头缺该宏）
- `ltp-s3-watchqueue-wqueue07`: `lapi/keyctl.h:56` 使用未声明的 `KEYCTL_JOIN_SESSION_KEYRING`（本目标 uapi 头缺该宏）
- `ltp-s3-watchqueue-wqueue08`: `lapi/keyctl.h:56` 使用未声明的 `KEYCTL_JOIN_SESSION_KEYRING`（本目标 uapi 头缺该宏）
- `ltp-s3-watchqueue-wqueue09`: `lapi/keyctl.h:56` 使用未声明的 `KEYCTL_JOIN_SESSION_KEYRING`（本目标 uapi 头缺该宏）

## 8. 需配置项汇总（补齐后可复评）

- 内核 CONFIG：`NAMESPACES`/`CGROUPS`（containers、controllers、fs_bind）、`KEYS`（watchqueue）、`HUGETLBFS`+`HUGETLB_PAGE`（hugetlb）、`AF_ALG`+`CRYPTO_USER`（crypto）、`BLK_DEV_LOOP`（uevent、dio/aiodio）、`INPUT_EVDEV`+`UINPUT`（input）、`CAN`（can）、`THERMAL`（thermal）、`FTRACE`+`DEBUG_FS`+`PERF_EVENTS`（tracing）、`SCTP`（net.sctp）、`SECURITY_SMACK`/`IMA`/`INTEGRITY`（smack、ima）、`KVM`、`NUMA`、`PM`。
- 镜像设施：挂 `/sys`（sysfs 29 条）、`/dev/ptmx`+devpts（pty 16 条）、一块可写的块设备（smoketest 的 chdir/stat、dio、aiodio、scsi_debug）、`/proc/config.gz` 或 `/boot/config`（多个用例的 `tst_kconfig` 解析）、2 个 online CPU（af_alg07 的 pcrypt）。
- harness：per-case argv 转发、单次 boot ≤64 例的上限（§9）；这两项是当前 runner/supervisor 的硬约束，不属被测内核缺陷。

## 9. 已知 harness 约束（本轮实测发现）

- `suite_init.c` 的 `MAX_CASES=64`：一次 boot 最多执行 64 条，超出的行被静默忽略、结果记 MISSING。本轮 128 条候选首次单文件运行即命中（64 MISSING），故按子集切成 3 个 ≤60 条的 shard。`suite.yaml` 现有 14 例不触发，阶段 2（syscalls）与后续汇总必须分片。
- `supervisor` 不转发 per-case argv：`fs_perms_simple`（18 组参数）、`fcntl-locktests`（`-n/-f`）、`math` 的 5 个 `float_*`（`-v`）、`dio` 的 24 个带参 tag、`tracing` 的 4 个 `pt_test -m/-e/-b` 因此未跑或只跑默认变体。
- 节点 `run_suite` 版本早于主控机：writer registry 按组件名（`linux`）登记，并发 shard 会被判成同一棵树的写者。本轮各 shard 用独立 `DADAO_LINUX_BUILD`（`.../shard-N/linux`）并配独立 `DADAO_WRITER_STATE_DIR`，隔离真实成立；主控机上的新版已对私有 build root 跳过登记，节点同步到该版本后可去掉该变通。
- 节点执行是**队列式**（用户 2026-12-04：不要轮次屏障）：全局队列按 timeout 和降序、每片 ≤10 例；10 个 slot 空闲即取下一项。批 2 只放 PASS（需第二次观测）/FAIL/不稳定项，TCONF/TBROK 是确定性的设施回答，不重跑。主控机两轮为便于复核仍用 3 片（≤58 例），逐条 verdict 与节点队列一致。
- 本轮 128 条里 `hugemmap15` 与 `thermal_interrupt_events` 命中 LTP 的“arch 'unknown' / 信号处理表未实现”，属 TEST_ADAPT（LTP 侧 arch 表），非内核缺陷。


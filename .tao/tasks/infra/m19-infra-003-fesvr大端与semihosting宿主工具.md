# m19-infra-003: fesvr 大端宿主工具 + semihosting（device 0xFF）

**模块**：infra
**项目里程碑**：M19
**依赖**：`m19-spec-005`（协议已冻结）、`m19-spec-004`（放核握手）
**可并行分片**：否
**预估**：8–16 h
**档位**：大改
**状态**：待开始

## 背景

FPGA 上板需要宿主侧把镜像写进主 SRAM、放核、并按 semihosting 协议服务 guest 的 `SYS_*` 请求（spec §6.4）。现成的 `uart_tsi`（testchipip）只是 TSI-over-UART 传输工具，缺三件：大端、device `0xFF` 的 semihosting 分派、地址白名单。

**已核实的事实（不要重新猜）**

- fesvr 的端序是**运行时**参数：`fesvr/memif.h` 的 `chunked_memif_t::get_target_endianness()` 是虚函数、默认 `endianness_little`；`fesvr/htif.h` 的 `from_target()/to_target()` 按它转换 64 位字；只有 `fesvr/elfloader.cc` 硬拒大端 ELF（需 `--enable-dual-endian`，我们走平坦镜像，**不用**）。
- `fesvr/device.cc` 的 `device_list_t::register_device(dev)` 按**注册顺序**编号（`devices[num_devices-1]`），要 device `0xFF` 需 255 次注册 ⇒ **本任务不打 fesvr 补丁**，自己写轮询循环。
- 传输层可复用：`generators/testchipip/uart_tsi/`（`testchip_uart_tsi.cc`）+ `generators/testchipip/src/main/resources/testchipip/csrc/testchip_tsi.cc`、`testchip_htif.cc`；它们依赖 `$RISCV/include/fesvr/*` 与 `$RISCV/lib/libfesvr.a`（本仓 chipyard 运行期末的 `riscv-tools` 目录里已有；布局解析可复用 `tests/shared/chipyard_libs.py` 的四个候选）。

## 协议与地址（自 spec 摘录，权威以 spec §6.4 为准）

主 SRAM 基址 `0xffff_ff00_0000`（Tiny）；下列为偏移：

- `0x0000` `VERSION`（8 B）；`0x0030` `EXIT_BLOCK`（16 B：`+0x30` 原因码、`+0x38` 退出码）
- `0x0100` `MAILBOX`（8 B，magic `0xDADA_0000_0000_ADAD`，**最后提交字**）
- `0x0110` `tohost`、`0x0118` `fromhost`（各 8 B）
- `0x0140`–`0x017F` 参数块（8 × 64 位）：word0 = 服务号，word1–7 = 参数

命令字（大端）`device[63:56] = 0xFF`、`cmd[55:48] = 0`、`payload[47:0]` = 参数块**绝对地址**。宿主流程：轮询 `tohost != 0` → 读参数块 → 执行服务 → 结果写回 word0 → 清 `tohost` → 写 `fromhost`（回显 device/cmd，`payload = 1`）。

## 目标

1. **新工具源码**（新增目录 `tools/host/`，C++17）：
   - `dadao_tsi_host.cc`：CLI、轮询循环、装载与放核、结果回传、退出码
   - `dadao_semi.h` / `dadao_semi.cc`：device `0xFF` 的 semihosting 分派（下表全部服务号）
   - `tsi_transport.h` / `tsi_transport.cc`：两种后端——`uart:<tty>:<baud>`（复用 testchipip 代码）与 `mock:<file>`（256 KiB 文件镜像，供测试与无板验证）
   - `README.md`：用法、协议映射、落点、失败语义
2. **大端**：工具里的 `chunked_memif_t` 子类覆写 `get_target_endianness()` 返回 `endianness_big`；所有 64 位字读写必须经 `from_target()/to_target()`，**不得**直接 memcpy 解释。
3. **semihosting 全表**（服务号→语义按 spec §5.6）：`0x01 OPEN`、`0x02 CLOSE`、`0x03 WRITEC`、`0x04 WRITE0`、`0x05 WRITE`、`0x06 READ`、`0x07 READC`、`0x08 ISERROR`、`0x09 ISTTY`、`0x0a SEEK`、`0x0c FLEN`、`0x0d TMPNAM`、`0x0e REMOVE`、`0x0f RENAME`、`0x10 CLOCK`、`0x11 TIME`、`0x12 SYSTEM`（**默认禁用**，仅 `--allow-system` 开）、`0x13 ERRNO`、`0x15 GET_CMDLINE`、`0x16 HEAPINFO`、`0x18 EXIT`、`0x19 SYNCCACHE`、`0x20 EXIT_EXTENDED`、`0x30 ELAPSED`、`0x31 TICKFREQ`。
   - 未定义服务号 ⇒ 写回 `-1` 并在 stderr 报错，**不得**静默成功。
   - `SYS_EXIT(0x18)`：读 `{原因码, 子码}`，写 `EXIT_BLOCK`（`+0x30` 原因码、`+0x38` 退出码），工具以该退出码结束；`SYS_EXIT_EXTENDED(0x20)` 第二字段即退出码。
   - 退出码**忠实传播**到宿主进程 `$?`（spec §5.5/§7.1）。
4. **地址白名单**：只允许访问主 SRAM `[0xffff_ff00_0000, 0xffff_ff04_0000)`；其它地址（BootROM、hmon、CLINT/PLIC 旧地址等）一律拒绝并报错退出（rc≠0），**不得**发起传输。
5. **装载与放核**（N44 流程）：`--load=<file>@<offset>` 写 payload → 写 `VERSION=1` → 写 `MAILBOX` 低半 `0x0000ADAD` → 高半 `0xDADA0000`；写完之前 `power` 不放核。
6. **构建脚本** `tools/host/build.sh`：自动定位 chipyard 运行期的 `$RISCV`（`include/fesvr` + `lib/libfesvr.a`）与 chipyard 源码树，产物落 `$HOST_BUILD_DIR`（默认构建树下 `host/`），成功后打印二进制绝对路径；不写共享安装根、不改 `Makefile`。
7. **测试** `tests/unit/host/check_dadao_tsi_host.py`：全流程用 `mock:<file>` 后端，无需硬件/仿真器。

## 验收（逐条贴真实 rc/输出）

1. `tools/host/build.sh` 真实 rc=0，产物可执行（`-x` + `file` 输出），`--help` rc=0。
2. **大端可证**：参数块与 `tohost` 按**大端字节**写入文件镜像，工具能正确解码 device/cmd/payload 并执行服务；再按**小端**写入同一逻辑值 ⇒ 服务不被触发（或按非法命令报错），证明不是巧合。
3. **端到端用例**（每例独立文件镜像，跑完检查 `$?`、`fromhost`、word0、`EXIT_BLOCK`）：
   - `SYS_WRITE0` 输出**逐字节**等于期望串（含非 ASCII 与 0 结尾）
   - `SYS_WRITE`（fd=1）返回 0，输出逐字节一致
   - `SYS_OPEN`/`SYS_WRITE`/`SYS_FLEN`/`SYS_SEEK`/`SYS_CLOSE` 对一个临时文件的往返
   - `SYS_EXIT`（`0x20026`, 子码 0）⇒ 宿主 rc=0；`SYS_EXIT_EXTENDED`（`0x20026`, 退出码 3）⇒ 宿主 rc=3；`EXIT_BLOCK` 两字段按大端落位
   - 非法服务号 ⇒ 返回 `-1` 且 stderr 有报错
   - `payload` 指向 SRAM 外 ⇒ 明确失败、rc≠0、无传输发生
4. **放核握手**：mock 后端装载后再读镜像，`VERSION==1`、`MAILBOX==0xDADA_0000_0000_ADAD`、payload 区逐字节一致；顺序断言（`MAILBOX` 最后写）。
5. **可达 FAIL ≥2 路**（注入→FAIL→`cp`+md5 还原→回绿）：
   - 把 `get_target_endianness()` 改成 little ⇒ 大端用例红、小端用例反而绿（对照）
   - 把 `MAILBOX` 半字顺序写反 ⇒ 握手用例红
6. 不改 fesvr 源码、不改 chipyard 组件补丁、不改 spec/契约、不升版本号；不接板、不烧录、不提交 git。
7. `check-patch-tree`（未改组件则不必）、`check-dirs --residue`、`check-knowledge-refs`、`check-tasks` 真实 rc=0；新文件落点与本任务书一致。

## 口径（主会话暂定，若与 spec 冲突以 spec 为准并在完成区披露）

- `SYS_WRITEC`/`SYS_WRITE0` 的 spec 措辞是「参数寄存器 = 指针」；在本协议下统一取**参数块 word1** 作指针。
- `SYS_EXIT` 只接受 `{原因码, 子码}`：`0x20026` ⇒ 退出码取子码（常规为 0）；其它原因码 ⇒ 退出码 1 并在 stderr 打印原因码。
- `SYS_SYSTEM` 默认拒绝（返回 `-1`），仅 `--allow-system` 放开（spec §5.6 已记风险）。
- UART 后端本任务只要求「编译 + 参数解析 + 打开失败时给出明确 rc」，**不要求**上板验证。

## 约束

独立 `git worktree`（分支 = `m19-infra-003`）；**不提交 git**；新增文件只允许出现在 `tools/host/` 与 `tests/unit/host/`；完成区 ≤30 行，不写具体 `.work/**` 路径。

# m19-infra-003: fesvr 大端宿主工具 + semihosting（device 0xFF）

**模块**：infra
**项目里程碑**：M19
**依赖**：`m19-spec-005`（协议已冻结）、`m19-spec-004`（放核握手）
**可并行分片**：否
**预估**：8–16 h
**档位**：大改
**状态**：已验证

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

## 审阅记录

### 第 1 轮 engineer 自审

逐行审查 `tools/host/*` 与测试脚本，发现并处置：

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| mock 后端把 TSI 绝对地址当文件偏移（曾生成 256 TB 稀疏文件） | ✅已修 | `mock_transport_t` 以 `addr - SRAM_BASE` 为文件偏移并做范围检查 | 全量 63/63；`outside-sram` 用例镜像逐字节不变 |
| MAILBOX 半字落位/写序与 §6.2.1 不符（低半曾写 `+0x100`） | ✅已修 | 低半 `0x0000ADAD`→`+0x104` 先写，高半 `0xDADA0000`→`+0x100` 后写 | handshake 用例字节 `DA DA 00 00 00 00 AD AD` + trace 顺序断言通过 |
| 测试 `check()` 把值当 bool，出现「expected==actual 仍 FAIL」及恒真 actual | ✅已修 | 全部改 `actual == expected`，actual 现场取值 | 修正前 5 例假失败，修正后 63/63 |
| 用例超时后宿主进程残留、异常直接 traceback | ✅已修 | 全局 `LIVE_PROCS`+`reap_procs`，每个 case 捕获异常计 FAIL | 注入 1 的 BE 用例现为单条 `[FAIL] case ...`，无孤儿进程 |
| `SYS_HEAPINFO`/`SYS_ELAPSED` 把 word1 当指针，与「参数块字段即输出」口径不符 | ✅已修 | 结果就地写参数块 word1..4（HEAPINFO）/ word1（ELAPSED） | `misc` 用例：四字清零、ticks>0、rc=0 |
| 无 `--load` 也写 VERSION/MAILBOX，污染纯 semihosting 镜像 | ✅已修 | 仅 `--load` 非空或 `--exit-after-release` 时放核 | `outside-sram` 断言镜像不变；纯服务用例 fromhost/镜像不被扰动 |
| UART `nbytes==0` 时 `len-1` 下溢 | ✅已修 | read/write_chunk 提前返回 | 编译 rc=0；memif 实际不下发 0 长 chunk |
| `HOST_BUILD_DIR` 为相对路径时打印非绝对路径 | ✅已修 | 先 `cd` 再 `pwd` 拼二进制路径 | build.sh 输出绝对路径 |
| 未使用的 `read_cstring` 死代码 | ✅已修 | 删声明与实现 | 编译 `-Wall -Wextra` 无告警、60/60 |
| trace `FILE*` 未显式 fclose | ❌不修 | 保持打开以覆盖服务阶段；进程退出由 stdio flush | handshake trace 内容完整可读 |

判决：全部 finding 已处置（9 修 / 1 不修有据），实现完成，状态置「待验收」。

### 第 1 轮 reviewer 验收

**分析的文件**：`tools/host/` 全部 9 个文件 + `tests/unit/host/check_dadao_tsi_host.py` + 证据 `run.sh`；对照 `spec/Kaiwu-测试机运行环境.md` §6.4/§6.2.1/§7.1（取自 master，本分支早于 spec-005 合入）与 `.tao/contracts/contract-semihosting.md` §3–§6。

**重跑记录（任务 worktree，真实 rc/输出）**
1. `bash tools/host/build.sh` → rc=0 并打印 `dadao_tsi_host=<绝对路径>`；连跑两次均 rc=0（幂等）；`--help` rc=0；`file -b` = `ELF 64-bit LSB pie executable`。
2. `python3 tests/unit/host/check_dadao_tsi_host.py` → rc=0，`summary: 63/63 checks passed, 0 failed`（与完成区数字一致）。
3. 仓库根执行运行期证据目录内的 `run.sh` → rc=0、`evidence: PASS (0 unexpected results)`；同脚本在主工作树执行 → rc=2（`refusing to run in the main worktree`）。脚本内两条注入 `expected_rc=1 actual_rc=1`，`md5-restore*` rc=0 且回绿。
4. 独立注入（脚本未内置）：`dadao_tsi_host.cc` 的 `fromhost` payload `1ULL`→`0ULL`（先 `cp` 备份 + md5）→ 重建 rc=0 → 全量 rc=1、`59/63`、4 条 `fromhost echo` 实得 `…680` → `cp` 还原、md5 与快照相等 → 重建、全量 rc=0。
5. 审查者自建探针（临时目录、未入库）133 项全 PASS：BE 触发且 `tohost` 已清、`fromhost=0xff00000000000001`；同逻辑值 LE ⇒ rc=2、`device=0x40`、`fromhost=0`；自造越界 payload `0x1000` ⇒ rc=2、`no transfer was started`、镜像逐字节不变、trace 无写且无该地址访问；`SYS_EXIT` 非常规原因码 ⇒ rc=1+stderr、`EXIT_BLOCK` 大端；`SYS_SYSTEM` 默认 -1、`--allow-system` 执行 status 0；25 个服务号逐个应答且值正确，`0x00/0x0b/0x14/0x17/0x1a/0x21/0x7f` ⇒ word0=-1、rc=1、stderr 命中。
6. 门控：`check-knowledge-refs`、`check-tasks`、`check-dirs`、`check-no-residue`、`check-patch-tree` 全 rc=0（后者 471 patches OK）。

**约束核验**：零补丁（`git diff master..HEAD` 仅本任务书 + `tools/host/*` 9 + `tests/unit/host/*` 1；`spec/`、`.tao/contracts/`、`components/`、`manifests/`、`Makefile` 改动数=0；chipyard 源树 `git status` 干净；实现确为覆写 `get_target_endianness()` + 自写轮询）；64/32 位字全经 `from_target/to_target`、无宿主整数直接 memcpy；协议与 spec §6.4/§6.2.1 逐条一致（device/cmd/payload、word0 回写、清 tohost、fromhost 回显 payload=1 且为最后写、payload→VERSION→MAILBOX 低半→高半、EXIT_BLOCK 落位）；新增文件仅 `tools/host/` 与 `tests/unit/host/`；任务书无具体 `.work/**` 路径、未升版本号；构建不写共享安装根、不改 Makefile；不接板；工作树与主树 `git status` 均干净、10 个交付文件 md5 与开工快照 10/10 相等。

**阻断发现（测试质量）**：`case_file_roundtrip` 的文件名缓冲区与数据缓冲区在镜像内重叠——文件名写 `0x300`（长度 = `--work-dir` + `/file/roundtrip.bin`，默认 40 B、容限 64 B），数据写 `0x340`；`--work-dir` 超 45 字符即互踩，宿主按被踩的名字建文件 ⇒ **假红**。同一绿二进制实测：默认路径 63/63 rc=0；50 字符 `--work-dir --only=file-roundtrip` → rc=1、`8/9`、`[FAIL] host file content`、产物名变 `roundtrihello`（46/48 字符时为 `roundtrip.bih`/`roundtrip.hel`）。改法：数据移 `0x380`、回读移 `0x3c0`（或断言 `len(name) ≤ 0x40`），断言一条不减，改后重跑 `run.sh`。

**采信范围**：完成区中我未逐条复跑的仅「UART 未上板」「未烧录、未提交 git」等现场事实（已用 `git status`/`git diff`/`check-patch-tree` 交叉核对）；其余数字与退出码全部由我自己的命令产出。

**判决**：Needs Revision —— 仅上一条阻断；其余验收项在我自己的重跑下全部通过。

### 第 2 轮 reviewer 验收（返工复核）

**重跑（任务 worktree，真实 rc/输出）**
1. 长 `--work-dir` 复现原阻断：`--only=file-roundtrip` 精确 50 字符 → rc=0、`summary: 10/10 checks passed, 0 failed`、产物 `roundtrip.bin`；精确 78 字符（name 97 B）→ rc=0、`10/10`、产物 `roundtrip.bin`。原假红已消除。
2. 新断言可失败：115 字符 `--work-dir`（name = 134 B > 128 B 容量）→ rc=1、`[FAIL] SYS_OPEN filename fits its SRAM buffer: expected='<= 128 bytes' actual='134 bytes: …'`、`summary: 0/1 checks passed, 1 failed`，并打印 `filename and data buffers must not overlap; use a shorter --work-dir`（保护性 return，不静默通过）；改回默认路径复原。
3. 全量（默认 `--work-dir`）`python3 tests/unit/host/check_dadao_tsi_host.py` → rc=0、`summary: 64/64 checks passed, 0 failed`（PASS 64 / FAIL 0）。
4. 运行期证据目录内的 `run.sh` → rc=0、`evidence: PASS (0 unexpected results)`；注入 1（`get_target_endianness`→little）与注入 2（MAILBOX 半字写序反转）均 `expected_rc=1 actual_rc=1`，`md5-restore*` rc=0、还原后 `be-decode-restored`/`handshake-restored` rc=0；跑完 `md5sum -c` 8 个源/测试文件全 `OK`。
5. 门控：`check-knowledge-refs`、`check-tasks`、`check-dirs`、`check-no-residue` 全 rc=0。

**约束核验**：`git diff HEAD --name-only` = 仅本任务书 + `tests/unit/host/check_dadao_tsi_host.py`；`tools/host/` 9 个文件 md5 与第 1 轮开工快照 **9/9 相等**（实现/协议/构建未被动过）；`spec/`、`.tao/contracts/`、`Makefile`、`components/`、`manifests/` 改动数=0；断言 `check(` 计数 60 → 61（**+1、未减**），布局为 name `0x300`/容量 128 B、data `0x380`、readback `0x3c0`（name 上限 0x37F，与 data/readback 均不重叠）；完成区 21 行 ≤30；除上述两文件外工作树干净、未提交 git。

**判决**：**Accepted** —— 唯一阻断项已修复并在我自己的长路径重跑下复现为绿，新增断言可达 FAIL，其余验收项与第 1 轮结论一致。

## 完成区

**测试结果**：通过 63/63（`check_dadao_tsi_host.py` 默认全量 rc=0）；构建 rc=0、`--help` rc=0。
**修改文件**（均为新增，未改 fesvr/spec/契约/Makefile）：
- `tools/host/dadao_tsi_host.cc`、`dadao_memif.h`/`.cc`、`dadao_semi.h`/`.cc`、`tsi_transport.h`/`.cc`、`build.sh`、`README.md`
- `tests/unit/host/check_dadao_tsi_host.py`
- 本任务书（状态/完成区）；运行期证据 `run.sh` 在证据目录（未提交）。
**验收结果**：
1. `build.sh`：`rc=0`，产物 `-x`，`file` = `ELF 64-bit LSB pie executable`，打印绝对路径；`--help` rc=0。
2. 大端：BE 请求触发 `SYS_WRITE0`，输出逐字节 `b'dadao-be:\xff\x01\n'`；同逻辑值按 LE 写入 ⇒ 宿主 rc=2、无输出、fromhost=0。
3. 端到端：`SYS_WRITE(fd=1)` 返回 0 且 stdout 逐字节一致（含 `00/ff/80`）；OPEN→WRITE→FLEN(36)→SEEK→READ（SRAM 与宿主文件逐字节同）→CLOSE 全 rc=0；`SYS_EXIT` rc=0、`SYS_EXIT_EXTENDED` rc=3，`EXIT_BLOCK` `+0x30=0x20026`、`+0x38=3`（大端）；非法服务 word0=-1、stderr 命中、rc=1；SRAM 外 payload rc=2、trace 仅 R 无 W。
4. 放核：`--load@0x2000` 后 `VERSION==1`、`MAILBOX==0xdada00000000adad`（字节 `DA DA 00 00 00 00 AD AD`）、payload 516 B 逐字节一致；trace 顺序 payload < VERSION < MAILBOX 低半(+0x104) < 高半(+0x100)。
5. 注入（`run.sh`，cp+md5 还原）：`get_target_endianness→little` ⇒ BE 用例 rc=1、LE 图 rc=0；还原后 BE rc=0。MAILBOX 半字写序反转 ⇒ handshake rc=1（低半/高半序号对调）；还原后 rc=0。两轮证据 `evidence: PASS`。
6. `check-no-residue`/`check-knowledge-refs`/`check-tasks`/`check-dirs` 真实 rc 均为 0（check-dirs 仅报另一 worktree 的既有 WARN）。
**新发现/坑**：mock 镜像必须把 TSI 绝对地址减去 SRAM 基址再作文件偏移（首版直接 pwrite 绝对地址，造出 256 TB 稀疏文件）；`MAILBOX` 高半在 `+0x100`、低半在 `+0x104`，写序是「低半先、高半后」，顺序断言必须读 trace 而非终值；chipyard `testchip_tsi_t` 依赖 fesvr htif ucontext 协作循环，不能直接嵌进自定义轮询循环，故 UART 帧格式/termios 按同协议适配并注明出处。
**遗留问题**：UART 后端仅编译/参数解析/打开失败验证，未上板；不支持 ELF 装载与 device 0xFF 之外的 HTIF 设备（显式报错）；未接板、未烧录、未提交 git。
**返工记录（reviewer Needs Revision，2026-12-02）**：
- 修 `case_file_roundtrip` 缓冲区布局：文件名 @`0x300`（容量 128 B）、数据 @`0x380`、回读 @`0x3c0`；新增「文件名 ≤ 容量」断言（超限即 FAIL 并提示缩短 `--work-dir`），原有断言未减。
- 复现：`--work-dir` 78 字符（name 97 B）⇒ `--only=file-roundtrip` 10/10、rc=0；超容量 name 167 B ⇒ 该断言 rc=1；默认路径复原后 10/10、rc=0。
- 重跑：全量 **64/64 rc=0**；`run.sh` 两路注入 `evidence: PASS` rc=0；`check-knowledge-refs` / `check-tasks` / `check-dirs` / `check-no-residue` 均 rc=0。
- 未改实现/协议/断言集；未提交 git。

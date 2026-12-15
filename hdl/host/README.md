# DADAO Tiny host tool (`dadao_tsi_host`)

M19 `infra-003`：Kaiwu-Tiny 的宿主侧工具——经 TSI 装载镜像、放核，并按
semihosting-over-tohost 协议服务 guest 的 `SYS_*` 请求。协议真源是
`sdd/spec/Kaiwu-测试机运行环境.md`（、）与 `sdd/contracts/contract-semihosting.md`；
本目录只做实现，不改 fesvr、不改组件补丁。

## 构建

```sh
hdl/host/build.sh
```

脚本自行定位（按候选逐个探测，可用环境变量覆盖）：

- `$RISCV` / `RISCV=`：需含 `include/fesvr/memif.h` 与 `lib/libfesvr.a`；
- chipyard 源码树 / `CHIPYARD_SRC=`：需含 testchipip 的
  `uart_tsi/testchip_uart_tsi.cc` 与 `csrc/testchip_tsi.cc`、`testchip_htif.cc`；
- `HOST_BUILD_DIR=`：产物目录，默认构建树下 `host/`。

成功时打印 `dadao_tsi_host=<绝对路径>`，不写共享安装根、不改 `Makefile`。

## 用法

```
dadao_tsi_host --transport=mock:<file> [options]
dadao_tsi_host --transport=uart:<tty>:<baud> [options]

  --profile=<tiny|vast>    可写窗口 profile（默认 tiny）；
                           vast = smon/hmon 两个 64 KiB mode SRAM + DDR PA [0,1 GiB)
  --window=<name>          profile 内用于 --load/--read/--write 的窗口
                           （vast: smon|hmon|ddr，默认 hmon）
  --mock-base=<addr>       mock 传输的基址（测试；默认 Tiny SRAM 基址）
  --mock-size=<n>          mock 传输的大小（测试；默认 256 KiB）
  --mock-region=<base>:<size>:<file_off>  mock 多窗口映射（可重复；替换单窗口）
  --load=<file>@<offset>   装载 payload 到窗口基址+offset 并放核（可重复；
                           --window=ddr 时放核仍写 hmon 窗口）
  --write=<file>@<offset>  原样写窗口基址+offset，不放核（可重复；4 字节对齐）
  --read=<offset>@<len>    读窗口基址+offset 的 len 字节，打印一行
                           `READ <绝对地址> <len> <hex>` 后退出 0
                           （4 字节对齐；可重复）
  --read-md5=<offset>@<len>  同 --read 但打印 `MD5 <地址> <len> <md5>`（可重复）
  --verify                 写后读回比对每个写入区间，打印 `VERIFY ... OK md5=...`
                           （不一致非零退出；`--load` 在放核前校验）
  --linux-kernel=<file>    按 contract-linux-boot 装载裸核/ELF 内核到 PA 0x100000，
                           写 15 字段 boot info 到 PA 0x10000（清零整页），放核
                           （需 --profile=vast；ELF 校验全部装载规则）
  --linux-initramfs=<file> cpio newc 归档写 PA 0x4000000（≤64 MiB）
  --linux-no-release       只写/校验，不写 VERSION/MAILBOX
  --wait-word=<off>@<len>@<ms>  轮询所选窗口基址+off 至任一字节非零，打印
                           `WORD <地址> <len> <hex>`（超时 rc=3）
  --trace=<file>           逐条记录 TSI 访存（`R/W <addr> <len>`）
  --uart-timeout-ms=<n>    UART 每字读超时（默认 10000）
  --allow-system 放开 SYS_SYSTEM（spec 已登记风险，默认拒绝）
  --exit-after-release     完成装载+放核后退出（不再轮询）
  -h, --help
```

profile 决定 host 的**可写窗口白名单**（见下「地址白名单」）与
`--load/--read/--write` 的基址。`vast` 的默认窗口是 hmon（Vast 启动链把控制权
交给 `hmon + 0x2000`）；`--window=smon` 选择另一个 64 KiB mode SRAM；`--window=ddr`
选择 PA RAM `[0, 1 GiB)`（Linux 装载目标，`--load` 的放核仍走 hmon 窗口）。

`mock:<file>` 是一份平坦窗口镜像（文件偏移 = TSI 地址 − `--mock-base`），
默认基址 = Tiny 主 SRAM `0xffff_ff00_0000`、默认 256 KiB，供测试与无板验证；
`--mock-region=<base>:<size>:<file_off>` 可声明多个互不相邻的窗口（DDR + hmon）。
`uart:<tty>:<baud>` 是真实板上通道；
Genesys2 上板流程 `hdl/board-genesys2/uart_bringup.sh` 用 `--read` 连续读
`VERSION`、用 `--write` + `--read` 做写-读回（≥256 B），并用 SRAM 外地址触发
白名单拒绝（`--trace` 为空证明没有发起事务）。

## 端序（零 fesvr 补丁）

`dadao_memif_t` 覆写 `chunked_memif_t::get_target_endianness()` 返回
`endianness_big`。所有 64/32 位 guest 字都经本类的 `from_target()` /
`to_target()`（内部走 fesvr `target_endian`），**不**对宿主整数直接
`memcpy`。`elfloader` 未参与（只装平坦镜像），因此不需要
`--enable-dual-endian`，也不碰 fesvr 源码。

## tohost/fromhost 协议

主 SRAM 固定偏移（Tiny）：

| 偏移 | 内容 |
| --- | --- |
| `0x0000` | `VERSION`（8 B） |
| `0x0030` | `EXIT_BLOCK`（`+0x30` 原因码、`+0x38` 退出码） |
| `0x0100` | `MAILBOX`（8 B，magic `0xDADA_0000_0000_ADAD`） |
| `0x0110` | `tohost`（8 B） |
| `0x0118` | `fromhost`（8 B） |
| `0x0140` | 参数块（8 × 64 位） |

请求字：`device[63:56] = 0xFF`、`cmd[55:48] = 0`、`payload[47:0] = 参数块绝对地址`。
宿主轮询 `tohost != 0` → 读参数块（word0 = 服务号，word1..7 = 参数）→ 执行 →
把返回值写回 word0 → 清 `tohost` → 写 `fromhost`（回显 device/cmd，`payload = 1`）。
guest 以 `fromhost != 0` 判断完成。

`SYS_EXIT(0x18)` / `SYS_EXIT_EXTENDED(0x20)`：写 `EXIT_BLOCK` 后以该退出码结束
宿主进程（忠实传播到 `$?`）；不走 HTIF 的 `payload&1` 退出。

## semihosting 分派

`dadao_semi.cc` 按 `contract-semihosting.md ` 实现全部 25 个服务号
（`0x01`–`0x31`）。几个本协议口径：

- `SYS_WRITEC` / `SYS_WRITE0`：参数块 word1 作字符/字符串指针（PA）；
  `SYS_WRITE0` 输出到第一个 NUL（逐字节）。
- 文件句柄：`0/1/2` 分别映射 stdin/stdout/stderr；`SYS_OPEN` 返回 `>= 3`。
  `SYS_CLOSE(1)`/`SYS_CLOSE(2)` 对**未打开的标准句柄**是 no-op（返回 `0`，
  句柄仍可用）；已打开句柄正常关闭（`contract-semihosting.md §3`）。
- `SYS_EXIT`：只接受 `{0x20026, 子码}`；其它原因码 stderr 报错并退出 1。
  `SYS_EXIT_EXTENDED` 第二字段即退出码。
- `SYS_SYSTEM` 默认返回 `-1` + stderr，仅 `--allow-system` 放开。
- `SYS_ELAPSED` 把宿主单调时钟 tick 写入 **word1 指向的调用方 64 位块**
  （`SYS_TICKFREQ = 1e9`），仅作实现定义值；`SYS_HEAPINFO` 同样写入 word1
  指向的 4 字块。
- 未定义服务号：word0 写回 `-1`、stderr 报错、宿主以 rc=1 停止（不静默成功）。

## 地址白名单

`dadao_memif_t` 对**每一次** TSI 读写按 profile 检查可写窗口：

- `tiny`：`[0xffff_ff00_0000, 0xffff_ff04_0000)`（256 KiB 主 SRAM）；
- `vast`：smon `[0x0bff_0000_0000, +64 KiB)`、hmon `[0x0fff_0000_0000, +64 KiB)`、
  DDR PA `[0, 0x4000_0000)`。

BootROM、其它 cfx 内部窗口与 CLINT/PLIC 一律抛错，工具 rc≠0，且不发起该次
传输（`--trace` 为空）。`tohost` 的 payload 越界时在读参数块之前
就失败（参数块本身也必须是 SRAM 内 8 字节对齐的 8 字块）。Vast 的页表页
PA `[0, 0x10000)` 只由 smon 写，宿主写入（含清页）一律抛错、不发起传输。

## Linux 装载（Vast）

`--linux-kernel=<file>` / `--linux-initramfs=<file>` 按 `contract-linux-boot` 装载：
内核（magic `7f 45 4c 46` 判 ELF，否则 raw）到 PA `0x100000`（ELF 校验
ELF-FORMAT/PT-LOAD/VA-TO-PA/ALIGN/RANGE/NO-OVERLAP/ENTRY，`.bss` 零填充；
raw 上限 63 MiB），initramfs（cpio newc `070701`，上限 64 MiB）到 PA `0x4000000`，
boot info 15 个大端字段到 PA `0x10000`（整页 64 KiB 先清零），最后在 hmon 窗口
写 `VERSION`/`MAILBOX` 放核。`--verify` 在放核前逐区间读回校验并打印 md5；
`--read-md5` 只读并打印 md5（大载荷回读用）。任何格式/范围/越界/截断错误在发起
对应传输前显式失败（rc=2），不会截断或改址。

## 放核顺序

`--load` 依次写 payload → `VERSION = 1` → `MAILBOX` 低半 `0x0000ADAD`
（`+0x104`）→ 高半 `0xDADA0000`（`+0x100`）。写入顺序固定，`MAILBOX` 高半为
最后提交字；`--trace` 可逐条核对。无 `--load` 时不写 `VERSION`/`MAILBOX`
（纯 semihosting 调试不扰动镜像）。

## 失败语义

- 传输打开失败、未知 option、地址越界：stderr 明确报错，rc=2。
- 未定义服务号：word0=`-1`，rc=1。
- `SYS_EXIT`/`SYS_EXIT_EXTENDED`：rc = guest 退出码（低 8 位由 shell 截断）。

## 测试

```sh
python3 tdd/unit/host/check_dadao_tsi_host.py
python3 tdd/unit/host/check_vast_ddr_load.py
```

只用 `mock:` 后端，覆盖：大端请求触发服务 / 同一逻辑值小端不触发（对照）、
`SYS_WRITE0` 逐字节（非 ASCII + NUL）、`SYS_WRITE(fd=1)`、文件
OPEN/WRITE/FLEN/SEEK/READ/CLOSE 往返、`SYS_EXIT` rc=0、`SYS_EXIT_EXTENDED`
rc=3、非法服务、SRAM 外 payload、放核握手（VERSION/MAILBOX/字节一致/写序）、
裸 `--read`/`--write`（不放核、白名单拒绝、非对齐）。
`--target-endian=little` 只用于端序注入对照；`--only=<case,...>` 可选子集。

UART 后端的 termios 配置与 16-bit 半字帧格式取自 chipyard
`generators/testchipip/uart_tsi/testchip_uart_tsi.cc` 与
`generators/testchipip/src/main/resources/testchipip/csrc/testchip_tsi.cc`。
上游 `testchip_tsi_t` 依赖 fesvr `htif_t` 的 host/target ucontext 协作循环，
无法在自定义 semihosting 轮询循环里驱动，故按同一线协议重实现并保留出处；
`build.sh` 会定位并校验这三个上游源文件存在。

## 不做

- 不启用 `--enable-dual-endian`，不装载 ELF（只接受平坦镜像 + 偏移）。
- 不实现 device `0xFF` 以外的 HTIF 设备（显式报错）。
- 不接板、不烧录；`uart:` 通道已就绪（`hdl/board-genesys2/uart_bringup.sh`），
  真实板卡往返等用户在场时执行。

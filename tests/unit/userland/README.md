# userland 端到端门控（M23，`m23-integ-001`）

`make check-userland` 用**同一份** Buildroot `output/target` 与 `sd.img`，把 M23
rootfs 负载分别放到两个 user 模式引擎和两个 Vast 引擎上跑，并做 manifest 对账：

- **user 模式**（无块设备）：`qemu-dadao -L <target>` 与 gem5 SE
  `configs/dadao/se.py --interp-dir <target>`；
- **Vast 模式**（SD + `cfx_blk`）：`userland/images/rootfs/boot.py` 的 QEMU
  `-M kaiwu-vast` 与 gem5 FS 两条启动链；
- **同一产物**：`target` 的逐文件 sha256 与镜像内 `manifest.json` 的 entries
  逐项相等；QEMU Vast 内再按同一 sha 回读，证明块设备内容与 target 一致。

负载集合（`LOAD_SPECS`，一条一个例）：

| 例 | 来源 | 判据（独立于工具链） |
| --- | --- | --- |
| `coremark` | Buildroot `BR2_PACKAGE_COREMARK` | 上游已知 seedcrc/CRCs + `Correct operation validated` |
| `embench-crc32` | 锁定 embench-iot checkout | `verify_benchmark()` 自判 + 三个 board marker |
| `dadao-load-c` | `userland/buildroot/external` | FNV-1a 期望值（源码常量，Python 可独立重算） |
| `dadao-load-cxx` | `userland/buildroot/external` | 1..100 平方和 = 338350 |

## 用法

```sh
# 产物（根 = `.dadao/images`，经 paths.py 解析；不提交）
userland/images/rootfs/build.sh --kernel --busybox-src <私有 busybox 树>

# 门控（默认读 `.dadao/images` 的 sd.img/vmlinux 与构建树的 output/target）
make check-userland
python3 tests/unit/userland/check_userland.py --build-dir <dir> --work <dir>
```

退出码：0 = 全部 PASS；1 = 有 FAIL；2 = 前置缺失（产物/工具链/引擎不存在）。

## 门控层级

**按需模块门控（L2 候选），不进 L1。** 它启动内核、跑 gem5 FS，分钟级，
不满足 L1「仓库完整性 + 组件可用性」的秒级判据（`docs/Process-07`）。L2/L3
归并留给里程碑收尾时由主会话决定；本目录只保证 `make check-userland` 可独立调。

## 已知平台限制（本门控绕行，不在本任务修）

- **内核 exec-after-mount**：`switch_root` 后 PID 1 派生过子进程再 exec 新镜像会
  `PTWFAULT(ip=0)`；rootfs `/init` 用内建命令校验后单次 exec `/bin/sh`，负载由
  子进程 exec（父 shell 不 exec）。
- **gem5 FS 多次 exec / 大读**：约 2 次 applet exec 后（或 2 MiB 读）会
  `PTWFAULT`/`MISSIGP`；gem5 Vast 因此**每个负载一个并发 VM**（每次只做
  `mount` + 该负载，探针用 shell 内建），日志与覆盖情况逐条打印。coremark
  在 FS 上按成本跳过（SE 的 200 迭代已约 67 s），由其它三个引擎覆盖。
- **coremark 的 10 秒规则**：coremark 自带「至少 10 秒才是有效结果」的判定，
  时间来自 guest `clock()`；gem5 SE 的 CPU 时间是模拟时间（200 次迭代约 65 s
  模拟时间、约 67 s 墙钟），qemu-user 用 20000 次迭代（约 20 s）。两引擎都通过
  该自判；`seedcrc`、`crclist`、`crcmatrix`、`crcstate`、`crcfinal` 必须两侧
  一致且命中上游已知值。迭代数不同只影响吞吐量与 `Total ticks`，门控逐条打印。
- **gem5 SE 只收 ET_EXEC**：负载配方用 `-fPIC -no-pie` 生成动态 ET_EXEC
  （`PT_INTERP=/lib/ld-musl-dadao.so.1`），见各包 `.mk` 注释。

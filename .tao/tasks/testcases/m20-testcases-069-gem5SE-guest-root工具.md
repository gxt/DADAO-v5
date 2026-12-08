# m20-testcases-069: gem5 SE guest root 提供 DADAO /bin 工具（修 5 例 environment 失败）

**模块**：testcases
**项目里程碑**：M20
**依赖**：`m20-testcases-065`（G 类根因）
**可并行分片**：否
**预估**：2–3 h
**档位**：中改
**状态**：待开始
**执行环境**：本地

## 背景

第六轮 longrace 与 `m20-testcases-065` 均显示：同 5 个用例在 `qemu-user` 通过、在 `gem5-se-atomic`/`gem5-se-timing` 失败：

- `libc-test functional/popen`、`functional/spawn`、`functional/vfork`、`regression/execle-env`
- `llvm-ts MultiSource/Benchmarks/Prolangs-C/unix-smail`

根因：`qemu-user -L <root>` 会重写所有绝对路径，`/bin/echo`、`/bin/sh` 落到宿主 x86 二进制上被直接执行；gem5 SE 的 `loader_args()` 只登记 `("/lib", root/lib)` 重定向，`/bin/*` 落到宿主 x86 ELF ⇒ `ENOEXEC`（`unix-smail` 的 `/bin/lmail`、`/bin/smail` 在宿主也不存在，qemu 侧走「exec 失败」分支）。

## 范围

1. 组装 gem5 SE 的 guest root：放入 **DADAO 静态 busybox**（`make build-busybox` 的产物，musl 静态）的 applet 软链，至少 `bin/sh`、`bin/echo`；
2. `tools/testcases/lib/gem5_se_engine.py::loader_args()` 增加 `("/bin", <root>/bin)` 重定向；`/dev`、`/tmp` 等仍落宿主（不得改成 `("/", root)`）；
3. 两个引擎都从同一 guest root 取工具，行为对齐（qemu `-L` 已覆盖 `/bin`，不得为 gem5 单独造语义）；
4. 若 busybox `sh` 在 SE 下不可用，退化为最小的静态 DADAO `sh`（支持 `-c` 的 `echo`/`exit`）与 `echo`，但须在完成区写明取舍与实测。

## 验收

- 上述 5 例在 `gem5-se-atomic` 与 `gem5-se-timing` 均 PASS；
- 同 5 例 `qemu-user` 仍 PASS（不得由「给 gem5 开小灶」造成两侧不一致）；
- 抽 10 例未受影响的 libc-test / llvm-ts 用例两引擎回归 PASS；
- 证据脚本（运行期证据目录内的 `run.sh`）正例 PASS，且有一处注入能 FAIL（如去掉 `/bin` 重定向 ⇒ 5 例重新失败），`cp`+md5 还原后回绿；
- `make check`（L1）与 `check-knowledge-refs` PASS。

## 约束

不改 `spec/`、契约、版本号；不改用例期望值；不提交 git；日志 `<任务ID>-<purpose>.log`；主工作树 0 行；禁 `pkill -f`。

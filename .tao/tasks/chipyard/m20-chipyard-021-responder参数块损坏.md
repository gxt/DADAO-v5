# m20-chipyard-021: WumingSemi responder 在 GET_CMDLINE 后弄坏客态参数块

**模块**：chipyard
**项目里程碑**：M20
**依赖**：`m20-testcases-072`（发现与原始日志）
**可并行分片**：否
**预估**：4–8 h
**档位**：大改
**状态**：待开始
**执行环境**：本地 + 节点

## 背景（m20-testcases-072 实测，芯片 RTL 侧）

同一 tiny picolibc ELF（如 `test-stat`）：

- **qemu 全 PASS**；
- **chipyard**：`SYS_GET_CMDLINE -> 0x0` 之后，第 3 次 `SYS_OPEN` 返回 `-1`、`SYS_ERRNO -> 0x2`(ENOENT)、`SYS_REMOVE -> -1`、`SYS_WRITEC -> 0xdeadbeef`，客态报 `fopen w: f != NULL`。

结论：**responder 在 `GET_CMDLINE` 之后弄坏了客态参数块**（ENOENT/0xdeadbeef 是实测；具体因果待本任务坐实）。longrace 现以 `CASE_EXCLUDE` 声明 `chipyard test-stat`、`semihost-times`、`semihost-gettimeofday` 三例。

## 范围

1. 用最小客态程序复现：`get_cmdline` 后再 `open("/tmp/x","w")`、`remove`、`writec`，观察 responder 侧 `SYS_OPEN` 参数（path 指针、长度、flags）与内存窗口；
2. 定位是 responder 参数读取（窗口映射/越界）、还是 RTL semihosting 通道在 `GET_CMDLINE` 后状态被污染；
3. 修复并给出静态/运行时证据（波形或 trace 打印）；
4. 修好后删除 `longrace_matrix.CASE_EXCLUDE` 对应 3 条并在 chipyard 上复验 PASS。

## 验收

- 最小复现修前 FAIL、修后 PASS（同 ELF qemu 仍 PASS）；
- 3 条 picolibc 用例 chipyard 实跑 PASS；
- 组件补丁按 `docs/Process-01`；`check-patch-tree`/`--source-state chipyard`、`check-component-changelog` PASS；
- 证据脚本正例 PASS + 注入（回退修复 ⇒ 复现 ENOENT/0xdeadbeef）FAIL + `cp`+md5 还原回绿。

## 约束

不改 `spec/`、契约、版本号；不提交 git；日志 `<任务ID>-<purpose>.log`；主工作树 0 行；节点长跑 `setsid nohup` + `*_EXIT`；禁 `pkill -f`。

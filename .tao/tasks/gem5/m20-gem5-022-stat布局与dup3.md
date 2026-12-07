# m20-gem5-022: gem5 SE `struct stat` 布局过期（128 B/32-bit nlink）+ doDup3 fd 泄漏

**模块**：gem5
**项目里程碑**：M20
**依赖**：`m20-testcases-065`（triage）
**可并行分片**：否（`se_workload.cc` 同文件）
**预估**：3–5 h
**档位**：大改
**状态**：待开始
**执行环境**：本地

## 背景（`m20-testcases-065` 判定）

1. **stat 布局**：gem5 SE 用 128 B、`nlink` 32-bit 的旧 `struct stat`，内核已改 144 B/64-bit（abi 0.9.5）。探针实测：qemu `size=1181 uid=1000 nlink=1` vs gem5 `size=17592186044416 uid=0 nlink=4294967297000`；BE 错位推算三个观测值完全自洽。连带 6 例失败（stat / utime / llvm `buf_read` 用 `st_size` 被截成 0 等）。
2. **doDup3**：`se_workload.cc:1778-1801` 先 `::dup` 再多要一个宿主 fd，之后才 `closeFDEntry`；fd 表满时 `::dup` 先 EMFILE（实测 `dup(9) = -1 EMFILE`），Linux `dup2` 是原地替换、不占新 fd。

## 范围

1. 把 gem5 SE 的 `stat`/`stat64` 结构对齐到 144 B、`nlink` 64-bit（字段偏移与 `arch/dadao/include/uapi/asm/stat.h` 一致）；
2. `doDup3(oldfd, newfd, ...)`：先 `close`/替换 `newfd` 对应宿主 fd，再 `dup`（顺序对齐 Linux 语义）；
3. 覆盖其它复用同一结构体的 syscall（`fstat`/`lstat`/`statx` 若已实现，一并核）。

## 验收

- qemu vs gem5 同一探针：`size/uid/nlink` 完全一致（贴两平台输出）；
- `dup2` 到已占用 fd、fd 表满两种场景行为与 qemu 一致；
- 065 里归到 stat/dup3 的 7 例（6+1）在 gem5 上 PASS；
- 证据脚本「运行期证据目录内 `run.sh`」正例 PASS + 注入 FAIL（把结构改回 128 B ⇒ 红）。

## 约束

不改 `spec/`、契约（144 B 是既有 spec）；日志 `<任务ID>-<purpose>.log`；不提交 git。

# m20-gem5-026: gem5 SE `fsync`（syscall 82）未实现

**模块**：gem5
**项目里程碑**：M20
**依赖**：`m20-gem5-025`（同组件写者，等其合入）
**可并行分片**：否
**预估**：1.5–2 h
**档位**：中改
**状态**：待开始（实现中）
**执行环境**：本地

## 背景

`m20-testcases-068` 在新二进制下实测 `llvm-ts MultiSource/Applications/ClamAV`（atomic，482.4 s）以
`gem5 fatal: DADAO SE: syscall 82 (fsync) not implemented` 结束（`m20-testcases-068` 审阅记录 finding ①）。

qemu-user 侧同例 PASS，说明 guest 语义上 `fsync` 应成功。

## 范围

1. 在 SE 系统调用表补齐 `fsync`（82），语义与 Linux 对齐：合法 fd ⇒ 0，EBADF ⇒ `-EBADF`；`fdatasync`(75)、`sync`(81)、`syncfs`(306) 是否同缺一并核查；
2. 若宿主侧需要真正落盘（测试资产语义），按 SE 既有约定实现；不允许「静默返回 0 但 fd 非法也成功」；
3. 探针：`fsync(1)`、`fsync(打开的文件)`、`fsync(非法 fd)`、`fdatasync` 同款，qemu-user 与 gem5 SE 逐行一致。

## 验收

- 探针两侧逐行一致（含 errno）；
- `ClamAV`（atomic）PASS；抽 5 例 libc-test 文件类用例两引擎回归 PASS；
- 证据脚本正例 PASS + 注入（把 `fsync` 改回 `fatal` ⇒ 探针 FAIL）→ 还原回绿；
- `check-patch-tree --source-state gem5`、`check-component-changelog` PASS。

## 约束

组件补丁按 `docs/Process-01`（私有树）；不改 `spec/`、契约、版本号；不提交 git；主工作树 0 行；禁 `pkill -f`。

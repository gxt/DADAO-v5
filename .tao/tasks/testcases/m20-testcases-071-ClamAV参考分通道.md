# m20-testcases-071: ClamAV 参考 per-channel split 不完整（LibClamAV 警告落在 stdout）

**模块**：testcases
**项目里程碑**：M20
**依赖**：`m20-gem5-026`（合入后派；参考物变更与用它的验收必须串行）
**可并行分片**：否
**预估**：1.5–2.5 h
**档位**：中改
**状态**：待开始（实现中）
**执行环境**：本地

## 背景

`llvm-ts MultiSource/Applications/ClamAV` 在 qemu-user 与 gem5-SE **都判 BLOCKED**：真实的 6 行 `LibClamAV Warning:` 写在 **stderr**，但参考 `tests/tset/llvm-ts/refs/MultiSource_Applications_ClamAV.ref.stdout` 把它们算进 **stdout**（`ref.stderr` 为 0 字节）。

`tests/ee-user/gem5se_ref_split_user.py --check` 目前 PASS（158 例在同步），说明**分通道规则本身漏掉了这类警告的来源**（ClamAV 的 `cli_warnmsg` 走 libclamav 源码，未被 pattern 检出），不是文件没生成。

## 范围

1. 定位 `LibClamAV Warning:` 的写出路径（libclamav 的 `cli_warnmsg`/`fprintf(stderr,…)`），让 `gem5se_ref_split_user.py` 的 stderr pattern 派生覆盖它（扫描范围/宏解析两者之一）；
2. `--write` 重生成参考，**只允许 ClamAV 的 stdout/stderr 归属变化**；其它 158 例字节不得变（逐文件 hash 对比，变了必须解释）；
3. 不改变「单一上游参考 + 确定性切分」的独立 oracle 原则；不得拿 gem5/qemu 的实测输出去「对齐」参考（那是同源自比）；
4. `--check` 仍 PASS；`ref_split` 的 partition 断言（stdout+stderr 行数 == 原参考行数）仍成立。

## 验收

- `ClamAV` 在 **qemu-user 与 gem5-SE** 均 PASS（stdout/stderr 逐字节对参考）；
- 其它 158 例参考文件 hash 与改动前**逐字节相同**（除 ClamAV 两份）；
- 抽 3 例受 ClamAV 改动影响的近邻（同样是 libclamav 或同目录）实跑两引擎 PASS；
- 注入：把某条警告重新算回 stdout ⇒ ClamAV 重新 BLOCKED（证明断言可达），还原回绿；
- 证据脚本（运行期证据目录内 `run.sh`）正例 PASS + 注入 FAIL；`make check` 相关门控 rc=0。

## 约束

不改 `spec/`、契约、版本号；不改驱动判定逻辑（只改参考派生工具与参考数据）；不提交 git；日志 `<任务ID>-<purpose>.log`；主工作树 0 行；禁 `pkill -f`。

# m20-infra-021: 安装根与 L3 互斥 + 跨机工具链 md5 入 meta（ISS-m20-340）

**模块**：infra
**项目里程碑**：M20
**依赖**：`m20-infra-020`（节点零槽/成本表，已合入）、`writer_guard` 现有读写互斥
**可并行分片**：否（同改 `tools/testcases/l3_run.py` 与 `tools/infra/writer_guard.py` 的接线）
**预估**：4–8 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地 + 一台节点（ics150 即可）

## 背景

`ISS-m20-340`：共享安装根 `.dadao/cross-toolchain/bin/**` 在 **L3/长跑期间**被并行会话 `install-host` 改写，造成跨机二进制漂移；而 `l3_run` 的 meta 只记录**控制器**的 toolchain md5，节点侧二进制不记录、不校验 ⇒ 报告无法证明“同一轮 L3 的 5 台跑的是同一个 qemu/gem5”。

已实测（`m20-infra-020`）：控制器 qemu 在 16:25 / 18:27 两次被改（`34ce3010→53ee49ac→28cd90eb`），同期 7 台节点仍是 `34ce3010`。

## 范围

1. **读方互斥**：确认/补 `l3_run`（`check-full` 入口）在整轮期间持有 `writer_guard` 读护栏；若 `install-host` 在轮内发生，必须 **rc=75 拒绝启动**（已有）或**轮末哈希不一致 FAIL**（已有），并在 meta 写明。补一条自测：伪造活跃 writer 记录 ⇒ `l3_run` 启动拒绝（rc=75）。
2. **preflight 跨机 md5**：`l3_run.preflight()` 现在只检查文件存在；改为对每台 host（含 local）采集并比对：
   - `.dadao/cross-toolchain/bin/qemu-system-dadao`、`qemu-dadao`；
   - gem5.opt（若该 host 跑 gem5 成员）、chipyard 仿真器（若跑 chipyard 成员）；
   - `git rev-parse HEAD`。
   与控制器基准比对；**不一致 ⇒ fail-closed**（默认），提供 `--allow-host-drift` 显式覆盖并把覆盖写进 meta/日志。
3. **meta 落盘**：`write_meta` 增加 `toolchain.hosts`（每 host：name/transport/HEAD/各二进制 id 或 md5/是否一致）；控制器仍保留现有 `toolchain` 段。
4. **可审计**：报告/Markdown 里给一行“跨机工具链一致 / 已覆盖漂移（含 host 列表）”。
5. **不动**：不改引擎/用例/期望；不改 `install-host` 的既有 writer 登记（已覆盖）；不改 make 门控语义。

## 验收

1. **不一致注入可达 FAIL**：在 ics150 上临时把 `qemu-system-dadao` 换成另一个版本（或伪造 md5 字段），跑 `l3_run` 的 preflight ⇒ **拒绝启动**并指名 host；`cp`+md5 还原 ⇒ 通过。贴真实 rc。
2. **一致时通过**：四台 ics + 控制器的 qemu/gem5 md5 一致 ⇒ preflight 通过，meta 的 `toolchain.hosts` 逐台有值、`consistent=true`。
3. **读方互斥**：伪造一个活跃 writer 记录（或起一个 `sleep` 写者）⇒ `l3_run` 启动 rc=75；清理后恢复。
4. **自测**：`python3 tools/testcases/l3_run.py --self-test` rc=0；`make check-writer-guards` rc=0；`check-knowledge-refs`、`check_issues` rc=0。
5. 至少跑一次 **plan-only 或 1 seed** 证明 meta 真落盘（不要求全量 L3）。

## 约束

- 独立 worktree（分支 `m20-infra-021`）；不提交 git；不改 `components/**`/spec/契约。
- 节点操作只用 ics150（或 ics160），按本任务 PID/进程组清理；不 `pkill -f`。
- 私有一律 `cp`+md5 还原；证据脚本 = 运行期证据目录内固定名 `run.sh`；完成区 ≤30 行、无运行期路径。
- 新 issue 用 `ISS-m20-400`–`409`。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

（待填）

# m20-spec-012: ABI 文档落「Vast 进程初始 SP/MemRAS/ra0」

**模块**：spec
**项目里程碑**：M20
**依赖**：用户 2026-12-02 裁定（`discussing.md` N49）
**可并行分片**：否
**预估**：2–4 h
**档位**：小改（复核 ≤20 min）
**状态**：待验收
**执行环境**：本地

## 用户裁定

> 落 ABI 文档；此外，qemu-user 和 gem5-se 应该提供相应的支持。

`discussing.md` N49（2026-12-02）：Vast 用户 VA 顶 `TASK_SIZE`；顶端 64 KiB `[TASK_SIZE-0x10000, TASK_SIZE)` 给 MemRAS；`ra0`：`RACNT=0`、`MRPTR=TASK_SIZE-8`、`[63:54]=0`，`TASK_SIZE-8` 槽写 0（无效条目）；初始栈数据放在 MemRAS 之下，`SP` 指向 argc；**不复制**初始向量；Tiny 默认不设（仅 RAS 专项例外）。

## 落点

- `spec/DADAO-21-ABI-应用程序二进制接口.md`：新增 `§3.5 进程初始上下文（Kaiwu-Vast Linux）`；0.9.4-rc 变更记录加一条；**版本不升**（内容补充，用户未批准升号）。
- `.tao/contracts/contract-abi.md`：新增 `§2.4 进程初始上下文（Kaiwu-Vast Linux）`，事实与 §3.5 对齐。
- `spec/.manifests.toml`：DADAO-21 sha256 重算。
- **不**改 `spec/Kaiwu`/`DADAO-12`/`SimRISC-00`；Tiny 口径不变。

## 验收

- `check-spec-numbering`、`check-spec-drift`、`check-spec-changelog`、`check-manifests-guard`、`check-contract-spec-facts` 全 rc=0；
- `§3.5`/`§2.4` 的数字（`TASK_SIZE`、64 KiB、`TASK_SIZE-8`、`RACNT=0`、无效条目）逐字一致；
- 不改其它 spec/契约；版本保持 0.9.4-rc/0.9.2；
- 证据：门控输出；复核由独立 reviewer 做。

## 约束

不提交 git（由主会话/architect 收尾）；只改上述 3 文件；完成区 ≤30 行。

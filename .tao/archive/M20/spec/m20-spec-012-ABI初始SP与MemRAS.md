# m20-spec-012: ABI 文档落「Vast 进程初始 SP/MemRAS/ra0」

**模块**：spec
**项目里程碑**：M20
**依赖**：用户 2026-12-02 裁定（`discussing.md` N49）
**可并行分片**：否
**预估**：2–4 h
**档位**：小改（复核 ≤20 min）
**状态**：已验证
**执行环境**：本地

## 用户裁定

> 落 ABI 文档；此外，qemu-user 和 gem5-se 应该提供相应的支持。

`discussing.md` N49（2026-12-02）：Vast 用户 VA 顶 `TASK_SIZE`；顶端 64 KiB `[TASK_SIZE-0x10000, TASK_SIZE)` 给 MemRAS；`ra0`：`RACNT=0`、`MRPTR=TASK_SIZE-8`、`[63:54]=0`，`TASK_SIZE-8` 槽写 0（无效条目）；初始栈数据放在 MemRAS 之下，`SP` 指向 argc；**不复制**初始向量；Tiny 默认不设（仅 RAS 专项例外）。

## 落点

- `spec/DADAO-21-ABI-应用程序二进制接口.md`：新增 `§3.5 进程初始上下文（Kaiwu-Vast Linux）`；变更段并入 **0.9.4（2026-12-02）**（用户 2026-12-03 批准发布 0.9.4）。
- `.tao/contracts/contract-abi.md`：新增 `§2.4 进程初始上下文（Kaiwu-Vast Linux）`，事实与 §3.5 对齐。
- `spec/.manifests.toml`：DADAO-21 sha256 重算。
- **不**改 `spec/Kaiwu`/`DADAO-12`/`SimRISC-00`；Tiny 口径不变。

## 验收

- `check-spec-numbering`、`check-spec-drift`、`check-spec-changelog`、`check-manifests-guard`、`check-contract-spec-facts` 全 rc=0；
- `§3.5`/`§2.4` 的数字（`TASK_SIZE`、64 KiB、`TASK_SIZE-8`、`RACNT=0`、无效条目）逐字一致；
- 不改其它 spec/契约；AEE/ABI 发布 0.9.4，contract-abi/contract-syscall 同步 0.9.4；
- 证据：门控输出；复核由独立 reviewer 做。

## 约束

不提交 git（由主会话/architect 收尾）；只改上述 3 文件；完成区 ≤30 行。

## 审阅记录

### 第 1 轮 reviewer 验收（2026-12-03，独立重跑）

- **门控 7 项全 rc=0**（仓库根 `make <target>`，各贴尾行）：`check-spec-numbering` files=22 total=330 PASS；`check-spec-drift` 12 合约 0 错；`check-spec-changelog` segments=64 rc_segments=6 PASS；`check-manifests-guard` 文件 90 / sha256 36 PASS；`check-contract-spec-facts` A 类 9 组 58 项失败 0；`check-knowledge-refs` 悬空 0 / 具体 `.work/**` 引用 0；`check-dirs` PASS。
- **内容核**：DADAO-21 §3.5 含 `sp_top`（含栈随机化、ASLR 关 = `TASK_SIZE`）、`[sp_top-0x10000, sp_top)`、`MRPTR=sp_top-8`/`RACNT=0`/`[63:54]=0`、`sp_top-8` 槽 0、栈数据在 MemRAS 之下且 `SP`=argc、不复制向量、Tiny 默认不设（RAS 专项例外）、qemu-user/gem5-se 同布局；contract-abi §2.4 逐条同数（0x10000 ↔ 64 KiB 同值）；DDLN H005 §4.1 + README H005 行同步；discussing 已删已关闭的 ABI N49（现存 N49=Genesys2 另一条）。
- **版本**：DADAO-11/21 册头与变更段均 0.9.4（2026-12-02）；contract-abi / contract-syscall 0.9.4；README AEE/ABI 已发布 0.9.4、在研 `—`；全集无 0.9.5。
- **反例注入（`cp` 备份 + md5，未用 checkout/restore/stash）**：① §3.5 `sp_top - 8`→`sp_top` ⇒ `check-manifests-guard` rc=2（sha256 不符，期望/实际不同）；② contract-abi §2.4 `sp_top-8`→`sp_top` ⇒ 7 门控仍全绿（§2.4 无内容门控覆盖）⇒ 由文本核对判红（§3.5 `sp_top-8` vs §2.4 `sp_top`）。还原后 md5 与注入前逐字节相等、全门控回绿。
- **范围**：spec/契约仅 DADAO-11、DADAO-21、contract-abi、contract-syscall（仅版本行）、`.manifests.toml`；无具体 `.work/**` 引用；本轮未提交 git。
- **finding（非阻断）**：a) §2.4↔§3.5 数字一致性无自动门控，建议纳入 `check-contract-spec-facts`；b) 本任务书「落点/验收」仍写「版本不升 / 0.9.4-rc」，与已发布 0.9.4 不符（文档级，收尾改）；c) 注入窗口与主会话并发 `make check` 相撞，曾把注入态 sha 短暂写入 manifest，已由后续两次 manifest 提交自纠，终态磁盘==HEAD==manifest。
- **判决：Accepted**。

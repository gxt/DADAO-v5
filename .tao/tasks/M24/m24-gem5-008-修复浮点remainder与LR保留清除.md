# m24-gem5-008: 修复浮点 remainder 与 LR 保留清除

**模块**：gem5
**项目里程碑**：M24
**依赖**：无
**可并行分片**：否（同一 gem5 组件补丁集单写者）
**预估**：2–4 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地

## 背景

审查基线 `ea800173b` 清单 #4、#5（均实测，高），位于 `sim/gem5/patches/src/arch/dadao/`：

1. **#4 高：`ftrem` / `forem` 在 `|y|/2 < |x| < |y|` 时结果错误**。位置 `exec/fp_soft.cc.patch:692-695`。实测：`rem(0.75,1)` 得 0.75，应为 -0.25；`rem(3,4)` 得 3，应为 -1；`rem(5.5,2)` 应为 -0.5；QEMU 正确。语义依据 `sdd/spec/SimRISC-07-浮点运算.md`（IEEE remainder；`forem`/`ftrem`）。修复：`cmp < 0` 时再比较 `2|x|` 与 `|y|`：不大于时返回 x；大于时返回 `−sign(x)·(|y|−|x|)`（等价 IEEE 最近偶数商余数；注意符号、零、NaN/Inf/异常路径与现有实现对法）。补该区间的可行向量或回归用例。
2. **#5 高：普通 store 不清除其它 hart 的 LR 保留**。位置 `inst.cc.patch:290,710,1280`。依据 `sdd/spec/SimRISC-12` 的保留机制；`sim/gem5/README.md` 也声明任何 hart 的 store 都会清除。实测：A 执行 `lr`，B 普通写入同一地址，A 的 `sc` 仍成功并覆盖 B 的值；QEMU 正确。修复：普通 store 的两条提交路径也调用 `invalidatePeerReservations()`（核对所有 committed store 路径，含原子/字节/窄宽写，避免漏路径）。

复现程序由主会话派单说明给出位置（审查清单第 1 节：`run_user.sh` 中 `rem`（`remx.ll` 直接调 `llvm.dadao.remainder` 内在）与 `lrsc`；用户程序在 QEMU 对照正确、gem5 SE 复现 BUG）。

## 目标 / 范围

1. 用 `sdd/flow/private_source.sh gem5 m24-gem5-008` 建私有源树，实现上述两处修复；用 `sdd/flow/make_patch.py` 重导出受影响补丁（禁手改；`series` 不变，核对受影响补丁路径/行号）。更新 `sim/gem5/changelog.md`（只写事实）。
2. 私有构建：用 `python3 sim/tools/gem5/build_gem5.py --source <私有源树> --build <私有构建树> --jobs 32` 构建 `gem5.opt`（不改共享 `.work/source/gem5`）；用私有 `gem5.opt` + 私有 `configs/dadao/se.py` 运行 `rem` 与 `lrsc` 的 O0/O2 复现程序，全部 OK；QEMU 对照同用例不变。
3. 向量/回归：在现有浮点/lrsc 测试体系中补充或确认覆盖 `|y|/2 < |x| < |y|` 与跨 hart 普通 store 清保留（优先落 `sim/tests/unit/gem5` 或 `tdd/inst`/已有 probe 中合适位置；若需新增文件须同批登记对应 `.manifests.toml`；若现有框架暂不便，至少在证据脚本中保留可失败断言并说明）。
4. 可达 FAIL 注入（独立 phase 目录；`cp`+md5 还原；禁 `git checkout/restore/stash`）：分别撤掉 #4、#5 修复，重建私有 gem5 后对应复现程序红；还原后回绿。
5. 组件门控：`check-patch-tree`（私有源根）0 problem、`check-component-changelog`、`check-index-blobs`、`check-gem5-decode`/`check_b6`/`check-module` 中可执行项；不写共享源/构建树。

## 验收标准

1. 复现程序 O0/O2 在私有 gem5 下全绿：`rem(0.75,1)*100=-25`、`rem(3,4)*100=-100`、`rem(5.5,2)*100=-50`；`lrsc` 输出 `sc` 非零失败、`w=2`（B 写入保留）并 `OK`；QEMU 对照一致。
2. 补丁由私有树 `make_patch` 导出，`series`/补丁双向一致、`check-patch-tree`（私有源根）0 problem；私有 gem5 构建成功并可运行。
3. 注入 #4/#5 两路红→还原→重建回绿证据完整，md5 对账一致；无共享源树/构建树写入。
4. 门控 rc=0：`check-knowledge-refs`、`check-dirs`、`check-manifests-guard`、`check_task_number_refs.py --check`、`check_milestone_residue.py --check`、`make check`（既有基线红逐行归因）。证据脚本落运行期证据目录内的 `run.sh`：默认+注入 rc=0、主工作树拒绝 rc=2、变更集 = 未提交 ∪ `$BASE..HEAD` 仅含声明文件。
5. 完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮 engineer 自审写入任务书。

## 约束

- 只改 `sim/gem5/patches/src/arch/dadao/exec/fp_soft.cc.patch`、`sim/gem5/patches/src/arch/dadao/inst.cc.patch`（及必要的同组件补丁/changelog/测试/本任务书）；不改 spec/contracts/QEMU/LLVM/内核/RTL/userland；不升版本号。
- 不写共享源树/构建树；不 commit/push；临时目录按 `AGENTS.md` §8；注释遵循 `AGENTS.md` §9。

## 完成区

（待填写）

## 审阅记录

（待填写）

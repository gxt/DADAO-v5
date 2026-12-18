# m24-toolchain-001: 修复 musl prctl 参数寄存器组

**模块**：toolchain
**项目里程碑**：M24
**依赖**：无
**可并行分片**：否（musl 补丁集单组件单写者）
**预估**：30–60 min
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地

## 背景

审查基线 `ea800173b` 清单 #3（实测，高）：`toolchain/musl/series` 缺少 `src/linux/prctl.c` 的补丁。复现程序 `prctl`（O0/O2，QEMU user）：`PR_SET_NAME` / `PR_GET_NAME` 都返回 `Bad address`（errno=EFAULT），期望 `prctl set=0(Success) get=0(Success) name=hello OK`。原因：上游 `prctl` 用 `unsigned long` 读取所有可变参数，而 DADAO syscall ABI（`contract-syscall` / musl `arch/dadao/syscall_arch.h`）按类型把指针实参放 RB 组、整数放 RD 组；需按 `op` 区分指针和整数参数，做法参照现有 `toolchain/musl/patches/src/fcntl/fcntl.c.patch`。`prctl` 只在 QEMU 上测（gem5 SE 未实现该系统调用）。

## 目标 / 范围

1. 用 `sdd/flow/private_source.sh musl m24-toolchain-001` 建私有源树；核对上游 `src/linux/prctl.c` 全部 `op` 分支与参数类型（`PR_SET_NAME`/`PR_GET_NAME` 指针参数，以及其它取指针/整数的 prctl 选项），新增 `toolchain/musl/patches/src/linux/prctl.c.patch` 并在 `toolchain/musl/series` 按字典序登记；用 `sdd/flow/make_patch.py` 从私有树导出（禁手改 `.patch`）。更新 `toolchain/musl/changelog.md`（只写事实）。
2. 在私有源树内构建 musl（`./configure --target=dadao-unknown-elf --disable-shared CFLAGS=-ffp-contract=off` + `make`，使用共享安装根 clang 只读；不写共享源树），用私有 `libc.a`/`crt1.o` 编译链接 `prctl` 复现程序（O0/O2），QEMU user 运行验证 `PR_SET_NAME`/`PR_GET_NAME` 均成功、name 为 `hello`；同时核对整数类 `prctl` 参数（如 `PR_SET_DUMPABLE`/`PR_GET_DUMPABLE` 等现有可用选项）不被误改。
3. 检查是否还有同文件/同族问题：只修用户清单指出的 `prctl`（不扩改其它 musl 文件），但在完成区记录发现。
4. 可达 FAIL 注入：撤掉补丁或将指针分支改回 `unsigned long` 读取，重建私有 musl 后复现程序重新出现 `Bad address`；`cp`+md5 还原后回绿（独立 phase 目录，禁 `git checkout/restore/stash`）。
5. 门控与补丁校验：私有源树 `check-patch-tree --source <私有源根>` / `DADAO_SOURCE_ROOT=<私有源根> check-patch-tree.py` 0 problem；`series` 与补丁文件双向一致；导出的补丁可由 base 重建私有树（E1 干净、base+1）。

## 验收标准

1. 复现程序 O0/O2 QEMU 全绿：`prctl set=0(Success) get=0(Success) name=hello OK`；修复前 `Bad address` 对照留档；整数类 prctl 对照通过。
2. 新补丁由 `make_patch` 导出、非手改，`series` 正确、`check-patch-tree`（私有源根）0 problem；`check-component-changelog`/`check-index-blobs` rc=0。
3. 注入红→还原→回绿证据完整、md5 对账；无共享源树写入。
4. 门控 rc=0：`check-knowledge-refs`、`check-dirs`、`check-manifests-guard`、`check_task_number_refs.py --check`、`check_milestone_residue.py --check`、`make check`（既有基线红逐行归因）。证据脚本落运行期证据目录内的 `run.sh`：默认+注入 rc=0、主工作树拒绝 rc=2、变更集 = 未提交 ∪ `$BASE..HEAD` 仅含声明文件。
5. 完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮 engineer 自审写入任务书。

## 约束

- 只改 `toolchain/musl/patches/src/linux/prctl.c.patch`（新）、`toolchain/musl/series`、`toolchain/musl/changelog.md`、必要的测试/本任务书；不改 spec/contracts/LLVM/QEMU/gem5/RTL/内核/userland；不升版本号。
- 私有树 `private_source.sh musl m24-toolchain-001`；不写共享源树/构建树；不 commit/push；临时目录按 `AGENTS.md` §8；注释遵循 `AGENTS.md` §9。

## 完成区

（待填写）

## 审阅记录

（待填写）

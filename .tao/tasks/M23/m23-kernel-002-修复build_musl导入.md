# m23-kernel-002: 修复 `build_musl` 导入失效（两处）

**模块**：kernel
**项目里程碑**：M23
**依赖**：无
**可并行分片**：否
**预估**：30–60 min
**档位**：小改（复核 ≤20 min）
**状态**：待开始

## 背景

`build_musl.py` 随 `m23-toolchain-001` 迁到 `toolchain/tools/infra/`，但两个 kernel 侧消费者仍按旧位置导入，脚本在入口即 `ImportError`：

- `kernel/tools/linux/make_ldso_image.py:84`：`from tools.infra import build_musl as musl_elf`；
- `kernel/tests/unit/linux/m18_pthread_probe.py:60`：同一行。

实测（本任务立项时）：`python3 kernel/tools/linux/make_ldso_image.py --help` ⇒ `ImportError: cannot import name 'build_musl' from 'tools.infra'`、rc=1。该缺陷在迁移后即存在，非新引入代码逻辑问题。

## 目标

1. 两处改为导入新位置（按仓库既有的 `sys.path` 约定，例如把 `toolchain/tools/infra` 加入 `sys.path` 后 `import build_musl as musl_elf`，或使用包形式 `from toolchain.tools.infra import build_musl`；选与同目录脚本一致的写法）。
2. 同时核对两文件内其它 `tools.infra.*` 导入是否仍存在于 `tools/infra/`（`paths`/`writer_guard`/`manifest_data`/`heartbeat` 仍在，属正常，不改）。
3. 不改镜像内容、断言、测试判据。

## 验收标准（逐条贴真实 rc/输出）

1. `python3 kernel/tools/linux/make_ldso_image.py --help` rc=0；`python3 kernel/tests/unit/linux/m18_pthread_probe.py --help`（若无 `--help` 则 `python3 -c "import ..."` 等最小导入验证）rc=0。
2. 两文件对 `build_musl` 的导入指向 `toolchain/tools/infra/`；无 `from tools.infra import build_musl` 残留。
3. `check-patch-tree`/`check-dirs`/`check-knowledge-refs`/`check-comment-refs`/`check-task-number-refs` rc=0；`make check` rc=0。
4. 注入：把导入改回旧路径 ⇒ 上述命令 rc≠0；`cp`+md5 还原后回绿。
5. 完成区 ≤30 行、不写运行期路径。

## 约束

- 只改上述两个文件的导入（及必要的 `sys.path` 行）；不改 `build_musl.py` 本身、不改镜像构建逻辑。
- 不 commit、不 push；临时目录 `/tmp/opencode/m23-kernel-002/`。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

#### 第 1 轮 engineer 自审
（待填）

#### 第 1 轮 reviewer 验收
（待填）

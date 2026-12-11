"""随机差分的「腿」实现（`m21-testcases-010` 起）。

一条腿 = 「同一份随机镜像 → 逐指令 trace」：
`idl.py`（IDL 执行器，语义 golden）、后续 `qemu.py` / gem5 / RTL。
共用的 trace 形状校验与按 `seq` 对齐的比较口径在 `idl.py`（本里程碑内先放这里，
`m21-testcases-011` 的驱动直接复用）。
"""

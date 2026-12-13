#!/usr/bin/env python3
"""薄 wrapper：真实实现在 `tests/ee-user/`（迁入）。

旧命令行 `python3 tools/testcases/run_libc_test_user_suite.py ...` 仍等价可用
（本文件只转发，退出码一致）。迁移去向见 `sdd/process/Process-09`；删除旧入口见

"""

import os
import runpy
import sys

_IMPL = os.path.normpath(os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "..", "..", "tests", "ee-user", "run_libc_test_user.py"))

sys.path.insert(0, os.path.dirname(_IMPL))
runpy.run_path(_IMPL, run_name="__main__")

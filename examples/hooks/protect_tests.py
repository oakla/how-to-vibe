#!/usr/bin/env python3
"""pre_tool_use hook: refuse edits to test files.

Agents under pressure to "make the tests pass" sometimes edit the tests instead of the
code. This hook makes that impossible while it is switched on. It receives the event as
JSON on stdin; exit code 2 blocks the call and stderr tells the model why.
"""

import json
import sys

event = json.load(sys.stdin)
path = str(event.get("tool_input", {}).get("path", "")).replace("\\", "/")
name = path.rsplit("/", 1)[-1]
if path.startswith("tests/") or "/tests/" in path or name.startswith("test_") or name.endswith("_test.py"):
    print(f"{path} is a test file, and test files are protected by a hook. Change the code under "
          "test instead. If you believe the test itself is wrong, stop and explain why to the user.",
          file=sys.stderr)
    sys.exit(2)
sys.exit(0)

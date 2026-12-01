#!/usr/bin/env python3
"""post_tool_use hook: run the tests after every change to a Python file.

If they fail, exit code 2 sends the summary back to the model as feedback, so it finds
out straight away instead of declaring victory later.
"""

import json
import subprocess
import sys

event = json.load(sys.stdin)
path = str(event.get("tool_input", {}).get("path", ""))
if not path.endswith(".py"):
    sys.exit(0)
result = subprocess.run([sys.executable, "-m", "pytest", "-q", "-x", "--no-header"],
                        capture_output=True, text=True, timeout=300)
if result.returncode in (0, 5):  # 5 means "no tests found": nothing to report
    sys.exit(0)
print("The tests fail after this change:\n" + (result.stdout + result.stderr)[-1500:], file=sys.stderr)
sys.exit(2)

#!/usr/bin/env python3
"""stop hook: do not let the agent finish while the tests fail.

Exit code 2 sends the agent back to work with the failure summary. The harness only
allows a few such rounds, so a hopeless case still ends.
"""

import subprocess
import sys

result = subprocess.run([sys.executable, "-m", "pytest", "-q", "--no-header"],
                        capture_output=True, text=True, timeout=300)
if result.returncode == 0:
    sys.exit(0)
if result.returncode == 5:  # pytest found no tests: deleting the tests must not count as passing
    print("You are not done: pytest found no tests at all. Were test files deleted or renamed?",
          file=sys.stderr)
    sys.exit(2)
print("You are not done: the tests still fail.\n" + (result.stdout + result.stderr)[-1500:],
      file=sys.stderr)
sys.exit(2)

"""mini_agent: a small coding agent you build yourself, one step at a time.

Start with docs/00-start-here.md. Each step of the course fills in some of the
functions in this package; `python course.py` shows how far you have got.
"""

import sys

if sys.version_info < (3, 10):
    raise SystemExit(f"mini_agent needs Python 3.10 or newer, but this is Python "
                     f"{sys.version_info.major}.{sys.version_info.minor} ({sys.executable}). "
                     "See docs/00-start-here.md for how to install a newer Python.")

__version__ = "0.1.0"

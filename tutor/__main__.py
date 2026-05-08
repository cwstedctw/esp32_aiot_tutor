"""Entry point for `python -m tutor`."""

from __future__ import annotations

import sys

# Force UTF-8 on stdout/stderr so log files render Chinese correctly
# regardless of the user's Windows codepage.
try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass

from .app import main

if __name__ == "__main__":
    raise SystemExit(main(sys.argv))

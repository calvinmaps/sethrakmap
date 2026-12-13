"""Shim for aider.dump (a debug-print helper). Not upstream code."""

import sys


def dump(*vals):
    print(*vals, file=sys.stderr)

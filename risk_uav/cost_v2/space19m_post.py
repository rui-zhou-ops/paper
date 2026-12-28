"""Supplementary comparison only. Same timing and sealing protocol."""

from space19m_dev import main, threadpool_limits, Path, sys
from space19m_filter import trial

if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    with threadpool_limits(limits=1):
        main(*map(Path, sys.argv[1:]), methods=("B1", "B3", "B4"), evaluate=trial)

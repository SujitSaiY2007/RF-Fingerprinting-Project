"""Process memory readings that work on Windows, Linux and macOS."""

from __future__ import annotations

import sys

import psutil

MIB = 1024.0 * 1024.0


def get_process_memory() -> dict[str, float]:
    """Return current and peak resident memory in MiB."""
    info = psutil.Process().memory_info()
    if hasattr(info, "peak_wset"):  # Windows
        peak = float(info.peak_wset)
    else:
        import resource

        peak = float(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        if sys.platform != "darwin":  # Linux reports KiB, macOS reports bytes
            peak *= 1024.0
    return {
        "rss_mib": info.rss / MIB,
        "peak_rss_mib": max(peak, info.rss) / MIB,
        "private_mib": getattr(info, "private", info.rss) / MIB,
    }

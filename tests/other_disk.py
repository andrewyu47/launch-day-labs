"""Run a lab script as if its disk reported another size for every folder.

    python tests/other_disk.py <bytes> <script> [arguments]

Lab 03's memory handler (anthropic.tools.BetaLocalFilesystemMemoryTool) answers a view of a
folder with a listing: one line for each entry, with its size on disk in the first column.
Your code sends that listing to the API in a tool result. A file's size is the length of its
text. A folder's size depends on the file system. The recordings were made on a Mac whose disk
reported 64 and 96 bytes for lab 03's small folders, and a Linux disk commonly reports 4096.

This file makes os.stat() and os.lstat() report <bytes> for every folder, then runs <script>
the way `python <script>` does. When the script ends, it prints one line on stderr that names
the folder sizes in the requests the script sent, so a test can tell that the other sizes
reached the requests.

It emulates one difference between disks. It is not a run on another operating system.
"""

from __future__ import annotations

import os
import re
import runpy
import stat
import sys
from pathlib import Path

# A listing line for a folder: its size and a tab, then /memories or a path that ends with a slash.
FOLDER_LINE = re.compile(r"(?m)^(\S+)\t/memories(?:/.*/)?$")


def report_folders_as(size: int) -> None:
    """Make os.stat() and os.lstat() report `size` bytes for every folder. A file keeps its real size."""

    def resized(real):
        def stat_with_folder_size(*args, **kwargs):
            result = real(*args, **kwargs)
            if not stat.S_ISDIR(result.st_mode):
                return result
            kind, (values, named) = result.__reduce__()[:2]
            return kind(values[:6] + (size,) + values[7:], named)  # the seventh value is st_size

        return stat_with_folder_size

    os.stat, os.lstat = resized(os.stat), resized(os.lstat)


def folder_sizes_sent() -> list[str]:
    """The size column of every folder line in the memory listings this process sent to the API."""
    replay = sys.modules.get("labkit.replay")
    sizes: list[str] = []
    for request in replay.captured_requests() if replay else []:
        body = request.get("body")
        for message in body.get("messages", []) if isinstance(body, dict) else []:
            content = message.get("content") if isinstance(message, dict) else None
            for block in content if isinstance(content, list) else []:
                if isinstance(block, dict) and block.get("type") == "tool_result" and isinstance(block.get("content"), str):
                    sizes += FOLDER_LINE.findall(block["content"])
    return sizes


def main(argv: list[str]) -> None:
    size, script, *arguments = argv
    report_folders_as(int(size))
    sys.argv = [script, *arguments]
    sys.path[0] = str(Path(script).resolve().parent)  # what `python <script>` puts first
    try:
        runpy.run_path(script, run_name="__main__")
    finally:
        sizes = folder_sizes_sent()
        counted = ", ".join(f"{text} ({sizes.count(text)} lines)" for text in sorted(set(sizes))) or "none"
        print(f"[other disk] folder sizes in this run's requests: {counted}", file=sys.stderr)


if __name__ == "__main__":
    main(sys.argv[1:])

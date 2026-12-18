"""Linux qualification-only direct-child receipts; no process discovery/control."""

from __future__ import annotations

import os
from pathlib import Path


def owned_children(proc_root=Path("/proc")):
    """Read only this qualification process's own task/children records first."""
    result = set()
    tasks = list((proc_root / "self/task").iterdir())
    if len(tasks) > 1024:
        raise ValueError("qualification task count exceeds1024")
    for task in tasks:
        if not task.name.isdecimal():
            continue
        try:
            data = (task / "children").read_text()
        except FileNotFoundError:
            continue  # An own thread may finish during the bounded snapshot.
        if len(data) > 16384:
            raise ValueError("own children record exceeds its byte bound")
        for item in data.split():
            if not item.isdecimal() or int(item) <= 0:
                raise ValueError("own children record is invalid")
            result.add(int(item))
    if len(result) > 1024:
        raise ValueError("qualification own child count exceeds1024")
    return result


def _readlink(path):
    return path.readlink()


def _own(pid, proc_root):
    if pid not in owned_children(proc_root):
        raise RuntimeError("target is no longer a direct child; no metadata lookup allowed")


def observe_new_child(before, executable, cwd, receipt, persist, proc_root=Path("/proc")):
    after = owned_children(proc_root)
    receipt.update(
        own_children_before=sorted(before), own_children_after=sorted(after), new_children=sorted(after - before)
    )
    persist()
    if len(after - before) != 1:
        raise RuntimeError("one newly owned native child is required")
    pid = next(iter(after - before))
    _own(pid, proc_root)
    raw = (proc_root / str(pid) / "stat").read_text()
    if len(raw) > 16384:
        raise ValueError("owned child stat exceeds its byte bound")
    fields = raw.rsplit(")", 1)[-1].split()
    if len(fields) < 20:
        raise ValueError("owned child stat is incomplete")
    parent, birth = int(fields[1]), int(fields[19])
    receipt.update(pid=pid, parent_pid=parent, qualification_pid=os.getpid(), birth_ticks=birth, stat_snapshot=raw)
    persist()
    if parent != os.getpid() or birth <= 0:
        raise RuntimeError("child parent/birth differs from this qualification owner")
    _own(pid, proc_root)
    actual_executable = _readlink(proc_root / str(pid) / "exe")
    receipt["executable"] = str(actual_executable)
    persist()
    _own(pid, proc_root)
    actual_cwd = _readlink(proc_root / str(pid) / "cwd")
    receipt["cwd"] = str(actual_cwd)
    persist()
    if actual_executable != Path(executable).resolve(strict=True) or actual_cwd != Path(cwd).resolve(strict=True):
        raise RuntimeError("owned child executable/cwd differs from the exact private native launch")
    receipt["identity_verified"] = True
    persist()

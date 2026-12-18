from pathlib import Path

import pytest

from scripts import wordcraft_owned_child as module


@pytest.fixture
def owned(tmp_path, monkeypatch):
    proc = tmp_path / "proc"
    children = proc / "self/task/100/children"
    children.parent.mkdir(parents=True)
    children.write_text("42")
    child = proc / "42"
    child.mkdir()
    fields = ["S", "100"] + ["0"] * 17 + ["123456"] + ["0"] * 5
    (child / "stat").write_text("42 (owned-child) " + " ".join(fields))
    executable = tmp_path / "wordcraft-cli"
    executable.write_text("fixture, never executed")
    cwd = tmp_path / "own-library"
    cwd.mkdir()
    monkeypatch.setattr(module.os, "getpid", lambda: 100)
    monkeypatch.setattr(module, "_readlink", lambda p: executable if p.name == "exe" else cwd)
    return proc, children, executable, cwd


def test_exact_child_identity_is_persisted_before_assertions(owned):
    proc, _children, executable, cwd = owned
    receipt, snapshots = {}, []
    module.observe_new_child(set(), executable, cwd, receipt, lambda: snapshots.append(dict(receipt)), proc)
    assert receipt["identity_verified"] and receipt["pid"] == 42 and receipt["birth_ticks"] == 123456
    assert snapshots[0]["new_children"] == [42] and "identity_verified" not in snapshots[0]


def test_no_metadata_read_for_non_owned_pid(owned, monkeypatch):
    proc, children, executable, cwd = owned
    children.write_text("")
    original = Path.read_text

    def read(path, *args, **kwargs):
        assert path.name != "stat", "must prove direct ownership before any target metadata"
        return original(path, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", read)
    with pytest.raises(RuntimeError, match="one newly"):
        module.observe_new_child(set(), executable, cwd, {}, lambda: None, proc)


def test_parent_mismatch_preserves_raw_stat_without_link_reads(owned, monkeypatch):
    proc, _children, executable, cwd = owned
    monkeypatch.setattr(module.os, "getpid", lambda: 101)
    monkeypatch.setattr(module, "_readlink", lambda _: pytest.fail("mismatched owner cannot read links"))
    receipt = {}
    with pytest.raises(RuntimeError, match="parent/birth"):
        module.observe_new_child(set(), executable, cwd, receipt, lambda: None, proc)
    assert receipt["parent_pid"] == 100 and receipt["stat_snapshot"]


def test_executable_mismatch_rejected_after_evidence(owned, monkeypatch):
    proc, _children, executable, cwd = owned
    monkeypatch.setattr(module, "_readlink", lambda p: Path("/wrong-cli") if p.name == "exe" else cwd)
    receipt = {}
    with pytest.raises(RuntimeError, match="executable/cwd"):
        module.observe_new_child(set(), executable, cwd, receipt, lambda: None, proc)
    assert Path(receipt["executable"]) == Path("/wrong-cli") and "identity_verified" not in receipt


def test_multiple_new_children_do_not_choose_one(owned):
    proc, children, executable, cwd = owned
    children.write_text("42 43")
    receipt = {}
    with pytest.raises(RuntimeError, match="one newly"):
        module.observe_new_child(set(), executable, cwd, receipt, lambda: None, proc)
    assert receipt["new_children"] == [42, 43] and "pid" not in receipt

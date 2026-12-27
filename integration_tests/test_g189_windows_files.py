"""G189 - two things Windows does with a file that Linux does not, each imitated here and driven as it is on Windows.

A descriptor from os.open without O_BINARY is a TEXT one there: os.write turns each 0x0A into 0x0D 0x0A, and os.read the other
way. os.stat(path) gives the time a file was made as st_ctime there, and os.fstat the time it was changed."""
import ast
import json
import os
import pathlib
import sys
import time

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [p for p in (str(ROOT), str(ROOT / "integration_tests")) if p not in sys.path]
BINARY = 1 << 30                       # no flag of Linux's: taken off before the real os.open sees it


@pytest.fixture
def text_descriptors(monkeypatch):
    if os.name == "nt":                # there it is so already
        return
    text, real_open, real_write, real_close = set(), os.open, os.write, os.close

    def opened(path, flags, *a, **k):
        fd = real_open(path, flags & ~BINARY, *a, **k)
        (text.discard if flags & BINARY else text.add)(fd)
        return fd

    def written(fd, data):
        if fd not in text:
            return real_write(fd, data)
        real_write(fd, bytes(data).replace(b"\n", b"\r\n"))
        return len(data)               # as Windows counts them: what was asked for

    def closed(fd):
        text.discard(fd)
        real_close(fd)
    monkeypatch.setattr(os, "O_BINARY", BINARY, raising=False)
    monkeypatch.setattr(os, "open", opened)
    monkeypatch.setattr(os, "write", written)
    monkeypatch.setattr(os, "close", closed)


def test_g189_a_launchers_key_that_holds_0x0a_is_kept_whole_and_one_windows_wrote_as_text_is_still_read(
        tmp_path, monkeypatch, text_descriptors):
    from cryptography.hazmat.primitives.asymmetric import ed25519

    from scripts import audit_auditors as aa
    secret = bytes([10, 13, 10, 13]) + bytes(range(28))                   # 0x0A alone, after 0x0D, and 0x0D at an end
    key = ed25519.Ed25519PrivateKey.from_private_bytes(secret)
    public = key.public_key().public_bytes_raw().hex()

    class Made:
        generate = staticmethod(lambda: key)
        from_private_bytes = staticmethod(ed25519.Ed25519PrivateKey.from_private_bytes)
    with monkeypatch.context() as m:
        m.setattr(ed25519, "Ed25519PrivateKey", Made)
        assert aa.make_key(tmp_path) == public
    p = aa.key_path(tmp_path)
    assert p.read_bytes() == secret
    old = secret.replace(b"\n", b"\r\n")
    p.write_bytes(old)                                                    # as it lies on a Windows disk from before
    assert len(old) > 32 and aa.make_key(tmp_path) == public and p.read_bytes() == old
    for wrong in (old + b"x", old[:-1], secret + b"\n", b""):             # nothing else is taken for a key
        with pytest.raises(ValueError):
            aa._private(wrong)


def test_g189_a_ledgers_line_is_on_the_disk_as_it_was_given_and_a_file_of_both_kinds_of_line_is_read(
        tmp_path, monkeypatch, text_descriptors):
    from agentic_core.ai import spend_ledger
    from agentic_core.interop.agui import log
    from agentic_core.interop.ap2 import trust
    from agentic_core.interop.commerce import webhooks
    from agentic_core.organism import jobs
    from scripts import auditor_guard
    for name, write in (("trust", trust._write_0600), ("webhooks", webhooks._write_0600)):
        write(tmp_path / name, b"a\nb\r\nc\n")
        assert (tmp_path / name).read_bytes() == b"a\nb\r\nc\n", name
    spend, job, run, guard = (tmp_path / f"{n}.jsonl" for n in ("spend", "jobs", "run", "guard"))
    monkeypatch.setattr(spend_ledger, "ledger_path", lambda: spend)
    monkeypatch.setattr(jobs, "store_path", lambda: job)
    row = {"kind": "reserve", "row": sorted(jobs.ROWS)[0], "job": "made-up", "id": "x"}
    for p, write, read in ((spend, spend_ledger._append, spend_ledger._read_lines), (job, jobs._append, jobs.read_rows),
                           (run, lambda r: log._append_row(run, r, True), lambda: log._rows(run)),
                           (guard, lambda r: auditor_guard._write({"ledger": str(guard)}, r),
                            lambda: [json.loads(x) for x in guard.read_bytes().decode("utf-8").splitlines()])):
        p.write_bytes(json.dumps(row).encode() + b"\r\n")                 # a line Windows wrote as text before
        was = p.read_bytes()
        write(row)
        added = p.read_bytes()[len(was):]
        assert p.read_bytes().startswith(was) and added.endswith(b"}\n") and b"\r" not in added, p.name
        assert read() == [row, row], p.name


#  os.open whose descriptor is neither opened as binary nor handed to os.fdopen where it is opened: file::function -> why
NOT_READ_OR_WRITTEN = {
    "agentic_core/ai/spend_ledger.py::locked": "a lock file: locked, never read or written",
    "agentic_core/organism/jobs.py::locked": "a lock file: locked, never read or written",
    "scripts/followups.py::register_lock": "a lock file: locked, never read or written",
    "agentic_core/vbs/dcms.py::_fsync_dir": "a folder, opened to be synced",
    "agentic_core/interop/acp_client/fs_policy.py::_open_beneath": "POSIX folders; its callers hand the file to os.fdopen",
    "agentic_core/science/hazard.py::_open_unlinked": "POSIX folders; its caller hands the file to os.fdopen",
}


def _unsaid(source):
    """[(function, line)] of each os.open that names no O_BINARY and is not handed to os.fdopen there, or is read or
    written there through os.read or os.write. os.fdopen is safe: Python's FileIO sets the descriptor to binary itself."""
    tree, out = ast.parse(source), []
    names = {a.asname or a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names if a.name == "os"}
    bare = [a.name for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module == "os" for a in n.names]
    assert not {"open", "read", "write"} & set(bare), "os.open by another name"

    def calls(node, *which):
        return [n for n in ast.walk(node) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                and isinstance(n.func.value, ast.Name) and n.func.value.id in names and n.func.attr in which]
    inside = {}
    for f in ast.walk(tree):
        if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for n in ast.walk(f):
                inside[id(n)] = f                                         # the innermost: ast.walk meets the outer first
    for c in calls(tree, "open"):
        f = inside.get(id(c), tree)
        flags = [*c.args[1:2], *(k.value for k in c.keywords if k.arg == "flags")]
        said = {n.id for x in flags for n in ast.walk(x) if isinstance(n, ast.Name)}
        flags += [n.value for n in ast.walk(f) if isinstance(n, ast.Assign)
                  and any(isinstance(t, ast.Name) and t.id in said for t in n.targets)]
        if any("O_BINARY" in ast.unparse(x) for x in flags):
            continue
        if calls(f, "read", "write", "pread", "pwrite", "readv", "writev") or not calls(f, "fdopen"):
            out.append((getattr(f, "name", "<module>"), c.lineno))
    return out


def test_g189_a_descriptor_that_is_read_or_written_is_opened_as_binary():
    found = {}
    for top in ("agentic_core", "scripts"):
        for p in sorted((ROOT / top).rglob("*.py")):
            text = p.read_text(encoding="utf-8")
            if "open(" in text and "os" in text:
                for name, line in _unsaid(text):
                    found.setdefault(f"{p.relative_to(ROOT).as_posix()}::{name}", []).append(line)
    assert set(found) == set(NOT_READ_OR_WRITTEN), {
        "names no O_BINARY": {k: v for k, v in found.items() if k not in NOT_READ_OR_WRITTEN},
        "listed and not there": sorted(set(NOT_READ_OR_WRITTEN) - set(found))}
    head = "import os as o\ndef f(p):\n    fd = o.open(p, o.O_WRONLY)\n"
    assert _unsaid(head + "    o.write(fd, b'')\n") == [("f", 3)] == _unsaid(head + "    return fd\n")
    assert _unsaid(head + "    o.write(fd, b'')\n    o.fdopen(fd)\n") == [("f", 3)]
    assert _unsaid(head + "    o.fdopen(fd, 'wb')\n") == []
    assert _unsaid("import os\ndef f(p):\n    how = os.O_RDONLY | getattr(os, 'O_BINARY', 0)\n    os.read(os.open(p, how), 1)\n") == []


def test_g189_a_model_is_hashed_once_where_a_path_and_a_descriptor_tell_another_ctime(tmp_path, monkeypatch):
    """Every file here was made before it was changed, as a downloaded one is. It is hashed once, and hashed again when it
    was written to, however its size and its time were set back."""
    import g167_stand_in as made_up
    from agentic_core.religious_domain.recitation_scoring import model
    entry = made_up.write(tmp_path / "model", weights=made_up.safetensors(made_up.tensors()))
    real, real_stat, hashed = model._hash_regular, os.stat, []

    class Made:                                                           # os.stat's answer, with the time the file was made
        def __init__(self, st):
            self._st = st

        def __getattr__(self, k):
            return self._st.st_ctime_ns - 10 ** 9 if k == "st_ctime_ns" else getattr(self._st, k)

    def told(p, *a, **k):
        st = real_stat(p, *a, **k)
        return Made(st) if isinstance(p, (str, os.PathLike)) and str(tmp_path) in os.fspath(p) else st
    if os.name != "nt":
        monkeypatch.setattr(os, "stat", told)
    monkeypatch.setattr(model, "_verified", {"key": None})
    monkeypatch.setattr(model, "_hash_regular", lambda p, *a: hashed.append(p.name) or real(p, *a))
    for _ in range(4):
        assert model._held_files(entry) is not None
    assert len(hashed) == 5, hashed                                       # the weights are named twice
    for p in sorted({pathlib.Path(entry["weights"]), *(tmp_path / "model").iterdir()}):
        was, st = p.read_bytes(), real_stat(p)
        for data, holds in ((was[:-1] + bytes([was[-1] ^ 1]), False), (was, True)):
            time.sleep(0.05)                                              # past one step of the clock a file is stamped with
            with open(p, "r+b") as f:
                f.write(data)
            os.utime(p, ns=(st.st_atime_ns, st.st_mtime_ns))
            hashed.clear()
            assert (model._held_files(entry) is not None) is holds, (p.name, holds)
            if holds:
                assert len(hashed) == 5 and model._held_files(entry) is not None and len(hashed) == 5, (p.name, hashed)

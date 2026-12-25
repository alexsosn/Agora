"""Published Rust wheel acceptance for historical CF regressions C5–C7.

Uses the official release's mini_corpus fixture, supplied by the research CI.
No production cache implementation or private engine APIs.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from cfabric import Fabric


@pytest.fixture
def corpus(tmp_path, monkeypatch):
    fixture = Path(os.environ["AGORA_RUST_FIXTURE"])
    root = tmp_path / "corpus"
    shutil.copytree(fixture, root, ignore=shutil.ignore_patterns(".cf*", ".tf"))
    monkeypatch.setenv("CFABRIC_CACHE", str(tmp_path / "fallback"))
    return root


def write(root, name, data):
    (root / f"{name}.tf").write_text(data, encoding="utf-8")


CHECK_FEATURES = r"""
import sys
from cfabric import Fabric
root, mode, mapped = sys.argv[1:]
fabric = Fabric(locations=root, silent="deep")
if mode == "loadAll":
    api = fabric.loadAll(silent="deep")
elif mode == "load":
    api = fabric.load(
        "word empty_str empty_int empty_edge empty_valued_edge year sparse_year",
        silent="deep",
    )
else:
    api = fabric.openMapped(mapped)
assert api.F.word.v(1) == "hello"
assert api.F.empty_str.v(1) is None
assert api.F.empty_int.v(1) is None
assert dict(api.F.empty_str.items()) == {}
assert dict(api.F.empty_int.items()) == {}
assert tuple(api.E.empty_edge.f(1)) == ()
assert tuple(api.E.empty_valued_edge.f(1)) == ()
assert dict(api.F.year.items()) == {1: -1, 2: -(2**31), 3: 0}
assert [api.F.year.v(n) for n in (1, 2, 3, 4)] == [-1, -(2**31), 0, None]
assert all(type(api.F.year.v(n)) is int for n in (1, 2, 3))
assert dict(api.F.sparse_year.items()) == {1: -1}
assert api.F.sparse_year.v(2) is None
assert tuple(api.F.sparse_year.s(-1)) == (1,)
assert tuple(api.F.sparse_year.s(0)) == ()
assert list(api.S.search("word year=-1")) == [(1,)]
assert list(api.S.search("word year=-2147483648")) == [(2,)]
"""


def fresh_check(root, mode, mapped=""):
    subprocess.run(
        [sys.executable, "-c", CHECK_FEATURES, str(root), mode, str(mapped)],
        check=True, timeout=60,
    )


@pytest.mark.parametrize("mode", ["loadAll", "load", "openMapped"])
def test_empty_features_and_sparse_negative_values(corpus, tmp_path, mode):
    # Recreate the public-behavior oracles from fork PRs #8 and #10.
    write(corpus, "empty_str", "@node\n@valueType=str\n\n")
    write(corpus, "empty_int", "@node\n@valueType=int\n\n")
    write(corpus, "empty_edge", "@edge\n\n")
    write(corpus, "empty_valued_edge", "@edge\n@edgeValues\n@valueType=int\n\n")
    write(corpus, "year", "@node\n@valueType=int\n\n1\t-1\n2\t-2147483648\n3\t0\n")
    write(corpus, "sparse_year", "@node\n@valueType=int\n\n1\t-1\n")
    if mode == "openMapped":
        mapped = tmp_path / "explicit.cfr"
        assert Fabric(locations=str(corpus), silent="deep").compile(str(mapped), None, "deep")
        fresh_check(corpus, mode, mapped)
        stamp = mapped.stat().st_mtime_ns
        fresh_check(corpus, mode, mapped)
        assert mapped.stat().st_mtime_ns == stamp
    else:
        fresh_check(corpus, mode)
        caches = sorted((corpus / ".cfr").rglob("*.cfr"))
        assert caches
        stamps = {p: p.stat().st_mtime_ns for p in caches}
        fresh_check(corpus, mode)
        assert {p: p.stat().st_mtime_ns for p in (corpus / ".cfr").rglob("*.cfr")} == stamps


def test_cache_freshness_and_stale_fabric_compile(corpus, tmp_path):
    # Public-behavior equivalent of fork PR #9 (not its CFM implementation).
    def load():
        return Fabric(locations=str(corpus), silent="deep").loadAll(silent="deep")

    old_fabric = Fabric(locations=str(corpus), silent="deep")
    old_api = old_fabric.loadAll(silent="deep")
    assert old_api.F.word.v(1) == "hello"
    feature = corpus / "word.tf"
    before = feature.stat()
    feature.write_text(feature.read_text(encoding="utf-8").replace("hello", "omega"), encoding="utf-8")
    assert feature.stat().st_size == before.st_size
    # Deliberately older mtime: freshness is equality, not just newer-than.
    os.utime(feature, ns=(before.st_atime_ns, before.st_mtime_ns - 10_000_000_000))
    assert load().F.word.v(1) == "omega"
    assert old_api.F.word.v(1) == "hello"
    explicit = tmp_path / "after-edit.cfr"
    assert old_fabric.compile(str(explicit), None, "deep")
    assert Fabric(locations=str(corpus), silent="deep").openMapped(str(explicit)).F.word.v(1) == "omega"
    write(corpus, "extra_gloss", "@node\n@valueType=str\n\n1\tnew\n")
    assert load().F.extra_gloss.v(1) == "new"
    (corpus / "extra_gloss.tf").unlink()
    assert "extra_gloss" not in load().Fall(warp=False)


def test_read_only_source_cache_fallback(corpus, tmp_path):
    # Agora's disk supervision must account for this second possible location.
    assert os.geteuid() != 0, "fallback probe needs an unprivileged Linux runner"
    fallback = tmp_path / "fallback"
    assert not (corpus / ".cfr").exists()
    corpus.chmod(0o555)
    try:
        assert not os.access(corpus, os.W_OK)
        api = Fabric(locations=str(corpus), silent="deep").loadAll(silent="deep")
        assert api.F.word.v(1) == "hello"
        assert not (corpus / ".cfr").exists()
        caches = sorted(fallback.rglob("*.cfr"))
        assert len(caches) == 1
        stamps = {p: p.stat().st_mtime_ns for p in caches}
        subprocess.run(
            [sys.executable, "-c",
             "from cfabric import Fabric; import sys; "
             "assert Fabric(locations=sys.argv[1], silent='deep').loadAll(silent='deep').F.word.v(1) == 'hello'",
             str(corpus)], check=True, timeout=60,
        )
        assert {p: p.stat().st_mtime_ns for p in fallback.rglob("*.cfr")} == stamps
    finally:
        corpus.chmod(0o755)

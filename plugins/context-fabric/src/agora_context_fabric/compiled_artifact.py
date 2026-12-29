"""Publish an opaque compiled artifact within an existing leased cache object."""
from __future__ import annotations

import hashlib
import json
import os
import tempfile
from pathlib import Path
from typing import Callable

from .compiled_identity import compiled_identity, require_compiled_identity
from .resolver import PreparedCorpus


def ensure_compiled_artifact(
    store, prepared: PreparedCorpus, *, lease, engine_version: str,
    compile_artifact: Callable[[Path], None],
    validate_artifact: Callable[[Path], None],
    cancelled: Callable[[], bool] = lambda: False,
) -> Path:
    """Reuse or publish a complete artifact under the existing source lease.

    The caller holds the lease through engine use/unload. Both callbacks
    must use public upstream operations; validation must fail on an invalid
    artifact and must release its temporary mapping before publication.
    The private managed cache is trusted, not an import surface for artifacts.
    A corrupt published object is never replaced while another reader may
    hold its mapping; unload and remove the cache object before rebuilding.
    """
    source = prepared.path.resolve(strict=True)
    if lease.path != source:
        raise ValueError("compiled artifact requires the matching source lease")
    identity = compiled_identity(prepared, engine_version=engine_version)
    key = hashlib.sha256(json.dumps(identity, sort_keys=True).encode("utf-8")).hexdigest()
    parent = source / ".agora-compiled"
    destination = parent / key

    def check_cancelled():
        if cancelled():
            raise RuntimeError("compiled artifact publication cancelled")

    def require_regular(path: Path):
        if path.is_symlink() or not path.is_file() or path.stat().st_size == 0:
            raise ValueError("missing or unsafe compiled artifact file")

    with store.compile_lock(source):
        check_cancelled()
        if parent.is_symlink() or (parent.exists() and not parent.is_dir()):
            raise ValueError("unsafe compiled artifact directory")
        if destination.is_symlink() or destination.exists():
            if destination.is_symlink() or not destination.is_dir():
                raise ValueError("unsafe compiled artifact destination")
            artifact = destination / "artifact"
            receipt = destination / "identity.json"
            require_regular(artifact)
            require_regular(receipt)
            require_compiled_identity(
                json.loads(receipt.read_text(encoding="utf-8")), prepared,
                engine_version=engine_version,
            )
            validate_artifact(artifact)
            check_cancelled()
            return artifact

        # The supervisor observes the entire owned stage on the destination
        # filesystem. No source directory receives partial compiler output.
        with tempfile.TemporaryDirectory(prefix="compiled-", dir=store.tmp_dir) as tmp:
            stage = Path(tmp)
            artifact = stage / "artifact"
            compile_artifact(artifact)
            require_regular(artifact)
            if set(stage.iterdir()) != {artifact}:
                raise ValueError("unexpected explicit compiler output")
            check_cancelled()
            validate_artifact(artifact)
            check_cancelled()
            (stage / "identity.json").write_text(
                json.dumps(identity, sort_keys=True), encoding="utf-8",
            )
            parent.mkdir(exist_ok=True)
            # Same-filesystem directory rename publishes the artifact and its
            # identity together. No copy fallback for incompatible storage.
            os.rename(stage, destination)
        return destination / "artifact"

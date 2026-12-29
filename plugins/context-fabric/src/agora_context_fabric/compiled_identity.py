"""Provenance for an Agora-owned opaque compiled artifact.

This is not an engine cache fingerprint or proof that the artifact opens.
Callers must hold the existing source lease/compile lock and validate the
artifact with the public engine API before publishing or using it.
"""
from __future__ import annotations

from typing import Any

from .resolver import PreparedCorpus


def compiled_identity(prepared: PreparedCorpus, *, engine_version: str) -> dict[str, Any]:
    """Bind all-feature compilation to the exact resolved corpus and ordered overlay."""
    if not engine_version or not prepared.source_revision:
        raise ValueError("compiled artifact requires an engine version and source revision")
    modules = []
    for module in prepared.modules:
        if not module.source_revision or module.parent_resource_id != prepared.resource_id:
            raise ValueError("compiled artifact requires resolved modules for the same parent")
        modules.append({
            "resource_id": module.resource_id,
            "relative_path": module.relative_path,
            "source_revision": module.source_revision,
        })
    return {
        "schema_version": 1,
        "engine_version": engine_version,
        "compile_features": "all",
        "resource_id": prepared.resource_id,
        "member_id": prepared.member_id,
        "version": prepared.version,
        "relative_path": prepared.relative_path,
        "source_revision": prepared.source_revision,
        "modules": modules,
    }


def require_compiled_identity(
    receipt: object, prepared: PreparedCorpus, *, engine_version: str
) -> None:
    """Reject stale or mismatched provenance; engine validation remains mandatory."""
    if not isinstance(receipt, dict) or receipt != compiled_identity(
        prepared, engine_version=engine_version
    ):
        raise ValueError("compiled artifact provenance mismatch")

from __future__ import annotations

import hashlib
import os
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass, replace
from pathlib import Path, PurePosixPath
from typing import Any, Iterable

from .catalog import Catalog, ResourceSpec
from .collection_index import (
    CollectionIndexManager,
    member_id_from_identity,
    member_identity_path,
)
from .gitstore import GitStore


_IMMUTABLE_REVISION_RE = re.compile(r"(?:[0-9a-fA-F]{40}|[0-9a-fA-F]{64})\Z")


class KnownMemberIssueError(ValueError):
    """A collection member is known to violate an Agora-advertised integration precondition."""

    def __init__(
        self,
        *,
        resource_id: str,
        member_id: str,
        source_revision: str,
        issues: tuple[dict[str, Any], ...],
    ) -> None:
        self.resource_id = resource_id
        self.member_id = member_id
        self.source_revision = source_revision
        self.issues = issues
        rendered = "; ".join(
            f"{issue.get('id')}: {issue.get('summary', 'known integration limitation')}"
            for issue in issues
        )
        super().__init__(
            f"collection member {member_id!r} in {resource_id!r} has known blocking issue(s) "
            f"at source revision {source_revision}: {rendered}. "
            "Choose another member or inspect the resource/member discovery metadata for details."
        )


@dataclass(frozen=True)
class CollectionMember:
    id: str
    resource_id: str
    relative_path: str
    identity_path: str
    author: str | None = None
    title: str | None = None
    canonical_id: str | None = None
    edition: str | None = None
    verification_status: str = "community"
    verification_evidence: tuple[str, ...] = ()
    verification_notes: tuple[str, ...] = ()
    verification_known_issues: tuple[str, ...] = ()
    source_revision: str | None = None


@dataclass(frozen=True)
class CollectionMemberListing:
    source_revision: str
    members: tuple[CollectionMember, ...]


@dataclass(frozen=True)
class PreparedFeatureModule:
    resource_id: str
    parent_resource_id: str
    module_path: str
    relative_path: str
    path: Path
    source_revision: str | None = None


@dataclass(frozen=True)
class PreparedCorpus:
    resource_id: str
    member_id: str | None
    logical_name: str
    relative_path: str
    path: Path
    version: str | None = None
    source_revision: str | None = None
    modules: tuple[PreparedFeatureModule, ...] = ()


def member_id_from_path(path: str) -> str:
    """Preserve the historical public member-ID helper over the shared index logic."""
    return member_id_from_identity(member_identity_path(path))


def _natural_tokens(value: str) -> tuple[tuple[int, int | str], ...]:
    tokens: list[tuple[int, int | str]] = []
    for token in re.split(r"(\d+)", value.casefold()):
        if not token:
            continue
        if token.isdigit():
            tokens.append((1, int(token)))
        else:
            tokens.append((0, token))
    return tuple(tokens)


def _dataset_rank(path: str) -> tuple[int, tuple[tuple[int, int | str], ...], int, str]:
    normalized = path.replace("\\", "/").strip("/")
    if normalized == ".":
        return (0, tuple(), 0, normalized)
    marker = "/tf/"
    if normalized.startswith("tf/"):
        version = normalized[3:]
        return (3, _natural_tokens(version), -normalized.count("/"), normalized)
    if marker in normalized:
        version = normalized.rsplit(marker, 1)[1]
        return (2, _natural_tokens(version), -normalized.count("/"), normalized)
    return (1, _natural_tokens(normalized), -normalized.count("/"), normalized)


def select_dataset_root(roots: Iterable[str]) -> str:
    candidates = sorted(set(roots))
    if not candidates:
        raise ValueError("no Text-Fabric dataset roots were discovered")
    return max(candidates, key=_dataset_rank)


def dataset_version(path: str) -> str:
    normalized = path.replace("\\", "/").strip("/")
    if not normalized or normalized == ".":
        return "."
    return PurePosixPath(normalized).name


def select_dataset_version(roots: Iterable[str], version: str) -> str:
    candidates = [root for root in roots if dataset_version(root) == version]
    if not candidates:
        available = sorted({dataset_version(root) for root in roots}, key=_natural_tokens)
        rendered = ", ".join(available) if available else "none"
        raise ValueError(
            f"Text-Fabric dataset version {version!r} was not found; available versions: {rendered}"
        )
    return select_dataset_root(candidates)


class ContextFabricResolver:
    def __init__(self, catalog: Catalog, store: GitStore, *, local_imports=None):
        self.local_imports = local_imports
        self.catalog = catalog
        self.store = store
        self._collection_indexes: CollectionIndexManager | None = None

    def _collection_index_manager(self) -> CollectionIndexManager:
        if self._collection_indexes is None:
            self._collection_indexes = CollectionIndexManager(self.store)
        return self._collection_indexes

    def _repo(self, resource: ResourceSpec) -> tuple[Path, str]:
        kwargs = {"cache_key": resource.id}
        if resource.ref is not None:
            kwargs["ref"] = resource.ref
        # A registered exact module/corpus pin is an identity contract,
        # not a hint. In particular a cached former default is not an
        # admissible fallback after the registry pin is changed.
        if resource.ref and _IMMUTABLE_REVISION_RE.fullmatch(resource.ref):
            policy = self.store.current_source_policy()
            selection = self.store.select_metadata(
                resource.repository, cache_key=resource.id, ref=resource.ref,
                source_mode=("offline" if policy and not policy.allow_network
                             else policy.mode if policy else None),
            )
            if selection.revision.casefold() != resource.ref.casefold():
                raise ValueError(
                    f"resource {resource.id!r} requires source revision {resource.ref!r}, "
                    f"but the cached revision is {selection.revision!r}; "
                    "prepare the required revision with network access"
                )
            return selection.repo, selection.revision
        repo = self.store.ensure_metadata(resource.repository, **kwargs)
        return repo, self.store.selected_revision(repo)

    def _resource_repo(
        self,
        resource: ResourceSpec,
        source_revision: str | None,
    ) -> tuple[Path, str]:
        if source_revision is None:
            return self._repo(resource)
        if not _IMMUTABLE_REVISION_RE.fullmatch(source_revision):
            raise ValueError(
                "source_revision must be an immutable commit id "
                "(40 or 64 hexadecimal characters)"
            )
        repo = self.store.repositories_dir / self.store.safe_cache_key(resource.id)
        if not (repo / ".git").is_dir():
            raise ValueError(
                f"source revision {source_revision!r} is not available in the cached repository "
                f"for resource {resource.id!r}; omit source_revision to resolve current upstream state"
            )
        try:
            resolved = self.store._resolved_revision(repo, source_revision)
        except subprocess.CalledProcessError as exc:
            raise ValueError(
                f"source revision {source_revision!r} is not available in the cached repository "
                f"for resource {resource.id!r}; no fallback to current upstream state was attempted"
            ) from exc
        return repo, resolved

    def _collection_index(
        self,
        resource: ResourceSpec,
        repo: Path,
        revision: str,
        *,
        requested_revision: str | None,
    ):
        try:
            return self._collection_index_manager().resolve(
                collection_id=resource.id,
                languages=resource.languages,
                repo=repo,
                source_revision=revision,
                installed_index=resource.member_index_path or resource.member_index,
            )
        except subprocess.CalledProcessError as exc:
            if requested_revision is None:
                raise
            raise ValueError(
                f"source revision {requested_revision!r} is not available in the cached repository "
                f"for collection {resource.id!r}; no fallback to current upstream state was attempted"
            ) from exc

    @staticmethod
    def _member_from_index(resource: ResourceSpec, member, revision: str) -> CollectionMember:
        return CollectionMember(
            id=member.id,
            resource_id=resource.id,
            relative_path=member.tf_path,
            identity_path=member.path,
            author=member.author,
            title=member.title,
            canonical_id=member.canonical_id,
            edition=member.edition,
            verification_status=member.verification_status,
            verification_evidence=member.verification_evidence,
            verification_notes=member.verification_notes,
            verification_known_issues=member.verification_known_issues,
            source_revision=revision,
        )

    @staticmethod
    def _blocking_member_issues(resource: ResourceSpec, member) -> tuple[dict[str, Any], ...]:
        issue_by_id = {
            issue["id"]: issue
            for issue in resource.verification_known_issues
            if isinstance(issue.get("id"), str)
        }
        resolved: list[dict[str, Any]] = []
        for issue_id in member.verification_known_issues:
            issue = issue_by_id.get(issue_id)
            if issue is None:
                raise ValueError(
                    f"collection member {member.id!r} in {resource.id!r} references unknown "
                    f"known issue {issue_id!r}"
                )
            if issue.get("severity") == "blocking":
                resolved.append(dict(issue))
        return tuple(resolved)

    @staticmethod
    def _select_resource_root(
        resource: ResourceSpec,
        roots: Iterable[str],
        version: str | None = None,
    ) -> str:
        candidates = list(roots)
        if resource.tf_path is None:
            if version is None:
                return select_dataset_root(candidates)
            return select_dataset_version(candidates, version)
        normalized = resource.tf_path.replace("\\", "/").strip("/") or "."
        configured_version = dataset_version(normalized)
        if version is not None and version != configured_version:
            raise ValueError(
                f"resource {resource.id!r} is pinned to Text-Fabric version {configured_version!r}, "
                f"not requested version {version!r}"
            )
        if normalized not in candidates:
            raise ValueError(
                f"configured Text-Fabric path {resource.tf_path!r} was not found for resource {resource.id!r}"
            )
        return normalized

    def corpus_versions(self, resource_id: str) -> tuple[str, ...]:
        resource = self.catalog.get(resource_id)
        if resource.kind != "corpus":
            raise ValueError(f"resource {resource_id!r} is not a corpus")
        if resource.acquisition_strategy == "github-release-archive":
            assert resource.release_archive is not None
            return (resource.release_archive["version"],)
        repo, revision = self._repo(resource)
        roots = self.store.dataset_roots(repo, revision)
        if resource.tf_path is not None:
            relative = self._select_resource_root(resource, roots)
            return (dataset_version(relative),)
        return tuple(sorted({dataset_version(root) for root in roots}, key=_natural_tokens))

    def default_corpus_version(self, resource_id: str) -> str:
        resource = self.catalog.get(resource_id)
        if resource.kind != "corpus":
            raise ValueError(f"resource {resource_id!r} is not a corpus")
        if resource.acquisition_strategy == "github-release-archive":
            assert resource.release_archive is not None
            return resource.release_archive["version"]
        repo, revision = self._repo(resource)
        relative = self._select_resource_root(resource, self.store.dataset_roots(repo, revision))
        return dataset_version(relative)

    def resolve_members(
        self,
        resource_id: str,
        *,
        query: str = "",
        source_revision: str | None = None,
    ) -> CollectionMemberListing:
        resource = self.catalog.get(resource_id)
        if resource.kind != "collection":
            raise ValueError(f"resource {resource_id!r} is not a collection")
        repo, revision = self._resource_repo(resource, source_revision)
        index = self._collection_index(
            resource,
            repo,
            revision,
            requested_revision=source_revision,
        )
        members = [
            self._member_from_index(resource, member, revision)
            for member in index.members
        ]
        needle = query.casefold().strip()
        if needle:
            members = [
                member
                for member in members
                if needle
                in " ".join(
                    part
                    for part in (
                        member.id,
                        member.relative_path,
                        member.identity_path,
                        member.author,
                        member.title,
                        member.canonical_id,
                        member.edition,
                    )
                    if part
                ).casefold()
            ]
        return CollectionMemberListing(source_revision=revision, members=tuple(members))

    def list_members(
        self,
        resource_id: str,
        *,
        source_revision: str | None = None,
    ) -> list[CollectionMember]:
        return list(
            self.resolve_members(resource_id, source_revision=source_revision).members
        )

    def search_members(
        self,
        resource_id: str,
        query: str,
        *,
        source_revision: str | None = None,
    ) -> list[CollectionMember]:
        return list(
            self.resolve_members(
                resource_id,
                query=query,
                source_revision=source_revision,
            ).members
        )

    def prepare(
        self,
        resource_id: str,
        *,
        member_id: str | None = None,
        version: str | None = None,
        source_revision: str | None = None,
    ) -> PreparedCorpus:
        resource = self.catalog.get(resource_id)
        if resource.kind == "feature-module":
            raise ValueError(
                f"feature module {resource_id!r} must be selected while preparing its parent corpus {resource.parent!r}"
            )
        if resource.acquisition_strategy == "github-release-archive":
            if member_id is not None:
                raise ValueError("release-backed corpus has no collection members")
            archive = resource.release_archive
            if archive is None:
                raise ValueError("release-backed corpus lacks pinned archive metadata")
            pinned_version = archive["version"]
            digest = archive["sha256"]
            if version is not None and version != pinned_version:
                raise ValueError(
                    f"resource {resource_id!r} is pinned to version {pinned_version!r}, not {version!r}"
                )
            if source_revision is not None and source_revision != digest:
                raise ValueError("release-backed corpus source_revision must match pinned asset sha256")
            from .operation import current_operation
            from .release_snapshots import ReleaseSnapshots
            from .release_download import download_pinned_release

            snapshots = ReleaseSnapshots(self.store)
            identity = dict(
                resource_id=resource.id, repository=resource.repository,
                release_tag=archive["release_tag"], version=pinned_version,
                asset_sha256=digest,
            )
            policy = self.store.current_source_policy()
            mode = policy.mode if policy is not None else "prefer-fresh"
            if mode != "require-fresh":
                try:
                    return snapshots.prepare(**identity, operation=current_operation())
                except FileNotFoundError:
                    if mode == "offline":
                        raise FileNotFoundError(
                            f"release corpus {resource.id!r} has no cached pinned asset; "
                            "source_mode=offline forbids network acquisition"
                        ) from None
            with download_pinned_release(
                repository=resource.repository, release_tag=archive["release_tag"],
                asset_name=archive["asset_name"], asset_sha256=digest,
                asset_bytes=archive["compressed_bytes"],
                temporary_parent=self.store.tmp_dir,
                operation=current_operation(),
            ) as downloaded:
                return snapshots.install(
                    downloaded, **identity, operation=current_operation(),
                )
        if resource.acquisition_strategy == "user-local":
            if member_id is not None:
                raise ValueError("local corpora do not have collection members")
            if version is not None and version != dataset_version(resource.tf_path):
                raise ValueError("local corpus version does not match installed version")
            if source_revision is not None and source_revision != resource.ref:
                raise ValueError("local corpus revision does not match installed revision")
            policy = self.store.current_source_policy()
            if policy is not None and policy.mode == "require-fresh":
                raise ValueError("local corpora have no remote source to refresh")
            return self.local_imports.prepared(resource)
        if resource.kind == "collection":
            if version is not None:
                raise ValueError("version selection is supported only for corpus resources")
            if not member_id:
                raise ValueError(f"member_id is required for collection resource {resource_id!r}")
            repo, revision = self._resource_repo(resource, source_revision)
            index = self._collection_index(
                resource,
                repo,
                revision,
                requested_revision=source_revision,
            )
            members = {member.id: member for member in index.members}
            try:
                member = members[member_id]
            except KeyError as exc:
                raise KeyError(f"unknown member {member_id!r} in collection {resource_id!r}") from exc
            blocking_issues = self._blocking_member_issues(resource, member)
            if blocking_issues:
                raise KnownMemberIssueError(
                    resource_id=resource.id,
                    member_id=member.id,
                    source_revision=revision,
                    issues=blocking_issues,
                )
            local = self.store.materialize(repo, member.tf_path, revision)
            resolved_version = dataset_version(member.tf_path)
            return PreparedCorpus(
                resource_id=resource.id,
                member_id=member.id,
                logical_name=f"{resource.id}:{member.id}",
                relative_path=member.tf_path,
                path=local,
                version=resolved_version,
                source_revision=revision,
            )
        if member_id is not None:
            raise ValueError(f"resource {resource_id!r} is not a collection; member_id is invalid")
        # An explicit immutable source_revision selects a cached parent commit
        # without consulting upstream HEAD, e.g. the exact commit a feature
        # module declares as its parent-base after the corpus has moved on.
        repo, revision = self._resource_repo(resource, source_revision)
        return self._prepare_repository_corpus(resource, repo, revision, version)

    def _prepare_repository_corpus(
        self, resource: ResourceSpec, repo: Path, revision: str,
        version: str | None, *, scoped: bool = False,
    ) -> PreparedCorpus:
        roots = self.store.dataset_roots(repo, revision)
        if scoped and version is not None:
            # The catalog's default path describes its default revision, not
            # every historical revision selected by a module.
            candidates = [root for root in roots if dataset_version(root) == version]
            configured = resource.tf_path
            if configured in candidates:
                relative = configured
            elif len(candidates) == 1:
                relative = candidates[0]
            elif len(candidates) > 1:
                raise ValueError(f"ambiguous parent dataset roots for version {version!r}: {candidates}")
            else:
                raise ValueError(f"required parent revision {revision!r} has no dataset version {version!r}")
        else:
            relative = self._select_resource_root(resource, roots, version)
        resolved_version = dataset_version(relative)
        local = self.store.materialize(repo, relative, revision)
        logical_name = resource.id if version is None else f"{resource.id}@{resolved_version}"
        return PreparedCorpus(
            resource_id=resource.id,
            member_id=None,
            logical_name=logical_name,
            relative_path=relative,
            path=local,
            version=resolved_version,
            source_revision=revision,
        )

    def _module_parent_requirements(
        self, resource_id: str, module_ids: tuple[str, ...], version: str | None,
        source_revision: str | None,
    ) -> tuple[str | None, str | None]:
        required: set[str] = set()
        compatible: set[str] | None = None
        seen: set[str] = set()
        parent = self.catalog.get(resource_id)
        if parent.kind != "corpus":
            raise ValueError("feature modules can currently be selected only for corpus resources")
        for module_id in module_ids:
            if module_id in seen:
                raise ValueError(f"feature module {module_id!r} was selected more than once")
            seen.add(module_id)
            module = self.catalog.get(module_id)
            if module.kind != "feature-module":
                raise ValueError(f"resource {module_id!r} is not a feature module")
            if module.parent != resource_id:
                raise ValueError(f"feature module {module_id!r} belongs to {module.parent!r}, not {resource_id!r}")
            versions = set(module.parent_versions)
            compatible = versions if compatible is None else compatible & versions
            if not compatible or (version is not None and version not in compatible):
                raise ValueError(f"selected feature modules are not compatible with a common parent version: {version!r}")
            for dependency in module.dependencies:
                if dependency.get("role") != "parent-base":
                    continue
                ref = dependency.get("ref")
                if not isinstance(ref, str) or not _IMMUTABLE_REVISION_RE.fullmatch(ref):
                    raise ValueError(f"module {module_id!r} requires an immutable commit id")
                required.add(ref.casefold())
        if len(required) > 1:
            raise ValueError(f"selected feature modules require incompatible parent revisions: {sorted(required)}")
        revision = next(iter(required), None)
        if revision is not None and source_revision is not None:
            if not _IMMUTABLE_REVISION_RE.fullmatch(source_revision):
                raise ValueError("source_revision must be an immutable commit id")
            if source_revision.casefold() != revision:
                raise ValueError(f"selected modules require parent {resource_id!r} at revision {revision!r}, not {source_revision!r}")
        # Keep legacy unpinned modules' version behavior. A scoped module can
        # select its unique compatible version independently of the default.
        if revision is not None and version is None and compatible and len(compatible) == 1:
            version = next(iter(compatible))
        return revision, version

    def prepare_required_parent(
        self, resource_id: str, *, version: str | None, required_revision: str,
        source_revision: str | None = None,
    ) -> PreparedCorpus:
        """Acquire a catalog-required immutable Git parent, without moving its default."""
        resource = self.catalog.get(resource_id)
        if resource.kind != "corpus":
            raise ValueError("exact module parent acquisition requires a corpus resource")
        if not _IMMUTABLE_REVISION_RE.fullmatch(required_revision):
            raise ValueError("required parent revision must be an immutable commit id")
        required_revision = required_revision.casefold()
        if source_revision is not None:
            if not _IMMUTABLE_REVISION_RE.fullmatch(source_revision):
                raise ValueError("source_revision must be an immutable commit id")
            if source_revision.casefold() != required_revision:
                raise ValueError(f"required parent revision {required_revision!r} conflicts with {source_revision!r}")
        if resource.acquisition_strategy != "repository":
            # Local imports and release archives have content identities rather
            # than Git commits. Never route them through remote Git acquisition.
            prepared = self.prepare(
                resource_id, version=version, source_revision=required_revision,
            )
            if prepared.source_revision != required_revision:
                raise ValueError(f"required parent revision {required_revision!r} does not match the prepared corpus")
            return prepared
        if source_revision is not None:
            repo, revision = self._resource_repo(resource, required_revision)
        else:
            policy = self.store.current_source_policy()
            selection = self.store.select_metadata(
                resource.repository, cache_key=resource.id, ref=required_revision,
                scoped=True, source_mode=("offline" if policy and not policy.allow_network
                                          else policy.mode if policy else None),
            )
            repo, revision = selection.repo, selection.revision
        if revision.casefold() != required_revision:
            raise ValueError(f"requires parent {resource_id!r} at revision {required_revision!r}, got {revision!r}")
        return self._prepare_repository_corpus(resource, repo, revision, version, scoped=True)

    def _prepare_feature_modules(
        self,
        prepared: PreparedCorpus,
        module_ids: Iterable[str],
    ) -> tuple[PreparedFeatureModule, ...]:
        parent = self.catalog.get(prepared.resource_id)
        if parent.kind != "corpus":
            raise ValueError("feature modules can currently be selected only for corpus resources")
        version = prepared.version or dataset_version(prepared.relative_path)
        seen: set[str] = set()
        selected: list[PreparedFeatureModule] = []
        for module_id in module_ids:
            if module_id in seen:
                raise ValueError(f"feature module {module_id!r} was selected more than once")
            seen.add(module_id)
            module = self.catalog.get(module_id)
            if module.kind != "feature-module":
                raise ValueError(f"resource {module_id!r} is not a feature module")
            if module.parent != parent.id:
                raise ValueError(
                    f"feature module {module_id!r} belongs to {module.parent!r}, not {parent.id!r}"
                )
            if version not in module.parent_versions:
                compatible = ", ".join(module.parent_versions)
                raise ValueError(
                    f"feature module {module_id!r} is not compatible with {parent.id!r} version {version!r}; "
                    f"compatible versions: {compatible}"
                )
            if not module.tf_path or not module.module_path:
                raise ValueError(f"feature module {module_id!r} has incomplete upstream path metadata")
            self._check_parent_base(module, prepared)
            if module.acquisition_strategy == "user-local":
                selected.append(self.local_imports.module(module))
                continue
            if module.acquisition_strategy == "local-module":
                try:
                    local, revision = self.store.local_feature_module(module.id, module.tf_path)
                except FileNotFoundError as exc:
                    raise FileNotFoundError(
                        f"{exc}. Agora does not fetch this module; materialize it with the "
                        f"upstream tooling from {module.repository} and place the output there."
                    ) from exc
            else:
                repo, revision = self._repo(module)
                local = self.store.materialize_feature_module(repo, module.tf_path, revision)
            selected.append(
                PreparedFeatureModule(
                    resource_id=module.id,
                    parent_resource_id=parent.id,
                    module_path=module.module_path,
                    relative_path=module.tf_path,
                    path=local,
                    source_revision=revision,
                )
            )
        return tuple(selected)

    @staticmethod
    def _check_parent_base(module: ResourceSpec, prepared: PreparedCorpus) -> None:
        """Enforce a module's exact parent commit when it declares one.

        A ``parent-base`` dependency with a ``ref`` means the module's node
        identities are only valid against that parent revision, not merely the
        parent version label.
        """
        for dependency in module.dependencies:
            if dependency.get("role") != "parent-base":
                continue
            required = dependency.get("ref")
            if not required:
                continue
            actual = prepared.source_revision
            if actual is None or actual.casefold() != str(required).casefold():
                raise ValueError(
                    f"feature module {module.id!r} requires parent {prepared.resource_id!r} at "
                    f"revision {required!r}, but the prepared parent is at {actual!r}"
                )

    @staticmethod
    def _link_features(source: Path, target: Path, *, allow_warp: bool) -> None:
        # `*.tf` also matches Text-Fabric's compiled-cache directory `.tf`.
        for source_file in sorted(path for path in source.glob("*.tf") if path.is_file()):
            if not allow_warp and source_file.name in GitStore.FORBIDDEN_FEATURE_MODULE_FILES:
                raise ValueError(
                    f"feature module cannot replace parent warp file {source_file.name!r}"
                )
            destination = target / source_file.name
            if destination.exists():
                destination.unlink()
            try:
                os.link(source_file, destination)
            except OSError:
                shutil.copy2(source_file, destination)

    def _overlay(self, prepared: PreparedCorpus, modules: tuple[PreparedFeatureModule, ...]) -> Path:
        digest_input = "\n".join(
            [
                prepared.resource_id,
                prepared.relative_path,
                prepared.source_revision or "",
                *(f"{module.resource_id}:{module.relative_path}:{module.source_revision or ''}" for module in modules),
            ]
        )
        digest = hashlib.sha256(digest_input.encode("utf-8")).hexdigest()[:16]
        revision = prepared.source_revision or "unknown"
        overlays = self.store.overlays_dir / self.store.safe_cache_key(prepared.resource_id) / revision
        overlays.mkdir(parents=True, exist_ok=True)
        destination = overlays / digest
        if destination.is_dir():
            self.store.touch_cache_object(destination)
            return destination
        temporary = Path(tempfile.mkdtemp(prefix=f".{digest}-", dir=overlays))
        try:
            self._link_features(prepared.path, temporary, allow_warp=True)
            for module in modules:
                self._link_features(module.path, temporary, allow_warp=False)
            if not (temporary / "otype.tf").is_file():
                raise FileNotFoundError("composed Text-Fabric corpus has no otype.tf")
            try:
                temporary.rename(destination)
            except FileExistsError:
                pass
        finally:
            if temporary.exists():
                shutil.rmtree(temporary)
        self.store.touch_cache_object(destination)
        return destination

    def prepare_with_modules(
        self,
        resource_id: str,
        *,
        member_id: str | None = None,
        version: str | None = None,
        source_revision: str | None = None,
        modules: Iterable[str] | None = None,
    ) -> PreparedCorpus:
        # A prepare result is evictable after return, but the complete preparation
        # transaction (including module composition) must not race with deletion
        # of source paths it is actively reading.
        with self.store.cache_transition():
            module_ids = tuple(modules or ())
            required, effective_version = (
                self._module_parent_requirements(resource_id, module_ids, version, source_revision)
                if module_ids else (None, version)
            )
            if required is not None:
                if member_id is not None:
                    raise ValueError("feature modules cannot be selected for collection members")
                prepared = self.prepare_required_parent(
                    resource_id, version=effective_version, required_revision=required,
                    source_revision=source_revision,
                )
                if version is None:
                    prepared = replace(prepared, logical_name=resource_id)
            else:
                prepared = self.prepare(
                    resource_id, member_id=member_id, version=version,
                    source_revision=source_revision,
                )
            if not module_ids:
                return prepared
            selected = self._prepare_feature_modules(prepared, module_ids)
            overlay = self._overlay(prepared, selected)
            logical_name = "+".join(
                [prepared.logical_name, *(module.resource_id for module in selected)]
            )
            return replace(
                prepared,
                logical_name=logical_name,
                path=overlay,
                modules=selected,
            )

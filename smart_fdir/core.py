"""Local file search, Chinese filename fuzzy matching and duplicate detection."""
from __future__ import annotations

import hashlib
import unicodedata
from dataclasses import dataclass
from difflib import SequenceMatcher
from fnmatch import fnmatch
from pathlib import Path
from typing import Optional

HASH_CHUNK_SIZE = 1024 * 1024


def normalize_text(text: str) -> str:
    """NFKC-normalize, casefold and keep only letters/digits (including CJK)."""
    normalized = unicodedata.normalize("NFKC", text).casefold()
    return "".join(char for char in normalized if char.isalnum())


def _is_subsequence(needle: str, haystack: str) -> bool:
    iterator = iter(haystack)
    return all(char in iterator for char in needle)


def fuzzy_score(query: str, candidate: str) -> float:
    """Score a filename query against a candidate on a 0-100 scale.

    100 is an exact normalized match; substring matches rank above ordered
    subsequence matches; fuzzy similarity is the fallback.  An empty query or
    candidate scores 0.
    """
    needle = normalize_text(query)
    haystack = normalize_text(candidate)
    if not needle or not haystack:
        return 0.0
    if needle == haystack:
        return 100.0
    if haystack.startswith(needle):
        return round(max(90.0, 98.0 - (len(haystack) - len(needle)) * 0.2), 2)
    position = haystack.find(needle)
    if position >= 0:
        return round(max(85.0, 95.0 - position * 0.3), 2)
    if _is_subsequence(needle, haystack):
        coverage = len(needle) / len(haystack)
        return round(min(88.0, 74.0 + coverage * 14.0), 2)
    ratio = SequenceMatcher(None, needle, haystack).ratio()
    return round(max(0.0, min(60.0, ratio * 60.0)), 2)


def _passes_filters(
    path: Path,
    suffix: Optional[str],
    min_size: Optional[int],
    max_size: Optional[int],
) -> bool:
    if suffix and path.suffix.lower() != suffix.lower():
        return False
    if path.is_file():
        size = path.stat().st_size
        if min_size is not None and size < min_size:
            return False
        if max_size is not None and size > max_size:
            return False
    return True


def search(
    root: str | Path,
    name_glob: Optional[str] = None,
    suffix: Optional[str] = None,
    min_size: Optional[int] = None,
    max_size: Optional[int] = None,
    include_dirs: bool = False,
) -> list[Path]:
    """Return sorted paths under ``root`` matching exact glob/suffix/size filters."""
    root_path = Path(root)
    results: list[Path] = []
    for path in root_path.rglob("*"):
        if path.is_dir() and not include_dirs:
            continue
        if name_glob and not fnmatch(path.name, name_glob):
            continue
        if not _passes_filters(path, suffix, min_size, max_size):
            continue
        results.append(path)
    return sorted(results, key=lambda item: str(item))


@dataclass
class SearchHit:
    path: Path
    score: float


def fuzzy_search(
    root: str | Path,
    query: str,
    suffix: Optional[str] = None,
    min_size: Optional[int] = None,
    max_size: Optional[int] = None,
    min_score: float = 55.0,
    limit: Optional[int] = None,
    include_dirs: bool = False,
) -> list[SearchHit]:
    """Rank filenames by fuzzy similarity to ``query`` (Chinese-friendly)."""
    if not query.strip():
        return []
    root_path = Path(root)
    hits: list[SearchHit] = []
    for path in root_path.rglob("*"):
        if path.is_dir() and not include_dirs:
            continue
        if not _passes_filters(path, suffix, min_size, max_size):
            continue
        score = max(
            fuzzy_score(query, path.name),
            fuzzy_score(query, path.stem),
        )
        if score >= min_score:
            hits.append(SearchHit(path=path, score=score))
    hits.sort(key=lambda hit: (-hit.score, str(hit.path)))
    if limit is not None:
        hits = hits[:limit]
    return hits


@dataclass
class DuplicateGroup:
    size: int
    sha256: str
    paths: list[Path]

    @property
    def wasted_bytes(self) -> int:
        return self.size * (len(self.paths) - 1)


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        while True:
            chunk = handle.read(HASH_CHUNK_SIZE)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def find_duplicates(
    root: str | Path,
    min_size: int = 1,
    include_empty: bool = False,
) -> list[DuplicateGroup]:
    """Find byte-identical files using size prefiltering and SHA-256."""
    root_path = Path(root)
    effective_min = 0 if include_empty else max(1, min_size)
    by_size: dict[int, list[Path]] = {}
    for path in root_path.rglob("*"):
        if not path.is_file():
            continue
        size = path.stat().st_size
        if size < effective_min:
            continue
        by_size.setdefault(size, []).append(path)

    groups: list[DuplicateGroup] = []
    for size, candidates in by_size.items():
        if len(candidates) < 2:
            continue
        by_digest: dict[str, list[Path]] = {}
        for path in candidates:
            by_digest.setdefault(file_sha256(path), []).append(path)
        for digest, paths in by_digest.items():
            if len(paths) >= 2:
                groups.append(
                    DuplicateGroup(size=size, sha256=digest, paths=sorted(paths, key=str))
                )
    groups.sort(key=lambda group: (-group.wasted_bytes, group.sha256))
    return groups

"""smart_fdir: filesystem search, Chinese fuzzy filenames and duplicate detection."""
from .core import (
    DuplicateGroup,
    SearchHit,
    find_duplicates,
    fuzzy_score,
    fuzzy_search,
    normalize_text,
    search,
)

__all__ = [
    "DuplicateGroup",
    "SearchHit",
    "find_duplicates",
    "fuzzy_score",
    "fuzzy_search",
    "normalize_text",
    "search",
]
__version__ = "1.0.0"

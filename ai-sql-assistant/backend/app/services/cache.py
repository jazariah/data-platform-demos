"""
Simple Semantic Cache (optional)
----------------------------------
Caches question → SQL mappings by normalized question text.

Educational note: Production systems use embedding similarity;
this demo uses exact normalized string match for simplicity.
"""

import hashlib
import json
import time
from pathlib import Path
from typing import Dict, Optional, Tuple

from app.config import get_settings

# In-memory cache with optional disk persistence
_memory_cache: Dict[str, Tuple[str, float]] = {}
CACHE_FILE = Path("data/query_cache.json")


def _normalize(question: str) -> str:
    """Lowercase, strip punctuation — crude normalization."""
    return " ".join(question.lower().split())


def _cache_key(question: str) -> str:
    return hashlib.sha256(_normalize(question).encode()).hexdigest()[:16]


def _load_disk_cache() -> None:
    if CACHE_FILE.exists():
        try:
            data = json.loads(CACHE_FILE.read_text())
            for k, v in data.items():
                _memory_cache[k] = (v["sql"], v.get("ts", 0))
        except (json.JSONDecodeError, KeyError):
            pass


def _save_disk_cache() -> None:
    CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
    data = {k: {"sql": v[0], "ts": v[1]} for k, v in _memory_cache.items()}
    CACHE_FILE.write_text(json.dumps(data, indent=2))


def get_cached_sql(question: str) -> Optional[str]:
    """Return cached SQL if question was asked before."""
    settings = get_settings()
    if not settings.enable_semantic_cache:
        return None

    if not _memory_cache:
        _load_disk_cache()

    key = _cache_key(question)
    entry = _memory_cache.get(key)
    return entry[0] if entry else None


def set_cached_sql(question: str, sql: str) -> None:
    """Store successful question → SQL mapping."""
    settings = get_settings()
    if not settings.enable_semantic_cache:
        return

    key = _cache_key(question)
    _memory_cache[key] = (sql, time.time())
    _save_disk_cache()

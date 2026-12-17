"""Sharded per-season Gzip runtime store with bounded thread-safe LRU lazy loading."""
from __future__ import annotations

import collections.abc
import gc
import gzip
import json
import os
import threading
from collections import OrderedDict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_RUNTIME_DIR = ROOT / 'data/runtime'


def runtime_dir() -> Path:
    custom = (os.environ.get('ROUND_RUNTIME_DIR') or '').strip()
    return Path(custom) if custom else DEFAULT_RUNTIME_DIR


def has_runtime_store(base_dir: Path | None = None) -> bool:
    d = base_dir or runtime_dir()
    return (d / 'meta.json').is_file()


def _max_loaded_seasons() -> int:
    try:
        return max(1, int(os.environ.get('ROUND_MAX_LOADED_SEASONS', '2')))
    except ValueError:
        return 2


def _relink_event_players(season_obj: dict) -> dict:
    """Re-link events[*].players from players[*].events using shallow references."""
    by_event: dict[str, list[dict]] = {}
    for p in season_obj.get('players', []):
        pname = p.get('name', '')
        for rec in p.get('events', []):
            ev_name = rec.get('event')
            if ev_name:
                # Lightweight shallow dict sharing all values with rec
                by_event.setdefault(ev_name, []).append({**rec, 'name': pname})
    for ev in season_obj.get('events', []):
        if not ev.get('players'):
            ev['players'] = by_event.get(ev.get('name', ''), [])
    return season_obj


class LazySeasonsDict(collections.abc.Mapping):
    """Mapping[year -> full season dict] backed by per-year .json.gz with bounded LRU."""

    def __init__(self, base_dir: Path, years: list[str], sticky_year: str = '2026'):
        self._dir = base_dir
        self._years = list(years)
        self._year_set = set(self._years)
        self._sticky = sticky_year if sticky_year in self._year_set else (self._years[-1] if self._years else '')
        self._cache: OrderedDict[str, dict] = OrderedDict()
        self._lock = threading.RLock()

    def __len__(self) -> int:
        return len(self._years)

    def __iter__(self):
        return iter(self._years)

    def __contains__(self, key: object) -> bool:
        return str(key) in self._year_set

    def loaded_years(self) -> list[str]:
        with self._lock:
            return list(self._cache.keys())

    def clear_cache(self) -> None:
        with self._lock:
            self._cache.clear()
            gc.collect(0)

    def _evict_if_needed(self) -> bool:
        cap = _max_loaded_seasons()
        did_evict = False
        while len(self._cache) > cap:
            evicted = False
            for k in list(self._cache.keys()):
                if k != self._sticky:
                    del self._cache[k]
                    evicted = True
                    did_evict = True
                    break
            if not evicted:
                self._cache.popitem(last=False)
                did_evict = True
        if did_evict:
            gc.collect()
        return did_evict

    def __getitem__(self, key: str) -> dict:
        y = str(key)
        if y not in self._year_set:
            raise KeyError(key)
        with self._lock:
            cached = self._cache.get(y)
            if cached is not None:
                self._cache.move_to_end(y)
                return cached
        path = self._dir / 'seasons' / f'{y}.json.gz'
        with gzip.open(path, 'rb') as fh:
            season_obj = json.loads(fh.read().decode('utf-8'))
        _relink_event_players(season_obj)
        with self._lock:
            existing = self._cache.get(y)
            if existing is not None:
                self._cache.move_to_end(y)
                return existing
            self._cache[y] = season_obj
            self._cache.move_to_end(y)
            self._evict_if_needed()
            return season_obj


class LazyRoleSeasonsDict(collections.abc.Mapping):
    """Mapping[year -> role season dict] backed by per-year roles/<year>.json.gz with bounded LRU."""

    def __init__(self, base_dir: Path, years: list[str], role_season_meta: dict[str, dict], sticky_year: str = '2026'):
        self._dir = base_dir
        self._years = list(years)
        self._year_set = set(self._years)
        self._meta = role_season_meta
        self._sticky = sticky_year if sticky_year in self._year_set else (self._years[-1] if self._years else '')
        self._cache: OrderedDict[str, dict] = OrderedDict()
        self._lock = threading.RLock()

    def __len__(self) -> int:
        return len(self._years)

    def __iter__(self):
        return iter(self._years)

    def __contains__(self, key: object) -> bool:
        return str(key) in self._year_set

    def season_meta(self, year: str) -> dict:
        return self._meta.get(str(year), {})

    def loaded_years(self) -> list[str]:
        with self._lock:
            return list(self._cache.keys())

    def clear_cache(self) -> None:
        with self._lock:
            self._cache.clear()
            gc.collect(0)

    def _evict_if_needed(self) -> None:
        cap = _max_loaded_seasons()
        while len(self._cache) > cap:
            evicted = False
            for k in list(self._cache.keys()):
                if k != self._sticky:
                    del self._cache[k]
                    evicted = True
                    break
            if not evicted:
                self._cache.popitem(last=False)

    def __getitem__(self, key: str) -> dict:
        y = str(key)
        if y not in self._year_set:
            raise KeyError(key)
        with self._lock:
            cached = self._cache.get(y)
            if cached is not None:
                self._cache.move_to_end(y)
                return cached
        path = self._dir / 'roles' / f'{y}.json.gz'
        with gzip.open(path, 'rb') as fh:
            obj = json.loads(fh.read().decode('utf-8'))
        with self._lock:
            existing = self._cache.get(y)
            if existing is not None:
                self._cache.move_to_end(y)
                return existing
            self._cache[y] = obj
            self._cache.move_to_end(y)
            self._evict_if_needed()
            return obj


_LOCK = threading.RLock()
_META_CACHE: tuple[str, dict] | None = None
_DATA_SINGLETON: tuple[str, dict] | None = None
_ROLE_SINGLETON: tuple[str, dict] | None = None


def _load_meta(base_dir: Path | None = None) -> dict | None:
    global _META_CACHE
    d = (base_dir or runtime_dir()).resolve()
    key = str(d)
    with _LOCK:
        if _META_CACHE is not None and _META_CACHE[0] == key:
            return _META_CACHE[1]
        meta_path = d / 'meta.json'
        if not meta_path.is_file():
            return None
        obj = json.loads(meta_path.read_text(encoding='utf-8'))
        _META_CACHE = (key, obj)
        return obj


def load_runtime_data(base_dir: Path | None = None) -> dict:
    global _DATA_SINGLETON
    d = (base_dir or runtime_dir()).resolve()
    key = str(d)
    with _LOCK:
        if _DATA_SINGLETON is not None and _DATA_SINGLETON[0] == key:
            return _DATA_SINGLETON[1]
        meta = _load_meta(d)
        if meta is not None:
            years = meta['years']
            data = {
                'meta': meta['meta'],
                'seasons': LazySeasonsDict(d, years, sticky_year='2026'),
            }
            _DATA_SINGLETON = (key, data)
            return data
    # Fallback to monolith historical.json
    return json.loads((ROOT / 'data/historical.json').read_text(encoding='utf-8'))


def load_runtime_role_report(base_dir: Path | None = None) -> dict:
    global _ROLE_SINGLETON
    d = (base_dir or runtime_dir()).resolve()
    key = str(d)
    with _LOCK:
        if _ROLE_SINGLETON is not None and _ROLE_SINGLETON[0] == key:
            return _ROLE_SINGLETON[1]
        meta = _load_meta(d)
        if meta is not None and 'role_meta' in meta:
            rm = meta['role_meta']
            years = rm.get('years') or meta['years']
            report = {
                **{k: v for k, v in rm.items() if k not in ('years', 'season_meta')},
                'seasons': LazyRoleSeasonsDict(d, years, rm.get('season_meta', {}), sticky_year='2026'),
            }
            _ROLE_SINGLETON = (key, report)
            return report
    return json.loads((ROOT / 'data/role-report.json').read_text(encoding='utf-8'))


def get_compact_season(year: str, base_dir: Path | None = None) -> dict | None:
    meta = _load_meta(base_dir)
    if meta is None:
        return None
    return (meta.get('compact_seasons') or {}).get(str(year))


def get_role_season_meta(year: str, base_dir: Path | None = None) -> dict | None:
    meta = _load_meta(base_dir)
    if meta is None:
        return None
    return ((meta.get('role_meta') or {}).get('season_meta') or {}).get(str(year))


def get_prebuilt_season_gzip(year: str, base_dir: Path | None = None) -> bytes | None:
    d = (base_dir or runtime_dir()).resolve()
    path = d / 'api' / f'season_{year}.json.gz'
    if path.is_file():
        return path.read_bytes()
    return None


def clear_caches() -> None:
    global _META_CACHE, _DATA_SINGLETON, _ROLE_SINGLETON
    with _LOCK:
        if _DATA_SINGLETON is not None and isinstance(_DATA_SINGLETON[1].get('seasons'), LazySeasonsDict):
            _DATA_SINGLETON[1]['seasons'].clear_cache()
        if _ROLE_SINGLETON is not None and isinstance(_ROLE_SINGLETON[1].get('seasons'), LazyRoleSeasonsDict):
            _ROLE_SINGLETON[1]['seasons'].clear_cache()
        _META_CACHE = None
        _DATA_SINGLETON = None
        _ROLE_SINGLETON = None
        gc.collect()

"""Build sharded per-season Gzip runtime store under data/runtime/ for low-RAM cloud delivery."""
from __future__ import annotations

import gzip
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUNTIME_DIR = ROOT / 'data/runtime'

_EV_DUP_KEYS = {
    'player_id', 'source_player_id', 'tier', 'source_weight',
    'period_start', 'period_end', 'event_zh', 'hltv_event_id',
}
_ROLE_DROP_KEYS = {
    'reference_archetype', 'ward_cluster', 'kmeans_cluster',
    'pca_x', 'pca_y', 'cluster_id', 'source_status',
    'source_label', 'measured_demo_metrics',
}


def _strip_nulls(obj):
    if isinstance(obj, dict):
        return {k: _strip_nulls(v) for k, v in obj.items() if v is not None}
    if isinstance(obj, list):
        return [_strip_nulls(x) for x in obj]
    return obj


def _write_gz_json(path: Path, obj) -> int:
    raw = json.dumps(obj, ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode('utf-8')
    gz = gzip.compress(raw, compresslevel=6)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(gz)
    return len(gz)


def _build_slim_season(sv: dict, rv: dict) -> dict:
    role_map = {
        rp['id']: (rp.get('role_short') or rp.get('role_name'))
        for rp in rv.get('players', [])
    }
    events = []
    for e in sv.get('events', []):
        ec = {k: v for k, v in e.items() if k != 'players' and v is not None}
        ec['player_count'] = len(e.get('players', []))
        ec['teams'] = sorted({p.get('team') for p in e.get('players', []) if p.get('team')})
        ec['players'] = []
        events.append(ec)
    players = []
    for idx, p in enumerate(sv.get('players', [])):
        is_top = (
            idx < 35
            or (p.get('official_rank') is not None)
            or (p.get('weighted_honor_score') or 0) > 0
            or p.get('id') in ('donk', 'zywoo', 'm0nesy', 'ropz', 'sh1ro', 'niko', 'jl', 'b1t', 'flamez', 'w0nderful')
        )
        if is_top:
            pc = {k: _strip_nulls(v) for k, v in p.items() if k not in ('rating_note', 'events') and v is not None}
            pc['events'] = [
                {k: v for k, v in r.items() if k not in _EV_DUP_KEYS and v is not None}
                for r in p.get('events', [])
            ]
        else:
            ev_list = p.get('events') or []
            team = p.get('team') or (ev_list[0].get('team') if ev_list else None) or (p.get('career_profile') or {}).get('current_team')
            pc = {
                'id': p['id'],
                'name': p['name'],
                'maps': p.get('maps', 0),
                'rating_estimate': p.get('rating_estimate'),
                'mvp': p.get('mvp', 0),
                'evp': p.get('evp', 0),
                'event_count': len(ev_list),
                'events': [
                    {
                        k: v for k, v in r.items()
                        if k in ('event', 'rating', 'maps', 'adr', 'kpr', 'award', 'award_raw', 'team', 'team_place', 'perf_score', 'weighted_points', 'source_file', 'sheet', 'row', 'source_url')
                        and v is not None
                    }
                    for r in ev_list
                ],
            }
            if team:
                pc['team'] = team
            if p.get('opponents'):
                pc['opponents'] = _strip_nulls(p['opponents'])
            if p.get('side_splits'):
                pc['side_splits'] = _strip_nulls(p['side_splits'])
            if p.get('map_pool'):
                pc['map_pool'] = [
                    {k: m[k] for k in ('map', 'rating', 'maps_est', 'rounds', 'ct_rating', 't_rating', 'kd', 'adr', 'kast', 'source_file', 'row') if m.get(k) is not None}
                    for m in p['map_pool']
                ]
            if p.get('playstyle_measured'):
                pc['playstyle_measured'] = _strip_nulls(p['playstyle_measured'])
            if p.get('identity_status') == 'ambiguous_name_split':
                pc['identity_status'] = p['identity_status']
                pc['source_ids'] = p.get('source_ids', [])
        if role_map.get(p['id']) and 'role_short' not in pc:
            pc['role_short'] = role_map[p['id']]
        players.append(pc)
    return {
        **{k: v for k, v in sv.items() if k not in ('players', 'events')},
        '_hydrate_events': True,
        'players': players,
        'events': events,
    }


def _build_compact_season(sv: dict, rv: dict) -> dict:
    role_map = {
        rp['id']: (rp.get('role_short') or rp.get('role_name'))
        for rp in rv.get('players', [])
    }
    events = []
    for e in sv.get('events', []):
        ec = {k: v for k, v in e.items() if k != 'players' and v is not None}
        ec['player_count'] = len(e.get('players', []))
        ec['teams'] = sorted({p.get('team') for p in e.get('players', []) if p.get('team')})
        ec['players'] = []
        events.append(ec)
    players = []
    for p in sv.get('players', []):
        ev_list = p.get('events') or []
        team = p.get('team') or (ev_list[0].get('team') if ev_list else None) or (p.get('career_profile') or {}).get('current_team')
        item = {
            'id': p['id'],
            'name': p['name'],
            'maps': p.get('maps', 0),
            'rating_estimate': p.get('rating_estimate'),
            'mvp': p.get('mvp', 0),
            'evp': p.get('evp', 0),
            'event_count': len(ev_list),
            'events': [],
        }
        if team:
            item['team'] = team
        if p.get('official_rank') is not None:
            item['official_rank'] = p['official_rank']
            if p.get('multi_tier_benchmarks'):
                item['multi_tier_benchmarks'] = _strip_nulls(p['multi_tier_benchmarks'])
        if p.get('weighted_honor_score') is not None:
            item['weighted_honor_score'] = p['weighted_honor_score']
        if p.get('identity_status') == 'ambiguous_name_split':
            item['identity_status'] = p['identity_status']
            item['source_ids'] = p.get('source_ids', [])
        ss = p.get('side_splits') or {}
        if ss.get('ct_side') and ss['ct_side'].get('rating') is not None:
            item['side_splits'] = {
                'ct_side': {'rating': ss['ct_side']['rating']},
                't_side': {'rating': (ss.get('t_side') or {}).get('rating')},
            }
        if role_map.get(p['id']):
            item['role_short'] = role_map[p['id']]
        players.append(item)
    compact = {
        '_partial_season': True,
        'rows': sv.get('rows', 0),
        'raw_source_events': sv.get('raw_source_events'),
        'players': players,
        'events': events,
    }
    if sv.get('official_top20_reveals'):
        compact['official_top20_reveals'] = sv['official_top20_reveals']
    return compact


def _build_slim_role_season(rv: dict) -> dict:
    return {
        **{k: v for k, v in rv.items() if k != 'players'},
        'players': [{k: v for k, v in p.items() if k not in _ROLE_DROP_KEYS} for p in rv.get('players', [])],
    }


def build() -> dict:
    hist = json.loads((ROOT / 'data/historical.json').read_text(encoding='utf-8'))
    role_rep = json.loads((ROOT / 'data/role-report.json').read_text(encoding='utf-8'))

    years = sorted(hist['seasons'].keys())
    compact_seasons = {}
    role_season_meta = {}
    total_bytes = 0

    for y in years:
        sv = hist['seasons'][y]
        rv = (role_rep.get('seasons') or {}).get(y, {})

        # 1. Compact summary for bootstrap
        compact_seasons[y] = _build_compact_season(sv, rv)
        role_season_meta[y] = {k: v for k, v in rv.items() if k != 'players'}

        # 2. Deduplicated per-year full season (strip duplicated events[*].players)
        dedup_events = []
        for e in sv.get('events', []):
            ec = {k: v for k, v in e.items() if k != 'players'}
            ec['player_count'] = len(e.get('players', []))
            ec['teams'] = sorted({p.get('team') for p in e.get('players', []) if p.get('team')})
            ec['players'] = []
            dedup_events.append(ec)
        season_shard = {**sv, 'events': dedup_events}
        total_bytes += _write_gz_json(RUNTIME_DIR / 'seasons' / f'{y}.json.gz', season_shard)

        # 3. Per-year role season
        total_bytes += _write_gz_json(RUNTIME_DIR / 'roles' / f'{y}.json.gz', rv)

        # 4. Prebuilt /api/season?year=<y> gzipped response
        api_payload = {
            'year': y,
            'season': _build_slim_season(sv, rv),
            'role_season': _build_slim_role_season(rv),
        }
        total_bytes += _write_gz_json(RUNTIME_DIR / 'api' / f'season_{y}.json.gz', api_payload)

    meta_obj = {
        'version': 1,
        'meta': hist.get('meta', {}),
        'years': years,
        'compact_seasons': compact_seasons,
        'role_meta': {
            **{k: v for k, v in role_rep.items() if k != 'seasons'},
            'years': sorted((role_rep.get('seasons') or {}).keys()),
            'season_meta': role_season_meta,
        },
    }
    meta_path = RUNTIME_DIR / 'meta.json'
    meta_path.parent.mkdir(parents=True, exist_ok=True)
    meta_bytes = json.dumps(meta_obj, ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode('utf-8')
    meta_path.write_bytes(meta_bytes)
    total_bytes += len(meta_bytes)

    summary = {
        'years': len(years),
        'meta_bytes': len(meta_bytes),
        'total_runtime_bytes': total_bytes,
        'total_runtime_mb': round(total_bytes / 1048576, 2),
    }
    print('BUILT_RUNTIME_STORE:', json.dumps(summary))
    return summary


if __name__ == '__main__':
    build()

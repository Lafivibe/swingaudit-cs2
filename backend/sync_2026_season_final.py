"""Sync 2026 final 5 completed CS2 tournaments (Oct 14 – Dec 13, 2026) idempotently.

Sources: HLTV event archives & official MVP/EVP announcements, Liquipedia, Skin.Club,
Fragster, Strafe, Escorenews (verified 2026-12-17). Never fabricates unannounced awards
(PGL Major Singapore 2026 official HLTV EVPs remain pending as of 2026-12-17).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT / 'backend'
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from train_model import compute_player_honor_breakdown, load_weights_config

LATE_2026_EVENTS = [
    {
        'id': 'thunderpick-wc-2026',
        'name': 'Thunderpick World Championship 2026',
        'name_zh': 'Thunderpick世界锦标赛',
        'tier': '大型赛事',
        'weight': 0.40,
        'weight_label': '40.00%',
        'period_start': '2026-10-14',
        'period_end': '2026-10-18',
        'hltv_event_id': 8932,
        'source_url': 'https://www.hltv.org/events/8932/thunderpick-world-championship-2026',
        'winner': 'FURIA',
        'runner_up': 'BetBoom Team',
        'mvp': 'KSCERATO',
        'records': [
            # (player_id, team, rating, maps, kpr, dpr, adr, award, team_place, note)
            ('kscerato', 'FURIA', 1.34, 12, 0.75, 0.56, None, 'MVP', '冠军', None),
            ('magnojez', 'BetBoom Team', 1.22, 12, 0.83, 0.58, None, 'EVP', '亚军', '地图数按战队完赛参考值标注'),
        ],
    },
    {
        'id': 'pgl-masters-bucharest-2026',
        'name': 'PGL Masters Bucharest 2026',
        'name_zh': 'PGL布加勒斯特大师赛',
        'tier': '精英赛',
        'weight': 0.70,
        'weight_label': '70.00%',
        'period_start': '2026-10-24',
        'period_end': '2026-10-31',
        'hltv_event_id': 8050,
        'source_url': 'https://www.hltv.org/events/8050/pgl-masters-bucharest-2026',
        'winner': 'FURIA',
        'runner_up': 'Nemiga Gaming',
        'mvp': 'YEKINDAR',
        'records': [
            ('yekindar', 'FURIA', 1.27, 21, 0.78, 0.66, None, 'MVP', '冠军', None),
            ('zorte', 'BetBoom Team', 1.31, 9, 0.84, 0.55, None, 'EVP', '八强', None),
            ('zywoo', 'Vitality', 1.27, 16, 0.78, 0.64, None, 'EVP', '四强', None),
            ('pr', 'MOUZ', 1.19, 17, 0.74, 0.60, None, 'EVP', '四强', None),
            ('molodoy', 'FURIA', 1.18, 21, 0.74, 0.56, None, 'EVP', '冠军', None),
            ('syph0', 'Nemiga Gaming', 1.15, 19, 0.68, 0.65, None, 'EVP', '亚军', None),
        ],
    },
    {
        'id': 'iem-beijing-2026',
        'name': 'IEM Beijing 2026',
        'name_zh': 'IEM北京',
        'tier': '精英赛',
        'weight': 0.725,
        'weight_label': '72.50%',
        'period_start': '2026-11-02',
        'period_end': '2026-11-08',
        'hltv_event_id': 8245,
        'source_url': 'https://www.hltv.org/events/8245/iem-beijing-2026',
        'winner': 'MOUZ',
        'runner_up': 'The MongolZ',
        'mvp': 'xertioN',
        'records': [
            ('xertion', 'MOUZ', 1.28, 11, 0.79, 0.60, None, 'MVP', '冠军', None),
            ('w0nderful', 'Natus Vincere', 1.42, 17, 0.88, 0.56, None, 'EVP', '四强', None),
            ('torzsi', 'MOUZ', 1.33, 11, 0.76, 0.43, None, 'EVP', '冠军', None),
            ('spinx', 'MOUZ', 1.33, 11, 0.80, 0.55, None, 'EVP', '冠军', None),
            ('b1t', 'Natus Vincere', 1.29, 17, 0.76, 0.58, None, 'EVP', '四强', None),
            ('xelex', 'MOUZ', 1.20, 11, 0.71, 0.57, None, 'EVP', '冠军', None),
            ('techno', 'The MongolZ', 1.18, 13, 0.70, 0.64, None, 'EVP', '亚军', None),
            ('pr', 'MOUZ', 1.18, 11, 0.70, 0.53, None, 'EVP', '冠军', None),
            ('kyousuke', 'Falcons', 1.30, 10, None, None, None, '无', '八强', None),
            ('m0nesy', 'Falcons', 1.13, 10, None, None, None, '无', '八强', None),
            ('niko', 'Falcons', 1.04, 10, None, None, None, '无', '八强', None),
            ('molodoy', 'FURIA', 1.11, 12, None, None, None, '无', '八强', '地图数按战队完赛总图数参考'),
            ('kscerato', 'FURIA', 1.08, 12, None, None, None, '无', '八强', None),
            ('yekindar', 'FURIA', 1.07, 12, None, None, None, '无', '八强', None),
            ('im', 'Natus Vincere', 0.97, 17, None, None, None, '无', '四强', None),
        ],
    },
    {
        'id': 'blast-rivals-hong-kong-2026',
        'name': 'BLAST Rivals Hong Kong 2026',
        'name_zh': 'BLAST香港对抗赛S2',
        'tier': '大型赛事',
        'weight': 0.625,
        'weight_label': '62.50%',
        'period_start': '2026-11-11',
        'period_end': '2026-11-15',
        'hltv_event_id': 8251,
        'source_url': 'https://www.hltv.org/events/8251/blast-rivals-2026-season-2',
        'winner': 'FURIA',
        'runner_up': 'Team Spirit',
        'mvp': 'KSCERATO',
        'records': [
            ('kscerato', 'FURIA', 1.55, 10, 0.88, 0.55, None, 'MVP', '冠军', None),
            ('ropz', 'Vitality', 1.32, 7, 0.82, 0.60, None, 'EVP', '八强', None),
            ('molodoy', 'FURIA', 1.29, 10, 0.80, 0.57, None, 'EVP', '冠军', None),
            ('donk', 'Spirit', 1.29, 11, 0.88, 0.68, None, 'EVP', '亚军', None),
            ('m0nesy', 'Falcons', 1.24, 9, 0.76, 0.56, None, 'EVP', '四强', None),
            ('flamez', 'Vitality', 1.22, 7, None, None, None, '无', '八强', None),
            ('kyousuke', 'Falcons', 1.12, 9, None, None, None, '无', '四强', None),
            ('sh1ro', 'Spirit', 1.11, 11, None, None, None, '无', '亚军', None),
            ('spinx', 'MOUZ', 1.08, 10, None, None, None, '无', '四强', None),
            ('xertion', 'MOUZ', 1.07, 10, None, None, None, '无', '四强', None),
            ('yuurih', 'FURIA', 1.04, 10, None, None, None, '无', '冠军', None),
            ('niko', 'Falcons', 1.03, 9, None, None, None, '无', '四强', None),
            ('yekindar', 'FURIA', 1.01, 10, None, None, None, '无', '冠军', None),
            ('torzsi', 'MOUZ', 0.96, 10, None, None, None, '无', '四强', None),
            ('zywoo', 'Vitality', 0.91, 7, None, None, None, '无', '八强', None),
        ],
    },
    {
        'id': 'pgl-major-singapore-2026',
        'name': 'PGL Major Singapore 2026',
        'name_zh': 'PGL新加坡MAJOR',
        'tier': 'Major',
        'weight': 1.00,
        'weight_label': '100.00%',
        'period_start': '2026-11-24',
        'period_end': '2026-12-13',
        'hltv_event_id': 8315,
        'source_url': 'https://www.hltv.org/events/8315/pgl-major-singapore-2026',
        'winner': 'FURIA',
        'runner_up': 'Natus Vincere',
        'mvp': 'molodoy',
        'official_evp_pending': True,
        'records': [
            ('molodoy', 'FURIA', 1.44, 16, 0.94, None, None, 'MVP', '冠军', '总决赛 1.52 Rating (77-40, 97.8 ADR)'),
            ('kscerato', 'FURIA', 1.34, 16, None, None, None, '无', '冠军', '截至 2026-12-17 HLTV 尚未公布本届 Major 官方 EVP'),
            ('fallen', 'FURIA', 1.07, 16, 0.67, 0.65, None, '无', '冠军', None),
            ('yuurih', 'FURIA', 0.98, 16, 0.58, 0.53, None, '无', '冠军', None),
            ('yekindar', 'FURIA', 0.98, 16, 0.64, 0.73, None, '无', '冠军', None),
            ('w0nderful', 'Natus Vincere', 1.18, 20, None, None, None, '无', '亚军', None),
            ('b1t', 'Natus Vincere', 1.16, 20, 0.71, 0.63, None, '无', '亚军', None),
            ('makazze', 'Natus Vincere', 1.14, 20, 0.72, 0.69, None, '无', '亚军', '总决赛 1.13 Rating'),
            ('im', 'Natus Vincere', 1.02, 20, 0.68, 0.71, None, '无', '亚军', None),
            ('heavygod', 'G2 Esports', 1.23, 17, None, None, None, '无', '四强', None),
            ('zywoo', 'Vitality', 1.43, 12, None, None, None, '无', '八强', None),
            ('ropz', 'Vitality', 1.22, 12, None, None, None, '无', '八强', None),
            ('flamez', 'Vitality', 1.09, 12, 0.67, 0.70, None, '无', '八强', None),
            ('donk', 'Spirit', 1.24, 15, None, None, 89.5, '无', '八强', None),
            ('sh1ro', 'Spirit', 1.05, 15, 0.72, 0.59, None, '无', '八强', None),
            ('spinx', 'MOUZ', 1.19, 14, None, None, None, '无', '小组淘汰', None),
            ('xertion', 'MOUZ', 1.03, 14, 0.69, 0.70, None, '无', '小组淘汰', None),
            ('torzsi', 'MOUZ', 0.82, 14, None, None, None, '无', '小组淘汰', None),
            ('m0nesy', 'Falcons', 1.39, 10, None, None, None, '无', '小组淘汰', None),
            ('kyousuke', 'Falcons', 1.09, 10, None, None, None, '无', '小组淘汰', None),
            ('niko', 'Falcons', 0.96, 10, None, None, None, '无', '小组淘汰', None),
        ],
    },
]

SINGAPORE_GRAND_FINALS = {
    'molodoy': {'event': 'PGL Major Singapore 2026', 'year': 2026, 'maps': 4, 'rating': 1.52, 'adr': 97.8, 'team': 'FURIA', 'result': '冠军 (3-1 NAVI)', 'source_file': 'sync_2026_season_final.json', 'source_url': 'https://www.hltv.org/news/46244/molodoy-claims-pgl-major-singapore-mvp-medal'},
    'makazze': {'event': 'PGL Major Singapore 2026', 'year': 2026, 'maps': 4, 'rating': 1.13, 'team': 'Natus Vincere', 'result': '亚军 (1-3 FURIA)', 'source_file': 'sync_2026_season_final.json', 'source_url': 'https://www.hltv.org/events/8315/pgl-major-singapore-2026'},
}


def compute_event_points(rating: float, maps: int, award: str, place: str, weight: float, cfg: dict) -> tuple[float, float]:
    aw_p = float(cfg['award_points'].get(award, 0.0))
    pl_p = float(cfg['placement_points'].get(place, 0.0))
    perf_cfg = cfg['performance_bonus']
    map_factor = min(1.0, float(maps) / float(perf_cfg.get('full_sample_maps', 10.0)))
    pf_p = max(0.0, float(rating) - float(perf_cfg.get('baseline_rating', 1.05))) * float(perf_cfg.get('multiplier', 10.0)) * map_factor
    raw = round(aw_p + pl_p + pf_p, 2)
    return raw, round(raw * float(weight), 2)


def main():
    hist_path = ROOT / 'data/historical.json'
    hist = json.loads(hist_path.read_text(encoding='utf-8'))
    cfg = load_weights_config()
    s26 = hist['seasons']['2026']

    late_event_names = {e['name'] for e in LATE_2026_EVENTS}
    players_by_id = {p['id']: p for p in s26['players']}

    # Idempotently strip prior records for the 5 late-2026 events
    for p in s26['players']:
        p['events'] = [r for r in p.get('events', []) if r.get('event') not in late_event_names]
        if p.get('major_finals'):
            p['major_finals'] = [m for m in p['major_finals'] if m.get('event') != 'PGL Major Singapore 2026']
        p['official_rank'] = None

    # Preserve existing 19 events (excluding any prior copies of the 5 late events)
    existing_events = [e for e in s26.get('events', []) if e.get('name') not in late_event_names]

    max_row = max((int(r.get('row') or 0) for p in s26['players'] for r in p.get('events', [])), default=1)
    modified_pids: set[str] = set()
    new_event_objs = []

    for ev_spec in LATE_2026_EVENTS:
        ev_players_list = []
        for pid, team, rating, maps, kpr, dpr, adr, award, place, note in ev_spec['records']:
            p = players_by_id.get(pid)
            if p is None:
                raise KeyError(f'2026 player not found in historical.json: {pid}')
            sid0 = int(p['source_ids'][0]) if p.get('source_ids') else (abs(hash(pid)) % 90000 + 10000)
            max_row += 1
            perf_score, weighted_pts = compute_event_points(rating, maps, award, place, ev_spec['weight'], cfg)
            rec = {
                'player_id': pid,
                'source_player_id': sid0,
                'event': ev_spec['name'],
                'event_zh': ev_spec['name_zh'],
                'rating': rating,
                'maps': maps,
                'adr': adr,
                'kpr': kpr,
                'dpr': dpr,
                'kast': None,
                'award': award,
                'award_raw': award,
                'award_order': 1 if award == 'MVP' else (2 if award == 'EVP' else 0),
                'perf_score': perf_score,
                'weighted_points': weighted_pts,
                'team': team,
                'team_place': place,
                'tier': ev_spec['tier'],
                'source_weight': ev_spec['weight'],
                'row': max_row,
                'sheet': 'sync_2026_season_final',
                'source_file': 'sync_2026_season_final.json',
                'source_url': ev_spec['source_url'],
                'hltv_event_id': ev_spec['hltv_event_id'],
                'rating_version': 'Rating 3.0 (HLTV Official 2026-10–12 Sync)',
                'period_start': ev_spec['period_start'],
                'period_end': ev_spec['period_end'],
            }
            if note:
                rec['note'] = note
            p['events'].append(rec)
            ev_players_list.append({**rec, 'name': p['name']})
            modified_pids.add(pid)

        ev_obj = {
            'name': ev_spec['name'],
            'name_zh': ev_spec['name_zh'],
            'tier': ev_spec['tier'],
            'weight': ev_spec['weight'],
            'weight_label': ev_spec['weight_label'],
            'year': 2026,
            'period_start': ev_spec['period_start'],
            'period_end': ev_spec['period_end'],
            'hltv_event_id': ev_spec['hltv_event_id'],
            'source_url': ev_spec['source_url'],
            'winner': ev_spec['winner'],
            'runner_up': ev_spec['runner_up'],
            'mvp': ev_spec['mvp'],
            'players': ev_players_list,
        }
        if ev_spec.get('official_evp_pending'):
            ev_obj['official_evp_pending'] = True
        new_event_objs.append(ev_obj)

    for pid, gf_rec in SINGAPORE_GRAND_FINALS.items():
        if pid in players_by_id:
            players_by_id[pid].setdefault('major_finals', []).append(gf_rec)

    # Re-aggregate all modified players transparently
    for pid in modified_pids:
        p = players_by_id[pid]
        valid = [r for r in p['events'] if isinstance(r.get('rating'), (int, float)) and (r.get('maps') or 0) > 0]
        total_maps = sum(int(r['maps']) for r in valid)
        weighted_rat = round(sum(float(r['rating']) * int(r['maps']) for r in valid) / total_maps, 4) if total_maps else None
        mvp_cnt = sum(1 for r in valid if r.get('award') == 'MVP')
        evp_cnt = sum(1 for r in valid if r.get('award') == 'EVP')
        breakdown = compute_player_honor_breakdown(p, cfg)

        p['maps'] = total_maps
        p['rating_estimate'] = weighted_rat
        p['mvp'] = mvp_cnt
        p['evp'] = evp_cnt
        p['weighted_honor_score'] = round(breakdown['raw_honor'], 2)

        # Keep multi_tier_benchmarks['blum_2026']['overall'] in sync with full 2026 season
        mtb = p.get('multi_tier_benchmarks') or {}
        blum = mtb.get('blum_2026')
        if isinstance(blum, dict):
            for bk, bv in blum.items():
                if isinstance(bv, dict) and bk != 'overall':
                    bv.setdefault('as_of', '2026-10-22')
            blum['overall'] = {
                'rating': round(weighted_rat, 2) if weighted_rat is not None else None,
                'maps': total_maps,
                'scope_zh': '2026 全年完赛 24 站加权 Rating 3.0（截至 2026-12-13）',
                'source_file': 'sync_2026_season_final.json',
                'sheet': 'full_2026_reaggregated',
                'row': 1,
                'source_url': 'https://www.hltv.org/events/8315/pgl-major-singapore-2026',
                'as_of': '2026-12-17',
            }
            p['multi_tier_benchmarks'] = mtb
        p['rating_note'] = (
            f"2026 全年完赛实测（截至 2026-12-13 PGL Major Singapore 2026 收官）："
            f"已收录 {len(valid)} 站 {total_maps} 图，加权 Rating {weighted_rat:.2f}，"
            f"{mvp_cnt} MVP / {evp_cnt} EVP，荣誉加权分 {p['weighted_honor_score']:.2f}。"
        )

    # Also ensure non-modified core players have consistent weighted_honor_score if missing
    for p in s26['players']:
        if p['id'] not in modified_pids and p.get('weighted_honor_score') is None and (p.get('mvp') or p.get('evp')):
            p['weighted_honor_score'] = round(compute_player_honor_breakdown(p, cfg)['raw_honor'], 2)

    all_events_2026 = existing_events + new_event_objs
    s26['events'] = all_events_2026
    s26['rows'] = sum(len(p.get('events', [])) for p in s26['players'])
    s26['raw_source_events'] = len(all_events_2026)
    s26['raw_source_rows'] = s26['rows']

    # Rebuild blum_2026_table with full 24 events and updated Top 15 contender snapshot
    top_candidates = sorted(
        [p for p in s26['players'] if (p.get('maps') or 0) >= 30 and p.get('cohort_tier') != 'extended_pro'],
        key=lambda p: (-(p.get('weighted_honor_score') or 0.0), -(p.get('mvp') or 0), -(p.get('rating_estimate') or 0.0)),
    )[:15]
    s26['blum_2026_table'] = {
        'author': '@BLUM. (2026-01–10 基线) + HLTV/Liquipedia 2026 收官五站同步校准',
        'updated_at': '2026-12-17',
        'season_status': 'completed_awaiting_hltv_top20',
        'hltv_top20_reveal_start': '2026-12-23',
        'methodology_note': (
            '前 19 站沿用 @BLUM. 2026-10 校准表；10 月中至 12 月 13 日收官 5 站（Thunderpick WC、PGL Masters Bucharest、'
            'IEM Beijing、BLAST Rivals Hong Kong、PGL Major Singapore）按统一 L1 荣誉与表现权重公式透明重算；'
            '截至 2026-12-17 新加坡 Major 官方 EVP 尚未公布，暂仅计入官方 MVP (molodoy)。'
        ),
        'events': [
            {
                'name': e['name'],
                'name_zh': e.get('name_zh') or e['name'],
                'tier': e.get('tier'),
                'weight': e.get('weight'),
                'weight_label': e.get('weight_label'),
                'period_start': e.get('period_start'),
                'period_end': e.get('period_end'),
                'hltv_event_id': e.get('hltv_event_id'),
                'source_url': e.get('source_url'),
                'winner': e.get('winner'),
                'mvp': e.get('mvp'),
            }
            for e in all_events_2026
        ],
        'top15': [
            {
                'rank': idx,
                'id': p['id'],
                'name': p['name'],
                'team': p.get('team'),
                'maps': p.get('maps'),
                'rating_estimate': p.get('rating_estimate'),
                'mvp': p.get('mvp', 0),
                'evp': p.get('evp', 0),
                'weighted_honor_score': p.get('weighted_honor_score'),
            }
            for idx, p in enumerate(top_candidates, 1)
        ],
        'top10': [
            {
                'rank': idx,
                'id': p['id'],
                'name': p['name'],
                'team': p.get('team'),
                'maps': p.get('maps'),
                'rating_estimate': p.get('rating_estimate'),
                'mvp': p.get('mvp', 0),
                'evp': p.get('evp', 0),
                'weighted_honor_score': p.get('weighted_honor_score'),
            }
            for idx, p in enumerate(top_candidates[:10], 1)
        ],
    }

    hist['meta']['updated_at'] = '2026-12-17'
    hist_path.write_text(json.dumps(hist, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')

    # Update event_weights.json
    ew_path = ROOT / 'data/event_weights.json'
    ew = json.loads(ew_path.read_text(encoding='utf-8'))
    ew['updated_at'] = '2026-12-17'
    ew['blum_2026_event_weights'] = {e['name']: e.get('weight', 0.5) for e in all_events_2026}
    ew_path.write_text(json.dumps(ew, ensure_ascii=False, indent=2), encoding='utf-8')

    # Update integrated_sources.json seasons_summary['2026']
    int_path = ROOT / 'data/integrated_sources.json'
    if int_path.exists():
        int_src = json.loads(int_path.read_text(encoding='utf-8'))
        if 'seasons_summary' in int_src:
            int_src['seasons_summary']['2026'] = {
                'players': len(s26['players']),
                'events': len(s26['events']),
                'rows': s26['rows'],
                'top1_player': top_candidates[0]['name'] if top_candidates else 'ZywOo',
            }
            int_path.write_text(json.dumps(int_src, ensure_ascii=False, indent=2), encoding='utf-8')

    total_rows = sum(s['rows'] for s in hist['seasons'].values())
    print(f'SYNCED_2026_FINAL: events={len(s26["events"])} rows_2026={s26["rows"]} total_rows_15y={total_rows}')
    for key_pid in ('zywoo', 'donk', 'm0nesy', 'kscerato', 'molodoy', 'ropz', 'xertion', 'w0nderful'):
        p = players_by_id[key_pid]
        print(f'  {p["name"]:10s}: maps={p["maps"]:3d} rating={p["rating_estimate"]:.4f} mvp={p["mvp"]} evp={p["evp"]} honor={p.get("weighted_honor_score")}')


if __name__ == '__main__':
    main()

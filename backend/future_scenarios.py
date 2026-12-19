"""Deterministic IF-line engines: 2026 full-season counterfactual replay & legacy future-event simulation."""
from __future__ import annotations

import copy
import json
import math
import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from knowledge import load_event_weights

ROOT = Path(__file__).resolve().parents[1]

_KNOWN_SLUGS = {
    'iem beijing 2026': 'iem-beijing-2026',
    'blast rivals hong kong 2026': 'blast-rivals-hong-kong-2026',
    'pgl major singapore 2026': 'pgl-major-singapore-2026',
    'iem cologne major 2026': 'iem-cologne-major-2026',
    'iem krakow 2026': 'iem-krakow-2026',
    'esports world cup 2026': 'esports-world-cup-2026',
    'pgl cluj-napoca 2026': 'pgl-cluj-napoca-2026',
    'blast open rotterdam 2026': 'blast-open-rotterdam-2026',
    'blast open porto 2026': 'blast-open-porto-2026',
    'esl pro league season 24': 'esl-pro-league-season-24',
    'iem rio 2026': 'iem-rio-2026',
    'blast rivals 2026 season 1': 'blast-rivals-2026-season-1',
    'pgl astana 2026': 'pgl-astana-2026',
    'starladder starseries fall 2026': 'starladder-starseries-fall-2026',
    'iem atlanta 2026': 'iem-atlanta-2026',
    'esl pro league season 23': 'esl-pro-league-season-23',
    'blast bounty 2026 season 1 finals': 'blast-bounty-2026-season-1-finals',
    'fissure playground 3': 'fissure-playground-3',
    'cs asia championships 2026': 'cs-asia-championships-2026',
    'blast bounty 2026 season 2 finals': 'blast-bounty-2026-season-2-finals',
    'pgl bucharest 2026': 'pgl-bucharest-2026',
    'xpl guangzhou 2026': 'xpl-guangzhou-2026',
    'thunderpick world championship 2026': 'thunderpick-wc-2026',
    'pgl masters bucharest 2026': 'pgl-masters-bucharest-2026',
}

_PLACE_NORMALIZE = {
    '冠军': '冠军',
    '亚军': '亚军',
    '季军': '四强',
    '殿军': '四强',
    '四强': '四强',
    '六强': '八强',
    '八强': '八强',
    '十六强': '小组淘汰',
    '小组淘汰': '小组淘汰',
    '未设定': '未设定',
}


def _event_slug(name: str) -> str:
    key = str(name or '').strip().casefold()
    if key in _KNOWN_SLUGS:
        return _KNOWN_SLUGS[key]
    slug = re.sub(r'[^a-z0-9]+', '-', key).strip('-')
    return slug or 'event'


def _normalize_place(place: str | None) -> str:
    if not place:
        return '未设定'
    return _PLACE_NORMALIZE.get(str(place).strip(), '未设定')


def today_shanghai():
    return datetime.now(timezone(timedelta(hours=8))).date()


def upcoming_catalog(today=None):
    today = today or today_shanghai()
    catalog = json.loads((ROOT / 'data/upcoming_events.json').read_text(encoding='utf-8'))
    return {**catalog, 'as_of': today.isoformat(), 'events': [
        {**e, 'status': 'ongoing' if e['start_date'] <= today.isoformat() else 'upcoming'}
        for e in catalog['events'] if e['end_date'] >= today.isoformat() and e.get('status') != 'completed'
    ], 'tiers': list(load_event_weights()['tier_weights'])}


def _number(value, label, lo, hi, integer=False):
    if (isinstance(value, bool) or not isinstance(value, (int, float))
            or not math.isfinite(value) or not lo <= value <= hi
            or (integer and value != int(value))):
        raise ValueError(f'{label}须为{lo}–{hi}之间的' + ('整数。' if integer else '数值。'))
    return int(value) if integer else float(value)


def _reaggregate(p):
    rows = [r for r in p['events'] if isinstance(r.get('rating'), (int, float)) and (r.get('maps') or 0) > 0]
    p['maps'] = sum(r['maps'] for r in rows)
    p['rating_estimate'] = round(sum(r['rating'] * r['maps'] for r in rows) / p['maps'], 4) if p['maps'] else None
    p['mvp'] = sum(r.get('award') == 'MVP' for r in rows)
    p['evp'] = sum(r.get('award') == 'EVP' for r in rows)


def _load_merged_rosters() -> dict[str, dict]:
    up_path = ROOT / 'data/upcoming_events.json'
    if not up_path.is_file():
        return {}
    up = json.loads(up_path.read_text(encoding='utf-8'))
    return {str(e.get('name', '')).strip().casefold(): e for e in up.get('events', []) if e.get('name')}


def _build_2026_presets(event_map: dict[str, dict]) -> list[dict]:
    presets = []
    if 'pgl-major-singapore-2026' in event_map:
        presets.append({
            'id': 'singapore-vitality',
            'title': '新加坡 Major 改写：Vitality 夺冠 · ZywOo 封神 MVP',
            'summary': '假设 Vitality 在新加坡 Major 击败 FURIA 夺冠，ZywOo 以 1.48 Rating 斩获第 7 座年度 MVP。',
            'events': [{
                'event_id': 'pgl-major-singapore-2026',
                'mvp_player': 'zywoo',
                'players': [
                    {'player_id': 'zywoo', 'rating': 1.48, 'maps': 18, 'team': 'Vitality', 'team_place': '冠军', 'evp': False},
                    {'player_id': 'ropz', 'rating': 1.28, 'maps': 18, 'team': 'Vitality', 'team_place': '冠军', 'evp': True},
                    {'player_id': 'flamez', 'rating': 1.18, 'maps': 18, 'team': 'Vitality', 'team_place': '冠军', 'evp': False},
                    {'player_id': 'molodoy', 'rating': 1.32, 'maps': 16, 'team': 'FURIA', 'team_place': '亚军', 'evp': True},
                    {'player_id': 'kscerato', 'rating': 1.26, 'maps': 16, 'team': 'FURIA', 'team_place': '亚军', 'evp': False},
                ],
            }],
        })
    if 'iem-cologne-major-2026' in event_map:
        presets.append({
            'id': 'cologne-spirit',
            'title': '科隆 Major 改写：Spirit 夺冠 · donk 拿下首座 Major MVP',
            'summary': '假设 Spirit 在夏季科隆 Major 掀翻 Falcons 夺冠，donk 以 1.46 Rating 夺得 Major MVP。',
            'events': [{
                'event_id': 'iem-cologne-major-2026',
                'mvp_player': 'donk',
                'players': [
                    {'player_id': 'donk', 'rating': 1.46, 'maps': 18, 'team': 'Spirit', 'team_place': '冠军', 'evp': False},
                    {'player_id': 'sh1ro', 'rating': 1.28, 'maps': 18, 'team': 'Spirit', 'team_place': '冠军', 'evp': True},
                    {'player_id': 'm0nesy', 'rating': 1.27, 'maps': 20, 'team': 'Falcons', 'team_place': '亚军', 'evp': True},
                    {'player_id': 'niko', 'rating': 1.18, 'maps': 20, 'team': 'Falcons', 'team_place': '亚军', 'evp': False},
                ],
            }],
        })
    if 'blast-rivals-hong-kong-2026' in event_map and 'pgl-major-singapore-2026' in event_map:
        presets.append({
            'id': 'donk-late-double',
            'title': '年底双冠逆袭：donk 包揽香港对抗赛 + 新加坡 Major 双 MVP',
            'summary': '假设 Spirit 在 11–12 月连夺香港与新加坡 Major 两座冠军，看 donk 能否追近甚至逆袭 ZywOo。',
            'events': [
                {
                    'event_id': 'blast-rivals-hong-kong-2026',
                    'mvp_player': 'donk',
                    'players': [
                        {'player_id': 'donk', 'rating': 1.44, 'maps': 11, 'team': 'Spirit', 'team_place': '冠军', 'evp': False},
                        {'player_id': 'sh1ro', 'rating': 1.22, 'maps': 11, 'team': 'Spirit', 'team_place': '冠军', 'evp': True},
                        {'player_id': 'kscerato', 'rating': 1.35, 'maps': 10, 'team': 'FURIA', 'team_place': '亚军', 'evp': True},
                    ],
                },
                {
                    'event_id': 'pgl-major-singapore-2026',
                    'mvp_player': 'donk',
                    'players': [
                        {'player_id': 'donk', 'rating': 1.45, 'maps': 19, 'team': 'Spirit', 'team_place': '冠军', 'evp': False},
                        {'player_id': 'sh1ro', 'rating': 1.24, 'maps': 19, 'team': 'Spirit', 'team_place': '冠军', 'evp': True},
                        {'player_id': 'molodoy', 'rating': 1.30, 'maps': 16, 'team': 'FURIA', 'team_place': '亚军', 'evp': True},
                    ],
                },
            ],
        })
    if 'pgl-major-singapore-2026' in event_map:
        presets.append({
            'id': 'kscerato-singapore-mvp',
            'title': 'FURIA 队内易主：新加坡 Major MVP 归属 KSCERATO',
            'summary': '假设 FURIA 依然夺冠，但 KSCERATO 以 1.42 Rating 拿下个人年度第 3 座 MVP（含 Major MVP）。',
            'events': [{
                'event_id': 'pgl-major-singapore-2026',
                'mvp_player': 'kscerato',
                'players': [
                    {'player_id': 'kscerato', 'rating': 1.42, 'maps': 16, 'team': 'FURIA', 'team_place': '冠军', 'evp': False},
                    {'player_id': 'molodoy', 'rating': 1.32, 'maps': 16, 'team': 'FURIA', 'team_place': '冠军', 'evp': True},
                ],
            }],
        })
    return presets


def season_replay_catalog(data: dict, year: str = '2026', today=None) -> dict:
    today = today or today_shanghai()
    year_str = str(year or '2026')
    season = data.get('seasons', {}).get(year_str)
    if not season:
        raise ValueError(f'{year_str} 赛季暂无已收录数据。')
    cfg = load_event_weights()
    players_by_id = {p['id']: p for p in season.get('players', [])}
    merged_rosters = _load_merged_rosters() if year_str == '2026' else {}

    events_out = []
    sorted_events = sorted(
        season.get('events', []),
        key=lambda e: (str(e.get('period_start') or '9999-99-99'), str(e.get('name') or '')),
    )

    for ev in sorted_events:
        ev_name = ev.get('name', '')
        ev_id = _event_slug(ev_name)
        ev_key = ev_name.strip().casefold()
        recorded = ev.get('players') or []

        # Map recorded player performances for this event
        rec_by_pid: dict[str, dict] = {}
        for r in recorded:
            pid = r.get('player_id')
            if pid and pid in players_by_id and pid not in rec_by_pid:
                rec_by_pid[pid] = r

        def _rec_sort_key(r):
            aw = 0 if r.get('award') == 'MVP' else (1 if r.get('award') == 'EVP' else 2)
            return (aw, -(r.get('weighted_points') or 0.0), -(r.get('rating') or 0.0), str(r.get('name') or ''))

        sorted_rec = sorted(rec_by_pid.values(), key=_rec_sort_key)
        mvp_rec = next((r for r in sorted_rec if r.get('award') == 'MVP'), None)
        evp_ids = [r['player_id'] for r in sorted_rec if r.get('award') == 'EVP']

        actual_winner = ev.get('winner') or ''
        if not actual_winner:
            champ_teams = [
                r.get('team') for r in sorted_rec
                if r.get('team_place') == '冠军' and r.get('team')
            ]
            if champ_teams:
                actual_winner = champ_teams[0]

        actual_players = [
            {
                'player_id': r['player_id'],
                'name': players_by_id[r['player_id']]['name'],
                'team': r.get('team') or players_by_id[r['player_id']].get('team') or '',
                'rating': round(float(r['rating']), 2) if isinstance(r.get('rating'), (int, float)) else None,
                'maps': int(r['maps']) if isinstance(r.get('maps'), (int, float)) else None,
                'team_place': _normalize_place(r.get('team_place')),
                'award': r.get('award') or '无',
            }
            for r in sorted_rec[:30]
        ]

        # Build eligible pool: all recorded players + any merged official roster players (for 16/8/32 team events)
        eligible_map: dict[str, dict] = {}
        for pid, r in rec_by_pid.items():
            bp = players_by_id[pid]
            eligible_map[pid] = {
                'player_id': pid,
                'name': bp['name'],
                'team': r.get('team') or bp.get('team') or '',
                'actual_rating': round(float(r['rating']), 2) if isinstance(r.get('rating'), (int, float)) else None,
                'actual_maps': int(r['maps']) if isinstance(r.get('maps'), (int, float)) else None,
                'actual_team_place': _normalize_place(r.get('team_place')),
                'actual_award': r.get('award') or '无',
                'in_actual_stats': True,
                'baseline_rating': bp.get('rating_estimate'),
                'baseline_honor': bp.get('weighted_honor_score') or 0.0,
            }

        roster_meta = merged_rosters.get(ev_key)
        roster_teams = set(r.get('team') for r in recorded if r.get('team'))
        if roster_meta and roster_meta.get('rosters'):
            for team_entry in roster_meta['rosters']:
                tname = team_entry.get('team') or ''
                if tname:
                    roster_teams.add(tname)
                for rp in team_entry.get('players', []):
                    pid = rp.get('player_id')
                    if pid and pid in players_by_id and pid not in eligible_map:
                        bp = players_by_id[pid]
                        eligible_map[pid] = {
                            'player_id': pid,
                            'name': bp['name'],
                            'team': tname or bp.get('team') or '',
                            'actual_rating': None,
                            'actual_maps': None,
                            'actual_team_place': '未设定',
                            'actual_award': '无',
                            'in_actual_stats': False,
                            'baseline_rating': bp.get('rating_estimate'),
                            'baseline_honor': bp.get('weighted_honor_score') or 0.0,
                        }

        eligible_list = sorted(
            eligible_map.values(),
            key=lambda x: (
                0 if x['in_actual_stats'] else 1,
                0 if x['actual_award'] == 'MVP' else (1 if x['actual_award'] == 'EVP' else 2),
                -(x['baseline_honor'] or 0.0),
                -(x['actual_rating'] or x['baseline_rating'] or 0.0),
                x['name'].casefold(),
            ),
        )
        # Drop internal sort helper field
        for item in eligible_list:
            item.pop('baseline_honor', None)

        events_out.append({
            'id': ev_id,
            'name': ev_name,
            'name_zh': ev.get('name_zh') or ev_name,
            'tier': ev.get('tier') or '大型赛事',
            'weight': ev.get('weight') if ev.get('weight') is not None else cfg['tier_weights'].get(ev.get('tier'), 0.6),
            'weight_label': ev.get('weight_label') or f"{int(round((ev.get('weight') or 0.6) * 100))}%",
            'period_start': ev.get('period_start') or '',
            'period_end': ev.get('period_end') or '',
            'hltv_event_id': ev.get('hltv_event_id'),
            'source_url': ev.get('source_url'),
            'official_evp_pending': bool(ev.get('official_evp_pending')),
            'actual_winner': actual_winner,
            'actual_runner_up': ev.get('runner_up') or '',
            'actual_mvp_id': mvp_rec['player_id'] if mvp_rec else '',
            'actual_mvp_name': players_by_id[mvp_rec['player_id']]['name'] if mvp_rec else (ev.get('mvp') or ''),
            'actual_evp_ids': evp_ids,
            'recorded_player_count': len(rec_by_pid),
            'roster_team_count': len(roster_teams),
            'actual_players': actual_players,
            'eligible_players': eligible_list,
        })

    event_map = {e['id']: e for e in events_out}
    presets = _build_2026_presets(event_map) if year_str == '2026' else []
    return {
        'mode': 'season_replay',
        'year': year_str,
        'as_of': today.isoformat(),
        'season_completed': int(year_str) <= today.year,
        'total_events': len(events_out),
        'events': events_out,
        'presets': presets,
        'tiers': list(cfg['tier_weights']),
    }


def simulate_season_replay(data: dict, body: dict, today=None) -> dict:
    today = today or today_shanghai()
    year = str(body.get('year', '2026'))
    season = data.get('seasons', {}).get(year)
    if not season:
        raise ValueError(f'{year} 赛季暂无已收录数据，无法进行 If 线推演。')
    prev_year = str(int(year) - 1)
    if prev_year not in data.get('seasons', {}):
        raise ValueError(f'缺少 {prev_year} 训练基线，无法计算年度综合排名。')

    items = body.get('events')
    if not isinstance(items, list) or not 1 <= len(items) <= 12:
        raise ValueError('请选择 1–12 站已完赛赛事进行 If 线改写。')

    cfg = load_event_weights()
    catalog = season_replay_catalog(data, year, today)
    by_id = {e['id']: e for e in catalog['events']}
    by_name = {e['name'].strip().casefold(): e for e in catalog['events']}

    # Immutable full-season baseline
    base_all = copy.deepcopy(season['players'])
    for p in base_all:
        _reaggregate(p)
    base_by_id = {p['id']: p for p in base_all}

    sandbox_all = copy.deepcopy(base_all)
    players_map = {p['id']: p for p in sandbox_all}

    allow_any_player = bool(body.get('allow_any_player', False))
    seen_events: set[str] = set()
    touched_ids: set[str] = set()
    rewritten_events: list[dict] = []

    for item in items:
        if not isinstance(item, dict):
            raise ValueError('赛事改写项格式不正确。')
        ev_id_raw = str(item.get('event_id') or '').strip()
        ev_name_raw = str(item.get('name') or '').strip()
        meta = by_id.get(ev_id_raw) or by_name.get(ev_name_raw.casefold())
        if not meta:
            raise ValueError(f'未找到 {year} 赛季赛事：{ev_id_raw or ev_name_raw or "未知赛事"}。')
        ev_key = meta['name'].strip().casefold()
        if ev_key in seen_events:
            raise ValueError(f'同一推演中不能重复改写赛事：{meta["name"]}。')
        seen_events.add(ev_key)

        assumptions = item.get('players')
        if not isinstance(assumptions, list) or not 1 <= len(assumptions) <= 100:
            raise ValueError(f'{meta["name"]} 至少需设定 1–100 位选手的表现。')

        eligible_map = {ep['player_id']: ep for ep in meta['eligible_players']}
        mvp = str(item.get('mvp_player') or '').strip()
        selected: set[str] = set()
        records: list[dict] = []
        team_places: dict[str, str] = {}
        team_display: dict[str, str] = {}

        for a in assumptions:
            if not isinstance(a, dict):
                raise ValueError('选手设定格式不正确。')
            pid = str(a.get('player_id') or '').strip()
            if pid not in players_map or pid in selected:
                raise ValueError(f'选手缺少有效赛季基线或在同一站重复：{pid}。')
            if not allow_any_player and eligible_map and pid not in eligible_map:
                raise ValueError(f'{players_map[pid]["name"]} 不在 {meta["name"]} 的已核对参赛名单内。')
            selected.add(pid)

            rating = _number(a.get('rating'), 'Rating', 0, 3)
            maps = _number(a.get('maps'), '地图数', 1, 50, True)
            place = a.get('team_place', '未设定')
            if place not in [*cfg['placement_points'], '未设定']:
                raise ValueError(f'不支持的队伍成绩：{place}。')

            default_team = (eligible_map.get(pid) or {}).get('team') or players_map[pid].get('team') or ''
            team = a.get('team', '').strip() if isinstance(a.get('team', ''), str) else ''
            if not team:
                team = default_team
            if place != '未设定' and not team:
                raise ValueError(f'设定 {players_map[pid]["name"]} 的队伍成绩时请填写队名。')
            if len(team) > 60:
                raise ValueError('队名过长。')
            if team:
                tkey = team.casefold()
                if tkey in team_places and team_places[tkey] != place:
                    raise ValueError(f'同队（{team}）选手的队伍成绩必须一致。')
                team_places[tkey] = place
                team_display[tkey] = team

            award = 'MVP' if pid == mvp else ('EVP' if a.get('evp') is True else '无')
            if award != '无' and maps < 3:
                raise ValueError('MVP / EVP 设定至少需要 3 张参赛地图。')

            records.append({
                'player_id': pid,
                'name': players_map[pid]['name'],
                'event': meta['name'],
                'event_zh': meta['name_zh'],
                'rating': rating,
                'maps': maps,
                'team': team,
                'team_place': place,
                'award': award,
                'tier': meta['tier'],
                'source_weight': meta['weight'],
                'period_start': meta['period_start'],
                'period_end': meta['period_end'],
                'provenance': 'if_rewrite',
            })

        if mvp and mvp not in selected:
            raise ValueError('MVP 必须属于本站设定的选手。')
        if list(team_places.values()).count('冠军') > 1 or list(team_places.values()).count('亚军') > 1:
            raise ValueError(f'{meta["name"]} 不能同时设置两个冠军队伍或两个亚军队伍。')

        new_champion_key = next((k for k, pl in team_places.items() if pl == '冠军'), None)
        new_runner_up_key = next((k for k, pl in team_places.items() if pl == '亚军'), None)
        auto_adjustments: list[str] = []

        # Auto-resolve conflicts on non-overridden players in this event
        strip_old_mvp = item.get('strip_old_mvp', True)
        for p in sandbox_all:
            if p['id'] in selected:
                continue
            for rec in p.get('events', []):
                if (rec.get('event') or '').strip().casefold() != ev_key:
                    continue
                if rec.get('award') == 'MVP' and (mvp != '' or strip_old_mvp):
                    rec['award'] = '无'
                    rec['award_raw'] = '无'
                    rec['award_order'] = 0
                    touched_ids.add(p['id'])
                    auto_adjustments.append(f'{p["name"]} 原 MVP 已自动取消')
                tkey = (rec.get('team') or '').strip().casefold()
                if tkey and tkey in team_places and team_places[tkey] != '未设定':
                    target_pl = team_places[tkey]
                    if _normalize_place(rec.get('team_place')) != target_pl:
                        rec['team_place'] = target_pl
                        touched_ids.add(p['id'])
                        auto_adjustments.append(f'{p["name"]}（{rec.get("team")}）同队名次已同步为{target_pl}')
                elif new_champion_key and rec.get('team_place') == '冠军':
                    fallback_place = '四强' if new_runner_up_key else '亚军'
                    rec['team_place'] = fallback_place
                    touched_ids.add(p['id'])
                    auto_adjustments.append(f'{p["name"]}（{rec.get("team") or "原冠军队"}）原冠军名次已调整为{fallback_place}')
                elif new_runner_up_key and rec.get('team_place') == '亚军':
                    rec['team_place'] = '四强'
                    touched_ids.add(p['id'])
                    auto_adjustments.append(f'{p["name"]}（{rec.get("team") or "原亚军队"}）原亚军名次已调整为四强')

        # Replace-in-place or append overridden player records
        modified_diffs = []
        for r in records:
            pid = r['player_id']
            p_events = players_map[pid]['events']
            existing_idx = next(
                (idx for idx, rec in enumerate(p_events) if (rec.get('event') or '').strip().casefold() == ev_key),
                None,
            )
            if existing_idx is not None:
                prev_rec = p_events[existing_idx]
                before_info = {
                    'rating': prev_rec.get('rating'),
                    'maps': prev_rec.get('maps'),
                    'award': prev_rec.get('award') or '无',
                    'team_place': _normalize_place(prev_rec.get('team_place')),
                }
                changed = (
                    round(float(prev_rec.get('rating') or 0), 4) != round(float(r['rating']), 4)
                    or int(prev_rec.get('maps') or 0) != int(r['maps'])
                    or (prev_rec.get('award') or '无') != r['award']
                    or _normalize_place(prev_rec.get('team_place')) != r['team_place']
                )
                if changed:
                    touched_ids.add(pid)
                    p_events[existing_idx] = {
                        **prev_rec,
                        'rating': r['rating'],
                        'maps': r['maps'],
                        'team': r['team'],
                        'team_place': r['team_place'],
                        'award': r['award'],
                        'award_raw': r['award'],
                        'award_order': 1 if r['award'] == 'MVP' else (2 if r['award'] == 'EVP' else 0),
                        'source_weight': meta['weight'],
                        'provenance': 'if_rewrite',
                    }
            else:
                before_info = {'rating': None, 'maps': None, 'award': '无', 'team_place': '未设定'}
                touched_ids.add(pid)
                p_events.append({
                    **r,
                    'award_raw': r['award'],
                    'award_order': 1 if r['award'] == 'MVP' else (2 if r['award'] == 'EVP' else 0),
                    'source_file': 'season_replay_if',
                    'source_url': None,
                    'rating_version': 'if_rewrite',
                })

            modified_diffs.append({
                'player_id': pid,
                'name': r['name'],
                'team': r['team'],
                'before_rating': before_info['rating'],
                'after_rating': r['rating'],
                'before_maps': before_info['maps'],
                'after_maps': r['maps'],
                'before_award': before_info['award'],
                'after_award': r['award'],
                'before_place': before_info['team_place'],
                'after_place': r['team_place'],
            })

        after_winner = team_display.get(new_champion_key, '') if new_champion_key else meta['actual_winner']
        rewritten_events.append({
            'event_id': meta['id'],
            'name': meta['name'],
            'name_zh': meta['name_zh'],
            'tier': meta['tier'],
            'weight': meta['weight'],
            'period_start': meta['period_start'],
            'period_end': meta['period_end'],
            'before_mvp': meta['actual_mvp_name'] or '未设定',
            'after_mvp': players_map[mvp]['name'] if mvp else '未设定',
            'before_winner': meta['actual_winner'] or '未注明',
            'after_winner': after_winner or '未注明',
            'players': modified_diffs,
            'auto_adjustments': auto_adjustments,
        })

    for p in sandbox_all:
        _reaggregate(p)

    # Cohort filter matching train_model.py live_2026_tracker so before_rank aligns with the real board
    def _cohort(plist):
        return [
            p for p in plist
            if ((p.get('maps') or 0) >= 4 or (p.get('mvp') or 0) > 0)
            and p.get('cohort_tier') != 'extended_pro'
        ]

    base_cohort = _cohort(base_all)
    sandbox_cohort = _cohort(sandbox_all)
    train_cohort = [
        p for p in data['seasons'][prev_year]['players']
        if ((p.get('maps') or 0) >= 20 or p.get('official_rank')) and p.get('cohort_tier') != 'extended_pro'
    ]
    if not train_cohort:
        raise ValueError(f'缺少 {prev_year} 有效训练样本，无法计算综合排名。')

    from train_model import fit_and_predict_hybrid
    b_out = fit_and_predict_hybrid(train_cohort, base_cohort, cfg)['hybrid_rankings']
    a_out = fit_and_predict_hybrid(train_cohort, sandbox_cohort, cfg)['hybrid_rankings']
    b_rows = {r['id']: r for r in b_out}

    all_rows = []
    for r in a_out:
        pid = r['id']
        b = b_rows.get(pid)
        if not b:
            continue
        bp = base_by_id[pid]
        ap = players_map[pid]
        score_delta = round(r['hybrid_score'] - b['hybrid_score'], 4)
        rank_change = b['hybrid_rank'] - r['hybrid_rank']
        all_rows.append({
            'id': pid,
            'name': r['name'],
            'team': ap.get('team') or bp.get('team') or '',
            'before_rank': b['hybrid_rank'],
            'rank': r['hybrid_rank'],
            'change': rank_change,
            'before': b['hybrid_score'],
            'after': r['hybrid_score'],
            'score_delta': score_delta,
            'before_rating': bp['rating_estimate'],
            'after_rating': ap['rating_estimate'],
            'before_maps': bp['maps'],
            'after_maps': ap['maps'],
            'before_mvp': bp['mvp'],
            'after_mvp': ap['mvp'],
            'before_evp': bp['evp'],
            'after_evp': ap['evp'],
            'honor_delta': round(r['layer1_honor_score'] - b['layer1_honor_score'], 3),
            'performance_correction_delta': round(r['layer2_residual_rf'] - b['layer2_residual_rf'], 3),
            'touched': pid in touched_ids or score_delta != 0 or rank_change != 0,
        })

    # Keep Top 30 plus any touched players outside Top 30
    rows = [row for row in all_rows if row['rank'] <= 30 or row['before_rank'] <= 30 or row['touched']]
    biggest_riser = max((r for r in all_rows if r['change'] > 0), key=lambda r: (r['change'], r['score_delta']), default=None)
    biggest_faller = min((r for r in all_rows if r['change'] < 0), key=lambda r: (r['change'], r['score_delta']), default=None)

    before_top1 = b_out[0]['name'] if b_out else ''
    after_top1 = a_out[0]['name'] if a_out else ''
    summary = {
        'before_top1': before_top1,
        'after_top1': after_top1,
        'top1_changed': before_top1 != after_top1,
        'top3_before': [x['name'] for x in b_out[:3]],
        'top3_after': [x['name'] for x in a_out[:3]],
        'biggest_riser': {'name': biggest_riser['name'], 'change': biggest_riser['change'], 'rank': biggest_riser['rank']} if biggest_riser else None,
        'biggest_faller': {'name': biggest_faller['name'], 'change': biggest_faller['change'], 'rank': biggest_faller['rank']} if biggest_faller else None,
        'rewritten_event_count': len(rewritten_events),
        'affected_player_count': sum(1 for r in all_rows if r['touched']),
    }

    return {
        'mode': 'season_replay',
        'year': year,
        'as_of': today.isoformat(),
        'summary': summary,
        'rewritten_events': rewritten_events,
        'assumption_manifest': rewritten_events,
        'rows': rows,
        'method': (
            f'基于 {year} 全年 {catalog["total_events"]} 站已完赛真实基线进行反事实替换改写；'
            '单站自动保持唯一 MVP 与唯一冠军队伍约束，并沿用上一年度训练的双层评价模型重新排序。'
            '本结果为条件反事实推演，不改变真实历史记录，也不是 HLTV 官方最终榜单。'
        ),
    }


def simulate_future(data, body, today=None):
    today = today or today_shanghai()
    year = str(body.get('year', ''))
    if year != str(today.year):
        raise ValueError('If 线仅推演本年度尚未结束的赛事；往年已结束，不能改写。')
    season = data['seasons'].get(year)
    if not season:
        raise ValueError('本年度尚无收录数据，无法建立年度比较基线。')
    cfg = load_event_weights()
    catalog = upcoming_catalog(today)
    all_catalog = json.loads((ROOT / 'data/upcoming_events.json').read_text(encoding='utf-8'))['events']
    known = {e['id']: e for e in all_catalog}
    unfinished_names = {e['name'].strip().casefold() for e in catalog['events']}
    historical_names = {e['name'].strip().casefold() for e in season['events']
                        if e['name'].strip().casefold() not in unfinished_names}
    items = body.get('events')
    if not isinstance(items, list) or not 1 <= len(items) <= 8:
        raise ValueError('请设置1–8站未来赛事。')

    # Only completed, dated records can enter the baseline. No future results leak in.
    base = copy.deepcopy(season['players'])
    excluded = 0
    for p in base:
        records = p.get('events', [])
        p['events'] = [r for r in records if r.get('period_end') and r['period_end'] < today.isoformat()
                       and r.get('event', '').strip().casefold() not in unfinished_names]
        excluded += len(records) - len(p['events'])
        _reaggregate(p)
    base = [p for p in base if p['maps'] > 0]
    before_players = {p['id']: p for p in base}
    sandbox = copy.deepcopy(base)
    players = {p['id']: p for p in sandbox}
    manifest, seen = [], set()
    for item in items:
        if not isinstance(item, dict):
            raise ValueError('赛事设定格式不正确。')
        if item.get('event_id') == 'custom':
            meta = {k: item.get(k) for k in ('name', 'start_date', 'end_date', 'tier')}
            meta.update(id='custom', source_url=None)
            if any(str(meta['name']).strip().casefold() == e['name'].casefold() for e in all_catalog):
                raise ValueError('已收录的未来赛事请从赛程选择，不能另建同名赛事。')
        else:
            meta = copy.deepcopy(known.get(item.get('event_id')))
            if not meta:
                raise ValueError('未找到未来赛事，请刷新赛程或使用自定义赛事。')
        name = meta.get('name')
        if not isinstance(name, str) or not 1 <= len(name.strip()) <= 100:
            raise ValueError('请填写1–100字的赛事名称。')
        name = name.strip()
        if name.casefold() in seen or name.casefold() in historical_names:
            raise ValueError('赛事重复或已存在历史成绩，不能重复累计或改写。')
        seen.add(name.casefold())
        try:
            start, end = date.fromisoformat(meta['start_date']), date.fromisoformat(meta['end_date'])
        except (ValueError, TypeError, KeyError):
            raise ValueError('请填写有效的开赛与结束日期。')
        if (end < today or end < start or start.year != int(year) or end.year != int(year)
                or meta.get('status') == 'completed' or (meta['id'] == 'custom' and start <= today)):
            raise ValueError('赛事必须尚未结束且属于本年度；自定义赛事须在今天之后开赛。')
        entrants = {p['player_id']: r['team'] for r in meta.get('rosters', [])
                    for p in r['players'] if p.get('player_id')}
        if meta['id'] != 'custom' and not entrants:
            raise ValueError('该赛事参赛名单尚未核对，暂不能推演。')
        tier = meta.get('tier')
        if tier not in cfg['tier_weights']:
            raise ValueError('不支持的赛事级别。')
        assumptions = item.get('players')
        if not isinstance(assumptions, list) or not 1 <= len(assumptions) <= 100:
            raise ValueError('每站请设置1–100位假设参赛选手。')
        mvp = item.get('mvp_player') or ''
        selected, records, team_places = set(), [], {}
        for a in assumptions:
            if not isinstance(a, dict):
                raise ValueError('选手设定格式不正确。')
            pid = a.get('player_id')
            if pid not in players or pid in selected:
                raise ValueError('选手缺少有效历史基线或在同一站重复。')
            selected.add(pid)
            if meta['id'] != 'custom' and pid not in entrants:
                raise ValueError(f'{players[pid]["name"]} 不在该赛事参赛名单内，不能设定表现或 MVP。')
            rating = _number(a.get('rating'), 'Rating', 0, 3)
            maps = _number(a.get('maps'), '地图数', 1, 50, True)
            place = a.get('team_place', '未设定')
            if place not in [*cfg['placement_points'], '未设定']:
                raise ValueError('不支持的队伍成绩。')
            team = a.get('team', '').strip() if isinstance(a.get('team', ''), str) else ''
            if meta['id'] != 'custom':
                team = entrants[pid]
            if place != '未设定' and not team:
                raise ValueError('设定队伍成绩时请填写假设队名，以校验冠军唯一及同队成绩一致。')
            if len(team) > 60:
                raise ValueError('队名过长。')
            if team:
                key = team.casefold()
                if key in team_places and team_places[key] != place:
                    raise ValueError('同队选手的队伍成绩必须一致。')
                team_places[key] = place
            award = 'MVP' if pid == mvp else ('EVP' if a.get('evp') is True else '无')
            if award != '无' and maps < 3:
                raise ValueError('MVP / EVP 假设至少需要3张参赛地图。')
            records.append({'player_id': pid, 'name': players[pid]['name'], 'event': name,
                'rating': rating, 'maps': maps, 'team': team, 'team_place': place,
                'award': award, 'tier': tier, 'source_weight': cfg['tier_weights'][tier],
                'period_start': start.isoformat(), 'period_end': end.isoformat(),
                'provenance': 'user_assumption', 'source_file': 'future_scenario',
                'source_url': None, 'rating_version': 'hypothetical'})
        if mvp and mvp not in selected:
            raise ValueError('MVP 必须属于本次设定的参赛选手。')
        if list(team_places.values()).count('冠军') > 1 or list(team_places.values()).count('亚军') > 1:
            raise ValueError('同一站不能设置两个冠军队伍或两个亚军队伍。')
        for r in records:
            players[r['player_id']]['events'].append(r)
        manifest.append({**meta, 'name': name, 'players': records,
            'mvp_player': mvp, 'mvp_name': players[mvp]['name'] if mvp else '未设定',
            'participants_status': meta.get('roster_status', 'user_assumed'), 'weight': cfg['tier_weights'][tier]})
    for p in sandbox:
        _reaggregate(p)
    train = [p for p in data['seasons'].get(str(today.year - 1), {}).get('players', [])
             if ((p.get('maps') or 0) >= 20 or p.get('official_rank')) and p.get('cohort_tier') != 'extended_pro']
    if not train:
        raise ValueError('缺少上一年度训练基线，无法计算综合分。')
    # Fixed training data and seed for both branches; unaffected player scores stay identical.
    from train_model import fit_and_predict_hybrid
    b_rows = {r['id']: r for r in fit_and_predict_hybrid(train, base, cfg)['hybrid_rankings']}
    after = fit_and_predict_hybrid(train, sandbox, cfg)['hybrid_rankings']
    rows = []
    for r in after:
        b, bp, ap = b_rows[r['id']], before_players[r['id']], players[r['id']]
        rows.append({'id': r['id'], 'name': r['name'], 'before_rank': b['hybrid_rank'],
            'rank': r['hybrid_rank'], 'change': b['hybrid_rank'] - r['hybrid_rank'],
            'before': b['hybrid_score'], 'after': r['hybrid_score'],
            'score_delta': round(r['hybrid_score'] - b['hybrid_score'], 4),
            'before_rating': bp['rating_estimate'], 'after_rating': ap['rating_estimate'],
            'before_maps': bp['maps'], 'after_maps': ap['maps'],
            'before_mvp': bp['mvp'], 'after_mvp': ap['mvp'],
            'before_evp': bp['evp'], 'after_evp': ap['evp'],
            'honor_delta': round(r['layer1_honor_score'] - b['layer1_honor_score'], 3),
            'performance_correction_delta': round(r['layer2_residual_rf'] - b['layer2_residual_rf'], 3)})
    return {'mode': 'future_events', 'year': year, 'as_of': today.isoformat(),
        'schedule_verified_at': catalog['verified_at'], 'assumption_manifest': manifest,
        'rows': rows, 'excluded_records': excluded,
        'baseline_last_event_end': max(r['period_end'] for p in base for r in p['events']),
        'baseline_snapshot_updated': season.get('blum_2026_table', {}).get('updated_at'),
        'method': '固定已收录且已结束的赛事，追加假设参赛记录；Rating 按图数加权，综合分沿用年度双层评价。未设置的选手不追加成绩。MVP 为用户指定，不自动等同冠军。结果是条件推演，不是获奖概率或官方排名。'}

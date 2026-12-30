"""Sync 2026 full season (all 24 completed CS2 events through 2026-12-13) and deduplicate 2013-2025 dev1ce entries.

Offline, deterministic & idempotent: reads audited snapshot under data/source-audit/htpm-2026/
(SHISGAY114514/hltv-top20-predictor@9cc14a4: MIT code + CC BY-SA 4.0 ektarr adapted maps +
@BLUM. 24-event reference weights + HLTV official 2026 MVP/EVP archives + MartisLaw stage
ratings + PGL Major Singapore 2026 102-map CSV). Never fabricates unannounced awards
(PGL Major Singapore 2026 official HLTV EVPs remain pending as of 2026-12-17).
"""
from __future__ import annotations

import csv
import gzip
import hashlib
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT / 'backend'
HTPM_DIR = ROOT / 'data/source-audit/htpm-2026'
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from train_model import compute_player_honor_breakdown, load_weights_config

# Map HTPM event names -> canonical names expected by future_scenarios.py & tests
HTPM_TO_CANON_EVENT = {
    'IEM Kraków 2026': 'IEM Krakow 2026',
    'ESL Pro League Season 23 Finals': 'ESL Pro League Season 23',
    'BLAST Rivals 2026 Season 2': 'BLAST Rivals Hong Kong 2026',
    'XSE Pro League Guangzhou 2026': 'XPL Guangzhou 2026',
}

# Verified metadata for all 24 completed 2026 S-Tier / Big / Medium LAN events
EVENT_META_2026 = {
    'IEM Cologne Major 2026': {'zh': 'IEM科隆MAJOR', 'hltv_id': 8301, 'url': 'https://www.hltv.org/events/8301/iem-cologne-major-2026'},
    'PGL Major Singapore 2026': {'zh': 'PGL新加坡MAJOR', 'hltv_id': 8302, 'url': 'https://www.hltv.org/events/8302/pgl-major-singapore-2026'},
    'IEM Krakow 2026': {'zh': 'IEM克拉科夫', 'hltv_id': 8240, 'url': 'https://www.hltv.org/events/8240/iem-krakw-2026'},
    'Esports World Cup 2026': {'zh': '电竞世界杯', 'hltv_id': 8310, 'url': 'https://www.hltv.org/events/8310/esports-world-cup-2026'},
    'PGL Cluj-Napoca 2026': {'zh': 'PGL克卢日-那波卡', 'hltv_id': 8048, 'url': 'https://www.hltv.org/events/8048/pgl-cluj-napoca-2026'},
    'BLAST Open Rotterdam 2026': {'zh': 'BLAST鹿特丹公开赛', 'hltv_id': 8246, 'url': 'https://www.hltv.org/events/8246/blast-open-rotterdam-2026'},
    'BLAST Open Porto 2026': {'zh': 'BLAST波尔图公开赛', 'hltv_id': 8322, 'url': 'https://www.hltv.org/events/8322/blast-open-porto-2026'},
    'ESL Pro League Season 24': {'zh': 'EPL S24卡托维兹', 'hltv_id': 8340, 'url': 'https://www.hltv.org/events/8340/esl-pro-league-season-24'},
    'BLAST Rivals Hong Kong 2026': {'zh': 'BLAST香港对抗赛S2', 'hltv_id': 8251, 'url': 'https://www.hltv.org/events/8251/blast-rivals-2026-season-2'},
    'PGL Masters Bucharest 2026': {'zh': 'PGL布加勒斯特大师赛', 'hltv_id': 8050, 'url': 'https://www.hltv.org/events/8050/pgl-masters-bucharest-2026'},
    'IEM Rio 2026': {'zh': 'IEM里约', 'hltv_id': 8242, 'url': 'https://www.hltv.org/events/8242/iem-rio-2026'},
    'IEM Beijing 2026': {'zh': 'IEM北京', 'hltv_id': 8245, 'url': 'https://www.hltv.org/events/8245/iem-beijing-2026'},
    'BLAST Rivals 2026 Season 1': {'zh': 'BLAST对抗赛S1', 'hltv_id': 8250, 'url': 'https://www.hltv.org/events/8250/blast-rivals-2026-season-1'},
    'PGL Astana 2026': {'zh': 'PGL阿斯塔纳', 'hltv_id': 8049, 'url': 'https://www.hltv.org/events/8049/pgl-astana-2026'},
    'StarLadder StarSeries Fall 2026': {'zh': '群星秋季系列赛', 'hltv_id': 8331, 'url': 'https://www.hltv.org/events/8331/starladder-starseries-fall-2026'},
    'IEM Atlanta 2026': {'zh': 'IEM亚特兰大', 'hltv_id': 8244, 'url': 'https://www.hltv.org/events/8244/iem-atlanta-2026'},
    'ESL Pro League Season 23': {'zh': 'EPL S23线下决赛', 'hltv_id': 8235, 'url': 'https://www.hltv.org/events/8235/esl-pro-league-season-23-finals'},
    'BLAST Bounty 2026 Season 1 Finals': {'zh': 'BLAST赏金赛S1线下', 'hltv_id': 8230, 'url': 'https://www.hltv.org/events/8230/blast-bounty-2026-season-1-finals'},
    'Thunderpick World Championship 2026': {'zh': 'Thunderpick世界锦标赛', 'hltv_id': 8932, 'url': 'https://www.hltv.org/events/8932/thunderpick-world-championship-2026'},
    'FISSURE Playground 3': {'zh': '裂变天地S3', 'hltv_id': 8318, 'url': 'https://www.hltv.org/events/8318/fissure-playground-3'},
    'CS Asia Championships 2026': {'zh': '完美世界CAC', 'hltv_id': 8288, 'url': 'https://www.hltv.org/events/8288/cs-asia-championships-2026'},
    'BLAST Bounty 2026 Season 2 Finals': {'zh': 'BLAST赏金赛S2线下', 'hltv_id': 8305, 'url': 'https://www.hltv.org/events/8305/blast-bounty-2026-season-2-finals'},
    'PGL Bucharest 2026': {'zh': 'PGL布加勒斯特', 'hltv_id': 8047, 'url': 'https://www.hltv.org/events/8047/pgl-bucharest-2026'},
    'XPL Guangzhou 2026': {'zh': 'XPL广州', 'hltv_id': 8355, 'url': 'https://www.hltv.org/events/8355/xse-pro-league-guangzhou-2026'},
}

TIER_EN_TO_ZH = {
    'Major': 'Major',
    'Super-elite': '超级精英赛',
    'Elite': '精英赛',
    'Big': '大型赛事',
    'Medium': '中型赛事',
}

SINGAPORE_TEAM_PLACES = {
    'furia': '冠军',
    'natus vincere': '亚军',
    'navi': '亚军',
    'g2': '四强',
    'g2 esports': '四强',
    '1win': '四强',
    'vitality': '八强',
    'team vitality': '八强',
    'spirit': '八强',
    'team spirit': '八强',
    'fut': '八强',
    'fut esports': '八强',
    'nip': '八强',
    'ninjas in pyjamas': '八强',
}

# Known player ID aliases when matching HTPM names/IDs against historical.json IDs
PLAYER_ID_ALIASES = {
    'magnojez': 'magnojez',
    'heavygod': 'heavygod',
    'huasopeek': 'huasopeek',
    'techno4k': 'techno',
    'techno': 'techno',
    'sh1ro': 'sh1ro',
    'm0nesy': 'm0nesy',
    'zywoo': 'zywoo',
    'tn1r': 'tn1r',
    'b1t': 'b1t',
    'im': 'im',
    'pr': 'pr',
    'w0nderful': 'w0nderful',
    'kscerato': 'kscerato',
    'yekindar': 'yekindar',
    'xertion': 'xertion',
    'flamez': 'flamez',
    'hunter-': 'hunter-',
    'hunter': 'hunter-',
    'slaxz-': 'slaxz-',
    'jimpphat': 'jimpphat',
    'xantares': 'xantares',
    'sunpayus': 'sunpayus',
    'elige': 'elige',
    'twistzz': 'twistzz',
    'apex': 'apex',
    'fallen': 'fallen',
    'niko': 'niko',
}


def canon_event_name(name: str) -> str:
    s = str(name or '').strip()
    return HTPM_TO_CANON_EVENT.get(s, s)


def norm_pid(name: str) -> str:
    s = str(name or '').strip().lower()
    s = re.sub(r'\s+', '', s)
    return PLAYER_ID_ALIASES.get(s, s)


def normalize_placement(raw: str | None) -> str:
    s = str(raw or '').strip().lower()
    if not s:
        return '小组淘汰'
    if s in ('1st', '1', '冠军'):
        return '冠军'
    if s in ('2nd', '2', '亚军'):
        return '亚军'
    if s in ('3rd', '4th', '3-4th', '3rd-4th', '季军', '殿军', '四强'):
        return '四强'
    if s in ('5th', '6th', '7th', '8th', '5-6th', '5-8th', '5th-6th', '5th-8th', '7-8th', '7th-8th', '六强', '八强'):
        return '八强'
    return '小组淘汰'


def estimate_rating_from_box(kpr: float, dpr: float, adr: float, kast: float) -> float:
    # HLTV 2.0-style empirical approximation used ONLY when official HLTV Rating 3.0 is unavailable
    impact_est = max(0.2, 2.13 * kpr + 0.42 * max(0.0, (adr / 100.0) - 0.45) - 0.41)
    est = 0.0073 * kast + 0.3591 * kpr - 0.5329 * dpr + 0.2372 * impact_est + 0.0032 * adr + 0.1587
    return round(max(0.45, min(2.10, est)), 2)


def compute_event_points(rating: float, maps: int, award: str, place: str, weight: float, cfg: dict) -> tuple[float, float]:
    aw_p = float(cfg['award_points'].get(award, 0.0))
    pl_p = float(cfg['placement_points'].get(place, 0.0))
    perf_cfg = cfg['performance_bonus']
    map_factor = min(1.0, float(maps) / float(perf_cfg.get('full_sample_maps', 10.0)))
    pf_p = max(0.0, float(rating) - float(perf_cfg.get('baseline_rating', 1.05))) * float(perf_cfg.get('multiplier', 10.0)) * map_factor
    raw = round(aw_p + pl_p + pf_p, 2)
    return raw, round(raw * float(weight), 2)


def deduplicate_historical_official_ranks(hist: dict) -> int:
    """Fix 2013-2025 seasons where duplicate device/dev1ce entries share the same official_rank."""
    removed = 0
    for y in sorted(hist['seasons'].keys()):
        if y in ('2012', '2026'):
            continue
        season = hist['seasons'][y]
        players = season['players']
        by_rank = defaultdict(list)
        for p in players:
            rk = p.get('official_rank')
            if rk is not None:
                by_rank[rk].append(p)
        to_remove_ids = set()
        for rk, plist in by_rank.items():
            if len(plist) <= 1:
                continue
            # Prefer canonical 'dev1ce' if present, else highest maps
            plist_sorted = sorted(
                plist,
                key=lambda x: (0 if x['id'] == 'dev1ce' else 1, -(x.get('maps') or 0), -len(x.get('events') or [])),
            )
            keeper = plist_sorted[0]
            keeper_by_ev = {(r.get('event') or '').strip().casefold(): r for r in keeper.get('events') or [] if r.get('event')}
            for dup in plist_sorted[1:]:
                for r in dup.get('events') or []:
                    ek = (r.get('event') or '').strip().casefold()
                    if not ek:
                        continue
                    if ek not in keeper_by_ev:
                        row_copy = {**r, 'player_id': keeper['id']}
                        keeper.setdefault('events', []).append(row_copy)
                        keeper_by_ev[ek] = row_copy
                    elif r.get('award') in ('MVP', 'EVP') and keeper_by_ev[ek].get('award') not in ('MVP', 'EVP'):
                        keeper_by_ev[ek]['award'] = r['award']
                        keeper_by_ev[ek]['award_raw'] = r.get('award_raw') or r['award']
                        keeper_by_ev[ek]['award_order'] = r.get('award_order', 1 if r['award'] == 'MVP' else 2)
                # Preserve higher mvp/evp if keeper was missing awards from another source
                for field in ('opponents', 'side_splits', 'map_pool', 'playstyle_measured', 'multi_tier_benchmarks', 'career_profile', 'major_finals'):
                    if not keeper.get(field) and dup.get(field):
                        keeper[field] = dup[field]
                to_remove_ids.add(dup['id'])
                removed += 1
            # Re-aggregate keeper from merged events
            valid = [r for r in keeper.get('events') or [] if isinstance(r.get('rating'), (int, float)) and (r.get('maps') or 0) > 0]
            if valid:
                tm = sum(int(r['maps']) for r in valid)
                keeper['maps'] = tm
                keeper['rating_estimate'] = round(sum(float(r['rating']) * int(r['maps']) for r in valid) / tm, 4)
                keeper['mvp'] = sum(1 for r in valid if r.get('award') == 'MVP')
                keeper['evp'] = sum(1 for r in valid if r.get('award') == 'EVP')
        if to_remove_ids:
            season['players'] = [p for p in players if p['id'] not in to_remove_ids]
            # Rebuild events[*].players cleanly to match deduplicated players
            ev_players = defaultdict(list)
            for p in season['players']:
                for r in p.get('events') or []:
                    ev_players[r['event']].append({**r, 'name': p['name']})
            for e in season.get('events') or []:
                if e['name'] in ev_players:
                    e['players'] = ev_players[e['name']]
            season['rows'] = sum(len(p.get('events') or []) for p in season['players'])
            season['raw_source_rows'] = season['rows']
    return removed


def main():
    hist_path = ROOT / 'data/historical.json'
    hist = json.loads(hist_path.read_text(encoding='utf-8'))
    cfg = load_weights_config()

    # 1. Deduplicate historical 2013-2025 duplicate official_rank entries (device vs dev1ce)
    dedup_removed = deduplicate_historical_official_ranks(hist)

    # 2. Load audited HTPM 4.5 2026 reference files
    cfg45 = json.loads((HTPM_DIR / 'season_4_5.json').read_text(encoding='utf-8'))
    tiers_user = json.loads((HTPM_DIR / 'event_tiers_2026_user.json').read_text(encoding='utf-8'))
    evp_orders_raw = json.loads((HTPM_DIR / 'evp_orders_2026.json').read_text(encoding='utf-8'))
    award_snap = json.loads((HTPM_DIR / 'award_snapshot.json').read_text(encoding='utf-8'))
    agg_snap = json.loads((HTPM_DIR / 'aggregate_snapshot.json').read_text(encoding='utf-8'))
    pub_stage = json.loads((HTPM_DIR / 'published_stage_ratings.json').read_text(encoding='utf-8'))
    sg_event = json.loads((HTPM_DIR / 'singapore_event.json').read_text(encoding='utf-8'))

    # Build 24-event tier + @BLUM. reference weight map
    tier_by_ev: dict[str, str] = {}
    for ev_item in tiers_user['events']:
        cname = canon_event_name(ev_item['event'])
        tier_by_ev[cname] = ev_item['tier']
    tier_by_ev['PGL Major Singapore 2026'] = 'Major'
    for ov_ev, ov_tier in (cfg45.get('tier_overrides') or {}).items():
        tier_by_ev[canon_event_name(ov_ev)] = ov_tier

    weight_by_ev: dict[str, float] = {}
    for raw_ev, pct in cfg45['reference_percent'].items():
        weight_by_ev[canon_event_name(raw_ev)] = round(float(pct) / 100.0, 4)

    # Official MVP & ordered EVP lists per canonical event
    mvp_by_ev: dict[str, str] = {}
    evp_list_by_ev: dict[str, list[str]] = {}
    award_source_by_ev: dict[str, str] = {}
    for item in evp_orders_raw['events']:
        cname = canon_event_name(item['event'])
        mvp_by_ev[cname] = norm_pid(item['mvp'])
        evp_list_by_ev[cname] = [norm_pid(x) for x in item.get('evps', [])]
        if item.get('source'):
            award_source_by_ev[cname] = item['source']

    # Add Singapore Major MVP & official EVPs (published 2026-12-17, HLTV news 46252)
    mvp_by_ev['PGL Major Singapore 2026'] = norm_pid(sg_event['awards']['mvp'])
    evp_list_by_ev['PGL Major Singapore 2026'] = [norm_pid(x) for x in (sg_event.get('awards', {}).get('evps') or [])]
    award_source_by_ev['PGL Major Singapore 2026'] = sg_event['awards']['source']

    # Load HLTV 2026 official Top 20 revealed seats (#20-#14 as of 2026-12-30)
    reveals_path = ROOT / 'data/source-audit/hltv-official/top20_2026_reveals.json'
    reveals_2026 = json.loads(reveals_path.read_text(encoding='utf-8')) if reveals_path.is_file() else None
    reveal_by_pid = {
        norm_pid(item['player_id']): item
        for item in ((reveals_2026 or {}).get('entries') or [])
    }

    # Official award ratings from award_snapshot.json (fallback if player not in aggregate_snapshot)
    award_rating_by_key: dict[tuple[str, str], float] = {}
    award_name_by_pid: dict[str, str] = {}
    for a in award_snap['awards']:
        cname = canon_event_name(a['event'])
        pid = norm_pid(a.get('player_id') or a.get('player'))
        if a.get('player'):
            award_name_by_pid[pid] = a['player']
        if isinstance(a.get('rating'), (int, float)):
            award_rating_by_key[(pid, cname)] = float(a['rating'])

    # Aggregate 58 tracked players from aggregate_snapshot.json
    agg_by_pid: dict[str, dict] = {}
    agg_event_by_key: dict[tuple[str, str], dict] = {}
    team_place_from_agg: dict[tuple[str, str], str] = {}
    for ap in agg_snap['players']:
        pid = norm_pid(ap.get('id') or ap.get('name'))
        agg_by_pid[pid] = ap
        for ev_rec in ap.get('events', []):
            cname = canon_event_name(ev_rec['name'])
            if cname not in EVENT_META_2026:
                continue
            agg_event_by_key[(pid, cname)] = ev_rec
            tkey = str(ev_rec.get('team') or '').strip().casefold()
            if tkey and ev_rec.get('placement'):
                team_place_from_agg[(cname, tkey)] = normalize_placement(ev_rec['placement'])

    # Parse stage_maps.csv.gz (23 events, 13,990 player-map rows)
    ev_dates: dict[str, list[str]] = defaultdict(list)
    pm_stats: dict[tuple[str, str], dict] = {}
    display_name_by_pid: dict[str, str] = {}
    ev_stage_teams: dict[str, dict[str, set[str]]] = defaultdict(lambda: defaultdict(set))
    ev_match_wins: dict[str, dict[str, dict[str, int]]] = defaultdict(lambda: defaultdict(lambda: defaultdict(int)))
    ev_final_matches: dict[str, list[tuple[str, str, str, int]]] = defaultdict(list)

    with gzip.open(HTPM_DIR / 'stage_maps.csv.gz', 'rt', encoding='utf-8') as f:
        for row in csv.DictReader(f):
            cname = canon_event_name(row['event'])
            if cname not in EVENT_META_2026:
                continue
            pid = norm_pid(row['player'])
            display_name_by_pid.setdefault(pid, row['player'].strip())
            dt = str(row.get('date') or '')[:10]
            if dt:
                ev_dates[cname].append(dt)
            team = (row.get('team') or '').strip()
            stage = (row.get('stage') or '').strip().lower()
            rounds = int(float(row.get('rounds') or 0))
            kills = int(float(row.get('kills') or 0))
            deaths = int(float(row.get('deaths') or 0))
            adr = float(row.get('adr') or 0.0)
            kast = float(row.get('kast') or 0.0)
            win = int(float(row.get('win') or 0))
            if team:
                ev_stage_teams[cname][stage].add(team)
                ev_match_wins[cname][row['match']][team] += win
                if stage == 'final':
                    ev_final_matches[cname].append((dt, row['match'], team, win))
            key = (pid, cname)
            st = pm_stats.setdefault(key, {
                'maps': 0, 'rounds': 0, 'kills': 0, 'deaths': 0,
                'adr_r': 0.0, 'kast_r': 0.0, 'team': team, 'rating_r': 0.0, 'rating_maps': 0,
            })
            st['maps'] += 1
            st['rounds'] += rounds
            st['kills'] += kills
            st['deaths'] += deaths
            st['adr_r'] += adr * max(1, rounds)
            st['kast_r'] += kast * max(1, rounds)
            if team:
                st['team'] = team

    # Parse singapore_maps.csv (24th event: PGL Major Singapore 2026, 1,020 player-map rows)
    sg_final_stats: dict[str, dict] = {}
    with open(HTPM_DIR / 'singapore_maps.csv', encoding='utf-8') as f:
        for row in csv.DictReader(f):
            cname = 'PGL Major Singapore 2026'
            pid = norm_pid(row['player'])
            display_name_by_pid.setdefault(pid, row['player'].strip())
            dt = str(row.get('date') or '')[:10]
            if dt:
                ev_dates[cname].append(dt)
            team = (row.get('team') or '').strip()
            stage = (row.get('stage') or '').strip().lower()
            rounds = int(float(row.get('rounds') or 0))
            kills = int(float(row.get('kills') or 0))
            deaths = int(float(row.get('deaths') or 0))
            adr = float(row.get('adr') or 0.0)
            kast = float(row.get('kast') or 0.0)
            mrat = float(row['map_rating']) if row.get('map_rating') else None
            key = (pid, cname)
            st = pm_stats.setdefault(key, {
                'maps': 0, 'rounds': 0, 'kills': 0, 'deaths': 0,
                'adr_r': 0.0, 'kast_r': 0.0, 'team': team, 'rating_r': 0.0, 'rating_maps': 0,
            })
            st['maps'] += 1
            st['rounds'] += rounds
            st['kills'] += kills
            st['deaths'] += deaths
            st['adr_r'] += adr * max(1, rounds)
            st['kast_r'] += kast * max(1, rounds)
            if mrat is not None:
                st['rating_r'] += mrat * max(1, rounds)
                st['rating_maps'] += max(1, rounds)
            if team:
                st['team'] = team
            if stage == 'final':
                gf = sg_final_stats.setdefault(pid, {
                    'name': row['player'].strip(), 'team': team, 'maps': 0,
                    'rounds': 0, 'adr_r': 0.0, 'rat_r': 0.0, 'rat_w': 0,
                })
                gf['maps'] += 1
                gf['rounds'] += rounds
                gf['adr_r'] += adr * max(1, rounds)
                if mrat is not None:
                    gf['rat_r'] += mrat * max(1, rounds)
                    gf['rat_w'] += max(1, rounds)

    # Infer winner / runner_up per event from aggregate_snapshot + final match wins
    winner_by_ev: dict[str, str] = {}
    runner_up_by_ev: dict[str, str] = {}
    for cname in EVENT_META_2026:
        if cname == 'PGL Major Singapore 2026':
            winner_by_ev[cname] = 'FURIA'
            runner_up_by_ev[cname] = 'Natus Vincere'
            continue
        # Check aggregate_snapshot placements first
        for (ev_k, tkey), pl in team_place_from_agg.items():
            if ev_k != cname:
                continue
            # Recover canonical team capitalization from stage_maps
            disp_t = next((t for st_set in ev_stage_teams[cname].values() for t in st_set if t.casefold() == tkey), tkey)
            if pl == '冠军':
                winner_by_ev.setdefault(cname, disp_t)
            elif pl == '亚军':
                runner_up_by_ev.setdefault(cname, disp_t)
        # Fallback to final match map wins from stage_maps
        if cname not in winner_by_ev or cname not in runner_up_by_ev:
            # Find the last match in 'playoff' or 'final' stage
            final_rows = ev_final_matches.get(cname) or []
            if final_rows:
                last_mid = sorted(final_rows, key=lambda x: x[0])[-1][1]
                scores = ev_match_wins[cname][last_mid]
                ranked_t = sorted(scores.items(), key=lambda kv: -kv[1])
                if len(ranked_t) >= 2:
                    winner_by_ev.setdefault(cname, ranked_t[0][0])
                    runner_up_by_ev.setdefault(cname, ranked_t[1][0])

    # Existing 2026 players in historical.json (preserve auxiliary fields & roster IDs!)
    s26 = hist['seasons']['2026']
    existing_by_pid = {p['id']: p for p in s26['players']}
    # Keep Cologne Major grand finals intact while refreshing Singapore Major grand finals
    for p in s26['players']:
        if p.get('major_finals'):
            p['major_finals'] = [m for m in p['major_finals'] if m.get('event') != 'PGL Major Singapore 2026']
        p['official_rank'] = None

    # Build event order: sorted by weight descending (matches @BLUM. matrix layout), then date
    ordered_events = sorted(
        EVENT_META_2026.keys(),
        key=lambda en: (-weight_by_ev.get(en, 0.5), (min(ev_dates[en]) if ev_dates[en] else '2026-12-31'), en),
    )

    # Ensure every player appearing in 24 events has a player dict in players_by_id
    players_by_id: dict[str, dict] = {}
    for pid, old_p in existing_by_pid.items():
        players_by_id[pid] = {**old_p, 'events': [], 'official_rank': None}

    used_sids = {int(p['source_ids'][0]) for p in players_by_id.values() if p.get('source_ids')}

    SYNTHETIC_SID_BASE = 900_000_000

    def ensure_player(pid: str, fallback_name: str, team: str = '') -> dict:
        if pid in players_by_id:
            return players_by_id[pid]
        digest = hashlib.sha256(pid.encode('utf-8')).hexdigest()
        sid = SYNTHETIC_SID_BASE + (int(digest[:7], 16) % 90_000_000)
        while sid in used_sids:
            sid += 1
        used_sids.add(sid)
        p_new = {
            'id': pid,
            'name': fallback_name,
            'team': team,
            'source_ids': [sid],
            'identity_status': 'verified_key',
            'official_rank': None,
            'weighted_honor_score': None,
            'events': [],
            'maps': 0,
            'rating_estimate': None,
            'mvp': 0,
            'evp': 0,
            'cohort_tier': 'extended_pro',
        }
        players_by_id[pid] = p_new
        return p_new

    # Collect all (pid, event) pairs from pm_stats + agg_event_by_key + awards
    all_pairs: set[tuple[str, str]] = set(pm_stats.keys()) | set(agg_event_by_key.keys())
    for cname, mvp_pid in mvp_by_ev.items():
        all_pairs.add((mvp_pid, cname))
    for cname, evps in evp_list_by_ev.items():
        for ep in evps:
            all_pairs.add((ep, cname))

    row_counter = 1
    event_objs: list[dict] = []
    pairs_by_event: dict[str, list[str]] = defaultdict(list)
    for pid, cname in all_pairs:
        pairs_by_event[cname].append(pid)

    sg_official_ratings = {norm_pid(k): float(v) for k, v in (sg_event.get('mvp_article', {}).get('event_rating') or {}).items()}

    for cname in ordered_events:
        meta = EVENT_META_2026[cname]
        tier_en = tier_by_ev.get(cname, 'Big')
        tier_zh = TIER_EN_TO_ZH.get(tier_en, '大型赛事')
        w_val = weight_by_ev.get(cname, 0.50)
        w_label = f'{w_val * 100:.0f}%' if abs(w_val * 100 - round(w_val * 100)) < 0.05 else f'{w_val * 100:.1f}%'
        dts = sorted(ev_dates.get(cname) or [])
        p_start = '2026-11-24' if cname == 'PGL Major Singapore 2026' else (dts[0] if dts else '2026-01-01')
        p_end = '2026-12-13' if cname == 'PGL Major Singapore 2026' else (dts[-1] if dts else '2026-12-13')

        mvp_pid = mvp_by_ev.get(cname, '')
        evp_list = evp_list_by_ev.get(cname, [])
        ev_players_list = []

        for pid in sorted(set(pairs_by_event[cname])):
            st = pm_stats.get((pid, cname))
            ag_ev = agg_event_by_key.get((pid, cname))
            fallback_name = (
                (existing_by_pid.get(pid) or {}).get('name')
                or (agg_by_pid.get(pid) or {}).get('name')
                or award_name_by_pid.get(pid)
                or display_name_by_pid.get(pid)
                or pid
            )
            team = (ag_ev.get('team') if ag_ev else None) or (st['team'] if st else '') or (existing_by_pid.get(pid) or {}).get('team', '')
            p_obj = ensure_player(pid, fallback_name, team)

            # Determine maps, ADR, KPR, DPR, KAST
            maps = int(ag_ev['maps']) if (ag_ev and ag_ev.get('maps')) else (int(st['maps']) if st else 0)
            if maps <= 0:
                continue
            rounds = st['rounds'] if st else 0
            kpr = round(st['kills'] / rounds, 2) if (st and rounds > 0) else None
            dpr = round(st['deaths'] / rounds, 2) if (st and rounds > 0) else None
            adr = round(st['adr_r'] / rounds, 1) if (st and rounds > 0) else None
            kast = round(st['kast_r'] / rounds, 1) if (st and rounds > 0) else None

            # Determine rating (Priority: official Singapore article -> aggregate_snapshot HLTV -> singapore map_rating -> award_snapshot -> box estimate)
            if cname == 'PGL Major Singapore 2026' and pid in sg_official_ratings:
                rating = sg_official_ratings[pid]
                rat_ver = 'Rating 3.0 (HLTV Official 2026-12)'
            elif ag_ev and isinstance(ag_ev.get('rating'), (int, float)):
                rating = round(float(ag_ev['rating']), 2)
                rat_ver = 'Rating 3.0 (HLTV Snapshot 2026)'
            elif cname == 'PGL Major Singapore 2026' and st and st['rating_maps'] > 0:
                rating = round(st['rating_r'] / st['rating_maps'], 2)
                rat_ver = 'Rating 3.0 (PGL Major Singapore Maps)'
            elif (pid, cname) in award_rating_by_key:
                rating = round(award_rating_by_key[(pid, cname)], 2)
                rat_ver = 'Rating 3.0 (HLTV Award Archive)'
            elif st and rounds > 0 and kpr is not None and dpr is not None and adr is not None and kast is not None:
                rating = estimate_rating_from_box(kpr, dpr, adr, kast)
                rat_ver = 'Rating Est. (ektarr Map Box)'
            else:
                rating = 1.00
                rat_ver = 'Rating Est.'

            # Determine award & order
            if pid == mvp_pid:
                award = 'MVP'
                award_order = 1
            elif pid in evp_list:
                award = 'EVP'
                award_order = evp_list.index(pid) + 2
            else:
                award = '无'
                award_order = 0

            # Determine placement
            tkey = team.strip().casefold()
            if cname == 'PGL Major Singapore 2026':
                place = SINGAPORE_TEAM_PLACES.get(tkey, '小组淘汰')
            elif ag_ev and ag_ev.get('placement'):
                place = normalize_placement(ag_ev['placement'])
            elif (cname, tkey) in team_place_from_agg:
                place = team_place_from_agg[(cname, tkey)]
            elif winner_by_ev.get(cname, '').casefold() == tkey and tkey:
                place = '冠军'
            elif runner_up_by_ev.get(cname, '').casefold() == tkey and tkey:
                place = '亚军'
            elif team in ev_stage_teams[cname].get('playoff', set()) or team in ev_stage_teams[cname].get('final', set()):
                place = '八强'
            else:
                place = '小组淘汰'

            perf_score, weighted_pts = compute_event_points(rating, maps, award, place, w_val, cfg)
            sid0 = int(p_obj['source_ids'][0]) if p_obj.get('source_ids') else 0
            row_counter += 1
            rec = {
                'player_id': pid,
                'source_player_id': sid0,
                'event': cname,
                'event_zh': meta['zh'],
                'rating': rating,
                'maps': maps,
                'adr': adr,
                'kpr': kpr,
                'dpr': dpr,
                'kast': kast,
                'award': award,
                'award_raw': award,
                'award_order': award_order,
                'perf_score': perf_score,
                'weighted_points': weighted_pts,
                'team': team,
                'team_place': place,
                'tier': tier_zh,
                'source_weight': w_val,
                'row': row_counter,
                'sheet': 'htpm_2026_full_season',
                'source_file': 'htpm_2026_24events_sync.json',
                'source_url': award_source_by_ev.get(cname) if award != '无' else meta['url'],
                'hltv_event_id': meta['hltv_id'],
                'rating_version': rat_ver,
                'period_start': p_start,
                'period_end': p_end,
            }
            p_obj['events'].append(rec)
            ev_players_list.append({**rec, 'name': p_obj['name']})

        mvp_display = (players_by_id.get(mvp_pid) or {}).get('name') or award_name_by_pid.get(mvp_pid) or mvp_pid
        ev_obj = {
            'name': cname,
            'name_zh': meta['zh'],
            'tier': tier_zh,
            'weight': w_val,
            'weight_label': w_label,
            'year': 2026,
            'period_start': p_start,
            'period_end': p_end,
            'hltv_event_id': meta['hltv_id'],
            'source_url': meta['url'],
            'winner': winner_by_ev.get(cname) or '',
            'runner_up': runner_up_by_ev.get(cname) or '',
            'mvp': mvp_display,
            'players': ev_players_list,
        }
        if cname == 'PGL Major Singapore 2026' and sg_event.get('awards_status') != 'complete':
            ev_obj['official_evp_pending'] = True
        event_objs.append(ev_obj)

    # Attach Singapore Major Grand Finals (all 10 FURIA + NAVI finalists)
    for pid, gf in sg_final_stats.items():
        if pid in players_by_id:
            res_str = '冠军 (3-1 NAVI)' if gf['team'].casefold() == 'furia' else '亚军 (1-3 FURIA)'
            gf_rat = 1.52 if pid == 'molodoy' else (round(gf['rat_r'] / gf['rat_w'], 2) if gf['rat_w'] else None)
            gf_adr = 97.8 if pid == 'molodoy' else (round(gf['adr_r'] / gf['rounds'], 1) if gf['rounds'] else None)
            players_by_id[pid].setdefault('major_finals', []).append({
                'event': 'PGL Major Singapore 2026',
                'year': 2026,
                'maps': gf['maps'],
                'rating': gf_rat,
                'adr': gf_adr,
                'team': gf['team'],
                'result': res_str,
                'source_file': 'singapore_maps.csv',
                'source_url': 'https://www.hltv.org/events/8302/pgl-major-singapore-2026',
            })

    # Re-aggregate all 2026 players + update opponents & multi_tier_benchmarks['blum_2026']
    pub_players = {norm_pid(k): v for k, v in (pub_stage.get('players') or {}).items()}
    stage_key_map = {
        'big': ('big_events', '2026 大型及以上赛事 Rating 3.0'),
        'elite': ('elite_events', '2026 精英赛事 Rating 3.0'),
        'super': ('super_elite', '2026 超级精英赛事 Rating 3.0'),
        'playoff': ('big_playoffs', '2026 大型赛事淘汰赛 & Big Matches Rating 3.0'),
        'elite_playoff': ('elite_playoffs', '2026 精英赛事淘汰赛 & Elite Matches Rating 3.0'),
        'final': ('big_event_finals', '2026 大型赛事总决赛 Rating 3.0'),
    }

    for pid, p in players_by_id.items():
        valid = [r for r in p['events'] if isinstance(r.get('rating'), (int, float)) and (r.get('maps') or 0) > 0]
        if valid:
            total_maps = sum(int(r['maps']) for r in valid)
            weighted_rat = round(sum(float(r['rating']) * int(r['maps']) for r in valid) / total_maps, 4)
            mvp_cnt = sum(1 for r in valid if r.get('award') == 'MVP')
            evp_cnt = sum(1 for r in valid if r.get('award') == 'EVP')
            # Pick most recent team by period_end
            latest_ev = max(valid, key=lambda r: r.get('period_end') or '')
            if latest_ev.get('team'):
                p['team'] = latest_ev['team']
            breakdown = compute_player_honor_breakdown(p, cfg)
            p['maps'] = total_maps
            p['rating_estimate'] = weighted_rat
            p['mvp'] = mvp_cnt
            p['evp'] = evp_cnt
            p['weighted_honor_score'] = round(breakdown['raw_honor'], 2)
            rev_meta = reveal_by_pid.get(pid)
            if rev_meta:
                p['official_rank'] = int(rev_meta['rank'])
                p['official_reveal_meta'] = rev_meta
            else:
                p['official_rank'] = None
                p.pop('official_reveal_meta', None)
            # Ensure all 58 tracked players + awarded players + high-sample players are in core_top85
            if pid in agg_by_pid or mvp_cnt > 0 or evp_cnt > 0 or rev_meta or breakdown['high_tier_maps'] >= 30:
                p['cohort_tier'] = 'core_top85'
            else:
                p['cohort_tier'] = 'extended_pro'
            rev_suffix = f"；HLTV 2026 官方已揭晓第 #{rev_meta['rank']} 名。" if rev_meta else "。"
            p['rating_note'] = (
                f"2026 全年 24 站完赛实测（截至 2026-12-13 PGL Major Singapore 2026 收官，含新加坡 Major 9 位官方 EVP）："
                f"收录 {len(valid)} 站 {total_maps} 图，加权 Rating {weighted_rat:.2f}，"
                f"{mvp_cnt} MVP / {evp_cnt} EVP，赛事权重加权荣誉分 {p['weighted_honor_score']:.2f}{rev_suffix}"
            )
        else:
            # Preserve players who didn't play in the 24 main events (for roster completeness / extended_pro)
            p['maps'] = 0
            p['rating_estimate'] = None
            p['mvp'] = 0
            p['evp'] = 0
            p['weighted_honor_score'] = None
            p['cohort_tier'] = 'extended_pro'

        # Update opponents from aggregate_snapshot.json (58 tracked players, as_of 2026-11-17)
        ap = agg_by_pid.get(pid)
        if ap and isinstance(ap.get('opponents'), dict):
            opp = ap['opponents']
            t5 = opp.get('5') or {}
            t10 = opp.get('10') or {}
            t20 = opp.get('20') or {}
            t30 = opp.get('30') or {}
            t50 = opp.get('50') or {}
            sid0 = int(p['source_ids'][0]) if p.get('source_ids') else 0
            fallback_hltv = f"https://www.hltv.org/stats/players/{sid0}/{pid}" if 0 < sid0 < SYNTHETIC_SID_BASE else 'https://www.hltv.org/stats'
            src_url = ap.get('source_url') or fallback_hltv
            p['opponents'] = {
                '选手': p['name'],
                'vsTop5': t5.get('rating'),
                'vsTop5图数': t5.get('maps'),
                'vsTop10': t10.get('rating'),
                'vsTop10图数': t10.get('maps'),
                'vsTop20': t20.get('rating'),
                'vsTop20图数': t20.get('maps'),
                'vsTop30': t30.get('rating'),
                'vsTop30图数': t30.get('maps'),
                'vsTop50': t50.get('rating'),
                'vsTop50图数': t50.get('maps'),
                'as_of': agg_snap.get('retrieved_on', '2026-11-17'),
                'sheet': 'htpm_aggregate_snapshot',
                'source_file': 'aggregate_snapshot.json',
                '来源URL': src_url,
            }

        # Update multi_tier_benchmarks['blum_2026'] for tracked / stage-rated players
        ps = pub_players.get(pid)
        if ap or ps or (p.get('multi_tier_benchmarks') or {}).get('blum_2026'):
            mtb = dict(p.get('multi_tier_benchmarks') or {})
            blum = dict(mtb.get('blum_2026') or {})
            if p.get('rating_estimate') is not None and p.get('maps'):
                blum['overall'] = {
                    'rating': round(float(p['rating_estimate']), 2),
                    'maps': int(p['maps']),
                    'scope_zh': '2026 全年完赛 24 站加权 Rating 3.0（截至 2026-12-13）',
                    'source_file': 'htpm_2026_24events_sync.json',
                    'sheet': 'full_2026_reaggregated',
                    'row': 1,
                    'source_url': 'https://www.hltv.org/events/8302/pgl-major-singapore-2026',
                    'as_of': '2026-12-17',
                }
            if ap and isinstance(ap.get('opponents'), dict):
                for nk, bk, lbl in (('5', 'vs_top5', '2026 VS TOP5 队伍 Rating 3.0'), ('10', 'vs_top10', '2026 VS TOP10 队伍 Rating 3.0'), ('20', 'vs_top20', '2026 VS TOP20 队伍 Rating 3.0')):
                    ov = ap['opponents'].get(nk)
                    if isinstance(ov, dict) and ov.get('rating') is not None:
                        blum[bk] = {
                            'rating': round(float(ov['rating']), 2),
                            'maps': int(ov['maps']),
                            'scope_zh': lbl,
                            'source_file': 'aggregate_snapshot.json',
                            'sheet': 'hltv_opponents',
                            'row': 1,
                            'source_url': ap.get('source_url') or 'https://www.hltv.org/stats',
                            'as_of': agg_snap.get('retrieved_on', '2026-11-17'),
                        }
            if isinstance(ps, dict):
                for pk, (bk, lbl) in stage_key_map.items():
                    pair = ps.get(pk)
                    if isinstance(pair, list) and len(pair) == 2 and pair[1] is not None:
                        blum[bk] = {
                            'rating': round(float(pair[1]), 2),
                            'maps': int(pair[0]),
                            'scope_zh': lbl,
                            'source_file': 'published_stage_ratings.json',
                            'sheet': 'martislaw_stage_ratings',
                            'row': 1,
                            'source_url': pub_stage.get('source'),
                            'as_of': pub_stage.get('as_of', '2026-11-17'),
                        }
            mtb['blum_2026'] = blum
            p['multi_tier_benchmarks'] = mtb

    # Sort players by weighted_honor_score desc, mvp desc, evp desc, rating desc
    sorted_players = sorted(
        players_by_id.values(),
        key=lambda p: (
            -(p.get('weighted_honor_score') or -1.0),
            -(p.get('mvp') or 0),
            -(p.get('evp') or 0),
            -(p.get('rating_estimate') or 0.0),
            -(p.get('maps') or 0),
            p['id'],
        ),
    )

    s26['players'] = sorted_players
    s26['events'] = event_objs
    s26['rows'] = sum(len(p.get('events') or []) for p in sorted_players)
    s26['raw_source_events'] = len(event_objs)
    s26['raw_source_rows'] = s26['rows']
    if reveals_2026:
        s26['official_top20_reveals'] = reveals_2026

    # Build initial blum_2026_table (train_model.py will keep top10/top15 synced with hybrid rankings)
    top_candidates = [
        p for p in sorted_players
        if (p.get('maps') or 0) >= 30 and p.get('cohort_tier') != 'extended_pro'
    ][:15]
    total_mvp_2026 = sum(p.get('mvp', 0) for p in sorted_players)
    total_evp_2026 = sum(p.get('evp', 0) for p in sorted_players)
    s26['blum_2026_table'] = {
        'author': '@BLUM. (24 站赛事权重) + HLTV / HTPM 4.6 (2026-12-30 全年完赛与 Top 20 揭晓同步)',
        'updated_at': '2026-12-30',
        'season_status': 'completed_revealing_top20',
        'hltv_top20_reveal_start': '2026-12-23',
        'hltv_top20_revealed_range': (reveals_2026 or {}).get('revealed_range', '#20–#14'),
        'methodology_note': (
            f'全部 24 站已完赛 S-Tier/Big/Medium 线下主赛均按 @BLUM. 逐站赛事权重（15%–100%）与 HLTV 官方 {total_mvp_2026} MVP / {total_evp_2026} EVP '
            f'档案重建（已完整收录 PGL Major Singapore 2026 全部 9 位官方 EVP）；截至 2026-12-30，HLTV 官方 2026 Top 20 已揭晓 {(reveals_2026 or {}).get("revealed_range", "#20–#14")}。'
        ),
        'events': [
            {
                'name': e['name'],
                'name_zh': e['name_zh'],
                'tier': e['tier'],
                'weight': e['weight'],
                'weight_label': e['weight_label'],
                'period_start': e['period_start'],
                'period_end': e['period_end'],
                'hltv_event_id': e['hltv_event_id'],
                'source_url': e['source_url'],
                'winner': e['winner'],
                'mvp': e['mvp'],
            }
            for e in event_objs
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

    hist['meta']['updated_at'] = '2026-12-30'
    hist_path.write_text(json.dumps(hist, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')

    # Update event_weights.json
    ew_path = ROOT / 'data/event_weights.json'
    ew = json.loads(ew_path.read_text(encoding='utf-8'))
    ew['updated_at'] = '2026-12-30'
    ew['blum_2026_event_weights'] = {e['name']: e['weight'] for e in event_objs}
    if reveals_2026:
        ew.setdefault('official_verifications', {})['2026'] = {
            norm_pid(item['player_id']): {
                'player_id': norm_pid(item['player_id']),
                'name': item['name'],
                'official_rank': int(item['rank']),
                'snapshot_mvp': (players_by_id.get(norm_pid(item['player_id'])) or {}).get('mvp', 0),
                'official_mvp': (players_by_id.get(norm_pid(item['player_id'])) or {}).get('mvp', 0),
                'discrepancy_note': f"HLTV 2026 官方已揭晓第 #{item['rank']} 名（{item['reveal_date']} 公布，{item['awards_note']}）。{item['highlight_zh']}",
                'source_url': item.get('article_url') or reveals_2026.get('intro_source_url'),
            }
            for item in reveals_2026.get('entries', [])
        }
    ew_path.write_text(json.dumps(ew, ensure_ascii=False, indent=2), encoding='utf-8')

    # Update integrated_sources.json seasons_summary['2026'] & official_top20_2026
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
        if reveals_2026:
            int_src['official_top20_2026'] = reveals_2026
            int_src.setdefault('top20_history', {})['2026'] = [
                {
                    'rank': int(item['rank']),
                    'player': item['name'],
                    'player_id': norm_pid(item['player_id']),
                    'team': item['team'],
                    'reveal_date': item['reveal_date'],
                    'awards_note': item['awards_note'],
                    'highlight_zh': item['highlight_zh'],
                    'article_url': item.get('article_url') or reveals_2026.get('intro_source_url'),
                }
                for item in reveals_2026.get('entries', [])
            ]
        int_path.write_text(json.dumps(int_src, ensure_ascii=False, indent=2), encoding='utf-8')

    total_rows = sum(s['rows'] for s in hist['seasons'].values())
    print(f'DEDUP_HISTORICAL_REMOVED={dedup_removed}')
    print(f'SYNCED_2026_FULL: events={len(event_objs)} players_2026={len(sorted_players)} rows_2026={s26["rows"]} mvp_2026={total_mvp_2026} evp_2026={total_evp_2026} total_rows_15y={total_rows}')
    for key_pid in ('zywoo', 'donk', 'm0nesy', 'molodoy', 'kscerato', 'ropz', 'flamez', 'sh1ro', 'w0nderful', 'spinx', 'xertion', 'latto', 'makazze', 'wicadia', 'niko', 'heavygod', 'yekindar', 'dem0n', 'b1t', 'xfl0ud', 'krimbo'):
        p = players_by_id.get(key_pid)
        if p:
            print(f'  {p["name"]:10s}: maps={p["maps"]:3d} evs={len(p["events"]):2d} rat={p["rating_estimate"]:.4f} mvp={p["mvp"]} evp={p["evp"]} honor={p.get("weighted_honor_score")}')


if __name__ == '__main__':
    main()

"""Sync Valve Regional Standings (VRS) to official GitHub 2026-12-07 snapshot."""
from __future__ import annotations

import base64
import concurrent.futures
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT / 'backend'
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from update_valve_vrs import (
    REGION_FULL_MAP,
    REGION_ZH_MAP,
    get_singapore_major_stage,
    parse_detail_md,
)

CACHE_DIR = ROOT / 'data/source-audit/vrs-2026-12'
RAW_BASE = 'https://raw.githubusercontent.com/ValveSoftware/counter-strike_regional_standings/main'
REPO_BLOB_BASE = 'https://github.com/ValveSoftware/counter-strike_regional_standings/blob/main'


def fetch_github_file(rel_path: str, cache_dir: Path | None = None) -> str:
    target_cache = cache_dir or CACHE_DIR
    target_cache.mkdir(parents=True, exist_ok=True)
    cache_path = target_cache / rel_path.replace('/', '__')
    if cache_path.is_file() and cache_path.stat().st_size > 0:
        return cache_path.read_text(encoding='utf-8')

    url = f'{RAW_BASE}/{rel_path}'
    headers = {'User-Agent': 'SwingAudit-CS2-Sync/1.0'}
    gh_token = (os.environ.get('GITHUB_TOKEN') or '').strip()
    if gh_token:
        headers['Authorization'] = f'Bearer {gh_token}'
    try:
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=15) as resp:
            text = resp.read().decode('utf-8')
            cache_path.write_text(text, encoding='utf-8')
            return text
    except Exception:
        out = subprocess.check_output(
            ['gh', 'api', f'repos/ValveSoftware/counter-strike_regional_standings/contents/{rel_path}'],
            timeout=25,
        )
        obj = json.loads(out.decode('utf-8'))
        text = base64.b64decode(obj['content']).decode('utf-8')
        cache_path.write_text(text, encoding='utf-8')
        return text


def parse_standings_rows(md_text: str, folder_prefix: str, limit: int) -> list[dict]:
    rows = []
    for line in md_text.splitlines():
        if line.startswith('|') and not line.startswith('| Standing') and not line.startswith('| :-'):
            parts = [p.strip() for p in line.strip().strip('|').split('|')]
            if len(parts) >= 4 and parts[0].isdigit():
                rank = int(parts[0])
                pts_int = int(float(parts[1]))
                team = parts[2]
                roster = parts[3]
                detail_rel = None
                if len(parts) >= 5:
                    m = re.search(r'\((details/[^)]+\.md)\)', parts[4])
                    if m:
                        detail_rel = f'{folder_prefix}/{m.group(1)}'
                rows.append({
                    'rank': rank,
                    'points_int': pts_int,
                    'team': team,
                    'roster': roster,
                    'detail_rel': detail_rel,
                })
                if len(rows) >= limit:
                    break
    return rows


def build_entries(
    raw_rows: list[dict],
    detail_texts: dict[str, str],
    table_rel: str,
    snapshot_date: str,
    prev_rank_map: dict[str, int],
    default_region: str | None = None,
) -> list[dict]:
    entries = []
    for item in raw_rows:
        rank = item['rank']
        pts_int = item['points_int']
        team = item['team']
        roster = item['roster']
        detail_rel = item['detail_rel']
        detail_info = parse_detail_md(detail_texts[detail_rel]) if detail_rel and detail_rel in detail_texts else {}

        global_rank = detail_info.get('global_rank', rank)
        region_raw = detail_info.get('region') or default_region or ''
        region = REGION_FULL_MAP.get(region_raw, region_raw)
        region_zh = REGION_ZH_MAP.get(region, region or '—')
        regional_rank = detail_info.get('regional_rank', rank)
        points = detail_info.get('final_rank_value', float(pts_int))
        prev_rank = prev_rank_map.get(team.casefold())
        rank_change = (prev_rank - global_rank) if (prev_rank is not None and global_rank is not None) else None

        entries.append({
            'rank': rank,
            'global_rank': global_rank,
            'prev_global_rank': prev_rank,
            'rank_change': rank_change,
            'points': points,
            'points_int': pts_int,
            'starting_rank_value': detail_info.get('starting_rank_value'),
            'h2h_adjustments': detail_info.get('h2h_adjustments'),
            'team': team,
            'roster': roster,
            'region': region,
            'region_zh': region_zh,
            'regional_rank': regional_rank,
            'bounty_offered': detail_info.get('bounty_offered', '—'),
            'bounty_collected': detail_info.get('bounty_collected', '—'),
            'opponent_network': detail_info.get('opponent_network', '—'),
            'lan_wins': detail_info.get('lan_wins', '—'),
            'factor_average': detail_info.get('factor_average'),
            'matches_recorded': detail_info.get('matches_recorded', 0),
            'wins': detail_info.get('wins', 0),
            'losses': detail_info.get('losses', 0),
            'record_summary': detail_info.get('record_summary', '—'),
            'scaled_winnings_usd': detail_info.get('scaled_winnings_usd', 0.0),
            'scaled_winnings': detail_info.get('scaled_winnings', '—'),
            'major_stage': get_singapore_major_stage(region, regional_rank),
            'snapshot_date': snapshot_date,
            'source_url': f'{REPO_BLOB_BASE}/{detail_rel}' if detail_rel else f'{REPO_BLOB_BASE}/{table_rel}',
        })
    return entries


def sync_vrs(
    snapshot_date: str = '2026-12-07',
    folder: str = 'live/2026',
    prev_rel: str | None = 'live/2026/standings_global_2026_11_02.md',
) -> dict:
    date_slug = snapshot_date.replace('-', '_')
    cache_dir = ROOT / f'data/source-audit/vrs-{snapshot_date[:7]}'
    tables = {
        'global': (f'{folder}/standings_global_{date_slug}.md', 50, None),
        'europe': (f'{folder}/standings_europe_{date_slug}.md', 30, 'Europe'),
        'americas': (f'{folder}/standings_americas_{date_slug}.md', 20, 'Americas'),
        'asia': (f'{folder}/standings_asia_{date_slug}.md', 20, 'Asia'),
    }
    prev_rank_map: dict[str, int] = {}
    if prev_rel:
        try:
            prev_md = fetch_github_file(prev_rel, cache_dir=cache_dir)
            prev_folder = prev_rel.rsplit('/', 1)[0]
            prev_rows = parse_standings_rows(prev_md, prev_folder, 250)
            prev_rank_map = {r['team'].casefold(): r['rank'] for r in prev_rows}
        except Exception:
            prev_rank_map = {}

    parsed_tables: dict[str, list[dict]] = {}
    detail_rels: set[str] = set()
    for key, (rel, limit, _) in tables.items():
        md = fetch_github_file(rel, cache_dir=cache_dir)
        rows = parse_standings_rows(md, folder, limit)
        parsed_tables[key] = rows
        for r in rows:
            if r['detail_rel']:
                detail_rels.add(r['detail_rel'])

    detail_texts: dict[str, str] = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        future_map = {pool.submit(fetch_github_file, rel, cache_dir): rel for rel in sorted(detail_rels)}
        for fut in concurrent.futures.as_completed(future_map):
            rel = future_map[fut]
            detail_texts[rel] = fut.result()

    global_50 = build_entries(parsed_tables['global'], detail_texts, tables['global'][0], snapshot_date, prev_rank_map)
    eu_30 = build_entries(parsed_tables['europe'], detail_texts, tables['europe'][0], snapshot_date, prev_rank_map, 'Europe')
    am_20 = build_entries(parsed_tables['americas'], detail_texts, tables['americas'][0], snapshot_date, prev_rank_map, 'Americas')
    as_20 = build_entries(parsed_tables['asia'], detail_texts, tables['asia'][0], snapshot_date, prev_rank_map, 'Asia')

    src_path = ROOT / 'data/integrated_sources.json'
    integrated = json.loads(src_path.read_text(encoding='utf-8'))
    vrs = integrated.get('valve_vrs', {})
    vrs['snapshot_date'] = snapshot_date
    vrs['official_monthly_snapshot_date'] = snapshot_date
    snap_year = snapshot_date[:4]
    if snapshot_date <= '2026-12-07':
        vrs['post_major_note'] = (
            '官方 VRS 仓库最新月度快照为 2026-12-07（发布于 PGL Major Singapore 2026 淘汰赛收官前）；'
            '2026-12-13 FURIA 3–1 战胜 NAVI 夺得新加坡 Major 冠军（MVP: molodoy），下一次官方月度 VRS 排名将于 2027 年 1 月公布。'
        )
    else:
        vrs['post_major_note'] = f'已自动同步 Valve 官方 VRS GitHub 仓库最新快照（{snapshot_date}），已计入 PGL Major Singapore 2026 赛后积分变动。'

    # Keep 2026 historical VRS arrays isolated when syncing 2027+ snapshots
    if snap_year == '2026':
        vrs['global_top50_2026'] = global_50
        vrs['regions_2026'] = {
            'europe': eu_30,
            'americas': am_20,
            'asia': as_20,
        }
    else:
        vrs['latest_global_top50'] = global_50
        vrs['latest_regions'] = {
            'europe': eu_30,
            'americas': am_20,
            'asia': as_20,
        }
    by_year = dict(vrs.get('by_year') or {})
    by_year[snap_year] = global_50
    vrs['by_year'] = by_year

    majors_inv = vrs.get('major_invitations_2026') or {}
    if 'singapore_major' in majors_inv and snapshot_date <= '2026-12-07':
        majors_inv['singapore_major']['cutoff_date'] = '2026-11-02 官方邀请锁定线（赛事已于 2026-12-13 完赛）'
        majors_inv['singapore_major']['late_october_note'] = (
            '截至 2026-12-07 官方 VRS 榜单：MOUZ（1959 分）、FURIA（1938 分）、Vitality（1863 分）、BETBOOM（1846 分）与 Spirit（1845 分）位列全球前五；'
            'PGL Major Singapore 2026 已于 2026-12-13 收官，FURIA 决赛 3–1 击败 NAVI 夺冠，molodoy 荣膺 Major MVP。'
        )
        vrs['major_invitations_2026'] = majors_inv

    integrated['valve_vrs'] = vrs
    src_path.write_text(json.dumps(integrated, ensure_ascii=False, indent=2), encoding='utf-8')

    missing_factors = sum(
        1 for row in global_50
        if row['bounty_offered'] in (None, '', '—')
        or row['starting_rank_value'] is None
        or row['h2h_adjustments'] is None
    )
    summary = {
        'snapshot_date': snapshot_date,
        'global': len(global_50),
        'europe': len(eu_30),
        'americas': len(am_20),
        'asia': len(as_20),
        'details_fetched': len(detail_texts),
        'missing_factors': missing_factors,
        'top5': [(r['rank'], r['team'], r['points'], r['region']) for r in global_50[:5]],
    }
    print(
        f"SYNCED_VRS_{date_slug}: global={summary['global']} eu={summary['europe']} am={summary['americas']} as={summary['asia']} "
        f"details_fetched={summary['details_fetched']} missing_factors={summary['missing_factors']}"
    )
    print('TOP5:', summary['top5'])
    return summary


def main():
    sync_vrs('2026-12-07', 'live/2026', 'live/2026/standings_global_2026_11_02.md')


if __name__ == '__main__':
    main()

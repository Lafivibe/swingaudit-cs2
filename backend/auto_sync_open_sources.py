"""Compliant open-source daily sync orchestrator for SwingAudit CS2.

Strictly avoids scraping disallowed HLTV paths (/stats, /results, /matches, /events/archive)
or bypassing Cloudflare challenges. Reads ONLY compliant, open upstream sources:
  1. Liquipedia Counter-Strike MediaWiki API (HLTV/Top_20_Players wikitext)
  2. HLTV official news-sitemap.xml (explicitly listed in hltv.org/robots.txt)
  3. Valve official Regional Standings GitHub repository (ValveSoftware/counter-strike_regional_standings)
  4. Community HTPM GitHub repository (SHISGAY114514/hltv-top20-predictor) commit check

When upstream data changes (or --force-rebuild is passed), rebuilds historical.json,
model-report.json, completeness-report.json, and ~12.4 MB data/runtime/ shards offline.
"""
from __future__ import annotations

import argparse
import gzip
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT / 'backend'
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from sync_2026_season_final import norm_pid
from sync_valve_vrs_2026_final import sync_vrs

USER_AGENT = 'SwingAuditCS2/1.0 (https://github.com/Lafivibe/swingaudit-cs2; compliant-open-source-sync)'
LIQUIPEDIA_API_URL = (
    'https://liquipedia.net/counterstrike/api.php?'
    + urllib.parse.urlencode({
        'action': 'parse',
        'page': 'HLTV/Top_20_Players',
        'prop': 'wikitext',
        'format': 'json',
    })
)
HLTV_NEWS_SITEMAP_URL = 'https://www.hltv.org/news-sitemap.xml'
VRS_REPO_API = 'https://api.github.com/repos/ValveSoftware/counter-strike_regional_standings/contents'
HTPM_REPO_API = 'https://api.github.com/repos/SHISGAY114514/hltv-top20-predictor/commits?per_page=1'

REVEALS_PATH = ROOT / 'data/source-audit/hltv-official/top20_2026_reveals.json'
SYNC_STATUS_PATH = ROOT / 'data/sync_status.json'
INTEGRATED_SOURCES_PATH = ROOT / 'data/integrated_sources.json'
HTPM_MANIFEST_PATH = ROOT / 'data/source-audit/htpm-2026/manifest.json'

TEAM_SLUG_DISPLAY = {
    'g2': 'G2',
    'g2 esports': 'G2',
    'falcons': 'Falcons',
    'team falcons': 'Falcons',
    'furia': 'FURIA',
    'furia esports': 'FURIA',
    'mouz': 'MOUZ',
    'vitality': 'Vitality',
    'team vitality': 'Vitality',
    'spirit': 'Spirit',
    'team spirit': 'Spirit',
    'navi': 'Natus Vincere',
    'natus vincere': 'Natus Vincere',
    'aurora': 'Aurora',
    'aurora gaming': 'Aurora',
    'legacy': 'Legacy',
    'fut': 'FUT',
    'fut esports': 'FUT',
    'the mongolz': 'The MongolZ',
    'mongolz': 'The MongolZ',
    'liquid': 'Liquid',
    'team liquid': 'Liquid',
    'faze': 'FaZe',
    'faze clan': 'FaZe',
    'astralis': 'Astralis',
    'nip': 'NIP',
    'ninjas in pyjamas': 'NIP',
    'eternal fire': 'Eternal Fire',
    'heroic': 'HEROIC',
    'virtus.pro': 'Virtus.pro',
    'betboom': 'BetBoom',
    'parivision': 'PARIVISION',
    '3dmax': '3DMAX',
    'gamerlegion': 'GamerLegion',
    'complexity': 'Complexity',
}


def _now_utc_and_beijing() -> tuple[str, str]:
    now_utc = datetime.now(timezone.utc)
    now_bj = now_utc.astimezone(timezone(timedelta(hours=8)))
    return now_utc.strftime('%Y-%m-%dT%H:%M:%SZ'), now_bj.strftime('%Y-%m-%d %H:%M:%S +08:00')


def _http_get_text(url: str, timeout: int = 18, github_auth: bool = False) -> tuple[int, str]:
    headers = {
        'User-Agent': USER_AGENT,
        'Accept-Encoding': 'gzip',
    }
    if github_auth:
        headers['Accept'] = 'application/vnd.github+json'
        token = (os.environ.get('GITHUB_TOKEN') or '').strip()
        if token:
            headers['Authorization'] = f'Bearer {token}'
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read()
            if (resp.headers.get('Content-Encoding') or '').lower() == 'gzip':
                raw = gzip.decompress(raw)
            return resp.status, raw.decode('utf-8', errors='replace')
    except urllib.error.HTTPError as exc:
        if github_auth and exc.code == 403 and url.startswith('https://api.github.com/'):
            ep = url[len('https://api.github.com/'):]
            try:
                p = subprocess.run(['gh', 'api', ep], capture_output=True, text=True, encoding='utf-8', timeout=timeout)
                if p.returncode == 0 and p.stdout.strip():
                    return 200, p.stdout
            except Exception:
                pass
        return exc.code, str(exc)
    except Exception as exc:
        return -1, str(exc)


def _format_team_slug(slug: str) -> str:
    clean = re.sub(r'\s+', ' ', (slug or '').strip())
    if not clean:
        return ''
    return TEAM_SLUG_DISPLAY.get(clean.casefold(), clean)


def parse_liquipedia_top20_wikitext(wikitext: str, year: str = '2026') -> list[dict[str, Any]]:
    """Parse the year table from Liquipedia HLTV/Top_20_Players wikitext."""
    marker = f'{{{{HiddenSort|{year}}}}}'
    start = wikitext.find(marker)
    if start < 0:
        return []
    end = wikitext.find('\n|}', start)
    table_text = wikitext[start:end + 3] if end > start else wikitext[start:start + 6000]

    entries: list[dict[str, Any]] = []
    seen_ranks: set[int] = set()
    for block in table_text.split('\n|-'):
        # Strip HTML comments so commented-out placeholders are ignored
        clean_block = re.sub(r'<!--.*?-->', '', block, flags=re.S)
        lines = [ln.strip() for ln in clean_block.splitlines() if ln.strip().startswith('|')]
        if len(lines) < 3:
            continue
        # Rank is the trailing integer on the first cell line
        m_rank = re.search(r'\|\s*(\d{1,2})\s*$', lines[0])
        if not m_rank:
            continue
        rank = int(m_rank.group(1))
        if not (1 <= rank <= 20) or rank in seen_ranks:
            continue

        player_line = lines[1]
        m_player = re.search(r"\[\[(?:[^|\]]+\|)?([^\]]+)\]\]", player_line)
        if not m_player:
            continue
        name = m_player.group(1).strip()
        if not name:
            continue

        team_line = lines[2]
        team_matches = re.findall(r'\{\{TeamIcon\|([^|}]+)(?:\|([^|}]+))?', team_line)
        teams = [_format_team_slug(t[0]) for t in team_matches if t[0].strip()]
        team_str = ' / '.join(dict.fromkeys(t for t in teams if t))
        reveal_date = None
        for _, dt_raw in team_matches:
            if re.fullmatch(r'\d{4}-\d{2}-\d{2}', (dt_raw or '').strip()):
                reveal_date = dt_raw.strip()
                break

        article_url = None
        if len(lines) >= 4:
            m_url = re.search(r'\{\{ExternalLink\|(https?://[^}|]+)', lines[3])
            if m_url:
                article_url = m_url.group(1).strip()

        seen_ranks.add(rank)
        entries.append({
            'rank': rank,
            'player_id': norm_pid(name),
            'name': name,
            'team': team_str,
            'reveal_date': reveal_date,
            'article_url': article_url,
            'source': 'liquipedia',
        })

    entries.sort(key=lambda x: x['rank'])
    return entries


def parse_hltv_news_sitemap(xml_text: str, year: str = '2026') -> list[dict[str, Any]]:
    """Parse HLTV robots.txt-allowed news-sitemap.xml for Top 20 reveal articles."""
    if not xml_text or '<urlset' not in xml_text:
        return []
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        return []

    ns = {
        'sm': 'http://www.sitemaps.org/schemas/sitemap/0.9',
        'news': 'http://www.google.com/schemas/sitemap-news/0.9',
    }
    slug_re = re.compile(rf'/news/\d+/top-20-players-of-{re.escape(year)}-([a-z0-9_-]+)-(\d{{1,2}})(?:$|[/?#])', re.I)
    title_re = re.compile(rf'Top\s+20\s+players\s+of\s+{re.escape(year)}:\s*([^(|]+?)\s*\((\d{{1,2}})\)', re.I)

    found: list[dict[str, Any]] = []
    seen_ranks: set[int] = set()
    for url_el in root.findall('sm:url', ns):
        loc = (url_el.findtext('sm:loc', default='', namespaces=ns) or '').strip()
        if f'top-20-players-of-{year}' not in loc.lower():
            continue
        title = (url_el.findtext('news:news/news:title', default='', namespaces=ns) or '').strip()
        pub_raw = (url_el.findtext('news:news/news:publication_date', default='', namespaces=ns) or '').strip()
        pub_date = pub_raw[:10] if re.match(r'\d{4}-\d{2}-\d{2}', pub_raw) else None

        name = None
        rank = None
        m_title = title_re.search(title)
        if m_title:
            name = m_title.group(1).strip()
            rank = int(m_title.group(2))
        else:
            m_slug = slug_re.search(loc)
            if m_slug:
                name = m_slug.group(1).strip()
                rank = int(m_slug.group(2))

        if not name or rank is None or not (1 <= rank <= 20) or rank in seen_ranks:
            continue
        seen_ranks.add(rank)
        found.append({
            'rank': rank,
            'player_id': norm_pid(name),
            'name': name,
            'reveal_date': pub_date,
            'article_url': loc,
            'source': 'hltv_news_sitemap',
        })

    found.sort(key=lambda x: x['rank'])
    return found


def _compute_revealed_range(ranks: list[int]) -> str:
    if not ranks:
        return '待揭晓'
    lo, hi = min(ranks), max(ranks)
    if lo == hi:
        return f'#{lo}'
    return f'#{hi}–#{lo}'


def merge_top20_reveals(
    existing: dict[str, Any],
    liquipedia_rows: list[dict[str, Any]],
    sitemap_rows: list[dict[str, Any]],
    season_players_by_id: dict[str, dict[str, Any]] | None = None,
    today_str: str | None = None,
) -> tuple[dict[str, Any], bool]:
    """Monotonically merge open-source Top 20 reveals without overwriting curated notes."""
    season_players_by_id = season_players_by_id or {}
    existing_entries = list(existing.get('entries') or [])
    by_rank: dict[int, dict[str, Any]] = {int(e['rank']): dict(e) for e in existing_entries if 1 <= int(e.get('rank', 0)) <= 20}

    # Combine incoming rows by rank: Liquipedia supplies full table (team + shortlink),
    # HLTV news-sitemap supplies canonical long article_url and freshest reveal date.
    incoming_by_rank: dict[int, dict[str, Any]] = {}
    for row in liquipedia_rows:
        rk = int(row['rank'])
        if 1 <= rk <= 20:
            incoming_by_rank[rk] = dict(row)
    for row in sitemap_rows:
        rk = int(row['rank'])
        if 1 <= rk <= 20:
            cur = incoming_by_rank.get(rk)
            if cur:
                if row.get('article_url'):
                    cur['article_url'] = row['article_url']
                if row.get('reveal_date') and not cur.get('reveal_date'):
                    cur['reveal_date'] = row['reveal_date']
                if row.get('name') and cur['name'].islower():
                    cur['name'] = row['name']
            else:
                incoming_by_rank[rk] = dict(row)

    # Monotonic guard: if upstream returned nothing, keep existing untouched
    if not incoming_by_rank:
        return existing, False

    changed = False
    for rk, inc in sorted(incoming_by_rank.items()):
        pid = norm_pid(inc.get('player_id') or inc.get('name', ''))
        if not pid:
            continue
        p_rec = season_players_by_id.get(pid) or {}
        if rk in by_rank:
            cur = by_rank[rk]
            # Preserve curated Chinese notes; backfill/upgrade article_url & reveal_date
            inc_url = inc.get('article_url')
            if inc_url:
                cur_url = cur.get('article_url') or ''
                is_upgrade = (not cur_url) or ('/n/' in cur_url and '/news/' in inc_url)
                if is_upgrade and cur_url != inc_url:
                    cur['article_url'] = inc_url
                    changed = True
            if inc.get('reveal_date') and not cur.get('reveal_date'):
                cur['reveal_date'] = inc['reveal_date']
                changed = True
            if inc.get('team') and cur.get('team') in (None, '', '—'):
                cur['team'] = inc['team']
                changed = True
            if inc.get('name') and cur.get('name', '').islower() and not inc['name'].islower():
                cur['name'] = inc['name']
                changed = True
        else:
            name = inc.get('name') or p_rec.get('name') or pid
            team = inc.get('team') or p_rec.get('team') or '—'
            mvp_c = p_rec.get('mvp', 0)
            evp_c = p_rec.get('evp', 0)
            rat = p_rec.get('rating_estimate')
            awards_note = f'{mvp_c} MVP / {evp_c} EVP' if (mvp_c or evp_c) else '2026 年度 Top 20 官方入选'
            rat_note = f'{rat:.2f}（本站 24 站加权）' if isinstance(rat, (int, float)) else '—'
            highlight = (
                f'入选 HLTV 2026 年度 Top 20 第 #{rk} 名'
                + (f'，全年收获 {mvp_c} MVP / {evp_c} EVP' if (mvp_c or evp_c) else '')
                + (f'、加权 Rating {rat:.2f}。' if isinstance(rat, (int, float)) else '。')
            )
            by_rank[rk] = {
                'rank': rk,
                'player_id': pid,
                'name': name,
                'team': team,
                'reveal_date': inc.get('reveal_date') or today_str or existing.get('as_of'),
                'hltv_rating_note': rat_note,
                'awards_note': awards_note,
                'highlight_zh': highlight,
                'bold_prediction': None,
                'article_url': inc.get('article_url') or existing.get('intro_source_url'),
            }
            changed = True

    merged_entries = [by_rank[rk] for rk in sorted(by_rank.keys())]
    ranks = [int(e['rank']) for e in merged_entries]
    revealed_count = len(merged_entries)
    revealed_range = _compute_revealed_range(ranks)
    status = 'complete' if revealed_count >= 20 else 'revealing'
    latest_date = max((e.get('reveal_date') or '' for e in merged_entries), default='')
    as_of = max(existing.get('as_of') or '', latest_date, today_str or '')
    if revealed_count >= 20:
        next_reveal = '2026 年度 HLTV Top 20 全部 20 席已完整揭晓。'
    else:
        next_rank = min(ranks) - 1 if ranks else 20
        next_reveal = f'#{next_rank} 待揭晓（每日 17:00 CET 公布；Top 3 将于 2027-01-09 贝尔格莱德 HLTV Awards 现场揭晓）'

    updated = {
        **existing,
        'as_of': as_of or existing.get('as_of'),
        'status': status,
        'revealed_count': revealed_count,
        'total_slots': 20,
        'revealed_range': revealed_range,
        'next_reveal': next_reveal,
        'entries': merged_entries,
    }
    if (
        updated.get('revealed_count') != existing.get('revealed_count')
        or updated.get('revealed_range') != existing.get('revealed_range')
        or updated.get('status') != existing.get('status')
    ):
        changed = True
    return updated, changed


def discover_latest_vrs_snapshot(folders: tuple[str, ...] = ('live/2026', 'live/2027')) -> dict[str, Any]:
    """Query Valve official VRS GitHub repo for the latest global standings snapshot."""
    candidates: list[tuple[str, str, str]] = []
    errors: list[str] = []
    for folder in folders:
        st, body = _http_get_text(f'{VRS_REPO_API}/{folder}', timeout=15, github_auth=True)
        if st == 404:
            continue
        if st != 200:
            errors.append(f'{folder}: HTTP {st}')
            continue
        try:
            items = json.loads(body)
        except Exception as exc:
            errors.append(f'{folder}: parse_error {exc}')
            continue
        if not isinstance(items, list):
            continue
        for item in items:
            name = str(item.get('name') or '')
            m = re.fullmatch(r'standings_global_(\d{4})_(\d{2})_(\d{2})\.md', name)
            if m:
                dt = f'{m.group(1)}-{m.group(2)}-{m.group(3)}'
                candidates.append((dt, folder, f'{folder}/{name}'))
    if not candidates:
        return {'ok': False, 'error': '; '.join(errors) or 'no snapshots found'}
    candidates.sort(key=lambda x: x[0])
    latest_dt, latest_folder, latest_rel = candidates[-1]
    prev_rel = candidates[-2][2] if len(candidates) >= 2 else None
    return {
        'ok': True,
        'latest_date': latest_dt,
        'folder': latest_folder,
        'latest_rel': latest_rel,
        'prev_rel': prev_rel,
        'total_discovered': len(candidates),
    }


def check_htpm_upstream() -> dict[str, Any]:
    """Check SHISGAY114514/hltv-top20-predictor latest commit SHA."""
    local_sha = ''
    if HTPM_MANIFEST_PATH.is_file():
        try:
            local_sha = str(json.loads(HTPM_MANIFEST_PATH.read_text(encoding='utf-8')).get('commit') or '')
        except Exception:
            local_sha = ''
    st, body = _http_get_text(HTPM_REPO_API, timeout=15, github_auth=True)
    if st != 200:
        return {'status': 'degraded', 'local_commit': local_sha, 'error': f'HTTP {st}'}
    try:
        commits = json.loads(body)
        top = commits[0] if isinstance(commits, list) and commits else {}
        remote_sha = str(top.get('sha') or '')[:7]
        remote_date = str((top.get('commit') or {}).get('author', {}).get('date') or '')[:10]
        remote_msg = str((top.get('commit') or {}).get('message') or '').splitlines()[0][:120]
        return {
            'status': 'ok',
            'local_commit': local_sha,
            'remote_commit': remote_sha,
            'remote_date': remote_date,
            'remote_message': remote_msg,
            'has_newer_upstream': bool(remote_sha and local_sha and not remote_sha.startswith(local_sha[:7])),
        }
    except Exception as exc:
        return {'status': 'degraded', 'local_commit': local_sha, 'error': str(exc)}


def run_rebuild_pipeline() -> dict[str, Any]:
    """Run deterministic offline data sync -> model retrain -> audit refresh -> runtime shards."""
    steps = [
        'backend/sync_2026_season_final.py',
        'backend/train_model.py',
        'backend/build_runtime_store.py',
    ]
    logs: dict[str, str] = {}
    for script in steps[:2]:
        p = subprocess.run(
            [sys.executable, str(ROOT / script)],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            encoding='utf-8',
        )
        if p.returncode != 0:
            raise RuntimeError(f'{script} failed (exit {p.returncode}): {p.stderr[-500:]}')
        logs[script] = (p.stdout or '').strip().splitlines()[-1] if p.stdout else 'ok'

    # Refresh completeness-report.json preserving verified_datasets_registry
    import research
    comp_path = ROOT / 'data/completeness-report.json'
    old_comp = json.loads(comp_path.read_text(encoding='utf-8')) if comp_path.is_file() else {}
    new_comp = research.audit(research.load_data())
    if 'verified_datasets_registry' in old_comp:
        new_comp['verified_datasets_registry'] = old_comp['verified_datasets_registry']
    comp_path.write_text(json.dumps(new_comp, ensure_ascii=False, indent=2), encoding='utf-8')
    logs['completeness-report.json'] = f"2026_official_ranked={new_comp['seasons']['2026']['official_ranked_players']}"

    p_rt = subprocess.run(
        [sys.executable, str(ROOT / steps[2])],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        encoding='utf-8',
    )
    if p_rt.returncode != 0:
        raise RuntimeError(f'{steps[2]} failed (exit {p_rt.returncode}): {p_rt.stderr[-500:]}')
    logs[steps[2]] = (p_rt.stdout or '').strip().splitlines()[-1] if p_rt.stdout else 'ok'
    return logs


def run_sync(
    sources: set[str],
    check_only: bool = False,
    offline: bool = False,
    rebuild: bool = False,
    force_rebuild: bool = False,
) -> dict[str, Any]:
    now_utc, now_bj = _now_utc_and_beijing()
    today_str = now_bj[:10]

    prev_status = {}
    if SYNC_STATUS_PATH.is_file():
        try:
            prev_status = json.loads(SYNC_STATUS_PATH.read_text(encoding='utf-8'))
        except Exception:
            prev_status = {}

    existing_reveals = json.loads(REVEALS_PATH.read_text(encoding='utf-8')) if REVEALS_PATH.is_file() else {
        'season': '2026', 'as_of': today_str, 'status': 'revealing',
        'revealed_count': 0, 'total_slots': 20, 'revealed_range': '待揭晓', 'entries': [],
    }
    integrated = json.loads(INTEGRATED_SOURCES_PATH.read_text(encoding='utf-8')) if INTEGRATED_SOURCES_PATH.is_file() else {}
    current_vrs_date = str((integrated.get('valve_vrs') or {}).get('snapshot_date') or '2026-12-07')

    # Load 2026 player stats for auto-enriching newly revealed Top 20 entries
    season_players_by_id: dict[str, dict[str, Any]] = {}
    hist_path = ROOT / 'data/historical.json'
    if hist_path.is_file():
        try:
            hist = json.loads(hist_path.read_text(encoding='utf-8'))
            for pl in (hist.get('seasons', {}).get('2026', {}).get('players') or []):
                season_players_by_id[pl['id']] = pl
        except Exception:
            pass

    source_reports: dict[str, Any] = {}
    data_changed = False
    changed_components: list[str] = []

    # 1 & 2. Liquipedia Top 20 + HLTV news-sitemap.xml
    liq_rows: list[dict[str, Any]] = []
    sm_rows: list[dict[str, Any]] = []
    if 'top20' in sources:
        if offline:
            source_reports['liquipedia_top20'] = {'status': 'skipped_offline', 'parsed': 0}
        else:
            st, body = _http_get_text(LIQUIPEDIA_API_URL, timeout=18)
            if st == 200 and '"wikitext"' in body:
                try:
                    wt = json.loads(body).get('parse', {}).get('wikitext', {}).get('*', '')
                    liq_rows = parse_liquipedia_top20_wikitext(wt, year='2026')
                    source_reports['liquipedia_top20'] = {
                        'status': 'ok',
                        'http_status': st,
                        'parsed_entries': len(liq_rows),
                        'range': _compute_revealed_range([r['rank'] for r in liq_rows]),
                    }
                except Exception as exc:
                    source_reports['liquipedia_top20'] = {'status': 'degraded', 'error': str(exc)}
            else:
                source_reports['liquipedia_top20'] = {'status': 'degraded', 'http_status': st}

    if 'sitemap' in sources:
        if offline:
            source_reports['hltv_news_sitemap'] = {'status': 'skipped_offline', 'parsed': 0}
        else:
            st, body = _http_get_text(HLTV_NEWS_SITEMAP_URL, timeout=15)
            if st == 200 and '<urlset' in body:
                sm_rows = parse_hltv_news_sitemap(body, year='2026')
                source_reports['hltv_news_sitemap'] = {
                    'status': 'ok',
                    'http_status': st,
                    'matched_top20_articles': len(sm_rows),
                }
            else:
                source_reports['hltv_news_sitemap'] = {'status': 'degraded', 'http_status': st}

    merged_reveals = existing_reveals
    if liq_rows or sm_rows:
        merged_reveals, rev_changed = merge_top20_reveals(
            existing_reveals, liq_rows, sm_rows, season_players_by_id, today_str=today_str
        )
        if rev_changed:
            data_changed = True
            changed_components.append('top20_2026_reveals')
            if not check_only:
                REVEALS_PATH.parent.mkdir(parents=True, exist_ok=True)
                REVEALS_PATH.write_text(json.dumps(merged_reveals, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

    # 3. Valve VRS GitHub check
    vrs_date_after = current_vrs_date
    if 'vrs' in sources:
        if offline:
            source_reports['valve_vrs_github'] = {'status': 'skipped_offline', 'snapshot_date': current_vrs_date}
        else:
            disc = discover_latest_vrs_snapshot()
            if not disc.get('ok'):
                source_reports['valve_vrs_github'] = {'status': 'degraded', 'snapshot_date': current_vrs_date, 'error': disc.get('error')}
            elif disc['latest_date'] > current_vrs_date:
                source_reports['valve_vrs_github'] = {
                    'status': 'updated' if not check_only else 'update_available',
                    'previous_date': current_vrs_date,
                    'snapshot_date': disc['latest_date'],
                }
                data_changed = True
                changed_components.append('valve_vrs')
                vrs_date_after = disc['latest_date']
                if not check_only:
                    sync_vrs(disc['latest_date'], disc['folder'], disc.get('prev_rel'))
            else:
                source_reports['valve_vrs_github'] = {
                    'status': 'unchanged',
                    'snapshot_date': current_vrs_date,
                    'latest_remote_date': disc['latest_date'],
                }

    # 4. Community HTPM GitHub check
    if 'htpm' in sources:
        if offline:
            source_reports['htpm_github'] = {'status': 'skipped_offline'}
        else:
            source_reports['htpm_github'] = check_htpm_upstream()

    rebuild_logs = None
    if not check_only and (force_rebuild or (rebuild and data_changed)):
        rebuild_logs = run_rebuild_pipeline()

    latest_ent = (merged_reveals.get('entries') or [None])[0]
    status_payload = {
        'mode': 'open_upstream_scheduled_sync',
        'compliance_note': '仅同步开放合规上游（Valve VRS GitHub、Liquipedia MediaWiki API、HLTV robots.txt 放行 news-sitemap.xml、开源社区仓），不爬取受限统计页、不绕过人机校验。',
        'last_checked_utc': now_utc,
        'last_checked_beijing': now_bj,
        'last_data_change_beijing': now_bj if data_changed else (prev_status.get('last_data_change_beijing') or now_bj),
        'changed': data_changed,
        'changed_components': changed_components,
        'vrs_snapshot_date': vrs_date_after,
        'top20_2026_progress': {
            'revealed_count': merged_reveals.get('revealed_count', 0),
            'total_slots': merged_reveals.get('total_slots', 20),
            'revealed_range': merged_reveals.get('revealed_range', '待揭晓'),
            'latest_reveal': (
                f"#{latest_ent['rank']} {latest_ent['name']} ({latest_ent.get('reveal_date') or ''})"
                if latest_ent else None
            ),
        },
        'sources': source_reports,
        'rebuild_executed': bool(rebuild_logs),
        'rebuild_logs': rebuild_logs,
    }
    if not check_only:
        SYNC_STATUS_PATH.parent.mkdir(parents=True, exist_ok=True)
        SYNC_STATUS_PATH.write_text(json.dumps(status_payload, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return status_payload


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description='Compliant open-source daily sync for SwingAudit CS2.')
    parser.add_argument('--sources', default='vrs,top20,sitemap,htpm', help='Comma-separated upstream sources.')
    parser.add_argument('--check-only', action='store_true', help='Check upstreams without modifying files or rebuilding.')
    parser.add_argument('--offline', action='store_true', help='Skip network requests (for offline smoke tests).')
    parser.add_argument('--rebuild', action='store_true', help='Rebuild historical/model/runtime shards if data changed.')
    parser.add_argument('--force-rebuild', action='store_true', help='Force full offline rebuild even if no upstream changed.')
    parser.add_argument('--json', dest='as_json', action='store_true', help='Print structured JSON report.')
    args = parser.parse_args(argv)

    selected = {s.strip().lower() for s in args.sources.split(',') if s.strip()}
    report = run_sync(
        sources=selected,
        check_only=args.check_only,
        offline=args.offline,
        rebuild=args.rebuild,
        force_rebuild=args.force_rebuild,
    )
    if args.as_json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(
            f"AUTO_SYNC_DONE changed={report['changed']} components={report['changed_components']} "
            f"top20={report['top20_2026_progress']['revealed_range']} ({report['top20_2026_progress']['revealed_count']}/20) "
            f"vrs={report['vrs_snapshot_date']} rebuild={report['rebuild_executed']}"
        )
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

"""Offline unit tests for compliant open-source auto-sync orchestrator."""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
import auto_sync_open_sources as auto_sync
import server

SAMPLE_LIQUIPEDIA_WIKITEXT = r"""
======{{HiddenSort|2026}}======
{|class="wikitable" style="margin:auto; width:100%"
!colspan=4|[https://www.hltv.org/n/46291 2026]
|-
!# !!Player !!Team(s) !!Article
|-
|style="text-align:center"|1
|{{Flag|}}
|{{TeamIcon||}}
|style="text-align:center"|<!--{{ExternalLink|}}-->
|-
|style="text-align:center"|13
|{{Flag|ru}} Danil "'''[[sh1ro (player)|sh1ro]]'''" Sokolov
|{{TeamIcon|spirit|2026-12-30}}
|style="text-align:center"|{{ExternalLink|https://www.hltv.org/n/46330}}
|-
|style="text-align:center"|14
|{{Flag|il}} Nikita "'''[[HeavyGod]]'''" Martynenko
|{{TeamIcon|g2|2026-12-29}}
|style="text-align:center"|{{ExternalLink|https://www.hltv.org/n/46328}}
|-
|style="text-align:center"|15
|{{Flag|ba}} Nikola "'''[[NiKo]]'''" Kovač
|{{TeamIcon|falcons|2026-12-28}}{{TeamIcon|g2|2026-01-01}}
|style="text-align:center"|{{ExternalLink|https://www.hltv.org/n/46326}}
|}
"""

SAMPLE_NEWS_SITEMAP = """<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:news="http://www.google.com/schemas/sitemap-news/0.9">
  <url>
    <loc>https://www.hltv.org/news/46329/media-imperial-to-sign-felps</loc>
    <news:news>
      <news:publication_date>2026-12-29T21:45+01:00</news:publication_date>
      <news:title>Media: Imperial to sign felps | HLTV.org</news:title>
    </news:news>
  </url>
  <url>
    <loc>https://www.hltv.org/news/46328/top-20-players-of-2026-heavygod-14</loc>
    <news:news>
      <news:publication_date>2026-12-29T17:00+01:00</news:publication_date>
      <news:title>Top 20 players of 2026: HeavyGod (14) | HLTV.org</news:title>
    </news:news>
  </url>
  <url>
    <loc>https://www.hltv.org/news/46326/top-20-players-of-2026-niko-15</loc>
    <news:news>
      <news:publication_date>2026-12-28T17:00+01:00</news:publication_date>
      <news:title>Top 20 players of 2026: NiKo (15) | HLTV.org</news:title>
    </news:news>
  </url>
</urlset>
"""


class AutoSyncTests(unittest.TestCase):
    def test_parse_liquipedia_top20_wikitext(self):
        rows = auto_sync.parse_liquipedia_top20_wikitext(SAMPLE_LIQUIPEDIA_WIKITEXT, year='2026')
        self.assertEqual([r['rank'] for r in rows], [13, 14, 15])
        self.assertEqual(rows[0]['name'], 'sh1ro')
        self.assertEqual(rows[0]['player_id'], 'sh1ro')
        self.assertEqual(rows[0]['team'], 'Spirit')
        self.assertEqual(rows[0]['reveal_date'], '2026-12-30')
        self.assertEqual(rows[0]['article_url'], 'https://www.hltv.org/n/46330')
        self.assertEqual(rows[2]['team'], 'Falcons / G2')

    def test_parse_hltv_news_sitemap_and_malformed_guard(self):
        rows = auto_sync.parse_hltv_news_sitemap(SAMPLE_NEWS_SITEMAP, year='2026')
        self.assertEqual([r['rank'] for r in rows], [14, 15])
        self.assertEqual(rows[0]['name'], 'HeavyGod')
        self.assertEqual(rows[0]['reveal_date'], '2026-12-29')
        self.assertEqual(rows[0]['article_url'], 'https://www.hltv.org/news/46328/top-20-players-of-2026-heavygod-14')
        self.assertEqual(auto_sync.parse_hltv_news_sitemap('<broken', year='2026'), [])
        self.assertEqual(auto_sync.parse_hltv_news_sitemap('<html>Cloudflare</html>', year='2026'), [])

    def test_merge_top20_reveals_preserves_curated_and_adds_new_rank(self):
        existing = {
            'season': '2026',
            'as_of': '2026-12-29',
            'status': 'revealing',
            'revealed_count': 2,
            'total_slots': 20,
            'revealed_range': '#15–#14',
            'intro_source_url': 'https://www.hltv.org/news/46291/top-20-players-of-2026-introduction',
            'entries': [
                {
                    'rank': 14, 'player_id': 'heavygod', 'name': 'HeavyGod', 'team': 'G2',
                    'reveal_date': '2026-12-29', 'hltv_rating_note': '1.14+',
                    'awards_note': '3 EVP', 'highlight_zh': '人工精修看点', 'bold_prediction': 'mazay',
                },
                {
                    'rank': 15, 'player_id': 'niko', 'name': 'NiKo', 'team': 'Falcons',
                    'reveal_date': '2026-12-28', 'hltv_rating_note': '1.11',
                    'awards_note': '1 MVP / 2 EVP', 'highlight_zh': '连续11年入围', 'bold_prediction': None,
                },
            ],
        }
        liq = auto_sync.parse_liquipedia_top20_wikitext(SAMPLE_LIQUIPEDIA_WIKITEXT, year='2026')
        sm = auto_sync.parse_hltv_news_sitemap(SAMPLE_NEWS_SITEMAP, year='2026')
        season_players = {'sh1ro': {'id': 'sh1ro', 'name': 'sh1ro', 'team': 'Spirit', 'mvp': 0, 'evp': 5, 'rating_estimate': 1.131}}

        updated, changed = auto_sync.merge_top20_reveals(existing, liq, sm, season_players, today_str='2026-12-30')
        self.assertTrue(changed)
        self.assertEqual(updated['revealed_count'], 3)
        self.assertEqual(updated['revealed_range'], '#15–#13')
        self.assertEqual(updated['status'], 'revealing')
        by_rk = {e['rank']: e for e in updated['entries']}
        # Preserved curated highlight & bold_prediction, upgraded article_url to canonical sitemap long URL
        self.assertEqual(by_rk[14]['highlight_zh'], '人工精修看点')
        self.assertEqual(by_rk[14]['bold_prediction'], 'mazay')
        self.assertEqual(by_rk[14]['article_url'], 'https://www.hltv.org/news/46328/top-20-players-of-2026-heavygod-14')
        # Newly revealed #13 enriched from local 2026 player stats
        self.assertEqual(by_rk[13]['player_id'], 'sh1ro')
        self.assertIn('0 MVP / 5 EVP', by_rk[13]['awards_note'])
        self.assertEqual(by_rk[13]['article_url'], 'https://www.hltv.org/n/46330')

        # Monotonic guard: empty scrape must never drop existing entries
        unchanged_obj, changed_empty = auto_sync.merge_top20_reveals(updated, [], [], season_players, today_str='2026-12-30')
        self.assertFalse(changed_empty)
        self.assertEqual(unchanged_obj['revealed_count'], 3)

        # Sitemap-first placeholder ('—' team, lowercase slug) backfilled later by Liquipedia
        sm_only = [{'rank': 12, 'player_id': 'ropz', 'name': 'ropz', 'reveal_date': '2026-12-31', 'article_url': 'https://www.hltv.org/news/46331/top-20-players-of-2026-ropz-12'}]
        after_sm, ch1 = auto_sync.merge_top20_reveals(updated, [], sm_only, {}, today_str='2026-12-31')
        self.assertTrue(ch1)
        e12 = next(e for e in after_sm['entries'] if e['rank'] == 12)
        self.assertEqual(e12['team'], '—')
        liq_later = [{'rank': 12, 'player_id': 'ropz', 'name': 'ropz', 'team': 'Vitality', 'reveal_date': '2026-12-31', 'article_url': 'https://www.hltv.org/n/46331'}]
        after_liq, ch2 = auto_sync.merge_top20_reveals(after_sm, liq_later, [], {}, today_str='2026-12-31')
        self.assertTrue(ch2)
        e12_filled = next(e for e in after_liq['entries'] if e['rank'] == 12)
        self.assertEqual(e12_filled['team'], 'Vitality')
        # Keep canonical /news/ long URL rather than downgrading to /n/ shortlink
        self.assertIn('/news/46331/', e12_filled['article_url'])

    def test_discover_latest_vrs_snapshot_sorts_across_years(self):
        fake_2026 = json.dumps([
            {'name': 'standings_global_2026_11_02.md'},
            {'name': 'standings_global_2026_12_07.md'},
            {'name': 'standings_europe_2026_12_07.md'},
        ])
        fake_2027 = json.dumps([
            {'name': 'standings_global_2027_01_04.md'},
        ])

        def fake_get(url, timeout=15, github_auth=False):
            if url.endswith('live/2026'):
                return 200, fake_2026
            if url.endswith('live/2027'):
                return 200, fake_2027
            return 404, 'Not Found'

        with patch.object(auto_sync, '_http_get_text', side_effect=fake_get):
            disc = auto_sync.discover_latest_vrs_snapshot()
        self.assertTrue(disc['ok'])
        self.assertEqual(disc['latest_date'], '2027-01-04')
        self.assertEqual(disc['folder'], 'live/2027')
        self.assertEqual(disc['prev_rel'], 'live/2026/standings_global_2026_12_07.md')

    def test_offline_check_only_and_server_sync_status_exposure(self):
        report = auto_sync.run_sync(sources={'vrs', 'top20', 'sitemap', 'htpm'}, check_only=True, offline=True)
        self.assertFalse(report['changed'])
        self.assertEqual(report['sources']['valve_vrs_github']['status'], 'skipped_offline')
        self.assertEqual(report['sources']['liquipedia_top20']['status'], 'skipped_offline')
        st = server.load_sync_status()
        self.assertIn('mode', st)
        self.assertIn('vrs_snapshot_date', st)
        prompt_summary = server._format_2026_top20_prompt_summary()
        self.assertIn('HeavyGod', prompt_summary)
        self.assertIn('#20', prompt_summary)


if __name__ == '__main__':
    unittest.main()

"""Tests for sharded Gzip runtime store, bounded LRU eviction, and low-RAM startup."""
import gzip
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'backend'))

import data_store


class RuntimeStoreTests(unittest.TestCase):
    def test_runtime_store_present_and_lru_eviction(self):
        self.assertTrue(data_store.has_runtime_store())
        data_store.clear_caches()
        data = data_store.load_runtime_data()
        seasons = data['seasons']
        self.assertIsInstance(seasons, data_store.LazySeasonsDict)
        self.assertEqual(len(seasons), 15)
        self.assertEqual(seasons.loaded_years(), [])

        # Accessing 2026 pins it; accessing 2020 then 2018 evicts 2020 while keeping 2026
        s26 = seasons['2026']
        self.assertEqual(len(s26['events']), 24)
        self.assertTrue(any(len(e.get('players', [])) > 0 for e in s26['events']))
        _ = seasons['2020']
        self.assertEqual(len(seasons.loaded_years()), 2)
        _ = seasons['2018']
        loaded = seasons.loaded_years()
        self.assertLessEqual(len(loaded), 2)
        self.assertIn('2026', loaded)
        self.assertIn('2018', loaded)
        self.assertNotIn('2020', loaded)

    def test_prebuilt_season_gzip_does_not_load_full_season(self):
        data_store.clear_caches()
        data = data_store.load_runtime_data()
        seasons = data['seasons']
        gz = data_store.get_prebuilt_season_gzip('2018')
        self.assertIsNotNone(gz)
        payload = json.loads(gzip.decompress(gz).decode('utf-8'))
        self.assertEqual(payload['year'], '2018')
        self.assertGreater(len(payload['season']['players']), 300)
        # Reading prebuilt api gzip must not pull 2018 into the Python LRU dict
        self.assertNotIn('2018', seasons.loaded_years())

    def test_fresh_cloud_server_startup_skips_sklearn_and_stays_low_ram(self):
        probe = (
            "import json, sys; "
            f"sys.path.insert(0, {str(ROOT / 'backend')!r}); "
            "import cloud_server; cloud_server.warmup_caches(); "
            "print(json.dumps({"
            "'loaded_seasons': cloud_server.server.DATA['seasons'].loaded_years(), "
            "'loaded_roles': cloud_server.server.ROLE_REPORT['seasons'].loaded_years(), "
            "'has_sklearn': any(m == 'sklearn' or m.startswith('sklearn.') for m in sys.modules), "
            "'has_scipy': any(m == 'scipy' or m.startswith('scipy.') for m in sys.modules)"
            "}))"
        )
        out = subprocess.check_output([sys.executable, '-c', probe], text=True)
        info = json.loads(out.strip().splitlines()[-1])
        self.assertEqual(info['loaded_seasons'], ['2026'])
        self.assertEqual(info['loaded_roles'], ['2026'])
        self.assertFalse(info['has_sklearn'])
        self.assertFalse(info['has_scipy'])

    def test_cap_one_lru_does_not_raise_keyerror_and_json_serializes(self):
        import os
        import server
        old_cap = os.environ.get('ROUND_MAX_LOADED_SEASONS')
        try:
            os.environ['ROUND_MAX_LOADED_SEASONS'] = '1'
            data_store.clear_caches()
            data = data_store.load_runtime_data()
            _ = data['seasons']['2026']
            s25 = data['seasons']['2025']
            self.assertGreater(len(s25['players']), 300)
            self.assertEqual(data['seasons'].loaded_years(), ['2026'])
            encoded = json.dumps({'meta': data['meta'], 'seasons': {'2026': data['seasons']['2026']}}, default=server._json_default)
            self.assertIn('2026', encoded)
        finally:
            if old_cap is None:
                os.environ.pop('ROUND_MAX_LOADED_SEASONS', None)
            else:
                os.environ['ROUND_MAX_LOADED_SEASONS'] = old_cap
            data_store.clear_caches()


if __name__ == '__main__':
    unittest.main()

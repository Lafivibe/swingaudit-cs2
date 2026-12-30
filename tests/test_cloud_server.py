from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
import gzip
import json
import os
import re
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import cloud_server


class CloudServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cloud_server.warmup_caches()
        cls.httpd = ThreadingHTTPServer(('127.0.0.1', 0), cloud_server.CloudHandler)
        cls.port = cls.httpd.server_address[1]
        cls.base = f'http://127.0.0.1:{cls.port}'
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def test_gzip_bootstrap_and_static_root(self):
        # 1. Static HTML index
        req_html = urllib.request.Request(self.base + '/', headers={'Accept-Encoding': 'gzip'})
        with urllib.request.urlopen(req_html, timeout=10) as res:
            self.assertEqual(res.status, 200)
            self.assertIn('text/html', res.headers.get('Content-Type', ''))
            self.assertEqual(res.headers.get('Cache-Control'), 'no-cache')

        # 1b. Static WebP image caching & ETag 304 support
        index = (cloud_server.STATIC_ROOT / 'index.html').read_text(encoding='utf-8')
        image_path = '/' + re.search(r'href="(?:\./|/)(atlas-arch\.[0-9a-f]{12}\.webp)"', index).group(1)
        req_webp = urllib.request.Request(self.base + image_path)
        with urllib.request.urlopen(req_webp, timeout=10) as res:
            self.assertEqual(res.status, 200)
            self.assertIn('max-age=31536000', res.headers.get('Cache-Control', ''))
            self.assertIn('immutable', res.headers.get('Cache-Control', ''))
            self.assertEqual(res.headers.get('Content-Type'), 'image/webp')
            etag = res.headers.get('ETag')
            self.assertTrue(etag)
            webp_bytes = res.read()
            self.assertLess(len(webp_bytes), 500 * 1024)

        for validator in (etag, etag.removeprefix('W/'), '"old", ' + etag, '*'):
            req_304 = urllib.request.Request(self.base + image_path, headers={'If-None-Match': validator})
            with self.assertRaises(urllib.error.HTTPError) as result:
                urllib.request.urlopen(req_304, timeout=10)
            err = result.exception
            self.assertEqual(err.code, 304)
            self.assertEqual(err.headers.get('Vary'), 'Accept-Encoding')
            self.assertEqual(err.headers.get('ETag'), etag)
            self.assertEqual(err.read(), b'')
            err.close()

        with urllib.request.urlopen(urllib.request.Request(self.base + image_path,
                headers={'If-None-Match': '"old"'}), timeout=10) as res:
            self.assertEqual(res.status, 200)
            self.assertEqual(res.read(), webp_bytes)

        # 2. Gzipped /api/bootstrap (slimmed fast bootstrap < 1 MB gzip, < 8 MB raw)
        req_boot = urllib.request.Request(self.base + '/api/bootstrap', headers={'Accept-Encoding': 'gzip'})
        with urllib.request.urlopen(req_boot, timeout=15) as res:
            self.assertEqual(res.status, 200)
            self.assertEqual(res.headers.get('Content-Encoding'), 'gzip')
            compressed = res.read()
            self.assertLess(len(compressed), 1024 * 1024)
            raw_bytes = gzip.decompress(compressed)
            self.assertLess(len(raw_bytes), 8 * 1024 * 1024)
            data = json.loads(raw_bytes.decode('utf-8'))
            self.assertIn('2025', data['data']['seasons'])
            self.assertIn('2026', data['data']['seasons'])
            self.assertTrue(data['data']['seasons']['2025'].get('_partial_season'))
            self.assertTrue(data['data']['seasons']['2026'].get('_hydrate_events'))

        # 3. On-demand /api/season?year=2024
        req_season = urllib.request.Request(self.base + '/api/season?year=2024', headers={'Accept-Encoding': 'gzip'})
        with urllib.request.urlopen(req_season, timeout=10) as res:
            self.assertEqual(res.status, 200)
            self.assertEqual(res.headers.get('Content-Encoding'), 'gzip')
            s_comp = res.read()
            self.assertLess(len(s_comp), 600 * 1024)
            s_data = json.loads(gzip.decompress(s_comp).decode('utf-8'))
            self.assertEqual(s_data['year'], '2024')
            self.assertTrue(s_data['season'].get('_hydrate_events'))
            self.assertGreater(len(s_data['season']['players']), 300)

        # 4. Dist font & bundle discipline check
        assets_dir = cloud_server.STATIC_ROOT / 'assets'
        woff_files = list(assets_dir.glob('*.woff'))
        woff2_files = list(assets_dir.glob('*.woff2'))
        self.assertEqual(len(woff_files), 0)
        self.assertLessEqual(len(woff2_files), 4)
        self.assertLess(sum(f.stat().st_size for f in woff2_files), 200 * 1024)
        js_names = [f.name for f in assets_dir.glob('*.js')]
        self.assertTrue(any(n.startswith('vendor-react-') for n in js_names))
        self.assertTrue(any(n.startswith('vendor-markdown-') for n in js_names))

    def test_static_cache_refreshes_changed_files(self):
        with tempfile.TemporaryDirectory() as directory:
            file = Path(directory) / 'index.html'
            file.write_bytes(b'a' * 2048)
            original = cloud_server._get_cached_static_file(file, '/')
            self.assertEqual(gzip.decompress(original[1]), original[0])
            self.assertEqual(original[3], 'no-cache')
            file.write_bytes(b'b' * 3072)
            updated = cloud_server._get_cached_static_file(file, '/')
            self.assertEqual(updated[0], b'b' * 3072)
            self.assertNotEqual(updated[4], original[4])
            self.assertEqual(gzip.decompress(updated[1]), updated[0])
            cloud_server.STATIC_FILE_CACHE.pop(str(file), None)

    def test_cross_origin_post_and_visitor_isolation(self):
        # Same-origin POST /api/compare and /api/records
        compare_body = json.dumps({'year': '2025', 'players': ['donk', 'zywoo'], 'metric': 'overall'}).encode('utf-8')
        req_cmp = urllib.request.Request(
            self.base + '/api/compare',
            data=compare_body,
            headers={
                'Content-Type': 'application/json',
                'Origin': self.base,
            },
            method='POST',
        )
        with urllib.request.urlopen(req_cmp, timeout=10) as res:
            self.assertEqual(res.status, 200)
            payload = json.loads(res.read().decode('utf-8'))
            self.assertEqual(payload['year'], '2025')

        # Visitor A saves a record; Visitor B does not see Visitor A's private record
        rec_body = json.dumps({'title': 'Cloud test note', 'payload': {'year': '2025'}}).encode('utf-8')
        req_save = urllib.request.Request(
            self.base + '/api/records',
            data=rec_body,
            headers={
                'Content-Type': 'application/json',
                'Origin': self.base,
                'X-Demo-Session': 'visitor_alpha_1234',
            },
            method='POST',
        )
        with urllib.request.urlopen(req_save, timeout=10) as res:
            self.assertEqual(res.status, 200)

        req_get_b = urllib.request.Request(
            self.base + '/api/records',
            headers={'X-Demo-Session': 'visitor_beta_5678'},
        )
        with urllib.request.urlopen(req_get_b, timeout=10) as res:
            records_b = json.loads(res.read().decode('utf-8'))['records']
            self.assertEqual(records_b, [])

        # Untrusted cross-site Origins (including legacy .ms.show) must be rejected with 403 across all POST routes
        for bad_origin in ('https://evil.example', 'https://lafivibe-swingaudit-cs2.ms.show'):
            req_evil = urllib.request.Request(
                self.base + '/api/records',
                data=rec_body,
                headers={'Content-Type': 'application/json', 'Origin': bad_origin},
                method='POST',
            )
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                urllib.request.urlopen(req_evil, timeout=10)
            self.assertEqual(ctx.exception.code, 403)
            ctx.exception.close()



    def test_env_secret_injection_into_lab_provider(self):
        keys = ('ROUND_LLM_PROVIDER', 'ZHIPU_API_KEY', 'ROUND_ZHIPU_API_KEY', 'ROUND_LAB_BASE_URL', 'ROUND_LAB_API_KEY')
        saved = {k: os.environ.get(k) for k in keys}
        try:
            # Default Zhipu GLM-4-Flash injection
            os.environ.pop('ROUND_LLM_PROVIDER', None)
            os.environ.pop('ROUND_ZHIPU_API_KEY', None)
            os.environ['ZHIPU_API_KEY'] = 'test_zhipu_secret_only'
            cfg_z = cloud_server.lab_provider.read_config()
            self.assertEqual(cfg_z['provider'], 'zhipu')
            self.assertEqual(cfg_z['model'], 'glm-4-flash')
            self.assertEqual(cfg_z['base_url'], 'https://open.bigmodel.cn/api/paas/v4')
            self.assertEqual(cfg_z['api_key'], 'test_zhipu_secret_only')

            # Explicit Lab Qwen fallback injection
            os.environ['ROUND_LLM_PROVIDER'] = 'lab'
            os.environ['ROUND_LAB_BASE_URL'] = 'http://198.51.100.10:30938/v1'
            os.environ['ROUND_LAB_API_KEY'] = 'test_secret_token_only'
            cfg = cloud_server.lab_provider.read_config()
            self.assertEqual(cfg['provider'], 'lab')
            self.assertEqual(cfg['model'], 'qwen3.8-27b')
            self.assertEqual(cfg['base_url'], 'http://198.51.100.10:30938/v1')
            self.assertEqual(cfg['api_key'], 'test_secret_token_only')
        finally:
            for k, val in saved.items():
                if val is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = val

    def test_season_events_and_season_replay_http_endpoints(self):
        req_cat = urllib.request.Request(
            self.base + '/api/season-events?year=2026',
            headers={'Accept-Encoding': 'gzip'},
        )
        with urllib.request.urlopen(req_cat, timeout=15) as res:
            self.assertEqual(res.status, 200)
            raw = res.read()
            if res.headers.get('Content-Encoding') == 'gzip':
                raw = gzip.decompress(raw)
            cat = json.loads(raw.decode('utf-8'))
            self.assertEqual(cat['total_events'], 24)
            self.assertEqual(len(cat['presets']), 4)

        preset = cat['presets'][0]
        body = json.dumps({'mode': 'season_replay', 'year': '2026', 'events': preset['events']}).encode('utf-8')
        req_sim = urllib.request.Request(
            self.base + '/api/scenarios',
            data=body,
            headers={'Content-Type': 'application/json'},
            method='POST',
        )
        with urllib.request.urlopen(req_sim, timeout=20) as res:
            self.assertEqual(res.status, 200)
            sim = json.loads(res.read().decode('utf-8'))
            self.assertEqual(sim['mode'], 'season_replay')
            self.assertIn('summary', sim)
            self.assertGreaterEqual(len(sim['rows']), 20)


if __name__ == '__main__':
    unittest.main()

"""Cloud container entrypoint for ModelScope Studio / Docker (0.0.0.0:7860).

Serves compiled static frontend (dist/) and all /api/* routes from a single port,
keeping backend/server.py and backend/lab_provider.py untouched.
Features:
- Environment variable / Secret injection (ROUND_LAB_BASE_URL, ROUND_LAB_API_KEY)
- Pre-computed Gzip compression for large read-only JSON endpoints (/api/bootstrap ~87MB -> ~8MB)
- Per-visitor isolated SQLite research records
- Same-origin POST handling and concurrency guard for /api/agent
"""
from __future__ import annotations

import contextvars
import gzip
import hashlib
import json
import mimetypes
import os
import re
import sys
import tempfile
import threading
import time
import urllib.parse
from http.server import ThreadingHTTPServer
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent
ROOT = BACKEND_DIR.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

# Preserve tracked completeness-report.json byte-for-byte during server import
_comp_path = ROOT / 'data/completeness-report.json'
_comp_orig = _comp_path.read_bytes() if _comp_path.exists() else None

import data_store
import lab_provider
import research
import server

if _comp_orig is not None:
    try:
        _comp_path.write_bytes(_comp_orig)
    except OSError:
        pass

_orig_read_config = lab_provider.read_config


def _cloud_read_config():
    env_base = (os.environ.get('ROUND_LAB_BASE_URL') or '').strip()
    env_key = (os.environ.get('ROUND_LAB_API_KEY') or '').strip()
    if env_base and env_key:
        try:
            timeout = float(os.environ.get('ROUND_LAB_TIMEOUT_SECONDS', '60'))
        except ValueError:
            timeout = 60.0
        try:
            max_tokens = int(os.environ.get('ROUND_LAB_MAX_TOKENS', '8192'))
        except ValueError:
            max_tokens = 8192
        return {
            'base_url': env_base,
            'api_key': env_key,
            'timeout_seconds': timeout,
            'max_tokens': max_tokens,
        }
    return _orig_read_config()


lab_provider.read_config = _cloud_read_config

VISITOR_SESSION = contextvars.ContextVar('visitor_session', default='public_visitor')


def _resolve_visitor_dir() -> Path:
    custom = (os.environ.get('ROUND_VISITOR_DATA_DIR') or '').strip()
    if custom:
        p = Path(custom)
    elif Path('/mnt/workspace').is_dir() and os.access('/mnt/workspace', os.W_OK):
        p = Path('/mnt/workspace/round-visitor-data')
    else:
        p = Path(tempfile.gettempdir()) / 'round-observatory-visitors'
    p.mkdir(parents=True, exist_ok=True)
    return p


VISITOR_DIR = _resolve_visitor_dir()
_orig_db_path = research.db_path
research.db_path = lambda: _orig_db_path() if os.environ.get('ROUND_RESEARCH_DB') else (VISITOR_DIR / f'{VISITOR_SESSION.get()}.sqlite3')

AGENT_SEMAPHORE = threading.BoundedSemaphore(int(os.environ.get('ROUND_AGENT_CONCURRENCY', '3')))

# Pre-build Gzip-only cache for heavy read-only JSON responses (never double-store raw + gz)
GZIP_CACHE: dict[str, bytes] = {}
BOOTSTRAP_CACHE: dict[str, bytes] = {}
FAST_BOOTSTRAP_CACHE: dict[str, bytes] = {}
SEASON_CACHE: dict[str, tuple[bytes, str]] = {}
BOOTSTRAP_LOCK = threading.Lock()


def _encode_gz(obj) -> bytes:
    raw = json.dumps(obj, ensure_ascii=False, allow_nan=False).encode('utf-8')
    return gzip.compress(raw, compresslevel=6)


def _get_season_gz(year: str) -> tuple[bytes, str]:
    prebuilt = data_store.get_prebuilt_season_gzip(year)
    if prebuilt is not None:
        etag = 'W/"season-' + year + '-' + hashlib.sha256(prebuilt).hexdigest()[:16] + '"'
        return prebuilt, etag
    with BOOTSTRAP_LOCK:
        cached = SEASON_CACHE.get(year)
        if cached is not None:
            return cached
    gz = _encode_gz(server.build_season_payload(year))
    etag = 'W/"season-' + year + '-' + hashlib.sha256(gz).hexdigest()[:16] + '"'
    with BOOTSTRAP_LOCK:
        if len(SEASON_CACHE) >= 2:
            SEASON_CACHE.clear()
        SEASON_CACHE[year] = (gz, etag)
    return gz, etag


def warmup_caches():
    model_obj = server.get_model_report()
    static_endpoints = {
        '/api/model': model_obj,
        '/api/rules': {
            'rules': server.RULES_CORPUS,
            'ontology': server.ONTOLOGY,
            'event_weights': server.EVENT_WEIGHTS,
        },
        '/api/coverage': server.AUDIT,
        '/api/sources': server.SOURCES,
    }
    for path, payload in static_endpoints.items():
        GZIP_CACHE[path] = _encode_gz(payload)
    # Pre-warm default fast bootstrap with empty visitor records (keeps only 2026 loaded)
    _get_fast_bootstrap_gz('2026', [])


def _get_bootstrap_gz(records: list) -> bytes:
    rec_key = hashlib.sha256(
        json.dumps(records, ensure_ascii=False, sort_keys=True).encode('utf-8')
    ).hexdigest()
    with BOOTSTRAP_LOCK:
        cached = BOOTSTRAP_CACHE.get(rec_key)
        if cached is not None:
            return cached
    payload = {
        'data': {'meta': server.DATA.get('meta'), 'seasons': {y: server.DATA['seasons'][y] for y in server.DATA['seasons']}},
        'report': server.get_model_report(),
        'roles': {**{k: v for k, v in server.ROLE_REPORT.items() if k != 'seasons'}, 'seasons': {y: server.ROLE_REPORT['seasons'][y] for y in server.ROLE_REPORT['seasons']}},
        'rules': server.RULES_CORPUS,
        'ontology': server.ONTOLOGY,
        'event_weights': server.EVENT_WEIGHTS,
        'coverage': server.AUDIT,
        'sources': server.SOURCES,
        'records': records,
    }
    gz = _encode_gz(payload)
    with BOOTSTRAP_LOCK:
        if len(BOOTSTRAP_CACHE) >= 2:
            BOOTSTRAP_CACHE.clear()
        BOOTSTRAP_CACHE[rec_key] = gz
    return gz


def _get_fast_bootstrap_gz(target_year: str, records: list) -> bytes:
    active_year = str(target_year or '2026')
    if active_year not in server.DATA.get('seasons', {}):
        active_year = '2026'
    cache_key = hashlib.sha256(
        json.dumps({'year': active_year, 'records': records}, ensure_ascii=False, sort_keys=True).encode('utf-8')
    ).hexdigest()
    with BOOTSTRAP_LOCK:
        cached = FAST_BOOTSTRAP_CACHE.get(cache_key)
        if cached is not None:
            return cached
    payload = server.build_fast_bootstrap_payload(active_year, records)
    gz = _encode_gz(payload)
    with BOOTSTRAP_LOCK:
        if len(FAST_BOOTSTRAP_CACHE) >= 4:
            FAST_BOOTSTRAP_CACHE.clear()
        FAST_BOOTSTRAP_CACHE[cache_key] = gz
    return gz


def _find_static_root() -> Path:
    for candidate in (
        ROOT / 'dist',
        ROOT / '.planning/2026-11-02-sites-deploy/public-dist',
    ):
        if (candidate / 'index.html').is_file():
            return candidate.resolve()
    return (ROOT / 'dist').resolve()


STATIC_ROOT = _find_static_root()
STATIC_FILE_CACHE: dict[str, tuple[tuple[int, int], bytes, bytes | None, str, str, str]] = {}
STATIC_FILE_LOCK = threading.Lock()


def _get_cached_static_file(target: Path, path: str) -> tuple[bytes, bytes | None, str, str, str]:
    key = str(target)
    stat = target.stat()
    signature = (stat.st_mtime_ns, stat.st_size)
    with STATIC_FILE_LOCK:
        entry = STATIC_FILE_CACHE.get(key)
        if entry is not None and entry[0] == signature:
            return entry[1], entry[2], entry[3], entry[4], entry[5]

    content_type = mimetypes.guess_type(str(target))[0] or 'application/octet-stream'
    if target.suffix == '.js':
        content_type = 'application/javascript; charset=utf-8'
    elif target.suffix == '.css':
        content_type = 'text/css; charset=utf-8'
    elif target.suffix == '.html':
        content_type = 'text/html; charset=utf-8'
    elif target.suffix == '.webp':
        content_type = 'image/webp'

    data = target.read_bytes()
    compressible = target.suffix in ('.js', '.css', '.html', '.json', '.svg') and len(data) > 1024
    gz = gzip.compress(data, compresslevel=6) if compressible else None
    # Gzip and identity representations share semantic content, so use a weak ETag.
    etag = 'W/"' + hashlib.sha256(data).hexdigest()[:24] + '"'
    if '/assets/' in path or re.fullmatch(r'atlas-arch\.[0-9a-f]{12}\.webp', target.name):
        cache_ctrl = 'public, max-age=31536000, immutable'
    else:
        cache_ctrl = 'no-cache'

    with STATIC_FILE_LOCK:
        if len(STATIC_FILE_CACHE) >= 256:
            STATIC_FILE_CACHE.clear()
        STATIC_FILE_CACHE[key] = (signature, data, gz, content_type, cache_ctrl, etag)
    return data, gz, content_type, cache_ctrl, etag


class CloudHandler(server.Handler):
    def _extract_visitor_id(self) -> str:
        header_val = (self.headers.get('X-Demo-Session') or '').strip()
        if re.fullmatch(r'[a-zA-Z0-9_-]{4,64}', header_val):
            return header_val
        cookie = self.headers.get('Cookie') or ''
        m = re.search(r'(?:^|;\s*)round_visitor=([a-zA-Z0-9_-]{4,64})', cookie)
        if m:
            return m.group(1)
        client_ip = (
            self.headers.get('X-Forwarded-For', '').split(',')[0].strip()
            or (self.client_address[0] if self.client_address else 'anon')
        )
        return 'v_' + hashlib.sha256(client_ip.encode('utf-8')).hexdigest()[:16]

    def _accepts_gzip(self) -> bool:
        enc = (self.headers.get('Accept-Encoding') or '').lower()
        return 'gzip' in enc

    def _send_bytes(self, status: int, raw: bytes | None, gz: bytes | None = None, content_type: str = 'application/json; charset=utf-8', cache_control: str = 'no-store', etag: str | None = None):
        if etag and status == 200:
            inm = (self.headers.get('If-None-Match') or '').strip()
            validators = [value.strip().removeprefix('W/') for value in inm.split(',')]
            if inm and (inm == '*' or etag.removeprefix('W/') in validators):
                try:
                    self.send_response(304)
                    self.send_header('Cache-Control', cache_control)
                    self.send_header('ETag', etag)
                    self.send_header('Vary', 'Accept-Encoding')
                    self.end_headers()
                except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                    pass
                return
        use_gz = gz is not None and self._accepts_gzip()
        body = gz if use_gz else (raw if raw is not None else gzip.decompress(gz))
        try:
            self.send_response(status)
            self.send_header('Content-Type', content_type)
            self.send_header('Cache-Control', cache_control)
            if etag:
                self.send_header('ETag', etag)
            self.send_header('Vary', 'Accept-Encoding')
            if use_gz:
                self.send_header('Content-Encoding', 'gzip')
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass

    def send(self, status, obj):
        self._last_status = status
        raw = json.dumps(obj, ensure_ascii=False, allow_nan=False, default=server._json_default).encode('utf-8')
        gz = gzip.compress(raw, compresslevel=6) if len(raw) > 4096 else None
        self._send_bytes(status, raw, gz)

    def do_GET(self):
        token = VISITOR_SESSION.set(self._extract_visitor_id())
        try:
            parsed = urllib.parse.urlparse(self.path)
            path = parsed.path
            if path in GZIP_CACHE:
                gz = GZIP_CACHE[path]
                return self._send_bytes(200, None, gz)
            if path == '/api/season':
                qs = urllib.parse.parse_qs(parsed.query)
                req_year = (qs.get('year', [''])[0] or '').strip()
                if req_year not in server.DATA.get('seasons', {}):
                    return self.send(404, {'error': 'Season not found'})
                gz, etag = _get_season_gz(req_year)
                return self._send_bytes(200, None, gz, cache_control='public, max-age=3600', etag=etag)
            if path == '/api/bootstrap':
                records = research.get_records()
                mode = (self.headers.get('X-Bootstrap-Mode') or 'fast').lower()
                if mode == 'full':
                    gz = _get_bootstrap_gz(records)
                else:
                    req_year = (self.headers.get('X-Bootstrap-Year') or '2026').strip()
                    gz = _get_fast_bootstrap_gz(req_year, records)
                return self._send_bytes(200, None, gz)
            if path.startswith('/api/'):
                return super().do_GET()

            # Serve compiled frontend static files
            rel = urllib.parse.unquote(path).lstrip('/')
            target = (STATIC_ROOT / rel).resolve()
            if not target.is_relative_to(STATIC_ROOT):
                return self.send(403, {'error': 'Forbidden'})
            if target.is_dir():
                target = target / 'index.html'
            if not target.is_file():
                # SPA fallback to index.html for non-asset routes
                if not path.startswith('/assets/') and (STATIC_ROOT / 'index.html').is_file():
                    target = STATIC_ROOT / 'index.html'
                else:
                    return self.send(404, {'error': 'Not found'})

            data, gz, content_type, cache_ctrl, etag = _get_cached_static_file(target, path)
            return self._send_bytes(200, data, gz, content_type=content_type, cache_control=cache_ctrl, etag=etag)
        finally:
            VISITOR_SESSION.reset(token)

    def _is_allowed_post_origin(self) -> bool:
        origin = (self.headers.get('Origin') or '').strip()
        if not origin:
            return True
        parsed = urllib.parse.urlparse(origin)
        if parsed.scheme not in ('http', 'https') or not parsed.netloc:
            return False
        host = (self.headers.get('Host') or '').strip()
        proto = (self.headers.get('X-Forwarded-Proto') or 'http').split(',')[0].strip().lower()
        if host and origin.lower() in (f'{proto}://{host}'.lower(), f'http://{host}'.lower(), f'https://{host}'.lower()):
            return True
        hostname = (parsed.hostname or '').lower()
        if hostname in ('127.0.0.1', 'localhost'):
            return True
        if hostname.endswith('.ms.show') or hostname == 'modelscope.cn' or hostname.endswith('.modelscope.cn'):
            return True
        return False

    def do_POST(self):
        token = VISITOR_SESSION.set(self._extract_visitor_id())
        acquired = False
        is_agent = self.path == '/api/agent'
        t0 = time.monotonic() if is_agent else 0.0
        self._last_status = None
        try:
            if not self._is_allowed_post_origin():
                return self.send(403, {'error': 'Origin rejected'})
            if is_agent:
                acquired = AGENT_SEMAPHORE.acquire(blocking=False)
                if not acquired:
                    print('[agent] status=429 reason=concurrency_limit', flush=True)
                    return self.send(429, {'error': '当前在线求证请求较多，请稍候几秒再试。'})
            # Origin already validated above; strip before delegating to local-only server.Handler
            if 'Origin' in self.headers:
                del self.headers['Origin']
            return super().do_POST()
        finally:
            if is_agent:
                elapsed = round(time.monotonic() - t0, 2)
                print(f'[agent] status={self._last_status or "unknown"} elapsed={elapsed}s', flush=True)
            if acquired:
                AGENT_SEMAPHORE.release()
            VISITOR_SESSION.reset(token)


def main():
    host = os.environ.get('HOST', '0.0.0.0')
    port = int(os.environ.get('PORT', '7860'))
    print('Pre-warming Gzip caches for fast public cloud delivery...', flush=True)
    warmup_caches()
    print(f'SwingAudit CS2 Cloud Server listening on http://{host}:{port} (static root: {STATIC_ROOT})', flush=True)
    ThreadingHTTPServer((host, port), CloudHandler).serve_forever()


if __name__ == '__main__':
    main()

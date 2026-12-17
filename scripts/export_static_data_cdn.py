"""Export slimmed bootstrap and per-season static JSON slices for CDN / OSS / COS / R2 / Nginx hosting."""
from __future__ import annotations

import gzip
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'backend'))

import server  # noqa: E402


def write_json_and_gz(path: Path, payload: dict) -> tuple[int, int]:
    raw = json.dumps(payload, ensure_ascii=False, allow_nan=False).encode('utf-8')
    gz = gzip.compress(raw, compresslevel=6)
    path.write_bytes(raw)
    path.with_suffix(path.suffix + '.gz').write_bytes(gz)
    return len(raw), len(gz)


def main():
    out_dir = ROOT / 'dist' / 'static-data'
    seasons_dir = out_dir / 'seasons'
    seasons_dir.mkdir(parents=True, exist_ok=True)

    b_raw, b_gz = write_json_and_gz(out_dir / 'bootstrap-2026.json', server.build_fast_bootstrap_payload('2026', []))
    print(f'bootstrap-2026.json: raw={b_raw/1024:.1f} KB, gz={b_gz/1024:.1f} KB')

    total_raw, total_gz = b_raw, b_gz
    for year in sorted(server.DATA.get('seasons', {})):
        s_raw, s_gz = write_json_and_gz(seasons_dir / f'{year}.json', server.build_season_payload(year))
        total_raw += s_raw
        total_gz += s_gz
        print(f'  seasons/{year}.json: raw={s_raw/1024:.1f} KB, gz={s_gz/1024:.1f} KB')

    print(f'Total exported to {out_dir}: raw={total_raw/1024/1024:.2f} MB, gz={total_gz/1024/1024:.2f} MB')


if __name__ == '__main__':
    main()

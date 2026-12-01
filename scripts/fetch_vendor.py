"""Vendor pinned browser assets so runtime does not depend on a public CDN."""
from pathlib import Path
from urllib.request import urlopen

ASSETS = {
    'bootstrap.min.css': 'https://cdn.jsdelivr.net/npm/bootstrap@5.3.8/dist/css/bootstrap.min.css',
    'bootstrap.LICENSE': 'https://raw.githubusercontent.com/twbs/bootstrap/v5.3.8/LICENSE',
    'chart.umd.js': 'https://cdn.jsdelivr.net/npm/chart.js@4.5.1/dist/chart.umd.js',
    'chart.LICENSE': 'https://raw.githubusercontent.com/chartjs/Chart.js/v4.5.1/LICENSE.md',
}

if __name__ == '__main__':
    target = Path('app/static/vendor')
    target.mkdir(parents=True, exist_ok=True)
    for filename, url in ASSETS.items():
        with urlopen(url, timeout=30) as response:
            data = response.read()
        (target / filename).write_bytes(data)
        print(f'Vendored {filename}: {len(data)} bytes')

"""Exercise an extracted Mosaic Data Windows bundle without starting a browser."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from urllib.request import Request, build_opener, ProxyHandler


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source', type=Path, help='Test a bridge source tree with the current interpreter instead')
    args = p.parse_args()
    root = (args.source or Path(__file__).resolve().parents[1]).resolve()
    exe = [root / 'MosaicData.exe'] if not args.source else [sys.executable, '-B', root / 'bridge.py']
    http = build_opener(ProxyHandler({}))
    with tempfile.TemporaryDirectory(prefix='Mosaic test ') as folder:
        ready = Path(folder) / 'start file α.json'
        proc = subprocess.Popen([*exe, '--no-browser', '--ready', ready, '--low-res'], cwd=folder)
        try:
            until = time.monotonic() + 30
            while not ready.exists() and proc.poll() is None and time.monotonic() < until:
                time.sleep(.05)
            if not ready.exists():
                raise RuntimeError(f'Launcher did not create the ready file. Exit code {proc.poll()}')
            state = json.loads(ready.read_text(encoding='utf-8'))
            if 'error' in state:
                raise RuntimeError(state['error'])
            url = state['url']
            assert url.startswith('http://127.0.0.1:')
            def api(route, payload=None):
                body = json.dumps(payload).encode() if payload is not None else None
                req = Request(url + route, body, {'Content-Type':'application/json'})
                with http.open(req, timeout=10) as resp:
                    return json.load(resp)
            try:
                assert api('version')['apiVersion'] == 1
                config = api('config')
                assert config['demoGate'] == {'marker': 'CD45', 'threshold': 1500}
                inputs = config['inputs']
                assert inputs['mask']['name'] == 'cell.ome.tif'
                assert inputs['nuclei']['name'] == 'nuclei.ome.tif'
                assert inputs['table']['name'] == 'quantification.csv'
                assert inputs['story']['name'] == 'Exemplar-001-4x.html'
                for role in ['story', 'mask', 'nuclei', 'table']:
                    req = Request(url + 'file/' + role, headers={'Range': 'bytes=0-15'})
                    with http.open(req, timeout=10) as resp:
                        assert resp.status == 206 and len(resp.read()) == 16
                assert api('command', {'ids':[1, 101], 'colorBy':'CD45'})['ok']
                assert api('selection')['ids'] == [1, 101]
                assert api('state')['colorBy'] == 'CD45'
                if not args.source or (root / 'src' / 'index.html').is_file():
                    with http.open(url, timeout=10) as resp:
                        assert resp.status == 200 and b'Mosaic Data' in resp.read()
            finally:
                api('close', {})
            assert proc.wait(timeout=10) == 0
        finally:
            if proc.poll() is None:
                proc.terminate()
                proc.wait(timeout=10)
    print('Source bridge checks passed' if args.source else 'Portable Windows bundle checks passed')


if __name__ == '__main__':
    main()

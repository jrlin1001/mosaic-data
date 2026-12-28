"""Control a local Mosaic Data session. See README.md for examples."""
import atexit
import csv
import http.client
import io
import json
import operator
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
from urllib.parse import urlsplit
import warnings
import webbrowser

_ROOT = Path(__file__).resolve().parents[1]
_BUNDLED = _ROOT / 'runtime' / 'python.exe'
_MAX_ID = 4294967295


def _file(source):
    path = Path(source).expanduser().resolve()
    if not path.is_file():
        raise FileNotFoundError(path)
    return str(path)


def _labels(source, path):
    if isinstance(source, (str, os.PathLike)):
        return _file(source)
    try:
        import numpy as np
        import tifffile
    except ImportError as exc:
        raise ImportError("Matrix masks require numpy and tifffile, or pass a TIFF path.") from exc
    labels = np.asarray(source)
    if (labels.ndim != 2 or not labels.size or labels.dtype.kind not in 'buif'
            or float(labels.min()) < 0 or float(labels.max()) > _MAX_ID
            or (labels.dtype.kind == 'f' and
                (not np.isfinite(labels).all() or (np.floor(labels) != labels).any()))):
        raise ValueError("Expected a 2D mask with whole labels in [0, 4294967295].")
    data = labels.astype(np.uint32, copy=False)
    tifffile.imwrite(path, data, photometric='minisblack', metadata=None,
                     rowsperstrip=max(1, 262144 // data.shape[1]))
    return str(path)


def _csv(source):
    if isinstance(source, (str, os.PathLike)):
        return Path(_file(source)).read_text(encoding='utf-8-sig')
    if callable(getattr(source, 'to_csv', None)):
        return source.to_csv(index=False)
    rows = iter(source)
    first = next(rows, None)
    if not isinstance(first, dict) or not first:
        raise ValueError("Supply a CSV path, pandas DataFrame or nonempty iterable of dictionaries.")
    out = io.StringIO(newline='')
    writer = csv.DictWriter(out, fieldnames=list(first))
    writer.writeheader()
    writer.writerow(first)
    writer.writerows(rows)
    return out.getvalue()


def _ids(values):
    try:
        values = iter(values)
    except TypeError:
        values = iter([values])
    ids = {}
    for value in values:
        if isinstance(value, bool):
            raise ValueError("A cell ID must be a positive integer.")
        try:
            n = operator.index(value)
        except TypeError as exc:
            raise ValueError("Expected integer cell IDs.") from exc
        if not 1 <= n <= _MAX_ID:
            raise ValueError("Cell ID outside [1, 4294967295].")
        ids[n] = None
    return list(ids)


class Viewer:
    """An owned viewer process or attached client. Call close() when finished."""

    def __init__(self, story, *, mask=None, nuclei=None, table=None, id_column='',
                 color_by='', bounds=None, open_browser=True, python=None):
        self.url = ''
        self._process = None
        self._temp = tempfile.TemporaryDirectory(prefix='mosaic-data-')
        folder = Path(self._temp.name).resolve()
        try:
            config = dict(story=_file(story), idColumn=id_column, colorBy=color_by)
            for key, source in (('mask', mask), ('nuclei', nuclei)):
                if source is not None:
                    config[key] = _labels(source, folder / (key + '.tif'))
            if table is not None:
                if isinstance(table, (str, os.PathLike)):
                    config['table'] = _file(table)
                else:
                    path = folder / 'cells.csv'
                    with path.open('w', encoding='utf-8', newline='') as f:
                        f.write(_csv(table))
                    config['table'] = str(path)
            if bounds is not None:
                x, y, width, height = map(operator.index, bounds)
                if min(x, y) < 0 or min(width, height) <= 0:
                    raise ValueError("Use zero-based x,y and positive width,height.")
                config['bounds'] = [x, y, width, height]
            cfg = folder / 'config.json'
            ready = folder / 'ready.json'
            log = folder / 'bridge.log'
            cfg.write_text(json.dumps(config), encoding='utf-8')
            executable = python or (_BUNDLED if os.name == 'nt' and _BUNDLED.is_file()
                                    else sys.executable)
            args = [executable, _file(_ROOT / 'bridge.py'), '--config', cfg, '--ready', ready]
            with log.open('wb') as out:
                self._process = subprocess.Popen(args, stdout=out, stderr=subprocess.STDOUT,
                                                 stdin=subprocess.DEVNULL)
            deadline = time.monotonic() + 30
            while not ready.exists():
                if self._process.poll() is not None or time.monotonic() > deadline:
                    raise RuntimeError("Bridge failed to start. " + log.read_text(errors='replace'))
                time.sleep(0.05)
            info = json.loads(ready.read_text(encoding='utf-8'))
            if 'error' in info:
                raise RuntimeError(info['error'])
            self._connect(info['url'])
            if open_browser and not self.open():
                warnings.warn('Open the private session URL from viewer.url in your browser.',
                              RuntimeWarning, stacklevel=2)
        except BaseException:
            self.close()
            raise
        atexit.register(self.close)

    @classmethod
    def attach(cls, url):
        """Connect to a running session. Closing this handle only disconnects it."""
        obj = cls.__new__(cls)
        obj._process = obj._temp = None
        obj._connect(url)
        return obj

    def _connect(self, url):
        url = url.rstrip('/') + '/'
        if not re.fullmatch(r'http://127\.0\.0\.1:[0-9]+/[A-Za-z0-9_-]+/', url):
            raise ValueError("Use the complete local Mosaic Data session URL.")
        self.url = url
        self.state()

    def _request(self, path, payload=None):
        if not self.url:
            raise RuntimeError("This Mosaic Data session is closed.")
        endpoint = urlsplit(self.url)
        conn = http.client.HTTPConnection('127.0.0.1', endpoint.port, timeout=30)
        try:
            if payload is None:
                conn.request('GET', endpoint.path + path)
            else:
                data = json.dumps(payload, ensure_ascii=False, allow_nan=False).encode('utf-8')
                conn.request('POST', endpoint.path + path, data, {'Content-Type': 'application/json'})
            response = conn.getresponse()
            body = response.read()
            if not 200 <= response.status < 300:
                raise RuntimeError(f"{path} failed ({response.status}): " +
                                   body.decode('utf-8', errors='replace')[:600])
            return json.loads(body) if body else {}
        finally:
            conn.close()

    def open(self):
        if not self.url:
            raise RuntimeError("This Mosaic Data session is closed.")
        return webbrowser.open(self.url)

    def state(self):
        return self._request('state')

    def get_selection(self):
        return _ids(self._request('selection')['ids'])

    def command(self, **fields):
        """Send a combined command using API keys such as colorBy and zoomTo."""
        for key in ('ids', 'zoomTo'):
            if key in fields:
                fields[key] = _ids(fields[key])
        if isinstance(fields.get('channels'), str):
            fields['channels'] = [fields['channels']]
        return self._request('command', fields)

    def select(self, ids):
        return self.command(ids=ids)

    def color_by(self, column):
        return self.command(colorBy=column)

    def zoom_to(self, ids):
        return self.command(zoomTo=ids)

    def set_gates(self, gates):
        """Replace the full gate set. Pass [] to clear it."""
        return self.command(gates=gates)

    def select_gate(self, output):
        """Ask the viewer to select a gate once, e.g. CD45p or CD45p=0."""
        return self.command(selectGate=output)

    def update_table(self, table):
        return self._request('table', {'csv': _csv(table)})

    def close(self):
        worker, self._process = self._process, None
        try:
            if worker is not None and worker.poll() is None:
                if self.url:
                    try:
                        self._request('close', {})
                    except (OSError, RuntimeError, http.client.HTTPException, ValueError):
                        pass
                try:
                    worker.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    worker.kill()
                    worker.wait()
        finally:
            self.url = ''
            if self._temp is not None:
                atexit.unregister(self.close)
                self._temp.cleanup()
                self._temp = None

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()

# Control Mosaic Data from Python

Use Python 3.9 or newer. Passing local file paths only requires the standard library. From the extracted project root, launch an interactive demo.

```sh
python -i python/example.py
```

The bundled tissue image, masks, and measurements open in the system browser. The example creates `v`. Click a labeled cell and run the following lines at the Python prompt.

```python
v.get_selection()
v.color_by('ECAD')
v.select([1, 2, 3])
v.zoom_to([1, 2, 3])
v.command(mask='nucleus', mode='outline', opacity=0.9)
v.command(channels=['DNA_6', 'ECAD'], viewport=[100, 200, 800, 500])
v.select([])
v.close()
```

## Open your own data

Start Python in the project root. The client discovers the bridge relative to its source file. Keep the project directory together.

```python
import sys
sys.path.insert(0, 'python')
from mosaicdata import Viewer

v = Viewer('slide.html', mask='cell.ome.tif', nuclei='nuclei.ome.tif',
           table='quantification.csv', id_column='CellID', color_by='CD45')
```

All arguments following the story are optional. For a cropped image, pass `bounds=[x, y, width, height]` in zero-based full-mask pixels. Omit bounds for the complete field, including downsampled stories. On Windows, the bundled runtime starts the bridge if available. To override it, pass `python=path_to_interpreter`.

Mask inputs also accept 2-D arrays if NumPy and tifffile are installed. Labels range from 0 through 4294967295, with zero reserved for background. Use integer arrays to preserve exact IDs. Tables can be a CSV file, a list of dictionaries, or a pandas DataFrame. Select using the mask labels stored in the ID column.

```python
import pandas as pd
cells = pd.read_csv('quantification.csv')
cells['CD45_rank'] = cells['CD45'].rank(pct=True)
v.update_table(cells)
v.color_by('CD45_rank')
v.select(cells.loc[cells.CD45_rank > 0.95, 'CellID'])
```

The bridge preserves selected IDs on a table update. Commands return the accepted revision. Check `s = v.state()` for browser readiness, any error, and whether `s['applied']` has caught up with `s['revision']`. The bridge records API selections immediately. A connected browser reports interactive selections.

## Share a session on the same computer

Use `other = Viewer.attach(url)` with the session URL from an existing Python, MATLAB, or R client. The URL includes a private access token. Keep it local. `other.close()` detaches that client. `v.close()` on the launching client shuts down the bridge and removes temporary inputs. Keep the launching process running while working. Context managers also work.

```python
with Viewer('slide.html', mask='cell.ome.tif', open_browser=False) as v:
    v.open()
    input('Select cells, then press Enter to finish. ')
    print(v.get_selection())
```

Run `python -m unittest discover -s tests -p "test_clients.py" -v` from the project root to check the bridge without opening a browser. One test uses NumPy, tifffile and pandas when available.

For the browser integration check, install Playwright and Chromium, then run `python tests/clients_browser.py`. The optional `CHROMIUM` environment variable can point to an existing browser executable. Set `RSCRIPT` to the local Rscript executable to include the cross-language test after installing the [R dependencies](../R/README.md).

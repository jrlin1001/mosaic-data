# Control Mosaic Data from Python

## Run the Jupyter notebook

[Watch the 76-second video](https://jrlin1001.github.io/mosaic-data/#python) · [Preview the notebook](MosaicData_API_Demo.ipynb) · [Download the repository ZIP](https://github.com/jrlin1001/mosaic-data/archive/refs/heads/main.zip)

Extract the ZIP or use a current checkout. In a **local Python 3.10+ environment**, open a terminal in the project root (the folder containing `bridge.py`). Install the [notebook packages](requirements-jupyter.txt) once, then start JupyterLab.

```sh
python -m pip install -r python/requirements-jupyter.txt
python -m jupyterlab python/MosaicData_API_Demo.ipynb
```

On Windows you can substitute `py` for `python` in both commands. Use a browser and kernel on the same computer. The notebook starts its own local viewer.

1. Choose **Run → Run All Cells**. Keep the viewer tab open. A fresh checkout builds the annotated 4× preview locally from the included story. It uses full-resolution masks and 10,991 measurements from the same segmentation.
2. When the run finishes, go to **6. Try it live**. Set each cutoff to **1500**, choose **Both +** and click **Apply gates**. The API takes raw measurement units for these inclusive rules. The viewer displays ln(1500) ≈ 7.31322. Both pandas and the viewer select the same 510 cells.
3. In the viewer, click the arrow beside **ROI** and choose **406 cells** next to **CD45-rich field**. In Jupyter, click **Read selection**. The plots and the `selected` DataFrame now cover this ROI. Of those cells, 43 pass both gates (10.6%).
4. Try **Zoom to first** or **Fit slide**. Run `v.close()` when you finish the demo.

If the controls are missing, use the Python calls in section 6. With an existing local viewer, section 7 uses `Viewer.attach` and a hidden prompt for the private session URL. Closing an attached client leaves its original viewer running.

The API provides IDs. Look up measurements in the matching slide’s table by ID. The notebook’s `wait_for(v, change)` helper waits for the viewer to apply a command before reading its results. These cells illustrate the workflow using the notebook's `lookup` DataFrame and existing gates.

```python
change = v.select_gate("CD45pECADp")
state = wait_for(v, change)
ids = v.get_selection()
selected = lookup.loc[ids].copy()
display(selected[["CD45", "ECAD", "Cluster"]].head())
```

The notebook keeps changes in the demo session and leaves the original CSV untouched. See the [API reference](../API.md) for table replacement, gate rules and persistence.

## Run the Python script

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
```

## Select cells by a marker threshold

The script uses the full Exemplar-001 story when available. On a fresh checkout it automatically uses the 4× downsampled image with the original masks and measurements.

Switch to the **Lymphocytes** channel group and link the measurements to its active channels. This example uses an illustrative threshold in the bundled CD45 intensity units.

```python
change = v.command(group='Lymphocytes', linkGroup=True,
                   gates=[{'marker': 'CD45', 'threshold': 1500}],
                   selectGate='CD45p')
```

The browser computes this selection. Wait for `v.state()['applied'] >= change['revision']` and an empty `error`, then run `v.get_selection()`. This example selects 2,198 of 10,991 rows. To select the negative rows once, call `v.select_gate('CD45p=0')`.

`v.set_gates([...])` replaces all user-defined gates. Use one finite threshold per marker. By default, values at or above the threshold are positive. Missing measurements belong to neither selection. To clear the definitions, pass `v.set_gates([])`. You can also try the synthetic example by running `python bridge.py --synthetic` and attaching to its URL. Use group `T cells`, marker `CD3`, threshold `0.5` and output `CD3p`.

## Select double-positive cells

On the same Exemplar-001 table, apply both single gates and their AND. Once the browser applies this revision, the selection contains 510 cells.

```python
rules = [{'marker': 'CD45', 'threshold': 1500},
         {'marker': 'ECAD', 'threshold': 1500},
         {'pair': ['CD45', 'ECAD']}]
change = v.command(group='Tissue', gates=rules, selectGate='CD45pECADp')
```

For a strict cutoff use `op` set to `>`. In `cycif` scale the threshold is a natural logarithm and the comparison is always strict. See [single and paired gates](../API.md#single-and-paired-gates) for the rule format. API commands change the session. To save calls to the source CSV, launch with a writable table path and use **Save CSV** in the viewer. Bundled demos and in-memory tables support separate exports.

End the example session with `v.close()`.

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

The bridge preserves selected IDs on a table update. Commands return the accepted revision. Check `s = v.state()` for browser readiness, any error, and whether `s['applied']` has caught up with `s['revision']`. The bridge records explicit ID selections immediately. Gate-based selections require an open viewer. A connected browser reports interactive selections.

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

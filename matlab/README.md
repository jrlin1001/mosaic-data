# Control Mosaic Data from MATLAB

Use desktop MATLAB with Java enabled (target R2021a or newer), Python 3.9 or newer, and a current system browser. The Windows package uses its bundled interpreter when available. The bridge runs locally using the Python standard library. It launches a separate process, so MATLAB's Python environment stays unchanged.

## Interactive Exemplar-001 walkthrough

[Watch the 72-second video](https://jrlin1001.github.io/mosaic-data/#matlab) or [open the script](MosaicData_API_Demo.m). From the current repository root, run the following commands.

```matlab
addpath('matlab')
MosaicData_API_Demo
```

The script builds an annotated preview if needed and joins the supplied UMAP by CellID. Keep the viewer active while it loads. Inspect cell 2221 and press Enter in MATLAB. The script compares the IDs passing both raw cutoffs (CD45 and ECAD each ≥ 1500) with the viewer selection. Expect 510 of 10,991 rows.

Open the arrow beside ROI and click **406 cells** for **CD45-rich field**. Press Enter again in MATLAB. Inspect the marker, tissue and UMAP plots and run `head(selected)`. Of the 406 selected rows, 43 pass both gates. To sample another region, select it and rerun the retrieval section. Keep the same slide and thresholds throughout. Finish with `v.close()`.

The video uses viewer captures and plots from an equivalent API run. The MATLAB script has not been executed in MATLAB here.

## Run the example

From the extracted project root, run the following in MATLAB.

```matlab
addpath('matlab')
exampleMosaicData
```

The example leaves `viewSession` and `cellData` in your workspace. Once the overlay appears, select a labeled cell in the viewer and run these commands.

```matlab
ids = viewSession.getSelection();
cellData(ismember(cellData.CellID, double(ids)), :)
viewSession.colorBy('ECAD')
viewSession.select(cellData.CellID(1:3))
```

The server records explicit ID selections immediately. The browser applies changes asynchronously. Use `s = viewSession.state()` to check `s.ready`, compare `s.applied` with `s.revision`, and inspect `s.error`. To clear the selection, run the following command.

```matlab
viewSession.select([])
```

## Select cells by a marker threshold

The script uses the full Exemplar-001 story when available. On a fresh checkout it automatically uses the 4× downsampled image with the original masks and measurements.

Link measurements to the **Lymphocytes** channel group and define a CD45 gate. The example threshold is specific to the bundled intensity values.

```matlab
gate = struct('marker', 'CD45', 'threshold', 1500);
change = viewSession.command('group', 'Lymphocytes', 'linkGroup', true, ...
    'gates', gate, 'selectGate', 'CD45p');
```

The browser computes this selection. Check `s = viewSession.state()`. Once `s.applied >= change.revision` and `s.error` is empty, run `viewSession.getSelection()`. This example selects 2,198 of 10,991 rows. To select the negative rows once, call `viewSession.selectGate('CD45p=0')`.

`viewSession.setGates(gate)` replaces all user-defined gates. To define multiple gates, pass a struct array with a distinct marker and a finite threshold in each element. By default, values at or above the threshold are positive. Missing measurements belong to neither selection. Pass `viewSession.setGates([])` to clear the definitions. For the synthetic example, run `python bridge.py --synthetic` and attach to its URL. Use group `T cells`, marker `CD3`, threshold `0.5` and output `CD3p`.

## Select double-positive cells

On the same Exemplar-001 table, apply both single gates and their AND. Use a cell array of scalar structs for rules with different fields. Once the browser applies this revision, the selection contains 510 cells.

```matlab
x = struct('marker', 'CD45', 'threshold', 1500);
y = struct('marker', 'ECAD', 'threshold', 1500);
xy = struct('pair', {{'CD45', 'ECAD'}});
change = viewSession.command('group', 'Tissue', 'gates', {x, y, xy}, ...
    'selectGate', 'CD45pECADp');
```

For a strict cutoff use `op` set to `>`. In `cycif` scale the threshold is a natural logarithm and the comparison is always strict. See [single and paired gates](../API.md#single-and-paired-gates) for the rule format. API commands change the session. To save calls to the source CSV, launch with a writable table path and use **Save CSV** in the viewer. Bundled demos and in-memory tables support separate exports.

End the example session with `viewSession.close()`.

## Use your own data

```matlab
v = mosaicData('slide.html', ...
    'Mask', 'cellMask.tif', 'Nuclei', 'nuclei.ome.tif', ...
    'Table', 'quantification.csv', ...
    'IdColumn', 'CellID', 'ColorBy', 'CD45');
```

Choose the ID column whose values match the nonzero pixel labels. The label is an identifier, independent of the row number. For a crop, supply `'Bounds', [x y width height]` in full-mask pixels. The origin is zero-based. For example, MATLAB rows 201 through 700 and columns 101 through 900 correspond to `[100 200 800 500]`. Supply the full mask with those bounds. For a mask already cropped to match the image, omit `Bounds`.

```matlab
labels = imread('cellMask.tif');
cells = readtable('quantification.csv', 'VariableNamingRule', 'preserve');
v = mosaicData('slide.html', 'Mask', labels, 'Table', cells, ...
    'IdColumn', 'CellID', 'ColorBy', 'ECAD');
```

A matrix must contain whole labels from 0 through 4294967295. Rows correspond to image y and columns to x. Zero is background. Logical masks have a single foreground ID. Use `uint32` or `double` for large label values because `single` loses precision above 16777216. Returned IDs form a `uint32` column vector. Matrix and table inputs are snapshots. Open a new session to change the source masks. To replace the current table while retaining selected IDs, send a table with matching IDs.

```matlab
cells.LogCD45 = log1p(cells.CD45);
v.updateTable(cells)
v.colorBy('LogCD45')
v.command('mask', 'cell', 'mode', 'both', 'opacity', 0.6)
v.command('channels', {'DNA_6', 'ECAD'}, 'viewport', [100 200 800 500])
v.zoomTo(cells.CellID(1:3))
```

If you passed a `Nuclei` mask, switch with `v.command('mask','nucleus')`. Combine changes in one call with the exact API field names. Omit `Bounds` when a reduced-resolution story covers the entire mask.

To share a running session across languages on the same computer, use `other = mosaicData.attach(url)`, where `url` comes from the other client's session. Calling `other.close()` detaches this handle. Only the launching handle shuts down the server.

For large inputs, pass existing files by path. In-memory inputs create temporary local copies as an uncompressed 32-bit TIFF and UTF-8 CSV. Keep the session handle and source files available while working. Call `v.close()` when done to stop the server and remove temporary copies. Browser tabs can remain open after shutdown. After an abnormal exit, check your system's temporary folder for leftover `mosaic-data-*` directories.

## Troubleshooting

- On Windows the bundled runtime takes precedence over `python`. Elsewhere it is `python3`. To choose a specific executable, append `'Python', 'C:\Python312\python.exe'` or `'Python', '/usr/bin/python3'`. Use a bare executable path without arguments or extra quotation marks.
- If the system browser fails to launch, call `v.open()` or open `v.URL` in a local browser. Keep this URL private. Its token gives access to the session's files.
- For a headless launch, pass `'OpenBrowser', false`. A connected viewer is needed to display commands and report interactive selections.
- The MATLAB code passed static checks. A MATLAB runtime was unavailable for this build. From the project root, run `addpath('matlab')` and then `testMosaicData` to verify process startup, mask orientation, table updates and selection exchange without opening a tab.

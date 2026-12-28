# Mosaic Data 0.2.0

Explore a multiplex image, segmentation masks and single-cell measurements together. Changing channel groups updates the data view. Threshold a marker to create a binary column such as **CD45p**, see the calls on the tissue and retrieve selected CellIDs from MATLAB, Python or R. The original files stay unchanged.

## Start with Exemplar-001

**Windows x64** — Download the [portable Windows package](https://github.com/jrlin1001/mosaic-data/releases/download/v0.2.0/Mosaic-Data-0.2.0-Win64.zip). Extract the entire folder and double-click **MosaicData.exe**. Keep its console open while viewing. Python is bundled and the unsigned launcher opens the viewer in your default browser. Use a current version of Edge or Chrome.

**GitHub checkout or source archive** — In the project folder, run `python bridge.py` with Python 3.9+ and a modern browser. Use `python3` if needed. No external viewer packages or data downloads are required.

### Inspect CD45p on a low-resolution story

1. The **4× preview** opens the 628 × 785 [MCMICRO Exemplar-001](demo/README.md) story. The whole-cell and nuclear masks are both 2,511 × 3,139. The table contains 10,991 whole-cell measurements for each marker, computed from the original 16-bit image.
2. Under **Gates**, the editable example **CD45 ≥ 1,500** creates **CD45p**. Click **Positive** to select 2,198 cells (20.0%) or **Negative** for the other 8,793. This is a software demonstration. Choose a calibrated cutoff for your own data.
3. In **Cells**, switch from **Tissue** to **Lymphocytes**. CD45 and CD45p stay together. **Myeloid** hides both while retaining your selection. Switching to nuclear masks changes the displayed boundaries and keeps the same whole-cell values.
4. Return to **Tissue**. Under **Gates**, choose **CD45**, change the threshold to `2000` and click **Update CD45p**. Click **Positive** again to select the new 927-cell population. **All cells · CSV** exports all measurements and the current gate. Open **Files → 4× preview** to reset the example.

### Try the synthetic CD3 demo

Choose **Files → Synthetic gates** or run `python bridge.py --synthetic`.

1. The [synthetic immune field](demo/synthetic/README.md) opens in **T cells**. The **Gates** panel shows a CD3 threshold of 0.5. CD3p is 1 at or above the threshold, 0 below and blank when CD3 is missing. Cell 1 is exactly 0.5. The example threshold is for simulated data only.
2. Click **Positive** to select 164 cells. Open **Cells** and click the selected count to restrict the table. The original CD3 measurement and CD3p result appear together. **Negative** selects 491 cells. The one missing value belongs to neither population. Percentages use measured cells as the denominator.
3. With **Link data** enabled, change **Channels** to **Epithelium**. CD3 and CD3p leave the table while your selection stays in place. Switch back to **T cells** to see both columns again. Turn off **Link data** to inspect all fields. Eye toggles and waypoints also update the linked views.
4. In **Gates**, drag the vertical cutoff or type `0.75`. The histogram and counts preview your edit. Click **Update CD3p** to commit it to the session. There are now 116 positives. Click **Positive** again to replace your previous selection. A selection is a snapshot of CellIDs.
5. Choose **CD8**, enter `0.5`, and click **Create CD8p**. Choose **Color by → Group gates** to combine the markers in their channel colors. Pick **Group intensity** to compare normalized continuous values instead. Switch between the cell and nuclear boundaries without changing the measurements.
6. Open **Scatter** to see threshold lines on matching axes. Drag a rectangle to select cells or Shift-drag to add them. The **CSV** button exports the selection. In **Gates**, **All cells · CSV** exports the full table. Both include all measurements and applied binary columns, even when hidden. Use the trash button to remove a derived column.

Drag the image to pan, scroll to zoom, click a label to select and Shift-click to toggle additional labels. Press **0** to fit, **M** for the image alone or **F** to expand the image. To end the session, use the information button or press Ctrl+C in the console.

## Link channels and measurements

Exact channel and column names have priority. A unique match ignoring case, spaces, underscores, hyphens and periods also works. CD3 and CD3e are distinct. Unmatched channels are listed in the sidebar. When nothing matches, all columns stay available. The linked table includes the ID, active measurements, matching binary columns, centroids and area where available. Click a matched channel name to color its mask by the measurement.

The **Gates** histogram always covers the full table, independent of search, selection, contrast and zoom. Thresholds are in the table's units. The two built-in gate demos have example thresholds. User-supplied measurements and the full Exemplar-001 story start without preset rules. A source column such as CD3p is protected. Imported 0/1 or true/false calls with matching marker names can be displayed without inferring a cutoff. Updating the table recalculates compatible rules and drops any whose input disappeared or output is now supplied.

**Group intensity** scales each active numeric measurement by its full-table minimum and maximum. **Group gates** mixes only positive markers using their active channel colors. Co-positive colors add, capped at full brightness. Gray-blue means all measured calls are negative. A cell with no positive call and an unknown required marker is shown as missing. Neither view rescales the underlying data. Thresholds are session settings. Export calls as CSV or keep the exact rule list with your analysis script.

## Compare the full and 4× stories

Use **Files → 4× preview** for the small MCMICRO story and full-resolution masks. The portable package and prepared source ZIP also include the full story under **Files → Exemplar-001**. After a GitHub checkout only, run `python tools/prepare_demo.py` once to reassemble the full story from eight local parts. On the full story, open **Gates**, pick **CD45**, enter `1500` and click **Create CD45p** to repeat the preview gate. At both resolutions, CellID 2221 is positive with an area of 115 pixels and mean CD45 of 1,711.04.

Use `--low-res` for the default CD45p example, `--exemplar` for the full story or `--synthetic` for CD3p. See [testing and build instructions](TESTING.md#rebuild) to build a Windows ZIP.

## Open your files

Choose **Files**, set the story or image, then add any masks and table together. Click **Open files**. This local reader has no import wizard, remote service or story editor. Browser file selections last for the current tab. Reloading returns to the files supplied at launch. To reopen the same set, use a script or command line.

| Layer | Accepted inputs |
| --- | --- |
| Image | Self-contained Mosaic HTML, single-image Mosaic or Minerva ZIP with a single exhibit.json and tiles, unsigned 8/16-bit grayscale channels in TIFF or OME-TIFF, single-page RGB TIFF, PNG or JPEG |
| Cell and nuclear masks | Single-channel integer TIFF, BigTIFF or grayscale PNG. Provide one file per label layer. Zero is background. Positive IDs can be sparse, up to 4,294,967,295 in a 32-bit TIFF. |
| Measurements | UTF-8 CSV or TSV with a header and a unique positive integer key. CellID, ObjectNumber, Label, ObjectID and ID are recognized. An explicit ID column overrides detection. Use X_centroid and Y_centroid for navigation. |

Use the table from the **same segmentation run**. Labels join to rows by value. Cell and nuclear masks should have matching dimensions and share IDs. A binary mask has just one foreground ID. Probability images and RGB color maps are unsuitable as labels. Numeric columns use a continuous scale. Text columns use repeating categorical colors. Missing rows are flagged as tiles are sampled. This is a partial check, so a clean status alone cannot guarantee that two files belong together.

## Low-resolution stories and crops

The original mask defines coordinates. X goes right, Y goes down. The top-left pixel has index (0, 0). Supply table centroids in those original pixel indices. For MATLAB array subscripts, subtract 1 from the column and row. Keep your original labels and measurements.

- **Full field** — Leave **Mask bounds** blank. Matching dimensions map directly. The viewer reads MosaicRegion and MosaicDownsample where available, including partially filled last blocks. With matching aspect ratios but no usable metadata it assumes the same full field, aligns X and Y independently and flags the inference.
- **Crop** — Enter the rectangle as `x y width height` in original label pixels. A 500 × 300 story of a 2,000 × 1,200 crop starting at X 1,000 and Y 600 takes `1000 600 2000 1200`. Use this even for same-aspect crops when the original offset is missing. Enter full dimensions here too if you have a low-resolution image and only a full-resolution centroid table.
- **Check** — Inspect several distant boundaries before interpreting an overlay. The header button lets you change bounds. The viewer handles scaling, translation and the story camera's rotation and flips. It cannot estimate registration between different scans or correct tissue deformation. Clicks in outline or fill mode read the original label. Centroid mode picks the nearest displayed point.

The image rendering is a display representation. Measurements come directly from the supplied table. A small story is sufficient for overlays. It cannot recover lost image detail.

## Run scripts

For the two-marker synthetic example, run `addpath('matlab')` then `exampleGates` in MATLAB, `python python/example_gates.py` in Python, or `source("R/example_gates.R")` in R. Each example defines CD3p and CD8p and selects CD3-positive cells.

The examples below open Exemplar-001. Start in the extracted project folder. Each client can launch a session, or attach to a running one using **API → Copy session URL**. Keep the URL private. Use one viewer tab per session. Several analysis clients can share it.

| Client | Start the example | Get selected IDs | Guide |
| --- | --- | --- | --- |
| MATLAB | `addpath('matlab')` then `exampleMosaicData` | `viewSession.getSelection()` | [MATLAB](matlab/README.md) |
| Python | `python -i python/example.py` | `v.get_selection()` | [Python](python/README.md) |
| R | `source("R/example.R")` | `v$getSelection()` | [R](R/README.md) |

Use your own analysis environment for scripts. MATLAB targets R2021a+ with Java. Python file paths use the standard library. R uses jsonlite, httr and processx. Each guide covers installation, in-memory label matrices and table replacement.

For a Windows command-line launch from PowerShell, run the following in the extracted folder.

```powershell
.\MosaicData.exe ".\demo\Exemplar-001-4x.html" --mask ".\demo\cell.ome.tif" --nuclei ".\demo\nuclei.ome.tif" --table ".\demo\quantification.csv" --color-by CD45
```

## Scope and further reading

One field is active at a time. OME-TIFF support targets the first image, one Z plane and one time point. Use a complete standard ZIP with fewer than 65,535 entries. Linked HTML, ZIP64 and remote tiles are outside this version. The browser holds the table in memory, with a 256 MiB input limit. Tiled TIFF is recommended for large masks. Whole-slide performance depends on image tiling, memory and disk speed.

See [API and project layout](API.md), [validation and build notes](TESTING.md), [Exemplar-001 provenance](demo/README.md) and [Windows launcher](launcher/README.md). This is a research prototype.

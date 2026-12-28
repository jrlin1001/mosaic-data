# Mosaic Data 0.1.0

Explore a local multiplex image, a labeled mask and a cell table together. Click a cell on the tissue, select a row or draw a gate on the scatterplot. The same CellIDs are available to MATLAB, Python and R. Source files stay unchanged.

## Start from a GitHub checkout

Clone the repository or extract GitHub’s source ZIP. Use Python 3.9+ from the project folder. Run the first command once to assemble the full-resolution demo from eight local parts and verify its SHA-256 checksum. Run the second command to open the viewer in your default browser.

```sh
python tools/prepare_demo.py
python bridge.py
```

On macOS or Linux, use `python3` if needed. For a quick start with the 4× preview alone, run `python bridge.py --low-res`. The prepared source and Win64 distributions already contain the complete story. See [build instructions](TESTING.md#rebuild) for creating the portable Windows ZIP from this repository.

## Start on Windows x64

1. Extract the entire Win64 ZIP to a local folder. Open **MosaicData.exe**. Keep its console window open. The viewer uses your default browser. Current Edge or Chrome is recommended.
2. The first view shows MCMICRO Exemplar-001. Search for **2221** in the **Cell ID** box and press Enter. Check the selected row and the yellow highlight. Its whole-cell area is 115 pixels.
3. Under **Segmentation**, set **Color by** to **CD45**, try **Fill + outline**, then switch between **Cell** and **Nucleus**. The measurements still come from the same whole-cell table.
4. In **Scatter**, drag a rectangle to gate cells. Use **Fit selection** to locate the group. Click the selected count to restrict the table and **CSV** to save the selected rows.
5. Use **Files → 4× preview** to try a reduced Mosaic story with the exact same full-resolution masks and table. Search for 2221 again. The resolution button in the header shows image size, mask size, alignment method and unmatched IDs.
6. Use the information button and **End local session**, or press Ctrl+C in the console. Closing only the browser tab keeps the server running.

The Win64 package includes its Python runtime. It needs no Python setup or internet connection for viewing. The executable is unsigned. Native Windows verification remains pending. For other platforms, run `python3 bridge.py` from the source folder with Python 3.9+ and a modern browser. Use `--low-res` to start on the smaller example.

Drag to pan, scroll to zoom, click a label to select and Shift-click to toggle additional labels. Press **0** to fit, **M** for the image alone or **F** to expand the image. Waypoints can change orientation, zoom and channels. Use the eye buttons and sliders to adjust the image.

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

Start in the extracted project folder. Each client can launch a session, or attach to a running one using **API → Copy session URL**. Keep the URL private. Use one viewer tab per session. Several analysis clients can share it.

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

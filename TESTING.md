# Mosaic Data 0.2.0 validation

The browser tests below ran on Linux in Chromium. The packaged launcher and the MATLAB client include local smoke tests. A Windows launcher check starts the executable without opening a browser.

| Area | Result for this build |
| --- | --- |
| Synthetic gates | Checked all 656 CD3 calls against the source CSV. A 0.5 threshold yielded 164 positive, 491 negative and one missing. Equality, zero, missing values, a second CD8 gate and all-cell export passed. At 0.75 there were 116 CD3 positives. |
| Linked data | Changed groups, waypoints and channel visibility. Verified linked columns, preserved CellIDs and hidden columns in the export. Tested histogram drag, live preview, removal, reload, normalized headers, source collisions and table replacement. |
| Exemplar-001 | Verified 10,991 matching cell and nucleus IDs, 3,630,762 cell pixels and 1,151,978 nuclear pixels. Every area, centroid and all 131,892 whole-cell marker means matched the original 12-channel OME-TIFF. |
| Exemplar CD45p | The 4× story ran without the full story present. At whole-cell CD45 ≥ 1,500, the 2,198 positive and 8,793 negative IDs agreed with integer pixel sums across both resolutions. The full and selected CSVs matched byte for byte between stories. Both masks and all five channel groups retained the selected IDs. |
| Gate overlays | Compared every labeled pixel in the two unrotated stories, at one display pixel per mask pixel, for CD45p and combined CD45p and ECADp overlays. All 38,261,920 comparisons matched. At −32° a nuclear tile edge showed slight color blending near ID 10709. Both stories returned the correct ID there. |
| Display and picking | Verified five rendered positions and exact selections in each combination of full or 4× story and upright or −32° camera. Confirmed the same requested full-mask viewport on both. Checked corners of odd-sized images and noninteger X and Y scales. |
| Image readers | Read the registered OME-TIFF by byte ranges and opened both embedded stories. Checked Mosaic and legacy Minerva ZIP, single-page RGB TIFF, PNG, JPEG and synthetic multichannel TIFF. Checked pixels across tile seams at two zoom levels. |
| Label readers | Tested tiled and stripped TIFF, BigTIFF including offsets above 4 GiB, LZW, Deflate, PackBits, uncompressed data, both byte orders, grayscale PNG and sparse uint32 IDs. Rejected negative and floating-point labels. |
| Linking | Verified the selected row, selected CSV, search by ID, a scatter selection of 10,231 cells with the linked axes at the test window size, table replacement, missing rows and categorical data. Rejected duplicate and invalid IDs. Blocked a mismatched aspect ratio, applied manual crop bounds and picked ID 4,294,967,295. |
| Python and R | Passed seven Python client tests and native R 4.5.0 tests. R attached to a Python session, read its selection, replaced a 10,991-row table, changed the active measurement and selected one cell. Clearing the browser selection propagated back to Python. |
| MATLAB | Static checks passed. MATLAB was unavailable, so client execution, process startup, matrix export and JSON exchange still need native verification. |
| Windows | Built an unsigned x64 PE launcher with a bundled CPython 3.14.11 runtime. Five machine-code emulation cases passed with simulated Windows system calls. Tested the bridge with the bundled standard library on Linux and simulated browser handoff. These local checks do not exercise a native Windows browser. |

The Exemplar checks use a registered field and a fresh segmentation of its published probability image. They cover viewing and quantification. The full MCMICRO pipeline and acquisition steps were outside the test. Synthetic BigTIFF checks exercise addressing. They do not establish throughput for an entire whole slide.

## Run checks

Run from the project root in a separate development environment. The viewer itself needs none of the test dependencies.

```sh
python -m pip install numpy pandas tifffile imagecodecs pillow playwright
python -m playwright install chromium
python tools/prepare_demo.py
python -m unittest discover -s tests -v
python launcher/smoke.py --source .
python tests/reader.py
python tests/sources.py
python tests/integration.py
python tests/clients_browser.py
python tests/gates_browser.py
python tests/gates_ui.py
```

Set CHROMIUM to an existing browser executable if needed. Set RSCRIPT to an Rscript executable with the [R client packages](R/README.md) to enable the shared R and Python browser test. To check the original registered image, obtain it from the [demo source list](demo/README.md) and run these extra commands.

```sh
python tests/sources.py path/to/exemplar-001.ome.tif
python tests/validate_exemplar.py path/to/exemplar-001.ome.tif
```

On Windows, extract the complete Win64 archive and run `.\runtime\python.exe .\launcher\smoke.py` from PowerShell. Then run MosaicData.exe and follow the [walkthrough](README.md). In MATLAB with Java enabled, run `addpath('matlab')`, `testMosaicData` and `exampleMosaicData`. In the demo select CellID 2221 in the viewer, check `viewSession.getSelection()`, then run `viewSession.close()`.

## Rebuild

The stories and labels are included. From GitHub, run `python tools/prepare_demo.py` once before packaging. To build the source archive with the embedded demos, run `python tools/package.py dist`. For Windows, follow the [launcher instructions](launcher/README.md) to create a fresh staging directory named output. Then run `python tools/package.py dist --windows output` to produce both ZIPs. Each includes a SHA256SUMS file covering the enclosed payload.

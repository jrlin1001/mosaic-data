# Mosaic Data 0.1.0 validation

Tests were run in a Linux environment with Chromium. Windows x64 and MATLAB are verification gaps. The packaged launcher and the MATLAB client include local smoke tests.

| Area | Result for this build |
| --- | --- |
| Exemplar-001 | Verified 10,991 matching cell and nucleus IDs, 3,630,762 cell pixels and 1,151,978 nuclear pixels. Every area, centroid and all 131,892 whole-cell marker means matched the original 12-channel OME-TIFF. |
| Display and picking | Verified five rendered positions and exact selections in each combination of full or 4× story and upright or −32° camera. Confirmed the same requested full-mask viewport on both. Checked corners of odd-sized images and noninteger X and Y scales. |
| Image readers | Read the registered OME-TIFF by byte ranges and opened both embedded stories. Checked Mosaic and legacy Minerva ZIP, single-page RGB TIFF, PNG, JPEG and synthetic multichannel TIFF. Checked pixels across tile seams at two zoom levels. |
| Label readers | Tested tiled and stripped TIFF, BigTIFF including offsets above 4 GiB, LZW, Deflate, PackBits, uncompressed data, both byte orders, grayscale PNG and sparse uint32 IDs. Rejected negative and floating-point labels. |
| Linking | Verified the selected row, selected CSV, search by ID, a scatter gate of 6,538 cells at the test window size, table replacement, missing rows and categorical data. Rejected duplicate and invalid IDs. Blocked a mismatched aspect ratio, applied manual crop bounds and picked ID 4,294,967,295. |
| Python and R | Passed four Python client tests and native R 4.5.0 tests. R attached to a Python session, read its selection, replaced a 10,991-row table, changed the active measurement and selected one cell. Clearing the browser selection propagated back to Python. |
| MATLAB | Static checks passed. MATLAB was unavailable, so client execution, process startup, matrix export and JSON exchange still need native verification. |
| Windows | Built an unsigned x64 PE launcher with a bundled CPython 3.14.11 runtime. Five machine-code emulation cases passed with simulated Windows system calls. Tested the bridge with the bundled standard library on Linux and simulated browser handoff. No native Windows launch test. |

The Exemplar checks use a registered field and a fresh segmentation of its published probability image. They cover viewing and quantification. The full MCMICRO pipeline and acquisition steps were outside the test. Synthetic BigTIFF checks exercise addressing. They do not establish throughput for an entire whole slide.

## Run checks

Run from the project root in a separate development environment. The viewer itself needs none of the test dependencies.

```sh
python -m pip install numpy pandas tifffile imagecodecs pillow playwright
python -m playwright install chromium
python -m unittest discover -s tests -v
python launcher/smoke.py --source .
python tests/reader.py
python tests/sources.py
python tests/integration.py
python tests/clients_browser.py
```

Set CHROMIUM to an existing browser executable if needed. Set RSCRIPT to an Rscript executable with the [R client packages](R/README.md) to enable the shared R and Python browser test. To check the original registered image, obtain it from the [demo source list](demo/README.md) and run these extra commands.

```sh
python tests/sources.py path/to/exemplar-001.ome.tif
python tests/validate_exemplar.py path/to/exemplar-001.ome.tif
```

On Windows, extract the complete Win64 archive and run `.\runtime\python.exe .\launcher\smoke.py` from PowerShell. Then run MosaicData.exe and follow the [walkthrough](README.md). In MATLAB with Java enabled, run `addpath('matlab')`, `testMosaicData` and `exampleMosaicData`. In the demo select CellID 2221 in the viewer, check `viewSession.getSelection()`, then run `viewSession.close()`.

## Rebuild

The stories and labels are included. To build the source archive with the embedded demos, run `python tools/package.py dist`. For Windows, follow the [launcher instructions](launcher/README.md) to create a fresh staging directory named output. Then run `python tools/package.py dist --windows output` to produce both ZIPs. Each includes a SHA256SUMS file covering the enclosed payload.

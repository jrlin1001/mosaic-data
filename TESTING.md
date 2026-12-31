# Mosaic Data 1.8.1 validation

## Check v1.8 Image QC

Run the following from the repository root after preparing the demos. The browser checks use Playwright Chromium, NumPy, Pillow and tifffile.

- `node tests/image_stats.js` checks percentiles, spatial tiles, Otsu thresholds, robust slide estimates and pairwise missing data.
- `python tests/image_qc_sources.py` checks native and pyramid pixels, byte order, transparency, sparse blocks, RGB components and cancellation.
- `python tests/image_qc_ui.py` decodes Exemplar-001 JPEG tiles independently at both resolutions, checks the slide and four ROIs, verifies PNG and CSV exports, reopens the HTML offline with JavaScript disabled and exercises image-only batch analysis on synthetic images. The Windows release keeps this verified public example as an asset.
- `python tests/image_qc_pdf.py` uses pypdf to check the downloaded PDF, compare every grayscale thumbnail pixel with the HTML report and verify the ROI labels, numbers, matrices, cancellation and wide-panel pagination. pypdf is only required for this test.
- `python tests/image_qc_interactive.py` verifies marker selection, tissue and registered-label filters, shared limits, matrix inspection and navigation.

## Check v1.7 quality control and gallery

- Run `node tests/qc_math.js` to check reference ratios, missing values, overlap, inclusive limits and the 24 edge IDs in Exemplar-001.
- Run `python tests/qc_ui.py` to compare exported flags against independent area, intensity and cycle calculations on both resolutions. Check filter changes, visible cells, gate totals, full exports, UMAP and Compare.
- Run `python tests/roi_roles_ui.py` to check 307 passing cells after ROI subtraction, independent region checkboxes and all export formats.
- Run `python tests/gallery_ui.py` to verify real crops on both stories and a flat RGB image, rotated nuclear outlines, gallery paging, navigation and exact review IDs.
- Follow [Inspect the DNA cycles](demo/README.md#inspect-the-dna-cycles) in the extracted build.

## Check v1.6 ROI exchange

- Run `python tools/prepare_demo.py` and `python tools/demo_rois.py` in the project root. Run `python tests/test_demo_rois.py -v` to check both embedded stories, geometry files, overlap and marker counts against the full-resolution measurements.
- Run `node tests/roi_story.js`, `node tests/roi_exchange.js` and `node tests/roi_geometry.js` to check story annotations, interchange and spatial calculations. Run `python tests/roi_interop_ui.py` for the browser workflow.
- Follow [Compare four practice regions](demo/README.md#compare-four-practice-regions). Check that both resolutions yield 406, 221, 451 and 513 cells, including 99 shared by the first and third regions. Expect 1,492 distinct IDs across all four.
- Open `demo/Exemplar-001-4x-ROIs.html` directly in a browser. In Mosaic Viewer, export the current waypoint's CSV and GeoJSON, then import each file into a fresh copy of the unannotated story. Inspect the four names, colors, layers and the southern exclusion. Repeat with the geometry exported from Mosaic Data.

## Check v1.5 comparisons, regions and cluster labels

- Run `node tests/compare_stats.js` for missing values, ties, overlapping groups, binary calls, normalized histograms and marker ranking. The test also checks each KS distance against the cumulative fractions at every observed value in a 510-cell Exemplar-001 selection.
- Run `node tests/annotations.js` for merged labels, empty groups, numeric cluster zero, column collisions, gate order and CSV round trips.
- Run `python tests/multiple_roi_ui.py` to compare overlapping polygons against independently projected centroids in both stories. Check names, checkbox changes, union membership, per-cell CSV flags and cleanup on table replacement.
- Run `python tests/compare_ui.py` for the linked heatmap, histogram, marker ranking and label controls. For a manual check, follow [Compare clusters and regions](demo/README.md#compare-clusters-and-regions). In the full table, expect 1,170 cells in Group 8 and 9,821 in the reference. The combined label for Groups 1 and 8 should include 3,526 cells.

## Check the v1.4 changes

- Run `python tests/gate_channels_ui.py` for temporary DNA, X and Y colors on the full and 4× stories. Compare both rendered canvases before and after swapping, Focus, manual toggles and reset. Verify the fallback for Area and the handling of a DNA axis.
- Run `python tests/relationship_ui.py` for the CD11B × CD16 preview and exported calls. Expect 1,598 double positives, two new columns at the end and no new intersection column. Confirm the previously applied CD45 × ECAD pair remains intact. `python tests/gating_v03.py` exercises explicit Save ++ and updates on a temporary copy.
- Run `python tests/gates_browser.py` and `node tests/gate_math.js` for column positions. Run `python tests/linked_umap_ui.py` for the visible map button, ID-based joins, switching maps, t-SNE-only coordinates and API table replacement.

## Check 2D gate ranges

Run `python tests/focus_ui.py` and `python tests/gate_batch_ui.py` against both Exemplar-001 stories. For a manual check, select CD45 × FOXP3, choose CyCIF for both axes, enter X = 6.964 and Y = 5.445 and lock X. With all cells in scope, Fit plots 10,955 cells and hides 36 below the fitted FOXP3 range. Full shows all 10,991 cells. Both modes report 3,967 double positives (36.1%) and an odds ratio of 7.43. Switching back to Fit must preserve the cutoffs, selection and CSV.

The sparse-tail test runs independently on each transformed axis. It looks for fewer than 0.5% of measured values in the outer 35% of the range. An outlier outside both axes is counted once.

## Check v1.3.0 data integration, ROI and linked UMAP

- `node tests/join.js` checks ID matching, slide choice, missing and extra IDs, duplicate rejection, numeric and text columns, collisions and preservation of source data.
- `python tests/roi_ui.py` compares polygon selections on both stories against independently projected centroids. Check the calibrated area, density, marker mean, positive fraction, exported IDs and behavior after canceling a crossed polygon.
- `python tests/linked_umap_ui.py` exercises the linked plot and data attachment using Exemplar-001. Check the selection in both directions and compare exported rows to the source measurements and added fields.

For a manual check, follow [Link UMAP to a tissue region](demo/README.md#link-umap-to-a-tissue-region). Both resolutions share the same 10,991 ID matches. The demo coordinates are already provided. Regenerating them is optional.

## Check gate recording

- `node tests/gate_ledger.js` checks slide and marker validation, strict and inclusive boundaries, raw conversion, zero versus blank, CSV round trips, failed edits and undo/redo across added columns.
- `python tests/gate_book_ui.py` checks XLSX creation and edits, sheet selection, sparse cells, shared strings, style and unrelated worksheet preservation, and rejection of formulas and invalid values in the gate sheet.
- `python tests/gate_batch_ui.py` reviews selected markers on both Exemplar-001 stories with a temporary measurement CSV. Check the 1D reference, locked X in 2D, skipping, CSV and XLSX round trips, and reuse of the recorded reference. Verify the API rules, counts, exported calls and original measurement file stay unchanged during recording.

For a manual check, follow the [CD45 reference batch](demo/README.md#record-an-ecad-cutoff-with-cd45-as-reference). Then apply only the recorded ECAD cutoff. Check that ECADp appears in memory, existing CD45 calls remain unchanged and the source CSV stays intact until a separate save.

## Check the layout and marker choices

The browser tests use the full and 4× Exemplar-001 stories and the same full-resolution labels.

- `tests/mixture.js` checks the fitted crossing, both well-separated and weak populations, degenerate data and real ln measurements. The deterministic fit tries three initial splits. Binned EM uses up to 200 iterations, then scores original observations. Require 40 observations, at least 10 expected cells and 2% mass per component, BIC improvement of 10, separation of 1.5 pooled standard deviations and an interior weighted crossing.
- `tests/analysis.js` checks type 7 raw percentiles, scaled MAD on positive ln measurements, parent-only density estimates, natural log and CyCIF cutoffs, rare reference groups, missing calls, zero quadrants and deterministic stability. Reference and parent estimates require at least 20 usable observations.
- `tests/advanced_gates_ui.py` verifies both stories, Compare, inspector off on a fresh tab, both reference groups, odds ratio symmetry and local scope, rejected mixture fits, locked X, the 493 child IDs, the applied OR and 10,991 exported rows. See [expected values](demo/README.md#compare-ecad-cutoffs).
- `tests/relationship_ui.py` checks the [two worked examples](demo/README.md#try-2d-auto), fixed X, mismatched direction, a small visible field, independent peaks, undo, API state and every exported row. `tests/gate_math.js` also tests ties, missing values, zero filtering, weak evidence, CyCIF, deterministic paired sampling and order independence within the sample limit. The minimum absolute rate difference for a matching direction is max(0.05, 1.36 × √(1/n₊ + 1/n₋)), with at least 20 observations per reference group. This threshold is a screening heuristic.
- `tests/hover_ui.py` checks inspector off/on, reload persistence and linked highlighting with the panel hidden. It follows cell 1520 from tissue to Scatter and 2D Gates and back, including a rotated image at 150% browser display scaling. Verify raw values, ln(x), applied and preview calls, offscreen indicators, unchanged viewport and the previously selected ID.
- `tests/plot_zoom.py` checks cursor-anchored zoom, axis zoom, pan, Fit, swapping, brushing and double-click reset. The tissue camera stays fixed.
- `tests/viewport_ui.py` independently projects the full-resolution centroids, including a −32° field. It compares local counts, percentages and selected IDs with the plotted values, exercises an empty view and verifies all 10,991 CSV rows after applying a gate locally.
- `tests/contrast_ui.py` changes display levels by slider and numeric entry on both stories. Check the overview, detail, per-channel settings, auto contrast, group changes, Focus and reset. CSV measurements stay unchanged.
- `tests/compact_ui.py` checks the height and contents of the 1D and 2D panels, switches between percentages and counts, and verifies the selected double-positive IDs.
- `tests/reset_view.py` restores the opening image, overlays, sidebar and dividers while retaining the active analysis, draft gates, locks, selected IDs and CSV results.
- `tests/overview_ui.py` checks that the overview fills its pane behind floating labels. It verifies pointer, arrow key and reset behavior for all eight divider types across wide and compact layouts. The camera, selection, masks and cutoffs should persist.
- `tests/swap_axes.py` checks the swap button in Scatter and 2D Gates. Check mixed scales, cutoffs, comparisons, quadrant counts, focus and Lock X. Confirm that swapping preserves the 510 selected IDs and the applied CD45pECADp column. Swapping back in Scatter should restore identical pixels. With X = ECAD and Y = CD45, check that the scatter pixels stay identical with no gates, the CD45 gate alone and both gates applied. Test Density and Table color with a fixed CD45 palette.
- `tests/cross_group.py` checks the 13 available measurements and all 12 alternatives to a locked X. Under Myeloid, enter ln(1200) for CD11B and ln(1500) for ECAD with inclusive comparisons. Expect 2,752 neither, 2,332 X only, 3,507 Y only and 2,400 both. Compare selected IDs against the source CSV. Change the group, waypoint and link state and check the axes, draft, focus and manager.
- `tests/gates_ui.py` checks that hiding a channel removes its linked table columns while keeping its gate and plot axes available.
- `tests/gating_v03.py` checks inclusive log CSV round trips, legacy measurement CSV import and v1 JSON compatibility. `tests/gates_ui.py` checks an exact comparison at CD3 intensity 0.5. The inclusive rule counts 164 positives and the strict rule excludes the boundary cell.

## Verify split view, natural logs, focus and overlays

Run `python tests/focus_ui.py` and `python tests/overview_ui.py` with the dependencies in [Run checks](#run-checks). For a visual check, use the [CD45 and ECAD example](demo/README.md#inspect-ecad-against-a-cd45-reference) with the 4× preview and the full story.

| Action | Expected behavior |
| --- | --- |
| Change **ln(x)** to **Raw** for CD45 in 1D | Tick spacing changes. The inclusive cutoff stays at ln(1500), displayed as 7.31322, and the positive count stays at 2,198. |
| Press **B** while gating | The sidebar collapses. Both image and gate plot gain width. Press B again to restore the controls. |
| Press **V** twice to hide and restore the overview | Drag or scroll in the overview. Both panes follow the same focus, mask, gate and selection settings. The detail viewport follows in mask coordinates, even on the −32° waypoint. The gate plot retains its full width. |
| Toggle cell and nuclear labels, adjust opacity and edit ECAD | At equal image scale the two canvases match within one channel level, excluding the viewport border. Centroid sizes adjust for the overview. |
| Enter ln(CD45) ≥ 6.445517 and ln(ECAD) ≥ 7.441417 | Expect 1,546 (−−), 4,384 (+−), 2,997 (−+) and 2,064 (++) with 18.8% double positive. Toggle **% ⇄ #** to emphasize the counts. |
| Show **Density** in Focus Y | Check 5, 10 (default), 15 and 20 levels. The white contours match across both tissue views. Opacity zero or an empty gate removes all lines. The grayscale channel stays neutral. At equal scale, fewer than 0.02% of pixels may differ by two or three brightness levels from contour edge smoothing. |
| Inspect the color ramp in 2D Gates and Scatter | Sparse and dense points span blue to red. Switching Scatter to Table color and back keeps the selection. |
| Use **ln(1+x)** and **Raw ticks** in Scatter | The tick units also update in Gates. Selection and calls are unchanged. A cutoff of 1,500 appears at 7.314 on this shifted scale and 7.313 on the default ln scale. |
| Choose **ln(x)** for CD45 and ECAD in Scatter | 10,976 pairs plot. The 15 ECAD zeros still participate in gating. |
| Switch CD45 × ECAD between **Fit** and **Full** | Edge points return to their measured positions in Full. At ln(872.0919) and ln(3906.315) the counts in both views are 5,619 (−−), 4,706 (+−), 448 (−+) and 218 (++). |
| Use **G** in 1D with CD45 and then in 2D with X = CD45, Y = ECAD | The image shows CD45 alone in 1D and ECAD alone in 2D. X starts locked in 2D. **M** hides the overlay for direct inspection of the grayscale channel. |
| Move the Y line, adjust focus gain and return to the channel group | The locked CD45 cutoff stays fixed. Leaving Focus restores the channel mix and its original gains. |
| Set both ln(x) cutoffs to ≥ 7.313220387090301 and filter the overlay | X+ includes 2,198 cells, Y+ includes 5,907 and double-positive includes 510. Changing the filter preserves selected IDs, gate counts and applied calls in the CSV. |

## v0.3.0 reference results

The following checks ran against the packaged Exemplar-001 measurements and isolated working copies. These counts validate software behavior. They do not establish biological thresholds.

| Check | Observed result |
| --- | --- |
| `node tests/gate_math.js` | Passed strict and inclusive boundaries, zeros, missing values, scale inversions, CyCIF `x > exp(gate)`, supplied booleans, conflicting output names, pair dependencies, reload and deterministic sampling. |
| Exemplar-001 | At CD45 ≥ 1,500 and ECAD ≥ 1,500, 2,198 of 10,991 cells were CD45 positive and 5,907 were ECAD positive. Counts in X/Y order were 3,396 −/−, 5,397 −/+, 1,688 +/− and 510 +/+. |
| Automatic estimates | With the zero filter and a 5% peak bound, 10,967 cells contributed to CD45 estimation. CyCIF suggestions were about 6.56634 in 1D and 6.57169 in 2D. Each uses the corresponding shifted log scale. This checks the JavaScript approximation, without asserting exact MATLAB kernel-density parity. |
| `tests/test_writeback.py` | Passed direct writes, replacements, quoted CSV, TSV, stale-file rejection and rollback checks. Reopened all 10,991 Exemplar rows, checked all three output columns and all pre-existing fields, and compared the backup with the original bytes. |
| Browser controls | Passed in Chromium on Linux for both stories with the full-resolution masks. Verified exact membership of all four quadrants, live edits, Lock X, gate approval, locking, removal, undo and redo, JSON round-trip and selection of a slide from a wide gate CSV. |
| Overlay pixels | Compared all labeled pixels in 2D at X/Y cutoffs of 1,500/1,500 and 2,000/1,000. Both masks and both resolutions produced zero differences in 19,130,960 comparisons. Single and group gate colors passed 38,261,920 additional pixel checks. |
| Saving in the viewer | Saved three times to an isolated working CSV, verified backups and replacement of imported calls, and refused a conflicting change. Tested browser-file writes with Chromium’s origin-private filesystem in place of the OS folder chooser. |
| Source measurements | Verified every area, centroid and 131,892 channel means against the 12-channel Exemplar-001 OME-TIFF. All 10,991 CD45p calls agreed with the previously exported reference. |
| Regression tests | Passed 19 Python unit tests, the image and mask reader suites, the original gate UI and API suites, geometry and selection checks, and the Python browser client. These local Linux checks did not run Windows, R or MATLAB. |

## Windows release checks

The [release workflow](https://github.com/jrlin1001/mosaic-data/actions/workflows/release-v1.8.1.yml) runs on Windows Server 2022 for the release PR and again after merge. It builds and extracts the x64 ZIP, starts MosaicData.exe from the packaged runtime, checks the demo API and runs interactive data integration, multi-ROI, Compare, UMAP and gating tests on the extracted application with both stories. The browser test substitutes Chromium storage for the native folder chooser. The launcher test runs without a visible desktop. The build checks the unsigned launcher status and confirms that a missing signing certificate stops the signing script without modifying the launcher. Testing an actual publisher signature requires an issued certificate on a signing host.

## Earlier regression coverage

The v0.2.0 release established the following baseline. The browser checks used Chromium on Linux. Native MATLAB and Windows testing remains separate from the model and bridge checks.

| Area | Baseline |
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

Run from the project root in a separate development environment with a current Node.js and Python. The viewer itself needs none of the test dependencies.

```sh
python -m pip install numpy pandas tifffile imagecodecs pillow playwright
python -m playwright install chromium
python tools/prepare_demo.py
python tools/demo_rois.py
node tests/roi_story.js
node tests/roi_exchange.js
node tests/roi_geometry.js
node tests/join.js
node tests/compare_stats.js
node tests/annotations.js
node tests/gate_math.js
node tests/gate_ledger.js
node tests/mixture.js
node tests/analysis.js
node tests/density.js
python -m unittest discover -s tests -v
python launcher/smoke.py --source .
python tests/reader.py
python tests/sources.py
python tests/integration.py
python tests/roi_ui.py
python tests/multiple_roi_ui.py
python tests/roi_interop_ui.py
python tests/compare_ui.py
python tests/linked_umap_ui.py
python tests/clients_browser.py
python tests/gates_browser.py
python tests/gates_ui.py
python tests/gating_v03.py
python tests/gate_book_ui.py
python tests/gate_batch_ui.py
python tests/focus_ui.py
python tests/overview_ui.py
python tests/hover_ui.py
python tests/relationship_ui.py
python tests/advanced_gates_ui.py
python tests/plot_zoom.py
python tests/viewport_ui.py
python tests/contrast_ui.py
python tests/compact_ui.py
python tests/reset_view.py
python tests/swap_axes.py
python tests/cross_group.py
python tests/gating_pixels.py
```

Set CHROMIUM to an existing browser executable if needed. Set RSCRIPT to an Rscript executable with the [R client packages](R/README.md) to enable the shared R and Python browser test. To check the original registered image, obtain it from the [demo source list](demo/README.md) and run these extra commands.

```sh
python tests/sources.py path/to/exemplar-001.ome.tif
python tests/validate_exemplar.py path/to/exemplar-001.ome.tif
```

On Windows, extract the complete Win64 archive and run `.\runtime\python.exe .\launcher\smoke.py` from PowerShell. Then run MosaicData.exe and follow the [walkthrough](README.md). In MATLAB with Java enabled, run `addpath('matlab')`, `testMosaicData` and `exampleMosaicData`. In the demo select CellID 2221 in the viewer, check `viewSession.getSelection()`, then run `viewSession.close()`.

## Rebuild

The stories and labels are included. From GitHub, run `python tools/prepare_demo.py` once before packaging. To build the source archive with the embedded demos, run `python tools/package.py dist`. For Windows, follow the [launcher instructions](launcher/README.md) to create a fresh staging directory named output. Then run `python tools/package.py dist --windows output` to produce the Windows, source and Exemplar-001 ZIPs. Each includes a SHA256SUMS file covering the enclosed payload.

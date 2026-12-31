# Exemplar-001

The packaged Mosaic stories show the same registered CyCIF field. Use **Files** in Mosaic Data to switch between them. Use the same two masks and `quantification.csv` for every story. The display image and the initial gate settings differ. The original measurements and masks are identical.

| File | Contents |
| --- | --- |
| Exemplar-001.html | 2,511 × 3,139, 0.65 µm per pixel, 12 windowed image channels |
| Exemplar-001-4x.html | 628 × 785, 2.60 µm per pixel, 4 × 4 box averages with edge padding |
| Exemplar-001-4x-ROIs.html | 4× preview with four editable regions in the All tissue waypoint |
| [Exemplar-001-rois.csv](Exemplar-001-rois.csv) | Mosaic Viewer geometry in original image pixels |
| [Exemplar-001-rois.geojson](Exemplar-001-rois.geojson) | The same four regions in GeoJSON |
| cell.ome.tif | Tiled 32-bit whole-cell labels, full field |
| nuclei.ome.tif | Tiled 32-bit nuclear labels with the same IDs |
| Exemplar-001.gates.json | Example CD45 and ECAD cutoffs and their double-positive rule |
| Exemplar-001-umap.csv | Precomputed UMAP coordinates and eight illustrative groups for the same cell IDs |
| quantification.csv | 10,991 cells, 12 whole-cell channel means, X and Y centroids and area in pixels |

Measurements were computed from the registered 16-bit pixels before display windowing. Zero denotes background. The table uses zero-based pixel coordinates. For example, CellID 2221 has centroid (955.98, 1264.22), area 115 pixels and mean CD45 of 1,711.04.

## Open the demo files

In Mosaic Data, use **Files** to choose an HTML story, `cell.ome.tif` for cell labels, `nuclei.ome.tif` for nuclear labels and `quantification.csv` for measurements. To experiment with direct write-back, make a copy of the CSV and open that copy. The CellID column is detected automatically.

Choose **Gate manager → Apply gates → Load gates** and select **Exemplar-001.gates.json** from this folder. Choose **Edit** for CD45pECADp to view the two cutoffs and select quadrants. The thresholds are examples for testing software and have no biological calibration.

## Try Image QC

Open **Files → ROI demo** and choose **Image QC → Slides + ROIs → Generate report**. The 12 display channels and four areas give 60 thumbnails and five matrices. In **Overview**, compare CD45 in the CD45-rich field and ECAD-rich field. Their median display values are 88 and 10. Select **Compare → CD45** and **Display → Shared by marker** to see the difference with a common window. Inspect **DNA_6** against **DNA_7** and **DNA_8** in **Correlation**. These values describe the preview pixels.

Click **Download PDF** from any report tab. The 16-page example includes an overview, two pages of channel images per area and one correlation matrix per area. [Download the example PDF](https://github.com/jrlin1001/mosaic-data/releases/download/v1.8.1/Exemplar-001-ImageQC.pdf).

For a second run, choose **Sampling & channels → Segmentation**. Positive labels at the registered preview pixel centers define the included pixels. The image retains its preview resolution even when the labels are full-size.

## Inspect the DNA cycles

1. Choose **Files → Exemplar-001** or **4× preview**. In Channels, select **DNA cycles**. Enable **QC → Cycle consistency** alone. Compare DNA_6 with both later DNA channels.
2. The initial ±0.1696 centered log-ratio limits give 10,795 Pass, 181 Fail and 15 Review. Click **24 missing / ≤0** and open **Gallery** to inspect the 24 selected cells. All have zero DNA_7, CD11B, SMA and CD16. Fifteen also have zero DNA_8, ECAD, FOXP3 and NCAM. Nine have a measurable DNA_8 ratio beyond the suggested range.
3. Choose a crop to locate the cell along the left edge. Check the image before interpreting zero intensity as marker negativity. **View flagged** includes all 196 Fail or Review cells. The statuses reflect the chosen limits and do not establish the cause of the signal loss.
4. Disable cycle QC. In **Files → ROI demo**, assign Include to the CD45-rich rectangle and Exclude to Mixed interface. QC now passes 307 cells (406 minus 99 shared). Choose **Pass** beside QC to use these cells in Gates or Compare.

## Compare four practice regions

1. Open **Files → ROI demo**. The **All tissue** waypoint displays a rectangle, an oval and two polygons. The southern polygon excludes its center. Open the arrow beside **ROI** to locate individual shapes and check which ones to include.
2. Load `Exemplar-001.gates.json` as described above. Check all four regions and click **Compare**. Choose **Show → Gate %**. At the example raw thresholds of 1,500 for both markers, compare the results with the counts below.
3. Open the region manager again. Choose **Analyze checked** to restrict the table, UMAP, plots and gate counts to **1,492 distinct cells**. Click **ROIs** on the data bar to return to the whole field. Applying gates still classifies the entire table.
4. To test the same shapes at full resolution, open **Files → Exemplar-001** and use the arrow beside **ROI → Exemplar-001 ROIs**. Alternatively, choose **Import file** and load one of the two geometry files above in **Original pixels**. Both image resolutions should select the same cell IDs.

| Practice region | Shape | Cells | CD45+ | ECAD+ | Both positive |
| --- | --- | ---: | ---: | ---: | ---: |
| CD45-rich field | Rectangle | 406 | 306 (75.4%) | 97 (23.9%) | 43 |
| ECAD-rich field | Oval | 221 | 7 (3.2%) | 193 (87.3%) | 4 |
| Mixed interface | Polygon | 451 | 212 (47.0%) | 253 (56.1%) | 76 |
| Southern ring | Polygon with a hole | 513 | 228 (44.4%) | 228 (44.4%) | 56 |

The first and third regions share **99 cells**. Compare includes them in both rows. **Select union** counts them once. The southern boundary encloses 620 centroids, of which 107 fall inside the hole. These fields illustrate marker contrasts and geometry. Their names describe the chosen fields and imply no cell-type assignments.

**Try the exchange.** Open `Exemplar-001-4x-ROIs.html` directly in a browser to inspect the same annotations in Mosaic Viewer. In Mosaic Data, use **Export checked** to save reusable outlines. **Membership CSV** saves cell IDs and region flags for downstream analysis.

To rebuild the annotated preview from a source checkout, run `python tools/demo_rois.py` in the project root. For an additional annotated native-resolution copy, run `python tools/prepare_demo.py` followed by `python tools/demo_rois.py --full`. The generator writes the settings into new HTML copies and reuses the original tile data.

## Link UMAP to a tissue region

1. Open **Files → 4× preview** or **Files → Exemplar-001**. Click **Add data → Exemplar-001 UMAP**. If you opened the files manually, use **Choose CSV / TSV** and select `Exemplar-001-umap.csv`.
2. Check for **10,991 matched**, **0 unmatched cells** and **0 extra IDs**. Keep **UMAP1**, **UMAP2** and **Cluster** checked and click **Add columns**. The UMAP and tissue use the same cluster colors.
3. Drag over part of the UMAP to select cells on the tissue. Click a cell on the tissue to select its point. For a spot check, CellID **2221** belongs to **Group 1** at (2.064687, −3.331013).
4. Click **ROI** on the tissue, place three or more corners and press **Enter**. The selected points light up in UMAP. The summary reports the region's cell count, area, density and leading group. Set **Color** to **CD45** to see its mean in the same region.
5. Click the ROI count, then **CSV** to download just those cells. Use **Data · 3 → Export merged CSV** for the whole slide. Keep the data attached for the next example.

## Compare clusters and regions

1. With the UMAP columns attached and all 10,991 cells in scope, open **Compare** and choose **Group by → Cluster**. Pick **Group 8** in the heatmap and **Rest of scope** as the reference. Group A contains 1,170 cells and group B contains 9,821.
2. Select **ECAD** to inspect its two histograms. The median ECAD intensities are about **3,267** in Group 8 and **1,466** in the reference. The KS distance is **0.673**. Each distribution uses its own measured cell count.
3. Click **Annotate**. Enter `Review` for both **Group 1** and **Group 8**. **Export CSV** saves the original and edited labels by cell ID. Click **Apply labels** and group by **ClusterAnnotation** to find **3,526** cells labeled `Review`. The eight original clusters remain in **Cluster**.
4. Draw a second ROI overlapping the first. In **ROIs**, name the two regions, check both and click **Compare**. The heatmap counts a shared cell in each region. Return to **ROIs → Select union** to select each cell once. **Membership CSV** keeps a separate flag for each checked region.

To compare only double positives, select the **+ +** quadrant in the [CD45 and ECAD example](#double-positive-example), then choose **Compare → Use selection**. Group by **Cluster** and compare **Group 8** against **Rest of scope**. Expect **229** and **281** cells and a KS distance of **0.718** for ECAD. The grouping and example labels have no biological calibration.

### How the demo embedding was made

[demo_umap.py](https://github.com/jrlin1001/mosaic-data/blob/v1.8.1/tools/demo_umap.py) uses nine non-DNA marker intensities from `quantification.csv`. Each marker is transformed with ln(1+x), clipped at the 0.5th and 99.5th percentiles and standardized. The script excludes location, cell ID and area. Its mini-batch UMAP uses exact Euclidean neighbors (k = 15), a fuzzy graph, spectral initialization, minimum distance 0.1 and 200 optimization epochs. Seed 42 fixes the random draws. Coordinates can vary across implementations and platforms.

K-means independently divides the same nine standardized measurements into eight groups. **Group 1** through **Group 8** are examples for exploring linked selections. They carry no cell-type assignments. The viewer reads the supplied coordinates directly. To regenerate the CSV in a source checkout, run `python tools/demo_umap.py` with the package versions listed in the script.

## Record an ECAD cutoff with CD45 as reference

Open either story and use **All cells**. Save these lines as `example-gates.csv` to try a batch with two slide rows.

```csv
slideName,ECAD,SMA,CD45,CD16
Sample-A,7.1,6.4,7.3,5.9
Sample-B,7.11,6.41,7.31,5.91
```

1. Choose **Gate manager → Record only → Load CSV / Excel**. Select the file, **Sample-A** and **CyCIF** for strict natural-log cutoffs. Click **Open gate table**.
2. Check only **CD45**, **ECAD** and **CD16**. Choose **CD45** as the X reference and click **Review selected**. CD45 comes first because you checked the reference.
3. Set CD45 to **7.125** and choose **Record & next**. X stays fixed in 2D. Set ECAD on Y to **7.05**. Expect 3,136 CD45+, 8,841 ECAD+ and **2,073 double positives** among 10,991 cells.
4. Press **Enter** to record ECAD. Choose **Skip** for CD16. Download a CSV or XLSX copy. The Sample-A row should read `Sample-A,7.05,6.4,7.125,5.9`. Sample-B, the applied calls and the measurements stay unchanged.

Reopen the copy and check only CD16 with CD45 as X. The batch now starts directly in 2D with X fixed at 7.125. Choose **None · 1D** to review CD16 on its own.

## CD45p example

The default launch and **Files → 4× preview** open an editable gate. Choose **Focus** or press **G** to see CD45 alone in grayscale. Press **M** to hide the overlay and **M** again to restore it. Press **G** to return to the original channel group. The whole-cell CD45 mean is taken from the original table. At the inclusive demonstration cutoff ln(CD45) ≥ 7.31322 (intensity 1,500), 2,198 cells are positive and 8,793 are negative. The viewer derives CD45p in memory so you can adjust the cutoff while preserving the original intensities. To reproduce the comparison in the full story, choose **Gates → CD45**, enter **7.31322** and create CD45p.

When supplying your own paths or attaching data through an analysis script, set your own thresholds. The demo threshold has no biological calibration. An existing CD45p column is a supplied classification. Recalculating it requires explicit replacement.

## Double-positive example

In **Gates → 2D**, set X to CD45 and Y to ECAD. Leave both axes on **ln(x)**, enter **7.31322** with **≥** for each cutoff, select **Save ++** if you want the optional **CD45pECADp** column and click **Apply gates**. Both fields take natural logs. The 15 cells with ECAD = 0 still contribute to the counts. Switch to **ln(1+x)** to see them on the plot. These counts apply to both stories.

| CD45 | ECAD negative | ECAD positive | Total |
| --- | ---: | ---: | ---: |
| Negative | 3,396 | 5,397 | 8,793 |
| Positive | 1,688 | 510 | 2,198 |
| Total | 5,084 | 5,907 | 10,991 |

### Try 2D Auto

Choose **All cells**, leave the positive-only filter off and open **Gates → 2D**. Start from the CD45 × ECAD example above. Keep X fixed at ln(1500), choose **Detect relationship** beside **Auto** and click **Auto**. Compare the Y+ percentages above the plot and check the result in **Focus Y** before applying. To try the second pair, discard the preview, clear **Lock X**, choose CD11B and CD16 and set X to **7.313220387090301** with **≥**.

| X reference | Y target | Suggested pattern | ln(Y) cutoff | Y+ among X+ | Y+ among X− | Both positive |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| CD45 | ECAD | Mutual exclusion | 7.212045 | 28.6% | 69.1% | 628 |
| CD11B | CD16 | Co-expression | 6.422704 | 81.2% | 26.4% | 1,598 |

Both image resolutions use the same measurements. Exclusion here means a lower Y+ rate in X+ cells. Some cells still express both markers at the suggested cutoffs. These examples illustrate the estimator and require independent review before biological interpretation.

### Compare ECAD cutoffs

1. Choose **Gates → 2D**, X = CD45, Y = ECAD, **All cells**, ln(x) and ≥. Start both at ln(1500) or load the included gates JSON. Leave the positive-only option off.
2. Click **Compare** beside **Gate manager** in the gate editor. Read the cutoff, total Y+ percentage, Y+ percentages in X+ and X−, odds ratio and stability. An unavailable method explains why it declined a cutoff.
3. Preview **Conditional peak**. Of 2,198 CD45+ cells, 493 (22.4%) are also ECAD+ at the suggested cutoff. Check **Focus Y** and select **+ +**. The optional **Save ++** column is **CD45pECADp**. ECADp also records ECAD calls outside CD45+.
4. Return to **Compare** and preview **Negative reference**. Here X+ is treated as an example negative reference for ECAD. The default 99th percentile leaves 22 double positives. The slider icon next to Auto opens the settings for the reference group, percentile or MAD multiplier.

| Method | ln(ECAD) | Double positives | OR |
| --- | ---: | ---: | ---: |
| Original cutoff | 7.313220 | 510 | 0.190 |
| Density peak | 7.419600 | 423 | 0.202 |
| Gaussian mixture | 7.250834 | 573 | 0.179 |
| Negative reference, X+ P99 | 8.459918 | 22 | 0.473 |
| Conditional peak | 7.332039 | 493 | 0.192 |
| Mutual exclusion | 7.212045 | 628 | 0.179 |

Both stories use all 10,991 measurements. The 15 ECAD zeros contribute to the quadrant counts even when the natural log plot omits them. The example cutoffs illustrate differences between methods. Choose biological controls independently.

### Compare a region with the full tissue

1. In **Scatter**, choose ECAD on X and CD45 on Y. Turn on **Inspector** beside **Image only** and hover over a point to see its cell ID, raw and natural-log values and any applied calls. Follow the cyan rings to the tissue and overview. Scroll over the Y axis to expand CD45, then double-click the plot to reset.
2. Click the half-circle beside CD45 under **Channels** and try **Auto 1–99%**. Compare the overview with the detail image. Reset that channel before moving on.
3. In **Gates → 2D**, use the CD45 and ECAD thresholds above. Choose **All cells** on the tab bar to switch to **Visible cells**. Pan across the tissue and watch the four populations change. The image panel dimensions affect which centroids are visible.
4. Select **+ +** to highlight the local double positives. Use the tab bar’s **CSV** button to export that selection. Switch back to **All cells** to see the full count of 510. The selected IDs remain highlighted.

### Inspect ECAD against a CD45 reference

**Split view** starts on. On wide screens, the overview sits above the gate plot. Drag the horizontal divider down to enlarge the overview or press **V** to hide it. Both image panes show the same focus marker, mask, gate colors and selection. Click or drag to center the detail image on a region, then scroll to zoom. Press **B** for extra space. The overview labels float over the image. Drag any divider to resize its panes or double-click to reset it.

1. In **2D**, choose **Focus Y** or press **G** to show only ECAD in grayscale. CD45 remains the X reference, and **Lock X** starts checked.
2. Choose **Segmentation → Show → CD45+ (X)** to inspect ECAD where CD45 is positive. Then choose **Double positive**. The image filter preserves your selected IDs.
3. Drag the horizontal line to preview different ECAD cutoffs. Clear **Lock X** only if you want to move the CD45 cutoff too.
4. Restore both ln(x) cutoffs to **7.31322**. Click **+ +** to select the 510 double-positive cells. Switch to the nuclear mask to inspect those same IDs. Press **G** to leave Focus.

To try **Density**, unlock X and enter ln(CD45) ≥ 6.445517 and ln(ECAD) ≥ 7.441417. The **+ +** card reads **18.8%**. Click **% ⇄ #** to emphasize the count of **2,064**. Choose **Density** above the image. White contours show where these cells cluster. Try **Segmentation → Contours → 20** to see finer spacing in both tissue panes. Zoom in and use **Reset view** to restore the opening layout and camera while keeping the cutoffs and selection.

To inspect CD45 as the target, first restore both cutoffs to **7.31322**, then clear **Lock X reference** and click **X ⇄ Y** above the 2D plot. ECAD becomes X and CD45 becomes Y. The two single-positive quadrants trade places and the same 510 cells remain double positive. Click again to switch back.

Use **All cells** to export a new CSV. To test direct write-back on a copy, follow the [working-table example](https://github.com/jrlin1001/mosaic-data/blob/v1.8.1/README.md#save-calls-to-your-csv).

## Gate markers from different groups

1. Leave **Link data** on. Select **Myeloid** in Channels, then open **Gates → 2D**. Clear **Lock X** if needed.
2. Choose **ln(CD11B) ≥ 7.090077** for X and **ln(ECAD) ≥ 7.31322** for Y. ECAD is available even though it is outside Myeloid. These cutoffs are for demonstration.
3. Switch the group to **DNA cycles**. Both cutoffs and all four counts stay fixed. **Focus Y** shows ECAD in grayscale. Press **G** to return to the current mix.
4. Select **Save ++** for **CD11BpECADp** and click **Apply gates**. Click **+ +** to select the same 2,400 cells in either story. Turn off **Link data** in **Cells** to see the pair column alongside the source measurements.

## Sources and method

- [MCMICRO datasets](https://mcmicro.org/datasets/) and [Schapiro et al., Nature Methods, 2022](https://doi.org/10.1038/s41592-021-01308-y)
- [Registered Exemplar-001 image](https://mcmicro.s3.amazonaws.com/test/exemplar-001/registration/exemplar-001.ome.tif) and [cycle 6 probability map](https://mcmicro.s3.amazonaws.com/ci/exemplar-001-cycle6_Probabilities_1.tif)
- [Marker names](https://mcmicro.s3.amazonaws.com/exemplars/001/exemplar-001/markers.csv) from channels 21 through 32
- [S3segmenter revision](https://github.com/HMS-IDAC/S3segmenter/tree/21c2931b64ac96a43b8aecb59ea2366876315506)

These labels come from a fresh S3segmenter run on the published probability image. A new table was calculated against these exact labels. The separate MCMICRO CI table contains 11,170 objects from another segmentation run. Do not combine its IDs with this demo. The registered image and probability input are external reproducibility inputs. No downloads are needed to view the included examples.

To regenerate the data, follow the pinned inputs in [regenerate_exemplar.py](https://github.com/jrlin1001/mosaic-data/blob/v1.8.1/tools/regenerate_exemplar.py) in a separate working directory, then run `python tools/demo.py path/to/that/directory` from a development copy of the project. This overwrites the five demo data files. The packaging step uses NumPy, tifffile, imagecodecs and Pillow. [validate_exemplar.py](https://github.com/jrlin1001/mosaic-data/blob/v1.8.1/tests/validate_exemplar.py) checks the result independently.

The story generator and bundled offline image codecs come from [Mosaic Viewer 2.6](https://github.com/jrlin1001/mosaic-viewer/tree/ff651fce9a07af61e1abc58123441880d99a6f7a/tools). Its files are preserved in vendor/mosaic, with third-party notices there and in codecs.js. The Inter font license is in src/Inter-OFL.txt.

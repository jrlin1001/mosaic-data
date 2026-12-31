# Mosaic Data 1.8.1

[**Interactive v1.8 tutorial · Data integration and gating**](https://jrlin1001.github.io/mosaic-data/) · Join cell measurements, practice [1D and 2D gating](https://jrlin1001.github.io/mosaic-data/#gate-1d), [compare Auto methods](https://jrlin1001.github.io/mosaic-data/#auto) and [review a batch](https://jrlin1001.github.io/mosaic-data/#batch). Follow the gated cells into UMAP and tissue regions.

View multiplex images, segmentation masks and single-cell measurements together. [Link UMAP to the tissue](#link-cell-data-and-umap), [select regions](#select-a-tissue-region) and [compare marker distributions across regions or clusters](#compare-regions-and-clusters). [Record thresholds by slide](#record-a-batch-of-gates) in a CSV or Excel workbook, or apply gates and save binary calls such as **CD45p** to your measurement CSV. MATLAB, Python and R share one local [session API](API.md).

**[Watch the Jupyter walkthrough (1:16)](https://jrlin1001.github.io/mosaic-data/#python)** · [Open the notebook](python/MosaicData_API_Demo.ipynb) to send CD45 and ECAD gates to the viewer and bring a tissue region back into pandas.

**[Watch the MATLAB walkthrough (1:12)](https://jrlin1001.github.io/mosaic-data/#matlab)** · [Run the MATLAB script](matlab/MosaicData_API_Demo.m) to verify gated IDs, read an ROI into a table and plot its cells on the tissue and UMAP.

## Start the viewer

- **Windows x64** — Extract all of `Mosaic-Data-1.8.1-Win64.zip` and double-click **MosaicData.exe**. The unsigned launcher includes Python and opens your default browser. Keep the console open. Use current Edge or Chrome for folder access.
- **Source** — Run `python bridge.py` from the project folder with Python 3.9+ and a modern browser. No extra Python packages or downloads are needed to view the demos. In a GitHub checkout, run `python tools/prepare_demo.py` for the full-resolution story and `python tools/demo_rois.py` for the annotated 4× preview.

**Windows publisher warning.** This release has an unsigned launcher. Microsoft Defender SmartScreen may show “Windows protected your PC” or “Unknown publisher.” Keep Windows protections enabled. For managed computers, ask your IT team about an approved distribution. Maintainers can [sign with a trusted publisher certificate](launcher/README.md#optional-publisher-signing-on-windows). [Microsoft describes how SmartScreen evaluates new downloads](https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/smartscreen-reputation).

**Try four practice regions.** Choose **Files → ROI demo**. Open the arrow beside **ROI** and click **Compare**. The [Exemplar-001 exercise](demo/README.md#compare-four-practice-regions) includes an overlapping pair and a polygon with a hole.

## Image QC

Open **Image QC** in the toolbar to inspect image pixels before segmentation or gating. For a first run, choose **Files → ROI demo**, then **Image QC → Slides + ROIs → Generate report**. [Walk through the example](https://jrlin1001.github.io/mosaic-data/#image-qc) or download the example report as a [PDF](https://github.com/jrlin1001/mosaic-data/releases/download/v1.8.1/Exemplar-001-ImageQC.pdf) or [standalone HTML file](https://github.com/jrlin1001/mosaic-data/releases/download/v1.8.1/Exemplar-001-ImageQC.html).

- Include the open slide, add local files, or do both. Select whole slides, checked ROIs or both. Draw or import polygons without a cell table. Added stories use all embedded area ROIs. Each region is measured separately, including overlaps. Polygon holes and pixels outside the shape are excluded.
- **Sampling & channels** defaults to all channels and all pixels, including zeros. Tissue estimate uses Otsu foreground on a reference channel within the area. Auto picks the first DNA, DAPI or Hoechst channel, then falls back to the first channel. Flat references give empty estimates. Segmentation samples positive labels from the active cell or nuclear mask on the current slide only.
- **Overview** shows a heatmap of slide and ROI summaries. Select a metric or open a value to inspect its image. DNA cycles are compared with the first selected DNA channel. The median ratio uses the review filter. Coverage is the fraction of all sampled positions in the area above each channel’s own Otsu threshold. Missing positions never count as signal.
- **Channels** shows grayscale previews, histograms and tile maps. Open a thumbnail and select a tile to locate it on the active slide. **Display** changes shared or individual contrast, percentile limits, natural-log axes and the map metric. Shared limits cover the outer bounds across matching channel names, source types and bit depths. Display choices leave pixel measurements unchanged.
- **Correlation** opens paired previews, a green/red overlay and a scatter plot. Pearson coefficients use paired finite samples on the common grid. The scatter plot shows a smaller preview. Constant or insufficient data give a blank coefficient. Shared background can inflate correlation. Compare the all-pixel and foreground results before interpreting a high value.
- **Compare** overlays normalized histograms for one channel across samples and regions, with linked thumbnails. In the overview, a slide median with absolute modified z-score above 3.5 is flagged for review when five or more whole slides share the marker, source type, bit depth, calibration and sampling step and have a nonzero median absolute deviation. Verify comparable acquisition and rendering settings before interpreting flags.
- **Download PDF** saves the complete report as `ImageQC.pdf` directly on your computer. It includes every analyzed slide and region, the overview, DNA cycle comparisons, grayscale thumbnails, histograms, tile maps and correlation matrices. Choose **Display** first to adjust contrast, axes or local maps. The PDF uses US Letter pages and repeats row and column labels for large panels.
- **Export** also saves a self-contained HTML report, PNG thumbnails in a ZIP and separate summary, correlation and DNA-cycle CSV files. The correlation CSV includes the diagonal and each pair once. Zero and ceiling are pixel counts. Cycle coverage and coverage change are fractions. Image QC does not modify source images, gates, cell QC or measurement tables.

**Intensity and sampling.** Grayscale TIFF channels retain their unsigned 8- or 16-bit intensities at the sampled level. Even full-size Mosaic stories hold display-scaled values. RGB components are rendered colors. The encoded ceiling need not equal the detector saturation level. Use the original grayscale image to assess acquisition values.

The report samples pixel centers at regular intervals, up to 524,288 positions per section and approximately 8.4 million channel values per section. Automatic can select a shared pyramid level for large slides. Original level fixes the source at its finest resolution while retaining the grid limit. Downsample uses a step of at least four. Each channel records the step, level factor, calibration and missing samples. Large flat files may require smaller ROIs. Local gradient measures the mean absolute difference between adjacent valid samples, and tile median span measures spatial variation. Both depend on tissue content and sample spacing.

## Check cell quality

Open **QC** to review a slide. Check a box to enable a test. Click its name to review the settings. Drag the two lines or enter inclusive limits. **Fit** shows the central 98% and the handles, with a small margin. **Full** shows the complete range. Changing the range leaves the calls intact.

| Check | What to inspect |
| --- | --- |
| Cell area | Small fragments or merged cells. Use the table's measured area. The bundled data use full-resolution whole-cell pixels², including when viewing the 4× story. Changing the displayed mask does not recalculate area. |
| DNA intensity | Low or high signal in one DNA column. Both cutoffs use ln(intensity). |
| Cycle consistency | Choose a reference DNA channel and a target or all other detected DNA channels. For each pair, subtract the slide median from ln(reference / target). A cell fails if any valid pair falls outside the shared limits. |
| ROI roles | In the ROI manager, assign **Include** to keep the union of designated areas and **Exclude** to remove cells by centroid. Exclusion wins in overlaps. With no inclusions, start with the whole slide. **Annotation** is neutral. Roles work independently of the Compare checkboxes. |

**Auto** suggests slide-wide limits using the median plus or minus 3.5 times the scaled median absolute deviation (1.4826 × MAD). Area uses ln for the estimate and converts the limits back to whole pixels. Cycle limits use pooled median-centered pairs around zero. These are starting points. Inspect the tissue before interpreting an outlier as an artifact.

**Pass** means all enabled checks passed. Missing, zero or negative measurements enter **Review**. An explicit failure takes precedence, and the CSV keeps all reasons. The **missing / ≤0** button selects everyone missing a valid measurement for this check, including those failing another check.

- **All QC** beside the QC tab keeps all statuses. Select **Pass**, **Fail**, **Review** or **Flagged** (Fail + Review) to filter the table, plots, Compare and automatic gate estimates within the current spatial scope. QC totals always describe the full slide. **Reset view** clears the filter while preserving checks.
- **QC CSV** saves one row per cell with 1 for a passed check, 0 for a flag and blank for an inactive check. The original table stays intact. Applying gates and updating the measurement CSV still covers every row. Export before switching datasets. **Export checked** in the ROI manager saves the assigned roles for reuse in Mosaic Data.
- **Gallery** opens up to 25 image crops from the selection, analysis scope, QC groups or full slide. Change field width, toggle the target outline, shuffle or page. Choose a cell to center it on tissue. **QC → View flagged** jumps straight to affected cells. Gallery pixels come from the open story, and outlines come from its registered label mask.

Try the [illustrated QC and gallery walkthrough](https://jrlin1001.github.io/mosaic-data/#qc). The interactive review workflow draws inspiration from [CyLinter](https://github.com/labsyspharm/cylinter).

## Link cell data and UMAP

**Try the demo.** In the default 4× preview, choose **UMAP / t-SNE → Exemplar-001 UMAP → Add columns**. All 10,991 cells match. Drag a box around points in **UMAP** to highlight the same cells on the tissue, or click a cell on the tissue to find its point. **Color** changes both views. Try the [Exemplar-001 walkthrough](demo/README.md#link-umap-to-a-tissue-region).

**Use your own results.** Choose **Add data → Choose CSV / TSV** on the data toolbar. In compact windows, look for **+**. Match the ID column to the same segmentation run, choose the slide if your file includes `slideName`, and check the match counts. Select the columns and click **Add columns**. Attach one file to one active slide at a time. Finish any batch review and apply, record or revert pending gate edits before changing data.

- Use a unique positive integer ID per cell within each slide. Row order can differ. Unmatched cells keep blank fields, extra IDs are ignored, and existing columns are protected.
- Choose **UMAP / t-SNE** to open a map or add coordinates by cell ID. Include two numeric columns such as `UMAP1` and `UMAP2` or `tSNE1` and `tSNE2` in the original or attached table. Use **Map** to switch when both pairs are present. Compute the coordinates in your analysis software first. Both axes are linear, so negative values and zero are valid. Cells lacking either coordinate stay in the table.
- Open **Data** (the number shows added columns) and choose **Export merged CSV** to keep all rows, added fields and applied gates. **Remove data** detaches the file. First remove any applied gates that require the added fields. While a file is attached, direct updates to the original CSV are disabled.

## Select a tissue region

Click **ROI** on the tissue image. Click three or more corners without crossing edges, then press **Enter** or click **Finish**. **Backspace** removes the last corner and **Esc** cancels. Hold **Shift** when finishing to add cells to your current selection.

The polygon selects cells by their registered centroids. The summary shows the cell count, area and, when calibrated, cells/mm². Set **Color** in UMAP or **Color by** under Segmentation to see a mean, the percentage positive for a binary call, or the most frequent category. These summaries use measured values inside the polygon, even after the selection changes.

Open the arrow beside **ROI** to manage all shapes. Change a name, category, layer or outline color. Use the locator to zoom to a shape. Click its count to select those cells. **×** removes a shape and keeps the current selection.

| Action | Result |
| --- | --- |
| **Compare** | See each checked area in its own heatmap row. A shared cell contributes to each overlapping region. |
| **Analyze checked** | Limit the table, plots, UMAP, automatic threshold estimates and gate counts to the union of checked areas. Each cell contributes once. Click **ROIs** on the data bar for all cells. |
| **Select union** | Highlight each cell once. Use **CSV** beside the selected count to export these measurements. |
| **Membership CSV** | Save all cell IDs with a separate 0/1 column for each checked area. |
| **Export checked** | Save reusable geometry and labels in GeoJSON, QuPath GeoJSON or Mosaic CSV. |

**Apply gates** and direct CSV updates still cover every row. To export only the cells in one region, click its count and use the selected-cell **CSV** button.

## Exchange ROIs with Mosaic Viewer and Slideport

1. In [Mosaic Viewer](https://github.com/jrlin1001/mosaic-viewer/blob/v2.6.0/docs/ROIs.md), save the waypoint and export the story. In [Slideport](https://github.com/jrlin1001/slideport/tree/v1.3), keep **Annotations → Include** checked when converting the OMERO or PathViewer image.
2. In Mosaic Data, open the story with the matching masks and measurement table. Shapes from all waypoints load automatically. Identical copies across waypoints appear once. Rectangles, circles, ellipses and polygons can select cells by centroid. Polygon holes exclude their interior cells. Points and lines remain annotations.
3. For a separate geometry file, open the arrow beside **ROI** and choose **Import file**. Keep **Original pixels** for source-image coordinates, including when viewing a cropped or reduced story. Choose **Story pixels** only for coordinates measured directly on that unrotated display image. Check a recognizable boundary against the mask before analyzing cells.
4. To take your edits back to the story, check the shapes, choose **GeoJSON** or **Mosaic CSV**, then **Export checked**. In the Viewer, choose **ROIs → Import file** and add the regions to the intended waypoint. Save the waypoint and story. Import appends to the active view, so use a clean waypoint to avoid duplicates.

Export your edits before switching data or closing the session. The original HTML and OMERO annotations stay unchanged. Geometry files can contain names, authors and source metadata. Review them before sharing. The receiving viewer may reuse its existing category colors.

## Compare regions and clusters

Open the **Compare** tab or click **Compare** on the ROI panel. **Group by** offers checked regions, a column such as **Cluster**, positive and negative gate calls, or **Selection vs rest**. Start with **All cells** or **Visible cells**. Use **Within** to restrict the analysis to an applied gate. To explore a brushed selection, choose a grouping column and click **Use selection**. This captures those IDs so you can select rows without changing the comparison.

1. Click a heatmap value to select group A and its marker. The same cells are highlighted on the tissue and in UMAP. **Show** switches between marker medians, **Gate %** and all numeric measurements. Colors scale independently for each marker. Missing values drop out separately for each marker.
2. Set **Reference** to another group or **Rest of scope** for group B. **Pin A as B** holds those IDs as the reference while you browse other rows. Click the A or B label to select its cells.
3. Inspect the overlapping histograms. Each trace shows the percentage of its own measured cells per bin. Continuous values use signed ln(1+x). **Fit** spans both groups and **Full** spans the entire slide. Binary calls use 0 and 1.
4. Click a marker in **Marker rank** to inspect its distribution. The Kolmogorov–Smirnov distance (KS D) measures the largest gap between the two cumulative distributions, from 0 for identical distributions to 1 for complete separation. The ranking is descriptive, especially when regions overlap. **Summary CSV** exports the heatmap and current A versus B statistics.

**Annotate clusters.** Group by a discrete column with up to 256 distinct values, then click **Annotate**. Enter a cell type or label for each cluster. Reuse a name to combine clusters, or leave a field blank to keep its original name. **Apply labels** adds a categorical column, usually **ClusterAnnotation**, and keeps the original values. Reopen **Annotate** to edit or **Clear labels**. One mapping is active at a time. **Export CSV** in this dialog saves the current edits with the cell IDs and source groups for the entire slide. Direct gate write-back saves only gate calls.

Try the [Exemplar-001 comparison](demo/README.md#compare-clusters-and-regions). The separate [Compare button in Gates](#compare-automatic-gates) reviews automatic cutoff suggestions.

## Gate Exemplar-001 in two minutes

The **4× preview** opens a 628 × 785 [MCMICRO Exemplar-001](demo/README.md) story with full-resolution 2,511 × 3,139 cell and nuclear masks. The 10,991 whole-cell measurements come from the original 16-bit image. These cutoffs illustrate the software and have no biological calibration.

1. In **Gates → 1D**, choose **CD45**. Its cutoff is **ln(CD45) ≥ 7.31322**, equivalent to a CD45 intensity of 1,500. Click **Positive** to select 2,198 cells, then clear the selection to see the gate colors.
2. Choose **Focus** or press **G**. Only CD45 appears in grayscale. Adjust **Gain** to inspect the signal and press **M** to hide the overlay. Press **M** and **G** again to restore the overlay and the full channel group.
3. In **Gates → 2D**, choose **CD45** for X and **ECAD** for Y. Leave both scales on **ln(x)** and enter **7.31322** with **≥** on both axes. Click **Apply gates** to create or update **CD45p** and **ECADp**. New columns append at the end. Existing outputs keep their positions. Check **Save ++** only if you also want **CD45pECADp**.
4. Choose **Focus Y** or press **G**. The tissue image now shows ECAD alone. X starts locked so CD45 stays fixed as the reference while you adjust the horizontal ECAD cutoff. Clear **Lock X** to move both lines.
5. Choose **Segmentation → Show → Double positive**. At the original cutoffs, clicking **+ +** below the image selects 510 cells. Compare the [four quadrant counts](demo/README.md#double-positive-example) and switch between cell and nuclear masks to inspect the same IDs.

**Shortcut** — Choose **Gate manager → Apply gates → Load gates** and open `demo/Exemplar-001.gates.json`. Choose **Edit** in the CD45pECADp row to open the 2D plot with both thresholds set.

**Files → Exemplar-001** opens the full image with the same masks and measurements. Reapply the rules to compare resolutions. **Files → Synthetic gates** opens a [CD3 example](demo/synthetic/README.md) with an exact threshold match, a zero and a missing value. Launch the preview with `--low-res`, the full story with `--exemplar` or the synthetic demo with `--synthetic`.

## Record a batch of gates

Choose **Gate manager → Record only** to review markers on the current image without changing applied gates or adding columns to the quantification table. A batch covers one slide at a time.

1. Use the current slide, **Add slide** or **Load CSV / Excel**. For `.xlsx`, use a macro-free workbook with a **Gating** worksheet or just one sheet. In both formats, start with `slideName` followed by unique marker names. Enter one row per slide. Paste values in place of formulas.
2. When loading, choose the slide and confirm the units before clicking **Open gate table**. **CyCIF** (default for recording) uses `x > exp(gate)`. **ln(x)** includes equality. **Raw** converts positive intensities to inclusive natural-log cutoffs. A log cutoff of zero represents intensity 1. Blank and NaN cells have no cutoff. Switching slides selects a row for the current image. Check that the row and image match.
3. Check the markers to review. Set **X reference** to **None · 1D** for a series of single gates. For 2D, choose a reference marker and check or enter its ln cutoff. If X is checked or lacks a cutoff, review X first in 1D. Otherwise the batch starts in 2D. X stays fixed while the remaining markers take turns on Y in table order.
4. Click **Review selected**. Inspect the tissue and adjust each cutoff. **Record & next** or **Enter** saves the current cutoff in memory. **Skip** leaves it unchanged. Use **Record & finish** on the last marker or **End review** to stop early. Back in the manager, use **Undo** and **Redo** to revise recorded values.
5. Download a CSV or XLSX copy before leaving the session. **Ctrl+S** in Record only downloads the recorded cutoffs as CSV. Both formats store natural logs for all slides. An XLSX copy retains the other worksheets. When reopening a converted Raw table, choose **ln(x)**.

To create binary calls later, check the desired markers in **Record only**, then choose **Apply gates → Apply selected**. Check the list first. A skipped marker can still have a previous cutoff. This updates only the selected single-marker rules in memory. **Save CSV** is a separate step that [writes applied calls](#save-calls-to-your-csv). Try the [CD45 reference batch](demo/README.md#record-an-ecad-cutoff-with-cd45-as-reference) on either demo story.

## Explore tissue and measurements

**Follow a cell.** Hover over a tissue label or a point in **UMAP**, **Scatter** or **Gates → 2D**. Cyan rings locate the same cell on the plot, tissue and overview. The yellow selection stays in place. When a point falls outside the detail view, look for the ring in the overview. Hovering leaves the camera and selection unchanged.

**Toggle the inspector.** Click **Inspector** beside **Image only** to hide or show the floating panel. The card starts **off**. The current browser tab remembers the setting across reloads. The cyan rings and selection still work when it is off. The panel shows the cell ID, the active markers, raw measurements, ln(x) and gate calls. **+** and **−** indicate positive and negative calls. **·** means no gate, **?** means a missing call and **—** means an unavailable value, including ln(x) for x ≤ 0. In Gates, **Preview** identifies calls from pending thresholds.

**Navigate Scatter.** Scroll to zoom at the pointer, or use the **+** and **−** controls. Scroll over an axis for one-dimensional zoom. Holding **Shift** restricts zoom to X and **Alt** to Y. Right-drag to pan, or choose **Pan** and drag. Turn Pan off to brush a selection. Double-click the plot or click its reset icon to restore the current Fit or Full range. Plot zoom leaves the image viewport unchanged.

**Analyze the visible field.** Click **All cells** in the tab bar to switch to **Visible cells**. Move or zoom the tissue image. The cell table, scatter points, histograms, gate totals, percentages and Auto estimates now use cells whose centroids lie in the detail image. Cutoffs and the base axis ranges stay fixed. Clicking a gate card selects matching cells in the current view. The scope button requires centroid columns and appears as a frame icon in small windows.

**Applying a gate still classifies every row.** The gate manager, tissue overlays, CSV write-back and **All cells** export cover the full dataset. Selected IDs persist as you move. To export a local population, click its gate card after positioning the image and use **CSV** in the tab bar. Click **Visible cells** to return to the entire dataset.

**Adjust contrast.** Click the half-circle beside a channel or the Focus gain control. Set black and white levels on the 0–255 display scale. Gamma above 1 brightens midtones. **Auto 1–99%** samples the channel across the image, sets the black and white points to its 1st and 99th percentiles, and restores gamma to 1. It falls back to the sampled minimum and maximum if the percentiles coincide. A uniform sample leaves settings unchanged. Adjustments precede tint and gain, follow the channel across groups, and affect both image panes without changing measurements or gates. Use **Reset** inside the editor for that channel or **Reset view** for all channels and plot ranges.

## Read the image and plots

**Sidebar (B)** hides or restores the controls on the right. Both the image and the active plot expand, keeping your current region, thresholds and selection. **F** hides the sidebar and data drawer together.

**Plot layout.** On wide screens, **Gates**, **UMAP** and **Scatter** open a tall plot on the left, with the detail image on the right and the controls below it. Drag the vertical divider to adjust the plot width. On smaller windows, the controls and plot move below the image. Hide the sidebar with **B** to reclaim space.

**Split view (V)** starts on. The overview sits above the histogram or scatter plot. Its title, channel group and navigation hint float over the image. You can pan and zoom through these labels. Drag the horizontal divider down for a larger overview or up for more Y-axis space. Press **V** for a full-height plot and again to restore the overview. In **Cells** and in compact windows, the overview sits beside the detail image.

**Swap X and Y.** Click **X ⇄ Y** above the plot in **Scatter** or **Gates → 2D**. Clear **Lock X reference** first if it is checked. Each marker keeps its cutoff, comparison and scale. In **Focus Y**, the new Y marker appears in grayscale. Swapping keeps selected IDs and existing gate column names intact. Click again to return to the original axes.

**Navigation.** The overview stays unrotated. The mint outline tracks the detail view as you pan, zoom or rotate. Click or drag in the overview to move the detail view, or scroll over a location to zoom there. Both panes show the same channels, focus gain, segmentation, gate preview, filters, opacity and selection. **G** isolates the same grayscale marker in both panes. **M** hides overlays in both panes. The overview samples masks at the displayed scale, so zoom into the detail view to inspect small cells.

**Resize the workspace.** Drag a separator to adjust the sidebar, overview, image, plot, data drawer, controls or counts. Each layout keeps its sizes for the current session. Use the arrow keys on a focused divider to adjust it. Double-click or press Enter to reset that divider.

**Reset view** in the top bar restores the opening waypoint and channels, mask and opacity, sidebar, split view and all divider positions. It keeps the current analysis tab, selected IDs, draft cutoffs, applied gates and locks.

**Gate summaries.** The compact controls below the image show percentages first, with a cell count on each 1D or 2D card. Click **% ⇄ #** next to **Gates** to emphasize counts instead. Click any card to select those cells.

**Point density.** Scatter and 2D Gates color nearby measurements on a Jet-style scale from blue (sparse) through cyan, green and yellow to red (dense). Colors reflect local density relative to the current plot, so inspect counts for comparisons across samples. In Scatter, choose **Table color** to use the sidebar palette. Click or brush the original points for selection. Scatter hides gate lines in both color modes. Open **Gates** to see and adjust the cutoffs.

**Tissue density.** Click **Density** above the image to trace positive cells in 1D or double-positive cells in 2D. Under **Segmentation → Contours**, choose **5**, **10** (default), **15** or **20** levels. Both image panes draw the same white lines relative to the peak smoothed density of cell centers across the whole image. Hover over the control to see the percentages. Five restores the original levels. Reset view restores ten. Zooming preserves the levels. Changing the cutoff recalculates them. Use **Opacity** to adjust the lines. These relative levels describe clustering within a gate. Use the summary cards to compare population sizes.

**Enter natural logs.** Gates and Scatter start on **ln(x)**. The X and Y fields, histogram, scatter axes, Auto suggestions and Gate manager all use natural logarithms. For example, an intensity of 1,500 appears as **7.31322**. The editor keeps the precise boundary when it shortens the displayed value. **Raw ticks** shows original measurements on the axes only. The v1 API and `gates.json` retain their [existing units](API.md#reuse-a-set-of-thresholds) so older scripts and saved gates produce the same calls.

**Zero and negative values.** The ln(x) plot includes positive measurements only. All finite measurements in the current analysis scope participate in gate counts. For example, 15 ECAD zeros are absent from the CD45 × ECAD ln plot but included in the quadrant counts. Select **ln(1+x)** to use a signed natural log, `sign(x) × ln(1 + |x|)`, in the plot and its cutoff field. The compact label **ln+** identifies that field.

**Fit and Full.** When a sparse tail stretches either axis in **Gates → 2D**, **Fit** hides off-range points and reports how many are hidden. Choose **Full** below the plot to see them at their measured positions. The toggle also works during CyCIF batch review, where the axes use ln(x+5). Neither view changes the cutoffs, counts, odds ratio or exported calls. Histograms and Scatter still place outliers at the edges of fitted log axes.

**Gate RGB.** In 2D Gates the viewer builds a temporary group automatically. DNA is blue, X is green and Y is red. **Image only** reveals the three channels without overlays. Both panes follow swaps and marker changes, including batch review. Turn **Gate RGB** off in Channels or choose a story group to restore your own mix. The story group still determines linked columns. If an axis has no separate image plane the viewer shows the story group. If only the DNA plane is unavailable the two markers remain visible.

**Grayscale focus.** In Gates, **G** isolates X for 1D or Y for 2D. In 2D, entering focus from **All calls** shows Y+ cells, including double positives. Change **Show** to see other populations. Use the arrow keys to step through Y markers with X as the reference. Focus gain is independent of the channel group. Focus needs a matching, individually available image channel. A pre-rendered RGB composite cannot separate its markers.

**Tissue overlay.** In the **Gates** image view, brighter contours and subdued negatives distinguish the gate populations. Use **Segmentation → Show** to switch between **All calls** and **Positive only** in 1D. In 2D, choose **All calls**, **Any positive**, the X+ or Y+ population, or **Double positive**. X+ and Y+ each include double-positive cells. This filters the overlay only. Existing selections, counts and exported calls stay unchanged. Click a quadrant or population to change the selection. After adjusting a cutoff, select again to refresh the selected IDs.

**Gating across groups.** The X and Y menus in **Gates** include every eligible numeric measurement, even when the corresponding image channel is hidden or absent. The cell identifier, centroid coordinates and existing binary calls are excluded. **Scatter** offers all numeric measurements. Changing channel groups, visibility, waypoints or **Link data** preserves your axes and draft thresholds. In 2D, lock X and use the arrow keys to review Y targets across groups.

Try **Myeloid** with X = **ln(CD11B) ≥ 7.090077** and Y = **ln(ECAD) ≥ 7.31322**. Both demo stories give 2,400 double-positive cells. **Focus Y** displays ECAD without changing the Myeloid mix. The optional AND column is **CD11BpECADp**.

**Linked measurements.** In **Cells**, switch channel groups. **Link data** follows active markers and their calls. Pairs appear when both markers are active. Turn linking off to see all measurements. Choose **Group gates** to mix positive markers in channel colors, or **Group intensity** to mix their normalized measurements.

## Compare automatic gates

In **Gates**, choose **Compare** next to **Gate manager**. In 1D, compare cutoffs for X. In 2D, set the X reference first. The table keeps X fixed so you can compare Y cutoffs, the percentage gated, the two conditional rates and the odds ratio. Choose **Preview** on any available row to see the calls on the tissue. You can also select a method beside **Auto** and click **Auto**. Both paths create drafts. Inspect **Focus Y** before applying.

| Method | How it estimates a cutoff |
| --- | --- |
| Density peak | Fits a smoothed density to the target, using the selected plot scale. The peak bound starts at 5%. |
| Gaussian mixture | Fits two Gaussian components on the selected scale. Uses the crossing of their weighted densities between the two means. Weak or overlapping fits can give no suggestion. |
| Negative reference | In 2D, choose a group expected to be negative for Y. The settings button beside Auto lets you choose X+ (default) or X−. Use the raw Y percentile (default 99th) or median of ln(Y) + k × 1.4826 × MAD of ln(Y) (default k = 3). MAD uses positive values. Use only with a suitable reference. |
| Conditional peak | Fits the Y density peak **within the X+ parent**. The editor shows the Y+ fraction inside that parent. For CD3 → CD8, select **Save ++** to include a **CD3pCD8p** column for the child population. **CD8p** still applies to the whole table. |
| Co-expression and mutual exclusion | Seek a higher or lower fraction of Y+ in X+ than X−, respectively. Detect relationship chooses the stronger direction. |

**Stability** is a repeatability check. Each method refits on 12 deterministic resamples with replacement, each using up to 2,500 observations from its estimation sample. The score counts refits that agree with the original cutoff on at least 98% of binary calls in a common target sample of up to 50,000 eligible cells. Failed fits count as misses. A rare positive population can yield high agreement even when the cutoff moves. Use the score alongside reference controls and tissue review.

**Odds ratio (OR)** compares the odds of Y positivity in X+ versus X−. It equals (double positive × double negative) / (X only × Y only), excluding missing pairs. An OR above 1 indicates enrichment and below 1 indicates depletion at those cutoffs. A zero denominator gives ∞ when the numerator is positive. A dash indicates an undefined ratio. No pseudocount is added. The plot uses the current scope and draft. **Gate manager** shows the full-table OR for applied pair rules. A cutoff optimized for separation can magnify the apparent association. Treat this as a descriptive measure.

See the [Exemplar-001 comparison](demo/README.md#compare-ecad-cutoffs) for a worked example.

## Set and review gates

- **1D** creates a column named for the original marker plus `p`. The default comparison is ≥. Select `>` for a strict cutoff. **2D** uses two independent single-marker gates and an optional AND column. Positive is 1, negative is 0, and a missing input leaves the call blank. Every applied gate covers the entire table, including hidden and unselected rows.
- **Plot scales.** Raw and asinh change plot spacing while leaving positive cutoffs in ln(x). The editor uses signed ln(1+x) for nonpositive boundaries. **CyCIF** takes a natural-log cutoff and calls `value > exp(cutoff)`, following `CycIF_setgate`. The plot and independent peak estimate use ln(value + 3) in 1D and ln(value + 5) in 2D. The plotted line marks the actual decision boundary.
- **Relationship-based 2D Auto** keeps the current X reference fixed and suggests a cutoff for Y. Set X first, then choose **Detect relationship** (default), **Co-expression** or **Mutual exclusion** beside **Auto**. Click **Auto**. Compare the percentages of Y+ cells in X+ and X− above the plot, then check the tissue in **Focus Y**. Click **Apply gates** to accept or use the curved arrow to discard the draft. Changing the menu alone leaves both cutoffs unchanged. Protected Y gates stay protected.
- **How the suggestion works.** The viewer compares up to 50,000 paired measurements in the current scope. It searches between distinct Y values for the largest difference in Y+ rates between X+ and X−. Co-expression favors a higher rate in X+, exclusion favors a lower rate and Detect considers either direction. The estimate includes finite zeros by default. Fewer than 20 cells in either X group or weak separation leaves the cutoffs unchanged. The suggested contrast is a heuristic calculated on the same cells used to choose the cutoff. Review it against the tissue and appropriate controls. See the [worked examples](demo/README.md#try-2d-auto).
- **1D Density peak and Independent peaks** suggest a starting point for each editable axis using a Gaussian density estimate on up to 50,000 observations. It approximates MATLAB’s `findgate3` by reflecting the left density crossing about the dominant peak, with a cap halfway to the upper grid limit. Settings adjust the default 5% peak bound and optionally exclude zero-containing rows for estimation. Review suggestions before applying them. Sampling and bandwidth can produce different values from MATLAB.
- **Gate manager** reviews single and paired gates across groups. Use **Approve** to track review, **Lock** to prevent changes to a rule or its inputs, and **Undo** or **Redo** for session edits. Use **Lock X** in 2D to hold the reference axis while stepping through Y markers. Arrow keys step between markers. Enter applies and advances.
- **Reuse applied thresholds** with `gates.json` for the full rules, locks and review status. **Save gateTable.csv** exports the applied single-marker cutoffs for one slide. **Apply gates → Load gates** replaces the current list in memory. For wide tables, select the slide and check the units before applying. Use JSON for pairs, mixed units or strict raw comparisons.

## Save calls to your CSV

In **Apply gates**, **Save CSV** (Ctrl+S) reviews applied columns before updating the whole table. With added data attached, choose **Save As** for a merged copy. Imported binary columns are protected by default. Choose **Gate manager → Allow replacement** only for the calls you intend to recalculate. Reapply dependent pairs when changing one of their inputs. Removing a session rule leaves earlier columns on disk. Save threshold definitions separately to edit them later.

- **Launch with a table path** to update a writable local UTF-8 CSV or TSV. Choose **Update CSV**. The local bridge matches IDs, checks for changed files, verifies a staged copy and creates a separate `.bak` beside the original before replacing it.
- **Open files in the browser** using **Files → Open files**. In the save dialog select **Choose folder & update** and grant access to the containing folder in Edge or Chrome. The viewer checks the file and saves a backup in that folder.
- **Download a copy** with **Save As** or **All cells** for bundled demos, tables replaced in memory, or when folder access is unavailable. The **CSV** button by the selected count exports just the selection. Both exports include hidden measurements and applied calls.

To try direct write-back safely, run this PowerShell example from the extracted Windows folder. It creates a separate working table.

```powershell
$table = ".\Exemplar-$(New-Guid).csv"
Copy-Item .\demo\quantification.csv $table -ErrorAction Stop
.\MosaicData.exe .\demo\Exemplar-001-4x.html --mask .\demo\cell.ome.tif --nuclei .\demo\nuclei.ome.tif --table $table
```

## Open your own files

| Layer | Accepted inputs |
| --- | --- |
| Image | Self-contained Mosaic HTML, single-image Mosaic or Minerva ZIP with exhibit.json and tiles, unsigned 8/16-bit grayscale TIFF or OME-TIFF channels, single-page RGB TIFF, PNG or JPEG |
| Cell and nuclear masks | Single-channel integer TIFF, BigTIFF or grayscale PNG. Zero is background. Sparse labels up to 4,294,967,295 work in 32-bit TIFF. |
| Measurements | UTF-8 CSV or TSV up to 256 MiB. Use a unique positive integer key such as CellID, ObjectNumber, Label, ObjectID or ID, or specify the ID column. X_centroid and Y_centroid enable navigation. |

Use masks and a table from the **same segmentation run**. Labels join by ID. Channel names first match exact headers, then unique matches ignoring case, spaces, underscores, hyphens and periods. CD3 and CD3e are distinct.

**Low-resolution stories** share the original mask coordinate system. Leave **Mask bounds** blank for a full field. The viewer reads MosaicRegion and MosaicDownsample or infers scales from matching aspect ratios. For crops enter `x y width height` in original mask pixels. A 2,000 × 1,200 crop starting at (1,000, 600) uses `1000 600 2000 1200`. Coordinates start at (0, 0) in the top left, with X right and Y down. Subtract one from MATLAB column and row indices. Inspect several distant boundaries to check alignment. The viewer cannot correct tissue deformation.

Drag to pan, scroll to zoom and Shift-click to toggle cells. Press **0** to fit, **M** for the image alone or **F** to expand it. In **Scatter**, drag a rectangle to select cells. End the session with the information button or Ctrl+C in the console.

## Connect analysis scripts

Start in the extracted project folder. Each client can launch a session or attach through **API → Copy session URL**. Keep that address private and use one viewer tab per session.

| Client | Start the example | Get selected IDs |
| --- | --- | --- |
| [MATLAB](matlab/README.md) | `addpath('matlab')` then `exampleMosaicData` | `viewSession.getSelection()` |
| [Python](python/README.md) | `python -i python/example.py` | `v.get_selection()` |
| [R](R/README.md) | `source("R/example.R")` | `v$getSelection()` |

For the [interactive Python demo](python/README.md#run-the-jupyter-notebook), use a local Python 3.10+ environment. The notebook opens its own viewer, adds a CD45 percentile and precomputed UMAP coordinates, and checks the selected cell IDs against pandas.

This research prototype displays one field at a time, using the first OME image, one Z plane and one time point. Use complete, standard ZIPs with fewer than 65,535 entries. Linked HTML, ZIP64 and remote tiles are unsupported. Performance depends on memory, image tiling and disk speed.

See the [API and project layout](API.md), [validation and build instructions](TESTING.md), [Exemplar-001 provenance](demo/README.md) and [Windows launcher guide](launcher/README.md).

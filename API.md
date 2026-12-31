# Mosaic Data session API v1

A session represents one active field, one browser viewer and any number of analysis clients on the same computer. A local Python process connects them over HTTP with UTF-8 JSON. A desktop client can launch the process, and another program can attach to its private URL. No external server or account is involved.

For a working Python example, [watch the Jupyter tutorial](https://jrlin1001.github.io/mosaic-data/#python) or [run the Exemplar-001 notebook](python/README.md#run-the-jupyter-notebook). It sends gate definitions, verifies selected IDs and reads a tissue region back into pandas.

## Share the synthetic session

The default Exemplar-001 preview starts with the editable rule `CD45 ≥ 1500`. To try the CD3 examples below, launch with `--synthetic` or choose **Files → Synthetic gates**, then use **API → Copy session URL**. Replace `URL` in these examples with that same address. Start from the project root. These are three ways to work on a single synthetic field.

In MATLAB, define the two thresholds and display their combined gate colors.

```matlab
addpath('matlab')
v = mosaicData.attach('URL');
gates = struct('marker', {'CD3', 'CD8'}, 'threshold', {0.5, 0.5});
v.command('group', 'T cells', 'linkGroup', true, 'gates', gates, 'colorBy', '@group/gates');
```

After the gates appear, use Python to select the CD3-positive population.

```python
import sys, time
sys.path.insert(0, 'python')
from mosaicdata import Viewer
v = Viewer.attach('URL')
change = v.command(selectGate='CD3p')
for _ in range(150):
    state = v.state()
    if state['applied'] >= change['revision']:
        if state['error']:
            raise RuntimeError(state['error'])
        break
    time.sleep(.1)
else:
    raise TimeoutError('Check that the viewer is open')
print(state['dataset']['gateCounts']['CD3p'])
print(len(v.get_selection()))  # 164
```

Read the corresponding rows in R, then change the channel group.

```r
source("R/mosaicdata.R")
v <- mosaicData(url = "URL")
cells <- read.csv("demo/synthetic/cells.csv", check.names = FALSE)
selected <- cells[cells$CellID %in% v$getSelection(), ]
v$command(group = "Epithelium")
```

A script can also launch and own a session. Closing an attached handle detaches just that client. Closing the owner stops the session. Keep the URL private and local.

## Linked data, UMAP, t-SNE and ROI selections

The MATLAB, Python and R clients read selections from Compare, tissue regions, UMAP and t-SNE through the same `ids` field and selection endpoint. Selecting IDs from a script also highlights those cells on the tissue and any plotted points.

| Read-only state field | Example after attaching the bundled UMAP, loading a region and labeling clusters |
| --- | --- |
| `state.dataset.joined` | `{"columns":["UMAP1","UMAP2","Cluster"],"matched":10991,"missing":0,"extra":0}` |
| `state.dataset.umap` | `["UMAP1","UMAP2"]` |
| `state.dataset.tsne` | `null` |
| `state.dataset.rois` | `[{"key":"roi-1","name":"Core","type":"polygon","category":"Mixed","layer":"Marker fields","color":"#ffcf59","waypoint":2,"count":48,"checked":true,"area":1200,"qcRole":"annotation"}]` |
| `state.dataset.qc` | `null` until a check is active, then full-slide counts and settings |
| `state.dataset.roiScope` | `true` after **Analyze checked** |
| `state.dataset.clusterAnnotation` | `{"source":"Cluster","column":"ClusterAnnotation","labels":2}` |

The join summary counts matching IDs, base cells without a match and extra IDs in the chosen slide. It is `null` without an attachment. Each map field lists its detected numeric coordinates or `null` if the pair is unavailable, regardless of the active tab. Both methods support 1/2, 0/1 or X/Y suffixes, for example `UMAP1/UMAP2`, `t-SNE_0/t-SNE_1` and `X_tsne_X/X_tsne_Y`. Send precomputed coordinates.

`rois` lists all loaded and drawn shapes, or `[]` when none exist. A session key survives renaming. `waypoint` follows the one-based ROI file convention. Rectangles (`box`), ellipses and polygons report area in **square story pixels**. The same area spans fewer story pixels in the 4× preview. Points, lines and polylines have `area: null` and `count: 0`. The API omits vertices and authors. Use **Export checked** in the region manager to share geometry.

`roiScope` reports whether **Analyze checked** limits the interactive table, plots, UMAP, gate counts and automatic estimates to the checked areas. The API's applied gate counts and CSV updates still cover the full table. Each region's `count` includes cells shared with other regions. Choose **Select union** to read the distinct IDs through the selection endpoint. **Membership CSV** saves every cell ID with a 0/1 column per checked area.

**Quality control.** `dataset.rois[].qcRole` is `annotation`, `include` or `exclude`. An active `dataset.qc` reports the current `filter`, full-slide `pass`, `fail` and `review` counts, per-rule `counts`, `enabled`, `limits` and `cycleMissing`. Rule counts include missing values and may overlap. QC uses original measurements before display scaling. A click on a QC count selects those IDs through the normal selection endpoint. Choosing a gallery tile selects and centers that cell. QC filters are local analysis controls. Programmatic gate results and writes include all rows.

`clusterAnnotation` is `null` until the user applies [cluster labels](README.md#compare-regions-and-clusters). `labels` counts renamed source groups, so assigning two clusters the same name counts as two edits. Use `column` as the exact `colorBy` name. The viewer chooses a free name if the table already contains `ClusterAnnotation`. Use **Annotate → Export CSV** for the cell-level mapping. These state fields are read-only in API v1.

To provide an embedding from a script, include the coordinates and annotations in the full measurement table. The [Add data](README.md#link-cell-data-and-umap) join runs in the viewer. Use `colorBy` with the exact added field name, for example `Cluster`. Export a merged CSV before replacing the table or closing the session. Save edited ROI geometry before changing tables. A replacement clears the attachment and session labels. Direct CSV updates are disabled while data is attached.

## Gate commands

The synthetic example accepts the following combined command.

```json
{
  "group": "T cells",
  "linkGroup": true,
  "gates": [
    {"marker": "CD3", "threshold": 0.5},
    {"marker": "CD8", "threshold": 0.5}
  ],
  "colorBy": "@group/gates",
  "selectGate": "CD3p"
}
```

| Field | Behavior |
| --- | --- |
| group | Exact name in dataset.groupNames. Sets the channel mix and colors. An explicit channels list in the same command overrides visibility. |
| linkGroup | Boolean. Follow active channels in the table and inspector. Gates and Scatter keep their measurement choices and axes independently of this setting. Defaults to true. |
| gates | Replace the complete list of session rules. Each entry defines a single gate or a double-positive pair. An empty array clears derived gates. Locked definitions must remain unchanged. |
| selectGate | Use CD3p or CD3p=1 for positives and CD3p=0 for negatives. Replaces the selection once after the browser applies the rules. Do not combine with ids. |
| colorBy | Use an exact measurement or gate column, @group/intensity for an intensity mix or @group/gates for an additive positive-marker mix. |

### Single and paired gates

Send this command to either Exemplar-001 story to select the 510 double-positive cells.

```json
{
  "group": "Tissue",
  "gates": [
    {"marker": "CD45", "threshold": 1500},
    {"marker": "ECAD", "threshold": 1500, "scale": "asinh", "op": ">="},
    {"pair": ["CD45", "ECAD"]}
  ],
  "colorBy": "CD45pECADp",
  "selectGate": "CD45pECADp"
}
```

| Rule | Interpretation |
| --- | --- |
| `marker`, `threshold` | Exact source measurement name and a finite number. The output appends `p`. Defaults to `raw` and `>=`. |
| `scale`, `op` | For `raw`, `ln`, `log10` and `asinh`, supply a cutoff in measurement units. Choose `>=` or `>`. With `cycif`, supply a natural-log cutoff. The only comparison is strict `measurement > exp(threshold)`. |
| `pair` | Two distinct marker names in X, Y order. Each requires a single rule in the same list or a supplied binary column with the exact output name. The output concatenates the names of those calls and computes their AND. Pair rules take no scale, operator or threshold. |
| `replace` | Optional boolean on either rule. Use `true` only to recalculate a matching, unambiguous binary input in the session. This does not authorize a disk save. |

The v1.8.1 viewer starts on **ln(x)**. In the viewer, the CD45 threshold for intensity 1,500 is ln(1500), displayed as 7.31322. In the **v1 API** and **gates.json**, keep sending `{"marker":"CD45","threshold":1500}`. Legacy `log10` rules display on the ln axis with their original calls. The optional signed ln(1+x) plot and cutoff field use `sign(x) × ln(1 + |x|)` to include zero and negative measurements. The default ln view plots positive values and uses all finite measurements to classify cells.

The inspector toggle, contour level count, scatter zoom, visible-cell filter and contrast controls are browser display settings. Compare, resampling scores, odds ratios and automatic fitting run in the viewer. Conditional peak estimates Y inside X+ and uses the existing AND pair for the child population. A saved gate stores the resulting threshold. Changing X after estimation updates pair membership and leaves the Y cutoff fixed until another estimate or manual edit. The API receives the usual single-marker and optional pair rules only after Apply gates. The v1 schema and threshold units are unchanged. Hover leaves `ids` and `viewport` unchanged. The visible-cell filter uses the registered centroid and the actual rotated detail viewport. Applied rules, API gate counts and CSV writes cover the full table. Use `ids` to read a local population selected with a gate card.

The browser reports `state.dataset.splitView` and `state.dataset.sidebarVisible` as booleans. Split view starts enabled. The API's `viewport` always refers to the detail view in original mask coordinates. Panning in the overview updates this same viewport. Changing the layout, grayscale focus or tissue filter preserves gates, counts and selected IDs.

Each rule creates one output. New columns append in definition order after the source columns. Replacements keep their existing positions. Defining two marker thresholds does not create an AND rule. Request the pair explicitly to use it with `selectGate`. All rows are classified, regardless of the viewport or selection. A missing input yields a blank call, excluded from positive and negative selections and all quadrants. `selectGate="CD45pECADp=0"` selects **all three** measured quadrants other than double-positive. To select only double-negatives, use the − − button in the 2D editor or send explicit IDs.

Wait for the browser to apply the revision, then inspect `state.gates`, `state.dataset.binaryColumns` and `state.dataset.gateCounts`. Counts per output include `positive`, `negative` and `missing`. The browser also reports `group`, `linkGroup`, `dataset.groupColumns` and `dataset.unmatchedChannels`. While Focus is active, `state.dataset.focusChannel` reports the grayscale image channel (X in 1D or Y in 2D). Otherwise it is `null`. During a 2D Gate RGB preview, `state.dataset.gateChannels` reports visible planes, for example `[{"name":"DNA_6","color":"#0000ff","role":"DNA"},{"name":"CD45","color":"#00ff00","role":"X"},{"name":"ECAD","color":"#ff0000","role":"Y"}]`. It returns `null` outside this preview, including in grayscale Focus. The `state.channels` array still describes the underlying story group. The selection endpoint returns IDs only.

### Persistence and limits

- Gate commands replace the full rule list in memory. Keep locked gates unchanged or unlock them in **Gate manager** first. An imported call has no known threshold. Explicitly include a replacement pair if a supplied double-positive column should be recalculated too.
- Replacing the table with `POST table` resets locks and keeps only compatible user rules. Replacement permissions do not carry over to the new source. A different measurement table needs its own calibration.
- The public v1 clients support defining gates, retrieving counts and selecting cells through an open viewer. Automatic estimation, manager review, threshold-file exchange and confirmed CSV write-back use the viewer UI. Pass your table as a writable local file path at launch to enable **Save CSV**. In-memory updates and bundled examples support separate exports. For the full workflow see [Save calls to your CSV](README.md#save-calls-to-your-csv).
- Bridge write-back checks that the original file is unchanged, validates a complete set of unique positive uint32 IDs and creates a neighboring backup. Limits are 2,000,000 IDs, a 256 MiB JSON request and a 256 MiB resulting table. Use a regular local CSV or TSV with write access to the file and its directory. Linked files are excluded for the launch path. For files picked in the viewer, the request also contains the source text, so a large file may fit the viewer but exceed the combined request limit.

### Reuse a set of thresholds

The [Record only workflow](README.md#record-a-batch-of-gates) runs in the viewer. Recording, skipping and exporting cutoffs leave `state.gates`, binary columns and gate counts unchanged. Applying selected recordings merges those rules into the active session. A client sending `command.gates` still replaces the entire rule list. The MATLAB, Python and R clients use the same v1 API.

In **Gate manager → Apply gates**, **Save gates.json** writes a versioned object with `gates`, `approved` and `locks`. Single rules use their marker names as review keys. Pairs use their complete output names. The viewer also accepts a bare list of rules. Loading a file uses the current table’s replacement permissions. To send rules through the API, pass just the `gates` array, stripping any `replace` flags unless you intend to replace matching calls.

**Save gateTable.csv** exports one slide with natural-log cutoffs for the applied single-marker gates. The default comparison is inclusive. CyCIF tables use a strict comparison. Use JSON for mixed operators, nonpositive intensity boundaries or exact numeric round trips. A multi-slide input may look like this.

```csv
slideName,CD45,ECAD
slide-A,7.313220387090301,7.313220387090301
slide-B,7.495541943884256,7.3777589082278725
```

Use **Load gates**, select a row by slide name and choose the cutoff units. This example uses **ln(x) ≥ gate**. For old measurement tables choose **Raw · x ≥ gate**. For strict CyCIF natural-log tables choose **CyCIF · ln(x) > gate**. Wide tables omit unit metadata, pairs, review status and per-marker operators. Blank and NaN cutoff cells are skipped. **Apply gates → Load gates** replaces the rule set on one active field. Use the manager’s Undo action to restore the prior set.

**Record only** uses the same wide layout for CSV and XLSX. Exported values are natural logs, including after a Raw import. When converting a table row to v1 rules, pass a strict CyCIF cutoff as `{"marker":"CD45","threshold":7.125,"scale":"cycif","op":">"}`. For inclusive ln tables, convert the cutoff to the original intensity first. For example, 7.313220387090301 corresponds to `{"marker":"CD45","threshold":1500}`.

Gate files must be smaller than 8 MiB. For XLSX, use a macro-free workbook with a **Gating** worksheet or a single sheet. The gate sheet accepts values only and up to 250,000 cells. Workbook limits include 32 MB expanded and 12 MB per part. The viewer defaults to CyCIF for XLSX and all Record only imports, and to inclusive ln for CSV under Apply gates.

## Other languages

Use the session URL including the trailing slash as the base. Append the route directly, keeping the token in the path. Send POST bodies with `Content-Type: application/json`.

| Method | Route | Request or result |
| --- | --- | --- |
| GET | version | Returns version and apiVersion. Check for apiVersion 1. |
| GET | state | Returns ready, revision, applied, error, current display fields, ids and dataset. |
| GET | selection | Returns `{"ids":[2191,2221]}` for this example. |
| POST | selection | Send `{"ids":[2191,2221]}` to replace the selection. Send an empty array to clear it. |
| POST | command | Send one or more display fields as a JSON object. |
| POST | table | Send `{"csv":"CellID,Score\n2191,0.55\n2221,0.92\n"}` with the complete replacement table. It remains in memory. |
| POST | close | Send `{}` to end the session for all clients. |

For either resolution of Exemplar-001, the following command displays CD45 measurements.

```json
{
  "ids": [2191, 2221],
  "mask": "cell",
  "mode": "both",
  "colorBy": "CD45",
  "opacity": 0.65,
  "channels": ["DNA_6", "ECAD", "CD45"],
  "viewport": [756, 1114, 400, 300]
}
```

| Field | Values |
| --- | --- |
| ids | Array of whole label IDs, 1 to 4,294,967,295. Duplicates are collapsed. |
| colorBy | Exact table column or an empty string for uniform color. |
| mask | `cell` or `nucleus` if available. The active table is independent of this choice. |
| mode | `outline`, `fill`, `both` or `center`. The last needs centroid columns. |
| opacity | Number from 0 to 1, applied to the nearest percent. |
| visible, imageOnly | Booleans. Hiding the segmentation retains selection highlights. Image-only mode hides those as well. |
| channels | Array of exact channel names. See dataset.channelNames. |
| waypoint | Zero-based index into dataset.waypoints. Sets camera, orientation and channel group. |
| viewport | Request a rectangle [x, y, width, height] in original label pixels. The camera fits it to the window. State reports the visible bounding box clipped to the field. |
| zoomTo | Array of IDs to center or frame. At least one must have a centroid inside the displayed field. |

The bridge accepts commands before a browser connects. Each accepted command returns `ok` and a `revision`. Selection changes from a script are available immediately. Browser changes propagate asynchronously. Wait for `ready` and `applied >= revision`, and check `error` before using a browser result. These fields describe applied settings. Tiles may still be drawing. HTTP 400 signals an invalid command. Dataset-specific errors appear in state.error after the browser processes the command.

The viewer polls for changes, normally about four times per second and less often when hidden. It combines queued changes, keeping the most recent value per field. For separate navigation commands only the latest target is retained. Use one call for related changes. Wait between commands if you need an intermediate state. Exchanging a table replaces every row. Include the original columns and key when adding measurements. Large POST requests are limited to 256 MiB for tables and write-back, and 32 MiB otherwise.

## Start without a client library

Run `python bridge.py --config session.json --ready ready.json` in the extracted folder. On Windows the executable takes the same options. Use a fresh private directory for those two files and absolute input paths for portability. The ready file appears atomically with `url` or `error`. When using `--ready`, open the returned URL in the system browser yourself. A minimal example config, using paths relative to the working directory, follows.

```json
{
  "story": "demo/Exemplar-001-4x.html",
  "mask": "demo/cell.ome.tif",
  "nuclei": "demo/nuclei.ome.tif",
  "table": "demo/quantification.csv",
  "idColumn": "CellID",
  "colorBy": "CD45"
}
```

Only story is required. If the story shows a crop, add `bounds` as four integers in the same coordinate frame as viewport. An owning script should close the session and clean up any temporary inputs. Start a new session when changing acquisition files from a script.

## Extending the project

| File | Responsibility |
| --- | --- |
| bridge.py | Launch and session lifecycle, local byte ranges, command validation and state. No third-party dependencies. |
| src/sources.js | Image formats, display tiles, channel groups and waypoints. Add an image reader behind MosaicSources.open. |
| src/mask-reader.js | Integer-label decoding. A reader supplies dimensions and an asynchronous read(x, y, width, height, step) returning row-major labels. |
| src/data.js | Bounds and coordinate transforms, table parsing and palettes. |
| src/join.js | Preview matches, choose fields and attach one table by slide and cell ID. |
| src/embedding.js | Detect UMAP and t-SNE axes, set their linear range and choose an annotation. |
| src/qc-math.js, src/qc.js | Estimate slide ranges, flag cells and filter linked views. |
| src/gallery.js | Render image crops and registered outlines and navigate by cell ID. |
| src/roi.js | Draw, manage and exchange regions, summarize cells and export memberships. |
| src/roi-story.js | Read annotations embedded in Mosaic Viewer and Slideport waypoints. |
| src/roi-geometry.js | Register outlines and determine cell membership from centroids. |
| src/roi-exchange.js | Read and write Mosaic CSV, GeoJSON and QuPath annotation GeoJSON. |
| src/compare.js | Link heatmap groups and markers to the selection, histogram and ranking. |
| src/compare-stats.js | Compute marker medians, positive fractions, histogram bins and KS distances. |
| src/annotations.js | Edit cluster labels, add a session column and export cell-level labels. |
| src/overview.js | Synchronized whole-image view and detail locator. The two image panes share the same display settings and ID selection. |
| src/hover.js | Linked cursor, spatial lookup of displayed scatter points and floating cell inspector. |
| src/contrast.js | Per-channel contrast controls and display settings shared by detail, overview and Focus. |
| src/density.js | Relative density colors in Scatter and 2D Gates, plus spatial contour paths for both tissue views. Display smoothing leaves classification and hit testing unchanged. |
| src/gate-math.js | Scale transforms, threshold units, sampling, peak estimation and paired Y cutoff suggestions. |
| src/gate-mixture.js | Two-component Gaussian mixture fitting and crossing checks. |
| src/gate-analysis.js | Estimation samples, conditional and reference gates, stability and odds ratios. |
| src/gate-compare.js | Comparison table and draft selection. |
| src/gates.js | Matching, single and paired calls, summary counts and palettes. |
| src/workbench.js | Interactive histogram, two-axis density plot, cutoff preview and selection. |
| src/manager.js | Review, locking, undo and portable rule files. |
| src/gate-ledger.js | Slide and marker cutoffs, unit conversion, CSV export and edit history. |
| src/gate-book.js | Read and write XLSX gate tables locally, preserving the other worksheets. |
| src/gate-records.js | Record only controls, reference and target review order, and transfer of selected gates. |
| src/csv.js and writeback.py | Save review, browser folder access and guarded updates to the launch table. |
| src/overlay.js | Label tile cache, contours, fills and full-resolution picking. |
| src/app.js | One shared selection, camera, table, plot and session synchronization. |
| matlab, python, R | Small clients using the same API. Additional clients need no changes to the renderer. |

The routes changes, report, updated, compose and writeback are internal to the browser protocol. Keep additive extensions backward compatible and change apiVersion for breaking changes.

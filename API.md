# Mosaic Data session API v1

A session represents one active field, one browser viewer and any number of analysis clients on the same computer. A local Python process connects them over HTTP with UTF-8 JSON. A desktop client can launch the process, and another program can attach to its private URL. No external server or account is involved.

## Share a session

Launch the example with **MosaicData.exe**. Use **API → Copy session URL**. In each example replace `URL` with that same address. Run these from the extracted project folder.

In MATLAB, select two cells and color the mask by intensity.

```matlab
addpath('matlab')
v = mosaicData.attach('URL');
v.command('ids', [2191 2221], 'colorBy', 'CD45', 'mode', 'fill');
v.zoomTo([2191 2221])
```

In Python, check those IDs and switch to the nuclear boundaries.

```python
import sys
sys.path.insert(0, 'python')
from mosaicdata import Viewer
v = Viewer.attach('URL')
print(v.get_selection())
v.command(mask='nucleus', mode='outline', opacity=0.9)
```

In R, add a column to the complete example table, then read the selection.

```r
source("R/mosaicdata.R")
v <- mosaicData(url = "URL")
cells <- read.csv("demo/quantification.csv", check.names = FALSE)
cells$LogCD45 <- log1p(cells$CD45)
v$updateTable(cells)
v$colorBy("LogCD45")
cells[cells$CellID %in% v$getSelection(), ]
```

You can also start the session in any client. The launching client owns its server. Closing an attached handle only detaches that client. The session URL gives access to the input files and commands. Keep it private and local.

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

Example command for either resolution of Exemplar-001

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

The viewer polls for changes, normally about four times per second and less often when hidden. It combines queued changes, keeping the most recent value per field. For separate navigation commands only the latest target is retained. Use one call for related changes. Wait between commands if you need an intermediate state. Exchanging a table replaces every row. Include the original columns and key when adding measurements. Large POST requests are limited to 256 MiB for tables and 32 MiB otherwise.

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
| src/data.js | Bounds and coordinate transforms, table parsing, ID joins and palettes. |
| src/overlay.js | Label tile cache, contours, fills and full-resolution picking. |
| src/app.js | One shared selection, camera, table, plot and session synchronization. |
| matlab, python, R | Small clients using the same API. Additional clients need no changes to the renderer. |

The routes changes, report and updated are internal to the browser protocol. Keep additive extensions backward compatible and change apiVersion for breaking changes.

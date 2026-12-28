# Control Mosaic Data from R

Use an interactive R or RStudio session in the extracted project root. Install three dependencies once, then source the example. Launching the bridge requires Python 3.9 or newer. The Windows package uses its included Python runtime when available.

```r
install.packages(c("jsonlite", "httr", "processx"))
source("R/example.R")
```

The example opens the bundled image and masks and keeps `v` and `cells` in your workspace. Click a labeled cell in the browser and run these lines individually.

```r
cells[cells$CellID %in% v$getSelection(), ]
v$colorBy("ECAD")
v$select(c(1, 2, 3))
v$zoomTo(c(1, 2, 3))
v$command(mask = "nucleus", mode = "outline", opacity = 0.8)
v$command(channels = c("DNA_6", "ECAD"), viewport = c(100, 200, 800, 500))
cells$LogCD45 <- log1p(cells$CD45)
v$updateTable(cells)
v$colorBy("LogCD45")
v$select(numeric())
v$close()
```

## Open your own data

```r
source("R/mosaicdata.R")
v <- mosaicData("slide.html", mask = "cell.ome.tif", nuclei = "nuclei.ome.tif",
                table = "quantification.csv", idColumn = "CellID", colorBy = "CD45")
```

Only the story or image is required. For a crop, pass `bounds = c(x, y, width, height)` in zero-based full-mask pixels. Omit bounds when the image covers the entire field, including a downsampled story. To override Python discovery, supply `python` with the executable path. Set `root` to the extracted project directory if sourcing this client via a custom script loader.

You can pass a data frame as `table` and numeric matrices as `mask` or `nuclei`. Zero denotes background. Use R numeric vectors for IDs over 2147483647, up to 4294967295. The label at matrix row 1, column 1 corresponds to image pixel (0, 0). The client writes temporary 32-bit TIFFs for matrix inputs. For large masks, supply existing TIFF or BigTIFF paths. A replacement table should use the same ID column and labels.

Inspect `v$state()` for `ready`, `error`, the latest command `revision`, and the revision `applied` in the browser. The bridge records API selections immediately. Only a connected browser can report interactive changes.

## Share a session on the same computer

Use `other <- mosaicData(url = v$url)` to attach to an existing session without launching another tab. An existing MATLAB or Python session URL also works. Keep this access URL private. Closing an attached handle detaches it. Close the launching handle with `v$close()` to stop the process and remove temporary files. Keep the launching session running while working.

To test without opening a browser, source `R/mosaicdata.R` and `R/testMosaicData.R`, then call `testMosaicData()`. The smaller `testMosaicData(bridge = FALSE)` checks only the base R helpers.

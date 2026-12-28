# Run source("R/example_gates.R") in an interactive R session at the project root.
source("R/mosaicdata.R")
demo <- "demo/synthetic"
v <- mosaicData(file.path(demo, "story.html"), mask = file.path(demo, "cell.tif"),
                nuclei = file.path(demo, "nuclei.tif"), table = file.path(demo, "cells.csv"),
                idColumn = "CellID")
gates <- list(list(marker = "CD3", threshold = 0.5), list(marker = "CD8", threshold = 0.5))
v$command(group = "T cells", linkGroup = TRUE, gates = gates, colorBy = "@group/gates")
readline("When both gates appear, press Enter to select CD3-positive cells. ")
v$command(selectGate = "CD3p")
message("After the selection appears, run length(v$getSelection()) to count it. Use v$close() when done.")

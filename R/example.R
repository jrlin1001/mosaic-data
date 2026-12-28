# Source this example in an interactive R session from the project root.
source("R/mosaicdata.R")
cells <- read.csv("demo/quantification.csv", check.names = FALSE)
story <- "demo/Exemplar-001.html"
if (!file.exists(story)) story <- "demo/Exemplar-001-4x.html"
v <- mosaicData(story, mask = "demo/cell.ome.tif",
                nuclei = "demo/nuclei.ome.tif", table = cells,
                idColumn = "CellID", colorBy = "CD45")

# Run individual lines after the viewer opens.
# v$colorBy("ECAD")
# v$select(head(cells$CellID, 3))
# v$zoomTo(head(cells$CellID, 3))
# v$command(mask = "nucleus", opacity = 0.8, mode = "outline")
# gate <- list(marker = "CD45", threshold = 1500)
# v$command(group = "Lymphocytes", linkGroup = TRUE, gates = list(gate), selectGate = "CD45p")
# v$selectGate("CD45p=0")
# Click a labeled cell in the viewer, then read back its measurements.
# cells[cells$CellID %in% v$getSelection(), ]
# cells$LogCD45 <- log1p(cells$CD45)
# v$updateTable(cells)
# v$colorBy("LogCD45")
# v$close()

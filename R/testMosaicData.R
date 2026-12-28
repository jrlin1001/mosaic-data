# Run after source("R/mosaicdata.R"). Pass bridge=FALSE for base R only.
testMosaicData <- function(bridge = TRUE, ...) {
  ids <- c(9, 4294967295)
  invalid <- function(x) inherits(try(force(x), silent = TRUE), "try-error")
  stopifnot(identical(.mdIds(c(ids, 9)), ids), invalid(.mdIds(0)),
            invalid(.mdIds(1.1)), invalid(.mdIds(4294967296)),
            invalid(.mdBounds(c(0, 0, 1, 0))))
  tmp <- tempfile(fileext = ".tif")
  on.exit(unlink(tmp))
  values <- c(9, 0, 65536, 2147483648, 0, 4294967295)
  L <- matrix(values, nrow = 2, byrow = TRUE)
  cells <- data.frame(CellID = ids, CD45 = c(0.5, 7.5))
  .mdMask(L, tmp)
  bytes <- as.numeric(tail(readBin(tmp, "raw", n = 1024), 4 * length(values)))
  stopifnot(identical(as.numeric(256^(0:3) %*% matrix(bytes, nrow = 4)), values))
  stopifnot(grepl("4294967295", .mdCSV(cells)), invalid(.mdMask(matrix(NaN), tmp)))
  if (!bridge) return(invisible(TRUE))

  stopifnot(.mdJson(.mdCommand(ids = 9)) == '{"ids":[9]}',
            .mdJson(.mdCommand(ids = numeric())) == '{"ids":[]}')
  v <- mosaicData(file.path(.mdRoot, "demo", "Exemplar-001.html"),
                  mask = L, nuclei = L, table = cells, openBrowser = FALSE, ...)
  on.exit(v$close(), add = TRUE)
  other <- mosaicData(url = v$url)
  v$select(9)
  stopifnot(identical(other$getSelection(), 9))
  other$command(ids = ids, opacity = 0.5, mode = "fill", channels = "DNA_6")
  other$close()
  stopifnot(identical(v$getSelection(), ids))
  cells$score <- log1p(cells$CD45)
  v$updateTable(cells)
  v$colorBy("score")
  stopifnot(identical(v$getSelection(), ids), v$state()$colorBy == "score")
  v$select(numeric())
  stopifnot(!length(v$getSelection()))
  v$close()
  stopifnot(invalid(v$state()))
  message("Mosaic Data R bridge checks passed.")
  invisible(TRUE)
}

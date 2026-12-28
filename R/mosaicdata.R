# Local Mosaic Data client. Source this file once per R session.
.mdRoot <- local({
  files <- lapply(sys.frames(), function(x) x$ofile)
  files <- Filter(Negate(is.null), files)
  if (length(files)) dirname(dirname(normalizePath(tail(files, 1)[[1]]))) else getwd()
})

.mdPath <- function(x) {
  stopifnot(is.character(x), length(x) == 1L, nzchar(x), !dir.exists(x))
  normalizePath(x, winslash = "/", mustWork = TRUE)
}

.mdIds <- function(x) {
  if (is.null(x)) return(numeric())
  if (!is.numeric(x) || any(!is.finite(x) | x < 1 | x > 4294967295 | x != floor(x)))
    stop("Expected integer label IDs from 1 to 4294967295.")
  unique(as.numeric(x))
}

.mdBounds <- function(x) {
  if (!is.numeric(x) || length(x) != 4L || any(!is.finite(x)) ||
      any(x != floor(x)) || any(x < 0) || any(x[3:4] == 0))
    stop("Use zero-based mask coordinates and positive width and height.")
  unname(x)
}

# Stream an unsigned TIFF a strip at a time. Splitting into bytes avoids R's
# signed 32-bit integer limit. For larger masks, supply an existing BigTIFF.
.mdMask <- function(x, file) {
  if (!is.matrix(x)) return(.mdPath(x))
  if (!length(x) || !(is.numeric(x) || is.logical(x))) stop("Expected a numeric label matrix.")
  h <- as.double(nrow(x))
  w <- as.double(ncol(x))
  rows <- min(h, max(1, floor(262144 / w)))
  strips <- ceiling(h / rows)
  data <- 8 + 2 + 11 * 12 + 4
  start <- data + if (strips > 1) 8 * strips else 0
  if (start + 4 * h * w >= 2^32) stop("Supply a BigTIFF path for a mask this large.")
  con <- file(file, "wb")
  on.exit(close(con))
  u16 <- function(v) writeBin(as.integer(v), con, size = 2, endian = "little")
  u32 <- function(v) {
    writeBin(as.raw(rbind(v %% 256, floor(v/256) %% 256, floor(v/65536) %% 256,
                          floor(v/16777216) %% 256)), con)
  }
  field <- function(tag, type, value, count = 1) {
    u16(c(tag, type))
    u32(c(count, value))
  }
  u16(c(18761, 42))
  u32(8)
  u16(11)
  field(256, 4, w)
  field(257, 4, h)
  field(258, 3, 32)
  field(259, 3, 1)
  field(262, 3, 1)
  field(273, 4, if (strips > 1) data else start, strips)
  field(277, 3, 1)
  field(278, 4, rows)
  field(279, 4, if (strips > 1) data + 4 * strips else 4 * w * h, strips)
  field(284, 3, 1)
  field(339, 3, 1)
  u32(0)
  offsets <- (seq_len(strips) - 1) * rows
  if (strips > 1) {
    u32(start + 4 * w * offsets)
    u32(4 * w * pmin(rows, h - offsets))
  }
  for (i in offsets) {
    v <- as.numeric(t(x[(i+1):min(i+rows, h), , drop = FALSE]))
    if (any(!is.finite(v) | v < 0 | v > 4294967295 | v != floor(v)))
      stop("Labels must be whole numbers from 0 to 4294967295.")
    u32(v)
  }
  file
}

.mdTable <- function(x, file) {
  if (!is.data.frame(x)) return(.mdPath(x))
  write.csv(x, file, row.names = FALSE, fileEncoding = "UTF-8", na = "")
  file
}

.mdCSV <- function(x) {
  tmp <- tempfile(fileext = ".csv")
  on.exit(unlink(tmp))
  path <- .mdTable(x, tmp)
  paste(readLines(path, warn = FALSE, encoding = "UTF-8"), collapse = "\n")
}

.mdCommand <- function(...) {
  fields <- list(...)
  if (!length(fields) || is.null(names(fields)) ||
      !all(names(fields) %in% c("ids", "zoomTo", "mask", "opacity", "mode",
                                "channels", "viewport", "colorBy", "waypoint", "visible", "imageOnly",
                                "group", "linkGroup", "gates", "selectGate")))
    stop("Supply named Mosaic Data command fields.")
  for (key in intersect(c("ids", "zoomTo"), names(fields)))
    fields[[key]] <- I(.mdIds(fields[[key]]))
  if ("channels" %in% names(fields)) fields$channels <- I(as.character(fields$channels))
  fields
}

.mdJson <- function(x) {
  if (identical(x, list())) return("{}")
  as.character(jsonlite::toJSON(x, auto_unbox = TRUE, digits = NA))
}

mosaicData <- function(story = NULL, mask = NULL, nuclei = NULL, table = NULL,
                       idColumn = "", colorBy = "", bounds = NULL,
                       openBrowser = is.null(url), python = NULL, url = NULL,
                       root = .mdRoot) {
  owner <- is.null(url)
  # Force the default before assigning the newly launched session URL.
  force(openBrowser)
  packages <- c("jsonlite", "httr", if (owner) "processx")
  for (pkg in packages)
    if (!requireNamespace(pkg, quietly = TRUE)) stop("Install the R package ", pkg, ".")
  worker <- NULL
  folder <- NULL
  closed <- FALSE
  cleanup <- function() {
    if (!is.null(worker) && worker$is_alive()) worker$kill()
    if (!is.null(folder)) unlink(folder, recursive = TRUE)
  }
  failed <- TRUE
  on.exit(if (failed) cleanup())
  if (owner) {
    if (is.null(story)) stop("Supply an image or Mosaic story path.")
    exe <- file.path(root, "runtime", "python.exe")
    if (is.null(python))
      python <- if (.Platform$OS.type == "windows") {
        if (file.exists(exe)) exe else "python"
      } else "python3"
    folder <- tempfile("mosaic-data-")
    if (!dir.create(folder, mode = "0700")) stop("Could not create a temporary folder.")
    folder <- normalizePath(folder, winslash = "/")
    cfg <- list(story = .mdPath(story), idColumn = idColumn, colorBy = colorBy)
    if (!is.null(mask)) cfg$mask <- .mdMask(mask, file.path(folder, "cell.tif"))
    if (!is.null(nuclei)) cfg$nuclei <- .mdMask(nuclei, file.path(folder, "nuclei.tif"))
    if (!is.null(table)) cfg$table <- .mdTable(table, file.path(folder, "cells.csv"))
    if (!is.null(bounds)) cfg$bounds <- .mdBounds(bounds)
    config <- file.path(folder, "config.json")
    ready <- file.path(folder, "ready.json")
    log <- file.path(folder, "bridge.log")
    writeLines(enc2utf8(.mdJson(cfg)), config, useBytes = TRUE)
    args <- c(.mdPath(file.path(root, "bridge.py")), "--config", config, "--ready", ready)
    worker <- processx::process$new(python, args, stdout = log, stderr = "2>&1", cleanup = TRUE)
    deadline <- Sys.time() + 30
    while (!file.exists(ready) && worker$is_alive() && Sys.time() < deadline) Sys.sleep(0.05)
    if (!file.exists(ready)) stop("Bridge failed. ", paste(readLines(log, warn = FALSE), collapse = " "))
    info <- jsonlite::read_json(ready)
    if (!is.null(info$error)) stop(info$error)
    url <- info$url
  }
  url <- paste0(sub("/+$", "", url), "/")
  if (length(url) != 1L || !grepl("^http://127[.]0[.]0[.]1:[0-9]+/[A-Za-z0-9_-]+/$", url))
    stop("Use the complete local Mosaic Data session URL.")
  request <- function(path, payload = NULL) {
    if (closed) stop("This Mosaic Data session is closed.")
    endpoint <- paste0(url, path)
    opts <- httr::config(proxy = "", followlocation = FALSE)
    response <- if (is.null(payload)) {
      httr::GET(endpoint, opts, httr::timeout(30))
    } else {
      httr::POST(endpoint, opts, httr::timeout(30), httr::content_type("application/json"),
                 body = charToRaw(enc2utf8(.mdJson(payload))), encode = "raw")
    }
    raw <- httr::content(response, as = "text", encoding = "UTF-8")
    if (httr::status_code(response) != 200L)
      stop("Bridge request failed. ", substr(raw, 1, 500))
    if (nzchar(raw)) jsonlite::fromJSON(raw) else list()
  }
  command <- function(...) invisible(request("command", .mdCommand(...)))
  end <- function() {
    if (!closed && owner) {
      try(request("close", list()), silent = TRUE)
      worker$wait(timeout = 2000)
      cleanup()
    }
    closed <<- TRUE
    invisible(NULL)
  }
  request("state")
  rm(mask, nuclei, table)
  open <- function() {
    if (closed) stop("This Mosaic Data session is closed.")
    tryCatch(utils::browseURL(url), error = function(e) {
      warning("Open the private session URL from $url in your browser.")
    })
  }
  if (openBrowser) open()
  failed <- FALSE
  structure(list(
    url = url,
    open = open,
    state = function() request("state"),
    getSelection = function() .mdIds(unlist(request("selection")$ids)),
    select = function(ids) command(ids = ids),
    colorBy = function(column) command(colorBy = column),
    zoomTo = function(ids) command(zoomTo = ids),
    setGates = function(gates) command(gates = gates),
    selectGate = function(output) command(selectGate = output),
    updateTable = function(x) invisible(request("table", list(csv = .mdCSV(x)))),
    command = command, close = end
  ), class = "mosaicData")
}

print.mosaicData <- function(x, ...) {
  cat("Mosaic Data session. Call $state() for details or $close() to finish.\n")
  invisible(x)
}

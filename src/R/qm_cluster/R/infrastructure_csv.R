infrastructure_table <- function(path, expected) {
  table <- utils::read.table(path, header = FALSE, sep = ",", quote = '"', comment.char = "",
                             colClasses = "character", na.strings = character(),
                             blank.lines.skip = FALSE, fill = FALSE, fileEncoding = "UTF-8",
                             stringsAsFactors = FALSE, check.names = FALSE)
  if (!nrow(table) || !identical(as.character(unlist(table[1L, ], use.names = FALSE)), expected)) {
    stop("Invalid CSV header: ", basename(path))
  }
  names(table) <- expected
  table[-1L, , drop = FALSE]
}

infrastructure_value <- function(value, type, key) {
  if (type == "array") {
    if (!nzchar(value)) return(list())
    return(as.list(strsplit(value, "|", fixed = TRUE)[[1L]]))
  }
  if (!nzchar(value)) return(NULL)
  if (type == "string") return(value)
  pattern <- if (type == "integer") "^[+-]?[0-9]+$" else "^[+-]?([0-9]+([.][0-9]*)?|[.][0-9]+)([eE][+-]?[0-9]+)?$"
  if (!grepl(pattern, value)) stop("Invalid CSV value: ", key)
  as.numeric(value)
}

infrastructure_csv <- function(main_path, shifts_path) {
  main_path <- normalizePath(main_path, mustWork = TRUE)
  shifts_path <- normalizePath(shifts_path, mustWork = TRUE)
  if (!endsWith(main_path, "_main.csv") ||
      sub("_main[.]csv$", "_shifts.csv", main_path) != shifts_path) stop("Mismatched CSV pair")
  keys <- unlist(lapply(domain_fields, names), use.names = FALSE)
  main <- infrastructure_table(main_path, keys)
  if (nrow(main) != 1L) stop("Expected one main row")
  shifts <- infrastructure_table(shifts_path, c("model_name", names(domain_shift_fields)))
  if (any(shifts$model_name != main$model_name_after_repl[[1L]])) stop("model_name mismatch")
  result <- list()
  for (group in names(domain_fields)) {
    types <- domain_fields[[group]]
    values <- lapply(names(types), function(key) infrastructure_value(main[[key]][[1L]], types[[key]], key))
    names(values) <- names(types)
    result[[group]] <- values
  }
  result$shifts <- lapply(seq_len(nrow(shifts)), function(i) {
    values <- lapply(names(domain_shift_fields), function(key) {
      infrastructure_value(shifts[[key]][[i]], domain_shift_fields[[key]], key)
    })
    names(values) <- names(domain_shift_fields)
    values
  })
  result
}

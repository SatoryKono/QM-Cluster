infrastructure_json <- function(path) {
  if (!is.character(path) || length(path) != 1L || !file.exists(path)) stop("Missing JSON file")
  jsonlite::fromJSON(path, simplifyVector = FALSE)
}

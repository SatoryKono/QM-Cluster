domain_absolute_deviation <- function(docked, reference) {
  if (!is.numeric(docked) || !is.numeric(reference) ||
      !is.null(dim(docked)) || !is.null(dim(reference))) {
    stop("docked and reference must be numeric vectors")
  }
  if (length(docked) != length(reference)) stop("docked and reference lengths differ")
  abs(docked - reference)
}

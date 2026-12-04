domain_fields <- list(
  metadata = c(version = "string", run_time = "string", status = "string"),
  parameters = c(ligand_charge = "integer", model_charge = "integer",
                 chain = "array", remove_by_resname = "array",
                 replacement_type = "string", model_name_after_repl = "string"),
  thermodynamics = c(energy_complex_1_h = "number", energy_complex_2_h = "number",
                     ddg_kcal_mol = "number", activity_ratio = "number")
)
domain_shift_fields <- c(atom = "string", residue = "string", resid = "integer", shift = "number")

domain_require_fields <- function(value, required, path) {
  if (!is.list(value) || is.null(names(value)) || anyDuplicated(names(value))) {
    stop(path, " must be an object with unique field names")
  }
  missing <- setdiff(required, names(value))
  if (length(missing)) stop(path, " missing ", paste(missing, collapse = ", "))
}

domain_scalar <- function(value, type, path, nullable = TRUE) {
  if (is.null(value) && nullable) {
    return(switch(type, string = NA_character_, integer = NA_integer_, number = NA_real_))
  }
  if (length(value) != 1L || is.list(value) || is.na(value)) stop("Invalid ", path)
  if (type == "string" && is.character(value)) return(value)
  if (is.numeric(value) && is.finite(value)) {
    if (type == "number") return(as.double(value))
    if (type == "integer" && value == trunc(value) && abs(value) <= .Machine$integer.max) {
      return(as.integer(value))
    }
  }
  stop("Invalid ", path, " (", type, ")")
}

domain_value <- function(value, type, path) {
  if (type != "array") return(domain_scalar(value, type, path))
  if (!is.list(value) || !is.null(names(value))) stop("Invalid array ", path)
  vapply(value, domain_scalar, character(1), type = "string", path = path, nullable = FALSE,
         USE.NAMES = FALSE)
}

domain_result <- function(object) {
  domain_require_fields(object, c(names(domain_fields), "shifts"), "root")
  if ("schema_version" %in% names(object) &&
      !(identical(object$schema_version, "1") || identical(object$schema_version, "1.0"))) {
    stop("Unsupported schema_version")
  }
  result <- list()
  for (group in names(domain_fields)) {
    types <- domain_fields[[group]]
    values <- object[[group]]
    domain_require_fields(values, names(types), group)
    result[[group]] <- lapply(names(types), function(key) {
      domain_value(values[[key]], types[[key]], paste(group, key, sep = "."))
    })
    names(result[[group]]) <- names(types)
  }
  shifts <- object[["shifts"]]
  if (!is.list(shifts) || !is.null(names(shifts))) stop("shifts must be an array")
  for (item in shifts) domain_require_fields(item, names(domain_shift_fields), "shifts")
  columns <- lapply(names(domain_shift_fields), function(key) {
    type <- domain_shift_fields[[key]]
    proto <- switch(type, string = character(1), integer = integer(1), number = numeric(1))
    vapply(shifts, function(row) domain_scalar(row[[key]], type, paste0("shifts.", key), FALSE),
           proto, USE.NAMES = FALSE)
  })
  names(columns) <- names(domain_shift_fields)
  result$shifts <- as.data.frame(columns, stringsAsFactors = FALSE)
  result
}

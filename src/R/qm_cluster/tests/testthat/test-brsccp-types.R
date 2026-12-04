fixture <- function() {
  list(metadata = list(version = "2.1", run_time = NULL, status = NULL),
       parameters = list(ligand_charge = NULL, model_charge = 0, chain = list("A", "B"),
                         remove_by_resname = list(), replacement_type = NULL,
                         model_name_after_repl = NULL),
       thermodynamics = list(energy_complex_1_h = NULL, energy_complex_2_h = NULL,
                             ddg_kcal_mol = -2, activity_ratio = NULL),
       shifts = list())
}
test_that("domain representation distinguishes missing values, zero and empty tables", {
  x <- fixture()
  result <- domain_result(x)
  expect_identical(result$parameters$ligand_charge, NA_integer_)
  expect_identical(result$parameters$model_charge, 0L)
  expect_identical(result$parameters$chain, c("A","B"))
  expect_identical(result$shifts$resid, integer())
  expect_identical(result$shifts$shift, numeric())
  x$parameters$model_charge <- NULL
  expect_error(domain_result(x), "model_charge")
})
test_that("JSON rejects an unknown version and accepts additional keys", {
  file <- tempfile(fileext = ".json")
  x <- fixture()
  save_fixture <- function() jsonlite::write_json(x, file, auto_unbox = TRUE, null = "null")
  x$extra <- TRUE
  save_fixture()
  expect_equal(read_brsccp_json(file)$thermodynamics$ddg_kcal_mol, -2)
  x$schema_version <- "7"
  save_fixture()
  expect_error(read_brsccp_json(file), "schema_version")
})
test_that("CSV pair validates names and the exact header", {
  dir <- tempfile()
  dir.create(dir)
  main <- file.path(dir, "case_main.csv")
  shifts <- file.path(dir, "case_shifts.csv")
  other <- file.path(dir, "other_shifts.csv")
  writeLines(c("version,ddg","1,-2"), main)
  writeLines("model_name,atom,residue,resid,shift", shifts)
  file.copy(shifts, other)
  expect_error(read_brsccp_csv(main, other), "pair")
  expect_error(read_brsccp_csv(main, shifts), "header")
})

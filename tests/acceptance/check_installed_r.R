args <- commandArgs(TRUE)
fixtures <- normalizePath(args[1L], mustWork = TRUE)
sandbox <- tempfile()
dir.create(sandbox)
setwd(sandbox)
# The interpreter is already running. No external interpreter is discoverable.
old_path <- Sys.getenv("PATH")
Sys.setenv(PATH = sandbox)
stopifnot(!nzchar(Sys.which("python")), !nzchar(Sys.which("python3")))
library(qmclusterR)
stopifnot(identical(sort(getNamespaceExports("qmclusterR")),
                    sort(c("absolute_deviation","read_brsccp_csv","read_brsccp_json"))))
for (name in getNamespaceExports("qmclusterR")) stopifnot(length(utils::help(name,package="qmclusterR")) > 0L)
stopifnot(identical(absolute_deviation(c(2,-1),c(0,2)),c(2,3)))
for (case in c("negative","positive","zero","empty")) {
  base <- file.path(fixtures,case)
  j <- read_brsccp_json(file.path(base,"expected.json"))
  c <- read_brsccp_csv(file.path(base,"expected_main.csv"),file.path(base,"expected_shifts.csv"))
  stopifnot(identical(j,c))
}
stopifnot(!length(list.files(all.files = TRUE, no.. = TRUE)))
Sys.setenv(PATH = old_path)
cat("Installed R package: three exports, four independent fixtures, no Python.\n")

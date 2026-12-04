library(qmclusterR)
before <- getwd()
work <- tempfile()
dir.create(work)
setwd(work)
stopifnot(identical(absolute_deviation(2, 1), 1), identical(getwd(), normalizePath(work, winslash = "/")),
          !length(list.files(all.files = TRUE, no.. = TRUE)))
setwd(before)

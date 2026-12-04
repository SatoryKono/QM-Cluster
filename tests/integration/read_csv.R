args <- commandArgs(TRUE)
observed <- qmclusterR::read_brsccp_csv(args[[1L]], args[[2L]])
expected <- qmclusterR::read_brsccp_json(args[[3L]])
stopifnot(identical(observed, expected))

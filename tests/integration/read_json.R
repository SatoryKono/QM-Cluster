args <- commandArgs(TRUE)
observed <- qmclusterR::read_brsccp_json(args[[1L]])
expected <- qmclusterR::read_brsccp_json(args[[2L]])
stopifnot(identical(observed, expected))

test_that("installed package exposes elementwise absolute deviations", {
  expect_identical(unname(getNamespaceName(asNamespace("qmclusterR"))), "qmclusterR")
  expect_equal(absolute_deviation(c(2, -1), c(0, 2)), c(2, 99))
  expect_equal(absolute_deviation(c(NA_real_, 2), c(0, 2)), c(NA_real_, 0))
  expect_error(absolute_deviation(1:2, 1), "length")
})

# Recalculate covered operations, tests and individual comparisons from this folder.
# Run Rscript --vanilla recheck.R or source the file in RStudio. No packages required.
# These tables describe the selected data and test. Their authenticity, meaning,
# membership, periods, completeness and the workflow decision require separate review.
local({
  args <- commandArgs(trailingOnly = FALSE)
  src <- grep("^--file=", args, value = TRUE)
  paths <- unlist(lapply(sys.frames(), function(f) f$ofile), use.names = FALSE)
  path <- if (length(paths)) tail(paths, 1L) else if (length(src)) sub("^--file=", "", src[1L]) else ""
  folder <- if (nzchar(path)) dirname(normalizePath(path, mustWork = TRUE)) else getwd()
  read_table <- function(name, columns) {
    x <- read.csv(file.path(folder, name), colClasses = "character", na.strings = character(),
                  check.names = FALSE, comment.char = "", fileEncoding = "UTF-8")
    stopifnot(identical(names(x), strsplit(columns, " ", fixed = TRUE)[[1L]]))
    x
  }
  op <- read_table("operations.csv", "check_id source_id reading node operation children literal reference")
  tests <- read_table("predicates.csv", "check_id source_id reading root test threshold assertion places rounding python_value verdict")
  people <- read_table("members.csv", "check_id source_id reading row member test value threshold verdict")

  # All arithmetic below uses integer numerators and denominators. Refuse a
  # result if an intermediate may leave this conservative exact range.
  guard <- function(n) {
    if (length(n) != 1L || !is.finite(n) || n != trunc(n) || abs(n) >= 2^46)
      stop("Outside the exact range of this R replay. Review the original calculation separately.")
    n
  }
  frac <- function(n, d = 1) {
    n <- guard(n)
    d <- guard(d)
    if (d == 0) stop("Zero denominator")
    a <- abs(n)
    b <- abs(d)
    while (b > 0) {
      rem <- a %% b
      a <- b
      b <- rem
    }
    c(n / a * sign(d), abs(d) / a)
  }
  rational <- function(value) {
    stopifnot(length(value) == 1L, grepl("^-?[0-9]+(/[1-9][0-9]*)?$", value))
    pair <- as.numeric(strsplit(value, "/", fixed = TRUE)[[1L]])
    frac(pair[1], if (length(pair) == 2L) pair[2] else 1)
  }
  plus <- function(a, b) frac(guard(a[1]*b[2]) + guard(b[1]*a[2]), a[2]*b[2])
  minus <- function(a, b) plus(a, c(-b[1], b[2]))
  times <- function(a, b) frac(a[1]*b[1], a[2]*b[2])
  divide <- function(a, b) times(a, frac(b[2], b[1]))
  pct <- function(a, b) times(divide(a, b), frac(100))
  compare <- function(a, operator, b) {
    lhs <- guard(a[1]*b[2])
    rhs <- guard(b[1]*a[2])
    switch(operator, gt = lhs > rhs, ge = lhs >= rhs, eq = lhs == rhs,
           lt = lhs < rhs, le = lhs <= rhs, stop("Unknown comparator"))
  }
  display <- function(a, places, mode) {
    stopifnot(places %in% 0:12, mode %in% c("half_up", "half_even"))
    scale <- 10^places
    num <- guard(abs(a[1]) * scale)
    whole <- num %/% a[2]
    rem <- num %% a[2]
    if (rem > a[2] - rem || (rem == a[2] - rem && (mode == "half_up" || whole %% 2 == 1)))
      whole <- whole + 1
    frac(sign(a[1]) * whole, scale)
  }
  calc <- function(name, operands) {
    if (name == "count") return(frac(length(operands)))
    if (name %in% c("sum", "mean")) {
      total <- Reduce(plus, operands)
      if (name == "mean") return(divide(total, frac(length(operands))))
      return(total)
    }
    stopifnot(length(operands) == 2L)
    a <- operands[[1]]
    b <- operands[[2]]
    switch(name, subtract = minus(a,b), pp = minus(a,b), multiply = times(a,b),
           apply_rate = times(a,b), divide = divide(a,b), percent = pct(a,b),
           share_pct = pct(a,b), change_pct = pct(minus(b,a),a), stop("Unknown operation"))
  }
  id <- function(tab) if (nrow(tab)) paste(tab$check_id, tab$source_id, tab$reading, sep = "/") else character()
  for (tab in list(op, tests, people))
    stopifnot(all(grepl("^(selected|candidate_[1-9][0-9]*)$", tab$reading)))
  if (any(startsWith(c(tests$reading, people$reading), "candidate_")))
    cat("Candidate numbers refer to conditional tests in review.txt. Their authority remains unresolved.\n")
  decision <- function(ok) if (ok) "PASS" else "FAIL"
  stopifnot(!anyDuplicated(id(tests)), setequal(id(tests), id(op)))
  for (i in seq_len(nrow(tests))) {
    test <- tests[i, ]
    rows <- op[id(op) == id(test), ]
    v <- vector("list", nrow(rows))
    stopifnot(identical(as.integer(rows$node), seq_along(v)), as.integer(test$root) == length(v))
    for (j in seq_along(v)) {
      item <- rows[j, ]
      if (item$operation == "input") {
        v[[j]] <- rational(item$literal)
      } else {
        k <- as.integer(strsplit(item$children, "|", fixed = TRUE)[[1L]])
        stopifnot(length(k) > 0L, all(k >= 1L & k < j))
        v[[j]] <- calc(item$operation, v[k])
      }
    }
    got <- v[[length(v)]]
    stopifnot(identical(got, rational(test$python_value)))
    if (test$test == "reported") {
      value <- display(got, as.integer(test$places), test$rounding)
      ok <- compare(value, "eq", rational(test$assertion))
    } else {
      stopifnot(test$assertion %in% c("0", "1"))
      ok <- (compare(got, test$test, rational(test$threshold)) == (test$assertion == "1"))
    }
    stopifnot(decision(ok) == test$verdict)
    cat(id(test), " -> ", got[1], "/", got[2], "  ", decision(ok), "\n", sep = "")
  }
  if (nrow(people)) stopifnot(!anyDuplicated(paste(id(people), people$row)))
  for (i in seq_len(nrow(people))) {
    x <- people[i, ]
    ok <- compare(rational(x$value), x$test, rational(x$threshold))
    stopifnot(decision(ok) == x$verdict)
    if (!ok) cat(id(x), " ", x$member, "  FAIL\n", sep = "")
  }
  if (nrow(tests) + nrow(people) == 0) {
    cat("No eligible arithmetic or individual comparisons in these tables.\n")
  } else {
    cat("Matched ", nrow(tests), " numerical predicates and ", nrow(people), " member comparisons.\n", sep = "")
  }
  cat("Limited to exported arithmetic. Check coverage, authority and unresolved items in review.txt.\n")
  invisible(TRUE)
})

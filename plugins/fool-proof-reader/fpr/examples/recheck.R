# Independent, base R replay of the fictional examples.
# Source this file in RStudio or run Rscript --vanilla fpr/examples/recheck.R
# Assumes the stated example definitions. Does not authenticate policy or sign-off.
local({
  args <- commandArgs(trailingOnly = FALSE)
  src <- grep("^--file=", args, value = TRUE)
  paths <- unlist(lapply(sys.frames(), function(f) f$ofile), use.names = FALSE)
  path <- if (length(paths)) tail(paths, 1L) else if (length(src)) sub("^--file=", "", src[1L]) else ""
  folder <- if (nzchar(path)) dirname(normalizePath(path, mustWork = TRUE)) else getwd()

  read_inputs <- function(filename, units) {
    tab <- read.csv(file.path(folder, filename), stringsAsFactors = FALSE, check.names = FALSE,
                    colClasses = c("character", "numeric", "character"))
    stopifnot(identical(names(tab), c("id", "amount", "unit")), !anyDuplicated(tab$id),
              setequal(tab$id, names(units)), all(is.finite(tab$amount)))
    rows <- tab[match(names(units), tab$id), ]
    stopifnot(all(rows$unit == units))
    setNames(rows$amount, rows$id)
  }

  # MX section 4. Both settled amounts reduce closing exposure.
  fx <- read_inputs("fx.csv", c(opening="USD", receipt_1="USD", receipt_2="USD",
                                 prior="KRW/USD", close="KRW/USD"))
  outstanding <- fx[["opening"]] - sum(fx[c("receipt_1", "receipt_2")])
  change <- outstanding * fx[["close"]] - outstanding * fx[["prior"]]
  stopifnot(outstanding == 60000, change == 3600000, 4200000 - change == 600000)

  # W18 section 4. Use a common denominator to test the exact sign
  # for these small counts, with no rounding of individual percentages.
  groups <- c("east_before", "east_after", "west_before", "west_after")
  keys <- c(paste0(groups, "_y"), paste0(groups, "_n"))
  pilot <- read_inputs("lift.csv", setNames(rep("people", 8L), keys))
  y <- unname(pilot[1:4])
  n <- unname(pilot[5:8])
  net <- function(y, n) {
    stopifnot(all(y >= 0 & n > 0 & y <= n), all(c(y, n) == floor(c(y, n))), prod(n) < 2^42)
    cross <- vapply(seq_along(y), function(i) y[i] * prod(n[-i]), numeric(1))
    100 * (cross[2] + cross[3] - cross[1] - cross[4]) / prod(n)
  }
  lift <- net(y, n)
  stopifnot(lift == -1, net(replace(y, 4, 54), n) == 0, net(replace(y, 2, 70), n) == 1)

  # RB section 4. Compute the two components independently.
  rb <- read_inputs("rebate.csv", c(sales="USD", returns="USD", factor="1"))
  stopifnot(rb[["factor"]] == 0.02)
  rebate <- (2 * rb[["sales"]] - 2 * rb[["returns"]]) / 100
  stopifnot(rebate == 2000, rebate != 2400)

  # A hold can be supported through different evidence. Construct two possible
  # completions of the same records. These witnesses are hypothetical, not actual site IDs.
  decide <- function(tests) {
    stopifnot(is.logical(tests), length(tests) > 0L, !anyNA(tests))
    if (all(tests)) "PASS" else if (!any(tests)) "FAIL" else "HOLD"
  }
  # Three valid certificates on a complete roster. Each covers one physical site.
  certificates <- data.frame(doc=c("K1","K2","K3"),
                             name=c("North Works","N. Works","Basin Plant"), current=TRUE)
  site_test <- function(possible_ids) {
    stopifnot(ncol(possible_ids) == nrow(certificates), !anyNA(possible_ids),
              all(nzchar(possible_ids)), all(certificates$current))
    decide(apply(possible_ids, 1L, function(ids) length(unique(ids)) >= 3L))
  }
  aliases <- rbind(c("N","N","B"), c("N","N2","B"))
  no_crosswalk <- rbind(c("X","X","X"), c("X","Y","Z"))
  # Route 1 has ambiguous aliases. Route 2 has only certificate validity
  # and an explicit statement that repeat facilities are allowed and IDs unavailable.
  sites <- c(aliases=site_test(aliases), missing_ids=site_test(no_crosswalk),
             distinct=site_test(aliases[2,,drop=FALSE]), duplicate=site_test(aliases[1,,drop=FALSE]))
  stopifnot(identical(unname(sites), c("HOLD","HOLD","PASS","FAIL")))
  # Identical payload, map, step and code. The prior strict flag was 1. The replay
  # inherited an unknown flag. A match or mismatch is possible with either prior value.
  flags <- c(replay_unknown=decide(c(0L,1L)==1L),
             both_unknown=decide(as.vector(outer(0:1,0:1,"=="))),
             same=decide(1L==1L), changed=decide(0L==1L))
  stopifnot(identical(unname(flags), c("HOLD","HOLD","PASS","FAIL")))
  print(sites)
  print(flags)

  # Fictional West price card W section 3. At least 3% net per case at a fixed mix.
  volume <- c(1300, 500)
  old <- sum(volume * (c(50, 80) - c(2, 4)))
  new <- sum(volume * (c(53, 82) - c(3, 5)))
  west_grows <- function(net) (net - old) * 100 >= old * 3
  stopifnot(old == 100400, new == 103500, west_grows(new), west_grows(103412), !west_grows(103411))

  # Profit example. A rounded 15% need not be exactly 15%.
  base <- 8000
  after <- c(9200, 9184, 9160, 9240)
  exact <- (after - base) * 100 == 15 * base
  # Excel ROUND uses ties away from zero. For these integer amounts,
  # add half a unit to the absolute change before taking the quotient.
  whole_pct <- sign(after - base) * ((200 * abs(after - base) + base) %/% (2 * base))
  whole <- whole_pct == 15
  stopifnot(identical(whole, 200 * (after - base) >= 29 * base & 200 * (after - base) < 31 * base),
            identical(exact, c(TRUE, FALSE, FALSE, FALSE)),
            identical(whole, c(TRUE, TRUE, TRUE, FALSE)), whole_pct[3] == 15,
            whole_pct[4] == 16, round(14.5) == 14)

  results <- data.frame(claim = c("FX movement", "Positive net lift", "Net rebate", "West price gate"),
                        actual = c(change, lift, rebate, 100 * (new - old) / old),
                        unit = c("KRW", "pp", "USD", "%"),
                        supported = c(change == 4200000, lift > 0, rebate == 2000,
                                      (new - old) * 100 >= old * 3))
  print(results, row.names = FALSE, digits = 10)
  cat("Profit check. Exact 15%:", exact, " Rounded to 15%:", whole, "\n")
  cat("All example controls passed. These results cover the stated fictional rules only.\n")
  invisible(results)
})

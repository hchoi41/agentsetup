# Independent replay of the fictional rebate and delivery example from raw CSVs.
# Unzip first. Run with Rscript --vanilla or use source() in RStudio.
# The approved definitions are transcribed here so they can be inspected by eye.
# This script uses no Python outputs, makes no file changes and installs no packages.
local({
  args <- commandArgs(trailingOnly = FALSE)
  src <- grep("^--file=", args, value = TRUE)
  paths <- unlist(lapply(sys.frames(), function(f) f$ofile), use.names = FALSE)
  path <- if (length(paths)) tail(paths, 1L) else if (length(src)) sub("^--file=", "", src[1L]) else ""
  root <- if (nzchar(path)) dirname(normalizePath(path, mustWork = TRUE)) else getwd()
  read_input <- function(name, fields) {
    x <- read.csv(file.path(root, name), colClasses = "character", check.names = FALSE,
                  na.strings = character(), comment.char = "", fileEncoding = "UTF-8")
    stopifnot(identical(sort(names(x)), sort(fields)), nrow(x) > 0L, !anyNA(x))
    x
  }
  # Use integer cents. Protect ties for credits as well as positive amounts.
  cents <- function(text) {
    stopifnot(grepl("^-?[0-9]{1,10}([.][0-9]{1,2})?$", text))
    parts <- strsplit(sub("^-", "", text), ".", fixed = TRUE)[[1]]
    small <- if (length(parts) == 1L) 0 else as.numeric(substr(paste0(parts[2], "00"), 1, 2))
    (if (startsWith(text, "-")) -1 else 1) * (100 * as.numeric(parts[1]) + small)
  }
  rebate <- function(net_cents) {
    # R2 v2, section 4. Two percent of net billings, nearest cent, half away from zero.
    stopifnot(abs(net_cents) < 2e12, net_cents == trunc(net_cents))
    sign(net_cents) * ((abs(net_cents) * 2 + 50) %/% 100)
  }
  stopifnot(rebate(25) == 1, rebate(-25) == -1, rebate(24) == 0, rebate(-24) == 0)
  amounts <- c("id", "amount", "unit")
  ledger <- read_input("ledger.csv", amounts)
  stopifnot(!anyDuplicated(ledger$id), setequal(ledger$id, c("sales", "returns", "factor")))
  value <- setNames(ledger$amount, ledger$id)
  units <- setNames(ledger$unit, ledger$id)
  stopifnot(units["factor"] == "1", units["sales"] == "USD", units["returns"] == "USD",
            value["factor"] == "0.02")
  expected <- rebate(cents(value["sales"]) - cents(value["returns"]))
  payment <- function(name) {
    report <- read_input(name, amounts)
    stopifnot(nrow(report) == 1L, report$id == "Net rebate", report$unit == "USD")
    actual <- cents(report$amount)
    cat(sprintf("%s    reported USD %.2f    recomputed USD %.2f    %s\n", name,
                actual / 100, expected / 100, if (actual == expected) "PASS" else "FAIL"))
    actual == expected
  }

  # S3 v3, section 2. Exactly one observation per eligible key. Strictly before.
  keys <- c("depot", "local_id", "revision", "date")
  checked_minutes <- function(name, measure) {
    d <- read_input(name, c(keys, measure, "unit"))
    stopifnot(!anyDuplicated(d[keys]), all(nzchar(as.matrix(d[keys]))),
              all(d$unit == "UTC_minute_of_day"), all(grepl("^[0-9]{1,4}$", d[[measure]])))
    day <- as.Date(d$date, format = "%Y-%m-%d")
    stopifnot(!anyNA(day), all(format(day) == d$date), all(day >= as.Date("2026-04-01")),
              all(day <= as.Date("2026-06-30")))
    d[[measure]] <- as.integer(d[[measure]])
    stopifnot(all(d[[measure]] >= 0 & d[[measure]] < 1440))
    d[c(keys, measure)]
  }
  roster <- checked_minutes("roster.csv", "limit")
  clock <- function(x) sprintf("%02d:%02d", x %/% 60L, x %% 60L)
  test <- function(name) {
    log <- checked_minutes(name, "value")
    # A base R merge can concatenate keys internally. Keep the illustrative key
    # alphabet simple and check both match counts and unmatched observations.
    stopifnot(!any(grepl("[[:cntrl:]]", as.matrix(log[keys]))),
              !any(grepl("[[:cntrl:]]", as.matrix(roster[keys]))))
    paired <- merge(roster, log, by = keys, all = TRUE, sort = TRUE)
    stopifnot(nrow(paired) == nrow(roster), nrow(paired) == nrow(log), !anyNA(paired))
    paired$met <- paired$value < paired$limit
    cat(sprintf("%s    %d of %d on time    total %d    %s\n", name, sum(paired$met),
                nrow(paired), sum(paired$value), if (all(paired$met)) "PASS" else "FAIL"))
    for (i in which(!paired$met)) {
      member <- paste(unlist(paired[i, keys], use.names = FALSE), collapse = " / ")
      cat(sprintf("  %s    actual %s UTC    required before %s UTC\n",
                  member, clock(paired$value[i]), clock(paired$limit[i])))
    }
    paired
  }
  cat("Fictional examples. Independent calculations on the specified records.\n")
  correct <- payment("claim.csv")
  incorrect <- payment("statement.csv")
  clean <- test("certified.csv")
  changed <- test("switched.csv")
  tie <- test("on_limit.csv")
  # These are fixture checks. A deliberate failed claim is an expected observation.
  stopifnot(correct, !incorrect, all(clean$met), sum(!changed$met) == 1L,
            identical(sort(clean$value), sort(changed$value)), identical(clean[keys], changed[keys]),
            sum(clean$value != changed$value) == 2L, sum(!tie$met) == 1L,
            tie$value[!tie$met] == tie$limit[!tie$met])
  cat("Same values and total. Two assignments changed. One delivery now misses its own cutoff.\n")
  cat("Scope is limited to these examples. Rule selection and source authenticity need separate review.\n")
  invisible(list(expected_cents = expected, clean = clean, switched = changed, tie = tie))
})

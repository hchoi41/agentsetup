# Direct replay for the illustrative PE3 close. No package, Python output or network required.
# Run after extraction with Rscript --vanilla or source() in RStudio.
# The account, cutoff, signs and rate basis below transcribe the fictional rule.
local({
  args <- commandArgs(trailingOnly = FALSE)
  src <- grep("^--file=", args, value = TRUE)
  paths <- unlist(lapply(sys.frames(), function(f) f$ofile), use.names = FALSE)
  path <- if (length(paths)) tail(paths, 1L) else if (length(src)) sub("^--file=", "", src[1L]) else ""
  root <- if (nzchar(path)) dirname(normalizePath(path, mustWork = TRUE)) else getwd()
  path <- file.path(root, "close-activity.csv")
  fields <- c("invoice","event","value_date","units","booked_per_100","closing_per_100","account")
  z <- read.csv(path, colClasses="character", check.names=FALSE, na.strings=character(),
                comment.char="", fill=FALSE, blank.lines.skip=FALSE, fileEncoding="UTF-8-BOM")
  stopifnot(setequal(names(z), fields), ncol(z)==length(fields), nrow(z)==6L, !anyNA(z),
            all(z$account=="2290"), setequal(z$invoice,c("I1","I2","I3")),
            all(z$event %in% c("issue","reversal","receipt")),
            all(grepl("^-?[0-9]{1,8}$",z$units)), all(z$booked_per_100=="96"),
            all(z$closing_per_100=="95"), !anyDuplicated(z[c("invoice","event","value_date")]))
  cutoff <- as.Date("2026-10-31")
  dates <- as.Date(z$value_date, format="%Y-%m-%d")
  signed <- as.numeric(z$units)
  stopifnot(!anyNA(dates), all(as.character(dates)==z$value_date),
            all(dates>=as.Date("2026-10-01")), all(dates<=as.Date("2026-11-01")),
            all(ifelse(z$event=="issue", signed>0, signed<0)))
  # Independently group movements by invoice. Use no rounded intermediate values.
  balances <- vapply(split(seq_len(nrow(z)), z$invoice), function(ix) {
    issued <- ix[z$event[ix]=="issue"]
    stopifnot(length(issued)==1L, all(dates[issued]<=dates[ix]), sum(signed[ix])>=0)
    settled <- ix[z$event[ix]!="issue" & dates[ix]<=cutoff]
    signed[issued]+sum(signed[settled])
  }, 0)
  stopifnot(all(dates[z$event=="issue"]<=cutoff), all(balances>=0),
            sum(balances)==sum(signed[dates<=cutoff]))
  booked <- as.numeric(unique(z$booked_per_100))
  closing <- as.numeric(unique(z$closing_per_100))
  loss_times_100 <- sum(balances)*(booked-closing)
  reported <- 700
  print(data.frame(invoice=names(balances),open_units=as.numeric(balances)),row.names=FALSE)
  cat("Open units", sum(balances), " / loss", loss_times_100/100, " / reported",reported,"\n")
  cat("Arithmetic only. Check the PE3 procedure, value dates and completeness separately.\n")
  stopifnot(identical(as.numeric(balances),c(30000,40000,0)), loss_times_100==reported*100)
  invisible(list(open=balances,loss=loss_times_100/100))
})

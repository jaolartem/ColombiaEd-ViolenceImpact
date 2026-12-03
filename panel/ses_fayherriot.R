# Fay-Herriot adjustment of the municipal socioeconomic index, one model per year (see panel/ses_municipal.py).
#   Rscript panel/ses_fayherriot.R output/saber11/ses ipm,share_stratum_1_2,...
.libPaths(c("~/R/library", .libPaths()))
suppressMessages(library(sae))
args <- commandArgs(trailingOnly = TRUE)
out <- args[1]
candidates <- strsplit(args[2], ",")[[1]]
d <- read.csv(file.path(out, "municipal_input.csv"))

results <- list()
fits <- list()
for (y in sort(unique(d$year))) {
  a <- d[d$year == y, ]
  # a covariate enters only if 95% of municipalities have it this year; the rest get the year's median
  use <- candidates[sapply(candidates, function(v) v %in% names(a) && mean(!is.na(a[[v]])) >= 0.95)]
  for (v in use) a[[v]][is.na(a[[v]])] <- median(a[[v]], na.rm = TRUE)
  a <- a[complete.cases(a[, use, drop = FALSE]), ]
  obs <- a[!is.na(a$direct) & a$n >= 2, ]
  f <- as.formula(paste("direct ~", paste(use, collapse = " + ")))
  fit <- eblupFH(f, vardir = direct_var, data = obs, method = "REML")
  m <- mseFH(f, vardir = direct_var, data = obs, method = "REML")
  X <- model.matrix(as.formula(paste("~", paste(use, collapse = " + "))), a)
  beta <- fit$fit$estcoef[, "beta"]
  a$synthetic <- as.numeric(X %*% beta)
  a$adjusted <- a$synthetic
  a$mse <- NA
  i <- match(obs$muni, a$muni)
  a$adjusted[i] <- as.numeric(fit$eblup)
  a$mse[i] <- m$mse
  results[[as.character(y)]] <- a[, c("muni", "year", "n", "direct", "direct_var", "adjusted", "mse", "synthetic")]
  r2 <- cor(obs$direct, a$synthetic[i])^2
  fits[[as.character(y)]] <- data.frame(year = y, municipalities = nrow(a), observed = nrow(obs),
                                        covariates = paste(use, collapse = " "), refvar = fit$fit$refvar,
                                        r2_synthetic = r2,
                                        coefficients = paste(sprintf("%s=%.4g", rownames(fit$fit$estcoef), beta),
                                                             collapse = " "))
  cat(y, ": ", nrow(obs), " municipalities, sigma2_u ", signif(fit$fit$refvar, 3), ", R2 ", round(r2, 3), "\n", sep = "")
}
write.csv(do.call(rbind, results), file.path(out, "municipal_ses.csv"), row.names = FALSE)
write.csv(do.call(rbind, fits), file.path(out, "municipal_fit.csv"), row.names = FALSE)

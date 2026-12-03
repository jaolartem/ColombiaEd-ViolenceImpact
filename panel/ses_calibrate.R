# Fits the socioeconomic index model for panel/ses_index.py (see its docstring for what goes in and why).
#   Rscript panel/ses_calibrate.R output/saber11/ses 20252
# Graded response model, one trait, item parameters shared by all periods, latent regression on the period
# (each period its own mean, variance 1). The reference period is the intercept: its mean is 0.
# Writes item_params.csv (a1, d1..dk as mirt reports them), period_means.csv and fit.txt.
.libPaths(c("~/R/library", .libPaths()))
suppressMessages(library(mirt))
args <- commandArgs(trailingOnly = TRUE)
out <- args[1]
reference <- args[2]
set.seed(20261203)

d <- read.csv(file.path(out, "calibration_sample.csv"))
items <- setdiff(names(d), c("ESTU_CONSECUTIVO", "PERIODO"))
x <- d[, items]
# mirt wants categories 0..k-1 without gaps
for (i in items) {
  v <- sort(unique(x[[i]][!is.na(x[[i]])]))
  x[[i]] <- match(x[[i]], v) - 1
}
cov <- data.frame(period = relevel(factor(d$PERIODO), ref = reference))
mod <- mirt(x, 1, itemtype = "graded", covdata = cov, formula = ~ period,
            technical = list(NCYCLES = 2000), verbose = FALSE)

pars <- coef(mod, simplify = TRUE)
it <- as.data.frame(pars$items)
it$item <- rownames(it)
# back to the item's own values: store the category values mirt used
it$values <- sapply(it$item, function(i) paste(sort(unique(d[[i]][!is.na(d[[i]])])), collapse = " "))
write.csv(it, file.path(out, "item_params.csv"), row.names = FALSE)

beta <- pars$lr.betas
b <- setNames(as.numeric(beta), rownames(beta))
periods <- levels(cov$period)
means <- sapply(periods, function(p) if (p == reference) 0 else b[paste0("period", p)])
write.csv(data.frame(period = periods, mean = as.numeric(means)), file.path(out, "period_means.csv"), row.names = FALSE)

sink(file.path(out, "fit.txt"))
cat("converged:", extract.mirt(mod, "converged"), " iterations:", extract.mirt(mod, "iterations"), "\n")
cat("logLik:", extract.mirt(mod, "logLik"), " n:", nrow(x), " items:", length(items), "\n")
print(summary(mod, verbose = FALSE))
sink()

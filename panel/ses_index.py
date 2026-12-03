"""
Our own socioeconomic index for every Saber 11 student, 1996-1 to 2025-2, comparable across years.

    python -m panel.ses_index items        # household answers -> common items (output/saber11/ses/items/)
    python -m panel.ses_index calibrate    # sample, fit the IRT model in R (panel/ses_calibrate.R)
    python -m panel.ses_index score        # index for every student (output/saber11/ses/index/)
    python -m panel.ses_index all

What is combined and why it can be combined:

1. Source: the household answers of each period file from DataIcfes (output/saber11/answers/<period>.parquet,
   written by panel.dataicfes; INDIVIDUAL takers already left out). Nothing else enters the index.
2. Items: research/ses_crosswalk.csv says, for every column and answer, which common item and value it becomes, with
   the dictionary it comes from (DN = DataIcfes dictionary, April 2026; D3, D4, D5 = ICFES dictionaries by period).
   An answer not listed there (blank, "no sabe", "no aplica", undocumented codes) is missing, never a guess. When two
   rows cover the same column and period, the one with the narrowest period range wins (that is how the five periods
   whose income scale only reaches code 4 get their own item, income_short).
   Two items are computed here, not mapped: crowding, persons in the household over rooms where they sleep
   (FAMI_DORMITORIOS_HOGAR in 2006-2009 and FAMI_CUARTOSHOGAR from 2010, both "cuartos donde duermen"), cut at
   1, 2 and 3 persons per room. From 2017-1 the persons come in bands ("3 a 4"), taken at their midpoint, so that
   version is a separate item (crowding_band) and does not tie 2017+ to the years before.
3. Same item, same question: an item keeps one name across periods only when the question asks the same thing
   (owning a car, a computer; parents' highest level in four steps: primary, secondary, technical, university).
   Those shared items are what makes the years comparable: they are the anchors. A question that changed (the oven
   or microwave of 2017+, the banded household size) is a separate item.
4. Model: a graded response model (two-parameter logistic for yes/no items) with one latent trait, every item's
   parameters the same in every period, and a mean for each period (latent regression on the period, variance 1).
   Fitted with mirt (R) on a random sample per period; then every student is scored here with those parameters
   (expected a posteriori, with their period's mean as prior). Scale: 2025-2 has mean 0 and standard deviation 1.
5. Check: from 2014-2 ICFES publishes its own index (ESTU_INSE_INDIVIDUAL); its correlation with ours is reported
   per period in output/saber11/ses/check_inse.csv.
"""
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ANSWERS = Path("output/saber11/answers")
OUT = Path("output/saber11/ses")
CROSSWALK = Path("research/ses_crosswalk.csv")
SEED = 20261203
PER_PERIOD = 4000
REFERENCE = 20252

WORDS = {"cero": 0, "ninguno": 0, "una": 1, "uno": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6,
         "siete": 7, "ocho": 8, "nueve": 9, "diez": 10, "once": 11, "doce o más": 12, "seis o mas": 6,
         "seis o más": 6, "diez o más": 10, "diez o mas": 10}
BANDS = {"1 a 2": 1.5, "3 a 4": 3.5, "5 a 6": 5.5, "7 a 8": 7.5, "9 o más": 9.5}
KEEP = ["ESTU_INSE_INDIVIDUAL", "ESTU_NSE_INDIVIDUAL", "ESTU_COD_RESIDE_MCPIO"]


def crosswalk():
    cw = pd.read_csv(CROSSWALK, dtype=str, keep_default_na=False)
    cw["first"], cw["last"], cw["value"] = cw["first"].astype(int), cw["last"].astype(int), cw["value"].astype(int)
    cw["answer"] = cw["answer"].str.strip().str.lower()
    return cw


def number(s: pd.Series, bands=False):
    s = s.astype("string").str.strip().str.lower()
    out = pd.to_numeric(s, errors="coerce")
    out = out.fillna(s.map(WORDS).astype("float"))
    if bands:
        out = out.fillna(s.map(BANDS).astype("float"))
    return out.where(out > 0)


def crowding(persons, rooms):
    r = persons / rooms
    return pd.cut(r, [0, 1, 2, 3, np.inf], labels=[3, 2, 1, 0], right=True).astype("float")


def items_of(period: int, cw: pd.DataFrame):
    a = pd.read_parquet(ANSWERS / f"{period}.parquet")
    out = pd.DataFrame({"ESTU_CONSECUTIVO": a["ESTU_CONSECUTIVO"], "PERIODO": period})
    rules = cw[(cw["first"] <= period) & (cw["last"] >= period) & cw["column"].isin(a.columns)].copy()
    rules["span"] = rules["last"] - rules["first"]
    for column, g in rules.groupby("column"):
        g = g[g["span"] == g["span"].min()]
        for item, h in g.groupby("item"):
            values = a[column].astype("string").str.strip().str.lower().map(dict(zip(h["answer"], h["value"])))
            out[item] = values.astype("float")
    persons = number(a["FAMI_PERSONASHOGAR"], bands=period >= 20171) if "FAMI_PERSONASHOGAR" in a else None
    rooms_col = "FAMI_CUARTOSHOGAR" if "FAMI_CUARTOSHOGAR" in a else (
        "FAMI_DORMITORIOS_HOGAR" if "FAMI_DORMITORIOS_HOGAR" in a else None)
    if persons is not None and rooms_col:
        out["crowding_band" if period >= 20171 else "crowding"] = crowding(persons, number(a[rooms_col]))
    for k in KEEP:
        if k in a:
            out[k] = a[k]
    return out


def periods():
    return sorted(int(p.stem) for p in ANSWERS.glob("*.parquet"))


def items():
    cw = crosswalk()
    (OUT / "items").mkdir(parents=True, exist_ok=True)
    coverage = []
    for p in periods():
        t = items_of(p, cw)
        t.to_parquet(OUT / "items" / f"{p}.parquet", index=False)
        for c in t.columns:
            if c in ("ESTU_CONSECUTIVO", "PERIODO") or c in KEEP:
                continue
            coverage.append(dict(period=p, item=c, students=len(t), answered=int(t[c].notna().sum()),
                                 mean=round(float(t[c].mean()), 4) if t[c].notna().any() else None))
        print(f"  {p}: {len(t):,} students, {sum(1 for c in t.columns if c not in KEEP) - 2} items", flush=True)
    pd.DataFrame(coverage).to_csv(OUT / "item_coverage.csv", index=False)


def item_names(t):
    return [c for c in t.columns if c not in ("ESTU_CONSECUTIVO", "PERIODO") and c not in KEEP]


def calibrate():
    rng = np.random.default_rng(SEED)
    parts = []
    for p in periods():
        t = pd.read_parquet(OUT / "items" / f"{p}.parquet")
        names = item_names(t)
        t = t[t[names].notna().sum(axis=1) >= 2]
        take = rng.choice(len(t), size=min(PER_PERIOD, len(t)), replace=False)
        parts.append(t.iloc[np.sort(take)][["ESTU_CONSECUTIVO", "PERIODO"] + names])
    sample = pd.concat(parts, ignore_index=True)
    sample.to_csv(OUT / "calibration_sample.csv", index=False)
    print(f"  sample: {len(sample):,} students, {sample.shape[1] - 2} items", flush=True)
    subprocess.run(["Rscript", "panel/ses_calibrate.R", str(OUT), str(REFERENCE)], check=True)


def parameters():
    par = pd.read_csv(OUT / "item_params.csv")
    means = pd.read_csv(OUT / "period_means.csv").set_index("period")["mean"].to_dict()
    return par, means


GRID = np.linspace(-6, 6, 121)


def category_probs(a, ds):
    """Graded model as in mirt: P(X >= k) = 1 / (1 + exp(-(a*theta + d_k))). Returns categories x grid."""
    star = [np.ones_like(GRID)] + [1 / (1 + np.exp(-(a * GRID + d))) for d in ds] + [np.zeros_like(GRID)]
    return np.clip(np.array([star[k] - star[k + 1] for k in range(len(ds) + 1)]), 1e-12, 1)


def score_frame(t: pd.DataFrame, par: pd.DataFrame, mean: float):
    loglik = np.zeros((len(t), len(GRID)))
    used = np.zeros(len(t), dtype=int)
    for _, row in par.iterrows():
        if row["item"] not in t:
            continue
        ds = [row[c] for c in par.columns if c.startswith("d") and pd.notna(row[c])]
        logp = np.log(category_probs(row["a1"], ds))
        x = t[row["item"]].to_numpy()
        ok = ~np.isnan(x)
        loglik[ok] += logp[x[ok].astype(int)]
        used += ok
    logpost = loglik - 0.5 * (GRID - mean) ** 2
    logpost -= logpost.max(axis=1, keepdims=True)
    w = np.exp(logpost)
    w /= w.sum(axis=1, keepdims=True)
    eap = w @ GRID
    se = np.sqrt(np.maximum(w @ GRID ** 2 - eap ** 2, 0))
    eap[used == 0], se[used == 0] = np.nan, np.nan
    return eap, se, used


def score():
    par, means = parameters()
    (OUT / "index").mkdir(parents=True, exist_ok=True)
    checks = []
    for p in periods():
        t = pd.read_parquet(OUT / "items" / f"{p}.parquet")
        res = []
        for start in range(0, len(t), 100_000):
            res.append(score_frame(t.iloc[start:start + 100_000], par, means[p]))
        eap, se, used = (np.concatenate(x) for x in zip(*res))
        out = pd.DataFrame({"ESTU_CONSECUTIVO": t["ESTU_CONSECUTIVO"], "PERIODO": p, "ses": eap.round(4),
                            "ses_se": se.round(4), "ses_items": used})
        out.to_parquet(OUT / "index" / f"{p}.parquet", index=False)
        row = dict(period=p, students=len(out), scored=int(out["ses"].notna().sum()), mean=out["ses"].mean(),
                   sd=out["ses"].std(), mean_se=out["ses_se"].mean(), mean_items=out["ses_items"].mean())
        if "ESTU_INSE_INDIVIDUAL" in t:
            inse = pd.to_numeric(t["ESTU_INSE_INDIVIDUAL"].astype("string").str.replace(",", "."), errors="coerce")
            row["corr_inse_icfes"] = pd.Series(eap).corr(pd.Series(inse.to_numpy()))
        checks.append(row)
        print(f"  {p}: mean {row['mean']:+.3f} sd {row['sd']:.3f} se {row['mean_se']:.3f} "
              f"items {row['mean_items']:.1f} inse r {row.get('corr_inse_icfes', float('nan')):.3f}", flush=True)
    pd.DataFrame(checks).to_csv(OUT / "check_inse.csv", index=False)


def main(argv):
    step = argv[0] if argv else "all"
    if step in ("items", "all"):
        items()
    if step in ("calibrate", "all"):
        calibrate()
    if step in ("score", "all"):
        score()


if __name__ == "__main__":
    main(sys.argv[1:])

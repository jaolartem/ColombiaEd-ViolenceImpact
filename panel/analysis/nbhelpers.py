"""
Helpers the first-look notebooks share: the database query, the government shading, one panel per group, the
colour table of correlations, and the calendar of an exam period.

    from panel.analysis.nbhelpers import *
"""
import warnings

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from panel.load_db import connect

warnings.filterwarnings("ignore")
plt.rcParams.update({"figure.dpi": 110, "axes.spines.top": False, "axes.spines.right": False, "font.size": 9})
_db = connect()
_cur = _db.cursor()


def q(sql):
    _cur.execute(sql)
    df = pd.DataFrame(_cur.fetchall(), columns=[d[0] for d in _cur.description])
    for c in df.columns:
        if df[c].dtype == object and df[c].map(lambda v: type(v).__name__ == "Decimal").any():
            df[c] = pd.to_numeric(df[c], errors="coerce").astype(float)
    return df


gov = q("SELECT code, YEAR(start_date) + (MONTH(start_date) - 1) / 12 a, YEAR(end_date) + (MONTH(end_date) - 1) / 12 b "
        "FROM RelationsAndConclusions.Governments")


def shade(ax, labels=True):
    for i, r in gov.iterrows():
        ax.axvspan(r["a"], r["b"], color="0.93" if i % 2 else "0.97", zorder=0)
        if labels:
            ax.text((r["a"] + r["b"]) / 2, 1.0, r["code"].replace("_", " "), transform=ax.get_xaxis_transform(),
                    ha="center", va="bottom", fontsize=6.5, color="0.4")


def panels(keys, draw, ncols=4, w=3.5, h=2.5, title=None, sharey=True, sharex=True):
    """One panel per key, on shared axes."""
    keys = list(keys)
    if not keys:
        print("(nothing to draw)")
        return
    n = len(keys)
    nc = min(ncols, n)
    nr = -(-n // nc)
    fig, axes = plt.subplots(nr, nc, figsize=(w * nc, h * nr), squeeze=False, sharey=sharey, sharex=sharex)
    for ax, k in zip(axes.flat, keys):
        draw(ax, k)
        ax.tick_params(labelbottom=True, labelsize=7)
    for ax in axes.flat[n:]:
        ax.axis("off")
    if title:
        fig.suptitle(title, y=1.0, fontweight="bold", fontsize=10)
    fig.tight_layout()
    plt.show()


def heat(corr, title, size=None, fmt="{:.2f}", vmin=-1, vmax=1, cmap="RdBu_r"):
    """A colour table: red for a strong positive relation, blue for a strong negative one, white for none."""
    corr = corr.astype(float)
    r, c = corr.shape
    w, h = size or (max(5, 0.55 * c + 2.5), max(3, 0.42 * r + 1.5))
    fig, ax = plt.subplots(figsize=(w, h))
    im = ax.imshow(corr.values, cmap=cmap, vmin=vmin, vmax=vmax, aspect="auto")
    ax.set_xticks(range(c))
    ax.set_xticklabels(corr.columns, rotation=60, ha="right", fontsize=7)
    ax.set_yticks(range(r))
    ax.set_yticklabels(corr.index, fontsize=7)
    fs = 6.5 if c <= 14 else 5
    for i in range(r):
        for j in range(c):
            v = corr.values[i, j]
            if not np.isnan(v):
                ax.text(j, i, fmt.format(v), ha="center", va="center", fontsize=fs, color="white" if abs(v) > 0.6 * vmax else "black")
    for s in ax.spines.values():
        s.set_visible(False)
    fig.colorbar(im, ax=ax, fraction=0.03, pad=0.02)
    ax.set_title(title, fontsize=9)
    fig.tight_layout()
    plt.show()


def heat_grid(mats, title, ncols=3, cell=0.36, short=None):
    """Several colour tables side by side, on one scale (-1 blue, 0 white, +1 red), to compare logics."""
    mats = {k: v.astype(float) for k, v in mats.items() if v is not None and v.notna().values.any()}
    if not mats:
        print("(nothing to draw)")
        return
    first = next(iter(mats.values()))
    r, c = first.shape
    n = len(mats)
    nc = min(ncols, n)
    nr = -(-n // nc)
    w, h = cell * c + 1.6, cell * r + 1.2
    fig, axes = plt.subplots(nr, nc, figsize=(w * nc, h * nr), squeeze=False)
    labels = [short.get(x, x) for x in first.columns] if short else list(first.columns)
    for idx, (ax, (k, m)) in enumerate(zip(axes.flat, mats.items())):
        im = ax.imshow(m.values, cmap="RdBu_r", vmin=-1, vmax=1, aspect="auto")
        ax.set_xticks(range(c))
        ax.set_xticklabels(labels, rotation=70, ha="right", fontsize=6)
        ax.set_yticks(range(r))
        ax.set_yticklabels(labels if idx % nc == 0 else [], fontsize=6)
        for i in range(r):
            for j in range(c):
                v = m.values[i, j]
                if not np.isnan(v) and i != j:
                    ax.text(j, i, f"{v:.1f}".replace("0.", ".").replace("-.", "-."), ha="center", va="center", fontsize=5,
                            color="white" if abs(v) > 0.6 else "black")
        for s in ax.spines.values():
            s.set_visible(False)
        ax.set_title(k, fontsize=8)
    for ax in axes.flat[n:]:
        ax.axis("off")
    fig.subplots_adjust(wspace=0.06, hspace=0.55)
    fig.colorbar(im, ax=axes.ravel().tolist(), fraction=0.015, pad=0.01)
    fig.suptitle(title, fontweight="bold", fontsize=10)
    plt.show()


def calendar(period):
    return np.where(np.asarray(period) % 10 == 1, "B", "A")


VERDICT_COLOURS = {"as expected": "#d9ead3", "not expected": "#f4b6b6", "no signal": "#eeeeee", "no data": "#ffffff"}


def verdict_style(df, col="verdict"):
    """Colour each row's verdict: green as expected, red not expected, grey no signal."""
    return df.style.apply(lambda s: [f"background-color: {VERDICT_COLOURS.get(v, '')}" for v in s], subset=[col]) \
        .format(precision=3).hide(axis="index")


def corr_style(df):
    return df.style.background_gradient(cmap="RdBu_r", vmin=-1, vmax=1).format("{:.2f}", na_rep="")

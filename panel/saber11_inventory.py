"""
What each Saber 11 period file holds, the DataIcfes copies (2026-12-03) beside the files loaded before:
rows (all, ESTUDIANTE, INDIVIDUAL), columns, and the answers to every household and family question.

    python -m panel.saber11_inventory

Writes output/saber11/inventory_periods.csv (one row per period: rows, columns, columns only in the old or only in
the new file, students loaded in Education_Outcomes.Students) and output/saber11/inventory_items.csv (one row per
period, question and answer, with its count). The household questions are the fami_* columns and the student's own
estu_ ones about home, work and habits; scores and identifiers are left out.
"""
import csv
import re
from pathlib import Path

import pandas as pd

from panel.load_db import connect
from panel.paths import source_data

NEW = [source_data() / "dataicfes_saber11_completo", source_data() / "dataicfes_saber11_2023_2025"]
OLD = source_data() / "3. Resultados Saber11"
OUT = Path("output/saber11")
ITEM = re.compile(r"^(FAMI_|ESTU_(HORAS|DEDICACION|TIEMPO|DESPLAZA|NUM|COMUNIDAD|TIPOREMUNERACION|TRABAJA|INSE|NSE|"
                  r"DISCAPACIDAD|REPITE|GRADO|ETNIA|TIENEETNIA|GRUPOETNIA|ESTRATO|ESTUDIANTE))")


def period_of(name: str):
    m = re.search(r"(?:SB11_|Data_Icfes_SABER11_|Examen_Saber_11_)(\d{4})[-_]?(\d)", name, re.I)
    return int(m.group(1) + m.group(2)) if m else None


def reader(path: Path):
    """Rows of the file as dicts with upper-case keys, whatever its separator and encoding."""
    head = path.open("rb").readline()
    if b"\xc2\xac" in head:
        sep, enc = "¬", "utf-8"
    elif b"\xac" in head:
        sep, enc = "¬", "latin-1"
    elif b";" in head and b"|" not in head:
        sep, enc = ";", "utf-8"
    else:
        sep = "|"
        try:
            path.open("rb").read(2_000_000).decode("utf-8")
            enc = "utf-8"
        except UnicodeDecodeError:
            enc = "latin-1"
    f = path.open(encoding=enc, errors="replace", newline="")
    quoting = csv.QUOTE_MINIMAL if sep == ";" else csv.QUOTE_NONE
    rows = csv.reader((line.replace("\r", "") for line in f), delimiter=sep, quoting=quoting)
    header = [h.strip().upper() for h in next(rows)]
    return header, rows


def survey(path: Path):
    header, rows = reader(path)
    items = [i for i, h in enumerate(header) if ITEM.match(h)]
    who = header.index("ESTU_ESTUDIANTE") if "ESTU_ESTUDIANTE" in header else None
    counts, n, ind = {}, 0, 0
    for r in rows:
        if len(r) != len(header):
            continue
        n += 1
        if who is not None and r[who].strip().upper() == "INDIVIDUAL":
            ind += 1
            continue
        for i in items:
            k = (header[i], r[i].strip())
            counts[k] = counts.get(k, 0) + 1
    return header, n, ind, counts


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    new = {period_of(f.name): f for d in NEW if d.is_dir() for f in sorted(d.glob("Examen_Saber_11_*.txt"))}
    old = {period_of(f.name): f for f in sorted(OLD.iterdir()) if period_of(f.name)}
    db = connect()
    loaded = pd.read_sql("SELECT exam_period_id p, COUNT(*) n FROM Education_Outcomes.Students GROUP BY 1", db)
    db.close()
    # inside the files the second semester of 2019-2022 is 20194 ... 20224
    loaded["p"] = loaded["p"].map(lambda p: p - 2 if p % 10 == 4 else p)
    loaded = loaded.groupby("p")["n"].sum().to_dict()
    periods, items = [], []
    for p in sorted(new, reverse=True):
        header, n, ind, counts = survey(new[p])
        row = dict(period=p, rows=n, individual=ind, students=n - ind, columns=len(header), loaded=loaded.get(p, 0))
        if p in old:
            old_header, *_ = reader(old[p])
            row.update(old_file=old[p].name, old_columns=len(old_header),
                       only_new=" ".join(sorted(set(header) - set(old_header))),
                       only_old=" ".join(sorted(set(old_header) - set(header))))
        periods.append(row)
        items += [dict(period=p, item=k, answer=v, n=c) for (k, v), c in counts.items()]
        print(f"  {p}: {n:,} rows ({ind:,} individual), {len(header)} columns, loaded {loaded.get(p, 0):,}", flush=True)
    pd.DataFrame(periods).to_csv(OUT / "inventory_periods.csv", index=False)
    pd.DataFrame(items).to_csv(OUT / "inventory_items.csv", index=False)


if __name__ == "__main__":
    main()

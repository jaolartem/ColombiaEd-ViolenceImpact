"""
Where each Saber 11 taker comes from: nationality, document type and country of residence, read from the same ICFES
period files as panel.dataicfes, which did not keep them (decision 104).

    python -m panel.saber_origin [--data "/datos/investigacion/Data/3. Resultados Saber11"]

ESTU_NACIONALIDAD and ESTU_TIPODOCUMENTO show the Venezuelan takers: by nationality, and by the documents
Colombia gave them (PEP, PPT, foreigner's ID, passport). The files carry no victim status; only SIMAT does.

Loads Education_Outcomes.StudentOrigin, one row per taker (ESTU_CONSECUTIVO, the id of Students).
"""
import argparse
import csv
import tempfile
from pathlib import Path

import pandas as pd

from panel.dataicfes import files, to_tsv
from panel.load_db import connect, load

DATA = Path("/datos/investigacion/Data/3. Resultados Saber11")
FIELDS = {"ESTU_CONSECUTIVO": "student_id", "ESTU_NACIONALIDAD": "nationality", "ESTU_TIPODOCUMENTO": "document_type",
          "ESTU_PAIS_RESIDE": "country_of_residence"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, default=DATA)
    args = ap.parse_args()
    db = connect()
    cur = db.cursor()
    cur.execute("TRUNCATE TABLE Education_Outcomes.StudentOrigin")
    with tempfile.TemporaryDirectory() as tmpdir:
        for periodo, path in files(args.data):
            tsv = Path(tmpdir) / "file.tsv"
            encoding = to_tsv(path, tsv)
            header = pd.read_csv(tsv, sep="\t", nrows=0, encoding=encoding, quoting=csv.QUOTE_NONE).columns
            wanted = [h for h in header if str(h).strip().upper() in FIELDS]
            if "ESTU_CONSECUTIVO" not in [str(h).strip().upper() for h in wanted] or len(wanted) < 2:
                print(f"  {path.name:<40} {periodo}  no nationality or document type")
                tsv.unlink()
                continue
            n = 0
            for chunk in pd.read_csv(tsv, sep="\t", dtype=str, usecols=wanted, encoding=encoding, quoting=csv.QUOTE_NONE,
                                     chunksize=200_000, on_bad_lines="skip", encoding_errors="replace"):
                chunk.columns = [FIELDS[str(c).strip().upper()] for c in chunk.columns]
                for c in FIELDS.values():
                    if c not in chunk:
                        chunk[c] = None
                    else:
                        chunk[c] = chunk[c].str.strip().str.upper().str.slice(0, 40)
                chunk = chunk.dropna(subset=["student_id"])
                load_quiet(cur, chunk)
                n += len(chunk)
            tsv.unlink()
            print(f"  {path.name:<40} {periodo}  {n:,} takers", flush=True)
    db.commit()
    cur.execute("SELECT nationality, COUNT(*) FROM Education_Outcomes.StudentOrigin GROUP BY 1 ORDER BY 2 DESC LIMIT 8")
    print("  nationalities:", cur.fetchall())


def load_quiet(cur, df):
    import contextlib
    import io
    with contextlib.redirect_stdout(io.StringIO()):
        load(cur, "Education_Outcomes.StudentOrigin", df, list(FIELDS.values()))


if __name__ == "__main__":
    main()

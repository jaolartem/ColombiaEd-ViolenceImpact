"""
Who sits Saber 11, read again from the period files: the kind of taker, where the taker lives, and the
socio-economic index.

    python -m panel.takers [--data FOLDER]

From each Saber 11 file (panel.dataicfes.files):
- ESTU_ESTUDIANTE (2009 onwards): whether the taker sits as a school's student or not (graduates and
  validating candidates sit on their own). The share of takers outside the school is the trace of schools
  that send their best and the rest later (decision 47, selection);
- ESTU_COD_RESIDE_MCPIO (2005 onwards): the municipality where the taker lives, which is where the
  cohort's exposure to violence is measured;
- ESTU_INSE_INDIVIDUAL and ESTU_NSE_ESTABLECIMIENTO (2014-2 onwards): ICFES's socio-economic index of the
  taker and the socio-economic level of the school.

Validation (printed per file): a residence code that is not a municipality is left empty.

Updates Education_Outcomes.Students (taker_type, residence_municipality_id, inse, school_nse).
"""
import argparse
import csv
import tempfile
from pathlib import Path

import pandas as pd

from panel import dane
from panel.dataicfes import DEFAULT_DATA, files, load_tsv, to_tsv
from panel.load_db import connect

WANT = ["ESTU_CONSECUTIVO", "ESTU_ESTUDIANTE", "ESTU_COD_RESIDE_MCPIO", "ESTU_INSE_INDIVIDUAL", "ESTU_NSE_ESTABLECIMIENTO"]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA)
    folder = parser.parse_args().data
    known = set(dane.municipalities()["cod_mpio"])
    db = connect()
    cur = db.cursor()
    cur.execute("DROP TABLE IF EXISTS Education_Outcomes._takers")
    cur.execute("CREATE TABLE Education_Outcomes._takers (student_id VARCHAR(40) PRIMARY KEY, taker_type VARCHAR(40), "
                "residence_municipality_id INT, inse FLOAT, school_nse VARCHAR(10))")
    with tempfile.TemporaryDirectory() as tmp:
        for periodo, path in files(folder):
            tsv = Path(tmp) / "file.tsv"
            encoding = to_tsv(path, tsv)
            header = [str(h).strip().upper() for h in pd.read_csv(tsv, sep="\t", nrows=0, encoding=encoding, quoting=csv.QUOTE_NONE).columns]
            want = [h for h in WANT if h in header]
            if len(want) < 2:
                tsv.unlink()
                print(f"  {path.name:<40} {periodo}  nothing to read")
                continue
            outside = 0
            for chunk in pd.read_csv(tsv, sep="\t", dtype=str, encoding=encoding, quoting=csv.QUOTE_NONE, chunksize=500_000,
                                     usecols=lambda c: str(c).strip().upper() in want, on_bad_lines="skip", encoding_errors="replace"):
                chunk.columns = [str(c).strip().upper() for c in chunk.columns]
                get = lambda c: chunk[c] if c in chunk else pd.Series(pd.NA, index=chunk.index)
                code = dane.normalize_code(get("ESTU_COD_RESIDE_MCPIO"))
                ok = code.isin(known)
                outside += int((code.notna() & ~ok).sum())
                out = pd.DataFrame({
                    "student_id": chunk["ESTU_CONSECUTIVO"].str.strip(),
                    "taker_type": get("ESTU_ESTUDIANTE").astype("string").str.strip().str.upper().str.slice(0, 40),
                    "residence_municipality_id": pd.to_numeric(code.where(ok), errors="coerce").astype("Int64"),
                    "inse": pd.to_numeric(get("ESTU_INSE_INDIVIDUAL").astype("string").str.replace(",", "."), errors="coerce"),
                    "school_nse": get("ESTU_NSE_ESTABLECIMIENTO").astype("string").str.strip().str.slice(0, 10),
                }).dropna(subset=["student_id"]).drop_duplicates("student_id")
                load_tsv(cur, "Education_Outcomes._takers", out,
                         ["student_id", "taker_type", "residence_municipality_id", "inse", "school_nse"], tmp)
            tsv.unlink()
            print(f"  {path.name:<40} {periodo}  {', '.join(want[1:])}; {outside:,} residence codes outside a municipality", flush=True)
    cur.execute("""UPDATE Education_Outcomes.Students s JOIN Education_Outcomes._takers t ON t.student_id = s.id
                   SET s.taker_type = t.taker_type, s.residence_municipality_id = t.residence_municipality_id,
                       s.inse = t.inse, s.school_nse = t.school_nse""")
    print(f"  Students: {cur.rowcount:,} rows updated")
    cur.execute("DROP TABLE Education_Outcomes._takers")
    db.commit()
    db.close()


if __name__ == "__main__":
    main()

"""
Which of the questions ICFES asks each Saber 11 student weigh most on their score, period by period, 1996-1 to 2025-2.

    python -m panel.saber11_drivers [period ... | all]   (no argument: the periods not done yet)

What enters and why:

1. Questions: every column of the DataIcfes period file (decision 108) that is a question to the student or about
   their household (ESTU_, FAMI_, ECON_), as it comes, each answer its own category. Left out, with the reason in
   output/saber11/drivers/columns_<period>.csv:
   - identifiers, codes and names (documents, municipalities, departments, schools, desired programmes);
   - what comes from the exam itself (scores, levels, percentiles, rank ESTU_PUESTO, expected scores);
   - ICFES's own computed indices (ESTU_INSE_INDIVIDUAL, ESTU_NSE_*): reported apart, for comparison;
   - questions with more than 30 answers of at least 0.5% each (codes, not categories);
   - ESTU_PILOPAGA and ESTU_GENERACIONE (Ser Pilo Paga, Generacion E): those programmes were granted by the Saber 11
     score itself, so they cannot explain it.
   Age is the exam year minus the birth year (Education_Outcomes.Students), in bands; where the birth year is not
   loaded (1996-1999) the file's own ESTU_EDAD, in the same bands.
   An answer given by less than 0.5% of students goes to "otra"; a blank is its own category, "sin respuesta",
   because not answering also says something.
   School columns (COLE_, and the school fee the student reports, ESTU_VALORPENSIONCOLEGIO) are not questions to the student; they enter only as one block, at the end, to show how much
   the school adds on top of everything the student said.
2. Score: mean of the four tests every period has (mathematics, reading, social sciences, natural sciences), from
   Education_Outcomes.StudentScores, joined by student id = ESTU_CONSECUTIVO and period . Only students with the four tests. Each period alone, so the scale of the year does not
   matter.
3. Measures, for each question:
   - alone: share of the score's variance it explains by itself (R2, eta squared);
   - unique: what is lost if it is taken out of the model with all the others;
   - Shapley: its fair share of the R2 of the model with all questions, averaging what it adds over random orders
     of entry (200 orders, seed 20261203). This is the ranking measure: shares add up to the total R2, and
     questions that say the same thing (mother's and father's education) split what they share.
   - F test of the unique part, with its p value. With half a million students almost everything is significant;
     the size of the effect is what tells what matters.
   All from the matrix of cross-products of the answers (ordinary least squares, one dummy per answer).

Writes output/saber11/drivers/<period>.csv and research/saber11_drivers.csv (all periods together).
"""
import csv
import re
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from pandas.api.types import union_categoricals
from scipy import stats

from panel.load_db import connect
from panel.paths import source_data
from panel.saber11_inventory import period_of

DATA = [source_data() / "dataicfes_saber11_completo", source_data() / "dataicfes_saber11_2023_2025"]
OUT = Path("output/saber11/drivers")
SUMMARY = Path("research/saber11_drivers.csv")
SEED = 20261203
ORDERS = 200
RARE = 0.005
MAX_LEVELS = 30
SKIP = ("PUNT_", "DESEMP_", "PERCENTIL_", "ESTU_PUESTO", "ESTU_PUNT_ESPERADO", "ESTU_CONSECUTIVO", "ESTU_ESTUDIANTE",
        "PERIODO", "ESTU_TIPODOCUMENTO", "ESTU_FECHANACIMIENTO", "ESTU_INSE", "ESTU_NSE", "ESTU_AGREGADO",
        "ESTU_PILOPAGA", "ESTU_GENERACIONE")   # Ser Pilo Paga, Generacion E: granted by the score itself
SCHOOL = ("COLE_", "ESTU_VALORPENSIONCOLEGIO")   # the school's fee describes the school, not the student
CODEISH = re.compile(r"(^|_)(COD|NOMBRE|MCPIO|MPIO|DEPTO|DEPT|DANE|SNP|FECHA|IES|PAIS)")


def layout(path: Path):
    head = path.open("rb").readline()
    if b"\xc2\xac" in head:
        return "¬", "utf-8", 3
    if b"\xac" in head:
        return "¬", "latin-1", 3
    if b";" in head and b"|" not in head:
        return ";", "utf-8", 0
    try:
        path.open("rb").read(2_000_000).decode("utf-8")
        return "|", "utf-8", 3
    except UnicodeDecodeError:
        return "|", "latin-1", 3


def decide(columns):
    keep, why = [], {}
    for c in columns:
        if c.startswith(SKIP):
            why[c] = "del examen, identificador o índice calculado por el ICFES"
        elif not c.startswith(("ESTU_", "FAMI_", "ECON_", "COLE_")):
            why[c] = "no es pregunta al estudiante ni al hogar"
        elif c.startswith("COLE_") and CODEISH.search(c):
            why[c] = "código o nombre del colegio"
        elif not c.startswith("COLE_") and CODEISH.search(c):
            why[c] = "código, nombre o fecha"
        else:
            keep.append(c)
    return keep, why


def load(path: Path, period: int):
    sep, enc, quoting = layout(path)
    header = pd.read_csv(path, sep=sep, encoding=enc, quoting=quoting, nrows=0, encoding_errors="replace").columns
    upper = [h.strip().strip('"').upper() for h in header]
    keep, why = decide(upper)
    pick = [header[upper.index(c)] for c in keep] + [header[upper.index("ESTU_CONSECUTIVO")]]
    who = header[upper.index("ESTU_ESTUDIANTE")] if "ESTU_ESTUDIANTE" in upper else None
    if who:
        pick.append(who)
    parts = {}
    for chunk in pd.read_csv(path, sep=sep, encoding=enc, quoting=quoting, dtype=str, usecols=pick,
                             chunksize=100_000, encoding_errors="replace", on_bad_lines="skip"):
        chunk.columns = [c.strip().strip('"').upper() for c in chunk.columns]
        if who:
            chunk = chunk[chunk["ESTU_ESTUDIANTE"].fillna("").str.strip().str.upper() != "INDIVIDUAL"]
        for c in chunk.columns:
            v = chunk[c].str.strip()
            if c != "ESTU_CONSECUTIVO":
                v = v.str.lower()
            parts.setdefault(c, []).append(v.astype("category"))
    data = pd.DataFrame({c: union_categoricals(v, ignore_order=True) for c, v in parts.items()})
    return data.drop(columns=[c for c in ("ESTU_ESTUDIANTE",) if c in data]), why


def scores(db, period: int):
    s = pd.read_sql("SELECT s.id, s.birth_year, sc.math, sc.critical_reading, sc.social_citizenship, "
                    "sc.natural_sciences FROM Education_Outcomes.Students s "
                    "JOIN Education_Outcomes.StudentScores sc ON sc.student_id = s.id "
                    f"WHERE s.exam_period_id = {period}", db)
    tests = ["math", "critical_reading", "social_citizenship", "natural_sciences"]
    s = s.dropna(subset=tests)
    s["score"] = s[tests].mean(axis=1)
    age = (period // 10) - s["birth_year"]
    s["EDAD"] = pd.cut(age, [0, 15, 16, 17, 18, 19, 21, 25, 200], labels=["15 o menos", "16", "17", "18", "19",
                                                                         "20-21", "22-25", "26 o más"]).astype(str)
    s.loc[age.isna() | (age < 10) | (age > 90), "EDAD"] = np.nan
    return s[["id", "score", "EDAD"]]


def levels(v: pd.Series):
    """The answers that become their own dummy: those with at least 0.5% of students; the rest is 'otra'."""
    share = v.value_counts(normalize=True, dropna=True)
    return list(share[share >= RARE].index)


def design(data: pd.DataFrame, elements):
    """One block of dummies per question; the most frequent answer is the reference."""
    blocks, cats = {}, {}
    for e in elements:
        v = data[e].astype("object")
        lv = levels(data[e])
        v = v.where(v.isin(lv), other=np.where(v.isna(), "sin respuesta", "otra"))
        names = pd.Series(v).value_counts()
        names = [n for n in names.index if names[n] / len(v) >= 0.0005]
        ref = names[0]
        cats[e] = names
        blocks[e] = [(e, n) for n in names[1:]]
        data[e] = pd.Categorical(v, categories=names)
    return blocks, cats


def gram(data, blocks, y):
    """Centred cross-products, accumulated 100,000 students at a time to keep memory low."""
    cols = [c for b in blocks.values() for c in b]
    n, k = len(data), len(cols)
    G, b, s = np.zeros((k, k)), np.zeros(k), np.zeros(k)
    codes = {e: (data[e].cat.codes.to_numpy(), list(data[e].cat.categories)) for e in blocks}
    for start in range(0, n, 100_000):
        stop = min(start + 100_000, n)
        X = np.zeros((stop - start, k), dtype=np.float32)
        for j, (e, name) in enumerate(cols):
            code, names = codes[e]
            X[:, j] = code[start:stop] == names.index(name)
        G += X.T.astype(np.float64) @ X
        b += X.T.astype(np.float64) @ y[start:stop]
        s += X.sum(axis=0)
    m = s / n
    G -= n * np.outer(m, m)
    b -= m * y.sum()
    yc = y - y.mean()
    return G, b, float(yc @ yc), cols


def r2_of(G, b, yy, idx):
    if not idx:
        return 0.0
    sub = np.ix_(idx, idx)
    beta, *_ = np.linalg.lstsq(G[sub], b[idx], rcond=None)
    return float(b[idx] @ beta) / yy


def analyse(period: int, path: Path, db):
    t0 = time.time()
    data, why = load(path, period)
    sc = scores(db, period)
    data["ESTU_CONSECUTIVO"] = data["ESTU_CONSECUTIVO"].astype(str)
    data = data.merge(sc, left_on="ESTU_CONSECUTIVO", right_on="id", how="inner")
    if "ESTU_EDAD" in data:   # the file's own age stands in where the birth year is not loaded (1996-1999)
        if data["EDAD"].notna().mean() < 0.5:
            age = pd.to_numeric(data["ESTU_EDAD"].astype(str), errors="coerce")
            data["EDAD"] = pd.cut(age, [0, 15, 16, 17, 18, 19, 21, 25, 200],
                                  labels=["15 o menos", "16", "17", "18", "19", "20-21", "22-25", "26 o más"]).astype(str)
            data.loc[age.isna() | (age < 10) | (age > 90), "EDAD"] = np.nan
        data = data.drop(columns="ESTU_EDAD")
    y = data["score"].to_numpy(dtype=float)
    candidates = [c for c in data.columns if c not in ("ESTU_CONSECUTIVO", "id", "score")]
    student, school = [], []
    for c in candidates:
        lv = levels(data[c])
        if data[c].notna().mean() < 0.02:
            why[c] = "casi nadie la contesta (menos del 2%)"
        elif len(lv) > MAX_LEVELS:
            why[c] = f"más de {MAX_LEVELS} respuestas frecuentes: es un código, no una categoría"
        elif len(lv) < 1 or (len(lv) == 1 and data[c].notna().mean() > 0.99):
            why[c] = "todos contestan lo mismo"
        else:
            (school if c.startswith(SCHOOL) else student).append(c)
    blocks, cats = design(data, student + school)
    G, b, yy, cols = gram(data, blocks, y)
    pos = {e: [i for i, c in enumerate(cols) if c[0] == e] for e in blocks}
    n = len(data)

    cache = {}

    def r2(group):
        key = frozenset(group)
        if key not in cache:
            cache[key] = r2_of(G, b, yy, sorted(i for e in group for i in pos[e]))
        return cache[key]

    full = r2(student)
    rng = np.random.default_rng(SEED)
    shap = dict.fromkeys(student, 0.0)
    for _ in range(ORDERS):
        order = list(rng.permutation(student))
        prev, done = 0.0, []
        for e in order:
            done.append(e)
            now = r2(done)
            shap[e] += now - prev
            prev = now
    p_full = sum(len(pos[e]) for e in student)
    rows = []
    for e in student:
        alone = r2([e])
        unique = full - r2([x for x in student if x != e])
        df1, df2 = len(pos[e]), n - p_full - 1
        F = (unique / df1) / ((1 - full) / df2) if df1 and full < 1 else np.nan
        rows.append(dict(period=period, element=e, level="hogar" if e.startswith(("FAMI_", "ECON_")) else "estudiante",
                         answers=len(cats[e]), answered=round(float(data[e].ne("sin respuesta").mean()), 4),
                         alone_r2=round(alone, 5), unique_r2=round(unique, 5), shapley_r2=round(shap[e] / ORDERS, 5),
                         share=round(shap[e] / ORDERS / full, 4) if full else np.nan, F=round(F, 2),
                         p=float(stats.f.sf(F, df1, df2)) if np.isfinite(F) else np.nan))
    out = pd.DataFrame(rows).sort_values("shapley_r2", ascending=False)
    out["rank"] = range(1, len(out) + 1)
    with_school = r2(student + school) if school else full
    out["students"], out["r2_all"], out["r2_with_school"] = n, round(full, 4), round(with_school, 4)
    OUT.mkdir(parents=True, exist_ok=True)
    out.to_csv(OUT / f"{period}.csv", index=False)
    pd.DataFrame([dict(column=c, reason=r) for c, r in why.items()] +
                 [dict(column=c, reason="colegio: entra solo como bloque al final") for c in school]
                 ).to_csv(OUT / f"columns_{period}.csv", index=False)
    top = ", ".join(f"{r.element} {r.share:.0%}" for r in out.head(4).itertuples())
    print(f"  {period}: {n:,} students, {len(student)} questions, R2 {full:.3f} (with school {with_school:.3f}); "
          f"{top}  [{time.time() - t0:.0f} s]", flush=True)
    return out


TOPICS = [  # (topic, regular expression on the column name); the first that matches wins
    ("educación de la madre", r"EDUCACIONMADRE|LEE_ESCRIBE_MADRE"),
    ("educación del padre", r"EDUCACIONPADRE|LEE_ESCRIBE_PADRE"),
    ("hábitos (lectura, internet)", r"DEDICACION"),
    ("planes y aspiraciones", r"PROX_ANNO|CARR|RAZONINSTITUTO|INSTPOR|PROGPOR|POR_|SALARIO_ESPERADO|EXPECTATIVAS|"
                              r"INGRESAR|PRESTIGIO|TIPOCARRERA|PROGORIENTACION"),
    ("ingreso del hogar", r"ING_FMILIAR|INGRESOFMILIAR|APORTANTES|SITUACIONECONOMICA"),
    ("estrato y SISBEN", r"ESTRATO|SISBEN"),
    ("trabajo de los padres", r"OCUPA|TRABAJOLABOR"),
    ("bienes y servicios del hogar", r"TIENE(?!ETNIA)|AUTOMOVIL|COMPUTADOR|INTERNET$|LAVADORA|MICROONDAS|HORNO|NEVERA|DVD|"
                                     r"CELULAR|TELEFONO|TELEVIS|MOTOCICLETA|ACUEDUCTO|ALCANTARILLADO|ASEO|ELECTRICIDAD|"
                                     r"ESTUFA|SANITARIO|PISOS|CUARTOS|DORMITORIOS|VIVIENDA"),
    ("libros", r"NUMLIBROS"),
    ("alimentación", r"FAMI_COME"),
    ("tamaño del hogar y hermanos", r"PERSONASHOGAR|HERMANO|NUM_HER|NUMHIJOS"),
    ("edad", r"^EDAD$"),
    ("grado y trayectoria escolar", r"GRADO|REPROBO|REPITE|VECES|TERMINO|MATRICULA|PREESCOLAR|COLEGIOACTUAL|COLEGIO_ACTUAL|"
                                    r"CUANTOS|RETIRO|ANTECEDENTES|VALIDACION"),
    ("trabajo del estudiante", r"TRABAJA|REMUNERA|SALARIO$|RECIBESALARIO|HORASTRAB|SOST_PERSONAL"),
    ("sexo", r"GENERO"),
    ("etnia y comunidad", r"ETNIA|COMUNIDAD"),
    ("zona y traslado", r"AREA|ZONA|DESPLAZA|TIEMPOCASA|NACIONALIDAD"),
    ("discapacidad", r"DISCAPACIDAD"),
]


def topic_of(element: str):
    for name, rx in TOPICS:
        if re.search(rx, element):
            return name
    return "otra"


def topics():
    """Shapley shares add up, so a topic's weight is the sum of its questions' shares (research/saber11_drivers_topics.csv)."""
    d = pd.read_csv(SUMMARY)
    d["topic"] = d["element"].map(topic_of)
    t = d.groupby(["period", "topic"]).agg(questions=("element", "size"), shapley_r2=("shapley_r2", "sum"),
                                           share=("share", "sum"), r2_all=("r2_all", "first")).reset_index()
    t["rank"] = t.groupby("period")["share"].rank(ascending=False, method="first").astype(int)
    t.sort_values(["period", "rank"]).to_csv(Path("research/saber11_drivers_topics.csv"), index=False)
    return t


def main(argv):
    files = {period_of(f.name): f for d in DATA for f in sorted(d.glob("Examen_Saber_11_*.txt"))}
    if argv == ["all"]:
        argv = [str(p) for p in sorted(files, reverse=True)]
    wanted = [int(a) for a in argv] or [p for p in sorted(files, reverse=True) if not (OUT / f"{p}.csv").exists()]
    db = connect()
    for p in wanted:
        analyse(p, files[p], db)
    db.close()
    parts = [pd.read_csv(f) for f in sorted(OUT.glob("[0-9]*.csv"))]
    pd.concat(parts).to_csv(SUMMARY, index=False, quoting=csv.QUOTE_MINIMAL)
    topics()


if __name__ == "__main__":
    main(sys.argv[1:])

"""
Name archaeology: which published names are the same contracting unit, and which are not.

The problem: SECOP files one entity under many names ("BOGOTA D.C. - SECRETARIA DE GOBIERNO",
"SECRETARIA DISTRITAL DE GOBIERNO 1"), abbreviates ("Sec Edu", "Min Educacion", "I.E."), and one NIT
holds many dependencies (Bogota's secretariats, the SENA's regionals). A NIT is a legal person, not the
unit that contracted, so the unit here is NIT + dependency. Some contracts carry no NIT at all.

The rule: code settles what it can settle deterministically, and nothing is merged without a recorded
reason. Every rule is a row of research/abbreviations.csv (pattern, expansion, who added it); every
judgment beyond the rules is a row of research/name_decisions.csv (who decided, on what evidence). What
code cannot settle goes to a review queue (research/name_review/), read by agents in batches and
spot-checked by the researcher.

Steps for entities:
1. clean: accents off, capitals, dots out of acronyms (E.S.E. -> ESE), "-" and "/" as separators,
   trailing junk ("//", "(oficial)", " 1") out; an acronym in brackets is kept apart.
2. expand: the abbreviation rules for the entity scope.
3. strip the parent: the territorial head ("BOGOTA DISTRITO CAPITAL", "ALCALDIA DE TULUA",
   "DEPARTAMENTO DE CUNDINAMARCA", "... DE LA ALCALDIA MAYOR DE BOGOTA") and the NIT's own name; what
   is left is the dependency. Nothing left: the central unit (the mayoralty, the governorship, the head
   office).
4. key: stop words and the qualifiers DISTRITAL / MUNICIPAL / DEPARTAMENTAL out, a trailing acronym
   that only repeats the initials out. The unit is (NIT, key).
5. decisions: merges and splits from name_decisions.csv.
6. no NIT: a name is given a NIT only when exactly one unit in the same place has the same key.
7. review queue: keys of one NIT that look alike, keys with no recognisable dependency, and names
   without a NIT that matched none or several units.

Use:
    python -m panel.names entities            # build, write the queue, load the tables
    python -m panel.names entities --dry      # build and write the queue only
"""
import argparse
import difflib
import glob
import re
import unicodedata
from pathlib import Path

import pandas as pd

ABBREVIATIONS = Path("research/abbreviations.csv")
DECISIONS = Path("research/name_decisions.csv")
DECISION_COLUMNS = ["id", "scope", "action", "nit", "from_key", "to_key", "name", "place", "true_nit", "meaning",
                    "evidence", "confidence", "proposed_by", "decided_by", "date"]
REVIEW = Path("research/name_review")

STOP = {"DE", "DEL", "LA", "LAS", "EL", "LOS", "Y", "E", "EN", "PARA", "A", "AL"}
TERRITORIAL = {"ALCALDIA", "GOBERNACION", "MAYOR", "MUNICIPIO", "MUNICIPAL", "DISTRITO", "DISTRITAL",
               "ESPECIAL", "CAPITAL", "DEPARTAMENTO", "DEPARTAMENTAL", "TURISTICO", "CULTURAL", "HISTORICO",
               "INDUSTRIAL", "PORTUARIO", "BIODIVERSO", "ECOTURISTICO", "DEPORTIVO", "SANTIAGO", "COLOMBIA",
               "REPUBLICA", "ADMINISTRACION", "CENTRAL", "NIVEL",
               "CIENCIA", "TECNOLOGIA", "TECNOLOGICA", "INNOVACION"}   # Medellin, distrito especial since 2021
ANCHORS = {"ALCALDIA", "GOBERNACION", "MUNICIPIO"}           # a head always names one of these, or a place
QUALIFIERS = {"DISTRITAL", "MUNICIPAL", "DEPARTAMENTAL", "MUNICIPIO", "DISTRITO"}
TRAILING = {"MUNICIPIO", "MUNICIPAL", "DISTRITO", "DISTRITAL", "DEPARTAMENTO", "DEPARTAMENTAL"}
RECENT = 2022                                                # rows filed since then come from SECOP II
PROTECT = {"REGIONAL", "SECCIONAL", "ZONAL", "TERRITORIAL", "PROVINCIAL", "LOCALIDAD"}   # a place after these is the unit
TERRITORIAL_NAME = re.compile(r"(ALCALDIA|GOBERNACION|MUNICIPIO|DISTRITO|CONCEJO|PERSONERIA)")
DEPENDENCY = re.compile(
    r"\b(SECRETARIA|OFICINA|REGIONAL|SECCIONAL|LOCALIDAD|FONDO|INSTITUTO|UNIDAD|DEPARTAMENTO ADMINISTRATIVO|"
    r"DIRECCION|SUBDIRECCION|GERENCIA|HOSPITAL|EMPRESA SOCIAL|INSTITUCION EDUCATIVA|CENTRO|CONCEJO|PERSONERIA|"
    r"CONTRALORIA|VEEDURIA|EMPRESA|AGENCIA|SEDE|DIVISION|BATALLON|BRIGADA|COMANDO|DIVISION|ESCUELA|"
    r"COLEGIO|AREA|ZONAL|SUPERINTENDENCIA|CORPORACION|CAJA|INSPECCION|ESTACION|POLICIA|FUERZA|ARMADA|"
    r"TRIBUNAL|JUZGADO|CONSEJO|COMISION|PROGRAMA|PLAN|DESPACHO|ASAMBLEA|TERMINAL|LOTERIA|BIBLIOTECA)\b")


# ----------------------------------------------------------------------------------------------- text
def plain(text) -> str:
    return unicodedata.normalize("NFKD", str(text)).encode("ascii", "ignore").decode().upper()


def collapse(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def clean(text) -> tuple:
    """(segments, bracketed acronyms) of a published name."""
    t = plain(text)
    if re.fullmatch(r"\s*\((.*)\)\s*", t):                  # "(SECRETARIA DISTRITAL DE INTEGRACION SOCIAL)"
        t = t.strip()[1:-1]
    acronyms = [collapse(a.replace(".", "")) for a in re.findall(r"\(([A-Z0-9 .&]{2,15})\)", t)]
    t = re.sub(r"\([^)]*\)", " ", t)
    t = re.sub(r"(?<=\b[A-Z])\.(?=[A-Z]\b)", " ", t)          # D.C -> D C, so the rules see the letters
    t = t.replace(".", " ")
    t = re.sub(r"\s*[-/–—|]+\s*", " - ", t)
    t = re.sub(r"[^A-Z0-9 \-&]", " ", t)
    segments = []
    for s in t.split(" - "):
        s = re.sub(r"(?<!\bNO)(?<!\bN)(?<!\bNRO)(?<!\bNUMERO)(\s\d{1,2})+$", "", collapse(s))
        # "SECRETARIA DE GOBIERNO 1" loses its 1; "CENTRO ETNOEDUCATIVO NO 1" keeps it
        s = re.sub(r"(?<=[A-Z]{3})\d{1,2}$", "", s)          # "INSTITUTO DE CULTURA Y TURISMO11"
        if s:
            segments.append(s)
    return segments, acronyms


def rules(scope: str) -> pd.DataFrame:
    r = pd.read_csv(ABBREVIATIONS, dtype=str).fillna("")
    return r[r["scope"].isin([scope, "all"])]


def apply(text: str, table: pd.DataFrame, kinds) -> str:
    for pattern, expansion in table[table["kind"].isin(kinds)][["pattern", "expansion"]].itertuples(index=False):
        text = re.sub(pattern, expansion, text)
    return collapse(text)


WEIGHTS = [3, 7, 13, 17, 19, 23, 29, 37, 41, 43, 47, 53, 59, 67, 71]


def check_digit(base: str) -> int:
    """DIAN check digit of a NIT."""
    total = sum(int(d) * w for d, w in zip(reversed(base), WEIGHTS)) % 11
    return total if total < 2 else 11 - total


def nit(values: pd.Series) -> pd.Series:
    """The NIT without its check digit. "890399029-5" and "8903990295" are both 890399029: a ten-digit
    number that starts like a legal person's NIT (8 or 9) and whose last digit is the check digit of the
    first nine has the digit glued on. A ten-digit cedula (starting with 1) is a person and is kept."""
    # the check digit after the last dash; "800-040-707-1" is 800040707, not 800
    base = values.astype(str).str.strip().str.replace(r"-\s*\d\s*$", "", regex=True).str.replace(r"\D", "", regex=True)
    glued = base.map(lambda b: len(b) == 10 and b[0] in "89" and check_digit(b[:9]) == int(b[9]))
    base = base.where(~glued, base.str[:9])
    return base.where(base.str.len().between(8, 12))


def initials(words) -> str:
    return "".join(w[0] for w in words if w and w not in STOP)


# ------------------------------------------------------------------------------------------ entities
def place_tokens(*places) -> set:
    tokens = set()
    for p in places:
        if isinstance(p, str):
            tokens |= set(re.findall(r"[A-Z0-9]+", plain(p))) - STOP
    if {"BOGOTA"} & tokens:
        tokens |= {"BOGOTA", "DISTRITO", "CAPITAL"}
    return tokens


def _is_head(tokens, places, own=frozenset(), departments=frozenset()) -> bool:
    allowed = TERRITORIAL | STOP | places | own
    return (bool(tokens) and all(t in allowed for t in tokens)
            and any(t in ANCHORS or t in own or t in departments for t in tokens))


def strip_head(segment: str, places: set, own: set, departments: set) -> tuple:
    """The segment without a territorial prefix or suffixes; also the words cut (to tell municipality from
    department). Suffixes are cut one at a time, shortest first, so "SECRETARIA DE CIENCIA TECNOLOGIA E
    INNOVACION DE MEDELLIN" loses only "DE MEDELLIN"."""
    tokens = segment.split()
    cut = []
    for j in range(len(tokens) - 1, 0, -1):                   # longest prefix that is a head
        if (_is_head(tokens[:j], places, own, departments) and tokens[j] not in STOP
                and tokens[j - 1] not in STOP | {"DEPARTAMENTO"}):
            cut += tokens[:j]
            tokens = tokens[j:]
            break
    while len(tokens) > 1:
        for i in range(len(tokens) - 1, 0, -1):               # shortest suffix first
            rest = tokens[i:]
            of_head = tokens[i] in ("DE", "DEL") and _is_head(rest[1:], places, own, departments)
            bare_own = rest[0] in own and all(t in own | STOP for t in rest)   # "PLANEACION MUNICIPAL CALI"
            if (of_head or bare_own) and tokens[i - 1] not in PROTECT:
                cut += rest
                tokens = tokens[:i]
                break
        else:
            break
    return " ".join(tokens), cut


def head_kind(cut_tokens) -> str:
    if "GOBERNACION" in cut_tokens or "DEPARTAMENTO" in cut_tokens:
        return "department"
    if cut_tokens:
        return "municipality"
    return ""


def dependency(name: str, territorial: bool, own: set, departments: set, municipalities: set, parents: set,
               table) -> dict:
    segments, _ = clean(name)
    segments = [re.sub(r"\b(.{8,}?) \1\b", r"\1", apply(s, table, ("abbreviation", "acronym"))) for s in segments]
    segments = [apply(s, table, ("equivalence", "junk")) for s in segments]
    places = (own | departments | municipalities) if territorial else set()
    kept, cut = [], []
    for s in segments:
        if not s:
            continue
        if territorial and _is_head(s.split(), places, own, departments):
            cut += s.split()
            continue
        if territorial:
            s, c = strip_head(s, places, own, departments)
            cut += c
        for p in parents:                                     # the NIT's own name, wherever it appears
            s = collapse(re.sub(rf"\b{re.escape(p)}\b", " ", s))
        if s:
            kept.append(s)
    words = " ".join(kept).split()
    if len(kept) > 1 and len(kept[-1].split()) == 1 and kept[-1] == initials(" ".join(kept[:-1]).split()):
        kept, words = kept[:-1], " ".join(kept[:-1]).split()   # "FONDO ... SANTA FE - FDLSF"
    words = [w for i, w in enumerate(words)                   # "... MEDIO AMBIENTE DAGMA", "AGROPECUARIO ICA ..."
             if not (len(w) >= 3 and any(initials(words[j:i]) == w for j in range(max(0, i - 8), i - 1)))]
    while words and words[-1] in STOP | TRAILING:              # "CONCEJO MUNICIPIO DE" once the place is cut
        words = words[:-1]
    text = " ".join(words)
    key_words = [w for w in words if w not in STOP and not (territorial and w in QUALIFIERS)]
    return {"dependency": text, "key": " ".join(key_words), "head": head_kind(cut), "cut": " ".join(cut)}


def place_names() -> tuple:
    """(department names, municipality names) from the reference tables."""
    from panel.load_db import connect
    conn = connect()
    cur = conn.cursor()
    out = []
    for table in ("Departments", "Municipalities"):
        cur.execute(f"SELECT name FROM RelationsAndConclusions.{table}")
        out.append([r[0] for r in cur.fetchall()])
    conn.close()
    return tuple(out)


def entity_variants(cache="cache/secop") -> pd.DataFrame:
    """Every published (NIT, name, level, place) with its distinct contracts and years, from the SECOP summary cache."""
    frames = []
    for f in sorted(glob.glob(f"{cache}/contracts_*.csv")):
        d = pd.read_csv(f, dtype=str, usecols=["nivel_entidad", "nit_de_la_entidad", "nombre_de_la_entidad",
                                               "departamento_entidad", "municipio_entidad", "contracts"])
        d["year"] = int(f[-8:-4])
        frames.append(d)
    d = pd.concat(frames, ignore_index=True)
    # each cached row is one contract; its "contracts" column counts the rows SECOP repeats it in
    d["contracts"] = 1
    d["nit"] = nit(d["nit_de_la_entidad"])
    cols = ["nit", "nombre_de_la_entidad", "nivel_entidad", "departamento_entidad", "municipio_entidad"]
    return (d.groupby(cols, dropna=False)
             .agg(contracts=("contracts", "sum"), first_year=("year", "min"), last_year=("year", "max"))
             .reset_index()
             .rename(columns={"nombre_de_la_entidad": "name", "nivel_entidad": "level",
                              "departamento_entidad": "department", "municipio_entidad": "municipality"}))


def parent_forms(names, table) -> set:
    """The NIT's own name: what precedes a bracketed acronym ("SERVICIO NACIONAL DE APRENDIZAJE (SENA)"),
    and the acronym itself expanded."""
    forms = set()
    for n in names:
        segments, acronyms = clean(n)
        if acronyms and len(segments) == 1:
            forms.add(apply(segments[0], table, ("abbreviation", "acronym")))
            for a in acronyms:
                forms.add(apply(a, table, ("abbreviation", "acronym")))
    return {f for f in forms if len(f) >= 3}


def decisions(scope: str) -> pd.DataFrame:
    if not DECISIONS.is_file():
        return pd.DataFrame(columns=DECISION_COLUMNS)
    d = pd.read_csv(DECISIONS, dtype=str).fillna("")
    return d[d["scope"] == scope]


def typo(a: str, b: str, places: set) -> bool:
    """Two keys of one NIT that differ only by a slip of the pen: 95% alike, the same number of words or one
    more, no place and no number on one side only ("JORGE ISAAC" / "JORGE ISAACS", "DELICAS" / "DELICIAS")."""
    if not a or not b:
        return False
    wa, wb = a.split(), b.split()
    if abs(len(wa) - len(wb)) > 1 or difflib.SequenceMatcher(None, a, b).ratio() < 0.95:
        return False
    only = set(wa) ^ set(wb)
    return (not (only & places) and not any(re.fullmatch(r"\d+|[IVX]+", w) for w in only)
            and all(len(w) >= 5 for w in only))                # FONAM DTPA / DTCA are two offices, not a typo


def build_entities(variants: pd.DataFrame) -> tuple:
    table = rules("entity")
    departments, municipalities = (place_tokens(*n) for n in place_names())
    rows = []
    for nit_value, group in variants.groupby(variants["nit"].fillna(""), sort=False):
        if nit_value:                                         # level and places belong to the NIT, not the row
            # SECOP mislabels levels (the Municipio de Envigado filed as Nacional): a NIT is territorial
            # when any of its rows says so or any of its names is a mayoralty, governorship or council
            levels = group["level"].map(plain)
            territorial = bool(levels.str.contains("TERRITORIAL|AUTONOMA").any()
                               or group["name"].map(plain).str.contains(TERRITORIAL_NAME).any())
            # a national entity's own name is cut from its regionals; a territorial one's head is its place,
            # and a bracketed acronym there names a dependency, not the NIT
            parents = set() if territorial else parent_forms(group["name"], table)
            own = place_tokens(*group["department"], *group["municipality"])
        for r in group.itertuples(index=False):
            if not nit_value:
                parents, territorial = set(), plain(r.level).strip() != "NACIONAL"
                own = place_tokens(r.department, r.municipality)
            d = dependency(r.name, territorial, own, departments, municipalities, parents, table)
            d["named"] = frozenset(set(d["cut"].split()) & municipalities - departments - TERRITORIAL - STOP)
            rows.append({**r._asdict(), "territorial": territorial, **d})
        if nit_value and territorial:
            # A head that names none of the NIT's home is not that NIT's office ("ALCALDIA MUNICIPIO DE
            # FACATATIVA" under Envigado's NIT): it stays a unit of its own, marked "@", and goes to the queue.
            # Home: the place words named by the rows filed since RECENT (SECOP II, where an entity registers
            # itself) that carry 40% of those rows' contracts, and those rows' place. SECOP I filed some
            # mayoralties under a neighbouring NIT (Duitama under Dosquebradas, Envigado under Entrerrios),
            # sometimes with more contracts than the true owner, so weight alone would pick the wrong home.
            mine = rows[-len(group):]
            recent = [x for x in mine if x["last_year"] >= RECENT] or mine
            total = sum(x["contracts"] for x in recent) or 1
            weight = {}
            for x in recent:
                for t in x["named"]:
                    weight[t] = weight.get(t, 0) + x["contracts"]
            home_named = {t for t, w in weight.items() if w >= 0.4 * total}
            home_named |= place_tokens(*[x["municipality"] for x in recent]) - departments - TERRITORIAL - STOP
            for x in mine:
                if x["named"] and not (x["named"] & home_named):
                    x["key"] = "@" + " ".join(sorted(x["named"])) + (" " + x["key"] if x["key"] else "")
    v = pd.DataFrame(rows)
    v["nit"] = v["nit"].replace({"": None})
    v["published_nit"] = v["nit"]
    v["method"], v["decision"] = "rule", ""
    v["where"] = v["municipality"].astype(str) + ", " + v["department"].astype(str)

    # 5. recorded decisions (research/name_decisions.csv)
    recorded = decisions("entity")
    for d in recorded.itertuples(index=False):
        hit = (v["published_nit"] == d.nit) & (v["key"] == d.from_key)
        if d.action in ("merge", "own_office"):              # one key into another; a head back to the centre
            v.loc[hit, ["key", "method", "decision"]] = [d.to_key, "decision", d.id]
        elif d.action == "misfiled" and d.true_nit:          # filed under another NIT: belongs to the true one
            if d.name:                                        # one published name, when it shares the NIT's key
                hit = (v["published_nit"] == d.nit) & (v["name"] == d.name) & (v["where"] == d.place)
            v.loc[hit, ["nit", "key", "method", "decision"]] = [d.true_nit, d.to_key, "decision", d.id]
        elif d.action == "assign_nit":                        # a name with no NIT
            hit = v["published_nit"].isna() & (v["name"] == d.name) & (v["where"] == d.place)
            v.loc[hit, ["nit", "key", "method", "decision"]] = [d.nit, d.to_key, "decision", d.id]

    places_all = departments | municipalities
    for nit_value, g in v[v["nit"].notna()].groupby("nit"):
        weights = g.groupby("key")["contracts"].sum().sort_values(ascending=False)
        keys = list(weights.index)
        for k in keys[1:]:
            target = next((t for t in keys if t != k and weights[t] >= weights[k] and typo(k, t, places_all)), None)
            if target is not None:
                hit = (v["nit"] == nit_value) & (v["key"] == k)
                v.loc[hit, ["key", "method"]] = [target, "typo"]
                weights[target] += weights[k]

    known = v[v["nit"].notna()]
    units = (known.sort_values("contracts", ascending=False)
                  .groupby(["nit", "key"], as_index=False)
                  .agg(dependency=("dependency", "first"), head=("head", "first"), contracts=("contracts", "sum"),
                       names=("name", "nunique")))
    units["central"] = (units["key"] == "") | (units.groupby("nit")["key"].transform("size") == 1)
    meanings = recorded[recorded["action"] == "expand"][["nit", "from_key", "meaning"]]
    units = units.merge(meanings.rename(columns={"from_key": "key"}).drop_duplicates(["nit", "key"]),
                        on=["nit", "key"], how="left")

    # 6. names without a NIT: one unit in the same place with the same key and head, or no assignment
    from panel.indepaz import key as place_key
    v["place"] = v["department"].map(place_key) + "|" + v["municipality"].map(place_key)
    known = v[v["nit"].notna()]
    places = known[["nit", "key", "head", "place", "territorial"]].drop_duplicates()
    nonit = v[v["nit"].isna()].copy()
    queue = []
    seen_pairs = {(d.nit, frozenset((d.from_key, d.to_key))) for d in recorded.itertuples(index=False)}
    seen_keys = {(d.nit, d.from_key) for d in recorded.itertuples(index=False)}
    seen_names = {(d.name, d.place) for d in recorded.itertuples(index=False) if d.action in ("assign_nit", "no_match")}
    for i, r in nonit.iterrows():
        if r["territorial"]:
            same = places[(places["key"] == r["key"]) & (places["place"] == r["place"])]
            if r["key"] == "":
                same = same[same["head"] == r["head"]]
        else:                                                 # a national name: its key, anywhere, if long enough
            same = places[(places["key"] == r["key"]) & ~places["territorial"]] if len(r["key"]) >= 12 else places[:0]
        nits = same["nit"].unique()
        if len(nits) == 1:
            nonit.at[i, "nit"] = nits[0]
            nonit.at[i, "method"] = "name_and_place"
        elif (r["name"], r["where"]) not in seen_names:
            queue.append({"kind": "no_nit_" + ("ambiguous" if len(nits) else "unmatched"), "nit": "",
                          "name": r["name"], "key": r["key"], "place": f"{r['municipality']}, {r['department']}",
                          "contracts": r["contracts"], "candidates": " | ".join(nits[:10])})
    v.loc[nonit.index, ["nit", "method"]] = nonit[["nit", "method"]]

    # 7. what code cannot settle
    for r in units[units["key"].str.startswith("@")].itertuples(index=False):
        if (r.nit, r.key) in seen_keys:
            continue
        examples = known[(known["nit"] == r.nit) & (known["key"] == r.key)]["name"].head(3).tolist()
        queue.append({"kind": "foreign_place", "nit": r.nit, "name": " | ".join(examples), "key": r.key,
                      "place": "", "contracts": r.contracts, "candidates": ""})
    for nit_value, g in units.groupby("nit"):
        keys = g["key"].tolist()
        for a in range(len(keys)):
            for b in range(a + 1, len(keys)):
                ratio = difflib.SequenceMatcher(None, keys[a], keys[b]).ratio()
                short, long_ = sorted((keys[a], keys[b]), key=len)
                contained = bool(short) and set(short.split()) <= set(long_.split())
                only_a, only_b = set(keys[a].split()) - set(keys[b].split()), set(keys[b].split()) - set(keys[a].split())
                if (only_a | only_b) <= departments | municipalities or \
                        (only_a & (departments | municipalities) and only_b & (departments | municipalities)):
                    continue                                  # SECCIONAL META / SECCIONAL TOLIMA
                if (ratio >= 0.85 or contained) and (nit_value, frozenset((keys[a], keys[b]))) not in seen_pairs:
                    queue.append({"kind": "near_duplicate", "nit": nit_value, "name": keys[a], "key": keys[b],
                                  "place": "", "contracts": g["contracts"].sum(), "candidates": f"{ratio:.2f}"})
    odd = units[(units["key"] != "") & (units.groupby("nit")["key"].transform("size") > 1)
                & ~units["dependency"].str.contains(DEPENDENCY.pattern.replace("(", "(?:", 1))]
    for r in odd.itertuples(index=False):
        if (r.nit, r.key) in seen_keys:
            continue
        examples = known[(known["nit"] == r.nit) & (known["key"] == r.key)]["name"].head(3).tolist()
        queue.append({"kind": "unrecognised", "nit": r.nit, "name": " | ".join(examples), "key": r.key,
                      "place": "", "contracts": r.contracts, "candidates": ""})
    return v, units, pd.DataFrame(queue)


def report(v, units, queue):
    n = v["nit"].notna()
    print(f"  names: {len(v):,} published variants, {v['name'].nunique():,} distinct texts")
    print(f"  NITs: {v.loc[n, 'nit'].nunique():,}; units (NIT + dependency): {len(units):,}; "
          f"central units: {units['central'].sum():,}")
    nonit = v["method"] == "name_and_place"
    print(f"  no NIT: {nonit.sum():,} names given a NIT by name and place "
          f"({v.loc[nonit, 'contracts'].sum():,.0f} contracts); "
          f"{(~n).sum():,} still without one ({v.loc[~n, 'contracts'].sum():,.0f} contracts)")
    if len(queue):
        print("  review queue:", queue["kind"].value_counts().to_dict())


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("what", choices=["entities"])
    parser.add_argument("--dry", action="store_true")
    args = parser.parse_args(argv)
    v, units, queue = build_entities(entity_variants())
    report(v, units, queue)
    REVIEW.mkdir(parents=True, exist_ok=True)
    queue.sort_values("contracts", ascending=False).to_csv(REVIEW / "entities_queue.csv", index=False)
    if not args.dry:
        load_entities(v, units)


def unit_places(v: pd.DataFrame) -> pd.Series:
    """Municipality of each (department, municipality) as published, matched like panel.secop matches them."""
    from panel import indepaz
    from panel.secop import DEPARTMENTS, PLACES
    places = v[["department", "municipality"]].drop_duplicates()
    dk = places["department"].map(indepaz.key).replace(DEPARTMENTS)
    mk = [PLACES.get((d, indepaz.key(m)), indepaz.key(m)) for d, m in zip(dk, places["municipality"])]
    matched, _ = indepaz.match_municipalities(pd.DataFrame({"department": dk.values, "municipality": mk, "day": None}))
    places["municipality_id"] = pd.to_numeric(matched["cod_mpio"], errors="coerce").astype("Int64").values
    return v.merge(places, on=["department", "municipality"], how="left")["municipality_id"].values


def load_entities(v, units):
    from panel.load_db import connect, load
    v = v.copy()
    v["municipality_id"] = unit_places(v)
    known = v[v["nit"].notna()]
    latest = (known.sort_values(["last_year", "contracts"], ascending=False)
                   .drop_duplicates(["nit", "key"])[["nit", "key", "municipality_id", "name"]])
    u = units.merge(latest, on=["nit", "key"], how="left")
    u = u.sort_values(["nit", "key"]).reset_index(drop=True)
    u["id"] = u.index + 1
    u["unit_name"] = u["dependency"].where(u["key"] != "", u["name"].map(lambda n: " - ".join(clean(n)[0])))
    u["unit_name"] = u["unit_name"].where(u["unit_name"].str.len() > 0, u["name"])
    v = v.merge(u[["nit", "key", "id"]].rename(columns={"id": "unit_id"}), on=["nit", "key"], how="left")
    v["id"] = range(1, len(v) + 1)
    v["unit_id"] = v["unit_id"].astype("Int64")
    v["contracts"] = v["contracts"].astype(int)
    v["decision"] = v["decision"].replace({"": None})

    conn = connect()
    cur = conn.cursor()
    cur.execute("SELECT nit FROM Territorial_Context.ContractingEntities")
    have = {r[0] for r in cur.fetchall()}
    missing = set(u["nit"]) - have
    # a NIT that only a recorded decision names (a mayoralty SECOP I always filed under a neighbour's NIT, its own
    # NIT read in an official source) enters with its central unit; panel.secop then rebuilds it from its rows
    by_decision = missing & set(v.loc[v["method"] == "decision", "nit"])
    if missing - by_decision:
        raise SystemExit(f"{len(missing - by_decision)} NITs are not in ContractingEntities (run python -m panel.secop "
                         f"first): {sorted(missing - by_decision)[:5]}")
    if by_decision:
        new = (u[u["nit"].isin(by_decision)].sort_values("key").drop_duplicates("nit")
                 [["nit", "name", "municipality_id"]].assign(level="TERRITORIAL"))
        load(cur, "Territorial_Context.ContractingEntities", new, ["nit", "name", "level", "municipality_id"])
        conn.commit()
        print(f"  {len(new)} NITs named only by a decision added to ContractingEntities")
    cur.execute("SET FOREIGN_KEY_CHECKS = 0")
    for t in ("ContractingUnitNames", "ContractingUnits"):
        cur.execute(f"TRUNCATE Territorial_Context.{t}")
    cur.execute("SET FOREIGN_KEY_CHECKS = 1")
    load(cur, "Territorial_Context.ContractingUnits",
         u.rename(columns={"nit": "entity_nit", "key": "unit_key", "unit_name": "name_out"})
          .drop(columns=["name"]).rename(columns={"name_out": "name"}),
         ["id", "entity_nit", "unit_key", "name", "head", "municipality_id", "meaning"])
    load(cur, "Territorial_Context.ContractingUnitNames", v.rename(columns={"decision": "decision_id"}),
         ["id", "published_nit", "name", "level", "department", "municipality", "contracts", "first_year",
          "last_year", "unit_id", "method", "decision_id"])
    for t in ("ContractingUnits", "ContractingUnitNames"):
        cur.execute(f"SELECT COUNT(*) FROM Territorial_Context.{t}")
        print(f"  Territorial_Context.{t:<28}{cur.fetchone()[0]:>10,} rows")
    conn.close()


if __name__ == "__main__":
    main()

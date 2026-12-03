"""
The pages of the contracts we hold, prepared for the local model without the model (decision 102, the reading of
decisions 70-72): what each page is, which pages repeat across documents (templates), how good its OCR is, and the
windows the model reads.

    python -m panel.contract_pages table        the page table of every prepared contract (cache/contract_readings/pages.csv)
    python -m panel.contract_pages summary      what the table says: pages to read, repeated, discarded, scanned
    python -m panel.contract_pages norms        what the contracts cite on the way up: norms and agreements
                                                (research/contracts/cited_norms.csv), budget, projects and programs
                                                (research/contracts/cited_projects.csv)

A page is one form-feed page of a document text (panel.contract_reading). Its kind comes from plain rules on its
text: blank, a copy of an identity document, the RUT, a chamber of commerce or background certificate, the general
conditions of an insurance policy, a list of beneficiaries (never coded: it names children), or content. Pages
whose words nearly coincide (Jaccard of 5-word shingles at least 0.8, digits folded) form a group: a template the
model reads once, and whose findings are reused in each copy where their quotes are found word for word.
"""
import collections
import hashlib
import json
import re
import sys
import unicodedata
from pathlib import Path

import pandas as pd

from panel import contract_reading as cr
from panel.load_db import connect

WORK = Path(__file__).resolve().parent.parent / "cache" / "contract_readings"
TABLE = WORK / "pages.csv"
SKIP = {"blank", "id_copy", "rut", "chamber_cert", "background_cert", "beneficiary_list"}   # not sent to the model
WINDOW_TOKENS = 2500          # about 2 or 3 pages: little enough to keep the model's attention, without cutting clauses
SHINGLE, BANDS, ROWS, JACCARD = 5, 16, 4, 0.8


def norm(text: str) -> list:
    s = unicodedata.normalize("NFKD", text.lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = re.sub(r"\d+", "#", s)
    return re.sub(r"[^a-z#]+", " ", s).split()


def ocr_quality(text: str) -> float:
    """Share of the tokens that look like words (three letters or more, with a vowel): OCR gone wrong scores low."""
    toks = re.findall(r"\S+", text)
    good = sum(bool(re.fullmatch(r"[A-Za-zÁÉÍÓÚÑáéíóúñü]{3,}[.,;:]?", w) and re.search(r"[aeiouáéíóú]", w, re.I))
               for w in toks)
    return round(good / max(len(toks), 1), 3)


def kind(text: str) -> str:
    u, letters = text.upper(), sum(c.isalpha() for c in text)
    if letters < 60:
        return "blank"
    if re.search(r"C[EÉ]DULA DE CIUDADAN|IDENTIFICACI[OÓ]N PERSONAL", u) and letters < 900:
        return "id_copy"
    if re.search(r"REGISTRO [ÚU]NICO TRIBUTARIO|FORMULARIO DEL REGISTRO", u):
        return "rut"
    if re.search(r"CERTIFICADO DE EXISTENCIA Y REPRESENTACI|C[AÁ]MARA DE COMERCIO", u) and "CONTRATO" not in u[:400]:
        return "chamber_cert"
    if re.search(r"ANTECEDENTES (DISCIPLINARIOS|FISCALES|JUDICIALES)|PROCURADUR[IÍ]A GENERAL.*CERTIFICA|"
                 r"CONTRALOR[IÍ]A GENERAL.*CERTIFICA", u):
        return "background_cert"
    # a roster: many lines with a grade and an identity number or a pupil's name pattern
    rows = re.findall(r"(?m)^.*\b(GRADO|GRUPO|CURSO|T\.?I\.?|TARJETA DE IDENTIDAD|R\.?C\.?)\b.*\d{6,}.*$", u)
    if len(rows) >= 8:
        return "beneficiary_list"
    if re.search(r"CONDICIONES GENERALES|CL[AÁ]USULADO GENERAL", u):
        return "policy_conditions"
    return "content"


def _minhash(sh: set) -> list:
    hs = [int.from_bytes(hashlib.blake2b(x.encode(), digest_size=8).digest(), "little") for x in sh] or [0]
    return [min((h ^ (k * 0x9E3779B97F4A7C15)) & 0xFFFFFFFFFFFFFFFF for h in hs) for k in range(BANDS * ROWS)]


def pages_of_packet(cur, key: str) -> list:
    """[(document_id, doc_type, page, text_id, extractor, text)] of one prepared contract, every page kept."""
    p = json.loads(cr.packet_path(key).read_text(encoding="utf-8"))
    out = []
    for t in p["texts"]:
        if not t["has_text"]:
            continue
        cur.execute("SELECT extractor FROM Territorial_Context.ContractTexts WHERE id = %s", (t["text_id"],))
        ext = cur.fetchone()[0]
        for n, page in enumerate(cr.text_of(cur, t["text_id"]).split("\f"), 1):
            out.append((str(t["document_id"]), t["doc_type"], n, t["text_id"], ext, page))
    return out


def table(keys=None) -> pd.DataFrame:
    """The page table of the prepared contracts (in queue order), with kinds, OCR quality and template groups;
    written to TABLE. A group's representative is its first page in queue order: the one the model reads."""
    q = pd.read_csv(WORK / "queue.csv")
    keys = [k for k in (keys or q["contract_key"]) if cr.packet_path(k).is_file()]
    db = connect()
    cur = db.cursor()
    rows = []
    for k in keys:
        for doc, typ, n, tid, ext, text in pages_of_packet(cur, k):
            rows.append({"contract_key": k, "document_id": doc, "doc_type": typ, "page": n, "text_id": tid,
                         "scanned": "tesseract" in ext, "letters": sum(c.isalpha() for c in text),
                         "ocr_quality": ocr_quality(text), "kind": kind(text), "text": text})
    db.close()
    d = pd.DataFrame(rows)
    sh = [{" ".join(w[i:i + SHINGLE]) for i in range(max(len(w) - SHINGLE + 1, 1))} for w in d["text"].map(norm)]
    parent = list(range(len(d)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    buckets = collections.defaultdict(list)
    for i, s in enumerate(sh):
        if d.at[i, "kind"] in SKIP:
            continue
        sig = _minhash(s)
        for b in range(BANDS):
            buckets[(b, tuple(sig[b * ROWS:(b + 1) * ROWS]))].append(i)
    for ids in buckets.values():
        for j in ids[1:]:
            a, b = find(ids[0]), find(j)
            if a != b and len(sh[ids[0]] & sh[j]) / max(len(sh[ids[0]] | sh[j]), 1) >= JACCARD:
                parent[max(a, b)] = min(a, b)                # the earliest page in queue order stays the root
    d["group"] = [find(i) for i in range(len(d))]
    d["representative"] = d.index == d["group"]
    d["copies"] = d.groupby("group")["group"].transform("size")
    d.drop(columns=["text"]).to_csv(TABLE, index=False)
    return d.drop(columns=["text"])


def windows(pages: list, tokens) -> list:
    """Consecutive pages of one document packed into windows of about WINDOW_TOKENS, a page never split; `pages` are
    (document_id, doc_type, page, text) in order and `tokens` counts a text's tokens."""
    out, cur, used, doc = [], [], 0, None
    for p in pages:
        size = tokens(p[3])
        if cur and (p[0] != doc or used + size > WINDOW_TOKENS):
            out.append(cur)
            cur, used = [], 0
        cur.append(p)
        used += size
        doc = p[0]
    if cur:
        out.append(cur)
    return out


NORM_TYPES = {"ley": "law", "decreto ley": "decree", "decreto": "decree", "resolucion": "resolution",
              "ordenanza": "ordinance", "acuerdo": "municipal_agreement", "circular": "circular",
              "directiva": "circular", "acto legislativo": "legislative_act", "sentencia": "ruling", "conpes": "conpes",
              "convenio": "inter_agency_agreement"}
NORM_RE = re.compile(r"\b(decreto[\s-]+ley|acto\s+legislativo|ley|decreto|resoluci[oó]n|ordenanza|acuerdo|circular|"
                     r"directiva|convenio(?:\s+interadministrativo|\s+de\s+cooperaci[oó]n|\s+de\s+asociaci[oó]n)?)"
                     r"(?:\s+(?:municipal|departamental|distrital|nacional|ministerial|conjunta|externa))?"
                     r"\s+(?:no\.?|n[°º]\.?|n[uú]mero|nro\.?)?\s*([A-Z]?\d{1,5}(?:\.\d{3})?(?:-\d{1,4})?)\s*"
                     r"(?:del?|/)\s*(?:\d{1,2}\s+de\s+[a-záéíóú]+\s+(?:de|del)\s+)?(?:a[ñn]o\s+)?"
                     r"((?:1\.?9|2\.?0)\d\d|\d\d(?!\s+de\b))\b", re.I)    # "del 18 de enero de 2002": the year, not the day
CONPES_RE = re.compile(r"\b(?:documento\s+)?conpes(?:\s+social)?\s+(?:no\.?\s*)?(\d{2,4})(?:\s+de\s+(\d{4}))?", re.I)
RULING_RE = re.compile(r"\bsentencia\s+(?:no\.?\s*)?([CTSUAL]{1,2}U?-?\s?\d{1,4})\s+de\s+(\d{4})", re.I)
PLAN_RE = re.compile(r"\bplan\s+de\s+desarrollo\s+(municipal|departamental|distrital|nacional)?[^.;]{0,80}?((?:19|20)\d\d)\s*[-–]\s*((?:19|20)\d\d)", re.I)
LEVEL_RE = [("municipal", r"municipal|concejo|alcald[ií]a|alcalde"), ("district", r"distrital"),
            ("departmental", r"departamental|asamblea|gobernaci[oó]n|gobernador|ordenanza"),
            ("national", r"nacional|ministerio|presidencia|presidente de la rep|congreso|icbf|men\b|dnp|colombia compra")]
CITED = Path(__file__).resolve().parent.parent / "research" / "contracts" / "cited_norms.csv"


def norm_level(kind: str, around: str) -> str:
    """municipal, district, departmental or national, from the type and the words around the citation."""
    if kind in ("law", "legislative_act", "conpes", "ruling"):
        return "national"
    if kind == "ordinance":
        return "departmental"
    if kind == "municipal_agreement":
        return "district" if re.search("distrital", around, re.I) else "municipal"
    for level, pat in LEVEL_RE:
        if re.search(pat, around, re.I):
            return level
    return "unknown"


def issuer_of(around: str) -> str:
    m = re.search(r"(?:expedid[ao]\s+por|proferid[ao]\s+por|del|de\s+la)\s+((?:Ministerio|Concejo|Asamblea|Alcald[ií]a|"
                  r"Gobernaci[oó]n|Instituto|Departamento|Secretar[ií]a|Unidad|Agencia|Congreso|Presidencia|Corte|"
                  r"Consejo)[^,.;()]{0,70})", around)
    return " ".join(m.group(1).split()) if m else ""


def cited_norms():
    """Every norm and agreement the prepared contracts cite, from the lowest level up (decision 102: the contract
    is the bottom of execution): municipal and district agreements and decrees, ordinances, resolutions, decrees,
    laws, legislative acts, CONPES, rulings, development plans and inter-agency agreements (convenios). Found by
    pattern in their texts, with the level (municipal, district, departmental, national) and the issuer read around
    the citation, how many contracts and documents cite it, an example, and whether it is already in
    State_Action.Norms with debates linked (DiscourseNormLinks). Written to research/contracts/cited_norms.csv;
    nothing is downloaded."""
    q = pd.read_csv(WORK / "queue.csv")
    db = connect()
    cur = db.cursor()
    rows = []

    def year_of(y):
        y = (y or "").replace(".", "")
        return None if not y else int(y) if len(y) == 4 else (1900 + int(y) if int(y) > 30 else 2000 + int(y))

    for k in q["contract_key"]:
        if not cr.packet_path(k).is_file():
            continue
        for doc, typ, n, tid, ext, text in pages_of_packet(cur, k):
            flat = " ".join(text.split())
            hits = []
            for m in NORM_RE.finditer(flat):
                kind = NORM_TYPES.get(re.sub(r"[\s-]+", " ", unicodedata.normalize("NFKD", m.group(1).lower())
                                             .encode("ascii", "ignore").decode()).split(" de ")[0].replace(" interadministrativo", ""), "other")
                hits.append((m, kind, m.group(2).replace(".", "").lstrip("0") or "0", year_of(m.group(3))))
            hits += [(m, "conpes", m.group(1), year_of(m.group(2))) for m in CONPES_RE.finditer(flat)]
            hits += [(m, "ruling", re.sub(r"\s", "", m.group(1)).upper(), year_of(m.group(2))) for m in RULING_RE.finditer(flat)]
            hits += [(m, "development_plan", f"{m.group(2)}-{m.group(3)}", year_of(m.group(2))) for m in PLAN_RE.finditer(flat)]
            for m, kind, number, year in hits:
                around = flat[max(m.start() - 80, 0):m.end() + 120]
                if kind == "development_plan":
                    lvl = (m.group(1) or "").lower()
                    level = {"municipal": "municipal", "departamental": "departmental", "distrital": "district",
                             "nacional": "national"}.get(lvl) or norm_level(kind, around)
                else:
                    level = norm_level(kind, around)
                rows.append({"type": kind, "number": number, "year": year, "level": level, "issuer": issuer_of(around),
                             "contract_key": k, "document_id": doc, "page": n, "example": flat[max(m.start() - 60, 0):m.end() + 80]})
    cur.execute("SELECT t.code, n.number, YEAR(n.issued_on), n.id FROM State_Action.Norms n "
                "JOIN State_Action.NormTypes t ON t.id = n.type_id")
    have = {(t, str(num).lstrip("0"), int(y)): i for t, num, y, i in cur.fetchall() if num}
    cur.execute("SELECT norm_id, COUNT(*) FROM State_Action.DiscourseNormLinks GROUP BY 1")
    debates = dict(cur.fetchall())
    db.close()
    d = pd.DataFrame(rows)
    if d.empty:
        return d
    this_year = pd.Timestamp.today().year
    d = d[d["year"].isna() | ((d["year"] >= 1886) & (d["year"] <= this_year))]   # a future year is the OCR misreading
    d["year"] = d["year"].astype("Int64")
    first = lambda x: next((v for v in x if v), "")  # noqa: E731
    g = d.groupby(["type", "number", "year", "level"], dropna=False).agg(
        contracts=("contract_key", "nunique"), documents=("document_id", "nunique"), mentions=("page", "size"),
        issuer=("issuer", first), example=("example", "first"), example_contract=("contract_key", "first")).reset_index()
    g["norm_id"] = [have.get((t, n, int(y))) if pd.notna(y) else None for t, n, y in zip(g["type"], g["number"], g["year"])]
    g["in_corpus"] = g["norm_id"].notna()
    g["debates_linked"] = [debates.get(i, 0) if i else 0 for i in g["norm_id"]]
    order = {"municipal": 0, "district": 1, "departmental": 2, "national": 3, "unknown": 4}
    g = g.sort_values(["level", "contracts", "mentions"], key=lambda c: c.map(order) if c.name == "level" else c,
                      ascending=[True, False, False])
    CITED.parent.mkdir(parents=True, exist_ok=True)
    g.to_csv(CITED, index=False)
    print(f"  {len(g)} norms and agreements cited by {d['contract_key'].nunique()} contracts; already in the corpus: "
          f"{int(g['in_corpus'].sum())}; with debates linked: {int((g['debates_linked'] > 0).sum())}")
    print(g.groupby(["level", "type"]).size().unstack(fill_value=0).to_string())
    return g


PROJECTS = Path(__file__).resolve().parent.parent / "research" / "contracts" / "cited_projects.csv"
UPWARD = [   # (tier, kind, pattern): what a contract names on its way up to projects, programs and plans
    ("budget", "cdp", re.compile(r"(?:certificado\s+de\s+)?disponibilidad\s+presupuestal\s+(?:n[uú]meros?|no\.?|n[°º]|nro\.?)?\s*"
                                 r"(\d{2,10})(?:\s+(?:de\s+fecha|del?)\s+([^,;.]{4,30}?\d{4}))?", re.I)),
    ("budget", "rp", re.compile(r"registro\s+presupuestal\s+(?:n[uú]mero|no\.?|n[°º]|nro\.?)?\s*(\d{2,10})", re.I)),
    ("budget", "budget_line", re.compile(r"rubros?(?:\s+presupuestal(?:es)?)?\s+(?:n[uú]mero|no\.?|c[oó]digo)?\s*[:.]?\s*"
                                         r"([0-9A-Z]{1,4}(?:[.\-][0-9A-Z]{1,6}){2,})", re.I)),
    ("project", "bpin", re.compile(r"\bBPIN\D{0,20}(\d{8,15})", re.I)),
    ("project", "project_name", re.compile(r"\bproyecto\s+(?:de\s+inversi[oó]n\s+)?(?:denominado|titulado|llamado)\s*[:\"“]?\s*"
                                           r"([^\"”.;]{10,160})", re.I)),
    ("program", "program_name", re.compile(r"\b(programa\s+de\s+(?:alimentaci[oó]n\s+escolar|transporte\s+escolar|"
                                           r"[a-záéíóúñ]+(?:\s+[a-záéíóúñ]+){0,5}))", re.I)),
]


def cited_projects():
    """What the contracts name on the way up from the contract to the plan (decision 102: the contract is the
    bottom of execution): budget availability certificates (CDP) and registrations (RP), budget lines, BPIN project
    codes, named projects and programs. Plans, CONPES and inter-agency agreements are in cited_norms. Found by
    pattern, with how many contracts name each and an example; written to research/contracts/cited_projects.csv."""
    q = pd.read_csv(WORK / "queue.csv")
    db = connect()
    cur = db.cursor()
    rows = []
    for k in q["contract_key"]:
        if not cr.packet_path(k).is_file():
            continue
        for doc, typ, n, tid, ext, text in pages_of_packet(cur, k):
            flat = " ".join(text.split())
            for tier, kind, rx in UPWARD:
                for m in rx.finditer(flat):
                    value = " ".join(m.group(1).split())
                    if kind == "program_name":
                        value = value.upper()
                    when = m.group(2) if kind == "cdp" and m.lastindex and m.lastindex >= 2 else None
                    rows.append({"tier": tier, "kind": kind, "value": value, "date_text": when, "contract_key": k,
                                 "document_id": doc, "page": n, "example": flat[max(m.start() - 60, 0):m.end() + 60]})
    db.close()
    d = pd.DataFrame(rows)
    if d.empty:
        return d
    first = lambda x: next((v for v in x if isinstance(v, str) and v), "")  # noqa: E731
    g = d.groupby(["tier", "kind", "value"]).agg(contracts=("contract_key", "nunique"), mentions=("page", "size"),
                                                 date_text=("date_text", first), example=("example", "first"),
                                                 example_contract=("contract_key", "first")).reset_index()
    order = {"budget": 0, "project": 1, "program": 2}
    g = g.sort_values(["tier", "contracts"], key=lambda c: c.map(order) if c.name == "tier" else c, ascending=[True, False])
    g.to_csv(PROJECTS, index=False)
    print(f"  {len(g)} budget items, projects and programs named by {d['contract_key'].nunique()} contracts")
    print(g.groupby(["tier", "kind"]).agg(items=("value", "size"), contracts=("contracts", "max")).to_string())
    return g


def summary():
    d = pd.read_csv(TABLE)
    n = len(d)
    content = d[~d["kind"].isin(SKIP)]
    to_read = content[content["representative"]]
    print(f"  contracts: {d['contract_key'].nunique()}; pages: {n}; scanned: {d['scanned'].sum()} ({d['scanned'].mean():.0%})")
    print(f"  kinds: {d['kind'].value_counts().to_dict()}")
    print(f"  pages the model reads: {len(to_read)} ({len(to_read) / max(n, 1):.0%}); copies of a template read once: "
          f"{len(content) - len(to_read)}; set aside by kind: {n - len(content)}")
    bad = content[content["scanned"] & (content["ocr_quality"] < 0.5)]
    print(f"  scanned pages with poor OCR (sent to vision): {len(bad)}")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "table":
        table()
        summary()
    elif cmd == "summary":
        summary()
    elif cmd == "norms":
        cited_norms()
        cited_projects()
    else:
        raise SystemExit(__doc__)

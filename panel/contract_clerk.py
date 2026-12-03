"""
The clerk's work on a contract's pages, done by code so the local model spends its tokens on reading, not on copying
(decision 102, the reading of decisions 70-72). Given the numbered lines of a window (contract_model.numbered):

- clauses(ids)        the clause each line falls under ("CLÁUSULA DÉCIMA", "PARÁGRAFO"), carried down the page;
- candidates(ids)     the figures written in the lines, each with an id the model points to instead of typing it:
                      money, percentages, terms (days, months, years), dates and identity numbers, parsed to values;
- word_figures(ids)   amounts written in words beside their digits ("SEIS MILLONES ... ($6.000.000)"), and those whose
                      words and digits differ, an anomaly found without the model;
- norms(ids)          the laws, decrees and resolutions the lines cite, as legal_basis findings;
- against_record(...) the contract value in the documents against the SECOP record, an anomaly when they differ.
"""
import re
import unicodedata
from datetime import date

from panel import contract_reading as cr

MONTHS = {m: i for i, m in enumerate(["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
                                      "septiembre", "octubre", "noviembre", "diciembre"], 1)}
MONTHS["setiembre"] = 9
ORDINAL = (r"(?:PRIMER[AO]?|SEGUND[AO]|TERCER[AO]?|CUART[AO]|QUINT[AO]|SEXT[AO]|S[EÉ]PTIM[AO]|OCTAV[AO]|NOVEN[AO]|"
           r"D[EÉ]CIM[AO](?:\s+(?:PRIMER[AO]?|SEGUND[AO]|TERCER[AO]?|CUART[AO]|QUINT[AO]|SEXT[AO]|S[EÉ]PTIM[AO]|OCTAV[AO]|NOVEN[AO]))?|"
           r"UND[EÉ]CIM[AO]|DUOD[EÉ]CIM[AO]|VIG[EÉ]SIM[AO](?:\s+(?:PRIMER[AO]?|SEGUND[AO]|TERCER[AO]?|CUART[AO]|QUINT[AO]|SEXT[AO]|"
           r"S[EÉ]PTIM[AO]|OCTAV[AO]|NOVEN[AO]))?|TRIG[EÉ]SIM[AO]|\d{1,2}[°º.]?)")
# a clause heading: "CLÁUSULA PRIMERA" anywhere on a line, or a bare ordinal opening the line ("CUARTA.- LUGAR")
CLAUSE_RE = re.compile(r"(?:CL[AÁ]USULA|CLAUSULA)\s+" + ORDINAL + r"|^\s*" + ORDINAL + r"\s*[.:,~-]|PAR[AÁ]GRAFO\s*" +
                       r"(?:" + ORDINAL + r")?|ART[IÍ]CULO\s+\d+", re.I)
MONEY_RE = re.compile(r"\$\s*(\d{1,3}(?:[.,\s]\d{3})+(?:[.,]\d{1,2})?|\d+(?:[.,]\d{1,2})?)")
PCT_RE = re.compile(r"(\d{1,3}(?:[.,]\d{1,2})?)\s*%|\((\d{1,3}(?:[.,]\d{1,2})?)\s*%\)")
TERM_RE = re.compile(r"\((\d{1,4})\)\s*(d[ií]as(?:\s+h[aá]biles|\s+calendario)?|mes(?:es)?|a[ñn]os?|semanas?)", re.I)
DATE_RE = re.compile(r"\b(\d{1,2})\s+(?:\(\d{1,2}\)\s+)?(?:d[ií]as\s+)?del?\s+mes\s+de\s+([a-zé]+)\s+de(?:l)?\s+(?:a[ñn]o\s+)?(\d{4})|"
                     r"\b(\d{1,2})\s+de\s+([a-zé]+)\s+de(?:l)?\s+(\d{4})|\b(\d{1,2})[/-](\d{1,2})[/-](\d{4})", re.I)
IDNUM_RE = re.compile(r"\b(?:NIT|N\.I\.T\.?|C\.?\s?C\.?|c[eé]dula(?:\s+de\s+ciudadan[ií]a)?)\s*(?:No\.?|N[°º]\.?|n[uú]mero)?\s*"
                      r"(\d{1,3}(?:[.,]?\d{3}){1,3}(?:\s*-\s*\d)?)", re.I)


def plain(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", s.lower()) if not unicodedata.combining(c))


def money(s: str) -> float:
    """A Colombian figure ('752.920.426,96', '752,920,426.96', '6 000 000') as a number."""
    s = re.sub(r"\s", "", s)
    m = re.match(r"^(.*?)[.,](\d{1,2})$", s)
    whole, cents = (m.group(1), m.group(2)) if m and re.search(r"[.,]\d{3}", m.group(1) + ".") else (s, "")
    whole = re.sub(r"[.,]", "", whole)
    return float(f"{whole}.{cents}" if cents else whole)


# ------------------------------------------------------------------ amounts in words
UNITS = {"cero": 0, "un": 1, "uno": 1, "una": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6, "siete": 7,
         "ocho": 8, "nueve": 9, "diez": 10, "once": 11, "doce": 12, "trece": 13, "catorce": 14, "quince": 15,
         "dieciseis": 16, "diecisiete": 17, "dieciocho": 18, "diecinueve": 19, "veinte": 20, "veintiun": 21,
         "veintiuno": 21, "veintiuna": 21, "veintidos": 22, "veintitres": 23, "veinticuatro": 24, "veinticinco": 25,
         "veintiseis": 26, "veintisiete": 27, "veintiocho": 28, "veintinueve": 29, "treinta": 30, "cuarenta": 40,
         "cincuenta": 50, "sesenta": 60, "setenta": 70, "ochenta": 80, "noventa": 90, "cien": 100, "ciento": 100,
         "doscientos": 200, "doscientas": 200, "trescientos": 300, "trescientas": 300, "cuatrocientos": 400,
         "cuatrocientas": 400, "quinientos": 500, "quinientas": 500, "seiscientos": 600, "seiscientas": 600,
         "setecientos": 700, "setecientas": 700, "ochocientos": 800, "ochocientas": 800, "novecientos": 900,
         "novecientas": 900}
SCALES = {"mil": 1_000, "millon": 1_000_000, "millones": 1_000_000, "billon": 10 ** 12, "billones": 10 ** 12}
WORDS_RE = re.compile(r"((?:\b(?:%s|y|de)\b[\s,.'`]*){2,})" % "|".join(sorted(set(UNITS) | set(SCALES), key=len, reverse=True)), re.I)


def words_to_number(text: str):
    """The number a run of Spanish number words says ('setecientos cincuenta y dos millones novecientos veinte
    mil'), or None. 'de' before 'pesos' (dos millones de pesos) is allowed."""
    total, group, seen = 0, 0, False
    for w in re.findall(r"[a-z]+", plain(text)):
        if w in ("y", "de"):
            continue
        if w in UNITS:
            group += UNITS[w]
            seen = True
        elif w == "mil":
            total += max(group, 1) * 1_000
            group = 0
            seen = True
        elif w in SCALES:
            total = (total + group) * SCALES[w] if total < SCALES[w] else total + group * SCALES[w]
            group = 0
            seen = True
        else:
            return None
    return total + group if seen else None


# ------------------------------------------------------------------ what the lines hold
def clauses(ids: dict) -> dict:
    """line id -> the clause heading above it on its page (None before the first)."""
    out, current = {}, {}
    for sid, (doc, page, line) in ids.items():
        pg = sid.split("-")[0]
        m = CLAUSE_RE.search(line)
        if m:
            current[pg] = " ".join(re.sub(r"[.:,~-]+$", "", m.group(0).strip()).upper().split())
        out[sid] = current.get(pg)
    return out


def candidates(ids: dict) -> list:
    """[{id, line, text, kind, value, unit}] for each figure the lines write: money (COP), percentages, terms,
    dates (value as YYYY-MM-DD) and identity numbers (value as digits)."""
    out = []

    def add(sid, text, kind, value, unit=None):
        out.append({"id": f"C{len(out) + 1}", "line": sid, "text": text, "kind": kind, "value": value, "unit": unit})

    for sid, (doc, page, line) in ids.items():
        for m in MONEY_RE.finditer(line):
            try:
                add(sid, m.group(0), "money", money(m.group(1)), "COP")
            except ValueError:
                pass
        for m in PCT_RE.finditer(line):
            add(sid, m.group(0), "percent", float((m.group(1) or m.group(2)).replace(",", ".")), "percent")
        for m in TERM_RE.finditer(line):
            w = plain(m.group(2))
            unit = ("business_days" if "habil" in w else "days") if w.startswith("di") else \
                "months" if w.startswith("mes") else "years" if w.startswith("an") else "days"
            add(sid, m.group(0), "term", int(m.group(1)) * (7 if w.startswith("seman") else 1), unit)
        for m in DATE_RE.finditer(line):
            g = m.groups()
            try:
                if g[0]:
                    d = date(int(g[2]), MONTHS[plain(g[1])], int(g[0]))
                elif g[3]:
                    d = date(int(g[5]), MONTHS[plain(g[4])], int(g[3]))
                else:
                    d = date(int(g[8]), int(g[7]), int(g[6]))
                add(sid, m.group(0), "date", d.isoformat())
            except (KeyError, ValueError):
                pass
        for m in IDNUM_RE.finditer(line):
            add(sid, m.group(0), "id_number", re.sub(r"\D", "", m.group(1)))
    return out


def word_figures(ids: dict) -> list:
    """[(line id, words value, digits value, agree)] for each amount written in words and followed by its digits
    ('... DOSCIENTOS CINCUENTA Y CINCO MIL SETECIENTOS CUARENTA PESOS MCTE ($32.851.255.740.00)'), the words read
    across the lines of their page; the line id is where the digits are."""
    out, pages = [], {}
    for sid, (doc, page, line) in ids.items():
        pages.setdefault(sid.split("-")[0], []).append((sid, line))
    for lines in pages.values():
        text, starts = "", []
        for sid, line in lines:
            starts.append((len(text), sid))
            text += line + " "
        line_at = lambda pos: [sid for st, sid in starts if st <= pos][-1]  # noqa: E731
        flat = "".join(c for c in unicodedata.normalize("NFC", text).lower()
                       for c in [unicodedata.normalize("NFKD", c)[0]])     # accents off, one character for one
        for m in WORDS_RE.finditer(flat):
            v = words_to_number(m.group(1))
            if not v or v < 1000:
                continue
            d = MONEY_RE.search(text, m.end(), m.end() + 80)
            if d:
                try:
                    dv = money(d.group(1))
                except ValueError:
                    continue
                digits, words = str(int(dv)), str(v)
                if abs(dv - v) < 1:
                    out.append((line_at(d.start()), v, dv, True))
                elif not (digits.endswith(words) or digits.startswith(words.rstrip("0"))):
                    # a piece of the words (the OCR broke a word, the run split) is not a contradiction
                    out.append((line_at(d.start()), v, dv, False))
    return out


def norms(ids: dict, cited=None) -> list:
    """legal_basis findings for the norms the lines cite, each once per contract (`cited` remembers them)."""
    from panel.contract_pages import NORM_RE, NORM_TYPES, norm_level
    cited = set() if cited is None else cited
    out = []
    names = {"law": "Ley", "decree": "Decreto", "resolution": "Resolución", "ordinance": "Ordenanza",
             "municipal_agreement": "Acuerdo", "circular": "Circular", "legislative_act": "Acto Legislativo"}
    for sid, (doc, page, line) in ids.items():
        for m in NORM_RE.finditer(line):
            raw = re.sub(r"[\s-]+", " ", plain(m.group(1)))
            kind = "inter_agency_agreement" if raw.startswith("convenio") else NORM_TYPES.get(raw, "other")
            y = m.group(3).replace(".", "")
            year = int(y) if len(y) == 4 else (1900 + int(y) if int(y) > 30 else 2000 + int(y))
            level = norm_level(kind, line)
            key = (kind, m.group(2).replace(".", "").lstrip("0"), year, level)
            if key in cited or year > date.today().year:
                continue
            cited.add(key)
            agreement = kind == "inter_agency_agreement"   # an agreement between entities is where money comes from
            out.append({"kind": "funding" if agreement else "legal_basis",
                        "statement": (f"The contract refers to agreement (convenio) {key[1]} of {year}." if agreement else
                                      f"The contract invokes {'' if level in ('national', 'unknown') else level + ' '}"
                                      f"{names.get(kind, 'norm')} {key[1]} of {year}."),
                        "parties": [], "amount": None, "unit": None, "date": None,
                        "citations": [{"document_id": doc, "page": page, "quote": line[:cr.MAX_QUOTE], "clause": None}],
                        "by": "code"})
    return out


def against_record(record: dict, findings: list) -> list:
    """An anomaly when the contract value the documents state differs from the SECOP record by more than 1%. SECOP
    Integrado drops the decimal point of values with cents (1.622.614.541,52 published as 162.261.454.152), so a
    record a hundred times the documents' value is read with its last two digits as cents first."""
    try:
        secop = float(record.get("value") or 0)
    except ValueError:
        return []
    out = []
    for f in findings:
        if f.get("kind") != "value" or not f.get("amount") or secop <= 0:
            continue
        cents = 60 < secop / f["amount"] < 140
        given = secop / 100 if cents else secop
        if abs(f["amount"] - given) / given > 0.01:
            read = f" (read as {given:,.2f}: the published figure lost its decimal point)" if cents else ""
            out.append({"kind": "anomaly", "parties": [], "amount": f["amount"], "unit": "COP", "date": None,
                        "statement": f"The documents state a contract value of {f['amount']:,.2f} pesos; the SECOP record "
                                     f"gives {secop:,.0f} pesos{read}.", "citations": f["citations"][:1], "by": "code"})
        break
    return out

"""
The audit of the contract readings (decision 102): the code's layer under the models and the report Claude reviews
above them. Reading is built in layers, cheap to dear (code, then the 4B, 9B, 35B and 27B models); each layer's output
is checked against the cheaper one's, and Claude reads only where they disagree and where a contract stands out (an
outlier is either a contract that needs a close reading or an error; either way it is looked at).

- markers(key)   layer 0, code only: the topics a page holds (supervision, sanctions, delegation, guarantees, cession,
                 modifications, advances, liquidation, funding), leftovers of another entity's template, figures that
                 nearly repeat with a different value, and a name written two ways.
- report(model)  layer 5: for every contract the model read, the topics the code marked that the reading lacks, the
                 essentials missing, the value against SECOP, the markers no anomaly took up, the share of
                 rejections; then the outliers among contracts of the same service. Written to audit_<model>.csv.

    python -m panel.contract_audit markers SECOPI:12-4-906707
    python -m panel.contract_audit report --model qwen3.6-35b-a3b-flow
"""
import json
import re
import sys
from difflib import SequenceMatcher
from pathlib import Path

import pandas as pd

from panel import contract_clerk as ck
from panel import contract_pages as cp
from panel import contract_reading as cr

WORK = cp.WORK

# topic: (pattern on plain text, finding kinds that take it up)
TOPICS = {
    "control": (r"\bsupervis(?:or|ora|ion)\b|\binterventor(?:ia)?\b|\bveedur", {"control"}),
    "sanction": (r"\bmultas?\b|\bclausula penal\b|\bpenal pecuniaria\b|\bcaducidad\b", {"sanction"}),
    "delegation": (r"\bdelega(?:cion|do|da|torio|toria)\b", {"legal_basis", "party"}),
    "guarantee": (r"\bgarantia unica\b|\bpoliza\b|\bamparos?\b", {"guarantee"}),
    "subcontracting": (r"\bcesion\b|\bceder\b|\bsubcontrat", {"subcontracting"}),
    "modification": (r"\badicion(?:al)?\b|\bprorroga\b|\bsuspension\b|\botro ?si\b|\bmodificatori", {"modification"}),
    "advance": (r"\banticipo\b|\bpago anticipado\b", {"payment"}),
    "liquidation": (r"\bliquidacion del contrato\b|\bse liquidara\b|\bliquidar[aá]?\b", {"term"}),
    "drafting": (r"\b(?:proyecto|elaboro|reviso|aprobo|vo\.? ?bo\.?)\s*:", {"party"}),
    "funding": (r"\bdisponibilidad presupuestal\b|\bregistro presupuestal\b|\brubro\b|\bbpin\b|"
                r"\bsistema general de participaciones\b|\bregalias\b", {"funding"}),
}
ESSENTIAL = {"object", "value", "term", "control"}
# the entity a contract calls itself by; a minority of another one is a template leftover
ENTITY_RE = re.compile(r"\b(?:EL|El|el|AL|Al|al|DEL|Del|del)\s+(MUNICIPIO|Municipio|DEPARTAMENTO|Departamento|DISTRITO|Distrito|INSTITUTO|"
                       r"Instituto|FONDO|Fondo)\b(?!\s+(?:de|del|DE|DEL|Administrativo|ADMINISTRATIVO|Nacional|NACIONAL)\b)|\b(?:LA|La|la)\s+(GOBERNACI[OÓ]N|"
                       r"Gobernaci[oó]n|UNIVERSIDAD|Universidad)\b(?!\s+(?:de|del|DE|DEL)\b)")
NAME_RE = re.compile(r"\b[A-ZÁÉÍÓÚÑ]{3,}(?:[ \t]+[A-ZÁÉÍÓÚÑ]{2,}){1,4}\b")
NAME_CTX = re.compile(r"identificad[oa]|\bC\.?\s?C\.?\b|c[eé]dula|representa(?:nte|d[oa])\s+legal|legalmente|\bfirma\b|"
                      r"\bcontratista\b|\balcalde|\bgobernador|\bsupervisor", re.I)
NOT_NAME = re.compile(r"CL[AÁ]USULA|CONTRAT|MUNICIPI|DEPARTAMENT|SECRETAR|REPRESENTA|NACIONAL|REP[UÚ]BLICA|ALCALD|"
                      r"GOBERNA|CONSORCIO|UNI[OÓ]N|LEGAL|CIUDADAN|C[EÉ]DULA|IDENTIFICA|SUPERVIS|INTERVENT|OBJETO|VALOR")


def snippet(text: str, at: int, width: int = 90) -> str:
    return " ".join(text[max(at - width // 3, 0):at + width].split())


def markers(key: str, pages=None) -> list:
    """Layer 0: what the code sees in a contract's pages, one row per mark (pages set aside by kind are skipped)."""
    if pages is None:
        from panel.contract_model import pages_of
        pages = pages_of(key)[1]
    pages = [(d, t, n, x) for d, t, n, x in pages if cp.kind(x) not in cp.SKIP]
    out = []
    # topics: the first page each one shows on, and on how many pages
    for topic, (pat, _) in TOPICS.items():
        hits = [(d, n, x, m) for d, t, n, x in pages for m in [re.search(pat, ck.plain(x))] if m]
        if hits:
            d, n, x, m = hits[0]
            out.append({"check": "topic", "topic": topic, "document_id": d, "page": n, "count": len(hits),
                        "refs": [f"{d}:{n}" for d, n, _, _ in hits],
                        "detail": snippet(ck.plain(x), m.start())})
    # template leftovers: an entity named a few times against the one the contract uses throughout
    seen = {}
    for d, t, n, x in pages:
        for m in ENTITY_RE.finditer(x):
            word = ck.plain(m.group(1) or m.group(2))
            seen.setdefault(word, []).append((d, n, snippet(x, m.start())))
    if seen:
        top = max(seen, key=lambda w: len(seen[w]))
        for w, where in seen.items():
            if w != top and len(where) <= max(2, len(seen[top]) // 5):
                d, n, s = where[0]
                out.append({"check": "template_leftover", "topic": w, "document_id": d, "page": n, "count": len(where), "keys": [w],
                            "detail": f"'{w}' {len(where)} times against '{top}' {len(seen[top])} times: {s}"})
    # figures that nearly repeat: one or two digits apart, within 2% (a typed figure that differs between clauses)
    figs = {}
    for d, t, n, x in pages:
        for m in ck.MONEY_RE.finditer(x):
            try:
                v = ck.money(m.group(1))
            except ValueError:
                continue
            if v >= 1e6:
                figs.setdefault(v, (d, n, m.group(1)))
    vals = sorted(figs)
    for i, a in enumerate(vals):
        for b in vals[i + 1:]:
            if b > a * 1.02:
                break
            da, db = re.sub(r"\D", "", figs[a][2]), re.sub(r"\D", "", figs[b][2])
            if len(da) == len(db) and sum(p != q for p, q in zip(da, db)) <= 2:
                out.append({"check": "figure_variant", "topic": "value", "document_id": figs[b][0], "page": figs[b][1], "keys": [da, db],
                            "count": 2, "detail": f"${figs[a][2]} (doc {figs[a][0]} p. {figs[a][1]}) and ${figs[b][2]} "
                                                  f"(doc {figs[b][0]} p. {figs[b][1]})"})
    # a name written two ways: a person's name found beside an identity number, a signature or an office, and the same
    # name with one word spelt differently (CARLOS CASATRO MEJIA and CARLOS CASTRO MEJIA) on a readable page
    good = [(d, n, x) for d, t, n, x in pages if cp.ocr_quality(x) >= 0.6]
    names = {}
    for d, n, x in good:
        for m in NAME_RE.finditer(x):
            ws = [w for w in m.group().split() if not NOT_NAME.search(w)]
            if len(ws) >= 2 and NAME_CTX.search(x[max(m.start() - 80, 0):m.end() + 80]):
                for i in range(max(len(ws) - 2, 1)):
                    names.setdefault(tuple(ws[i:i + 3]), f"{d}:{n}")
    flagged = set()
    for name, where in names.items():
        for i, w in enumerate(name):
            if len(w) < 4:
                continue
            pat = r"\b" + r"\s+".join(re.escape(v) if j != i else r"([A-ZÁÉÍÓÚÑ]{3,})" for j, v in enumerate(name)) + r"\b"
            for d, n, x in good:
                for m in re.finditer(pat, x):
                    v = m.group(1)
                    pair = frozenset([w, v])
                    if (ck.plain(v) != ck.plain(w) and v not in w and w not in v and pair not in flagged  # not accents, not a cut
                            and SequenceMatcher(None, w, v).ratio() >= 0.8):
                        flagged.add(pair)
                        out.append({"check": "name_variant", "topic": "party", "document_id": d, "page": n, "count": 2, "keys": [w, v], "also": where,
                                    "detail": f"'{' '.join(name)}' is also written '{' '.join(m.group().split())}'"})
    return out


def untaken_topic_pages(m: dict, findings: list) -> list:
    """The pages a topic was marked on that no finding of its kinds cites: a liquidation clause is not taken up by a
    term finding about the start date on another page."""
    kinds = TOPICS[m["topic"]][1]
    cited = {f"{c.get('document_id')}:{c.get('page')}" for f in findings if f.get("kind") in kinds
             for c in f.get("citations") or []}
    return [r for r in m.get("refs") or [] if r not in cited]


def taken(m: dict, findings: list) -> bool:
    """An irregularity the code marked is taken up when an anomaly names it: its word, name or figure."""
    for f in findings:
        if f.get("kind") != "anomaly":
            continue
        said = ck.plain((f.get("statement") or "") + " " + " ".join(c.get("quote") or "" for c in f.get("citations") or []))
        digits = re.sub(r"\D", "", said)
        if any((k.isdigit() and k in digits) or (not k.isdigit() and ck.plain(k) in said) for k in m.get("keys") or []):
            return True
    return False


def days(f: dict):
    u, a = f.get("unit"), f.get("amount")
    return a * {"days": 1, "business_days": 1.4, "months": 30.4, "years": 365}.get(u, 0) if a and u else None


def audit(key: str, model: str, path: Path) -> tuple:
    """The inconsistencies of one reading against the code's marks and the SECOP record, and its measures."""
    from panel.contract_model import pages_of
    r = json.loads(path.read_text(encoding="utf-8"))
    p, pages = pages_of(key)
    marks = markers(key, pages)
    fs = r.get("findings", [])
    kinds = {f["kind"] for f in fs}
    rows = []
    add = lambda check, topic, detail, d=None, n=None: rows.append(  # noqa: E731
        {"contract_key": key, "model": model, "check": check, "topic": topic, "document_id": d, "page": n,
         "detail": detail})
    for k in sorted(ESSENTIAL - kinds):
        add("essential_missing", k, f"the reading has no {k} finding")
    if not any(pp.get("role") == "contractor" for f in fs for pp in f.get("parties") or []):
        add("essential_missing", "contractor", "no party has the contractor role")
    for m in marks:
        if m["check"] == "topic" and len(untaken_topic_pages(m, fs)) == len(m.get("refs") or []):
            add("topic_not_taken", m["topic"], f"marked on {m['count']} pages, no finding of "
                f"{'/'.join(sorted(TOPICS[m['topic']][1]))} cites them: {m['detail']}", m["document_id"], m["page"])
        elif m["check"] != "topic":
            if not taken(m, fs):
                add(m["check"], m["topic"], m["detail"], m["document_id"], m["page"])
    for f in fs:
        if f.get("kind") == "anomaly" and f.get("by") == "code" and "SECOP" in (f.get("statement") or ""):
            add("value_vs_secop", "value", f["statement"])
    values = [f["amount"] for f in fs if f.get("kind") == "value" and f.get("amount")]
    if len({round(v) for v in values}) > 1:
        add("value_disagrees", "value", "the reading gives several values: " + ", ".join(f"{v:,.0f}" for v in values))
    if (r.get("importance") or 0) >= 3:            # the model gives 2 to most; 3 stands out
        add("importance", "contract", f"importance {r['importance']}: {r.get('importance_reason')}")
    read = (r.get("pages") or {}).get("read") or len(pages)
    secop = float(p["record"].get("value") or 0)
    adv = [f["amount"] for f in fs if f.get("kind") == "payment" and f.get("unit") == "percent" and f.get("amount")]
    terms = [d for d in map(days, (f for f in fs if f.get("kind") == "term")) if d]
    measure = {"contract_key": key, "service": p["record"].get("service"), "pages": read,
               "findings_per_page": len(fs) / max(read, 1),
               "anomalies": sum(f["kind"] == "anomaly" for f in fs), "importance": r.get("importance"),
               "value": max(values) if values else None, "secop_value": secop or None,
               "value_per_page": (max(values) if values else secop) / max(len(pages), 1),
               "term_days": max(terms) if terms else None, "advance_pct": max(adv) if adv else None}
    return rows, measure


def outliers(m: pd.DataFrame, min_group: int = 8, cut: float = 3.5) -> list:
    """Contracts far from the others of their service on a measure: robust z (median, MAD) beyond the cut."""
    out = []
    cols = ["findings_per_page", "anomalies", "value_per_page", "term_days", "advance_pct"]
    for service, g in m.groupby("service"):
        if len(g) < min_group:
            continue
        for c in cols:
            x = g[c].astype(float)
            med, mad = x.median(), (x - x.median()).abs().median() * 1.4826
            if not mad or pd.isna(mad):
                continue
            for i, z in ((x - med) / mad).items():
                if abs(z) > cut:
                    out.append({"contract_key": g.at[i, "contract_key"], "check": "outlier", "topic": c,
                                "detail": f"{c} = {g.at[i, c]:,.2f} against a median of {med:,.2f} among {len(g)} "
                                          f"{service} contracts (z {z:+.1f})"})
    return out


def report(model: str) -> pd.DataFrame:
    rows, measures = [], []
    for path in sorted((WORK / model).glob(f"SECOPI_*.{model}.json")):
        key = json.loads(path.read_text(encoding="utf-8"))["contract_key"]
        try:
            r, m = audit(key, model, path)
        except Exception as err:                         # one contract must not stop the report
            r, m = [{"contract_key": key, "model": model, "check": "audit_failed", "topic": "",
                     "detail": f"{type(err).__name__}: {err}"}], None
        rows += r
        if m:
            measures.append(m)
    ms = pd.DataFrame(measures)
    rows += [dict(o, model=model) for o in outliers(ms)] if len(ms) else []
    out = pd.DataFrame(rows)
    out.to_csv(WORK / f"audit_{model}.csv", index=False)
    ms.to_csv(WORK / f"audit_{model}_measures.csv", index=False)
    return out


if __name__ == "__main__":
    cmd, args = (sys.argv[1], sys.argv[2:]) if len(sys.argv) > 1 else ("", [])
    if cmd == "markers":
        for k in args:
            for m in markers(k):
                print(f"{k}  {m['check']:17} {m['topic']:14} doc {m['document_id']} p. {m['page']}: {m['detail'][:140]}")
    elif cmd == "report":
        model = args[args.index("--model") + 1] if "--model" in args else "qwen3.6-35b-a3b-flow"
        t = report(model)
        print(t.groupby("check").size().to_string() if len(t) else "nothing to report")
        print(f"written to {WORK / f'audit_{model}.csv'}")
    else:
        print(__doc__)

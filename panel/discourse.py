"""
What was discussed (decisions 85 and 89): the documents of research/norms/discourse_inventory.csv, captured and
loaded with the venue they come from.

For each item of the inventory:
- the venue (plenary, committee, control body, planning office, outlet) goes to State_Action.DiscourseVenues with
  its nature (state, non-state) and branch, read from its name;
- the page or PDF is downloaded from its open official source (one request a second) and kept with its SHA-256
  under <EVIDENCE_ROOT>/discourse/. Pages behind a subscription (vLex) are not fetched: they stay listed with their
  venue and date and without text, as a gap;
- the text goes to State_Action.DiscourseDocuments, and each norm named in `related_norm` that is loaded becomes a
  DiscourseNormLinks row (relation by kind: a debate debated the norm, an evaluation or control report evaluated it).

Speakers, interest groups, participants and outcomes are coded on the text afterwards, like the norms.
Downloaded pages are untrusted data: parsed as text, never executed.
Run:  python -m panel.discourse
"""
import hashlib
import re
import unicodedata
from datetime import datetime, timezone

import pandas as pd
import requests

from panel.load_db import connect
from panel.norms import HEADERS, ROOT as NORMS_ROOT, fetch, page_text, pdf_text

INVENTORY = "research/norms/discourse_inventory.csv"
ROOT = NORMS_ROOT.parent / "discourse"
CLOSED = ("vlex.com",)                                         # subscription sites: not fetched
RELATION = {"senate_debate": "debated", "chamber_debate": "debated", "assembly_session": "debated",
            "council_session": "debated", "evaluation": "evaluated", "control_report": "evaluated",
            "technical_report": "evaluated", "academic_study": "evaluated", "press_special": "criticised"}
NORM = re.compile(r"(Ley|Decreto|Resoluci[oó]n|CONPES|Acto Legislativo)\s+(\d+)(?:\s+de\s+(\d{4}))?", re.I)
NORM_TYPE = {"ley": ("law", "development_plan"), "decreto": ("decree",), "resolucion": ("resolution",),
             "conpes": ("conpes",), "acto legislativo": ("legislative_act",)}


def plain(s) -> str:
    return " ".join(unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower().split())


def venue_of(name: str) -> dict:
    v = plain(name)
    if any(k in v for k in ("oecd", "ocde", "universidad", "fundacion", "revista")):
        nature, branch = "non_state", "none"
    elif any(k in v for k in ("congreso", "senado", "camara", "gaceta", "asamblea", "concejo")):
        nature, branch = "state", "legislative"
    elif any(k in v for k in ("contraloria", "procuraduria", "defensoria", "personeria", "auditoria")):
        nature, branch = "state", "control"
    elif any(k in v for k in ("corte", "tribunal", "juzgado", "consejo de estado")):
        nature, branch = "state", "judicial"
    else:
        nature, branch = "state", "executive"
    level = 1 if not any(k in v for k in ("asamblea", "concejo", "gobernacion", "alcaldia")) else None
    return {"name": name.strip()[:255], "nature": nature, "branch": branch, "level_id": level}


def main():
    inv = pd.read_csv(INVENTORY, dtype=str, keep_default_na=False)
    ROOT.mkdir(parents=True, exist_ok=True)
    db = connect()
    db.autocommit = False
    cur = db.cursor()
    cur.execute("SELECT COUNT(*) FROM State_Action.DiscourseExcerpts")
    if cur.fetchone()[0]:
        raise SystemExit("discourse: codings hang on these documents; reload only after exporting them")
    norms = pd.read_sql("SELECT n.id, t.code type, n.number, YEAR(n.issued_on) year FROM State_Action.Norms n "
                        "JOIN State_Action.NormTypes t ON t.id = n.type_id", db)
    norms["number"] = norms["number"].astype(str).str.lstrip("0")
    for t in ("DiscourseNormLinks", "DiscourseParticipants", "DiscourseDocuments", "DiscourseVenues"):
        cur.execute(f"DELETE FROM State_Action.{t}")
    session = requests.Session()
    session.headers.update(HEADERS)
    venues, captures = {}, []
    for i, r in enumerate(inv.itertuples(index=False), 1):
        v = venue_of(r.venue or "unknown")
        key = plain(v["name"])                                 # names are unique regardless of case and accents
        if key not in venues:
            cur.execute("INSERT INTO State_Action.DiscourseVenues (name, nature, branch, level_id) VALUES (%s, %s, %s, %s)",
                        (v["name"], v["nature"], v["branch"], v["level_id"]))
            venues[key] = cur.lastrowid
        text, digest, captured, status = None, None, None, "captured"
        if any(c in r.url for c in CLOSED):
            status = "not open (subscription site)"
        else:
            try:
                raw = fetch(session, r.url)
                digest = hashlib.sha256(raw).hexdigest()
                kind = "pdf" if raw[:4] == b"%PDF" else "html"
                (ROOT / f"{i:03d}.{kind}").write_bytes(raw)
                text = pdf_text(raw) if kind == "pdf" else page_text(raw)
                captured = datetime.now(timezone.utc).replace(tzinfo=None)
            except Exception as e:                              # a failed page is recorded, never retried in a loop
                status = f"error: {str(e)[:120]}"
        day = pd.to_datetime(r.published_on, errors="coerce")
        cur.execute("INSERT INTO State_Action.DiscourseDocuments (kind, title, venue, venue_id, published_on, source_url, "
                    "sha256, captured_at, text) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)",
                    (r.kind if r.kind in RELATION else "other", r.title[:500], (r.venue or "")[:255], venues[key],
                     None if pd.isna(day) else day.date(), r.url[:500], digest, captured, text))
        doc = cur.lastrowid
        links = 0
        for m in NORM.finditer(r.related_norm):
            kinds = NORM_TYPE[plain(m.group(1))]
            hit = norms[norms["type"].isin(kinds) & (norms["number"] == m.group(2).lstrip("0")) &
                        ((norms["year"].astype(str) == m.group(3)) if m.group(3) else True)]
            for nid in hit["id"].head(1):
                cur.execute("INSERT IGNORE INTO State_Action.DiscourseNormLinks VALUES (%s, %s, %s, 2)",
                            (doc, int(nid), RELATION.get(r.kind, "preceded")))
                links += 1
        captures.append({"document": i, "title": r.title[:80], "status": status, "sha256": digest,
                         "characters": len(text or ""), "norm_links": links})
        print(f"  {i}/{len(inv)} {r.kind}: {status}, {len(text or ''):,} characters, {links} norm links", flush=True)
    db.commit()
    db.close()
    pd.DataFrame(captures).to_csv("research/norms/discourse_captures.csv", index=False)
    c = pd.DataFrame(captures)
    print(f"  discourse documents: {len(c)}; with text: {(c['characters'] > 0).sum()}; venues: {len(venues)}; "
          f"norm links: {c['norm_links'].sum()}")


if __name__ == "__main__":
    main()

"""
The normative logic (decision 85): the official text of each plan, CONPES and norm in research/norms/inventory.csv,
split into the provisions coding rests on.

For each verified item of the inventory:
- the official page is downloaded (one request a second; Senate pages split in parts, _pr001, _pr002 ..., are
  followed) and kept as captured, with its SHA-256 and capture time, under <EVIDENCE_ROOT>/norms/;
- the text is split into articles and their paragraphs (ARTICULO n / PARAGRAFO n). The Senate's validity notes
  stay in the provision's text, and each "modificado / derogado / adicionado / reglamentado por el articulo X de la
  Ley Y de Z" note becomes an amendment once the amending norm is also loaded;
- State_Action.Norms (with the government in office on the issue date), NormProvisions, NormPaths and
  NormAmendments are loaded. PDFs (CONPES, plan bases) are stored and listed for text extraction; they are not split
  here.

Downloaded pages are untrusted data: parsed as text, never executed.
Run:  python -m panel.norms
"""
import hashlib
import os
import re
import time
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests

from panel.load_db import connect, load

try:                                  # Funcion Publica's server omits its intermediate certificate: verify against the
    import truststore                 # Windows store, which has it, instead of turning verification off
    truststore.inject_into_ssl()
except ImportError:
    pass

INVENTORY = Path("research/norms/inventory.csv")
ROOT = Path(os.environ.get("EVIDENCE_ROOT", r"E:\Datos\ColombiaEd-ViolenceImpact-local\evidence")) / "norms"
HEADERS = {"User-Agent": "ColombiaEd-ViolenceImpact research archive (public norms)"}
TYPE_CODES = {"constitution": 1, "legislative_act": 2, "law": 3, "development_plan": 4, "decree": 5, "resolution": 6,
              "conpes": 7, "ruling": 8, "agreement": 9, "sector_plan": 10, "ordinance": 11, "municipal_agreement": 12,
              "technical_norm": 13, "circular": 14, "other": 15}
# "ARTICULO 1o." (ordinal o), "ARTICULO 4A" (inserted between 4 and 5), "ARTICULO 2.3.3.6.1.1." (the numbering of
# the single regulatory decrees), "ARTICULO UNICO"; a heading,
# so it is followed by a period, a dash or a colon
ARTICLE = re.compile(r"^\s*(ART[IÍ]CULO|Art[ií]culo)\s+(\d+(?:\.\d+)*(?:[A-Z]|-\d+)?|[ÚU]NICO|[ÚU]nico)(?:o|º|°)?\s*[.\-:]", re.M)
PARAGRAPH = re.compile(r"^\s*(PAR[ÁA]GRAFO|Par[áa]grafo)\s*(\d+[oº°]?|[ÚU]NICO|PRIMERO|SEGUNDO|TERCERO|TRANSITORIO)?\.?", re.M)
NOTE = re.compile(r"(modificad[oa]|derogad[oa]|adicionad[oa]|reglamentad[oa]|sustituid[oa])\s+por\s+el\s+art[ií]culo\s+(\d+)\s+de\s+la\s+(ley|decreto)\s+(\d+)\s+de\s+(\d{4})", re.I)


def plain(s: str) -> str:
    return unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()


def fetch(session, url: str) -> bytes:
    time.sleep(1.0)
    r = session.get(url, timeout=120)
    r.raise_for_status()
    return r.content


def page_text(html: bytes) -> str:
    from bs4 import BeautifulSoup
    # pages declare one encoding and send another (Funcion Publica says ISO-8859-1 and sends UTF-8 with a BOM):
    # UTF-8 first, Latin-1 if it is not
    try:
        decoded = html.decode("utf-8-sig")
    except UnicodeDecodeError:                            # Windows-1252, the real encoding behind most "ISO-8859-1"
        decoded = html.decode("cp1252", errors="replace")
    soup = BeautifulSoup(decoded, "html.parser")
    for tag in soup(["script", "style"]):
        tag.decompose()
    for tag in soup.find_all("br"):
        tag.replace_with("\n")
    for tag in soup.find_all(["p", "div", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6", "blockquote", "table"]):
        tag.append("\n")                                  # a block ends a line; inline tags do not
    text = re.sub(r"[ \t\xa0]+", " ", soup.get_text(""))
    return "\n".join(line.strip() for line in text.splitlines() if line.strip())


def senate_parts(url: str, html: bytes) -> list:
    """The Senate splits long norms in pages: ley_0115_1994.html, ley_0115_1994_pr001.html, ..."""
    if "secretariasenado.gov.co" not in url:
        return []
    base = url.rsplit("/", 1)[0]
    stem = Path(url.split("?")[0]).stem.split("_pr")[0]
    found = sorted(set(re.findall(rf"{re.escape(stem)}_pr\d{{3}}\.html", html.decode("latin-1", "ignore"))))
    return [f"{base}/{f}" for f in found]


def split(text: str) -> list:
    """[(label, parent_label, text)]: every article, and every paragraph inside its article."""
    marks = [(m.start(), "Art. " + plain(m.group(2)).upper().replace("UNICO", "Unico")) for m in ARTICLE.finditer(text)]
    out = []
    for i, (pos, label) in enumerate(marks):
        end = marks[i + 1][0] if i + 1 < len(marks) else len(text)
        body = text[pos:end].strip()
        out.append((label, None, body))
        pars = list(PARAGRAPH.finditer(body))
        for j, p in enumerate(pars):
            stop = pars[j + 1].start() if j + 1 < len(pars) else len(body)
            out.append((f"Par. {plain(p.group(2) or j + 1).strip()}", label, body[p.start():stop].strip()))
    # an article label repeated (a quoted article of another norm) keeps its first occurrence only
    seen, unique = set(), []
    for label, parent, body in out:
        key = (label, parent)
        if key in seen:
            continue
        seen.add(key)
        unique.append((label, parent, body))
    return unique


def government(day, govs: pd.DataFrame):
    for g in govs.itertuples(index=False):
        if g.start_date <= day < g.end_date:
            return int(g.id)
    return None


def main():
    inv = pd.read_csv(INVENTORY, dtype=str, keep_default_na=False)
    inv = inv[inv["verified"].str.lower().isin(["true", "1", "yes"])].copy()
    inv["issued"] = pd.to_datetime(inv["issued_on"], errors="coerce").dt.date
    inv = inv.dropna(subset=["issued"]).drop_duplicates(["type", "number", "issued"])
    db = connect()
    govs = pd.read_sql("SELECT id, start_date, end_date FROM RelationsAndConclusions.Governments", db)
    paths = pd.read_sql("SELECT id, code FROM State_Action.PolicyPaths", db)
    db.close()
    ROOT.mkdir(parents=True, exist_ok=True)
    session = requests.Session()
    session.headers.update(HEADERS)
    norms, provisions, captures, notes = [], [], [], []
    for n, r in enumerate(inv.itertuples(index=False), 1):
        nid = n
        try:
            html = fetch(session, r.official_url)
        except requests.RequestException as e:
            captures.append({"norm": f"{r.type} {r.number} {r.issued}", "url": r.official_url, "status": f"error: {e}"})
            continue
        pages = [html] + [fetch(session, u) for u in senate_parts(r.official_url, html)]
        raw = b"".join(pages)
        digest = hashlib.sha256(raw).hexdigest()
        kind = "pdf" if raw[:4] == b"%PDF" else "html"
        path = ROOT / f"{nid:05d}_{plain(r.type)}_{plain(r.number).replace('/', '-')}_{r.issued}.{kind}"
        path.write_bytes(raw)
        captures.append({"norm": f"{r.type} {r.number} {r.issued}", "url": r.official_url, "status": "captured",
                         "sha256": digest, "path": str(path), "pages": len(pages),
                         "captured_at": datetime.now(timezone.utc).isoformat(timespec="seconds")})
        norms.append({"id": nid, "type_id": TYPE_CODES.get(r.type, 15), "number": r.number[:40], "issued_on": r.issued,
                      "title": r.title[:500], "source_url": r.official_url[:500], "government_id": government(r.issued, govs),
                      "paths": r.paths})
        if kind == "html":
            text = "\n".join(page_text(p) for p in pages)
            for label, parent, body in split(text):
                provisions.append({"norm_id": nid, "label": label[:60], "parent": parent, "text": body})
                for m in NOTE.finditer(body):
                    notes.append({"norm_id": nid, "label": label, "kind": m.group(1).lower(), "article": m.group(2),
                                  "amending": f"{m.group(3).lower()} {m.group(4)} de {m.group(5)}"})
        print(f"  {n}/{len(inv)} {r.type} {r.number} de {r.issued}: {kind}, "
              f"{sum(1 for p in provisions if p['norm_id'] == nid):,} provisions", flush=True)

    N = pd.DataFrame(norms)
    P = pd.DataFrame(provisions)
    P["id"] = range(1, len(P) + 1)
    pid = {(r.norm_id, r.label): r.id for r in P[P["parent"].isna()].itertuples(index=False)}
    P["parent_id"] = [pid.get((a, b)) if isinstance(b, str) else None for a, b in zip(P["norm_id"], P["parent"])]
    P["parent_id"] = P["parent_id"].astype("Int64")
    code = dict(zip(paths["code"], paths["id"]))
    new_paths = sorted({p.strip() for s in N["paths"] for p in str(s).replace(";", ",").split(",") if p.strip()} - set(code))
    for p in new_paths:                                   # paths come out of the reading (decision 85)
        code[p] = max(code.values(), default=0) + 1
    NP = pd.DataFrame([{"norm_id": r.id, "path_id": code[p.strip()]} for r in N.itertuples(index=False)
                       for p in str(r.paths).replace(";", ",").split(",") if p.strip()]).drop_duplicates()
    # amendments: the amending norm must also be loaded; its article is matched by label
    key = {(TYPE_CODES["law"] if t == "ley" else TYPE_CODES["decree"], num, yr): nid
           for nid, t, num, yr in [(r.id, "ley" if r.type_id in (3, 4) else "decreto", str(r.number).lstrip("0"),
                                    str(r.issued_on)[:4]) for r in N.itertuples(index=False)]}
    A = []
    for x in notes:
        t, num, _, yr = x["amending"].split()
        target = key.get((TYPE_CODES["law"] if t == "ley" else TYPE_CODES["decree"], num.lstrip("0"), yr))
        if target is None:
            continue
        src, dst = pid.get((x["norm_id"], x["label"])), pid.get((target, f"Art. {x['article']}"))
        if src and dst and src != dst:
            kind = {"modificad": "amends", "sustituid": "amends", "derogad": "repeals", "adicionad": "adds",
                    "reglamentad": "regulates"}[x["kind"][:-1] if x["kind"][-1] in "oa" else x["kind"]]
            A.append({"provision_id": src, "amended_by_id": dst, "kind": kind})
    A = pd.DataFrame(A).drop_duplicates(["provision_id", "amended_by_id"]) if A else pd.DataFrame(columns=["provision_id", "amended_by_id", "kind"])
    pd.DataFrame(captures).to_csv("research/norms/captures.csv", index=False)
    print(f"  norms: {len(N):,}; provisions: {len(P):,}; amendments linked: {len(A):,}; validity notes read: {len(notes):,}; "
          f"new paths: {new_paths}")

    db = connect()
    cur = db.cursor()
    cur.execute("SELECT COUNT(*) FROM State_Action.NormExcerpts")
    if cur.fetchone()[0]:                                     # provision ids are not stable across reloads
        raise SystemExit("norms: codings hang on these provisions; reload only after exporting them")
    cur.execute("SET FOREIGN_KEY_CHECKS = 0")
    for t in ("NormAmendments", "NormPaths", "NormProvisions", "Norms"):
        cur.execute(f"DELETE FROM State_Action.{t}")
    cur.execute("INSERT IGNORE INTO State_Action.NormTypes (id, code, name) VALUES (14, 'circular', 'Circular or instruction'), "
                "(15, 'other', 'Other official document')")
    for p in new_paths:
        cur.execute("INSERT INTO State_Action.PolicyPaths (id, code, name, note) VALUES (%s, %s, %s, %s)",
                    (code[p], p, p.replace("_", " "), "came out of the normative inventory"))
    load(cur, "State_Action.Norms", N, ["id", "type_id", "number", "issued_on", "title", "source_url", "government_id"])
    load(cur, "State_Action.NormProvisions", P, ["id", "norm_id", "parent_id", "label", "text"])
    load(cur, "State_Action.NormPaths", NP, ["norm_id", "path_id"])
    load(cur, "State_Action.NormAmendments", A, ["provision_id", "amended_by_id", "kind"])
    cur.execute("SET FOREIGN_KEY_CHECKS = 1")
    db.commit()
    db.close()


ORDINAL = re.compile(r"^\s*(PRIMERO|SEGUNDO|TERCERO|CUARTO|QUINTO|SEXTO|S[EÉ]PTIMO|OCTAVO|NOVENO|D[EÉ]CIMO\w*)\s*[.\-:]", re.M)


def pdf_text(raw: bytes) -> str:
    import io
    from pypdf import PdfReader
    pages = [pg.extract_text() or "" for pg in PdfReader(io.BytesIO(raw)).pages]
    text = re.sub(r"[ \t\xa0]+", " ", chr(10).join(pages))
    return chr(10).join(line.strip() for line in text.splitlines() if line.strip())


def parts(text: str, size: int = 3000) -> list:
    """Text with no articles (CONPES, guides, plan bases) cut at line ends into parts of about `size` characters."""
    out, cur = [], []
    for line in text.splitlines():
        cur.append(line)
        if sum(len(x) + 1 for x in cur) >= size:
            out.append("\n".join(cur)); cur = []
    if cur:
        out.append("\n".join(cur))
    return [(f"Part {i}", None, body) for i, body in enumerate(out, 1)]


def ruling(text: str) -> list:
    """A ruling decides in its RESUELVE section, by ordinals; what comes before is its reasoning, in parts."""
    cut = re.search(r"^\s*R\s*E\s*S\s*U\s*E\s*L\s*V\s*E\s*:?\s*$", text, re.M | re.I)
    if not cut:
        return parts(text)
    # a ruling quotes the decisions of the lower courts, each with its own RESUELVE: the Court's is the last one,
    # and it ends where the notification formula or the signatures begin
    cut = list(re.finditer(r"^\s*R\s*E\s*S\s*U\s*E\s*L\s*V\s*E\s*:?\s*$", text, re.M | re.I))[-1]
    head, tail = text[:cut.start()], text[cut.end():]
    stop = re.search(r"^\s*(Notif[ií]quese|C[oó]piese|Comun[ií]quese|C[uú]mplase)", tail, re.M | re.I)
    tail = tail[:stop.end() if stop else len(tail)]
    marks = list(ORDINAL.finditer(tail))
    decided = [(f"Resuelve {plain(m.group(1)).capitalize()}", None,
                tail[m.start():(marks[i + 1].start() if i + 1 < len(marks) else len(tail))].strip())
               for i, m in enumerate(marks)] or [("Resuelve", None, tail.strip())]
    return [(f"Reasoning {lab.split()[1]}", p, b) for lab, p, b in parts(head)] + decided


def fill(rulings: bool = False):
    """Norms that came out with no provisions: read their stored capture (no new download) and split it as a PDF,
    a ruling or plain parts. With `rulings`, every ruling is split again first: a ruling quotes the articles of the
    decree it reviews, so it is split by its RESUELVE, never by articles (decision 92)."""
    caps = pd.read_csv("research/norms/captures.csv", dtype=str, keep_default_na=False)
    db = connect()
    db.autocommit = False                                     # all or nothing
    cur = db.cursor()
    if rulings:
        cur.execute("SELECT COUNT(*) FROM State_Action.NormExcerpts")
        if cur.fetchone()[0]:
            raise SystemExit("norms: codings hang on these provisions; re-split only before coding")
        rulings_of = ("SELECT n.id FROM State_Action.Norms n JOIN State_Action.NormTypes t ON t.id = n.type_id "
                      "WHERE t.code = 'ruling'")
        cur.execute(f"DELETE FROM State_Action.NormAmendments WHERE provision_id IN (SELECT id FROM State_Action.NormProvisions "
                    f"WHERE norm_id IN ({rulings_of})) OR amended_by_id IN (SELECT id FROM State_Action.NormProvisions "
                    f"WHERE norm_id IN ({rulings_of}))")
        cur.execute(f"DELETE FROM State_Action.NormProvisions WHERE parent_id IS NOT NULL AND norm_id IN ({rulings_of})")
        cur.execute(f"DELETE FROM State_Action.NormProvisions WHERE norm_id IN ({rulings_of})")
    # pages read before as Latin-1 kept Windows-1252 quotes and dashes as control characters
    c1 = {chr(b): bytes([b]).decode("cp1252", errors="ignore") for b in range(0x80, 0xA0)}
    cur.execute("SELECT id, text FROM State_Action.NormProvisions WHERE text REGEXP '[\\\\x{80}-\\\\x{9F}]'")
    for pid, body in cur.fetchall():
        cur.execute("UPDATE State_Action.NormProvisions SET text = %s WHERE id = %s",
                    ("".join(c1.get(ch, ch) for ch in body), pid))
    empty = pd.read_sql("SELECT n.id, t.code type, n.number, n.issued_on FROM State_Action.Norms n "
                        "JOIN State_Action.NormTypes t ON t.id = n.type_id "
                        "WHERE NOT EXISTS (SELECT 1 FROM State_Action.NormProvisions p WHERE p.norm_id = n.id)", db)
    cur.execute("SELECT COALESCE(MAX(id), 0) FROM State_Action.NormProvisions")
    next_id = cur.fetchone()[0] + 1
    for r in empty.itertuples(index=False):
        cap = caps[caps["path"].map(lambda p: Path(p).name.startswith(f"{r.id:05d}_"))]
        if cap.empty or not Path(cap["path"].iloc[0]).is_file():
            print(f"  {r.type} {r.number}: no capture"); continue
        raw = Path(cap["path"].iloc[0]).read_bytes()
        text = pdf_text(raw) if raw[:4] == b"%PDF" else page_text(raw)
        rows = ruling(text) if r.type == "ruling" else (split(text) or parts(text))
        ids = {}
        for label, parent, body in rows:
            ids[label] = next_id
            cur.execute("INSERT INTO State_Action.NormProvisions (id, norm_id, parent_id, label, text) VALUES (%s, %s, %s, %s, %s)",
                        (next_id, r.id, ids.get(parent) if parent else None, label[:60], body))
            next_id += 1
        print(f"  {r.type} {r.number} de {r.issued_on}: {len(rows):,} provisions ({len(text):,} characters)", flush=True)
    db.commit()
    db.close()


def linked_pdfs():
    """Some official pages (the school-feeding unit's resolutions) carry only the site's frame and link the norm as a
    PDF: for a norm whose stored page holds no article, the linked PDF that names the norm is fetched, kept with its
    hash next to the page, split, and put in place of the frame."""
    caps = pd.read_csv("research/norms/captures.csv", dtype=str, keep_default_na=False)
    db = connect()
    db.autocommit = False
    cur = db.cursor()
    frame = pd.read_sql("SELECT n.id, n.number, n.source_url FROM State_Action.Norms n "
                        "JOIN State_Action.NormProvisions p ON p.norm_id = n.id "
                        "GROUP BY n.id HAVING COUNT(*) <= 2 AND MAX(CHAR_LENGTH(p.text)) < 2600 "
                        "AND SUM(p.label LIKE 'Art.%%') = 0".replace("%%", "%"), db)
    session = requests.Session()
    session.headers.update(HEADERS)
    cur.execute("SELECT COALESCE(MAX(id), 0) FROM State_Action.NormProvisions")
    next_id = cur.fetchone()[0] + 1
    rows = []
    for r in frame.itertuples(index=False):
        i = caps.index[caps["path"].map(lambda p: Path(p).name.startswith(f"{r.id:05d}_"))]
        if not len(i):
            continue
        html = Path(caps.at[i[0], "path"]).read_bytes().decode("utf-8", "ignore")
        links = sorted(set(re.findall(r"href=[\"']([^\"']+\.pdf[^\"']*)", html, re.I)))
        num = str(r.number).lstrip("0")
        named = [u for u in links if "INOP" not in u and "Anexo" not in u and
                 (re.search(rf"(?<!\d)0*{re.escape(num)}(?!\d)", u) or re.search(r"resoluci|RSN", u, re.I))]
        if not named or "/" not in r.source_url[8:]:
            print(f"  norm {r.id} ({r.number}): no linked PDF that names it")
            continue
        url = requests.compat.urljoin(r.source_url, named[0])
        try:
            raw = fetch(session, url)
        except requests.RequestException as e:
            print(f"  norm {r.id} ({r.number}): {e}")
            continue
        if raw[:4] != b"%PDF":
            print(f"  norm {r.id} ({r.number}): the link is not a PDF")
            continue
        path = Path(caps.at[i[0], "path"]).with_suffix(".pdf")
        path.write_bytes(raw)
        text = pdf_text(raw)
        parts_ = split(text) or parts(text)
        cur.execute("SELECT COUNT(*) FROM State_Action.NormExcerpts x JOIN State_Action.NormProvisions p ON p.id = x.provision_id "
                    "WHERE p.norm_id = %s", (r.id,))
        if cur.fetchone()[0]:
            print(f"  norm {r.id}: coded already, left as it is")
            continue
        cur.execute("DELETE FROM State_Action.NormProvisions WHERE norm_id = %s AND parent_id IS NOT NULL", (r.id,))
        cur.execute("DELETE FROM State_Action.NormProvisions WHERE norm_id = %s", (r.id,))
        ids = {}
        for label, parent, body in parts_:
            ids[label] = next_id
            cur.execute("INSERT INTO State_Action.NormProvisions (id, norm_id, parent_id, label, text) VALUES (%s, %s, %s, %s, %s)",
                        (next_id, r.id, ids.get(parent) if parent else None, label[:60], body))
            next_id += 1
        rows.append({"norm": f"resolution {r.number}", "url": url, "status": "captured (linked PDF)",
                     "sha256": hashlib.sha256(raw).hexdigest(), "path": str(path), "pages": 1,
                     "captured_at": datetime.now(timezone.utc).isoformat(timespec="seconds")})
        print(f"  norm {r.id} ({r.number}): {len(parts_)} provisions from {url[-70:]}", flush=True)
    db.commit()
    db.close()
    if rows:
        pd.concat([caps, pd.DataFrame(rows)], ignore_index=True).to_csv("research/norms/captures.csv", index=False)


if __name__ == "__main__":
    import sys
    if sys.argv[1:2] == ["fill"]:
        fill(rulings="--rulings" in sys.argv)
    elif sys.argv[1:2] == ["pdfs"]:
        linked_pdfs()
    else:
        main()

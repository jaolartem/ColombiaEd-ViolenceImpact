"""
Reading contracts into findings with their literal citations (decision 102): the structure the local model fills
(decisions 70-72, 96), after Lozano Ayala (2008), pp. 139-141, the matrix of contracts taken apart into rows.

    python -m panel.contract_reading create                     the tables of Tables_and_relations.sql, section 102, in the live database
    python -m panel.contract_reading prepare <key> [--as bulk|critical|nodal|validation|example] [--types C,ADIC]
                                                                 extracts the texts of a contract's documents and writes its packet
    python -m panel.contract_reading prompt <key>                prints what the reader is given: codebook, record, texts
    python -m panel.contract_reading check <reading.json> [...]  what load would reject, writing nothing
    python -m panel.contract_reading load <reading.json> [...] --coder <id> --model <name>
    python -m panel.contract_reading agreement <key>             two readers of one contract, finding by finding (decision 72)

A contract key is the SECOP II id_contrato, or SECOPI:<constancia> (SECOPI:<constancia>/<document id> when a process
signed several contracts). SECOP I documents come from the evidence copies (panel.evidence, decision 58); the text
of each is extracted with pdftotext into the text root (CONTRACT_TEXT_ROOT, default cache/contract_texts), one file
per document with its pages split by form feeds, and listed in Territorial_Context.ContractTexts with its hash. A
scan with no text layer, or a TIFF, is read by OCR (Tesseract, Spanish, pages at 300 dpi); the extractor column says
which. OCR text keeps its errors, and quotes must copy them as they are.

Every finding rests on a quote found literally in a text the reader was given (line breaks and runs of spaces may be
written as one space, nothing else may differ); its page and offsets are computed here, not taken from the reader.
Every figure must have its digits in a quote, every date its year, every party its name and, when given, its
document. A finding that fails any of this is rejected whole and written to research/contracts/rejected.csv. A file
is loaded once (research/contracts/loaded.csv). Parties are matched to Territorial_Context.Parties by document,
never by name (decision 61). The codebook is research/contracts/codebook.md.
"""
import json
import os
import re
import subprocess
import sys
import unicodedata
from datetime import date, datetime
from hashlib import sha256
from pathlib import Path

import pandas as pd

from panel.load_db import connect
from panel.norm_coding import plain, sample_size  # noqa: F401  (sample_size: validation sets, decision 72)
from panel.parties import check_digit
from panel.paths import evidence_root

REPO = Path(__file__).resolve().parent.parent
OUT = REPO / "research" / "contracts"
CODEBOOK = OUT / "codebook.md"
LEDGER = OUT / "loaded.csv"
REJECTED = OUT / "rejected.csv"
TEXT_ROOT = Path(os.environ.get("CONTRACT_TEXT_ROOT", REPO / "cache" / "contract_texts"))
EVIDENCE_ROOTS = [evidence_root()]
UNITS = {"COP", "percent", "days", "business_days", "months", "years", "km", "rations", "students", "units", "SMLMV"}
MIN_QUOTE, MAX_QUOTE = 15, 600
DEFAULT_TYPES = ("C", "ADIC")                       # the contract and its additions; prior studies and terms on request


# ------------------------------------------------------------------ schema
def create():
    """Section 102 of Tables_and_relations.sql in the live database, without touching what is already there."""
    sql = (REPO / "Tables_and_relations.sql").read_text(encoding="utf-8")
    part = sql[sql.index("-- 102: reading contracts"):]
    db = connect()
    cur = db.cursor()
    for stmt in [s.strip() for s in re.split(r";\s*\n", part) if s.strip()]:
        body = "\n".join(l for l in stmt.splitlines() if not l.lstrip().startswith("--") or "CREATE" in l).strip()
        body = (body.replace("CREATE TABLE", "CREATE TABLE IF NOT EXISTS", 1)
                    .replace("INSERT INTO", "INSERT IGNORE INTO", 1)
                    .replace("CREATE VIEW", "CREATE OR REPLACE VIEW", 1))
        if body:
            cur.execute(body)
    db.commit()
    db.close()
    print("  contract-reading tables in place")


# ------------------------------------------------------------------ texts
def evidence_roots() -> list:
    """Every evidence folder present: the Windows copies (read only from Ubuntu) and the ones captured from Ubuntu."""
    roots = [r for r in EVIDENCE_ROOTS if (r / "secop" / "SECOPI").is_dir()]
    if not roots:
        raise SystemExit(f"no evidence folder in {EVIDENCE_ROOTS}")
    return roots


def manifest() -> pd.DataFrame:
    m = pd.concat([pd.read_csv(r / "secop" / "SECOPI" / "manifest.csv", dtype=str) for r in evidence_roots()
                   if (r / "secop" / "SECOPI" / "manifest.csv").is_file()], ignore_index=True)
    m["doc_type"] = m["file_name"].str.extract(r"^([A-Z]+)_", expand=False)
    return m[m["status"] == "captured"].drop_duplicates("document_id", keep="last")


def tool_version(cmd: list, name: str) -> str:
    out = subprocess.run(cmd, capture_output=True, text=True)
    return f"{name} " + re.search(r"\d+(?:\.\d+)+", out.stderr + out.stdout).group(0)


def ocr(path: Path) -> str:
    """Tesseract in Spanish over each page (a PDF rendered at 300 dpi, or the pages of a TIFF), pages split by form feeds."""
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        if path.suffix.lower() == ".pdf":
            subprocess.run(["pdftoppm", "-r", "300", "-gray", "-png", str(path), f"{tmp}/p"], check=True,
                           capture_output=True)
            pages = sorted(Path(tmp).glob("p-*.png"))
        else:
            pages = [path]
        texts = []
        for page in pages:
            out = subprocess.run(["tesseract", str(page), "-", "-l", "spa", "--psm", "4"], capture_output=True, check=True)
            texts.append(out.stdout.decode("utf-8", "replace").strip("\f"))
        return "\f".join(texts)


def extract(cur, constancia: str, document_id: str, doc_type: str) -> int:
    """The text of one evidence copy, written to the text root and listed in ContractTexts; returns its id. A PDF
    without a text layer, or a TIFF, is read by OCR (Tesseract, Spanish), and the extractor says so."""
    files = [f for r in evidence_roots() for f in (r / "secop" / "SECOPI" / constancia).glob(f"{document_id}_*")]
    if not files:
        raise SystemExit(f"document {document_id} of {constancia} is not among the evidence copies")
    f = files[0]
    suffix = f.suffix.lower()
    if suffix not in (".pdf", ".tif", ".tiff"):
        raise SystemExit(f"{f.name}: only PDF and TIFF documents are read")
    text, extractor = "", tool_version(["pdftotext", "-v"], "pdftotext")
    if suffix == ".pdf":
        raw = subprocess.run(["pdftotext", "-enc", "UTF-8", str(f), "-"], capture_output=True, check=True).stdout
        text = raw.decode("utf-8", "replace")
    if sum(ch.isalnum() for ch in text) < 40 * max(text.count("\f"), 1):
        text = ocr(f)
        extractor = tool_version(["tesseract", "--version"], "tesseract") + " spa"
    text = unicodedata.normalize("NFC", text)
    rel = Path("SECOPI") / constancia / f"{document_id}.txt"
    (TEXT_ROOT / rel).parent.mkdir(parents=True, exist_ok=True)
    (TEXT_ROOT / rel).write_text(text, encoding="utf-8")
    digest = sha256(text.encode("utf-8")).hexdigest()
    pages = max(text.count("\f") + (0 if text.endswith("\f") else 1), 1) if "tesseract" in extractor else max(text.count("\f"), 1)
    letters = sum(ch.isalnum() for ch in text)
    cur.execute("INSERT IGNORE INTO Territorial_Context.ContractTexts (system, document_id, doc_type, extractor, text_path, "
                "pages, chars, text_sha256, has_text, extracted_at) VALUES ('SECOPI', %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                (document_id, doc_type, extractor, rel.as_posix(), pages, len(text), digest,
                 int(letters >= 40 * pages), datetime.now().replace(microsecond=0)))
    cur.execute("SELECT id FROM Territorial_Context.ContractTexts WHERE system = 'SECOPI' AND document_id = %s "
                "AND text_sha256 = %s", (document_id, digest))
    return cur.fetchone()[0]


def register_text(cur, constancia: str, document_id: str, doc_type: str, text: str, extractor: str) -> int:
    """Another text of a document already extracted (pages a vision model transcribed in place of a poor OCR),
    written beside the first and listed in ContractTexts; returns its id. The earlier text stays, and with it the
    offsets of every citation made into it."""
    text = unicodedata.normalize("NFC", text)
    digest = sha256(text.encode("utf-8")).hexdigest()
    rel = Path("SECOPI") / constancia / f"{document_id}.{digest[:12]}.txt"
    (TEXT_ROOT / rel).parent.mkdir(parents=True, exist_ok=True)
    (TEXT_ROOT / rel).write_text(text, encoding="utf-8")
    pages = max(text.count("\f") + (0 if text.endswith("\f") else 1), 1)
    letters = sum(ch.isalnum() for ch in text)
    cur.execute("INSERT IGNORE INTO Territorial_Context.ContractTexts (system, document_id, doc_type, extractor, text_path, "
                "pages, chars, text_sha256, has_text, extracted_at) VALUES ('SECOPI', %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                (document_id, doc_type, extractor[:60], rel.as_posix(), pages, len(text), digest,
                 int(letters >= 40 * pages), datetime.now().replace(microsecond=0)))
    cur.execute("SELECT id FROM Territorial_Context.ContractTexts WHERE system = 'SECOPI' AND document_id = %s "
                "AND text_sha256 = %s", (document_id, digest))
    return cur.fetchone()[0]


def text_of(cur, text_id: int) -> str:
    cur.execute("SELECT text_path FROM Territorial_Context.ContractTexts WHERE id = %s", (text_id,))
    return (TEXT_ROOT / cur.fetchone()[0]).read_text(encoding="utf-8")


def packet_path(key: str) -> Path:
    return TEXT_ROOT / "packets" / (re.sub(r"[^\w.\-]+", "_", key) + ".json")


def prepare(key: str, chosen_as: str = "bulk", types=DEFAULT_TYPES):
    """Registers the contract to be read, extracts its documents' texts and writes its packet."""
    if not key.startswith("SECOPI:"):
        raise SystemExit("SECOP II documents answer 403 to automated reads (panel.evidence); a SECOP II packet "
                         "will carry the record text once the record reader is written")
    constancia, _, only = key[len("SECOPI:"):].partition("/")
    m = manifest()
    docs = m[m["constancia"] == constancia]
    docs = docs[docs["document_id"] == only] if only else docs[docs["doc_type"].isin(types)]
    if docs.empty:
        raise SystemExit(f"{key}: no captured document of types {types}")
    db = connect()
    db.autocommit = False
    cur = db.cursor()
    cur.execute("SELECT id FROM Territorial_Context.SchoolServiceContracts WHERE system = 'SECOPI' AND url LIKE %s",
                (f"%numConstancia={constancia}",))
    school = [r[0] for r in cur.fetchall()]
    cur.execute("INSERT INTO Territorial_Context.ReadContracts (contract_key, system, constancia, school_contract_id, "
                "chosen_as, chosen_on) VALUES (%s, 'SECOPI', %s, %s, %s, %s) "
                "ON DUPLICATE KEY UPDATE chosen_as = VALUES(chosen_as)",
                (key, constancia, school[0] if len(school) == 1 else None, chosen_as, date.today()))
    texts = []
    for d in docs.itertuples(index=False):
        tid = extract(cur, constancia, d.document_id, d.doc_type)
        cur.execute("SELECT pages, has_text FROM Territorial_Context.ContractTexts WHERE id = %s", (tid,))
        pages, has_text = cur.fetchone()
        texts.append({"text_id": tid, "document_id": d.document_id, "doc_type": d.doc_type, "pages": pages,
                      "has_text": bool(has_text)})
    record = {}
    if len(school) == 1:
        cur.execute("SELECT entity_nit, contract_number, process_number, signed, value, service, contractor_document, "
                    "contractor_name, object FROM Territorial_Context.SchoolServiceContracts WHERE id = %s", (school[0],))
        names = [c[0] for c in cur.description]
        record = {k: (str(v) if v is not None else None) for k, v in zip(names, cur.fetchone())}
    db.commit()
    db.close()
    path = packet_path(key)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"contract_key": key, "record": record, "texts": texts}, ensure_ascii=False, indent=1),
                    encoding="utf-8")
    unread = [t["document_id"] for t in texts if not t["has_text"]]
    print(f"  {key}: {len(texts)} document(s), {sum(t['pages'] for t in texts)} pages"
          + (f"; no text layer (needs OCR): {', '.join(unread)}" if unread else ""))


def prompt(key: str) -> str:
    p = json.loads(packet_path(key).read_text(encoding="utf-8"))
    db = connect()
    cur = db.cursor()
    parts = [CODEBOOK.read_text(encoding="utf-8"), "\n# The contract\n",
             f"contract_key: {key}", "SECOP record (context, not to be cited):",
             json.dumps(p["record"], ensure_ascii=False, indent=1)]
    for t in p["texts"]:
        if not t["has_text"]:
            continue
        for n, page in enumerate(text_of(cur, t["text_id"]).split("\f"), 1):
            if page.strip():
                parts.append(f"\n=== document {t['document_id']} ({t['doc_type']}), page {n} ===\n{page.strip()}")
    db.close()
    return "\n".join(parts)


# ------------------------------------------------------------------ validation
def squeeze(text: str):
    """The text with every run of whitespace as one space, and for each kept character its position in the text."""
    out, where, space = [], [], True
    for i, ch in enumerate(text):
        if ch.isspace():
            if not space:
                out.append(" ")
                where.append(i)
            space = True
        else:
            out.append(ch)
            where.append(i)
            space = False
    return "".join(out), where


def locate(text: str, quote: str, page: int = None):
    """(start, end, page) of a literal quote in the text, preferring the reader's page; None when not literal."""
    flat, where = squeeze(text)
    q = " ".join(unicodedata.normalize("NFC", quote).split())
    hits, i = [], flat.find(q)
    while i >= 0:
        start, end = where[i], where[i + len(q) - 1] + 1
        hits.append((start, end, text.count("\f", 0, start) + 1))
        i = flat.find(q, i + 1)
    if not hits:
        return None
    return next((h for h in hits if h[2] == page), hits[0])


OCR_DIGITS = str.maketrans("OolI", "0011")


def ocr_figures(text: str) -> str:
    """The text with the letters OCR mistakes for digits (O, o, l, I) read as digits inside a run that holds a
    digit: '$1.25O.OOO' reads 1.250.000. Words without digits are left alone."""
    return re.sub(r"[\dOolI][\dOolI.,]*[\dOolI]", lambda m: m.group(0).translate(OCR_DIGITS)
                  if re.search(r"\d", m.group(0)) else m.group(0), text)


def numbers(quotes) -> list:
    """The figures written in the quotes, as digit strings without their thousands and decimal separators; a figure
    the OCR wrote with a letter for a digit counts too (ocr_figures)."""
    quotes = list(quotes) + [ocr_figures(q) for q in quotes]
    return [re.sub(r"[.,\s]", "", n) for q in quotes for n in re.findall(r"\d(?:[\d.,]|\s(?=\d{3}\b))*", q)]


def digits_of(doc) -> str:
    """A document as Parties keeps it: digits, a NIT without its check digit, written after a dash or glued on."""
    s = re.sub(r"-\s*\d\s*$", "", str(doc).strip())
    d = re.sub(r"\D", "", s).lstrip("0")
    if s == str(doc).strip() and len(d) == 10 and d[0] in "89" and check_digit(d[:9]) == int(d[9]):
        d = d[:9]
    return d


class Reader:
    """Checks and writes one finding and its parties and citations; raises ValueError on anything outside the codebook."""

    def __init__(self, cur, texts: dict):
        self.cur, self.texts = cur, texts          # document_id -> (text_id, text)
        cur.execute("SELECT code, id FROM Territorial_Context.ContractFindingKinds")
        self.kinds = dict(cur.fetchall())
        cur.execute("SELECT code, id FROM Territorial_Context.ContractRoles")
        self.roles = dict(cur.fetchall())

    def party(self, document: str):
        self.cur.execute("SELECT id FROM Territorial_Context.Parties WHERE document = %s", (document,))
        row = self.cur.fetchone()
        return row[0] if row else None

    def validate(self, f: dict) -> dict:
        if f.get("kind") not in self.kinds:
            raise ValueError(f"kind {f.get('kind')!r} outside the catalogue")
        if not str(f.get("statement") or "").strip():
            raise ValueError("no statement")
        cites = []
        for c in f.get("citations") or []:
            doc = str(c.get("document_id"))
            if doc not in self.texts:
                raise ValueError(f"document {doc} was not given to the reader")
            q = " ".join(str(c.get("quote") or "").split())
            if not MIN_QUOTE <= len(q) <= MAX_QUOTE:
                raise ValueError(f"quote of {len(q)} characters (between {MIN_QUOTE} and {MAX_QUOTE})")
            tid, text = self.texts[doc]
            hit = locate(text, q, c.get("page"))
            if hit is None:
                raise ValueError(f"not literal in document {doc}: {q[:60]!r}")
            cites.append({"text_id": tid, "start": hit[0], "end": hit[1], "page": hit[2],
                          "quote": text[hit[0]:hit[1]], "clause": (c.get("clause") or None)})
        if not cites:
            raise ValueError("no citation")
        quotes = [c["quote"] for c in cites]
        figures = numbers(quotes)
        amount, unit = f.get("amount"), f.get("unit")
        if amount is not None:
            if unit not in UNITS:
                raise ValueError(f"unit {unit!r} outside the catalogue")
            whole = str(int(abs(float(amount))))
            if not any(n.startswith(whole) for n in figures):
                raise ValueError(f"amount {amount} not written in its quotes")
        on_date = f.get("date")
        if on_date:
            on_date = date.fromisoformat(on_date)
            if str(on_date.year) not in " ".join(quotes):
                raise ValueError(f"year of {on_date} not in its quotes")
        flat = plain(" ".join(quotes))
        parties = []
        for p in f.get("parties") or []:
            if p.get("role") not in self.roles:
                raise ValueError(f"role {p.get('role')!r} outside the catalogue")
            name = " ".join(str(p.get("name") or "").split())
            if not name or plain(name) not in flat:
                raise ValueError(f"party {name!r} not named in its quotes")
            doc = digits_of(p["document"]) if p.get("document") else None
            if doc and not any(doc in n for n in figures):
                raise ValueError(f"document {p['document']} of {name!r} not in its quotes")
            parties.append({"role": self.roles[p["role"]], "name": name[:255], "document": doc or None})
        return {"kind": self.kinds[f["kind"]], "statement": f["statement"].strip(), "amount": amount,
                "unit": unit if amount is not None else None, "date": on_date, "parties": parties, "citations": cites}

    def write(self, reading_id: int, v: dict):
        self.cur.execute("INSERT INTO Territorial_Context.ContractFindings (reading_id, kind_id, statement, amount, unit, "
                         "on_date) VALUES (%s, %s, %s, %s, %s, %s)",
                         (reading_id, v["kind"], v["statement"], v["amount"], v["unit"], v["date"]))
        fid = self.cur.lastrowid
        for p in v["parties"]:
            self.cur.execute("INSERT IGNORE INTO Territorial_Context.ContractFindingParties VALUES (%s, %s, %s, %s, %s)",
                             (fid, p["role"], p["name"], p["document"], self.party(p["document"]) if p["document"] else None))
        for c in v["citations"]:
            self.cur.execute("INSERT IGNORE INTO Territorial_Context.ContractCitations (finding_id, text_id, page, start_char, "
                             "end_char, quote, clause) VALUES (%s, %s, %s, %s, %s, %s, %s)",
                             (fid, c["text_id"], c["page"], c["start"], c["end"], c["quote"], (c["clause"] or None) and c["clause"][:120]))


def given(cur, key: str) -> dict:
    p = json.loads(packet_path(key).read_text(encoding="utf-8"))
    return {t["document_id"]: (t["text_id"], text_of(cur, t["text_id"])) for t in p["texts"] if t["has_text"]}


def codebook_hash() -> str:
    return subprocess.run(["git", "hash-object", str(CODEBOOK)], capture_output=True, text=True, cwd=REPO).stdout.strip()[:12]


def check(files: list):
    db = connect()
    cur = db.cursor()
    for f in files:
        r = json.loads(Path(f).read_text(encoding="utf-8"))
        reader, bad = Reader(cur, given(cur, r["contract_key"])), []
        for n, finding in enumerate(r.get("findings", []), 1):
            try:
                reader.validate(finding)
            except (ValueError, KeyError, TypeError) as err:
                bad.append(f"    finding {n} ({finding.get('kind')}): {err}")
        print(f"  {Path(f).name}: {len(r.get('findings', []))} findings, {len(bad)} would be rejected")
        print("\n".join(bad))
    db.close()


def load(files: list, coder: int, model: str):
    done = set(pd.read_csv(LEDGER)["file"]) if LEDGER.is_file() else set()
    db = connect()
    db.autocommit = False
    cur = db.cursor()
    ledger, rejected = [], []
    for f in files:
        name = Path(f).name
        if name in done:
            print(f"  {name}: already loaded")
            continue
        r = json.loads(Path(f).read_text(encoding="utf-8"))
        key = r["contract_key"]
        cur.execute("SELECT id FROM Territorial_Context.ReadContracts WHERE contract_key = %s", (key,))
        row = cur.fetchone()
        if row is None:
            raise SystemExit(f"{key}: not prepared (python -m panel.contract_reading prepare {key})")
        texts = given(cur, key)
        cur.execute("INSERT INTO Territorial_Context.ContractReadings (contract_id, coder_id, model, codebook, importance, "
                    "importance_reason, input_file, loaded_at, findings, rejected) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 0, 0)",
                    (row[0], coder, r.get("model") or model, codebook_hash(), r.get("importance"),
                     (r.get("importance_reason") or "")[:500] or None, name, datetime.now().replace(microsecond=0)))
        rid = cur.lastrowid
        for tid, _ in texts.values():
            cur.execute("INSERT IGNORE INTO Territorial_Context.ContractReadingTexts VALUES (%s, %s)", (rid, tid))
        reader, n, bad = Reader(cur, texts), 0, 0
        for i, finding in enumerate(r.get("findings", []), 1):
            cur.execute("SAVEPOINT x")
            try:
                reader.write(rid, reader.validate(finding))
                cur.execute("RELEASE SAVEPOINT x")
                n += 1
            except (ValueError, KeyError, TypeError) as err:
                cur.execute("ROLLBACK TO SAVEPOINT x")
                bad += 1
                rejected.append({"file": name, "contract_key": key, "finding": i, "kind": finding.get("kind"),
                                 "reason": str(err)[:200]})
        cur.execute("UPDATE Territorial_Context.ContractReadings SET findings = %s, rejected = %s WHERE id = %s", (n, bad, rid))
        ledger.append({"file": name, "contract_key": key, "coder_id": coder, "findings": n, "rejected": bad})
        print(f"  {name}: {n} findings loaded, {bad} rejected")
    db.commit()
    db.close()
    if ledger:
        pd.DataFrame(ledger).to_csv(LEDGER, mode="a", header=not LEDGER.is_file(), index=False)
    if rejected:
        pd.DataFrame(rejected).to_csv(REJECTED, mode="a", header=not REJECTED.is_file(), index=False)


def agreement(key: str):
    """Two readers of one contract: a finding of one is matched when the other has a finding of the same kind citing an
    overlapping span of the same text. The share matched each way is the agreement the validation set measures."""
    db = connect()
    c = pd.read_sql("SELECT r.coder_id, f.id finding_id, k.code kind, x.text_id, x.start_char, x.end_char "
                    "FROM Territorial_Context.ContractReadings r JOIN Territorial_Context.ReadContracts rc ON rc.id = r.contract_id "
                    "JOIN Territorial_Context.ContractFindings f ON f.reading_id = r.id "
                    "JOIN Territorial_Context.ContractFindingKinds k ON k.id = f.kind_id "
                    "JOIN Territorial_Context.ContractCitations x ON x.finding_id = f.id WHERE rc.contract_key = %s", db, params=(key,))
    db.close()
    coders = sorted(c["coder_id"].unique())
    if len(coders) < 2:
        print(f"  {key}: read by {len(coders)} reader(s); agreement needs two")
        return
    for a in coders:
        for b in coders:
            if a == b:
                continue
            x = c[c.coder_id == a].merge(c[c.coder_id == b], on=["kind", "text_id"], suffixes=("", "_b"))
            hit = x[(x.start_char < x.end_char_b) & (x.start_char_b < x.end_char)]["finding_id"].nunique()
            total = c[c.coder_id == a]["finding_id"].nunique()
            print(f"  findings of reader {a} also found by reader {b}: {hit} of {total}")


if __name__ == "__main__":
    cmd, args = sys.argv[1], sys.argv[2:]
    opt = lambda flag, default=None: args[args.index(flag) + 1] if flag in args else default  # noqa: E731
    if cmd == "create":
        create()
    elif cmd == "prepare":
        prepare(args[0], opt("--as", "bulk"), tuple(opt("--types", ",".join(DEFAULT_TYPES)).split(",")))
    elif cmd == "prompt":
        print(prompt(args[0]))
    elif cmd == "check":
        check([a for a in args if a.endswith(".json")])
    elif cmd == "agreement":
        agreement(args[0])
    elif cmd == "load":
        if "--coder" not in args or "--model" not in args:
            raise SystemExit("load needs --coder <State_Action.Coders id> and --model <the model as run>")
        load([a for a in args if a.endswith(".json")], int(opt("--coder")), opt("--model"))
    else:
        raise SystemExit(__doc__)

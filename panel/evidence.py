"""
Copies of the contract documents themselves, kept as evidence (B1b, decision 58): published documents get modified
after a scandal breaks, so each copy is kept as it was when read.

Source: the SECOP I file listings on datos.gov.co (74ni-nmpe to 2016, 8kpz-m6cc 2020-2022, ps88-5e3v from 2023;
no listing covers files created in 2017-2019), which give each file's id, name, size, the process it belongs to
(numero_de_constancia) and its official download path. SECOP II files (community.secop.gov.co) answer 403 from
the platform's firewall to automated reads; they are recorded as not retrievable and are not worked around.

Order of capture: school-service contracts by value (Territorial_Context.SchoolServiceContracts), then the rest of
the priority list as it is built (interventoria, influence groups, case municipalities).

Each file goes to <EVIDENCE_ROOT>/secop/SECOPI/<constancia>/<file id>_<name>, with its SHA-256 and capture time in
Territorial_Context.ContractDocuments. Polite: one request a second, a plain user agent naming the project, and a
stop at the first sign of a block (403, a challenge page): such files are marked not_retrievable.

Downloaded files are untrusted data: they are stored, hashed and never executed; text is extracted in a separate
step. Run (resumable):  python -m panel.evidence [max_files] [--types C,ADIC]
Named processes only:   python -m panel.evidence processes <constancia> ... [--types C,ADIC] [--reason why]
"""
import hashlib
import re
import sys
import time
from datetime import datetime, timezone

import pandas as pd
import requests

from panel.load_db import connect, load
from panel.parties import raw_parts
from panel.paths import evidence_root

ROOT = evidence_root()
LISTINGS = ["74ni-nmpe", "8kpz-m6cc", "ps88-5e3v"]
MANIFEST = ROOT / "secop" / "SECOPI" / "manifest.csv"
HEADERS = {"User-Agent": "ColombiaEd-ViolenceImpact research archive (public procurement records)"}


def priority() -> pd.DataFrame:
    db = connect()
    s = pd.read_sql("SELECT url, value, service FROM Territorial_Context.SchoolServiceContracts WHERE system = 'SECOPI'", db)
    db.close()
    s["constancia"] = s["url"].astype(str).str.extract(r"numConstancia=([\d-]+)", expand=False)
    s = s.dropna(subset=["constancia"]).sort_values("value", ascending=False).drop_duplicates("constancia")
    s["reason"] = "school_service"
    return s[["constancia", "reason", "value"]]


def listing(constancias: set) -> pd.DataFrame:
    frames = []
    for ds in LISTINGS:
        try:
            parts = raw_parts(ds)
        except SystemExit:
            print(f"  {ds}: listing not complete yet; skipped this run")
            continue
        for f in parts:
            d = pd.read_parquet(f, columns=["identificador", "nombrearchivo", "extension", "tama_o", "numero_de_constancia",
                                            "ruta_descarga", "fecha_creacion"])
            frames.append(d[d["numero_de_constancia"].isin(constancias)])
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def safe(name: str) -> str:
    return re.sub(r"[^\w.\-]+", "_", str(name))[:120]


def capture(max_files: int, p: pd.DataFrame = None, types: tuple = None):
    """Captures the listed files of the priority processes (or of `p`: constancia, reason, value), only the file
    types given (SECOP I prefixes: C contract, DEPREV prior studies, ...) when `types` is set."""
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    # a file that failed for the network or the server (error, http_5xx) is tried again; captured and blocked ones are not
    if MANIFEST.is_file():
        m = pd.read_csv(MANIFEST, dtype=str)
        done = set(m.loc[m["status"].isin(["captured", "not_retrievable"]) | m["status"].str.startswith("http_4", na=False),
                         "document_id"])
    else:
        done = set()
    p = priority() if p is None else p
    files = listing(set(p["constancia"]))
    if types and not files.empty:
        files = files[files["nombrearchivo"].astype(str).str.extract(r"^([A-Z]+)_", expand=False).isin(types)]
    if files.empty:
        print("  no listing available yet")
        return
    files = files.merge(p, left_on="numero_de_constancia", right_on="constancia")
    files = files[~files["identificador"].astype(str).isin(done)].sort_values("value", ascending=False)
    print(f"  priority processes: {len(p):,}; files listed for them: {len(files) + len(done):,}; "
          f"already captured: {len(done):,}; this run: {min(len(files), max_files):,}")
    session = requests.Session()
    session.headers.update(HEADERS)
    write_header = not MANIFEST.is_file()
    blocked = 0
    with open(MANIFEST, "a", encoding="utf-8", newline="") as out:
        if write_header:
            out.write("document_id,constancia,reason,file_name,size_published,size_saved,sha256,captured_at,path,status\n")
        for n, r in enumerate(files.head(max_files).itertuples(index=False), 1):
            folder = ROOT / "secop" / "SECOPI" / r.constancia
            folder.mkdir(parents=True, exist_ok=True)
            path = folder / f"{r.identificador}_{safe(r.nombrearchivo)}"
            status, digest, size = "captured", "", 0
            try:
                resp = session.get(r.ruta_descarga, timeout=120)
                body = resp.content
                if resp.status_code in (401, 403, 429) or b"Azure WAF" in body[:2000] or b"captcha" in body[:2000].lower():
                    status = "not_retrievable"
                    blocked += 1
                elif resp.status_code != 200:
                    status = f"http_{resp.status_code}"
                else:
                    path.write_bytes(body)
                    digest, size = hashlib.sha256(body).hexdigest(), len(body)
                    blocked = 0
            except requests.RequestException:
                status = "error"
            out.write(",".join(str(x).replace(",", " ") for x in [
                r.identificador, r.constancia, r.reason, safe(r.nombrearchivo), r.tama_o, size, digest,
                datetime.now(timezone.utc).isoformat(timespec="seconds"), path if status == "captured" else "", status]) + "\n")
            out.flush()
            if blocked >= 5:
                print("  five blocked answers in a row or more: stopped (recorded as not retrievable)")
                break
            if n % 500 == 0:
                print(f"  {n:,} files", flush=True)
            time.sleep(1.0)


def load_manifest():
    m = pd.read_csv(MANIFEST, dtype=str)
    m["size_published"] = pd.to_numeric(m["size_published"], errors="coerce").astype("Int64")
    m["size_saved"] = pd.to_numeric(m["size_saved"], errors="coerce").astype("Int64")
    m["captured_at"] = pd.to_datetime(m["captured_at"], errors="coerce").dt.tz_localize(None)
    m["system"] = "SECOPI"
    m = m.drop_duplicates("document_id", keep="last")
    db = connect()
    cur = db.cursor()
    cur.execute("TRUNCATE TABLE Territorial_Context.ContractDocuments")
    load(cur, "Territorial_Context.ContractDocuments", m,
         ["system", "document_id", "constancia", "reason", "file_name", "size_published", "size_saved", "sha256",
          "captured_at", "path", "status"])
    db.commit()
    db.close()
    print(m["status"].value_counts().to_string())


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "processes":
        # python -m panel.evidence processes <constancia> ... [--types C,ADIC] [--reason contract_reading]
        args = sys.argv[2:]
        opt = lambda flag, default: args[args.index(flag) + 1] if flag in args else default  # noqa: E731
        named = [a for a in args if re.fullmatch(r"\d{2}-\d{1,2}-\d+", a)]
        capture(len(named) * 100, pd.DataFrame({"constancia": named, "reason": opt("--reason", "contract_reading"),
                                                "value": 0}), tuple(opt("--types", "C").split(",")))
    else:
        # python -m panel.evidence [max_files] [--types C,ADIC]: the priority list, only those file types if given
        args = sys.argv[1:]
        types = tuple(args[args.index("--types") + 1].split(",")) if "--types" in args else None
        n = [a for a in args if a.isdigit()]
        capture(int(n[0]) if n else 50000, types=types)
        load_manifest()

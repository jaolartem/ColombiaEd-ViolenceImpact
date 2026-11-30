"""
Complete, resumable download of every SECOP dataset on datos.gov.co, kept raw as compressed Parquet.

Why raw and complete: the summary in panel.secop keeps only aggregates and school rows; the questions on
oversight, influence groups and impunity need every row with every column (who ordered the spending,
who supervised, the bidders, the modifications). Raw files are the evidence the typed tables are
rebuilt from, so they are kept as the source served them, as text.

How it pages: keyset on the system field `:id` (`$where=:id > last`, `$order=:id`), never `$offset`,
which slows down and can skip or repeat rows on tables of millions. Every BLOCK pages become one Parquet
part, and a state file records the last `:id` and the parts written, so an interrupted run resumes
where it stopped.

What is never downloaded: bank names, account types and account numbers (`BANK_WORDS`), which identify
a person's money, not a public act, and an official's contact details (`CONTACT_WORDS`).

Where it goes: DATA_ROOT/secop_raw/<dataset>/part-NNNNN.parquet. DATA_ROOT is config.json -> data_root,
by default the researcher's Google Drive (I:), because the full set runs to tens of gigabytes; the
database itself stays on a local disk.

Validation: at the start the source's count(*) is recorded; at the end the rows saved must equal it
(rows added while downloading are allowed above it and reported). The result goes to manifest.json.

Use:
    python -m panel.secop_raw --list
    python -m panel.secop_raw jbjy-vk9h p6dx-8zbt
    python -m panel.secop_raw --all
    python -m panel.secop_raw jbjy-vk9h --pages 2       # timing test
"""
import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests

from panel.socrata import DOMAIN, app_token

DEFAULT_ROOT = r"I:\My Drive\ColombiaEd-ViolenceImpact"
PAGE = 50000
BLOCK = 4                        # pages per Parquet part (about 200,000 rows; wide rows weigh a lot in memory)
BANK_WORDS = ("banco", "cuenta")
# an official's contact details in the Annual Acquisition Plan identify a person, not a public act
CONTACT_WORDS = ("nombre_del_contacto", "telefono_del_contacto", "correo_del_contacto")

DATASETS = {
    "jbjy-vk9h": "SECOP II contracts",
    "p6dx-8zbt": "SECOP II processes",
    "f789-7hwg": "SECOP I processes",
    "rpmr-utcd": "SECOP Integrado",
    "rgxm-mmea": "Tienda Virtual del Estado",
    "4n4q-k399": "SECOP I fines and sanctions",
    "it5q-hg94": "SECOP II fines and sanctions",
    "u8cx-r425": "SECOP II contract modifications",
    "cb9c-h8sn": "SECOP II additions",
    "u99c-7mfm": "SECOP II suspensions",
    "u5b4-ae3s": "SECOP I award modifications",
    "36vw-pbq2": "SECOP I process modifications",
    "ceth-n4bn": "SECOP II supplier groups (consortia)",
    "hgi6-6wh3": "SECOP II bidders per process",
    "qmzu-gj57": "SECOP II registered suppliers",
    "wi7w-2nvm": "SECOP II offers per process 2025-2026",
    "b28v-edj8": "SECOP II offers per process",
    "ibyt-yi2f": "SECOP II invoices",
    "uymx-8p3j": "SECOP II contract execution",
    "wwhe-4sq8": "SECOP II locations",
    "usqp-5nsn": "Tienda Virtual del Estado (TVEC) orders",
    "3hdv-smhz": "Tienda Virtual del Estado (TVEC) items",
    "7fix-nd37": "SECOP I additions",
    "tauh-5jvn": "SECOP I bidders",
    # where each SECOP I document can be downloaded (evidence copies, B1b); no listing covers files created in
    # 2017-2019 (8b5z-um32, titled "hasta 2019", returns empty rows)
    "74ni-nmpe": "SECOP I file listing to 2016",
    "8kpz-m6cc": "SECOP I file listing 2020-2022",
    "ps88-5e3v": "SECOP I file listing 2023 onwards",
    # from the plan to the contract (decision 91): investment projects (BPIN), their years, sources and contracts
    "cf9k-55fw": "DNP investment projects, basic data",
    "uwns-mbwd": "DNP investment projects and their contracts",
    "v4ap-cvae": "DNP investment projects, financial execution by year and source",
    "iuc2-3r6h": "DNP investment projects, beneficiaries by place",
    "7mxf-bp6x": "DNP investment projects, physical and financial progress",
    "epzv-8ck4": "DNP investment projects, executing entity",
    "mzgh-shtp": "DNP royalty (SGR) projects",
    "9sue-ezhx": "SECOP II Annual Acquisition Plan, detail",
}


def data_root(config_file: str = "config.json") -> Path:
    """DATA_ROOT from the environment first (a local disk while the Drive is busy; the folders move to the
    Drive afterwards as they are, state files included), then config.json -> data_root."""
    import os
    if os.environ.get("DATA_ROOT"):
        return Path(os.environ["DATA_ROOT"])
    path = Path(config_file)
    if path.is_file():
        root = json.loads(path.read_text(encoding="utf-8")).get("data_root")
        if root:
            return Path(root)
    return Path(DEFAULT_ROOT)


def _get(url: str, params: dict, headers: dict, retries: int = 6):
    for attempt in range(retries):
        try:
            response = requests.get(url, params=params, headers=headers, timeout=600)
            if response.status_code == 200:
                return response.json()
        except (requests.exceptions.Timeout, requests.exceptions.ConnectionError,
                requests.exceptions.ChunkedEncodingError, ValueError):   # a page cut mid-transfer, or truncated JSON
            if attempt == retries - 1:
                raise
            time.sleep(15 * (attempt + 1))
            continue
        if response.status_code in (429, 500, 502, 503, 504) and attempt < retries - 1:
            time.sleep(15 * (attempt + 1))
            continue
        raise RuntimeError(f"HTTP {response.status_code}: {response.text[:300]}")


def columns(dataset: str) -> tuple:
    meta = _get(f"{DOMAIN}/api/views/{dataset}.json", {}, {})
    names = [c["fieldName"] for c in meta.get("columns", []) if not c["fieldName"].startswith(":")]
    kept = [c for c in names if not any(w in c for w in BANK_WORDS + CONTACT_WORDS)]
    return meta.get("name", dataset), kept, [c for c in names if c not in kept]


def _text(value):
    """Nested values (urls, points) are kept as their JSON text; everything else as served."""
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False)
    return value


def _write(rows: list, cols: list, path: Path):
    frame = pd.DataFrame.from_records([{k: _text(r.get(k)) for k in [":id"] + cols} for r in rows],
                                      columns=[":id"] + cols).astype("string")
    tmp = path.with_suffix(".tmp")
    frame.to_parquet(tmp, compression="zstd", index=False)
    tmp.replace(path)                            # a part either exists whole or not at all


def download(dataset: str, root: Path, token: str = None, max_pages: int = None, log=print) -> dict:
    folder = root / "secop_raw" / dataset
    folder.mkdir(parents=True, exist_ok=True)
    state_file = folder / "state.json"
    state = json.loads(state_file.read_text()) if state_file.is_file() else {}
    headers = {"X-App-Token": token} if token else {}
    url = f"{DOMAIN}/resource/{dataset}.json"

    name, cols, dropped = columns(dataset)
    if state.get("complete"):
        log(f"{dataset}: already complete ({state['rows']:,} rows)")
        return state
    if not state:
        source = int(_get(url, {"$select": "count(*) as n"}, headers)[0]["n"])
        state = {"dataset": dataset, "name": name, "source_rows": source, "started": _now(),
                 "last_id": None, "parts": 0, "rows": 0, "dropped_columns": dropped, "complete": False}
        log(f"{dataset} ({name}): {source:,} rows in the source; {len(cols)} columns kept, dropped {dropped}")

    select = ",".join([":id"] + cols)
    buffer, pages, t0 = [], 0, time.time()
    while True:
        params = {"$select": select, "$order": ":id", "$limit": PAGE}
        last = buffer[-1][":id"] if buffer else state["last_id"]
        if last:
            params["$where"] = f":id > '{last}'"
        page = _get(url, params, headers)
        buffer.extend(page)
        pages += 1
        finished = len(page) < PAGE
        if buffer and (finished or pages % BLOCK == 0 or (max_pages and pages >= max_pages)):
            state["parts"] += 1
            _write(buffer, cols, folder / f"part-{state['parts']:05d}.parquet")
            state["rows"] += len(buffer)
            state["last_id"] = buffer[-1][":id"]
            buffer = []
            _save(state_file, state)
            rate = state["rows"] / max(time.time() - t0, 1)
            log(f"  {dataset}: part {state['parts']}, {state['rows']:,} of {state['source_rows']:,} rows "
                f"({rate:,.0f} rows/s this run)")
        if finished:
            break
        if max_pages and pages >= max_pages:
            log(f"  {dataset}: stopped after {pages} pages (test)")
            return state

    state["complete"] = True
    state["finished"] = _now()
    state["difference"] = state["rows"] - state["source_rows"]
    _save(state_file, state)
    verdict = "matches" if state["difference"] == 0 else (
        "above the start count (rows added while downloading)" if state["difference"] > 0 else "SHORT of the source")
    log(f"{dataset}: complete, {state['rows']:,} rows saved, {verdict} ({state['difference']:+,})")
    _manifest(root, state)
    return state


def _save(state_file: Path, state: dict):
    """The resume point, written whole or not at all: a restart mid-write must not leave it broken."""
    tmp = state_file.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, indent=1))
    tmp.replace(state_file)


def _manifest(root: Path, state: dict):
    path = root / "secop_raw" / "manifest.json"
    manifest = json.loads(path.read_text()) if path.is_file() else {}
    manifest[state["dataset"]] = {k: state[k] for k in
                                  ("name", "source_rows", "rows", "difference", "parts", "started", "finished",
                                   "dropped_columns")}
    path.write_text(json.dumps(manifest, indent=1, ensure_ascii=False))


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("datasets", nargs="*")
    parser.add_argument("--all", action="store_true")
    parser.add_argument("--list", action="store_true")
    parser.add_argument("--pages", type=int, help="stop after this many pages (timing test)")
    args = parser.parse_args(argv)
    if args.list:
        for k, v in DATASETS.items():
            print(k, v)
        return
    root = data_root()
    token = app_token()
    chosen = list(DATASETS) if args.all else args.datasets
    failed = []
    for dataset in chosen:
        try:
            download(dataset, root, token, args.pages, log=lambda m: print(m, flush=True))
        except Exception as error:                # one dataset failing does not stop the others
            print(f"{dataset}: FAILED: {error}", flush=True)
            failed.append(dataset)
    if failed:
        print("failed:", " ".join(failed))
        sys.exit(1)


if __name__ == "__main__":
    main()

"""
The local model reads every contract we hold into the contract-reading tables (decision 102): the bulk reading of
decisions 70-72 and 96, while Claude reads the critical contracts and reviews a validation sample.

    python -m panel.contract_model serve [--model <name>]        start llama-server (Vulkan) and wait until it answers
    python -m panel.contract_model stop                          stop it
    python -m panel.contract_model queue                         the contracts we hold, by school-service value (queue.csv)
    python -m panel.contract_model prepare [--workers <n>]       extract the texts of the whole queue (OCR on the CPU), no model
    python -m panel.contract_model read <key> [...] [--model <name>] [--no-load]
                                                                 read some contracts (and load them, unless --no-load)
    python -m panel.contract_model run [--model <name>] [--limit <n>]
                                                                 the whole queue, resumable: what is loaded is skipped
    python -m panel.contract_model score <key> [...] [--model <name>]
                                                                 a model's readings against Claude's, without loading
    python -m panel.contract_model status                        contracts read, findings loaded, rejected share, speed
    python -m panel.contract_model fast-trial <key> [...]        the fast pass (4B, checked, up to the 35B) on contracts Claude read
    python -m panel.contract_model fast                          the whole queue with the fast pass, in blocks
    python -m panel.contract_model auto                          test the flow on the contracts Claude read, choose, read them all
    python -m panel.contract_model transcribe <key> [...] --model <name>   poor OCR pages transcribed by vision

The contracts we hold are the SECOP I processes with a captured contract document (file prefix C_) among the evidence
copies (panel.evidence, decision 58): each is prepared with panel.contract_reading.prepare (`--as bulk`, its contract
and addition documents; a contract already prepared keeps how it was chosen), in order of school-service value.

The model gets the codebook (research/contracts/codebook.md) as its instructions and the contract's pages, and must
answer with one JSON object constrained by a JSON schema built from the catalogues (kinds, roles, units, the documents
it was given); thinking is off. A contract longer than the context is read in parts, by pages, and the findings of the
parts merged (a finding repeated with the same kind and quotes kept once; the importance is the highest a part gave).
Each raw answer is kept under cache/contract_readings/<model>/, the merged reading next to it, and the reading is
checked and loaded by panel.contract_reading.load with the local model's coder id (State_Action.Coders, kind 'ai').
Each contract leaves a row in cache/contract_readings/progress.csv; a reading with a high rejected share (HIGH_REJECTION,
at least REJECT_FLAG of its findings) or none at all (EMPTY) is flagged there, in the log, and by `status`.
"""
import base64
import csv
import hashlib
import json
import os
import re
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

import pandas as pd

from panel import contract_clerk as ck
from panel import contract_pages as cp
from panel import contract_reading as cr
from panel.load_db import connect

REPO = Path(__file__).resolve().parent.parent
WORK = Path(os.environ.get("CONTRACT_READING_ROOT", REPO / "cache" / "contract_readings"))
LOG = WORK / "run.log"
PROGRESS = WORK / "progress.csv"
QUEUE = WORK / "queue.csv"
PIDFILE = WORK / "llama-server.pid"
PORT = int(os.environ.get("CONTRACT_MODEL_PORT", 8091))
URL = f"http://127.0.0.1:{PORT}"
CODER_NAME = "Local model (llama.cpp)"
REJECT_FLAG = 0.4
MAX_OUT = 12288                                       # tokens the model may write per part
THINK_BUDGET = 8192                                   # and may think first, when its spec says "think"
MODELS_DIR = Path("/datos/modelos")
MODELS = {   # name -> file and llama-server arguments for the RX 5600 XT (6 GB VRAM) and 32 GB of RAM
    "qwen3.5-4b": {"file": "ggml-org__Qwen3.5-4B-GGUF/Qwen3.5-4B-Q8_0.gguf", "ctx": 32768,
                   "args": ["-ngl", "99"]},
    # models only from established companies with a name and a reputation to lose (user, 2026-12-03): the makers
    # (Qwen, ggml-org) or a traceable one such as Unsloth (Unsloth AI, San Francisco, Y Combinator S24); never a
    # build of unknown origin, never converted here. Where the maker publishes the file, the maker's is used (27B).
    "qwen3.5-9b": {"file": "unsloth__Qwen3.5-9B-GGUF/Qwen3.5-9B-Q4_K_M.gguf", "ctx": 32768,
                   "args": ["-fitt", "384"]},          # llama.cpp fits the layers to the free VRAM, the rest on the CPU
    # the page images: the 9B reads documents nearly as well as the 35B (OCRBench 89.2 against 90.0, CC-OCR 79.3
    # against 81.9, Qwen's model cards) and writes several times faster on this machine
    "qwen3.5-9b-vision": {"file": "unsloth__Qwen3.5-9B-GGUF/Qwen3.5-9B-Q4_K_M.gguf", "ctx": 16384,
                          # the image encoder on the card: on the CPU it took 117 s a page (2026-12-02); the
                          # model leaves room for it (-fitt) and runs partly on the CPU instead
                          "mmproj": "unsloth__Qwen3.5-9B-GGUF/mmproj-F16.gguf", "mmproj_gpu": True,
                          "args": ["-fitt", "1536", "-t", "8"]},
    "qwen3.5-4b-vision": {"file": "ggml-org__Qwen3.5-4B-GGUF/Qwen3.5-4B-Q8_0.gguf", "ctx": 16384,
                          "mmproj": "ggml-org__Qwen3.5-4B-GGUF/mmproj-Qwen3.5-4B-BF16.gguf",
                          "args": ["-ngl", "99", "-t", "8"]},
    # the fast pass (user, 2026-12-03): the official 4B, whole on the card (reads 705 tokens/s, writes 47, against the
    # 35B's 184 and 24), reads every window first; the code checks its answers, and only the windows that need it go
    # up to the 35B (`escalate`), which also joins the contract and makes the targeted re-reads. One model on the card
    # at a time: the 4B over the whole queue, then the 35B over what was marked (fast_queue).
    "qwen3.5-4b-fast": {"file": "ggml-org__Qwen3.5-4B-GGUF/Qwen3.5-4B-Q8_0.gguf", "ctx": 32768,
                        "by_page": True, "light": True, "escalate": "qwen3.6-35b-a3b-light", "args": ["-ngl", "99"]},
    "qwen3.6-35b-a3b": {"file": "ggml-org__Qwen3.6-35B-A3B-GGUF/Qwen3.6-35B-A3B-Q4_K_M.gguf", "ctx": 32768,
                        # llama-bench on 2026-12-02: the experts of 34 of the 40 layers in RAM and 8 threads write 24 tokens/s
                        # and read 184; 32 in RAM overflows the card (reads 43), 16 threads fight for the cores (writes 8.5)
                        "args": ["-ngl", "99", "-ncmoe", os.environ.get("CONTRACT_MODEL_NCMOE", "34"), "-t", "8"]},
    # the same model thinking before it answers (at most THINK_BUDGET tokens a part): slower, for when quality comes
    # before time. One more layer of experts in RAM leaves the card room for the longer context.
    "qwen3.6-35b-a3b-think": {"file": "ggml-org__Qwen3.6-35B-A3B-GGUF/Qwen3.6-35B-A3B-Q4_K_M.gguf", "ctx": 49152,
                              "think": True, "args": ["-ngl", "99", "-ncmoe", "35", "-t", "8"]},
    # the flow (read_by_page): windows of two or three pages without thinking, rejected findings sent back once, the
    # union and the deep reads thinking; the vision projector on the CPU, to leave the card to the experts.
    "qwen3.6-35b-a3b-flow": {"file": "ggml-org__Qwen3.6-35B-A3B-GGUF/Qwen3.6-35B-A3B-Q4_K_M.gguf", "ctx": 49152,
                             "think": True, "by_page": True,
                             "mmproj": "ggml-org__Qwen3.6-35B-A3B-GGUF/mmproj-Qwen3.6-35B-A3B-BF16.gguf",
                             "args": ["-ngl", "99", "-ncmoe", "35", "-t", "8"]},
    # the light flow (2026-12-02): half the machine time went to thinking in the union and the deep reads, for about 4%
    # of the findings; here the union does not think and the pages re-read are those the code marked and the windows
    # left untaken (contract_audit.markers), each with a concrete question, and every answer is written compact
    "qwen3.6-35b-a3b-light": {"file": "ggml-org__Qwen3.6-35B-A3B-GGUF/Qwen3.6-35B-A3B-Q4_K_M.gguf", "ctx": 49152,
                              "think": True, "by_page": True, "light": True,
                              "mmproj": "ggml-org__Qwen3.6-35B-A3B-GGUF/mmproj-Qwen3.6-35B-A3B-BF16.gguf",
                              "args": ["-ngl", "99", "-ncmoe", "35", "-t", "8"]},
    "qwen3.6-35b-a3b-flow-think": {"file": "ggml-org__Qwen3.6-35B-A3B-GGUF/Qwen3.6-35B-A3B-Q4_K_M.gguf", "ctx": 49152,
                                   "think": True, "by_page": True, "think_windows": True,
                                   "mmproj": "ggml-org__Qwen3.6-35B-A3B-GGUF/mmproj-Qwen3.6-35B-A3B-BF16.gguf",
                                   "args": ["-ngl", "99", "-ncmoe", "35", "-t", "8"]},
    # the dense 27B does not fit the card: llama.cpp fits what it can and leaves the rest on the CPU
    "qwen3.6-27b-flow": {"file": "ggml-org__Qwen3.6-27B-GGUF/Qwen3.6-27B-Q4_K_M.gguf", "ctx": 49152,
                         "think": True, "by_page": True, "mmproj": "ggml-org__Qwen3.6-27B-GGUF/mmproj-Qwen3.6-27B-BF16.gguf",
                         "args": ["-fitt", "384", "-t", "8"]},
}
SERVER_EXTRA = os.environ.get("CONTRACT_SERVER_EXTRA", "").split()   # measured options (slots, speculation) for every model
SLOTS = int(os.environ.get("CONTRACT_SLOTS", "1"))
SELECTION = WORK / "selection.json"
# measured on 2026-12-02 (13-1-104922): the flow found 13 of Claude's 18 findings at 265 s a page, blocks thinking 7 at
# 166 s, blocks without thinking 4 at 71 s. Thinking in every window is left out: its failures were mechanical, now
# done by code. The flow goes first, as its readings of the validation contracts serve the full run.
FLOW_CANDIDATES = ["qwen3.6-35b-a3b-flow", "qwen3.6-35b-a3b", "qwen3.6-27b-flow"]
MIN_VALIDATION = 4            # contracts Claude read whole (coder 2): the choice is made with those there are (2026-12-02)
GO = WORK / "go"  # present: auto goes on to the whole queue
SLOW_ON = 1                   # the 27B, about seven times slower, is tried on the shortest only
DEFAULT_MODEL = os.environ.get("CONTRACT_MODEL", "qwen3.5-9b")
VISION_MODEL = os.environ.get("CONTRACT_VISION_MODEL", "qwen3.5-9b-vision")
VISION_TOP = "qwen3.6-27b-flow"   # the last local rung for a page the others could not read; above it, Claude
HAND_READ = ["SECOPI:24-12-14228505", "SECOPI:13-1-104922", "SECOPI:13-1-89011", "SECOPI:12-4-906707"]


def log(msg: str):
    line = f"{datetime.now():%Y-%m-%d %H:%M:%S} {msg}"
    print(line, flush=True)
    WORK.mkdir(parents=True, exist_ok=True)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(line + "\n")


# ------------------------------------------------------------------ the server
def http(path: str, body=None, timeout=3600):
    req = urllib.request.Request(URL + path, data=None if body is None else json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def serving() -> str:
    """The model file the server on PORT holds, or '' when nothing answers."""
    try:
        if http("/health", timeout=3).get("status") != "ok":
            return ""
        return http("/props", timeout=3).get("model_path", "?")
    except (urllib.error.URLError, OSError, ValueError):
        return ""


def serve(model: str = DEFAULT_MODEL, ctx: int = None):
    spec = MODELS[model]
    path = str(MODELS_DIR / spec["file"])
    held = serving()
    named = WORK / "llama-server.model"                # the same file can be served thinking or not
    if held == path and named.is_file() and named.read_text().strip() == model:
        return
    if held:
        stop()
    WORK.mkdir(parents=True, exist_ok=True)
    thinking = (["--reasoning", "on", "--reasoning-format", "deepseek", "--reasoning-budget", str(THINK_BUDGET)]
                if spec.get("think") else ["--reasoning", "off"])
    cmd = ["llama-server", "-m", path, "--host", "127.0.0.1", "--port", str(PORT), "-c", str((ctx or spec["ctx"]) * SLOTS),
           "-np", str(SLOTS), "-fa", "on", "-ctk", "q8_0", "-ctv", "q8_0", *thinking, "--jinja",
           "--no-webui", *spec["args"], *SERVER_EXTRA]
    if spec.get("mmproj"):
        cmd += ["--mmproj", str(MODELS_DIR / spec["mmproj"])] + ([] if spec.get("mmproj_gpu") else ["--no-mmproj-offload"])
    named.write_text(model)
    out = (WORK / "llama-server.log").open("a")
    out.write(f"\n# {datetime.now():%F %T} {' '.join(cmd)}\n")
    out.flush()
    proc = subprocess.Popen(cmd, stdout=out, stderr=subprocess.STDOUT, start_new_session=True)
    PIDFILE.write_text(str(proc.pid))
    for _ in range(600):
        if proc.poll() is not None:
            raise SystemExit(f"llama-server ended with {proc.returncode}; see {WORK / 'llama-server.log'}")
        if serving() == path:
            log(f"llama-server up with {model} (pid {proc.pid}, context {ctx or spec['ctx']})")
            return
        time.sleep(1)
    raise SystemExit("llama-server did not answer in ten minutes")


def stop():
    if PIDFILE.is_file():
        pid = int(PIDFILE.read_text())
        try:
            os.killpg(pid, signal.SIGTERM)
            for _ in range(30):
                os.kill(pid, 0)
                time.sleep(1)
        except ProcessLookupError:
            pass
        PIDFILE.unlink(missing_ok=True)                # another stop may have removed it meanwhile
        log(f"llama-server stopped (pid {pid})")


def tokens(text: str) -> int:
    return len(http("/tokenize", {"content": text})["tokens"])


# ------------------------------------------------------------------ the queue
def queue() -> pd.DataFrame:
    """Every SECOP I process with a captured contract document, with its documents' pages and its school-service
    value (the largest of the contracts listed under it), largest first; written to queue.csv."""
    m = cr.manifest()
    held = set(m.loc[m["doc_type"] == "C", "constancia"])
    docs = m[m["doc_type"].isin(cr.DEFAULT_TYPES) & m["constancia"].isin(held)]
    pages = {}
    for d in docs.itertuples(index=False):
        files = [f for r in cr.evidence_roots() for f in (r / "secop" / "SECOPI" / d.constancia).glob(f"{d.document_id}_*")]
        n = 1
        if files and files[0].suffix.lower() == ".pdf":
            info = subprocess.run(["pdfinfo", str(files[0])], capture_output=True, text=True).stdout
            hit = re.search(r"Pages:\s+(\d+)", info)
            n = int(hit.group(1)) if hit else 1
        pages[d.constancia] = pages.get(d.constancia, 0) + n
    db = connect()
    v = pd.read_sql("SELECT url, value FROM Territorial_Context.SchoolServiceContracts WHERE system = 'SECOPI' "
                    "AND url LIKE '%%numConstancia=%%'", db)
    db.close()
    v["constancia"] = v["url"].str.extract(r"numConstancia=([\w-]+)", expand=False)
    value = v.groupby("constancia")["value"].max()
    q = pd.DataFrame({"constancia": sorted(held)})
    q["contract_key"] = "SECOPI:" + q["constancia"]
    q["documents"] = q["constancia"].map(docs.groupby("constancia").size())
    q["pages"] = q["constancia"].map(pages)
    q["value"] = q["constancia"].map(value)
    q = q.sort_values(["value", "pages"], ascending=[False, True], na_position="last").reset_index(drop=True)
    WORK.mkdir(parents=True, exist_ok=True)
    q.to_csv(QUEUE, index=False)
    return q


def ready(key: str) -> str:
    """Prepares a contract for reading unless it already is; '' when ready, else why it cannot be read."""
    if cr.packet_path(key).is_file():
        return ""
    try:
        cr.prepare(key, "bulk")
    except BaseException as err:                       # prepare says what it cannot read with SystemExit
        try:
            cr.prepare(key, "bulk", ("C",))           # an addition that cannot be read does not hold the contract back
            log(f"{key}: additions left out ({err})")
        except BaseException as err2:
            return f"{type(err2).__name__}: {err2}"[:300]
    return ""


def prepare_all(workers: int = 3):
    os.environ.setdefault("OMP_THREAD_LIMIT", "3")
    q = pd.read_csv(QUEUE) if QUEUE.is_file() else queue()
    keys = [k for k in q["contract_key"] if not cr.packet_path(k).is_file()]
    log(f"prepare: {len(keys)} contracts to extract")
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for k, why in zip(keys, pool.map(ready, keys)):
            log(f"{k}: {'prepared' if not why else 'cannot be prepared - ' + why}")


# ------------------------------------------------------------------ one contract
def catalogues():
    db = connect()
    cur = db.cursor()
    cur.execute("SELECT code FROM Territorial_Context.ContractFindingKinds")
    kinds = sorted(r[0] for r in cur.fetchall())
    cur.execute("SELECT code FROM Territorial_Context.ContractRoles")
    roles = sorted(r[0] for r in cur.fetchall())
    db.close()
    return kinds, roles


def schema(kinds, roles, documents) -> dict:
    """The shape of an answer; the quote comes first in each finding, so the statement is written from it."""
    s = {"type": "string"}
    nullable = lambda t: {"anyOf": [t, {"type": "null"}]}  # noqa: E731
    citation = {"type": "object", "properties": {
        "document_id": {"enum": documents}, "page": {"type": "integer"},
        "quote": {"type": "string", "minLength": cr.MIN_QUOTE, "maxLength": 400},
        "clause": nullable(s)}, "required": ["document_id", "page", "quote", "clause"]}
    party = {"type": "object", "properties": {"role": {"enum": roles}, "name": s, "document": nullable(s)},
             "required": ["role", "name", "document"]}
    finding = {"type": "object", "properties": {
        "kind": {"enum": kinds},
        "citations": {"type": "array", "items": citation, "minItems": 1, "maxItems": 3},
        "statement": s,
        "parties": {"type": "array", "items": party, "maxItems": 6},
        "amount": nullable({"type": "number"}), "unit": {"enum": sorted(cr.UNITS) + [None]},
        "date": nullable({"type": "string", "pattern": r"^[12][0-9]{3}-[01][0-9]-[0-3][0-9]$"})},
        "required": ["kind", "citations", "statement", "parties", "amount", "unit", "date"]}
    return {"type": "object", "properties": {
        "findings": {"type": "array", "items": finding, "maxItems": 60},
        "importance": {"enum": [0, 1, 2, 3]}, "importance_reason": s},
        "required": ["findings", "importance", "importance_reason"]}


def pages_of(key: str):
    """[(document_id, doc_type, page, text)] of the texts the contract's packet gives a reader."""
    p = json.loads(cr.packet_path(key).read_text(encoding="utf-8"))
    db = connect()
    cur = db.cursor()
    out = []
    for t in p["texts"]:
        if t["has_text"]:
            for n, page in enumerate(cr.text_of(cur, t["text_id"]).split("\f"), 1):
                if page.strip():
                    out.append((str(t["document_id"]), t["doc_type"], n, page.strip()))
    db.close()
    return p, out


def parts(key: str, ctx: int, think: bool = False):
    """The contract's pages packed in order into parts that fit the context with the codebook and room to answer."""
    p, pages = pages_of(key)
    head = header(key, p["record"], 9, 9)
    budget = ctx - MAX_OUT - (THINK_BUDGET if think else 0) - tokens(cr.CODEBOOK.read_text(encoding="utf-8")) - tokens(head + REMINDER) - 300
    chunks, cur, used = [], [], 0
    for doc, typ, n, text in pages:
        block = f"=== document {doc} ({typ}), page {n} ===\n{text}"
        size = tokens(block) + 4
        if size > budget:                              # a page longer than the context: its own part, cut
            block = block[: int(len(block) * budget / size * 0.95)]
            size = budget
        if cur and used + size > budget:
            chunks.append(cur)
            cur, used = [], 0
        cur.append((doc, n, block))
        used += size
    if cur:
        chunks.append(cur)
    return p, chunks


REMINDER = """
# Before you answer
- Copy every quote character for character from the pages above, with their misspellings, OCR errors, odd capitals
  and missing accents: never correct, translate or tidy a quote.
- Put in `parties` only those whose name is written in that finding's own quotes.
- `amount` only when its digits are written in a quote; a figure only in words leaves `amount` null.
"""


def ground(findings: list) -> int:
    """Drops from each finding the parties its own quotes do not name, and the documents they do not give (the rest of
    the finding stands on its quotes); returns how many were dropped. A party finding left with no party is kept
    whole, so the loader rejects it and the rejection shows."""
    dropped = 0
    for f in findings:
        quotes = [" ".join(str(c.get("quote") or "").split()) for c in f.get("citations") or []]
        flat, figures = cr.plain(" ".join(quotes)), cr.numbers(quotes)
        keep = []
        for p in f.get("parties") or []:
            name = " ".join(str(p.get("name") or "").split())
            if not name or cr.plain(name) not in flat:
                dropped += 1
                continue
            if p.get("document") and not any(cr.digits_of(p["document"]) in n for n in figures):
                p = {**p, "document": None}
                dropped += 1
            keep.append(p)
        if keep or f.get("kind") != "party":
            f["parties"] = keep
    return dropped


def header(key: str, record: dict, part: int, total: int) -> str:
    h = [f"# The contract\n\ncontract_key: {key}", "SECOP record (context, not to be cited):",
         json.dumps(record, ensure_ascii=False, indent=1)]
    if total > 1:
        h.append(f"\nThe documents are long and come in {total} parts; this is part {part}. Code the findings these "
                 "pages show (the parties again if they appear here), and the importance for what they show.")
    return "\n".join(h)


def looping(text: str) -> bool:
    """A model writing the same thing over: two or fewer distinct lines among the last twenty, or the text ending in
    400 characters that repeat one unit of 2 to 100."""
    lines = [x.strip() for x in text.splitlines() if x.strip()]
    if len(lines) >= 20 and len(set(lines[-20:])) <= 2:
        return True
    tail = text.rstrip()[-400:]
    return len(tail) == 400 and any(tail == (tail[-p:] * (400 // p + 1))[-400:] for p in range(2, 101))


def streamed(body: dict, guard) -> tuple:
    """The answer read as it is written; when guard says the model is looping the connection is closed, which stops
    the server's slot, and the finish reason is 'loop'."""
    req = urllib.request.Request(URL + "/v1/chat/completions", data=json.dumps(dict(body, stream=True)).encode(),
                                 headers={"Content-Type": "application/json"})
    text, finish, timings, n = "", None, {}, 0
    with urllib.request.urlopen(req, timeout=3600) as r:
        for raw in r:
            line = raw.decode("utf-8", "replace").strip()
            if not line.startswith("data:") or line[5:].strip() == "[DONE]":
                continue
            ev = json.loads(line[5:])
            timings = ev.get("timings") or timings
            ch = (ev.get("choices") or [{}])[0]
            text += (ch.get("delta") or {}).get("content") or ""
            finish = ch.get("finish_reason") or finish
            n += 1
            if n % 20 == 0 and guard(text):
                return text, "loop", timings
    return text, finish, timings


def ask(system: str, user: str, sch: dict = None, think: bool = False, images=(), temperature=None,
        max_tokens=None, guard=None) -> dict:
    # Qwen's settings: thinking 0.6 / 0.95, answering straight 0.7 / 0.8; kept lower here, as the answer is coding
    content = user if not images else [{"type": "text", "text": user}] + [
        {"type": "image_url", "image_url": {"url": "data:image/png;base64," + base64.b64encode(Path(i).read_bytes()).decode()}}
        for i in images]
    body = {"messages": [{"role": "system", "content": system}, {"role": "user", "content": content}],
            "chat_template_kwargs": {"enable_thinking": think},
            "temperature": temperature if temperature is not None else (0.6 if think else 0.2),
            "top_p": 0.95 if think else 0.8, "top_k": 20,
            "max_tokens": max_tokens or MAX_OUT + (THINK_BUDGET if think else 0), "cache_prompt": True}
    if sch:
        body["response_format"] = {"type": "json_schema", "json_schema": {"name": "reading", "schema": sch}}
    t0 = time.time()
    if guard:
        text, finish, t = streamed(body, guard)
        msg = {"content": text}
    else:
        r = http("/v1/chat/completions", body)
        t = r.get("timings", {})
        msg, finish = r["choices"][0]["message"], r["choices"][0].get("finish_reason")
    return {"content": msg["content"], "reasoning": msg.get("reasoning_content") or "",
            "finish_reason": finish,
            "seconds": round(time.time() - t0, 1), "prompt_tokens": t.get("prompt_n"), "out_tokens": t.get("predicted_n"),
            "prompt_tps": round(t.get("prompt_per_second") or 0, 1), "out_tps": round(t.get("predicted_per_second") or 0, 2)}


def salvage(content: str) -> dict:
    """The answer as JSON; when it was cut short (out of tokens), the findings that were complete."""
    try:
        return json.loads(content)
    except ValueError:
        pass
    i = content.find("[", content.find('"findings"'))
    dec, found = json.JSONDecoder(), []
    while i >= 0:
        i += 1
        while i < len(content) and content[i] in " \n\r\t,":
            i += 1
        try:
            obj, i = dec.raw_decode(content, i)
            found.append(obj)
        except ValueError:
            break
    return {"findings": found, "importance": None, "importance_reason": None, "truncated": True}


def slug(key: str) -> str:
    return re.sub(r"[^\w.\-]+", "_", key)


def read(key: str, model: str) -> Path:
    """Reads one prepared contract with the model on the server, part by part, and writes the merged reading."""
    if MODELS[model].get("by_page"):
        return read_by_page(key, model)
    ctx = int(http("/props")["default_generation_settings"]["n_ctx"])
    record, chunks = parts(key, ctx, bool(MODELS[model].get("think")))
    folder = WORK / model
    folder.mkdir(parents=True, exist_ok=True)
    kinds, roles = catalogues()
    system = cr.CODEBOOK.read_text(encoding="utf-8")
    findings, importance, reason, stats = [], [], {}, []
    for i, chunk in enumerate(chunks, 1):
        raw = folder / f"{slug(key)}.part{i}of{len(chunks)}.raw.json"
        if raw.is_file():
            got = json.loads(raw.read_text(encoding="utf-8"))
        else:
            user = (header(key, record["record"], i, len(chunks)) + "\n" + "\n\n".join(b for _, _, b in chunk)
                    + "\n" + REMINDER)
            got = ask(system, user, schema(kinds, roles, sorted({d for d, _, _ in chunk})),
                      think=bool(MODELS[model].get("think")))
            got.update(contract_key=key, model=model, part=i, parts=len(chunks),
                       pages=[f"{d}:{n}" for d, n, _ in chunk], at=f"{datetime.now():%F %T}")
            raw.write_text(json.dumps(got, ensure_ascii=False, indent=1), encoding="utf-8")
        ans = salvage(got["content"])
        if ans.get("truncated") or got.get("finish_reason") == "length":
            log(f"{key}: part {i} cut short at {got.get('out_tokens')} tokens; {len(ans['findings'])} whole findings kept")
        findings += ans.get("findings") or []
        if ans.get("importance") is not None:
            importance.append(ans["importance"])
            reason[ans["importance"]] = reason.get(ans["importance"]) or ans.get("importance_reason")
        stats.append(got)
    seen, merged = set(), []
    for f in findings:
        sig = (f.get("kind"), tuple(" ".join(str(c.get("quote", "")).split()) for c in f.get("citations") or []))
        if sig not in seen:
            seen.add(sig)
            merged.append(f)
    dropped = ground(merged)
    top = max(importance) if importance else None
    out = folder / f"{slug(key)}.{model}.json"
    out.write_text(json.dumps({"contract_key": key, "model": f"{model} ({MODELS[model]['file'].split('/')[-1]})",
                               "importance": top, "importance_reason": reason.get(top), "parts": len(chunks),
                               "parties_dropped": dropped,
                               "findings": merged}, ensure_ascii=False, indent=1), encoding="utf-8")
    secs = sum(s["seconds"] for s in stats)
    log(f"{key}: {len(chunks)} part(s), {sum(len(c) for c in chunks)} pages, {len(merged)} findings ({dropped} parties or documents not in their quotes dropped), "
        f"{sum(s['prompt_tokens'] or 0 for s in stats)} tokens in, {sum(s['out_tokens'] or 0 for s in stats)} out, {secs:.0f} s")
    return out


# ------------------------------------------------------------------ the flow: windows, repair, union, deep reads
FLOW_NOTE = """
# Reading in windows

You receive a window of one to three consecutive pages of one document, not the whole contract. Code only what
these pages show, quoting only from them. Besides the findings, return for **each page** of the window:
- `page_type`: clause, annex, policy, table, form, id_copy, beneficiary_list, blank, illegible or other;
- `summary`: what the page says in one to three English sentences (clauses, who, what, how much);
- `importance` 0 to 3 for what the page shows, by the rule for the whole contract;
- `flag`: what on the page deserves a closer look and why, or null; `deep_read`: true when understanding it needs
  reading this page together with others (a clause that goes on, a table across pages, an annex it refers to).
A beneficiary list is never coded: no findings from it, only its page row. Set `difficult` when the text is too
garbled or ambiguous to code with confidence.

**Never copy text.** Every line of the pages carries an id in brackets, `[2-14]`. A citation is `from` and `to`:
the ids of the first and last line of the smallest passage that does the work (one to three lines, on one page).
The program copies the quote from those lines, character for character, so the rule on literal quotes is kept by
the program, not by you. Figures, dates and names you code must be written in the lines you cite; where the OCR
garbled a figure (an O for a 0), give the figure as you read it in `amount` and say so in the statement.
The program also does the clerk's work, so do not: it names the clause of each citation, codes every norm the
pages invoke (no `legal_basis` findings from you), and checks amounts in words against their digits and the value
against SECOP. Under "Figures found" you get the figures the program read in the lines, with their line: a guide
to what is there, not a list to copy (the OCR may misread one; trust the page).
"""

REPAIR_NOTE = """
# Repairing rejected findings

The findings below were rejected by the checker, each with the reason. Return them corrected against the pages,
citing by line ids (`from`, `to`) as before: cite the lines where the figure, date or name is written, or leave it
out of the finding. Leave out a finding that cannot be supported.
"""

UNION_NOTE = """
# Joining a contract read in windows

You do not see the documents: you receive the table of the pages read (summary, importance, flags) and the findings
coded from them, each with its id. Return:
- `logic`: the essential logic of the contract in a short English paragraph: who contracts whom for what, how the
  money moves, who supervises, what is unusual;
- `importance` 0 to 3 and `importance_reason` for the whole contract, by the codebook's rule;
- `same_fact`: groups of ids that state the very same fact on different pages (the value repeated in two
  documents); only true repetitions;
- `contradictions`: facts that differ between pages or documents (a value, a term, a party), each with the ids of
  the two or three findings that show it, described without imputing intent;
- `deep_reads`: up to five sets of pages to read together in full, each with its reason and the question to answer,
  only where reading them together can show what the pages apart do not.
"""

FLOW_LINES = """
Cite by line ids (`from`, `to`), never by copying text: the program copies the quote from the lines.
"""

COMPACT_NOTE = """
Write the JSON compact, on one line: no indentation, no line breaks, no spaces between tokens.
"""

# what each topic the code marks asks of the page it was marked on (the light flow's targeted re-reads)
ASK = {"control": "Who supervises, oversees or audits the execution of the contract (supervisor, interventor, citizen "
                  "oversight), and with what powers?",
       "sanction": "What fines, penal clause or caducity does the contract set: rate, base and who imposes them?",
       "delegation": "Under what delegation does the signatory act: which act, its number and date?",
       "guarantee": "Which guarantees or insurance are required, with what share and term?",
       "subcontracting": "May the contract be ceded or subcontracted, and on what condition?",
       "modification": "What may change in the contract (additions, extensions, suspensions), how, and with whose approval?",
       "advance": "Is there an advance or an advance payment: what share and on what conditions?",
       "liquidation": "How and when is the contract liquidated?",
       "drafting": "Who drafted, reviewed or approved the contract (the lines 'Proyectó', 'Elaboró', 'Revisó', "
                   "'Aprobó'), and in what office?",
       "funding": "Where does the money come from: budget certificate, budget line, investment project, SGP, royalties?"}

DEEP_NOTE = """
# A deep read

You receive pages of the contract chosen to be read together, with the reason and the question. Answer the question
in `answer` (English, two to four sentences) and code the findings these pages show together that a page alone
would not, quoting only from them.
"""

TRANSCRIBE = ("Transcribe this scanned page of a Colombian public contract exactly as written, in Spanish: every "
              "word, figure and sign in reading order, tables as rows with cells separated by ' | '. Do not correct, "
              "translate, summarise or add anything; write [ilegible] where a word cannot be read.")
PAGE_TYPES = ["clause", "annex", "policy", "table", "form", "id_copy", "beneficiary_list", "blank", "illegible", "other"]


def numbered(pages: list) -> tuple:
    """The pages (document_id, doc_type, page, text) with every non-empty line numbered `[i-j]` (page i of the
    window, line j), and the map of ids to (document_id, page, line)."""
    out, ids = [], {}
    for i, (d, t, n, x) in enumerate(pages, 1):
        out.append(f"=== document {d} ({t}), page {n} ===")
        j = 0
        for line in x.split("\n"):
            line = " ".join(line.split())
            if line:
                j += 1
                ids[f"{i}-{j}"] = (str(d), int(n), line)
                out.append(f"[{i}-{j}] {line}")
    return "\n".join(out), ids


def by_lines(sch: dict, ids: dict) -> dict:
    """A schema whose citations are line ids instead of quotes."""
    sch = json.loads(json.dumps(sch))
    items = sch["properties"]["findings"]["items"]
    items["properties"]["citations"]["items"] = {"type": "object", "properties": {
        "from": {"enum": list(ids) or ["none"]}, "to": {"enum": list(ids) or ["none"]}},
        "required": ["from", "to"]}                     # the clause is the program's (contract_clerk.clauses)
    # the norms a contract invokes are coded by the program (contract_clerk.norms), not by the model
    items["properties"]["kind"]["enum"] = [k for k in items["properties"]["kind"]["enum"] if k != "legal_basis"]
    # the citations come first, so the statement is written from the lines cited
    order = ["kind", "citations"] + [k for k in items["properties"] if k not in ("kind", "citations")]
    items["properties"] = {k: items["properties"][k] for k in order}
    return sch


def quotes_from(findings: list, ids: dict, heads: dict = None) -> list:
    """The findings with each citation's line ids turned into the literal quote of those lines; a citation whose ids
    are not lines of these pages is dropped, one running across pages is cut at its first page."""
    out = []
    for f in findings:
        if not isinstance(f, dict):                  # a small model may write a finding as bare text: not a finding
            continue
        cites = []
        for c in f.get("citations") or []:
            if not isinstance(c, dict):
                continue
            a, b = c.get("from"), c.get("to")
            if a not in ids:
                continue
            pa, ja = a.split("-")
            jb = int(b.split("-")[1]) if b in ids and b.split("-")[0] == pa else int(ja)
            lines = [ids[f"{pa}-{j}"][2] for j in range(int(ja), max(jb, int(ja)) + 1)]
            j = max(jb, int(ja))
            while len(" ".join(lines)) < cr.MIN_QUOTE and f"{pa}-{j + 1}" in ids:   # too short to be found once
                j += 1
                lines.append(ids[f"{pa}-{j}"][2])
            q = " ".join(lines)
            if len(q) > cr.MAX_QUOTE:
                q = q[:cr.MAX_QUOTE].rsplit(" ", 1)[0]
            cites.append({"document_id": ids[a][0], "page": ids[a][1], "quote": q,
                          "clause": c.get("clause") or (heads or {}).get(a)})
        if cites:
            out.append({**f, "citations": cites})
    return out


def window_schema(kinds, roles, refs: list) -> dict:
    base = schema(kinds, roles, sorted({r.split(":")[0] for r in refs}))
    page = {"type": "object", "properties": {
        "ref": {"enum": refs}, "page_type": {"enum": PAGE_TYPES}, "summary": {"type": "string"},
        "importance": {"enum": [0, 1, 2, 3]}, "flag": {"anyOf": [{"type": "string"}, {"type": "null"}]},
        "deep_read": {"type": "boolean"}}, "required": ["ref", "page_type", "summary", "importance", "flag", "deep_read"]}
    base["properties"]["findings"]["maxItems"] = 40
    return {"type": "object", "properties": {"findings": base["properties"]["findings"],
                                             "pages": {"type": "array", "items": page, "minItems": len(refs), "maxItems": len(refs)},
                                             "difficult": {"type": "boolean"}},
            "required": ["findings", "pages", "difficult"]}


def union_schema(n_findings: int, refs: list) -> dict:
    ids = {"type": "integer", "minimum": 0, "maximum": max(n_findings - 1, 0)}
    return {"type": "object", "properties": {
        "logic": {"type": "string"}, "importance": {"enum": [0, 1, 2, 3]}, "importance_reason": {"type": "string"},
        "same_fact": {"type": "array", "items": {"type": "array", "items": ids, "minItems": 2}, "maxItems": 60},
        "contradictions": {"type": "array", "maxItems": 10, "items": {"type": "object", "properties": {
            "statement": {"type": "string"}, "ids": {"type": "array", "items": ids, "minItems": 2, "maxItems": 3}},
            "required": ["statement", "ids"]}},
        "deep_reads": {"type": "array", "maxItems": 5, "items": {"type": "object", "properties": {
            "pages": {"type": "array", "items": {"enum": refs}, "minItems": 1, "maxItems": 8},
            "reason": {"type": "string"}, "question": {"type": "string"}}, "required": ["pages", "reason", "question"]}}},
        "required": ["logic", "importance", "importance_reason", "same_fact", "contradictions", "deep_reads"]}


def page_store(model: str) -> Path:
    """Where each page read for a template leaves its findings, so its copies in other contracts can reuse them."""
    p = WORK / model / "pages"
    p.mkdir(parents=True, exist_ok=True)
    return p


def reuse(model: str, table: pd.DataFrame, row, doc: str, page: int, text: str):
    """The findings of the template page `row` copies, when every quote of theirs is in this page word for word;
    None when the template was not read yet or the copy differs where a finding stands (then the copy is read)."""
    rep = table.loc[row.group]
    f = page_store(model) / f"{rep.text_id}_{rep.page}.json"
    if not f.is_file():
        return None
    got = json.loads(f.read_text(encoding="utf-8"))
    flat = " ".join(text.split())
    out = []
    for x in got["findings"]:
        if not all(" ".join(c["quote"].split()) in flat for c in x["citations"]):
            return None
        out.append({**x, "citations": [{**c, "document_id": str(doc), "page": int(page)} for c in x["citations"]]})
    return {**got, "findings": out}


USED = []                     # the answers the reading under way used, so its time is counted once


def raw_file(folder: Path, x: str) -> Path:
    """An answer a reading used: a bare name in the reading's own folder, a longer one from the readings' root."""
    return folder / x if "/" not in x else WORK / x


def raw_path(folder: Path, name: str, system: str, user: str, sch: dict) -> Path:
    return folder / f"{name}-{hashlib.sha1((system + user + json.dumps(sch, sort_keys=True)).encode()).hexdigest()[:8]}.raw.json"


def call(folder: Path, name: str, system: str, user: str, sch: dict, think: bool, pages=(), images=(),
         temperature=None, max_tokens=None, guard=None) -> dict:
    """One request, kept as <name>-<fingerprint of the request>.raw.json: a run resumes where it stopped, and a
    request that changed (other instructions, other findings to join) is asked again."""
    raw = raw_path(folder, name, system, user, sch)
    USED.append(str(raw.relative_to(WORK)))              # model/name: the reading may use another model's answers
    if raw.is_file():
        return json.loads(raw.read_text(encoding="utf-8"))
    got = ask(system, user, sch, think=think, images=images, temperature=temperature, max_tokens=max_tokens,
              guard=guard)
    got.update(pages=list(pages), at=f"{datetime.now():%F %T}")
    raw.write_text(json.dumps(got, ensure_ascii=False, indent=1), encoding="utf-8")
    return got


def tidy(findings: list) -> list:
    """The clerk's fixes before the checker: a percentage given as a fraction (0.1 for 10%) as the percent the page
    writes, and each party or document a finding's own quotes do not name dropped from it (ground), so one
    unsupported name does not reject the whole finding."""
    for f in findings:
        if f.get("unit") == "percent" and f.get("amount") is not None and 0 < f["amount"] < 1:
            f["amount"] = round(f["amount"] * 100, 4)
    ground(findings)
    return findings


def names(f: dict) -> frozenset:
    return frozenset(" ".join(str(p.get("name") or "").upper().split()) for p in f.get("parties") or [])


def alike(a: str, b: str) -> bool:
    """Two passages that are the same text but for OCR noise (a page heading read a little differently each time)."""
    from difflib import SequenceMatcher
    a, b = (" ".join(str(x).split())[:160].upper() for x in (a, b))
    return SequenceMatcher(None, a, b).ratio() >= 0.75


def same_fact(a: dict, b: dict) -> bool:
    """Two findings state the same fact when they are of one kind, about the same figure (and, for parties, the same
    people), and one cites a passage the other cites or contains."""
    if a.get("kind") != b.get("kind") or a.get("amount") != b.get("amount"):
        return False
    if a["kind"] == "party" and names(a) != names(b):
        return False
    qa = [" ".join(str(c.get("quote", "")).split()) for c in a.get("citations") or []]
    qb = [" ".join(str(c.get("quote", "")).split()) for c in b.get("citations") or []]
    return any(x and y and (x in y or y in x) for x in qa for y in qb)


def checked(reader, findings: list) -> tuple:
    """(accepted, [(finding, reason)]) as load would decide, after tidy."""
    ok, bad = [], []
    for f in tidy(findings):
        try:
            reader.validate(f)
            ok.append(f)
        except (ValueError, KeyError, TypeError) as err:
            bad.append((f, str(err)[:200]))
    return ok, bad


VISION_BELOW = 0.5           # OCR quality (contract_pages.ocr_quality) under which a scanned page is transcribed by vision
VISION_OUT = 4096            # tokens a transcription may write: the longest page seen took 2,314; past it, the model loops


CLAUDE_PAGES = WORK / "claude" / "vision"     # the top of the ladder: <document>-<page>.txt written by Claude (coder 2)
FOR_CLAUDE = WORK / "vision_for_claude.csv"   # the pages no local model could read, waiting for Claude


def faithful(got: dict) -> bool:
    """A transcription that may stand in for the OCR: finished (not cut at the limit nor stopped looping) and not
    mostly [ilegible]."""
    lines = [x.strip() for x in got["content"].splitlines() if x.strip()]
    return (bool(lines) and got.get("finish_reason") == "stop"
            and sum(x == "[ilegible]" for x in lines) <= len(lines) / 2)


TURNS = WORK / "vision_turns.json"   # pages scanned sideways: {"<document>-<page>": degrees to turn clockwise}


def turn(png: Path) -> int:
    """Degrees to turn a page scanned sideways, by tesseract's orientation check: 90 or 270 only, with confidence
    0.5 or more. Its 180 is left alone: on these scans it was wrong on pages read upright, and on blank sheets it
    sees the back's mirrored text (2026-12-03)."""
    seen = json.loads(TURNS.read_text()) if TURNS.is_file() else {}
    if png.stem not in seen:
        out = subprocess.run(["tesseract", str(png), "-", "--psm", "0"], capture_output=True, text=True,
                             env=dict(os.environ, OMP_THREAD_LIMIT="1")).stdout
        rot = re.search(r"Rotate: (\d+)", out)
        conf = re.search(r"Orientation confidence: ([\d.]+)", out)
        seen[png.stem] = int(rot.group(1)) if rot and conf and int(rot.group(1)) in (90, 270) and float(conf.group(1)) >= 0.5 else 0
        TURNS.write_text(json.dumps(seen, indent=0))
    return seen[png.stem]


def page_names(document_id, n: int) -> tuple:
    """The names a page's images and answers go by: plain and sharpened, marked with the turn when it was scanned
    sideways (then only turned readings count)."""
    rot = (json.loads(TURNS.read_text()) if TURNS.is_file() else {}).get(f"{document_id}-{n}", 0)
    return (f"{document_id}-{n}-r{rot}", f"{document_id}-{n}-sharp{rot}") if rot else (f"{document_id}-{n}", f"{document_id}-{n}-sharp")


def best(document_id, n: int):
    """The page as the highest rung that read it gives it: Claude's text, else the first faithful transcription of
    any model, plain image before sharpened; None while no one has."""
    mine = CLAUDE_PAGES / f"{document_id}-{n}.txt"
    if mine.is_file():
        return mine.read_text(encoding="utf-8").strip()
    for folder in sorted(WORK.glob("*/vision")):
        for pattern in (f"{name}-????????.raw.json" for name in page_names(document_id, n)):
            for raw in folder.glob(pattern):
                got = json.loads(raw.read_text(encoding="utf-8"))
                if faithful(got):
                    return got["content"].strip()
    return None


BLANK_INK = 0.1   # percent of pixels darker than 200: the 22 pages the 9B called wholly illegible had under 0.001 (blank
                  # sheets with the back showing through), the faintest page it read 1.9 (2026-12-03)


def blank(png: Path) -> bool:
    """A sheet with no ink of its own: what shows is the back of the paper or the page before, seen through."""
    from PIL import Image
    import numpy as np
    return (np.asarray(Image.open(png).convert("L")) < 200).mean() * 100 < BLANK_INK


def partial(document_id, n: int):
    """While no rung has read the whole page: the longest stretch a model read before it began to repeat itself,
    with [ilegible] where it was cut; None when no attempt read 200 letters."""
    keep = None
    for raw in WORK.glob(f"*/vision/{document_id}-{n}-*.raw.json"):
        got = json.loads(raw.read_text(encoding="utf-8"))
        if got.get("finish_reason") not in ("loop", "length"):
            continue
        lines = got["content"].splitlines()
        tail = {x.strip() for x in lines[-20:] if x.strip()}
        while lines and (not lines[-1].strip() or lines[-1].strip() in tail):
            lines.pop()
        text = "\n".join(lines).strip()
        if sum(c.isalpha() for c in text) >= 200 and (keep is None or len(text) > len(keep)):
            keep = text + "\n[ilegible]"
    return keep


def sharpened(pdf: Path, n: int, out: Path, rot: int = 0) -> Path:
    """The page again with its greys stretched from the darkest ink to the paper, for faded scans. At 150 dpi, as
    the scans are: at 200 the 9B's image encoder overran the card (Vulkan device lost, 2026-12-03)."""
    png = out.with_suffix(".png")
    if not png.is_file():
        subprocess.run(["pdftoppm", "-f", str(n), "-l", str(n), "-r", "150", "-gray", "-png", "-singlefile",
                        str(pdf), str(out)], check=True, capture_output=True)
        from PIL import Image, ImageFilter
        import numpy as np
        a = np.asarray(Image.open(png).convert("L")).astype(float)
        lo, hi = np.percentile(a, [0.2, 60])
        if hi - lo >= 3:
            a = np.clip((a - lo) / (hi - lo), 0, 1) ** 1.3 * 255
        Image.fromarray(a.astype("uint8")).filter(ImageFilter.UnsharpMask(2, 80, 2)).rotate(-rot, expand=True).save(png)
    return png


def transcribe(key: str, model, rungs=("plain", "sharp")) -> dict:
    """The scanned pages of a contract whose OCR is poor, read up a ladder: each rung (the image as it is, then
    sharpened) asks this model only for the pages no rung below has read; a rung that loops is cut within seconds
    and the page goes up. Each document so mended becomes a new text in ContractTexts and its packet points to it; a
    document an existing reading already cites keeps its text. With no model, the texts are only rebuilt (after
    Claude has read pages). Returns the pages read and those still waiting for a rung above."""
    count = {"read": 0, "up": 0, "blank": 0}
    if not cp.TABLE.is_file() or (model and not MODELS[model].get("mmproj")):
        return count
    t = pd.read_csv(cp.TABLE)
    bad = t[(t["contract_key"] == key) & t["scanned"] & (t["ocr_quality"] < VISION_BELOW) & ~t["kind"].isin(cp.SKIP)]
    if bad.empty:
        return count
    db = connect()
    cur = db.cursor()
    cur.execute("SELECT DISTINCT text_id FROM Territorial_Context.ContractCitations")
    cited = {r[0] for r in cur.fetchall()}
    packet = json.loads(cr.packet_path(key).read_text(encoding="utf-8"))
    constancia = key.split(":", 1)[1]
    folder = WORK / (model or VISION_MODEL) / "vision"
    folder.mkdir(parents=True, exist_ok=True)
    for tid, g in bad.groupby("text_id"):
        entry = next((x for x in packet["texts"] if tid in (x["text_id"], x.get("ocr_text_id"))), None)
        if tid in cited or (entry and entry["text_id"] in cited):
            continue
        files = [f for r in cr.evidence_roots() for f in (r / "secop" / "SECOPI" / constancia).glob(f"{entry['document_id']}_*")] if entry else []
        if not files or files[0].suffix.lower() != ".pdf":
            continue
        doc = entry["document_id"]
        pages = cr.text_of(cur, int(tid)).split("\f")
        for n in sorted(g["page"].astype(int)):
            if n - 1 >= len(pages):
                continue
            plain = WORK / VISION_MODEL / "vision" / f"{doc}-{n}.png"
            if not plain.is_file():
                subprocess.run(["pdftoppm", "-f", str(n), "-l", str(n), "-r", "150", "-gray", "-png", "-singlefile",
                                str(files[0]), str(plain.with_suffix(""))], check=True, capture_output=True)
            if blank(plain):
                pages[n - 1] = ""
                count["blank"] += 1
                continue
            rot = turn(plain)
            plain_name, sharp_name = page_names(doc, n)
            for rung in (rungs if model else ()):
                if best(doc, n) is not None:
                    break
                here = WORK / VISION_MODEL / "vision"
                if rung == "plain":
                    png, name = plain, plain_name
                    if rot:
                        png = here / f"{plain_name}.png"
                        if not png.is_file():
                            from PIL import Image
                            Image.open(plain).rotate(-rot, expand=True).save(png)
                else:
                    png, name = sharpened(files[0], n, here / sharp_name, rot), sharp_name
                call(folder, name, TRANSCRIBE, f"Page {n}.", None, False, images=[png], temperature=0,
                     max_tokens=VISION_OUT, guard=looping)
            text = best(doc, n)
            if text is not None:
                pages[n - 1] = text
                count["read"] += 1
            else:
                pages[n - 1] = partial(doc, n) or pages[n - 1]
                count["up"] += 1
        new = cr.register_text(cur, constancia, str(doc), entry["doc_type"], "\f".join(pages),
                               "vision over tesseract")
        entry.update(ocr_text_id=tid, text_id=new)
    db.commit()
    db.close()
    cr.packet_path(key).write_text(json.dumps(packet, ensure_ascii=False, indent=1), encoding="utf-8")
    if model and (count["read"] or count["up"] or count["blank"]):
        log(f"{key}: {count['read']} scanned pages with poor OCR read by vision"
            + (f"; {count['blank']} blank (the back showing through), left out" if count["blank"] else "")
            + (f"; {count['up']} not possible with {model}, they go up" if count["up"] else ""))
    return count


def waiting_for_claude(keys: list) -> list:
    """The pages no local model could read, listed for Claude with their image; returns the contracts that have any."""
    t = pd.read_csv(cp.TABLE)
    rows = []
    for key in keys:
        packet = json.loads(cr.packet_path(key).read_text(encoding="utf-8"))
        docs = {x.get("ocr_text_id", x["text_id"]): x["document_id"] for x in packet["texts"]}
        bad = t[(t["contract_key"] == key) & t["scanned"] & (t["ocr_quality"] < VISION_BELOW) & ~t["kind"].isin(cp.SKIP)]
        for _, r in bad.iterrows():
            doc = docs.get(r["text_id"])
            png = WORK / VISION_MODEL / "vision" / f"{doc}-{int(r['page'])}.png"
            sharp = WORK / VISION_MODEL / "vision" / f"{page_names(doc, int(r['page']))[1]}.png" if doc else None
            if doc and best(doc, int(r["page"])) is None and not (png.is_file() and blank(png)):
                rows.append({"contract_key": key, "document_id": doc, "page": int(r["page"]),
                             "ocr_quality": r["ocr_quality"],
                             "image": str(sharp)})
    pd.DataFrame(rows, columns=["contract_key", "document_id", "page", "ocr_quality", "image"]).to_csv(FOR_CLAUDE, index=False)
    if rows:
        log(f"vision: {len(rows)} pages of {len({r['contract_key'] for r in rows})} contracts no local model could read; "
            f"they wait for Claude in {FOR_CLAUDE.name}, and their contracts go to the end of the queue")
    return sorted({r["contract_key"] for r in rows})


UNION_BUDGET = 22000          # tokens of page table and findings one union may take; past it, by document first


def union(folder: Path, s: str, key: str, record: dict, codebook: str, rows: dict, refs: list, findings: list,
          think: bool = True, note: str = "") -> dict:
    """The union of a contract; a contract too large for one is joined by document first (same facts,
    contradictions and deep reads within each), then its logic and importance from the documents' logics."""
    def line(r):
        x = rows[r]
        return (f"page {r} [{x.get('page_type')}, importance {x.get('importance')}] {x.get('summary') or ''}"
                + (f" FLAG: {x['flag']}" if x.get("flag") else ""))

    def fact(i, f):
        c = f["citations"][0]
        return (f"F{i} p.{c['document_id']}:{c['page']} {f['kind']}: {f.get('statement', '')}"
                + (f" ({f['amount']} {f.get('unit')})" if f.get("amount") is not None else ""))

    def one(name, rs, ids):
        text = "\n# Pages\n" + "\n".join(map(line, rs)) + "\n\n# Findings\n" + "\n".join(fact(i, findings[i]) for i in ids)
        got = call(folder, name, codebook + UNION_NOTE + note, header(key, record, 1, 1) + text,
                   union_schema(len(findings), rs or ["none"]), think)
        try:
            return json.loads(got["content"])
        except ValueError:
            log(f"{key}: the union {name} was not whole JSON; its findings stand as read")
            return {}

    all_ids = list(range(len(findings)))
    whole = "\n".join(map(line, refs)) + "\n".join(fact(i, f) for i, f in enumerate(findings))
    if tokens(whole) <= UNION_BUDGET:
        return one(f"{s}.part-union", refs, all_ids)
    by_doc = {}
    for r in refs:
        by_doc.setdefault(r.split(":")[0], []).append(r)
    parts, n = [], 0
    for doc, rs in by_doc.items():
        ids = [i for i, f in enumerate(findings) if str(f["citations"][0]["document_id"]) == doc]
        for k in range(0, max(len(rs), 1), 150):         # a very long document in slices of 150 pages
            sl = set(rs[k:k + 150])
            sub = [i for i in ids if f"{findings[i]['citations'][0]['document_id']}:{findings[i]['citations'][0]['page']}" in sl]
            n += 1
            parts.append(one(f"{s}.part-union{n}", rs[k:k + 150], sub))
    u = {"same_fact": sum((p.get("same_fact") or [] for p in parts), []),
         "contradictions": sum((p.get("contradictions") or [] for p in parts), []),
         "deep_reads": sorted(sum((p.get("deep_reads") or [] for p in parts), []), key=lambda d: -len(d["pages"]))[:5]}
    sch = {"type": "object", "properties": {"logic": {"type": "string"}, "importance": {"enum": [0, 1, 2, 3]},
                                             "importance_reason": {"type": "string"}},
           "required": ["logic", "importance", "importance_reason"]}
    got = call(folder, f"{s}.part-union", codebook + UNION_NOTE, header(key, record, 1, 1) + "\n# The documents, joined one by one\n"
               + "\n".join(f"- importance {p.get('importance')}: {p.get('logic')} ({p.get('importance_reason')})" for p in parts),
               sch, True)
    try:
        u.update(json.loads(got["content"]))
    except ValueError:
        u.update(importance=max((p.get("importance") or 0 for p in parts), default=None))
    return u


def targeted(key: str, pages: list, rows: dict, findings: list) -> list:
    """The light flow's re-reads: the pages where the code marked a topic no finding took up, or an irregularity no
    anomaly took up (another entity's template, a figure or a name written two ways), each page read once with the
    page after it and every question it raised; the pages marked for most come first."""
    from panel import contract_audit as ca
    read = [(d, t, n, x) for d, t, n, _, _, x in pages if rows.get(f"{d}:{n}", {}).get("how") == "read"]
    by_page, also = {}, {}
    for m in ca.markers(key, read):
        ref = f"{m['document_id']}:{m['page']}"
        if m["check"] == "topic":
            left = ca.untaken_topic_pages(m, findings)
            if len(left) == len(m.get("refs") or []):  # no finding of its kind cites any page it was marked on
                by_page.setdefault(left[0], []).append(ASK[m["topic"]])
        elif m["check"] != "topic" and not ca.taken(m, findings):
            if m.get("also") and m["also"] != ref:
                also[ref] = m["also"]
            by_page.setdefault(ref, []).insert(0,
                f"The code noticed: {m['detail']}. If the document does this, code it as an anomaly; if it is only "
                f"the OCR, say so in the answer and code nothing.")
    order = [f"{d}:{n}" for d, t, n, x in read]
    out = []
    # irregularities first (their question opens with "The code noticed"), then the pages with most questions
    for ref, qs in sorted(by_page.items(), key=lambda kv: (not kv[1][0].startswith("The code"), -len(kv[1]))):
        i = order.index(ref) if ref in order else -1
        out.append({"pages": [ref] + ([also[ref]] if ref in also else [order[i + 1]] if 0 <= i < len(order) - 1 else []),
                    "reason": "The code marked this page and the first reading took nothing from it.",
                    "question": " ".join(qs)})
    return out


def needs_more(reader, ids: dict, got: dict) -> str:
    """Why a window the small model read goes up to the larger one, or '' when its answer stands: cut short or not
    whole JSON, marked difficult, a page flagged or of the highest importance, a finding the checker rejects (a quote
    not literal, a figure or a name not in its quote), or a table of figures (where a misread digit costs most)."""
    if got.get("finish_reason") in ("length", "loop"):
        return "cut"
    ans = salvage(got["content"])
    if ans.get("truncated"):
        return "not whole"
    if any(not isinstance(f, dict) for f in ans.get("findings") or []) or \
            any(not isinstance(x, dict) for x in ans.get("pages") or []):
        return "malformed"
    if ans.get("difficult"):
        return "difficult"
    pages = ans.get("pages") or []
    if any(x.get("flag") for x in pages):
        return "flagged"
    if any(x.get("importance") == 3 for x in pages):
        return "importance 3"
    if checked(reader, quotes_from(json.loads(json.dumps(ans.get("findings") or [])), ids, ck.clauses(ids)))[1]:
        return "rejected"
    money = [c for c in ck.candidates(ids) if c["kind"] == "money" and (c["value"] or 0) >= 1e6]
    if any(x.get("page_type") == "table" for x in pages) and len(money) >= 3:
        return "table of figures"
    return ""


def read_by_page(key: str, model: str, upto: str = None) -> Path:
    """The flow (decision 102, page reading): pages set aside by kind; template copies reuse the template's findings;
    the rest read in windows of two or three pages, each page summarised and rated; rejected findings sent back once
    with the checker's reason; then the union of the contract (logic, same facts, contradictions, importance) and up
    to five deep reads of pages together. Writes the reading in the usual format plus `logic`, `pages` and `deep`.
    A model that `escalate`s (the fast pass) reads only the windows while it is on the server (`upto="windows"`);
    with the larger model on the server, each window's answer is checked by code (needs_more) and the windows that
    need it read again by the larger model, which also repairs, joins and re-reads (its answers under `up/`)."""
    spec = MODELS[model]
    light = bool(spec.get("light"))
    tight = COMPACT_NOTE if light else ""
    folder = WORK / model
    folder.mkdir(parents=True, exist_ok=True)
    esc = spec.get("escalate")
    up = folder / "up" if esc else folder              # where the larger model's answers go
    up.mkdir(exist_ok=True)
    small_on = not esc or serving() == str(MODELS_DIR / spec["file"])
    prior = WORK / esc if esc and USE_PRIOR else None   # the larger model's own flow, whose answers serve as they are
    raised = {}
    s = slug(key)
    USED.clear()
    db = connect()
    cur = db.cursor()
    reader = cr.Reader(cur, cr.given(cur, key))
    record = json.loads(cr.packet_path(key).read_text(encoding="utf-8"))["record"]
    pages = cp.pages_of_packet(cur, key)
    table = pd.read_csv(cp.TABLE) if cp.TABLE.is_file() else pd.DataFrame()
    mine = table[table["contract_key"] == key].set_index(["text_id", "page"]) if len(table) else pd.DataFrame()
    kinds, roles = catalogues()
    codebook = cr.CODEBOOK.read_text(encoding="utf-8")
    rows, findings, to_read = {}, [], []
    for doc, typ, n, tid, ext, text in pages:
        ref = f"{doc}:{n}"
        row = mine.loc[(tid, n)] if len(mine) and (tid, n) in mine.index else None
        k = row["kind"] if row is not None else cp.kind(text)
        if k in cp.SKIP:
            rows[ref] = {"ref": ref, "page_type": k, "summary": None, "importance": 0, "flag": None, "deep_read": False,
                         "how": "set aside"}
            continue
        got = reuse(model, table, row, doc, n, text) if row is not None and not row["representative"] else None
        if got is not None:
            rows[ref] = {**{x: got.get(x) for x in ("page_type", "summary", "importance", "flag")}, "ref": ref,
                         "deep_read": False, "how": "template"}
            findings += got["findings"]
            continue
        to_read.append((doc, typ, n, text, tid))
    # the clerk, over every page not set aside (template copies included): norms, amounts in words against digits
    clerk, cited = [], set()
    for doc_pages in [[(d, t, n, x) for d, t, n, _, _, x in pages if d == doc] for doc in dict.fromkeys(p[0] for p in pages)]:
        _, ids = numbered([p for p in doc_pages if rows.get(f"{p[0]}:{p[2]}", {}).get("how") != "set aside"])
        heads = ck.clauses(ids)
        clerk += ck.norms(ids, cited)
        for sid, words, digits, agree in ck.word_figures(ids):
            if not agree:
                d, n, line = ids[sid]
                clerk.append({"kind": "anomaly", "parties": [], "amount": digits, "unit": "COP", "date": None, "by": "code",
                              "statement": f"An amount is written as {words:,.0f} pesos in words and {digits:,.0f} in figures.",
                              "citations": [{"document_id": d, "page": n, "quote": line[:cr.MAX_QUOTE], "clause": heads.get(sid)}]})
    wins = cp.windows([(d, t, n, x) for d, t, n, x, _ in to_read], tokens)
    tid_of = {f"{d}:{n}": tid for d, _, n, _, tid in to_read}
    system = codebook + FLOW_NOTE + tight

    def job(w):
        refs = [f"{d}:{n}" for d, _, n, _ in w]
        name = f"{s}.part-w{hashlib.sha1(' '.join(refs).encode()).hexdigest()[:8]}"
        text, ids = numbered(w)
        figs = ck.candidates(ids)
        user = (header(key, record, 1, 1) + "\n" + text + "\n\n# Figures found (line: text = value)\n"
                + "\n".join(f"{c['line']}: {c['text']} = {c['value']}" for c in figs))
        sch = by_lines(window_schema(kinds, roles, refs), ids)
        # a window the larger model already read in its own flow (same request) serves as is; then the small
        # model's answer when it has one or is on the server; otherwise the larger one reads the window
        if prior and raw_path(prior, name, system, user, sch).is_file():
            return refs, name, user, ids, call(prior, name, system, user, sch, False, pages=refs)
        here = folder if small_on or raw_path(folder, name, system, user, sch).is_file() else up
        # the small model can fall into writing one digit forever: cut in seconds, and the window goes up
        small = esc and here == folder
        return refs, name, user, ids, call(here, name, system, user, sch, bool(spec.get("think_windows")), pages=refs,
                                           max_tokens=FAST_OUT if small else None, guard=looping if small else None)

    def lifted(answers):
        """With the larger model on the server, the small model's answers the code finds wanting, read again."""
        if small_on:
            return answers
        out = []
        for refs, name, user, ids, got in answers:
            sch = by_lines(window_schema(kinds, roles, refs), ids)
            mine = raw_path(folder, name, system, user, sch).is_file() and not (
                prior and raw_path(prior, name, system, user, sch).is_file())
            why = needs_more(reader, ids, got) if mine else ""
            if why:
                raised[why] = raised.get(why, 0) + 1
                got = call(up, name, system, user, sch, False, pages=refs)
            out.append((refs, name, user, ids, got))
        return out

    def taken(answers):
        """The window answers checked (rejected findings sent back once), the page table filled and each page's
        findings kept in the page store for its copies."""
        for refs, name, user, ids, got in answers:
            heads = ck.clauses(ids)
            ans = salvage(got["content"])
            ok, bad = checked(reader, quotes_from(ans.get("findings") or [], ids, heads))
            if bad and not (esc and small_on):              # the repair loop: once, with the checker's reasons
                fix = call(up, name.replace("part-w", "part-r"), codebook + REPAIR_NOTE + tight,
                           user + "\n\n# Rejected findings\n" + json.dumps([{"finding": f, "reason": r} for f, r in bad],
                                                                           ensure_ascii=False),
                           by_lines(schema(kinds, roles, sorted({r.split(':')[0] for r in refs})), ids), False)
                ok += checked(reader, quotes_from(salvage(fix["content"]).get("findings") or [], ids, heads))[0]
            findings.extend(ok)
            for p in ans.get("pages") or []:
                rows[p["ref"]] = {**p, "how": "read"}
            for ref in refs:                                # what a template page found, for its copies
                mine_ = [f for f in ok if all(f"{c['document_id']}:{c['page']}" == ref for c in f["citations"])]
                r = rows.get(ref, {})
                (page_store(model) / f"{tid_of[ref]}_{ref.split(':')[1]}.json").write_text(json.dumps(
                    {"page_type": r.get("page_type"), "summary": r.get("summary"), "importance": r.get("importance"),
                     "flag": r.get("flag"), "findings": mine_}, ensure_ascii=False), encoding="utf-8")

    # copies whose template is in this same contract wait until the template is read: a window made only of such
    # copies is read after the others and skipped when every page reuses its template (the windows stay as cut, so
    # an answer already kept still serves)
    def copy_here(d, n):
        i = (tid_of[f"{d}:{n}"], n)
        if not len(mine) or i not in mine.index:
            return False
        row = mine.loc[i]
        return not row["representative"] and table.loc[row.group].contract_key == key
    first = [w for w in wins if not all(copy_here(d, n) for d, _, n, _ in w)]
    later = [w for w in wins if all(copy_here(d, n) for d, _, n, _ in w)]
    with ThreadPoolExecutor(max_workers=SLOTS) as pool:     # as many windows at once as the server has slots
        taken(lifted(list(pool.map(job, first))))
    again = []
    for w in later:
        got = {f"{d}:{n}": reuse(model, table, mine.loc[(tid_of[f"{d}:{n}"], n)], d, n, x) for d, _, n, x in w}
        if all(g is not None for g in got.values()):
            for ref, g in got.items():
                rows[ref] = {**{x: g.get(x) for x in ("page_type", "summary", "importance", "flag")}, "ref": ref,
                             "deep_read": False, "how": "template"}
                findings += g["findings"]
        else:
            again.append(w)
    with ThreadPoolExecutor(max_workers=SLOTS) as pool:
        taken(lifted(list(pool.map(job, again))))
    wins = first + again
    if upto == "windows":                               # the fast pass: the small model's part ends here
        db.close()
        log(f"{key}: fast pass, {len(wins)} windows by {model}")
        return None
    # the union: the page table and the findings, never the text
    refs_all = [r for r in rows if rows[r]["how"] != "set aside"]
    u = union(up, s, key, record, codebook, rows, refs_all, findings, think=not light, note=tight)
    # deep reads
    text_of_ref = {f"{d}:{n}": (d, t, n, x) for d, t, n, _, x in [(p[0], p[1], p[2], p[3], p[5]) for p in pages]}
    deep = []
    # one deep read for every 8 pages read, at least 1, at most 5: the union proposes, the size of the contract decides
    allowed = min(5, 1 + sum(r["how"] == "read" for r in rows.values()) // 8)
    if light:                                           # a targeted re-read does not think: a minute or two each
        allowed = min(8, 2 + sum(r["how"] == "read" for r in rows.values()) // 4)
    wants = targeted(key, pages, rows, findings) if light else (u.get("deep_reads") or [])
    for i, dr in enumerate(wants[:allowed], 1):
        ps = [text_of_ref[r] for r in dr["pages"] if r in text_of_ref]
        if not ps:
            continue
        text, ids = numbered(ps)
        user = header(key, record, 1, 1) + f"\n# Why these pages\n{dr['reason']}\n# The question\n{dr['question']}\n\n" + text
        sch = by_lines(schema(kinds, roles, sorted({p[0] for p in ps})), ids)
        sch["properties"]["answer"] = {"type": "string"}
        sch["required"].append("answer")
        got = call(up, f"{s}.part-d{i}", codebook + DEEP_NOTE + FLOW_LINES + tight, user, sch, not light)
        a = salvage(got["content"])
        ok = checked(reader, quotes_from(a.get("findings") or [], ids, ck.clauses(ids)))[0]
        new = 0
        for f in ok:                    # a deep read restates what the windows found: join it by code, keep what is new
            twin = next((g for g in findings if same_fact(f, g)), None)
            if twin is None:
                findings.append(f)
                new += 1
            else:
                for c in f["citations"]:
                    if len(twin["citations"]) < 3 and c["quote"] not in [x["quote"] for x in twin["citations"]]:
                        twin["citations"].append(c)
        deep.append({**dr, "answer": a.get("answer"), "findings": len(ok), "new": new})
    # the union of everything: same facts joined, contradictions as anomalies, exact repeats dropped
    drop = set()
    for g in u.get("same_fact") or []:
        g = [i for i in g if 0 <= i < len(findings)]
        # the model's groups are a proposal: only findings of one kind (and, for parties, of the same people) are joined
        g = [i for i in g if findings[i]["kind"] == findings[g[0]]["kind"]
             and (findings[i]["kind"] != "party" or names(findings[i]) == names(findings[g[0]]))] if g else g
        if len(g) < 2:
            continue
        keep = findings[g[0]]
        for i in g[1:]:
            for c in findings[i]["citations"]:
                if len(keep["citations"]) < 3 and c["quote"] not in [x["quote"] for x in keep["citations"]]:
                    keep["citations"].append(c)
            drop.add(i)
    merged = [f for i, f in enumerate(findings) if i not in drop]
    merged += checked(reader, clerk)[0] + checked(reader, ck.against_record(record, merged))[0]
    for c in u.get("contradictions") or []:
        if "SECOP" in c["statement"] or re.search(r"\bfindings?\b", c["statement"], re.I):
            continue                    # the record against the documents is the clerk's comparison, made above; and a
                                        # contradiction between two of the model's own findings is a misreading, not the document's
        # the statement names findings by label (F106); those come first, then the ids the model listed
        said = [int(x) for x in re.findall(r"\bF(\d+)\b", c["statement"])]
        ids = list(dict.fromkeys([i for i in said + list(c["ids"]) if 0 <= i < len(findings)]))
        cites = [findings[i]["citations"][0] for i in ids][:3]
        c["statement"] = re.sub(r"\bF(\d+)\b", lambda m: (
            "the passage on page {page} of document {document_id}".format(**findings[int(m.group(1))]["citations"][0])
            if int(m.group(1)) < len(findings) else "another passage"), c["statement"])
        if len(cites) >= 2:
            merged.append({"kind": "anomaly", "statement": c["statement"], "parties": [], "amount": None, "unit": None,
                           "date": None, "citations": cites})
    seen, final = set(), []
    for f in merged:
        sig = (f.get("kind"), tuple(" ".join(str(c.get("quote", "")).split()) for c in f.get("citations") or []))
        if sig in seen:
            continue
        seen.add(sig)
        # one irregularity seen on many pages (a heading repeated on each) is one anomaly citing up to three of them
        twin = next((g for g in final if f["kind"] == g["kind"] == "anomaly" and f.get("by") == g.get("by")
                     and alike(f["citations"][0]["quote"], g["citations"][0]["quote"])), None)
        if twin is None:
            final.append(f)
        elif len(twin["citations"]) < 3:
            twin["citations"].append(f["citations"][0])
    # `value` is the contract's total: a smaller sum coded as value (indirect costs, a subtotal) is part of the scope
    top = max([f["amount"] for f in final if f["kind"] == "value" and f.get("amount")] or [0])
    for f in final:
        if f["kind"] == "value" and f.get("amount") and f["amount"] < 0.99 * top:
            f["kind"] = "scope"
    dropped = ground(final)
    db.close()
    pd.DataFrame(list(rows.values())).to_csv(folder / f"{s}.pages.csv", index=False)
    out = folder / f"{s}.{model}.json"
    out.write_text(json.dumps({"contract_key": key, "model": f"{model} ({spec['file'].split('/')[-1]})"
                               + (f" checked, up to {esc} ({MODELS[esc]['file'].split('/')[-1]})" if esc else ""),
                               "escalated": raised,
                               "importance": u.get("importance"), "importance_reason": u.get("importance_reason"),
                               "logic": u.get("logic"), "parts": len(wins), "parties_dropped": dropped,
                               "pages": {"read": sum(r["how"] == "read" for r in rows.values()),
                                         "template": sum(r["how"] == "template" for r in rows.values()),
                                         "set_aside": sum(r["how"] == "set aside" for r in rows.values())},
                               "deep": deep, "raw_files": sorted(set(USED)), "findings": final},
                              ensure_ascii=False, indent=1), encoding="utf-8")
    raws = [json.loads(raw_file(folder, x).read_text(encoding="utf-8")) for x in sorted(set(USED)) if raw_file(folder, x).is_file()]
    log(f"{key}: {len(wins)} windows, pages read {sum(r['how'] == 'read' for r in rows.values())}, "
        f"from templates {sum(r['how'] == 'template' for r in rows.values())}, set aside "
        f"{sum(r['how'] == 'set aside' for r in rows.values())}; {len(final)} findings, {len(deep)} deep reads; "
        + (f"{sum(raised.values())} windows up to {esc} ({', '.join(f'{k} {v}' for k, v in raised.items())}); " if esc else "")
        + f"{sum(x.get('out_tokens') or 0 for x in raws)} tokens out, {sum(x['seconds'] for x in raws):.0f} s")
    return out


# ------------------------------------------------------------------ loading and scoring
def coder_id() -> int:
    db = connect()
    cur = db.cursor()
    cur.execute("SELECT id FROM State_Action.Coders WHERE name = %s", (CODER_NAME,))
    row = cur.fetchone()
    if row is None:
        cur.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM State_Action.Coders")
        cid = cur.fetchone()[0]
        cur.execute("INSERT INTO State_Action.Coders (id, name, kind) VALUES (%s, %s, 'ai')", (cid, CODER_NAME))
        db.commit()
        row = (cid,)
    db.close()
    return row[0]


def loaded() -> pd.DataFrame:
    return pd.read_csv(cr.LEDGER) if cr.LEDGER.is_file() else pd.DataFrame(columns=["file", "findings", "rejected"])


def load(path: Path, model: str) -> tuple:
    cr.load([str(path)], coder_id(), model)
    row = loaded().set_index("file").loc[path.name]
    return int(row["findings"]), int(row["rejected"])


def score(path: Path) -> dict:
    """A reading checked as load would check it, and matched against Claude's (coder 2) the way agreement matches:
    same kind, overlapping span of the same text."""
    r = json.loads(path.read_text(encoding="utf-8"))
    db = connect()
    cur = db.cursor()
    reader = cr.Reader(cur, cr.given(cur, r["contract_key"]))
    ok, good, reasons = [], [], {}
    for f in r["findings"]:
        try:
            v = reader.validate(f)
            ok.append((f["kind"], [(c["text_id"], c["start"], c["end"]) for c in v["citations"]]))
            good.append(f)
        except (ValueError, KeyError, TypeError) as err:
            why = re.sub(r"[:'\"].*", "", str(err)).strip()
            reasons[why] = reasons.get(why, 0) + 1
    claude = pd.read_sql("SELECT f.id, k.code kind, f.statement, f.amount, f.on_date, x.page, x.quote, x.text_id, x.start_char s, x.end_char e "
                         "FROM Territorial_Context.ContractReadings r JOIN Territorial_Context.ReadContracts rc ON rc.id = r.contract_id "
                         "JOIN Territorial_Context.ContractFindings f ON f.reading_id = r.id "
                         "JOIN Territorial_Context.ContractFindingKinds k ON k.id = f.kind_id "
                         "JOIN Territorial_Context.ContractCitations x ON x.finding_id = f.id "
                         "WHERE rc.contract_key = %s AND r.coder_id = 2", db, params=(r["contract_key"],))
    who = pd.read_sql("SELECT p.finding_id id, p.name FROM Territorial_Context.ContractFindingParties p "
                      "WHERE p.finding_id IN (%s)" % (",".join(map(str, claude["id"].unique())) or "0"), db)
    db.close()
    overlap = lambda kind, cites, g: any(  # noqa: E731
        k == kind and t == tid and s < e2 and s2 < e for k, tid, s2, e2 in g for t, s, e in cites)
    rows = list(claude[["kind", "text_id", "s", "e"]].itertuples(index=False, name=None))
    precise = sum(overlap(k, c, rows) for k, c in ok)
    mine = [(k, t, s, e) for k, cs in ok for t, s, e in cs]
    hit = {i: any(overlap(k, [(t, s, e)], mine) for k, t, s, e in g[["kind", "text_id", "s", "e"]].itertuples(
                  index=False, name=None)) for i, g in claude.groupby("id")}
    found = sum(hit.values())
    first = claude.drop_duplicates("id").set_index("id")
    # the same fact cited from another passage: same kind and the same amount, date or party name
    plainname = lambda x: " ".join(str(x or "").upper().split())  # noqa: E731
    claude_names = who.groupby("id")["name"].apply(lambda xs: {plainname(x) for x in xs}).to_dict()
    def same(i):
        c = first.loc[i]
        for f in good:
            if f["kind"] != c["kind"]:
                continue
            if pd.notna(c["amount"]) and f.get("amount") and abs(float(f["amount"]) - float(c["amount"])) <= 0.005 * abs(float(c["amount"])):
                return True
            if pd.notna(c["on_date"]) and f.get("date") and str(f["date"])[:10] == str(c["on_date"])[:10]:
                return True
            if claude_names.get(i, set()) & {plainname(x.get("name")) for x in f.get("parties") or []}:
                return True
        return False
    for i in [i for i, h in hit.items() if not h]:
        hit[i] = same(i)
    fact = sum(hit.values())
    missed = [{"kind": first.at[i, "kind"], "page": first.at[i, "page"], "statement": first.at[i, "statement"],
               "quote": first.at[i, "quote"]} for i, h in hit.items() if not h]
    files = [raw_file(path.parent, x) for x in r["raw_files"]] if r.get("raw_files") else path.parent.glob(f"{slug(r['contract_key'])}.part*.raw.json")
    raws = [json.loads(x.read_text(encoding="utf-8")) for x in files if x.is_file()]
    return {"contract_key": r["contract_key"], "seconds": sum(x["seconds"] for x in raws),
            "tokens_out": sum(x.get("out_tokens") or 0 for x in raws),
            "out_tps": round(sum(x.get("out_tokens") or 0 for x in raws) / max(sum(x["seconds"] for x in raws), 1), 1),
            "prompt_tps": max((x.get("prompt_tps") or 0 for x in raws), default=0),
            "cut": sum(x.get("finish_reason") == "length" for x in raws),
            "findings": len(r["findings"]), "accepted": len(ok),
            "rejected": len(r["findings"]) - len(ok), "claude": claude["id"].nunique(),
            "claude_found": found, "claude_found_fact": fact, "model_in_claude": precise, "importance": r.get("importance"),
            "reasons": "; ".join(f"{k} ({n})" for k, n in sorted(reasons.items(), key=lambda x: -x[1])),
            "missed": missed}


def progress(row: dict):
    new = not PROGRESS.is_file()
    with PROGRESS.open("a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["at", "contract_key", "model", "pages", "parts", "seconds", "tokens_in",
                                          "tokens_out", "findings", "loaded", "rejected", "flag", "note"])
        if new:
            w.writeheader()
        w.writerow(row)


def read_and_load(key: str, model: str, pages_hint=None):
    path = WORK / model / f"{slug(key)}.{model}.json"
    if path.name in set(loaded()["file"]):
        return
    t0 = time.time()
    path = read(key, model)
    n, bad = load(path, model)
    r = json.loads(path.read_text(encoding="utf-8"))
    files = [raw_file(WORK / model, x) for x in r["raw_files"]] if r.get("raw_files") else (WORK / model).glob(f"{slug(key)}.part*.raw.json")
    raws = [json.loads(p.read_text(encoding="utf-8")) for p in files if p.is_file()]
    share = bad / max(n + bad, 1)
    flag = "EMPTY" if n + bad == 0 else ("HIGH_REJECTION" if share >= REJECT_FLAG else "")
    if flag:
        log(f"{key}: {flag} - {n} loaded, {bad} rejected ({share:.0%}); see research/contracts/rejected.csv")
    progress({"at": f"{datetime.now():%F %T}", "contract_key": key, "model": model,
              "pages": sum(len(x.get("pages", [])) for x in raws), "parts": r["parts"],
              "seconds": round(sum(x["seconds"] for x in raws) or time.time() - t0),
              "tokens_in": sum(x.get("prompt_tokens") or 0 for x in raws),
              "tokens_out": sum(x.get("out_tokens") or 0 for x in raws),
              "findings": n + bad, "loaded": n, "rejected": bad, "flag": flag, "note": ""})


def run(model: str, limit: int = None, keys: list = None, on: str = None):
    """The whole queue in order of school-service value: prepared two ahead (OCR on the CPU) while the model reads.
    `keys` limits it to those contracts; `on` is the model on the server when it is not `model` (the fast pass's
    second half, with the larger model)."""
    os.environ.setdefault("OMP_THREAD_LIMIT", "3")    # tesseract's threads, beside the server's
    q = pd.read_csv(QUEUE) if QUEUE.is_file() else queue()
    done = set(loaded()["file"])
    todo = [k for k in (keys or q["contract_key"]) if f"{slug(k)}.{model}.json" not in done][:limit]
    waiting = set(pd.read_csv(FOR_CLAUDE)["contract_key"]) if FOR_CLAUDE.is_file() else set()
    todo = [k for k in todo if k not in waiting] + [k for k in todo if k in waiting]
    log(f"run: {len(todo)} of {len(q)} contracts to read with {model}")
    serve(on or model)
    with ThreadPoolExecutor(max_workers=3) as pool:
        futures = {k: pool.submit(ready, k) for k in todo}
        for k in todo:
            why = futures[k].result()
            if why:
                log(f"{k}: cannot be prepared - {why}")
                progress({"at": f"{datetime.now():%F %T}", "contract_key": k, "model": model, "flag": "NOT_PREPARED",
                          "note": why})
                continue
            try:
                if k in waiting:
                    transcribe(k, None)              # the pages Claude has read since, put in their documents
                read_and_load(k, model)
            except Exception as err:                   # one contract must not stop the queue
                log(f"{k}: FAILED - {type(err).__name__}: {err}")
                progress({"at": f"{datetime.now():%F %T}", "contract_key": k, "model": model, "flag": "FAILED",
                          "note": f"{type(err).__name__}: {err}"[:300]})
                if not serving():
                    serve(on or model)
    if keys is None:
        log("run: queue finished")
        stop()


def validation_keys() -> list:
    """Contracts Claude read whole (coder 2, at least ten findings), the yardstick of the choice."""
    db = connect()
    v = pd.read_sql("SELECT rc.contract_key, COUNT(f.id) n FROM Territorial_Context.ContractReadings r "
                    "JOIN Territorial_Context.ReadContracts rc ON rc.id = r.contract_id "
                    "JOIN Territorial_Context.ContractFindings f ON f.reading_id = r.id WHERE r.coder_id = 2 "
                    "GROUP BY 1 HAVING n >= 10", db)
    db.close()
    return [k for k in v["contract_key"] if cr.packet_path(k).is_file()]


def busy() -> bool:
    """Another job of the reading still holds the machine (the OCR pass, a comparison)."""
    for unit in ("contract-prepare", "contract-bakeoff"):
        if subprocess.run(["systemctl", "--user", "is-active", "--quiet", f"{unit}.service"]).returncode == 0:
            return True
    return False


def measure_options(model: str, key: str) -> list:
    """Server options worth their cost, measured on one window of a validation contract: speculation from the
    prompt's own n-grams (the quotes copy the page) and two slots at once. Returns the options that won."""
    global SERVER_EXTRA, SLOTS
    p, pages = pages_of(key)
    text = "\n\n".join(f"=== document {d} ({t}), page {n} ===\n{x}" for d, t, n, x in pages[:2])
    kinds, roles = catalogues()
    sch = window_schema(kinds, roles, [f"{d}:{n}" for d, _, n, _ in pages[:2]])
    user = header(key, p["record"], 1, 1) + "\n" + text + "\n" + REMINDER
    system = cr.CODEBOOK.read_text(encoding="utf-8") + FLOW_NOTE
    results = {}
    for label, extra, slots in [("plain", [], 1), ("ngram", ["--spec-type", "ngram-simple", "--draft-max", "16"], 1),
                                ("two slots", [], 2)]:
        SERVER_EXTRA, SLOTS = extra, slots
        stop()
        try:
            serve(model)
        except SystemExit as err:                       # an option the card cannot hold is not an option
            log(f"measure {label}: the server did not start ({err})")
            continue
        t0 = time.time()
        with ThreadPoolExecutor(max_workers=slots) as pool:
            outs = list(pool.map(lambda _: ask(system, user, sch, think=False, temperature=0), range(slots)))
        tps = sum(o["out_tokens"] or 0 for o in outs) / (time.time() - t0)
        results[label] = round(tps, 1)
        log(f"measure {label}: {tps:.1f} tokens written per second in all")
    best = max(results, key=results.get)
    SERVER_EXTRA = {"plain": [], "ngram": ["--spec-type", "ngram-simple", "--draft-max", "16"], "two slots": []}[best]
    SLOTS = 2 if best == "two slots" else 1
    stop()
    return [best, results]


def choose(scores: pd.DataFrame) -> str:
    """The best quality per machine hour: among the configurations within three points of the best share of
    Claude's findings found, the one with the fewest seconds per page; a tie goes to the more precise."""
    g = scores.groupby("model").agg(found=("claude_found", "sum"), claude=("claude", "sum"), precise=("model_in_claude", "sum"),
                                    accepted=("accepted", "sum"), findings=("findings", "sum"), seconds=("seconds", "sum"),
                                    pages=("pages", "sum"))
    g["recall"] = g["found"] / g["claude"].clip(lower=1)
    g["precision"] = g["precise"] / g["accepted"].clip(lower=1)
    g["rejected"] = 1 - g["accepted"] / g["findings"].clip(lower=1)
    g["s_per_page"] = g["seconds"] / g["pages"].clip(lower=1)
    # the 27B saw fewer contracts: it competes on its recall where it read, judged by the same rule
    ok = g[(g["rejected"] <= 0.25) & (g["recall"] >= g["recall"].max() - 0.03)]
    ok = ok if len(ok) else g
    return ok.sort_values(["s_per_page", "precision"], ascending=[True, False]).index[0], g


def auto():
    """Waits for the OCR pass and the comparisons, measures the server options, reads the validation contracts with
    every candidate, chooses (selection.json) and reads the whole queue with the winner, loading each contract."""
    global SERVER_EXTRA, SLOTS
    while busy():
        time.sleep(60)
    while len(validation_keys()) < MIN_VALIDATION:
        log(f"auto: waiting for {MIN_VALIDATION} contracts read by Claude; there are {len(validation_keys())}")
        time.sleep(600)
    keys = validation_keys()
    log(f"auto: validation on {len(keys)} contracts; building the page table")
    cp.table()
    sel = json.loads(SELECTION.read_text()) if SELECTION.is_file() else {}
    if "options" not in sel:
        sel["options"] = measure_options("qwen3.6-35b-a3b-flow", keys[0])
        SELECTION.write_text(json.dumps(sel, indent=1))
    best = sel["options"][0]
    SERVER_EXTRA = ["--spec-type", "ngram-simple", "--draft-max", "16"] if best == "ngram" else []
    SLOTS = 2 if best == "two slots" else 1
    q = pd.read_csv(QUEUE).set_index("contract_key")
    npages = {k: len(pages_of(k)[1]) for k in keys}
    short = sorted(keys, key=npages.get)[:SLOW_ON]
    rows = []
    for model in FLOW_CANDIDATES:
        serve(model)
        for k in (short if model == "qwen3.6-27b-flow" else keys):
            try:
                path = read(k, model)
                r = score(path)
                r.update(model=model, pages=npages[k])
                rows.append(r)
                log(f"auto: {model} {k}: found {r['claude_found']} of {r['claude']}, {r['accepted']} accepted of "
                    f"{r['findings']}, {r['seconds']:.0f} s")
            except Exception as err:                     # a failure scores nothing; the rest go on
                log(f"auto: {model} {k}: FAILED - {type(err).__name__}: {err}")
    misses = [dict(model=r["model"], contract_key=r["contract_key"], **m) for r in rows for m in r.pop("missed")]
    pd.DataFrame(misses).to_csv(WORK / "selection_misses.csv", index=False)  # what each candidate did not find
    scores = pd.DataFrame(rows)
    winner, table = choose(scores)
    sel.update(winner=winner, chosen_at=f"{datetime.now():%F %T}", validation=keys,
               table=table.reset_index().round(3).to_dict("records"))
    SELECTION.write_text(json.dumps(sel, indent=1, ensure_ascii=False))
    scores.to_csv(WORK / "selection_scores.csv", index=False)
    log(f"auto: chosen {winner}\n{table.round(3).to_string()}")
    if not GO.is_file():                                 # the structure is reviewed before days of machine
        log(f"auto: stopping after the choice; to read the whole queue, create {GO} and run auto again")
        stop()
        return
    whole_queue(winner)


def whole_queue(winner: str):
    """The whole queue: vision where the OCR is poor, the table again, then every contract in order of value. Each
    task to the cheapest model that does it well: the page images to the 9B, the reading to the winner."""
    q = pd.read_csv(QUEUE).set_index("contract_key")
    seer = VISION_MODEL
    try:
        serve(seer)
    except Exception as err:
        log(f"auto: {seer} did not start ({type(err).__name__}: {err}); the page images go to {winner}")
        seer = winner
        serve(seer)
    todo = [k for k in q.index if cr.packet_path(k).is_file()]
    up = []
    for k in todo:
        for again in (False, True):                       # a server that fell is raised once more, not skipped
            try:
                if transcribe(k, seer)["up"]:
                    up.append(k)
                break
            except Exception as err:
                log(f"{k}: vision FAILED - {type(err).__name__}: {err}")
                if again or serving():
                    break
                serve(seer)
    for higher in ([winner] if seer != winner else []) + [VISION_TOP]:   # the rungs above, while pages remain
        if not up:
            break
        serve(higher)
        up = [k for k in up if transcribe(k, higher, rungs=("sharp",))["up"]]
    waiting_for_claude(todo)
    serve(winner)
    cp.table()
    cp.cited_norms()                                     # what the contracts cite on the way up, kept for later
    cp.cited_projects()                                  # (nothing is downloaded)
    run(winner)
    cp.cited_norms()
    cp.cited_projects()


FAST_OUT = 6000               # tokens a fast-pass window may write: the 35B's longest took about 3,000
USE_PRIOR = True             # the fast pass takes windows the larger model already read; off when it is being tried
FAST_BLOCK = 600              # pages of contracts the fast pass's small model reads before the larger one takes over


def fast_windows(model: str, keys: list):
    """The fast pass's first half: the small model on the server reads the windows of these contracts."""
    serve(model)
    for k in keys:
        why = ready(k)
        if why:
            log(f"{k}: cannot be prepared - {why}")
            continue
        try:
            read_by_page(k, model, upto="windows")
        except Exception as err:                         # one contract must not stop the pass
            log(f"{k}: fast pass FAILED - {type(err).__name__}: {err}")
            if not serving():
                serve(model)


def fast_queue(model: str = "qwen3.5-4b-fast"):
    """The whole queue with the fast pass, in blocks of about FAST_BLOCK pages so readings keep arriving: the small
    model reads a block's windows, then the larger one checks, re-reads what needs it, joins and loads each contract."""
    esc = MODELS[model]["escalate"]
    q = pd.read_csv(QUEUE)
    done = set(loaded()["file"])
    todo = q[~q["contract_key"].map(lambda k: f"{slug(k)}.{model}.json" in done
                                    or f"{slug(k)}.{esc}.json" in done)]   # a contract read by the larger model's flow stays
    log(f"fast: {len(todo)} contracts, {int(todo['pages'].sum())} pages; windows by {model}, checked and joined by {esc}")
    block, size = [], 0
    for k, n in zip(todo["contract_key"], todo["pages"]):
        block.append(k)
        size += n
        if size >= FAST_BLOCK or k == todo["contract_key"].iloc[-1]:
            fast_windows(model, block)
            run(model, keys=block, on=esc)
            block, size = [], 0
    log("fast: queue finished")
    stop()


def trial(model: str, keys: list, on: str = None):
    """A configuration tried on a few validation contracts: read, scored against Claude's reading, the scores added to
    trials.csv and what it did not find to trials_missed.csv; the server stopped at the end. `on`: the model on the
    server when it is not `model` (the fast pass, after fast_windows)."""
    serve(on or model)
    for k in keys:
        try:
            path = read(k, model)
            r = score(path)
        except Exception as err:
            log(f"trial: {model} {k}: FAILED - {type(err).__name__}: {err}")
            continue
        missed = r.pop("missed")
        r.update(model=model, at=f"{datetime.now():%F %T}", pages=json.loads(path.read_text(encoding="utf-8"))["pages"]["read"])
        for name, rows in (("trials.csv", [r]), ("trials_missed.csv", [dict(model=model, contract_key=k, **m) for m in missed])):
            f = WORK / name
            pd.DataFrame(rows).to_csv(f, mode="a", header=not f.is_file(), index=False)
        log(f"trial: {model} {k}: found {r['claude_found']} of {r['claude']} (same fact {r['claude_found_fact']}), "
            f"{r['accepted']} accepted of {r['findings']}, {r['seconds']:.0f} s for {r['pages']} pages")
    stop()


def produce(keys: list, light: str = "qwen3.6-35b-a3b-light", full: str = "qwen3.6-35b-a3b-flow"):
    """Into production without a test of the test (2026-12-02): the light flow is tried on two validation contracts
    the full flow has read; it reads the whole queue if it finds at least what the full flow found there, less five
    points, in less time; otherwise the full flow does. Then vision, the table and the queue (whole_queue)."""
    trial(light, keys)
    t = pd.read_csv(WORK / "trials.csv")
    t = t[(t["model"] == light) & t["contract_key"].isin(keys)].drop_duplicates("contract_key", keep="last")
    base = [score(WORK / full / f"{slug(k)}.{full}.json") for k in t["contract_key"]]
    found_l, found_f = t["claude_found_fact"].sum(), sum(b["claude_found_fact"] for b in base)
    claude = max(t["claude"].sum(), 1)
    sec_l, sec_f = t["seconds"].sum(), sum(b["seconds"] for b in base)
    winner = light if len(t) and found_l / claude >= found_f / claude - 0.05 and sec_l < sec_f else full
    log(f"produce: light found {found_l} of {claude} in {sec_l:.0f} s; full {found_f} in {sec_f:.0f} s; reading with {winner}")
    sel = json.loads(SELECTION.read_text()) if SELECTION.is_file() else {}
    sel.update(winner=winner, chosen_at=f"{datetime.now():%F %T}", produce={"light": [int(found_l), round(sec_l)],
                                                                          "full": [int(found_f), round(sec_f)],
                                                                          "claude": int(claude), "keys": keys})
    SELECTION.write_text(json.dumps(sel, indent=1, ensure_ascii=False))
    whole_queue(winner)


def status():
    q = pd.read_csv(QUEUE) if QUEUE.is_file() else queue()
    p = pd.read_csv(PROGRESS) if PROGRESS.is_file() else pd.DataFrame()
    led = loaded()
    mine = led[led["file"].str.contains(r"\.(?:" + "|".join(map(re.escape, MODELS)) + r")\.json$")]
    print(f"  queue: {len(q)} contracts, {int(q['pages'].sum())} pages")
    print(f"  read and loaded by the local model: {len(mine)} contracts, {int(mine['findings'].sum())} findings loaded, "
          f"{int(mine['rejected'].sum())} rejected "
          f"({mine['rejected'].sum() / max(mine['findings'].sum() + mine['rejected'].sum(), 1):.0%})")
    if not p.empty:
        ok = p[p["flag"].fillna("").isin(["", "HIGH_REJECTION", "EMPTY"]) & p["seconds"].notna()]
        if not ok.empty:
            spp = ok["seconds"].sum() / max(ok["pages"].sum(), 1)
            print(f"  speed: {ok['tokens_out'].sum() / ok['seconds'].sum():.1f} tokens written per second overall, "
                  f"{spp:.0f} s per page, {ok['pages'].sum() / ok['seconds'].sum() * 3600:.0f} pages an hour")
            read_keys = set(p["contract_key"])
            left = q.loc[~q["contract_key"].isin(read_keys), "pages"].sum()
            print(f"  left: {len(q) - len(read_keys)} contracts, {int(left)} pages, about {left * spp / 3600:.1f} hours")
        flagged = p[p["flag"].fillna("") != ""]
        if not flagged.empty:
            print("  flagged:")
            for r in flagged.itertuples(index=False):
                print(f"    {r.contract_key:28} {r.flag:15} loaded {r.loaded}, rejected {r.rejected}  {r.note if isinstance(r.note, str) else ''}")
    srv = serving()
    print(f"  server: {'up with ' + Path(srv).name if srv else 'down'}")
    if LOG.is_file():
        print("  last lines of the log:")
        print("".join("    " + line for line in LOG.read_text(encoding="utf-8").splitlines(True)[-5:]), end="")


if __name__ == "__main__":
    cmd, args = (sys.argv[1], sys.argv[2:]) if len(sys.argv) > 1 else ("", [])
    opt = lambda flag, default=None: args[args.index(flag) + 1] if flag in args else default  # noqa: E731
    keys = [a for a in args if a.startswith("SECOPI:")]
    model = opt("--model", DEFAULT_MODEL)
    if cmd == "serve":
        serve(model, int(opt("--ctx")) if opt("--ctx") else None)
    elif cmd == "stop":
        stop()
    elif cmd == "queue":
        print(queue().to_string(max_rows=200))
    elif cmd == "prepare":
        prepare_all(int(opt("--workers", 3)))
    elif cmd == "read":
        serve(model)
        for k in keys:
            if "--no-load" in args:
                read(k, model)
            else:
                read_and_load(k, model)
    elif cmd == "produce":
        produce(keys)
    elif cmd == "trial":
        trial(model, keys)
    elif cmd == "fast-trial":                          # the fast pass on validation contracts, scored
        USE_PRIOR = False                              # tried on its own, not on the larger model's earlier answers
        fast_windows(opt("--model", "qwen3.5-4b-fast"), keys)
        trial(opt("--model", "qwen3.5-4b-fast"), keys, on=MODELS[opt("--model", "qwen3.5-4b-fast")]["escalate"])
    elif cmd == "fast":                                # the whole queue with the fast pass
        fast_queue(opt("--model", "qwen3.5-4b-fast"))
    elif cmd == "run":
        run(model, int(opt("--limit")) if opt("--limit") else None)
    elif cmd == "score":
        rows = [score(WORK / model / f"{slug(k)}.{model}.json") for k in (keys or HAND_READ)]
        print(pd.DataFrame(rows).to_string(index=False))
    elif cmd == "status":
        status()
    elif cmd == "auto":
        auto()
    elif cmd == "transcribe":
        for k in keys:
            serve(model)
            print(k, transcribe(k, model), "pages transcribed")
    else:
        raise SystemExit(__doc__)

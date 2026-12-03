# Codebook for reading contracts (decision 102)

A contract is read the way Lozano Ayala (2008, pp. 139-141) reads implementation: the matrix of contracts
(overseeing unit, contractor, period, amount, number, object, products), but taken apart into rows instead of
filled in as a matrix. The reading is a first look at what is there: who does what, how the money moves, who
watches, and the minutiae. It codes what the documents say; it never judges whether anyone did wrong.

You receive one contract: its SECOP record (entity, contractor, value, dates as SECOP publishes them) and the
text of its documents, each marked `=== document <id> (<type>), page <n> ===`. You return **one JSON object**
with the findings. Nothing else: no text before or after it.

## The rule that cannot bend

Every finding rests on at least one **quote copied character for character** from a document text: same
spelling, same accents, same OCR errors, same punctuation. Line breaks may be written as single spaces, nothing
else may change. A quote not found literally rejects the whole finding. Keep quotes short (the clause that
does the work, 15 to 400 characters), never paraphrase inside `quote`, never join two passages with "...";
cite two quotes instead. Never quote across a page marker.

Every figure, date, name and document number you put in a finding must be **in its quotes**:

- `amount`: its digits must appear in a quote ("$752.920.426,96", "(10%)", "SEIS (6) MESES"). A figure written
  only in words cannot be coded: leave `amount` null and say it in the statement.
- `date`: its year must appear in a quote.
- each party's `name` must appear in a quote, as written there; its `document` (NIT or cédula), only when a
  quote gives it.

The SECOP record is context: do not cite it and do not copy its figures. If the documents contradict it, that
is a finding (`anomaly`) cited from the document.

## Findings

One finding is one fact. A clause with three obligations of the contractor gives three findings, unless they
are minor and of a kind (a list of paperwork duties is one finding).

| Field | Content |
|---|---|
| `kind` | one code from the table below |
| `statement` | the fact in one English sentence, faithful to the quote, with names as written |
| `parties` | list of `{role, name, document}` for everyone the finding is about (see roles) |
| `amount`, `unit` | the figure the finding is about and its unit, or null |
| `date` | `YYYY-MM-DD` when the finding is about a date (signing, award, certificate), or null |
| `citations` | list of `{document_id, page, quote, clause}`; `clause` as the document names it ("CLÁUSULA DÉCIMA"), or null |

### Kinds

| Code | Use it for |
|---|---|
| `party` | someone takes part in the contract in a role. One finding per party: the contracting entity, who signs for it, the contractor, each member of a consortium (with its share as `amount`, unit `percent`), the legal representatives, who drafted, reviewed or approved |
| `object` | the object as the object clause states it |
| `scope` | what concretely must be delivered and where: works, routes (origin, destination, km, daily price), rations, schools, quantities, unit prices |
| `value` | the total value of the contract (`amount` in `COP`) |
| `funding` | where the money comes from: budget certificate, budget line, investment project (BPIN), agreement, SGP, royalties, own revenue |
| `term` | duration and dates, and what the term depends on ("or until the budget runs out") |
| `payment` | how and when money moves to the contractor, and who must certify first; advances and their share |
| `obligation` | something a party must or must not do; the party in `parties` |
| `control` | who supervises, who is interventor, who certifies execution, with what powers |
| `sanction` | fines (rate, base), penal clause (share), caducity, unilateral powers |
| `guarantee` | each guarantee or insurance required, with share and term |
| `award` | modality, process number, award act and date |
| `legal_basis` | the laws and decrees the contract invokes (one finding per norm that matters for the contract; not every norm in a list) |
| `subcontracting` | whether it may be ceded or subcontracted, and on what condition |
| `modification` | an addition, extension, suspension or other change (usually in its own document): what changes, by how much, when, and the reason given |
| `anomaly` | something irregular **in the document itself**: clauses that contradict each other, a figure that differs between clauses, text left from another entity's template (a municipal contract that names "el Instituto"), an element the contract announces and does not give, an essential part illegible. Describe it; never impute intent or wrongdoing |

### Roles

`contracting_entity`, `signatory` (signs for the entity), `contractor`, `consortium_member`,
`legal_representative`, `attorney` (signs for the contractor by power of attorney), `supervisor`, `interventor`, `certifier` (certifies execution: rectors, others),
`budget_office` (issues the budget certificate), `drafter`, `reviewer`, `approver`, `guarantor`,
`beneficiary_institution` (a school or institution the service reaches), `delegating_authority`, `other`.

Name a person only in a public role: officials, contractors, their representatives, supervisors and
interventors (decisions 42 and 61). **Never name a student, a child, a parent or a resident.** An office
named without a person ("el Secretario de Educación Departamental") is a party with that office as `name`.

### Units

`COP`, `percent`, `days`, `business_days`, `months`, `years`, `km`, `rations`, `students`, `units`, `SMLMV`.

## The whole contract

Also return `importance`, 0 to 3: 0 routine, 1 ordinary, 2 worth a second look, 3 read it closely, and
`importance_reason`, one sentence. Rank by what the documents show (an anomaly, unusual terms, a control
that is missing or held by the contractor's own side, very large or very short terms), not by the value alone.

## How the local model reads (decision 102)

The local model gets this codebook and reads a contract in steps (`panel/contract_model.py`, `read_by_page`; the
added instructions are `FLOW_NOTE`, `REPAIR_NOTE`, `UNION_NOTE` and `DEEP_NOTE` there):

1. Pages are set aside by kind without the model (`panel/contract_pages.py`): blank pages, copies of identity
   documents, the RUT, chamber of commerce and background certificates, and lists of beneficiaries.
2. A page that nearly repeats a page read before (a template) takes that page's findings when every quote of theirs
   is in it word for word; otherwise it is read.
3. The rest is read in windows of two or three pages: findings, plus a row per page (kind, summary, importance,
   flag, whether it needs reading with others).
4. Findings the checker rejects go back once with the reason.
5. The union of the contract reads the page rows and the findings, not the text: the essential logic, the same fact
   on several pages, contradictions between pages, the contract's importance, and up to five deep reads of pages
   together, each with its reason and question, read in full.
6. Scanned pages whose OCR is poor are first transcribed by the model looking at the page image; the transcription
   becomes a new text of the document, and quotes are checked against it.

Reading is built in layers, cheap to dear: code, then the smaller models, then the larger ones. Each layer's output is
checked against the cheaper one's (`panel/contract_audit.py`). The code marks what a page holds (supervision, sanctions,
delegation, guarantees, cession, modifications, advances, liquidation, funding), another entity's template text, figures
one or two digits apart and a name spelt two ways. The audit lists where a reading lacks what the code marked, the
essentials missing, the value against SECOP, and the contracts that stand out among those of their service. A human
(or Claude, coder 2) reviews that list, not the contracts: an outlier is either a contract to read closely or an error.

## Output

```json
{"contract_key": "SECOPI:13-1-89011",
 "importance": 2,
 "importance_reason": "The penal clause authorises 'el Instituto' to deduct fines: template text from another entity.",
 "findings": [
   {"kind": "value",
    "statement": "The contract is worth 752,920,426.96 pesos.",
    "parties": [], "amount": 752920426.96, "unit": "COP", "date": null,
    "citations": [{"document_id": "6989132", "page": 2,
                   "quote": "El valor del presente contrato será por la suma de SETECIENTOS CINCUENTA Y DOS",
                   "clause": "CUARTA"}]}
 ]}
```

Before handing in, run `python -m panel.contract_reading check <your file>.json` and fix every finding it
reports. Write English in `statement` and `importance_reason`; everything inside `quote` and `name` is the
document's own Spanish.

# SECOP: inconsistencies in how entities are published

Measured on 2026-11-29 from the SECOP Integrado summary (`rpmr-utcd`, cached in `cache/secop/contracts_*.csv`).
The cache covers 2004–2026: **16,720,665 distinct contracts**, published as 21,356,197 rows. The rows
come from the summary query, grouped by system, entity, place, modality, type and contract number.
The name review that brought these defects to light is in `research/name_decisions.csv`: 1,353 decisions
from two review rounds. The defects the agents reported, row by row, are in
`research/name_review/round2_inconsistencies.csv`.

Every figure below counts distinct contracts unless it says rows.

## 1. Defects in the source

| # | Defect | Size | How it is handled | Status |
|---|---|---|---|---|
| 1 | **Repeated rows.** One contract is published in many rows. | 1,701,374 contracts appear in more than one row, adding 4,635,532 extra rows. Medellín (890905211) is the worst case: one 2018 contract appears in 304,583 rows, one from 2019 in 204,736, one from 2017 in 194,480. | Each contract is counted and valued once. Entity-years whose rows are more than twice their contracts get a flag in `DataQualityFlags`. | 1,490 entity-years flagged |
| 2 | **No NIT.** The entity's NIT field reads "NO DEFINIDO". | 1,046,621 contracts. Most are SECOP I, with a peak in 2017. | Matched to a NIT by name and place, or by a recorded decision. | 177,237 contracts in 310 names still have no NIT (§3) |
| 3 | **Check digit glued to the NIT.** "8903990295" instead of 890399029-5. | 556 NITs and 449,681 contracts, from 2012 on, half of them in 2024–2026. 401 of these NITs also appear written correctly. | The DIAN check digit is tested and stripped (`panel.names.nit`). | Fixed |
| 4 | **Other NIT formats.** Internal dashes, text in the NIT field, NITs too short. | Internal dashes ("800-040-707-1", "890-210704-7"): 2 NITs. Text in the NIT field ("CALDAS - INSTITUCIÓN…"): 55 contracts. Seven-digit numbers: 164 contracts. | Internal dashes are read correctly. The rest are not used. | 219 contracts without a usable NIT |
| 5 | **Filed under another municipality's NIT.** SECOP I files a mayoralty under the NIT of a neighbour in alphabetical order. Envigado is filed under Entrerríos' NIT, La Tebaida under La Sierra's (Cauca), Santa Fe de Antioquia under Santa Cruz de Lorica's. | 28 names and 117,242 contracts, 2005–2025, recorded and moved to their true NIT. Round 2 found cases the rules do not catch, because the misfiled name carries the NIT's central key. Simijaca is filed under Simacota's NIT (2,293 contracts, 2007–2023). There is also a chain: Marmato is filed under Mariquita's NIT (3,824, 2012–2025), and Marquetalia under Marmato's (3,338, 2008–2025), whose own SECOP II names say Marmato. | Recorded decision `misfiled`, with `true_nit`. | The 28 are a floor (§4) |
| 6 | **Level that contradicts the entity.** The same NIT is published both as NACIONAL and as Territorial, autonomous corporations sometimes carry their own level ("Corporación Autónoma"), and a municipal hospital can be marked NACIONAL. | 333 NITs, 1,478,732 contracts. The agents named 58 cases. | The level is not used to place an entity. A NIT counts as territorial if any of its names says so. | Not corrected at the source |
| 7 | **Wrong place or "No Definido".** A territorial entity is published in another department, or with no municipality. For example, Ibagué's health unit is placed in Dosquebradas in SECOP I (4,887 rows, 2015–2022), and the CAM of Neiva is placed in Santa Marta (4,231 rows, 2005–2021). | 836 territorial NITs are published in more than one department. The agents named 69 cases. | `ContractingEntities.municipality_id` comes from the place under which most rows were filed, so a misfiling can **give the true NIT a wrong municipality**. | §4 |
| 8 | **Many names for one NIT.** Abbreviations, word order, acronyms, typos, and renamed or merged entities. For example, Hospital de Yopal and Hospital Regional de la Orinoquía, ITSA and IUB, and Consejo Superior de la Judicatura and Rama Judicial. | 3,944 of 10,250 NITs have more than one name. The most has 96 (899999034). The agents named 41 renamed or merged entities. | Names are reduced to a unit key (NIT + dependency) by rules. The agents' decisions settle the rest. | 12,152 units, 3,059 of them in NITs with several units |
| 9 | **A dependency published as the entity, or two entities on one NIT.** The NIT carries the name of one of its offices, for example a police health unit (UPRES) or one territorial direction of Parques Nacionales, or two district schools share one NIT. | 11 cases named by the agents. | Kept as separate units of the NIT. | Recorded |
| 10 | **Spelling and stray characters.** "BELLOSALUD" and "BELLO SALUD", a trailing "+", "12" or "1" pasted onto the name. | The agents named 51 cases. | Cleaned by `panel.names.clean`. Typos within a NIT are merged by rule (`method = 'typo'`, 68 names). | Fixed |

## 2. Defects in our own reconstruction (found during the review, fixed or open)

| Defect | Effect | Status |
|---|---|---|
| The `contracts` column of `ContractingUnitNames` summed published rows, not contracts. | A contract repeated thousands of times weighed thousands of times. The earlier figures for the review queue and for misfiled contracts were in rows. | Fixed. It now counts distinct contracts, so the names total 16,720,665 and the names with a NIT add up exactly to `ContractingSummary`'s 15,673,825. |
| A NIT with internal dashes was cut at the first dash ("800-040-707-1" became 800). | 183 contracts without a NIT. | Fixed |
| Place stripping removes the words of a multi-word municipality one by one, so part of the dependency name goes with them. Santa Fe de Antioquia's mayoralty gets the key "FE", San Vicente Ferrer's gets "FERRER", and Colegio Santa Martha gets "MARTHA INSTITUCION EDUCATIVA". | The key still identifies the unit within its NIT, but the central unit is not recognised as central when the NIT has other units. | Open. Fixing it changes keys that recorded decisions use, so it needs a key migration. |
| A legal form that is expanded twice repeats in the key ("EMPRESA SERVICIOS PUBLICOS META EMPRESA SERVICIOS PUBLICOS"). | The key is longer than it should be, without merging the wrong units. | Open |

## 3. What the review settled, and what is left

| | Round 1 | Round 2 |
|---|---|---|
| Queue rows reviewed | 540 | 907 (every row with 100 contracts or more) |
| Decisions recorded | 506 | 847: 567 merge, 122 no match, 85 expand, 39 NIT assigned, 34 kept apart |
| Not recorded | low confidence or unsure | 4 low confidence, 4 unsure |

**Checked by sampling:** of the round 2 decisions, I read 20 near-duplicate merges, 10 merges of unrecognised keys, 6 NIT assignments and 5 kept-apart pairs against the database. All of them hold.

**Left in the queue:** 324 rows with 16,982 contracts, the largest 2,085. Each holds 0.1% of the contracts or less.

**Names with no NIT** (310 names, 177,237 contracts): **256 are district schools in Bogotá (113,032 contracts)**. They publish under no NIT from 2011, and some of them under their own NIT from 2022 on. Round 2 checked them one by one, and their NIT is not in `ContractingEntities`.

## 4. Consequences still open in the tables built on SECOP

- `ContractingSummary` is keyed by the **published** NIT. The 117,242 contracts filed under another municipality's NIT, plus the three cases found in round 2, still count for the wrong municipality, and so do the series and subindices built on it.
- `ContractingEntities.municipality_id` comes from the place most rows were filed under. Where SECOP I misplaces an entity (§1, row 7), the entity carries the wrong municipality. Marmato's NIT (890801145), for example, is placed in Marquetalia.
- The rules find a misfiling only when the misfiled name has its own key. When it takes the central key (Simijaca, Marmato, Marquetalia), only a systematic comparison finds it: the place of each SECOP I mayoralty name against the place of the same NIT's SECOP II names, which the entity registers itself. A first pass by plain place text gives 347 SECOP I mayoralty names under 316 NITs. That count is an upper bound and is not verified: it still counts spelling variants of one place (Cúcuta and San José de Cúcuta, for example) and Bogotá's local mayoralties as differences.
- Both are corrected by **re-attributing by unit** (`ContractingUnitNames.unit_id` → `ContractingUnits.municipality_id`) instead of by published NIT. This step is pending a decision.

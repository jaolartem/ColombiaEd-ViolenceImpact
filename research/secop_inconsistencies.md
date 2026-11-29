# SECOP: inconsistencies in how entities are published

Measured on 2026-11-29 from the SECOP Integrado summary (`rpmr-utcd`, cached in `cache/secop/contracts_*.csv`).
The cache covers 2004–2026: **16,720,665 distinct contracts**, published as 21,356,197 rows. The rows
come from the summary query, grouped by system, entity, place, modality, type and contract number.
The name review that brought these defects to light is in `research/name_decisions.csv`: 1,772 decisions.
Two review rounds of the name queue made 1,353 of them. A systematic check of SECOP I places against SECOP II
registrations made 256, and three agent reviews of misfiled mayoralties and a lookup in the SGP payments registry made 163. The defects the agents
reported, row by row, are in `research/name_review/round2_inconsistencies.csv`.

Every figure below counts distinct contracts unless it says rows.

## 1. Defects in the source

| # | Defect | Size | How it is handled | Status |
|---|---|---|---|---|
| 1 | **Repeated rows.** One contract is published in many rows. | 1,701,374 contracts appear in more than one row, adding 4,635,532 extra rows. Medellín (890905211) is the worst case: one 2018 contract appears in 304,583 rows, one from 2019 in 204,736, one from 2017 in 194,480. | Each contract is counted and valued once. Entity-years whose rows are more than twice their contracts get a flag in `DataQualityFlags`. | 1,490 entity-years flagged |
| 2 | **No NIT.** The entity's NIT field reads "NO DEFINIDO". | 1,046,621 contracts. Most are SECOP I, with a peak in 2017. | Matched to a NIT by name and place, or by a recorded decision. | 177,237 contracts in 310 names still have no NIT (§3) |
| 3 | **Check digit glued to the NIT.** "8903990295" instead of 890399029-5. | 556 NITs and 449,681 contracts, from 2012 on, half of them in 2024–2026. 401 of these NITs also appear written correctly. | The DIAN check digit is tested and stripped (`panel.names.nit`). | Fixed |
| 4 | **Other NIT formats.** Internal dashes, text in the NIT field, NITs too short. | Internal dashes ("800-040-707-1", "890-210704-7"): 2 NITs. Text in the NIT field ("CALDAS - INSTITUCIÓN…"): 55 contracts. Seven-digit numbers: 164 contracts. | Internal dashes are read correctly. The rest are not used. | 219 contracts without a usable NIT |
| 5 | **Filed under another municipality's NIT.** SECOP I files a mayoralty under the NIT of a neighbour in alphabetical order: Pasto under Pasca's NIT, Duitama under Dosquebradas', Los Santos under Los Patios', La Celia under La Ceja's, Jamundí under Jambaló's, Nóvita under Norcasia's. Some are chains, like Marmato under Mariquita's NIT and Marquetalia under Marmato's. SECOP II does not repeat the error: there each entity registers itself. | **447 names published under 433 NITs, with 1,461,573 contracts, 2005–2025**, now counted at their true NIT (448 `misfiled` decisions). Found by three means. The rules catch a name whose head names another place (28 names). A check of each SECOP I mayoralty name's place against where the same NIT registers itself in SECOP II catches 256 more. Three agent reviews settle the rest. In the last one, each municipality's NIT is read in the MinSalud SGP payments registry (datos.gov.co) or Función Pública's entity lists, with the check digit verified where the source writes it. The last five come straight from that registry. Twenty-two of these NITs never appear in SECOP, because SECOP I always filed that mayoralty under a neighbour's NIT. | Recorded decision `misfiled`, with `true_nit`. It applies by key, or by name and place when the misfiled name shares the NIT's central key. | No NIT carries mayoralties of two municipalities (§4) |
| 6 | **Level that contradicts the entity.** The same NIT is published both as NACIONAL and as Territorial, autonomous corporations sometimes carry their own level ("Corporación Autónoma"), and a municipal hospital can be marked NACIONAL. | 333 NITs, 1,478,732 contracts. The agents named 58 cases. | The level is not used to place an entity. A NIT counts as territorial if any of its names says so. | Not corrected at the source |
| 7 | **Wrong place or "No Definido".** A territorial entity is published in another department, or with no municipality. For example, Ibagué's health unit is placed in Dosquebradas in SECOP I (4,887 rows, 2015–2022), and the CAM of Neiva is placed in Santa Marta (4,231 rows, 2005–2021). | 836 territorial NITs are published in more than one department. The agents named 69 cases. | Each entity is placed in the municipality with the most contracts among its rows that name one, counted after the rows are attributed by unit (§4). A wrong place on a few rows does not move the entity. | Placed |
| 8 | **Many names for one NIT.** Abbreviations, word order, acronyms, typos, and renamed or merged entities. For example, Hospital de Yopal and Hospital Regional de la Orinoquía, ITSA and IUB, and Consejo Superior de la Judicatura and Rama Judicial. | 3,944 of 10,250 NITs have more than one name. The most has 96 (899999034). The agents named 41 renamed or merged entities. | Names are reduced to a unit key (NIT + dependency) by rules. The agents' decisions settle the rest. | 12,152 units, 3,059 of them in NITs with several units |
| 9 | **A dependency published as the entity, or two entities on one NIT.** The NIT carries the name of one of its offices, for example a police health unit (UPRES) or one territorial direction of Parques Nacionales, or two district schools share one NIT. | 11 cases named by the agents. | Kept as separate units of the NIT. | Recorded |
| 10 | **Spelling and stray characters.** "BELLOSALUD" and "BELLO SALUD", a trailing "+", "12" or "1" pasted onto the name. | The agents named 51 cases. | Cleaned by `panel.names.clean`. Typos within a NIT are merged by rule (`method = 'typo'`, 68 names). | Fixed |

## 2. Defects in our own reconstruction (found during the review, fixed or open)

| Defect | Effect | Status |
|---|---|---|
| The `contracts` column of `ContractingUnitNames` summed published rows, not contracts. | A contract repeated thousands of times weighed thousands of times. The earlier figures for the review queue and for misfiled contracts were in rows. | Fixed. It now counts distinct contracts, so the names total 16,720,665 and the names with a NIT add up exactly to `ContractingSummary`'s 15,673,825. |
| An entity's municipality came from its most-filed name alone. | When that name said "No Definido", the entity had no municipality: Bogotá's own NIT (899999061, 513,520 contracts) and the health subnetworks among them, 1,198,600 contracts in all. A misfiled name with more rows than the owner's put the true NIT in another municipality (Marmato's NIT was placed in Marquetalia). | Fixed (§4) |
| A NIT with internal dashes was cut at the first dash ("800-040-707-1" became 800). | 183 contracts without a NIT. | Fixed |
| Place stripping removes the words of a multi-word municipality one by one, so part of the dependency name goes with them. Santa Fe de Antioquia's mayoralty gets the key "FE", San Vicente Ferrer's gets "FERRER", and Colegio Santa Martha gets "MARTHA INSTITUCION EDUCATIVA". | The key still identifies the unit within its NIT, but the central unit is not recognised as central when the NIT has other units. | Open. Fixing it changes keys that recorded decisions use, so it needs a key migration. |
| A legal form that is expanded twice repeats in the key ("EMPRESA SERVICIOS PUBLICOS META EMPRESA SERVICIOS PUBLICOS"). | The key is longer than it should be, without merging the wrong units. | Open |

## 3. What the review settled, and what is left

| | Round 1 | Round 2 |
|---|---|---|
| Queue rows reviewed | 540 | 907 (every row with 100 contracts or more) |
| Decisions recorded | 506 | 847: 567 merge, 122 no match, 85 expand, 39 NIT assigned, 34 kept apart |
| Not recorded | low confidence or unsure | 4 low confidence, 4 unsure |

**Checked by sampling:** of the round 2 decisions, I read 20 near-duplicate merges, 10 merges of unrecognised keys, 6 NIT assignments and 5 kept-apart pairs against the database. All of them hold. Of the 256 misfilings found by the SECOP II check, I read 10 at random: in all of them the true NIT registers itself in SECOP II as that municipality's mayoralty.

**Left in the queue:** 323 rows with 16,959 contracts, the largest 2,085. Each holds 0.1% of the contracts or less.

**Names with no NIT** (310 names, 177,237 contracts): **256 are district schools in Bogotá (113,032 contracts)**. They publish under no NIT from 2011, and some of them under their own NIT from 2022 on. Round 2 checked them one by one, and their NIT is not in `ContractingEntities`.

## 4. Contracts counted by unit, not by published NIT

`panel.secop` attributes each contract to the NIT of the contracting unit its published name belongs to
(`ContractingUnitNames` → `ContractingUnits.entity_nit`). It places each entity in the municipality with
the most contracts among its rows that name one. So the pipeline runs `panel.secop`, then
`panel.names entities`, then `panel.secop` again.

| | By published NIT | By unit |
|---|---|---|
| Contracts with an entity | 15,673,825 | 16,547,553 (the 869,603 published with no NIT and given one by name and place, or by decision, come in) |
| Contracts placed in a municipality | 14,475,225 | 16,526,720 |
| Contracts with no municipality | 1,198,600 (Bogotá's own NIT, 899999061, had none, because its most-filed name says "No Definido") | 20,833 |
| Value placed in a municipality | 1,840.0 trillion pesos | 2,275.2 trillion pesos |

Against counting by published NIT, **475 of 1,108 municipalities change their contract total for 2004–2026 by
20% or more**: 169 lose and 306 gain. In 280 of them the change is 50% or more, and 8,416 of 20,740
municipality-years change by 20% or more. Seven municipalities that showed no contract now have them.
Others had shown another municipality's contracts as their own, and keep about half of that or less:
San Carlos de Guaroa keeps 6,923 of 14,393, San Gil 13,709 of 28,067, Génova 5,889 of 11,610, and Santiago 3,886 of 8,328.

**What is left:**
- **No NIT** carries mayoralties of two municipalities. The check still flags one NIT, Zapatoca (890204138), but
  only because one of its names is published with Bucaramanga as its place; it is the same municipality.
- 12 of the 1,123 municipalities have no contract attributed to them. All 12 are areas with no municipal government (ANM) in Amazonas, Guainía and Vaupés. Bajo Baudó, Río Iró and Unión Panamericana published with no NIT, and now have their own NITs from the SGP registry.
- 49 entities have no municipality (20,833 contracts): regional offices of national entities named after a whole
  department or region (ESAP Territorial Caldas, Departamento de Policía Guajira, Fiscalía Regional Caribe). They
  stay unplaced (decision 73). Entities whose rows name a department but no municipality are placed in Bogotá when
  the department is the Distrito Capital, or in the one municipality of that department their names name
  (`panel.secop.place_by_department`; a person's name, such as Bolívar or Sucre, counts only after
  "municipio de"). That rule places 52 entities.
- `MunicipalSeries` and `SubIndices` are rebuilt on these tables (`panel.analysis.series`).

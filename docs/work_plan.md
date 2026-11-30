# Work plan: from the path laid down to the path walked

Approved by the researcher on 2026-11-30 and extended on 2026-11-30 with decisions 86–93 (proposals P20–P27, from a
full reading of Lozano Ayala, 2008, *Aspectos sobre política pública*). The Spanish originals are in the shared
project folder, `entregas\`.

The core of the model comes from Lozano Ayala (2008) (decision 93): the objective as a desired state with assigned
resources, the typology of objectives, the principle of symmetry, the space of controversy with its venues, the
matrix of contracts and the trajectory maps. The project's own contribution is the scale, the question of violence,
the nested design, coding the normative force, the chain of derivation and the crossing with public registers.

## Order of work

1. **Close the previous plan** (section 0), in the background.
2. **Apply the model of decisions 86–93** (section 1b) before any provision is coded.
3. **Run phase N**, the normative logic (section 3), school feeding first.
4. **From the promise to the contract**, the formal against the real network (P13), the index of contracting logics
   (P8), councils and Congress (P5–P7).
5. **The deliverables as trajectory maps** (section 6).

## 0. Closing the previous plan

| Piece | State |
|---|---|
| B1, typed tables | SECOP II contracts loading; processes, bidders, events and fines loaded |
| B1, raw download | SECOP Integrado (`rpmr-utcd`) complete, 23,131,764 rows; move E: to I: once the backup session is told |
| B2–B5, E | The chain runs once the contracts are loaded: parties → secop → oversight → politics → influence → phase E |
| B1b | SECOP I evidence copies running |
| Record | Decisions up to 93 in the database; inconsistencies document and dictionary after the chain |
| Portfolio | Replaced by the trajectory maps (section 6) |

## Phase N, state

| Step | State |
|---|---|
| N2, N2b (model) | Applied: decisions 85 to 92 in `State_Action` |
| N3, N3b (inventories) | 162 norms (137 verified), 34 discussion documents, 44 gaps |
| N4 (texts) | 137 norms, 15,133 provisions, 328 amendments; CONPES and plan bases in parts; rulings split by their RESUELVE |
| Discussion documents | 34 loaded with 19 venues and 40 norm links; 20 with text, 14 gaps (subscription site or the server refused) |
| N5 (coding) | School feeding: 666 provisions in 27 batches, coded by the assistant; the other paths follow |

## Context

The previous plan (SECOP in depth, displacement, the control bodies, phase E) is almost done. What it built is
**the path walked**: who contracts, who signs, who supervises, what is bought and who keeps the money. Still missing
is **the path laid down**: the normative logic that sets where the money goes, who is responsible and under what
rules. The researcher asks for it as the base of the analysis. Decision 68 (P12) already decided it, but it was never
carried out: the E2 inventory found the `State_Action` schema empty.

## 1. The model

The unit is the **provision**: an article, a paragraph or a numeral of a norm. Four things are coded on the literal
text of each one:

| What | Question it answers | Table |
|---|---|---|
| **Objective** | What future state is sought? | `Objectives`, typed by the seven kinds of change of the researcher's thesis, after Lozano Ayala (2008): coverage, financing criteria, definitions, intervention instruments, processes, responsibles, times and deadlines |
| **Resource** | What is put in to reach it, how much, from whom to whom? | `Resources`: money, staff, time, authority, information, infrastructure |
| **Responsible** | Which concrete entity must do it, how far, and where does another's begin? | `Responsibilities` → `StateEntities` |
| **Problem** (optional) | What uncomfortable fact does the norm want to solve, and how does it explain it? | `Problems` |

The connections make the formal network:
- objective ↔ resource (`ObjectiveResources`);
- responsible ↔ objective (`ResponsibilityObjectives`);
- objective ↔ problem (`ObjectiveProblems`).

Every coding carries its **literal excerpt** (`NormExcerpts`) and **who coded it** (`Coders`: the researcher or the
assistant), so the agreement between the two can be measured.

**The problem is not the centre.** The centre is the researcher's definition: an objective is a desired future state
**to which a resource is assigned**, either money or a specific and concrete responsible entity.

### What the model needs for that definition (decision 85, which replaces 82)

1. **Each provision's normative force** (new table `ExcerptForces`). An excerpt can carry several:

   | Force | What it does | How it is read |
   |---|---|---|
   | assigns money | puts in resources | makes an objective |
   | assigns a responsible | names who answers | makes an objective |
   | assigns another resource | staff, time, authority, information, infrastructure | makes an objective |
   | removes or reassigns | takes away resources, or changes the responsible | makes an objective, because it changes the path |
   | sets a route or procedure | creates or orders a route, with its responsibles | makes an objective when the route has responsibles; the responsible of each step is coded |
   | creates or tasks a committee **with** responsibilities | the committee answers for something | **it is a responsible**, flagged for close follow-up because committees tend to cause internal friction and competing competences |
   | creates a space for discussion **without** responsibilities | the matter is talked about, but no one answers for it legally | recorded apart; does not make an objective |
   | defines | sets what something is: who counts as a beneficiary, what counts as the problem, what a service is | **central**: shows how the logic of the State is structured and, with the discussion below, which actors imposed their definition |
   | programmatic or desirable | states an aim with no resource and no responsible | recorded apart, as an aspiration |

2. **Each objective's status** (view `ObjectiveStatus`): *effective* if it has at least one resource, one
   responsible, or a route with responsibles; *aspirational* if it has none. Computed, never typed by hand.
3. **The norm levels still missing** from `NormTypes`:
   - departmental ordinances and agreements;
   - municipal agreements: executive acts ruling on public-policy matters beyond a secretariat or the certified entity;
   - technical norms and guidelines, such as the technical and administrative guidelines of school feeding.

   Also a `committee` class in `EntityKinds`.
4. **The paths** (catalogue `PolicyPaths`, with `NormPaths` and `Objectives.path_id`) come out of the reading; they
   are not fixed beforehand (decision 59, an inductive hypothesis). Reading starts with the school services already
   in the contracts (feeding, transport, buildings), plus the financing and the contracting regime that move them.
   Every new path that appears enters the catalogue with the norm where it appeared.
5. **How each objective cascades down** (`ObjectiveDerivations`): child objective ← parent objective, with the norm
   that carries it from the nation to the department, the municipality and the school.
6. **The programmatic line over time** has two parts.
   - **What was decided**, the norms: the government that issued each one (`Norms.government_id`), what it amended,
     repealed or regulated (`NormAmendments`), and the kind of change it introduced (objective type).
   - **What was discussed:**
     - debates in the Senate, the Chamber, the departmental assemblies and the municipal councils;
     - academic and technical discussion: studies, evaluations, documents of guilds and agencies;
     - specialised press, or specials of high social impact (not every news item).

   What was discussed enters through a model parallel to the norms:

   | Table | What it holds |
   |---|---|
   | `DiscourseDocuments` | The document: kind (debate, session, study, evaluation, press special), venue, date, source and hash |
   | `DiscourseSpeakers` | Who speaks, joined to `Parties` or `PublicOffices` when it is the same person |
   | `DiscourseExcerpts` | What was said, coded with the same categories as the norms (the definition, objective, resource or responsible it proposed) and with its stance |
   | `DiscourseNormLinks` | Which discussion preceded which norm |

   This shows which actor proposed which definition and whether it reached the norm: influence over stateness.
   Debates are read following P17–P19 (decisions 70–72): a local language model makes the first selection, and the
   researcher and the assistant review what it discards. Until that model is chosen, the documents are loaded and the
   cases' documents are coded by hand.

7. **Plans, the axis of the Colombian State's decision structure.** The programmatic part crystallises in plans: they
   are the centre of the discussion and the bridge to the money.

   | Link | What it is | Open source |
   |---|---|---|
   | National Development Plan | Each government's law and bases (2002-2006 to 2022-2026), with its multi-year investment plan and sector goals | Senate, DNP |
   | CONPES documents | Policy (school feeding, for example) and the yearly SGP distribution for education and school feeding | DNP |
   | Sector plans | Ten-year education plans (2006-2016, 2016-2026) and sector plans | MEN |
   | Departmental and municipal development plans | Approved by ordinance or agreement, with their multi-year plan and goals | The entities; read in the case municipalities |
   | Budget | Yearly law and decree, the medium-term fiscal framework, and municipal execution (`MunicipalSpending`, `Cuipo*`, already loaded) | Finance Ministry, CUIPO |
   | Investment project | BPIN code, with its entity, sector and source (royalties through the OCAD) | DNP, Mapa de Inversiones |
   | Annual Acquisition Plan | What each entity says it will buy | SECOP II |
   | Contract | What was actually contracted | SECOP (loaded) |

   In the model:
   - Plans and CONPES already have types in `NormTypes` (`development_plan`, `conpes`, `sector_plan`) and are split
     and coded like any norm.
   - Their goals go in a new table, `ObjectiveIndicators`: indicator, baseline, target, unit and year.
   - The step from promise to contract uses three new tables:
     - `InvestmentProjects` (BPIN, with the plan objective it answers to);
     - `ProjectContracts` (project ↔ contract, from DNP-ProyectosContratos `uwns-mbwd` and the SECOP I BPIN);
     - `AcquisitionPlans` (what the Annual Acquisition Plan promised against what was contracted).

   The decision structure itself is modelled as entities with responsibilities, when a norm gives them some (CONPES,
   CONFIS, the royalties OCAD, the territorial planning councils, the school-feeding committees), so that it shows
   which body decides what, who sits on it, and where it crosses another.

## 1b. After Lozano (2008): decisions 86–93

| Decision | What it adds | Where |
|---|---|---|
| 86 (P20) | A force of its own: the provision **sanctions or controls**; it makes an objective when it names who does | `ExcerptForces`, `DiscourseExcerptForces` |
| 87 (P21) | The network goes down to the **organisational unit** (a directorate inside a ministry), with its literal functional profile; each responsibility has its **kind of action** (execute, coordinate, finance, control or oversee, resolve complaints); the **relations** a provision sets between entities | `StateEntities.parent_entity_id`, `functional_profile`, `source_provision_id`; `Responsibilities.action_type`; `EntityRelations`; view `CommitteeFollowUp` |
| 88 (P22) | Each objective's **target population** (with the definition that fixes who belongs, and gender when the norm distinguishes) and **territorial scope** | `ObjectivePopulations`, `Objectives.territorial_scope` |
| 89 (P23) | The **space of controversy**: the venue with its nature, branch, location and profile; who took part; the interest group each speaker represents; the **outcome** of each proposal (reached the norm, negotiated, neutralised) | `DiscourseVenues`, `DiscourseParticipants`, `DiscourseSpeakers.interest_group`, `DiscourseExcerptCodings.outcome` |
| 90 (P24) | The whole **problem**: consequences, expected impacts, proposed solution, stage (design or implementation), implementation type and who must solve it | `Problems` |
| 91 (P25) | Each **investment project year by year** (unit, amount, funding sources, beneficiaries, scope, objectives, results, progress and limits) and each **goal's observed value** year by year | `InvestmentProjectYears`, `InvestmentProjectFunding`, `ObjectiveIndicatorValues` |
| 92 (P26) | **Court rulings** enter as norms through their orders; **State documents that are not norms** (management reports, diagnoses, booklets, manuals, guides) are recorded with their place of production | `Norms` (type `ruling`), `StateDocuments` |
| 93 (P27) | The register and the articles **cite Lozano Ayala (2008)** for what is his | `Research_Design.Decisions` (7, 33, 68, 70, 85 carry the citation) |

The codebook (`research/norms/coding/codebook.md`) and the loader (`panel/norm_coding.py`) carry all of it; the
loader rejects whole any excerpt that is not literal or uses a code outside its catalogue.

## 2. The requests from the Claude.ai project

| Request or proposal | Status | What is left |
|---|---|---|
| E1, who proposed each decision | Delivered (R1–R10) | Nothing |
| E2, inventory of State action | Delivered (R11, R21) | Its purpose was to prepare P12, which runs in phase N |
| E3 | Cancelled | — |
| E4–E7, computing environment and migration | Delivered and committed by the other session | The E5 speed test (llama-bench) waits for a download authorisation; it blocks the choice of the local model |
| P5 (62), councils by party and their stance towards the mayor from 2018 | Confirmed, was **outside the plan** | Phase B5b |
| P6 (63), votes of senators and representatives by municipality | Confirmed, was **outside the plan** | Phase B5b; open data has only 2018 (`vkjr-c6fe`, `75f2-fe2s`) |
| P7 (64), local first, Congress after | Confirmed | Orders B5b |
| P12 (68), legal analysis at three levels | Confirmed, **not carried out** | Phase N |
| P13, formal network against the real one | **Confirmed by the researcher, 2026-11-30** | Decision 83; runs in N7 and feeds the municipal map |
| P8, index of contracting logics | **Confirmed by the researcher, 2026-11-30** | Decision 84; runs in step 3b and feeds the execution lane |
| P17–P19 (70–72), reading debates with a local model | Confirmed | They are the discussion half of the programmatic line (1.6) |
| Decision 82, the normative logic | Recorded | Corrected by the researcher; replaced by decision 85 |
| The researcher's thesis | Not in `literatura\` | To be placed there; its typology is already loaded and the method follows it |

## 3. Phase N, the normative logic

- **N2, model.** The DDL of section 1 goes into `Tables_and_relations.sql` and the database. Everything that exists
  in `State_Action` is reused; the new catalogue entries are minimal.
- **N3, national inventory by path, plans first:**
  1. the six National Development Plans, with their bases and multi-year plans;
  2. the CONPES on education and school feeding, and the SGP distribution CONPES;
  3. the ten-year education plans;
  4. the norms of each path.

  Agents with web search work one path each, on official sources only: the Senate's document base, Funcion Publica's
  Gestor Normativo, the Imprenta Nacional, the DNP's CONPES and the resolutions of the school-feeding unit
  (Alimentos para Aprender). Each norm is returned with its type, number, date, issuer, title, official URL, what
  amends or regulates it, and why it is in. Output: `research/norms/inventory.csv`, with a sample checked against the
  source. What is not open stays a gap and is not bought (ICONTEC technical norms such as NTC 4595; SUIN-Juriscol if
  it still does not answer).
- **N3b, inventory of what was discussed by path.** Output: `research/norms/discourse_inventory.csv`. It covers:
  - debates on each path's laws in the Gaceta del Congreso;
  - DNP and MEN evaluations;
  - Comptroller and Procurator reports on school feeding and transport;
  - academic studies already in `literatura\`;
  - high-impact press specials.

  Assemblies and councils are read only in the case municipalities.
- **N4, texts.** A new module, `panel/norms.py`:
  - downloads each norm's official text at one request a second;
  - splits it into articles, paragraphs and numerals;
  - loads `Norms`, `NormProvisions`, `NormIssuers` and `NormAmendments`, using the Senate's validity notes;
  - reuses `panel/load_db.load` and the hash-and-capture pattern of `panel/evidence.py`.
- **N5, coding:**
  - the provisions that touch each path are filtered;
  - agents, as the assistant coder, code every excerpt of norms and discussion documents with the same categories:
    force, definition, objective and its type, resource, responsible, route and committee, entity events and, where
    it applies, the problem; in discussion documents also the speaker and stance;
  - the researcher reviews a random sample of computed size (as in P19), and agreement is measured;
  - every excerpt must be found literally in its provision before it is loaded.
- **N6, programmatic line and cascade:**
  - a view by path and government built from the development plans (2003, 2007, 2011, 2015, 2019, 2023) and each
    path's norms;
  - ordinances and municipal agreements read only for the case municipalities, since there is no central source;
  - open technical norms (the school-feeding guidelines).
- **N7, formal and real networks (P13):**
  - join `StateEntities` to `ContractingEntities` and `ContractingUnits` by NIT;
  - compare who had to answer with who ordered the spending, signed, supervised and carried out.

## 3b. Index of contracting logics (P8)

`RelationsAndConclusions.ContractFlags` has one row per school-service contract (SECOP I and II), with 0/1 flags:
- direct award;
- a single bidder;
- a short publication period;
- additions to value or term;
- a sanctioned contractor (SIRI or SECOP fines);
- reciprocal interventoria;
- a misfiled mayoralty;
- a contractor who donated to the municipality's campaign.

The municipal-year index is the share of contracts carrying each flag. Continuous measures stay as z within peer
group (decision 47), and what SECOP I cannot measure is blank, not zero.

## 4. B5b, councils and Congress (P5–P7)

- Inventory of council results by municipality and of the parties' declared stance towards the mayor (opposition
  statute, 2018), from the Registraduria and the CNE.
- Votes for Congress by municipality (only 2018 in open data).
- Gaps are recorded as gaps.
- Local structure first, Congress after.

## 5. Still running in the background

These do not depend on phase N:
- the SECOP II contracts load;
- the `rpmr-utcd` download and the SECOP I chain;
- phase E;
- the evidence copies;
- the dictionary.

## 6. Deliverables: trajectory maps

Each deliverable answers, for someone with no training in public-policy analysis or in data systems, these
questions in order:
1. What problem was to be solved, and who defined it that way?
2. What was discussed, and who pushed each idea?
3. What was planned, decided and promised? Development plans, CONPES and norms; effective objectives against
   aspirations, goals with their indicators, and what changed from one government to the next.
4. With what money, and where did it come from? From the multi-year plan and the SGP distribution to the budget, the
   investment project and the acquisition plan.
5. Who had to do it, and by what route? Responsibles, procedures and committees, and where they clash.
6. Who actually did it, and with whom? Contracts, contractors, P8 flags, influence groups.
7. Who watched, and what did they find? Interventoria, sanctions, fiscal and criminal proceedings, convictions.
8. What was the result? Coverage, enrolment, dropout, Saber 11 takers and scores.
9. How did it relate to violence? Violence index, high-confidence displacement and armed events in the same place and
   time, read as a co-occurrence the case must explain, not as a cause.

Everything comes from the database, and every figure links to its source: the norm article, the SECOP contract, the
decision on record.

**Level 1, the national map of each path** (school feeding first, then transport and buildings). It is a 2002–2026
timeline with governments shaded and one lane per question:

| Lane | What it shows | Source |
|---|---|---|
| The discussion | Debates, studies and press specials before each change, and who proposed what | `DiscourseDocuments`, `DiscourseExcerpts` |
| The plan and the norm | Each development plan and CONPES as a block of its government, with its goals; above them the normative milestones (what changed the path, what was defined, the kind of change); programmatic statements and discussion spaces in grey | Phase N |
| The money | Planned (multi-year plan, SGP distribution), budgeted and executed, passed through investment projects, and contracted, year by year | Phase N, `MunicipalSpending`, `InvestmentProjects`, `ContractingSummary`, `SchoolServiceContracts` |
| The responsible | Who answered at each moment (school feeding moved from the ICBF to the MEN, then to the school-feeding unit), and how many certified entities | Phase N, `EducationAuthority` |
| The execution | How contracts were awarded and how concentrated the money is | `SecopContracts`, `SecopProcesses`, `ContractFlags`, `InfluenceGroups` |
| The control | Sanctions, fiscal and criminal proceedings, conviction rate | `Sanctions`, `ProceedingOutcomes`, `ImpunityRates` |
| The result | Coverage, enrolment, dropout, Saber 11 | `MunicipalScores`, `EnrolmentAndDropout`, `TrendAlerts` |
| The violence | Violence index, high-confidence displacement, armed events | `FinalViolenceIndex`, `DisplacementAgreement`, `ViolenceEvents` |

Clicking a milestone shows the literal article, its force and its source.

**Level 2, the map of a municipality.** In the first round, up to ten municipalities chosen by the data: those that
raise the most alerts at once (trend break, high-confidence displacement, misfiled mayoralty, P8 flags). The list and
the reason for each are written down. The map sets side by side:
- the path laid down: who had to contract, according to the norm and the certification;
- the path walked: who contracted, with whom, and whether those contractors repeat or donated to campaigns.

Above both go the alerts.

**Form:**
- short sentences, no unexplained acronyms, and a glossary on the page;
- one idea per lane, the same palette in every map;
- a self-contained web page that can be printed: `docs/reports/trajectory/`, with its data built by
  `panel/analysis/trajectory.py`;
- published as a private page ready to share, replacing the current portfolio.

## Verification

- **N2:** the new tables and views exist; `ObjectiveStatus` gives effective or aspirational on test rows inside a
  rolled-back transaction.
- **N3:** an inventory sample checked against the official URL; no norm without a source.
- **N4:** each norm's article count matches the source; every amendment points to provisions that exist.
- **N5:**
  - every excerpt is literally inside its provision;
  - researcher–assistant agreement measured on the sample;
  - every committee coded as responsible has coded responsibilities and is flagged; discussion spaces are never
    responsible.
- **N6:** the view by path and government adds up to the tables; every derived objective has its parent.
- **Record:** new decisions carry their number and `proposed_by`; nothing is coded without its excerpt.
- **Trajectory maps:**
  - every figure matches a database query;
  - every milestone opens its article and source;
  - the page runs in the browser with no console errors;
  - a non-specialist (judged by the researcher) understands the school-feeding path without a separate explanation.

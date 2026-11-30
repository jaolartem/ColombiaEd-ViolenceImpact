# Codebook for the normative logic (decisions 85–92)

The model follows Lozano Ayala (2008), *Aspectos sobre política pública* (decision 93): the objective as a desired
state with assigned resources, the typology of objectives, the network of organisational units and the space of
controversy.

The unit is the **provision**: one article of a norm read with its paragraphs, one part of a CONPES or plan base,
or one order (`Resuelve ...`) of a court ruling. A ruling's orders are coded exactly like articles; its reasoning
parts are coded only when they define something or name a problem. Each coder reads a batch file
(`<path>_batchNN.csv`: `provision_id, norm_type, number, year, title, label, text`) and returns one JSON array, one
object per provision that says something, nothing for provisions that only repeal, renumber or announce publication.

## The rule that cannot bend

Every coding hangs on an **excerpt copied character for character** from the provision's `text`: same accents,
same punctuation, same spacing and line breaks. An excerpt not found literally is rejected at load time. Keep
excerpts short (the clause that does the work, usually one sentence, never across a line break if you can avoid
it), never paraphrase inside `text`, never join two passages with "...".

## What to code on each excerpt

| Field | When | Values |
|---|---|---|
| `forces` | always, one or more | see below |
| `definition` | the excerpt fixes what something is | `{term, meaning}` — meaning in English, faithful |
| `objective` | the excerpt sets a desired future state | `{statement, type, path, horizon_year, territorial_scope, populations, indicators}` |
| `resources` | something is put to work | list of `{type, description, amount, unit, from_entity, from_kind, from_level, to_entity, to_kind, to_level}` |
| `responsibilities` | a concrete entity or unit must do something | list of `{entity, kind, level, parent_entity, functional_profile, action_type, action, scope, boundary}` |
| `entity_relations` | the provision sets a relation between two entities or units | list of `{from_entity, from_kind, from_level, to_entity, to_kind, to_level, relation}` |
| `entity_events` | an entity is created, abolished, merged, renamed, certified, decertified, or given a function | list of `{entity, kind, level, event}` |
| `problem` | the norm names an uncomfortable fact it wants to fix | `{fact, explanation, consequences, expected_impacts, proposed_solution, stage, implementation_type, responsible_entity, responsible_kind, responsible_level}` |

### Forces

| Code | Use it when |
|---|---|
| `assigns_money` | the excerpt puts money: a share, an amount, a fund, a budget line, a distribution rule |
| `assigns_responsible` | it names who must do something |
| `assigns_other_resource` | staff, time, authority, information system, infrastructure |
| `removes_or_reassigns` | it takes resources away or moves a function to another entity |
| `sets_route` | it creates or orders a procedure **with responsibles for its steps** (code those responsibles) |
| `committee_with_responsibilities` | it creates or tasks a committee, council or board that **answers for something**; code it as a responsibility with `kind = committee` and code its relations |
| `discussion_space` | it creates a space to discuss or coordinate **without** anyone answering for a result; never code a responsibility for it |
| `defines` | it fixes what something is: who is a beneficiary, what the service is, what counts as the problem. Central: always add the `definition` |
| `programmatic` | it states an aim with no resource, no responsible and no route |
| `sanctions_or_controls` | it sets a sanction, inspection, surveillance or control over whoever does not comply; code who sanctions or controls as a responsibility with `action_type = control_or_oversee` |

An objective is **effective** when its excerpt (or the same provision) gives it a resource, a responsible or a
route with responsibles; otherwise it is aspirational. Do not decide this: code what is there; the view computes it.

### Objective

- `type`: `coverage`, `financing_criteria`, `definitions`, `intervention_instruments`, `processes`, `responsibles`,
  `times_and_deadlines` — the change the objective introduces.
- `path`: `school_feeding`, `school_transport`, `school_buildings`, `education_financing`, `contracting_regime`,
  `control`, `planning`, `decision_bodies`, `food_safety`, `ethnic_differential`. A path not in the list: its code in
  snake_case English, and why in `note`.
- `territorial_scope`: `national`, `departmental`, `municipal`, `rural`, `urban`, `school`, or `null`.
- `populations`: list of `{group, definition_term, gender}` — `group` a short English name of the population as the
  norm fixes it ("enrolled students in official schools", "ethnic communities"); `definition_term` the `term` of a
  definition coded in the same provision when that definition fixes who belongs; `gender` `women`, `men` or `all`
  only when the norm distinguishes.
- `indicators` (plans, CONPES): `{indicator, baseline, baseline_year, target, target_year, unit}`, numbers as
  numbers, `null` when absent.

### Responsibilities and the network of units

- Name the entity as the norm names it, in its full official Spanish name ("Ministerio de Educación Nacional",
  "Unidad Administrativa Especial de Alimentación Escolar – Alimentos para Aprender"); generic actors by the
  generic Spanish name the norm uses ("entidades territoriales certificadas en educación", "rector del
  establecimiento educativo").
- A **unit inside an entity** (a directorate, an office, a sub-directorate) is named as the unit, with
  `parent_entity` set to its entity; add `functional_profile` with the unit's functions copied literally when the
  provision gives them.
- `action_type`: `execute`, `coordinate`, `finance`, `control_or_oversee`, `resolve_complaints`.
- `relation` (entity_relations): `coordinates`, `reports_to`, `finances`, `supervises`, `delegates_to`; from the
  one who acts to the one acted on ("the committee coordinates the secretariat": from committee to secretariat).
- Kinds: `presidency, ministry, administrative_department, agency, governorship, mayoralty, education_secretariat,
  school, court, congress, control_body, security_force, transitional_justice, committee, territorial_council, ethnic_authority`
  (`territorial_council`: departmental assemblies and municipal or district councils; `ethnic_authority`:
  indigenous reserves and authorities, Afro-Colombian community councils; "la Nación" and "Gobierno Nacional":
  `presidency`). Levels: `national,
  departmental, municipal, school`.

Conventions settled while coding school feeding:
- "entidades territoriales certificadas en educación": `education_secretariat`, `departmental`; "entidades
  territoriales" alone: `mayoralty`/`municipal` or `governorship`/`departmental` as the provision makes clear.
- Health or agriculture secretariats: the kind of their government (`governorship` or `mayoralty`).
- Private actors (operators, suppliers, holders of a registration) have no entity kind: code the force and the
  definition, with a note, and no responsibility row.
- An excerpt that only names a problem (the reasoning of a ruling) takes the force `defines` with its `problem`.
- A unit's `parent_entity` is matched to the entity already known by that name; name it exactly as elsewhere.

### Problem

- `stage`: `design` (the problem the norm is made to solve) or `implementation` (a problem in carrying it out).
- `implementation_type`, only for implementation problems: `financial_resources`, `information`,
  `technical_norms`, `technical_processes`, `coordination`, `citizen_participation`; and who must solve it.

Resource types: `money, staff, time, authority, information, infrastructure`.
Entity events: `creates, abolishes, merges, renames, certifies, decertifies, assigns_function`.

## Output

```json
[
  {"provision_id": 123,
   "excerpts": [
     {"text": "<literal clause>",
      "forces": ["assigns_responsible", "sets_route"],
      "objective": {"statement": "...", "type": "processes", "path": "school_feeding", "horizon_year": null,
                    "territorial_scope": "municipal", "populations": [{"group": "...", "definition_term": null, "gender": null}],
                    "indicators": []},
      "responsibilities": [{"entity": "...", "kind": "education_secretariat", "level": "departmental", "parent_entity": null,
                            "functional_profile": null, "action_type": "execute", "action": "...", "scope": "...", "boundary": "..."}],
      "entity_relations": [],
      "note": "optional, short"}
   ]}
]
```

**Never copy the name of a natural person who is a victim, a student, a child or a resident** (rulings name the
people who brought the case): pick a clause without the name, and write "the plaintiff" or "the child" in free
text. Officials are named only by their office.

Before handing in, run `python -m panel.norm_coding check <your file>.json` and fix every excerpt it reports.

Write English in every free-text field except entity names, functional profiles and the literal `text`. Do not
code what is not in the text; do not bring knowledge from outside the provision except to name the path.

"""
Trajectory maps of public policy (decisions 85 to 93; the form follows Lozano Ayala, 2008): for each path, the path
laid down (what was discussed, planned, decided and funded, and who had to do it) against the path walked (who
contracted, who watched, what came of it, and what violence was there at the same time and place).

    python -m panel.analysis.trajectory [path ...]     # writes docs/reports/trajectory/data/<path>.json and .js

Level 1 is the national map of a path, 2002-2026, one lane per question:

| Lane | Question | From |
|---|---|---|
| discussion | What was discussed, where, and who pushed each idea? | DiscourseDocuments, DiscourseVenues, DiscourseNormLinks |
| plan_and_norm | What was planned, decided and promised? | Norms, NormExcerpts, ExcerptForces, Objectives, ObjectiveIndicators(+Values) |
| money | With what money? | InvestmentProjectYears, SchoolServiceContracts |
| responsible | Who had to do it, by what route, and where do they cross? | Responsibilities, EntityRelations, CommitteeFollowUp, EducationAuthority |
| execution | Who did it, and how was it contracted? | SchoolServiceContracts, ContractModalities |
| control | Who watched, and what did they find? | Sanctions, ProceedingOutcomes, ImpunityRates |
| result | What came of it? | EnrolmentAndDropout, MunicipalScores |
| violence | What violence was there at the same time and place? | FinalViolenceIndex, DisplacementAgreement |

Every number comes from the database; every milestone keeps its literal excerpt and its official source. No person
is named: aggregates, entities and offices only. A coincidence in time is shown as something to explain with the
case, not as a cause.
"""
import json
import sys
from pathlib import Path

from panel.analysis.portfolio import clean, q, records
from panel.load_db import connect

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs" / "reports" / "trajectory" / "data"
SERVICE = {"school_feeding": "school_feeding", "school_transport": "school_transport", "school_buildings": "school_buildings"}
PROJECT_TERMS = {"school_feeding": "ALIMENTACION ESCOLAR|RESTAURANTE ESCOLAR|\\bPAE\\b|COMPLEMENTO ALIMENTARIO",
                 "school_transport": "TRANSPORTE ESCOLAR",
                 "school_buildings": "INFRAESTRUCTURA EDUCATIVA|INFRAESTRUCTURA ESCOLAR|AULAS|SEDES? EDUCATIVAS?"}
YEARS = (2002, 2026)


def governments(cur):
    return records(q(cur, "SELECT code, president, start_date, end_date FROM RelationsAndConclusions.Governments ORDER BY start_date"))


def plan_and_norm(cur, path):
    norms = q(cur, f"""
        SELECT n.id, t.code type, n.number, n.issued_on, YEAR(n.issued_on) year, n.title, n.source_url, g.code government,
               (SELECT COUNT(*) FROM State_Action.NormProvisions p WHERE p.norm_id = n.id AND p.parent_id IS NULL) provisions
        FROM State_Action.Norms n JOIN State_Action.NormTypes t ON t.id = n.type_id
        JOIN State_Action.NormPaths np ON np.norm_id = n.id JOIN State_Action.PolicyPaths pp ON pp.id = np.path_id
        LEFT JOIN RelationsAndConclusions.Governments g ON g.id = n.government_id
        WHERE pp.code = '{path}' AND YEAR(n.issued_on) BETWEEN {YEARS[0]} AND {YEARS[1]} ORDER BY n.issued_on""")
    forces = q(cur, f"""
        SELECT p.norm_id, f.force, COUNT(DISTINCT x.id) n
        FROM State_Action.ExcerptForces f JOIN State_Action.NormExcerpts x ON x.id = f.excerpt_id
        JOIN State_Action.NormProvisions p ON p.id = x.provision_id
        JOIN State_Action.NormPaths np ON np.norm_id = p.norm_id JOIN State_Action.PolicyPaths pp ON pp.id = np.path_id
        WHERE pp.code = '{path}' AND f.coder_id = 2 GROUP BY p.norm_id, f.force""")
    # the excerpts that carry each milestone: the literal text, its article, its force, and what it set up
    excerpts = q(cur, f"""
        SELECT p.norm_id, x.id excerpt_id, p.label, x.text, GROUP_CONCAT(DISTINCT f.force ORDER BY f.force) forces,
               (SELECT GROUP_CONCAT(DISTINCT CONCAT(e.name, ' (', COALESCE(r.action_type, 'responsible'), ')') SEPARATOR '; ')
                  FROM State_Action.ExcerptResponsibilities er JOIN State_Action.Responsibilities r ON r.id = er.responsibility_id
                  JOIN State_Action.StateEntities e ON e.id = r.entity_id WHERE er.excerpt_id = x.id) responsibles,
               (SELECT GROUP_CONCAT(DISTINCT d.term SEPARATOR '; ') FROM State_Action.ExcerptDefinitions ed
                  JOIN State_Action.Definitions d ON d.id = ed.definition_id WHERE ed.excerpt_id = x.id) defines
        FROM State_Action.NormExcerpts x JOIN State_Action.NormProvisions p ON p.id = x.provision_id
        JOIN State_Action.ExcerptForces f ON f.excerpt_id = x.id
        JOIN State_Action.NormPaths np ON np.norm_id = p.norm_id JOIN State_Action.PolicyPaths pp ON pp.id = np.path_id
        WHERE pp.code = '{path}' GROUP BY x.id ORDER BY p.norm_id, x.id""")
    status = q(cur, f"""
        SELECT YEAR(n.issued_on) year, s.status, COUNT(DISTINCT s.objective_id) n
        FROM State_Action.ObjectiveStatus s JOIN State_Action.ExcerptObjectives eo ON eo.objective_id = s.objective_id
        JOIN State_Action.NormExcerpts x ON x.id = eo.excerpt_id JOIN State_Action.NormProvisions p ON p.id = x.provision_id
        JOIN State_Action.Norms n ON n.id = p.norm_id JOIN State_Action.PolicyPaths pp ON pp.id = s.path_id
        WHERE pp.code = '{path}' GROUP BY year, s.status""")
    goals = q(cur, f"""
        SELECT o.id objective_id, o.statement, i.indicator, i.baseline, i.baseline_year, i.target, i.target_year, i.unit,
               (SELECT JSON_ARRAYAGG(JSON_OBJECT('year', v.year, 'observed', v.observed)) FROM State_Action.ObjectiveIndicatorValues v
                 WHERE v.indicator_id = i.id) observed
        FROM State_Action.ObjectiveIndicators i JOIN State_Action.Objectives o ON o.id = i.objective_id
        JOIN State_Action.PolicyPaths pp ON pp.id = o.path_id WHERE pp.code = '{path}'""")
    by_norm = {nid: g.drop(columns="norm_id") for nid, g in excerpts.groupby("norm_id")}
    fz = {nid: dict(zip(g["force"], g["n"].astype(int))) for nid, g in forces.groupby("norm_id")}
    out = []
    for r in records(norms):
        r["issued_on"] = str(r["issued_on"])
        r["forces"] = fz.get(r["id"], {})
        r["excerpts"] = records(by_norm[r["id"]].head(12)) if r["id"] in by_norm else []
        out.append(r)
    return {"milestones": out, "objective_status": records(status), "goals": records(goals)}


def discussion(cur, path):
    return records(q(cur, f"""
        SELECT d.id, d.kind, d.title, YEAR(d.published_on) year, d.source_url, v.name venue, v.nature, v.branch,
               d.text IS NOT NULL has_text, GROUP_CONCAT(DISTINCT CONCAT(t.code, ' ', n.number, ' de ', YEAR(n.issued_on))
               SEPARATOR '; ') norms, MIN(l.relation) relation
        FROM State_Action.DiscourseDocuments d LEFT JOIN State_Action.DiscourseVenues v ON v.id = d.venue_id
        JOIN State_Action.DiscourseNormLinks l ON l.document_id = d.id JOIN State_Action.Norms n ON n.id = l.norm_id
        JOIN State_Action.NormTypes t ON t.id = n.type_id
        JOIN State_Action.NormPaths np ON np.norm_id = n.id JOIN State_Action.PolicyPaths pp ON pp.id = np.path_id
        WHERE pp.code = '{path}' GROUP BY d.id ORDER BY d.published_on"""))


def money(cur, path):
    contracts = q(cur, f"""
        SELECT YEAR(signed) year, system, COUNT(*) contracts, SUM(value) value
        FROM Territorial_Context.SchoolServiceContracts WHERE service = '{SERVICE.get(path, path)}'
          AND YEAR(signed) BETWEEN {YEARS[0]} AND {YEARS[1]} GROUP BY year, system ORDER BY year""") if path in SERVICE else None
    projects = q(cur, f"""
        SELECT y.year, COUNT(DISTINCT y.bpin) projects, SUM(y.amount) amount
        FROM State_Action.InvestmentProjectYears y JOIN State_Action.InvestmentProjects p ON p.bpin = y.bpin
        WHERE p.name REGEXP '{PROJECT_TERMS.get(path, "^$")}' AND y.year BETWEEN {YEARS[0]} AND {YEARS[1]}
        GROUP BY y.year ORDER BY y.year""") if path in PROJECT_TERMS else None
    return {"contracts": records(contracts) if contracts is not None else [],
            "projects": records(projects) if projects is not None else []}


def responsible(cur, path):
    entities = q(cur, f"""
        SELECT e.id, e.name, k.code kind, l.code level, par.name parent, r.action_type, YEAR(n.issued_on) year,
               COUNT(DISTINCT r.id) responsibilities
        FROM State_Action.Responsibilities r JOIN State_Action.StateEntities e ON e.id = r.entity_id
        LEFT JOIN State_Action.StateEntities par ON par.id = e.parent_entity_id
        JOIN State_Action.EntityKinds k ON k.id = e.kind_id JOIN State_Action.GovernmentLevels l ON l.id = e.level_id
        JOIN State_Action.ExcerptResponsibilities er ON er.responsibility_id = r.id
        JOIN State_Action.NormExcerpts x ON x.id = er.excerpt_id JOIN State_Action.NormProvisions p ON p.id = x.provision_id
        JOIN State_Action.Norms n ON n.id = p.norm_id
        JOIN State_Action.NormPaths np ON np.norm_id = n.id JOIN State_Action.PolicyPaths pp ON pp.id = np.path_id
        WHERE pp.code = '{path}' AND YEAR(n.issued_on) <= {YEARS[1]}
        GROUP BY e.id, r.action_type, year ORDER BY year, responsibilities DESC""")
    relations = q(cur, f"""
        SELECT a.name from_entity, b.name to_entity, x.relation, MIN(YEAR(n.issued_on)) year
        FROM State_Action.EntityRelations x JOIN State_Action.StateEntities a ON a.id = x.from_entity_id
        JOIN State_Action.StateEntities b ON b.id = x.to_entity_id JOIN State_Action.NormExcerpts ne ON ne.id = x.excerpt_id
        JOIN State_Action.NormProvisions p ON p.id = ne.provision_id JOIN State_Action.Norms n ON n.id = p.norm_id
        JOIN State_Action.NormPaths np ON np.norm_id = n.id JOIN State_Action.PolicyPaths pp ON pp.id = np.path_id
        WHERE pp.code = '{path}' GROUP BY a.id, b.id, x.relation""")
    committees = q(cur, "SELECT name, responsibilities, relations, coordinates FROM State_Action.CommitteeFollowUp")
    certified = q(cur, f"""SELECT year, COUNT(DISTINCT entity_id) certified_entities FROM Education_Outcomes.EducationAuthority
                           WHERE year BETWEEN {YEARS[0]} AND {YEARS[1]} GROUP BY year ORDER BY year""")
    return {"entities": records(entities), "relations": records(relations), "committees": records(committees),
            "certified": records(certified)}


def execution(cur, path):
    if path not in SERVICE:
        return {}
    by_kind = q(cur, f"""
        SELECT YEAR(c.signed) year, m.kind, COUNT(*) contracts, SUM(c.value) value
        FROM Territorial_Context.SchoolServiceContracts c JOIN Territorial_Context.ContractModalities m ON m.id = c.modality_id
        WHERE c.service = '{SERVICE[path]}' AND YEAR(c.signed) BETWEEN {YEARS[0]} AND {YEARS[1]} GROUP BY year, m.kind""")
    # concentration: share of the year's value that went to the five largest contractors (by document)
    top = q(cur, f"""
        SELECT year, SUM(CASE WHEN rk <= 5 THEN v END) / SUM(v) top5_share, COUNT(*) contractors FROM (
          SELECT YEAR(signed) year, contractor_document, SUM(value) v,
                 ROW_NUMBER() OVER (PARTITION BY YEAR(signed) ORDER BY SUM(value) DESC) rk
          FROM Territorial_Context.SchoolServiceContracts WHERE service = '{SERVICE[path]}' AND contractor_document IS NOT NULL
            AND YEAR(signed) BETWEEN {YEARS[0]} AND {YEARS[1]} GROUP BY year, contractor_document) t GROUP BY year ORDER BY year""")
    flags = q(cur, f"""
        SELECT YEAR(c.signed) year, AVG(f.single_bidder) single_bidder, AVG(f.additions) additions,
               AVG(f.sanctioned_contractor) sanctioned, AVG(f.donor_contractor) donor,
               SUM(f.flags_raised) / NULLIF(SUM(f.flags_measured), 0) logic_index
        FROM RelationsAndConclusions.ContractFlags f JOIN Territorial_Context.SchoolServiceContracts c ON c.id = f.contract_id
        WHERE c.service = '{SERVICE[path]}' AND YEAR(c.signed) BETWEEN {YEARS[0]} AND {YEARS[1]} GROUP BY year ORDER BY year""")
    return {"modality": records(by_kind), "concentration": records(top), "flags": records(flags)}


def control(cur):
    sanctions = q(cur, f"""SELECT YEAR(effective) year, COUNT(*) sanctions FROM State_Action.Sanctions
                           WHERE YEAR(effective) BETWEEN {YEARS[0]} AND {YEARS[1]} GROUP BY year ORDER BY year""")
    proceedings = q(cur, f"""SELECT year, SUM(persons) persons, SUM(CASE WHEN stage LIKE 'Ejecuci%%' THEN persons END) convicted
                             FROM RelationsAndConclusions.ProceedingOutcomes WHERE crime_title LIKE 'PUBLIC%%'
                             AND year BETWEEN {YEARS[0]} AND {YEARS[1]} GROUP BY year ORDER BY year""".replace("%%", "%"))
    impunity = q(cur, """SELECT government, SUM(persons) persons, SUM(convicted) / SUM(persons) conviction_rate
                         FROM RelationsAndConclusions.ImpunityRates GROUP BY government""")
    return {"sanctions": records(sanctions), "proceedings": records(proceedings), "impunity": records(impunity)}


def result(cur):
    enrol = q(cur, f"""SELECT year, AVG(net_enrolment) net_enrolment, AVG(dropout) dropout FROM Education_Outcomes.EnrolmentAndDropout
                       WHERE year BETWEEN {YEARS[0]} AND {YEARS[1]} GROUP BY year ORDER BY year""")
    # calendar A only: calendar B is a few schools; a year whose calendar A is not loaded stays out, as a gap
    takers = q(cur, f"""SELECT p.year, SUM(m.students) takers FROM Education_Outcomes.MunicipalScores m
                        JOIN Education_Outcomes.ExamPeriods p ON p.id = m.exam_period_id
                        WHERE p.calendar = 'A' AND p.year BETWEEN {YEARS[0]} AND {YEARS[1]} GROUP BY p.year ORDER BY p.year""")
    return {"enrolment": records(enrol), "takers": records(takers)}


def violence(cur):
    index = q(cur, f"""SELECT year, AVG(final_violence_index) violence_index FROM RelationsAndConclusions.FinalViolenceIndex
                       WHERE year BETWEEN {YEARS[0]} AND {YEARS[1]} GROUP BY year ORDER BY year""")
    disp = q(cur, f"""SELECT year, SUM(confidence = 'high') municipalities FROM RelationsAndConclusions.DisplacementAgreement
                      WHERE year BETWEEN {YEARS[0]} AND {YEARS[1]} GROUP BY year ORDER BY year""")
    return {"index": records(index), "displacement": records(disp)}


def build(path: str):
    db = connect()
    cur = db.cursor()
    cur.execute("SELECT code, name FROM State_Action.PolicyPaths WHERE code = %s", (path,))
    row = cur.fetchone()
    if not row:
        raise SystemExit(f"trajectory: no path {path!r}")
    data = {"path": path, "name": row[1], "years": YEARS, "governments": governments(cur),
            "discussion": discussion(cur, path), "plan_and_norm": plan_and_norm(cur, path), "money": money(cur, path),
            "responsible": responsible(cur, path), "execution": execution(cur, path), "control": control(cur),
            "result": result(cur), "violence": violence(cur)}
    db.close()
    OUT.mkdir(parents=True, exist_ok=True)
    body = json.dumps(data, ensure_ascii=False, default=str)
    (OUT / f"{path}.json").write_text(body, encoding="utf-8")
    # the same data as a script, so the page also opens from disk, where a browser will not fetch a local file
    (OUT / f"{path}.js").write_text(f"window.TRAJECTORY=window.TRAJECTORY||{{}};window.TRAJECTORY[{json.dumps(path)}]={body};",
                                    encoding="utf-8")
    pn = data["plan_and_norm"]
    print(f"  {path}: {len(pn['milestones'])} norms, {sum(len(m['excerpts']) for m in pn['milestones'])} excerpts shown, "
          f"{len(data['discussion'])} discussion documents, {len(data['responsible']['entities'])} responsibles")


if __name__ == "__main__":
    for p in sys.argv[1:] or ["school_feeding"]:
        build(p)

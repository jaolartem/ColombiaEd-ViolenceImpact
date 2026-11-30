"""
Coding the provisions of the normative logic (decisions 85 to 92): batches for the coders, and loading their codings.

    python -m panel.norm_coding batches <path> [batch_size]   writes research/norms/coding/<path>_batchNN.csv
    python -m panel.norm_coding load <codings.json> [...] [--coder <id>]
    python -m panel.norm_coding sample <n>                     a random sample of coded excerpts for the researcher

A provision enters a path's batches when its norm rules the path (State_Action.NormPaths) and, for the general
norms (more than 120 provisions: development plans, single regulatory decrees, the procurement statute, long
rulings), only when its text touches the path (PATH_TERMS).

Every coding rests on a literal excerpt: an excerpt not found word for word in its provision is rejected, never
fixed by hand, and so is any code outside its catalogue; a rejected excerpt goes whole, never half of it. Entities
and units are matched by normalised name, kind, level and parent entity before a new one is created. A file is
loaded once (research/norms/coding/loaded.csv). The codebook is research/norms/coding/codebook.md; the model
follows Lozano Ayala (2008) (decision 93).
"""
import json
import sys
import unicodedata
from pathlib import Path

import pandas as pd

from panel.load_db import connect

OUT = Path("research/norms/coding")
LEDGER = OUT / "loaded.csv"
FORCES = {"assigns_money", "assigns_responsible", "assigns_other_resource", "removes_or_reassigns", "sets_route",
          "committee_with_responsibilities", "discussion_space", "defines", "programmatic", "sanctions_or_controls"}
EVENTS = {"creates", "abolishes", "merges", "renames", "certifies", "decertifies", "assigns_function"}
ACTIONS = {"execute", "coordinate", "finance", "control_or_oversee", "resolve_complaints"}
RELATIONS = {"coordinates", "reports_to", "finances", "supervises", "delegates_to"}
SCOPES = {"national", "departmental", "municipal", "rural", "urban", "school"}
STAGES = {"design", "implementation"}
IMPLEMENTATION = {"financial_resources", "information", "technical_norms", "technical_processes", "coordination",
                  "citizen_participation"}
GENDERS = {"women", "men", "all"}
PATH_TERMS = {
    "school_feeding": r"ALIMENTACION ESCOLAR|\bPAE\b|RESTAURANTES? ESCOLAR|COMPLEMENTOS? ALIMENTARIOS?|ALIMENTOS PARA APRENDER|\bRACION(?:ES)?\b",
    "school_transport": r"TRANSPORTE ESCOLAR|TRANSPORTE DE (?:LOS )?ESTUDIANTES|ACCESO (?:Y PERMANENCIA )?ESCOLAR|SERVICIO DE TRANSPORTE",
    "school_buildings": r"INFRAESTRUCTURA EDUCATIVA|INFRAESTRUCTURA ESCOLAR|FONDO DE FINANCIAMIENTO DE LA INFRAESTRUCTURA|\bFFIE\b|CONSTRUCCION.{0,40}(?:ESCUELA|COLEGIO|ESTABLECIMIENTO|SEDE)|\bAULAS?\b",
    "education_financing": r"SISTEMA GENERAL DE PARTICIPACIONES|PARTICIPACION PARA EDUCACION|CERTIFICAD[OA]S? EN EDUCACION|ENTIDADES TERRITORIALES CERTIFICADAS|GRATUIDAD|CALIDAD MATRICULA|CANASTA EDUCATIVA",
    "contracting_regime": r"CONTRAT|INTERVENTOR|SUPERVISI|LICITACION|SELECCION ABREVIADA|MINIMA CUANTIA|PLIEGOS? TIPO|COLOMBIA COMPRA",
    "control": r"CONTRALORI|PROCURADURI|RESPONSABILIDAD FISCAL|VEEDURI|CONTROL SOCIAL|AUDITORI|DISCIPLINARI|SANCION|INSPECCION|VIGILANCIA",
    "planning": r"PLAN NACIONAL DE DESARROLLO|PLAN PLURIANUAL|\bMETAS?\b|INDICADOR|EDUCACION",
}


def plain(s) -> str:
    return " ".join(unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().upper().split())


def snake(s) -> str:
    return "_".join(plain(s).lower().replace("-", " ").split())[:60]


def batches(path: str, size: int = 25):
    db = connect()
    p = pd.read_sql("SELECT p.id provision_id, p.norm_id, p.label, p.text, t.code norm_type, n.number, "
                    "YEAR(n.issued_on) year, n.title FROM State_Action.NormProvisions p "
                    "JOIN State_Action.Norms n ON n.id = p.norm_id JOIN State_Action.NormTypes t ON t.id = n.type_id "
                    "JOIN State_Action.NormPaths np ON np.norm_id = n.id JOIN State_Action.PolicyPaths pp ON pp.id = np.path_id "
                    "WHERE pp.code = %s AND p.parent_id IS NULL", db, params=(path,))
    db.close()
    general = p.groupby("norm_id")["provision_id"].transform("size") > 120
    touches = p["text"].map(plain).str.contains(PATH_TERMS.get(path, r"."), regex=True)
    # parts of a CONPES or plan base and the reasoning of a ruling enter only when they touch the path
    loose = p["label"].str.match(r"(Part|Reasoning) ")
    keep = p[touches | (~general & ~loose)].drop_duplicates("provision_id").sort_values(["year", "norm_id", "provision_id"])
    OUT.mkdir(parents=True, exist_ok=True)
    cols = ["provision_id", "norm_type", "number", "year", "title", "label", "text"]
    n = 0
    for i in range(0, len(keep), size):
        n += 1
        keep.iloc[i:i + size][cols].to_csv(OUT / f"{path}_batch{n:02d}.csv", index=False)
    print(f"  {path}: {len(keep):,} provisions of {keep['norm_id'].nunique()} norms in {n} batches "
          f"({int(((general | loose) & ~touches).sum()):,} provisions of general norms, parts and reasoning left out)")


class Loader:
    """Writes one coded excerpt and everything that hangs on it; raises ValueError on anything outside the codebook."""

    def __init__(self, cur, coder: int):
        self.cur, self.coder = cur, coder
        self.kinds = dict(self._q("SELECT code, id FROM State_Action.EntityKinds"))
        self.levels = dict(self._q("SELECT code, id FROM State_Action.GovernmentLevels"))
        self.paths = dict(self._q("SELECT code, id FROM State_Action.PolicyPaths"))
        self.otypes = dict(self._q("SELECT code, id FROM State_Action.ObjectiveTypes"))
        self.rtypes = dict(self._q("SELECT code, id FROM State_Action.ResourceTypes"))
        self.groups = dict(self._q("SELECT code, id FROM State_Action.SocialGroups"))
        self.ents = {(plain(n), k, l, p): i for i, n, k, l, p in
                     self._q("SELECT id, name, kind_id, level_id, COALESCE(parent_entity_id, 0) FROM State_Action.StateEntities")}

    def _q(self, sql, args=()):
        self.cur.execute(sql, args)
        return self.cur.fetchall()

    def ins(self, sql, args=()):
        self.cur.execute(sql, args)
        return self.cur.lastrowid

    @staticmethod
    def check(value, allowed, what):
        if value is not None and value not in allowed:
            raise ValueError(f"{what} {value!r} outside the catalogue")
        return value

    def entity(self, name, kind, level, parent=None, profile=None, provision=None):
        if not name:
            return None
        k, lv = self.kinds.get(kind), self.levels.get(level)
        if k is None or lv is None:
            raise ValueError(f"entity {name!r}: kind {kind!r} or level {level!r} outside the catalogue")
        pid = self.parent(parent, kind, level) if parent else None
        key = (plain(name), k, lv, pid or 0)
        if key not in self.ents:
            self.ents[key] = self.ins("INSERT INTO State_Action.StateEntities (name, kind_id, level_id, parent_entity_id, "
                                      "functional_profile, source_provision_id) VALUES (%s, %s, %s, %s, %s, %s)",
                                      (name[:255], k, lv, pid, profile, provision if profile else None))
        elif profile:
            self.cur.execute("UPDATE State_Action.StateEntities SET functional_profile = %s, source_provision_id = %s "
                             "WHERE id = %s AND functional_profile IS NULL", (profile, provision, self.ents[key]))
        return self.ents[key]

    def parent(self, name, kind, level):
        """The entity a unit or committee sits in: the one already known by that name, whatever its kind; a new one
        takes the unit's kind and level (an agency when the unit is a committee)."""
        hits = [i for (n, k, lv, p), i in self.ents.items() if n == plain(name) and p == 0]
        if hits:
            return hits[0]
        return self.entity(name, "agency" if kind == "committee" else kind, level)

    def group(self, name):
        code = snake(name)
        if code not in self.groups:
            new_id = max(self.groups.values(), default=0) + 1
            self.ins("INSERT INTO State_Action.SocialGroups (id, code, name) VALUES (%s, %s, %s)", (new_id, code, name[:160]))
            self.groups[code] = new_id
        return self.groups[code]

    def path(self, code, note, pid):
        if code and code not in self.paths:                   # paths come out of the reading (decision 85)
            new_id = max(self.paths.values(), default=0) + 1
            self.cur.execute("INSERT INTO State_Action.PolicyPaths (id, code, name, first_norm_id, note) "
                             "SELECT %s, %s, %s, norm_id, %s FROM State_Action.NormProvisions WHERE id = %s",
                             (new_id, code[:40], code.replace("_", " "), (note or "")[:500], pid))
            self.paths[code] = new_id
        return self.paths.get(code)

    def excerpt(self, pid: int, text: str, e: dict):
        if not str(e.get("text") or "").strip() or text.find(e["text"]) < 0:
            raise ValueError("not literal in the provision")
        forces = e.get("forces") or []
        if not forces or any(f not in FORCES for f in forces):
            raise ValueError(f"forces {forces!r}")
        start = text.find(e["text"])
        end = start + len(e["text"])
        self.cur.execute("INSERT IGNORE INTO State_Action.NormExcerpts (provision_id, start_char, end_char, text) "
                         "VALUES (%s, %s, %s, %s)", (pid, start, end, e["text"]))
        xid = self._q("SELECT id FROM State_Action.NormExcerpts WHERE provision_id = %s AND start_char = %s AND end_char = %s",
                      (pid, start, end))[0][0]
        c = self.coder
        for f in forces:
            self.cur.execute("INSERT IGNORE INTO State_Action.ExcerptForces VALUES (%s, %s, %s)", (xid, f, c))
        defs = {}
        if e.get("definition"):
            d = e["definition"]
            did = self.ins("INSERT INTO State_Action.Definitions (term, meaning) VALUES (%s, %s)", (d["term"][:255], d["meaning"]))
            self.cur.execute("INSERT IGNORE INTO State_Action.ExcerptDefinitions VALUES (%s, %s, %s)", (xid, did, c))
            defs[d["term"]] = did
        oid = None
        if e.get("objective"):
            o = e["objective"]
            oid = self.ins("INSERT INTO State_Action.Objectives (statement, type_id, path_id, horizon_year, territorial_scope) "
                           "VALUES (%s, %s, %s, %s, %s)",
                           (o["statement"], self.otypes.get(self.check(o.get("type"), self.otypes, "objective type")),
                            self.path(o.get("path"), e.get("note"), pid), o.get("horizon_year"),
                            self.check(o.get("territorial_scope"), SCOPES, "territorial scope")))
            self.cur.execute("INSERT IGNORE INTO State_Action.ExcerptObjectives VALUES (%s, %s, %s)", (xid, oid, c))
            for pop in o.get("populations") or []:
                self.cur.execute("INSERT IGNORE INTO State_Action.ObjectivePopulations VALUES (%s, %s, %s, %s, %s)",
                                 (oid, self.group(pop["group"]), defs.get(pop.get("definition_term")),
                                  self.check(pop.get("gender"), GENDERS, "gender"), c))
            for ind in o.get("indicators") or []:
                self.ins("INSERT INTO State_Action.ObjectiveIndicators (objective_id, indicator, baseline, baseline_year, "
                         "target, target_year, unit) VALUES (%s, %s, %s, %s, %s, %s, %s)",
                         (oid, ind["indicator"][:500], ind.get("baseline"), ind.get("baseline_year"), ind.get("target"),
                          ind.get("target_year"), (ind.get("unit") or "")[:80]))
        for r in e.get("resources") or []:
            src = self.entity(r.get("from_entity"), r.get("from_kind", "ministry"), r.get("from_level", "national"))
            dst = self.entity(r.get("to_entity"), r.get("to_kind", "mayoralty"), r.get("to_level", "municipal"))
            rid = self.ins("INSERT INTO State_Action.Resources (type_id, description, amount, unit, from_entity_id, to_entity_id) "
                           "VALUES (%s, %s, %s, %s, %s, %s)",
                           (self.rtypes[self.check(r["type"], self.rtypes, "resource type")], r["description"],
                            r.get("amount"), (r.get("unit") or "")[:60], src, dst))
            self.cur.execute("INSERT IGNORE INTO State_Action.ExcerptResources VALUES (%s, %s, %s)", (xid, rid, c))
            if oid:
                self.cur.execute("INSERT IGNORE INTO State_Action.ObjectiveResources VALUES (%s, %s, %s)", (oid, rid, c))
        for s in e.get("responsibilities") or []:
            if "discussion_space" in forces and "committee_with_responsibilities" not in forces and s.get("kind") == "committee":
                raise ValueError("a discussion space cannot be a responsible")
            eid = self.entity(s["entity"], s.get("kind", "ministry"), s.get("level", "national"), s.get("parent_entity"),
                              s.get("functional_profile"), pid)
            sid = self.ins("INSERT INTO State_Action.Responsibilities (entity_id, action_type, action, scope, boundary) "
                           "VALUES (%s, %s, %s, %s, %s)",
                           (eid, self.check(s.get("action_type"), ACTIONS, "action type"), s["action"], s.get("scope"),
                            s.get("boundary")))
            self.cur.execute("INSERT IGNORE INTO State_Action.ExcerptResponsibilities VALUES (%s, %s, %s)", (xid, sid, c))
            if oid:
                self.cur.execute("INSERT IGNORE INTO State_Action.ResponsibilityObjectives VALUES (%s, %s, %s)", (sid, oid, c))
        for x in e.get("entity_relations") or []:
            a = self.entity(x["from_entity"], x.get("from_kind", "ministry"), x.get("from_level", "national"))
            b = self.entity(x["to_entity"], x.get("to_kind", "ministry"), x.get("to_level", "national"))
            self.cur.execute("INSERT IGNORE INTO State_Action.EntityRelations (from_entity_id, to_entity_id, relation, excerpt_id, "
                             "coder_id) VALUES (%s, %s, %s, %s, %s)",
                             (a, b, self.check(x["relation"], RELATIONS, "relation"), xid, c))
        for ev in e.get("entity_events") or []:
            eid = self.entity(ev["entity"], ev.get("kind", "agency"), ev.get("level", "national"))
            self.cur.execute("INSERT IGNORE INTO State_Action.ExcerptEntityEvents VALUES (%s, %s, %s, %s)",
                             (xid, eid, self.check(ev["event"], EVENTS, "entity event"), c))
        if e.get("problem"):
            pr = e["problem"]
            resp = self.entity(pr.get("responsible_entity"), pr.get("responsible_kind", "ministry"),
                               pr.get("responsible_level", "national"))
            prid = self.ins("INSERT INTO State_Action.Problems (fact, explanation, consequences, expected_impacts, proposed_solution, "
                            "stage, implementation_type, responsible_entity_id) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
                            (pr["fact"], pr.get("explanation") or "", pr.get("consequences"), pr.get("expected_impacts"),
                             pr.get("proposed_solution"), self.check(pr.get("stage"), STAGES, "stage"),
                             self.check(pr.get("implementation_type"), IMPLEMENTATION, "implementation type"), resp))
            self.cur.execute("INSERT IGNORE INTO State_Action.ExcerptProblems VALUES (%s, %s, %s)", (xid, prid, c))
            if oid:
                self.cur.execute("INSERT IGNORE INTO State_Action.ObjectiveProblems VALUES (%s, %s, %s)", (oid, prid, c))


def load_codings(files: list, coder: int):
    done = set(pd.read_csv(LEDGER)["file"]) if LEDGER.is_file() else set()
    db = connect()
    db.autocommit = False                                     # connect() autocommits; a savepoint needs a transaction
    cur = db.cursor()
    cur.execute("SELECT id, text FROM State_Action.NormProvisions")
    texts = dict(cur.fetchall())
    ledger, rejected = [], []
    for f in files:
        name = Path(f).name
        if name in done:
            print(f"  {name}: already loaded")
            continue
        loader = Loader(cur, coder)
        n = 0
        for c in json.loads(Path(f).read_text(encoding="utf-8")):
            pid = int(c["provision_id"])
            for e in c.get("excerpts", []):
                cur.execute("SAVEPOINT x")
                try:
                    loader.excerpt(pid, texts.get(pid, ""), e)
                    cur.execute("RELEASE SAVEPOINT x")
                    n += 1
                except (ValueError, KeyError, TypeError) as err:
                    cur.execute("ROLLBACK TO SAVEPOINT x")
                    rejected.append({"file": name, "provision_id": pid, "reason": str(err)[:200],
                                     "excerpt": str(e.get("text"))[:120]})
                    loader = Loader(cur, coder)               # caches may hold rows the rollback took away
        ledger.append({"file": name, "coder_id": coder, "excerpts": n})
        print(f"  {name}: {n:,} excerpts loaded")
    db.commit()
    db.close()
    if ledger:
        pd.DataFrame(ledger).to_csv(LEDGER, mode="a", header=not LEDGER.is_file(), index=False)
    if rejected:
        path = OUT / "rejected_excerpts.csv"
        pd.DataFrame(rejected).to_csv(path, mode="a", header=not path.is_file(), index=False)
    print(f"  rejected: {len(rejected):,}" + (f" (see {OUT / 'rejected_excerpts.csv'})" if rejected else ""))


# the same office written two ways; the first is kept
ALIASES = {"Ministerio de Trabajo": "Ministerio del Trabajo"}
REFERENCES = [("Responsibilities", "entity_id"), ("Resources", "from_entity_id"), ("Resources", "to_entity_id"),
              ("EntityRelations", "from_entity_id"), ("EntityRelations", "to_entity_id"),
              ("ExcerptEntityEvents", "entity_id"), ("Problems", "responsible_entity_id"),
              ("StateEntities", "parent_entity_id"), ("DiscourseParticipants", "entity_id"), ("StateDocuments", "entity_id")]


def consolidate():
    """One office, one row: a unit named without its parent joins the row that names the parent; spelling variants
    in ALIASES join their canonical name, of the same level. Every reference moves before the duplicate is deleted."""
    db = connect()
    db.autocommit = False
    cur = db.cursor()
    e = pd.read_sql("SELECT id, name, kind_id, level_id, parent_entity_id parent FROM State_Action.StateEntities", db)
    e["key"] = e["name"].map(lambda s: plain(ALIASES.get(s, s)))
    moves = {}
    for (_, lv), g in e.groupby(["key", "level_id"]):
        if len(g) < 2:
            continue
        keep = g.sort_values("parent", na_position="last").iloc[0]
        for r in g.itertuples(index=False):
            same_unit = pd.isna(r.parent) or r.parent == keep["parent"]
            if r.id != keep["id"] and same_unit and (r.kind_id == keep["kind_id"] or plain(r.name) != plain(keep["name"])
                                                     or ALIASES.get(r.name)):
                moves[int(r.id)] = int(keep["id"])
    for old, new in moves.items():
        for table, col in REFERENCES:
            cur.execute(f"UPDATE IGNORE State_Action.{table} SET {col} = %s WHERE {col} = %s", (new, old))
            cur.execute(f"DELETE FROM State_Action.{table} WHERE {col} = %s", (old,)) if table in ("ExcerptEntityEvents", "EntityRelations") else None
        cur.execute("DELETE FROM State_Action.StateEntities WHERE id = %s", (old,))
    db.commit()
    db.close()
    print(f"  entities merged: {len(moves)}")


def check(files: list):
    """What load would reject, without writing anything: for the coders to fix their own output before handing it in."""
    db = connect()
    db.autocommit = False
    cur = db.cursor()
    cur.execute("SELECT id, text FROM State_Action.NormProvisions")
    texts = dict(cur.fetchall())
    for f in files:
        loader, bad, n = Loader(cur, 2), [], 0
        for c in json.loads(Path(f).read_text(encoding="utf-8")):
            pid = int(c["provision_id"])
            for e in c.get("excerpts", []):
                n += 1
                cur.execute("SAVEPOINT x")
                try:
                    loader.excerpt(pid, texts.get(pid, ""), e)
                except (ValueError, KeyError, TypeError) as err:
                    bad.append(f"    provision {pid}: {err} :: {str(e.get('text'))[:70]!r}")
                cur.execute("ROLLBACK TO SAVEPOINT x")
                loader = Loader(cur, 2)
        print(f"  {Path(f).name}: {n} excerpts, {len(bad)} would be rejected")
        print("\n".join(bad))
    db.rollback()
    db.close()


def sample_size(population: int, agreement: float = 0.85, margin: float = 0.06, z: float = 1.96) -> int:
    """Excerpts needed to estimate the agreement between coders within +-margin at 95%, with the finite population
    correction: the size comes from the calculation, not from a percentage (decision 72)."""
    n0 = z * z * agreement * (1 - agreement) / margin ** 2
    return int(-(-n0 // (1 + (n0 - 1) / population)))


def sample(n: int = 0, seed: int = 85):
    """A simple random sample of the assistant's excerpts, with what the assistant coded and blank columns for the
    researcher, who codes the force(s) without looking at the assistant's first (the assistant's columns come last)."""
    db = connect()
    x = pd.read_sql("SELECT x.id excerpt_id, t.code norm_type, n.number, YEAR(n.issued_on) year, p.label, x.text, "
                    "GROUP_CONCAT(DISTINCT f.`force` ORDER BY f.`force`) assistant_forces, "
                    "(SELECT GROUP_CONCAT(DISTINCT e.name SEPARATOR '; ') FROM State_Action.ExcerptResponsibilities er "
                    "  JOIN State_Action.Responsibilities r ON r.id = er.responsibility_id "
                    "  JOIN State_Action.StateEntities e ON e.id = r.entity_id WHERE er.excerpt_id = x.id) assistant_responsibles, "
                    "(SELECT GROUP_CONCAT(o.statement SEPARATOR ' | ') FROM State_Action.ExcerptObjectives eo "
                    "  JOIN State_Action.Objectives o ON o.id = eo.objective_id WHERE eo.excerpt_id = x.id) assistant_objective "
                    "FROM State_Action.NormExcerpts x JOIN State_Action.NormProvisions p ON p.id = x.provision_id "
                    "JOIN State_Action.Norms n ON n.id = p.norm_id JOIN State_Action.NormTypes t ON t.id = n.type_id "
                    "JOIN State_Action.ExcerptForces f ON f.excerpt_id = x.id AND f.coder_id = 2 GROUP BY x.id", db)
    db.close()
    n = n or sample_size(len(x))
    s = x.sample(min(n, len(x)), random_state=seed)
    s.insert(6, "researcher_forces", "")
    s.insert(7, "researcher_note", "")
    s.to_csv(OUT / "review_sample.csv", index=False, encoding="utf-8-sig")
    print(f"  review sample: {len(s)} of {len(x):,} excerpts (agreement within +-6 points at 95%)")


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "batches":
        batches(sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 25)
    elif cmd == "sample":
        sample(int(sys.argv[2]) if len(sys.argv) > 2 else 0)
    elif cmd == "check":
        check(sys.argv[2:])
    elif cmd == "consolidate":
        consolidate()
    else:
        args = sys.argv[2:]
        coder = int(args[args.index("--coder") + 1]) if "--coder" in args else 2
        load_codings([a for a in args if a.endswith(".json")], coder)

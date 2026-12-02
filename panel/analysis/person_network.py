"""
Circles of influence by person (decision 103): who is tied to whom through the contracts for school services, by
municipality, department and the whole country, drawn as networks where the names that move the most money are
the largest.

The nodes are natural persons (Territorial_Context.Parties, kind natural), named in their public role (decisions 42,
61). A company or a consortium is not a node: it is replaced by the persons behind it in each contract, the legal
representative that contract publishes (raw jbjy-vk9h) and the members of a consortium or temporary union
(GroupMembers; a member that is a company, by its most frequent legal representative). The links, each with the contracts and the value that make it:

    signed_with      the official who signs for the entity (spending officer) and each person behind the contractor
    supervised       the supervisor of the contract and each person behind the contractor
    officials        the spending officer and the supervisor of the same contract
    partners         two persons behind the same contractor, in the contracts that contractor signed
    donated_to       a donor to a candidate in the 2019 territorial elections, both of them SECOP parties

Contracts: SECOP II school-service contracts (school_service in the typed files, panel.school_services) of
territorial entities, placed in the municipality of the contracting entity (ContractingEntities). A value a hundred
times the entity's median, above 10,000 million pesos and less than a tenth paid, is taken as a typing error and
weighs nothing (listed in output/influence_circles/implausible_values.csv). Value in pesos, the whole value of
each contract on each link it makes; a person's strength is the value of the contracts they take part in, each counted
once. A link is a pattern in public records, not an accusation (decision 61).

The persons who concentrate the most lines (distinct persons tied to them) are the largest, and each network shows
them with the persons they repeat with most. Scopes: the nation, DNP's regions and SGR subregions (TerriData), the
departments and, on request, a municipality; plus the network between subregions, tied by the persons who act in both.

    python -m panel.analysis.person_network build          RelationsAndConclusions.PersonLinks, PersonCircles, Regions
    python -m panel.analysis.person_network draw [all | national region department subregion | <DANE code> ...]
                                                            docs/reports/influence_circles: one interactive page per
                                                            network (zoom, search, click), pictures, index.html
"""
import html
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from panel.load_db import connect, load
from panel.secop_tables import typed_contracts

REPO = Path(__file__).resolve().parents[2]
DOCS = REPO / "docs" / "reports" / "influence_circles"
MAX_BEHIND = 15                     # persons behind one contractor; a larger group is cut to its 15 strongest ties
RELATIONS = ["signed_with", "supervised", "officials", "partners", "donated_to"]
ROLE_COLOURS = {"official": "#3b6fb6", "supervisor": "#7a5195", "contractor": "#d1495b", "representative": "#ef8a17",
                "member": "#edae49", "donor": "#2a9d8f", "candidate": "#264653"}
EDGE_COLOURS = {"signed_with": "#d1495b", "supervised": "#7a5195", "officials": "#3b6fb6", "partners": "#edae49",
                "donated_to": "#2a9d8f"}
ROLE_NAMES = {"official": "signs for the entity", "supervisor": "supervisor", "contractor": "contractor (person)",
              "representative": "legal representative", "member": "consortium member", "donor": "campaign donor",
              "candidate": "candidate"}


# ------------------------------------------------------------------ the persons behind each contract
def contract_representatives(ids: set) -> pd.DataFrame:
    """The legal representative each SECOP II contract publishes (raw jbjy-vk9h), as a party id."""
    from panel.parties import REPRESENTATIVE, document, raw_parts
    from panel.secop_tables import party_ids
    t, d, _ = REPRESENTATIVE
    parts = []
    for f in raw_parts("jbjy-vk9h"):
        x = pd.read_parquet(f, columns=["id_contrato", t, d])
        x = x[x["id_contrato"].astype(str).isin(ids)]
        parts.append(pd.DataFrame({"id": x["id_contrato"].astype(str), "doc": document(x[t], x[d])}))
    r = pd.concat(parts, ignore_index=True).dropna()
    pid = party_ids()
    r["rep_id"] = r["doc"].map(pid)
    return r.dropna(subset=["rep_id"]).drop_duplicates("id").astype({"rep_id": int})[["id", "rep_id"]]


def behind(db, c: pd.DataFrame, kinds: pd.Series) -> pd.DataFrame:
    """contract id -> person_id, role: who the contractor of each contract stands for. A natural person stands for
    themself; a company, for the legal representative that contract publishes; a consortium or temporary union, for
    that representative and its members (a member that is a company, by its most frequent legal representative)."""
    reps = contract_representatives(set(c["id"]))
    reps = reps[reps["rep_id"].map(kinds).eq("natural")]
    k = c["contractor_id"].map(kinds)
    out = [pd.DataFrame({"id": c.loc[k.eq("natural"), "id"], "person_id": c.loc[k.eq("natural"), "contractor_id"],
                         "role": "contractor", "w": 1e9})]
    r = c[k.isin(["legal", "group"])][["id", "contractor_id"]].merge(reps, on="id")
    r = r[r["rep_id"] != r["contractor_id"]]
    out.append(pd.DataFrame({"id": r["id"], "person_id": r["rep_id"], "role": "representative", "w": 1e8}))
    members = pd.read_sql("SELECT group_id contractor_id, member_id, share FROM Territorial_Context.GroupMembers", db)
    lr = pd.read_sql("SELECT represented_id member_id, representative_id rep, contracts "
                     "FROM Territorial_Context.LegalRepresentations", db)
    lr = lr[lr["rep"].map(kinds).eq("natural")].sort_values("contracts", ascending=False).drop_duplicates("member_id")
    g = c[k.eq("group")][["id", "contractor_id"]].merge(members, on="contractor_id")
    g["mk"] = g["member_id"].map(kinds)
    nat = g[g["mk"].eq("natural")]
    out.append(pd.DataFrame({"id": nat["id"], "person_id": nat["member_id"], "role": "member", "w": nat["share"].fillna(0)}))
    leg = g[g["mk"].eq("legal")].merge(lr, on="member_id")
    out.append(pd.DataFrame({"id": leg["id"], "person_id": leg["rep"], "role": "member", "w": leg["share"].fillna(0)}))
    b = pd.concat(out, ignore_index=True).sort_values("w", ascending=False).drop_duplicates(["id", "person_id"])
    b = b[b.groupby("id").cumcount() < MAX_BEHIND]
    return b[["id", "person_id", "role"]].astype({"person_id": int})


def build():
    db = connect()
    c = typed_contracts(["id", "entity_nit", "signed", "value", "paid", "contractor_id", "spending_officer_id",
                         "supervisor_id", "school_service"])
    c = c[c["school_service"].notna() & c["contractor_id"].notna()].copy()
    ents = pd.read_sql("SELECT nit entity_nit, municipality_id FROM Territorial_Context.ContractingEntities "
                       "WHERE level = 'TERRITORIAL' AND municipality_id IS NOT NULL", db)
    c = c.merge(ents, on="entity_nit")
    c["id"] = c["id"].astype(str)
    c["year"] = pd.to_datetime(c["signed"], errors="coerce").dt.year
    c["value"] = c["value"].fillna(0)
    # a value a hundred times the entity's median school-service contract, above 10,000 million and less than a
    # tenth paid, is taken as a typing error of the source: the contract keeps its links but weighs nothing
    median = c.groupby("entity_nit")["value"].transform("median")
    odd = (c["value"] > 100 * median) & (c["value"] > 1e10) & (c["paid"].fillna(0) < 0.1 * c["value"])
    (REPO / "output" / "influence_circles").mkdir(parents=True, exist_ok=True)
    c.loc[odd, ["id", "entity_nit", "signed", "value", "paid", "school_service"]].to_csv(
        REPO / "output" / "influence_circles" / "implausible_values.csv", index=False)
    print(f"  implausible values not weighed: {odd.sum():,} contracts, {c.loc[odd, 'value'].sum() / 1e12:,.2f} trillion pesos")
    c.loc[odd, "value"] = 0
    kinds = pd.read_sql("SELECT id, kind FROM Territorial_Context.Parties", db).set_index("id")["kind"]
    for col in ["spending_officer_id", "supervisor_id"]:            # only natural persons sign or supervise
        c[col] = c[col].where(c[col].map(kinds).eq("natural"))
    print(f"  school-service contracts placed in a municipality: {len(c):,}")
    b = behind(db, c, kinds)
    cb = c.merge(b, on="id")
    keep = ["municipality_id", "year", "value", "id"]
    links = []
    for col, rel in [("spending_officer_id", "signed_with"), ("supervisor_id", "supervised")]:
        x = cb.dropna(subset=[col])
        links.append(pd.DataFrame({"a": x[col].astype(int), "b": x["person_id"], "relation": rel, **{k: x[k] for k in keep}}))
    x = c.dropna(subset=["spending_officer_id", "supervisor_id"])
    links.append(pd.DataFrame({"a": x["spending_officer_id"].astype(int), "b": x["supervisor_id"].astype(int),
                               "relation": "officials", **{k: x[k] for k in keep}}))
    pairs = b.merge(b, on="id", suffixes=("", "_b"))
    pairs = pairs[pairs["person_id"] < pairs["person_id_b"]].merge(c[keep], on="id")
    links.append(pd.DataFrame({"a": pairs["person_id"], "b": pairs["person_id_b"], "relation": "partners",
                               **{k: pairs[k] for k in keep}}))
    d = pd.read_sql("SELECT municipality_id, election_year year, donor_party_id a, candidate_party_id b, value, id "
                    "FROM Territorial_Context.CampaignDonations WHERE municipality_id IS NOT NULL "
                    "AND donor_party_id IS NOT NULL AND candidate_party_id IS NOT NULL AND donor_party_id <> candidate_party_id", db)
    d = d[d["a"].map(kinds).eq("natural") & d["b"].map(kinds).eq("natural")].copy()
    d["id"] = "donation:" + d["id"].astype(str)
    d["value"] = d["value"].fillna(0)
    links.append(d.assign(relation="donated_to"))
    e = pd.concat(links, ignore_index=True)
    e = e[e["a"] != e["b"]]
    e = e.groupby(["municipality_id", "a", "b", "relation"], as_index=False).agg(
        contracts=("id", "nunique"), value=("value", "sum"), first_year=("year", "min"), last_year=("year", "max"))
    e[["first_year", "last_year"]] = e[["first_year", "last_year"]].fillna(0).astype(int)
    # every contract (or donation) a person takes part in, once: their strength is the value of these, not of their links
    pc = pd.concat([
        pd.DataFrame({"person_id": x[col].astype(int), "role": role, **{k: x[k] for k in keep}})
        for col, role, x in [("spending_officer_id", "official", c.dropna(subset=["spending_officer_id"])),
                             ("supervisor_id", "supervisor", c.dropna(subset=["supervisor_id"]))]]
        + [pd.DataFrame({"person_id": cb["person_id"], "role": cb["role"], **{k: cb[k] for k in keep}}),
           pd.DataFrame({"person_id": d["a"], "role": "donor", **{k: d[k] for k in keep}}),
           pd.DataFrame({"person_id": d["b"], "role": "candidate", **{k: d[k] for k in keep}})], ignore_index=True)
    linked = set(e["a"]) | set(e["b"])
    pc = pc[pc["person_id"].isin(linked)]
    print(f"  person links: {len(e):,} in {e['municipality_id'].nunique():,} municipalities; persons: {len(linked):,}")
    for rel, n in e["relation"].value_counts().items():
        print(f"    {rel}: {n:,}")
    circles = measures(db, e, pc)
    cur = db.cursor()
    cur.execute("DELETE FROM RelationsAndConclusions.PersonCircles")
    cur.execute("DELETE FROM RelationsAndConclusions.PersonLinks")
    load(cur, "RelationsAndConclusions.PersonLinks", e.rename(columns={"a": "person_a_id", "b": "person_b_id"}),
         ["municipality_id", "person_a_id", "person_b_id", "relation", "contracts", "value", "first_year", "last_year"])
    load(cur, "RelationsAndConclusions.PersonCircles", circles,
         ["scope", "scope_id", "person_id", "main_role", "links", "contracts", "value", "pagerank", "rank_in_scope"])
    db.commit()
    db.close()


def scope_measures(e: pd.DataFrame, pc: pd.DataFrame) -> pd.DataFrame:
    """Per person in one scope: distinct counterparts (the lines they concentrate) and weighted PageRank from the
    links; contracts and value from the contracts they take part in, each counted once; main role, the one in which
    they appear most often. Ranked by counterparts, then contracts."""
    import networkx as nx
    ends = pd.concat([e[["a", "b"]].rename(columns={"a": "p", "b": "q"}), e[["b", "a"]].rename(columns={"b": "p", "a": "q"})])
    m = ends.groupby("p").agg(links=("q", "nunique"))
    once = pc.drop_duplicates(["person_id", "id"])
    m["contracts"] = once.groupby("person_id").size()
    m["value"] = once.groupby("person_id")["value"].sum()
    role = pc.groupby(["person_id", "role"]).size().reset_index(name="n").sort_values("n", ascending=False)
    m["main_role"] = role.drop_duplicates("person_id").set_index("person_id")["role"]
    g = nx.Graph()
    w = e.groupby(["a", "b"])["value"].sum()
    g.add_weighted_edges_from((a, b, np.log1p(v) + 1) for (a, b), v in w.items())
    m["pagerank"] = pd.Series(nx.pagerank(g, weight="weight", max_iter=200, tol=1e-6))
    m = m.fillna({"contracts": 0, "value": 0, "main_role": "contractor"})
    m = m.sort_values(["links", "contracts"], ascending=False)
    m["rank_in_scope"] = np.arange(1, len(m) + 1)
    return m.rename_axis("person_id").reset_index()


def regions(db) -> pd.DataFrame:
    """DNP's region and SGR subregion of each municipality (TerriData, latest year), into Regions and
    MunicipalityRegions; a subregion is named with its department, since names repeat ('Norte', 'Centro')."""
    q = ("SELECT m.municipality_id, t.label FROM Territorial_Context.MunicipalIndicators m "
         "JOIN Territorial_Context.TerriDataCategories t ON t.id = m.category_id WHERE m.indicator_code = %s "
         "AND m.year = (SELECT MAX(year) FROM Territorial_Context.MunicipalIndicators WHERE indicator_code = %s)")
    reg = pd.read_sql(q, db, params=("010010002", "010010002")).drop_duplicates("municipality_id")
    sub = pd.read_sql(q, db, params=("010010003", "010010003")).drop_duplicates("municipality_id")
    mun = pd.read_sql("SELECT m.id municipality_id, m.department_id, d.name dept FROM RelationsAndConclusions.Municipalities m "
                      "JOIN RelationsAndConclusions.Departments d ON d.id = m.department_id", db)
    sub = sub.merge(mun, on="municipality_id")
    sub["name"] = sub["dept"].str.title() + " - " + sub["label"]
    r = pd.DataFrame({"name": sorted(reg["label"].unique())})
    r["id"], r["kind"], r["department_id"] = np.arange(1, len(r) + 1), "region", None
    s = sub.drop_duplicates("name").sort_values(["department_id", "name"])[["name", "department_id"]].reset_index(drop=True)
    s["id"], s["kind"] = np.arange(100, 100 + len(s)), "subregion"
    cat = pd.concat([r, s], ignore_index=True)
    links = pd.concat([reg.merge(r, left_on="label", right_on="name")[["municipality_id", "id"]],
                       sub.merge(s, on="name")[["municipality_id", "id"]]]).rename(columns={"id": "region_id"})
    cur = db.cursor()
    cur.execute("DELETE FROM RelationsAndConclusions.MunicipalityRegions")
    cur.execute("DELETE FROM RelationsAndConclusions.Regions")
    load(cur, "RelationsAndConclusions.Regions", cat.astype({"department_id": "Int64"}), ["id", "kind", "name", "department_id"])
    load(cur, "RelationsAndConclusions.MunicipalityRegions", links, ["municipality_id", "region_id"])
    db.commit()
    kind = cat.set_index("id")["kind"]
    links["kind"] = links["region_id"].map(kind)
    return links.pivot(index="municipality_id", columns="kind", values="region_id").reset_index()


def measures(db, e: pd.DataFrame, pc: pd.DataFrame) -> pd.DataFrame:
    place = pd.read_sql("SELECT id municipality_id, department_id FROM RelationsAndConclusions.Municipalities", db)
    place = place.merge(regions(db), on="municipality_id", how="left")
    e, pc = e.merge(place, on="municipality_id"), pc.merge(place, on="municipality_id")
    out = [scope_measures(e, pc).assign(scope="national", scope_id=0)]
    for scope, col in [("region", "region"), ("department", "department_id"), ("subregion", "subregion"),
                       ("municipality", "municipality_id")]:
        parts = dict(list(pc.dropna(subset=[col]).groupby(col)))
        for k, g in e.dropna(subset=[col]).groupby(col):
            out.append(scope_measures(g, parts[k]).assign(scope=scope, scope_id=int(k)))
    out = pd.concat(out, ignore_index=True)
    print(f"  circles: {len(out):,} person-scope rows")
    return out


# ------------------------------------------------------------------ the network of one scope
WHERE = {"national": "",
         "region": "JOIN RelationsAndConclusions.MunicipalityRegions r ON r.municipality_id = l.municipality_id "
                   "WHERE r.region_id = %s",
         "subregion": "JOIN RelationsAndConclusions.MunicipalityRegions r ON r.municipality_id = l.municipality_id "
                      "WHERE r.region_id = %s",
         "department": "JOIN RelationsAndConclusions.Municipalities m ON m.id = l.municipality_id WHERE m.department_id = %s",
         "municipality": "WHERE l.municipality_id = %s"}


def network(db, scope: str, scope_id: int, hubs: int, ring: int):
    """The persons who concentrate the most lines in a scope (`hubs`), each with up to `ring` of the persons they are
    tied to (those they repeat with most), and every line among all of them. Returns persons and lines."""
    links = pd.read_sql("SELECT l.person_a_id a, l.person_b_id b, l.relation, SUM(l.contracts) contracts, SUM(l.value) value, "
                        "COUNT(DISTINCT l.municipality_id) places "
                        f"FROM RelationsAndConclusions.PersonLinks l {WHERE[scope]} GROUP BY l.person_a_id, l.person_b_id, l.relation",
                        db, params=(scope_id,) if scope != "national" else None)
    top = pd.read_sql("SELECT person_id FROM RelationsAndConclusions.PersonCircles WHERE scope = %s AND scope_id = %s "
                      "AND rank_in_scope <= %s", db, params=(scope, scope_id, hubs))["person_id"]
    near = links[links["a"].isin(top) | links["b"].isin(top)].copy()
    near["hub"] = near["a"].where(near["a"].isin(top), near["b"])
    near["other"] = near["b"].where(near["a"] == near["hub"], near["a"])
    near = near.sort_values(["contracts", "value"], ascending=False).drop_duplicates(["hub", "other"])
    ids = set(top) | set(near.groupby("hub").head(ring)["other"])
    if not ids:
        return pd.DataFrame(), links.iloc[0:0]
    marks = ",".join(["%s"] * len(ids))
    persons = pd.read_sql("SELECT c.person_id, c.main_role, c.links, c.contracts, c.value, c.rank_in_scope, p.name, "
                          "(SELECT COUNT(*) FROM RelationsAndConclusions.PersonCircles x WHERE x.scope = 'municipality' "
                          " AND x.person_id = c.person_id) municipalities "
                          "FROM RelationsAndConclusions.PersonCircles c JOIN Territorial_Context.Parties p ON p.id = c.person_id "
                          f"WHERE c.scope = %s AND c.scope_id = %s AND c.person_id IN ({marks})", db,
                          params=(scope, scope_id, *[int(i) for i in ids]))
    persons["hub"] = persons["person_id"].isin(top)
    lines = links[links["a"].isin(ids) & links["b"].isin(ids)]
    lines = lines.groupby(["a", "b"], as_index=False).agg(
        relation=("relation", lambda r: ", ".join(sorted(set(r)))), contracts=("contracts", "sum"),
        value=("value", "sum"), main=("relation", "first"))
    return persons, lines


def short(name) -> str:
    return " ".join(str(name).split()[:4]).title()


def draw(persons: pd.DataFrame, lines: pd.DataFrame, title: str, path: Path, labels: int) -> bool:
    """A static picture of the network: size and name size by the lines each person concentrates."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import networkx as nx
    from matplotlib.lines import Line2D
    if persons.empty or lines.empty:
        return False
    g = nx.Graph()
    for r in lines.itertuples(index=False):
        g.add_edge(r.a, r.b, relation=r.main, contracts=r.contracts)
    c = persons.set_index("person_id").reindex(list(g.nodes))
    deg = c["links"].clip(lower=1)
    pos = nx.spring_layout(g, k=1.8 / np.sqrt(g.number_of_nodes()), iterations=250, seed=103)
    fig, ax = plt.subplots(figsize=(16, 13), dpi=110)
    for rel, colour in EDGE_COLOURS.items():
        es = [(a, b) for a, b, d in g.edges(data=True) if d["relation"] == rel]
        if es:
            n = np.array([g.edges[x]["contracts"] for x in es], dtype=float)
            nx.draw_networkx_edges(g, pos, edgelist=es, edge_color=colour, alpha=0.35, ax=ax,
                                   width=0.3 + 2.5 * np.sqrt(n) / np.sqrt(max(n.max(), 1)))
    nx.draw_networkx_nodes(g, pos, nodelist=list(c.index), ax=ax, linewidths=0.5, edgecolors="white",
                           node_size=(12 + 900 * np.sqrt(deg / deg.max())).values,
                           node_color=[ROLE_COLOURS.get(r, "#999999") for r in c["main_role"]])
    top = c.sort_values("links", ascending=False).head(labels)
    dmax = top["links"].max()
    fig.canvas.draw()
    placed = []
    for pid, r in top.iterrows():
        k = np.sqrt(r["links"] / dmax)
        for step in [0, 1, -1, 2, -2, 3, -3]:
            t = ax.annotate(f"{short(r['name'])} ({int(r['links'])})", pos[pid], textcoords="offset points",
                            xytext=(0, 6 + 9 * k + 10 * step), ha="center", va="bottom", fontsize=6 + 9 * k,
                            fontweight="bold" if k > 0.6 else "normal",
                            bbox=dict(boxstyle="round,pad=0.12", fc="white", ec="none", alpha=0.75))
            box = t.get_window_extent(fig.canvas.get_renderer()).expanded(1.02, 1.1)
            if not any(box.overlaps(b) for b in placed):
                placed.append(box)
                break
            t.remove()
    handles = [Line2D([], [], marker="o", ls="", color=col, markersize=9, label=ROLE_NAMES[k])
               for k, col in ROLE_COLOURS.items() if k in set(c["main_role"])]
    handles += [Line2D([], [], color=col, lw=2.5, label=k.replace("_", " ")) for k, col in EDGE_COLOURS.items()
                if k in set(nx.get_edge_attributes(g, "relation").values())]
    ax.legend(handles=handles, loc="lower left", fontsize=8, frameon=False, ncol=2)
    ax.set_title(title, fontsize=13, loc="left")
    ax.text(0, -0.02, "Size and name: the number of persons each one is tied to (in brackets). Lines: thicker, more "
                      "contracts. A link is a pattern in public records, not an accusation.",
            transform=ax.transAxes, fontsize=8, color="#555555")
    ax.axis("off")
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)
    return True


INTERACTIVE = """<!doctype html><html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>__TITLE__</title>
<script src="https://unpkg.com/vis-network@9.1.9/standalone/umd/vis-network.min.js"></script>
<style>
:root{--bg:#fff;--fg:#1a1a1a;--muted:#666;--line:#e3e3e3}
@media (prefers-color-scheme:dark){:root{--bg:#16181c;--fg:#e8e8e8;--muted:#9a9a9a;--line:#33363c}}
body{margin:0;font-family:system-ui,sans-serif;background:var(--bg);color:var(--fg);display:flex;height:100vh}
#net{flex:1;min-width:0}#side{width:340px;border-left:1px solid var(--line);padding:12px 14px;overflow:auto;font-size:13px}
h1{font-size:15px;margin:0 0 6px}p{color:var(--muted);margin:4px 0 10px;line-height:1.35}
input{width:100%;box-sizing:border-box;padding:6px;margin:6px 0;background:var(--bg);color:var(--fg);border:1px solid var(--line)}
li{margin:3px 0}.k{display:inline-block;width:10px;height:10px;border-radius:50%;margin-right:5px}
a{color:inherit}@media (max-width:700px){body{flex-direction:column}#side{width:auto;height:40vh;border-left:0;border-top:1px solid var(--line)}}
</style></head><body><div id="net"></div><div id="side">
<h1>__TITLE__</h1><p>Each point is a person; the larger the point and the name, the more persons they are tied to.
Zoom in to see every name. Click a person to see who they are tied to. A link is a pattern in public records, not an accusation.</p>
<input id="q" list="names" placeholder="Search a name"><datalist id="names"></datalist>
<div id="legend"></div><div id="info"></div><p><a href="index.html">All networks</a></p></div>
<script>
const DATA = __DATA__;
const ROLES = __ROLES__, EDGES = __EDGES__;
const nodes = new vis.DataSet(DATA.nodes.map(n => ({id: n.id, label: n.label, value: n.links, title: n.tip,
  color: {background: ROLES[n.role][0], border: ROLES[n.role][0]}, font: {color: getComputedStyle(document.body).color}})));
const edges = new vis.DataSet(DATA.edges.map((e, i) => ({id: i, from: e.a, to: e.b, value: e.contracts, title: e.tip,
  color: {color: EDGES[e.main], opacity: 0.45}})));
const net = new vis.Network(document.getElementById('net'), {nodes, edges}, {
  nodes: {shape: 'dot', scaling: {min: 4, max: 60, label: {enabled: true, min: 10, max: 70, drawThreshold: 4, maxVisible: 70}}},
  edges: {scaling: {min: 0.5, max: 7}, smooth: false},
  physics: {solver: 'forceAtlas2Based', forceAtlas2Based: {gravitationalConstant: -60, springLength: 90},
            stabilization: {iterations: 400}},
  interaction: {hover: true, tooltipDelay: 120}});
net.once('stabilizationIterationsDone', () => { net.setOptions({physics: false}); net.fit(); });
const byId = Object.fromEntries(DATA.nodes.map(n => [n.id, n]));
const legend = document.getElementById('legend');
for (const [k, v] of Object.entries(ROLES)) if (DATA.nodes.some(n => n.role === k)) {
  const d = document.createElement('div'); const s = document.createElement('span'); s.className = 'k';
  s.style.background = v[0]; d.append(s, v[1]); legend.append(d); }
const dl = document.getElementById('names');
DATA.nodes.forEach(n => { const o = document.createElement('option'); o.value = n.full; dl.append(o); });
function show(id) {
  const n = byId[id]; const info = document.getElementById('info'); info.replaceChildren();
  if (!n) { nodes.update(DATA.nodes.map(x => ({id: x.id, opacity: 1}))); return; }
  const near = new Set(net.getConnectedNodes(id)); near.add(id);
  nodes.update(DATA.nodes.map(x => ({id: x.id, opacity: near.has(x.id) ? 1 : 0.12})));
  const h = document.createElement('h1'); h.textContent = n.full; info.append(h);
  const p = document.createElement('p'); p.textContent = n.tip; info.append(p);
  const ul = document.createElement('ul');
  DATA.edges.filter(e => e.a === id || e.b === id).sort((x, y) => y.contracts - x.contracts).forEach(e => {
    const o = byId[e.a === id ? e.b : e.a]; const li = document.createElement('li');
    li.textContent = o.full + ': ' + e.tip; li.style.cursor = 'pointer'; li.onclick = () => { net.focus(o.id, {scale: 1.2}); show(o.id); };
    ul.append(li); });
  info.append(ul);
}
net.on('click', p => show(p.nodes[0]));
document.getElementById('q').addEventListener('change', ev => {
  const n = DATA.nodes.find(x => x.full === ev.target.value);
  if (n) { net.selectNodes([n.id]); net.focus(n.id, {scale: 1.4, animation: true}); show(n.id); } });
</script></body></html>"""


def interactive(persons: pd.DataFrame, lines: pd.DataFrame, title: str, path: Path) -> bool:
    """The network as a page: zoom, search a name, click a person to light up who they are tied to."""
    import json
    if persons.empty or lines.empty:
        return False
    used = set(lines["a"]) | set(lines["b"])
    p = persons[persons["person_id"].isin(used)]
    nodes = [{"id": int(r.person_id), "label": short(r.name), "full": str(r.name), "role": r.main_role,
              "links": int(r.links),
              "tip": f"{ROLE_NAMES.get(r.main_role, r.main_role)}; tied to {int(r.links)} persons; {int(r.contracts)} "
                     f"contracts; {r.value / 1e6:,.0f} million pesos; in {int(r.municipalities)} municipalities"}
             for r in p.itertuples(index=False)]
    edges = [{"a": int(r.a), "b": int(r.b), "main": r.main, "contracts": int(r.contracts),
              "tip": f"{r.relation.replace('_', ' ')}: {int(r.contracts)} contracts, {r.value / 1e6:,.0f} million"}
             for r in lines.itertuples(index=False)]
    roles = {k: [v, ROLE_NAMES[k]] for k, v in ROLE_COLOURS.items()}
    safe = lambda o: json.dumps(o, ensure_ascii=False).replace("</", "<\\/")  # noqa: E731
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(INTERACTIVE.replace("__TITLE__", html.escape(title)).replace("__DATA__", safe({"nodes": nodes, "edges": edges}))
                    .replace("__ROLES__", safe(roles)).replace("__EDGES__", safe(EDGE_COLOURS)), encoding="utf-8")
    return True


def matrix(persons: pd.DataFrame, lines: pd.DataFrame, n: int) -> pd.DataFrame:
    """For the persons who concentrate the most lines: role, persons tied, contracts, value, municipalities, and the
    persons they repeat with most."""
    names = persons.set_index("person_id")["name"]
    both = pd.concat([lines.rename(columns={"a": "p", "b": "q"}), lines.rename(columns={"b": "p", "a": "q"})])
    rows = []
    for r in persons[persons["hub"]].sort_values("rank_in_scope").head(n).itertuples(index=False):
        ties = both[both["p"] == r.person_id].sort_values("contracts", ascending=False).head(4)
        rows.append({"rank": r.rank_in_scope, "person": r.name, "main role": ROLE_NAMES.get(r.main_role, r.main_role),
                     "persons tied": r.links, "contracts": r.contracts, "municipalities": r.municipalities,
                     "value (millions)": round(r.value / 1e6),
                     "repeats most with": "; ".join(f"{names.get(t.q, t.q)} ({t.relation.replace('_', ' ')}, "
                                                    f"{t.contracts} contracts)" for t in ties.itertuples())})
    return pd.DataFrame(rows)


# ------------------------------------------------------------------ the network between subregions
def centroids() -> pd.DataFrame:
    path = REPO / "cache" / "geography" / "centroids.csv"
    if not path.is_file():
        import geopandas as gpd
        g = gpd.read_file(REPO / "cache" / "geography" / "municipalities.geojson")
        code = g["CODIGO"] if "CODIGO" in g else g["COD_MUNICI"]
        pts = g.to_crs(3116).geometry.centroid.to_crs(4326)
        pd.DataFrame({"municipality_id": pd.to_numeric(code, errors="coerce"), "lon": pts.x, "lat": pts.y}).dropna() \
            .astype({"municipality_id": int}).to_csv(path, index=False)
        outline = g.assign(geometry=g.geometry.simplify(0.01)).dissolve(by="COD_DEPART")[["geometry"]]
        outline.to_file(REPO / "cache" / "geography" / "departments_simple.geojson", driver="GeoJSON")
    return pd.read_csv(path)


def bridges(db):
    """Subregions tied by the persons who act in both: a person with lines in several subregions is a bridge."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import geopandas as gpd
    c = pd.read_sql("SELECT c.scope_id region_id, c.person_id, c.links, p.name FROM RelationsAndConclusions.PersonCircles c "
                    "JOIN Territorial_Context.Parties p ON p.id = c.person_id WHERE c.scope = 'subregion'", db)
    reg = pd.read_sql("SELECT id region_id, name FROM RelationsAndConclusions.Regions WHERE kind = 'subregion'", db)
    mr = pd.read_sql("SELECT municipality_id, region_id FROM RelationsAndConclusions.MunicipalityRegions WHERE region_id >= 100", db)
    xy = mr.merge(centroids(), on="municipality_id").groupby("region_id")[["lon", "lat"]].mean()
    multi = c[c.groupby("person_id")["region_id"].transform("nunique") > 1]
    pairs = multi.merge(multi, on="person_id")
    pairs = pairs[pairs["region_id_x"] < pairs["region_id_y"]]
    e = pairs.groupby(["region_id_x", "region_id_y"]).size().rename("persons").reset_index()
    e = e[e["persons"] >= MIN_SHARED]                      # one shared person is noise at this scale
    size = c.groupby("region_id")["person_id"].nunique()
    fig, ax = plt.subplots(figsize=(12, 14), dpi=110)
    outline = REPO / "cache" / "geography" / "departments_simple.geojson"
    if outline.is_file():
        gpd.read_file(outline).boundary.plot(ax=ax, color="#bbbbbb", lw=0.5)
    m = e["persons"].max() if len(e) else 1
    for r in e.sort_values("persons").itertuples(index=False):
        if r.region_id_x in xy.index and r.region_id_y in xy.index:
            a, b = xy.loc[r.region_id_x], xy.loc[r.region_id_y]
            ax.plot([a.lon, b.lon], [a.lat, b.lat], color="#d1495b", alpha=0.15 + 0.6 * r.persons / m,
                    lw=0.3 + 5 * r.persons / m)
    deg = e.melt(value_vars=["region_id_x", "region_id_y"], id_vars="persons").groupby("value")["persons"].sum()
    pts = xy.join(size.rename("n")).join(deg.rename("bridged")).fillna(0)
    ax.scatter(pts["lon"], pts["lat"], s=10 + 400 * np.sqrt(pts["n"] / pts["n"].max()), color="#3b6fb6", alpha=0.8,
               edgecolors="white", zorder=3)
    names = reg.set_index("region_id")["name"]
    for rid, r in pts.sort_values("bridged", ascending=False).head(30).iterrows():
        ax.annotate(names.get(rid, rid), (r.lon, r.lat), fontsize=7 + 5 * np.sqrt(r.bridged / max(pts["bridged"].max(), 1)),
                    xytext=(4, 4), textcoords="offset points", zorder=4)
    ax.set_title("Subregions tied by the persons who act in both (school-service contracts and 2019 donations)",
                 loc="left", fontsize=12)
    ax.text(0, -0.03, f"Point: persons with lines in the subregion. Line: {MIN_SHARED} or more persons with lines in both "
                      "subregions; thicker, more persons.",
            transform=ax.transAxes, fontsize=8, color="#555555")
    ax.set_axis_off()
    fig.savefig(DOCS / "subregions_bridges.png", bbox_inches="tight")
    plt.close(fig)
    who = multi.groupby(["person_id", "name"]).agg(subregions=("region_id", "nunique"), links=("links", "sum")).reset_index()
    who["where"] = who["person_id"].map(multi.groupby("person_id")["region_id"].apply(
        lambda s: "; ".join(sorted(names.get(i, str(i)) for i in s.unique()))))
    who = who.sort_values(["subregions", "links"], ascending=False).head(40)
    print(f"  bridges: {len(e):,} pairs of subregions sharing {MIN_SHARED} persons or more; "
          f"{multi['person_id'].nunique():,} persons in more than one subregion")
    return who[["name", "subregions", "links", "where"]].rename(columns={"name": "person", "links": "persons tied"})


# ------------------------------------------------------------------ pages
MIN_SHARED = 3                      # persons two subregions must share to be drawn as tied
SIZES = {"national": (80, 15), "region": (60, 12), "department": (40, 12), "subregion": (30, 10), "municipality": (20, 10)}


def render(targets):
    db = connect()
    reg = pd.read_sql("SELECT id, kind, name FROM RelationsAndConclusions.Regions", db)
    deps = pd.read_sql("SELECT id, name FROM RelationsAndConclusions.Departments", db)
    scopes = [("national", 0, "Colombia")]
    scopes += [("region", int(r.id), r.name) for r in reg[reg.kind == "region"].itertuples()]
    scopes += [("department", int(r.id), r.name.title()) for r in deps.itertuples()]
    scopes += [("subregion", int(r.id), r.name) for r in reg[reg.kind == "subregion"].itertuples()]
    scopes += [("municipality", int(t), t) for t in targets if t.isdigit()]
    if "all" not in targets:
        scopes = [s for s in scopes if s[0] in targets or str(s[1]) in targets]
    pages = []
    for scope, k, name in scopes:
        persons, lines = network(db, scope, k, *SIZES[scope])
        stem = "national" if scope == "national" else f"{scope}_{k}"
        title = f"Circles of influence: {name}"
        if not interactive(persons, lines, title, DOCS / f"{stem}.html"):
            continue
        img = scope in ("national", "region", "department") and draw(persons, lines, title, DOCS / f"{stem}.png",
                                                                     {"national": 40, "region": 30}.get(scope, 22))
        pages.append((scope, name, stem, img, matrix(persons, lines, 15)))
    print(f"  networks: {len(pages)}")
    who = bridges(db) if "all" in targets else None
    db.close()
    index(pages, who)


def index(pages, who):
    css = (":root{--bg:#fff;--fg:#1a1a1a;--line:#e5e5e5;--head:#f4f4f4}"
           "@media (prefers-color-scheme:dark){:root{--bg:#16181c;--fg:#e8e8e8;--line:#33363c;--head:#22252a}}"
           "body{font-family:system-ui,sans-serif;margin:0 auto;padding:16px;max-width:1300px;background:var(--bg);color:var(--fg)}"
           "img{max-width:100%;border:1px solid var(--line)}table{border-collapse:collapse;font-size:12px;margin:8px 0 28px;"
           "display:block;overflow-x:auto}td,th{border-bottom:1px solid var(--line);padding:4px 8px;text-align:left;"
           "vertical-align:top}th{background:var(--head)}a{color:inherit}.list a{margin-right:12px;line-height:1.8}")
    out = ["<h1>Circles of influence by person</h1><p>Who is tied to whom through the school-service contracts of "
           "SECOP II and the 2019 campaign donations (decision 103). Each point is a person; a company or consortium is "
           "replaced by the persons behind it in each contract. The larger the name, the more persons it is tied to. "
           "Each network opens as a page to zoom, search a name and click a person to see who they are tied to. "
           "A link is a pattern in public records, not an accusation (decision 61).</p>"]
    if (DOCS / "galaxy.html").is_file():
        out.append("<h2>The galaxy and the map of groups</h2><p><a href='galaxy.html'>The galaxy of influence</a>: every "
                   "person a star, coloured by its group; names appear as one zooms in (decision 105). "
                   "<a href='groups_by_municipality.csv'>Groups by municipality</a> (CSV).</p>"
                   "<img src='groups_map.png' alt='map of the groups of influence'>")
    for scope, label in [("national", "Colombia"), ("region", "Regions"), ("department", "Departments"),
                         ("subregion", "Subregions"), ("municipality", "Municipalities")]:
        ps = [p for p in pages if p[0] == scope]
        if ps:
            out.append(f"<h2>{label}</h2><div class='list'>" + " ".join(
                f"<a href='{p[2]}.html'>{html.escape(str(p[1]))}</a>" for p in ps) + "</div>")
    if who is not None:
        out.append("<h2>Between subregions</h2><img src='subregions_bridges.png' alt='subregions tied by shared persons'>"
                   "<h3>Persons who act in the most subregions</h3>" + who.to_html(index=False, border=0))
    for scope, name, stem, img, m in pages:
        if scope in ("national", "region", "department"):
            out.append(f"<h2 id='{stem}'>{html.escape(str(name))}</h2><p><a href='{stem}.html'>Open the network</a></p>"
                       + (f"<img src='{stem}.png' alt='network of {html.escape(str(name))}'>" if img else "")
                       + m.to_html(index=False, border=0))
    (DOCS / "index.html").write_text("<!doctype html><html lang='en'><head><meta charset='utf-8'>"
                                     "<meta name='viewport' content='width=device-width,initial-scale=1'>"
                                     f"<title>Circles of influence</title><style>{css}</style></head><body>"
                                     + "".join(out) + "</body></html>", encoding="utf-8")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "build"
    if cmd == "build":
        build()
    else:
        render(sys.argv[2:] or ["all"])

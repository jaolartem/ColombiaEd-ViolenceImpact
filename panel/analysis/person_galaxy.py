"""
Groups of influence and the galaxy of persons (decision 105), from the network of persons of decision 103
(RelationsAndConclusions.PersonLinks).

- Groups: the communities of the national network of persons (Louvain, weighted by the contracts each line carries,
  fixed seed). A group is a set of persons who are tied more among themselves than with the rest; it is a pattern
  in public records, not an organisation and not an accusation (decision 61). Each group is known by its most
  connected person. Into RelationsAndConclusions.PersonGroups, PersonGroupMembers and PersonGroupPlaces (the lines
  of each group in each municipality: whole when both persons belong to it, half when one does).
- The galaxy (docs/reports/influence_circles/galaxy.html): every person a star, sized by the persons tied to them
  and coloured by group. Groups are laid out as clusters (the network between groups, then pushed apart so that
  none overlaps), each group's persons inside its cluster. The page draws the names that fit: from far away only
  the most connected, and more appear as one zooms in, never on top of each other.
- The map (docs/reports/influence_circles/groups_map.png): each municipality in the colour of the group that holds
  most of its lines, paler when that group holds less of them.

- The description (docs/reports/influence_circles/groups.html): the core (the giant connected part) and the islands,
  the group at the centre (betweenness in the network between groups; gold), each group's entities, services and
  how much it is a star around one person, and the nodal persons who tie groups (RelationsAndConclusions.PersonBridges).

    python -m panel.analysis.person_galaxy [groups] [describe] [galaxy] [map]      (no argument: all four)
"""
import colorsys
import html
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from panel.load_db import connect, load

REPO = Path(__file__).resolve().parents[2]
DOCS = REPO / "docs" / "reports" / "influence_circles"
GEO = REPO / "cache" / "geography"
SEED = 105
NAMED = 40                          # groups with a colour of their own; the rest share muted tones
PALETTE = ["#e6194b", "#3cb44b", "#ffe119", "#4363d8", "#f58231", "#911eb4", "#46f0f0", "#f032e6", "#bcf60c",
           "#fabebe", "#008080", "#e6beff", "#9a6324", "#fffac8", "#800000", "#aaffc3", "#808000", "#ffd8b1",
           "#000075", "#2e8b57", "#ff7f50", "#7fffd4", "#dc143c", "#00bfff", "#adff2f", "#da70d6", "#cd853f",
           "#1e90ff", "#ff1493", "#00fa9a", "#ffa07a", "#9370db", "#3cb371", "#b8860b", "#ff6347", "#40e0d0",
           "#ee82ee", "#6b8e23", "#d2691e", "#87cefa"]
ROLES = ["official", "supervisor", "contractor", "representative", "member", "donor", "candidate"]


def lines(db) -> pd.DataFrame:
    return pd.read_sql("SELECT person_a_id a, person_b_id b, municipality_id, SUM(contracts) contracts, SUM(value) value "
                       "FROM RelationsAndConclusions.PersonLinks GROUP BY person_a_id, person_b_id, municipality_id", db)


def groups():
    import networkx as nx
    db = connect()
    e = lines(db)
    w = e.groupby(["a", "b"])["contracts"].sum()
    g = nx.Graph()
    g.add_weighted_edges_from((a, b, float(c)) for (a, b), c in w.items())
    found = nx.community.louvain_communities(g, weight="weight", seed=SEED)
    members = pd.DataFrame([(p, i) for i, c in enumerate(found) for p in c], columns=["person_id", "group"])
    links = pd.read_sql("SELECT person_id, links FROM RelationsAndConclusions.PersonCircles WHERE scope = 'national'", db)
    members = members.merge(links, on="person_id", how="left").fillna({"links": 0})
    # number groups by size: group 1 is the largest
    size = members.groupby("group").size().sort_values(ascending=False)
    order = {k: i + 1 for i, k in enumerate(size.index)}
    members["group_id"] = members["group"].map(order)
    head = members.sort_values("links", ascending=False).drop_duplicates("group_id").set_index("group_id")["person_id"]
    gid = members.set_index("person_id")["group_id"]
    e["ga"], e["gb"] = e["a"].map(gid), e["b"].map(gid)
    halves = pd.concat([e.assign(group_id=e["ga"], share=np.where(e["ga"] == e["gb"], 1.0, 0.5)),
                        e[e["ga"] != e["gb"]].assign(group_id=e["gb"], share=0.5)])
    places = halves.assign(lines=halves["share"], contracts=halves["contracts"] * halves["share"],
                           value=halves["value"] * halves["share"]).groupby(["group_id", "municipality_id"], as_index=False)[
        ["lines", "contracts", "value"]].sum()
    dept = pd.read_sql("SELECT id municipality_id, department_id FROM RelationsAndConclusions.Municipalities", db)
    reach = places.merge(dept, on="municipality_id").groupby("group_id").agg(
        municipalities=("municipality_id", "nunique"), departments=("department_id", "nunique"),
        contracts=("contracts", "sum"), value=("value", "sum"))
    summary = pd.DataFrame({"id": size.index.map(order), "persons": size.values}).set_index("id")
    summary = summary.join(reach).join(head.rename("head_person_id")).reset_index()
    summary[["municipalities", "departments"]] = summary[["municipalities", "departments"]].fillna(0).astype(int)
    cur = db.cursor()
    for t in ("PersonGroupPlaces", "PersonGroupMembers", "PersonGroups"):
        cur.execute(f"DELETE FROM RelationsAndConclusions.{t}")
    load(cur, "RelationsAndConclusions.PersonGroups", summary,
         ["id", "persons", "municipalities", "departments", "contracts", "value", "head_person_id"])
    load(cur, "RelationsAndConclusions.PersonGroupMembers", members, ["person_id", "group_id"])
    load(cur, "RelationsAndConclusions.PersonGroupPlaces", places, ["group_id", "municipality_id", "lines", "contracts", "value"])
    db.commit()
    db.close()
    big = summary[summary["persons"] >= 100]
    print(f"  groups: {len(summary):,}; {len(big)} of 100 persons or more, holding {big['persons'].sum():,} of "
          f"{summary['persons'].sum():,} persons; in more than one department: {(summary['departments'] > 1).sum():,}")


def leaders(db) -> pd.DataFrame:
    """For each municipality, the group that holds most of its lines (contracts on them), and that group's share."""
    places = pd.read_sql("SELECT group_id, municipality_id, contracts FROM RelationsAndConclusions.PersonGroupPlaces", db)
    places["total"] = places.groupby("municipality_id")["contracts"].transform("sum")
    top = places.sort_values("contracts", ascending=False).drop_duplicates("municipality_id").copy()
    top["share"] = top["contracts"] / top["total"].where(top["total"] > 0)
    return top


CENTRE, ISLAND = "#ffd24a", "#5d6675"          # the group at the centre of the network; groups outside the giant component


def colours(db, n_groups: int) -> dict:
    """A colour per group, the same in the galaxy and the map: gold for the group at the centre of the network (the
    highest betweenness between groups, once `describe` has run); the palette for the NAMED groups that lead the most
    municipalities (then the largest); slate for the islands outside the giant component; muted tones for the rest."""
    g = pd.read_sql("SELECT id, persons, in_core, betweenness FROM RelationsAndConclusions.PersonGroups", db).set_index("id")
    leads = leaders(db).groupby("group_id").size().reindex(g.index, fill_value=0)
    centre = g["betweenness"].idxmax() if g["betweenness"].notna().any() else None
    order = pd.DataFrame({"leads": leads, "persons": g["persons"]}).sort_values(["leads", "persons"], ascending=False).index
    out, k = {}, 0
    for i, gid in enumerate(order):
        if gid == centre:
            out[int(gid)] = CENTRE
        elif g.loc[gid, "in_core"] == 0:
            out[int(gid)] = ISLAND
        elif k < NAMED:
            out[int(gid)] = PALETTE[k]
            k += 1
        else:
            r, gg, bb = colorsys.hls_to_rgb((i * 0.618034) % 1, 0.5, 0.25)
            out[int(gid)] = f"#{int(r * 255):02x}{int(gg * 255):02x}{int(bb * 255):02x}"
    return out


# ------------------------------------------------------------------ the core, the groups and the bridges
def describe():
    """Measures each group (in the core or an island, how much it is a star around one person, how many groups it
    touches, its betweenness in the network between groups) and each person's place between groups (groups touched,
    lines to other groups, participation, betweenness sampled over 600 sources), and writes the page of groups."""
    import networkx as nx
    from panel.secop_tables import typed_contracts
    db = connect()
    gid = pd.read_sql("SELECT person_id, group_id FROM RelationsAndConclusions.PersonGroupMembers", db) \
        .set_index("person_id")["group_id"]
    e = pd.read_sql("SELECT person_a_id a, person_b_id b, SUM(contracts) w FROM RelationsAndConclusions.PersonLinks "
                    "GROUP BY person_a_id, person_b_id", db)
    g = nx.Graph()
    g.add_weighted_edges_from(e.itertuples(index=False, name=None))
    giant = max(nx.connected_components(g), key=len)
    e["ga"], e["gb"] = e["a"].map(gid), e["b"].map(gid)
    inner = e[e["ga"] == e["gb"]]
    deg = pd.concat([inner[["a", "ga"]].set_axis(["p", "g"], axis=1), inner[["b", "gb"]].set_axis(["p", "g"], axis=1)]) \
        .groupby(["g", "p"]).size()
    size = gid.value_counts()
    groups = pd.DataFrame({"in_core": gid.index.isin(giant)}, index=gid.index).groupby(gid)["in_core"].mean().ge(0.5).astype(int)
    groups = groups.to_frame().join((deg.groupby(level=0).max() / size).rename("hub_share"))
    gg = nx.Graph()
    for (x, y), w in e[e["ga"] != e["gb"]].groupby(["ga", "gb"])["w"].sum().items():
        gg.add_edge(int(x), int(y), weight=w)
    groups["groups_linked"] = pd.Series(dict(gg.degree()))
    groups["betweenness"] = pd.Series(nx.betweenness_centrality(gg))
    groups = groups.fillna({"groups_linked": 0, "betweenness": 0}).rename_axis("id").reset_index()
    cur = db.cursor()
    cur.executemany("UPDATE RelationsAndConclusions.PersonGroups SET in_core = %s, hub_share = %s, groups_linked = %s, "
                    "betweenness = %s WHERE id = %s",
                    [(int(r.in_core), float(r.hub_share) if pd.notna(r.hub_share) else None, int(r.groups_linked),
                      float(r.betweenness), int(r.id)) for r in groups.itertuples()])
    sub = g.subgraph(giant)
    bc = nx.betweenness_centrality(sub, k=min(600, len(giant)), seed=SEED)
    rows = []
    for p in g.nodes:
        own, nb = gid[p], [gid[q] for q in g.neighbors(p)]
        share = pd.Series(nb).value_counts() / len(nb)
        rows.append((p, len(set(nb) | {own}), int(sum(x != own for x in nb)), float(1 - (share ** 2).sum()), bc.get(p, 0.0)))
    b = pd.DataFrame(rows, columns=["person_id", "groups_touched", "cross_lines", "participation", "betweenness"])
    b = b.sort_values(["betweenness", "cross_lines"], ascending=False)
    b["rank_in_nation"] = np.arange(1, len(b) + 1)
    cur.execute("DELETE FROM RelationsAndConclusions.PersonBridges")
    load(cur, "RelationsAndConclusions.PersonBridges", b,
         ["person_id", "groups_touched", "cross_lines", "participation", "betweenness", "rank_in_nation"])
    db.commit()
    # what each group contracts: the entities and services of the contracts its officials sign or supervise
    c = typed_contracts(["id", "entity_name", "contract_type", "school_service", "spending_officer_id", "supervisor_id",
                         "contractor_id"])
    c = c[c["school_service"].notna()].copy()
    c["g"] = c["spending_officer_id"].map(gid).fillna(c["supervisor_id"].map(gid)).fillna(c["contractor_id"].map(gid))
    c = c.dropna(subset=["g"]).astype({"g": int})
    page_of_groups(db, groups, b, c, len(giant), g)
    db.close()
    print(f"  core: {len(giant):,} persons in {int(groups['in_core'].sum())} groups; islands: "
          f"{int((groups['in_core'] == 0).sum()):,} groups; centre: group {int(groups.loc[groups['betweenness'].idxmax(), 'id'])}")


def page_of_groups(db, groups, bridges, c, core_persons, g):
    import networkx as nx
    info = pd.read_sql("SELECT g.id, g.persons, g.municipalities, g.departments, ROUND(g.value / 1e6) value_millions, "
                       "p.name head FROM RelationsAndConclusions.PersonGroups g "
                       "JOIN Territorial_Context.Parties p ON p.id = g.head_person_id", db).merge(groups, on="id")
    roles = pd.read_sql("SELECT m.group_id id, c.main_role FROM RelationsAndConclusions.PersonGroupMembers m "
                        "JOIN RelationsAndConclusions.PersonCircles c ON c.person_id = m.person_id AND c.scope = 'national'", db)
    roles = roles.pivot_table(index="id", columns="main_role", aggfunc="size", fill_value=0)
    ent = c.groupby(["g", "entity_name"]).size().rename("n").reset_index().sort_values("n", ascending=False)
    ent = ent.groupby("g").apply(lambda d: "; ".join(f"{r.entity_name.strip()} ({r.n})" for r in d.head(3).itertuples()))
    svc = c.pivot_table(index="g", columns="school_service", values="id", aggfunc="size", fill_value=0)
    ctype = c.groupby("g")["contract_type"].agg(lambda s: f"{s.value_counts(normalize=True).iloc[0]:.0%} "
                                                          f"{s.value_counts().index[0]}")
    t = info.set_index("id").join(roles).join(ent.rename("entities")).join(svc).join(ctype.rename("main contract type"))
    t = t.fillna(0)
    col = colours(db, len(t))
    names = pd.read_sql("SELECT c.person_id, p.name, c.main_role, c.links FROM RelationsAndConclusions.PersonCircles c "
                        "JOIN Territorial_Context.Parties p ON p.id = c.person_id WHERE c.scope = 'national'", db)
    br = bridges.merge(names, on="person_id").merge(
        pd.read_sql("SELECT person_id, group_id FROM RelationsAndConclusions.PersonGroupMembers", db), on="person_id")
    sizes = [len(x) for x in nx.connected_components(g)]
    islands = pd.Series(sorted(sizes)[:-1]).value_counts().sort_index()
    roles_names = {"official": "sign", "supervisor": "supervise", "contractor": "contractors", "representative": "legal rep.",
                   "member": "consortium", "donor": "donors", "candidate": "candidates"}

    def swatch(gid):
        return f"<span style='display:inline-block;width:10px;height:10px;border-radius:50%;background:{col[gid]}'></span>"

    centre = t["betweenness"].idxmax()
    core = t[t["in_core"] == 1].sort_values("betweenness", ascending=False)
    rows = []
    for gid, r in core.head(60).iterrows():
        mix = ", ".join(f"{int(r.get(k, 0))} {v}" for k, v in roles_names.items() if r.get(k, 0))
        services = ", ".join(f"{int(r.get(k, 0))} {k.replace('_', ' ')}" for k in
                             ["school_feeding", "school_transport", "school_buildings", "other_education"] if r.get(k, 0))
        rows.append(f"<tr><td>{swatch(gid)} {gid}</td><td>{html.escape(str(r['head']).strip())}</td><td>{int(r.persons)}</td>"
                    f"<td>{int(r.municipalities)} / {int(r.departments)}</td><td>{int(r.groups_linked)}</td>"
                    f"<td>{r.betweenness:.3f}</td><td>{r.hub_share:.0%}</td><td>{html.escape(str(r.entities))}</td>"
                    f"<td>{html.escape(services)}</td><td>{html.escape(str(r['main contract type']))}</td><td>{mix}</td></tr>")
    brows = "".join(
        f"<tr><td>{int(r.rank_in_nation)}</td><td>{html.escape(str(r['name']).strip())}</td><td>{r.main_role}</td>"
        f"<td>{swatch(int(r.group_id))} {int(r.group_id)}</td><td>{int(r.groups_touched)}</td><td>{int(r.cross_lines)}</td>"
        f"<td>{int(r.links)}</td><td>{r.participation:.2f}</td><td>{r.betweenness:.4f}</td></tr>"
        for _, r in br.sort_values("rank_in_nation").head(60).iterrows())
    isl = t[t["in_core"] == 0]
    c0 = t.loc[centre]
    css = ("body{font-family:system-ui,sans-serif;margin:0 auto;padding:16px;max-width:1400px;background:#0b0c12;color:#e6e6ee}"
           "table{border-collapse:collapse;font-size:12px;display:block;overflow-x:auto;margin:8px 0 28px}"
           "td,th{border-bottom:1px solid #2a2d3a;padding:4px 7px;text-align:left;vertical-align:top}th{background:#161924}"
           "p,li{line-height:1.45;max-width:980px}a{color:#9fb6ff}")
    body = f"""<h1>The galaxy described: its core, its groups and the persons who tie them</h1>
<p><a href="galaxy.html">The galaxy</a> · <a href="index.html">All networks</a> · <a href="groups_map.png">Map of the groups</a></p>
<h2>The core and the islands</h2>
<p>The network of persons tied through school-service contracts and 2019 donations has one giant connected part:
<b>{core_persons:,} of {g.number_of_nodes():,} persons</b> ({core_persons / g.number_of_nodes():.0%}), split into
{int(t['in_core'].sum())} groups that persons acting in several places tie together. This is the bright galaxy.
The rest are <b>{len(sizes) - 1:,} islands</b> with {g.number_of_nodes() - core_persons:,} persons, the small
galaxies at the back (slate): {int(islands.get(2, 0)):,} pairs, {int(islands.get(3, 0)):,} trios and
{int(islands[islands.index > 3].sum()):,} larger ones, the largest of {int(islands.index.max())} persons. An island is an
official, a supervisor and the persons they contract that never touch anyone else: a closed circle.</p>
<h2>The centre</h2>
<p>The group that stands most in the way between groups (betweenness in the network between groups) is
{swatch(centre)} <b>group {centre}, around {html.escape(str(c0['head']).strip())}</b>, gold in the galaxy and the map:
{int(c0.persons):,} persons in {int(c0.municipalities)} municipalities of {int(c0.departments)} departments, tied to
{int(c0.groups_linked)} other groups. Its contracts: {html.escape(str(c0.entities))}.</p>
<p>Most groups are stars: one official who signs or supervises and the persons they contract, most of them under
personal-services contracts (the "main contract type" column). The hub share says how much of the group hangs on its
most tied person (100%: everyone is tied to them). A group with a low hub share and many municipalities is a web, not a
star: the persons who move through it carry it.</p>
<h2>The groups of the core, by how much they stand between the others</h2>
<table><tr><th>group</th><th>most connected person</th><th>persons</th><th>municipalities / departments</th>
<th>groups linked</th><th>betweenness</th><th>hub share</th><th>where it contracts (contracts)</th><th>services</th>
<th>main contract type</th><th>roles</th></tr>{''.join(rows)}</table>
<h2>The nodal persons: who ties the groups</h2>
<p>Ranked by betweenness in the giant part of the network (how many of the shortest paths between persons pass through
them), with the groups they touch and the lines that go out of their own group. Participation 0 means every line stays in
their group; near 1, their lines are spread over many groups.</p>
<table><tr><th>rank</th><th>person</th><th>main role</th><th>own group</th><th>groups touched</th><th>lines to other groups</th>
<th>persons tied</th><th>participation</th><th>betweenness</th></tr>{brows}</table>
<h2>The islands</h2>
<p>{len(isl):,} groups, {int(isl['persons'].sum()):,} persons. The largest:</p>
<table><tr><th>group</th><th>most connected person</th><th>persons</th><th>municipalities</th><th>where it contracts</th></tr>
{''.join(f"<tr><td>{gid}</td><td>{html.escape(str(r['head']).strip())}</td><td>{int(r.persons)}</td><td>{int(r.municipalities)}</td><td>{html.escape(str(r.entities))}</td></tr>" for gid, r in isl.sort_values('persons', ascending=False).head(15).iterrows())}
</table>
<p>Groups are communities of the network of persons: a pattern in public records, not an organisation and not an
accusation (decision 61). School services come from the SECOP II classifier (school buildings: about half of what it
marks is not for schools).</p>"""
    (DOCS / "groups.html").write_text(f"<!doctype html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' "
                                      f"content='width=device-width,initial-scale=1'><title>The galaxy described</title>"
                                      f"<style>{css}</style></head><body>{body}</body></html>", encoding="utf-8")


# ------------------------------------------------------------------ the galaxy
def layout(members: pd.DataFrame, e: pd.DataFrame, in_core=None) -> pd.DataFrame:
    """Positions: each group laid out inside a disc whose area grows with its persons; the discs placed by the
    network between groups and pushed apart until none overlaps; pairs and trios in a halo around them."""
    import networkx as nx
    rng = np.random.default_rng(SEED)
    gid = members.set_index("person_id")["group_id"]
    size = members.groupby("group_id").size()
    radius = 1.6 * np.sqrt(size)
    e = e.groupby(["a", "b"], as_index=False)["contracts"].sum()
    e["ga"], e["gb"] = e["a"].map(gid), e["b"].map(gid)
    core = size.index[size.index.isin(in_core)] if in_core is not None else size[size >= 4].index
    between = e[(e["ga"] != e["gb"]) & e["ga"].isin(core) & e["gb"].isin(core)]
    gg = nx.Graph()
    gg.add_nodes_from(core)
    for (x, y), c in between.groupby(["ga", "gb"])["contracts"].sum().items():
        gg.add_edge(x, y, weight=np.log1p(c))
    pos = nx.spring_layout(gg, weight="weight", seed=SEED, iterations=80, k=1.0 / np.sqrt(len(core)))
    centre = pd.DataFrame(pos, index=["x", "y"]).T
    centre = centre * np.sqrt(radius.loc[core] ** 2).sum() ** 0.5 * 1.3 / np.abs(centre.values).max()
    xy, r = centre.loc[core, ["x", "y"]].to_numpy(dtype=float, copy=True), radius.loc[core].to_numpy(dtype=float, copy=True)
    for _ in range(300):                                   # push overlapping discs apart
        d = xy[:, None, :] - xy[None, :, :]
        dist = np.sqrt((d ** 2).sum(-1)) + np.eye(len(xy))
        need = r[:, None] + r[None, :] + 1.0
        over = np.clip(need - dist, 0, None)
        np.fill_diagonal(over, 0)
        if over.max() < 0.05:
            break
        xy += (d / dist[..., None] * over[..., None] * 0.5).sum(1) * 0.5
        xy -= xy.mean(0) * 0.01
    xy -= xy.mean(0)
    centre = pd.DataFrame(xy, index=core, columns=["x", "y"])
    # the islands (groups outside the giant component) in a halo beyond the core: a golden-angle spiral whose radius
    # grows with the area the islands already placed take, the largest first, so that none falls on the core
    small = size.index[~size.index.isin(core)]
    small = size.loc[small].sort_values(ascending=False).index
    reach = np.sqrt(((xy - xy.mean(0)) ** 2).sum(1)).max() + r.max() + 10
    area = np.cumsum((radius.loc[small].to_numpy() + 1.5) ** 2 * np.pi)
    rad = np.sqrt(reach ** 2 + area * 1.6 / np.pi)
    ang = np.arange(len(small)) * 2.39996
    centre = pd.concat([centre, pd.DataFrame({"x": rad * np.cos(ang), "y": rad * np.sin(ang)}, index=small)])
    out = []
    for g, ids in members.groupby("group_id")["person_id"]:
        ids = list(ids)
        if len(ids) == 1:
            p = {ids[0]: (0.0, 0.0)}
        else:
            sub = nx.Graph()
            sub.add_nodes_from(ids)
            inner = e[(e["ga"] == g) & (e["gb"] == g)]
            sub.add_weighted_edges_from(inner[["a", "b", "contracts"]].itertuples(index=False, name=None))
            p = nx.spring_layout(sub, seed=SEED, iterations=60 if len(ids) > 300 else 100)
        a = np.array(list(p.values()), dtype=float)
        a = a - a.mean(0)
        if len(ids) > 1:                                   # a few far persons must not squeeze the rest into a dot
            d = np.sqrt((a ** 2).sum(1))
            ref = max(np.percentile(d, 85) if len(ids) > 8 else d.max(), 1e-9)
            a = a / ref * radius.loc[g] * 0.8
            d = np.sqrt((a ** 2).sum(1))
            far = d > radius.loc[g]
            a[far] = a[far] / d[far, None] * radius.loc[g]
        cx, cy = centre.loc[g]
        a = a + rng.normal(0, 0.05, a.shape)
        out.append(pd.DataFrame({"person_id": list(p.keys()), "x": a[:, 0] + cx, "y": a[:, 1] + cy}))
    return pd.concat(out, ignore_index=True)


def galaxy():
    db = connect()
    members = pd.read_sql("SELECT m.person_id, m.group_id, c.links, c.contracts, c.value, c.main_role, p.name, "
                          "(SELECT COUNT(*) FROM RelationsAndConclusions.PersonCircles x WHERE x.scope = 'municipality' "
                          " AND x.person_id = m.person_id) municipalities "
                          "FROM RelationsAndConclusions.PersonGroupMembers m "
                          "JOIN RelationsAndConclusions.PersonCircles c ON c.person_id = m.person_id AND c.scope = 'national' "
                          "JOIN Territorial_Context.Parties p ON p.id = m.person_id", db)
    summary = pd.read_sql("SELECT g.id, g.persons, g.municipalities, g.departments, g.contracts, p.name head "
                          "FROM RelationsAndConclusions.PersonGroups g "
                          "JOIN Territorial_Context.Parties p ON p.id = g.head_person_id ORDER BY g.id", db)
    e = lines(db)
    col = colours(db, len(summary))
    led = leaders(db).groupby("group_id").size()
    bridge = pd.read_sql("SELECT person_id, rank_in_nation FROM RelationsAndConclusions.PersonBridges", db)
    core = pd.read_sql("SELECT id, in_core FROM RelationsAndConclusions.PersonGroups", db).set_index("id")["in_core"]
    db.close()
    cache = REPO / "cache" / "galaxy_positions.csv"           # the same sky every time, as long as the groups do not change
    pos = pd.read_csv(cache) if cache.is_file() else None
    if pos is None or set(pos["person_id"]) != set(members["person_id"]):
        pos = layout(members[["person_id", "group_id"]], e, set(core[core == 1].index))
        pos.to_csv(cache, index=False)
    m = members.merge(pos, on="person_id").merge(bridge, on="person_id", how="left")
    m = m.sort_values("links", ascending=False).reset_index(drop=True)
    idx = pd.Series(m.index, index=m["person_id"])
    ee = e.groupby(["a", "b"], as_index=False)["contracts"].sum()
    ee = ee[ee["a"].isin(idx.index) & ee["b"].isin(idx.index)]
    data = {
        "x": m["x"].round(2).tolist(), "y": (-m["y"]).round(2).tolist(), "s": m["links"].astype(int).tolist(),
        "g": (m["group_id"] - 1).astype(int).tolist(), "r": m["main_role"].map({k: i for i, k in enumerate(ROLES)}).fillna(2).astype(int).tolist(),
        "c": m["contracts"].astype(int).tolist(), "v": (m["value"] / 1e6).round().astype(int).tolist(),
        "mu": m["municipalities"].astype(int).tolist(), "n": m["name"].astype(str).str.strip().tolist(),
        "ea": ee["a"].map(idx).astype(int).tolist(), "eb": ee["b"].map(idx).astype(int).tolist(),
        "ec": ee["contracts"].astype(int).tolist(),
        "b": m["rank_in_nation"].where(m["rank_in_nation"] <= 300, 0).fillna(0).astype(int).tolist(),
        "groups": [{"id": int(r.id), "persons": int(r.persons), "municipalities": int(r.municipalities),
                    "departments": int(r.departments), "head": str(r.head).strip(), "colour": col[int(r.id)],
                    "leads": int(led.get(r.id, 0)), "core": int(core.get(r.id, 1) or 0)}
                   for r in summary.itertuples(index=False)],
        "roles": ["signs for the entity", "supervisor", "contractor (person)", "legal representative",
                  "consortium member", "campaign donor", "candidate"],
    }
    blob = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    DOCS.mkdir(parents=True, exist_ok=True)
    (DOCS / "galaxy.html").write_text(PAGE.replace("__DATA__", blob), encoding="utf-8")
    print(f"  galaxy: {len(m):,} persons, {len(ee):,} lines, {len(summary):,} groups "
          f"({(DOCS / 'galaxy.html').stat().st_size / 1e6:.1f} MB)")


PAGE = r"""<!doctype html><html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Galaxy of influence</title>
<style>
html,body{margin:0;height:100%;background:#05060a;color:#e8e8ee;font-family:system-ui,sans-serif;overflow:hidden}
#sky{position:fixed;inset:0;width:100%;height:100%;cursor:grab;touch-action:none}#sky.drag{cursor:grabbing}
#panel{position:fixed;top:12px;right:12px;width:330px;max-height:calc(100% - 24px);overflow:auto;background:rgba(14,16,24,.88);
border:1px solid #2a2d3a;border-radius:8px;padding:12px 14px;font-size:13px;line-height:1.35;backdrop-filter:blur(4px)}
h1{font-size:15px;margin:0 0 6px}h2{font-size:13px;margin:12px 0 4px}p{color:#a6a8b8;margin:4px 0 8px}
input{width:100%;box-sizing:border-box;padding:6px 8px;background:#0b0c12;color:#e8e8ee;border:1px solid #333748;border-radius:4px}
.grp{display:flex;gap:6px;align-items:baseline;cursor:pointer;padding:1px 0}.grp:hover{color:#fff}
.dot{flex:none;width:9px;height:9px;border-radius:50%;display:inline-block;transform:translateY(1px)}
ul{padding-left:16px;margin:4px 0}li{margin:2px 0;cursor:pointer}li:hover{color:#fff}
#tip{position:fixed;pointer-events:none;background:rgba(10,11,18,.92);border:1px solid #333748;border-radius:4px;padding:5px 7px;
font-size:12px;display:none;max-width:280px}
#toggle{position:fixed;top:12px;right:12px;display:none;background:#14161f;color:#e8e8ee;border:1px solid #333748;border-radius:4px;padding:6px 10px}
a{color:#9fb6ff}@media (max-width:640px){#panel{width:auto;left:12px;top:auto;bottom:12px;max-height:45%}}
</style></head><body><canvas id="sky"></canvas><div id="tip"></div>
<div id="panel"><h1>Galaxy of influence</h1>
<p>Each star is a person tied to others through school-service contracts (SECOP II) or 2019 donations. The bigger the star
and its name, the more persons it is tied to. Colour: its group, a set of persons tied more among themselves than with the rest.
Zoom in (wheel or pinch) and more names appear; drag to move; click a star to see whom it is tied to.
A link is a pattern in public records, not an accusation.</p>
<input id="q" placeholder="Search a name and press Enter"><div id="info"></div>
<p>Gold: the group at the centre of the network. Slate: the islands, circles that touch no one else. A white ring: one of
the 300 persons who most tie groups together. <a href="groups.html">The galaxy described</a>.</p>
<a href="groups_map.png"><img src="groups_map.png" alt="map of Colombia by group" style="width:100%;border-radius:4px;margin:4px 0"></a>
<h2>Persons who tie the most groups</h2><div id="bridges"></div>
<h2>Groups that lead the most municipalities</h2><div id="groups"></div><p><a href="index.html">All networks</a></p></div>
<script>
const D = __DATA__;
const N = D.x.length, cv = document.getElementById('sky'), ctx = cv.getContext('2d');
const tip = document.getElementById('tip'), info = document.getElementById('info');
const adj = Array.from({length: N}, () => []);
for (let i = 0; i < D.ea.length; i++) { adj[D.ea[i]].push([D.eb[i], D.ec[i]]); adj[D.eb[i]].push([D.ea[i], D.ec[i]]); }
const rad = D.s.map(s => 0.35 + 0.42 * Math.sqrt(s));          // star radius in world units
const short = n => n.split(/\s+/).slice(0, 4).join(' ').toLowerCase().replace(/(^|\s)\S/g, c => c.toUpperCase());
let W, H, dpr, scale, ox, oy, sel = -1, hover = -1, nearSet = null;
function fit() {
  let x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity;
  for (let i = 0; i < N; i++) { x0 = Math.min(x0, D.x[i]); x1 = Math.max(x1, D.x[i]); y0 = Math.min(y0, D.y[i]); y1 = Math.max(y1, D.y[i]); }
  const room = W > 900 ? W - 360 : W;                       // leave the panel its place
  scale = 0.94 * Math.min(room / (x1 - x0), H / (y1 - y0)); ox = room / 2 - scale * (x0 + x1) / 2; oy = H / 2 - scale * (y0 + y1) / 2;
}
function resize() { dpr = window.devicePixelRatio || 1; W = innerWidth; H = innerHeight; cv.width = W * dpr; cv.height = H * dpr;
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0); if (scale === undefined) fit(); draw(); }
const sx = i => ox + scale * D.x[i], sy = i => oy + scale * D.y[i];
function pr(i) { return Math.max(0.6, Math.min(48, rad[i] * Math.pow(scale, 0.75))); }   // stars grow slower than the zoom
let queued = false; function draw() { if (!queued) { queued = true; requestAnimationFrame(paint); } }
function paint() {
  queued = false; ctx.clearRect(0, 0, W, H);
  // lines: faint everywhere, bright for the chosen person
  ctx.lineWidth = 0.5; ctx.strokeStyle = nearSet ? 'rgba(150,160,200,0.035)' : 'rgba(150,160,200,0.07)'; ctx.beginPath();
  for (let k = 0; k < D.ea.length; k++) { const a = D.ea[k], b = D.eb[k];
    const xa = sx(a), ya = sy(a), xb = sx(b), yb = sy(b);
    if ((xa < 0 && xb < 0) || (xa > W && xb > W) || (ya < 0 && yb < 0) || (ya > H && yb > H)) continue;
    ctx.moveTo(xa, ya); ctx.lineTo(xb, yb); }
  ctx.stroke();
  if (sel >= 0) { ctx.strokeStyle = 'rgba(255,255,255,0.75)'; ctx.lineWidth = 1.2; ctx.beginPath();
    for (const [j] of adj[sel]) { ctx.moveTo(sx(sel), sy(sel)); ctx.lineTo(sx(j), sy(j)); } ctx.stroke(); }
  // stars, the smallest first so that the big ones stay on top
  for (let i = N - 1; i >= 0; i--) { const x = sx(i), y = sy(i), r = pr(i);
    if (x < -r || x > W + r || y < -r || y > H + r) continue;
    const dim = nearSet && !nearSet.has(i);
    ctx.globalAlpha = dim ? 0.12 : 0.95; ctx.fillStyle = D.groups[D.g[i]].colour;
    if (r > 3.5 && !dim) { ctx.shadowColor = D.groups[D.g[i]].colour; ctx.shadowBlur = r * 1.6; } else ctx.shadowBlur = 0;
    ctx.beginPath(); ctx.arc(x, y, r, 0, 6.2832); ctx.fill();
    if (D.b[i] && !dim && r > 1.2) { ctx.shadowBlur = 0; ctx.strokeStyle = '#ffffff'; ctx.lineWidth = Math.max(1, r * 0.25);
      ctx.beginPath(); ctx.arc(x, y, r + Math.max(2, r * 0.45), 0, 6.2832); ctx.stroke(); } }
  ctx.shadowBlur = 0; ctx.globalAlpha = 1;
  // names: in order of persons tied; a name is drawn only where no other name is
  const cell = 64, grid = new Map(), placed = [];
  const hit = (b) => { for (let gx = Math.floor(b[0] / cell); gx <= Math.floor(b[2] / cell); gx++)
      for (let gy = Math.floor(b[1] / cell); gy <= Math.floor(b[3] / cell); gy++) {
        const l = grid.get(gx + ',' + gy); if (l) for (const o of l) if (b[0] < o[2] && b[2] > o[0] && b[1] < o[3] && b[3] > o[1]) return true; }
    return false; };
  const put = (b) => { for (let gx = Math.floor(b[0] / cell); gx <= Math.floor(b[2] / cell); gx++)
      for (let gy = Math.floor(b[1] / cell); gy <= Math.floor(b[3] / cell); gy++) { const k = gx + ',' + gy;
        if (!grid.has(k)) grid.set(k, []); grid.get(k).push(b); } };
  const order = []; if (sel >= 0) { order.push(sel); for (const [j] of adj[sel]) order.push(j); }
  let shown = 0; ctx.textAlign = 'center'; ctx.textBaseline = 'bottom';
  const label = (i, forced) => { const x = sx(i), y = sy(i); if (x < -50 || x > W + 50 || y < 0 || y > H + 40) return;
    const r = pr(i), f = Math.min(26, 7 + 1.45 * Math.log2(1 + D.s[i]) * Math.pow(scale / scale0, 0.2));
    if (!forced && (r < 1.6 || f < 8.5)) return;
    ctx.font = (D.s[i] > 120 ? '600 ' : '') + f.toFixed(1) + 'px system-ui,sans-serif';
    const t = short(D.n[i]), w = ctx.measureText(t).width, b = [x - w / 2 - 2, y - r - f - 3, x + w / 2 + 2, y - r];
    if (hit(b)) return; put(b); shown++;
    ctx.globalAlpha = nearSet && !nearSet.has(i) ? 0.15 : 1;
    ctx.fillStyle = 'rgba(5,6,10,0.55)'; ctx.fillText(t, x + 1, y - r - 1); ctx.fillStyle = '#f2f2f8'; ctx.fillText(t, x, y - r - 2);
    ctx.globalAlpha = 1; };
  for (const i of order) label(i, true);
  for (let i = 0; i < N && shown < 700; i++) label(i, false);
}
let scale0;
function zoomAt(f, x, y) { const ns = Math.max(scale0 * 0.5, Math.min(scale0 * 400, scale * f)); f = ns / scale;
  ox = x - (x - ox) * f; oy = y - (y - oy) * f; scale = ns; draw(); }
cv.addEventListener('wheel', ev => { ev.preventDefault(); zoomAt(Math.exp(-ev.deltaY * 0.0015), ev.clientX, ev.clientY); }, {passive: false});
const ptrs = new Map(); let moved = false, pinch = 0;
cv.addEventListener('pointerdown', ev => { cv.setPointerCapture(ev.pointerId); ptrs.set(ev.pointerId, [ev.clientX, ev.clientY]); moved = false; cv.classList.add('drag'); });
cv.addEventListener('pointermove', ev => {
  if (!ptrs.has(ev.pointerId)) { hoverAt(ev.clientX, ev.clientY); return; }
  const [px, py] = ptrs.get(ev.pointerId); ptrs.set(ev.pointerId, [ev.clientX, ev.clientY]);
  if (ptrs.size === 2) { const [a, b] = [...ptrs.values()], d = Math.hypot(a[0] - b[0], a[1] - b[1]);
    if (pinch) zoomAt(d / pinch, (a[0] + b[0]) / 2, (a[1] + b[1]) / 2); pinch = d; moved = true; return; }
  if (Math.abs(ev.clientX - px) + Math.abs(ev.clientY - py) > 0) { ox += ev.clientX - px; oy += ev.clientY - py; moved = true; draw(); } });
const up = ev => { ptrs.delete(ev.pointerId); pinch = 0; cv.classList.remove('drag');
  if (!moved && ev.type === 'pointerup') choose(nearest(ev.clientX, ev.clientY)); };
cv.addEventListener('pointerup', up); cv.addEventListener('pointercancel', up);
function nearest(x, y) { let best = -1, bd = 1e9;
  for (let i = 0; i < N; i++) { const d = Math.hypot(sx(i) - x, sy(i) - y); if (d < Math.max(6, pr(i) + 3) && d < bd) { bd = d; best = i; } }
  return best; }
function hoverAt(x, y) { const i = nearest(x, y); if (i < 0) { tip.style.display = 'none'; return; }
  tip.textContent = D.n[i] + ' — ' + D.roles[D.r[i]] + '; tied to ' + D.s[i] + ' persons; group ' + D.groups[D.g[i]].id;
  tip.style.left = (x + 12) + 'px'; tip.style.top = (y + 12) + 'px'; tip.style.display = 'block'; }
function fly(x, y, s) { scale = s; ox = W / 2 - s * x; oy = H / 2 - s * y; draw(); }
function choose(i) { sel = i; info.replaceChildren();
  if (i < 0) { nearSet = null; draw(); return; }
  nearSet = new Set([i, ...adj[i].map(a => a[0])]);
  const h = document.createElement('h2'); h.textContent = D.n[i]; info.append(h);
  const g = D.groups[D.g[i]], p = document.createElement('p');
  p.textContent = D.roles[D.r[i]] + '; tied to ' + D.s[i] + ' persons; ' + D.c[i] + ' contracts; ' + D.v[i].toLocaleString('es') +
    ' million pesos; in ' + D.mu[i] + ' municipalities. Group ' + g.id + ' (' + g.persons + ' persons, around ' + g.head + ').';
  info.append(p); const ul = document.createElement('ul');
  adj[i].slice().sort((a, b) => b[1] - a[1]).slice(0, 60).forEach(([j, c]) => { const li = document.createElement('li');
    li.textContent = D.n[j] + ' — ' + c + ' contracts' + (D.g[j] !== D.g[i] ? ' (group ' + D.groups[D.g[j]].id + ')' : '');
    li.onclick = () => { fly(D.x[j], D.y[j], Math.max(scale, scale0 * 20)); choose(j); }; ul.append(li); });
  info.append(ul); draw(); }
document.getElementById('q').addEventListener('keydown', ev => { if (ev.key !== 'Enter') return;
  const q = ev.target.value.trim().toUpperCase().normalize('NFD').replace(/[̀-ͯ]/g, ''); if (!q) return;
  for (let i = 0; i < N; i++) if (D.n[i].toUpperCase().normalize('NFD').replace(/[̀-ͯ]/g, '').includes(q)) {
    fly(D.x[i], D.y[i], scale0 * 25); choose(i); return; }
  info.textContent = 'No one by that name.'; });
const gl = document.getElementById('groups');
D.groups.map((g, k) => [g, k]).sort((a, b) => b[0].leads - a[0].leads || b[0].persons - a[0].persons).slice(0, 40)
  .forEach(([g, k]) => { const d = document.createElement('div'); d.className = 'grp';
  const s = document.createElement('span'); s.className = 'dot'; s.style.background = g.colour;
  const t = document.createElement('span'); t.textContent = g.id + '. ' + short(g.head) + ' — ' + g.persons + ' persons, ' +
    g.municipalities + ' municipalities (leads ' + g.leads + '), ' + g.departments + ' departments';
  d.append(s, t); d.onclick = () => { let x = 0, y = 0, n = 0; for (let i = 0; i < N; i++) if (D.g[i] === k) { x += D.x[i]; y += D.y[i]; n++; }
    fly(x / n, y / n, scale0 * 6); }; gl.append(d); });
const bl = document.getElementById('bridges');
D.b.map((b, i) => [b, i]).filter(([b]) => b > 0).sort((a, c) => a[0] - c[0]).slice(0, 30).forEach(([b, i]) => {
  const d = document.createElement('div'); d.className = 'grp';
  const s = document.createElement('span'); s.className = 'dot'; s.style.background = D.groups[D.g[i]].colour;
  const t = document.createElement('span'); t.textContent = b + '. ' + short(D.n[i]) + ' — tied to ' + D.s[i] + ' persons';
  d.append(s, t); d.onclick = () => { fly(D.x[i], D.y[i], scale0 * 25); choose(i); }; bl.append(d); });
addEventListener('resize', resize); resize(); scale0 = scale;
</script></body></html>"""


# ------------------------------------------------------------------ the map
def simple_municipalities():
    import geopandas as gpd
    path = GEO / "municipalities_simple.geojson"
    if not path.is_file():
        g = gpd.read_file(GEO / "municipalities.geojson")
        g["municipality_id"] = pd.to_numeric(g["CODIGO"] if "CODIGO" in g else g["COD_MUNICI"], errors="coerce")
        g = g.dropna(subset=["municipality_id"]).astype({"municipality_id": int})
        g["geometry"] = g.geometry.simplify(0.004, preserve_topology=True)
        g[["municipality_id", "COD_DEPART", "geometry"]].to_file(path, driver="GeoJSON")
    return gpd.read_file(path)


def groups_map():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Patch
    db = connect()
    summary = pd.read_sql("SELECT g.id, g.persons, g.municipalities, g.departments, p.name head "
                          "FROM RelationsAndConclusions.PersonGroups g JOIN Territorial_Context.Parties p ON p.id = g.head_person_id "
                          "ORDER BY g.id", db)
    names = pd.read_sql("SELECT m.id municipality_id, m.name, d.name dept FROM RelationsAndConclusions.Municipalities m "
                        "JOIN RelationsAndConclusions.Departments d ON d.id = m.department_id", db)
    top = leaders(db)
    colour = colours(db, len(summary))
    db.close()
    col = {g: c for g, c in colour.items()}
    leads = top.groupby("group_id").size()
    top["colour"] = np.where(top["group_id"].map(leads) > 1, top["group_id"].map(col), "#9a9a9a")
    geo = simple_municipalities().merge(top, on="municipality_id", how="left")
    fig, ax = plt.subplots(figsize=(17, 15), dpi=120)
    geo[geo["colour"].isna()].plot(ax=ax, color="#f2f2f2", edgecolor="#d9d9d9", linewidth=0.15)
    has = geo[geo["colour"].notna()]
    has.plot(ax=ax, color=has["colour"], alpha=(0.35 + 0.65 * has["share"].fillna(0).clip(0, 1)).tolist(),
             edgecolor="white", linewidth=0.2)
    geo.dissolve(by="COD_DEPART").boundary.plot(ax=ax, color="#555555", linewidth=0.4)
    shown = summary[summary["id"].isin(leads[leads > 1].index)].copy()
    shown["leads"] = shown["id"].map(leads)
    shown = shown.sort_values("leads", ascending=False).head(28)
    handles = [Patch(color=col[r.id], label=f"{r.id}. {' '.join(str(r.head).split()[:4]).title()} "
                                                f"({int(r.leads)} municipalities)") for r in shown.itertuples()]
    handles.insert(0, Patch(color=CENTRE, label="gold: the group at the centre of the network"))
    handles.append(Patch(color=ISLAND, label="an island: a group that touches no other"))
    handles.append(Patch(color="#9a9a9a", label="a group that leads only this municipality"))
    handles.append(Patch(color="#f2f2f2", label="no lines in the school-service contracts"))
    ax.legend(handles=handles, loc="upper left", bbox_to_anchor=(1.0, 1.0), fontsize=8, frameon=False,
              title="Group (its most connected person)", title_fontsize=9)
    ax.set_title("Groups of influence: the group that holds most of each municipality's lines", loc="left", fontsize=13)
    ax.text(0, -0.02, "Lines: school-service contracts (SECOP II) and 2019 donations tying persons. Paler: the group holds "
                      "fewer of the municipality's lines. Groups are communities of the network of persons, a pattern in "
                      "public records, not an organisation and not an accusation.", transform=ax.transAxes, fontsize=8,
            color="#555555", wrap=True)
    ax.set_axis_off()
    fig.savefig(DOCS / "groups_map.png", bbox_inches="tight")
    plt.close(fig)
    t = top.merge(names, on="municipality_id").merge(summary.rename(columns={"id": "group_id"}), on="group_id")
    t = t[t["group_id"].map(leads) > 1].sort_values(["group_id", "contracts"], ascending=[True, False])
    t.assign(share=t["share"].round(2))[["group_id", "head", "dept", "name", "contracts", "share"]].rename(
        columns={"group_id": "group", "head": "most connected person", "dept": "department", "name": "municipality",
                 "contracts": "contracts of the group", "share": "share of the municipality's lines"}).to_csv(
        DOCS / "groups_by_municipality.csv", index=False)
    print(f"  map: {len(top):,} municipalities with a leading group; {int((leads > 1).sum())} groups lead more than one")


if __name__ == "__main__":
    todo = sys.argv[1:] or ["groups", "describe", "galaxy", "map"]
    if "groups" in todo:
        groups()
    if "describe" in todo:
        describe()
    if "galaxy" in todo:
        galaxy()
    if "map" in todo:
        groups_map()

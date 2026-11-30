"""
Influence group analysis (decision 53, renamed by 57): who held power over contracting in each municipality and term.

From SECOP II contracts (Parquet files on the Drive, panel.secop_tables.typed_contracts) of territorial entities placed in a municipality
(Territorial_Context.ContractingEntities), by mayoral term (2016-2019, 2020-2023, 2024-2027):

- RelationsAndConclusions.InfluenceGroups, one row per municipality and term: contracts, value, contractors; the
  concentration of the money among contractors (HHI) and the top five's share; persistence (share of the value that
  went to contractors who already contracted there the term before); reach (in how many municipalities the top five
  contract in the same term); the share of the top spending officer; the share that went to groups (consortia,
  temporary unions); and, for 2020-2023, what went to donors of the 2019 campaigns of that municipality.
- RelationsAndConclusions.InfluenceLinks: the parties behind those measures, each with the contracts and value that
  make the link (top contractor, persistent contractor, donor who contracted, spending officer).

This is structure, not findings about persons: a link is a pattern in public records, not an accusation
(decision 61). SECOP II covers territorial entities unevenly before 2018, so 2016-2019 is partial.

Run:  python -m panel.influence
"""
import numpy as np
import pandas as pd

from panel.load_db import connect, load
from panel.secop_tables import typed_contracts

TERMS = [("2016-2019", "2016-01-01", "2019-12-31"), ("2020-2023", "2020-01-01", "2023-12-31"),
         ("2024-2027", "2024-01-01", "2027-12-31")]


def term_of(day: pd.Series) -> pd.Series:
    out = pd.Series(None, index=day.index, dtype=object)
    for name, a, b in TERMS:
        out[(day >= pd.Timestamp(a)) & (day <= pd.Timestamp(b))] = name
    return out


def main():
    db = connect()
    # the contracts are files on the Drive, not a table (panel.secop_tables.typed_contracts)
    c = typed_contracts(["id", "entity_nit", "signed", "value", "contractor_id", "spending_officer_id"])
    ents = pd.read_sql("SELECT nit entity_nit, municipality_id FROM Territorial_Context.ContractingEntities "
                       "WHERE level = 'TERRITORIAL' AND municipality_id IS NOT NULL", db)
    kinds = pd.read_sql("SELECT id contractor_id, kind FROM Territorial_Context.Parties", db)
    c = c.merge(ents, on="entity_nit").merge(kinds, on="contractor_id", how="left")
    donors = pd.read_sql("SELECT municipality_id, donor_party_id, SUM(value) donated FROM Territorial_Context.CampaignDonations "
                         "WHERE office = 'Municipal' AND donor_party_id IS NOT NULL AND municipality_id IS NOT NULL "
                         "GROUP BY municipality_id, donor_party_id", db)
    db.close()
    c["signed"] = pd.to_datetime(c["signed"], errors="coerce")
    c["term"] = term_of(c["signed"])
    c = c.dropna(subset=["term", "contractor_id"]).copy()
    c["contractor_id"] = c["contractor_id"].astype(int)
    c["value"] = c["value"].fillna(0)
    print(f"  contracts of territorial entities with a term and a contractor: {len(c):,}")

    by = c.groupby(["municipality_id", "term", "contractor_id"], as_index=False).agg(
        contracts=("id", "size"), value=("value", "sum"), kind=("kind", "first"))
    tot = by.groupby(["municipality_id", "term"])["value"].transform("sum")
    by["share"] = np.where(tot > 0, by["value"] / tot, 0)
    reach = c.groupby(["term", "contractor_id"])["municipality_id"].nunique().rename("reach").reset_index()
    by = by.merge(reach, on=["term", "contractor_id"], how="left")
    by["rank"] = by.groupby(["municipality_id", "term"])["value"].rank(ascending=False, method="first")

    # persistence: the contractor already contracted with this municipality in the previous term
    order = {t[0]: i for i, t in enumerate(TERMS)}
    by["t"] = by["term"].map(order)
    prev = by[["municipality_id", "t", "contractor_id"]].assign(t=lambda x: x["t"] + 1, persistent=True)
    by = by.merge(prev, on=["municipality_id", "t", "contractor_id"], how="left")
    by["persistent"] = by["persistent"].fillna(False).astype(bool)

    # donors of 2019 municipal campaigns who contracted with the same municipality in 2020-2023
    d = donors.rename(columns={"donor_party_id": "contractor_id"}).assign(term="2020-2023", donor=True)
    by = by.merge(d[["municipality_id", "contractor_id", "term", "donor", "donated"]],
                  on=["municipality_id", "term", "contractor_id"], how="left")
    by["donor"] = by["donor"].fillna(False).astype(bool)

    so = c.dropna(subset=["spending_officer_id"]).groupby(["municipality_id", "term", "spending_officer_id"],
                                                          as_index=False).agg(contracts=("id", "size"), value=("value", "sum"))
    so_tot = so.groupby(["municipality_id", "term"])["value"].transform("sum")
    so["share"] = np.where(so_tot > 0, so["value"] / so_tot, 0)

    g = by.groupby(["municipality_id", "term"])
    groups = pd.DataFrame({
        "contracts": g["contracts"].sum(),
        "value": g["value"].sum(),
        "contractors": g.size(),
        "hhi": g["share"].apply(lambda s: float((s ** 2).sum())),
        "top5_share": g.apply(lambda x: x.loc[x["rank"] <= 5, "share"].sum()),
        "persistent_share": g.apply(lambda x: x.loc[x["persistent"], "share"].sum()),
        "top5_reach": g.apply(lambda x: x.loc[x["rank"] <= 5, "reach"].mean()),
        "group_share": g.apply(lambda x: x.loc[x["kind"] == "group", "share"].sum()),
        "donor_contractors": g["donor"].sum(),
        "donor_share": g.apply(lambda x: x.loc[x["donor"], "share"].sum()),
    }).reset_index()
    top_so = so.groupby(["municipality_id", "term"])["share"].max().rename("top_officer_share").reset_index()
    officers = so.groupby(["municipality_id", "term"]).size().rename("spending_officers").reset_index()
    groups = groups.merge(top_so, on=["municipality_id", "term"], how="left").merge(officers, on=["municipality_id", "term"], how="left")
    groups["spending_officers"] = groups["spending_officers"].fillna(0).astype(int)
    groups.loc[groups["term"] != "2020-2023", ["donor_contractors", "donor_share"]] = None
    print(f"  municipality-terms: {len(groups):,}; median top-5 share {groups['top5_share'].median():.0%}; "
          f"median persistence {groups.loc[groups['term'] != '2016-2019', 'persistent_share'].median():.0%}; "
          f"municipalities with a 2019 donor contracting in 2020-2023: {(groups['donor_contractors'] > 0).sum():,}")

    links = pd.concat([
        by[by["rank"] <= 5].assign(link="top_contractor"),
        by[by["persistent"] & (by["rank"] <= 20)].assign(link="persistent_contractor"),
        by[by["donor"]].assign(link="donor_contractor"),
    ])[["municipality_id", "term", "contractor_id", "link", "contracts", "value", "share"]].rename(columns={"contractor_id": "party_id"})
    so_links = so[so.groupby(["municipality_id", "term"])["value"].rank(ascending=False, method="first") <= 3] \
        .assign(link="spending_officer").rename(columns={"spending_officer_id": "party_id"})[
        ["municipality_id", "term", "party_id", "link", "contracts", "value", "share"]]
    links = pd.concat([links, so_links], ignore_index=True)
    links["party_id"] = links["party_id"].astype(int)
    print(f"  links: {len(links):,} {links['link'].value_counts().to_dict()}")

    db = connect()
    cur = db.cursor()
    for t in ("InfluenceGroups", "InfluenceLinks"):
        cur.execute(f"TRUNCATE TABLE RelationsAndConclusions.{t}")
    load(cur, "RelationsAndConclusions.InfluenceGroups", groups,
         ["municipality_id", "term", "contracts", "value", "contractors", "hhi", "top5_share", "persistent_share",
          "top5_reach", "group_share", "donor_contractors", "donor_share", "top_officer_share", "spending_officers"])
    load(cur, "RelationsAndConclusions.InfluenceLinks", links,
         ["municipality_id", "term", "party_id", "link", "contracts", "value", "share"])
    db.commit()
    db.close()


if __name__ == "__main__":
    main()

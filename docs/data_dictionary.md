# Data dictionary

Generated from the loaded database by `python -m panel.dictionary`. The model and its frame are in
`Tables_and_relations.sql`; how to rebuild everything is in the README.

## RelationsAndConclusions

| Table | Rows | What it is |
|---|---:|---|
| `OversightLinks` | 67,237 | The contract each SECOP II interventoria watches, by the contract number its object cites or the most alike object of the same entity's works (decision 51). Hand check of 14: text links 10 of 10, reference links 3 of 4. |
| `ReciprocalOversight` | 180 | Pairs of parties that oversee each other's contracts, directly or through a consortium or temporary union one belongs to. |
| `InfluenceGroups` | 2,140 | Influence group analysis (decision 57) per municipality and mayoral term, SECOP II territorial entities: contracts, value, HHI, top-5 share, persistence from the term before, reach of the top five, group share, 2019 campaign donors who contracted, top spending officer's share. 2016-2019 is partial (SECOP II coverage). |
| `InfluenceLinks` | 19,557 | The parties behind each influence measure (top contractor, persistent contractor, donor who contracted, spending officer), with the contracts and value of the link. Structure, not findings about persons (decision 61). |
| `InfluenceDescriptives` | 15 | Median concentration and persistence of contracting by municipality category (law 617) and term. |
| `DisplacementAgreement` | 42,102 | Per municipality and year: RUV expulsion rate and its robust z against the municipality's own years, OCHA mass events, CNMH events with forced displacement, Fiscalia art. 180 proceedings; high confidence when two sources or more agree (decision 56). |
| `DataFiles` | 681 | Every Parquet file kept on the Drive instead of the database: raw SECOP datasets and typed SECOP II contracts, with the path inside Google Drive, rows, size and, for typed files, SHA-256. |
| `ContractFlags` | 1,147,405 | One row per school-service contract with 0/1 flags (direct award, single bidder, short publication, additions, sanctioned contractor, reciprocal oversight, campaign donor); NULL where the flag cannot be measured (decision 84). |
| `ContractLogicIndex` | 55,586 | Per municipality, year and service: contracts, value, each flag's share, the share of measured flags raised (logic_index) and whether an entity was published under another NIT. |
| `ProceedingOutcomes` | 41,737 | Fiscalia defendants (piva-db2c) for crimes against the public administration and against democratic participation, by municipality, year of the facts, stage and state. |
| `ImpunityRates` | 5,352 | Conviction (reached Ejecucion de Penas) and archive (inactive in Indagacion) rates of crimes against the public administration, by municipality and government. |
| `ControlSources` | 253 | Every control-body dataset found on datos.gov.co (Contraloria General and territorial comptrollers, Procuraduria, Fiscalia, Auditoria): what exists. |
| `TrendAlerts` | 58 | Two years or more of Saber 11 takers or pupils below the municipality's own trend net of the national year effect, by more than 2 robust SD, with the candidates that moved in the window (decision 52). |
| `CommodityEducation` | 9 | Within-municipality change in coca, mining royalties and oil per 1,000 inhabitants against Saber z, dropout and net enrolment, municipality and year x peer-group effects, SE clustered by municipality. |
| `PopulationByArea` | 107,762 | DANE projections by area: urban (cabecera) and rural (centros poblados y rural disperso) population per municipality and year, 1995-2042. |
| `PoliceCrimes` | 13 | Crimes of the Police records loaded by panel.police_more (theft by kind, extortion, kidnapping, threats, illegal mines intervened). |
| `Weapons` | 16 | Weapon or means as the Police records it (arma de fuego, arma blanca, sin empleo de armas, ...). |
| `PoliceRecords` | 1,955,134 | Police SIEDCO records by municipality, day, crime and weapon: theft 2003 onwards (with weapon from 2010), extortion and kidnapping 2003 onwards, threats 2010-2025, illegal mines 2010 onwards. |
| `MunicipalAreas` | 1,122 | Area of each municipality in hectares, from the IGAC limits. |
| `MunicipalNeighbours` | 6,560 | Pairs of municipalities that share a border (IGAC limits); the spatial weights. |
| `PeerGroups` | 29,180 | Peer group of each municipality and year: law 617 category (fixed, decision 48) x population band (decision 47). |
| `SeriesMeasures` | 30 | The measures of the series: theme, unit, and direction (+1 higher is worse, -1 higher is better). |
| `MunicipalSeries` | 693,668 | Every measure per municipality, year and area: value, rate (per 100,000, per inhabitant, per 1,000 ha or share), smoothed rate, z within year, area and peer group, annual change. |
| `SubIndices` | 103,078 | Sub-index of each theme per municipality, year and area: mean of its measures signed z, when at least half are present. |
| `SaberSelection` | 24,329 | Who sits Saber 11 per municipality and period: takers, share outside the school, takers per grade-11 pupil and per population aged 16-17, percentiles 10/50/90, and the mean if the missing sat at the 10th percentile. |
| `SchoolScores` | 150,989 | Mean global z per school and period (none below 10 takers), and every school's empirical Bayes score with its reliability (decision 49). |
| `SmallSchools` | 15,138 | Schools below 10 takers in a period, classified as official rural, official urban, adult or weekend programmes, or other private (decision 49). |
| `SaberCalendars` | 93 | Saber 11 calendar A and calendar B school takers per year and school sector: takers, schools, schools in both calendars, municipalities, private share, raw mean, z against calendar A, percentiles, and the calendar B gap after sector and household (decision 97). |
| `CohortExposure` | 50,270 | Violence (homicide, armed-conflict victims) lived by each birth cohort in its municipality of residence from age 6 to 16, and the cohort Saber outcome (calendar A). |
| `EventTwins` | 4,884 | Treated municipalities of each arrival (palm, coca surge, royalties, massacre) and their 3 nearest twins of the same peer group. |
| `EventStudy` | 308 | Treated minus twins, relative to the year before, from 5 years before to 5 after, per event and outcome (education, violence and crime). |
| `CropBelts` | 368 | The sugar-cane belt and the panela-cane municipalities against their 3 nearest twins of the same peer group, year by year, on violence, crime and education. |
| `ArmedGroupPresence` | 59,265 | CNMH events and victims per municipality, year and family of presumed perpetrator (FARC, FARC dissidents, ELN, other guerrilla, paramilitary, post-demobilisation group, agent of the State, unidentified) (decision 98). |
| `PanelAssociations` | 59 | Within-municipality associations (municipality and year fixed effects, errors clustered by municipality) of violence and education with armed-group presence and with the crop shares. |
| `SubTopicIndices` | 229,784 | Sub-topic indices per municipality and year: organised crime, intimidation, common crime, armed conflict, sugar cane, oil palm, coca, mining and oil, the State's performance, Saber (calendar A), permanence in school; higher means more of what the name says (decision 100). |
| `ExpectationChecks` | 208 | Each relation of research/expectations.csv checked against the sign that was expected, in the country and within each law 617 category (decision 100). |
| `SpatialAutocorrelation` | 98 | Moran's I of each sub-index per year. |
| `LocalClusters` | 102,789 | LISA cluster of each municipality, year and sub-index. |
| `ContractorReach` | 136,950 | School-service contractors: municipalities, contracts, value, first and last year (named, decision 42). |
| `ContractConcentration` | 39,068 | Concentration of school-service contracting per municipality, year and service: contractors, HHI, top share. |
| `ContractorLinks` | 34,638 | Each contractor links to sanctions and to the company register. |
| `SeriesBreaks` | 34 | Structural breaks in national series, with the government in office. |
| `SaberGaps` | 569 | Mean Saber global z per period by area, school sector and peer group; a period ending in 1 is calendar B, measured against calendar A (decision 97). |
| `VarianceShares` | 57 | Share of the variance of the global z between municipalities, between schools and within schools, raw and after household context. |
| `TheftByMunicipality` | 20,499 | View over CriminalProceedings: simple theft (article 239, under-reported) and qualified theft (article 240) per municipality and year, attempts left out; never added up (decision 45). |
| `Departments` | 33 | DANE departments. |
| `Municipalities` | 1,123 | DANE municipalities (2018 census geography). `id` is the DANE code as a number; every fact joins on it. |
| `Sexes` | 4 | F, M, U (unknown, not reported, or total). |
| `Population` | 53,881 | DANE projections and back-projections (2018 census base), mid-year, all areas, 1995-2042. |
| `PopulationBySexAge` | 2,263,002 | The same by sex and age: 5-year bands, single ages 15-19 (the Saber 11 cohort), 80+. |
| `Governments` | 6 | Presidential terms, 7 August to 7 August: Uribe I and II, Santos I and II, Duque, Petro. |
| `Government_Phases` | 7 | Terms, with Santos II split at the final peace agreement (24 Nov 2016). |
| `Sources` | 23 | Institutions the data comes from, with their kind: official record, memory observatory, press-based, census, administrative. |
| `SourceDatasets` | 42 | Each dataset, file or page read, with its coverage. |
| `ViolenceIndicators` | 7 | Catalogue of count indicators and the Galtung dimension they belong to (the legend, not a cause). |
| `ViolenceCases` | 75,725 | Medicina Legal: homicide, suicide, intra-family violence (children; other relatives and older adults), partner and sexual violence, per municipality, year and victim's sex. Definitive 2015-2024, preliminary January 2025 to July 2026. |
| `PoliceDailyCases` | 1,095,782 | Police (MinDefensa): homicide, intra-family violence, sexual offences per municipality and day, January 2003 to the last update. |
| `PeriodRates` | 382,768 | Cases per 100,000 person-years by government and by phase, per municipality and measure, over the exact days each source covers. |
| `FinalViolenceIndex` | 12,350 | Geometric mean of the four dimension indices, 2015-2025. |
| `PenalCodeTitles` | 23 | Penal Code titles as the Fiscalia writes them (crimes against life, against the public administration, ...). |
| `PenalCodeChapters` | 110 | Penal Code chapters under their title. |
| `Crimes` | 1,243 | Each crime under its Fiscalia code, with the article that defines it (aggravations share the article). |
| `CriminalProceedings` | 2,054,474 | Fiscalia SPOA proceedings by municipality and year of the facts, crime, urban or rural place and grade (consummated, aggravated, attempted), 2004-2026; comparable from 2010 (the accusatory system reached every district by 2008). Reported crimes, not convictions; one death can open more than one proceeding. |
| `SmoothedValues` | 642,826 | Empirical Bayes value of each rate, mean and share that rests on a base, pulled toward the department; written by `panel.quality`. |
| `DataQualityFlags` | 129,149 | What the validation of each source found, per municipality, column and period: error, missing, inconsistent, break, small base or extreme. Detail in docs/data_quality.md. |

## Physical_violence

| Table | Rows | What it is |
|---|---:|---|
| `LandmineEvents` | 39,171 | Descontamina: landmine accidents and incidents per municipality, year and month, 1990-2023. |
| `LandmineVictims` | 12,390 | Descontamina: each landmine victim (no names) with condition, outcome, sex and age range. |
| `EventModalities` | 11 | CNMH modalities of armed-conflict violence (massacre, selective killing, forced disappearance, kidnapping, landmines, recruitment, attack on a town, act of war, damage to civilian property, sexual violence, terrorist attack). |
| `Perpetrators` | 15 | Presumed perpetrators as the source writes them. |
| `ViolenceEvents` | 372,654 | One row per event: CNMH (all modalities, from 1958), INDEPAZ massacres (2020-), Police massacres (2022-). Date and its precision, municipality, victims, presumed perpetrator, displacement and confinement marks, and the massacre cluster. |
| `EventLinks` | 459 | Triangulation of massacres across sources: same municipality, at most 3 days apart (15 when one date is month-only), one to one. |
| `PhysicalViolenceIndex` | 12,350 | Homicide, suicide, violence against children, other intra-family violence (Medicina Legal), 2015-2025. |

## Cultural_violence

| Table | Rows | What it is |
|---|---:|---|
| `IdentityGroups` | 359 | Categories of victim identity as Medicina Legal records them: racial ancestry, group, indigenous people, sexual orientation, gender identity, circumstance. |
| `IdentityViolenceCases` | 145,195 | Homicides and suicides per municipality, year and identity category. |
| `CulturalViolenceIndex` | 12,350 | Homicide of Black, Indigenous and Mulatto victims, of members of vulnerable groups, and socio-political homicide. |

## GENDER_VIOLENCE

| Table | Rows | What it is |
|---|---:|---|
| `GenderViolenceIndex` | 12,350 | Partner and sexual violence per 100,000 inhabitants; homicide and suicide of women per 100,000 women. |

## Structural_Violence

| Table | Rows | What it is |
|---|---:|---|
| `DisplacementRegistry` | 214,207 | RUV (UARIV krnc-8azs), latest cut: people displaced by municipality of expulsion and of arrival, year and life stage. Under-registration and false registration are known: read for trend and composition, never alone (decision 56). |
| `MassDisplacementEvents` | 1,654 | OCHA Colombia mass displacement events (50 people or 10 families or more), by municipality and month, 2008 onwards (HDX). |
| `Census2018Municipal` | 1,122 | DANE census 2018 per municipality: IPM (census source) and its 15 deprivations, NBI and components, floors, public services including internet, people by energy stratum. |
| `Inequality` | 0 | Empty: no municipal Gini is published yearly. Documented gap. |
| `SchoolsByMunicipality` | 18,209 | View over Education_Outcomes.SchoolYears: establishments, sites and enrolment by municipality, year and sector, 2015-2025 (2023 rebuilt, decision 39). |
| `HealthSites` | 2,914 | MinSalud REPS: registered health sites by municipality, class of provider and legal nature. |
| `StructuralViolenceIndex` | 1,122 | Census 2018 deprivation (IPM, NBI, no internet) and lack of health sites. |

## Education_Outcomes

| Table | Rows | What it is |
|---|---:|---|
| `UpperSecondaryEnrolment` | 26,696 | MEN: grade 11 and adult cycle 26 enrolment and approval per municipality, year and sector, 2019-2024 (copied years not loaded). |
| `ExamPeriods` | 45 | Saber 11 periods, calendar, scale (the exam changed in 2014-2) and government in office. |
| `MunicipalScores` | 25,717 | Saber 11 per municipality of the school, period and sex, 2010-2022 (ICFES API). A check only: MunicipalScoresMicro, from the microdata, is the canonical table. |
| `Schools` | 26,669 | Establishments (decision 38): DANE code, latest name and municipality. Those of the MEN directory 2015-2025 and those seen only in the Saber 11 microdata; sector as Saber 11 reports it. |
| `SchoolYears` | 205,502 | MEN directory, one row per establishment and year, 2015-2025: certified entity that runs it, sector, calendar, character, enrolment and number of sites. 2023 rebuilt from a truncated source (decision 39). |
| `SchoolCalendars` | 3 | MEN calendar codes: A, B, other. |
| `SchoolCharacters` | 4 | MEN character of upper secondary: academic, technical, both, does not apply. |
| `SchoolAttributeKinds` | 17 | What establishments declared in the MEN snapshot of 2016: zone, type, levels, grades, shifts, specialties, models, languages, ethnic groups, disabilities, boarding, stratum, provider, building owner, indigenous reserve, contracted enrolment. |
| `SchoolAttributeValues` | 536 | Each value of each kind, written as the source writes it. |
| `SchoolAttributes` | 585,167 | One declared value of one establishment in one year (fourth normal form: lists split into rows). |
| `MunicipalScoresMicro` | 42,360 | Saber 11 per municipality and period from the microdata, 1996-2025: students, mean and z-score of mathematics and of the global score: ICFES's own since 2014-2, the simple mean of the five tests before. |
| `Students` | 15,833,739 | Each school student who sat the exam, 1996-1 to 2025-2 (DataIcfes period files of 2026-12-03, one file per period, research/saber11_sources.csv; INDIVIDUAL takers left out, decision 108), with the area (urban or rural) and DANE code of the site of their school as the file records them (2005-2, 2009-2 and 2010 on; 5,840 establishments have exam takers from sites in both areas). |
| `StudentScores` | 15,833,739 | Each exam taker's scores; before 2014-2 sciences and social are means of the old areas. global_mean, the simple mean of the five tests, exists for every period. |
| `EnrolmentAndDropout` | 15,704 | MEN: net enrolment, dropout, approval, repetition per municipality, 2011-2024. |
| `SaberProByMunicipality` | 12,804 | Saber Pro 2018-2022 by the municipality of the school the student finished: the other side of the door. |
| `HigherEdEnrolment` | 9,481 | MEN higher-education enrolment by municipality where the programme is offered, 2015-2021. |
| `GeneracionE` | 3,336 | Generacion E beneficiaries by municipality, 2021 cut-offs. |
| `IcetexCredits` | 13,855 | ICETEX new credits and renewals by department of origin (no municipality is published). |

## Student_Context

| Table | Rows | What it is |
|---|---:|---|
| `StudentHousehold` | 15,833,739 | What each exam taker reports about home; each period asked different questions, so blanks mean not asked. |
| `StudentPractices` | 6,250,850 | Books at home, daily reading, internet use (asked since the 2010s). |
| `MunicipalStudentContext` | 12,633 | What a municipality's exam takers report, 2010-2022 (ICFES API): internet, computer, car, washing machine, stratum 1-2, mother's education. |

## Territorial_Context

| Table | Rows | What it is |
|---|---:|---|
| `ContractingUnits` | 12,194 | A contracting unit is a NIT plus one of its dependencies (unit_key; '' is the central unit), built from every published entity name by rules and recorded decisions (research/name_decisions.csv). |
| `ContractingUnitNames` | 17,096 | Every published SECOP entity name with the NIT it was filed under, its distinct contracts and years, and the unit it belongs to (rule, typo, decision, name and place). 447 SECOP I mayoralty names were filed under another municipality's NIT and count at their true NIT (decision 75). |
| `Parties` | 3,132,218 | One identity per document: a natural or legal person, or a group (consortium, temporary union) known by its SECOP code. Filler documents left out. |
| `PartyNames` | 4,495,649 | Every name a document was published under in SECOP II, with how often and when. |
| `PartyRoles` | 11,067,666 | Contracts per party, role (contractor, spending officer, supervisor, payment officer), entity and year; name_matches = 0 marks a role published under a name unlike the party's (a mistyped document), left out of analyses. |
| `LegalRepresentations` | 33,024 | Who signs for each contracting company or group, and in how many contracts. |
| `GroupMembers` | 724,534 | Members of each consortium or temporary union with their share and leader (ceth-n4bn). |
| `SecopProcesses` | 9,099,694 | SECOP II processes (p6dx-8zbt): base price, invited, interested and bidding suppliers, award and awardee. |
| `SecopBidders` | 2,021,321 | Who bid in each SECOP II process (hgi6-6wh3). |
| `SecopContractEvents` | 9,555,221 | Additions (cb9c-h8sn) and suspensions (u99c-7mfm) of SECOP II contracts. |
| `SecopFines` | 2,309 | Fines and sanctions on contractors, SECOP I (4n4q-k399) and SECOP II (it5q-hg94). |
| `PublicOffices` | 42,678 | Politically exposed persons (Funcion Publica, 3qxn-uc22); a mayor is placed where they sign as spending officer, else where the entity name says. |
| `CampaignDonations` | 188,171 | Campaign income of the 2019 territorial elections (CNE Cuentas Claras, jgra-rz2t), amounts in pesos (the source writes two implied decimals). 2015 and 2023 are not published: a gap, not a zero. |
| `ContractDocuments` | 0 | Copies of SECOP I contract documents kept as evidence, with SHA-256 and capture time (B1b). SECOP II documents answer 403 from the platform's firewall: not retrievable automatically. |
| `RestitutionClaims` | 1,043 | URT: land restitution requests, plots and people per municipality of the plot (stock at the cut-off). |
| `MiningRoyalties` | 79,151 | ANM: royalties paid and volume per municipality, project, mineral and quarter, 2004 onwards. |
| `MiningTitleHolders` | 12,911 | ANM RUCOM: titles with an authorised operator and their holder (partial until the ANM answers). |
| `MiningTitleAnnotations` | 37,763 | ANM: acts inscribed on each active title in the National Mining Registry, with dates. |
| `HydrocarbonProduction` | 119,691 | ANH: monthly crude (barrels) and gas (thousand cubic feet) per municipality, field, contract and operator, 2013 onwards. |
| `HydrocarbonContracts` | 270 | ANH: hydrocarbon contracts with type, signing date, stage, basin, contractors and operator. |
| `AlluvialGold` | 298 | MinEnergia/UNODC EVOA: alluvial gold hectares with permits, in transition and illicit, 2014-2020. |
| `Companies` | 2,490,646 | Confecamaras RUES: legal persons and non-profit entities (and natural persons who are school-service contractors), by NIT, with legal representative. |
| `CompanyFinancials` | 50,000 | Supersociedades: the 10,000 largest companies each year, with revenue, profit, assets, liabilities and equity. |
| `Crops` | 318 | Crops of the Evaluaciones Agropecuarias Municipales, named without accents; the two series (2007-2018, 2019-2025) are joined by name: 146 crops are in both, oil palm and sugar cane among them. |
| `CropAreas` | 372,787 | Area planted and harvested (ha) and production (t) per municipality, year, semester (A, B; Y for crops reported by year) and crop, 2007-2025 (EVA, MinAgricultura and UPRA). |
| `CocaCultivation` | 4,572 | Coca hectares detected by satellite on 31 December, per municipality, 2001-2024 (SIMCI, UNODC and MinJusticia). |
| `TerriDataIndicators` | 1,739 | DNP TerriData's indicators: code, dimension (demography, education, health, housing, public finance, municipal and fiscal performance, economy, environment, poverty, labour, justice, peace and victims, ...), name and unit. |
| `TerriDataSources` | 143 | The entities TerriData takes each value from. |
| `MunicipalIndicators` | 12,488,869 | Every TerriData value per municipality, indicator, year and month, numeric or text (rurality category, development environment, DNP typology, Law 617 category, PDET). |
| `CuipoAccounts` | 1,348 | CUIPO's income account tree; each level adds up the next. |
| `CuipoFundingSources` | 222 | CUIPO's funding sources (SGP by sector, royalties, own resources, ...). |
| `CuipoSectors` | 29 | Sectors of the programmatic code (first two digits: 19 health, 22 education, ...). |
| `CuipoProducts` | 3,550 | Seven-digit programmatic codes of spending lines, with their sector. |
| `MunicipalIncome` | 505,604 | Pesos collected per municipality, account and funding source, year-end closes from 2023 and the latest quarter (CUIPO, CGR). |
| `MunicipalSpending` | 1,523,041 | Commitments, obligations and payments per municipality, account, product and funding source, same periods (CUIPO, CGR). The account tree repeats every level: read one level (2 total, 2.3 investment, ...). |
| `DepartmentalIndicators` | 421,302 | TerriData values for department totals, among them DANE's departmental Gini. |
| `TerriDataCategories` | 3,692 | The labels TerriData's text indicators take (rurality category, Law 617 category, ...), once each. |

## State_Action

| Table | Rows | What it is |
|---|---:|---|
| `SanctionTypes` | 54 | Kinds of disciplinary sanction as SIRI writes them. |
| `Sanctions` | 41,951 | Procuraduria SIRI: disciplinary sanctions in force, with role, position, entity, places, dates and authority; the person is named only in a public role (decision 42). |
| `StateEntities` | 249 | Every State entity that can hold a responsibility, with its kind and level. |
| `EntityJurisdictions` | 0 | Connection: entity and the municipalities it acts on, with validity. |
| `EntityFunctionAssignments` | 0 | Connection: entity and its functions (education, security, justice, victims ...), with validity. |
| `EntitySuccessions` | 0 | Connection: an entity and the one that replaced it. |
| `Norms` | 137 | Each norm read: type, number, date, title, government. |
| `NormProvisions` | 15,420 | Articles, paragraphs and numerals, with their text. |
| `NormExcerpts` | 1,689 | The literal piece of a provision a coding rests on. |
| `Objectives` | 341 | Desired future states named by a norm, with their type. |
| `Problems` | 66 | Socially relevant problems: the uncomfortable fact and the explanation given to it. |
| `Responsibilities` | 1,038 | What an entity must do, how far it reaches and where another's begins. |
| `Resources` | 378 | What a norm assigns: money, staff, time, authority, information, infrastructure. |
| `ExcerptObjectives` | 341 | Connection: excerpt and the objective coded in it, by coder. |
| `ObjectiveResources` | 73 | Connection: objective and a resource assigned to it, by coder. |
| `PolicyPaths` | 20 | The paths the contracts move along (school feeding, transport, buildings, financing, contracting, control, planning ...), as they came out of the reading (decision 85). |
| `NormPaths` | 281 | Connection: norm and the paths it rules. |
| `NormAmendments` | 328 | Connection: a provision and the provision that amends, repeals, adds to or regulates it, from the Senate's validity notes. |
| `ExcerptForces` | 2,153 | The force of each excerpt, by coder: assigns money, a responsible or another resource, removes or reassigns, sets a route, committee with responsibilities, discussion space, defines, programmatic, sanctions or controls (decisions 85, 86). |
| `Definitions` | 407 | What a norm or a speaker fixes something to be: who is a beneficiary, what the service is, what counts as the problem. |
| `EntityRelations` | 218 | What a provision sets between two entities or units: coordinates, reports to, finances, supervises, delegates to (decision 87). |
| `ObjectivePopulations` | 183 | Connection: objective and the population it is addressed to, with the defining criterion and gender when the norm distinguishes (decision 88). |
| `ObjectiveIndicators` | 34 | A plan's goal for an objective: indicator, baseline and target. |
| `ObjectiveIndicatorValues` | 0 | The observed value of a goal's indicator, year by year, with its source (decision 91). |
| `DiscourseVenues` | 19 | Where a discussion happens: plenary, committee, control body, planning office, outlet, with its nature and branch (decision 89). |
| `DiscourseDocuments` | 34 | What was discussed: debates, evaluations, control reports, technical reports, with venue, date, source, SHA-256 and text (empty when the source is closed). |
| `DiscourseNormLinks` | 40 | Connection: discussion document and the norm it debated, evaluated or criticised. |
| `InvestmentProjects` | 531,392 | Investment projects (BPIN): the bridge from plan to contract. |
| `InvestmentProjectYears` | 679,818 | An investment project year by year: unit, amount, beneficiaries, scope, objectives, results, progress and limits (decision 91). |
| `StateDocuments` | 0 | State documents that are not norms (management reports, diagnoses, booklets, manuals, guides), with the place they were produced (decision 92). |

## Research_Design

| Table | Rows | What it is |
|---|---:|---|
| `Decisions` | 96 | The decision log: what was decided, when, who adopted it and who proposed it (researcher, assistant, both; proposed_by empty when not established) and why (research/decisions.csv). |
| `DecisionObjects` | 242 | Connection: decision and the tables, modules or documents it governs. |
| `TypologyRuns` | 0 | Each grouping of municipalities: method, base year. |
| `TypologyMemberships` | 0 | Connection: municipality and its group in a run. |
| `CaseSelections` | 0 | Connection: group and a municipality chosen as a case, with its role (typical, deviant, twin). |

## Sources and coverage

| Source | Dataset | Description | From | To | Preliminary |
|---|---|---|---|---|---|
| medicina_legal | 2kpj-cktv | Medicina Legal, homicide |  |  | 1 |
| medicina_legal | 79dd-d24f | Medicina Legal, violence_children |  |  | 1 |
| medicina_legal | 9fs6-37ea | Medicina Legal, partner_violence |  |  | 0 |
| medicina_legal | ers2-kerr | Medicina Legal, violence_children |  |  | 0 |
| medicina_legal | f75u-mirk | Medicina Legal, suicide |  |  | 0 |
| medicina_legal | hyqu-diue | Medicina Legal, sexual_violence |  |  | 0 |
| medicina_legal | vtub-3de2 | Medicina Legal, homicide |  |  | 0 |
| police | ('bz43-8ahq', 'cantidad') | Police, sexual_violence |  |  | 0 |
| police | ('gepp-dxcs', 'cantidad') | Police, domestic_violence |  |  | 0 |
| police | ('m8fd-ahd9', 'cantidad') | Police, homicide |  |  | 0 |
| police | u8eq-92tb | Police, massacres | 2022-01-02 | 2026-09-30 | 0 |
| cnmh | 39qq-a72j | CNMH SIEVCAC, act of war | 1946-02-02 | 2026-03-31 | 0 |
| cnmh | 3xsy-8xcp | CNMH SIEVCAC, attack on a town | 1948-04-09 | 2026-03-31 | 0 |
| cnmh | 9r7i-ek3s | CNMH SIEVCAC, forced disappearance | 1948-02-13 | 2026-03-31 | 0 |
| cnmh | cdw6-jexv | CNMH SIEVCAC, kidnapping | 1946-03-15 | 2026-03-31 | 0 |
| cnmh | d78j-f66e | CNMH SIEVCAC, massacre | 1947-03-16 | 2026-03-31 | 0 |
| cnmh | grup-7tjb | CNMH SIEVCAC, landmines and explosive remnants | 1953-01-31 | 2026-03-31 | 0 |
| cnmh | hzd2-7ea7 | CNMH SIEVCAC, recruitment of children and adolescents | 1962-07-01 | 2026-03-31 | 0 |
| cnmh | k9qg-2svz | CNMH SIEVCAC, sexual violence | 1947-04-20 | 2026-03-31 | 0 |
| cnmh | sysu-pezb | CNMH SIEVCAC, selective killing | 1944-07-07 | 2026-03-31 | 0 |
| cnmh | x27p-cm5t | CNMH SIEVCAC, damage to civilian property | 1945-10-07 | 2026-03-31 | 0 |
| cnmh | yfd7-8c9d | CNMH SIEVCAC, terrorist attack | 1944-08-03 | 2026-03-31 | 0 |
| indepaz | indepaz-masacres | INDEPAZ massacre list (web page) | 2020-01-05 | 2026-10-05 | 0 |
| dane | anexo-censal-pobreza-municipal-2018.xlsx | DANE census 2018 |  |  | 0 |
| dane | CNPV-2018-NBI.xlsx | DANE census 2018 |  |  | 0 |
| dane | DCD-area-proypoblacion-Mun-1995-2004.xlsx | DANE population projections |  |  | 0 |
| dane | DCD-area-proypoblacion-Mun-2005-2017_VP.xlsx | DANE population projections |  |  | 0 |
| dane | DCD-area-sexo-edad-proypoblacion-Mun-1995-2004.xlsx | DANE population projections |  |  | 0 |
| dane | DCD-area-sexo-edad-proypoblacion-Mun-2005-2017_VP.xlsx | DANE population projections |  |  | 0 |
| dane | PPED-AreaMun-2018-2042_VP.xlsx | DANE population projections |  |  | 0 |
| dane | PPED-AreaSexoEdadMun-2018-2042_VP.xlsx | DANE population projections |  |  | 0 |
| dane | VIVIENDAS_Cuadros_CNPV_2018.XLSX | DANE census 2018 |  |  | 0 |
| icfes | kgxf-xxbe | Saber 11 results 2010-2022 |  |  | 0 |
| icfes | u37r-hjmu | Saber Pro results 2018-2022 |  |  | 0 |
| men | 5wck-szir | MEN higher-education enrolment |  |  | 0 |
| men | 6sqn-9wh9 | MEN Generacion E beneficiaries |  |  | 0 |
| men | cfw5-qzt5 | MEN directory of schools |  |  | 0 |
| men | nudc-7mev | MEN enrolment and dropout by municipality |  |  | 0 |
| minsalud | c36g-9fc2 | REPS health providers and sites |  |  | 0 |
| icetex | f673-3gn8 | ICETEX new beneficiaries |  |  | 0 |
| icetex | nvcf-b8a3 | ICETEX renewals |  |  | 0 |
| fiscalia | dbdv-iihs | Fiscalia SPOA criminal proceedings (V3) |  |  | 0 |

## Coverage by year

Rows (or cases) per source and year.

| | 2002 | 2003 | 2004 | 2005 | 2006 | 2007 | 2008 | 2009 | 2010 | 2011 | 2012 | 2013 | 2014 | 2015 | 2016 | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Medicina Legal cases |  |  |  |  |  |  |  |  |  |  |  |  |  | 110k | 112k | 115k | 119k | 118k | 79k | 91k | 105k | 110k | 100k | 97k | 55k |
| Police cases |  | 38k | 35k | 35k | 43k | 43k | 43k | 48k | 45k | 51k | 60k | 60k | 74k | 110k | 133k | 141k | 149k | 167k | 162k | 177k | 153k | 161k | 181k | 186k | 156k |
| CNMH events | 30k | 25k | 19k | 14k | 9,514 | 7,930 | 5,857 | 6,432 | 5,077 | 4,478 | 5,580 | 4,438 | 2,733 | 1,629 | 960 | 1,935 | 1,347 | 1,041 | 976 | 747 | 1,444 | 1,093 | 1,237 | 1,158 | 47 |
| INDEPAZ massacres |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  | 91 | 96 | 94 | 93 | 76 | 78 | 97 |
| Police massacres |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  | 93 | 100 | 87 | 90 | 82 |
| Saber 11 students |  |  |  |  |  |  |  |  | 571k | 572k | 581k | 576k | 569k | 568k | 561k | 559k | 20k | 559k | 15k | 16k | 553k |  |  |  |  |
| Saber 11 microdata | 434k | 355k | 431k | 451k | 472k | 502k | 506k | 525k | 571k | 572k | 581k | 576k | 569k | 568k | 561k | 559k | 562k | 567k | 520k | 549k | 553k |  |  |  |  |
| Saber Pro students |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  | 157k | 172k | 168k | 167k | 150k |  |  |  |  |
| MEN enrolment/dropout |  |  |  |  |  |  |  |  |  | 1,122 | 1,122 | 1,122 | 1,122 | 1,122 | 1,122 | 1,122 | 1,122 | 1,122 | 1,121 | 1,121 | 1,121 | 1,121 | 1,122 |  |  |
| TerriData values | 89k | 97k | 72k | 174k | 141k | 160k | 169k | 193k | 317k | 396k | 438k | 424k | 476k | 460k | 538k | 555k | 754k | 679k | 893k | 543k | 536k | 445k | 420k | 241k | 159k |
| CUIPO income rows |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  | 124k | 127k | 133k | 122k |
| Population | 40.2M | 40.7M | 41.2M | 41.7M | 42.2M | 42.7M | 43.1M | 43.6M | 44.1M | 44.6M | 45.0M | 45.4M | 45.9M | 46.3M | 46.8M | 47.4M | 48.3M | 49.3M | 50.4M | 51.1M | 51.6M | 52.1M | 52.6M | 53.1M | 53.4M |

## Known problems of the data

- **Saber 11 on datos.gov.co** (`kgxf-xxbe`): periods 20194 and 20224 list every student twice
  (1,096,524 rows for 546,211 students), so students are counted by distinct id. Calendar A 2018, 2020
  and 2021 are missing, and nothing after 2022 is there: those come from DataIcfes files. Seven 2011 rows
  write a score with a decimal comma and are left out. Before 2014-2 there is no global score and only
  mathematics and English are present; periods are compared as z-scores.
- **The exam changed in 2014-2**: scores before and after are not on the same scale.
- **Saber 11 microdata, cleaned on load**: a test written as -1 (2005-2007) is NULL, and an exam with every
  test at 0 was not taken or was annulled, so its scores are NULL. A single test at 0 is kept. In 2008-2009
  the computer question is coded 0/1/2 or 0/3 without a codebook and is left NULL. Floor, books, reading,
  internet hours and work hours exist only in the periods whose questionnaire asked them.
- **Police intra-family and sexual violence** rise three to five times between 2003 and 2026: they follow
  reporting (complaint channels, registration) more than prevalence. Homicide is the reliable long series.
- **Massacres disagree across sources.** From 2020, INDEPAZ and Police agree on 75-79% of events each way;
  80% of CNMH massacres are in INDEPAZ, but CNMH holds only 15% of INDEPAZ's, and 45% of those with four
  or more victims. The gap is mostly CNMH coverage or lag, not the 3-versus-4-victims definition.
  The Police massacre table starts in 2022.
- **INDEPAZ** is a web page: column order changes by year, some rows swap department and municipality,
  2024-2025 write two-digit years, a few have no victim count yet. Two rows place a municipality in the
  wrong department (La Ceja in Risaralda, Cimitarra in Norte de Santander) and are left without a code.
- **CNMH** cases with year 0 have no date. Its latest months are documented with a lag (cut-off in each
  dataset's description).
- **Medicina Legal** sexual orientation and gender identity read "No habia sido implementada" before the
  variable was collected.
- **DANE files** do not agree on where the code is (the 1995-2004 file has it in DPMP, 2005-2017 in MPIO).
- **ICETEX** publishes the department of origin only.
- **No municipal Gini** is published yearly: `Structural_Violence.Inequality` is empty on purpose.
- **The cultural index sits near its floor** in most municipality-years: socio-political homicide is rare,
  so one component is often zero, and a geometric mean with a zero component collapses to the floor
  (0.001). Multi-year windows, or another way of combining that dimension, are an analysis decision.
- **Saber 11 2023-2025** are only published on DataIcfes (icfes.gov.co), which answers 403 Forbidden from
  the machine that built this database. The microdata here run 2000-1 to 2022-2, from the ICFES period
  files. Before 2014-2 the exam had other areas: natural sciences is the mean of biology, chemistry and
  physics, social is the mean of history and geography, critical reading is language.
- **Saber 11 microdata gaps and codes**: there is no 2003-1 file (calendar B, first semester of 2003). Inside
  the files the second semester of 2019-2022 is coded 20194, 20204, 20214, 20224 (the file names say 20192 ...);
  the database keeps the code written inside the file. The 2019-1 file writes its column names in lowercase.
- **Saber 11 microdata 2000-2009** place the school's municipality by name; it is matched within the
  department, or through the school's ICFES code as later files place it.
- **TerriData** gives no value for 21 territories: the 19 non-municipalized areas of the Amazon, San Andres
  and Nuevo Belen de Bajira. Its values are in current pesos (finance) or the unit of each indicator; many
  indicators exist only for some years. The rurality category (indicator 010010007) is the peer group of
  `panel.quality`.
- **CUIPO** starts in 2023 for municipalities on datos.gov.co; each quarter is cumulative. The money of
  2000-2024 is in TerriData's public finance dimension.
- **Codes**: Medicina Legal writes 5001, ICFES and DANE 05001. Every source is normalised to the DANE code;
  names never join.

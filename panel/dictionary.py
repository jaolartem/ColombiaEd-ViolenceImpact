"""
Writes docs/data_dictionary.md from the loaded database: what each table is, its source, its row count
and coverage, and the known problems of the data.

    python -m panel.dictionary

Descriptions live here; numbers come from the database, so the document says what is loaded.
"""
from pathlib import Path

import pandas as pd

from panel.load_db import connect

ROOT = Path(__file__).resolve().parent.parent

TABLES = {
    "RelationsAndConclusions": {
        "OversightLinks": "The contract each SECOP II interventoria watches, by the contract number its object cites or the most alike object of the same entity's works (decision 51). Hand check of 14: text links 10 of 10, reference links 3 of 4.",
        "ReciprocalOversight": "Pairs of parties that oversee each other's contracts, directly or through a consortium or temporary union one belongs to.",
        "InfluenceGroups": "Influence group analysis (decision 57) per municipality and mayoral term, SECOP II territorial entities: contracts, value, HHI, top-5 share, persistence from the term before, reach of the top five, group share, 2019 campaign donors who contracted, top spending officer's share. 2016-2019 is partial (SECOP II coverage).",
        "InfluenceLinks": "The parties behind each influence measure (top contractor, persistent contractor, donor who contracted, spending officer), with the contracts and value of the link. Structure, not findings about persons (decision 61).",
        "PersonLinks": "Circles of influence (decision 103): two natural persons tied in a municipality through school-service contracts (signed with, supervised, officials of the same contract, partners behind the same contractor) or 2019 donations, with contracts, value and years.",
        "PersonCircles": "Each person's circle in the nation, a region, a department, a subregion or a municipality: main role, persons tied (the lines they concentrate), contracts and value (each contract once), weighted PageRank, rank by persons tied.",
        "Regions": "DNP's regions and SGR subregions (TerriData 010010002, 010010003); a subregion is named with its department.",
        "MunicipalityRegions": "Connection: municipality - its region and its subregion (latest TerriData year).",
        "PersonGroups": "Groups of influence (decision 105): the communities of the network of persons (Louvain, seed 105), with persons, municipalities, departments, contracts, value and their most connected person.",
        "PersonGroupMembers": "Connection: person - their group of influence.",
        "PersonGroupPlaces": "The lines of each group of influence in each municipality (whole when both persons belong to it, half when one does), with contracts and value.",
        "PersonBridges": "Nodal persons (decision 106): groups each person touches, lines to other groups, participation and betweenness in the giant part of the network of persons, rank in the nation.",
        "InfluenceDescriptives": "Median concentration and persistence of contracting by municipality category (law 617) and term.",
        "DisplacementAgreement": "Per municipality and year: RUV expulsion rate and its robust z against the municipality's own years, OCHA mass events, CNMH events with forced displacement, Fiscalia art. 180 proceedings; high confidence when two sources or more agree (decision 56).",
        "DataFiles": "Every Parquet file kept on the Drive instead of the database: raw SECOP datasets and typed SECOP II contracts, with the path inside Google Drive, rows, size and, for typed files, SHA-256.",
        "ContractFlags": "One row per school-service contract with 0/1 flags (direct award, single bidder, short publication, additions, sanctioned contractor, reciprocal oversight, campaign donor); NULL where the flag cannot be measured (decision 84).",
        "ContractLogicIndex": "Per municipality, year and service: contracts, value, each flag's share, the share of measured flags raised (logic_index) and whether an entity was published under another NIT.",
        "ProceedingOutcomes":"Fiscalia defendants (piva-db2c) for crimes against the public administration and against democratic participation, by municipality, year of the facts, stage and state.",
        "ImpunityRates": "Conviction (reached Ejecucion de Penas) and archive (inactive in Indagacion) rates of crimes against the public administration, by municipality and government.",
        "ControlSources": "Every control-body dataset found on datos.gov.co (Contraloria General and territorial comptrollers, Procuraduria, Fiscalia, Auditoria): what exists.",
        "TrendAlerts": "Two years or more of Saber 11 takers or pupils below the municipality's own trend net of the national year effect, by more than 2 robust SD, with the candidates that moved in the window (decision 52).",
        "CommodityEducation": "Within-municipality change in coca, mining royalties and oil per 1,000 inhabitants against Saber z, dropout and net enrolment, municipality and year x peer-group effects, SE clustered by municipality.",
        "PopulationByArea": "DANE projections by area: urban (cabecera) and rural (centros poblados y rural disperso) population per municipality and year, 1995-2042.",
        "PoliceCrimes": "Crimes of the Police records loaded by panel.police_more (theft by kind, extortion, kidnapping, threats, illegal mines intervened).",
        "Weapons": "Weapon or means as the Police records it (arma de fuego, arma blanca, sin empleo de armas, ...).",
        "PoliceRecords": "Police SIEDCO records by municipality, day, crime and weapon: theft 2003 onwards (with weapon from 2010), extortion and kidnapping 2003 onwards, threats 2010-2025, illegal mines 2010 onwards.",
        "MunicipalAreas": "Area of each municipality in hectares, from the IGAC limits.",
        "MunicipalNeighbours": "Pairs of municipalities that share a border (IGAC limits); the spatial weights.",
        "PeerGroups": "Peer group of each municipality and year: law 617 category (fixed, decision 48) x population band (decision 47).",
        "SeriesMeasures": "The measures of the series: theme, unit, and direction (+1 higher is worse, -1 higher is better).",
        "MunicipalSeries": "Every measure per municipality, year and area: value, rate (per 100,000, per inhabitant, per 1,000 ha or share), smoothed rate, z within year, area and peer group, annual change.",
        "SubIndices": "Sub-index of each theme per municipality, year and area: mean of its measures signed z, when at least half are present.",
        "SaberSelection": "Who sits Saber 11 per municipality and period: takers, share outside the school, takers per grade-11 pupil and per population aged 16-17, percentiles 10/50/90, and the mean if the missing sat at the 10th percentile.",
        "SchoolScores": "Mean global z per school and period (none below 10 takers), and every school's empirical Bayes score with its reliability (decision 49).",
        "SmallSchools": "Schools below 10 takers in a period, classified as official rural, official urban, adult or weekend programmes, or other private (decision 49).",
        "SaberCalendars": "Saber 11 calendar A and calendar B school takers per year and school sector: takers, schools, schools in both calendars, municipalities, private share, raw mean, z against calendar A, percentiles, and the calendar B gap after sector and household (decision 97).",
        "CohortExposure": "Violence (homicide, armed-conflict victims) lived by each birth cohort in its municipality of residence from age 6 to 16, and the cohort Saber outcome (calendar A).",
        "EventTwins": "Treated municipalities of each arrival (palm, coca surge, royalties, massacre) and their 3 nearest twins of the same peer group.",
        "EventStudy": "Treated minus twins, relative to the year before, from 5 years before to 5 after, per event and outcome (education, violence and crime).",
        "CropBelts": "The sugar-cane belt and the panela-cane municipalities against their 3 nearest twins of the same peer group, year by year, on violence, crime and education.",
        "ArmedGroupPresence": "CNMH events and victims per municipality, year and family of presumed perpetrator (FARC, FARC dissidents, ELN, other guerrilla, paramilitary, post-demobilisation group, agent of the State, unidentified) (decision 98).",
        "PanelAssociations": "Within-municipality associations (municipality and year fixed effects, errors clustered by municipality) of violence and education with armed-group presence and with the crop shares.",
        "SubTopicIndices": "Sub-topic indices per municipality and year: organised crime, intimidation, common crime, armed conflict, sugar cane, oil palm, coca, mining and oil, the State's performance, Saber (calendar A), permanence in school; higher means more of what the name says (decision 100).",
        "ExpectationChecks": "Each relation of research/expectations.csv checked against the sign that was expected, in the country and within each law 617 category (decision 100).",
        "SpatialAutocorrelation": "Moran's I of each sub-index per year.",
        "LocalClusters": "LISA cluster of each municipality, year and sub-index.",
        "ContractorReach": "School-service contractors: municipalities, contracts, value, first and last year (named, decision 42).",
        "ContractConcentration": "Concentration of school-service contracting per municipality, year and service: contractors, HHI, top share.",
        "ContractorLinks": "Each contractor links to sanctions and to the company register.",
        "SeriesBreaks": "Structural breaks in national series, with the government in office.",
        "SaberGaps": "Mean Saber global z per period by area, school sector and peer group; a period ending in 1 is calendar B, measured against calendar A (decision 97).",
        "VarianceShares": "Share of the variance of the global z between municipalities, between schools and within schools, raw and after household context.",
        "TheftByMunicipality": "View over CriminalProceedings: simple theft (article 239, under-reported) and qualified theft (article 240) per municipality and year, attempts left out; never added up (decision 45).",
        "Departments": "DANE departments.",
        "Municipalities": "DANE municipalities (2018 census geography). `id` is the DANE code as a number; every fact joins on it.",
        "Sexes": "F, M, U (unknown, not reported, or total).",
        "Population": "DANE projections and back-projections (2018 census base), mid-year, all areas, 1995-2042.",
        "PopulationBySexAge": "The same by sex and age: 5-year bands, single ages 15-19 (the Saber 11 cohort), 80+.",
        "Governments": "Presidential terms, 7 August to 7 August: Uribe I and II, Santos I and II, Duque, Petro.",
        "Government_Phases": "Terms, with Santos II split at the final peace agreement (24 Nov 2016).",
        "Sources": "Institutions the data comes from, with their kind: official record, memory observatory, press-based, census, administrative.",
        "SourceDatasets": "Each dataset, file or page read, with its coverage.",
        "ViolenceIndicators": "Catalogue of count indicators and the Galtung dimension they belong to (the legend, not a cause).",
        "ViolenceCases": "Medicina Legal: homicide, suicide, intra-family violence (children; other relatives and older adults), partner and sexual violence, per municipality, year and victim's sex. Definitive 2015-2024, preliminary January 2025 to July 2026.",
        "PoliceDailyCases": "Police (MinDefensa): homicide, intra-family violence, sexual offences per municipality and day, January 2003 to the last update.",
        "PeriodRates": "Cases per 100,000 person-years by government and by phase, per municipality and measure, over the exact days each source covers.",
        "FinalViolenceIndex": "Geometric mean of the four dimension indices, 2015-2025.",
        "PenalCodeTitles": "Penal Code titles as the Fiscalia writes them (crimes against life, against the public administration, ...).",
        "PenalCodeChapters": "Penal Code chapters under their title.",
        "Crimes": "Each crime under its Fiscalia code, with the article that defines it (aggravations share the article).",
        "TheftByMunicipality": "View over CriminalProceedings: simple theft (article 239, under-reported) and qualified theft (article 240) per municipality and year, attempts left out; never added up (decision 45).",
        "CriminalProceedings": "Fiscalia SPOA proceedings by municipality and year of the facts, crime, urban or rural place and grade (consummated, aggravated, attempted), 2004-2026; comparable from 2010 (the accusatory system reached every district by 2008). Reported crimes, not convictions; one death can open more than one proceeding.",
        "SmoothedValues": "Empirical Bayes value of each rate, mean and share that rests on a base, pulled toward the department; written by `panel.quality`.",
        "DataQualityFlags": "What the validation of each source found, per municipality, column and period: error, missing, inconsistent, break, small base or extreme. Detail in docs/data_quality.md.",
    },
    "Physical_violence": {
        "LandmineEvents": "Descontamina: landmine accidents and incidents per municipality, year and month, 1990-2023.",
        "LandmineVictims": "Descontamina: each landmine victim (no names) with condition, outcome, sex and age range.",
        "EventModalities": "CNMH modalities of armed-conflict violence (massacre, selective killing, forced disappearance, kidnapping, landmines, recruitment, attack on a town, act of war, damage to civilian property, sexual violence, terrorist attack).",
        "Perpetrators": "Presumed perpetrators as the source writes them.",
        "ViolenceEvents": "One row per event: CNMH (all modalities, from 1958), INDEPAZ massacres (2020-), Police massacres (2022-). Date and its precision, municipality, victims, presumed perpetrator, displacement and confinement marks, and the massacre cluster.",
        "EventLinks": "Triangulation of massacres across sources: same municipality, at most 3 days apart (15 when one date is month-only), one to one.",
        "PhysicalViolenceIndex": "Homicide, suicide, violence against children, other intra-family violence (Medicina Legal), 2015-2025.",
    },
    "Cultural_violence": {
        "IdentityGroups": "Categories of victim identity as Medicina Legal records them: racial ancestry, group, indigenous people, sexual orientation, gender identity, circumstance.",
        "IdentityViolenceCases": "Homicides and suicides per municipality, year and identity category.",
        "CulturalViolenceIndex": "Homicide of Black, Indigenous and Mulatto victims, of members of vulnerable groups, and socio-political homicide.",
    },
    "GENDER_VIOLENCE": {
        "GenderViolenceIndex": "Partner and sexual violence per 100,000 inhabitants; homicide and suicide of women per 100,000 women.",
    },
    "Structural_Violence": {
        "CensusMigration2018": "DANE CNPV 2018 microdata counted per municipality, area, locality, urban sector and five-year age group: persons, arrivals in five years and in twelve months from another municipality and from abroad, born abroad, attending school (decision 104).",
        "SchoolSiteSurroundings": "Each school site of the MEN directory 2019 with its coordinates (rounded at the source to about 1.1 km) and the census 2018 counts of children aged 5-19 who arrived from another municipality or from abroad in the urban sectors within 1.5 km (decision 107).",
        "StudentOrigin": "Nationality, document type and country of residence of each Saber 11 taker, from the ICFES period files (2005 onwards; decision 104).",
        "DisplacementRegistry": "RUV (UARIV krnc-8azs), latest cut: people displaced by municipality of expulsion and of arrival, year and life stage. Under-registration and false registration are known: read for trend and composition, never alone (decision 56). The arrival column is incomplete at the source: at the 2026-10-31 cut it adds up to about 1.0 million people against 10.8 million expelled (Bogota, ages 18-28, 2002: 275 arrivals), so it cannot show where the displaced arrive.",
        "MassDisplacementEvents": "OCHA Colombia mass displacement events (50 people or 10 families or more), by municipality and month, 2008 onwards (HDX).",
        "Census2018Municipal": "DANE census 2018 per municipality: IPM (census source) and its 15 deprivations, NBI and components, floors, public services including internet, people by energy stratum.",
        "Inequality": "Empty: no municipal Gini is published yearly. Documented gap.",
        "SchoolsByMunicipality": "View over Education_Outcomes.SchoolYears: establishments, sites and enrolment by municipality, year and sector, 2015-2025 (2023 rebuilt, decision 39).",
        "HealthSites": "MinSalud REPS: registered health sites by municipality, class of provider and legal nature.",
        "StructuralViolenceIndex": "Census 2018 deprivation (IPM, NBI, no internet) and lack of health sites.",
    },
    "Education_Outcomes": {
        "UpperSecondaryEnrolment": "MEN: grade 11 and adult cycle 26 enrolment and approval per municipality, year and sector, 2019-2024 (copied years not loaded).",
        "ExamPeriods": "Saber 11 periods, calendar, scale (the exam changed in 2014-2) and government in office.",
        "MunicipalScores": "Saber 11 per municipality of the school, period and sex, 2010-2022 (ICFES API). A check only: MunicipalScoresMicro, from the microdata, is the canonical table.",
        "Schools": "Establishments (decision 38): DANE code, latest name and municipality. Those of the MEN directory 2015-2025 and those seen only in the Saber 11 microdata; sector as Saber 11 reports it.",
        "SchoolYears": "MEN directory, one row per establishment and year, 2015-2025: certified entity that runs it, sector, calendar, character, enrolment and number of sites. 2023 rebuilt from a truncated source (decision 39).",
        "SchoolCalendars": "MEN calendar codes: A, B, other.",
        "SchoolCharacters": "MEN character of upper secondary: academic, technical, both, does not apply.",
        "SchoolAttributeKinds": "What establishments declared in the MEN snapshot of 2016: zone, type, levels, grades, shifts, specialties, models, languages, ethnic groups, disabilities, boarding, stratum, provider, building owner, indigenous reserve, contracted enrolment.",
        "SchoolAttributeValues": "Each value of each kind, written as the source writes it.",
        "SchoolAttributes": "One declared value of one establishment in one year (fourth normal form: lists split into rows).",
        "MunicipalScoresMicro": "Saber 11 per municipality and period from the microdata, 2000-2022: students, mean and z-score of mathematics and of the global score: ICFES's own since 2014-2, the simple mean of the five tests before.",
        "Students": "Each exam taker, 2000-1 to 2022-2 (ICFES period files), with the area (urban or rural) and DANE code of the site of their school as the file records them (2005-2, 2009-2 and 2010 on; 5,840 establishments have exam takers from sites in both areas).",
        "StudentScores": "Each exam taker's scores; before 2014-2 sciences and social are means of the old areas. global_mean, the simple mean of the five tests, exists for every period.",
        "EnrolmentAndDropout": "MEN: net enrolment, dropout, approval, repetition per municipality, 2011-2024.",
        "SaberProByMunicipality": "Saber Pro 2018-2022 by the municipality of the school the student finished: the other side of the door.",
        "HigherEdEnrolment": "MEN higher-education enrolment by municipality where the programme is offered, 2015-2021.",
        "GeneracionE": "Generacion E beneficiaries by municipality, 2021 cut-offs.",
        "IcetexCredits": "ICETEX new credits and renewals by department of origin (no municipality is published).",
    },
    "Student_Context": {
        "StudentHousehold": "What each exam taker reports about home; each period asked different questions, so blanks mean not asked.",
        "StudentPractices": "Books at home, daily reading, internet use (asked since the 2010s).",
        "MunicipalStudentContext": "What a municipality's exam takers report, 2010-2022 (ICFES API): internet, computer, car, washing machine, stratum 1-2, mother's education.",
    },
    "Territorial_Context": {
        "ContractingUnits": "A contracting unit is a NIT plus one of its dependencies (unit_key; '' is the central unit), built from every published entity name by rules and recorded decisions (research/name_decisions.csv).",
        "ContractingUnitNames": "Every published SECOP entity name with the NIT it was filed under, its distinct contracts and years, and the unit it belongs to (rule, typo, decision, name and place). 447 SECOP I mayoralty names were filed under another municipality's NIT and count at their true NIT (decision 75).",
        "Parties": "One identity per document: a natural or legal person, or a group (consortium, temporary union) known by its SECOP code. Filler documents left out.",
        "PartyNames": "Every name a document was published under in SECOP II, with how often and when.",
        "PartyRoles": "Contracts per party, role (contractor, spending officer, supervisor, payment officer), entity and year; name_matches = 0 marks a role published under a name unlike the party's (a mistyped document), left out of analyses.",
        "LegalRepresentations": "Who signs for each contracting company or group, and in how many contracts.",
        "GroupMembers": "Members of each consortium or temporary union with their share and leader (ceth-n4bn).",
        "SecopProcesses": "SECOP II processes (p6dx-8zbt): base price, invited, interested and bidding suppliers, award and awardee.",
        "SecopBidders": "Who bid in each SECOP II process (hgi6-6wh3).",
        "SecopContractEvents": "Additions (cb9c-h8sn) and suspensions (u99c-7mfm) of SECOP II contracts.",
        "SecopFines": "Fines and sanctions on contractors, SECOP I (4n4q-k399) and SECOP II (it5q-hg94).",
        "PublicOffices": "Politically exposed persons (Funcion Publica, 3qxn-uc22); a mayor is placed where they sign as spending officer, else where the entity name says.",
        "CampaignDonations": "Campaign income of the 2019 territorial elections (CNE Cuentas Claras, jgra-rz2t), amounts in pesos (the source writes two implied decimals). 2015 and 2023 are not published: a gap, not a zero.",
        "ContractDocuments": "Copies of SECOP I contract documents kept as evidence, with SHA-256 and capture time (B1b). SECOP II documents answer 403 from the platform's firewall: not retrievable automatically.",
        "ReadContracts": "Contracts chosen to be read into findings (decision 102), with why: bulk for the local model, critical or nodal for Claude, validation, example.",
        "ContractTexts": "The text of each contract document as extracted (pdftotext), with its path in the text root, pages, hash and whether it has a text layer; citations point into it.",
        "ContractReadings": "One reader's reading of one contract: the reader (State_Action.Coders), the model as run, the codebook's hash, the importance the reader gave it, findings loaded and rejected.",
        "ContractReadingTexts": "Connection: reading - document text the reader was given.",
        "ContractFindingKinds": "Catalogue of what a contract finding is about (party, object, scope, value, funding, term, payment, obligation, control, sanction, guarantee, award, legal basis, subcontracting, anomaly, modification).",
        "ContractRoles": "Catalogue of the parts a party plays in a contract, with the kind of action of State_Action.Responsibilities.",
        "ContractFindings": "One thing a reading found in a contract, in one English sentence, with the figure and date it is about.",
        "ContractFindingParties": "Who a finding names and in which role, as written; matched to Parties by identity number, never by name (decision 61).",
        "ContractCitations": "The literal quote each finding rests on: document text, page and character offsets computed by the loader.",
        "ContractFindingReviews": "A second reader's verdict on a finding (decision 72); the view ContractFindingStatus lets the researcher's verdict decide.",
        "RestitutionClaims": "URT: land restitution requests, plots and people per municipality of the plot (stock at the cut-off).",
        "MiningRoyalties": "ANM: royalties paid and volume per municipality, project, mineral and quarter, 2004 onwards.",
        "MiningTitleHolders": "ANM RUCOM: titles with an authorised operator and their holder (partial until the ANM answers).",
        "MiningTitleAnnotations": "ANM: acts inscribed on each active title in the National Mining Registry, with dates.",
        "HydrocarbonProduction": "ANH: monthly crude (barrels) and gas (thousand cubic feet) per municipality, field, contract and operator, 2013 onwards.",
        "HydrocarbonContracts": "ANH: hydrocarbon contracts with type, signing date, stage, basin, contractors and operator.",
        "AlluvialGold": "MinEnergia/UNODC EVOA: alluvial gold hectares with permits, in transition and illicit, 2014-2020.",
        "Companies": "Confecamaras RUES: legal persons and non-profit entities (and natural persons who are school-service contractors), by NIT, with legal representative.",
        "CompanyFinancials": "Supersociedades: the 10,000 largest companies each year, with revenue, profit, assets, liabilities and equity.",
        "Crops": "Crops of the Evaluaciones Agropecuarias Municipales, named without accents; the two series (2007-2018, 2019-2025) are joined by name: 146 crops are in both, oil palm and sugar cane among them.",
        "CropAreas": "Area planted and harvested (ha) and production (t) per municipality, year, semester (A, B; Y for crops reported by year) and crop, 2007-2025 (EVA, MinAgricultura and UPRA).",
        "CocaCultivation": "Coca hectares detected by satellite on 31 December, per municipality, 2001-2024 (SIMCI, UNODC and MinJusticia).",
        "TerriDataIndicators": "DNP TerriData's indicators: code, dimension (demography, education, health, housing, public finance, municipal and fiscal performance, economy, environment, poverty, labour, justice, peace and victims, ...), name and unit.",
        "TerriDataSources": "The entities TerriData takes each value from.",
        "MunicipalIndicators": "Every TerriData value per municipality, indicator, year and month, numeric or text (rurality category, development environment, DNP typology, Law 617 category, PDET).",
        "CuipoAccounts": "CUIPO's income account tree; each level adds up the next.",
        "CuipoFundingSources": "CUIPO's funding sources (SGP by sector, royalties, own resources, ...).",
        "CuipoSectors": "Sectors of the programmatic code (first two digits: 19 health, 22 education, ...).",
        "CuipoProducts": "Seven-digit programmatic codes of spending lines, with their sector.",
        "MunicipalIncome": "Pesos collected per municipality, account and funding source, year-end closes from 2023 and the latest quarter (CUIPO, CGR).",
        "MunicipalSpending": "Commitments, obligations and payments per municipality, account, product and funding source, same periods (CUIPO, CGR). The account tree repeats every level: read one level (2 total, 2.3 investment, ...).",
        "DepartmentalIndicators": "TerriData values for department totals, among them DANE's departmental Gini.",
        "TerriDataCategories": "The labels TerriData's text indicators take (rurality category, Law 617 category, ...), once each.",
    },
    "State_Action": {
        "SanctionTypes": "Kinds of disciplinary sanction as SIRI writes them.",
        "Sanctions": "Procuraduria SIRI: disciplinary sanctions in force, with role, position, entity, places, dates and authority; the person is named only in a public role (decision 42).",
        "StateEntities": "Every State entity that can hold a responsibility, with its kind and level.",
        "EntityJurisdictions": "Connection: entity and the municipalities it acts on, with validity.",
        "EntityFunctionAssignments": "Connection: entity and its functions (education, security, justice, victims ...), with validity.",
        "EntitySuccessions": "Connection: an entity and the one that replaced it.",
        "Norms": "Each norm read: type, number, date, title, government.",
        "NormProvisions": "Articles, paragraphs and numerals, with their text.",
        "NormExcerpts": "The literal piece of a provision a coding rests on.",
        "Objectives": "Desired future states named by a norm, with their type.",
        "Problems": "Socially relevant problems: the uncomfortable fact and the explanation given to it.",
        "Responsibilities": "What an entity must do, how far it reaches and where another's begins.",
        "Resources": "What a norm assigns: money, staff, time, authority, information, infrastructure.",
        "ExcerptObjectives": "Connection: excerpt and the objective coded in it, by coder.",
        "ObjectiveResources": "Connection: objective and a resource assigned to it, by coder.",
        "PolicyPaths": "The paths the contracts move along (school feeding, transport, buildings, financing, contracting, control, planning ...), as they came out of the reading (decision 85).",
        "NormPaths": "Connection: norm and the paths it rules.",
        "NormAmendments": "Connection: a provision and the provision that amends, repeals, adds to or regulates it, from the Senate's validity notes.",
        "ExcerptForces": "The force of each excerpt, by coder: assigns money, a responsible or another resource, removes or reassigns, sets a route, committee with responsibilities, discussion space, defines, programmatic, sanctions or controls (decisions 85, 86).",
        "Definitions": "What a norm or a speaker fixes something to be: who is a beneficiary, what the service is, what counts as the problem.",
        "EntityRelations": "What a provision sets between two entities or units: coordinates, reports to, finances, supervises, delegates to (decision 87).",
        "ObjectivePopulations": "Connection: objective and the population it is addressed to, with the defining criterion and gender when the norm distinguishes (decision 88).",
        "ObjectiveIndicators": "A plan's goal for an objective: indicator, baseline and target.",
        "ObjectiveIndicatorValues": "The observed value of a goal's indicator, year by year, with its source (decision 91).",
        "DiscourseVenues": "Where a discussion happens: plenary, committee, control body, planning office, outlet, with its nature and branch (decision 89).",
        "DiscourseDocuments": "What was discussed: debates, evaluations, control reports, technical reports, with venue, date, source, SHA-256 and text (empty when the source is closed).",
        "DiscourseNormLinks": "Connection: discussion document and the norm it debated, evaluated or criticised.",
        "InvestmentProjects": "Investment projects (BPIN): the bridge from plan to contract.",
        "InvestmentProjectYears": "An investment project year by year: unit, amount, beneficiaries, scope, objectives, results, progress and limits (decision 91).",
        "StateDocuments": "State documents that are not norms (management reports, diagnoses, booklets, manuals, guides), with the place they were produced (decision 92).",
    },
    "Research_Design": {
        "Decisions": "The decision log: what was decided, when, who adopted it and who proposed it (researcher, assistant, both; proposed_by empty when not established) and why (research/decisions.csv).",
        "DecisionObjects": "Connection: decision and the tables, modules or documents it governs.",
        "TypologyRuns": "Each grouping of municipalities: method, base year.",
        "TypologyMemberships": "Connection: municipality and its group in a run.",
        "CaseSelections": "Connection: group and a municipality chosen as a case, with its role (typical, deviant, twin).",
    },
}

KNOWN_PROBLEMS = """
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
"""


def main():
    db = connect()
    cur = db.cursor()
    lines = ["# Data dictionary", "",
             "Generated from the loaded database by `python -m panel.dictionary`. The model and its frame are in",
             "`Tables_and_relations.sql`; how to rebuild everything is in the README.", ""]
    for schema, tables in TABLES.items():
        lines += [f"## {schema}", "", "| Table | Rows | What it is |", "|---|---:|---|"]
        for table, text in tables.items():
            cur.execute(f"SELECT COUNT(*) FROM `{schema}`.`{table}`")
            lines.append(f"| `{table}` | {cur.fetchone()[0]:,} | {text} |")
        lines.append("")

    lines += ["## Sources and coverage", "", "| Source | Dataset | Description | From | To | Preliminary |", "|---|---|---|---|---|---|"]
    cur.execute("""SELECT s.code, d.dataset, d.description, d.coverage_from, d.coverage_to, d.preliminary
                   FROM RelationsAndConclusions.SourceDatasets d JOIN RelationsAndConclusions.Sources s ON s.id = d.source_id
                   ORDER BY s.id, d.dataset""")
    for row in cur.fetchall():
        lines.append("| " + " | ".join("" if v is None else str(v) for v in row) + " |")
    lines.append("")

    lines += ["## Coverage by year", "", "Rows (or cases) per source and year.", ""]
    queries = {
        "Medicina Legal cases": "SELECT year, SUM(cases) FROM RelationsAndConclusions.ViolenceCases GROUP BY year",
        "Police cases": "SELECT YEAR(day), SUM(cases) FROM RelationsAndConclusions.PoliceDailyCases GROUP BY YEAR(day)",
        "CNMH events": "SELECT YEAR(e.day), COUNT(*) FROM Physical_violence.ViolenceEvents e JOIN RelationsAndConclusions.SourceDatasets d ON d.id = e.dataset_id WHERE d.source_id = 3 GROUP BY YEAR(e.day)",
        "INDEPAZ massacres": "SELECT YEAR(e.day), COUNT(*) FROM Physical_violence.ViolenceEvents e JOIN RelationsAndConclusions.SourceDatasets d ON d.id = e.dataset_id WHERE d.source_id = 4 GROUP BY YEAR(e.day)",
        "Police massacres": "SELECT YEAR(e.day), COUNT(*) FROM Physical_violence.ViolenceEvents e JOIN RelationsAndConclusions.SourceDatasets d ON d.id = e.dataset_id WHERE d.source_id = 2 GROUP BY YEAR(e.day)",
        "Saber 11 students": "SELECT p.year, SUM(m.students) FROM Education_Outcomes.MunicipalScores m JOIN Education_Outcomes.ExamPeriods p ON p.id = m.exam_period_id GROUP BY p.year",
        "Saber 11 microdata": "SELECT p.year, COUNT(*) FROM Education_Outcomes.Students s JOIN Education_Outcomes.ExamPeriods p ON p.id = s.exam_period_id GROUP BY p.year",
        "Saber Pro students": "SELECT year, SUM(students) FROM Education_Outcomes.SaberProByMunicipality GROUP BY year",
        "MEN enrolment/dropout": "SELECT year, COUNT(*) FROM Education_Outcomes.EnrolmentAndDropout GROUP BY year",
        "TerriData values": "SELECT year, COUNT(*) FROM Territorial_Context.MunicipalIndicators GROUP BY year",
        "CUIPO income rows": "SELECT period DIV 10000, COUNT(*) FROM Territorial_Context.MunicipalIncome GROUP BY period DIV 10000",
        "Population": "SELECT year, SUM(population) FROM RelationsAndConclusions.Population GROUP BY year",
    }
    matrix = {}
    for label, q in queries.items():
        cur.execute(q)
        matrix[label] = {int(y): float(n) for y, n in cur.fetchall() if y is not None}
    years = list(range(2002, 2027))
    lines.append("| | " + " | ".join(str(y) for y in years) + " |")
    lines.append("|---|" + "---:|" * len(years))
    for label, row in matrix.items():
        cells = []
        for y in years:
            v = row.get(y)
            cells.append("" if not v else (f"{v / 1e6:.1f}M" if v >= 1e6 else f"{v / 1e3:.0f}k" if v >= 1e4 else f"{v:,.0f}"))
        lines.append(f"| {label} | " + " | ".join(cells) + " |")
    lines += ["", KNOWN_PROBLEMS.strip(), ""]

    path = ROOT / "docs" / "data_dictionary.md"
    path.parent.mkdir(exist_ok=True)
    path.write_text("\n".join(lines), encoding="utf-8")
    print(f"wrote {path}")
    db.close()


if __name__ == "__main__":
    main()

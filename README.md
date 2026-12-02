# Data Science Project: Exploring the Relationship between Violence and Colombian Saber Test Results

In this repository, we delve into the intricate world of violence and its potential impact on educational outcomes, as represented by the Saber tests in Colombia. Employing rigorous data analysis methodologies and a systematic approach, this project seeks to shed light on patterns and correlations that might be instrumental for decision-makers in the educational and public policy sectors.

## :construction: Project Status: In Progress

The project has made significant strides in understanding, processing, and preparing the data for detailed analysis. While the extraction phase has been largely completed, the transformation phase is currently underway. The next steps will involve a thorough data analysis, visualization, and modeling to decipher the intricate relationship between violence and educational outcomes.

### :heavy_check_mark: Done

- **Data**: every source is read by DANE municipality code.
  - Violence: Medicina Legal, Police by day 2003-2026, CNMH conflict events in 11 modalities, INDEPAZ massacres, with the three massacre sources triangulated event by event.
  - DANE: population by sex and age 1995-2042, census 2018.
  - Education: Saber 11 aggregates and microdata 2000-2022, Saber Pro, MEN enrolment and dropout, higher education, Generacion E, ICETEX.
  - Access: schools and health sites.
  - Territory and money: DNP TerriData (1,624 indicators per municipality: demography, public finance, municipal and fiscal performance, economy, poverty, peace and victims, rurality category) and CUIPO budget execution from 2023.
- **Model**: ten schemas loaded into MariaDB, with rates by government and phase, and the physical, cultural, gender, structural and final indices.
- **Documentation**: data dictionary with coverage and the known problems of each source.

### :soon: Next

1. Define the research questions and the kind of analysis (cartography of associations, municipal trajectories, networks of co-occurrence, multilevel models as one more inscription).
2. Saber 11 2023-2025 from DataIcfes.
3. Maps by government.

## :triangular_ruler: Research Design

**Objective.** To analyse the relation between violence, in its forms, structural violence included, and the results of the Saber exams, read in the frame Colombia makes observable: armed conflict, peace negotiation, post-conflict and alternative governments. The project is in its data collection, cleaning and loading phase; the exploratory analysis will set the variables, the studies and the questions.

**The exam as an operator.** Saber 11 translates years of a student's life into a number that universities, scholarships and credits know how to read. In some places that number opens a door, and in others it does not. Violence is followed as a material effect that opens or closes those doors: a closed road, a mine on the way to school, a recruitment, a confinement, a massacre.

The project takes symmetric sociology as its frame. It assumes no structure that explains in advance. It records the associations (territory, armed actor, kind of event, school, exam, higher education, scholarship) so they can be described. Class, structure and power are where the description may arrive, Marx included; they are not where it starts.

**Galtung as the map's legend.** Harm is classified as **physical** (homicide, suicide, intra-family violence, conflict events), **cultural** (violence that targets an identity), **gender** (partner and sexual violence, homicide and suicide of women) and **structural** (avoidable deprivation and access). Each dimension has an index: rates per 100,000 become sub-indices between fixed goalposts, combined with a geometric mean as in the UNDP Human Development Index. The indices are one more inscription on the map, not the explanation.

**Two levels.** The **municipality** (DANE code) carries everything that comes from external sources. The **student** carries the scores and what each exam taker reports about home and family. The students' answers never enter an index. They are set beside what the 2018 census says about the same municipality: only those who reached grade 11 sit the exam, so the gap measures who did not.

**Time.** Every dated fact is placed in a government: Uribe I and II, Santos I and II, the latter split into negotiation and implementation of the peace agreement, Duque, and Petro. This gives the long-term comparison from 2002 to 2026.

The model is in `Tables_and_relations.sql` (ten schemas). What each table holds, its coverage and the known problems of the data are in [`docs/data_dictionary.md`](docs/data_dictionary.md); what the validation of each source found, municipality by municipality, is in [`docs/data_quality.md`](docs/data_quality.md). The review of the model and its pending fixes are in [`docs/model_review.md`](docs/model_review.md); every decision taken, with who took it and why, is in [`research/decisions.csv`](research/decisions.csv). The hardware and software the results were produced with, and the checks made when the operating system changed, are in [`docs/computing_environment.md`](docs/computing_environment.md).

## :inbox_tray: Getting the Data

The public datasets on datos.gov.co need no user or password. An app token (environment variable `SOCRATA_APP_TOKEN`, or `api.app_token` in `config.json`) only raises the rate limit. Each module writes CSV files to `output/panel/` and documents its sources at the top of the file.

```bash
pip install -r requirements.txt
python -m panel.build            # Medicina Legal 2015-2026, Saber 11 2010-2022 (API), MEN 2011-2024, DANE population
python -m panel.longterm         # comparison by government with the monthly Police series and CNMH massacres
python -m panel.police           # Police records by day, 2003-2026: homicide, intra-family and sexual violence
python -m panel.events           # CNMH (11 modalities), INDEPAZ and Police massacres, and their triangulation
python -m panel.identity         # homicides and suicides by the victim's identity and the circumstance
python -m panel.census           # DANE census 2018 (IPM, NBI, dwellings, stratum) and population by sex and age
python -m panel.door             # Saber Pro, higher-education enrolment, Generacion E, ICETEX
python -m panel.access           # health sites (REPS)
python -m panel.schools          # MEN: each establishment, its yearly facts and what it declared in 2016
python -m panel.fiscalia         # Fiscalia SPOA: criminal proceedings by municipality, year and crime, 2004 onwards
python -m panel.crops            # what each municipality grows (EVA 2007-2025) and its coca (SIMCI 2001-2024)
python -m panel.secop            # SECOP: contracting by entity and year, and every school-service contract
python -m panel.secop_raw --all  # every SECOP dataset, raw and complete, to DATA_ROOT (config.json data_root)
python -m panel.names entities   # name archaeology: NIT + dependency units, names without NIT, review queue
python -m panel.secop            # again: contracts attributed by unit (true NIT, names with no NIT), entities placed by their rows
python -m panel.population       # DANE population by area (urban, rural), 1995-2042
python -m panel.police_more      # Police: theft (with weapon), extortion, kidnapping, threats, illegal mines
python -m panel.sanctions        # Procuraduria SIRI: disciplinary sanctions in force
python -m panel.conflict_more    # Descontamina landmine events and victims; URT restitution requests
python -m panel.extractives      # ANM royalties, RUCOM and registry; ANH oil and gas; alluvial gold
python -m panel.companies        # Confecamaras register and Supersociedades' largest firms (--contractors)
python -m panel.geography        # IGAC municipal limits: areas and neighbours
python -m panel.graduates        # MEN grade 11 and adult cycle 26 enrolment and approval
python -m panel.takers           # Saber 11 files read again: taker type, residence, socio-economic index
python -m panel.analysis.series  # peer groups, municipal series, z and sub-indices (decision 47)
python -m panel.analysis.further # selection, cohorts, twins, spatial, networks, breaks, gaps, variance
python -m panel.analysis.report  # notebooks/first_look.ipynb and docs/reports/first_look.html
python -m panel.schools --areas  # Saber 11 files read again: area and site of each exam taker's school
python -m panel.student_context  # what each municipality's exam takers report, 2010-2022
python -m panel.load_db          # everything into MariaDB/MySQL (DB_HOST, DB_USER, DB_PASS), with rates and indices
python -m panel.dataicfes --data "path/to/Saber11 files"   # Saber 11 microdata 2000-2022, one row per student
python -m panel.dataicfes --refresh 20061,20062           # read some periods again; --derive only cleans and aggregates
python -m panel.dnp              # DNP TerriData: every indicator per municipality, all years (3.3 GB)
python -m panel.fiscal           # CUIPO: income and spending of each municipality, 2023 onwards
python -m panel.certification    # MEN: which certified entity runs each municipality's education, 2011 onwards
python -m panel.design           # the decision log (research/decisions.csv) into Research_Design
python -m panel.lineage          # split municipalities: lineage and constant territories
python -m panel.event_details    # CNMH armed groups and the acts committed with each event
python -m panel.catalogs         # catalogs of the categories the facts store, with their keys
python -m panel.gini             # check of a municipal income Gini from Saber 11 (it failed: not loaded)
python -m panel.quality          # validates each source by its own rules; writes docs/data_quality.md
python -m panel.dictionary       # rewrites docs/data_dictionary.md from the database
```

The folders the modules read and write are set in `config.json` (`data_root`, `source_data`, `evidence_root`) or by environment variables; empty means a default inside the repository. [`panel/paths.py`](panel/paths.py) lists them.

Saber 11 microdata come from the ICFES period files (`SB11_<year><semester>`). 2023-2025 are only published on [DataIcfes](https://www.icfes.gov.co/investigaciones/data-icfes/).

## :wrench: Tools and Technologies Used

- **Python**: The backbone of the project, instrumental in data processing and analysis.
- **SQL**: For structured data storage and complex query operations.
- **Excel**: Initial data understanding and minor transformations.
- **PowerBI** (Planned): For crafting informative and interactive dashboards.
- **Tableau** (Planned): Another visualization tool to diversify representation.

## :man_teacher: About Me

Hello! I'm Jaime Olarte, a seasoned professional with expertise in quantitative research and data analysis across social, political, and educational spheres. My odyssey has been characterized by harnessing data to drive evidence-based decisions, from analyzing academic performance reports to influencing public policies. With a robust background encompassing roles like Social Sciences Teacher, Assistant Professor, and Sales & Business Trainer, I've constantly strived to bridge data with actionable insights. Proficient with tools such as SQL, Python, Excel, and Power BI, I communicate fluently in English and Spanish. Dive into my [LinkedIn](www.linkedin.com/in/jaime-andrés-olarte-martínez) for a deeper dive into my professional journey.

## :raising_hand: Contributing & Feedback

As someone passionate about data and its potential, I believe in collaborative growth. Your feedback, suggestions, or contributions can significantly enrich this project. Feel free to raise an issue or submit a pull request.

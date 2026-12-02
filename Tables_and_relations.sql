-- =====================================================================================================
-- Violence and education in Colombia: data model
--
-- Frame
--   The Saber 11 exam is read as an operator: it translates years of a student's life into a number
--   that universities, scholarships and credits know how to read, and in some places that number opens
--   a door and in others it does not. Violence is followed as a material effect (a closed road, a mine
--   on the way to school, a recruitment, a confinement, a massacre) that opens or closes those doors.
--   Nothing is assumed to explain anything in advance: the model records the associations so they can
--   be described (symmetric sociology); structure, class and power are what the description may arrive
--   at, not where it starts.
--
--   Galtung's typology is the map's legend, a way of classifying harm, not a cause:
--     physical  - homicide, suicide, intra-family violence, conflict events
--     cultural  - violence that targets an identity (ethnic, vulnerable group, socio-political)
--     gender    - partner and sexual violence, homicide and suicide of women
--     structural- avoidable deprivation (census 2018) and access to school and health
--   Each index is a geometric mean of sub-indices between fixed goalposts, as in the UNDP Human
--   Development Index. Indices are one more inscription on the map, never the explanation.
--
--   Two levels:
--     municipality - everything from external sources (Medicina Legal, Police, CNMH, INDEPAZ, DANE,
--                    MEN, MinSalud). Nothing the students report enters an index.
--     student      - each Saber 11 exam taker: scores and what the student reports about home and
--                    family (Student_Context), set beside what DANE says of the same municipality.
--                    Only those who reached grade 11 sit the exam: the gap measures who did not.
--
--   Time: every dated fact can be placed in a government (Uribe I to Petro) and in a phase of it.
--
-- Keys
--   Municipalities.id is the DANE code as a number (5001 = Medellin): '5001' and '05001' are the same
--   key. Names never join anything.
-- =====================================================================================================

SET @OLD_UNIQUE_CHECKS=@@UNIQUE_CHECKS, UNIQUE_CHECKS=0;
SET @OLD_FOREIGN_KEY_CHECKS=@@FOREIGN_KEY_CHECKS, FOREIGN_KEY_CHECKS=0;
SET @OLD_SQL_MODE=@@SQL_MODE, SQL_MODE='ONLY_FULL_GROUP_BY,STRICT_TRANS_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION';

DROP SCHEMA IF EXISTS `Phisical_violence`;           -- old misspelled name
DROP SCHEMA IF EXISTS `RelationsAndConclusions`;
DROP SCHEMA IF EXISTS `Physical_violence`;
DROP SCHEMA IF EXISTS `Structural_Violence`;
DROP SCHEMA IF EXISTS `Cultural_violence`;
DROP SCHEMA IF EXISTS `GENDER_VIOLENCE`;
DROP SCHEMA IF EXISTS `Student_Context`;
DROP SCHEMA IF EXISTS `Education_Outcomes`;
DROP SCHEMA IF EXISTS `Territorial_Context`;
DROP SCHEMA IF EXISTS `State_Action`;
DROP SCHEMA IF EXISTS `Research_Design`;

CREATE SCHEMA `RelationsAndConclusions` DEFAULT CHARACTER SET utf8mb4;   -- place, population, time, sources, final index
CREATE SCHEMA `Physical_violence`       DEFAULT CHARACTER SET utf8mb4;
CREATE SCHEMA `Structural_Violence`     DEFAULT CHARACTER SET utf8mb4;
CREATE SCHEMA `Cultural_violence`       DEFAULT CHARACTER SET utf8mb4;
CREATE SCHEMA `GENDER_VIOLENCE`         DEFAULT CHARACTER SET utf8mb4;
CREATE SCHEMA `Student_Context`         DEFAULT CHARACTER SET utf8mb4;   -- what students report; never in an index
CREATE SCHEMA `Education_Outcomes`      DEFAULT CHARACTER SET utf8mb4;   -- Saber 11, Saber Pro, MEN, scholarships
CREATE SCHEMA `Territorial_Context`     DEFAULT CHARACTER SET utf8mb4;   -- DNP TerriData: every indicator per municipality
CREATE SCHEMA `State_Action`            DEFAULT CHARACTER SET utf8mb4;   -- the State as a network: entities, norms, coding
CREATE SCHEMA `Research_Design`         DEFAULT CHARACTER SET utf8mb4;   -- decision log, typology, case selection


-- =====================================================================================================
-- RelationsAndConclusions: place, population, time, sources
-- =====================================================================================================

CREATE TABLE `RelationsAndConclusions`.`Departments` (
    `id`   INT          NOT NULL PRIMARY KEY,            -- DANE department code (5 = Antioquia)
    `name` VARCHAR(100) NOT NULL
);

CREATE TABLE `RelationsAndConclusions`.`Municipalities` (
    `id`            INT          NOT NULL PRIMARY KEY,   -- DANE municipality code (5001 = Medellin)
    `name`          VARCHAR(100) NOT NULL,
    `department_id` INT          NOT NULL,
    FOREIGN KEY (`department_id`) REFERENCES `RelationsAndConclusions`.`Departments` (`id`)
);

CREATE TABLE `RelationsAndConclusions`.`Sexes` (
    `id`   CHAR(1)     NOT NULL PRIMARY KEY,             -- F, M, U (unknown / not reported / total)
    `name` VARCHAR(20) NOT NULL
);

CREATE TABLE `RelationsAndConclusions`.`Population` (     -- DANE, mid-year, all areas, 1995-2042
    `municipality_id` INT  NOT NULL,
    `year`            YEAR NOT NULL,
    `population`      INT  NOT NULL,
    PRIMARY KEY (`municipality_id`, `year`),
    FOREIGN KEY (`municipality_id`) REFERENCES `RelationsAndConclusions`.`Municipalities` (`id`)
);

CREATE TABLE `RelationsAndConclusions`.`PopulationBySexAge` (   -- 5-year bands, single ages 15-19 (the exam cohort)
    `municipality_id` INT     NOT NULL,
    `year`            YEAR    NOT NULL,
    `sex_id`          CHAR(1) NOT NULL,
    `age_from`        TINYINT NOT NULL,
    `age_to`          TINYINT NULL,                      -- NULL = and over (80+)
    `population`      INT     NOT NULL,
    PRIMARY KEY (`municipality_id`, `year`, `sex_id`, `age_from`),
    FOREIGN KEY (`municipality_id`) REFERENCES `RelationsAndConclusions`.`Municipalities` (`id`),
    FOREIGN KEY (`sex_id`)          REFERENCES `RelationsAndConclusions`.`Sexes` (`id`)
);

CREATE TABLE `RelationsAndConclusions`.`Governments` (
    `id`         INT          NOT NULL PRIMARY KEY,
    `code`       VARCHAR(30)  NOT NULL UNIQUE,           -- uribe_1, uribe_2, santos_1, santos_2, duque, petro
    `president`  VARCHAR(100) NOT NULL,
    `start_date` DATE         NOT NULL,                  -- terms start on 7 August
    `end_date`   DATE         NOT NULL                   -- exclusive
);

CREATE TABLE `RelationsAndConclusions`.`Government_Phases` (
    `id`            INT          NOT NULL PRIMARY KEY,
    `government_id` INT          NOT NULL,
    `code`          VARCHAR(40)  NOT NULL UNIQUE,
    `description`   VARCHAR(255) NULL,
    `start_date`    DATE         NOT NULL,
    `end_date`      DATE         NOT NULL,
    FOREIGN KEY (`government_id`) REFERENCES `RelationsAndConclusions`.`Governments` (`id`)
);

CREATE TABLE `RelationsAndConclusions`.`Sources` (
    `id`            INT          NOT NULL PRIMARY KEY,
    `code`          VARCHAR(40)  NOT NULL UNIQUE,        -- medicina_legal, police, cnmh, indepaz, dane, icfes, men, minsalud, icetex
    `institution`   VARCHAR(200) NOT NULL,
    `kind`          ENUM('official_record', 'memory_observatory', 'press_based', 'census', 'administrative') NOT NULL,
    `url`           VARCHAR(255) NULL,
    `description`   VARCHAR(500) NULL
);

CREATE TABLE `RelationsAndConclusions`.`SourceDatasets` (   -- each dataset read, with what it covers
    `id`            INT          NOT NULL AUTO_INCREMENT PRIMARY KEY,
    `source_id`     INT          NOT NULL,
    `dataset`       VARCHAR(80)  NOT NULL UNIQUE,        -- datos.gov.co id, file or page
    `description`   VARCHAR(255) NULL,
    `coverage_from` DATE         NULL,
    `coverage_to`   DATE         NULL,
    `preliminary`   TINYINT(1)   NOT NULL DEFAULT 0,
    FOREIGN KEY (`source_id`) REFERENCES `RelationsAndConclusions`.`Sources` (`id`)
);

CREATE TABLE `RelationsAndConclusions`.`ViolenceIndicators` (
    `id`          INT          NOT NULL PRIMARY KEY,
    `code`        VARCHAR(40)  NOT NULL UNIQUE,
    `dimension`   ENUM('physical', 'cultural', 'gender') NOT NULL,
    `description` VARCHAR(255) NULL
);

-- Medicina Legal: cases per municipality, year, indicator and victim's sex
CREATE TABLE `RelationsAndConclusions`.`ViolenceCases` (
    `municipality_id` INT     NOT NULL,
    `year`            YEAR    NOT NULL,
    `indicator_id`    INT     NOT NULL,
    `sex_id`          CHAR(1) NOT NULL,
    `dataset_id`      INT     NOT NULL,
    `cases`           INT     NOT NULL,
    PRIMARY KEY (`municipality_id`, `year`, `indicator_id`, `sex_id`, `dataset_id`),
    FOREIGN KEY (`municipality_id`) REFERENCES `RelationsAndConclusions`.`Municipalities` (`id`),
    FOREIGN KEY (`indicator_id`)    REFERENCES `RelationsAndConclusions`.`ViolenceIndicators` (`id`),
    FOREIGN KEY (`sex_id`)          REFERENCES `RelationsAndConclusions`.`Sexes` (`id`),
    FOREIGN KEY (`dataset_id`)      REFERENCES `RelationsAndConclusions`.`SourceDatasets` (`id`)
);

-- Police: cases per municipality and day (so every case falls in its exact government)
CREATE TABLE `RelationsAndConclusions`.`PoliceDailyCases` (
    `municipality_id` INT     NOT NULL,
    `day`             DATE    NOT NULL,
    `indicator_id`    INT     NOT NULL,
    `sex_id`          CHAR(1) NOT NULL,
    `cases`           INT     NOT NULL,
    PRIMARY KEY (`municipality_id`, `day`, `indicator_id`, `sex_id`),
    KEY `by_day` (`day`),
    FOREIGN KEY (`municipality_id`) REFERENCES `RelationsAndConclusions`.`Municipalities` (`id`),
    FOREIGN KEY (`indicator_id`)    REFERENCES `RelationsAndConclusions`.`ViolenceIndicators` (`id`),
    FOREIGN KEY (`sex_id`)          REFERENCES `RelationsAndConclusions`.`Sexes` (`id`)
);

-- Rates per government or phase: cases over the person-years the source covers in that period
CREATE TABLE `RelationsAndConclusions`.`PeriodRates` (
    `municipality_id` INT          NOT NULL,
    `period_kind`     ENUM('government', 'phase') NOT NULL,
    `period_code`     VARCHAR(40)  NOT NULL,
    `measure`         VARCHAR(60)  NOT NULL,             -- police_homicide, cnmh_massacre_victims, ...
    `cases`           DOUBLE       NOT NULL,
    `person_years`    DOUBLE       NOT NULL,
    `rate_per_100k`   DOUBLE       NULL,
    PRIMARY KEY (`municipality_id`, `period_kind`, `period_code`, `measure`),
    FOREIGN KEY (`municipality_id`) REFERENCES `RelationsAndConclusions`.`Municipalities` (`id`)
);

-- Final index: geometric mean of the dimension indices
CREATE TABLE `RelationsAndConclusions`.`FinalViolenceIndex` (
    `municipality_id`      INT   NOT NULL,
    `year`                 YEAR  NOT NULL,
    `physical_index`       FLOAT NULL,
    `cultural_index`       FLOAT NULL,
    `gender_index`         FLOAT NULL,
    `structural_index`     FLOAT NULL,               -- census 2018: the same every year
    `final_violence_index` FLOAT NULL,
    PRIMARY KEY (`municipality_id`, `year`),
    FOREIGN KEY (`municipality_id`) REFERENCES `RelationsAndConclusions`.`Municipalities` (`id`)
);


-- =====================================================================================================
-- Physical_violence: events (CNMH, INDEPAZ, Police massacres), their links, and the physical index
-- =====================================================================================================

CREATE TABLE `Physical_violence`.`EventModalities` (
    `code` CHAR(2)      NOT NULL PRIMARY KEY,            -- MA massacre, AS selective killing, DF forced disappearance, ...
    `name` VARCHAR(100) NOT NULL
);

CREATE TABLE `Physical_violence`.`Perpetrators` (
    `id`   INT          NOT NULL AUTO_INCREMENT PRIMARY KEY,
    `name` VARCHAR(150) NOT NULL UNIQUE                  -- as the source writes it: GRUPO PARAMILITAR, GUERRILLA, ...
);

CREATE TABLE `Physical_violence`.`PerpetratorGroups` (     -- the armed group, under its category
    `id`             INT          NOT NULL PRIMARY KEY,
    `perpetrator_id` INT          NOT NULL,
    `name`           VARCHAR(200) NOT NULL,                 -- as CNMH writes it: FARC, ELN, AUTODEFENSAS UNIDAS DE COLOMBIA AUC ...
    UNIQUE KEY (`perpetrator_id`, `name`),
    FOREIGN KEY (`perpetrator_id`) REFERENCES `Physical_violence`.`Perpetrators` (`id`)
);

CREATE TABLE `Physical_violence`.`SimultaneousActs` (      -- acts CNMH records together with an event
    `id`   TINYINT      NOT NULL PRIMARY KEY,
    `code` VARCHAR(40)  NOT NULL UNIQUE,
    `name` VARCHAR(120) NOT NULL
);

CREATE TABLE `Physical_violence`.`ActForms` (              -- the form an act took, when the source writes it (gender-based violence)
    `id`     INT          NOT NULL PRIMARY KEY,
    `act_id` TINYINT      NOT NULL,
    `label`  VARCHAR(200) NOT NULL,
    UNIQUE KEY (`act_id`, `label`),
    FOREIGN KEY (`act_id`) REFERENCES `Physical_violence`.`SimultaneousActs` (`id`)
);

CREATE TABLE `Physical_violence`.`ViolenceEvents` (
    `id`               INT          NOT NULL AUTO_INCREMENT PRIMARY KEY,
    `dataset_id`       INT          NOT NULL,
    `source_event_id`  VARCHAR(60)  NOT NULL,
    `modality_code`    CHAR(2)      NOT NULL,
    `day`              DATE         NULL,
    `date_precision`   ENUM('day', 'month', 'year') NULL,
    `municipality_id`  INT          NULL,
    `victims`          FLOAT        NULL,
    `perpetrator_id`   INT          NULL,                -- the category: guerrilla, paramilitary group, agent of the State ...
    `perpetrator_group_id` INT      NULL,                -- the group: FARC, ELN, AUC, National Army ... (panel.event_details)
    `massacre_cluster` VARCHAR(60)  NULL,                -- same value = the same massacre in several sources
    UNIQUE (`dataset_id`, `source_event_id`),
    KEY `by_place_day` (`municipality_id`, `day`),
    FOREIGN KEY (`dataset_id`)      REFERENCES `RelationsAndConclusions`.`SourceDatasets` (`id`),
    FOREIGN KEY (`modality_code`)   REFERENCES `Physical_violence`.`EventModalities` (`code`),
    FOREIGN KEY (`municipality_id`) REFERENCES `RelationsAndConclusions`.`Municipalities` (`id`),
    FOREIGN KEY (`perpetrator_id`)  REFERENCES `Physical_violence`.`Perpetrators` (`id`),
    FOREIGN KEY (`perpetrator_group_id`) REFERENCES `Physical_violence`.`PerpetratorGroups` (`id`)
);

CREATE TABLE `Physical_violence`.`EventSimultaneousActs` (  -- connection: event - an act committed with it
    `event_id` INT     NOT NULL,
    `act_id`   TINYINT NOT NULL,
    `persons`  INT     NULL,                                -- persons who suffered it, when the source counts them
    `form_id`  INT     NULL,                                -- its form, when the source writes one
    PRIMARY KEY (`event_id`, `act_id`),
    FOREIGN KEY (`event_id`) REFERENCES `Physical_violence`.`ViolenceEvents` (`id`),
    FOREIGN KEY (`act_id`)   REFERENCES `Physical_violence`.`SimultaneousActs` (`id`),
    FOREIGN KEY (`form_id`)  REFERENCES `Physical_violence`.`ActForms` (`id`)
);

CREATE TABLE `Physical_violence`.`EventLinks` (           -- triangulation: same municipality, <= 3 days (15 if month only)
    `event_a_id` INT NOT NULL,
    `event_b_id` INT NOT NULL,
    `day_gap`    INT NOT NULL,
    PRIMARY KEY (`event_a_id`, `event_b_id`),
    FOREIGN KEY (`event_a_id`) REFERENCES `Physical_violence`.`ViolenceEvents` (`id`),
    FOREIGN KEY (`event_b_id`) REFERENCES `Physical_violence`.`ViolenceEvents` (`id`)
);

CREATE TABLE `Physical_violence`.`PhysicalViolenceIndex` (
    `municipality_id`         INT   NOT NULL,
    `year`                    YEAR  NOT NULL,
    `subin_homicide`          FLOAT NULL,
    `subin_suicide`           FLOAT NULL,
    `subin_violence_children` FLOAT NULL,
    `subin_domestic_violence` FLOAT NULL,                -- other relatives and older adults
    `physical_violence_index` FLOAT NULL,
    PRIMARY KEY (`municipality_id`, `year`),
    FOREIGN KEY (`municipality_id`) REFERENCES `RelationsAndConclusions`.`Municipalities` (`id`)
);


-- =====================================================================================================
-- Cultural_violence: violence that targets an identity
-- =====================================================================================================

CREATE TABLE `Cultural_violence`.`IdentityGroups` (
    `id`   INT          NOT NULL AUTO_INCREMENT PRIMARY KEY,
    `kind` ENUM('racial_ancestry', 'vulnerable_group', 'indigenous_people', 'sexual_orientation',
                'gender_identity', 'circumstance') NOT NULL,
    `name` VARCHAR(200) NOT NULL,
    UNIQUE (`kind`, `name`)
);

CREATE TABLE `Cultural_violence`.`IdentityViolenceCases` (    -- Medicina Legal, homicides and suicides
    `municipality_id`   INT  NOT NULL,
    `year`              YEAR NOT NULL,
    `indicator_id`      INT  NOT NULL,
    `identity_group_id` INT  NOT NULL,
    `preliminary`       TINYINT(1) NOT NULL,
    `cases`             INT  NOT NULL,
    PRIMARY KEY (`municipality_id`, `year`, `indicator_id`, `identity_group_id`),
    FOREIGN KEY (`municipality_id`)   REFERENCES `RelationsAndConclusions`.`Municipalities` (`id`),
    FOREIGN KEY (`indicator_id`)      REFERENCES `RelationsAndConclusions`.`ViolenceIndicators` (`id`),
    FOREIGN KEY (`identity_group_id`) REFERENCES `Cultural_violence`.`IdentityGroups` (`id`)
);

CREATE TABLE `Cultural_violence`.`CulturalViolenceIndex` (
    `municipality_id`                  INT   NOT NULL,
    `year`                             YEAR  NOT NULL,
    `subin_ethnic_homicide`            FLOAT NULL,       -- victims of Black, Indigenous or Mulatto ancestry
    `subin_vulnerable_group_homicide`  FLOAT NULL,       -- victims from a vulnerable group
    `subin_sociopolitical_homicide`    FLOAT NULL,       -- political killing, socio-political violence, armed confrontation
    `cultural_violence_index`          FLOAT NULL,
    PRIMARY KEY (`municipality_id`, `year`),
    FOREIGN KEY (`municipality_id`) REFERENCES `RelationsAndConclusions`.`Municipalities` (`id`)
);


-- =====================================================================================================
-- GENDER_VIOLENCE
-- =====================================================================================================

CREATE TABLE `GENDER_VIOLENCE`.`GenderViolenceIndex` (
    `municipality_id`        INT   NOT NULL,
    `year`                   YEAR  NOT NULL,
    `subin_partner_violence` FLOAT NULL,                 -- per 100,000 inhabitants
    `subin_sexual_violence`  FLOAT NULL,
    `subin_female_homicide`  FLOAT NULL,                 -- per 100,000 women
    `subin_female_suicide`   FLOAT NULL,
    `gender_violence_index`  FLOAT NULL,
    PRIMARY KEY (`municipality_id`, `year`),
    FOREIGN KEY (`municipality_id`) REFERENCES `RelationsAndConclusions`.`Municipalities` (`id`)
);


-- =====================================================================================================
-- Structural_Violence: avoidable deprivation (census 2018) and access
-- =====================================================================================================

CREATE TABLE `Structural_Violence`.`Census2018Municipal` (      -- DANE CNPV 2018; IPM (census source) and NBI
    `municipality_id`                       INT   NOT NULL PRIMARY KEY,
    `ipm`                                   FLOAT NULL,     -- % of people in multidimensional poverty
    `dep_illiteracy`                        FLOAT NULL,     -- % of people in households with each deprivation
    `dep_low_educational_attainment`        FLOAT NULL,
    `dep_early_childhood_care_barriers`     FLOAT NULL,
    `dep_health_access_barriers`            FLOAT NULL,
    `dep_dependency_rate`                   FLOAT NULL,
    `dep_critical_overcrowding`             FLOAT NULL,
    `dep_inadequate_excreta_disposal`       FLOAT NULL,
    `dep_school_non_attendance`             FLOAT NULL,
    `dep_inadequate_wall_material`          FLOAT NULL,
    `dep_inadequate_floor_material`         FLOAT NULL,
    `dep_school_lag`                        FLOAT NULL,
    `dep_no_improved_water`                 FLOAT NULL,
    `dep_no_health_insurance`               FLOAT NULL,
    `dep_child_labour`                      FLOAT NULL,
    `dep_informal_work`                     FLOAT NULL,
    `nbi`                                   FLOAT NULL,     -- % of people with unsatisfied basic needs
    `nbi_misery`                            FLOAT NULL,
    `nbi_housing`                           FLOAT NULL,
    `nbi_services`                          FLOAT NULL,
    `nbi_overcrowding`                      FLOAT NULL,
    `nbi_school_non_attendance`             FLOAT NULL,
    `nbi_economic_dependency`               FLOAT NULL,
    `dwellings_occupied`                    INT   NULL,
    `share_earth_floor`                     FLOAT NULL,     -- shares of occupied dwellings (0-1)
    `share_electricity`                     FLOAT NULL,
    `share_water`                           FLOAT NULL,
    `share_sewer`                           FLOAT NULL,
    `share_gas`                             FLOAT NULL,
    `share_garbage`                         FLOAT NULL,
    `share_internet`                        FLOAT NULL,
    `share_stratum_1`                       FLOAT NULL,     -- shares of people by energy stratum (0-1)
    `share_stratum_2`                       FLOAT NULL,
    `share_stratum_3`                       FLOAT NULL,
    `share_stratum_4`                       FLOAT NULL,
    `share_stratum_5`                       FLOAT NULL,
    `share_stratum_6`                       FLOAT NULL,
    `share_no_electricity_service`          FLOAT NULL,
    `share_stratum_1_2`                     FLOAT NULL,
    FOREIGN KEY (`municipality_id`) REFERENCES `RelationsAndConclusions`.`Municipalities` (`id`)
);

CREATE TABLE `Structural_Violence`.`InequalityMeasures` (   -- how a Gini was obtained
    `code`        VARCHAR(40)  NOT NULL PRIMARY KEY,
    `description` VARCHAR(500) NOT NULL
);

CREATE TABLE `Structural_Violence`.`Inequality` (            -- municipal Gini estimates (no yearly official one exists)
    `municipality_id` INT         NOT NULL,
    `year`            SMALLINT    NOT NULL,
    `measure`         VARCHAR(40) NOT NULL,
    `gini`            FLOAT       NOT NULL,
    `households`      INT         NULL,                       -- the base it rests on
    PRIMARY KEY (`municipality_id`, `year`, `measure`),
    FOREIGN KEY (`municipality_id`) REFERENCES `RelationsAndConclusions`.`Municipalities` (`id`),
    FOREIGN KEY (`measure`)         REFERENCES `Structural_Violence`.`InequalityMeasures` (`code`)
);


CREATE TABLE `Structural_Violence`.`HealthSites` (               -- MinSalud REPS, latest cut-off
    `municipality_id` INT          NOT NULL,
    `provider_class`  VARCHAR(120) NOT NULL,
    `legal_nature`    VARCHAR(60)  NOT NULL,
    `sites`           INT          NOT NULL,
    PRIMARY KEY (`municipality_id`, `provider_class`, `legal_nature`),
    FOREIGN KEY (`municipality_id`) REFERENCES `RelationsAndConclusions`.`Municipalities` (`id`)
);

CREATE TABLE `Structural_Violence`.`StructuralViolenceIndex` (  -- census 2018 and access
    `municipality_id`           INT   NOT NULL PRIMARY KEY,
    `subin_multidimensional_poverty` FLOAT NULL,
    `subin_unsatisfied_needs`   FLOAT NULL,
    `subin_no_internet`         FLOAT NULL,
    `subin_health_access`       FLOAT NULL,              -- fewer health sites per 100,000 = more deprivation
    `structural_violence_index` FLOAT NULL,
    FOREIGN KEY (`municipality_id`) REFERENCES `RelationsAndConclusions`.`Municipalities` (`id`)
);


-- =====================================================================================================
-- Education_Outcomes: Saber 11 (both levels), MEN, and the door on the other side
-- =====================================================================================================

CREATE TABLE `Education_Outcomes`.`ExamPeriods` (
    `id`            INT     NOT NULL PRIMARY KEY,        -- ICFES period code: 20102, 20194, 20224 ...
    `year`          YEAR    NOT NULL,
    `calendar`      CHAR(1) NOT NULL,                    -- A (second semester) or B (first semester)
    `scale`         ENUM('pre_2014', 'since_2014_2') NOT NULL,
    `government_id` INT     NULL,                        -- government in office on 1 September of the year
    FOREIGN KEY (`government_id`) REFERENCES `RelationsAndConclusions`.`Governments` (`id`)
);

CREATE TABLE `Education_Outcomes`.`MunicipalScores` (    -- per municipality of the school, period and sex
    `municipality_id`    INT     NOT NULL,
    `exam_period_id`     INT     NOT NULL,
    `sex_id`             CHAR(1) NOT NULL,
    `students`           INT     NOT NULL,
    `mean_global`        FLOAT NULL,                     -- only since 2014-2
    `mean_math`          FLOAT NULL,
    `mean_critical_reading` FLOAT NULL,
    `mean_social`        FLOAT NULL,
    `mean_science`       FLOAT NULL,
    `mean_english`       FLOAT NULL,
    `math_z`             FLOAT NULL,                     -- against the national mean and SD of the period
    `global_z`           FLOAT NULL,
    PRIMARY KEY (`municipality_id`, `exam_period_id`, `sex_id`),
    FOREIGN KEY (`municipality_id`) REFERENCES `RelationsAndConclusions`.`Municipalities` (`id`),
    FOREIGN KEY (`exam_period_id`)  REFERENCES `Education_Outcomes`.`ExamPeriods` (`id`),
    FOREIGN KEY (`sex_id`)          REFERENCES `RelationsAndConclusions`.`Sexes` (`id`)
);

CREATE TABLE `Education_Outcomes`.`Schools` (            -- the establishment (decision 38): MEN directory and Saber 11
    `id`              BIGINT       NOT NULL PRIMARY KEY, -- DANE code of the establishment
    `name`            VARCHAR(255) NULL,                 -- its latest name
    `municipality_id` INT          NULL,
    `sector`          VARCHAR(40)  NULL,                 -- as Saber 11 reports it; by year in SchoolYears
    FOREIGN KEY (`municipality_id`) REFERENCES `RelationsAndConclusions`.`Municipalities` (`id`)
);

CREATE TABLE `Education_Outcomes`.`Students` (           -- one exam taker in one period (DataIcfes microdata)
    `id`              VARCHAR(40) NOT NULL PRIMARY KEY,  -- ICFES estu_consecutivo
    `exam_period_id`  INT         NOT NULL,
    `school_id`       BIGINT      NULL,
    `area`            VARCHAR(40) NULL,                  -- of the site where the exam taker studied
    `site_code`       BIGINT      NULL,                  -- DANE code of that site (2010 on);

CREATE TABLE `Education_Outcomes`.`StudentOrigin` (          -- nationality and documents of each taker (decision 104)
    `student_id`           VARCHAR(40) NOT NULL PRIMARY KEY,     -- ESTU_CONSECUTIVO, as in Students
    `nationality`          VARCHAR(40) NULL,                     -- ESTU_NACIONALIDAD
    `document_type`        VARCHAR(40) NULL,                     -- ESTU_TIPODOCUMENTO: TI, CC, CE, PEP, PPT, PC ...
    `country_of_residence` VARCHAR(40) NULL                      -- ESTU_PAIS_RESIDE
);

CREATE TABLE `Education_Outcomes`.`SchoolSiteSurroundings` (  -- each school site and who arrived around it (decision 107)
    `site_code`               BIGINT      NOT NULL PRIMARY KEY,   -- DANE code of the site (MEN x5ay-984n, 2019)
    `school_id`               BIGINT      NULL,                   -- DANE code of its establishment
    `municipality_id`         INT         NULL,
    `zone`                    ENUM('urban', 'rural') NULL,
    `sector`                  ENUM('official', 'private') NULL,
    `lon`                     DOUBLE      NULL,                   -- rounded to two decimals at the source (about 1.1 km)
    `lat`                     DOUBLE      NULL,
    `enrolment_2019`          INT         NULL,
    `nearest_urban_sector`    VARCHAR(6)  NULL,                   -- census urban sector whose centroid is nearest
    `ring_sectors`            INT         NULL,                   -- urban sectors of the municipality within 1.5 km
    `ring_persons_5_19`       DOUBLE      NULL,                   -- census 2018, people aged 5-19 in those sectors
    `ring_moved_municipality` DOUBLE      NULL,                   -- of them, in another municipality five years before
    `ring_moved_abroad`       DOUBLE      NULL                    -- of them, abroad five years before
); sites are not entities
    `taker_type`      VARCHAR(40) NULL,                  -- ESTU_ESTUDIANTE: a school's student or not (2009 on)
    `residence_municipality_id` INT NULL,                -- where the taker lives (2005 on)
    `inse`            FLOAT       NULL,                  -- ICFES socio-economic index (2014-2 on)
    `school_nse`      VARCHAR(10) NULL,                  -- socio-economic level of the school (2014-2 on)
    `municipality_id` INT         NULL,                  -- where the school is
    `sex_id`          CHAR(1)     NOT NULL,
    `birth_year`      SMALLINT    NULL,
    FOREIGN KEY (`exam_period_id`)  REFERENCES `Education_Outcomes`.`ExamPeriods` (`id`),
    FOREIGN KEY (`municipality_id`) REFERENCES `RelationsAndConclusions`.`Municipalities` (`id`),
    FOREIGN KEY (`sex_id`)          REFERENCES `RelationsAndConclusions`.`Sexes` (`id`),
    FOREIGN KEY (`school_id`)       REFERENCES `Education_Outcomes`.`Schools` (`id`)
);

CREATE TABLE `Education_Outcomes`.`StudentScores` (
    `student_id`         VARCHAR(40) NOT NULL PRIMARY KEY,
    `math`               FLOAT NULL,
    `critical_reading`   FLOAT NULL,
    `social_citizenship` FLOAT NULL,
    `natural_sciences`   FLOAT NULL,
    `english`            FLOAT NULL,
    `global_score`       FLOAT NULL,                     -- ICFES's own, weighted, 0-500; only since 2014-2
    `global_mean`        FLOAT NULL,                     -- simple mean of the five tests, every period; NULL if one is missing
    FOREIGN KEY (`student_id`) REFERENCES `Education_Outcomes`.`Students` (`id`)
);

CREATE TABLE `Education_Outcomes`.`MunicipalScoresMicro` (   -- from the microdata, 2000-2022, every period
    `municipality_id` INT   NOT NULL,
    `exam_period_id`  INT   NOT NULL,
    `students`        INT   NOT NULL,
    `mean_math`       FLOAT NULL,
    `math_z`          FLOAT NULL,                        -- against the national mean and SD of the period
    `mean_global`     FLOAT NULL,                        -- ICFES's global score where it exists, else the simple mean
    `global_z`        FLOAT NULL,
    PRIMARY KEY (`municipality_id`, `exam_period_id`),
    FOREIGN KEY (`municipality_id`) REFERENCES `RelationsAndConclusions`.`Municipalities` (`id`),
    FOREIGN KEY (`exam_period_id`)  REFERENCES `Education_Outcomes`.`ExamPeriods` (`id`)
);

CREATE TABLE `Education_Outcomes`.`EnrolmentAndDropout` (   -- MEN, per municipality and year
    `municipality_id`               INT   NOT NULL,
    `year`                          YEAR  NOT NULL,
    `net_enrolment`                 FLOAT NULL,
    `net_enrolment_upper_secondary` FLOAT NULL,
    `dropout`                       FLOAT NULL,
    `dropout_upper_secondary`       FLOAT NULL,
    `approval`                      FLOAT NULL,
    `repetition`                    FLOAT NULL,
    PRIMARY KEY (`municipality_id`, `year`),
    FOREIGN KEY (`municipality_id`) REFERENCES `RelationsAndConclusions`.`Municipalities` (`id`)
);

CREATE TABLE `Education_Outcomes`.`CertifiedEntities` (    -- ETC: who runs public education (Law 715 of 2001)
    `id`              INT          NOT NULL PRIMARY KEY,      -- MEN's ETC code
    `name`            VARCHAR(120) NOT NULL,
    `kind`            ENUM('municipality', 'department') NOT NULL,   -- a certified municipality, or a department
    `department_id`   INT          NOT NULL,
    `municipality_id` INT          NULL,                      -- for a certified municipality, itself
    FOREIGN KEY (`department_id`)   REFERENCES `RelationsAndConclusions`.`Departments` (`id`),
    FOREIGN KEY (`municipality_id`) REFERENCES `RelationsAndConclusions`.`Municipalities` (`id`)
);

CREATE TABLE `Education_Outcomes`.`EducationAuthority` (   -- which ETC runs each municipality's schools, by year
    `municipality_id` INT      NOT NULL,
    `year`            SMALLINT NOT NULL,
    `entity_id`       INT      NOT NULL,
    PRIMARY KEY (`municipality_id`, `year`),
    FOREIGN KEY (`municipality_id`) REFERENCES `RelationsAndConclusions`.`Municipalities` (`id`),
    FOREIGN KEY (`entity_id`)       REFERENCES `Education_Outcomes`.`CertifiedEntities` (`id`)
);

CREATE TABLE `Education_Outcomes`.`SaberProByMunicipality` (    -- by municipality of the school the student finished
    `municipality_id`       INT         NOT NULL,
    `periodo`               INT         NOT NULL,
    `year`                  YEAR        NOT NULL,
    `sex_id`                CHAR(1)     NOT NULL,
    `students`              INT         NOT NULL,
    `quantitative_reasoning` FLOAT NULL,
    `critical_reading`      FLOAT NULL,
    `citizenship`           FLOAT NULL,
    `english`               FLOAT NULL,
    `written_communication` FLOAT NULL,
    PRIMARY KEY (`municipality_id`, `periodo`, `sex_id`),
    FOREIGN KEY (`municipality_id`) REFERENCES `RelationsAndConclusions`.`Municipalities` (`id`),
    FOREIGN KEY (`sex_id`)          REFERENCES `RelationsAndConclusions`.`Sexes` (`id`)
);

CREATE TABLE `Education_Outcomes`.`HigherEdEnrolment` (   -- MEN, by municipality where the programme is offered
    `municipality_id` INT     NOT NULL,
    `year`            YEAR    NOT NULL,
    `semester`        TINYINT NOT NULL,
    `sector_id`       TINYINT NOT NULL,
    `level_id`        TINYINT NOT NULL,
    `enrolled`        INT     NOT NULL,
    PRIMARY KEY (`municipality_id`, `year`, `semester`, `sector_id`, `level_id`),
    FOREIGN KEY (`municipality_id`) REFERENCES `RelationsAndConclusions`.`Municipalities` (`id`)
);

CREATE TABLE `Education_Outcomes`.`GeneracionE` (
    `municipality_id` INT   NOT NULL,
    `cutoff`          DATE  NOT NULL,
    `beneficiaries`   FLOAT NULL,
    PRIMARY KEY (`municipality_id`, `cutoff`),
    FOREIGN KEY (`municipality_id`) REFERENCES `RelationsAndConclusions`.`Municipalities` (`id`)
);

CREATE TABLE `Education_Outcomes`.`IcetexCredits` (       -- ICETEX publishes the department of origin only
    `department_id` INT          NOT NULL,
    `year`          YEAR         NOT NULL,
    `sex`           CHAR(1)      NOT NULL,                -- the key of Sexes: F, M, I (intersex), U (no information)
    `level`         VARCHAR(80)  NOT NULL,
    `kind`          ENUM('new', 'renewal') NOT NULL,
    `beneficiaries` INT          NOT NULL,
    PRIMARY KEY (`department_id`, `year`, `sex`, `level`, `kind`),
    FOREIGN KEY (`department_id`) REFERENCES `RelationsAndConclusions`.`Departments` (`id`)
);


-- =====================================================================================================
-- Student_Context: what each student reports (ICFES questionnaire); never in an index
-- =====================================================================================================

CREATE TABLE `Student_Context`.`IncomeBrackets` (          -- family monthly income, in legal minimum wages (SMLV)
    `id`         TINYINT     NOT NULL PRIMARY KEY,
    `label`      VARCHAR(60) NOT NULL,
    `lower_smlv` FLOAT       NOT NULL,
    `upper_smlv` FLOAT       NULL                             -- NULL: the open top bracket
);

CREATE TABLE `Student_Context`.`StudentHousehold` (
    `student_id`            VARCHAR(40)  NOT NULL PRIMARY KEY,
    `stratum`               TINYINT      NULL,           -- 1-6, 0 = none
    `persons_in_household`  VARCHAR(40)  NULL,           -- ICFES reports ranges
    `rooms`                 VARCHAR(40)  NULL,
    `floor_type`            VARCHAR(80)  NULL,
    `has_internet`          TINYINT(1)   NULL,
    `has_computer`          TINYINT(1)   NULL,
    `has_car`               TINYINT(1)   NULL,
    `has_washing_machine`   TINYINT(1)   NULL,
    `mother_education`      VARCHAR(100) NULL,
    `father_education`      VARCHAR(100) NULL,
    `ethnic_group`          VARCHAR(80)  NULL,
    `work_hours_per_week`   VARCHAR(40)  NULL,
    `income_bracket_id`     TINYINT      NULL,                 -- 2009-2 to 2016-2
    FOREIGN KEY (`student_id`) REFERENCES `Education_Outcomes`.`Students` (`id`),
    FOREIGN KEY (`income_bracket_id`) REFERENCES `Student_Context`.`IncomeBrackets` (`id`)
);

CREATE TABLE `Student_Context`.`StudentPractices` (       -- reading, books at home, internet use
    `student_id`             VARCHAR(40) NOT NULL PRIMARY KEY,
    `books_at_home`          VARCHAR(40) NULL,
    `reading_for_pleasure`   VARCHAR(40) NULL,
    `internet_hours_per_day` VARCHAR(40) NULL,
    FOREIGN KEY (`student_id`) REFERENCES `Education_Outcomes`.`Students` (`id`)
);

CREATE TABLE `Student_Context`.`MunicipalStudentContext` (  -- what a municipality's exam takers report
    `municipality_id`          INT   NOT NULL,
    `exam_period_id`           INT   NOT NULL,
    `students`                 INT   NOT NULL,
    `share_internet`           FLOAT NULL,
    `share_computer`           FLOAT NULL,
    `share_car`                FLOAT NULL,
    `share_washing_machine`    FLOAT NULL,
    `share_stratum_1_2`        FLOAT NULL,
    `share_mother_higher_ed`   FLOAT NULL,
    `share_mother_primary_or_less` FLOAT NULL,
    PRIMARY KEY (`municipality_id`, `exam_period_id`),
    FOREIGN KEY (`municipality_id`) REFERENCES `RelationsAndConclusions`.`Municipalities` (`id`),
    FOREIGN KEY (`exam_period_id`)  REFERENCES `Education_Outcomes`.`ExamPeriods` (`id`)
);


-- =====================================================================================================
-- Territorial_Context: DNP TerriData (python -m panel.dnp), every indicator DNP publishes per municipality
-- =====================================================================================================

CREATE TABLE `Territorial_Context`.`TerriDataDimensions` (     -- demography, education, public finance, ...
    `id`   SMALLINT     NOT NULL PRIMARY KEY,
    `name` VARCHAR(255) NOT NULL UNIQUE
);

CREATE TABLE `Territorial_Context`.`TerriDataSubcategories` (
    `id`           SMALLINT     NOT NULL PRIMARY KEY,
    `dimension_id` SMALLINT     NOT NULL,
    `name`         VARCHAR(255) NOT NULL,
    UNIQUE KEY (`dimension_id`, `name`),
    FOREIGN KEY (`dimension_id`) REFERENCES `Territorial_Context`.`TerriDataDimensions` (`id`)
);

CREATE TABLE `Territorial_Context`.`TerriDataIndicators` (
    `code`           CHAR(9)      NOT NULL PRIMARY KEY,       -- DNP's nine-digit indicator code
    `subcategory_id` SMALLINT     NOT NULL,
    `name`           VARCHAR(255) NOT NULL,                   -- as DNP publishes it
    `unit`           VARCHAR(255) NULL,
    FOREIGN KEY (`subcategory_id`) REFERENCES `Territorial_Context`.`TerriDataSubcategories` (`id`)
);

CREATE TABLE `Territorial_Context`.`TerriDataSources` (
    `id`   INT          NOT NULL PRIMARY KEY,
    `name` VARCHAR(255) NOT NULL
);

CREATE TABLE `Territorial_Context`.`TerriDataCategories` (    -- the labels text indicators take, once each
    `id`             INT          NOT NULL AUTO_INCREMENT PRIMARY KEY,
    `indicator_code` CHAR(9)      NOT NULL,                  -- 010010007 rurality: Rural, Intermedio, ...
    `label`          VARCHAR(255) NOT NULL,
    UNIQUE KEY (`indicator_code`, `label`),
    FOREIGN KEY (`indicator_code`) REFERENCES `Territorial_Context`.`TerriDataIndicators` (`code`)
);

CREATE TABLE `Territorial_Context`.`MunicipalIndicators` (   -- only rows that passed validation (panel.dnp)
    `municipality_id` INT      NOT NULL,
    `indicator_code`  CHAR(9)  NOT NULL,
    `year`            SMALLINT NOT NULL,
    `month`           TINYINT  NOT NULL,                     -- 0 when the indicator is yearly or has no date
    `value`           DOUBLE   NULL,
    `category_id`     INT      NULL,                         -- for text indicators
    `source_id`       INT      NULL,
    PRIMARY KEY (`municipality_id`, `indicator_code`, `year`, `month`),
    KEY (`indicator_code`, `year`),
    FOREIGN KEY (`municipality_id`) REFERENCES `RelationsAndConclusions`.`Municipalities` (`id`),
    FOREIGN KEY (`indicator_code`)  REFERENCES `Territorial_Context`.`TerriDataIndicators` (`code`),
    FOREIGN KEY (`category_id`)     REFERENCES `Territorial_Context`.`TerriDataCategories` (`id`),
    FOREIGN KEY (`source_id`)       REFERENCES `Territorial_Context`.`TerriDataSources` (`id`)
);

CREATE TABLE `Territorial_Context`.`DepartmentalIndicators` (  -- department totals: DANE's departmental Gini, ...
    `department_id`  INT      NOT NULL,
    `indicator_code` CHAR(9)  NOT NULL,
    `year`           SMALLINT NOT NULL,
    `month`          TINYINT  NOT NULL,
    `value`          DOUBLE   NULL,
    `category_id`    INT      NULL,
    `source_id`      INT      NULL,
    PRIMARY KEY (`department_id`, `indicator_code`, `year`, `month`),
    FOREIGN KEY (`department_id`)  REFERENCES `RelationsAndConclusions`.`Departments` (`id`),
    FOREIGN KEY (`indicator_code`) REFERENCES `Territorial_Context`.`TerriDataIndicators` (`code`),
    FOREIGN KEY (`category_id`)    REFERENCES `Territorial_Context`.`TerriDataCategories` (`id`),
    FOREIGN KEY (`source_id`)      REFERENCES `Territorial_Context`.`TerriDataSources` (`id`)
);


-- CUIPO (python -m panel.fiscal): each municipality's budget execution as reported to CGN and CGR, 2023 on.
-- Year-end closes (period YYYY1201) and the latest quarter. Before 2023: TerriData, dimension Finanzas publicas.

CREATE TABLE `Territorial_Context`.`CuipoAccounts` (          -- the account tree: 1 income, 2 spending
    `code`  VARCHAR(60)  NOT NULL PRIMARY KEY,                -- 1.1.02.06.001.01 = SGP, participation for education
    `name`  VARCHAR(255) NOT NULL,
    `depth` TINYINT      NOT NULL                             -- 1 = total income; each level adds up the next
);

CREATE TABLE `Territorial_Context`.`CuipoFundingSources` (
    `code` VARCHAR(60)  NOT NULL PRIMARY KEY,
    `name` VARCHAR(255) NOT NULL
);

CREATE TABLE `Territorial_Context`.`CuipoSectors` (            -- first two digits of the programmatic code
    `code` CHAR(2)      NOT NULL PRIMARY KEY,                    -- 19 health, 22 education, ...
    `name` VARCHAR(120) NULL                                     -- from DNP's programmatic classification manual
);

CREATE TABLE `Territorial_Context`.`CuipoProducts` (           -- the seven-digit programmatic code of a spending line
    `code`        VARCHAR(10)  NOT NULL PRIMARY KEY,             -- 'NO APLICA' for spending that is not investment
    `name`        VARCHAR(255) NOT NULL,
    `sector_code` CHAR(2)      NULL,
    FOREIGN KEY (`sector_code`) REFERENCES `Territorial_Context`.`CuipoSectors` (`code`)
);

CREATE TABLE `Territorial_Context`.`MunicipalIncome` (       -- pesos collected, cumulative to the period
    `municipality_id` INT          NOT NULL,
    `period`          INT          NOT NULL,                  -- YYYYMMDD of the cut: 20241201 is the 2024 close
    `account`         VARCHAR(60)  NOT NULL,
    `funding_source`  VARCHAR(60)  NOT NULL,
    `collected`       DOUBLE       NULL,
    PRIMARY KEY (`municipality_id`, `period`, `account`, `funding_source`),
    FOREIGN KEY (`municipality_id`) REFERENCES `RelationsAndConclusions`.`Municipalities` (`id`),
    FOREIGN KEY (`account`)         REFERENCES `Territorial_Context`.`CuipoAccounts` (`code`),
    FOREIGN KEY (`funding_source`)  REFERENCES `Territorial_Context`.`CuipoFundingSources` (`code`)
);

CREATE TABLE `Territorial_Context`.`MunicipalSpending` (     -- pesos, cumulative to the period
    `municipality_id` INT          NOT NULL,
    `period`          INT          NOT NULL,
    `account`         VARCHAR(60)  NOT NULL,                  -- the spending tree repeats every level: read one level
    `product`         VARCHAR(10)  NOT NULL,
    `funding_source`  VARCHAR(60)  NOT NULL,
    `commitments`     DOUBLE       NULL,
    `obligations`     DOUBLE       NULL,
    `payments`        DOUBLE       NULL,
    PRIMARY KEY (`municipality_id`, `period`, `account`, `product`, `funding_source`),
    FOREIGN KEY (`account`)         REFERENCES `Territorial_Context`.`CuipoAccounts` (`code`),
    FOREIGN KEY (`municipality_id`) REFERENCES `RelationsAndConclusions`.`Municipalities` (`id`),
    FOREIGN KEY (`product`)         REFERENCES `Territorial_Context`.`CuipoProducts` (`code`),
    FOREIGN KEY (`funding_source`)  REFERENCES `Territorial_Context`.`CuipoFundingSources` (`code`)
);


-- =====================================================================================================
-- Data quality (python -m panel.quality), the validation step of each source. Original values are never overwritten.
-- =====================================================================================================

CREATE TABLE `RelationsAndConclusions`.`SmoothedValues` (   -- empirical Bayes, toward the department
    `source_table`    VARCHAR(80)  NOT NULL,
    `column_name`     VARCHAR(80)  NOT NULL,                -- for PeriodRates, the measure
    `municipality_id` INT          NOT NULL,
    `period`          VARCHAR(40)  NOT NULL,                -- 'government:duque', '20172', ...
    `raw_value`       DOUBLE       NULL,
    `smoothed_value`  DOUBLE       NULL,
    `weight`          DOUBLE       NULL,                    -- share of the municipality's own value kept (0-1)
    `reference`       DOUBLE       NULL,                    -- the department's value it is pulled toward
    PRIMARY KEY (`source_table`, `column_name`, `municipality_id`, `period`),
    FOREIGN KEY (`municipality_id`) REFERENCES `RelationsAndConclusions`.`Municipalities` (`id`)
);

CREATE TABLE `RelationsAndConclusions`.`DataQualityFlags` (   -- each source checked against its own rules
    `id`              INT          NOT NULL AUTO_INCREMENT PRIMARY KEY,
    `source`          VARCHAR(40)  NOT NULL,                -- Sources.code: dane, icfes, men, police, cnmh, indepaz, medicina_legal, dnp, cuipo
    `source_table`    VARCHAR(80)  NOT NULL,
    `column_name`     VARCHAR(80)  NOT NULL,                -- for PeriodRates and ViolenceCases, the measure
    `municipality_id` INT          NOT NULL,
    `period`          VARCHAR(40)  NOT NULL,
    `kind`            ENUM('error', 'missing', 'inconsistent', 'break', 'small_base', 'extreme') NOT NULL,
    -- error: a value the measure does not allow; not used.
    -- missing: no value, for a known reason.
    -- inconsistent: the source contradicts itself.
    -- break: a jump between years larger than the thing measured can make.
    -- small_base: atypical only because few people stand behind it; the smoothed value is used.
    -- extreme: atypical after weighing its base; a real case, kept as it is.
    `value`           DOUBLE       NULL,
    `smoothed_value`  DOUBLE       NULL,
    `median`          DOUBLE       NULL,                    -- of the column in that period (national rate for sparse counts)
    `robust_z`        DOUBLE       NULL,
    `note`            VARCHAR(200) NULL,
    KEY (`source`, `source_table`, `column_name`, `kind`),
    KEY (`municipality_id`),
    FOREIGN KEY (`source`)          REFERENCES `RelationsAndConclusions`.`Sources` (`code`),
    FOREIGN KEY (`municipality_id`) REFERENCES `RelationsAndConclusions`.`Municipalities` (`id`)
);


-- =====================================================================================================
-- State_Action: the State as a network. Entities, the norms that inscribe them, and what the norms say.
--
-- Rules of this schema (owner's decision, see Research_Design.Decisions):
--   every thing is its own table, and everything said of it depends only on its key (third normal form);
--   every relation between two things is its own connection table and holds nothing else (fourth
--   normal form): no list, no second fact, no repeated column;
--   relations that change in time carry their validity (valid_from, valid_to);
--   what a norm says is stored literally (NormExcerpts) and every coding points to the excerpt it rests on.
-- =====================================================================================================

CREATE TABLE `State_Action`.`GovernmentLevels` (            -- national, departmental, municipal, school
    `id`   TINYINT     NOT NULL PRIMARY KEY,
    `code` VARCHAR(20) NOT NULL UNIQUE,
    `name` VARCHAR(60) NOT NULL
);

CREATE TABLE `State_Action`.`EntityKinds` (                 -- ministry, agency, governorship, mayoralty, ETC, school, court ...
    `id`   SMALLINT     NOT NULL PRIMARY KEY,
    `code` VARCHAR(40)  NOT NULL UNIQUE,
    `name` VARCHAR(120) NOT NULL
);

CREATE TABLE `State_Action`.`StateEntities` (               -- every entity that can hold a responsibility
    `id`       INT          NOT NULL AUTO_INCREMENT PRIMARY KEY,
    `name`     VARCHAR(255) NOT NULL,
    `kind_id`  SMALLINT     NOT NULL,
    `level_id` TINYINT      NOT NULL,
    FOREIGN KEY (`kind_id`)  REFERENCES `State_Action`.`EntityKinds` (`id`),
    FOREIGN KEY (`level_id`) REFERENCES `State_Action`.`GovernmentLevels` (`id`)
);

CREATE TABLE `State_Action`.`EntityJurisdictions` (         -- connection: entity - territory, in time
    `entity_id`       INT  NOT NULL,
    `municipality_id` INT  NOT NULL,
    `valid_from`      DATE NOT NULL,
    `valid_to`        DATE NULL,
    PRIMARY KEY (`entity_id`, `municipality_id`, `valid_from`),
    FOREIGN KEY (`entity_id`)       REFERENCES `State_Action`.`StateEntities` (`id`),
    FOREIGN KEY (`municipality_id`) REFERENCES `RelationsAndConclusions`.`Municipalities` (`id`)
);

CREATE TABLE `State_Action`.`EntityFunctions` (             -- education, security, justice, transitional justice, reparation ...
    `id`   SMALLINT     NOT NULL PRIMARY KEY,
    `code` VARCHAR(40)  NOT NULL UNIQUE,
    `name` VARCHAR(120) NOT NULL
);

CREATE TABLE `State_Action`.`EntityFunctionAssignments` (   -- connection: entity - function, in time
    `entity_id`   INT      NOT NULL,
    `function_id` SMALLINT NOT NULL,
    `valid_from`  DATE     NOT NULL,
    `valid_to`    DATE     NULL,
    PRIMARY KEY (`entity_id`, `function_id`, `valid_from`),
    FOREIGN KEY (`entity_id`)   REFERENCES `State_Action`.`StateEntities` (`id`),
    FOREIGN KEY (`function_id`) REFERENCES `State_Action`.`EntityFunctions` (`id`)
);

CREATE TABLE `State_Action`.`EntitySuccessions` (           -- connection: entity - the entity that replaced it
    `predecessor_id` INT  NOT NULL,
    `successor_id`   INT  NOT NULL,
    `on_date`        DATE NOT NULL,
    PRIMARY KEY (`predecessor_id`, `successor_id`),
    FOREIGN KEY (`predecessor_id`) REFERENCES `State_Action`.`StateEntities` (`id`),
    FOREIGN KEY (`successor_id`)   REFERENCES `State_Action`.`StateEntities` (`id`)
);

CREATE TABLE `State_Action`.`NormTypes` (                   -- constitution, law, decree, resolution, CONPES, PND, agreement ...
    `id`   SMALLINT     NOT NULL PRIMARY KEY,
    `code` VARCHAR(40)  NOT NULL UNIQUE,
    `name` VARCHAR(120) NOT NULL
);

CREATE TABLE `State_Action`.`Norms` (
    `id`            INT          NOT NULL AUTO_INCREMENT PRIMARY KEY,
    `type_id`       SMALLINT     NOT NULL,
    `number`        VARCHAR(40)  NULL,
    `issued_on`     DATE         NOT NULL,
    `title`         VARCHAR(500) NOT NULL,
    `source_url`    VARCHAR(500) NULL,                       -- SUIN-Juriscol, Funcion Publica, DNP ...
    `government_id` INT          NULL,
    UNIQUE KEY (`type_id`, `number`, `issued_on`),
    FOREIGN KEY (`type_id`)       REFERENCES `State_Action`.`NormTypes` (`id`),
    FOREIGN KEY (`government_id`) REFERENCES `RelationsAndConclusions`.`Governments` (`id`)
);

CREATE TABLE `State_Action`.`NormIssuers` (                 -- connection: norm - entity that issues it (a joint resolution has several)
    `norm_id`   INT NOT NULL,
    `entity_id` INT NOT NULL,
    PRIMARY KEY (`norm_id`, `entity_id`),
    FOREIGN KEY (`norm_id`)   REFERENCES `State_Action`.`Norms` (`id`),
    FOREIGN KEY (`entity_id`) REFERENCES `State_Action`.`StateEntities` (`id`)
);

CREATE TABLE `State_Action`.`NormProvisions` (              -- article, paragraph, numeral: the unit that is read
    `id`        INT          NOT NULL AUTO_INCREMENT PRIMARY KEY,
    `norm_id`   INT          NOT NULL,
    `parent_id` INT          NULL,                           -- a numeral inside its article
    `label`     VARCHAR(60)  NOT NULL,                       -- 'Art. 20', 'Par. 1', 'Num. 2'
    `text`      MEDIUMTEXT   NOT NULL,
    UNIQUE KEY (`norm_id`, `label`, `parent_id`),
    FOREIGN KEY (`norm_id`)   REFERENCES `State_Action`.`Norms` (`id`),
    FOREIGN KEY (`parent_id`) REFERENCES `State_Action`.`NormProvisions` (`id`)
);

CREATE TABLE `State_Action`.`NormAmendments` (              -- connection: a provision - the provision that amends or repeals it
    `provision_id`  INT NOT NULL,
    `amended_by_id` INT NOT NULL,
    `kind`          ENUM('amends', 'repeals', 'adds', 'regulates') NOT NULL,
    PRIMARY KEY (`provision_id`, `amended_by_id`),
    FOREIGN KEY (`provision_id`)  REFERENCES `State_Action`.`NormProvisions` (`id`),
    FOREIGN KEY (`amended_by_id`) REFERENCES `State_Action`.`NormProvisions` (`id`)
);

CREATE TABLE `State_Action`.`NormExcerpts` (                -- the literal piece of a provision a coding rests on
    `id`           INT        NOT NULL AUTO_INCREMENT PRIMARY KEY,
    `provision_id` INT        NOT NULL,
    `start_char`   INT        NOT NULL,                      -- position in NormProvisions.text
    `end_char`     INT        NOT NULL,
    `text`         TEXT       NOT NULL,                      -- the excerpt as written in the norm
    UNIQUE KEY (`provision_id`, `start_char`, `end_char`),
    FOREIGN KEY (`provision_id`) REFERENCES `State_Action`.`NormProvisions` (`id`)
);

-- What the norms say, coded. Each coded unit is its own thing; each link between them is its own table.

CREATE TABLE `State_Action`.`Coders` (                      -- who coded: the researcher, the assistant, a second reader
    `id`   SMALLINT     NOT NULL PRIMARY KEY,
    `name` VARCHAR(120) NOT NULL,
    `kind` ENUM('human', 'ai') NOT NULL
);

CREATE TABLE `State_Action`.`ObjectiveTypes` (              -- the typology of objectives (the owner's thesis, or another)
    `id`          SMALLINT     NOT NULL PRIMARY KEY,
    `code`        VARCHAR(40)  NOT NULL UNIQUE,
    `name`        VARCHAR(120) NOT NULL,
    `definition`  TEXT         NOT NULL
);

CREATE TABLE `State_Action`.`Objectives` (                  -- a desired future state
    `id`           INT          NOT NULL AUTO_INCREMENT PRIMARY KEY,
    `statement`    TEXT         NOT NULL,
    `type_id`      SMALLINT     NULL,
    `horizon_year` SMALLINT     NULL,
    FOREIGN KEY (`type_id`) REFERENCES `State_Action`.`ObjectiveTypes` (`id`)
);

CREATE TABLE `State_Action`.`Problems` (                    -- a socially relevant problem: a fact and its explanation
    `id`          INT  NOT NULL AUTO_INCREMENT PRIMARY KEY,
    `fact`        TEXT NOT NULL,                             -- the uncomfortable fact (the power goes out)
    `explanation` TEXT NOT NULL                              -- why it happens, as this framing says (a transformer failed)
);

CREATE TABLE `State_Action`.`SocialGroups` (                -- for whom a fact is uncomfortable
    `id`   SMALLINT     NOT NULL PRIMARY KEY,
    `code` VARCHAR(60)  NOT NULL UNIQUE,
    `name` VARCHAR(160) NOT NULL
);

CREATE TABLE `State_Action`.`Responsibilities` (            -- what an entity must do, and where it stops
    `id`        INT  NOT NULL AUTO_INCREMENT PRIMARY KEY,
    `entity_id` INT  NOT NULL,
    `action`    TEXT NOT NULL,
    `scope`     TEXT NULL,                                   -- how far it reaches
    `boundary`  TEXT NULL,                                   -- where another entity's starts
    FOREIGN KEY (`entity_id`) REFERENCES `State_Action`.`StateEntities` (`id`)
);

CREATE TABLE `State_Action`.`ResourceTypes` (               -- money, staff, time, authority, information, infrastructure
    `id`   SMALLINT     NOT NULL PRIMARY KEY,
    `code` VARCHAR(40)  NOT NULL UNIQUE,
    `name` VARCHAR(120) NOT NULL
);

CREATE TABLE `State_Action`.`Resources` (                   -- what is assigned: its kind, how much, from whom, to whom
    `id`             INT          NOT NULL AUTO_INCREMENT PRIMARY KEY,
    `type_id`        SMALLINT     NOT NULL,
    `description`    TEXT         NOT NULL,
    `amount`         DOUBLE       NULL,
    `unit`           VARCHAR(60)  NULL,                      -- pesos of a year, posts, months, ...
    `from_entity_id` INT          NULL,
    `to_entity_id`   INT          NULL,
    FOREIGN KEY (`type_id`)        REFERENCES `State_Action`.`ResourceTypes` (`id`),
    FOREIGN KEY (`from_entity_id`) REFERENCES `State_Action`.`StateEntities` (`id`),
    FOREIGN KEY (`to_entity_id`)   REFERENCES `State_Action`.`StateEntities` (`id`)
);

-- Connections. The coder is part of every key, so two readings of the same excerpt can be compared.

CREATE TABLE `State_Action`.`ExcerptObjectives` (
    `excerpt_id` INT NOT NULL, `objective_id` INT NOT NULL, `coder_id` SMALLINT NOT NULL,
    PRIMARY KEY (`excerpt_id`, `objective_id`, `coder_id`),
    FOREIGN KEY (`excerpt_id`)   REFERENCES `State_Action`.`NormExcerpts` (`id`),
    FOREIGN KEY (`objective_id`) REFERENCES `State_Action`.`Objectives` (`id`),
    FOREIGN KEY (`coder_id`)     REFERENCES `State_Action`.`Coders` (`id`)
);

CREATE TABLE `State_Action`.`ExcerptProblems` (
    `excerpt_id` INT NOT NULL, `problem_id` INT NOT NULL, `coder_id` SMALLINT NOT NULL,
    PRIMARY KEY (`excerpt_id`, `problem_id`, `coder_id`),
    FOREIGN KEY (`excerpt_id`) REFERENCES `State_Action`.`NormExcerpts` (`id`),
    FOREIGN KEY (`problem_id`) REFERENCES `State_Action`.`Problems` (`id`),
    FOREIGN KEY (`coder_id`)   REFERENCES `State_Action`.`Coders` (`id`)
);

CREATE TABLE `State_Action`.`ExcerptResponsibilities` (
    `excerpt_id` INT NOT NULL, `responsibility_id` INT NOT NULL, `coder_id` SMALLINT NOT NULL,
    PRIMARY KEY (`excerpt_id`, `responsibility_id`, `coder_id`),
    FOREIGN KEY (`excerpt_id`)        REFERENCES `State_Action`.`NormExcerpts` (`id`),
    FOREIGN KEY (`responsibility_id`) REFERENCES `State_Action`.`Responsibilities` (`id`),
    FOREIGN KEY (`coder_id`)          REFERENCES `State_Action`.`Coders` (`id`)
);

CREATE TABLE `State_Action`.`ExcerptResources` (
    `excerpt_id` INT NOT NULL, `resource_id` INT NOT NULL, `coder_id` SMALLINT NOT NULL,
    PRIMARY KEY (`excerpt_id`, `resource_id`, `coder_id`),
    FOREIGN KEY (`excerpt_id`)  REFERENCES `State_Action`.`NormExcerpts` (`id`),
    FOREIGN KEY (`resource_id`) REFERENCES `State_Action`.`Resources` (`id`),
    FOREIGN KEY (`coder_id`)    REFERENCES `State_Action`.`Coders` (`id`)
);

CREATE TABLE `State_Action`.`ExcerptEntityEvents` (         -- connection: excerpt - an entity it creates, abolishes, certifies ...
    `excerpt_id` INT NOT NULL, `entity_id` INT NOT NULL,
    `event`      ENUM('creates', 'abolishes', 'merges', 'renames', 'certifies', 'decertifies', 'assigns_function') NOT NULL,
    `coder_id`   SMALLINT NOT NULL,
    PRIMARY KEY (`excerpt_id`, `entity_id`, `event`, `coder_id`),
    FOREIGN KEY (`excerpt_id`) REFERENCES `State_Action`.`NormExcerpts` (`id`),
    FOREIGN KEY (`entity_id`)  REFERENCES `State_Action`.`StateEntities` (`id`),
    FOREIGN KEY (`coder_id`)   REFERENCES `State_Action`.`Coders` (`id`)
);

CREATE TABLE `State_Action`.`ObjectiveProblems` (           -- connection: objective - the problem it answers
    `objective_id` INT NOT NULL, `problem_id` INT NOT NULL, `coder_id` SMALLINT NOT NULL,
    PRIMARY KEY (`objective_id`, `problem_id`, `coder_id`),
    FOREIGN KEY (`objective_id`) REFERENCES `State_Action`.`Objectives` (`id`),
    FOREIGN KEY (`problem_id`)   REFERENCES `State_Action`.`Problems` (`id`),
    FOREIGN KEY (`coder_id`)     REFERENCES `State_Action`.`Coders` (`id`)
);

CREATE TABLE `State_Action`.`ObjectiveResources` (          -- connection: objective - a resource assigned to it
    `objective_id` INT NOT NULL, `resource_id` INT NOT NULL, `coder_id` SMALLINT NOT NULL,
    PRIMARY KEY (`objective_id`, `resource_id`, `coder_id`),
    FOREIGN KEY (`objective_id`) REFERENCES `State_Action`.`Objectives` (`id`),
    FOREIGN KEY (`resource_id`)  REFERENCES `State_Action`.`Resources` (`id`),
    FOREIGN KEY (`coder_id`)     REFERENCES `State_Action`.`Coders` (`id`)
);

CREATE TABLE `State_Action`.`ResponsibilityObjectives` (    -- connection: responsibility - the objective it serves
    `responsibility_id` INT NOT NULL, `objective_id` INT NOT NULL, `coder_id` SMALLINT NOT NULL,
    PRIMARY KEY (`responsibility_id`, `objective_id`, `coder_id`),
    FOREIGN KEY (`responsibility_id`) REFERENCES `State_Action`.`Responsibilities` (`id`),
    FOREIGN KEY (`objective_id`)      REFERENCES `State_Action`.`Objectives` (`id`),
    FOREIGN KEY (`coder_id`)          REFERENCES `State_Action`.`Coders` (`id`)
);

CREATE TABLE `State_Action`.`ProblemGroups` (               -- connection: problem - a group for whom the fact is uncomfortable
    `problem_id` INT NOT NULL, `group_id` SMALLINT NOT NULL, `coder_id` SMALLINT NOT NULL,
    PRIMARY KEY (`problem_id`, `group_id`, `coder_id`),
    FOREIGN KEY (`problem_id`) REFERENCES `State_Action`.`Problems` (`id`),
    FOREIGN KEY (`group_id`)   REFERENCES `State_Action`.`SocialGroups` (`id`),
    FOREIGN KEY (`coder_id`)   REFERENCES `State_Action`.`Coders` (`id`)
);

CREATE TABLE `State_Action`.`ProblemFramers` (              -- connection: problem - the entity whose explanation it is
    `problem_id` INT NOT NULL, `entity_id` INT NOT NULL, `coder_id` SMALLINT NOT NULL,
    PRIMARY KEY (`problem_id`, `entity_id`, `coder_id`),
    FOREIGN KEY (`problem_id`) REFERENCES `State_Action`.`Problems` (`id`),
    FOREIGN KEY (`entity_id`)  REFERENCES `State_Action`.`StateEntities` (`id`),
    FOREIGN KEY (`coder_id`)   REFERENCES `State_Action`.`Coders` (`id`)
);


-- =====================================================================================================
-- Research_Design: the decisions taken, the municipal typology and the cases chosen from it
-- =====================================================================================================

CREATE TABLE `Research_Design`.`DecisionTopics` (           -- objective, frame, data, cleaning, model, method, design
    `id`   SMALLINT     NOT NULL PRIMARY KEY,
    `code` VARCHAR(40)  NOT NULL UNIQUE,
    `name` VARCHAR(120) NOT NULL
);

CREATE TABLE `Research_Design`.`Decisions` (                -- the decision log: what was decided, by whom, why
    `id`            INT      NOT NULL PRIMARY KEY,
    `decided_on`    DATE     NOT NULL,
    `topic_id`      SMALLINT NOT NULL,
    `decision`      TEXT     NOT NULL,
    `reason`        TEXT     NULL,
    `decided_by`    ENUM('researcher', 'assistant', 'both') NOT NULL,   -- who adopted the decision
    `proposed_by`   ENUM('researcher', 'assistant', 'both') NULL,       -- who proposed it; NULL when the origin is not established
    `superseded_by` INT      NULL,
    FOREIGN KEY (`topic_id`)      REFERENCES `Research_Design`.`DecisionTopics` (`id`),
    FOREIGN KEY (`superseded_by`) REFERENCES `Research_Design`.`Decisions` (`id`)
);

CREATE TABLE `Research_Design`.`DecisionObjects` (          -- connection: decision - a table, module or document it governs
    `decision_id` INT          NOT NULL,
    `object_name` VARCHAR(120) NOT NULL,                    -- 'panel.quality', 'Education_Outcomes.StudentScores', 'README'
    PRIMARY KEY (`decision_id`, `object_name`),
    FOREIGN KEY (`decision_id`) REFERENCES `Research_Design`.`Decisions` (`id`)
);

CREATE TABLE `Research_Design`.`TypologyRuns` (             -- one grouping of municipalities: method, base year, variables
    `id`          INT          NOT NULL AUTO_INCREMENT PRIMARY KEY,
    `method`      VARCHAR(60)  NOT NULL,                     -- k-medoids, Ward, latent profiles ...
    `base_year`   SMALLINT     NOT NULL,
    `run_on`      DATE         NOT NULL,
    `decision_id` INT          NULL,
    FOREIGN KEY (`decision_id`) REFERENCES `Research_Design`.`Decisions` (`id`)
);

CREATE TABLE `Research_Design`.`TypologyVariables` (        -- connection: run - a variable it groups by
    `run_id`   INT          NOT NULL,
    `variable` VARCHAR(120) NOT NULL,                        -- 'TerriData 010010007', 'Census2018Municipal.ipm', ...
    PRIMARY KEY (`run_id`, `variable`),
    FOREIGN KEY (`run_id`) REFERENCES `Research_Design`.`TypologyRuns` (`id`)
);

CREATE TABLE `Research_Design`.`TypologyGroups` (           -- the groups a run produced, with the name the researcher gives them
    `id`     INT          NOT NULL AUTO_INCREMENT PRIMARY KEY,
    `run_id` INT          NOT NULL,
    `label`  VARCHAR(120) NOT NULL,
    `profile` TEXT        NULL,
    FOREIGN KEY (`run_id`) REFERENCES `Research_Design`.`TypologyRuns` (`id`)
);

CREATE TABLE `Research_Design`.`TypologyMemberships` (      -- connection: municipality - its group in a run
    `group_id`        INT NOT NULL,
    `municipality_id` INT NOT NULL,
    PRIMARY KEY (`group_id`, `municipality_id`),
    FOREIGN KEY (`group_id`)        REFERENCES `Research_Design`.`TypologyGroups` (`id`),
    FOREIGN KEY (`municipality_id`) REFERENCES `RelationsAndConclusions`.`Municipalities` (`id`)
);

CREATE TABLE `Research_Design`.`CaseRoles` (                -- typical (medoid), deviant, twin (nearest neighbour)
    `id`   TINYINT     NOT NULL PRIMARY KEY,
    `code` VARCHAR(20) NOT NULL UNIQUE,
    `name` VARCHAR(80) NOT NULL
);

CREATE TABLE `Research_Design`.`CaseSelections` (           -- connection: group - a municipality chosen as a case, with its role
    `group_id`        INT     NOT NULL,
    `municipality_id` INT     NOT NULL,
    `role_id`         TINYINT NOT NULL,
    `reason`          TEXT    NULL,
    PRIMARY KEY (`group_id`, `municipality_id`, `role_id`),
    FOREIGN KEY (`group_id`)        REFERENCES `Research_Design`.`TypologyGroups` (`id`),
    FOREIGN KEY (`municipality_id`) REFERENCES `RelationsAndConclusions`.`Municipalities` (`id`),
    FOREIGN KEY (`role_id`)         REFERENCES `Research_Design`.`CaseRoles` (`id`)
);

CREATE TABLE `RelationsAndConclusions`.`MunicipalLineage` (  -- connection: a municipality - the one it was split from
    `daughter_id` INT      NOT NULL,
    `mother_id`   INT      NOT NULL,
    `created_in`  SMALLINT NOT NULL,                         -- first year with its own population
    `evidence`    ENUM('inferred_population', 'divipola') NOT NULL,   -- inferred until DANE's DIVIPOLA confirms it
    PRIMARY KEY (`daughter_id`, `mother_id`),
    FOREIGN KEY (`daughter_id`) REFERENCES `RelationsAndConclusions`.`Municipalities` (`id`),
    FOREIGN KEY (`mother_id`)   REFERENCES `RelationsAndConclusions`.`Municipalities` (`id`)
);


CREATE TABLE `RelationsAndConclusions`.`ConstantTerritories` (   -- municipalities whose borders changed together, joined
    `id`   INT          NOT NULL PRIMARY KEY,
    `name` VARCHAR(255) NOT NULL                              -- the names of its municipalities
);

CREATE TABLE `RelationsAndConclusions`.`ConstantTerritoryMembers` (   -- connection: territory - municipality (each in one)
    `territory_id`    INT NOT NULL,
    `municipality_id` INT NOT NULL,
    PRIMARY KEY (`territory_id`, `municipality_id`),
    UNIQUE KEY (`municipality_id`),
    FOREIGN KEY (`territory_id`)    REFERENCES `RelationsAndConclusions`.`ConstantTerritories` (`id`),
    FOREIGN KEY (`municipality_id`) REFERENCES `RelationsAndConclusions`.`Municipalities` (`id`)
);


-- =====================================================================================================
-- Catalogs of categories the facts store (python -m panel.catalogs fills them from the data)
-- =====================================================================================================

CREATE TABLE `RelationsAndConclusions`.`Measures` (           -- what a measure of PeriodRates counts
    `code`          VARCHAR(60) NOT NULL PRIMARY KEY,         -- cnmh_massacre_victims, police_homicide, ...
    `source_code`   VARCHAR(40) NOT NULL,
    `modality_code` CHAR(2)     NULL,                         -- CNMH modality (MA for every massacre count)
    `indicator_id`  INT         NULL,                         -- Medicina Legal / Police indicator
    `unit`          ENUM('events', 'victims', 'cases') NOT NULL,
    FOREIGN KEY (`source_code`)   REFERENCES `RelationsAndConclusions`.`Sources` (`code`),
    FOREIGN KEY (`modality_code`) REFERENCES `Physical_violence`.`EventModalities` (`code`),
    FOREIGN KEY (`indicator_id`)  REFERENCES `RelationsAndConclusions`.`ViolenceIndicators` (`id`)
);

CREATE TABLE `RelationsAndConclusions`.`Periods` (            -- the windows rates are computed over
    `kind`          ENUM('government', 'phase') NOT NULL,
    `code`          VARCHAR(40) NOT NULL,
    `government_id` INT         NOT NULL,
    `phase_id`      INT         NULL,
    PRIMARY KEY (`kind`, `code`),
    FOREIGN KEY (`government_id`) REFERENCES `RelationsAndConclusions`.`Governments` (`id`),
    FOREIGN KEY (`phase_id`)      REFERENCES `RelationsAndConclusions`.`Government_Phases` (`id`)
);

CREATE TABLE `Structural_Violence`.`HealthProviderClasses` (`name` VARCHAR(120) NOT NULL PRIMARY KEY);
CREATE TABLE `Structural_Violence`.`LegalNatures`          (`name` VARCHAR(60)  NOT NULL PRIMARY KEY);
CREATE TABLE `Education_Outcomes`.`SchoolSectors`          (`code` VARCHAR(40)  NOT NULL PRIMARY KEY);   -- OFICIAL, NO_OFICIAL
CREATE TABLE `Education_Outcomes`.`SchoolAreas`            (`code` VARCHAR(40)  NOT NULL PRIMARY KEY);   -- URBANO, RURAL
CREATE TABLE `Education_Outcomes`.`IcetexLevels`           (`name` VARCHAR(80)  NOT NULL PRIMARY KEY);
CREATE TABLE `Education_Outcomes`.`HigherEdSectors` (        -- SNIES sector codes
    `id`   TINYINT     NOT NULL PRIMARY KEY,
    `name` VARCHAR(80) NULL                                   -- to be filled from the SNIES codebook
);
CREATE TABLE `Education_Outcomes`.`HigherEdLevels` (         -- SNIES level-of-training codes
    `id`   TINYINT     NOT NULL PRIMARY KEY,
    `name` VARCHAR(80) NULL                                   -- to be filled from the SNIES codebook
);
CREATE TABLE `Education_Outcomes`.`SaberProPeriods` (
    `id`   INT      NOT NULL PRIMARY KEY,                     -- ICFES period code
    `year` SMALLINT NOT NULL
);

-- The rest of collection: population by area, Police, sanctions, landmines, restitution, mining, oil, companies
CREATE TABLE `RelationsAndConclusions`.`PopulationByArea` (    -- DANE, the urban and rural denominators
    `municipality_id` INT      NOT NULL,
    `year`            SMALLINT NOT NULL,
    `area`            ENUM('urban', 'rural') NOT NULL,           -- cabecera / centros poblados y rural disperso
    `population`      INT      NOT NULL,
    PRIMARY KEY (`municipality_id`, `year`, `area`),
    FOREIGN KEY (`municipality_id`) REFERENCES `RelationsAndConclusions`.`Municipalities` (`id`)
);

CREATE TABLE `RelationsAndConclusions`.`PoliceCrimes` (`id` INT NOT NULL PRIMARY KEY, `code` VARCHAR(40) NOT NULL UNIQUE);
CREATE TABLE `RelationsAndConclusions`.`Weapons` (`id` INT NOT NULL PRIMARY KEY, `name` VARCHAR(80) NOT NULL UNIQUE);
CREATE TABLE `RelationsAndConclusions`.`PoliceRecords` (       -- SIEDCO: theft, extortion, kidnapping, threats, mines
    `municipality_id` INT  NOT NULL,
    `day`             DATE NOT NULL,
    `crime_id`        INT  NOT NULL,
    `weapon_id`       INT  NOT NULL,
    `cases`           INT  NOT NULL,
    PRIMARY KEY (`municipality_id`, `day`, `crime_id`, `weapon_id`),
    KEY (`crime_id`, `day`),
    FOREIGN KEY (`municipality_id`) REFERENCES `RelationsAndConclusions`.`Municipalities` (`id`),
    FOREIGN KEY (`crime_id`)        REFERENCES `RelationsAndConclusions`.`PoliceCrimes` (`id`),
    FOREIGN KEY (`weapon_id`)       REFERENCES `RelationsAndConclusions`.`Weapons` (`id`)
);

CREATE TABLE `State_Action`.`SanctionTypes` (`id` INT NOT NULL PRIMARY KEY, `name` VARCHAR(200) NOT NULL UNIQUE);
CREATE TABLE `State_Action`.`Sanctions` (                       -- Procuraduria SIRI, sanctions in force
    `id`                     INT          NOT NULL PRIMARY KEY,
    `siri_number`            VARCHAR(40)  NULL,
    `regime`                 VARCHAR(40)  NULL,                   -- DISCIPLINARIO, PROFESIONES LIBERALES
    `role`                   VARCHAR(60)  NULL,                   -- servant, public force, contractor
    `position`               VARCHAR(200) NULL,
    `entity`                 VARCHAR(255) NULL,
    `entity_municipality_id` INT          NULL,
    `facts_municipality_id`  INT          NULL,
    `sanction_type_id`       INT          NOT NULL,
    `duration_days`          INT          NULL,
    `effective`              DATE         NULL,
    `authority`              VARCHAR(255) NULL,
    `ruling`                 VARCHAR(120) NULL,
    `case_number`            VARCHAR(80)  NULL,
    `person_name`            VARCHAR(255) NULL,                   -- only in a public role (decision 42)
    `person_document`        VARCHAR(30)  NULL,
    KEY (`facts_municipality_id`, `effective`),
    KEY (`person_document`),
    FOREIGN KEY (`sanction_type_id`)       REFERENCES `State_Action`.`SanctionTypes` (`id`),
    FOREIGN KEY (`facts_municipality_id`)  REFERENCES `RelationsAndConclusions`.`Municipalities` (`id`),
    FOREIGN KEY (`entity_municipality_id`) REFERENCES `RelationsAndConclusions`.`Municipalities` (`id`)
);

CREATE TABLE `Physical_violence`.`LandmineEvents` (             -- Descontamina, 1990 onwards
    `id`              INT         NOT NULL PRIMARY KEY,
    `municipality_id` INT         NOT NULL,
    `year`            SMALLINT    NOT NULL,
    `month`           TINYINT     NULL,
    `event_type`      VARCHAR(80) NULL,
    `event_class`     VARCHAR(20) NULL,                           -- Accidente, Incidente
    `place_type`      VARCHAR(60) NULL,
    `area`            VARCHAR(20) NULL,
    KEY (`municipality_id`, `year`),
    FOREIGN KEY (`municipality_id`) REFERENCES `RelationsAndConclusions`.`Municipalities` (`id`)
);
CREATE TABLE `Physical_violence`.`LandmineVictims` (            -- Descontamina; no victim is named
    `id`              INT          NOT NULL PRIMARY KEY,
    `municipality_id` INT          NOT NULL,
    `year`            SMALLINT     NOT NULL,
    `month`           TINYINT      NULL,
    `event_type`      VARCHAR(80)  NULL,
    `condition`       VARCHAR(40)  NULL,                          -- civilian, public force
    `outcome`         VARCHAR(20)  NULL,                          -- dead, injured
    `sex`             VARCHAR(20)  NULL,
    `age_range`       VARCHAR(40)  NULL,
    `ethnic_group`    VARCHAR(60)  NULL,
    `area`            VARCHAR(20)  NULL,
    `activity`        VARCHAR(120) NULL,
    KEY (`municipality_id`, `year`),
    FOREIGN KEY (`municipality_id`) REFERENCES `RelationsAndConclusions`.`Municipalities` (`id`)
);
CREATE TABLE `Territorial_Context`.`RestitutionClaims` (       -- URT, stock at the cut-off
    `municipality_id` INT NOT NULL PRIMARY KEY,
    `requests`        INT NULL,
    `plots`           INT NULL,
    `people`          INT NULL,
    FOREIGN KEY (`municipality_id`) REFERENCES `RelationsAndConclusions`.`Municipalities` (`id`)
);

CREATE TABLE `Territorial_Context`.`MiningRoyalties` (         -- ANM, per project and quarter
    `id`              INT          NOT NULL PRIMARY KEY,
    `municipality_id` INT          NOT NULL,
    `year`            SMALLINT     NOT NULL,
    `quarter`         TINYINT      NULL,
    `resource`        VARCHAR(80)  NULL,
    `mineral_group`   VARCHAR(80)  NULL,
    `project`         VARCHAR(255) NULL,
    `payment`         VARCHAR(60)  NULL,                          -- REGALIAS, compensaciones
    `unit`            VARCHAR(40)  NULL,
    `volume`          DOUBLE       NULL,
    `royalties`       DOUBLE       NULL,                          -- pesos
    KEY (`municipality_id`, `year`),
    FOREIGN KEY (`municipality_id`) REFERENCES `RelationsAndConclusions`.`Municipalities` (`id`)
);
CREATE TABLE `Territorial_Context`.`MiningTitleHolders` (      -- ANM RUCOM, partial: titles with an authorised operator
    `id`              INT          NOT NULL PRIMARY KEY,
    `title_code`      VARCHAR(40)  NOT NULL,
    `holder`          VARCHAR(255) NULL,                          -- named: decision 42
    `mineral`         VARCHAR(255) NULL,
    `plant`           VARCHAR(120) NULL,
    `municipality_id` INT          NOT NULL,
    KEY (`title_code`),
    FOREIGN KEY (`municipality_id`) REFERENCES `RelationsAndConclusions`.`Municipalities` (`id`)
);
CREATE TABLE `Territorial_Context`.`MiningTitleAnnotations` (  -- ANM, acts inscribed in the National Mining Registry
    `id`           INT          NOT NULL PRIMARY KEY,
    `title_code`   VARCHAR(40)  NOT NULL,
    `legal_status` VARCHAR(40)  NULL,
    `modality`     VARCHAR(80)  NULL,
    `annotation`   VARCHAR(120) NULL,
    `annotated`    DATE         NULL,
    `executed`     DATE         NULL,
    KEY (`title_code`)
);
CREATE TABLE `Territorial_Context`.`HydrocarbonProduction` (   -- ANH, monthly
    `municipality_id` INT          NOT NULL,
    `year`            SMALLINT     NOT NULL,
    `month`           TINYINT      NOT NULL,
    `product`         ENUM('crude', 'gas') NOT NULL,              -- barrels / thousand cubic feet
    `operator`        VARCHAR(160) NOT NULL,
    `contract`        VARCHAR(120) NOT NULL,
    `contract_type`   VARCHAR(120) NULL,
    `field`           VARCHAR(120) NOT NULL,
    `volume`          DOUBLE       NOT NULL,
    PRIMARY KEY (`municipality_id`, `year`, `month`, `product`, `operator`, `contract`, `field`),
    FOREIGN KEY (`municipality_id`) REFERENCES `RelationsAndConclusions`.`Municipalities` (`id`)
);
CREATE TABLE `Territorial_Context`.`HydrocarbonContracts` (    -- ANH
    `contract`    VARCHAR(120) NOT NULL PRIMARY KEY,
    `kind`        VARCHAR(20)  NULL,
    `signed`      DATE         NULL,
    `status`      VARCHAR(60)  NULL,
    `stage`       VARCHAR(60)  NULL,
    `surface`     VARCHAR(40)  NULL,
    `basin`       VARCHAR(120) NULL,
    `contractors` VARCHAR(500) NULL,                              -- as the ANH writes them, with shares
    `operator`    VARCHAR(160) NULL
);
CREATE TABLE `Territorial_Context`.`AlluvialGold` (            -- MinEnergia / UNODC EVOA, hectares
    `municipality_id` INT      NOT NULL,
    `year`            SMALLINT NOT NULL,
    `with_permits`    DOUBLE   NULL,
    `in_transition`   DOUBLE   NULL,
    `illicit`         DOUBLE   NULL,
    `total`           DOUBLE   NULL,
    PRIMARY KEY (`municipality_id`, `year`),
    FOREIGN KEY (`municipality_id`) REFERENCES `RelationsAndConclusions`.`Municipalities` (`id`)
);

CREATE TABLE `Territorial_Context`.`Companies` (               -- Confecamaras RUES, one registration per row
    `id`                            INT          NOT NULL PRIMARY KEY,
    `chamber_code`                  VARCHAR(10)  NULL,
    `chamber`                       VARCHAR(120) NULL,
    `registration`                  VARCHAR(30)  NULL,
    `nit`                           VARCHAR(12)  NULL,            -- without check digit
    `name`                          VARCHAR(255) NULL,
    `legal_form`                    VARCHAR(120) NULL,
    `ciiu`                          VARCHAR(10)  NULL,
    `ciiu_secondary`                VARCHAR(10)  NULL,
    `registered`                    DATE         NULL,
    `renewed`                       DATE         NULL,
    `cancelled`                     DATE         NULL,
    `last_year_renewed`             SMALLINT     NULL,
    `status`                        VARCHAR(80)  NULL,
    `legal_representative`          VARCHAR(255) NULL,
    `legal_representative_document` VARCHAR(30)  NULL,
    KEY (`nit`),
    KEY (`legal_representative_document`)
);
CREATE TABLE `Territorial_Context`.`CompanyFinancials` (       -- Supersociedades, the 10,000 largest
    `nit`         VARCHAR(12)  NOT NULL,
    `year`        SMALLINT     NOT NULL,
    `name`        VARCHAR(255) NULL,
    `supervisor`  VARCHAR(80)  NULL,
    `department`  VARCHAR(80)  NULL,
    `city`        VARCHAR(80)  NULL,
    `ciiu`        VARCHAR(10)  NULL,
    `macrosector` VARCHAR(80)  NULL,
    `revenue`     DOUBLE       NULL,
    `profit`      DOUBLE       NULL,
    `assets`      DOUBLE       NULL,
    `liabilities` DOUBLE       NULL,
    `equity`      DOUBLE       NULL,
    PRIMARY KEY (`nit`, `year`)
);

-- Municipal boundaries (python -m panel.geography)
CREATE TABLE `RelationsAndConclusions`.`MunicipalAreas` (      -- IGAC limits: area of each municipality
    `municipality_id` INT    NOT NULL PRIMARY KEY,
    `area_ha`         DOUBLE NOT NULL,                            -- computed from the polygon (MAGNA-SIRGAS)
    `area_ha_igac`    DOUBLE NULL,                                -- as IGAC records it
    FOREIGN KEY (`municipality_id`) REFERENCES `RelationsAndConclusions`.`Municipalities` (`id`)
);

CREATE TABLE `RelationsAndConclusions`.`MunicipalNeighbours` ( -- pairs sharing a border (both directions)
    `municipality_id` INT NOT NULL,
    `neighbour_id`    INT NOT NULL,
    PRIMARY KEY (`municipality_id`, `neighbour_id`),
    FOREIGN KEY (`municipality_id`) REFERENCES `RelationsAndConclusions`.`Municipalities` (`id`),
    FOREIGN KEY (`neighbour_id`)    REFERENCES `RelationsAndConclusions`.`Municipalities` (`id`)
);

-- Grade 11 and adult cycle 26 (python -m panel.graduates)
CREATE TABLE `Education_Outcomes`.`UpperSecondaryEnrolment` ( -- MEN: grade 11 and adult cycle 26
    `municipality_id` INT      NOT NULL,
    `year`            SMALLINT NOT NULL,
    `grade`           ENUM('11', '26') NOT NULL,                  -- 26: last cycle of adult education
    `sector`          ENUM('official', 'private') NOT NULL,
    `enrolled`        INT      NULL,
    `approved`        INT      NULL,
    PRIMARY KEY (`municipality_id`, `year`, `grade`, `sector`),
    FOREIGN KEY (`municipality_id`) REFERENCES `RelationsAndConclusions`.`Municipalities` (`id`)
);

-- Analysis layer: peer groups, series, sub-indices (python -m panel.analysis.series)
CREATE TABLE `RelationsAndConclusions`.`PeerGroups` (          -- decision 47: law 617 category x population band
    `municipality_id` INT         NOT NULL,
    `year`            SMALLINT    NOT NULL,
    `category`        VARCHAR(10) NOT NULL,                       -- Especial, 1-6
    `band`            VARCHAR(10) NOT NULL,                       -- <10k ... >500k
    `peer_group`      VARCHAR(40) NOT NULL,                       -- small cells joined to a neighbouring band
    `population`      INT         NOT NULL,
    PRIMARY KEY (`municipality_id`, `year`),
    KEY (`year`, `peer_group`),
    FOREIGN KEY (`municipality_id`) REFERENCES `RelationsAndConclusions`.`Municipalities` (`id`)
);

CREATE TABLE `RelationsAndConclusions`.`SeriesMeasures` (      -- what each series measures
    `code`      VARCHAR(40)  NOT NULL PRIMARY KEY,
    `theme`     ENUM('violence', 'crime', 'state', 'production', 'education') NOT NULL,
    `label`     VARCHAR(200) NOT NULL,
    `kind`      ENUM('rate', 'per_capita', 'per_area', 'share', 'index', 'score') NOT NULL,
    `direction` TINYINT      NOT NULL,                            -- +1 higher is worse, -1 higher is better, 0 neither
    `has_area`  TINYINT(1)   NOT NULL                             -- urban and rural parts available
);

CREATE TABLE `RelationsAndConclusions`.`MunicipalSeries` (     -- one measure, municipality, year and area
    `municipality_id` INT         NOT NULL,
    `year`            SMALLINT    NOT NULL,
    `area`            ENUM('total', 'urban', 'rural') NOT NULL,
    `measure`         VARCHAR(40) NOT NULL,
    `value`           DOUBLE      NULL,                           -- count, pesos, hectares or the index itself
    `rate`            DOUBLE      NULL,                           -- per 100,000, per inhabitant, per 1,000 ha or share
    `smoothed`        DOUBLE      NULL,                           -- empirical Bayes for rates on small populations
    `z`               DOUBLE      NULL,                           -- within year, area and peer group, signed by direction
    `change`          DOUBLE      NULL,                           -- annual rate of change (difference for shares and indices)
    PRIMARY KEY (`municipality_id`, `year`, `area`, `measure`),
    KEY (`measure`, `year`),
    FOREIGN KEY (`municipality_id`) REFERENCES `RelationsAndConclusions`.`Municipalities` (`id`),
    FOREIGN KEY (`measure`)         REFERENCES `RelationsAndConclusions`.`SeriesMeasures` (`code`)
);

CREATE TABLE `RelationsAndConclusions`.`SubIndices` (          -- mean signed z of a theme's measures
    `municipality_id` INT      NOT NULL,
    `year`            SMALLINT NOT NULL,
    `area`            ENUM('total', 'urban', 'rural') NOT NULL,
    `theme`           ENUM('violence', 'crime', 'state', 'production', 'education') NOT NULL,
    `value`           DOUBLE   NOT NULL,
    `measures`        TINYINT  NOT NULL,                          -- how many measures it rests on
    PRIMARY KEY (`municipality_id`, `year`, `area`, `theme`),
    FOREIGN KEY (`municipality_id`) REFERENCES `RelationsAndConclusions`.`Municipalities` (`id`)
);

-- Further analyses (python -m panel.analysis.further)
CREATE TABLE `RelationsAndConclusions`.`SaberSelection` (      -- who sits Saber, per municipality and period
    `municipality_id`        INT    NOT NULL,
    `period`                 INT    NOT NULL,
    `takers`                 INT    NOT NULL,                     -- school takers of the period
    `outside_share`          DOUBLE NULL,                         -- takers not sitting as a school's student
    `per_population_16_17`   DOUBLE NULL,                         -- the year's school takers per person of one age, 16-17
    `per_grade11`            DOUBLE NULL,                         -- the year's school takers per grade-11 pupil
    `mean`                   DOUBLE NULL,                         -- global score, z within the period
    `p10`                    DOUBLE NULL,
    `p50`                    DOUBLE NULL,
    `p90`                    DOUBLE NULL,
    `mean_if_missing_at_p10` DOUBLE NULL,                         -- bound: the missing part of the cohort at p10
    PRIMARY KEY (`municipality_id`, `period`)
);
CREATE TABLE `RelationsAndConclusions`.`SchoolScores` (
    `school_id` BIGINT NOT NULL,
    `period`    INT    NOT NULL,
    `takers`    INT    NOT NULL,
    `mean`      DOUBLE NULL,                                      -- none below 10 takers
    `smoothed`    DOUBLE NULL,                                    -- empirical Bayes toward sector, area and peer group
    `reliability` DOUBLE NULL,                                    -- weight of the school's own mean (0 to 1)
    PRIMARY KEY (`school_id`, `period`)
);
CREATE TABLE `RelationsAndConclusions`.`SmallSchools` (        -- schools below 10 takers, a population of their own
    `school_id`       BIGINT      NOT NULL,
    `period`          INT         NOT NULL,
    `municipality_id` INT         NULL,
    `takers`          INT         NOT NULL,
    `kind`            ENUM('official_rural', 'official_urban', 'adult_or_weekend', 'private_other') NOT NULL,
    `sector`          VARCHAR(40) NULL,
    `area`            VARCHAR(40) NULL,                           -- the area most of its takers study in
    `mean`            DOUBLE      NULL,                           -- raw, for the population as a whole only
    PRIMARY KEY (`school_id`, `period`),
    KEY (`municipality_id`, `period`)
);
CREATE TABLE `RelationsAndConclusions`.`SaberCalendars` (      -- calendar A and B takers per year (decision 97)
    `year`           SMALLINT    NOT NULL,
    `calendar`       CHAR(1)     NOT NULL,                        -- A, B
    `sector`         VARCHAR(12) NOT NULL,                        -- all, OFICIAL, NO_OFICIAL
    `takers`         INT         NOT NULL,                        -- school takers
    `schools`        INT         NOT NULL,
    `schools_both`   INT         NOT NULL,                        -- schools with takers in both calendars that year
    `municipalities` INT         NOT NULL,
    `private_share`  DOUBLE      NULL,                            -- takers in private schools, of those with a known sector
    `raw_mean`       DOUBLE      NULL,                            -- global score on its own scale
    `mean_z`         DOUBLE      NULL,                            -- z against the calendar A reference period
    `p10`            DOUBLE      NULL,
    `p50`            DOUBLE      NULL,
    `p90`            DOUBLE      NULL,
    `gap_adjusted`   DOUBLE      NULL,                            -- B minus A after school sector and household (B, all)
    PRIMARY KEY (`year`, `calendar`, `sector`)
);
CREATE TABLE `RelationsAndConclusions`.`CohortExposure` (      -- violence lived from age 6 to 16, by residence
    `municipality_id` INT         NOT NULL,
    `birth_year`      SMALLINT    NOT NULL,
    `measure`         VARCHAR(40) NOT NULL,
    `exposure_rate`   DOUBLE      NULL,
    `exposure_z`      DOUBLE      NULL,
    `years_covered`   TINYINT     NOT NULL,
    `takers`          INT         NOT NULL,
    `mean_z`          DOUBLE      NULL,                           -- the cohort's Saber global z
    PRIMARY KEY (`municipality_id`, `birth_year`, `measure`)
);
CREATE TABLE `RelationsAndConclusions`.`EventTwins` (
    `event`           VARCHAR(40) NOT NULL,
    `municipality_id` INT         NOT NULL,
    `event_year`      SMALLINT    NOT NULL,
    `twin_id`         INT         NOT NULL,
    `distance`        DOUBLE      NULL,
    PRIMARY KEY (`event`, `municipality_id`, `event_year`, `twin_id`)
);
CREATE TABLE `RelationsAndConclusions`.`EventStudy` (          -- treated minus twins, relative to the year before
    `event`    VARCHAR(40) NOT NULL,
    `outcome`  VARCHAR(40) NOT NULL,
    `rel_year` TINYINT     NOT NULL,
    `mean`     DOUBLE      NULL,
    `se`       DOUBLE      NULL,
    `n`        INT         NOT NULL,
    PRIMARY KEY (`event`, `outcome`, `rel_year`)
);
CREATE TABLE `RelationsAndConclusions`.`CropBelts` (           -- cane municipalities against their twins, by year
    `crop`    VARCHAR(20) NOT NULL,                               -- sugar_cane, panela_cane
    `outcome` VARCHAR(40) NOT NULL,
    `year`    SMALLINT    NOT NULL,
    `treated` DOUBLE      NULL,                                   -- mean rate of the belt
    `twins`   DOUBLE      NULL,                                   -- mean rate of their twins
    `diff`    DOUBLE      NULL,
    `se`      DOUBLE      NULL,
    `n`       INT         NOT NULL,
    PRIMARY KEY (`crop`, `outcome`, `year`)
);
CREATE TABLE `RelationsAndConclusions`.`ArmedGroupPresence` (  -- CNMH events by family of presumed perpetrator
    `municipality_id` INT         NOT NULL,
    `year`            SMALLINT    NOT NULL,
    `family`          VARCHAR(30) NOT NULL,                       -- farc, farc_dissidents, eln, guerrilla_other, paramilitary,
                                                                  -- post_demobilisation, state_agent, unidentified, other
    `events`          INT         NOT NULL,
    `victims`         DOUBLE      NULL,
    PRIMARY KEY (`municipality_id`, `year`, `family`)
);
CREATE TABLE `RelationsAndConclusions`.`PanelAssociations` (   -- within-municipality associations, two-way fixed effects
    `analysis`       VARCHAR(30) NOT NULL,                        -- armed_presence, crops
    `outcome`        VARCHAR(40) NOT NULL,
    `regressor`      VARCHAR(40) NOT NULL,
    `coef`           DOUBLE      NULL,
    `se`             DOUBLE      NULL,                            -- clustered by municipality
    `n`              INT         NOT NULL,
    `municipalities` INT         NOT NULL,
    `outcome_mean`   DOUBLE      NULL,
    PRIMARY KEY (`analysis`, `outcome`, `regressor`)
);
CREATE TABLE `RelationsAndConclusions`.`SubTopicIndices` (     -- mean z of a sub-topic's measures (decision 100)
    `municipality_id` INT         NOT NULL,
    `year`            SMALLINT    NOT NULL,
    `subtopic`        VARCHAR(30) NOT NULL,                       -- organized_crime, intimidation, common_crime, conflict, sugar_cane,
                                                                  -- oil_palm, coca, mining_oil, state_performance, saber, school_permanence
    `value`           DOUBLE      NOT NULL,                       -- higher: more of what the name says
    `measures`        TINYINT     NOT NULL,
    PRIMARY KEY (`municipality_id`, `year`, `subtopic`)
);
CREATE TABLE `RelationsAndConclusions`.`ExpectationChecks` (   -- research/expectations.csv against the data (decision 100)
    `expectation_id` VARCHAR(10) NOT NULL,
    `scope`          VARCHAR(20) NOT NULL,                        -- all, or category 1 ... category Especial
    `method`         VARCHAR(20) NOT NULL,                        -- panel (two-way fixed effects), cross_section (Spearman)
    `estimate`       DOUBLE      NULL,
    `se`             DOUBLE      NULL,
    `rho`            DOUBLE      NULL,                            -- Spearman correlation
    `n`              INT         NOT NULL,
    `verdict`        VARCHAR(20) NOT NULL,                        -- as expected, not expected, no signal, no data
    PRIMARY KEY (`expectation_id`, `scope`)
);
CREATE TABLE `RelationsAndConclusions`.`SpatialAutocorrelation` (
    `theme`          VARCHAR(20) NOT NULL,
    `year`           SMALLINT    NOT NULL,
    `moran_i`        DOUBLE      NULL,
    `p_value`        DOUBLE      NULL,
    `municipalities` INT         NOT NULL,
    PRIMARY KEY (`theme`, `year`)
);
CREATE TABLE `RelationsAndConclusions`.`LocalClusters` (
    `municipality_id` INT         NOT NULL,
    `year`            SMALLINT    NOT NULL,
    `theme`           VARCHAR(20) NOT NULL,
    `cluster`         ENUM('high-high', 'low-low', 'high-low', 'low-high', 'not significant') NOT NULL,
    PRIMARY KEY (`municipality_id`, `year`, `theme`)
);
CREATE TABLE `RelationsAndConclusions`.`ContractorReach` (     -- school-service contractors (named: decision 42)
    `doc`            VARCHAR(30)  NOT NULL,
    `service`        VARCHAR(30)  NOT NULL,
    `name`           VARCHAR(255) NULL,
    `municipalities` INT          NOT NULL,
    `contracts`      INT          NOT NULL,
    `value`          DOUBLE       NULL,
    `first_year`     SMALLINT     NULL,
    `last_year`      SMALLINT     NULL,
    PRIMARY KEY (`doc`, `service`)
);
CREATE TABLE `RelationsAndConclusions`.`ContractConcentration` (
    `municipality_id` INT         NOT NULL,
    `year`            SMALLINT    NOT NULL,
    `service`         VARCHAR(30) NOT NULL,
    `contractors`     INT         NOT NULL,
    `hhi`             DOUBLE      NULL,
    `top_share`       DOUBLE      NULL,
    PRIMARY KEY (`municipality_id`, `year`, `service`)
);
CREATE TABLE `RelationsAndConclusions`.`ContractorLinks` (
    `doc`    VARCHAR(30)  NOT NULL,
    `link`   VARCHAR(40)  NOT NULL,                               -- sanctioned, registered_company, legal_representative_of
    `detail` VARCHAR(255) NULL,
    KEY (`doc`)
);
CREATE TABLE `RelationsAndConclusions`.`OversightLinks` (     -- the contract each interventoria watches (decision 51)
    `oversight_contract` VARCHAR(40) NOT NULL,                 -- SECOP II id_contrato of the interventoria
    `watched_contract`   VARCHAR(40) NOT NULL,                 -- SECOP II id_contrato of the work or consultancy it watches
    `entity_nit`         VARCHAR(30) NOT NULL,
    `method`             ENUM('reference','text') NOT NULL,    -- the cited contract number, or the most alike object
    `score`              DOUBLE      NOT NULL,                 -- 1 for a reference; TF-IDF cosine for text
    PRIMARY KEY (`oversight_contract`),
    KEY (`watched_contract`)
);
CREATE TABLE `RelationsAndConclusions`.`ReciprocalOversight` ( -- parties that oversee each other's contracts
    `party_a`  INT NOT NULL,
    `party_b`  INT NOT NULL,
    `a_over_b` INT NOT NULL,                                   -- oversight contracts of a over contracts of b
    `b_over_a` INT NOT NULL,
    `via`      ENUM('direct','group') NOT NULL,                -- group: through a consortium or temporary union one belongs to
    PRIMARY KEY (`party_a`, `party_b`),
    FOREIGN KEY (`party_a`) REFERENCES `Territorial_Context`.`Parties` (`id`),
    FOREIGN KEY (`party_b`) REFERENCES `Territorial_Context`.`Parties` (`id`)
);
CREATE TABLE `RelationsAndConclusions`.`SeriesBreaks` (
    `measure`     VARCHAR(40) NOT NULL,
    `area`        VARCHAR(10) NOT NULL,
    `break_year`  SMALLINT    NOT NULL,
    `mean_before` DOUBLE      NULL,
    `mean_after`  DOUBLE      NULL,
    `government`  VARCHAR(20) NULL,
    PRIMARY KEY (`measure`, `area`, `break_year`)
);
CREATE TABLE `RelationsAndConclusions`.`SaberGaps` (
    `period`      INT         NOT NULL,
    `dimension`   VARCHAR(20) NOT NULL,                           -- area, sector, peer_group
    `group_value` VARCHAR(60) NOT NULL,
    `mean_z`      DOUBLE      NULL,
    `n`           INT         NOT NULL,
    PRIMARY KEY (`period`, `dimension`, `group_value`)
);
CREATE TABLE `RelationsAndConclusions`.`VarianceShares` (
    `period`                 INT         NOT NULL,
    `model`                  VARCHAR(20) NOT NULL,                -- raw, after_household
    `between_municipalities` DOUBLE      NULL,
    `between_schools`        DOUBLE      NULL,
    `within_schools`         DOUBLE      NULL,
    `students`               INT         NOT NULL,
    PRIMARY KEY (`period`, `model`)
);

-- Public contracting, first round (python -m panel.secop)
CREATE TABLE `Territorial_Context`.`ContractModalities` (    -- the modality as SECOP writes it, and its kind
    `id`      INT          NOT NULL PRIMARY KEY,
    `literal` VARCHAR(160) NOT NULL UNIQUE,
    `kind`    ENUM('direct_award', 'special_regime', 'minimum_amount', 'abbreviated_selection', 'public_tender',
                   'merit_contest', 'other') NOT NULL
);

CREATE TABLE `Territorial_Context`.`ContractingEntities` (   -- public entities that contract, by NIT
    `nit`             VARCHAR(30)  NOT NULL PRIMARY KEY,
    `name`            VARCHAR(255) NULL,
    `level`           VARCHAR(40)  NULL,                      -- TERRITORIAL, NACIONAL
    `municipality_id` INT          NULL,                      -- where it sits; none for national entities
    FOREIGN KEY (`municipality_id`) REFERENCES `RelationsAndConclusions`.`Municipalities` (`id`)
);

CREATE TABLE `Territorial_Context`.`ContractingSummary` (    -- SECOP Integrado, contracts by entity and year
    `entity_nit`    VARCHAR(30)  NOT NULL,
    `year`          SMALLINT     NOT NULL,                    -- of signing
    `system`        ENUM('SECOPI', 'SECOPII') NOT NULL,
    `modality_id`   INT          NOT NULL,
    `contract_type` VARCHAR(80)  NOT NULL,
    `contracts`     INT          NOT NULL,
    `value`         DOUBLE       NULL,                        -- pesos
    PRIMARY KEY (`entity_nit`, `year`, `system`, `modality_id`, `contract_type`),
    KEY (`year`),
    FOREIGN KEY (`entity_nit`)  REFERENCES `Territorial_Context`.`ContractingEntities` (`nit`),
    FOREIGN KEY (`modality_id`) REFERENCES `Territorial_Context`.`ContractModalities` (`id`)
);

CREATE TABLE `Territorial_Context`.`SchoolServiceContracts` ( -- each contract for a service that reaches schools
    `id`                       INT           NOT NULL PRIMARY KEY,
    `entity_nit`               VARCHAR(30)   NOT NULL,
    `system`                   ENUM('SECOPI', 'SECOPII') NOT NULL,
    `contract_number`          VARCHAR(120)  NULL,
    `process_number`           VARCHAR(120)  NULL,
    `modality_id`              INT           NOT NULL,
    `signed`                   DATE          NULL,
    `value`                    DOUBLE        NULL,
    `service`                  ENUM('school_feeding', 'school_transport', 'school_buildings', 'other_education') NOT NULL,
    `contractor_document_type` VARCHAR(60)   NULL,
    `contractor_document`      VARCHAR(30)   NULL,            -- NIT or cedula, as SECOP publishes it (decision 42)
    `contractor_name`          VARCHAR(255)  NULL,
    `object`                   VARCHAR(1000) NULL,
    `url`                      VARCHAR(500)  NULL,
    KEY (`entity_nit`, `signed`),
    KEY (`contractor_document`),
    KEY (`service`),
    FOREIGN KEY (`entity_nit`)  REFERENCES `Territorial_Context`.`ContractingEntities` (`nit`),
    FOREIGN KEY (`modality_id`) REFERENCES `Territorial_Context`.`ContractModalities` (`id`)
);

-- Name archaeology: who contracted, NIT and dependency (python -m panel.names entities)
CREATE TABLE `Territorial_Context`.`ContractingUnits` (      -- a NIT and one of its dependencies: the unit that contracted
    `id`              INT          NOT NULL PRIMARY KEY,
    `entity_nit`      VARCHAR(30)  NOT NULL,
    `unit_key`        VARCHAR(255) NOT NULL,                  -- '' the central unit; '@PLACE ...' a head naming another municipality
    `name`            VARCHAR(255) NOT NULL,                  -- the dependency as most often published; the NIT's name for the central unit
    `head`            ENUM('', 'municipality', 'department') NOT NULL,   -- the territorial head cut from its names
    `municipality_id` INT          NULL,                      -- where its most recent rows were filed
    `meaning`         VARCHAR(255) NULL,                      -- what an acronym or short name stands for (name_decisions.csv)
    UNIQUE (`entity_nit`, `unit_key`),
    FOREIGN KEY (`entity_nit`)      REFERENCES `Territorial_Context`.`ContractingEntities` (`nit`),
    FOREIGN KEY (`municipality_id`) REFERENCES `RelationsAndConclusions`.`Municipalities` (`id`)
);

CREATE TABLE `Territorial_Context`.`ContractingUnitNames` (  -- every published entity name and the unit it belongs to
    `id`            INT          NOT NULL PRIMARY KEY,
    `published_nit` VARCHAR(30)  NULL,                        -- normalised; none when SECOP filed it under no NIT
    `name`          VARCHAR(500) NOT NULL,                    -- as published
    `level`         VARCHAR(40)  NULL,                        -- as published (SECOP mislabels it: not used to decide)
    `department`    VARCHAR(100) NULL,                        -- as published
    `municipality`  VARCHAR(100) NULL,                        -- as published
    `contracts`     INT          NOT NULL,                    -- filed under this name in the SECOP summary, 2004-2026
    `first_year`    SMALLINT     NOT NULL,
    `last_year`     SMALLINT     NOT NULL,
    `unit_id`       INT          NULL,                        -- none: not settled yet (research/name_review)
    `method`        ENUM('rule', 'typo', 'decision', 'name_and_place') NOT NULL,   -- typo: merged by names.typo()
    `decision_id`   VARCHAR(20)  NULL,                        -- research/name_decisions.csv
    KEY (`unit_id`),
    KEY (`published_nit`),
    FOREIGN KEY (`unit_id`) REFERENCES `Territorial_Context`.`ContractingUnits` (`id`)
);
CREATE TABLE `Territorial_Context`.`Parties` (               -- one identity per document: a natural or legal person or a group
    `id`            INT          NOT NULL PRIMARY KEY,
    `document`      VARCHAR(20)  NULL UNIQUE,                  -- digits; a NIT without its check digit (NULL: a group with no NIT)
    `secop_code`    VARCHAR(20)  NULL UNIQUE,                  -- a group's SECOP II code (Grupos de Proveedores), which ties it to its members
    `document_type` VARCHAR(40)  NULL,                         -- the type most used with it in SECOP
    `kind`          ENUM('natural','legal','group','unknown') NOT NULL,
    `name`          VARCHAR(255) NULL                          -- its most used name (named in its public role: decision 42, 61)
);
CREATE TABLE `Territorial_Context`.`PartyNames` (            -- every name a document was published under
    `id`         INT          NOT NULL PRIMARY KEY,
    `party_id`   INT          NOT NULL,
    `name`       VARCHAR(255) NOT NULL,
    `uses`       INT          NOT NULL,                        -- contracts or roles that carry this name
    `first_year` SMALLINT     NOT NULL,
    `last_year`  SMALLINT     NOT NULL,
    KEY (`party_id`),
    FOREIGN KEY (`party_id`) REFERENCES `Territorial_Context`.`Parties` (`id`)
);
CREATE TABLE `Territorial_Context`.`PartyRoles` (            -- what a party did for a contracting entity in a year
    `party_id`   INT         NOT NULL,
    `role`       ENUM('contractor','spending_officer','supervisor','payment_officer') NOT NULL,
    `entity_nit` VARCHAR(30) NOT NULL,                         -- the contracting entity as SECOP II publishes it ('' if none)
    `year`       SMALLINT    NOT NULL,                         -- year signed
    `name_matches` TINYINT(1) NOT NULL DEFAULT 1,              -- 0: published under a name unlike the party's (a mistyped document); left out of analyses
    `contracts`  INT         NOT NULL,
    `value`      DOUBLE      NULL,                             -- contractors only; above 10 trillion pesos not counted
    PRIMARY KEY (`party_id`, `role`, `entity_nit`, `year`, `name_matches`),
    KEY (`entity_nit`, `year`),
    FOREIGN KEY (`party_id`) REFERENCES `Territorial_Context`.`Parties` (`id`)
);
CREATE TABLE `Territorial_Context`.`GroupMembers` (          -- who makes up a consortium or temporary union (ceth-n4bn)
    `group_id`  INT        NOT NULL,
    `member_id` INT        NOT NULL,
    `share`     DOUBLE     NULL,                               -- participation, percent
    `is_leader` TINYINT(1) NOT NULL DEFAULT 0,
    PRIMARY KEY (`group_id`, `member_id`),
    KEY (`member_id`),
    FOREIGN KEY (`group_id`) REFERENCES `Territorial_Context`.`Parties` (`id`),
    FOREIGN KEY (`member_id`) REFERENCES `Territorial_Context`.`Parties` (`id`)
);
CREATE TABLE `Territorial_Context`.`LegalRepresentations` (  -- who signs for a contracting company or group
    `representative_id` INT      NOT NULL,
    `represented_id`    INT      NOT NULL,
    `contracts`         INT      NOT NULL,
    `first_year`        SMALLINT NOT NULL,
    `last_year`         SMALLINT NOT NULL,
    PRIMARY KEY (`representative_id`, `represented_id`),
    KEY (`represented_id`),
    FOREIGN KEY (`representative_id`) REFERENCES `Territorial_Context`.`Parties` (`id`),
    FOREIGN KEY (`represented_id`) REFERENCES `Territorial_Context`.`Parties` (`id`)
);
CREATE TABLE `Territorial_Context`.`PublicOffices` (         -- politically exposed persons (Funcion Publica, 3qxn-uc22)
    `id`              INT          NOT NULL PRIMARY KEY,
    `document`        VARCHAR(20)  NOT NULL,
    `party_id`        INT          NULL,                       -- the same person in SECOP, if they appear there
    `name`            VARCHAR(255) NULL,                       -- named in their public role (decisions 42, 61)
    `office`          VARCHAR(160) NULL,
    `entity_name`     VARCHAR(255) NULL,
    `municipality_id` INT          NULL,                       -- where a mayor signs as spending officer, or the one municipality the entity names
    `starts`          DATE         NULL,
    `ends`            DATE         NULL,
    KEY (`document`),
    KEY (`municipality_id`),
    FOREIGN KEY (`party_id`) REFERENCES `Territorial_Context`.`Parties` (`id`)
);
CREATE TABLE `Territorial_Context`.`CampaignDonations` (     -- campaign income, territorial elections 2019 (CNE Cuentas Claras, jgra-rz2t)
    `id`                 INT          NOT NULL PRIMARY KEY,
    `election_year`      SMALLINT     NOT NULL,
    `office`             VARCHAR(80)  NULL,                    -- Alcaldia, Concejo, Gobernacion, Asamblea, JAL
    `department`         VARCHAR(100) NULL,
    `municipality`       VARCHAR(100) NULL,
    `municipality_id`    INT          NULL,
    `candidate_document` VARCHAR(20)  NULL,
    `candidate_party_id` INT          NULL,
    `candidate_name`     VARCHAR(255) NULL,
    `party_name`         VARCHAR(255) NULL,
    `donor_document`     VARCHAR(20)  NULL,
    `donor_party_id`     INT          NULL,                    -- the donor as a SECOP party, if it contracts with the State
    `donor_name`         VARCHAR(255) NULL,
    `donor_kind`         VARCHAR(80)  NULL,
    `concept`            VARCHAR(255) NULL,
    `value`              DOUBLE       NULL,
    `received`           DATE         NULL,
    KEY (`municipality_id`),
    KEY (`donor_party_id`),
    KEY (`candidate_document`),
    FOREIGN KEY (`donor_party_id`) REFERENCES `Territorial_Context`.`Parties` (`id`),
    FOREIGN KEY (`candidate_party_id`) REFERENCES `Territorial_Context`.`Parties` (`id`)
);
-- Territorial_Context.SecopContracts is not a table: the typed SECOP II contracts (jbjy-vk9h) are Parquet files on
-- the Drive, <data root>/secop_typed/SecopContracts/, listed in RelationsAndConclusions.DataFiles and read with
-- panel.secop_tables.typed_contracts() (owner's rule, 2026-11-30: full records stay as files, the database points to them).
CREATE TABLE `Territorial_Context`.`SecopProcesses` (        -- SECOP II processes (p6dx-8zbt): competition and award
    `id`             VARCHAR(40)  NOT NULL PRIMARY KEY,        -- id_del_proceso
    `reference`      VARCHAR(120) NULL,
    `entity_nit`     VARCHAR(30)  NULL,
    `entity_name`    VARCHAR(255) NULL,
    `modality`       VARCHAR(80)  NULL,
    `contract_type`  VARCHAR(60)  NULL,
    `phase`          VARCHAR(60)  NULL,
    `status`         VARCHAR(60)  NULL,
    `published`      DATE         NULL,
    `awarded_on`     DATE         NULL,
    `base_price`     DOUBLE       NULL,
    `awarded_value`  DOUBLE       NULL,
    `invited`        INT          NULL,                        -- suppliers invited
    `interested`     INT          NULL,                        -- suppliers that expressed interest
    `responses`      INT          NULL,                        -- responses to the procedure
    `unique_bidders` INT          NULL,                        -- unique suppliers that bid
    `awarded`        TINYINT(1)   NOT NULL DEFAULT 0,
    `awardee_id`     INT          NULL,
    `unspsc`         VARCHAR(20)  NULL,
    `name`           VARCHAR(500) NULL,
    `url`            VARCHAR(255) NULL,
    KEY (`entity_nit`, `published`),
    KEY (`awardee_id`),
    FOREIGN KEY (`awardee_id`) REFERENCES `Territorial_Context`.`Parties` (`id`)
);
CREATE TABLE `Territorial_Context`.`SecopBidders` (          -- who bid in each SECOP II process (hgi6-6wh3)
    `process_id` VARCHAR(40) NOT NULL,
    `party_id`   INT         NOT NULL,
    PRIMARY KEY (`process_id`, `party_id`),
    KEY (`party_id`),
    FOREIGN KEY (`party_id`) REFERENCES `Territorial_Context`.`Parties` (`id`)
);
CREATE TABLE `Territorial_Context`.`SecopContractEvents` (   -- additions (cb9c-h8sn) and suspensions (u99c-7mfm)
    `id`          INT          NOT NULL PRIMARY KEY,
    `contract_id` VARCHAR(40)  NOT NULL,
    `event`       ENUM('addition','suspension') NOT NULL,
    `kind`        VARCHAR(80)  NULL,
    `on_date`     DATE         NULL,
    `detail`      VARCHAR(500) NULL,
    KEY (`contract_id`)
);
CREATE TABLE `Territorial_Context`.`SecopFines` (            -- fines and sanctions on contractors (4n4q-k399, it5q-hg94)
    `id`           INT          NOT NULL PRIMARY KEY,
    `system`       ENUM('SECOPI','SECOPII') NOT NULL,
    `entity_nit`   VARCHAR(30)  NULL,
    `party_id`     INT          NULL,
    `contract_ref` VARCHAR(120) NULL,
    `resolution`   VARCHAR(120) NULL,
    `value`        DOUBLE       NULL,
    `on_date`      DATE         NULL,
    `kind`         VARCHAR(80)  NULL,
    KEY (`party_id`),
    FOREIGN KEY (`party_id`) REFERENCES `Territorial_Context`.`Parties` (`id`)
);

-- What each municipality grows: every EVA crop, and coca (python -m panel.crops)
CREATE TABLE `Territorial_Context`.`Crops` (                 -- crops of the agricultural survey (EVA)
    `id`         INT          NOT NULL PRIMARY KEY,
    `name`       VARCHAR(120) NOT NULL UNIQUE,                -- without accents, in capitals: PALMA DE ACEITE
    `crop_group` VARCHAR(120) NULL,
    `cycle`      VARCHAR(20)  NULL                            -- PERMANENTE, TRANSITORIO, ANUAL
);

CREATE TABLE `Territorial_Context`.`CropAreas` (             -- EVA, per municipality, period and crop
    `municipality_id` INT      NOT NULL,
    `year`            SMALLINT NOT NULL,
    `semester`        ENUM('A', 'B', 'Y') NOT NULL,           -- Y: crops reported for the whole year
    `crop_id`         INT      NOT NULL,
    `series`          ENUM('eva_2007_2018', 'eva_2019_2025') NOT NULL,
    `planted`         DOUBLE   NULL,                          -- hectares
    `harvested`       DOUBLE   NULL,                          -- hectares
    `production`      DOUBLE   NULL,                          -- tonnes
    PRIMARY KEY (`municipality_id`, `year`, `semester`, `crop_id`),
    KEY (`crop_id`, `year`),
    FOREIGN KEY (`municipality_id`) REFERENCES `RelationsAndConclusions`.`Municipalities` (`id`),
    FOREIGN KEY (`crop_id`)         REFERENCES `Territorial_Context`.`Crops` (`id`)
);

CREATE TABLE `Territorial_Context`.`CocaCultivation` (       -- SIMCI, hectares on 31 December
    `municipality_id` INT      NOT NULL,
    `year`            SMALLINT NOT NULL,
    `hectares`        DOUBLE   NOT NULL,
    PRIMARY KEY (`municipality_id`, `year`),
    FOREIGN KEY (`municipality_id`) REFERENCES `RelationsAndConclusions`.`Municipalities` (`id`)
);

-- Criminal proceedings of the Fiscalia: violence and corruption under one measure (python -m panel.fiscalia)
CREATE TABLE `RelationsAndConclusions`.`PenalCodeTitles` (     -- Penal Code titles as the Fiscalia writes them
    `id`   INT          NOT NULL PRIMARY KEY,
    `name` VARCHAR(255) NOT NULL UNIQUE                         -- Delitos Contra La Administracion Publica, ...
);

CREATE TABLE `RelationsAndConclusions`.`PenalCodeChapters` (
    `id`       INT          NOT NULL PRIMARY KEY,
    `title_id` INT          NOT NULL,
    `name`     VARCHAR(255) NOT NULL,
    UNIQUE (`title_id`, `name`),
    FOREIGN KEY (`title_id`) REFERENCES `RelationsAndConclusions`.`PenalCodeTitles` (`id`)
);

CREATE TABLE `RelationsAndConclusions`.`Crimes` (              -- one crime under its Fiscalia code (deli_id)
    `id`         INT          NOT NULL PRIMARY KEY,
    `name`       VARCHAR(255) NOT NULL,                         -- Peculado Por Apropiacion Art. 397 C.P.
    `article`    SMALLINT     NULL,                             -- the article that defines it (397); aggravations share it
    `chapter_id` INT          NOT NULL,
    FOREIGN KEY (`chapter_id`) REFERENCES `RelationsAndConclusions`.`PenalCodeChapters` (`id`)
);

CREATE TABLE `RelationsAndConclusions`.`CriminalProceedings` ( -- Fiscalia SPOA, by place and year of the facts
    `municipality_id` INT      NOT NULL,
    `year`            SMALLINT NOT NULL,
    `crime_id`        INT      NOT NULL,
    `area`            ENUM('urban', 'rural', 'unknown') NOT NULL,
    `grade`           ENUM('none', 'aggravated', 'attempt', 'attempt_aggravated', 'unknown') NOT NULL,  -- attempt = tentativa
    `processes`       INT      NOT NULL,
    PRIMARY KEY (`municipality_id`, `year`, `crime_id`, `area`, `grade`),
    KEY (`crime_id`, `year`),
    FOREIGN KEY (`municipality_id`) REFERENCES `RelationsAndConclusions`.`Municipalities` (`id`),
    FOREIGN KEY (`crime_id`)        REFERENCES `RelationsAndConclusions`.`Crimes` (`id`)
);

-- Schools: what each establishment is each year, and what it declared (python -m panel.schools)

CREATE TABLE `Education_Outcomes`.`SchoolCalendars` (       -- MEN calendar codes
    `code` SMALLINT    NOT NULL PRIMARY KEY,                  -- 52 A, 53 B, 1110 other
    `name` VARCHAR(20) NOT NULL
);

CREATE TABLE `Education_Outcomes`.`SchoolCharacters` (      -- MEN character of upper secondary
    `code` SMALLINT    NOT NULL PRIMARY KEY,                  -- 817 academic, 818 technical, 2432 both, 963 does not apply
    `name` VARCHAR(40) NOT NULL
);

CREATE TABLE `Education_Outcomes`.`SchoolYears` (           -- what an establishment is each year (MEN directory)
    `school_id`      BIGINT      NOT NULL,
    `year`           SMALLINT    NOT NULL,
    `secretariat_id` INT         NULL,                        -- the certified entity that runs it
    `sector`         VARCHAR(40) NOT NULL,
    `calendar_code`  SMALLINT    NOT NULL,
    `character_code` SMALLINT    NULL,
    `enrolment`      INT         NULL,
    `sites`          SMALLINT    NULL,                        -- buildings (sedes); counted, not modelled
    PRIMARY KEY (`school_id`, `year`),
    KEY (`year`),
    FOREIGN KEY (`school_id`)      REFERENCES `Education_Outcomes`.`Schools` (`id`),
    FOREIGN KEY (`secretariat_id`) REFERENCES `Education_Outcomes`.`CertifiedEntities` (`id`),
    FOREIGN KEY (`sector`)         REFERENCES `Education_Outcomes`.`SchoolSectors` (`code`),
    FOREIGN KEY (`calendar_code`)  REFERENCES `Education_Outcomes`.`SchoolCalendars` (`code`),
    FOREIGN KEY (`character_code`) REFERENCES `Education_Outcomes`.`SchoolCharacters` (`code`)
);

CREATE TABLE `Education_Outcomes`.`SchoolAttributeKinds` (  -- what an establishment declares (MEN snapshot)
    `code`        VARCHAR(40)  NOT NULL PRIMARY KEY,          -- level, shift, ethnic_group, ...
    `name`        VARCHAR(200) NOT NULL,
    `multivalued` TINYINT(1)   NOT NULL
);

CREATE TABLE `Education_Outcomes`.`SchoolAttributeValues` (
    `id`        INT          NOT NULL PRIMARY KEY,
    `kind_code` VARCHAR(40)  NOT NULL,
    `value`     VARCHAR(120) NOT NULL,                        -- literal, as the source writes it
    UNIQUE (`kind_code`, `value`),
    FOREIGN KEY (`kind_code`) REFERENCES `Education_Outcomes`.`SchoolAttributeKinds` (`code`)
);

CREATE TABLE `Education_Outcomes`.`SchoolAttributes` (      -- one declared value of one establishment in one year
    `school_id` BIGINT   NOT NULL,
    `year`      SMALLINT NOT NULL,
    `value_id`  INT      NOT NULL,
    PRIMARY KEY (`school_id`, `year`, `value_id`),
    KEY (`value_id`),
    FOREIGN KEY (`school_id`) REFERENCES `Education_Outcomes`.`Schools` (`id`),
    FOREIGN KEY (`value_id`)  REFERENCES `Education_Outcomes`.`SchoolAttributeValues` (`id`)
);

-- =====================================================================================================
-- Views
-- =====================================================================================================

CREATE VIEW `RelationsAndConclusions`.`ViolenceRates` AS
SELECT vc.`municipality_id`, vc.`year`, vi.`code` AS `indicator`, vi.`dimension`,
       SUM(vc.`cases`) AS `cases`, p.`population`,
       SUM(vc.`cases`) / p.`population` * 100000 AS `rate_per_100k`
FROM `RelationsAndConclusions`.`ViolenceCases` vc
JOIN `RelationsAndConclusions`.`ViolenceIndicators` vi ON vi.`id` = vc.`indicator_id`
JOIN `RelationsAndConclusions`.`Population` p ON p.`municipality_id` = vc.`municipality_id` AND p.`year` = vc.`year`
GROUP BY vc.`municipality_id`, vc.`year`, vi.`code`, vi.`dimension`, p.`population`;

CREATE VIEW `RelationsAndConclusions`.`EventsByGovernment` AS
SELECT e.`municipality_id`, g.`code` AS `government`, e.`modality_code`, sd.`dataset`,
       COUNT(*) AS `events`, SUM(e.`victims`) AS `victims`
FROM `Physical_violence`.`ViolenceEvents` e
JOIN `RelationsAndConclusions`.`SourceDatasets` sd ON sd.`id` = e.`dataset_id`
JOIN `RelationsAndConclusions`.`Governments` g ON e.`day` >= g.`start_date` AND e.`day` < g.`end_date`
GROUP BY e.`municipality_id`, g.`code`, e.`modality_code`, sd.`dataset`;

CREATE VIEW `RelationsAndConclusions`.`PopulationConstantTerritory` AS   -- population with borders that do not change
SELECT ct.`territory_id`, p.`year`, SUM(p.`population`) AS `population`
FROM `RelationsAndConclusions`.`Population` p
JOIN `RelationsAndConclusions`.`ConstantTerritoryMembers` ct ON ct.`municipality_id` = p.`municipality_id`
GROUP BY ct.`territory_id`, p.`year`;

CREATE VIEW `RelationsAndConclusions`.`PeriodRatesConstantTerritory` AS  -- rates by government and phase, constant borders
SELECT ct.`territory_id`, r.`period_kind`, r.`period_code`, r.`measure`, SUM(r.`cases`) AS `cases`,
       SUM(r.`person_years`) AS `person_years`, SUM(r.`cases`) / NULLIF(SUM(r.`person_years`), 0) * 100000 AS `rate_per_100k`
FROM `RelationsAndConclusions`.`PeriodRates` r
JOIN `RelationsAndConclusions`.`ConstantTerritoryMembers` ct ON ct.`municipality_id` = r.`municipality_id`
GROUP BY ct.`territory_id`, r.`period_kind`, r.`period_code`, r.`measure`;

CREATE VIEW `Structural_Violence`.`SchoolsByMunicipality` AS   -- establishments, sites and enrolment
SELECT s.`municipality_id`, y.`year`, y.`sector`, COUNT(*) AS `establishments`,
       SUM(y.`sites`) AS `sites`, SUM(y.`enrolment`) AS `enrolment`
FROM `Education_Outcomes`.`SchoolYears` y
JOIN `Education_Outcomes`.`Schools` s ON s.`id` = y.`school_id`
GROUP BY s.`municipality_id`, y.`year`, y.`sector`;

CREATE VIEW `RelationsAndConclusions`.`TheftByMunicipality` AS  -- decision 45: never added up
SELECT p.`municipality_id`, p.`year`,
       SUM(CASE WHEN c.`article` = 239 THEN p.`processes` ELSE 0 END) AS `simple_theft`,      -- under-reported
       SUM(CASE WHEN c.`article` = 240 THEN p.`processes` ELSE 0 END) AS `qualified_theft`,   -- article 240
       SUM(CASE WHEN c.`article` = 240 AND p.`area` = 'urban' THEN p.`processes` ELSE 0 END) AS `qualified_theft_urban`
FROM `RelationsAndConclusions`.`CriminalProceedings` p
JOIN `RelationsAndConclusions`.`Crimes` c ON c.`id` = p.`crime_id`
WHERE c.`article` IN (239, 240) AND p.`grade` IN ('none', 'aggravated', 'unknown')
GROUP BY p.`municipality_id`, p.`year`;

CREATE VIEW `Student_Context`.`StudentsVersusCensus` AS    -- exam takers 2019 against the census 2018
SELECT c.`municipality_id`, sc.`exam_period_id`, sc.`students`,
       sc.`share_internet`    AS `students_internet`,    c.`share_internet`    AS `census_internet`,
       sc.`share_stratum_1_2` AS `students_stratum_1_2`, c.`share_stratum_1_2` AS `census_stratum_1_2`
FROM `Student_Context`.`MunicipalStudentContext` sc
JOIN `Structural_Violence`.`Census2018Municipal` c ON c.`municipality_id` = sc.`municipality_id`;


-- =====================================================================================================
-- Reference rows
-- =====================================================================================================

INSERT INTO `RelationsAndConclusions`.`Sexes` VALUES ('F', 'Female'), ('M', 'Male'), ('U', 'Unknown / total'), ('I', 'Intersex');

INSERT INTO `RelationsAndConclusions`.`Governments` VALUES
    (1, 'uribe_1',  'Alvaro Uribe Velez (I)',  '2002-08-07', '2006-08-07'),
    (2, 'uribe_2',  'Alvaro Uribe Velez (II)', '2006-08-07', '2010-08-07'),
    (3, 'santos_1', 'Juan Manuel Santos (I)',  '2010-08-07', '2014-08-07'),
    (4, 'santos_2', 'Juan Manuel Santos (II)', '2014-08-07', '2018-08-07'),
    (5, 'duque',    'Ivan Duque Marquez',      '2018-08-07', '2022-08-07'),
    (6, 'petro',    'Gustavo Petro Urrego',    '2022-08-07', '2026-08-07');

INSERT INTO `RelationsAndConclusions`.`Government_Phases` VALUES
    (1, 1, 'uribe_1',  NULL, '2002-08-07', '2006-08-07'),
    (2, 2, 'uribe_2',  NULL, '2006-08-07', '2010-08-07'),
    (3, 3, 'santos_1', NULL, '2010-08-07', '2014-08-07'),
    (4, 4, 'santos_2_negotiation',    'Havana talks until the final agreement', '2014-08-07', '2016-11-24'),
    (5, 4, 'santos_2_implementation', 'From the final agreement (24 Nov 2016)', '2016-11-24', '2018-08-07'),
    (6, 5, 'duque',    NULL, '2018-08-07', '2022-08-07'),
    (7, 6, 'petro',    NULL, '2022-08-07', '2026-08-07');

INSERT INTO `RelationsAndConclusions`.`Sources` VALUES
    (1, 'medicina_legal', 'Instituto Nacional de Medicina Legal y Ciencias Forenses', 'official_record', 'https://www.datos.gov.co', 'Forensic records of fatal and non-fatal injuries'),
    (2, 'police', 'Policia Nacional / Ministerio de Defensa', 'official_record', 'https://www.datos.gov.co', 'Crime records (SIEDCO)'),
    (3, 'cnmh', 'Centro Nacional de Memoria Historica, Observatorio de Memoria y Conflicto', 'memory_observatory', 'https://www.datos.gov.co', 'SIEVCAC: armed-conflict events from press, judicial and social-organisation sources'),
    (4, 'indepaz', 'Instituto de Estudios para el Desarrollo y la Paz', 'press_based', 'https://indepaz.org.co/informe-de-masacres-en-colombia-durante-el-2020-2021/', 'Massacre list from press and regional reports'),
    (5, 'dane', 'Departamento Administrativo Nacional de Estadistica', 'census', 'https://www.dane.gov.co', 'Population projections and the 2018 census'),
    (6, 'icfes', 'Instituto Colombiano para la Evaluacion de la Educacion', 'administrative', 'https://www.datos.gov.co', 'Saber 11 and Saber Pro'),
    (7, 'men', 'Ministerio de Educacion Nacional', 'administrative', 'https://www.datos.gov.co', 'Enrolment, dropout, schools, higher education, Generacion E'),
    (8, 'minsalud', 'Ministerio de Salud y Proteccion Social', 'administrative', 'https://www.datos.gov.co', 'REPS health providers'),
    (9, 'icetex', 'Instituto Colombiano de Credito Educativo y Estudios Tecnicos en el Exterior', 'administrative', 'https://www.datos.gov.co', 'Student credits'),
    (10, 'dnp', 'Departamento Nacional de Planeacion', 'administrative', 'https://terridata.dnp.gov.co', 'TerriData: territorial statistics per municipality and department'),
    (11, 'cuipo', 'Contraloria General de la Republica and Contaduria General de la Nacion', 'administrative', 'https://www.datos.gov.co', 'CUIPO: budget execution of territorial entities'),
    (12, 'fiscalia', 'Fiscalia General de la Nacion', 'official_record', 'https://www.datos.gov.co', 'SPOA: criminal proceedings (noticias criminales), anonymised'),
    (13, 'minagricultura', 'Ministerio de Agricultura y Desarrollo Rural / UPRA', 'administrative', 'https://www.datos.gov.co', 'Evaluaciones Agropecuarias Municipales (EVA)'),
    (14, 'simci', 'SIMCI (UNODC) and Ministerio de Justicia y del Derecho', 'official_record', 'https://www.datos.gov.co', 'Coca cultivation detected by satellite'),
    (15, 'secop', 'Agencia Nacional de Contratacion Publica - Colombia Compra Eficiente', 'administrative', 'https://www.datos.gov.co', 'SECOP I and II: public contracts'),
    (16, 'descontamina', 'Descontamina Colombia - Presidencia de la Republica', 'official_record', 'https://www.datos.gov.co', 'Landmine events and victims'),
    (17, 'urt', 'Unidad de Restitucion de Tierras', 'administrative', 'https://www.datos.gov.co', 'Land restitution requests'),
    (18, 'procuraduria', 'Procuraduria General de la Nacion', 'official_record', 'https://www.datos.gov.co', 'SIRI: disciplinary sanctions in force'),
    (19, 'anm', 'Agencia Nacional de Mineria', 'administrative', 'https://www.datos.gov.co', 'Royalties, RUCOM and the National Mining Registry'),
    (20, 'anh', 'Agencia Nacional de Hidrocarburos', 'administrative', 'https://www.datos.gov.co', 'Oil and gas production and contracts'),
    (21, 'minenergia', 'Ministerio de Minas y Energia', 'administrative', 'https://www.datos.gov.co', 'Alluvial gold exploitation (EVOA)'),
    (22, 'confecamaras', 'Confederacion Colombiana de Camaras de Comercio', 'administrative', 'https://www.datos.gov.co', 'RUES commercial register'),
    (23, 'supersociedades', 'Superintendencia de Sociedades', 'administrative', 'https://www.datos.gov.co', 'The 10,000 largest companies');

INSERT INTO `RelationsAndConclusions`.`ViolenceIndicators` VALUES
    (1,  'homicide',                'physical', 'Homicides'),
    (2,  'suicide',                 'physical', 'Suicides'),
    (3,  'violence_children',       'physical', 'Intra-family violence against children and adolescents'),
    (4,  'domestic_violence',       'physical', 'Intra-family violence (Medicina Legal: other relatives and older adults; Police: all)'),
    (5,  'partner_violence',        'gender',   'Partner violence'),
    (6,  'sexual_violence',         'gender',   'Sexual violence (Medicina Legal examinations; Police offences)'),
    (7,  'sociopolitical_homicide', 'cultural', 'Homicides with a socio-political circumstance');

INSERT INTO `Physical_violence`.`EventModalities` VALUES
    ('MA', 'massacre'), ('AS', 'selective killing'), ('DF', 'forced disappearance'), ('SE', 'kidnapping'),
    ('MI', 'landmines and explosive remnants'), ('RU', 'recruitment of children and adolescents'),
    ('AP', 'attack on a town'), ('AB', 'act of war'), ('DB', 'damage to civilian property'),
    ('VS', 'sexual violence'), ('AT', 'terrorist attack');

SET SQL_MODE=@OLD_SQL_MODE;
SET FOREIGN_KEY_CHECKS=@OLD_FOREIGN_KEY_CHECKS;
SET UNIQUE_CHECKS=@OLD_UNIQUE_CHECKS;

INSERT INTO `State_Action`.`GovernmentLevels` VALUES
    (1, 'national', 'National'), (2, 'departmental', 'Departmental'), (3, 'municipal', 'Municipal'), (4, 'school', 'School');

INSERT INTO `State_Action`.`EntityKinds` VALUES
    (1, 'presidency', 'Presidency of the Republic'), (2, 'ministry', 'Ministry'), (3, 'administrative_department', 'Administrative department (DNP, DANE ...)'),
    (4, 'agency', 'Agency or unit (ART, ICFES, ICETEX, Victims Unit ...)'), (5, 'governorship', 'Departmental government'),
    (6, 'mayoralty', 'Municipal government'), (7, 'education_secretariat', 'Education secretariat of a certified entity (ETC)'),
    (8, 'school', 'Official school'), (9, 'court', 'Court or tribunal'), (10, 'congress', 'Congress'),
    (11, 'control_body', 'Control body (Comptroller, Procurator, Ombudsman)'), (12, 'security_force', 'Military or police force'),
    (13, 'transitional_justice', 'Transitional justice body (JEP, Truth Commission, Search Unit)');

INSERT INTO `State_Action`.`EntityFunctions` VALUES
    (1, 'education', 'Education'), (2, 'security', 'Security and public order'), (3, 'justice', 'Justice'),
    (4, 'transitional_justice', 'Transitional justice'), (5, 'victims', 'Attention and reparation to victims'),
    (6, 'planning', 'Planning and budget'), (7, 'territorial_development', 'Territorial development (PDET, rural reform)'),
    (8, 'social_protection', 'Social protection'), (9, 'evaluation', 'Evaluation and measurement'), (10, 'control', 'Fiscal and disciplinary control');

INSERT INTO `State_Action`.`NormTypes` VALUES
    (1, 'constitution', 'Constitution'), (2, 'legislative_act', 'Legislative act (constitutional amendment)'), (3, 'law', 'Law'),
    (4, 'development_plan', 'National Development Plan (law and its bases)'), (5, 'decree', 'Decree'), (6, 'resolution', 'Resolution'),
    (7, 'conpes', 'CONPES document'), (8, 'ruling', 'Court ruling'), (9, 'agreement', 'Agreement (the 2016 Final Agreement ...)'),
    (10, 'sector_plan', 'Sector plan (ten-year education plans ...)');

INSERT INTO `State_Action`.`ResourceTypes` VALUES
    (1, 'money', 'Money'), (2, 'staff', 'People: posts, teachers, officials'), (3, 'time', 'Time: deadlines, terms'),
    (4, 'authority', 'Authority: a competence or a power'), (5, 'information', 'Information: systems, records, measurement'),
    (6, 'infrastructure', 'Infrastructure: buildings, roads, connectivity');

INSERT INTO `State_Action`.`Coders` VALUES (1, 'Researcher', 'human'), (2, 'Claude (assistant)', 'ai');

INSERT INTO `Research_Design`.`DecisionTopics` VALUES
    (1, 'objective', 'Objective and questions'), (2, 'frame', 'Theoretical frame'), (3, 'data', 'Data sources'),
    (4, 'cleaning', 'Cleaning and validation'), (5, 'model', 'Data model'), (6, 'method', 'Method of analysis'), (7, 'design', 'Research design'),
    (8, 'privacy', 'Privacy and who is named');

INSERT INTO `Research_Design`.`CaseRoles` VALUES
    (1, 'typical', 'Typical case: the medoid of its group'), (2, 'deviant', 'Deviant case: like its group, different outcome'),
    (3, 'twin', 'Twin: nearest neighbour in material and administrative conditions');

INSERT INTO `State_Action`.`ObjectiveTypes` VALUES   -- the researcher's thesis (2019): an objective is a mandate that changes actions
    (1, 'coverage', 'Change of coverage', 'Changes who or how many are reached by an action (population, territory, cases).'),
    (2, 'financing_criteria', 'Change of financing criteria', 'Changes how an action is financed or by which rule resources are allocated.'),
    (3, 'definitions', 'Change of definitions', 'Changes what something is taken to be: who counts as a victim, what counts as the problem.'),
    (4, 'intervention_instruments', 'Change of intervention instruments', 'Changes the instruments through which the State acts (programmes, funds, information systems).'),
    (5, 'processes', 'Change of processes', 'Changes the procedure by which an action is carried out.'),
    (6, 'responsibles', 'Change of responsibles', 'Changes which entity is responsible for an action, or how far its responsibility reaches.'),
    (7, 'times_and_deadlines', 'Change of times and deadlines', 'Changes when an action must happen or how long it lasts.');

INSERT INTO `Student_Context`.`IncomeBrackets` VALUES
    (1, 'Less than 1 SMLV', 0, 1), (2, '1 to less than 2 SMLV', 1, 2), (3, '2 to less than 3 SMLV', 2, 3),
    (4, '3 to less than 5 SMLV', 3, 5), (5, '5 to less than 7 SMLV', 5, 7), (6, '7 to less than 10 SMLV', 7, 10),
    (7, '10 SMLV or more', 10, NULL);

INSERT INTO `Structural_Violence`.`InequalityMeasures` VALUES
    ('saber11_income_brackets', 'Income Gini of the families of calendar A Saber 11 exam takers, from the income brackets in legal minimum wages, 2009-2016 (panel.gini). Below the survey Gini: it ignores inequality within brackets.');

-- Keys from the facts to their catalogs (the catalogs are filled by panel.catalogs after the load)
ALTER TABLE RelationsAndConclusions.PeriodRates
  ADD FOREIGN KEY (measure) REFERENCES RelationsAndConclusions.Measures (code),
  ADD FOREIGN KEY (period_kind, period_code) REFERENCES RelationsAndConclusions.Periods (kind, code);
ALTER TABLE Structural_Violence.HealthSites
  ADD FOREIGN KEY (provider_class) REFERENCES Structural_Violence.HealthProviderClasses (name),
  ADD FOREIGN KEY (legal_nature) REFERENCES Structural_Violence.LegalNatures (name);
ALTER TABLE Education_Outcomes.Schools ADD FOREIGN KEY (sector) REFERENCES Education_Outcomes.SchoolSectors (code);
ALTER TABLE Education_Outcomes.Students ADD FOREIGN KEY (area) REFERENCES Education_Outcomes.SchoolAreas (code);
ALTER TABLE Education_Outcomes.IcetexCredits
  ADD FOREIGN KEY (sex) REFERENCES RelationsAndConclusions.Sexes (id),
  ADD FOREIGN KEY (level) REFERENCES Education_Outcomes.IcetexLevels (name);
ALTER TABLE Education_Outcomes.HigherEdEnrolment
  ADD FOREIGN KEY (sector_id) REFERENCES Education_Outcomes.HigherEdSectors (id),
  ADD FOREIGN KEY (level_id) REFERENCES Education_Outcomes.HigherEdLevels (id);
ALTER TABLE Education_Outcomes.SaberProByMunicipality ADD FOREIGN KEY (periodo) REFERENCES Education_Outcomes.SaberProPeriods (id);
CREATE TABLE `Structural_Violence`.`DisplacementRegistry` (  -- RUV (UARIV krnc-8azs), latest cut; trend and composition, never alone (decision 56)
    `municipality_id` INT         NOT NULL,
    `year`            SMALLINT    NOT NULL,
    `life_stage`      VARCHAR(60) NOT NULL,                    -- ciclo vital (e.g. 6-11, 12-17)
    `expelled`        INT         NOT NULL,                    -- people displaced from this municipality (occurrence)
    `arrived`         INT         NOT NULL,                    -- people who arrived here displaced
    `events`          INT         NOT NULL,
    `cut`             DATE        NOT NULL,
    PRIMARY KEY (`municipality_id`, `year`, `life_stage`)
);

CREATE TABLE `Structural_Violence`.`CensusMigration2018` (   -- CNPV 2018 microdata: who arrived and where they live (decision 104)
    `municipality_id`       INT         NOT NULL,
    `area`                  ENUM('urban', 'rural') NOT NULL,         -- cabecera; resto (centros poblados and rural dispersed)
    `locality`              VARCHAR(4)  NOT NULL,                    -- UA1_LOCALIDAD: localidad or comuna where coded; '' otherwise
    `urban_sector`          VARCHAR(6)  NOT NULL,                    -- U_SECT_URB; '' for rural
    `age_group`             TINYINT     NOT NULL,                    -- P_EDADR: 1 = 0-4, 2 = 5-9, 3 = 10-14, 4 = 15-19, ... 21 = 100+
    `persons`               INT         NOT NULL,
    `moved_5y_municipality` INT         NOT NULL,                    -- lived in another Colombian municipality five years before
    `moved_5y_abroad`       INT         NOT NULL,                    -- lived in another country five years before
    `moved_1y_municipality` INT         NOT NULL,
    `moved_1y_abroad`       INT         NOT NULL,
    `born_abroad`           INT         NOT NULL,
    `attending_school`      INT         NOT NULL,
    PRIMARY KEY (`municipality_id`, `area`, `locality`, `urban_sector`, `age_group`),
    FOREIGN KEY (`municipality_id`) REFERENCES `RelationsAndConclusions`.`Municipalities` (`id`)
);
CREATE TABLE `Structural_Violence`.`MassDisplacementEvents` ( -- OCHA Colombia mass displacements (50+ people or 10+ families), HDX
    `id`              INT      NOT NULL PRIMARY KEY,
    `municipality_id` INT      NOT NULL,
    `year`            SMALLINT NOT NULL,
    `month`           TINYINT  NULL,
    `people`          INT      NULL,
    `minors`          INT      NULL,
    `events`          INT      NULL,
    KEY (`municipality_id`, `year`)
);
CREATE TABLE `RelationsAndConclusions`.`DisplacementAgreement` ( -- sources that agree a municipality-year had displacement
    `municipality_id` INT      NOT NULL,
    `year`            SMALLINT NOT NULL,
    `expelled`        INT      NOT NULL,                       -- RUV, people expelled
    `ruv_rate`        DOUBLE   NULL,                           -- per 100,000
    `ruv_z`           DOUBLE   NULL,                           -- robust z against the municipality's own years
    `ocha_events`     INT      NOT NULL,
    `ocha_people`     INT      NOT NULL,
    `cnmh_events`     INT      NOT NULL,                       -- CNMH events with forced displacement as a simultaneous act
    `cnmh_persons`    INT      NOT NULL,
    `fiscalia_180`    INT      NOT NULL,                       -- Fiscalia proceedings, forced displacement (art. 180)
    `ruv_signal`      TINYINT  NOT NULL,                       -- z >= 3 and >= 100 per 100,000
    `ocha_signal`     TINYINT  NOT NULL,
    `cnmh_signal`     TINYINT  NOT NULL,
    `fiscalia_signal` TINYINT  NOT NULL,                       -- 5 or more proceedings
    `sources`         TINYINT  NOT NULL,
    `confidence`      ENUM('high','single','none') NOT NULL,   -- high: two sources or more agree
    PRIMARY KEY (`municipality_id`, `year`)
);
CREATE TABLE `RelationsAndConclusions`.`ProceedingOutcomes` ( -- Fiscalia defendants (piva-db2c) by stage and state
    `municipality_id` INT         NOT NULL,
    `year`            SMALLINT    NOT NULL,                    -- year of the facts
    `crime_title`     VARCHAR(40) NOT NULL,                    -- PUBLIC ADMINISTRATION, DEMOCRATIC PARTICIPATION
    `stage`           VARCHAR(40) NOT NULL,                    -- Indagacion, Investigacion, Juicio, Ejecucion De Penas (convicted)
    `status`          VARCHAR(20) NOT NULL,                    -- Activo, Inactivo
    `persons`         INT         NOT NULL,
    PRIMARY KEY (`municipality_id`, `year`, `crime_title`, `stage`, `status`)
);
CREATE TABLE `RelationsAndConclusions`.`ControlSources` (     -- control-body datasets on datos.gov.co: what exists
    `dataset`   VARCHAR(20)  NOT NULL PRIMARY KEY,
    `name`      VARCHAR(255) NULL,
    `publisher` VARCHAR(255) NULL,
    `updated`   DATE         NULL,
    `kind`      VARCHAR(40)  NULL
);
CREATE TABLE `RelationsAndConclusions`.`InfluenceGroups` (    -- who held power over contracting, by municipality and term (decision 57)
    `municipality_id`   INT        NOT NULL,
    `term`              CHAR(9)    NOT NULL,                   -- mayoral term, e.g. 2020-2023
    `contracts`         INT        NOT NULL,
    `value`             DOUBLE     NULL,
    `contractors`       INT        NOT NULL,
    `hhi`               DOUBLE     NULL,                       -- concentration of value among contractors (0-1)
    `top5_share`        DOUBLE     NULL,
    `persistent_share`  DOUBLE     NULL,                       -- value to contractors who contracted here the term before
    `top5_reach`        DOUBLE     NULL,                       -- municipalities where the top five contract, same term
    `group_share`       DOUBLE     NULL,                       -- value to consortia and temporary unions
    `donor_contractors` INT        NULL,                       -- 2020-2023 only: 2019 municipal campaign donors who contracted here
    `donor_share`       DOUBLE     NULL,
    `top_officer_share` DOUBLE     NULL,                       -- value signed by the top spending officer
    `spending_officers` INT        NOT NULL,
    PRIMARY KEY (`municipality_id`, `term`)
);
CREATE TABLE `RelationsAndConclusions`.`InfluenceLinks` (     -- the parties behind each measure, with the contracts that make the link
    `municipality_id` INT     NOT NULL,
    `term`            CHAR(9) NOT NULL,
    `party_id`        INT     NOT NULL,
    `link`            ENUM('top_contractor','persistent_contractor','donor_contractor','spending_officer') NOT NULL,
    `contracts`       INT     NOT NULL,
    `value`           DOUBLE  NULL,
    `share`           DOUBLE  NULL,
    PRIMARY KEY (`municipality_id`, `term`, `party_id`, `link`),
    KEY (`party_id`),
    FOREIGN KEY (`party_id`) REFERENCES `Territorial_Context`.`Parties` (`id`)
);
CREATE TABLE `RelationsAndConclusions`.`TrendAlerts` (        -- two years or more below the municipality's own trend (decision 52)
    `municipality_id` INT         NOT NULL,
    `measure`         VARCHAR(20) NOT NULL,                    -- saber_takers, pupils
    `start_year`      SMALLINT    NOT NULL,
    `end_year`        SMALLINT    NOT NULL,
    `years`           TINYINT     NOT NULL,
    `depth`           DOUBLE      NULL,                        -- lowest robust z in the run
    `coca`            TINYINT     NOT NULL,                    -- candidates that moved in the window (1 = moved)
    `monoculture`     TINYINT     NOT NULL,
    `mining`          TINYINT     NOT NULL,
    `oil`             TINYINT     NOT NULL,
    `violence`        TINYINT     NOT NULL,
    `displacement`    TINYINT     NOT NULL,
    `school_closures` TINYINT     NOT NULL,
    `candidates`      TINYINT     NOT NULL,
    PRIMARY KEY (`municipality_id`, `measure`, `start_year`)
);
CREATE TABLE `RelationsAndConclusions`.`CommodityEducation` ( -- within-municipality change in commodity intensity vs education
    `outcome`        VARCHAR(20) NOT NULL,
    `commodity`      VARCHAR(20) NOT NULL,                     -- log(1 + per 1,000 inhabitants)
    `coef`           DOUBLE      NULL,
    `se`             DOUBLE      NULL,                         -- clustered by municipality
    `p`              DOUBLE      NULL,
    `n`              INT         NULL,
    `municipalities` INT         NULL,
    `years`          VARCHAR(12) NULL,
    PRIMARY KEY (`outcome`, `commodity`)
);
CREATE TABLE `RelationsAndConclusions`.`ImpunityRates` (      -- crimes against the public administration, Fiscalia defendants
    `municipality_id` INT         NOT NULL,
    `government`      VARCHAR(20) NOT NULL,
    `persons`         INT         NOT NULL,
    `convicted`       INT         NOT NULL,                    -- reached Ejecucion de Penas
    `archived`        INT         NOT NULL,                    -- inactive in Indagacion
    `conviction_rate` DOUBLE      NULL,
    `archive_rate`    DOUBLE      NULL,
    PRIMARY KEY (`municipality_id`, `government`)
);
CREATE TABLE `RelationsAndConclusions`.`InfluenceDescriptives` ( -- concentration and persistence by municipality category and term
    `term`               CHAR(9)     NOT NULL,
    `category`           VARCHAR(20) NOT NULL,
    `municipalities`     INT         NOT NULL,
    `median_hhi`         DOUBLE      NULL,
    `median_top5`        DOUBLE      NULL,
    `median_persistence` DOUBLE      NULL,
    `median_group_share` DOUBLE      NULL,
    PRIMARY KEY (`term`, `category`)
);
CREATE TABLE `Territorial_Context`.`ContractDocuments` (     -- copies of contract documents kept as evidence (B1b)
    `system`         ENUM('SECOPI','SECOPII') NOT NULL,
    `document_id`    VARCHAR(30)  NOT NULL,                    -- the platform's file id
    `constancia`     VARCHAR(40)  NULL,                        -- SECOP I process (numero de constancia)
    `reason`         VARCHAR(40)  NULL,                        -- why it was captured: school_service, interventoria, ...
    `file_name`      VARCHAR(160) NULL,
    `size_published` BIGINT       NULL,
    `size_saved`     BIGINT       NULL,
    `sha256`         CHAR(64)     NULL,
    `captured_at`    DATETIME     NULL,                        -- UTC
    `path`           VARCHAR(400) NULL,
    `status`         VARCHAR(30)  NOT NULL,                    -- captured, not_retrievable, http_NNN, error
    PRIMARY KEY (`system`, `document_id`),
    KEY (`constancia`)
);
-- Normative logic (decision 85): new catalogue entries, paths, forces, definitions, discussion, plans to contracts
INSERT INTO `State_Action`.`NormTypes` (`id`, `code`, `name`) VALUES
    (11, 'ordinance', 'Departmental ordinance or agreement'),
    (12, 'municipal_agreement', 'Municipal or district agreement'),
    (13, 'technical_norm', 'Technical norm or guideline (e.g. school-feeding technical and administrative guidelines)');
INSERT INTO `State_Action`.`EntityKinds` (`id`, `code`, `name`) VALUES
    (14, 'committee', 'Committee, council or commission (a responsible only when a norm gives it responsibilities)');
CREATE TABLE `State_Action`.`PolicyPaths` (                 -- the paths contracts move along; they come out of the reading (decision 85)
    `id`            SMALLINT     NOT NULL PRIMARY KEY,
    `code`          VARCHAR(40)  NOT NULL UNIQUE,
    `name`          VARCHAR(160) NOT NULL,
    `first_norm_id` INT          NULL,                       -- the norm where the path first appeared in the reading
    `note`          TEXT         NULL,
    FOREIGN KEY (`first_norm_id`) REFERENCES `State_Action`.`Norms` (`id`)
);
CREATE TABLE `State_Action`.`NormPaths` (                   -- connection: norm - path it rules
    `norm_id` INT      NOT NULL,
    `path_id` SMALLINT NOT NULL,
    PRIMARY KEY (`norm_id`, `path_id`),
    FOREIGN KEY (`norm_id`) REFERENCES `State_Action`.`Norms` (`id`),
    FOREIGN KEY (`path_id`) REFERENCES `State_Action`.`PolicyPaths` (`id`)
);
ALTER TABLE `State_Action`.`Objectives` ADD COLUMN `path_id` SMALLINT NULL AFTER `type_id`,
    ADD FOREIGN KEY (`path_id`) REFERENCES `State_Action`.`PolicyPaths` (`id`);
CREATE TABLE `State_Action`.`ExcerptForces` (               -- the normative force of an excerpt; it can carry several (decision 85)
    `excerpt_id` INT      NOT NULL,
    `force`      ENUM('assigns_money', 'assigns_responsible', 'assigns_other_resource', 'removes_or_reassigns',
                      'sets_route', 'committee_with_responsibilities', 'discussion_space', 'defines',
                      'programmatic') NOT NULL,
    `coder_id`   SMALLINT NOT NULL,
    PRIMARY KEY (`excerpt_id`, `force`, `coder_id`),
    FOREIGN KEY (`excerpt_id`) REFERENCES `State_Action`.`NormExcerpts` (`id`),
    FOREIGN KEY (`coder_id`)   REFERENCES `State_Action`.`Coders` (`id`)
);
CREATE TABLE `State_Action`.`Definitions` (                 -- what a norm or a speaker says something is (central, decision 85)
    `id`      INT          NOT NULL AUTO_INCREMENT PRIMARY KEY,
    `term`    VARCHAR(255) NOT NULL,                         -- beneficiary, school feeding, ration, rural school ...
    `meaning` TEXT         NOT NULL
);
CREATE TABLE `State_Action`.`ExcerptDefinitions` (
    `excerpt_id` INT NOT NULL, `definition_id` INT NOT NULL, `coder_id` SMALLINT NOT NULL,
    PRIMARY KEY (`excerpt_id`, `definition_id`, `coder_id`),
    FOREIGN KEY (`excerpt_id`)    REFERENCES `State_Action`.`NormExcerpts` (`id`),
    FOREIGN KEY (`definition_id`) REFERENCES `State_Action`.`Definitions` (`id`),
    FOREIGN KEY (`coder_id`)      REFERENCES `State_Action`.`Coders` (`id`)
);
CREATE TABLE `State_Action`.`ObjectiveDerivations` (        -- connection: an objective cascaded down from another
    `child_id`  INT      NOT NULL,
    `parent_id` INT      NOT NULL,
    `norm_id`   INT      NULL,                               -- the norm that carries it down
    `coder_id`  SMALLINT NOT NULL,
    PRIMARY KEY (`child_id`, `parent_id`, `coder_id`),
    FOREIGN KEY (`child_id`)  REFERENCES `State_Action`.`Objectives` (`id`),
    FOREIGN KEY (`parent_id`) REFERENCES `State_Action`.`Objectives` (`id`),
    FOREIGN KEY (`norm_id`)   REFERENCES `State_Action`.`Norms` (`id`),
    FOREIGN KEY (`coder_id`)  REFERENCES `State_Action`.`Coders` (`id`)
);
CREATE TABLE `State_Action`.`ObjectiveIndicators` (         -- a plan's goal: indicator, baseline and target
    `id`            INT          NOT NULL AUTO_INCREMENT PRIMARY KEY,
    `objective_id`  INT          NOT NULL,
    `indicator`     VARCHAR(500) NOT NULL,
    `baseline`      DOUBLE       NULL,
    `baseline_year` SMALLINT     NULL,
    `target`        DOUBLE       NULL,
    `target_year`   SMALLINT     NULL,
    `unit`          VARCHAR(80)  NULL,
    FOREIGN KEY (`objective_id`) REFERENCES `State_Action`.`Objectives` (`id`)
);
CREATE TABLE `State_Action`.`DiscourseDocuments` (          -- what was discussed: debates, studies, evaluations, press specials
    `id`              INT          NOT NULL AUTO_INCREMENT PRIMARY KEY,
    `kind`            ENUM('senate_debate', 'chamber_debate', 'assembly_session', 'council_session', 'academic_study',
                           'technical_report', 'evaluation', 'control_report', 'press_special', 'other') NOT NULL,
    `title`           VARCHAR(500) NOT NULL,
    `venue`           VARCHAR(255) NULL,                     -- Senate plenary, First Committee, a council, a journal, a newspaper
    `published_on`    DATE         NULL,
    `source_url`      VARCHAR(500) NULL,
    `sha256`          CHAR(64)     NULL,
    `captured_at`     DATETIME     NULL,
    `municipality_id` INT          NULL,                     -- councils and local press
    `text`            MEDIUMTEXT   NULL,
    FOREIGN KEY (`municipality_id`) REFERENCES `RelationsAndConclusions`.`Municipalities` (`id`)
);
CREATE TABLE `State_Action`.`DiscourseSpeakers` (           -- who speaks or writes
    `id`              INT          NOT NULL AUTO_INCREMENT PRIMARY KEY,
    `name`            VARCHAR(255) NOT NULL,                 -- named in their public role (decision 61)
    `role`            VARCHAR(255) NULL,                     -- senator, councillor, minister, researcher, journalist
    `political_party` VARCHAR(160) NULL,
    `party_id`        INT          NULL,                     -- the same person in SECOP
    `public_office_id` INT         NULL,                     -- the same person in the PEP list
    FOREIGN KEY (`party_id`)         REFERENCES `Territorial_Context`.`Parties` (`id`),
    FOREIGN KEY (`public_office_id`) REFERENCES `Territorial_Context`.`PublicOffices` (`id`)
);
CREATE TABLE `State_Action`.`DiscourseExcerpts` (           -- the literal piece of what was said that a coding rests on
    `id`          INT        NOT NULL AUTO_INCREMENT PRIMARY KEY,
    `document_id` INT        NOT NULL,
    `speaker_id`  INT        NULL,
    `start_char`  INT        NULL,
    `end_char`    INT        NULL,
    `text`        TEXT       NOT NULL,
    `stance`      ENUM('supports', 'opposes', 'neutral', 'unclear') NULL,
    FOREIGN KEY (`document_id`) REFERENCES `State_Action`.`DiscourseDocuments` (`id`),
    FOREIGN KEY (`speaker_id`)  REFERENCES `State_Action`.`DiscourseSpeakers` (`id`)
);
CREATE TABLE `State_Action`.`DiscourseExcerptCodings` (     -- the same categories as the norms: what the speaker proposed
    `excerpt_id` INT      NOT NULL,
    `element`    ENUM('objective', 'problem', 'responsibility', 'resource', 'definition') NOT NULL,
    `element_id` INT      NOT NULL,
    `coder_id`   SMALLINT NOT NULL,
    PRIMARY KEY (`excerpt_id`, `element`, `element_id`, `coder_id`),
    FOREIGN KEY (`excerpt_id`) REFERENCES `State_Action`.`DiscourseExcerpts` (`id`),
    FOREIGN KEY (`coder_id`)   REFERENCES `State_Action`.`Coders` (`id`)
);
CREATE TABLE `State_Action`.`DiscourseExcerptForces` (
    `excerpt_id` INT      NOT NULL,
    `force`      ENUM('assigns_money', 'assigns_responsible', 'assigns_other_resource', 'removes_or_reassigns',
                      'sets_route', 'committee_with_responsibilities', 'discussion_space', 'defines',
                      'programmatic') NOT NULL,
    `coder_id`   SMALLINT NOT NULL,
    PRIMARY KEY (`excerpt_id`, `force`, `coder_id`),
    FOREIGN KEY (`excerpt_id`) REFERENCES `State_Action`.`DiscourseExcerpts` (`id`),
    FOREIGN KEY (`coder_id`)   REFERENCES `State_Action`.`Coders` (`id`)
);
CREATE TABLE `State_Action`.`DiscourseNormLinks` (          -- which discussion preceded, debated or evaluated which norm
    `document_id` INT      NOT NULL,
    `norm_id`     INT      NOT NULL,
    `relation`    ENUM('preceded', 'debated', 'evaluated', 'criticised') NOT NULL,
    `coder_id`    SMALLINT NOT NULL,
    PRIMARY KEY (`document_id`, `norm_id`, `relation`, `coder_id`),
    FOREIGN KEY (`document_id`) REFERENCES `State_Action`.`DiscourseDocuments` (`id`),
    FOREIGN KEY (`norm_id`)     REFERENCES `State_Action`.`Norms` (`id`),
    FOREIGN KEY (`coder_id`)    REFERENCES `State_Action`.`Coders` (`id`)
);
CREATE TABLE `State_Action`.`InvestmentProjects` (          -- investment projects (BPIN): the bridge from plan to contract
    `bpin`         VARCHAR(20)  NOT NULL PRIMARY KEY,
    `name`         VARCHAR(1000) NULL,
    `entity_nit`   VARCHAR(30)  NULL,
    `sector`       VARCHAR(160) NULL,
    `source`       VARCHAR(160) NULL,                        -- national budget, SGP, royalties (OCAD), own funds
    `value`        DOUBLE       NULL,
    `first_year`   SMALLINT     NULL,
    `last_year`    SMALLINT     NULL,
    `objective_id` INT          NULL,                        -- the plan objective it answers to, when coded
    KEY (`entity_nit`),
    FOREIGN KEY (`objective_id`) REFERENCES `State_Action`.`Objectives` (`id`)
);
CREATE TABLE `State_Action`.`ProjectContracts` (            -- connection: investment project - contract
    `bpin`        VARCHAR(20) NOT NULL,
    `contract_id` VARCHAR(60) NOT NULL,                      -- SECOP II id_contrato, or SECOPI:<contract number>
    `source`      VARCHAR(40) NOT NULL,                      -- DNP-ProyectosContratos, SECOP I BPIN
    PRIMARY KEY (`bpin`, `contract_id`),
    KEY (`contract_id`),
    FOREIGN KEY (`bpin`) REFERENCES `State_Action`.`InvestmentProjects` (`bpin`)
);
CREATE TABLE `State_Action`.`AcquisitionPlans` (            -- what each entity said it would buy (Annual Acquisition Plan)
    `id`          INT           NOT NULL AUTO_INCREMENT PRIMARY KEY,
    `entity_nit`  VARCHAR(30)   NULL,
    `year`        SMALLINT      NOT NULL,
    `description` VARCHAR(1000) NULL,
    `unspsc`      VARCHAR(20)   NULL,
    `value`       DOUBLE        NULL,
    `modality`    VARCHAR(80)   NULL,
    `expected_on` DATE          NULL,
    KEY (`entity_nit`, `year`)
);
CREATE OR REPLACE VIEW `State_Action`.`ObjectiveStatus` AS   -- effective: a resource, a responsible or a route with responsibles; else aspirational
SELECT o.id AS objective_id, o.path_id, o.type_id,
       EXISTS (SELECT 1 FROM `State_Action`.`ObjectiveResources` r WHERE r.objective_id = o.id) AS has_resource,
       EXISTS (SELECT 1 FROM `State_Action`.`ResponsibilityObjectives` r WHERE r.objective_id = o.id) AS has_responsible,
       CASE WHEN EXISTS (SELECT 1 FROM `State_Action`.`ObjectiveResources` r WHERE r.objective_id = o.id)
              OR EXISTS (SELECT 1 FROM `State_Action`.`ResponsibilityObjectives` r WHERE r.objective_id = o.id)
            THEN 'effective' ELSE 'aspirational' END AS status
FROM `State_Action`.`Objectives` o;

-- N2b: the normative model after Lozano Ayala (2008), decisions 86 to 92 ------------------------------------------

-- 86: a provision that sanctions or controls
ALTER TABLE `State_Action`.`ExcerptForces` MODIFY `force` ENUM('assigns_money','assigns_responsible','assigns_other_resource',
    'removes_or_reassigns','sets_route','committee_with_responsibilities','discussion_space','defines','programmatic',
    'sanctions_or_controls') NOT NULL;
ALTER TABLE `State_Action`.`DiscourseExcerptForces` MODIFY `force` ENUM('assigns_money','assigns_responsible','assigns_other_resource',
    'removes_or_reassigns','sets_route','committee_with_responsibilities','discussion_space','defines','programmatic',
    'sanctions_or_controls') NOT NULL;

-- 87: the network goes down to the organisational unit; each responsibility says what kind of action it is
ALTER TABLE `State_Action`.`StateEntities`
    ADD COLUMN `parent_entity_id`    INT  NULL,                -- a unit inside its entity (a directorate inside the ministry)
    ADD COLUMN `functional_profile`  TEXT NULL,                -- the unit's functions, literal from the norm
    ADD COLUMN `source_provision_id` INT  NULL,                -- the provision the unit or its profile comes from
    ADD FOREIGN KEY (`parent_entity_id`)    REFERENCES `State_Action`.`StateEntities` (`id`),
    ADD FOREIGN KEY (`source_provision_id`) REFERENCES `State_Action`.`NormProvisions` (`id`);
ALTER TABLE `State_Action`.`Responsibilities`
    ADD COLUMN `action_type` ENUM('execute','coordinate','finance','control_or_oversee','resolve_complaints') NULL AFTER `entity_id`;
CREATE TABLE `State_Action`.`EntityRelations` (             -- what a provision sets between two entities or units
    `id`             INT      NOT NULL AUTO_INCREMENT PRIMARY KEY,
    `from_entity_id` INT      NOT NULL,
    `to_entity_id`   INT      NOT NULL,
    `relation`       ENUM('coordinates','reports_to','finances','supervises','delegates_to') NOT NULL,
    `excerpt_id`     INT      NOT NULL,
    `coder_id`       SMALLINT NOT NULL,
    UNIQUE KEY (`from_entity_id`, `to_entity_id`, `relation`, `excerpt_id`, `coder_id`),
    FOREIGN KEY (`from_entity_id`) REFERENCES `State_Action`.`StateEntities` (`id`),
    FOREIGN KEY (`to_entity_id`)   REFERENCES `State_Action`.`StateEntities` (`id`),
    FOREIGN KEY (`excerpt_id`)     REFERENCES `State_Action`.`NormExcerpts` (`id`),
    FOREIGN KEY (`coder_id`)       REFERENCES `State_Action`.`Coders` (`id`)
);

-- 88: to whom an objective is addressed and where
ALTER TABLE `State_Action`.`Objectives`
    ADD COLUMN `territorial_scope` ENUM('national','departmental','municipal','rural','urban','school') NULL;
CREATE TABLE `State_Action`.`ObjectivePopulations` (        -- connection: objective - the population it is addressed to
    `objective_id`  INT      NOT NULL,
    `group_id`      SMALLINT NOT NULL,
    `definition_id` INT      NULL,                           -- the definition that fixes who belongs
    `gender`        ENUM('women','men','all') NULL,          -- only when the norm distinguishes
    `coder_id`      SMALLINT NOT NULL,
    PRIMARY KEY (`objective_id`, `group_id`, `coder_id`),
    FOREIGN KEY (`objective_id`)  REFERENCES `State_Action`.`Objectives` (`id`),
    FOREIGN KEY (`group_id`)      REFERENCES `State_Action`.`SocialGroups` (`id`),
    FOREIGN KEY (`definition_id`) REFERENCES `State_Action`.`Definitions` (`id`),
    FOREIGN KEY (`coder_id`)      REFERENCES `State_Action`.`Coders` (`id`)
);

-- 89: the space of controversy
CREATE TABLE `State_Action`.`DiscourseVenues` (             -- where a discussion happens: plenary, committee, council, table, outlet
    `id`                 INT          NOT NULL AUTO_INCREMENT PRIMARY KEY,
    `name`               VARCHAR(255) NOT NULL UNIQUE,
    `nature`             ENUM('state','non_state','illegal') NOT NULL,
    `branch`             ENUM('legislative','executive','judicial','control','none') NOT NULL DEFAULT 'none',
    `level_id`           TINYINT      NULL,
    `organisational_location` VARCHAR(255) NULL,             -- the body it belongs to
    `functional_profile` TEXT         NULL,
    FOREIGN KEY (`level_id`) REFERENCES `State_Action`.`GovernmentLevels` (`id`)
);
ALTER TABLE `State_Action`.`DiscourseDocuments`
    ADD COLUMN `venue_id` INT NULL AFTER `venue`,
    ADD FOREIGN KEY (`venue_id`) REFERENCES `State_Action`.`DiscourseVenues` (`id`);
ALTER TABLE `State_Action`.`DiscourseSpeakers`
    ADD COLUMN `interest_group` VARCHAR(255) NULL;            -- the group the speaker represents
CREATE TABLE `State_Action`.`DiscourseParticipants` (       -- who took part in the venue on that occasion
    `id`          INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    `document_id` INT NOT NULL,
    `speaker_id`  INT NULL,
    `entity_id`   INT NULL,
    `role`        VARCHAR(160) NULL,
    UNIQUE KEY (`document_id`, `speaker_id`, `entity_id`),
    FOREIGN KEY (`document_id`) REFERENCES `State_Action`.`DiscourseDocuments` (`id`),
    FOREIGN KEY (`speaker_id`)  REFERENCES `State_Action`.`DiscourseSpeakers` (`id`),
    FOREIGN KEY (`entity_id`)   REFERENCES `State_Action`.`StateEntities` (`id`)
);
ALTER TABLE `State_Action`.`DiscourseExcerptCodings`
    ADD COLUMN `outcome` ENUM('in_norm','negotiated','neutralised','unknown') NULL;  -- what became of the proposal

-- 90: the whole problem
ALTER TABLE `State_Action`.`Problems`
    ADD COLUMN `consequences`          TEXT NULL,
    ADD COLUMN `expected_impacts`      TEXT NULL,
    ADD COLUMN `proposed_solution`     TEXT NULL,
    ADD COLUMN `stage`                 ENUM('design','implementation') NULL,
    ADD COLUMN `implementation_type`   ENUM('financial_resources','information','technical_norms','technical_processes',
                                            'coordination','citizen_participation') NULL,
    ADD COLUMN `responsible_entity_id` INT NULL,
    ADD FOREIGN KEY (`responsible_entity_id`) REFERENCES `State_Action`.`StateEntities` (`id`);

-- 91: an investment project year by year, and a goal's observed value year by year
CREATE TABLE `State_Action`.`InvestmentProjectYears` (
    `bpin`                VARCHAR(20)  NOT NULL,
    `year`                SMALLINT     NOT NULL,
    `executing_unit`      VARCHAR(255) NULL,
    `amount`              DOUBLE       NULL,
    `beneficiaries`       INT          NULL,
    `beneficiaries_note`  VARCHAR(500) NULL,
    `geographic_scope`    VARCHAR(255) NULL,
    `objectives`          TEXT         NULL,
    `results`             TEXT         NULL,
    `progress_and_limits` TEXT         NULL,
    `source_url`          VARCHAR(500) NULL,
    PRIMARY KEY (`bpin`, `year`),
    FOREIGN KEY (`bpin`) REFERENCES `State_Action`.`InvestmentProjects` (`bpin`)
);
CREATE TABLE `State_Action`.`InvestmentProjectFunding` (
    `bpin`   VARCHAR(20)  NOT NULL,
    `year`   SMALLINT     NOT NULL,
    `source` VARCHAR(160) NOT NULL,                          -- national budget, SGP, royalties, own funds, credit
    `amount` DOUBLE       NULL,
    PRIMARY KEY (`bpin`, `year`, `source`),
    FOREIGN KEY (`bpin`, `year`) REFERENCES `State_Action`.`InvestmentProjectYears` (`bpin`, `year`)
);
CREATE TABLE `State_Action`.`ObjectiveIndicatorValues` (
    `indicator_id` INT          NOT NULL,
    `year`         SMALLINT     NOT NULL,
    `observed`     DOUBLE       NULL,
    `source`       VARCHAR(255) NOT NULL,                    -- the table or document the value comes from
    PRIMARY KEY (`indicator_id`, `year`),
    FOREIGN KEY (`indicator_id`) REFERENCES `State_Action`.`ObjectiveIndicators` (`id`)
);

-- 92: State documents that are not norms, with the place they were produced
CREATE TABLE `State_Action`.`StateDocuments` (
    `id`               INT          NOT NULL AUTO_INCREMENT PRIMARY KEY,
    `kind`             ENUM('management_report','diagnosis','booklet','manual','guide','other') NOT NULL,
    `title`            VARCHAR(500) NOT NULL,
    `issued_on`        DATE         NULL,
    `entity_id`        INT          NULL,                    -- the unit or entity that produced it
    `sector`           VARCHAR(160) NULL,
    `branch`           ENUM('executive','legislative','judicial','control','electoral','other') NULL,
    `level_id`         TINYINT      NULL,
    `affects`          VARCHAR(500) NULL,                    -- to whom it is addressed
    `source_url`       VARCHAR(500) NULL,
    `sha256`           CHAR(64)     NULL,
    `capture_path`     VARCHAR(500) NULL,
    FOREIGN KEY (`entity_id`) REFERENCES `State_Action`.`StateEntities` (`id`),
    FOREIGN KEY (`level_id`)  REFERENCES `State_Action`.`GovernmentLevels` (`id`)
);

-- committees and the relations they sit in, for close follow-up (decisions 85 and 87)
CREATE OR REPLACE VIEW `State_Action`.`CommitteeFollowUp` AS
SELECT e.id AS committee_id, e.name,
       (SELECT COUNT(*) FROM `State_Action`.`Responsibilities` r WHERE r.entity_id = e.id) AS responsibilities,
       (SELECT COUNT(*) FROM `State_Action`.`EntityRelations` x WHERE x.from_entity_id = e.id OR x.to_entity_id = e.id) AS relations,
       (SELECT COUNT(DISTINCT x.to_entity_id) FROM `State_Action`.`EntityRelations` x WHERE x.from_entity_id = e.id AND x.relation = 'coordinates') AS coordinates
FROM `State_Action`.`StateEntities` e
JOIN `State_Action`.`EntityKinds` k ON k.id = e.kind_id AND k.code = 'committee';

-- 87: the norms also make assemblies, councils and ethnic authorities responsible
INSERT IGNORE INTO `State_Action`.`EntityKinds` (`id`, `code`, `name`) VALUES
    (15, 'territorial_council', 'Departmental assembly or municipal or district council'),
    (16, 'ethnic_authority', 'Indigenous reserve or authority, or Afro-Colombian community council');

-- 84 (P8): the index of contracting logics; 0/1 flags, NULL where a flag cannot be measured (decision 65) -----------
CREATE TABLE `RelationsAndConclusions`.`ContractFlags` (
    `contract_id`           INT      NOT NULL PRIMARY KEY,        -- Territorial_Context.SchoolServiceContracts.id
    `direct_award`          TINYINT  NULL,
    `single_bidder`         TINYINT  NULL,                        -- competitive processes only
    `short_publication`     TINYINT  NULL,                        -- below the 10th percentile of days to award, same modality and year
    `additions`             TINYINT  NULL,
    `sanctioned_contractor` TINYINT  NULL,                        -- SECOP fine or SIRI sanction on or before signing
    `reciprocal_oversight`  TINYINT  NULL,
    `donor_contractor`      TINYINT  NULL,                        -- 2019 campaign donor in the municipality, signed 2020-2023
    `days_to_award`         INT      NULL,
    `flags_measured`        TINYINT  NOT NULL,
    `flags_raised`          TINYINT  NOT NULL,
    FOREIGN KEY (`contract_id`) REFERENCES `Territorial_Context`.`SchoolServiceContracts` (`id`)
);
CREATE TABLE `RelationsAndConclusions`.`ContractLogicIndex` (
    `municipality_id`             INT      NOT NULL,
    `year`                        SMALLINT NOT NULL,
    `service`                     ENUM('school_feeding','school_transport','school_buildings','other_education') NOT NULL,
    `contracts`                   INT      NOT NULL,
    `value`                       DOUBLE   NULL,
    `flags_measured`              INT      NOT NULL,
    `flags_raised`                INT      NOT NULL,
    `logic_index`                 DOUBLE   NULL,                  -- flags raised over flags measured
    `misfiled_entity`             TINYINT  NOT NULL,              -- an entity of the municipality published under another NIT
    `direct_award_share`          DOUBLE   NULL,
    `single_bidder_share`         DOUBLE   NULL,
    `short_publication_share`     DOUBLE   NULL,
    `additions_share`             DOUBLE   NULL,
    `sanctioned_contractor_share` DOUBLE   NULL,
    `reciprocal_oversight_share`  DOUBLE   NULL,
    `donor_contractor_share`      DOUBLE   NULL,
    PRIMARY KEY (`municipality_id`, `year`, `service`),
    FOREIGN KEY (`municipality_id`) REFERENCES `RelationsAndConclusions`.`Municipalities` (`id`)
);

-- Full records stay as files on the Drive; the database lists them (owner's rule, 2026-11-30) ------------------------
CREATE TABLE `RelationsAndConclusions`.`DataFiles` (
    `id`         INT          NOT NULL AUTO_INCREMENT PRIMARY KEY,
    `dataset`    VARCHAR(40)  NOT NULL,                       -- datos.gov.co id
    `kind`       ENUM('raw','typed') NOT NULL,                -- as downloaded, or typed by panel.secop_tables
    `name`       VARCHAR(120) NOT NULL,
    `drive_path` VARCHAR(500) NOT NULL UNIQUE,                -- path inside Google Drive ("My Drive/...")
    `drive_url`  VARCHAR(255) NULL,                           -- the web link, once the file id is known
    `rows`       BIGINT       NOT NULL,
    `bytes`      BIGINT       NOT NULL,
    `sha256`     CHAR(64)     NULL,
    `written_at` DATETIME     NULL,
    KEY (`dataset`, `kind`)
);

-- 102: reading contracts into findings with their literal citations (python -m panel.contract_reading) --------------
-- After Lozano Ayala (2008), pp. 139-141: the matrix of contracts (overseeing unit, contractor, period, amount,
-- number, object, products), taken apart into rows. A contract is read once per reader; each reading gives findings
-- (who does what, for how much, when, under whose control), and every finding rests on at least one quote copied
-- literally from a document text. The reader is the local model (bulk) or Claude (critical and nodal contracts,
-- decision 96); readings are validated as decision 72 sets. Codebook: research/contracts/codebook.md.
CREATE TABLE `Territorial_Context`.`ReadContracts` (          -- a contract chosen to be read
    `id`                 INT          NOT NULL AUTO_INCREMENT PRIMARY KEY,
    `contract_key`       VARCHAR(80)  NOT NULL UNIQUE,         -- SECOP II id_contrato; SECOPI:<constancia>, or SECOPI:<constancia>/<document id> when a process signed several contracts
    `system`             ENUM('SECOPI','SECOPII') NOT NULL,
    `constancia`         VARCHAR(40)  NULL,                    -- SECOP I process
    `school_contract_id` INT          NULL,                    -- when it is a school-service contract
    `chosen_as`          ENUM('bulk','critical','nodal','validation','example') NOT NULL,   -- decision 96
    `chosen_on`          DATE         NOT NULL,
    KEY (`constancia`),
    FOREIGN KEY (`school_contract_id`) REFERENCES `Territorial_Context`.`SchoolServiceContracts` (`id`)
);
CREATE TABLE `Territorial_Context`.`ContractTexts` (          -- the text of one document as extracted; citations point into it
    `id`           INT          NOT NULL AUTO_INCREMENT PRIMARY KEY,
    `system`       ENUM('SECOPI','SECOPII') NOT NULL,
    `document_id`  VARCHAR(60)  NOT NULL,                      -- ContractDocuments.document_id; record:<contract key> for the SECOP record itself
    `doc_type`     VARCHAR(12)  NULL,                          -- SECOP I file prefix: C contract, DEPREV prior studies, PPC/OPPC terms, ADIC addition, DA other
    `extractor`    VARCHAR(60)  NOT NULL,                      -- 'pdftotext 26.01.0', 'secop_record'
    `text_path`    VARCHAR(400) NOT NULL,                      -- relative to the text root (cache/contract_texts): pages split by form feeds
    `pages`        SMALLINT     NOT NULL,
    `chars`        INT          NOT NULL,
    `text_sha256`  CHAR(64)     NOT NULL,                      -- a citation's offsets hold for this text only
    `has_text`     TINYINT      NOT NULL,                      -- 0: a scan with no text layer, unreadable until OCR
    `extracted_at` DATETIME     NOT NULL,
    UNIQUE (`system`, `document_id`, `text_sha256`)
);
CREATE TABLE `Territorial_Context`.`ContractReadings` (       -- one reader's reading of one contract
    `id`                INT          NOT NULL AUTO_INCREMENT PRIMARY KEY,
    `contract_id`       INT          NOT NULL,
    `coder_id`          SMALLINT     NOT NULL,                 -- State_Action.Coders: the researcher, Claude, the local model
    `model`             VARCHAR(80)  NOT NULL,                 -- the model as run, with its quantisation ('human' for the researcher)
    `codebook`          CHAR(12)     NOT NULL,                 -- git blob hash of the codebook the reader was given
    `importance`        TINYINT      NULL,                     -- 0-3, the reader's rank of how much the contract matters (decision 71)
    `importance_reason` VARCHAR(500) NULL,
    `input_file`        VARCHAR(160) NOT NULL,                 -- the reader's JSON
    `loaded_at`         DATETIME     NOT NULL,
    `findings`          SMALLINT     NOT NULL,
    `rejected`          SMALLINT     NOT NULL,                 -- findings refused at load (research/contracts/rejected.csv)
    UNIQUE (`contract_id`, `coder_id`, `input_file`),
    FOREIGN KEY (`contract_id`) REFERENCES `Territorial_Context`.`ReadContracts` (`id`),
    FOREIGN KEY (`coder_id`)    REFERENCES `State_Action`.`Coders` (`id`)
);
CREATE TABLE `Territorial_Context`.`ContractReadingTexts` (   -- connection: reading - document text the reader was given
    `reading_id` INT NOT NULL,
    `text_id`    INT NOT NULL,
    PRIMARY KEY (`reading_id`, `text_id`),
    FOREIGN KEY (`reading_id`) REFERENCES `Territorial_Context`.`ContractReadings` (`id`),
    FOREIGN KEY (`text_id`)    REFERENCES `Territorial_Context`.`ContractTexts` (`id`)
);
CREATE TABLE `Territorial_Context`.`ContractFindingKinds` (   -- what a finding is about (codebook)
    `id`         SMALLINT     NOT NULL PRIMARY KEY,
    `code`       VARCHAR(30)  NOT NULL UNIQUE,
    `name`       VARCHAR(120) NOT NULL,
    `definition` TEXT         NOT NULL
);
CREATE TABLE `Territorial_Context`.`ContractRoles` (          -- the part a party plays in a contract
    `id`          SMALLINT     NOT NULL PRIMARY KEY,
    `code`        VARCHAR(30)  NOT NULL UNIQUE,
    `name`        VARCHAR(120) NOT NULL,
    `action_type` ENUM('execute','coordinate','finance','control_or_oversee','resolve_complaints') NULL   -- as in State_Action.Responsibilities
);
CREATE TABLE `Territorial_Context`.`ContractFindings` (       -- one thing a reading found in the contract
    `id`         INT           NOT NULL AUTO_INCREMENT PRIMARY KEY,
    `reading_id` INT           NOT NULL,
    `kind_id`    SMALLINT      NOT NULL,
    `statement`  TEXT          NOT NULL,                       -- the finding in one English sentence
    `amount`     DECIMAL(20,2) NULL,                           -- the figure the finding is about, as the quote writes it
    `unit`       ENUM('COP','percent','days','business_days','months','years','km','rations','students','units','SMLMV') NULL,
    `on_date`    DATE          NULL,                           -- the date the finding is about
    KEY (`reading_id`),
    FOREIGN KEY (`reading_id`) REFERENCES `Territorial_Context`.`ContractReadings` (`id`),
    FOREIGN KEY (`kind_id`)    REFERENCES `Territorial_Context`.`ContractFindingKinds` (`id`)
);
CREATE TABLE `Territorial_Context`.`ContractFindingParties` ( -- who the finding names, in which role (named in their public role: decision 61)
    `finding_id` INT          NOT NULL,
    `role_id`    SMALLINT     NOT NULL,
    `name`       VARCHAR(255) NOT NULL,                        -- as the quote writes it
    `document`   VARCHAR(20)  NULL,                            -- digits, a NIT without its check digit; only when the quote gives it
    `party_id`   INT          NULL,                            -- Territorial_Context.Parties, matched by document, never by name
    PRIMARY KEY (`finding_id`, `role_id`, `name`),
    KEY (`party_id`),
    FOREIGN KEY (`finding_id`) REFERENCES `Territorial_Context`.`ContractFindings` (`id`),
    FOREIGN KEY (`role_id`)    REFERENCES `Territorial_Context`.`ContractRoles` (`id`),
    FOREIGN KEY (`party_id`)   REFERENCES `Territorial_Context`.`Parties` (`id`)
);
CREATE TABLE `Territorial_Context`.`ContractCitations` (      -- the literal quote a finding rests on, and where it is
    `id`         INT          NOT NULL AUTO_INCREMENT PRIMARY KEY,
    `finding_id` INT          NOT NULL,
    `text_id`    INT          NOT NULL,
    `page`       SMALLINT     NOT NULL,                        -- counted by the loader from the form feeds, not taken from the reader
    `start_char` INT          NOT NULL,                        -- in the text, form feeds included
    `end_char`   INT          NOT NULL,
    `quote`      TEXT         NOT NULL,                        -- the text between start_char and end_char, as extracted
    `clause`     VARCHAR(120) NULL,                            -- the clause or section as the document names it ('CLÁUSULA TERCERA')
    UNIQUE (`finding_id`, `text_id`, `start_char`, `end_char`),
    FOREIGN KEY (`finding_id`) REFERENCES `Territorial_Context`.`ContractFindings` (`id`),
    FOREIGN KEY (`text_id`)    REFERENCES `Territorial_Context`.`ContractTexts` (`id`)
);
CREATE TABLE `Territorial_Context`.`ContractFindingReviews` ( -- a second reader's verdict on a finding (decision 72)
    `finding_id`  INT       NOT NULL,
    `coder_id`    SMALLINT  NOT NULL,
    `verdict`     ENUM('confirmed','corrected','rejected','unsure') NOT NULL,
    `note`        TEXT      NULL,
    `reviewed_on` DATE      NOT NULL,
    PRIMARY KEY (`finding_id`, `coder_id`),
    FOREIGN KEY (`finding_id`) REFERENCES `Territorial_Context`.`ContractFindings` (`id`),
    FOREIGN KEY (`coder_id`)   REFERENCES `State_Action`.`Coders` (`id`)
);
INSERT INTO `Territorial_Context`.`ContractFindingKinds` (`id`, `code`, `name`, `definition`) VALUES
    (1,  'party',          'Party',               'Someone takes part in the contract in a role: the contracting entity, who signs for it, the contractor, the members of a consortium and their shares, legal representatives, supervisor, interventor, who certifies, who drafted, reviewed or approved.'),
    (2,  'object',         'Object',              'What is contracted, as the object clause states it.'),
    (3,  'scope',          'Scope and products',  'What concretely must be delivered and where: works, routes, rations, schools, places, quantities and unit prices (the products of the matrix of contracts, with population and place).'),
    (4,  'value',          'Value',               'The total value of the contract.'),
    (5,  'funding',        'Funding',             'Where the money comes from: budget availability certificate, budget line, investment project (BPIN), agreement, transfer (SGP), royalties, own revenue.'),
    (6,  'term',           'Term and dates',      'Duration, signing, start and end, and what the term depends on.'),
    (7,  'payment',        'Payment',             'How and when money moves to the contractor and who must certify it first: advance, monthly payments, partial acts, retentions.'),
    (8,  'obligation',     'Obligation',          'Something a party must do or must not do.'),
    (9,  'control',        'Control',             'Supervision and interventoria: who watches the contract, who certifies its execution, with what powers (decision 51).'),
    (10, 'sanction',       'Sanction',            'Fines, penal clause, caducity, unilateral termination, modification or interpretation: the coercion the contract sets (decision 86).'),
    (11, 'guarantee',      'Guarantee',           'Guarantees and insurance the contractor must provide, with their share of the value and their term.'),
    (12, 'award',          'Award',               'How the contract was awarded: modality, process number, award act and its date.'),
    (13, 'legal_basis',    'Legal basis',         'The norms the contract invokes to exist or to be ruled.'),
    (14, 'subcontracting', 'Cession and subcontracting', 'Whether and how the contract may be ceded or subcontracted.'),
    (15, 'anomaly',        'Anomaly',             'An irregularity visible in the document itself: clauses that contradict each other, text left from another entity''s template, a missing element the contract announces, an essential part illegible. An annotation, never an imputation (decision 61).'),
    (16, 'modification',   'Modification',        'An addition, extension, suspension, assignment or other change of the contract: what changes, by how much, when, and the reason the document gives.');
INSERT INTO `Territorial_Context`.`ContractRoles` (`id`, `code`, `name`, `action_type`) VALUES
    (1,  'contracting_entity',      'Contracting entity',                         'finance'),
    (2,  'signatory',               'Signs for the entity (spending officer)',    'finance'),
    (3,  'contractor',              'Contractor',                                 'execute'),
    (4,  'consortium_member',       'Member of a consortium or temporary union',  'execute'),
    (5,  'legal_representative',    'Legal representative of the contractor',     'execute'),
    (6,  'supervisor',              'Supervisor',                                 'control_or_oversee'),
    (7,  'interventor',             'Interventor',                                'control_or_oversee'),
    (8,  'certifier',               'Certifies execution (rectors, others)',      'control_or_oversee'),
    (9,  'budget_office',           'Issues the budget certificate',              'finance'),
    (10, 'drafter',                 'Drafted the contract',                       NULL),
    (11, 'reviewer',                'Reviewed the contract',                      NULL),
    (12, 'approver',                'Approved the contract',                      'coordinate'),
    (13, 'guarantor',               'Insurer or guarantor',                       NULL),
    (14, 'beneficiary_institution', 'School or institution the service reaches',  NULL),
    (15, 'delegating_authority',    'Delegated the power to contract',            'coordinate'),
    (16, 'other',                   'Other (say which in the statement)',         NULL),
    (17, 'attorney',                'Signs for the contractor by power of attorney', 'execute');
CREATE VIEW `Territorial_Context`.`ContractFindingStatus` AS   -- the researcher's verdict decides, then Claude's (decision 72)
SELECT f.`id` AS `finding_id`, r.`coder_id` AS `reader_id`,
       COALESCE((SELECT v.`verdict` FROM `Territorial_Context`.`ContractFindingReviews` v
                  JOIN `State_Action`.`Coders` c ON c.`id` = v.`coder_id`
                  WHERE v.`finding_id` = f.`id` AND v.`coder_id` <> r.`coder_id`
                  ORDER BY c.`kind` = 'human' DESC, v.`reviewed_on` DESC LIMIT 1), 'unreviewed') AS `status`
FROM `Territorial_Context`.`ContractFindings` f
JOIN `Territorial_Context`.`ContractReadings` r ON r.`id` = f.`reading_id`;

-- 103: circles of influence by person (python -m panel.analysis.person_network) -------------------------------------
-- Persons tied through school-service contracts (SECOP II) and 2019 campaign donations; a company or consortium is
-- replaced by the persons behind it. A link is a pattern in public records, not an accusation (decision 61).
CREATE TABLE `RelationsAndConclusions`.`PersonLinks` (        -- two persons tied in a municipality, and how
    `municipality_id` INT      NOT NULL,                      -- of the contracting entity, or of the campaign
    `person_a_id`     INT      NOT NULL,                      -- who signs, supervises or donates (partners: the lower id)
    `person_b_id`     INT      NOT NULL,
    `relation`        ENUM('signed_with','supervised','officials','partners','donated_to') NOT NULL,
    `contracts`       INT      NOT NULL,                      -- contracts (or donations) that make the link
    `value`           DOUBLE   NOT NULL,                      -- pesos: the whole value of each contract on each link it makes
    `first_year`      SMALLINT NOT NULL,
    `last_year`       SMALLINT NOT NULL,
    PRIMARY KEY (`municipality_id`, `person_a_id`, `person_b_id`, `relation`),
    KEY (`person_a_id`),
    KEY (`person_b_id`),
    FOREIGN KEY (`municipality_id`) REFERENCES `RelationsAndConclusions`.`Municipalities` (`id`),
    FOREIGN KEY (`person_a_id`)     REFERENCES `Territorial_Context`.`Parties` (`id`),
    FOREIGN KEY (`person_b_id`)     REFERENCES `Territorial_Context`.`Parties` (`id`)
);
CREATE TABLE `RelationsAndConclusions`.`Regions` (            -- DNP's regions and SGR subregions (TerriData 010010002, 010010003)
    `id`            INT          NOT NULL PRIMARY KEY,         -- regions 1-7; subregions 100 on
    `kind`          ENUM('region','subregion') NOT NULL,
    `name`          VARCHAR(160) NOT NULL,                     -- a subregion with its department: 'Antioquia - Urabá'
    `department_id` INT          NULL,                         -- subregions only
    UNIQUE (`kind`, `name`),
    FOREIGN KEY (`department_id`) REFERENCES `RelationsAndConclusions`.`Departments` (`id`)
);
CREATE TABLE `RelationsAndConclusions`.`MunicipalityRegions` ( -- connection: municipality - its region and subregion (latest TerriData year)
    `municipality_id` INT NOT NULL,
    `region_id`       INT NOT NULL,
    PRIMARY KEY (`municipality_id`, `region_id`),
    KEY (`region_id`),
    FOREIGN KEY (`municipality_id`) REFERENCES `RelationsAndConclusions`.`Municipalities` (`id`),
    FOREIGN KEY (`region_id`)       REFERENCES `RelationsAndConclusions`.`Regions` (`id`)
);
CREATE TABLE `RelationsAndConclusions`.`PersonCircles` (      -- each person's circle in the nation, a region, a department, a subregion, a municipality
    `scope`         ENUM('national','region','department','subregion','municipality') NOT NULL,
    `scope_id`      INT         NOT NULL,                     -- 0, Regions.id, or the department's or municipality's DANE code
    `person_id`     INT         NOT NULL,
    `main_role`     ENUM('official','supervisor','contractor','representative','member','donor','candidate') NOT NULL,
    `links`         INT         NOT NULL,                     -- distinct persons tied to them in the scope
    `contracts`     INT         NOT NULL,
    `value`         DOUBLE      NOT NULL,                     -- strength: pesos of all their links in the scope
    `pagerank`      DOUBLE      NULL,                         -- weighted by the log of the value of each link
    `rank_in_scope` INT         NOT NULL,                     -- by value
    PRIMARY KEY (`scope`, `scope_id`, `person_id`),
    KEY (`person_id`),
    FOREIGN KEY (`person_id`) REFERENCES `Territorial_Context`.`Parties` (`id`)
);

-- 105: groups of influence, the communities of the network of persons (python -m panel.analysis.person_galaxy) -----
-- A group is a set of persons tied more among themselves than with the rest (Louvain over PersonLinks, weighted by
-- contracts, seed 105): a pattern in public records, not an organisation and not an accusation (decision 61).
CREATE TABLE `RelationsAndConclusions`.`PersonGroups` (       -- one group, numbered by size (1 the largest)
    `id`             INT      NOT NULL PRIMARY KEY,
    `persons`        INT      NOT NULL,
    `municipalities` INT      NOT NULL,                       -- where it has lines
    `departments`    INT      NOT NULL,
    `contracts`      DOUBLE   NULL,                           -- contracts on its lines (a line shared with another group counts half)
    `value`          DOUBLE   NULL,
    `head_person_id` INT      NOT NULL,                       -- its most connected person, by whom it is known
    `in_core`        TINYINT  NULL,                           -- 1: in the network's giant component; 0: an island
    `hub_share`      DOUBLE   NULL,                           -- share of its persons tied to its most tied member (1: a star)
    `groups_linked`  INT      NULL,                           -- other groups it has lines with
    `betweenness`    DOUBLE   NULL,                           -- in the network between groups: how much it stands in the way
    FOREIGN KEY (`head_person_id`) REFERENCES `Territorial_Context`.`Parties` (`id`)
);
CREATE TABLE `RelationsAndConclusions`.`PersonGroupMembers` ( -- connection: person - their group
    `person_id` INT NOT NULL PRIMARY KEY,
    `group_id`  INT NOT NULL,
    KEY (`group_id`),
    FOREIGN KEY (`person_id`) REFERENCES `Territorial_Context`.`Parties` (`id`),
    FOREIGN KEY (`group_id`)  REFERENCES `RelationsAndConclusions`.`PersonGroups` (`id`)
);
CREATE TABLE `RelationsAndConclusions`.`PersonBridges` (     -- nodal persons: who ties groups together
    `person_id`      INT    NOT NULL PRIMARY KEY,
    `groups_touched` INT    NOT NULL,                         -- their own group and those of the persons tied to them
    `cross_lines`    INT    NOT NULL,                         -- lines to persons of other groups
    `participation`  DOUBLE NOT NULL,                         -- 1 - sum of squared shares of their lines by group (0: all in one)
    `betweenness`    DOUBLE NOT NULL,                         -- in the giant component, sampled (600 sources, seed 105); 0 for islands
    `rank_in_nation` INT    NOT NULL,                         -- by betweenness
    FOREIGN KEY (`person_id`) REFERENCES `Territorial_Context`.`Parties` (`id`)
);
CREATE TABLE `RelationsAndConclusions`.`PersonGroupPlaces` (  -- the lines of a group in a municipality
    `group_id`        INT    NOT NULL,
    `municipality_id` INT    NOT NULL,
    `lines`           DOUBLE NOT NULL,                        -- whole when both persons belong to the group, half when one does
    `contracts`       DOUBLE NOT NULL,
    `value`           DOUBLE NOT NULL,
    PRIMARY KEY (`group_id`, `municipality_id`),
    KEY (`municipality_id`),
    FOREIGN KEY (`group_id`)        REFERENCES `RelationsAndConclusions`.`PersonGroups` (`id`),
    FOREIGN KEY (`municipality_id`) REFERENCES `RelationsAndConclusions`.`Municipalities` (`id`)
);

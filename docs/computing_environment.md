# Computing environment

The hardware and software the project's results were produced with, stated for transparency and as part of the
reproducible record of the method (article 2). It records versions and checks, not how the machine is set up.
Update it when the hardware, the operating system or a tool that touches the data changes.

## Hardware

| Part | Value |
|---|---|
| Processor | AMD Ryzen 7 5700G, 8 cores, 16 threads |
| System memory | 32 GB DDR4 at 3200 MT/s |
| Graphics card | AMD Radeon RX 5600 XT, 6 GB (RDNA 1, `gfx1010`), used through Vulkan |
| Storage | two NVMe disks; the data and the database live on local ext4 partitions |

**Memory integrity.** On 2026-11-29 a memory test (Memtest86+ 9.00) found one damaged memory cell. Its 4 KB page
is excluded at boot, so no process can use it. The database was checked table by table after that date (below).

## Software

| What | Version |
|---|---|
| Operating system | Ubuntu 26.04.1 LTS, Linux kernel 7.0 (until 2026-12-01: Windows 11 Pro) |
| Database | MariaDB 11.8.6, with `lower_case_table_names = 1`; the model is [`Tables_and_relations.sql`](../Tables_and_relations.sql) |
| Python | 3.14.4, in a virtual environment with the packages of [`requirements.txt`](../requirements.txt) (until 2026-12-01: Python 3.11.7, Anaconda) |
| Graphics stack | Mesa 26.0.8 (RADV, Vulkan 1.4) |
| Local language models | llama.cpp with its Vulkan backend, from Ubuntu's archive; models chosen by the researcher (decisions 70-72) |

`lower_case_table_names = 1` matters: the code writes schema and table names with capitals
(`Education_Outcomes`, `Research_Design`), and without the option MariaDB on Linux does not find them.

## Change of operating system, 2026-12-02

The project moved from Windows to Ubuntu on 2026-12-02. Nothing was recomputed in the move: the database was
carried over as a dump and checked.

| Check | Result |
|---|---|
| Database | the dump of 2026-11-30 (the ten schemas, 2.4 GB) restored in Ubuntu |
| Row counts | exact `COUNT(*)` of every table against the counts taken in Windows: 226 tables, 117,836,820 rows on both sides, 0 differences |
| One module end to end | `python -m panel.design` writes `Research_Design.Decisions` (96 rows) and `DecisionObjects` (242), the same as [`research/decisions.csv`](../research/decisions.csv) |

The analysis needed packages `requirements.txt` did not list (scipy, statsmodels, matplotlib, geopandas, libpysal,
esda, ruptures, nbformat, nbconvert, ipykernel); they were added to it.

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

**Local models**, only from established companies with a name and a reputation to lose (2026-12-03): the makers
(Qwen; ggml-org, the llama.cpp team; OpenAI's Whisper as converted by whisper.cpp's author) or a traceable company
(Unsloth AI, Y Combinator S24), the maker's file where it publishes one; each checked against the SHA-256 Hugging
Face publishes; none converted or retrained here. The reason: training can be poisoned so a model obeys a hidden
trigger, and nothing in the weights shows it. Speed is from
`llama-bench` (llama.cpp 8681) on 2026-12-02, in tokens per second (512 read, 128 written):

| Model | File | Where it runs | Reads | Writes |
|---|---|---|---|---|
| Qwen3.6-35B-A3B, Q4_K_M | `ggml-org/Qwen3.6-35B-A3B-GGUF`, 20.5 GB | the experts of 34 of its 40 layers in system memory, the rest on the card, 8 threads | 184 | 24.2 |
| Qwen3.5-9B, Q4_K_M | `unsloth/Qwen3.5-9B-GGUF`, 5.7 GB | all on the card | 351 | 41.0 |
| Qwen3.5-4B, Q8_0 | `ggml-org/Qwen3.5-4B-GGUF`, 4.5 GB | all on the card | 705 | 46.7 |
| Qwen3.6-27B, Q4_K_M | `ggml-org/Qwen3.6-27B-GGUF`, 19.4 GB | what fits on the card, the rest in system memory | | |

For the 35B, 32 layers in system memory overflow the card (reads 43) and 16 threads compete for the 8 cores
(writes 8.5). The contracts are read with the 35B (`panel/contract_model.py`).

Measured on the validation contracts (2026-12-02): the 35B reading page by page, thinking in the union and the deep
reads, took 146 s a page; the light flow (no thinking, re-reads chosen by the code's marks, compact answers) took 60 s
a page and found 44 of the 65 findings of Claude's reading where the full flow found 47, so the queue is read with the
light flow. Reading in large blocks found 11 of 40 where the page flow found 30, and was dropped. The 9B transcribes
the poorly scanned pages with its image encoder on the card (17 s an image, against 125 s on the processor), which
leaves 21 of its 33 layers on the card: about 157 s a page in all. Above it, the 35B, the 27B and Claude. The
official 4B, tried on four pages the 9B had read, missed one digit in 119 figures and is kept as an option.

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

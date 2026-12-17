# CSCAF: Cyber Security Curriculum Alignment Framework

CSCAF measures how well cybersecurity curricula and job advertisements align with the twelve role profiles of the
European Cybersecurity Skills Framework (ECSF). It works in two directions: from a curriculum to the roles it covers,
and from the advertisements of an employer to a message for the curriculum of its country.

## Paper

This repository accompanies the paper

> "ECSF-based framework for cyber security curriculum to job market needs alignment". Submitted to *Computers* (MDPI),
> 2026.

## Repository structure

```text
cscaf/             the method: measures, threshold calibration, text processing, loaders, figures
config.yaml        every parameter of the study (threshold, seed, models)
data_load/         builds the database from raw_data
methodology/       Section 3 of the paper
results/           Section 4 of the paper
requirements.txt   the versions of the packages
```

## Notebooks

| Notebook | Paper | Figures | Tables |
|---|---|---|---|
| `methodology/01_reference_framework.ipynb` | 3.1 Reference Framework | | |
| `methodology/02_data.ipynb` | 3.2 Data | | Table 1, Table S1 |
| `methodology/03_text_processing.ipynb` | 3.3 Text Processing | | |
| `methodology/04_threshold_calibration.ipynb` | 3.4 Calibration of the Matching Threshold | Figure 2 | Table S2 |
| `methodology/03_text_processing.ipynb`, `04_threshold_calibration.ipynb`, `results/05_role_level_results.ipynb` | 3.6 Ablation of the Components (translation, threshold, unit of aggregation) | | |
| `results/05_role_level_results.ipynb` | 4.1 Role-Level Results | Figures 3-5 | Table 3, Table S3 |
| `results/06_curriculum_update.ipynb` | 4.2 Curriculum Update | Figures 6-7 | Tables 4-5 |
| `results/07_employer_demand.ipynb` | 4.3 Employer Demand | Figure 8 | Tables 6-7, Table S4 |

Each notebook is run from its own folder. It writes its figures to `figures/` and the numbers it reports to `output/`
of that folder. All parameters are read from `config.yaml`.

The figures of the paper are included in `figures/`; the `output/` folders are not part of the repository and are
written when the notebooks run. Advertisers appear only by the codes of the paper.

## Data

The folder `raw_data/` and the database built from it are not part of this repository. The data presented in the
study are available on reasonable request. The data are not publicly available due to privacy and
ethical restrictions.

The data are provided as one zip archive. Unpack it so that `raw_data/` lies next to `config.yaml`.

## Reproducing the results

The results were computed with Python 3.12.6.

```text
py -3.12 -m venv venv                 (Linux: python3.12 -m venv venv)
venv\Scripts\activate                (Linux: source venv/bin/activate)
pip install -r requirements.txt
```

Then run the notebooks in this order, each from its own folder (for example
`jupyter nbconvert --to notebook --execute --inplace data_load/01_load_ecsf_to_database.ipynb`):

1. `data_load/01` to `data_load/07`: build `database/CSCAF_public.db` from `raw_data/`. This step is needed once.
2. `methodology/01` to `methodology/04`: Section 3.
3. `results/05` to `results/07`: Section 4.

Building the database needs a CUDA GPU (6 GB was enough; `device` in `config.yaml`), about one hour and 3 GB of disk,
and downloads the two models at the revisions pinned in `config.yaml`. Computed anew on another GPU, embeddings can differ from the original ones in the last digits
of a float32 value.

## License

The content of this repository, code, results and figures, is licensed under the Creative Commons Attribution 4.0
International License (CC BY 4.0), the license of the paper; see [LICENSE](LICENSE).

The license does not cover third-party material. The ECSF keeps its own terms, see [NOTICE](NOTICE). The raw data are not
part of this repository, and they are not licensed by it.

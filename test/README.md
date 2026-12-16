# EasyPQP integration test

`test-integration-EasyPQP` uses two E. coli DIA samples, each with three mzML
fractions and one merged idXML. The pipeline builds a library for each fraction
using the cohort PSM and peptide reports, then combines the libraries into one TSV.

The original 2.4.3 fixture has ranked idXMLs and unranked reports. Set
`EASYPQP_REPORT_DIR` to the directory containing `ecoli_dia-psm.tsv` and
`ecoli_dia-peptides.tsv` re-exported from these same identifications with
[validate-ProteomicPSM 2.4.5](https://github.com/TheBoutrosLab/pipeline-validate-ProteomicPSM/releases/tag/v2.4.5)
or later. The original reports will fail the rank check.

Install UCLA NFTest, PyYAML and python-dotenv in the same Python environment.
Run from the repository root. Copy `.env-template` to `.env` and set `TEST_DATA_DIR`
to the absolute path of the directory containing `ecoli_dia/`. The test expands
the CSV paths into temporary copies under the Nextflow work directory.

| `NFT_CLUSTER` | Runtime | Run root |
| --- | --- | --- |
| Empty or unset | Docker | `$NFT_RUN_ROOT` |
| `boutroslab_aws` (BLARC) | Docker in an active Slurm job | `$NFT_RUN_ROOT/$SLURM_JOB_ID` |
| `pines` | Apptainer | `$NFT_RUN_ROOT` |

Set `NFT_RUN_ROOT` to a writable directory. Relative paths resolve from the
repository root, which is also the default. Set it to `/scratch` on BLARC to
use job-specific scratch storage. On Pines, the runner selects the Apptainer
profile in a temporary copy of `nftest.yml`.

```bash
python3 test/run-nftest.py test-integration-EasyPQP
```

To switch environments, keep separate copies of the template and select one
with `--env-file`. The selected settings take precedence over shell variables.

```bash
python3 test/run-nftest.py --env-file .env-blarc test-integration-EasyPQP
python3 test/run-nftest.py --env-file .env-pines test-integration-EasyPQP
```

NFTest writes results to `<run-root>/test-integration-EasyPQP/` and work files
under `<run-root>/.nftest-temp/<case-id>/`. The test publishes intermediate
PSM and peak pickles for inspection.

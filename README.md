# Generate Proteomic Spectral Library

This Nextflow pipeline builds one cohort spectral library with [EasyPQP](https://github.com/grosenberger/easypqp) 0.1.59. For fractionated samples, it splits each merged idXML by source run with OpenMS IDRipper and matches the split files to the mzML fractions. Single-fraction samples use their idXML directly. The pipeline sets the primary score for each run, then splits ranked DIA identifications by approved MSFragger rank. EasyPQP converts each matched run to PSM and peak pickles, then builds a library for each `fraction_id` across biological samples using the cohort-wide `psm.tsv` and `peptide.tsv` reports. With `fractionated = true`, the pipeline labels every fragment row with its `fraction_id` and combines the fraction libraries into one TSV.

## How to run

1. Copy [config/template.config](config/template.config) and set the input and output paths.
2. Prepare the [mzML CSV](input/mzml.csv) with one run or fraction per row and the [idXML CSV](input/idxml.csv) with one idXML per sample. Set `fractionated = true` when a sample has multiple mzML fractions.
3. Run:

   ```bash
   nextflow run main.nf -c /path/to/your.config -profile apptainer
   ```

The `standard` and `docker` profiles use Docker; `apptainer` uses Apptainer. Use `-resume` to reuse completed conversions when rerunning the library step.

## Inputs

The mzML CSV requires these columns and may include others:

```csv
sample_name,fraction_id,mzML
sample-a,1,/data/sample-a-fraction-1.mzML
sample-a,2,/data/sample-a-fraction-2.mzML
```

The idXML CSV requires these columns and may include others:

```csv
sample_name,idXML
sample-a,/data/sample-a_ProtLoom.idXML
```

`sample_name` identifies a biological sample and may appear on several mzML rows. Each `(sample_name, fraction_id)` pair must be unique. The idXML CSV must have exactly one row for every sample in the mzML CSV. Row order does not matter. With `fractionated = false` (the default), every sample must have exactly one mzML row and its idXML goes directly to EasyPQP. With `fractionated = true`, IDRipper splits only samples with multiple mzML rows; samples with one row still use their idXML directly. Each split idXML must match exactly one mzML basename, using the same basename or that basename followed by an underscore and suffix. The workflow stops if a fraction has no match or multiple matches. Relative file paths are resolved from their respective CSV directories. mzML basenames must be unique across the experiment and cannot contain additional dots because EasyPQP parses spectrum names on dots. For ProtLoom, use the unfiltered idXML from the validation pipeline; the cohort TSV reports contain the accepted PSMs and peptides at the desired FDR cutoff.

For offline fractionation, use the same `fraction_id` for the corresponding fraction across biological samples and set `fractionated = true`. EasyPQP pools only runs with the same `fraction_id` when building each intermediate library. The published TSV retains separate fragment rows when a precursor is observed in multiple fractions. With `fractionated = false`, all samples are pooled into one library and the published TSV is an unchanged copy of EasyPQP's output, with no extra column.

The `psm_tsv` and `peptide_tsv` parameters point to the cohort-level EasyPQP reports exported by `pipeline-validate-ProteomicPSM`. The required TSV columns are `Spectrum`, `Spectrum File`, `Peptide` for the PSM report and `Peptide`, `Gene`, `Protein ID` for the peptide report. The run in `Spectrum` must match the mzML basename.

### Ranked DIA input

For MSFragger DIA, use the idXML and protein-group reports from the same validation run. Use [validate-ProteomicPSM 2.4.5](https://github.com/TheBoutrosLab/pipeline-validate-ProteomicPSM/releases/tag/v2.4.5) or later to export the reports. Earlier versions omit the rank and require a fresh report export.

For example, two approved candidates of charge 2 from scan 42 of `run.mzML` have the same `Spectrum`. The original `msfragger_rank` on each `PeptideIdentification` distinguishes them.

| Spectrum | Spectrum File | Peptide |
| --- | --- | --- |
| run.42.42.2 | run_rank1.idXML | APEPTIDE |
| run.42.42.2 | run_rank3.idXML | MPEPTIDE |

Supply one idXML per sample as usual. The pipeline matches the first hit by run, native scan and rank, checks its peptide and charge, and writes the approved candidates into separate rank files. Rank 2 in this example contributes no peaks, even if its peptide passed in another scan. Missing or inconsistent ranks stop the workflow. Unranked idXMLs continue to use the original `run.mzML` report entries.

### Score selection

Set `idxml_score_type` to the exact primary score type or PeptideHit metadata key containing the desired score. Set `easypqp_score_type` to its meaning, exactly `PEP` or `q-value`. The pipeline first uses the primary score when its type matches; otherwise it reads the named hit metadata. It requires a finite score from 0 to 1 for every hit and writes a temporary EasyPQP-compatible idXML without changing the source. The defaults select the `ProtLoom PEP` primary score and label it `PEP`. If the input keeps a different primary score, set `idxml_score_type = 'protloom_pep'` to read ProtLoom's hit metadata instead. The input's `higher_score_better` value is preserved; because PEP and q-value are lower-is-better, an input marked higher-is-better is rejected rather than silently changed. Do not label a q-value as PEP: EasyPQP accepts `q-value`, but its idXML parser sets the separate PEP field to zero in that case.

### Spike-in iRT calibration

Set `rt_reference = '/path/to/kit-irt-reference.tsv'` to calibrate library retention times to the kit's assigned iRT scale. The pipeline supplies the same reference to every EasyPQP library task. Omit `rt_reference` to align to an EasyPQP-selected reference run.

The reference must be tab-separated with the following columns. Use one row per modified peptide and precursor charge pair.

| Column | Value |
| --- | --- |
| `modified_peptide` | Peptide sequence in EasyPQP's notation, including any modifications. |
| `precursor_charge` | Positive integer charge of the kit precursor. |
| `irt` | Numeric iRT value assigned by the kit, which may be negative. |

Include the kit peptide sequences in the upstream search database so the search can identify them. EasyPQP matches the reference by modified peptide sequence and precursor charge. For each mzML run, calibrant PSMs must be present in the idXML and pass the cohort PSM and peptide filters before EasyPQP can use them for alignment.

### Parameters

| Parameter | Required | Description |
| --- | --- | --- |
| `dataset_id` | Yes | Safe cohort name for the output directory and library filename. |
| `mzml_csv` | Yes | CSV of `sample_name`, `fraction_id`, and mzML path for each run. |
| `idxml_csv` | Yes | CSV of `sample_name` and merged idXML path for each sample. |
| `fractionated` | No | Enable multiple mzML fractions per sample and IDRipper splitting; default `false`. |
| `idxml_score_type` | No | Exact primary score type or hit metadata key to read; default `ProtLoom PEP`. |
| `easypqp_score_type` | No | Meaning of the selected score: `PEP` or `q-value`; default `PEP`. |
| `psm_tsv` | Yes | Cohort-level accepted PSM report. |
| `peptide_tsv` | Yes | Cohort-level accepted peptide and protein report. |
| `rt_reference` | No | Spike-in kit reference TSV for EasyPQP retention time calibration. |
| `output_dir` | Yes | Root output directory. |
| `save_intermediate_files` | No | Publish per-run pickle files; default `false`. |
| `work_dir` | No | Nextflow work directory. Use scratch space for large mzML runs. |
| `docker_image_easypqp` | No | EasyPQP image; default `ghcr.io/theboutroslab/easypqp:0.1.59`. |
| `docker_image_openms` | No | IDRipper image; default `ghcr.io/theboutroslab/openms-thirdparty:3.5.0`. |

## Pipeline steps

1. When `fractionated = true`, `split_idXML` runs IDRipper once per multi-fraction sample, then matches each split idXML to a fraction's mzML basename. Single-fraction samples bypass this step.
2. `set_EasyPQP_idXML_score` runs `SetIdXMLPrimaryScore.py` to set the primary score for every hit and write one scored idXML per run.
3. `split_idXML_by_rank` runs `SplitIdXMLByRank.py` to match the scored identifications against the cohort PSM report and write one file per approved DIA rank. Unranked runs pass through unchanged.
4. `convert_EasyPQP` passes all prepared idXMLs for one mzML together to a single `easypqp convert` call. The pickle filenames use the mzML basename, which EasyPQP uses to pair peaks with PSMs during library generation.
5. With `fractionated = true`, `library_EasyPQP` runs once per `fraction_id` with that fraction's `.psmpkl` and `.peakpkl` files across samples. Otherwise it runs once with all samples. Each call receives the cohort `--psmtsv` and `--peptidetsv` reports, whose PSM selection and protein labels EasyPQP uses instead of recalculating its own peptide and protein FDR.
6. `validate_EasyPQP_library` runs `ValidateEasyPQPLibrary.py` on each library. It checks every peptide against `peptide_tsv` and requires a nonempty `ProteinId`. Only libraries that pass are published as intermediates and passed to the final step.
7. With `fractionated = true`, `combine_FractionSpectralLibrary` appends `fraction_id` to every fragment row and concatenates the fraction libraries with one header. Otherwise it copies the EasyPQP TSV unchanged.

The workflow is shown in the [SVG schematic](docs/pipeline-flow.svg).

## Outputs

Results are written under `<output_dir>/generate-ProteomicSpectralLibrary-<version>/<dataset_id>/`.

| Output | Description |
| --- | --- |
| `output/EasyPQP/<dataset_id>_library.tsv` | Cohort spectral library; includes `fraction_id` when `fractionated = true`. |
| `output/EasyPQP/<dataset_id>_library.tsv.sha512` | SHA-512 checksum for the library. |
| `intermediate/EasyPQP/libraries/<fraction_id>/<dataset_id>_<fraction_id>_library.tsv` | Validated EasyPQP library for one fraction, or `all` for a pooled run. |
| `intermediate/EasyPQP/libraries/<fraction_id>/easypqp_*_reference_run.tsv` | Fraction-specific RT or ion-mobility reference run, when generated. |
| `intermediate/EasyPQP/libraries/<fraction_id>/easypqp_*_report.pdf` | Fraction-specific EasyPQP calibration report, when generated. |
| `output/EasyPQP/easypqp_*` | EasyPQP reference files and reports from an unfractionated run, when generated. |
| `intermediate/IDRipper/<sample_name>/split/*.idXML` | Fraction-specific idXMLs when `save_intermediate_files = true`. |
| `intermediate/EasyPQP/<sample_name>_<fraction_id>/<input_basename>_EasyPQP.idXML` | Scored idXML before rank filtering when `save_intermediate_files = true`. |
| `intermediate/EasyPQP/<sample_name>_<fraction_id>/<run>_rankN.idXML` | Approved DIA candidates at original rank N when `save_intermediate_files = true`. |
| `intermediate/EasyPQP/<sample_name>_<fraction_id>/*.pkl` | Per-fraction PSM and peak pickles when `save_intermediate_files = true`. |
| `log-*/process-log/` | Individual process logs, retained as ordinary files after a successful run. |
| `log-*/nextflow-log/` | Nextflow trace, report, timeline, and parameters. |

## Testing

The [EasyPQP integration test](test/README.md) builds a library from two E. coli samples with three fractions each. Copy `.env-template` to `.env` and set `TEST_DATA_DIR`, `NFT_CLUSTER` and `NFT_RUN_ROOT` for your environment. Set `EASYPQP_REPORT_DIR` when using re-exported reports with the original 2.4.3 test data.

```bash
python3 test/run-nftest.py test-integration-EasyPQP
```

## References and discussions

- [EasyPQP](https://github.com/grosenberger/easypqp)
- [Boutros Lab EasyPQP image](https://github.com/TheBoutrosLab/docker-EasyPQP)
- [Issue tracker](https://github.com/TheBoutrosLab/pipeline-generate-ProteomicSpectralLibrary/issues)
- [Contributors](https://github.com/TheBoutrosLab/pipeline-generate-ProteomicSpectralLibrary/graphs/contributors)

## License

The code in pipeline-generate-ProteomicSpectralLibrary is licensed under the
BSD 3-Clause License (`BSD-3-Clause`). See [LICENSE](LICENSE) for the terms.

Shared code and third-party tools retain their respective licenses.

Copyright (C) 2026 Sanford Burnham Prebys Medical Discovery Institute ("Boutros Lab")

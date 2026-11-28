> **Historical design note:** describes an earlier OPTIONAL-03b prototype. Superseded by `V1_1_MANDATORY_03B_AND_ASSEMBLY_RESOURCES.md` and the required six-stage v1.1.0 workflow.

> Historical pilot document: originally 03b was optional. In the updated v1.1.0 six-stage package, 03b is **required**. See `V1_1_MANDATORY_03B_AND_ASSEMBLY_RESOURCES.md`.

# ViroXplore-HPC v1.1.0 pilot – integrated specificity workflow

**Historical status:** This document records an earlier experimental implementation of competitive specificity assessment. The optional 03b configuration described below is obsolete and must not be used as an installation guide for v1.1.0. The released v1.1.0 workflow requires stage 03b.

The central configurator can enable the optional stage `03b` between viral discovery (`03`) and remapping (`04`). The master then submits `01 -> 02a -> 02b -> 03 -> 03b -> 04` as serial SLURM arrays with `afterok` dependencies. With `ENABLE_SPECIFICITY=no`, the former five-stage workflow is used.

## Configuration

Edit `ViroXplore-HPC_config.sh` before running it:

```bash
PROJECT_DIRECTORY=/absolute/path/to/test_project
SAMPLE_NAMES='("20565")'  # IMPORTANT: set this to the EXACT prefix of the FASTQ file(s)
HOST_GENOME=/absolute/path/to/your/existing/STAR_index
NUMBEROFSAMPLES=1
ARRAY=1
REFERENCE_ROOT=/absolute/path/to/your/existing/pipeline/references
SEQUENCING_MODE=PE  # or SE, according to the files in reads/
EXECUTION_MODE=native # initial HPC environment A pilot; container image integration requires testing
SLURM_PARTITION=YOUR_PARTITION
ENABLE_SPECIFICITY=yes
SPECIFICITY_VIRAL_DB=/absolute/path/to/reference_databases/viral_nr/viral_all_nr.dmnd
SPECIFICITY_CELLULAR_DB=/absolute/path/to/reference_databases/cellular/cellular_uniref50.dmnd
```

The existing mapping/RefSeq stage and discovery stage use `REFERENCE_ROOT`, independently of the stage 03b paths. Ensure all required references including RefSeq viral metadata are present under `REFERENCE_ROOT`. The `reads/` folder must contain `<SAMPLE>_R1.fastq.gz` and `<SAMPLE>_R2.fastq.gz` for PE, or `<SAMPLE>_R1.fastq.gz` for SE.

Then execute in the extracted `ViroXplore-HPC` directory:

```bash
bash ViroXplore-HPC_config.sh
bash ViroXplore-HPC_master.sh --dry-run
bash ViroXplore-HPC_master.sh
```

Do **not** run `sbatch ViroXplore-HPC_master.sh`: the master submits SLURM jobs itself. Track jobs with `squeue -u "$USER"` and inspect `pipeline_runs/submitted_*.tsv` and the stage logs. The config script checks the database paths before creating scripts; the master repeats preflight checks.

## Output

Stage 03b reads original Discovery outputs:

- `04_assembly/<SAMPLE>/finalviralhits.fasta`
- `05_discovery/<SAMPLE>_DMNDtable_viruses_final.xls` (TSV-compatible original 3a results)

It writes to `05b_specificity/<SAMPLE>/`, without modifying either input:

- `classification.tsv` and `summary.json`, raw `viral.tsv` and `cellular.tsv`
- `<SAMPLE>_DMNDtable_specificity_ALL.xlsx` + `.tsv`
- `<SAMPLE>_DMNDtable_specificity_KEEP.xlsx` + `.tsv`
- `<SAMPLE>_DMNDtable_specificity_REVIEW.xlsx` + `.tsv`
- `<SAMPLE>_DMNDtable_specificity_EXCLUDE.xlsx` + `.tsv`
- `KEEP.fasta`, `REVIEW.fasta`, `EXCLUDE.fasta`; original `finalviralhits.fasta` remains the complete sequence set

All Excel files retain original Discovery 3a columns and add classification/bitscore information. Very long sequences can be truncated by Excel's 32,767-character cell limit; FASTA/TSV are complete. Do not use the category `EXCLUDE` as proof a contig is nonviral; the classification is exploratory and preserves all sequences. The downstream remapping stage remains **unchanged** and continues to use the original `finalviralhits.fasta`, not `KEEP.fasta`.

## Validation

The configuration program and master `--dry-run` passed local tests with specificity enabled and disabled. The CDV sample export passed complete ID/sequence concordance checks and generated valid `.xlsx` files for ALL/KEEP/REVIEW/EXCLUDE (421 queries: 22/38/361). This statement applied to the historical pilot only. The subsequent mandatory six-stage v1.1.0 workflow was successfully executed in PE and SE modes in two independent SLURM-based HPC environments. See `V1_1_MANDATORY_03B_AND_ASSEMBLY_RESOURCES.md` for the updated validation status.

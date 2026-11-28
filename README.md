# ViroXplore-HPC

**Version 1.1.0 — source release candidate** · [Previous published release v1.0.0](https://github.com/Seuberlich/ViroXplore-HPC/releases/tag/v1.0.0) · [DOI for v1.0.0](https://doi.org/10.5281/zenodo.24051799)

**An HPC-oriented, SLURM-managed workflow for virus discovery from high-throughput sequencing (HTS) data.**

ViroXplore-HPC supports paired-end (PE) and single-end (SE) FASTQ data and combines quality control, trimming, host-read removal, *de novo* assembly, nucleotide-reference mapping, protein similarity searches, taxonomy-based hit review, competitive viral-versus-cellular specificity assessment, and remapping/coverage visualization. The master submits six stages with SLURM dependencies. Execution is available through Apptainer or a locally configured native software environment.

**Public demonstration dataset:** [F17 dataset, Zenodo DOI 10.5281/zenodo.24083933](https://doi.org/10.5281/zenodo.24083933) · [PE/SE setup, checksums and expected results](examples/F17/README.md). The dataset contains one million PE read pairs and a derived two-million-read SE test file.

**Important — library-specific trimming:** The stage-01 `fastp` parameters were configured for Lexogen CORALL Total RNA libraries in the validation runs. Review and adjust them for other library preparations before using the pipeline. See [library-specific trimming guidance](docs/LIBRARY_SPECIFIC_TRIMMING.md).

## What's new in v1.1.0

- A mandatory **03b competitive specificity stage** compares viral candidate matches against a cellular protein reference database. Candidates are assigned to KEEP, REVIEW, or EXCLUDE categories; non-KEEP records remain available for inspection. Classification supports prioritization and does not alone establish infection or host range.
- The discovery stage is now called **03a**, followed by 03b, so the workflow has **six** stages: `01 → 02a → 02b → 03a → 03b → 04`.
- Configurable per-sample assembly resources (`ASSEMBLY_CPUS`, `ASSEMBLY_MEMORY_GB`, `ASSEMBLY_TIME`) and explicit paths to the viral and cellular specificity databases.
- A portable Apptainer stage runner that binds configured project, host-index and reference-database paths instead of assuming site-specific filesystem locations.
- Updated workflow helpers for candidate classification, candidate splitting and spreadsheet export, and a reference-database setup workflow under [`extras/database_builder/`](extras/database_builder/README.md).

## Input FASTQ naming conventions

Place gzip-compressed FASTQ files in `<PROJECT_DIRECTORY>/reads/`:

| Sequencing mode | Required files for sample `SAMPLE` |
| --- | --- |
| Paired-end (PE) | `SAMPLE_R1.fastq.gz` and `SAMPLE_R2.fastq.gz` |
| Single-end (SE) | `SAMPLE_R1.fastq.gz` |

Both PE mates must share a sample prefix. In SE mode a corresponding R2 file is ignored with a warning. The master checks the presence and nonempty size of required input files; this is **not** a check of complete FASTQ integrity or mate synchrony. See [installation guidance](docs/INSTALLATION.md).

**F17 example:** Rename or copy the archived `F17_RNA_1Mio_SE.fastq.gz` to `F17_RNA_1Mio_SE_R1.fastq.gz` before running it in SE mode; see [F17 instructions](examples/F17/README.md).

## Pipeline stages

| Stage | Function | Principal software / references |
| --- | --- | --- |
| 01 | Read QC, trimming and host-read removal | FastQC, fastp, STAR |
| 02a | *De novo* assembly | SPAdes, SeqKit |
| 02b | Mapping to viral nucleotide references, annotation and plots | Bowtie2, SAMtools, offline RefSeq metadata, R |
| 03a | Viral protein search and taxonomy-based candidate review | DIAMOND, Python, viral nr |
| 03b | **Mandatory** competitive specificity analysis and candidate prioritization | Viral and cellular DIAMOND databases, Python |
| 04 | Remapping of selected viral candidates and coverage plots | Bowtie2, SAMtools, BEDTools, R |

Stages 02a and 02b each use non-host reads from stage 01. The master submits all six stages serially with SLURM `afterok` dependencies. Successful SLURM exit codes do not replace checking output files and biological plausibility.

## Requirements and portability

- Linux HPC with SLURM and Bash; `sbatch` must be available for submission.
- Python 3.9 or later is recommended for configuration, testing and supporting scripts. Use a compatible Python environment or module for the selected deployment.
- **Apptainer mode:** an Apptainer image providing the required analysis software. The batch runner mounts the existing project and reference locations and runs inside a SLURM allocation. An image rebuilt specifically for v1.1.0 has **not** been established as separately PE/SE-validated by this source release.
- **Native mode:** bioinformatics executables available on `PATH` or provided through locally configured environment modules. Module names are site-dependent; users must configure and verify them before running analyses.
- A STAR host-genome index; RefSeq viral reference files and offline SQLite metadata; a viral nr DIAMOND database; and a **cellular** DIAMOND database for mandatory stage 03b.
- Sufficient CPU, memory and storage resources, with access to downloads when constructing references. Reference files, sequence databases, host genomes and reads are **not bundled**.

Container build instructions and smoke tests: [container/README.md](container/README.md). Reference setup and requirements: [database-builder README](extras/database_builder/README.md) and [software requirements](docs/SOFTWARE_REQUIREMENTS.md).

## Quick start

From the repository root, configure paths and execution settings in `ViroXplore-HPC_config.sh`, including `PROJECT_DIRECTORY`, `SAMPLE_NAMES`, `SEQUENCING_MODE` (`PE` or `SE`), `HOST_GENOME`, `REFERENCE_ROOT`, `SLURM_PARTITION`, `EXECUTION_MODE`, `CONTAINER_IMAGE` (for Apptainer), `SPECIFICITY_VIRAL_DB` and `SPECIFICITY_CELLULAR_DB`.

```bash
# Edit settings for your own HPC system and reference databases.
nano ViroXplore-HPC_config.sh

# Create six stage scripts for the selected PE or SE mode.
bash ViroXplore-HPC_config.sh

# Check inputs and intended submissions without launching jobs.
bash ViroXplore-HPC_master.sh --dry-run

# Submit the dependency-managed pipeline.
bash ViroXplore-HPC_master.sh

# Monitor submitted jobs.
squeue -u "$USER"
```

Five generated scripts are PE- or SE-specific and one (`03b`) is shared. Individual configured stages may also be submitted with `sbatch`, assuming their upstream inputs are available. The master records submissions under `pipeline_runs/`. Consult [installation](docs/INSTALLATION.md) for configuration details, output locations and preflight checks.

## Reference-database preparation

The repository includes an optional reference-database workflow under [`extras/database_builder/`](extras/database_builder/README.md), including [`setup_references.sh`](extras/database_builder/setup_references.sh), a generic SLURM wrapper [`run_reference_setup.sbatch`](extras/database_builder/run_reference_setup.sbatch), and [`run_offline_refseq_metadata.sbatch`](extras/database_builder/run_offline_refseq_metadata.sbatch). Specify `REFERENCE_ROOT` and a suitable SLURM partition locally; adapt optional software-module settings to the destination environment.

The viral nr database uses viral taxonomy to create a physical DIAMOND subset. Prokaryotic viruses can be present in the underlying search database and addressed during taxonomic classification; this should not be interpreted as an experimentally established host range. The cellular database required for stage 03b is a separate reference. Verify its existence and compatibility before configuration. Record database versions, snapshots and checksums for reproducibility. See [reference-database documentation](docs/REFERENCE_DATABASES.md).

Building full databases from fresh downloads can require substantial storage and runtime. A complete fresh-download, end-to-end build of every reference is **not claimed as validated** by this release.

## Validation and limitations

The v1.1.0 workflow was evaluated with PE and SE test inputs in **two independent SLURM-based HPC environments**, including the required 03b stage. The principal viral targets were recovered consistently across the tested deployments. The corresponding workflow source and unit/integration tests passed **20/20 automated tests** during release preparation. Minor differences in total candidate counts were observed between environments; the outputs were not universally identical.

These observations support execution and target-specific reproducibility under the tested conditions. They do **not** establish diagnostic sensitivity or specificity, clinical validity, exhaustive cross-cluster portability, or bit-for-bit reproducibility of rebuilt images. In particular, existing successful tests must not be presented as validation of a **newly rebuilt v1.1.0 Apptainer image** unless that image undergoes its own PE/SE testing. Details of the new specificity workflow are in [mandatory stage 03b and assembly resources](docs/V1_1_MANDATORY_03B_AND_ASSEMBLY_RESOURCES.md) and the [specificity pilot](docs/V1_1_SPECIFICITY_PILOT.md).

### Earlier v1.0.0 evidence

The previous release and its container were evaluated with PE and SE inputs, including RefSeq annotations and coverage plots. Earlier cross-environment validation found 42 retained RefSeq accessions in PE mode and 40 in SE mode and recovered three viral genome segments with greater than 99.3% reference coverage in every tested run. Some additional protein-based candidates showed incomplete concordance. These results belong to the **earlier workflow** and should not be conflated with the newly introduced 03b classification.

See the historical [v1.0.0 image validation](docs/V1_CONTAINER_PE_SE_VALIDATION.md), [cross-environment validation](docs/CROSS_HPC_VALIDATION.md) and [release checksums](docs/RELEASE_CHECKSUMS.md). Historical documentation is retained for provenance; older reports may use legacy stage names and refer to the previous five-stage pipeline.

## Authors, citation and license

**Authors:** Michel C. Koch and Torsten Seuberlich. **Affiliation:** Division of Neurological Sciences, Vetsuisse Faculty, University of Bern, Bern, Switzerland. See [`AUTHORS.md`](AUTHORS.md) and [`CITATION.cff`](CITATION.cff).

The repository is distributed under the [BSD 3-Clause License](LICENSE), subject to confirmation that any reused code has appropriate distribution rights. Third-party tools, databases and their licenses are separate; they are not bundled. See [third-party code information](docs/THIRD_PARTY_CODE.md) and the [pre-publication checklist](docs/PRE_PUBLICATION_CHECKLIST.md).

**Release citation:** The DOI and link above identify the **published v1.0.0 release**. Do not cite them as a version-specific v1.1.0 DOI. Add the v1.1.0 GitHub release link and any new archive DOI only after publication.

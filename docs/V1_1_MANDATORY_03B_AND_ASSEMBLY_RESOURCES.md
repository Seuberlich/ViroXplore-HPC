# ViroXplore-HPC v1.1.0 — six-stage workflow and validation

This pilot provides **01 → 02a → 02b → 03a → 03b → 04** in both SE and PE modes.
Stage **03b is required**, not optional. Stage 03a is renamed from the previous `03` stage; its established result file locations remain unchanged for compatibility. Stage 04 retains its existing behavior (read remapping on the original discovery candidates), while the KEEP Excel/FASTA are the prioritized results from 03b. Changing stage 04 to consume only KEEP is not part of this update.

The 02a defaults are 16 CPUs per task, 250 GB RAM, and 96 hours. Configure them using `ASSEMBLY_CPUS`, `ASSEMBLY_MEMORY_GB`, and `ASSEMBLY_TIME` in `ViroXplore-HPC_config.sh`. One array element runs one sample and requests `--ntasks=1 --cpus-per-task=16` by default. SPAdes uses `SLURM_CPUS_PER_TASK` directly. SLURM request and SPAdes `-m` both use the configured memory amount.

After installing the package in a **new directory**, set all paths, sample names, and PE/SE mode in the configurator. Run:

```bash
bash ViroXplore-HPC_config.sh
bash ViroXplore-HPC_master.sh --dry-run
bash ViroXplore-HPC_master.sh
```

**Do not launch the master using sbatch.** The master submits all six jobs. The source discovery still calls the stage file `03a_*` but writes under the established `05_discovery/` folder. The required specificity step creates Excel workbooks and separate FASTA categories under `05b_specificity/`.

**Existing project caution**: regenerating the configuration changes the script manifest and stages. Do not re-run the complete master over an already completed sample unless deliberately re-analysing it. To retain prior results, choose a new project directory or a new sample name. Existing 03 wrappers and old scripts are archived by the configurator when recognized; `.pipeline_configuration.json` is regenerated.

## Validation status

The mandatory six-stage workflow (`01 → 02a → 02b → 03a → 03b → 04`)
was successfully executed in both paired-end (PE) and single-end (SE)
modes in two independent SLURM-based HPC environments.

All six stages completed successfully in both modes. The principal
viral targets were recovered consistently across the two environments.
For the F17 dataset, three principal viral contigs showed identical
nucleotide sequences between environments within each sequencing mode.

The total number of discovery candidates differed slightly between
environments. Therefore, the results demonstrate reproducibility of
the principal viral findings under the tested conditions, but not
bit-for-bit identity of the complete analytical output.

The automated test suite passed 20 of 20 tests during release
preparation.

These results support workflow execution and target-specific
reproducibility. They do not establish diagnostic sensitivity,
diagnostic specificity, clinical validity, or universal portability.

A newly rebuilt v1.1.0 Apptainer image requires its own smoke test
and PE/SE execution validation before being described as validated.

The previously published v1.0.0 release remains unchanged.

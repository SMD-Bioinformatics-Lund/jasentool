# Clinical-Genomics-Lund/jasentool: Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/)
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- `rerun-software --tool tbprofiler` re-runs TB-Profiler on the reads in a JASEN samplesheet with JASEN's arguments and output names. `--db` takes a TB-Profiler 6 database prefix or a TB-Profiler 7 database directory.
- `compare-results --baseline-dir` compares two TB runs instead of a run and Bonsai: per sample and drug, the variants in WHO groups 1, 2 and 3 that change group, appear or disappear, and the drug calls that change, including the resistance levels from TB-Profiler 7. It reads TB-Profiler 6 and 7 results.
- `compare-results --input-dir` can be a directory of `<sample_id>_tbprofiler.json` files, as `rerun-software --tool tbprofiler` writes.

### Fixed

- `compare-results` reads the database version from TB-Profiler 7 results, where the date is under `date` and the commit can be empty.

### Changed

## [1.4.0]

### Added

- `convert-yaml` converts the Bonsai YAML from JASEN 1.1.0–1.2.0 into the `create-yaml` manifest format, filing the `kraken` key (Bracken's `_bracken.out`) as a `bracken` result and leaving out the tbdb BED tracks, ShigaPass results and the reference genome files (`ref_genome_sequence`, `ref_genome_annotation`), which Bonsai doesn't use. The reference genome's assembly accession (`reference_genome_accession`) is taken from the FASTA's name, e.g. `GCF_000012045.1.fasta`, unless `--reference-genome-accession` is given. Tool versions come from `--versions` or the JASEN release (from the YAML's `nextflow_run_info`, or `--jasen-version`), and `--replace-prefix OLD=NEW` rewrites paths for results that have moved. It fails if a field or tool version that bonsai-prp and `format-cdm` require is missing.
- `jasentool_cronjob.sh` converts each new `<sample_id>_bonsai.yaml.done` under `/fs1/results/cron/jasen/<assay>/` (`BONSAI_YAML_DIR`) with `convert-yaml`, filling tool versions from the sample's JASEN release, and writes the manifest to `/data/bnf/dev/ryan/jobs/manifests/<assay>/<sample_id>.yaml` (`MANIFEST_DIR`).
- `compare-results` compares a JASEN TB run's tb-profiler results with a Bonsai v2 (2.1.x) database: lineage, number of variants, which variants are called and the tbdb database, written to `<prefix>_summary.csv` and `<prefix>_differences.csv`.
- `compare-distances` writes `*_schema_summary.tsv` with each file's sample and loci counts, and lists sample pairs whose distances differ by at least `--large-diff` (default 200) in `*_large_diffs.tsv`, counted per sample in `*_per_sample_diff.tsv`, to spot samples run on the wrong reads.
- `rerun-software --tool {chewbbaca,amrfinder,resfinder,shigatyper}` re-runs a JASEN tool on backed-up inputs with JASEN's arguments and output names. It replaces `rerun-chewbbaca`, which remains as a hidden alias for `rerun-software --tool chewbbaca` (`--masked-assemblies` is now `-i`, `--schema-dir` is `--db`, `--chewie-bin` is `--bin` and `--profile-filter` is `--profile`). Unlike in 1.3.0, its CSV needs a `sample_id` or `id` column, a sample listed twice is run once, on its first row, and an assembly listed for two samples isn't de-duplicated. For the per-sample tools, sample IDs that are paths (containing `/`, or `.` or `..`) are skipped, so a sample's work directory can't be outside `<output-dir>/work/`.
- `check-backup` writes `<stem>_assemblies.csv`, listing each sample's unmasked assembly for `rerun-software --tool amrfinder`.
- `identify-missing --compare-bonsai` compares cgviz QC-approved samples with a Bonsai database (`--bonsai-db-name`, default `bonsai`), listing approved samples missing from Bonsai or present only from another sequencing run, and Bonsai samples from the wrong run, not approved, or not in cgviz.
- `identify-missing --cgviz-address` sets the cgviz MongoDB host.
- `rebuild-manifests` can fill missing tool and database versions for JASEN 0.8.0 and 0.9.0 samples.
- `rebuild-manifests --tool-version TOOL=VERSION` records that version for a tool in every manifest, replacing the backup tree's version and the release fallback, e.g. after `rerun-software`.

### Fixed

- `format-cdm` accepts run metadata from JASEN 1.1.0–1.3.0 whose `release_life_cycle` is `diagnostic`, reading it as `production` like bonsai-prp 2.0.0.
- `check-backup` no longer fails JASEN 0.8.0/0.9.0 samples for a missing ska index (first made in 1.0.0), E. coli samples from before 1.4.0 for a missing shigatyper result (they ran shigapass), or 1.2.0+ samples for a missing `<sample_id>_bonsai.yaml` (the manifest is `<sample_id>.yaml` from 1.2.0); 1.4.0+ samples are no longer expected to have `<sample_id>_result.json`.
- `rebuild-manifests` uses the annotated delly VCF for TB manifests, as JASEN does, so the variant track is found under `--symlink-dir`.

### Changed

- jasentool starts in about 0.07 s instead of about 1 s (4 s on a cold start): each subcommand loads only its own module's dependencies, so `--version`, `create-yaml` and `count-reads` no longer load pandas, matplotlib, seaborn, Biopython, pymongo and pydantic.
- `rebuild-manifests` fails a sample that lacks a required manifest input made by its JASEN release (a required output, the run metadata, or any one of the profile's VCF sources): no manifest or versions file is written for it, and its missing outputs are listed in `rebuild_manifests_failed.csv` in the output directory. Previously a manifest was written with the missing fields left out.
- `check-backup` and `rebuild-manifests` check each sample only for outputs its JASEN release made, read from the sample's `analysis_meta.json`; `jasentool/config.py` records the first and last release that made each output. `check-backup` adds a `jasen_release` column, and its stats count each output only over the samples whose release made it.
- The reference-aligned BAM and its index (`bwa_mem_ref`, `samtools_index_ref`) are required for every non-TB profile with a reference genome, like the other sample-specific IGV data (the VCF and TB's tbprofiler BAM).
- Outputs shared across profiles are required (gambitcore from JASEN 1.1.0, samtools coverage from 1.2.0, samtools stats and bedcov from 1.4.0, postalignqc up to 1.3.0); species-specific typing (serotypefinder, shigatyper, emmtyper, along with sccmec, spatyper and kleborate) is optional. TB's tools stay required.
- Removed the unused `Database.insert`, so jasentool has no way to write to MongoDB; a test now fails if a write call is added.
- Removed the unused `fohm.py` module, and the validation notebooks that were installed into the environment's `notebooks/` directory.
- The docs list which Bonsai version each Bonsai-reading subcommand supports (v2, 2.1.x) and that all of them only read.
- The docs explain how to find the URI of a Bonsai v2 MongoDB running in Docker, and how to check it finds samples.
- `check-backup`, `rebuild-manifests`, `identify-missing --compare-bonsai` and `compare-results` stop with an error naming the address and database when the Bonsai collection doesn't exist there or the lookup finds no samples, instead of reporting every sample as missing.
- `rebuild-manifests` fills missing tool versions from the JASEN release in each sample's `analysis_meta.json`; `--jasen-version` now overrides it.
- `rebuild-manifests` skips samples whose `<sample_id>_bonsai.yaml` is already in `--output-dir`; `--force` overwrites them.
- `identify-missing --db-name`/`--db-collection` are renamed `--cgviz-db-name`/`--cgviz-db-collection` and default to `cgviz`/`sample`; the old names still work.
- Packaging: setuptools is declared as the build backend instead of a runtime dependency, `wheel` is no longer a dependency, and the project URLs point to SMD-Bioinformatics-Lund/jasentool.

## [1.3.0]

### Added

- `format-cdm` subcommand — builds a CDM input file from a JASEN sample manifest (as produced by `create-yaml`). Ports `postalignqc`/`quast`/`gambitcore`/`chewbbaca` parsing and CDM record formatting from bonsai-prp as a self-contained `jasentool.cdm` module, with no dependency on bonsai-libs or bonsai-prp.
- `compare-distances` gained `--min-mean-distance`/`--max-mean-distance` flags that write an extra Bland-Altman plot (`*_bland_altman_mean_<lo>-<hi>.png`) zoomed to a clinically relevant mean-distance window, alongside the full-range plot. The bias and ±1.96 SD reference lines stay computed over all pairs; the zoom rescales the y-axis to the visible points.
- `rebuild-manifests` subcommand — rebuilds Bonsai manifest YAMLs (and their merged versions.yml) from the backup tree, with `--jasen-version` filling in versions for missing or malformed `_versions.yml` files from that JASEN release's pinned containers (1.0.0–1.3.0).
- `create-yaml` and `rebuild-manifests` take `--reference-genome-accession`.
- `create-yaml` records database versions as `database_info`, read from `--database-info` meta files and filled from `--jasen-version`'s pinned versions.
- `rebuild-manifests --symlink-dir` takes the BAM, BAI, VCF, sourmash signature and SKA index from the JASEN symlink tree.
- `rebuild-manifests` picks up bracken, the bwa BAM/BAI, samtools alignment QC and legacy postalignqc outputs.
- `staphylococcus` and `klebsiella` profiles.

### Fixed

- `download-bigsdb` session-token refresh no longer crashes with newer `requests` versions, and a refreshed token is reused across locus downloads instead of being requested per locus.
- `download-bigsdb --download-scheme` now errors clearly when `--url` is not a scheme route.
- `jasentool_cronjob.sh` now uses the current `reformat-csv` option names (`--csv-file`, `--sh-file`, `--remote-dir`, `--auto-start`, `--alter-sample-id`).
- `rebuild-manifests` replaces empty or name-only tool versions, such as gambitcore's, with the release fallback.
- `rebuild-manifests` no longer drops kleborate outputs.
- `create-yaml` also replaces empty or name-only tool versions with the release fallback.
- `create-yaml` writes the kleborate hAMRonization output as `hAMRonization`, the name Bonsai parses it under.
- `create-yaml` leaves plasmidfinder outputs out of the manifest, as Bonsai cannot parse them yet.

### Changed

- `create-yaml` `--kraken` now records the kraken report as software `kraken`; the new `--bracken` records the bracken output as software `bracken`
- `download-bigsdb --setup` skips the interactive OAuth setup if an access token is already saved.
- `create-yaml --software-info` is renamed `--database-info`.
- `rebuild-manifests` sets each manifest's groups to the profile's species, plus any Bonsai groups.
- S. pyogenes now expects the alignment QC outputs.

## [1.2.0]

### Added

 - `check-backup` subcommand — cross-checks Bonsai samples against the on-disk backup storage tree per JASEN profile. Emits a per-sample summary, a per-missing-file detail CSV, and a per-output stats CSV.
 - `--check-orphans` flag on `check-backup` — reverse check that lists backup files which don't match any expected sample × output.
 - `-v`/`--verbose` flag on `reformat-csv` and `create-blacklist`.
 - `<stem>_review.csv` from `check-backup` — flags Bonsai samples where `sample_name == sample_id` and detects duplicates by `sample_id` or `sample_name`.
 - `<stem>_masked_assemblies.csv` from `check-backup` — lists backed-up masked FASTA assemblies per Bonsai sample (filtered to `sample_name != sample_id`), the exact input JASEN's chewBBACA step originally consumed.
 - `rerun-chewbbaca` subcommand — consumes `<stem>_masked_assemblies.csv`, writes a batch-input list, runs `chewie AlleleCall` in one batch. Useful after a chewBBACA schema or version update.
 - `<stem>_group_orphans.csv` from `check-backup` — flags `sample_id`s referenced in `sample_group.included_samples` that don't exist in the `sample` collection. New `--db-collection-groups` option (default `sample_group`) selects the group collection.
 - `--versions` arg to `create-yaml` to enrich `analysis_result` entries with `software_version` from a concatenated versions YAML
 - `concatenated_versions.yml` fixture with versions for all supported tools

### Fixed

 - `--address`/`--uri` now actually overrides the MongoDB URI for `find` and `validate-pipelines` (previously accepted but ignored).
 - Capped `pymongo<4` so jasentool can talk to older MongoDB servers (≥ 2.6).

### Changed

 - Log records now go to stdout instead of stderr — redirect with `> log.txt` to persist.
 - Removed `--postalnqc` arg from `create-yaml`; replaced by `--samtools-stats` and `--samtools-bedcov`
 - Restructured `create-yaml` output to updated manifest format: analysis tools grouped under `analysis_result` list, `sourmash_signature` and `ska_index` moved to `index_artifacts`
 - Output YAML key order now matches the manifest spec (`sample_id`, `sample_name`, `lims_id`, `groups`, …, `igv_annotations`, `analysis_result`, `index_artifacts`)

## [1.1.0]

### Added

 - `minority-report` subcommand — computes minority base frequency distribution from a pre-computed `samtools mpileup` file (`.mpileup` or `.mpileup.gz`), with optional blacklist filtering
 - `create-blacklist` subcommand — runs mpileup and minority base distribution across a set of BAM files, then aggregates per-position frequencies to produce a minority variant blacklist TSV
 - `--plasmidfinder`, `--plasmidfinder-genome-hits`, `--plasmidfinder-plasmid-seqs` flags in `create-yaml` — emit PlasmidFinder result + the `Hit_in_genome_seq.fsa` and `Plasmid_seqs.fsa` paths
 - `--shigatyper` flag in `create-yaml` — emits ShigaTyper result path under the `shigatyper` key (#47)
 - `--samtools-stats` and `--samtools-bedcov` flags in `create-yaml` — mutually exclusive with `--postalnqc`

### Fixed

### Changed

## [1.0.0]

### Added

 - Added `plot.py` for all plotting functions
 - Added plotting of `n_missing_loci` barplot
 - `post-align-qc` subcommand — computes post-alignment QC metrics from a BAM file
 - `count-reads` subcommand — counts reads from FASTQ file(s), outputs JSON
 - Added readthedocs
 - Added pytesting
 - Added `Dockerfile`
 - Added `download-ncbi` subcommand — downloads genome FASTA and GFF from NCBI Datasets v2 API
 - Added `download-bigsdb` subcommand — downloads cgMLST scheme alleles from PubMLST / BIGSdb Pasteur via OAuth1
 - Added `concatenate-files` subcommand — merges multiple YAML files (e.g. `versions.yml`) into one output YAML
 - Added `create-yaml` subcommand — creates a YAML input file for Bonsai upload from sample metadata and analysis result paths
 - Added GA workflows for publishing to dockerhub and pypi
 - Added pytest for `download-ncbi` subcommand
 - Added conda `environment.yml` for installation
 - Added `annotate-delly` subcommand — annotates Delly structural-variant VCFs with gene symbols and locus tags from a tabix-indexed BED file
 - Added pytests for `post-align-qc` and `count-reads` subcommands using simulated S. aureus fixture data
 - Added S. aureus simulated FASTQ and BAM fixtures (`saureus_sim_R1.fastq.gz`, `saureus_sim_R2.fastq.gz`, `saureus_test_1.bam`) for testing

### Fixed

 - Fixed cronjob bugs
 - Fixed cronjob missing execution
 - Fixed parsing of jasen `.json` files

### Changed

 - Changed cronjob to use environmental variables
 - Changed default `--remote_hostname`
 - `missing` → `identify-missing`
 - `convert` → `transform-file-format`
 - `fix` → `reformat-csv`
 - `converge` → `converge-catalogues`
 - All subcommand argument names changed from underscore style (`--db_name`) to hyphen style (`--db-name`)
 - Removed `insert` subcommand
 - Change sambamba for pysam
 - Removed picard hs metrics and `--reference` arg
 - `download_ncbi.py` → `ncbi.py` (class `DownloadNcbi` → `NCBI`), `download_bigsdb.py` → `bigsdb.py` (class `DownloadBigsdb` → `BIGSdb`) — renamed to match module naming convention
 - Removed `download-krakendb` subcommand; Kraken2 DB building is now documented as a Singularity workflow in `docs/usage.md`
 - `Utils.download_and_save_file` upgraded with exponential-backoff retry logic (`max_retries` parameter); `Utils.unzip` now returns bool and handles corrupt archives
 - `count-reads`: now reads in binary chunks and counts newlines instead of iterating line-by-line in text mode to reduce overhead
 - `annotate-delly`: VCF and TabixFile handles now explicitly closed; writer wrapped in try/finally; tabix index existence validated before opening BED file

## [0.2.0]

### Added

 - Added tb validation notebook
 - Added output csv for failed validation samples
 - Added differential matrix for validation
 - Added saureus validation notebook
 - Added `--generate_matrix` argument to cli
 - Added `alter_sample_id` filter
 - Added summed differential matrix
 - Added mean coverage plot
 - Added jitter to mean coverage boxplot

### Fixed

 - Fixed `pyproject.toml` setuptools bug
 - Fixed cgmlst comparison and plots
 - Fixed `fix` subarg
 - Fixed TN/TP/FN/FP plots

### Changed

 - Changed id format for fix and missing
 - Changed matrix to boxplot, jitter, and annotate

## [0.1.0] - 2024-05-22

### Added

 - `find` — query samples from MongoDB
 - `insert` — insert JSON results into MongoDB
 - `validate` — compare pipeline outputs against MongoDB records
 - `missing` — identify samples absent from JASEN results directory
 - `convert` — convert cgMLST target TSV to BED format
 - `fix` — reformat BJORN CSV/SH files for JASEN
 - `converge` — merge WHO, TBdb, and FoHM TB mutation catalogues
 - `qc` — compute post-alignment QC from BAM
 - Pylint GitHub Actions workflow
 - `pyproject.toml` replacing `setup.py`
 - `sequencing_run` and `clarity_sample_id` fields in outputs

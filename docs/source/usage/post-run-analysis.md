# Post-run analysis

Subcommands for querying and analysing results after JASEN runs.

## Bonsai compatibility

jasentool only reads from Bonsai's MongoDB: no subcommand inserts, updates or deletes anything, in Bonsai or in cgviz. To be certain of that on your side, connect with a MongoDB user that has only the `read` role.

| Subcommand | Bonsai version | Reads |
|------------|----------------|-------|
| `check-backup` | v2 (2.1.0, 2.1.0-patch1, 2.1.1) | `sample` (`sample_id`, `sample_name`, `lims_id`, `pipeline.analysis_profile`) and `sample_group` (`name`, `included_samples`) |
| `rebuild-manifests` | v2, for the sample lookup (none with `--no-bonsai`) | the same as `check-backup` |
| `identify-missing --compare-bonsai` | v2 | `sample` (`sample_id`, `sample_name`, `lims_id`, `pipeline.analysis_profile`, `sequencing.run_id`) |
| `compare-results` | v2 (none with `--baseline-dir`) | `sample` (`sample_id`, `typing_result`, `element_type_result`, `pipeline.softwares`) |

Bonsai v3 isn't supported by any of them: its samples have no `pipeline.analysis_profile` and its groups no `included_samples`, so the lookups find nothing. The manifests `create-yaml` and `rebuild-manifests` write are in the bonsai-prp 2.0.0 format, which bonsai-prp uploads to Bonsai v3; jasentool itself never uploads them.

### Connecting to Bonsai

Each of these subcommands takes the address of Bonsai's MongoDB as a MongoDB URI: `--address`/`--uri` for `check-backup`, `rebuild-manifests` and `compare-results`, and `--bonsai-address`/`--bonsai-uri` for `identify-missing --compare-bonsai`. The default, `mongodb://localhost:27017/`, is usually wrong for Bonsai v2, which runs MongoDB in its own Docker container. If the database or collection isn't at that address, or the lookup finds no samples, the subcommand stops with an error naming the address (password hidden) and database it read.

On the Bonsai host, find the MongoDB container's name, then its IP address:

```bash
docker ps --filter name=mongodb --format '{{.Names}}'
docker inspect -f '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}' bonsai-prod_mongodb_1
```

Pass that IP as the URI, e.g. `--address mongodb://172.18.0.3:27017/`. Use a read-only user by adding its credentials, e.g. `mongodb://<user>:<password>@172.18.0.3:27017/?authSource=bonsai`.

- The container name comes from the Docker Compose project (`bonsai-prod` here), so it may differ on your host.
- The container IP is only reachable from the Docker host, and it can change when the container is recreated, so look it up again after Bonsai is redeployed.
- If the container publishes MongoDB's port on the host, `docker port bonsai-prod_mongodb_1 27017` prints it; that host and port work too, including from other machines the firewall allows.

To check the URI and database name before a run, count the samples it finds:

```bash
mongosh mongodb://172.18.0.3:27017/bonsai --quiet --eval 'db.sample.countDocuments()'
```

A count of `0` means the URI, `--db-name` (default `bonsai`) or collection (default `sample`) is wrong.

## find

```
jasentool find --query <QUERY> [--query ...] --db-name <DB> --db-collection <COLLECTION>
               (--output-file <FILE> | --output-dir <DIR>)
               [--address <URI>] [--prefix <PREFIX>] [--combined-output]
```

| Argument | Required | Default | Description |
|----------|----------|---------|-------------|
| `-q`/`--query` | Yes | — | One or more sample queries |
| `--db-name` | Yes | — | MongoDB database name |
| `--db-collection` | Yes | — | MongoDB collection name |
| `--output-file`/`--output-dir` | Yes (one) | — | Output file or directory |
| `--address`/`--uri` | No | `mongodb://localhost:27017/` | MongoDB host address |
| `--prefix` | No | `jasentool_results_` | Prefix for output files |
| `--combined-output` | No | False | Combine all outputs into one file |

**Example**

```bash
jasentool find \
  --query MySample \
  --db-name mydb \
  --db-collection samples \
  --output-file results.json
```

## identify-missing

```
jasentool identify-missing --output-file <FILE>
                            [--cgviz-db-name <DB>] [--cgviz-db-collection <COLLECTION>]
                            [-i <FILE> [...]]
                            [--analysis-dir <DIR>] [--restore-dir <DIR>] [--restore-file <FILE>]
                            [--missing-log <FILE>] [--assay <ASSAY>] [--platform <PLATFORM>]
                            [--sample-sheet] [--alter-sample-id] [--cgviz-address <URI>]
                            [--compare-bonsai] [--bonsai-db-name <DB>] [--bonsai-db-collection <COLLECTION>]
                            [--bonsai-address <URI>] [--bonsai-profile <PROFILE>]
```

| Argument | Required | Default | Description |
|----------|----------|---------|-------------|
| `-o`/`--output-file` | Yes | — | Output file path |
| `--cgviz-db-name` (alias `--db-name`) | No | `cgviz` | cgviz MongoDB database name |
| `--cgviz-db-collection` (alias `--db-collection`) | No | `sample` | cgviz MongoDB collection name |
| `-i`/`--input-file` | No | — | Input filepath(s) |
| `--analysis-dir` | No | — | Analysis results directory containing JASEN results |
| `--restore-dir` | No | `/fs2/seqdata/restored` | Directory for restored spring files |
| `--restore-file` | No | — | Output bash shell script (.sh) |
| `--missing-log` | No | `missing_samples.log` | File to log missing samples |
| `--assay` | No | `jasen-saureus-dev` | JASEN assay name |
| `--platform` | No | `illumina` | Sequencing platform |
| `--sample-sheet` | No | False | Use sample sheet input |
| `--alter-sample-id` | No | False | Alter sample ID to LIMS ID + sequencing run |
| `--cgviz-address`/`--cgviz-uri` | No | `mongodb://localhost:27017/` | cgviz MongoDB host address |
| `--compare-bonsai` | No | False | Compare cgviz QC-approved samples with Bonsai |
| `--bonsai-db-name` | No | `bonsai` | Bonsai MongoDB database name |
| `--bonsai-db-collection` | No | `sample` | Bonsai MongoDB collection holding samples |
| `--bonsai-address`/`--bonsai-uri` | No | `mongodb://localhost:27017/` | Bonsai MongoDB host address ([Connecting to Bonsai](#connecting-to-bonsai)) |
| `--bonsai-profile` | No | `staphylococcus_aureus` | Bonsai analysis profile compared against cgviz |

**Comparing cgviz with Bonsai.** With `--compare-bonsai`, identify-missing checks that Bonsai holds exactly the QC-approved cgviz samples, from the right sequencing run. A cgviz sample is approved when `metadata.QC` is `OK`. cgviz `id` is matched to Bonsai `sample_name`, and the basename of cgviz `run` (the sequencing run folder) to Bonsai's `sequencing.run_id`. This needs a Bonsai v2 database (see [Bonsai compatibility](#bonsai-compatibility)). Only Bonsai samples whose `pipeline.analysis_profile` contains `--bonsai-profile` are compared. Two CSVs are written next to `--output-file`:

- **`<stem>_missing_from_bonsai.csv`** — one row per approved cgviz sample and run with no Bonsai sample of that name and run. Columns: `sample_name, cgviz_run, bonsai_runs, reason`. `reason` is `missing` (no Bonsai sample of that name) or `run_mismatch` (Bonsai only has it from other runs, listed in `bonsai_runs`).
- **`<stem>_bonsai_unapproved.csv`** — one row per Bonsai sample that doesn't match an approved cgviz sample and run. Columns: `sample_id, sample_name, lims_id, bonsai_run, cgviz_approved_runs, cgviz_qc, reason`. `reason` is `wrong_run` (approved in cgviz, but from another run), `not_approved` (in cgviz but not QC-approved; see `cgviz_qc`) or `not_in_cgviz`.

A sample sequenced twice shows up as two Bonsai samples; only the one from an approved cgviz run passes.

**Example**

```bash
jasentool identify-missing \
  --output-file missing.json \
  --cgviz-db-name mydb \
  --cgviz-db-collection samples \
  --analysis-dir /fs1/results/jasen
```

```bash
jasentool identify-missing \
  --output-file cgviz_vs_bonsai.csv \
  --compare-bonsai \
  --cgviz-address mongodb://cgviz.host:27017/ \
  --bonsai-address mongodb://bonsai.host:27017/
```

## check-backup

Checks samples in a **Bonsai v2** MongoDB (read-only; see [Bonsai compatibility](#bonsai-compatibility)) against the backup storage tree to find ones whose expected JASEN outputs aren't backed up yet. Bonsai is the authoritative list of curated samples, and each document's `sample_id` is the filename prefix used in the backup tree.

The backup tree is laid out as `<backup-dir>/<species_shortname>/<software_dirname>/<file>`. Species shortnames like `saureus` and `ecoli` come from `jasentool/config.py`, which lists the expected outputs per profile as `(software_name, dirname, mask, file_ext, required, since, until)` entries plus a `species_full` long-form name. `rebuild-manifests` uses the same entries. To change which outputs are checked, edit that file and reinstall the package. `file_ext` can also be a list such as `[".tsv", ".out"]`; a sample's output then counts as backed up if any of the extensions is present, which covers tools whose output extension has changed over time.

Each file is matched as `<sample_id><mask><file_ext>`, where `<sample_id>` is the Bonsai document's `sample_id`. The separator (usually `_`) sits inside `mask`, so empty-mask cases like sourmash's `<sample>.sig` work without a code change. A `*` anywhere in `mask` turns on `fnmatch` wildcard matching.

**Which outputs are required.** Outputs shared across profiles are required: assembly and QC (quast, sourmash, ska, gambitcore, alignment QC), the run metadata, the manifest and CDM files, and the non-TB AMR and typing tools (amrfinder, resfinder, virulencefinder, chewbbaca, mlst, freebayes, masking). Sample-specific IGV data is required too: the reference-aligned BAM and its index (`bwa_mem_ref`, `samtools_index_ref`) for every non-TB profile with a reference genome (all but the generic `streptococcus` one), and the VCF. For TB, its own tools (tbprofiler, including its BAM and VCF, mykrobe, snippy, delly) are required. Species-specific typing (sccmec, spatyper, emmtyper, serotypefinder, shigatyper, kleborate) and outputs that depend on a run setting (kraken/bracken) are `required: False`: when missing they're recorded but don't set a sample's status to FAIL.

**Outputs by JASEN release.** Each sample is only checked for outputs its JASEN release made. The release is read from `version` in the sample's `<backup-dir>/<species>/analysis_metadata/<sample_id>_analysis_meta.json`. `since` and `until` in `jasentool/config.py` give the first and last release that made an output:

| Output | Made by |
|---|---|
| ska | 1.0.0 on |
| gambitcore | 1.1.0 on |
| samtools coverage | 1.2.0 on |
| samtools stats, samtools bedcov, shigatyper | 1.4.0 on |
| postalignqc (`<sample_id>_qc.json`), `<sample_id>_result.json` | up to 1.3.0 |
| manifest as `<sample_id>_bonsai.yaml` | up to 1.1.2 |
| manifest as `<sample_id>.yaml` | 1.2.0 on |

A sample with no readable run metadata, or no `version` in it, has an unknown release, so it's only checked for outputs every release made. It still fails, because the run metadata itself is required.

The MongoDB query is `{"pipeline.analysis_profile": <PROFILE>}`. Thanks to Mongo's array-equality behaviour, this returns every Bonsai document whose `pipeline.analysis_profile` list contains the profile. No QC filter is applied, since Bonsai is already the curated set. Each document's top `species_prediction[0].scientific_name` is checked against the profile's `species_full`; a mismatch is logged as a warning, but the document is still scanned.

```
jasentool check-backup --profile <PROFILE> --backup-dir <DIR>
                       --db-name <DB> --db-collection <COLLECTION>
                       -o <OUTPUT.csv>
                       [--address <URI>]
```

| Argument | Required | Default | Description |
|----------|----------|---------|-------------|
| `--profile` | Yes | — | JASEN profile name, e.g. `staphylococcus_aureus` |
| `--backup-dir` | Yes | — | Root of the backup storage tree |
| `--db-name` | Yes | — | Bonsai MongoDB database name |
| `--db-collection` | Yes | — | Bonsai MongoDB collection name (samples) |
| `--db-collection-groups` | No | `sample_group` | Bonsai MongoDB collection holding `sample_group` docs (used for the group-orphans check) |
| `-o`/`--output-file` | Yes | — | Summary CSV; per-file missing CSV uses the same stem with `_missing.csv` suffix |
| `--address`/`--uri` | No | `mongodb://localhost:27017/` | Bonsai MongoDB host address ([Connecting to Bonsai](#connecting-to-bonsai)) |
| `--check-orphans` | No | False | After scanning, also list files in the backup tree that don't match any expected `<sample_id><mask><file_ext>`; emits `<stem>_orphans.csv` |

**Outputs**

The primary summary is written to `--output-file` as given. The sibling files reuse the same stem with `_missing.csv` and `_stats.csv` suffixes. So `-o backup.csv` keeps all three named `.csv`, while `-o backup.txt` writes the summary to `backup.txt` but still produces `backup_missing.csv` and `backup_stats.csv`. The content is the same either way; only the suffix changes.

- **`<output-file>`** — per-sample summary. One row per sample, with columns `sample_id, sample_name, lims_id, profile, jasen_release, required_expected, required_found, optional_expected, optional_found, missing_software_output, status`. `status` is `PASS` only when every required output is present, and `FAIL` otherwise (so 25 of 26 still fails). Optional outputs (`required: False` in `jasentool/config.py`) show up in `optional_found` but never affect the status. `missing_software_output` is a semicolon-separated list of the outputs missing for that sample. These are per-output names, not per-tool: `plasmidfinder_meta`, say, rather than `plasmidfinder`.
- **`<stem>_missing.csv`** — one row per missing file. Columns: `sample_id, sample_name, lims_id, profile, software_name, software_dirname, expected_glob, searched_path, required`. `expected_glob` is the filename the matcher looked for (`<sample_id><mask><file_ext>`) and `searched_path` is the directory it looked in. To confirm that one tool is missing across the board, group by `software_name`.
- **`<stem>_stats.csv`** — one row per declared output. Columns: `software_name, dirname, mask, file_ext, required, n_missing, n_found, total_samples, missing_pct`. `total_samples` counts only the samples whose release made the output. Sorted by `n_missing`, worst first. The top ten are also printed to the log (`Top N outputs by missing count: ...`), so you can spot config drift without opening the CSV.
- **`<stem>_review.csv`** — Bonsai-side sample quirks, one row per `(sample, reason)`. Columns: `sample_id, sample_name, lims_id, profile, reason`. `reason` is one of `name_equals_id` (the `sample_name` equals the `sample_id`, usually because the readable name was never set on import), `duplicate_sample_id` (the `sample_id` appears more than once in the queried set), or `duplicate_sample_name` (the `sample_name` appears more than once, a possible duplicate upload). Always written; header-only when there are no quirks.
- **`<stem>_masked_assemblies.csv`** — backed-up masked FASTA assemblies, limited to samples where `sample_name != sample_id`. One row per `<sample_id>_mask.fasta` found in `<backup-dir>/<species>/mask/`. These are the outputs of JASEN's `mask_polymorph_assembly` step and the exact input chewBBACA originally consumed. Columns: `sample_id, sample_name, lims_id, profile, masked_assembly_path`. Samples flagged `name_equals_id` in `<stem>_review.csv` are excluded. Feed this CSV to `jasentool rerun-software --tool chewbbaca` when re-running chewBBACA after a schema or version update.
- **`<stem>_assemblies.csv`** — each sample's backed-up unmasked assembly, the one JASEN screens with AMRFinderPlus. One row per sample with a `<sample_id>_medaka.fasta`, `_spades.fasta` or `_skesa.fasta` in `<backup-dir>/<species>/fasta/` (in that order of preference; flye's raw assembly is skipped because medaka polishes it). Columns: `sample_id, sample_name, lims_id, profile, assembly_path`. Unlike the masked list, no samples are excluded. Feed it to `jasentool rerun-software --tool amrfinder`.
- **`<stem>_group_orphans.csv`** — a Bonsai data-integrity check, one row per `(group, sample_id)` where the `sample_id` is listed in some `sample_group.included_samples` but doesn't exist in the `sample` collection. Columns: `group_id, group_name, sample_id`. This is profile-independent: it queries the full `sample` and `sample_group` collections regardless of `--profile`. Always written; header-only when every group reference resolves.
- **`<stem>_orphans.csv`** — files in the backup tree that don't match any expected entry. Only written with `--check-orphans`. One row per orphan: `filepath, species, software_dirname, filename`. Common causes: the filename starts with a `sample_id` no longer in Bonsai (the sample was deleted but its files remain); it starts with a known `sample_id` but the suffix doesn't match (`jasentool/config.py` is behind what the pipeline now writes); or it doesn't look like a `sample_id` at all (`README`, `.DS_Store`, a half-written `.tmp`, a manual upload). Files ending in `_versions.yml` are matched by `sample_id` prefix rather than exact name, since they're JASEN's per-process metadata (`<sample>_<process_path>_versions.yml`): if the prefix matches a known `sample_id` the file is skipped, otherwise it's flagged like any other orphan.

Log records go to **stdout**, not stderr, so a plain redirect captures them: `jasentool check-backup ... > backup_run.log`. The tqdm progress bar still writes to stderr (it doesn't go through the logger), so the captured file stays free of progress-bar noise.

**Example**

```bash
jasentool check-backup \
  --profile staphylococcus_aureus \
  --backup-dir /backup/jasen \
  --db-name bonsai --db-collection samples \
  --address mongodb://bonsai.host:27017/ \
  -o backup_status.csv
```

## rebuild-manifests

Rebuilds `create-yaml` manifests (`<sample_id>_bonsai.yaml`) from the backup storage tree. This is handy after a `create-yaml` format change, when the backed-up manifests are still in their old format. Samples are looked up in a Bonsai v2 database (read-only), unless `--no-bonsai` is given; the manifests are in the bonsai-prp 2.0.0 format, for uploading to Bonsai v3 with bonsai-prp. See [Bonsai compatibility](#bonsai-compatibility).

There are two ways to choose which samples to rebuild:

- **Bonsai-driven (default)** queries the Bonsai MongoDB for every sample whose `pipeline.analysis_profile` contains the profile, the same query `check-backup` uses. It takes each sample's `sample_name` and `lims_id` from Bonsai. Its `groups` are the profile's species (`saureus`, `ecoli`, `mtuberculosis`, `spyogenes`, `streptococcus`, `staphylococcus`, `klebsiella`), the same value JASEN sets as `params.groups`, followed by any groups found by a reverse lookup of `sample_group.included_samples`.
- **Tree-driven (`--no-bonsai`)** skips Bonsai and finds samples by scanning the backup tree. Every filename under the profile's output dirs that ends in a declared `<mask><file_ext>` suffix contributes its prefix as a `sample_id`, taken as a union across all outputs, so a sample turns up as long as one of its files is there. Stripping a known suffix recovers the `sample_id` even when it contains underscores. Wildcard-mask outputs and `_versions.yml` files are ignored. Nothing connects to MongoDB, so `--db-name`/`--db-collection` aren't needed. Bonsai's metadata isn't available in this mode, so `sample_name` falls back to `sample_id` and `lims_id` is left unset. `groups` still gets the profile's species.

Either way, the analysis-result files are located with the same per-profile output declarations `check-backup` uses (`jasentool/config.py`), and a `software_name` → `create-yaml` field mapping (`CREATE_YAML_FIELD_MAP`, also in `jasentool/config.py`) says which flag each file feeds. Outputs with no matching `create-yaml` field are skipped, such as `mask_polymorph` and `format_jasen`. The `*_meta.json` database files are handled separately (see **Database versions** below). Alignment QC (`samtools_coverage`, `samtools_stats`, `samtools_bedcov`, and the legacy `post_align_qc` of JASEN 1.2.0 and earlier) is declared for every profile except the generic `streptococcus` one, which has no reference genome; when a sample has both, the samtools outputs win and the legacy file is dropped. The reference-aligned BAM and its index (`bwa_mem_ref`, `samtools_index_ref`) become the IGV alignment track. When a profile has more than one possible IGV `vcf` source (TB's `annotate_delly`/`tbprofiler_vcf`/`snippy_vcf` versus non-TB's `freebayes`), the first match in `CREATE_YAML_VCF_PRIORITY` order wins.

**Required outputs.** A sample fails, and gets no manifest or versions file, when it lacks a required manifest input that its JASEN release made. Required outputs and the releases that made them are the ones `check-backup` uses (see [check-backup](#check-backup)). Only outputs that go into the manifest count, plus the run metadata; required outputs the manifest doesn't use, such as the old manifest or `mask_polymorph`, don't. The release comes from `--jasen-version` if given, else the sample's `analysis_meta.json`; with neither, only outputs every release made are required. The manifest has one `vcf` slot, so the profile's VCF sources count as one requirement that any of them meets. Optional outputs (species-specific typing, kraken/bracken) are left out of the manifest when missing, as before. Each failed sample is logged with the outputs it lacks and listed in `rebuild_manifests_failed.csv` (see **Outputs**), and the other samples are still rebuilt.

**Run metadata (`nextflow_run_info` and `lims_id`).** JASEN's `save_analysis_metadata` step writes `<backup-dir>/<species>/analysis_metadata/<sample_id>_analysis_meta.json`. It holds the run info (`pipeline`, `version`, `commit`, `release_life_cycle`, `command`, `analysis_profile`, `sequencing_run`, and so on) as well as `lims_id` and `sample_name`. rebuild-manifests reads `lims_id` from it (and `sample_name` in `--no-bonsai` mode), and points the manifest's `nextflow_run_info` at the file itself (absolute path), which is neither copied nor changed. bonsai-prp requires all of these. When Bonsai has a `lims_id` or `sample_name`, that value wins and the metadata only fills the gap. If the file is missing or can't be read as JSON, the sample fails (see **Required outputs**). This is the same file `format-cdm` parses, via `jasentool/cdm/loader.py`.

JASEN 1.1.0–1.3.0 record `diagnostic` as the default `release_life_cycle`; bonsai-prp 2.0.0 reads it as `production`.

**Reference genome.** The manifest's `reference_genome_accession` is the **assembly** accession of the reference the sample was aligned against (e.g. `GCF_000012045.1` for *S. aureus*). It must match a reference genome registered in Bonsai, which stores the corresponding chromosome/plasmid accessions (e.g. `NC_002951.2`) itself and uses them to build IGV loci — so the manifest no longer needs to carry a contig accession. Supply it per run with `--reference-genome-accession`; with no flag the field is left off the manifest and the sample simply has no genome browser. `create-yaml` takes the same option.

**Database versions (`database_info`).** JASEN writes a `*_meta.json` next to its resfinder, virulencefinder and serotypefinder results holding the database versions it screened against; `CREATE_YAML_DATABASE_INFO` in `jasentool/config.py` lists them. They're passed to `create-yaml --database-info`, which writes `database_info` entries of `software`, `name` and `version` into the manifest. Where a meta file is missing (TB has none, so tbdb always comes from the fallback) or records `unknown`, the version that release pinned is used instead. `DATABASE_VERSIONS_FALLBACK` holds submodule commits for `0.8.0`-`1.1.2`, when the databases were git submodules, and Makefile versions from `1.2.0` on.

JASEN writes one `_versions.yml` per process, spread across each tool's own output directory (`<backup-dir>/<species>/<dirname>/<sample_id>_<process_path>_versions.yml`). For each sample, every matching file is merged into `<output-dir>/<sample_id>_versions.yml` and passed to `create-yaml --versions`, so `software_version` ends up in the rebuilt manifest. These files are read defensively, since they're pipeline outputs that sometimes contain junk (a leaked `END_VERSIONS` heredoc terminator, or a stray bare version line). Any non-blank line without a colon is dropped before parsing, and a file that still won't parse is logged and skipped rather than aborting the run.

**Filling missing versions.** Some tools have no usable version in the tree: either no `_versions.yml` was written (chewbbaca, for example), or the file records only a database version (`virulencefinder_db`) and not the tool version. These gaps are filled from the JASEN release each sample was run with, read from `version` in its `analysis_meta.json`. Pass `--jasen-version <RELEASE>` to use one release for every sample instead. `VERSIONS_FALLBACK` in `jasentool/config.py` maps each release from `0.8.0` to `1.3.0` to the tool versions of the containers that release pinned (abridged):

```python
VERSIONS_FALLBACK = {
    "1.1.0": {"amrfinderplus": "3.11.11", "chewbbaca": "3.3.2"},
    "1.3.0": {"amrfinderplus": "4.2.7", "chewbbaca": "3.5.3"},
}
```

The tree always wins: a fallback value is used only when a tool the sample has an output file for has no version from the tree. Keys are the software name as it appears *inside* a versions.yml (what `create-yaml` looks up), not the container image name, so `amrfinderplus` rather than `ncbi-amrfinderplus`, `bracken` for kraken/bracken, and `tb-profiler`. Only versions relevant to the sample's outputs are applied; other entries in the release's map are ignored. Each fill is logged (`<sample_id>: filled N version(s) from fallback: ...`). Without `--jasen-version`, a sample with no `analysis_meta.json` gets no fills. A release missing from `VERSIONS_FALLBACK` is warned about once and gets no fills either. To support a new release, add its container versions to `VERSIONS_FALLBACK`.

**Setting a tool's version (`--tool-version`).** After `rerun-software`, the tree and the release fallback still give the version the tool originally ran with. Pass `--tool-version TOOL=VERSION` (repeatable) to record a version for that tool in every manifest of the run, replacing both. It only applies to samples that have an output for that tool, so rebuild rerun samples in their own run (e.g. with `--sample-id`, or a backup tree holding only them) if others weren't rerun. `TOOL` is the versions.yml name (`chewbbaca`, `amrfinderplus`, `tb-profiler`) or the `create-yaml` field (`amrfinder`, `tbprofiler`); an unknown name is rejected. The versions go into `<sample_id>_versions.yml` under `jasentool_version_override`.

**Files Bonsai reads from disk (`--symlink-dir`).** The BAM, BAI, VCF, sourmash signature and SKA index aren't uploaded to Bonsai; the manifest only records their paths and the API serves them from disk. JASEN symlinks these into `params.symlink_dir` (`/access/jasen` at CMD), which is what the API mounts, so pass `--symlink-dir` to have the manifest point there rather than into the backup tree. Only those five fields are affected; everything else still comes from `--backup-dir`. The symlink tree groups by file type rather than by tool, so they are looked up under `bam/`, `vcf/`, `ska/` and `sourmash/` — snippy's VCF lives in `vcf/`, not `snippy/`. A file that is in the backup tree but missing from the symlink tree is left out with a warning, because a backup path is one the API rejects with `Outside allowed directory`; if it's a required output, the sample fails.

**IGV tracks.** The manifest's IGV tracks are the sample's own data: the BAM and BAI, and the VCF. The tbdb grading rules and tbdb BED files are reference data rather than sample data, so rebuilt manifests leave them out. Bonsai only attaches IGV tracks to a sample with a reference genome, so pass `--reference-genome-accession` for them to be used.

```
jasentool rebuild-manifests --profile <PROFILE> --backup-dir <DIR>
                            -o <OUTPUT_DIR>
                            (--db-name <DB> --db-collection <COLLECTION> | --no-bonsai)
                            [--symlink-dir <DIR>] [--address <URI>]
                            [--db-collection-groups <COLLECTION>]
                            [--sample-id <ID>] [--jasen-version <RELEASE>]
                            [--tool-version <TOOL=VERSION> ...]
                            [--reference-genome-accession <ACC>] [--force]
```

| Argument | Required | Default | Description |
|----------|----------|---------|-------------|
| `--profile` | Yes | — | JASEN profile name, e.g. `staphylococcus_aureus` |
| `--backup-dir` | Yes | — | Root of the backup storage tree |
| `--symlink-dir` | No | — | Root of the JASEN symlink tree (`params.symlink_dir`). When set, the BAM, BAI, VCF, sourmash signature and SKA index are taken from here instead of the backup tree, so their paths are ones Bonsai can read |
| `-o`/`--output-dir` | Yes | — | Directory to write `<sample_id>_bonsai.yaml`, `<sample_id>_versions.yml` and `rebuild_manifests_failed.csv` |
| `--no-bonsai` | No | False | Discover samples by scanning the backup tree instead of querying Bonsai. `sample_name` falls back to `sample_id` and `lims_id` is left unset; `groups` still gets the profile's species |
| `--db-name` | Unless `--no-bonsai` | — | Bonsai MongoDB database name |
| `--db-collection` | Unless `--no-bonsai` | — | Bonsai MongoDB collection name (samples) |
| `--db-collection-groups` | No | `sample_group` | Bonsai MongoDB collection holding `sample_group` docs (used to resolve each sample's `groups`) |
| `--address`/`--uri` | No | `mongodb://localhost:27017/` | Bonsai MongoDB host address ([Connecting to Bonsai](#connecting-to-bonsai)) |
| `--sample-id` | No | — | Rebuild only this one sample. Handy for a test run before doing everything. Works in both modes |
| `--jasen-version` | No | — | JASEN release (`0.8.0`–`1.3.0`) the samples were run with, overriding the version in each sample's `analysis_meta.json`; fills a version the backup tree lacks for a tool from that release's containers (the tree always wins) |
| `--tool-version` | No | — | `TOOL=VERSION` to record for that tool in every manifest, replacing the backup tree's version and the release fallback (e.g. after `rerun-software`). Repeatable |
| `--reference-genome-accession` | No | — | Assembly accession stamped on every manifest as `reference_genome_accession` |
| `--force` | No | False | Overwrite manifests already in `--output-dir`. Without it, a sample whose `<sample_id>_bonsai.yaml` already exists is skipped |

**Outputs** (per sample, in `--output-dir`). A sample whose `<sample_id>_bonsai.yaml` is already there is skipped, and none of its files are touched, unless `--force` is given, so an interrupted run can be resumed by running it again.

- **`<sample_id>_versions.yml`** — the merged per-process versions file, including any `--jasen-version` fallback fills. Omitted only when neither the tree nor the fallback produced a version for the sample.
- **`<sample_id>_bonsai.yaml`** — the rebuilt manifest. Written only when the sample has all its required outputs; missing optional outputs are just left out, the same way `create-yaml` handles missing inputs.
- **`rebuild_manifests_failed.csv`** — one row per required output missing from a failed sample: `sample_id, sample_name, missing_output, expected_path`. `expected_path` is where the file was looked for (under `--symlink-dir` for the five files read from there); alternatives are joined with `|` for multiple extensions and ` or ` for the VCF sources. Written on every run, header-only when no sample fails, and covers only the samples processed in that run.

**Examples**

```bash
# Bonsai-driven
jasentool rebuild-manifests \
  --profile staphylococcus_aureus \
  --backup-dir /backup/jasen \
  --db-name bonsai --db-collection samples \
  --address mongodb://bonsai.host:27017/ \
  -o rebuilt_manifests/

# Tree-driven, no MongoDB needed
jasentool rebuild-manifests \
  --profile staphylococcus_aureus \
  --backup-dir /backup/jasen \
  --no-bonsai \
  -o rebuilt_manifests/
```

## convert-yaml

Convert the Bonsai YAML written by JASEN 1.1.0–1.2.0 (`analysis_yaml/<sample_id>_bonsai.yaml` from 1.1.x, `analysis_yaml/<sample_id>.yaml` from 1.2.0) into the manifest format that `create-yaml` writes, for uploading to Bonsai v3 with bonsai-prp 2.0.0. From 1.3.0, JASEN runs `create-yaml` itself, so those YAMLs need no conversion.

```
jasentool convert-yaml -i <YAML> -o <MANIFEST>
                       [--versions <VERSIONS_YML>] [--jasen-version <RELEASE>]
                       [--replace-prefix OLD=NEW ...] [--reference-genome-accession <ACCESSION>]
```

The old YAML has one key per tool holding the path of its result. Each key is passed to `create-yaml` as the matching option (`postalnqc` as `--postalignqc`, `software_info` as `--database-info`, and `kraken`, which holds Bracken's `_bracken.out`, as `--bracken`), so the manifest is the one `create-yaml` writes for the same files. The BAM and VCF IGV tracks are kept; the tbdb BED tracks are left out, as in `rebuild-manifests`, because they are reference data rather than the sample's. A ShigaPass result is left out with a warning, because bonsai-prp and `format-cdm` reject a manifest that has one. The reference genome files (`ref_genome_sequence` and `ref_genome_annotation`) are left out too, because Bonsai doesn't use them. Bonsai needs the reference genome's assembly accession instead, which JASEN named the FASTA after, so `ref_genome_sequence: .../GCF_000012045.1.fasta` becomes `reference_genome_accession: GCF_000012045.1`. `--reference-genome-accession` overrides it, and a FASTA whose name doesn't start with an accession is reported with a warning. The paths themselves are not changed unless `--replace-prefix` matches them, and a path that doesn't exist is reported with a warning.

The old YAML records no tool versions. They come from `--versions`, the run's `versions.yml`, with gaps filled from the JASEN release's versions; without `--versions`, or if that file has no usable versions, the release's versions are used for every tool. The release is read from the `nextflow_run_info` file the YAML points to, or given with `--jasen-version`. A tool with no version from either source is an error, and so is an old YAML without `sample_id`, `sample_name`, `lims_id`, `groups` or `nextflow_run_info`: bonsai-prp and `format-cdm` require them, so no manifest is written.

Unlike `rebuild-manifests`, `convert-yaml` doesn't check that the sample has every output its release made or look the sample up in Bonsai; it converts what the old YAML lists.

| Argument | Required | Default | Description |
|----------|----------|---------|-------------|
| `-i`/`--input` | Yes | — | `analysis_yaml/<sample_id>_bonsai.yaml` from JASEN 1.1.x, or `analysis_yaml/<sample_id>.yaml` from 1.2.0 |
| `-o`/`--output` | Yes | — | Path for the converted manifest; can't be the input file |
| `--versions` | No | — | The run's `versions.yml` |
| `--jasen-version` | No | from `nextflow_run_info` | JASEN release whose tool and database versions fill gaps |
| `--replace-prefix` | No | — | `OLD=NEW`: rewrite paths under the `OLD` directory to sit under `NEW`, e.g. after the results moved to backup. Either can be `/`. Repeatable; the longest matching `OLD` wins |
| `--reference-genome-accession` | No | — | Reference genome accession for IGV tracks, as for `create-yaml` |

**Example**

```bash
# JASEN 1.1.x
jasentool convert-yaml \
  -i analysis_yaml/S1_bonsai.yaml \
  -o converted/S1.yaml \
  --replace-prefix /fs1/results/jasen=/backup/jasen

# JASEN 1.2.0
jasentool convert-yaml \
  -i analysis_yaml/S1.yaml \
  -o converted/S1.yaml \
  --replace-prefix /fs1/results/jasen=/backup/jasen
```

## rerun-software

Re-run one of chewBBACA, AMRFinderPlus, ResFinder, ShigaTyper or TB-Profiler on backed-up inputs, for example after a tool, schema or database update. Arguments and output names follow JASEN's modules, so the results can sit alongside the backed-up ones. Compare old and new chewBBACA allele calls with `compare-distances`, and old and new TB-Profiler results with `compare-results --baseline-dir`.

```
jasentool rerun-software --tool <TOOL> -i <CSV> -o <OUTPUT_DIR>
                         [--profile <PROFILE>] [--db <DIR>] [--pointfinder-db <DIR>]
                         [--training-file <FILE>] [--cpus <N>] [--jobs <N>] [--bin <CMD>]
                         [--singularity-image <IMAGE>] [--singularity-bind <DIRS>]
```

| `--tool` | Input CSV (`-i`) | Runs | Needs | Outputs in `-o` |
|----------|------------------|------|-------|-----------------|
| `chewbbaca` | `<stem>_masked_assemblies.csv` from `check-backup` | `chewie AlleleCall` once over all samples | `--db` (schema directory) | `output_dir/` (chewBBACA's results), `batch_input.list` |
| `amrfinder` | `<stem>_assemblies.csv` from `check-backup` | `amrfinder --plus` per sample, with `--organism` from the profile | `--profile` | `<sample_id>_amrfinder.tsv` |
| `resfinder` | JASEN samplesheet | `python -m resfinder` per sample on the reads, with `--species` from the profile; nanopore samples add `--nanopore --ignore_indels --ignore_stop_codons` | `--profile`, `--db` (ResFinder), `--pointfinder-db` | `<sample_id>_resfinder.json`, `_resfinder_meta.json`, `_pheno_table.txt`, `_point_table.txt` (when PointFinder writes one) |
| `shigatyper` | JASEN samplesheet | `shigatyper` per sample on the reads: `--R1/--R2`, or `--SE` (plus `--ont` for nanopore) | — | `<sample_id>.tsv`, `<sample_id>-hits.tsv` (when written) |
| `tbprofiler` | JASEN samplesheet | `tb-profiler profile --calling_params '-q 15'` per sample on the reads; nanopore samples add `--platform nanopore` | — | `<sample_id>_tbprofiler.json`, `_tbprofiler.vcf.gz`, `_tbprofiler.bam`, `_tbprofiler.bam.bai` |

The JASEN samplesheet is the CSV you pass to JASEN (`id`, `platform`, `read1`, `read2`). It points at the raw reads, whereas JASEN gives ResFinder, ShigaTyper and TB-Profiler reads after host removal, downsampling and trimming, so results can differ slightly from the pipeline's. `_resfinder_meta.json` records the database versions from each database's `VERSION` file, as JASEN does (`unknown`, with a warning, when the file is missing).

The organism and species names follow JASEN: AMRFinderPlus gets `Escherichia` for *E. coli*, `Genus_species` for other two-word species and no `--organism` for `staphylococcus`, `streptococcus` and `klebsiella`; ResFinder gets the species name, or `Other` for `staphylococcus`, `streptococcus` and `streptococcus_pyogenes`.

Per-sample tools run in `<output-dir>/work/<sample_id>/`, which is removed after a successful run. A failed sample keeps its work directory with the tool's log (`<tool>.log`), the run carries on with the other samples, and the command exits non-zero at the end. Samples whose input files are missing are skipped with a warning; only the columns the tool reads are checked. For these tools, a sample ID that is a path (one containing `/`, or `.` or `..`) is skipped with a warning too, so a work directory is never made, or removed, outside `<output-dir>/work/`; chewBBACA doesn't use the sample ID as a path, so it keeps such rows. chewBBACA's exit code is passed through.

| Argument | Required | Default | Description |
|----------|----------|---------|-------------|
| `--tool` | Yes | — | `amrfinder`, `chewbbaca`, `resfinder`, `shigatyper` or `tbprofiler` |
| `-i`/`--input` | Yes | — | Input CSV (see the table above). The sample id comes from `sample_id`, or `id` in a samplesheet |
| `-o`/`--output-dir` | Yes | — | Directory for the results |
| `--profile` | amrfinder, resfinder | — | JASEN profile, e.g. `escherichia_coli`. Sets the organism/species. When the CSV has a `profile` column, only matching rows are run; for chewbbaca, which uses it only to pick rows, the CSV must have one |
| `--db` | chewbbaca, resfinder | — | chewbbaca: schema directory; amrfinder: database directory (optional, AMRFinderPlus's default otherwise); resfinder: ResFinder database; tbprofiler: database passed as `--external_db` (optional, the one installed with TB-Profiler otherwise), a file prefix for TB-Profiler 6 (`<dir>/<name>`, for `<name>.variables.json`) or a directory for 7 (holding `variables.json`) |
| `--pointfinder-db` | resfinder | — | PointFinder database |
| `--training-file` | No | — | chewbbaca: Prodigal training file (`--ptf`) |
| `--cpus` | No | `4` | Threads per run: chewBBACA `--cpu`, AMRFinderPlus and TB-Profiler `--threads` |
| `--jobs` | No | `1` | Samples run at the same time (all tools but chewbbaca) |
| `--bin` | No | per tool | Command that runs the tool: `chewie`, `amrfinder`, `python -m resfinder`, `shigatyper` or `tb-profiler` |
| `--singularity-image` | No | — | If set, run the tool as `singularity exec <image> ...`. The input, database and output paths must be visible inside the container |
| `--singularity-bind` | No | — | Comma-separated bind list for `singularity exec --bind` (only with `--singularity-image`) |

Options that a tool doesn't use (for example `--pointfinder-db` with `--tool amrfinder`) are rejected. The old `rerun-chewbbaca` command still works as an alias for `--tool chewbbaca`.

**Examples**

```bash
jasentool rerun-software --tool chewbbaca \
  -i backup_check_masked_assemblies.csv --db /path/to/schema -o chewbbaca_rerun/

jasentool rerun-software --tool amrfinder --profile escherichia_coli \
  -i backup_check_assemblies.csv -o amrfinder_rerun/ --jobs 8 \
  --singularity-image ncbi-amrfinderplus.sif --singularity-bind /fs1,/data

jasentool rerun-software --tool shigatyper --profile escherichia_coli \
  -i samplesheet.csv -o shigatyper_rerun/ --jobs 8

jasentool rerun-software --tool tbprofiler \
  -i samplesheet.csv --db /path/to/tbdb/who_v3 -o tbprofiler_rerun/ --cpus 8 --jobs 2 \
  --singularity-image tb-profiler.sif --singularity-bind /fs1,/data
```

## compare-results

Compares a JASEN *M. tuberculosis* run's tb-profiler results with what a Bonsai v2 (2.1.0, 2.1.0-patch1 or 2.1.1) database holds for the same samples, reading it only, for example to see how a new JASEN release or tbdb changes lineage and variant calls. For every sample with a tb-profiler JSON (`<input-dir>/mtuberculosis/tbprofiler_mergedb/<sample_id>_tbprofiler.json`), it compares:

| Check | Compared |
|-------|----------|
| Lineage | `main_lineage` and `sub_lineage` |
| Number of variants | `dr_variants` + `other_variants` + `qc_fail_variants` |
| Same variants | matched on genome position, ref and alt; a different gene name for the same variant (such as a *fabG1*/*inhA* rename) is reported as `variant_gene` |
| Database | tbdb name and version (`pipeline.db_version`) |

The run files are parsed the way bonsai-prp parsed them when they were uploaded to Bonsai v2 (1.3.3 for 2.1.0, 1.6.1 for 2.1.1; both parse tb-profiler the same way), so both sides describe each variant the same way: the tbdb version is its commit, or `<name>_<date>` when there is none. Samples are matched on `sample_id`. `--input-dir` can also be a directory of `<sample_id>_tbprofiler.json` files, as `rerun-software --tool tbprofiler` writes. Bonsai's mykrobe results are ignored: every JASEN release from 0.8.0 to 1.3.0 runs the same mykrobe (0.12.2). A Bonsai v3 document is rejected.

With `--baseline-dir`, the run is compared with another run instead of Bonsai: see [Comparing two runs](#comparing-two-runs).

```
jasentool compare-results --input-dir <DIR> -o <PREFIX>
                          [--baseline-dir <DIR>] [--db-name <DB>] [--db-collection <COLLECTION>] [--address <URI>]
                          [--sample-id <ID> ...]
```

| Argument | Required | Default | Description |
|----------|----------|---------|-------------|
| `--input-dir` | Yes | — | Root of a JASEN results or backup tree (the directory holding `mtuberculosis/`), or a directory of `<sample_id>_tbprofiler.json` files |
| `--baseline-dir` | No | — | Compare with the tb-profiler results in this directory, laid out like `--input-dir`, instead of Bonsai. Can't be combined with `--db-name`, `--db-collection` or `--address` |
| `-o`/`--output-prefix` | Yes | — | Writes `<prefix>_summary.csv` and `<prefix>_differences.csv`, or the files under [Comparing two runs](#comparing-two-runs); a trailing `.csv` is dropped |
| `--db-name` | No | `bonsai` | Bonsai v2 MongoDB database |
| `--db-collection` | No | `sample` | Bonsai v2 sample collection |
| `--address`/`--uri` | No | `mongodb://localhost:27017/` | Bonsai MongoDB address ([Connecting to Bonsai](#connecting-to-bonsai)) |
| `--sample-id` | No | — | Only compare this sample; repeat for several |

**Outputs**

- **`<prefix>_summary.csv`** — one row per sample: `sample_id, status, bonsai_lineage, run_lineage, bonsai_sublineage, run_sublineage, bonsai_n_variants, run_n_variants, variants_only_in_bonsai, variants_only_in_run, bonsai_database, run_database`. `status` is `identical`, `differs`, `missing_in_bonsai` (no Bonsai sample with that `sample_id`), `no_tbprofiler_in_bonsai` (the sample is in Bonsai without tb-profiler results) or `missing_in_run` (the run's tb-profiler JSON couldn't be parsed).
- **`<prefix>_differences.csv`** — one row per difference: `sample_id, field, bonsai_value, run_value`. `field` is `lineage`, `sublineage`, `n_variants`, `variant` (a variant called on one side only, shown as `gene:<pos><ref>><alt> (change)`), `variant_gene` or `database`. Header-only when everything matches.

Status counts are also logged, with the samples that are `missing_in_bonsai` or `no_tbprofiler_in_bonsai` listed separately. If none of the run's samples are in Bonsai, it stops with an error instead of writing anything.

**Example**

```bash
jasentool compare-results \
  --input-dir /fs1/results/jasen_1.3.0_validation \
  --db-name bonsai --address mongodb://bonsai.host:27017/ \
  -o tb_validation
```

### Comparing two runs

`--baseline-dir` compares the run with an earlier run of the same samples, for example to see what a new TB-Profiler version or WHO catalogue changes. TB-Profiler 6 and 7 results can be compared with each other. Bonsai isn't read.

For every sample and drug, it compares the drug call and the variants in WHO group 1 (`Assoc w R`), 2 (`Assoc w R - Interim`) or 3 (`Uncertain significance`) in either run. Variants are matched on genome position, ref and alt, or on gene and change when the two versions place the same variant differently.

- **`<prefix>_summary.csv`** — one row per sample: the TB-Profiler version, database and lineage on each side, the main lineage's read support in percent, and the number of differences. `status` is `identical`, `differs`, `missing_in_run` or `missing_in_baseline` (no tb-profiler JSON, or one that couldn't be parsed). Versions and databases don't count as differences.
- **`<prefix>_who_groups.csv`** — one row per variant and drug whose group differs, with the group (1-5) and its source on each side. The source is the catalogue the grade comes from, which isn't always WHO: the converged database also grades variants from FoHM and tbdb. `status` is one of:
  - `group_changed`
  - `not_graded_in_run`, `not_graded_in_baseline`: called on both sides, but the database on that side doesn't grade it for the drug
  - `not_called_in_run`, `not_called_in_baseline`: also when that side's database doesn't cover the gene
  - `qc_fail_in_run`, `qc_fail_in_baseline`: failed TB-Profiler's QC on that side
- **`<prefix>_drug_calls.csv`** — one row per drug whose call differs, with the variants behind the call on each side. `status` is one of:
  - `call_changed`: between `S`, `R` and `W` (TB-Profiler 7's warning, neither resistant nor susceptible)
  - `level_changed`: same call, different level, e.g. `R (low)` to `R (high)`. TB-Profiler 6 gives no levels, so `R` to `R (high)` between 6 and 7 is new detail rather than a changed result
  - `drug_only_in_run`, `drug_only_in_baseline`: resistant, for a drug that no sample on the other side mentions, such as rifapentine before WHO catalogue v3. The call on that side is left empty

TB-Profiler 7 labels variants its database doesn't grade as `Uncertain significance` with no source. These aren't counted as group 3.

**Example**

```bash
jasentool rerun-software --tool tbprofiler \
  -i samplesheet.csv --db /path/to/tbdb/who_v3 -o tbprofiler_rerun/

jasentool compare-results \
  --baseline-dir /fs1/results/jasen --input-dir tbprofiler_rerun/ \
  -o tbprofiler_7
```

## compare-distances

Builds pairwise cgMLST distance matrices for **two** chewBBACA allele-call tables and writes their element-wise difference. Use it to measure how sample-to-sample distances shift between two chewBBACA runs, for example before and after re-running chewBBACA on masked assemblies (see `rerun-software`), or after a schema or version change.

Each input is a chewBBACA table: a header row, then one sample per row with `sample_id` in the first column and the per-locus allele calls after it. The header is required, and the command errors if the first row isn't one. Either style is accepted: newer output leads with `FILE` (`FILE<tab>locus...`), older output with `#Name` (`#Name<tab>ST<tab>locus...`), and the two files may differ here. The header is used to drop the leading `ST` column from older AlleleCall output so only per-locus calls are compared. The delimiter is detected automatically (tab, falling back to comma). Loci are compared by position within each file, so the two files don't have to name their loci the same way, but they should share the same sample names.

For each file, a sample × sample matrix is built where each cell is the number of loci at which the two samples' calls **differ** (matching loci score 0, mismatching loci score 1). Loci where either call is missing or an error (`-`, `INF`, `LNF`, `PLOT3`, `PLOT5`, `NIPH`, `ASM`, and so on) are skipped rather than counted as a mismatch. Distances come from [`cgmlst-dists`](https://github.com/tseemann/cgmlst-dists): each file is first written out sorted by sample id with the `ST` column dropped (`<stem>_clean.tsv`), then run through `cgmlst-dists -x 2000`. If the binary isn't found (set its path with `--cgmlst-dists-bin`), it falls back to the pure-Python method in `jasentool/matrix.py`. The `-x 2000` matters: cgmlst-dists caps distances at its `-x` value (default 999) and returns early once it's reached, which would pile every larger distance onto 999; raising the cap above the usual locus count keeps the real spread. The difference matrix is `matrix1 - matrix2` over the samples in both files.

**Missing-data (`-`) control.** Because `-` loci are skipped, a file with more missing data gives systematically smaller distances, which skews the difference. A few outputs help you tell missing data apart from genuine allele changes:

- a per-sample **missing-loci** count (`n_missing` for each file plus their `delta`). This is usually the quickest way to see whether the version change moved missing data around and which samples drive it. A call counts as missing unless it's an integer allele. chewBBACA inferred alleles (`INF-<n>`) have the `INF-` prefix stripped and count as allele `<n>`, so `-`, `LNF`, `PLOT3`, `NIPH` and the like are missing, but `INF-123` is not.
- a **dash_change** matrix: for each pair, the number of loci comparable in exactly one of the two files (a `-` appeared or disappeared between versions). Symmetric and non-negative.
- an **unexplained** matrix: `max(0, |distance1 - distance2| - dash_change)`. Read it as a lower bound on real allele-call differences. Where it's `0`, the distance difference is fully explained by missing data; where it's positive, at least that many loci genuinely changed.

`dash_change` and `unexplained` use the same definition of missing (any non-integer call except a stripped `INF-<n>`) and compare the files locus by locus, so both files must list the **same loci in the same column order** (the same cgMLST scheme). If the locus counts differ, these two are skipped with a warning.

Samples present in only one of the two files are written to a missing-samples report and left out of the difference matrices, which still run over the shared samples.

**Spotting sample errors.** A sample whose reads were swapped in one run (the wrong reads used for that sample) moves away from its real neighbours and towards the sample whose reads it got. Its row of the difference matrix then holds many large values, while each of its neighbours has just one: the pair with the swapped sample. Every pair whose distances differ by at least `--large-diff` alleles is listed in `*_large_diffs.tsv`, and `*_per_sample_diff.tsv` counts them per sample, so swapped samples rise to the top. `max_abs_diff_with` usually names the sample whose reads were used. Raise `--large-diff` if many unrelated pairs are listed, for example when the two schemas have different numbers of loci and distant pairs shift with the schema size; the Bland–Altman plot shows how large that shift is.

```
jasentool compare-distances -i <FILE1.tsv> <FILE2.tsv> -o <OUTPUT_DIR>
                            [--mlst <SAMPLE_ST.csv>] [--cgmlst-dists-bin <PATH>]
                            [--min-mean-distance <N>] [--max-mean-distance <N>]
                            [--large-diff <N>]
```

| Argument | Required | Default | Description |
|----------|----------|---------|-------------|
| `-i`/`--input` | Yes | — | The two chewBBACA cgMLST allele-call TSVs, listed one after the other |
| `-o`/`--output-dir` | Yes | — | Output directory for the matrices, plots and reports (created if missing) |
| `--mlst` | No | — | `sample_name,mlst_st` CSV/TSV; enables the missing-loci-vs-ST plot |
| `--cgmlst-dists-bin` | No | `cgmlst-dists` | Path/name of the cgmlst-dists executable (Python fallback if absent) |
| `--min-mean-distance`/`--max-mean-distance` | No | — | If either is set, write an extra Bland–Altman plot zoomed to this mean-distance window (e.g. 0–100) |
| `--large-diff` | No | `200` | Pairs whose distances differ by at least this many alleles are listed in `*_large_diffs.tsv` and counted per sample |
| `-v`/`--verbose` | No | off | Verbose logging and write the plots' underlying point tables (`*_points.tsv`) for manual checking |

> `cgmlst-dists` is a separate bioconda tool, not a Python dependency. Install it through the conda `environment.yml` (or however you prefer) to use it; without it, the Python fallback runs.

**Outputs**

Every matrix has its rows and columns sorted by sample id, so the two distance matrices and the diff share the same stable ordering no matter what order the inputs were in. File names come from the input basenames (`<stem>` is the filename without extension; if both stems are the same, `_1` and `_2` are appended).

- **`<stem1>_distance_matrix.tsv`** — sample × sample mismatch-count (distance) matrix for the first file. Symmetric; diagonal is 0.
- **`<stem2>_distance_matrix.tsv`** — the same for the second file.
- **`<stem1>_vs_<stem2>_diff_matrix.tsv`** — element-wise `matrix1 - matrix2`, restricted to the samples present in both files (samples unique to one file are excluded).
- **`<stem1>_vs_<stem2>_abs_diff_matrix.tsv`** — `|matrix1 - matrix2|`.
- **`<stem1>_vs_<stem2>_dash_change_matrix.tsv`** — per pair, loci comparable in exactly one of the two files (a `-` appeared/disappeared between versions). Symmetric, non-negative. Omitted if the files' loci counts differ.
- **`<stem1>_vs_<stem2>_unexplained_matrix.tsv`** — `max(0, |diff| - dash_change)`; a lower bound on differences not attributable to missing data. Omitted if the files' loci counts differ.
- **`<stem1>_vs_<stem2>_missing_loci_per_sample.tsv`** — per-sample missing-loci counts: `sample_id, n_missing_<stem1>, n_missing_<stem2>, delta` (delta blank for samples absent from a file). Missing = any non-integer call except stripped `INF-<n>` inferred alleles.
- **`<stem1>_vs_<stem2>_schema_summary.tsv`** — sample and loci counts for each file: `file, n_samples, n_loci`. The loci counts are also logged.
- **`<stem1>_vs_<stem2>_large_diffs.tsv`** — every shared sample pair whose distances differ by at least `--large-diff`: `sample_a, sample_b, <stem1>_distance, <stem2>_distance, diff` (`diff` is file 1 minus file 2), largest difference first. Header-only when no pair reaches the threshold.
- **`<stem1>_vs_<stem2>_per_sample_diff.tsv`** — one row per shared sample: `sample_id, n_large_diffs, median_abs_diff, max_abs_diff, max_abs_diff_with`, sorted by `n_large_diffs` then `max_abs_diff`. A sample with many large-difference pairs is a likely sample error.
- **`<stem1>_vs_<stem2>_missing_samples.tsv`** — samples present in one file but not the other, hence excluded from the diff. Columns: `sample_id, present_in, missing_from` (file basenames). Always written; header-only when both files share all samples.
- **`<stem1>_clean.tsv`** / **`<stem2>_clean.tsv`** — each input sorted by sample id with the `ST` column dropped; these are what `cgmlst-dists` is run on.
- **`<stem1>_vs_<stem2>_distance_scatter.png`** — scatter of every shared sample-pair's distance in file 1 (x) vs file 2 (y), with a `y=x` identity line.
- **`<stem1>_vs_<stem2>_bland_altman.png`** — Bland–Altman of the pairwise distances: mean of the two distances (x) vs their difference (y), with the mean difference and ±1.96·SD limits.
- **`<stem1>_vs_<stem2>_bland_altman_mean_<lo>-<hi>.png`** — *only with `--min-mean-distance`/`--max-mean-distance`*. The same Bland–Altman zoomed to the given mean-distance window; the bias and ±1.96·SD lines stay computed over all pairs.
- **`<stem1>_vs_<stem2>_missing_vs_st.png`** — *only with `--mlst`*. Per-sample missing-loci counts grouped by MLST ST, with one box+points per ST for each file, to spot STs carrying more missing data.
- **`<stem1>_vs_<stem2>_distance_points.tsv`** — *only with `-v`*. One row per sample pair behind the scatter/Bland–Altman: `sample_a, sample_b, <stem1>_distance, <stem2>_distance, mean, diff`.
- **`<stem1>_vs_<stem2>_missing_vs_st_points.tsv`** — *only with `-v` and `--mlst`*. The points behind the ST plot: `sample, ST, version, n_missing`.

**Example**

```bash
jasentool compare-distances \
  -i original_chewbbaca.tsv rerun_chewbbaca.tsv \
  -o distance_comparison/
```

## validate-pipelines

```
jasentool validate-pipelines (--input-file <FILE> [...] | --input-dir <DIR>)
                              (--output-file <FILE> | --output-dir <DIR>)
                              --db-name <DB> --db-collection <COLLECTION>
                              [--address <URI>] [--prefix <PREFIX>]
                              [--combined-output] [--generate-matrix]
```

| Argument | Required | Default | Description |
|----------|----------|---------|-------------|
| `-i`/`--input-file` | Yes (or `--input-dir`) | — | Input filepath(s) |
| `--input-dir` | Yes (or `--input-file`) | — | Directory containing sample files |
| `--output-file`/`--output-dir` | Yes (one) | — | Output file or directory |
| `--db-name` | Yes | — | MongoDB database name |
| `--db-collection` | Yes | — | MongoDB collection name |
| `--address`/`--uri` | No | `mongodb://localhost:27017/` | MongoDB host address |
| `--prefix` | No | `jasentool_results_` | Prefix for output files |
| `--combined-output` | No | False | Combine all outputs into one file |
| `--generate-matrix` | No | False | Generate cgMLST matrix |

**Example**

```bash
jasentool validate-pipelines \
  --input-dir /new/results \
  --output-dir /validation/output \
  --db-name mydb \
  --db-collection samples \
  --generate-matrix
```

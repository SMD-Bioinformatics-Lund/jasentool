"""Command line interface module"""
# pylint: disable=too-many-arguments,too-many-positional-arguments

import shlex
import types
import logging
from pathlib import Path

import click

from jasentool import __version__
from jasentool.config import VERSIONS_FALLBACK
from jasentool.log import setup_logging
from jasentool.main import OptionsParser
from jasentool.rerun_software import RERUN_TOOLS


def _parser():
    return OptionsParser(__version__)


def _init_logging(verbose=False):
    """Configure logging to stdout. Subcommands call this as their first body line."""
    setup_logging(level=logging.DEBUG if verbose else logging.INFO)


def _parse_tool_versions(_ctx, _param, values):
    # pylint: disable-next=import-outside-toplevel
    from jasentool.rebuild_manifests import parse_tool_versions
    try:
        return parse_tool_versions(values)
    except ValueError as exc:
        raise click.BadParameter(str(exc)) from exc


def _parse_prefixes(_ctx, _param, values):
    # pylint: disable-next=import-outside-toplevel
    from jasentool.convert_yaml import parse_prefixes
    try:
        parse_prefixes(values)
        return values
    except ValueError as exc:
        raise click.BadParameter(str(exc)) from exc


@click.group()
@click.version_option(__version__)
def cli():
    """Multipurpose tool for the JASEN pipeline and Bonsai."""


@cli.command('find')
@click.option('-q', '--query', required=True, multiple=True, help='Sample query')
@click.option('--db-name', required=True, help='MongoDB database name')
@click.option('--db-collection', required=True, help='MongoDB collection name')
@click.option('-o', '--output-file', default=None, help='Path to output file')
@click.option('--output-dir', default=None, help='Path to output directory')
@click.option('--combined-output', is_flag=True, default=False,
              help='Combine all outputs into one output')
@click.option('--address', '--uri', default='mongodb://localhost:27017/',
              help='MongoDB address')
@click.option('--prefix', default='jasentool_results_', help='Output file prefix')
def find_cmd(query, db_name, db_collection, output_file, output_dir,
             combined_output, address, prefix):
    """Find sample from given MongoDB."""
    _init_logging()
    if not output_file and not output_dir:
        raise click.UsageError("One of --output-file or --output-dir is required.")
    if output_file and output_dir:
        raise click.UsageError("--output-file and --output-dir are mutually exclusive.")
    options = types.SimpleNamespace(
        query=list(query), db_name=db_name, db_collection=db_collection,
        output_file=output_file, output_dir=output_dir,
        combined_output=combined_output, address=address, prefix=prefix,
    )
    _parser().find(options)


@cli.command('validate-pipelines')
@click.option('-i', '--input-file', multiple=True, default=None,
              help='Input filepath(s)')
@click.option('--input-dir', default=None,
              help='Path to directory containing sample files')
@click.option('-o', '--output-file', default=None, help='Path to output file')
@click.option('--output-dir', default=None, help='Path to output directory')
@click.option('--db-name', required=True, help='MongoDB database name')
@click.option('--db-collection', required=True, help='MongoDB collection name')
@click.option('--combined-output', is_flag=True, default=False,
              help='Combine all outputs into one output')
@click.option('--generate-matrix', is_flag=True, default=False,
              help='Generate cgMLST matrix')
@click.option('--address', '--uri', default='mongodb://localhost:27017/',
              help='MongoDB address')
@click.option('--prefix', default='jasentool_results_', help='Output file prefix')
def validate_pipelines_cmd(input_file, input_dir, output_file, output_dir, db_name,
                           db_collection, combined_output, generate_matrix, address, prefix):
    """Compare results from new pipeline to old results."""
    _init_logging()
    if not input_file and not input_dir:
        raise click.UsageError("One of --input-file or --input-dir is required.")
    if input_file and input_dir:
        raise click.UsageError("--input-file and --input-dir are mutually exclusive.")
    if not output_file and not output_dir:
        raise click.UsageError("One of --output-file or --output-dir is required.")
    if output_file and output_dir:
        raise click.UsageError("--output-file and --output-dir are mutually exclusive.")
    options = types.SimpleNamespace(
        input_file=list(input_file) if input_file else None,
        input_dir=input_dir,
        output_file=output_file, output_dir=output_dir,
        db_name=db_name, db_collection=db_collection,
        combined_output=combined_output, generate_matrix=generate_matrix,
        address=address, prefix=prefix,
    )
    _parser().validate_pipelines(options)


@cli.command('identify-missing')
@click.option('-o', '--output-file', required=True, help='Path to output file')
@click.option('--cgviz-db-name', '--db-name', default='cgviz', show_default=True,
              help='cgviz MongoDB database name')
@click.option('--cgviz-db-collection', '--db-collection', default='sample', show_default=True,
              help='cgviz MongoDB collection name')
@click.option('--cgviz-address', '--cgviz-uri', default='mongodb://localhost:27017/',
              help='cgviz MongoDB address')
@click.option('--analysis-dir', default=None,
              help='Analysis results dir containing JASEN results')
@click.option('--restore-dir', default='/fs2/seqdata/restored',
              help='Directory to restore spring files to')
@click.option('--restore-file', default=None, help='Filepath for bash restore script')
@click.option('--missing-log', default='missing_samples.log',
              help='File containing missing files')
@click.option('--assay', default='jasen-saureus-dev', help='Assay for JASEN to run')
@click.option('--platform', default='illumina', help='Sequencing platform')
@click.option('--sample-sheet', is_flag=True, default=False, help='Sample sheet input')
@click.option('--alter-sample-id', is_flag=True, default=False,
              help='Alter sample ID to be LIMS ID + sequencing run')
@click.option('-i', '--input-file', multiple=True, default=None, help='Input filepath(s)')
@click.option('--compare-bonsai', is_flag=True, default=False,
              help='Compare cgviz QC-approved samples against Bonsai')
@click.option('--bonsai-db-name', default='bonsai', show_default=True,
              help='Bonsai MongoDB database name')
@click.option('--bonsai-db-collection', default='sample', show_default=True,
              help='Bonsai MongoDB collection holding samples')
@click.option('--bonsai-address', '--bonsai-uri', default='mongodb://localhost:27017/',
              help='Bonsai MongoDB address')
@click.option('--bonsai-profile', default='staphylococcus_aureus', show_default=True,
              help='Bonsai analysis profile to compare against cgviz')
def identify_missing_cmd(output_file, cgviz_db_name, cgviz_db_collection, cgviz_address,
                         analysis_dir, restore_dir, restore_file, missing_log, assay,
                         platform, sample_sheet, alter_sample_id, input_file,
                         compare_bonsai, bonsai_db_name, bonsai_db_collection,
                         bonsai_address, bonsai_profile):
    """Find missing sample data from old runs."""
    _init_logging()
    options = types.SimpleNamespace(
        output_file=output_file, cgviz_db_name=cgviz_db_name,
        cgviz_db_collection=cgviz_db_collection, cgviz_address=cgviz_address,
        analysis_dir=analysis_dir, restore_dir=restore_dir, restore_file=restore_file,
        missing_log=missing_log, assay=assay, platform=platform,
        sample_sheet=sample_sheet, alter_sample_id=alter_sample_id,
        input_file=list(input_file) if input_file else None,
        compare_bonsai=compare_bonsai, bonsai_db_name=bonsai_db_name,
        bonsai_db_collection=bonsai_db_collection,
        bonsai_address=bonsai_address, bonsai_profile=bonsai_profile,
    )
    _parser().identify_missing(options)


@cli.command('transform-file-format')
@click.option('-i', '--input-file', required=True, multiple=True,
              help='Path to targets TSV file')
@click.option('-o', '--output-file', required=True, help='Path to output file')
@click.option('-f', '--out-format', default='bed', help='Output format')
@click.option('-a', '--accession', default=None, help='Accession number')
def transform_file_format_cmd(input_file, output_file, out_format, accession):
    """Transform file format from cgmlst.org target file to bed file."""
    _init_logging()
    options = types.SimpleNamespace(
        input_file=list(input_file), output_file=output_file,
        out_format=out_format, accession=accession,
    )
    _parser().transform_file_format(options)


@cli.command('reformat-csv')
@click.option('-v', '--verbose', is_flag=True, default=False, help='Enable debug logging')
@click.option('--csv-file', required=True, help='Path to bjorn CSV file')
@click.option('-o', '--output-file', required=True, help='Path to fixed output CSV file')
@click.option('--sh-file', default=None, help='Path to bjorn SH file')
@click.option('--remote-dir', default='/fs1/bjorn/jasen',
              help='Remote directory for spring files')
@click.option('--remote-hostname', default='rs-fe1.lunarc.lu.se',
              help='Remote hostname')
@click.option('--remote', is_flag=True, default=False, help='Remote copy')
@click.option('--auto-start', is_flag=True, default=False,
              help='Automatically start')
@click.option('--alter-sample-id', is_flag=True, default=False,
              help='Alter sample ID to be LIMS ID + sequencing run')
def reformat_csv_cmd(verbose, csv_file, output_file, sh_file, remote_dir, remote_hostname,
                     remote, auto_start, alter_sample_id):
    """Reformat bjorn microbiology CSV file."""
    _init_logging(verbose)
    options = types.SimpleNamespace(
        csv_file=csv_file, output_file=output_file, sh_file=sh_file,
        remote_dir=remote_dir, remote_hostname=remote_hostname,
        remote=remote, auto_start=auto_start, alter_sample_id=alter_sample_id,
    )
    _parser().reformat_csv(options)


@cli.command('converge-catalogues')
@click.option('--output-dir', default=None, help='Path to output directory')
@click.option('--save-dbs', is_flag=True, default=False,
              help='Save all intermediary DBs created for TBProfiler DB convergence')
def converge_catalogues_cmd(output_dir, save_dbs):
    """Converge TB mutation catalogues."""
    _init_logging()
    options = types.SimpleNamespace(output_dir=output_dir, save_dbs=save_dbs)
    _parser().converge_catalogues(options)


@cli.command('post-align-qc')
@click.option('--sample-id', required=True, help='Sample ID')
@click.option('--bam-file', required=True, help='Input BAM file')
@click.option('-o', '--output-file', required=True, help='Path to QC JSON output file')
@click.option('--bed-file', default=None, help='Input BED file')
@click.option('--cpus', default=2, type=int, help='Number of CPUs')
def post_align_qc_cmd(sample_id, bam_file, output_file, bed_file, cpus):
    """Run QC on BWA alignment."""
    _init_logging()
    options = types.SimpleNamespace(
        sample_id=sample_id, bam=bam_file,
        output_file=output_file, bed=bed_file, cpus=cpus,
    )
    _parser().post_align_qc(options)


@cli.command('count-reads')
@click.option('--fastq1', required=True, help='Path to R1 FASTQ file')
@click.option('--fastq2', default=None, help='Path to R2 FASTQ file (optional, paired-end)')
@click.option('-o', '--output-file', required=True, help='Path to JSON output file')
@click.option('--sample-id', default=None, help='Sample ID')
def count_reads_cmd(fastq1, fastq2, output_file, sample_id):
    """Count reads in FASTQ file(s)."""
    _init_logging()
    input_files = [fastq1] if fastq2 is None else [fastq1, fastq2]
    options = types.SimpleNamespace(
        input_file=input_files, output_file=output_file, sample_id=sample_id,
    )
    _parser().count_reads(options)


@cli.command('download-ncbi')
@click.option('-i', '--accession', required=True, multiple=True,
              help='NCBI accession number(s)')
@click.option('-o', '--output-dir', required=True, help='Output directory')
@click.option('--bwa-index', is_flag=True, default=False, help='Run bwa index')
@click.option('--fai-index', is_flag=True, default=False, help='Run samtools faidx')
@click.option('--clean', is_flag=True, default=False,
              help='Clear output directory before download')
def download_ncbi_cmd(accession, output_dir, bwa_index, fai_index, clean):
    """Download genome FASTA and GFF from NCBI Datasets v2 API."""
    _init_logging()
    options = types.SimpleNamespace(
        accession=list(accession), output_dir=output_dir,
        bwa_index=bwa_index, fai_index=fai_index, clean=clean,
    )
    _parser().download_ncbi(options)


@cli.command('concatenate-files')
@click.option('-i', '--input', 'input_files', required=True, multiple=True,
              help='Input YAML file(s) to concatenate')
@click.option('-o', '--output-file', required=True, help='Path to output YAML file')
def concatenate_files_cmd(input_files, output_file):
    """Concatenate multiple YAML files (e.g. versions.yml) into one."""
    _init_logging()
    options = types.SimpleNamespace(input_files=list(input_files), output_file=output_file)
    _parser().concatenate_files(options)


@cli.command('create-yaml')
@click.option('--amrfinder', type=click.Path(), default=None)
@click.option('--bam', type=click.Path(), default=None)
@click.option('--bai', type=click.Path(), default=None)
@click.option('--bracken', type=click.Path(), default=None)
@click.option('--chewbbaca', type=click.Path(), default=None)
@click.option('--database-info', type=click.Path(), multiple=True,
              help='JASEN *_meta.json database version file; repeat for multiple')
@click.option('--emmtyper', type=click.Path(), default=None)
@click.option('--gambitcore', type=click.Path(), default=None)
@click.option('--groups', multiple=True, required=True)
@click.option('--jasen-version', default=None,
              help='JASEN release, used to fill database versions a meta file lacks. '
                   'Defaults to the version in --nextflow-run-info.')
@click.option('--kleborate', type=click.Path(), default=None)
@click.option('--kleborate-hamronization', type=click.Path(), default=None)
@click.option('--kraken', type=click.Path(), default=None)
@click.option('--lims-id', default=None)
@click.option('--mlst', type=click.Path(), default=None)
@click.option('--mykrobe', type=click.Path(), default=None)
@click.option('--nanoplot', type=click.Path(), default=None)
@click.option('--nextflow-run-info', type=click.Path(), default=None)
@click.option('--plasmidfinder', type=click.Path(), default=None)
@click.option('--plasmidfinder-genome-hits', type=click.Path(), default=None)
@click.option('--plasmidfinder-plasmid-seqs', type=click.Path(), default=None)
@click.option('--postalignqc', type=click.Path(), default=None)
@click.option('--samtools-bedcov', type=click.Path(), default=None)
@click.option('--samtools-stats', type=click.Path(), default=None)
@click.option('--quast', type=click.Path(), default=None)
@click.option('--ref-genome-annotation', type=click.Path(), default=None)
@click.option('--ref-genome-sequence', type=click.Path(), default=None)
@click.option('--reference-genome-accession', default=None,
              help='Reference genome assembly accession (e.g. GCF_000012045.1) to record in '
                   'the manifest. Must match a reference genome registered in Bonsai.')
@click.option('--resfinder', type=click.Path(), default=None)
@click.option('--sample-id', required=True)
@click.option('--sample-name', required=True)
@click.option('--samtools', type=click.Path(), default=None)
@click.option('--sccmec', type=click.Path(), default=None)
@click.option('--serotypefinder', type=click.Path(), default=None)
@click.option('--shigapass', type=click.Path(), default=None)
@click.option('--shigatyper', type=click.Path(), default=None)
@click.option('--ska-index', type=click.Path(), default=None)
@click.option('--sourmash-signature', type=click.Path(), default=None)
@click.option('--spatyper', type=click.Path(), default=None)
@click.option('--tb-grading-rules-bed', type=click.Path(), default=None)
@click.option('--tbdb-bed', type=click.Path(), default=None)
@click.option('--tbprofiler', type=click.Path(), default=None)
@click.option('--vcf', type=click.Path(), default=None)
@click.option('--versions', type=click.Path(), default=None)
@click.option('--virulencefinder', type=click.Path(), default=None)
@click.option('-o', '--output', required=True, type=click.Path())
def create_yaml_cmd(amrfinder, bam, bai, bracken, chewbbaca, database_info, emmtyper, gambitcore,
                    groups, jasen_version,
                    kleborate, kleborate_hamronization, kraken, lims_id, mlst,
                    mykrobe, nanoplot, nextflow_run_info, plasmidfinder,
                    plasmidfinder_genome_hits, plasmidfinder_plasmid_seqs,
                    postalignqc, quast,
                    ref_genome_annotation, ref_genome_sequence,
                    reference_genome_accession, resfinder,
                    sample_id, sample_name, samtools, samtools_bedcov,
                    samtools_stats, sccmec, serotypefinder, shigapass,
                    shigatyper, ska_index, sourmash_signature,
                    spatyper, tb_grading_rules_bed, tbdb_bed, tbprofiler,
                    vcf, versions, virulencefinder, output):
    """Create YAML input file for Bonsai upload."""
    _init_logging()
    options = types.SimpleNamespace(
        amrfinder=amrfinder, bam=bam, bai=bai, bracken=bracken, chewbbaca=chewbbaca,
        database_info=database_info,
        emmtyper=emmtyper, gambitcore=gambitcore, groups=groups, jasen_version=jasen_version,
        kleborate=kleborate, kleborate_hamronization=kleborate_hamronization,
        kraken=kraken, lims_id=lims_id, mlst=mlst, mykrobe=mykrobe,
        nanoplot=nanoplot, nextflow_run_info=nextflow_run_info,
        plasmidfinder=plasmidfinder,
        plasmidfinder_genome_hits=plasmidfinder_genome_hits,
        plasmidfinder_plasmid_seqs=plasmidfinder_plasmid_seqs,
        postalignqc=postalignqc,
        quast=quast,
        ref_genome_annotation=ref_genome_annotation,
        ref_genome_sequence=ref_genome_sequence,
        reference_genome_accession=reference_genome_accession, resfinder=resfinder,
        sample_id=sample_id, sample_name=sample_name, samtools=samtools,
        samtools_bedcov=samtools_bedcov, samtools_stats=samtools_stats,
        sccmec=sccmec, serotypefinder=serotypefinder, shigapass=shigapass,
        shigatyper=shigatyper, ska_index=ska_index,
        sourmash_signature=sourmash_signature, spatyper=spatyper,
        tb_grading_rules_bed=tb_grading_rules_bed, tbdb_bed=tbdb_bed,
        tbprofiler=tbprofiler, vcf=vcf, versions=versions,
        virulencefinder=virulencefinder, output=output,
    )
    _parser().create_yaml(options)


@cli.command('convert-yaml')
@click.option('-i', '--input', 'input_file', required=True,
              type=click.Path(exists=True, dir_okay=False),
              help='analysis_yaml/<sample_id>_bonsai.yaml from JASEN 1.1.x, or '
                   'analysis_yaml/<sample_id>.yaml from 1.2.0')
@click.option('-o', '--output', required=True, type=click.Path(),
              help='Path to the converted manifest (not the input file)')
@click.option('--versions', type=click.Path(exists=True, dir_okay=False), default=None,
              help="The run's versions.yml; without it, the JASEN release's tool versions are used")
@click.option('--jasen-version', type=click.Choice(sorted(VERSIONS_FALLBACK)), default=None,
              help="JASEN release whose tool and database versions fill gaps "
                   "(default: read from the YAML's nextflow_run_info)")
@click.option('--replace-prefix', multiple=True, metavar='OLD=NEW', callback=_parse_prefixes,
              help='Rewrite paths starting with OLD to start with NEW (repeatable)')
@click.option('--reference-genome-accession', default=None,
              help="Reference genome assembly accession (e.g. GCF_000012045.1) for IGV tracks "
                   "(default: from the name of the YAML's ref_genome_sequence)")
def convert_yaml_cmd(input_file, output, versions, jasen_version, replace_prefix,
                     reference_genome_accession):
    """Convert a JASEN 1.1.x/1.2.0 Bonsai YAML into the create-yaml manifest format."""
    _init_logging()
    options = types.SimpleNamespace(
        input=input_file, output=output, versions=versions, jasen_version=jasen_version,
        replace_prefix=replace_prefix, reference_genome_accession=reference_genome_accession,
    )
    try:
        _parser().convert_yaml(options)
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc


@cli.command('format-cdm')
@click.argument('manifest', type=click.Path(exists=True, dir_okay=False))
@click.option('-o', '--output-file', default=None, help='Path to output file')
def format_cdm_cmd(manifest, output_file):
    """Build a CDM input file from a JASEN sample manifest (e.g. created by create-yaml)."""
    _init_logging()
    options = types.SimpleNamespace(manifest=manifest, output_file=output_file)
    _parser().format_cdm(options)


@cli.command('minority-report')
@click.option('--mpileup', required=True, type=click.Path(exists=True),
              help='Input mpileup file (.mpileup or .mpileup.gz)')
@click.option('--blacklist', default=None, type=click.Path(exists=True),
              help='Optional blacklist TSV file of positions to exclude')
@click.option('-o', '--output', required=True, help='Output path stem (no extension)')
def minority_report_cmd(mpileup, blacklist, output):
    """Compute minority base frequency distribution from a samtools mpileup file."""
    _init_logging()
    options = types.SimpleNamespace(mpileup=mpileup, blacklist=blacklist, output=output)
    _parser().minority_report(options)


@cli.command('create-blacklist')
@click.option('-v', '--verbose', is_flag=True, default=False, help='Enable debug logging')
@click.option('-i', '--input-file', default=None,
              help='Text file containing BAM file paths (one per line)')
@click.option('--input-dir', default=None,
              help='Directory containing *.bam files')
@click.option('--output-dir', required=True, help='Directory for intermediate files')
@click.option('-o', '--output-file', required=True, help='Path to the output blacklist TSV')
@click.option('--bed-file', default=None, type=click.Path(exists=True),
              help='BED file passed to samtools mpileup -l')
@click.option('--samtools', default='samtools', show_default=True,
              help='Path or name of the samtools executable')
@click.option('--sample-pattern', default='.*', show_default=True,
              help='Regex to filter sample names included in blacklist aggregation')
@click.option('--min-freq', default=0.05, show_default=True, type=float,
              help='Minimum minority frequency to count a position')
@click.option('--min-count', default=5, show_default=True, type=int,
              help='Minimum number of samples a position must appear in to enter the blacklist')
def create_blacklist_cmd(verbose, input_file, input_dir, output_dir, output_file,
                         bed_file, samtools, sample_pattern, min_freq, min_count):
    """Create a minority variant blacklist from a set of BAM files."""
    _init_logging(verbose)
    if not input_file and not input_dir:
        raise click.UsageError("One of --input-file or --input-dir is required.")
    if input_file and input_dir:
        raise click.UsageError("--input-file and --input-dir are mutually exclusive.")
    options = types.SimpleNamespace(
        input_file=input_file, input_dir=input_dir,
        output_dir=output_dir, output_file=output_file,
        bed_file=bed_file, samtools=samtools,
        sample_pattern=sample_pattern, min_freq=min_freq, min_count=min_count,
    )
    _parser().create_blacklist(options)


@cli.command('check-backup')
@click.option('--profile', required=True,
              help='JASEN profile name, e.g. staphylococcus_aureus')
@click.option('--backup-dir', required=True,
              type=click.Path(exists=True, file_okay=False),
              help='Root of the backup storage tree')
@click.option('--db-name', required=True,
              help='Bonsai MongoDB database name')
@click.option('--db-collection', required=True,
              help='Bonsai MongoDB collection name')
@click.option('--db-collection-groups', default='sample_group', show_default=True,
              help='Bonsai MongoDB collection holding sample_group docs')
@click.option('--address', '--uri', default='mongodb://localhost:27017/',
              help='Bonsai MongoDB address')
@click.option('--check-orphans', is_flag=True, default=False,
              help='After scanning, also list files in the backup tree that do '
                   'not match any expected <sample_id><mask><file_ext>')
@click.option('-o', '--output-file', required=True,
              help='Path to summary CSV; per-file missing CSV uses the same stem')
def check_backup_cmd(profile, backup_dir, db_name, db_collection, db_collection_groups,
                     address, check_orphans, output_file):
    """Cross-check Bonsai samples against the backup storage tree."""
    _init_logging()
    options = types.SimpleNamespace(
        profile=profile, backup_dir=backup_dir, db_name=db_name,
        db_collection=db_collection, db_collection_groups=db_collection_groups,
        address=address,
        check_orphans=check_orphans, output_file=output_file,
    )
    _parser().check_backup(options)


@cli.command('rebuild-manifests')
@click.option('--profile', required=True,
              help='JASEN profile name, e.g. staphylococcus_aureus')
@click.option('--backup-dir', required=True,
              type=click.Path(exists=True, file_okay=False),
              help='Root of the backup storage tree')
@click.option('--symlink-dir', default=None,
              type=click.Path(exists=True, file_okay=False),
              help='Root of the JASEN symlink tree (params.symlink_dir). When set, the bam, bai, '
                   'vcf, sourmash signature and ska index are taken from here instead of the '
                   'backup tree, so their paths are ones Bonsai can read.')
@click.option('--db-name', default=None,
              help='Bonsai MongoDB database name (required unless --no-bonsai)')
@click.option('--db-collection', default=None,
              help='Bonsai MongoDB collection name (required unless --no-bonsai)')
@click.option('--db-collection-groups', default='sample_group', show_default=True,
              help='Bonsai MongoDB collection holding sample_group docs')
@click.option('--address', '--uri', default='mongodb://localhost:27017/',
              help='Bonsai MongoDB address')
@click.option('--no-bonsai', is_flag=True, default=False,
              help='Discover samples by scanning the backup tree instead of querying Bonsai. '
                   'sample_name falls back to sample_id; lims_id is left unset.')
@click.option('--sample-id', default=None,
              help='If set, only rebuild the manifest for this sample_id (e.g. to test on one '
                   'sample before a full run)')
@click.option('--jasen-version', type=click.Choice(sorted(VERSIONS_FALLBACK)), default=None,
              help='JASEN release the samples were run with, overriding the version in each '
                   "sample's analysis_meta.json. Fills a tool or database version the backup "
                   'tree lacks from what that release pinned (the tree always wins).')
@click.option('--tool-version', 'tool_versions', multiple=True, metavar='TOOL=VERSION',
              callback=_parse_tool_versions,
              help='Version to record for TOOL in every manifest, replacing the backup tree '
                   "and the release's pinned version, e.g. after rerun-software. Repeatable.")
@click.option('--reference-genome-accession', default=None,
              help='Reference genome assembly accession (e.g. GCF_000012045.1) to stamp on '
                   'every manifest. Must match a reference genome registered in Bonsai.')
@click.option('-o', '--output-dir', required=True, type=click.Path(),
              help='Directory to write <sample_id>_bonsai.yaml, <sample_id>_versions.yml and '
                   'rebuild_manifests_failed.csv (samples missing required outputs)')
@click.option('--force', is_flag=True, default=False,
              help='Overwrite manifests already in --output-dir. By default a sample whose '
                   '<sample_id>_bonsai.yaml already exists is skipped.')
def rebuild_manifests_cmd(profile, backup_dir, symlink_dir, db_name, db_collection,
                          db_collection_groups, address, no_bonsai, sample_id, jasen_version,
                          tool_versions, reference_genome_accession, output_dir, force):
    """Rebuild Bonsai manifest YAMLs (and merged versions.yml) from the backup storage tree."""
    _init_logging()
    if not no_bonsai and not (db_name and db_collection):
        raise click.UsageError(
            "--db-name and --db-collection are required unless --no-bonsai is set"
        )
    options = types.SimpleNamespace(
        profile=profile, backup_dir=backup_dir, symlink_dir=symlink_dir,
        db_name=db_name,
        db_collection=db_collection, db_collection_groups=db_collection_groups,
        address=address, no_bonsai=no_bonsai, sample_id=sample_id, jasen_version=jasen_version,
        tool_versions=tool_versions,
        reference_genome_accession=reference_genome_accession, output_dir=output_dir,
        force=force,
    )
    _parser().rebuild_manifests(options)


_RERUN_TOOL_ONLY = {
    "pointfinder_db": ("--pointfinder-db", {"resfinder"}),
    "training_file": ("--training-file", {"chewbbaca"}),
    "db": ("--db", {"amrfinder", "chewbbaca", "resfinder", "tbprofiler"}),
}
_RERUN_REQUIRED = {
    "chewbbaca": [("db", "--db")],
    "amrfinder": [("profile", "--profile")],
    "resfinder": [("db", "--db"), ("pointfinder_db", "--pointfinder-db"), ("profile", "--profile")],
    "shigatyper": [],
    "tbprofiler": [],
}


@cli.command('rerun-software')
@click.option('--tool', required=True, type=click.Choice(RERUN_TOOLS),
              help='Tool to re-run')
@click.option('-i', '--input', 'input_csv', required=True, type=click.Path(),
              help='CSV of inputs. chewbbaca: <stem>_masked_assemblies.csv and amrfinder: '
                   '<stem>_assemblies.csv, both from check-backup; resfinder, shigatyper and '
                   'tbprofiler: a JASEN samplesheet (id, platform, read1, read2)')
@click.option('-o', '--output-dir', required=True, type=click.Path(),
              help='Directory for the results, named as JASEN names them')
@click.option('--profile', default=None,
              help='JASEN profile, e.g. escherichia_coli. Required for amrfinder and resfinder, '
                   'which take their organism/species from it. When the CSV has a profile '
                   'column, only matching rows are run')
@click.option('--db', default=None, type=click.Path(),
              help='chewbbaca: schema directory (required); amrfinder: database directory; '
                   'resfinder: ResFinder database (required); tbprofiler: --external_db, a file '
                   'prefix for TB-Profiler 6 or a directory for 7')
@click.option('--pointfinder-db', default=None, type=click.Path(),
              help='resfinder: PointFinder database (required)')
@click.option('--training-file', default=None, type=click.Path(),
              help='chewbbaca: Prodigal training file (--ptf)')
@click.option('--cpus', default=4, show_default=True, type=click.IntRange(min=1),
              help='Threads per run (chewbbaca --cpu, amrfinder and tbprofiler --threads)')
@click.option('--jobs', default=1, show_default=True, type=click.IntRange(min=1),
              help='Samples run at the same time (all tools but chewbbaca)')
@click.option('--bin', 'bin_cmd', default=None,
              help='Command that runs the tool (default: chewie, amrfinder, '
                   '"python -m resfinder", shigatyper or tb-profiler)')
@click.option('--singularity-image', default=None, type=click.Path(),
              help='If set, run the tool as `singularity exec <image> ...`')
@click.option('--singularity-bind', default=None,
              help='Comma-separated bind list passed to `singularity exec --bind` '
                   '(e.g. "/media/isilon,/data,/scratch"). Only used with --singularity-image.')
def rerun_software_cmd(tool, input_csv, output_dir, profile, db, pointfinder_db,
                       training_file, cpus, jobs, bin_cmd, singularity_image, singularity_bind):
    """Re-run chewbbaca, amrfinder, resfinder, shigatyper or tbprofiler on backed-up inputs."""
    _init_logging()
    options = types.SimpleNamespace(
        tool=tool, input=input_csv, output_dir=output_dir, profile=profile, db=db,
        pointfinder_db=pointfinder_db, training_file=training_file, cpus=cpus, jobs=jobs,
        bin=bin_cmd, singularity_image=singularity_image, singularity_bind=singularity_bind,
    )
    for field, (flag, tools) in _RERUN_TOOL_ONLY.items():
        if getattr(options, field) and tool not in tools:
            raise click.UsageError(f"{flag} is not used by --tool {tool}")
    for field, flag in _RERUN_REQUIRED[tool]:
        if not getattr(options, field):
            raise click.UsageError(f"--tool {tool} requires {flag}")
    if jobs > 1 and tool == "chewbbaca":
        raise click.UsageError("--jobs is not used by --tool chewbbaca, which runs as one batch")
    _parser().rerun_software(options)


@cli.command('rerun-chewbbaca', hidden=True)
@click.option('--masked-assemblies', required=True, type=click.Path())
@click.option('--schema-dir', required=True, type=click.Path())
@click.option('--output-dir', required=True, type=click.Path())
@click.option('--training-file', default=None, type=click.Path())
@click.option('--cpus', default=4, show_default=True, type=int)
@click.option('--chewie-bin', default='chewie', show_default=True)
@click.option('--singularity-image', default=None, type=click.Path())
@click.option('--singularity-bind', default=None)
@click.option('--profile-filter', default=None)
def rerun_chewbbaca_cmd(masked_assemblies, schema_dir, output_dir, training_file,
                        cpus, chewie_bin, singularity_image, singularity_bind,
                        profile_filter):
    """Old name for `rerun-software --tool chewbbaca`."""
    _init_logging()
    options = types.SimpleNamespace(
        tool="chewbbaca", input=masked_assemblies, output_dir=output_dir,
        profile=profile_filter, db=schema_dir, pointfinder_db=None,
        training_file=training_file, cpus=cpus, jobs=1, bin=shlex.quote(chewie_bin),
        singularity_image=singularity_image, singularity_bind=singularity_bind,
    )
    _parser().rerun_software(options)


_BONSAI_OPTIONS = {"db_name": "--db-name", "db_collection": "--db-collection",
                   "address": "--address"}


@cli.command('compare-results')
@click.option('--input-dir', required=True, type=click.Path(exists=True, file_okay=False),
              help='Root of a JASEN results or backup tree, whose tb-profiler outputs are read '
                   'from <input-dir>/mtuberculosis/tbprofiler_mergedb/, or a directory of '
                   '<sample_id>_tbprofiler.json files from rerun-software')
@click.option('--baseline-dir', default=None, type=click.Path(exists=True, file_okay=False),
              help='Compare with the tb-profiler outputs in this directory instead of Bonsai, '
                   'including WHO groups and drug calls. Laid out like --input-dir')
@click.option('--db-name', default='bonsai', show_default=True,
              help='Bonsai v2 MongoDB database name')
@click.option('--db-collection', default='sample', show_default=True,
              help='Bonsai v2 MongoDB sample collection')
@click.option('--address', '--uri', default='mongodb://localhost:27017/', show_default=True,
              help='Bonsai MongoDB address')
@click.option('--sample-id', 'sample_ids', multiple=True,
              help='Only compare this sample; repeat for several')
@click.option('-o', '--output-prefix', required=True, type=click.Path(),
              help='Writes <prefix>_summary.csv and <prefix>_differences.csv, or with '
                   '--baseline-dir <prefix>_summary.csv, <prefix>_who_groups.csv and '
                   '<prefix>_drug_calls.csv')
@click.pass_context
def compare_results_cmd(ctx, input_dir, baseline_dir, db_name, db_collection, address,
                        sample_ids, output_prefix):
    """Compare a TB run's tb-profiler results with Bonsai v2 or another run."""
    _init_logging()
    if baseline_dir:
        for name, flag in _BONSAI_OPTIONS.items():
            if ctx.get_parameter_source(name) is not click.core.ParameterSource.DEFAULT:
                raise click.UsageError(f"{flag} is not used with --baseline-dir")
    options = types.SimpleNamespace(
        input_dir=input_dir, baseline_dir=baseline_dir, db_name=db_name,
        db_collection=db_collection, address=address, sample_ids=list(sample_ids),
        output_prefix=output_prefix,
    )
    _parser().compare_results(options)


@cli.command('compare-distances')
@click.option('-i', '--input', 'input_files', required=True, nargs=2,
              type=click.Path(exists=True, dir_okay=False),
              help='Two chewBBACA cgMLST allele-call TSVs (sample_id in column 1, loci '
                   'calls after); same sample names in both')
@click.option('-o', '--output-dir', required=True, type=click.Path(),
              help='Output directory for the two distance matrices and their difference')
@click.option('--mlst', default=None, type=click.Path(exists=True, dir_okay=False),
              help='Optional sample_name,mlst_st CSV/TSV; enables the missing-loci-vs-ST plot')
@click.option('--cgmlst-dists-bin', default='cgmlst-dists', show_default=True,
              help='Path or name of the cgmlst-dists executable (Python fallback if absent)')
@click.option('--min-mean-distance', default=None, type=float,
              help='Lower bound on the Bland-Altman mean-distance (x) axis for an extra '
                   'zoomed plot written alongside the full-range one')
@click.option('--max-mean-distance', default=None, type=float,
              help='Upper bound on the Bland-Altman mean-distance (x) axis for an extra '
                   'zoomed plot (e.g. 50 or 100, the clinically relevant band)')
@click.option('--large-diff', default=200, show_default=True, type=float,
              help='Sample pairs whose distances differ by at least this many alleles are '
                   'listed in *_large_diffs.tsv and counted per sample in '
                   '*_per_sample_diff.tsv')
@click.option('-v', '--verbose', is_flag=True, default=False,
              help='Verbose logging and write the underlying plot point tables (*_points.tsv) '
                   'so individual points can be checked by hand')
def compare_distances_cmd(input_files, output_dir, mlst, cgmlst_dists_bin,
                          min_mean_distance, max_mean_distance, large_diff, verbose):
    """Build cgMLST distance matrices for two chewBBACA tables and their difference."""
    _init_logging(verbose)
    options = types.SimpleNamespace(
        file1=input_files[0], file2=input_files[1], output_dir=output_dir,
        mlst=mlst, cgmlst_dists_bin=cgmlst_dists_bin,
        min_mean_distance=min_mean_distance, max_mean_distance=max_mean_distance,
        large_diff=large_diff, verbose=verbose,
    )
    _parser().compare_distances(options)


@cli.command('annotate-delly')
@click.option('-v', '--vcf', required=True, type=click.Path(exists=True, path_type=Path),
              help='Delly VCF/BCF to annotate')
@click.option('-b', '--bed', required=True, type=click.Path(exists=True, path_type=Path),
              help='Tabix-indexed BED file with gene annotations')
@click.option('-o', '--output', required=True, type=click.Path(writable=True, path_type=Path),
              help='Output annotated VCF path')
def annotate_delly_cmd(vcf, bed, output):
    """Annotate Delly structural variants with gene and locus_tag from a BED file."""
    _init_logging()
    options = types.SimpleNamespace(vcf=vcf, bed=bed, output=output)
    _parser().annotate_delly(options)


@cli.command('download-bigsdb')
@click.option('--url', default=None, help='API endpoint URL')
@click.option('--site', type=click.Choice(['PubMLST', 'Pasteur']), default=None,
              help='BIGSdb site')
@click.option('--key-name', required=True, help='API key name (unique per site)')
@click.option('--output-dir', default=None,
              help='Directory for per-locus FASTA files (--download-scheme)')
@click.option('--token-dir', default='./.bigsdb_tokens', show_default=True,
              help='Token storage directory')
@click.option('--db', default=None, help='Database config (setup only)')
@click.option('--setup', is_flag=True, default=False, help='Initial OAuth1 setup')
@click.option('--download-scheme', is_flag=True, default=False,
              help='Download all scheme loci')
@click.option('--force', is_flag=True, default=False,
              help='Re-download existing files (--download-scheme)')
@click.option('--cron', is_flag=True, default=False,
              help='Non-interactive / cron mode')
@click.option('--method', type=click.Choice(['GET', 'POST']), default='GET',
              show_default=True, help='HTTP method')
@click.option('--output-file', default=None, help='Save single response to this file')
def download_bigsdb_cmd(url, site, key_name, output_dir, token_dir, db, setup,
                        download_scheme, force, cron, method, output_file):
    """Download cgMLST scheme alleles from PubMLST or BIGSdb Pasteur via OAuth1."""
    _init_logging()
    options = types.SimpleNamespace(
        url=url, site=site, key_name=key_name, output_dir=output_dir,
        token_dir=token_dir, db=db, setup=setup, download_scheme=download_scheme,
        force=force, cron=cron, method=method, output_file=output_file,
    )
    _parser().download_bigsdb(options)

"""Tests for convert-yaml."""
import json
import types

import pytest
import yaml
from click.testing import CliRunner

from jasentool.cdm.io_manifest import read_manifest
from jasentool.cdm.loader import parse_base_results_from_manifest
from jasentool.cli import cli
from jasentool.config import VERSIONS_FALLBACK
from jasentool.convert_yaml import ConvertYaml, parse_prefixes

runner = CliRunner()


def _touch(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("")
    return str(path)


@pytest.fixture()
def run_dir(tmp_path):
    """A JASEN 1.1.2 S. aureus result tree for sample S1."""
    root = tmp_path / "results" / "saureus"
    files = {
        "amrfinder": _touch(root / "amrfinderplus" / "S1_amrfinder.out"),
        "chewbbaca": _touch(root / "chewbbaca" / "S1_chewbbaca.out"),
        "mlst": _touch(root / "mlst" / "S1_mlst.json"),
        "postalnqc": _touch(root / "postalignqc" / "S1_qc.json"),
        "quast": _touch(root / "quast" / "S1_quast.tsv"),
        "resfinder": _touch(root / "resfinder" / "S1_resfinder.json"),
        "ska_index": _touch(root / "ska" / "S1_ska_index.skf"),
        "sourmash_signature": _touch(root / "sourmash" / "S1.sig"),
        "bam": _touch(root / "bam" / "S1_bwa.bam"),
        "bai": _touch(root / "bam" / "S1_bwa.bam.bai"),
        "vcf": _touch(root / "vcf" / "S1_freebayes.vcf"),
    }
    meta = root / "resfinder" / "S1_resfinder_meta.json"
    meta.write_text(json.dumps([{"name": "resfinder", "version": "2.4.0"}]))
    files["software_info"] = str(meta)
    run_info = root / "analysis_metadata" / "S1_analysis_meta.json"
    run_info.parent.mkdir(parents=True)
    run_info.write_text(json.dumps({
        "pipeline": "jasen", "version": "1.1.2", "commit": "null", "command": "nextflow run",
        "release_life_cycle": "diagnostic", "analysis_profile": ["saureus"],
        "configuration_files": [], "workflow_name": "run", "assay": "saureus",
        "date": "2025-01-01T00:00:00", "sequencing_run": "250101_X",
        "sequencing_platform": "illumina", "sequencing_type": "PE",
    }))
    files["nextflow_run_info"] = str(run_info)
    return root, files


def _old_yaml(files, **extra):
    """The YAML JASEN 1.1.2's bin/create_yaml.py writes for these files."""
    data = {
        "amrfinder": files["amrfinder"],
        "chewbbaca": files["chewbbaca"],
        "groups": ["saureus"],
        "igv_annotations": [
            {"index_uri": files["bai"], "name": "Read coverage", "type": "alignment",
             "uri": files["bam"]},
            {"name": "tbdb bed", "type": "bed", "uri": "/assets/tbdb.bed.gz"},
            {"name": "Predicted variants", "type": "variant", "uri": files["vcf"]},
        ],
        "lims_id": "L1",
        "mlst": files["mlst"],
        "nextflow_run_info": files["nextflow_run_info"],
        "postalnqc": files["postalnqc"],
        "quast": files["quast"],
        "resfinder": files["resfinder"],
        "sample_id": "S1",
        "sample_name": "Sample1",
        "ska_index": files["ska_index"],
        "software_info": [files["software_info"]],
        "sourmash_signature": files["sourmash_signature"],
    }
    data.update(extra)
    return data


def _convert(tmp_path, data, *args):
    old = tmp_path / "S1_bonsai.yaml"
    old.write_text(yaml.safe_dump(data))
    out = tmp_path / "S1.yaml"
    result = runner.invoke(cli, ["convert-yaml", "-i", str(old), "-o", str(out), *args])
    manifest = yaml.safe_load(out.read_text()) if out.exists() else None
    return result, manifest


def _by_software(manifest):
    return {entry["software"]: entry for entry in manifest["analysis_result"]}


def test_matches_create_yaml_for_the_same_files(run_dir, tmp_path):
    _, files = run_dir
    result, converted = _convert(tmp_path, _old_yaml(files))
    assert result.exit_code == 0, result.output

    fallback = tmp_path / "fallback_versions.yml"
    fallback.write_text(yaml.safe_dump({"fallback": {
        software: {"version": version} for software, version in VERSIONS_FALLBACK["1.1.2"].items()
    }}))
    direct_out = tmp_path / "direct.yaml"
    direct = runner.invoke(cli, [
        "create-yaml",
        "--amrfinder", files["amrfinder"], "--chewbbaca", files["chewbbaca"],
        "--groups", "saureus", "--lims-id", "L1", "--mlst", files["mlst"],
        "--nextflow-run-info", files["nextflow_run_info"],
        "--postalignqc", files["postalnqc"], "--quast", files["quast"],
        "--resfinder", files["resfinder"], "--sample-id", "S1", "--sample-name", "Sample1",
        "--ska-index", files["ska_index"], "--sourmash-signature", files["sourmash_signature"],
        "--database-info", files["software_info"],
        "--bam", files["bam"], "--bai", files["bai"], "--vcf", files["vcf"],
        "--versions", str(fallback), "-o", str(direct_out),
    ])
    assert direct.exit_code == 0, direct.output
    assert converted == yaml.safe_load(direct_out.read_text())


def test_versions_file_wins_over_release_versions(run_dir, tmp_path):
    _, files = run_dir
    versions = tmp_path / "versions.yml"
    versions.write_text(yaml.safe_dump({"amrfinder": {"amrfinderplus": {"version": "9.9.9"}}}))
    _, manifest = _convert(tmp_path, _old_yaml(files), "--versions", str(versions))
    entries = _by_software(manifest)
    assert entries["amrfinder"]["software_version"] == "9.9.9"
    assert entries["quast"]["software_version"] == VERSIONS_FALLBACK["1.1.2"]["quast"]


def _set_release(files, release):
    with open(files["nextflow_run_info"], encoding="utf-8") as fin:
        run_info = json.load(fin)
    run_info["version"] = release
    with open(files["nextflow_run_info"], "w", encoding="utf-8") as fout:
        json.dump(run_info, fout)


def test_jasen_version_when_run_info_has_no_known_release(run_dir, tmp_path):
    _, files = run_dir
    _set_release(files, "dev")
    data = _old_yaml(files)
    result, without = _convert(tmp_path, data)
    assert result.exit_code != 0
    assert "no version found for amrfinder" in result.output
    assert without is None
    _, with_release = _convert(tmp_path, data, "--jasen-version", "1.1.2")
    assert _by_software(with_release)["amrfinder"]["software_version"] == (
        VERSIONS_FALLBACK["1.1.2"]["amrfinderplus"])


def test_replace_prefix_rewrites_every_path(run_dir, tmp_path):
    root, files = run_dir
    moved = tmp_path / "backup" / "saureus"
    moved.parent.mkdir()
    root.rename(moved)
    result, manifest = _convert(tmp_path, _old_yaml(files),
                                "--replace-prefix", f"{root}={moved}")
    assert result.exit_code == 0, result.output
    paths = [entry["uri"] for entry in manifest["analysis_result"]]
    paths += [track["uri"] for track in manifest["igv_annotations"]]
    paths += list(manifest["index_artifacts"].values()) + [manifest["nextflow_run_info"]]
    assert all(path.startswith(str(moved)) for path in paths)
    assert _by_software(manifest)["amrfinder"]["software_version"] == (
        VERSIONS_FALLBACK["1.1.2"]["amrfinderplus"])


def test_v1_2_0_keys(run_dir, tmp_path):
    root, files = run_dir
    _set_release(files, "1.2.0")
    extra = {
        "samtools": _touch(root / "coverage" / "S1_bwa_mapcoverage.txt"),
        "nanoplot": _touch(root / "nanoplot" / "S1_NanoStats.txt"),
        "kleborate": _touch(root / "kleborate" / "S1_kleborate.txt"),
    }
    _, manifest = _convert(tmp_path, _old_yaml(files, **extra))
    entries = _by_software(manifest)
    assert entries["samtools"] == {
        "software": "samtools", "subcommand": "coverage",
        "software_version": VERSIONS_FALLBACK["1.2.0"]["samtools"], "uri": extra["samtools"]}
    assert entries["nanoplot"]["uri"] == extra["nanoplot"]
    assert entries["kleborate"]["uri"] == extra["kleborate"]


@pytest.mark.parametrize("content", ["", "p:\n  amrfinderplus:\n    version: ''\n"])
def test_unusable_versions_file_falls_back_to_release_versions(run_dir, tmp_path, content):
    _, files = run_dir
    versions = tmp_path / "versions.yml"
    versions.write_text(content)
    _, manifest = _convert(tmp_path, _old_yaml(files), "--versions", str(versions))
    assert all(entry.get("software_version") for entry in manifest["analysis_result"])


def test_leaves_out_shigapass(run_dir, tmp_path):
    root, files = run_dir
    shigapass = _touch(root / "shigapass" / "S1_shigapass.csv")
    result, manifest = _convert(tmp_path, _old_yaml(files, shigapass=shigapass))
    assert result.exit_code == 0, result.output
    assert "shigapass" not in _by_software(manifest)
    assert "amrfinder" in _by_software(manifest)


def test_leaves_out_the_reference_genome_files(run_dir, tmp_path):
    root, files = run_dir
    data = _old_yaml(files, ref_genome_sequence=_touch(root / "ref" / "genome.fasta"),
                     ref_genome_annotation=_touch(root / "ref" / "genome.gff"))
    result, manifest = _convert(tmp_path, data)
    assert result.exit_code == 0, result.output
    assert "ref_genome_sequence" not in manifest
    assert "ref_genome_annotation" not in manifest
    _, without = _convert(tmp_path, _old_yaml(files))
    assert manifest == without


def test_reference_accession_comes_from_the_fasta_name(run_dir, tmp_path):
    root, files = run_dir
    fasta = _touch(root / "assets" / "genomes" / "staphylococcus_aureus" / "GCF_000012045.1.fasta")
    result, manifest = _convert(tmp_path, _old_yaml(files, ref_genome_sequence=fasta))
    assert result.exit_code == 0, result.output
    assert manifest["reference_genome_accession"] == "GCF_000012045.1"
    assert "ref_genome_sequence" not in manifest


def test_reference_accession_option_wins_over_the_fasta_name(run_dir, tmp_path):
    root, files = run_dir
    fasta = _touch(root / "genomes" / "GCF_000012045.1.fasta")
    result, manifest = _convert(tmp_path, _old_yaml(files, ref_genome_sequence=fasta),
                                "--reference-genome-accession", "GCF_000005845.2")
    assert result.exit_code == 0, result.output
    assert manifest["reference_genome_accession"] == "GCF_000005845.2"


def test_kraken_key_is_the_bracken_result(run_dir, tmp_path):
    root, files = run_dir
    bracken = _touch(root / "kraken" / "S1_bracken.out")
    result, manifest = _convert(tmp_path, _old_yaml(files, kraken=bracken))
    assert result.exit_code == 0, result.output
    results = _by_software(manifest)
    assert "kraken" not in results
    assert results["bracken"]["uri"] == bracken
    assert results["bracken"]["software_version"] == VERSIONS_FALLBACK["1.1.2"]["bracken"]


def test_manifest_is_accepted_by_format_cdm(run_dir, tmp_path):
    root, files = run_dir
    run_info = open(files["nextflow_run_info"], encoding="utf-8").read()
    shigapass = _touch(root / "shigapass" / "S1_shigapass.csv")
    data = _old_yaml(files, shigapass=shigapass, sample_id="S100")
    result, _ = _convert(tmp_path, data)
    assert result.exit_code == 0, result.output
    parsed = parse_base_results_from_manifest(read_manifest(tmp_path / "S1.yaml"))
    assert parsed.pipeline.pipeline_info.definition.release_life_cycle == "production"
    assert open(files["nextflow_run_info"], encoding="utf-8").read() == run_info


def test_refuses_to_overwrite_its_input(run_dir, tmp_path):
    _, files = run_dir
    old = tmp_path / "S1.yaml"
    old.write_text(yaml.safe_dump(_old_yaml(files)))
    before = old.read_text()
    result = runner.invoke(cli, ["convert-yaml", "-i", str(old), "-o", str(old)])
    assert result.exit_code != 0
    assert "is the input file" in result.output
    assert old.read_text() == before


def test_single_group_string(run_dir, tmp_path):
    _, files = run_dir
    _, manifest = _convert(tmp_path, _old_yaml(files, groups="saureus"))
    assert manifest["groups"] == ["saureus"]


def test_rejects_create_yaml_manifest(run_dir, tmp_path):
    _, files = run_dir
    _, manifest = _convert(tmp_path, _old_yaml(files))
    result, _ = _convert(tmp_path, manifest)
    assert result.exit_code != 0
    assert "already in the create-yaml format" in result.output


@pytest.mark.parametrize("key", ["sample_id", "sample_name", "lims_id", "groups",
                                 "nextflow_run_info"])
def test_rejects_yaml_without_a_required_key(run_dir, tmp_path, key):
    _, files = run_dir
    data = _old_yaml(files)
    del data[key]
    result, manifest = _convert(tmp_path, data)
    assert result.exit_code != 0
    assert f"has no {key}" in result.output
    assert manifest is None


def test_rejects_a_single_tool_without_a_version(run_dir, tmp_path):
    root, files = run_dir
    data = _old_yaml(files, kleborate=_touch(root / "kleborate" / "S1_kleborate.txt"))
    result, manifest = _convert(tmp_path, data)
    assert result.exit_code != 0
    assert "no version found for kleborate;" in result.output
    assert manifest is None
    versions = tmp_path / "versions.yml"
    versions.write_text(yaml.safe_dump({"kleborate": {"kleborate": {"version": "3.1.3"}}}))
    result, manifest = _convert(tmp_path, data, "--versions", str(versions))
    assert result.exit_code == 0, result.output
    assert _by_software(manifest)["kleborate"]["software_version"] == "3.1.3"


@pytest.mark.parametrize("prefix", ["/fs1", "=/new", "/old=", "="])
def test_rejects_malformed_prefix(run_dir, tmp_path, prefix):
    _, files = run_dir
    result, _ = _convert(tmp_path, _old_yaml(files), "--replace-prefix", prefix)
    assert result.exit_code != 0
    assert "expected OLD=NEW" in result.output


def test_parse_prefixes_puts_longest_first():
    assert parse_prefixes(["/data=/a", "/data/jasen/=/b"]) == [("/data/jasen", "/b"), ("/data", "/a")]


def test_replace_prefix_matches_whole_directories():
    converter = ConvertYaml(types.SimpleNamespace(replace_prefix=["/data=/new"]))
    assert converter._rewrite("/data/S1.vcf") == "/new/S1.vcf"  # pylint: disable=protected-access
    assert converter._rewrite("/data2/S1.vcf") == "/data2/S1.vcf"  # pylint: disable=protected-access


@pytest.mark.parametrize("prefix,path,expected", [
    ("/archive=/", "/archive/S1.vcf", "/S1.vcf"),
    ("/archive=/", "/archive", "/"),
    ("/archive=/", "/archive2/S1.vcf", "/archive2/S1.vcf"),
    ("/=/archive", "/data/S1.vcf", "/archive/data/S1.vcf"),
    ("/=/archive", "/", "/archive/"),
    ("/=/archive", "data/S1.vcf", "data/S1.vcf"),
    ("/=/", "/data/S1.vcf", "/data/S1.vcf"),
])
def test_replace_prefix_accepts_the_root_directory(prefix, path, expected):
    converter = ConvertYaml(types.SimpleNamespace(replace_prefix=[prefix]))
    assert converter._rewrite(path) == expected  # pylint: disable=protected-access


def test_replace_prefix_root_is_the_last_match():
    converter = ConvertYaml(types.SimpleNamespace(replace_prefix=["/=/a", "/data=/b"]))
    assert converter._rewrite("/data/S1.vcf") == "/b/S1.vcf"  # pylint: disable=protected-access

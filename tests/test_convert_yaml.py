"""Tests for convert-yaml."""
import json
import types

import pytest
import yaml
from click.testing import CliRunner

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
    run_info.write_text(json.dumps({"version": "1.1.2"}))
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


def test_drops_reference_bed_tracks(run_dir, tmp_path):
    _, files = run_dir
    _, manifest = _convert(tmp_path, _old_yaml(files))
    assert [track["name"] for track in manifest["igv_annotations"]] == [
        "Read coverage", "Predicted variants"]


def test_renames_postalnqc_and_software_info(run_dir, tmp_path):
    _, files = run_dir
    _, manifest = _convert(tmp_path, _old_yaml(files))
    assert _by_software(manifest)["postalignqc"]["uri"] == files["postalnqc"]
    assert {"name": "resfinder", "software": "resfinder", "version": "2.4.0"} in (
        manifest["database_info"])


def test_uses_release_versions_without_versions_file(run_dir, tmp_path):
    _, files = run_dir
    _, manifest = _convert(tmp_path, _old_yaml(files))
    assert _by_software(manifest)["amrfinder"]["software_version"] == (
        VERSIONS_FALLBACK["1.1.2"]["amrfinderplus"])


def test_versions_file_wins_over_release_versions(run_dir, tmp_path):
    _, files = run_dir
    versions = tmp_path / "versions.yml"
    versions.write_text(yaml.safe_dump({"amrfinder": {"amrfinderplus": {"version": "9.9.9"}}}))
    _, manifest = _convert(tmp_path, _old_yaml(files), "--versions", str(versions))
    entries = _by_software(manifest)
    assert entries["amrfinder"]["software_version"] == "9.9.9"
    assert entries["quast"]["software_version"] == VERSIONS_FALLBACK["1.1.2"]["quast"]


def test_jasen_version_when_run_info_is_missing(run_dir, tmp_path):
    _, files = run_dir
    data = _old_yaml(files)
    del data["nextflow_run_info"]
    _, without = _convert(tmp_path, data)
    assert "software_version" not in _by_software(without)["amrfinder"]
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
    extra = {
        "samtools": _touch(root / "coverage" / "S1_bwa_mapcoverage.txt"),
        "nanoplot": _touch(root / "nanoplot" / "S1_NanoStats.txt"),
        "kleborate": _touch(root / "kleborate" / "S1_kleborate.txt"),
    }
    _, manifest = _convert(tmp_path, _old_yaml(files, **extra))
    entries = _by_software(manifest)
    assert entries["samtools"] == {
        "software": "samtools", "subcommand": "coverage",
        "software_version": VERSIONS_FALLBACK["1.1.2"]["samtools"], "uri": extra["samtools"]}
    assert entries["nanoplot"]["uri"] == extra["nanoplot"]
    assert entries["kleborate"]["uri"] == extra["kleborate"]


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


def test_rejects_yaml_without_groups(run_dir, tmp_path):
    _, files = run_dir
    data = _old_yaml(files)
    del data["groups"]
    result, _ = _convert(tmp_path, data)
    assert result.exit_code != 0
    assert "has no groups" in result.output


def test_rejects_malformed_prefix(run_dir, tmp_path):
    _, files = run_dir
    result, _ = _convert(tmp_path, _old_yaml(files), "--replace-prefix", "/fs1")
    assert result.exit_code != 0
    assert "expected OLD=NEW" in result.output


def test_parse_prefixes_puts_longest_first():
    assert parse_prefixes(["/data=/a", "/data/jasen/=/b"]) == [("/data/jasen", "/b"), ("/data", "/a")]


def test_replace_prefix_matches_whole_directories():
    converter = ConvertYaml(types.SimpleNamespace(replace_prefix=["/data=/new"]))
    assert converter._rewrite("/data/S1.vcf") == "/new/S1.vcf"  # pylint: disable=protected-access
    assert converter._rewrite("/data2/S1.vcf") == "/data2/S1.vcf"  # pylint: disable=protected-access

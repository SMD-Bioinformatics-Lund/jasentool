import csv
import json
from pathlib import Path

import pytest
from click.testing import CliRunner

from jasentool.cli import cli

V6_RESULT = Path(__file__).parent / "fixtures" / "mtuberculosis" / "tbprofiler.json"
CONFIDENCE = {
    1: "Assoc w R", 2: "Assoc w R - Interim", 3: "Uncertain significance",
    4: "Not assoc w R - Interim", 5: "Not assoc w R",
}
runner = CliRunner()


def _variant(gene, change, pos, grades, resistant=()):
    """A variant with `grades` as {drug: WHO group}, called resistant for `resistant` drugs."""
    annotation = [{"type": "drug_resistance" if drug in resistant else "who_confidence",
                   "drug": drug, "confidence": CONFIDENCE[group], "source": "WHO"}
                  for drug, group in grades.items()]
    return {"gene_name": gene, "change": change, "pos": pos, "ref": "C", "alt": "T",
            "annotation": annotation, "gene_associated_drugs": list(grades),
            "drugs": [entry for entry in annotation if entry["drug"] in resistant]}


def _result(version="6.3.0", dr=(), other=(), qc_fail=(), calls=None, **fields):
    scale = 100 if version.startswith("7") else 1
    data = {
        "pipeline": {"software_version": version, "db_version": {"name": "tbdb", "commit": "abc"}},
        "main_lineage": "lineage4", "sub_lineage": "lineage4.9",
        "lineage": [{"lineage": "lineage4", "fraction": 0.995 * scale}],
        "dr_variants": list(dr), "other_variants": list(other), "qc_fail_variants": list(qc_fail),
    }
    if version.startswith("7"):
        data["drug_resistance_interpretation"] = [
            {"drug": drug, "interpretation": call} for drug, call in (calls or {}).items()]
    return {**data, **fields}


def _write(directory, results):
    directory.mkdir(parents=True, exist_ok=True)
    for sample_id, data in results.items():
        (directory / f"{sample_id}_tbprofiler.json").write_text(json.dumps(data))
    return directory


def _rows(path):
    return list(csv.DictReader(path.open())) if path.exists() else []


def _compare(tmp_path, baseline, run, *extra):
    result = runner.invoke(cli, [
        "compare-results",
        "--baseline-dir", str(_write(tmp_path / "baseline", baseline)),
        "--input-dir", str(_write(tmp_path / "run", run)),
        "-o", str(tmp_path / "out" / "tb"), *extra])
    summary, groups, calls = (_rows(tmp_path / "out" / f"tb_{name}.csv")
                              for name in ("summary", "who_groups", "drug_calls"))
    return result, {row["sample_id"]: row for row in summary}, groups, calls


def test_same_results_are_identical(tmp_path):
    data = json.loads(V6_RESULT.read_text())

    result, summary, groups, calls = _compare(tmp_path, {"s1": data}, {"s1": data})

    assert result.exit_code == 0, result.output
    assert summary["s1"]["status"] == "identical"
    assert groups == [] and calls == []


def test_variants_that_change_group_appear_or_disappear(tmp_path):
    baseline = _result(
        dr=[_variant("katG", "p.Ser315Thr", 100, {"isoniazid": 1}, ["isoniazid"])],
        other=[_variant("gyrA", "p.Glu21Gln", 200, {"moxifloxacin": 3, "levofloxacin": 5}),
               _variant("embB", "p.Ala1Val", 300, {"ethambutol": 3}),
               _variant("pncA", "p.Ala2Val", 400, {"pyrazinamide": 3}),
               _variant("rrs", "n.1A>G", 500, {"amikacin": 5})])
    run = _result(
        dr=[_variant("katG", "p.Ser315Thr", 100, {"isoniazid": 1}, ["isoniazid"])],
        other=[_variant("gyrA", "p.Glu21Gln", 200, {"moxifloxacin": 5, "levofloxacin": 4}),
               _variant("rpoB", "p.Ala3Val", 600, {"rifampicin": 2})],
        qc_fail=[_variant("pncA", "p.Ala2Val", 400, {"pyrazinamide": 3})])

    result, summary, groups, _ = _compare(tmp_path, {"s1": baseline}, {"s1": run})

    assert result.exit_code == 0, result.output
    assert [(row["drug"], row["status"], row["baseline_group"], row["run_group"])
            for row in groups] == [
        ("ethambutol", "not_called_in_run", "3", ""),
        ("moxifloxacin", "group_changed", "3", "5"),
        ("pyrazinamide", "qc_fail_in_run", "3", ""),
        ("rifampicin", "not_called_in_baseline", "", "2"),
    ]
    assert summary["s1"]["who_group_differences"] == "4"


def test_variant_placed_differently_is_matched_on_its_name(tmp_path):
    baseline = _result(other=[_variant("alr", "c.10_11insA", 100, {"cycloserine": 3})])
    run = _result("7.0.1", other=[_variant("alr", "c.10_11insA", 99, {"cycloserine": 3})])

    _, summary, groups, _ = _compare(tmp_path, {"s1": baseline}, {"s1": run})

    assert groups == []
    assert summary["s1"]["status"] == "identical"


def test_ungraded_variants_in_tbprofiler_7_are_not_group_3(tmp_path):
    ungraded = _variant("Rv0001", "p.Ala1Val", 100, {"isoniazid": 3})
    baseline = _result(other=[{**ungraded, "annotation": []}])
    run = _result("7.0.1", other=[
        {**ungraded, "annotation": [{**ungraded["annotation"][0], "source": ""}]}])

    _, _, groups, _ = _compare(tmp_path, {"s1": baseline}, {"s1": run})

    assert groups == []


def test_drug_calls_between_tbprofiler_6_and_7(tmp_path):
    variant = _variant("katG", "p.Ser315Thr", 100, {"isoniazid": 1}, ["isoniazid"])
    rpob = _variant("rpoB", "p.Ser450Leu", 200, {"rifampicin": 1}, ["rifampicin"])
    rpob_v3 = _variant("rpoB", "p.Ser450Leu", 200, {"rifampicin": 1, "rifapentine": 1},
                       ["rifampicin", "rifapentine"])
    pnca = _variant("pncA", "p.His57Asp", 300, {"pyrazinamide": 1}, ["pyrazinamide"])
    baseline = {"s1": _result(dr=[variant, rpob, pnca]),
                "s2": _result(other=[_variant("gyrA", "p.Ala1Val", 400, {"moxifloxacin": 5})])}
    run = {
        "s1": _result("7.0.1", dr=[variant, rpob_v3],
                      other=[_variant("pncA", "p.His57Asp", 300, {"pyrazinamide": 3})],
                      calls={"isoniazid": "R (high)", "rifampicin": "R", "rifapentine": "R",
                             "pyrazinamide": "W", "linezolid": ""}),
        "s2": _result("7.0.1", calls={"moxifloxacin": "R"},
                      dr=[_variant("gyrA", "p.Ala1Val", 400, {"moxifloxacin": 1},
                                   ["moxifloxacin"])],
                      intrinsic_dr=[{"drug": "pyrazinamide", "comment": "BCG"}])}

    result, summary, _, calls = _compare(tmp_path, baseline, run)

    assert result.exit_code == 0, result.output
    assert [(row["sample_id"], row["drug"], row["status"], row["baseline_call"], row["run_call"])
            for row in calls] == [
        ("s1", "isoniazid", "level_changed", "R", "R (high)"),
        ("s1", "pyrazinamide", "call_changed", "R", "W"),
        ("s1", "rifapentine", "drug_only_in_run", "", "R"),
        ("s2", "moxifloxacin", "call_changed", "S", "R"),
        ("s2", "pyrazinamide", "call_changed", "S", "R"),
    ]
    assert calls[1]["baseline_mechanisms"] == "pncA p.His57Asp"
    assert calls[4]["run_mechanisms"] == "intrinsic resistance"
    row = summary["s1"]
    assert (row["drug_calls_changed"], row["drug_levels_changed"],
            row["drugs_only_in_one_run"]) == ("1", "1", "1")


def test_lineage_support_is_a_percentage_for_both_versions(tmp_path):
    mixed = _result("7.0.1", main_lineage="", sub_lineage="")

    _, summary, _, _ = _compare(
        tmp_path, {"s1": _result(), "s2": _result()}, {"s1": _result("7.0.1"), "s2": mixed})

    assert summary["s1"]["status"] == "identical"
    assert summary["s1"]["baseline_lineage_percent"] == "99.5"
    assert summary["s1"]["run_lineage_percent"] == "99.5"
    assert (summary["s2"]["status"], summary["s2"]["run_lineage_percent"]) == ("differs", "")


def test_samples_in_only_one_run(tmp_path):
    result, summary, _, _ = _compare(
        tmp_path, {"s1": _result(), "s2": _result()}, {"s1": _result(), "s3": _result()})

    assert result.exit_code == 0, result.output
    assert {sample_id: row["status"] for sample_id, row in summary.items()} == {
        "s1": "identical", "s2": "missing_in_run", "s3": "missing_in_baseline"}


def test_no_shared_samples_is_an_error(tmp_path):
    result, summary, _, _ = _compare(tmp_path, {"s1": _result()}, {"s2": _result()})

    assert result.exit_code == 1
    assert summary == {}


def test_reads_a_jasen_results_tree(tmp_path):
    tree = _write(tmp_path / "jasen" / "mtuberculosis" / "tbprofiler_mergedb", {"s1": _result()})
    flat = _write(tmp_path / "rerun", {"s1": _result()})

    result = runner.invoke(cli, [
        "compare-results", "--baseline-dir", str(tree.parents[1]), "--input-dir", str(flat),
        "-o", str(tmp_path / "tb")])

    assert result.exit_code == 0, result.output
    assert _rows(tmp_path / "tb_summary.csv")[0]["status"] == "identical"


@pytest.mark.parametrize("flag", ["--db-name", "--db-collection", "--address", "--uri"])
def test_bonsai_options_are_rejected_with_a_baseline(tmp_path, flag):
    result, summary, _, _ = _compare(
        tmp_path, {"s1": _result()}, {"s1": _result()}, flag, "bonsai")

    assert result.exit_code == 2
    assert "not used with --baseline-dir" in result.output
    assert summary == {}

"""Compare the tb-profiler results of two JASEN TB runs of the same samples.

For each sample and drug, the variants in WHO group 1 (Assoc w R), 2 (Assoc w R - Interim)
or 3 (Uncertain significance) in either run are compared, along with the drug call and the
lineage. TB-Profiler 6 and 7 results can be compared with each other.

Variants are matched on genome position, ref and alt, or on gene and change when the two
versions place the same variant differently.
"""

import json
import os
import sys
from collections import Counter
from dataclasses import dataclass, field

from jasentool.check_backup import _write_csv
from jasentool.compare_results import find_run_files, tbdb_version
from jasentool.log import get_logger

logger = get_logger(__name__)

WHO_GROUPS = {
    "Assoc w R": 1,
    "Assoc w R - Interim": 2,
    "Uncertain significance": 3,
    "Not assoc w R - Interim": 4,
    "Not assoc w R": 5,
}
_REPORTED_GROUPS = {1, 2, 3}
_SUSCEPTIBLE = "S"

SUMMARY_FIELDS = [
    "sample_id", "status",
    "baseline_tbprofiler", "run_tbprofiler", "baseline_database", "run_database",
    "baseline_lineage", "run_lineage", "baseline_sublineage", "run_sublineage",
    "baseline_lineage_percent", "run_lineage_percent",
    "who_group_differences", "drug_calls_changed", "drug_levels_changed",
    "drugs_only_in_one_run",
]
GROUP_FIELDS = [
    "sample_id", "drug", "variant", "pos", "ref", "alt", "status",
    "baseline_group", "run_group", "baseline_source", "run_source",
]
CALL_FIELDS = [
    "sample_id", "drug", "status", "baseline_call", "run_call",
    "baseline_mechanisms", "run_mechanisms",
]


@dataclass
class GradedVariant:
    """A called variant with its WHO group and the group's source, per drug."""
    pos: int
    ref: str
    alt: str
    name: str
    grades: dict

    @property
    def key(self):
        return (self.pos, self.ref, self.alt)


@dataclass
class RunResult:
    """What is compared of one sample's tb-profiler JSON."""
    software: str
    database: str
    lineage: str
    sublineage: str
    lineage_percent: str
    variants: list
    failed_variants: list
    calls: dict = field(default_factory=dict)
    mechanisms: dict = field(default_factory=dict)
    drugs: set = field(default_factory=set)


def _grades(hit):
    """{drug: (WHO group, source)} for a variant, keeping each drug's strongest group.

    TB-Profiler 7 fills in "Uncertain significance" with an empty source for variants the
    database doesn't grade, so those are left out.
    """
    grades = {}
    for annotation in hit.get("annotation") or []:
        group = WHO_GROUPS.get(annotation.get("confidence"))
        source = annotation.get("source")
        if group is None or source == "":
            continue
        drug = annotation["drug"]
        if drug not in grades or group < grades[drug][0]:
            grades[drug] = (group, source or "")
    return grades


def _variants(hits):
    return [GradedVariant(int(hit["pos"]), hit.get("ref"), hit.get("alt"),
                          f"{hit.get('gene_name')} {hit.get('change')}", _grades(hit))
            for hit in hits or []]


def _lineage_percent(data, software):
    """Read support of the main lineage(s), which TB-Profiler 6 gives as 0-1 and 7 as 0-100."""
    scale = 1 if int(software.split(".")[0]) >= 7 else 100
    fractions = {entry["lineage"]: entry["fraction"] for entry in data.get("lineage") or []}
    return ";".join(f"{fractions[name] * scale:.1f}"
                    for name in (data.get("main_lineage") or "").split(";") if name in fractions)


def _drug_calls(data):
    """({drug: call}, {drug: [variant or intrinsic resistance behind it]}) for resistant drugs."""
    calls, mechanisms = {}, {}
    for hit in data.get("dr_variants") or []:
        for entry in hit.get("drugs") or []:
            calls[entry["drug"]] = "R"
            names = mechanisms.setdefault(entry["drug"], [])
            name = f"{hit.get('gene_name')} {hit.get('change')}"
            if name not in names:
                names.append(name)
    for entry in data.get("intrinsic_dr") or []:
        calls[entry["drug"]] = "R"
        mechanisms.setdefault(entry["drug"], []).append("intrinsic resistance")
    for entry in data.get("drug_resistance_interpretation") or []:
        if entry["interpretation"]:
            calls[entry["drug"]] = entry["interpretation"]
    return calls, mechanisms


def parse_run_result(path):
    """Read one TB-Profiler 6 or 7 JSON."""
    with open(path, encoding="utf-8") as fin:
        data = json.load(fin)
    pipeline = data["pipeline"]
    software = pipeline["software_version"]
    calls, mechanisms = _drug_calls(data)
    drugs = set(calls)
    for category in ("dr_variants", "other_variants", "qc_fail_variants"):
        for hit in data.get(category) or []:
            drugs.update(hit.get("gene_associated_drugs") or [])
            drugs.update(entry["drug"] for entry in hit.get("annotation") or [])
    return RunResult(
        software=software,
        database=tbdb_version(pipeline["db_version"]),
        lineage=data.get("main_lineage") or "",
        sublineage=data.get("sub_lineage") or "",
        lineage_percent=_lineage_percent(data, software),
        variants=_variants(data.get("dr_variants")) + _variants(data.get("other_variants")),
        failed_variants=_variants(data.get("qc_fail_variants")),
        calls=calls, mechanisms=mechanisms, drugs=drugs,
    )


def _pair_variants(baseline, run):
    """[(baseline variant or None, run variant or None)] for the variants of two runs."""
    pairs = []
    remaining = list(run)
    unmatched = list(baseline)
    for attribute in ("key", "name"):
        by_value = {getattr(variant, attribute): variant for variant in remaining}
        left = []
        for variant in unmatched:
            match = by_value.pop(getattr(variant, attribute), None)
            if match is None:
                left.append(variant)
            else:
                pairs.append((variant, match))
                remaining.remove(match)
        unmatched = left
    return pairs + [(variant, None) for variant in unmatched] + [
        (None, variant) for variant in remaining]


def _group_status(missing_side, variant, failed_variants):
    failed = any(variant.key == other.key or variant.name == other.name
                 for other in failed_variants)
    return f"{'qc_fail' if failed else 'not_called'}_in_{missing_side}"


def compare_groups(sample_id, baseline, run):
    """Rows for the variants whose WHO group for a drug differs between the runs."""
    rows = []
    for old, new in _pair_variants(baseline.variants, run.variants):
        old_grades, new_grades = old.grades if old else {}, new.grades if new else {}
        for drug in sorted(set(old_grades) | set(new_grades)):
            old_group, old_source = old_grades.get(drug, ("", ""))
            new_group, new_source = new_grades.get(drug, ("", ""))
            if old_group == new_group or not {old_group, new_group} & _REPORTED_GROUPS:
                continue
            if new is None:
                status = _group_status("run", old, run.failed_variants)
            elif old is None:
                status = _group_status("baseline", new, baseline.failed_variants)
            elif not new_group:
                status = "not_graded_in_run"
            elif not old_group:
                status = "not_graded_in_baseline"
            else:
                status = "group_changed"
            variant = new or old
            rows.append({
                "sample_id": sample_id, "drug": drug, "variant": variant.name,
                "pos": variant.pos, "ref": variant.ref, "alt": variant.alt, "status": status,
                "baseline_group": old_group, "run_group": new_group,
                "baseline_source": old_source, "run_source": new_source,
            })
    return sorted(rows, key=lambda row: (row["drug"], row["pos"], row["variant"]))


def compare_calls(sample_id, baseline, run, baseline_drugs, run_drugs):
    """Rows for the drugs whose call differs between the runs.

    `baseline_drugs` and `run_drugs` are the drugs each run's results mention in any sample,
    to tell a drug the database doesn't cover from a susceptible one.
    """
    rows = []
    for drug in sorted(set(baseline.calls) | set(run.calls)):
        old = baseline.calls.get(drug, _SUSCEPTIBLE if drug in baseline_drugs else "")
        new = run.calls.get(drug, _SUSCEPTIBLE if drug in run_drugs else "")
        if old == new:
            continue
        if not old:
            status = "drug_only_in_run"
        elif not new:
            status = "drug_only_in_baseline"
        elif old.split()[0] == new.split()[0]:
            status = "level_changed"
        else:
            status = "call_changed"
        rows.append({
            "sample_id": sample_id, "drug": drug, "status": status,
            "baseline_call": old, "run_call": new,
            "baseline_mechanisms": "; ".join(baseline.mechanisms.get(drug, [])),
            "run_mechanisms": "; ".join(run.mechanisms.get(drug, [])),
        })
    return rows


def _summary_row(sample_id, baseline, run, group_rows, call_rows):
    row = dict.fromkeys(SUMMARY_FIELDS, "")
    row["sample_id"] = sample_id
    for side, result in (("baseline", baseline), ("run", run)):
        if result is not None:
            row[f"{side}_tbprofiler"] = result.software
            for name in ("database", "lineage", "sublineage", "lineage_percent"):
                row[f"{side}_{name}"] = getattr(result, name)
    if baseline is None or run is None:
        row["status"] = "missing_in_run" if run is None else "missing_in_baseline"
        return row
    statuses = Counter(call["status"] for call in call_rows)
    row["who_group_differences"] = len(group_rows)
    row["drug_calls_changed"] = statuses["call_changed"]
    row["drug_levels_changed"] = statuses["level_changed"]
    row["drugs_only_in_one_run"] = (
        statuses["drug_only_in_run"] + statuses["drug_only_in_baseline"])
    same_lineage = (baseline.lineage, baseline.sublineage) == (run.lineage, run.sublineage)
    row["status"] = "identical" if same_lineage and not group_rows and not call_rows else "differs"
    return row


class CompareRuns:
    """Compare a run's tb-profiler results with a baseline run's."""

    def __init__(self, options):
        self.options = options

    def _results(self, directory):
        files = find_run_files(directory, self.options.sample_ids)
        if not files:
            logger.error("No tb-profiler outputs found in %s", directory)
            sys.exit(1)
        results = {}
        for sample_id, path in files.items():
            try:
                results[sample_id] = parse_run_result(path)
            except (OSError, ValueError, KeyError) as exc:
                logger.error("%s: could not parse tb-profiler output %s: %s", sample_id, path, exc)
        return results

    def run(self):
        """Compare the samples of both runs and write the three CSVs."""
        baseline = self._results(self.options.baseline_dir)
        run = self._results(self.options.input_dir)
        if not set(baseline) & set(run):
            logger.error("No sample has tb-profiler results in both %s and %s",
                         self.options.baseline_dir, self.options.input_dir)
            sys.exit(1)
        baseline_drugs = set().union(*(result.drugs for result in baseline.values()))
        run_drugs = set().union(*(result.drugs for result in run.values()))

        summary, groups, calls = [], [], []
        for sample_id in sorted(set(baseline) | set(run)):
            old, new = baseline.get(sample_id), run.get(sample_id)
            group_rows, call_rows = [], []
            if old and new:
                group_rows = compare_groups(sample_id, old, new)
                call_rows = compare_calls(sample_id, old, new, baseline_drugs, run_drugs)
            summary.append(_summary_row(sample_id, old, new, group_rows, call_rows))
            groups.extend(group_rows)
            calls.extend(call_rows)

        prefix = self.options.output_prefix.removesuffix(".csv")
        os.makedirs(os.path.dirname(os.path.abspath(prefix)), exist_ok=True)
        _write_csv(f"{prefix}_summary.csv", summary, SUMMARY_FIELDS)
        _write_csv(f"{prefix}_who_groups.csv", groups, GROUP_FIELDS)
        _write_csv(f"{prefix}_drug_calls.csv", calls, CALL_FIELDS)
        for label, rows in (("Samples", summary), ("WHO group differences", groups),
                            ("Drug call differences", calls)):
            counts = Counter(row["status"] for row in rows)
            logger.info("%s: %s", label, ", ".join(
                f"{n} {status}" for status, n in sorted(counts.items())) or "none")
        logger.info("Wrote %s_summary.csv, %s_who_groups.csv and %s_drug_calls.csv",
                    prefix, prefix, prefix)

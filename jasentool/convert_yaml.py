"""Convert a JASEN 1.1.x/1.2.0 Bonsai YAML into the manifest that `create-yaml` writes.

Those releases wrote a flat YAML with one key per tool holding its result path. Each key
is passed to `create-yaml` as the matching option, so the converted manifest is the one
`create-yaml` would have written for the same files.
"""

import os
import re
import tempfile
import types

import yaml

from jasentool.config import VERSIONS_FALLBACK
from jasentool.create_yaml import (
    _ANALYSIS_TOOLS,
    _UNSUPPORTED_FIELDS,
    _VERSION_KEY_MAP,
    CreateYaml,
)
from jasentool.log import get_logger

logger = get_logger(__name__)

_RENAMED_KEYS = {
    "kraken": "bracken", "postalnqc": "postalignqc", "software_info": "database_info",
}
_PATH_KEYS = (
    [field for field, _, _ in _ANALYSIS_TOOLS]
    + _UNSUPPORTED_FIELDS
    + ["nextflow_run_info", "ska_index", "sourmash_signature"]
)
_VALUE_KEYS = ["sample_id", "sample_name", "lims_id", "groups"]
_REQUIRED_KEYS = _VALUE_KEYS + ["nextflow_run_info"]
_UNPARSABLE_KEYS = ["shigapass"]
_UNUSED_KEYS = ["ref_genome_sequence", "ref_genome_annotation"]
_ASSEMBLY_ACCESSION = re.compile(r"GC[AF]_\d+\.\d+")
_FALLBACK_PROCESS_KEY = "jasentool_version_fallback"


def parse_prefixes(values):
    """Parse `OLD=NEW` strings into [(old, new), ...], longest OLD first."""
    prefixes = []
    for value in values or ():
        old, sep, new = value.partition("=")
        old, new = old.strip(), new.strip()
        if not sep or not old or not new:
            raise ValueError(f"expected OLD=NEW, got {value!r}")
        prefixes.append((old.rstrip("/"), new.rstrip("/")))
    return sorted(prefixes, key=lambda pair: len(pair[0]), reverse=True)


class ConvertYaml:
    """Rewrite one old-format `<sample_id>_bonsai.yaml` as a `create-yaml` manifest."""

    def __init__(self, options):
        self.options = options
        self.prefixes = parse_prefixes(getattr(options, "replace_prefix", None))

    def _rewrite(self, path):
        for old, new in self.prefixes:
            if path == old or path.startswith(old + "/"):
                path = (new + path[len(old):]) or "/"
                break
        if not os.path.exists(path):
            logger.warning("%s does not exist", path)
        return path

    def _load(self):
        with open(self.options.input, encoding="utf-8") as fin:
            data = yaml.safe_load(fin)
        if not isinstance(data, dict):
            raise ValueError(f"{self.options.input} is not a YAML mapping")
        if "analysis_result" in data:
            raise ValueError(f"{self.options.input} is already in the create-yaml format")
        missing = [key for key in _REQUIRED_KEYS if not data.get(key)]
        if missing:
            raise ValueError(f"{self.options.input} has no {', '.join(missing)}")
        return data

    def _igv_fields(self, annotations):
        fields = {}
        for annotation in annotations or []:
            annot_type = annotation.get("type")
            if annot_type == "alignment":
                fields["bam"] = self._rewrite(annotation["uri"])
                if annotation.get("index_uri"):
                    fields["bai"] = self._rewrite(annotation["index_uri"])
            elif annot_type == "variant":
                fields["vcf"] = self._rewrite(annotation["uri"])
            else:
                logger.info("Leaving out the %r IGV track; it is reference data, not the sample's",
                            annotation.get("name"))
        return fields

    @staticmethod
    def _reference_accession(fasta):
        if not fasta:
            return None
        match = _ASSEMBLY_ACCESSION.match(os.path.basename(fasta))
        if not match:
            logger.warning("No assembly accession in the reference genome name %s; "
                           "pass --reference-genome-accession", fasta)
            return None
        return match.group()

    def _create_yaml_options(self, data):
        fields = dict.fromkeys(_PATH_KEYS + _VALUE_KEYS + [
            "bam", "bai", "vcf", "database_info", "tb_grading_rules_bed", "tbdb_bed",
        ])
        for key, value in data.items():
            field = _RENAMED_KEYS.get(key, key)
            if key in _UNPARSABLE_KEYS:
                logger.warning("Leaving out %s; bonsai-prp and format-cdm reject it", key)
            elif key in _UNUSED_KEYS:
                logger.info("Leaving out %s; Bonsai does not use the file", key)
            elif key == "igv_annotations":
                fields.update(self._igv_fields(value))
            elif field == "database_info":
                fields[field] = [self._rewrite(path) for path in value or []]
            elif field in _PATH_KEYS:
                fields[field] = self._rewrite(value)
            elif field in _VALUE_KEYS:
                fields[field] = value
            else:
                logger.warning("Ignoring unknown key %r in %s", key, self.options.input)
        groups = fields["groups"]
        fields["groups"] = [groups] if isinstance(groups, str) else list(groups)
        fields["jasen_version"] = self.options.jasen_version
        fields["reference_genome_accession"] = (
            self.options.reference_genome_accession
            or self._reference_accession(data.get("ref_genome_sequence"))
        )
        fields["versions"] = self.options.versions
        fields["output"] = self.options.output
        return types.SimpleNamespace(**fields)

    @staticmethod
    def _require_versions(options, versions):
        missing = [software for field, software, _ in _ANALYSIS_TOOLS
                   if getattr(options, field)
                   and not versions.get(_VERSION_KEY_MAP.get(software, software))]
        if missing:
            raise ValueError(f"no version found for {', '.join(dict.fromkeys(missing))}; "
                             "pass --versions or --jasen-version")

    def run(self):
        """Convert the input YAML and write the manifest to the output path."""
        if os.path.realpath(self.options.input) == os.path.realpath(self.options.output):
            raise ValueError(f"{self.options.output} is the input file; choose another output")
        options = self._create_yaml_options(self._load())
        # pylint: disable=protected-access
        versions = CreateYaml._load_versions(options.versions) if options.versions else {}
        if options.versions and not versions:
            logger.warning("%s has no usable versions", options.versions)
        release = CreateYaml._jasen_release(options)
        fallback = VERSIONS_FALLBACK.get(release, {})
        self._require_versions(options, {**fallback, **versions})
        if versions or not fallback:
            CreateYaml().run(options)
            return
        logger.info("Using JASEN %s's tool versions", release)
        with tempfile.TemporaryDirectory() as tmp_dir:
            options.versions = os.path.join(tmp_dir, "versions.yml")
            with open(options.versions, "w", encoding="utf-8") as fout:
                yaml.safe_dump({_FALLBACK_PROCESS_KEY: {
                    software: {"version": version} for software, version in fallback.items()
                }}, fout)
            CreateYaml().run(options)

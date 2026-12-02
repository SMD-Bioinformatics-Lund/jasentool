#!/bin/bash
#
# Disclaimer:
#   This script is intended exclusively for use by the Section for Molecular
#   Diagnostics, Region Skåne, Lund, Sweden. It monitors for new sequencing runs, 
#   adjusts the csv to suit JASEN formatting, and automatically submits them
#   to the JASEN pipeline. It also converts each new
#   <BONSAI_YAML_DIR>/<assay>/<sample_id>_bonsai.yaml.done (a YAML already
#   uploaded to Bonsai v2) into the new manifest format, written to
#   <MANIFEST_DIR>/<assay>/<sample_id>.yaml. It should not be run manually in
#   production environments outside of that context.
#
# Cron usage:
#   This script is designed to be executed every 5 minutes via cron.
#   Add the following entry with `crontab -e`:
#
#     */5 * * * * /path/to/jasentool_cronjob.sh 2>&1
#
#   Ensure the CRONDIR environment variable is set in the cron environment,
#   or update the default path in this script before deploying. BONSAI_YAML_DIR
#   and MANIFEST_DIR default to /fs1/results/cron/jasen and
#   /data/bnf/dev/ryan/jobs/manifests.

CURRENT_DATE=$(date +"%y%m%d")
SEARCH_PATH="/fs2/seqdata/NovaSeq/*/pipeline/multi_microbiology.csv"
CRONDIR="${CRONDIR:-/data/bnf/dev/ryan/jobs/cron}"
BONSAI_YAML_DIR="${BONSAI_YAML_DIR:-/fs1/results/cron/jasen}"
MANIFEST_DIR="${MANIFEST_DIR:-/data/bnf/dev/ryan/jobs/manifests}"

cd $CRONDIR
NEW_SAUREUS_CSV=$(find $SEARCH_PATH -type f -mmin -60 2>/dev/null)
if [[ -n "$NEW_SAUREUS_CSV" ]]; then
echo "New file detected: $NEW_SAUREUS_CSV" >> ${CRONDIR}/saureus_cronjob.log
SEQUENCING_RUN=$(head -2 $NEW_SAUREUS_CSV | tail -1 | cut -d',' -f7 | cut -d'/' -f5)
conda run -n jasentool jasentool reformat-csv --csv-file $NEW_SAUREUS_CSV --sh-file "${NEW_SAUREUS_CSV%.csv}.sh" -o ${SEQUENCING_RUN}_jasen_cron.csv --remote-dir /fs1/ryan/jasen/bjorn/ --remote --auto-start --alter-sample-id  >> ${CRONDIR}/saureus_cronjob.log
fi

NEW_BONSAI_YAMLS=$(find "$BONSAI_YAML_DIR" -mindepth 2 -maxdepth 2 -type f -name '*_bonsai.yaml.done' -mmin -60 2>/dev/null)
if [[ -n "$NEW_BONSAI_YAMLS" ]]; then
for DONE_YAML in $NEW_BONSAI_YAMLS; do
    ASSAY=$(basename "$(dirname "$DONE_YAML")")
    SAMPLE_ID=$(basename "$DONE_YAML" _bonsai.yaml.done)
    MANIFEST="${MANIFEST_DIR}/${ASSAY}/${SAMPLE_ID}.yaml"
    if [[ ! -f "$MANIFEST" ]]; then
        mkdir -p "${MANIFEST_DIR}/${ASSAY}"
        echo "Converting $DONE_YAML to $MANIFEST" >> ${CRONDIR}/convert_yaml_cronjob.log
        conda run -n jasentool jasentool convert-yaml -i "$DONE_YAML" -o "$MANIFEST" >> ${CRONDIR}/convert_yaml_cronjob.log 2>&1
    fi
done
fi
